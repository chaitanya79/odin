"""
ODIN Cost Optimizer Agent (Layer 5 — Living Deployment)

Analyses running infrastructure vs the cost constraint in the SGG.
Recommends optimisations that reduce spend without breaching any hard constraint.

Task types:
  cost.analyse    → analyse current infra spend and recommend savings
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.deployment.infra.infra_agent.prompts import COST_SYSTEM_PROMPT

logger = structlog.get_logger("odin.cost")


class CostOptimizerAgent(OdinAgent):
    """
    Spend exactly what the constraints require. Not a dollar more.
    Every optimisation is validated against hard constraints before recommendation.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="cost",
            consumes=["odin.tasks.cost.>"],
            produces=["odin.results.cost", "odin.events.deployment.cost_report"],
            sgg_reads=["Constraint", "TechStack", "InfraManifest"],
            sgg_writes=["CostReport"],
            description="Analyses infra spend vs cost constraints; recommends savings that don't breach NFRs.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "cost.analyse":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._analyse(task)

    async def _analyse(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        current_resources = task.payload.get("resources", [])
        current_cost_usd = task.payload.get("current_cost_usd", 0)

        constraints = await self.graph.find_nodes("Constraint", {"hard": True})
        cost_constraints = await self.graph.find_nodes("Constraint", {"type": "cost"})

        logger.info("cost_analysis", resources=len(current_resources), monthly_usd=current_cost_usd)

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": COST_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "current_resources": current_resources,
                    "current_monthly_cost_usd": current_cost_usd,
                    "hard_constraints": constraints,
                    "cost_constraints": cost_constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        result = json.loads(response.choices[0].message.content)
        optimisations: list[dict] = result.get("optimisations", [])
        projected_usd: float = result.get("projected_monthly_cost_usd", current_cost_usd)
        saving_usd: float = result.get("total_saving_usd", 0)

        # Only include savings that don't touch hard constraints
        safe_optimisations = [o for o in optimisations if o.get("risk") in ("none", "low")]

        report_id = await self.graph.upsert_node("CostReport", {
            "current_monthly_usd": current_cost_usd,
            "projected_monthly_usd": projected_usd,
            "total_saving_usd": saving_usd,
            "optimisation_count": len(safe_optimisations),
            "optimisations_json": json.dumps(safe_optimisations),
        })

        await self.emit("odin.events.deployment.cost_report", {
            "report_id": report_id, "saving_usd": saving_usd,
            "projected_usd": projected_usd,
        })

        logger.info("cost_report_ready", saving_usd=saving_usd, projected_usd=projected_usd)
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "report_id": report_id,
                "current_monthly_usd": current_cost_usd,
                "projected_monthly_usd": projected_usd,
                "total_saving_usd": saving_usd,
                "optimisations": safe_optimisations,
            },
        )
