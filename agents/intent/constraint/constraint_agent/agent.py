"""
ODIN Constraint Extractor Agent (Layer 1 — Intent Crystallization)

Reads validated Goals from the SGG and extracts all non-functional requirements (NFRs).
Creates richly typed Constraint nodes linked to their source goals.

Task types:
  constraint.extract    → extract all explicit + implied constraints from validated goals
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
from odin_graph.client import ConstraintNode
from .prompts import CONSTRAINT_SYSTEM_PROMPT, CONSTRAINT_USER_TEMPLATE

logger = structlog.get_logger("odin.constraint")


class ConstraintExtractorAgent(OdinAgent):
    """
    Finalises the Intent layer by ensuring all measurable constraints are codified.
    These constraints are later used by:
    - Strategic Mind (Simulation Agent)  — to score architectures
    - The Crucible (Intent Conformance Checker) — to validate the built software
    - Living Deployment (Canary Agent) — as rollback thresholds
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="constraint",
            consumes=["odin.tasks.constraint.>"],
            produces=["odin.results.constraint", "odin.events.intent.complete"],
            sgg_reads=["Goal", "Persona"],
            sgg_writes=["Constraint"],
            description="Extracts explicit and implied NFR Constraints from validated Goals.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "constraint.extract":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._extract(task)

    async def _extract(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        validated_goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        if not validated_goals:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No validated goals to extract constraints from.")

        logger.info("extracting_constraints", goal_count=len(validated_goals))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": CONSTRAINT_SYSTEM_PROMPT},
                {"role": "user", "content": CONSTRAINT_USER_TEMPLATE.format(
                    goals_json=json.dumps(validated_goals, indent=2)
                )},
            ],
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        constraints_data: list[dict] = result.get("constraints", [])

        sgg_mutations = []
        constraint_ids = []
        constraint_summary: dict[str, int] = {}

        for c in constraints_data:
            constraint = ConstraintNode(
                type=c.get("type", "general"),
                expression=c.get("expression", ""),
                hard=c.get("hard", True),
                goal_id=c.get("goal_id"),
            )
            # Store extra metadata
            node_dict = constraint.model_dump()
            node_dict["source"] = c.get("source", "implied")
            node_dict["rationale"] = c.get("rationale", "")

            c_id = await self.graph.upsert_constraint(constraint)
            constraint_ids.append(c_id)
            sgg_mutations.append({"op": "upsert", "label": "Constraint", "id": c_id})

            # Track by type for summary
            ctype = c.get("type", "general")
            constraint_summary[ctype] = constraint_summary.get(ctype, 0) + 1

        # Commit the SGG — Layer 1 is complete
        commit_id = await self.graph.commit_sgg(
            author="constraint_extractor",
            message=f"Layer 1 complete: {len(validated_goals)} goals, {len(constraint_ids)} constraints"
        )

        # Signal that Intent Layer is complete → triggers Strategic Mind
        await self.emit("odin.events.intent.complete", {
            "goal_count": len(validated_goals),
            "constraint_count": len(constraint_ids),
            "sgg_commit_id": commit_id,
        })

        logger.info("constraints_extracted", count=len(constraint_ids), summary=constraint_summary)

        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data={
                "constraint_count": len(constraint_ids),
                "by_type": constraint_summary,
                "sgg_commit_id": commit_id,
                "layer1_complete": True,
            },
            sgg_mutations=sgg_mutations,
        )
