"""
ODIN Tech Oracle Agent (Layer 2 — Strategic Mind)

Takes the selected architecture blueprint and assigns a specific technology
to every component. Provider-agnostic, free from tribal bias.

Task types:
  tech_oracle.select    → assign technology stack to selected blueprint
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
from agents.strategic.architect.architect_agent.prompts import TECH_ORACLE_SYSTEM_PROMPT

logger = structlog.get_logger("odin.tech_oracle")


class TechOracleAgent(OdinAgent):
    """
    Selects the optimal technology for every component.
    Makes opinionated picks backed by data — not convention or tribal preference.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="tech_oracle",
            consumes=["odin.tasks.tech_oracle.>", "odin.events.strategic.architecture_selected"],
            produces=["odin.results.tech_oracle", "odin.events.strategic.stack_selected"],
            sgg_reads=["Architecture", "Constraint"],
            sgg_writes=["TechStack"],
            description="Selects optimal tech stack for every component in the winning blueprint.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "tech_oracle.select":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._select(task)

    async def _select(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        # Load selected blueprint and constraints
        selected = await self.graph.find_nodes("Architecture", {"status": "selected"})
        constraints = await self.graph.find_nodes("Constraint", {})

        if not selected:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No selected blueprint. Run Simulation Agent first.")

        blueprint = selected[0]
        # Retrieve full blueprint detail from payload if provided
        blueprint_full = task.payload.get("blueprint", blueprint)

        logger.info("selecting_tech_stack", blueprint=blueprint.get("blueprint_id"),
                    components=blueprint.get("component_count", "?"))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": TECH_ORACLE_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "blueprint": blueprint_full,
                    "constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        result = json.loads(response.choices[0].message.content)
        stack: list[dict] = result.get("stack", [])

        # Write TechStack node to SGG
        stack_node = {
            "blueprint_id": blueprint.get("blueprint_id"),
            "language_primary": result.get("language_primary", ""),
            "infra_provider": result.get("infra_provider", ""),
            "container_runtime": result.get("container_runtime", ""),
            "component_count": len(stack),
            "stack_json": json.dumps(stack),
        }
        stack_id = await self.graph.upsert_node("TechStack", stack_node)

        await self.emit("odin.events.strategic.stack_selected", {
            "stack_id": stack_id,
            "language": result.get("language_primary"),
            "infra": result.get("infra_provider"),
        })

        logger.info("tech_stack_selected", components=len(stack),
                    language=result.get("language_primary"))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"stack": stack, "stack_id": stack_id,
                  "language_primary": result.get("language_primary"),
                  "infra_provider": result.get("infra_provider"),
                  "container_runtime": result.get("container_runtime")},
        )
