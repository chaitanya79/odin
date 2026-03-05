"""
ODIN Insight Agent (Layer 6 — Oracle Loop)

Synthesises production telemetry into actionable insights that feed
back into the Semantic Goal Graph. The mechanism by which ODIN learns.

Task types:
  insight.synthesise    → generate insights from production telemetry
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.oracle.drift.drift_agent.prompts import INSIGHT_SYSTEM_PROMPT

logger = structlog.get_logger("odin.insight")


class InsightAgent(OdinAgent):
    """
    Production is the best product feedback loop that exists.
    The Insight Agent turns raw telemetry into proposed SGG mutations.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="insight",
            consumes=["odin.tasks.insight.>", "odin.events.oracle.drift_detected"],
            produces=["odin.results.insight", "odin.events.oracle.insights_ready"],
            sgg_reads=["Goal", "Persona", "DriftEvent"],
            sgg_writes=["Insight"],
            description="Synthesises production telemetry into proposed SGG mutations (new/modified goals).",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "insight.synthesise":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")

        model = self.config.get("model", "gemini/gemini-2.0-flash")
        telemetry = task.payload.get("telemetry", {})

        goals = await self.graph.find_nodes("Goal", {})
        personas = await self.graph.find_nodes("Persona", {})
        drift_events = await self.graph.find_nodes("DriftEvent", {})

        logger.info("synthesising_insights", drift_events=len(drift_events))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": INSIGHT_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "telemetry": telemetry, "goals": goals,
                    "personas": personas, "recent_drift": drift_events[-5:],
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.4,
        )

        result = json.loads(response.choices[0].message.content)
        insights: list[dict] = result.get("insights", [])

        sgg_mutations = []
        insight_ids = []
        for ins in insights:
            ins_id = await self.graph.upsert_node("Insight", {
                "type": ins.get("type"),
                "title": ins.get("title"),
                "description": ins.get("description"),
                "business_impact": ins.get("business_impact"),
                "proposed_action": ins.get("proposed_sgg_mutation", {}).get("action", ""),
                "mutation_json": json.dumps(ins.get("proposed_sgg_mutation", {})),
                "status": "proposed",
            })
            insight_ids.append(ins_id)
            sgg_mutations.append({"op": "upsert", "label": "Insight", "id": ins_id})

        await self.emit("odin.events.oracle.insights_ready", {
            "insight_count": len(insights),
            "high_impact": sum(1 for i in insights if i.get("business_impact") == "high"),
        })

        logger.info("insights_synthesised", count=len(insights))
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"insights": insights, "insight_count": len(insights)},
            sgg_mutations=sgg_mutations,
        )
