"""
ODIN Chaos Engineer Agent (Layer 5 — Living Deployment)

Proactively runs controlled failure experiments in staging to validate
resilience before promoting to 100% production traffic.

Task types:
  chaos.plan      → design experiments for the current architecture
  chaos.evaluate  → evaluate experiment results against hypothesis
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.deployment.infra.infra_agent.prompts import CHAOS_SYSTEM_PROMPT

logger = structlog.get_logger("odin.chaos")


class ChaosEngineerAgent(OdinAgent):
    """
    We break things on purpose so they don't break by accident.
    Every availability constraint gets a matching chaos experiment.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="chaos",
            consumes=["odin.tasks.chaos.>"],
            produces=["odin.results.chaos", "odin.events.deployment.chaos_done"],
            sgg_reads=["Architecture", "TechStack", "Constraint"],
            sgg_writes=["ChaosExperiment"],
            description="Designs and evaluates controlled failure experiments to validate resilience.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "chaos.plan":
            return await self._plan(task)
        elif task.type == "chaos.evaluate":
            return await self._evaluate(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _plan(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        architectures = await self.graph.find_nodes("Architecture", {"status": "selected"})
        stacks = await self.graph.find_nodes("TechStack", {})
        constraints = await self.graph.find_nodes("Constraint", {"type": "availability"})

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": CHAOS_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "architecture": architectures[0] if architectures else {},
                    "tech_stack": json.loads(stacks[0].get("stack_json", "[]")) if stacks else [],
                    "availability_constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        result = json.loads(response.choices[0].message.content)
        experiments: list[dict] = result.get("experiments", [])

        exp_ids = []
        for exp in experiments:
            exp_id = await self.graph.upsert_node("ChaosExperiment", {
                "experiment_id": exp.get("id"),
                "name": exp.get("name"),
                "type": exp.get("type"),
                "hypothesis": exp.get("hypothesis"),
                "blast_radius": exp.get("blast_radius"),
                "status": "planned",
            })
            exp_ids.append(exp_id)

        await self.emit("odin.events.deployment.chaos_done",
                        {"experiment_count": len(experiments), "exp_ids": exp_ids})
        logger.info("chaos_plan_ready", experiments=len(experiments))
        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True,
                           data={"experiments": experiments, "experiment_ids": exp_ids})

    async def _evaluate(self, task: AgentTask) -> AgentResult:
        results = task.payload.get("results", [])
        all_passed = all(r.get("hypothesis_validated", False) for r in results)
        for r in results:
            await self.graph.upsert_node("ChaosExperiment", {
                "experiment_id": r.get("id"), "status": "passed" if r.get("hypothesis_validated") else "failed",
                "actual_outcome": r.get("actual_outcome"),
            })
        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True,
                           data={"all_passed": all_passed, "results": results})
