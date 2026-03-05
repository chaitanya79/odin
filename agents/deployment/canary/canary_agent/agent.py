"""
ODIN Canary Agent (Layer 5 — Living Deployment)

Manages progressive delivery. Routes a small % of production traffic to
new builds, monitors SLOs, and promotes or rolls back automatically.

Task types:
  canary.deploy    → start a canary deployment
  canary.observe   → evaluate current canary metrics
  canary.promote   → promote canary to next traffic %
  canary.rollback  → roll back canary immediately
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.deployment.infra.infra_agent.prompts import CANARY_SYSTEM_PROMPT

logger = structlog.get_logger("odin.canary")

TRAFFIC_STAGES = [5, 25, 50, 100]   # Progressive rollout percentages


class CanaryAgent(OdinAgent):
    """
    Progressive delivery without the risk.
    Ships with full confidence or doesn't ship at all.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="canary",
            consumes=["odin.tasks.canary.>", "odin.events.deployment.infra_ready"],
            produces=["odin.results.canary", "odin.events.deployment.canary_promoted",
                      "odin.events.deployment.canary_rolled_back", "odin.events.deployment.live"],
            sgg_reads=["Constraint", "InfraManifest"],
            sgg_writes=["CanaryDeployment"],
            description="Progressive delivery: 5% → 25% → 50% → 100% with auto-rollback on SLO breach.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        handlers = {
            "canary.deploy": self._deploy,
            "canary.observe": self._observe,
            "canary.promote": self._promote,
            "canary.rollback": self._rollback,
        }
        handler = handlers.get(task.type)
        if not handler:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await handler(task)

    async def _deploy(self, task: AgentTask) -> AgentResult:
        build_id = task.payload.get("build_id", "latest")
        constraints = await self.graph.find_nodes("Constraint", {"type": "latency"})
        slo_p99_ms = self._extract_latency_slo(constraints)

        deploy_id = await self.graph.upsert_node("CanaryDeployment", {
            "build_id": build_id,
            "current_percentage": 5,
            "status": "active",
            "slo_p99_ms": slo_p99_ms,
        })
        await self.emit("odin.events.deployment.canary_promoted",
                        {"deployment_id": deploy_id, "percentage": 5, "build_id": build_id})

        logger.info("canary_started", deployment_id=deploy_id, build=build_id, traffic_pct=5)
        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True,
                           data={"deployment_id": deploy_id, "percentage": 5})

    async def _observe(self, task: AgentTask) -> AgentResult:
        metrics: dict = task.payload.get("metrics", {})
        deployment_id: str = task.payload.get("deployment_id", "")
        current_pct: int = task.payload.get("current_percentage", 5)

        constraints = await self.graph.find_nodes("Constraint", {"hard": True})
        slo_p99_ms = self._extract_latency_slo(constraints)

        model = self.config.get("model", "gemini/gemini-2.0-flash")
        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": CANARY_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "deployment_id": deployment_id,
                    "current_percentage": current_pct,
                    "metrics": metrics,
                    "slo_p99_ms": slo_p99_ms,
                    "traffic_stages": TRAFFIC_STAGES,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        action = result.get("action", "hold")

        if action == "promote":
            next_pct = self._next_stage(current_pct)
            await self.graph.upsert_node("CanaryDeployment", {"id": deployment_id,
                "current_percentage": next_pct, "status": "active" if next_pct < 100 else "complete"})
            event = "odin.events.deployment.live" if next_pct == 100 else "odin.events.deployment.canary_promoted"
            await self.emit(event, {"deployment_id": deployment_id, "percentage": next_pct})
            logger.info("canary_promoted", pct=next_pct)
        elif action == "rollback":
            await self.graph.upsert_node("CanaryDeployment", {"id": deployment_id, "status": "rolled_back"})
            await self.emit("odin.events.deployment.canary_rolled_back",
                            {"deployment_id": deployment_id, "reason": result.get("reason")})
            logger.warning("canary_rolled_back", reason=result.get("reason"))

        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True, data=result)

    async def _promote(self, task: AgentTask) -> AgentResult:
        task.payload["action"] = "promote"
        return await self._observe(task)

    async def _rollback(self, task: AgentTask) -> AgentResult:
        deployment_id = task.payload.get("deployment_id")
        await self.graph.upsert_node("CanaryDeployment", {"id": deployment_id, "status": "rolled_back"})
        await self.emit("odin.events.deployment.canary_rolled_back",
                        {"deployment_id": deployment_id, "reason": task.payload.get("reason", "manual")})
        logger.warning("canary_manual_rollback", deployment_id=deployment_id)
        return AgentResult(task_id=task.id, agent_id=self.identity.id, success=True,
                           data={"action": "rolled_back", "deployment_id": deployment_id})

    @staticmethod
    def _next_stage(current: int) -> int:
        for stage in TRAFFIC_STAGES:
            if stage > current:
                return stage
        return 100

    @staticmethod
    def _extract_latency_slo(constraints: list[dict]) -> int:
        for c in constraints:
            expr = c.get("expression", "")
            if "P99" in expr and "ms" in expr:
                try:
                    return int("".join(filter(str.isdigit, expr.split("ms")[0][-4:])))
                except (ValueError, IndexError):
                    pass
        return 500   # Default SLO if none specified
