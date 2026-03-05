"""
ODIN Persona Modeler Agent (Layer 1 — Intent Crystallization)

Reads validated Goals from the SGG and synthesizes rich user personas.
Creates Persona nodes linked to the goals they are associated with.

Task types:
  persona.model    → synthesize personas from validated goals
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
from odin_graph.client import PersonaNode
from .prompts import PERSONA_SYSTEM_PROMPT, PERSONA_USER_TEMPLATE

logger = structlog.get_logger("odin.persona")


class PersonaModelerAgent(OdinAgent):
    """
    Gives ODIN a human-centered view of the software being built.
    Downstream agents (Architect, ICC) use personas to make better decisions.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="persona",
            consumes=["odin.tasks.persona.>", "odin.events.intent.validated"],
            produces=["odin.results.persona"],
            sgg_reads=["Goal"],
            sgg_writes=["Persona"],
            description="Synthesizes user personas from validated Goals.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "persona.model":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._model_personas(task)

    async def _model_personas(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        validated_goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        if not validated_goals:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No validated goals to model personas from.")

        logger.info("modeling_personas", goal_count=len(validated_goals))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": PERSONA_SYSTEM_PROMPT},
                {"role": "user", "content": PERSONA_USER_TEMPLATE.format(
                    goals_json=json.dumps(validated_goals, indent=2)
                )},
            ],
            temperature=0.3,
        )

        result = json.loads(response.choices[0].message.content)
        personas_data: list[dict] = result.get("personas", [])

        sgg_mutations = []
        persona_ids = []

        for p in personas_data:
            goal_ids: list[str] = p.pop("goals_served", [])
            persona = PersonaNode(
                name=p.get("name", "Unnamed Persona"),
                description=p.get("archetype", ""),
                use_cases=p.get("motivations", []),
            )
            persona_dict = persona.model_dump()
            persona_dict.update({k: v for k, v in p.items()
                                  if k not in ("name", "description", "use_cases")})

            persona_id = await self.graph.upsert_node("Persona", persona_dict)
            persona_ids.append(persona_id)
            sgg_mutations.append({"op": "upsert", "label": "Persona", "id": persona_id})

            # Link persona to associated goals
            for goal_id in goal_ids:
                await self.graph.create_edge(persona_id, goal_id, "ASSOCIATED_WITH")

            # Also update goal nodes with primary persona name
            for goal_id in goal_ids:
                await self.graph.upsert_node("Goal", {"id": goal_id, "persona": persona.name})

        logger.info("personas_created", count=len(persona_ids))

        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data={"persona_count": len(persona_ids), "persona_ids": persona_ids,
                  "personas": personas_data},
            sgg_mutations=sgg_mutations,
        )
