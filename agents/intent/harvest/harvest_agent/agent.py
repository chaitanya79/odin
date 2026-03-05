"""
ODIN Harvest Agent (Layer 1 — Intent Crystallization)

Converts raw human input (text, transcript, document) into structured
Goal nodes in the Semantic Goal Graph (SGG).

Task types handled:
  - harvest.extract_goals  → extract goals from freeform text
  - harvest.process_doc    → extract goals from uploaded document text
"""
from __future__ import annotations

import json
import sys
import os

import structlog
import litellm

# Add core packages to path when running standalone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from odin_graph.client import ConstraintNode, GoalNode
import uuid

from .prompts import HARVEST_SYSTEM_PROMPT, HARVEST_USER_TEMPLATE

logger = structlog.get_logger("odin.harvest")


class HarvestAgent(OdinAgent):
    """
    The entry point of the ODIN pipeline.

    Accepts natural language, returns a populated Semantic Goal Graph.
    Every other agent downstream depends on what this agent produces.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="harvest",
            consumes=["odin.tasks.harvest.>"],
            produces=["odin.results.harvest", "odin.events.sgg.updated"],
            sgg_reads=[],
            sgg_writes=["Goal", "Constraint", "Persona"],
            description="Extracts Goals from human input and populates the SGG.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        task_type = task.type

        if task_type == "harvest.extract_goals":
            return await self._extract_goals(task)
        elif task_type == "harvest.process_doc":
            return await self._process_doc(task)
        else:
            return AgentResult(
                task_id=task.id,
                agent_id=self.identity.id,
                success=False,
                error=f"Unknown task type: {task_type}",
            )

    async def _extract_goals(self, task: AgentTask) -> AgentResult:
        """Core flow: text → LLM → structured goals → SGG."""
        input_text = task.payload.get("text", "")
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        if not input_text.strip():
            return AgentResult(
                task_id=task.id,
                agent_id=self.identity.id,
                success=False,
                error="Empty input text — nothing to harvest.",
            )

        logger.info("harvesting_goals", char_count=len(input_text))

        # ---- LLM call ----
        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": HARVEST_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": HARVEST_USER_TEMPLATE.format(input_text=input_text),
                },
            ],
            temperature=0.2,
        )

        raw = response.choices[0].message.content
        extracted = json.loads(raw)
        goals_data: list[dict] = extracted.get("goals", [])
        ambiguities: list[str] = extracted.get("ambiguities", [])

        logger.info("goals_extracted", count=len(goals_data), ambiguities=len(ambiguities))

        # ---- Write to SGG ----
        sgg_mutations = []
        goal_ids = []

        for g in goals_data:
            # Create Goal node
            goal = GoalNode(
                text=g["text"],
                priority=float(g.get("priority", 0.5)),
                confidence=float(g.get("confidence", 0.8)),
                persona=g.get("persona"),
                status="draft",
            )
            goal_id = await self.graph.upsert_goal(goal)
            goal_ids.append(goal_id)
            sgg_mutations.append({"op": "upsert", "label": "Goal", "id": goal_id})

            # Create implied Constraint nodes
            for expr in g.get("implied_constraints", []):
                constraint = ConstraintNode(
                    type="implied",
                    expression=expr,
                    hard=False,
                    goal_id=goal_id,
                )
                c_id = await self.graph.upsert_constraint(constraint)
                sgg_mutations.append({"op": "upsert", "label": "Constraint", "id": c_id})

        # Notify the bus that the SGG was updated
        await self.emit("odin.events.sgg.updated", {
            "goal_ids": goal_ids,
            "ambiguities": ambiguities,
            "source": "harvest_agent",
        })

        # Chain: trigger Ambiguity assessment AFTER goals are committed to SGG
        session_id = task.payload.get("session_id")
        assess_task = AgentTask(
            id=str(uuid.uuid4()),
            type="ambiguity.assess",
            payload={"session_id": session_id, "goal_ids": goal_ids},
        )

        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data={
                "goal_count": len(goal_ids),
                "goal_ids": goal_ids,
                "ambiguities": ambiguities,
                "requires_clarification": len(ambiguities) > 0,
            },
            sgg_mutations=sgg_mutations,
            downstream_tasks=[assess_task],
        )

    async def _process_doc(self, task: AgentTask) -> AgentResult:
        """Process an uploaded document (PDF text already extracted by caller)."""
        doc_text = task.payload.get("doc_text", "")
        # Reuse extract_goals with the doc text as input
        doc_task = AgentTask(
            id=task.id,
            type="harvest.extract_goals",
            payload={"text": doc_text},
            origin_sgg_node=task.origin_sgg_node,
        )
        return await self._extract_goals(doc_task)
