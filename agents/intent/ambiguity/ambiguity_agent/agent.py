"""
ODIN Ambiguity Resolver Agent (Layer 1 — Intent Crystallization)

Reads draft Goals from the SGG, scores them for clarity,
identifies conflicts, and generates targeted clarifying questions.

Task types:
  ambiguity.assess     → score all draft goals, return questions if needed
  ambiguity.resolve    → apply human answers and re-validate goals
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
from .prompts import AMBIGUITY_SYSTEM_PROMPT, AMBIGUITY_RESOLUTION_PROMPT

logger = structlog.get_logger("odin.ambiguity")


class AmbiguityResolverAgent(OdinAgent):
    """
    Sits between the Harvest Agent and the Strategic Mind.
    Ensures no ambiguous goals reach the architecture layer.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="ambiguity",
            consumes=["odin.tasks.ambiguity.>", "odin.events.sgg.updated"],
            produces=["odin.results.ambiguity", "odin.events.intent.clarification_needed",
                      "odin.events.intent.validated"],
            sgg_reads=["Goal"],
            sgg_writes=["Goal"],
            description="Validates and clarifies draft Goals before architecture begins.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "ambiguity.assess":
            return await self._assess(task)
        elif task.type == "ambiguity.resolve":
            return await self._resolve(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _assess(self, task: AgentTask) -> AgentResult:
        """Score all draft goals, identify conflicts, generate questions."""
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        # Pull all draft goals from SGG
        draft_goals = await self.graph.find_nodes("Goal", {"status": "draft"})
        if not draft_goals:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=True, data={"message": "No draft goals to assess."})

        logger.info("assessing_goals", count=len(draft_goals))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": AMBIGUITY_SYSTEM_PROMPT},
                {"role": "user", "content": f"Assess these goals:\n{json.dumps(draft_goals, indent=2)}"},
            ],
            temperature=0.1,
        )

        assessment = json.loads(response.choices[0].message.content)
        assessments = assessment.get("goal_assessments", [])
        conflicts = assessment.get("conflicts", [])
        ready = assessment.get("ready_to_proceed", False)

        # Update goal statuses in SGG
        sgg_mutations = []
        questions = []

        for a in assessments:
            goal_id = a.get("goal_id")
            if not goal_id:
                continue
            new_status = "validated" if a.get("validated") else "needs_clarification"
            await self.graph.upsert_node("Goal", {"id": goal_id, "status": new_status,
                                                   "clarity_score": a.get("clarity_score", 0)})
            sgg_mutations.append({"op": "update", "label": "Goal", "id": goal_id,
                                   "status": new_status})
            if not a.get("is_clear") and a.get("clarifying_question"):
                questions.append({"goal_id": goal_id, "question": a["clarifying_question"]})

        # Register conflicts in SGG
        for conflict in conflicts:
            await self.graph.create_edge(
                conflict["goal_id_a"], conflict["goal_id_b"],
                "CONFLICTS_WITH", {"description": conflict.get("description", "")}
            )

        # Emit appropriate event
        if ready:
            await self.emit("odin.events.intent.validated", {"goal_count": len(assessments)})
        else:
            await self.emit("odin.events.intent.clarification_needed", {"questions": questions})

        logger.info("assessment_complete", validated=sum(1 for a in assessments if a.get("validated")),
                    needs_clarification=len(questions), conflicts=len(conflicts))

        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data={
                "ready_to_proceed": ready,
                "validated_count": sum(1 for a in assessments if a.get("validated")),
                "questions": questions,
                "conflicts": conflicts,
            },
            sgg_mutations=sgg_mutations,
        )

    async def _resolve(self, task: AgentTask) -> AgentResult:
        """Apply human answers and re-validate affected goals."""
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        answers: list[dict] = task.payload.get("answers", [])

        unclear_goals = await self.graph.find_nodes("Goal", {"status": "needs_clarification"})

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": "You are the ODIN Ambiguity Resolver."},
                {"role": "user", "content": AMBIGUITY_RESOLUTION_PROMPT.format(
                    goals_json=json.dumps(unclear_goals, indent=2),
                    answers_json=json.dumps(answers, indent=2),
                )},
            ],
            temperature=0.1,
        )

        updated_goals = json.loads(response.choices[0].message.content).get("goals", [])
        sgg_mutations = []
        for g in updated_goals:
            score = g.get("clarity_score", 0.8)
            new_status = "validated" if score >= 0.75 else "needs_clarification"
            await self.graph.upsert_node("Goal", {**g, "status": new_status})
            sgg_mutations.append({"op": "update", "label": "Goal", "id": g["id"]})

        all_goals = await self.graph.find_nodes("Goal", {})
        all_validated = all(g.get("status") == "validated" for g in all_goals)
        if all_validated:
            await self.emit("odin.events.intent.validated", {"goal_count": len(all_goals)})

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"updated_count": len(updated_goals), "all_validated": all_validated},
            sgg_mutations=sgg_mutations,
        )
