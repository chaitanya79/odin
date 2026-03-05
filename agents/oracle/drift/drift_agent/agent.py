"""
ODIN Drift Detector Agent (Layer 6 — Oracle Loop)

Continuously compares the production system's behaviour against
the original intent in the SGG. Detects all 6 types of drift.
Triggers re-crystallisation when goals are no longer achievable.

Task types:
  drift.detect    → run a full drift analysis against the SGG
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from .prompts import DRIFT_SYSTEM_PROMPT

logger = structlog.get_logger("odin.drift")


class DriftDetectorAgent(OdinAgent):
    """
    The Oracle Loop begins here. Drift is the gap between intent and reality.
    The Drift Detector measures that gap — continuously.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="drift",
            consumes=["odin.tasks.drift.>", "odin.events.deployment.drift",
                      "odin.events.deployment.breach"],
            produces=["odin.results.drift", "odin.events.oracle.drift_detected",
                      "odin.events.oracle.re_crystallise"],
            sgg_reads=["Goal", "Constraint", "ConformanceCheck", "SentinelCheck"],
            sgg_writes=["DriftEvent"],
            description="Detects 6 types of intent drift between production and the original SGG.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "drift.detect":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._detect(task)

    async def _detect(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        telemetry: dict = task.payload.get("telemetry", {})

        goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        conformance_checks = await self.graph.find_nodes("ConformanceCheck", {})
        sentinel_checks = await self.graph.find_nodes("SentinelCheck", {})

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": DRIFT_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "goals": goals,
                    "conformance_history": conformance_checks[-10:],   # Last 10 checks
                    "sentinel_history": sentinel_checks[-10:],
                    "telemetry": telemetry,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        result = json.loads(response.choices[0].message.content)
        drift_events: list[dict] = result.get("drift_events", [])
        overall_score: float = result.get("overall_drift_score", 0.0)
        needs_re_cry: bool = result.get("requires_re_crystallisation", False)

        # Write drift events to SGG
        sgg_mutations = []
        for de in drift_events:
            event_id = await self.graph.upsert_node("DriftEvent", {
                "drift_type": de.get("type"),
                "severity": de.get("severity"),
                "goal_id": de.get("goal_id", ""),
                "description": de.get("description"),
                "drift_magnitude": de.get("drift_magnitude", 0),
                "recommended_action": de.get("recommended_action"),
            })
            sgg_mutations.append({"op": "upsert", "label": "DriftEvent", "id": event_id})

        if drift_events:
            await self.emit("odin.events.oracle.drift_detected", {
                "drift_count": len(drift_events),
                "overall_drift_score": overall_score,
                "critical_events": [d for d in drift_events if d.get("severity") == "critical"],
            })

        if needs_re_cry:
            await self.emit("odin.events.oracle.re_crystallise", {
                "reason": "Drift score too high — goals require re-crystallisation",
                "goals_affected": [d.get("goal_id") for d in drift_events],
            })
            logger.warning("re_crystallisation_needed", score=overall_score)

        logger.info("drift_detection_complete", events=len(drift_events), score=overall_score)
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "drift_events": drift_events, "overall_drift_score": overall_score,
                "requires_re_crystallisation": needs_re_cry,
            },
            sgg_mutations=sgg_mutations,
        )
