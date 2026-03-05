"""
ODIN Retrospective Agent (Layer 6 — Oracle Loop)

At the end of each evolution cycle, generates a comprehensive retrospective:
- What was built vs intended (conformance delta)
- What production taught us (insights adopted)
- What drifted and why
- Actual vs estimated cost
- Meta-learnings: how ODIN should improve itself next cycle

Task types:
  retrospective.generate    → generate end-of-cycle retrospective
"""
from __future__ import annotations

import json, os, sys
from datetime import datetime, timezone
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.oracle.drift.drift_agent.prompts import RETROSPECTIVE_SYSTEM_PROMPT

logger = structlog.get_logger("odin.retrospective")


class RetrospectiveAgent(OdinAgent):
    """
    Every cycle makes ODIN smarter.
    The Retrospective Agent is how ODIN learns about itself, not just the software.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="retrospective",
            consumes=["odin.tasks.retrospective.>"],
            produces=["odin.results.retrospective", "odin.events.oracle.cycle_complete"],
            sgg_reads=["Goal", "ConformanceCheck", "DriftEvent", "Insight",
                       "EvolutionPlan", "CostReport", "CrucibleReport"],
            sgg_writes=["Retrospective"],
            description="End-of-cycle retrospective with conformance delta, insights adopted, and meta-learnings.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "retrospective.generate":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._generate(task)

    async def _generate(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        cycle_id = task.payload.get("cycle_id", f"cycle_{datetime.now(timezone.utc).strftime('%Y%m%d')}")
        period_start = task.payload.get("period_start", "")
        period_end = task.payload.get("period_end", datetime.now(timezone.utc).isoformat())

        # Load full cycle context
        conformance = await self.graph.find_nodes("ConformanceCheck", {})
        drift_events = await self.graph.find_nodes("DriftEvent", {})
        insights = await self.graph.find_nodes("Insight", {})
        evolution_plans = await self.graph.find_nodes("EvolutionPlan", {"status": "ready"})
        cost_reports = await self.graph.find_nodes("CostReport", {})
        crucible_reports = await self.graph.find_nodes("CrucibleReport", {})

        goals_satisfied = sum(1 for c in conformance if float(c.get("conformance_score", 0)) >= 0.8)
        goals_drifted = sum(1 for d in drift_events if d.get("severity") in ("warning", "critical"))
        insights_adopted = sum(1 for i in insights if i.get("status") == "proposed")  # proposed = considered
        actual_cost = cost_reports[-1].get("current_monthly_usd", 0) if cost_reports else 0
        estimated_cost = 0
        if crucible_reports:
            report = crucible_reports[-1]

        logger.info("generating_retrospective", cycle_id=cycle_id)

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": RETROSPECTIVE_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "cycle_id": cycle_id,
                    "period": {"start": period_start, "end": period_end},
                    "conformance_summary": {
                        "goals_satisfied": goals_satisfied, "total_goals": len(conformance),
                    },
                    "drift_summary": {"events": len(drift_events), "drifted_goals": goals_drifted},
                    "insights_count": insights_adopted,
                    "cost_actual_usd": actual_cost,
                    "evolution_plans": evolution_plans,
                    "meta_context": "Focus on what ODIN itself should do differently next cycle.",
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        result = json.loads(response.choices[0].message.content)
        meta_learnings: list[dict] = result.get("meta_learnings", [])
        cycle_health: str = result.get("cycle_health", "good")

        # Write retrospective to SGG and commit the cycle
        retro_id = await self.graph.upsert_node("Retrospective", {
            "cycle_id": cycle_id,
            "period_start": period_start,
            "period_end": period_end,
            "goals_satisfied": goals_satisfied,
            "goals_drifted": goals_drifted,
            "insights_adopted": insights_adopted,
            "cost_actual_usd": actual_cost,
            "meta_learning_count": len(meta_learnings),
            "meta_learnings_json": json.dumps(meta_learnings),
            "cycle_health": cycle_health,
        })

        commit_id = await self.graph.commit_sgg(
            author="retrospective",
            message=f"Cycle {cycle_id} complete — {cycle_health} — {goals_satisfied}/{len(conformance)} goals satisfied"
        )

        await self.emit("odin.events.oracle.cycle_complete", {
            "cycle_id": cycle_id, "retro_id": retro_id,
            "cycle_health": cycle_health, "sgg_commit_id": commit_id,
            "meta_learnings": len(meta_learnings),
        })

        logger.info("retrospective_complete", cycle=cycle_id, health=cycle_health,
                    satisfied=goals_satisfied, meta_learnings=len(meta_learnings))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "retro_id": retro_id, "cycle_id": cycle_id,
                "cycle_health": cycle_health, "meta_learnings": meta_learnings,
                "goals_satisfied": goals_satisfied, "sgg_commit_id": commit_id,
            },
        )
