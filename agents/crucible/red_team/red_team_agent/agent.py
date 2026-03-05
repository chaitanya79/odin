"""
ODIN Red Team Agent (Layer 4 — The Crucible)

Adversarially attacks the Forge-built codebase to find vulnerabilities
before they reach production. Covers injection, auth bypass, authorization
escalation, business logic flaws, DoS vectors, and API abuse.

Task types:
  red_team.attack    → run full adversarial analysis on codebase
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from .prompts import RED_TEAM_SYSTEM_PROMPT

logger = structlog.get_logger("odin.red_team")


class RedTeamAgent(OdinAgent):
    """
    Thinks like an attacker. Finds what developers miss.
    No vulnerability found here is a vulnerability found in production.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="red_team",
            consumes=["odin.tasks.red_team.>", "odin.events.forge.complete"],
            produces=["odin.results.red_team", "odin.events.crucible.red_team_done"],
            sgg_reads=["Feature", "Goal", "Constraint"],
            sgg_writes=["SecurityFinding"],
            description="Adversarially attacks the codebase to find vulnerabilities.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "red_team.attack":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._attack(task)

    async def _attack(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        files: list[dict] = task.payload.get("files", [])

        if not files:
            # Load from SGG features
            features = await self.graph.find_nodes("Feature", {"status": "built"})
            files = [{"path": f.get("files_json", "[]"), "content": ""} for f in features]

        logger.info("red_team_attacking", file_count=len(files))

        # Summarise files for LLM context
        file_summaries = [
            {"path": f.get("path", ""), "language": f.get("language", ""),
             "content": f.get("content", "")[:2000]}   # First 2000 chars per file
            for f in files
        ]

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": RED_TEAM_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({"files": file_summaries}, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.5,   # Higher creativity for adversarial thinking
        )

        result = json.loads(response.choices[0].message.content)
        scenarios: list[dict] = result.get("attack_scenarios", [])
        summary: dict = result.get("summary", {})
        overall_risk = summary.get("overall_risk", "clean")

        # Write findings to SGG
        sgg_mutations = []
        for s in scenarios:
            finding_id = await self.graph.upsert_node("SecurityFinding", {
                "source": "red_team",
                "finding_id": s.get("id"),
                "category": s.get("category"),
                "severity": s.get("severity"),
                "title": s.get("title"),
                "description": s.get("description"),
                "file": s.get("file"),
                "line": s.get("line"),
                "cvss_score": s.get("cvss_score", 0),
                "remediation": s.get("remediation"),
                "status": "open",
            })
            sgg_mutations.append({"op": "upsert", "label": "SecurityFinding", "id": finding_id})

        await self.emit("odin.events.crucible.red_team_done", {
            "overall_risk": overall_risk,
            "critical_count": summary.get("critical_count", 0),
            "high_count": summary.get("high_count", 0),
            "total": len(scenarios),
        })

        logger.info("red_team_complete", findings=len(scenarios), risk=overall_risk)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "attack_scenarios": scenarios,
                "summary": summary,
                "overall_risk": overall_risk,
                "blocker": overall_risk in ("critical", "high"),
            },
            sgg_mutations=sgg_mutations,
        )
