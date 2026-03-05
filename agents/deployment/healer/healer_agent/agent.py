"""
ODIN Self-Healer Agent (Layer 5 — Living Deployment)

Receives incident reports from the Sentinel and autonomously remediates
production incidents using a structured escalation playbook.

Task types:
  healer.heal    → diagnose and apply remediation for an incident
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.deployment.infra.infra_agent.prompts import HEALER_SYSTEM_PROMPT

logger = structlog.get_logger("odin.healer")


class SelfHealerAgent(OdinAgent):
    """
    Heals before humans even know it's broken.
    7-step escalation ladder. Pages humans only as a last resort.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="healer",
            consumes=["odin.tasks.healer.>", "odin.events.deployment.breach"],
            produces=["odin.results.healer", "odin.events.deployment.healed",
                      "odin.events.deployment.escalated"],
            sgg_reads=["Constraint", "SentinelCheck", "CanaryDeployment"],
            sgg_writes=["HealingAction"],
            description="Autonomous incident remediation: 7-step escalation ladder before paging humans.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "healer.heal":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._heal(task)

    async def _heal(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        incident = task.payload.get("incident", {})
        violations = task.payload.get("violations", [])

        logger.info("healing_incident", violations=len(violations))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": HEALER_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "incident": incident, "violations": violations,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        actions: list[dict] = result.get("healing_actions", [])
        resolved: bool = result.get("resolved", False)
        escalation: bool = result.get("escalation_required", False)

        # Write healing actions to SGG
        for action in actions:
            await self.graph.upsert_node("HealingAction", {
                "action_type": action.get("action"),
                "target": action.get("target"),
                "rationale": action.get("rationale"),
                "command": action.get("command"),
                "resolved": resolved,
            })

        event = "odin.events.deployment.healed" if resolved else "odin.events.deployment.escalated"
        await self.emit(event, {
            "incident": incident, "actions_taken": len(actions),
            "resolved": resolved, "escalation": escalation,
        })

        logger.info("heal_result", resolved=resolved, actions=len(actions), escalation=escalation)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"resolved": resolved, "healing_actions": actions,
                  "escalation_required": escalation,
                  "root_cause": result.get("root_cause")},
        )
