"""
ODIN Architect Agent (Layer 2 — Strategic Mind)

Reads the validated SGG and generates 3 competing architecture blueprints,
each optimised for a different primary concern (speed / scale / cost).

Task types:
  architect.design    → generate blueprints from validated SGG
"""
from __future__ import annotations

import json
import sys, os
import litellm
import structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from .prompts import ARCHITECT_SYSTEM_PROMPT, ARCHITECT_USER_TEMPLATE

logger = structlog.get_logger("odin.architect")


class ArchitectAgent(OdinAgent):
    """
    Autonomously designs competing system architectures from the SGG.
    No human architect required — the Simulation Agent will select the winner.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="architect",
            consumes=["odin.tasks.architect.>", "odin.events.intent.complete"],
            produces=["odin.results.architect", "odin.events.strategic.blueprints_ready"],
            sgg_reads=["Goal", "Constraint", "Persona"],
            sgg_writes=["Architecture"],
            description="Generates competing architecture blueprints from validated SGG.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "architect.design":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._design(task)

    async def _design(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        # Load full SGG
        goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        constraints = await self.graph.find_nodes("Constraint", {})
        personas = await self.graph.find_nodes("Persona", {})

        if not goals:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No validated goals — run Intent Layer first.")

        logger.info("designing_architectures", goals=len(goals),
                    constraints=len(constraints), personas=len(personas))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": ARCHITECT_SYSTEM_PROMPT},
                {"role": "user", "content": ARCHITECT_USER_TEMPLATE.format(
                    goals_json=json.dumps(goals, indent=2),
                    constraints_json=json.dumps(constraints, indent=2),
                    personas_json=json.dumps(personas, indent=2),
                )},
            ],
            response_format={"type": "json_object"},
            temperature=0.4,
        )

        result = json.loads(response.choices[0].message.content)
        blueprints: list[dict] = result.get("blueprints", [])

        # Write each blueprint as an Architecture node in the SGG
        sgg_mutations = []
        blueprint_ids = []
        for bp in blueprints:
            arch_id = await self.graph.upsert_node("Architecture", {
                "blueprint_id": bp["id"],
                "name": bp.get("name", f"Blueprint {bp['id']}"),
                "optimised_for": bp.get("optimised_for", ""),
                "summary": bp.get("summary", ""),
                "deployment_model": bp.get("deployment_model", ""),
                "estimated_monthly_cost_usd": bp.get("estimated_monthly_cost_usd", 0),
                "component_count": len(bp.get("components", [])),
                "status": "candidate",
            })
            blueprint_ids.append(arch_id)
            sgg_mutations.append({"op": "upsert", "label": "Architecture", "id": arch_id})

        await self.emit("odin.events.strategic.blueprints_ready", {
            "blueprint_count": len(blueprints),
            "blueprint_ids": blueprint_ids,
        })

        logger.info("blueprints_created", count=len(blueprints))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"blueprint_count": len(blueprints), "blueprints": blueprints,
                  "blueprint_ids": blueprint_ids},
            sgg_mutations=sgg_mutations,
        )
