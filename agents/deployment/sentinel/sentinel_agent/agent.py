"""
ODIN Sentinel Agent (Layer 5 — Living Deployment)

Continuously monitors production against SGG constraints (every 60s).
The runtime guardian of intent alignment. Detects drift before users notice.

Task types:
  sentinel.check    → single health check pass against all constraints
  sentinel.watch    → continuous monitoring loop (long-running)
"""
from __future__ import annotations

import asyncio, json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.deployment.infra.infra_agent.prompts import SENTINEL_SYSTEM_PROMPT

logger = structlog.get_logger("odin.sentinel")


class SentinelAgent(OdinAgent):
    """
    Never sleeps. Knows every constraint. Can't be bribed.
    The moment production drifts from intent, it knows.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="sentinel",
            consumes=["odin.tasks.sentinel.>", "odin.events.deployment.live"],
            produces=["odin.results.sentinel", "odin.events.deployment.breach",
                      "odin.events.deployment.drift", "odin.events.oracle.trigger"],
            sgg_reads=["Constraint", "Goal"],
            sgg_writes=["SentinelCheck"],
            description="Runtime monitoring: compares production metrics against SGG constraints every 60s.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "sentinel.check":
            return await self._check(task)
        elif task.type == "sentinel.watch":
            return await self._watch(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _check(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        metrics: dict = task.payload.get("metrics", {})   # Injected from telemetry

        constraints = await self.graph.find_nodes("Constraint", {"hard": True})

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": SENTINEL_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "metrics": metrics, "constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        status = result.get("status", "healthy")
        violations = result.get("violations", [])
        action = result.get("recommended_action", "none")

        # Write check result to SGG
        check_id = await self.graph.upsert_node("SentinelCheck", {
            "status": status,
            "violation_count": len(violations),
            "recommended_action": action,
            "checks_json": json.dumps(result.get("checks", [])),
        })

        # Emit appropriate events
        if status == "breached":
            await self.emit("odin.events.deployment.breach", {
                "check_id": check_id, "violations": violations, "action": action,
            })
        elif status == "degraded":
            await self.emit("odin.events.deployment.drift", {
                "check_id": check_id, "violations": violations,
            })

        logger.info("sentinel_check", status=status, violations=len(violations))
        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"status": status, "violations": violations,
                  "recommended_action": action, "check_id": check_id},
        )

    async def _watch(self, task: AgentTask) -> AgentResult:
        """Continuous monitoring loop — runs until cancelled."""
        interval = task.payload.get("interval_seconds", 60)
        logger.info("sentinel_watch_started", interval=interval)
        while True:
            try:
                # In production: fetch metrics from OpenTelemetry Collector
                metrics = task.payload.get("metrics", {})
                check_task = AgentTask(type="sentinel.check", payload={"metrics": metrics})
                await self._check(check_task)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("sentinel_check_error", error=str(e))
            await asyncio.sleep(interval)
        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True,
                           data={"message": "Watch loop stopped."})
