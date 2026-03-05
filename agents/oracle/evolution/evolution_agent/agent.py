"""
ODIN Evolution Planner Agent (Layer 6 — Oracle Loop)

Receives drift events and insights, and plans the next evolution cycle
of the system. Decides which SGG mutations to apply and which pipeline
layers to re-run. The engine of continuous improvement.

Task types:
  evolution.plan    → create an evolution plan from insights + drift
  evolution.apply   → apply approved mutations to the SGG
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.oracle.drift.drift_agent.prompts import EVOLUTION_SYSTEM_PROMPT

logger = structlog.get_logger("odin.evolution")


class EvolutionPlannerAgent(OdinAgent):
    """
    ODIN doesn't just build software. It improves it autonomously.
    The Evolution Planner decides what the system should become next.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="evolution",
            consumes=["odin.tasks.evolution.>", "odin.events.oracle.insights_ready"],
            produces=["odin.results.evolution", "odin.events.oracle.evolution_plan_ready",
                      "odin.events.intent.harvest"],    # Can re-trigger Layer 1!
            sgg_reads=["Goal", "Insight", "DriftEvent", "ConformanceCheck"],
            sgg_writes=["EvolutionPlan"],
            description="Plans and applies SGG mutations for the next evolution cycle.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "evolution.plan":
            return await self._plan(task)
        elif task.type == "evolution.apply":
            return await self._apply(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _plan(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        insights = await self.graph.find_nodes("Insight", {"status": "proposed"})
        drift_events = await self.graph.find_nodes("DriftEvent", {})
        goals = await self.graph.find_nodes("Goal", {})

        logger.info("planning_evolution", insights=len(insights), drift=len(drift_events))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": EVOLUTION_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "insights": insights, "drift_events": drift_events,
                    "current_goals": goals,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        result = json.loads(response.choices[0].message.content)
        plan: list[dict] = result.get("evolution_plan", [])
        summary = result.get("next_cycle_summary", "")

        # Actions requiring human approval are flagged, not auto-applied
        auto_apply = [p for p in plan if not p.get("requires_human_approval", True)]
        needs_review = [p for p in plan if p.get("requires_human_approval", True)]

        plan_id = await self.graph.upsert_node("EvolutionPlan", {
            "total_actions": len(plan),
            "auto_apply_count": len(auto_apply),
            "review_count": len(needs_review),
            "summary": summary,
            "plan_json": json.dumps(plan),
            "status": "ready",
        })

        await self.emit("odin.events.oracle.evolution_plan_ready", {
            "plan_id": plan_id, "total_actions": len(plan),
            "auto_apply": len(auto_apply), "needs_review": len(needs_review),
        })

        logger.info("evolution_plan", total=len(plan), auto=len(auto_apply), review=len(needs_review))
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"plan_id": plan_id, "plan": plan, "summary": summary,
                  "auto_apply_count": len(auto_apply), "review_count": len(needs_review)},
        )

    async def _apply(self, task: AgentTask) -> AgentResult:
        """Apply approved evolution plan mutations to the SGG."""
        plan_id = task.payload.get("plan_id")
        approved_actions = task.payload.get("approved_actions", [])

        applied = 0
        re_triggers = []
        for action in approved_actions:
            mutation = action.get("sgg_mutation", {})
            node_type = mutation.get("node_type", "Goal")
            op = mutation.get("operation", "update")
            payload = mutation.get("payload", {})

            if op == "create":
                new_id = await self.graph.upsert_node(node_type, payload)
                applied += 1
            elif op == "update" and payload.get("id"):
                await self.graph.upsert_node(node_type, payload)
                applied += 1

            # If a new goal is added → re-trigger Layer 1 for just that goal
            if action.get("action") == "new_goal":
                re_triggers.append("odin.events.intent.harvest")

        # Commit the evolution to SGG
        commit_id = await self.graph.commit_sgg(
            author="evolution_planner",
            message=f"Evolution cycle applied: {applied} mutations"
        )

        for trigger in set(re_triggers):
            await self.emit(trigger, {"source": "evolution_planner", "partial": True})

        logger.info("evolution_applied", mutations=applied, commit=commit_id)
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"applied": applied, "sgg_commit_id": commit_id, "re_triggers": re_triggers},
        )
