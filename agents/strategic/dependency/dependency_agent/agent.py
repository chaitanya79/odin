"""
ODIN Dependency Sentinel Agent (Layer 2 — Strategic Mind)

Audits the selected tech stack for CVEs, license conflicts, deprecated packages,
and supply chain risks. Blocks the pipeline if critical risks are found.

Task types:
  dependency.audit    → audit the selected tech stack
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
from agents.strategic.architect.architect_agent.prompts import DEPENDENCY_SYSTEM_PROMPT

logger = structlog.get_logger("odin.dependency")


class DependencySentinelAgent(OdinAgent):
    """
    The last gate before the Forge begins.
    A clean bill of health from this agent means the architecture is safe to build.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="dependency",
            consumes=["odin.tasks.dependency.>", "odin.events.strategic.stack_selected"],
            produces=["odin.results.dependency", "odin.events.strategic.complete",
                      "odin.events.strategic.blocked"],
            sgg_reads=["TechStack"],
            sgg_writes=["DependencyAudit"],
            description="Audits the tech stack for supply chain risks, CVEs, and license conflicts.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "dependency.audit":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._audit(task)

    async def _audit(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        # Load selected stack
        stacks = await self.graph.find_nodes("TechStack", {})
        if not stacks:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No tech stack found. Run Tech Oracle first.")

        stack = stacks[0]
        stack_components = json.loads(stack.get("stack_json", "[]"))

        logger.info("auditing_dependencies", component_count=len(stack_components))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": DEPENDENCY_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "stack": stack_components,
                    "language": stack.get("language_primary"),
                    "infra": stack.get("infra_provider"),
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        risks: list[dict] = result.get("risks", [])
        approved: bool = result.get("approved", True)
        overall_risk: str = result.get("overall_risk", "clean")
        blocker_count: int = result.get("blocker_count", 0)

        # Write audit to SGG
        audit_id = await self.graph.upsert_node("DependencyAudit", {
            "stack_id": stack.get("id"),
            "overall_risk": overall_risk,
            "approved": approved,
            "blocker_count": blocker_count,
            "risk_count": len(risks),
            "risks_json": json.dumps(risks),
        })

        # Commit Architecture Contract to SGG (Layer 2 complete)
        if approved:
            commit_id = await self.graph.commit_sgg(
                author="dependency_sentinel",
                message=f"Layer 2 complete: Architecture selected, stack audited ({overall_risk} risk)"
            )
            await self.emit("odin.events.strategic.complete", {
                "audit_id": audit_id,
                "sgg_commit_id": commit_id,
                "overall_risk": overall_risk,
                "ready_for_forge": True,
            })
            logger.info("layer2_complete", risk=overall_risk, commit=commit_id)
        else:
            await self.emit("odin.events.strategic.blocked", {
                "audit_id": audit_id,
                "blocker_count": blocker_count,
                "risks": [r for r in risks if r.get("severity") in ("critical", "high")],
            })
            logger.warning("pipeline_blocked", blockers=blocker_count)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id,
            success=True,
            data={
                "approved": approved,
                "overall_risk": overall_risk,
                "blocker_count": blocker_count,
                "risk_count": len(risks),
                "risks": risks,
                "layer2_complete": approved,
            },
        )
