"""
ODIN Security Agent (Layer 4 — The Crucible)

Performs a structured OWASP Top 10 + CWE Top 25 security review of the
built codebase and checks adherence to ODIN's nine security policies.

Task types:
  security.review    → full security analysis
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.crucible.red_team.red_team_agent.prompts import SECURITY_SYSTEM_PROMPT

logger = structlog.get_logger("odin.security")


class SecurityAgent(OdinAgent):
    """
    Systematic security review: OWASP Top 10, CWE Top 25, and ODIN policies.
    Produces a security score and a list of findings with secure-code examples.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="security",
            consumes=["odin.tasks.security.>"],
            produces=["odin.results.security", "odin.events.crucible.security_done"],
            sgg_reads=["Feature", "Constraint"],
            sgg_writes=["SecurityFinding"],
            description="OWASP Top 10 + ODIN policy security review of the built codebase.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "security.review":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")

        model = self.config.get("model", "gemini/gemini-2.0-flash")
        files: list[dict] = task.payload.get("files", [])
        constraints = await self.graph.find_nodes("Constraint", {"type": "security"})
        file_summaries = [{"path": f.get("path"), "content": f.get("content", "")[:2000]} for f in files]

        logger.info("security_review", files=len(files), security_constraints=len(constraints))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": SECURITY_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "files": file_summaries, "security_constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        findings: list[dict] = result.get("findings", [])
        security_score: int = result.get("security_score", 0)
        passed_policies: list = result.get("passed_policies", [])
        failed_policies: list = result.get("failed_policies", [])

        # Write findings to SGG
        sgg_mutations = []
        for f in findings:
            fid = await self.graph.upsert_node("SecurityFinding", {
                "source": "security_agent",
                "finding_id": f.get("id"),
                "owasp_category": f.get("owasp_category"),
                "cwe_id": f.get("cwe_id"),
                "severity": f.get("severity"),
                "title": f.get("title"),
                "file": f.get("file"), "line": f.get("line"),
                "policy_violated": f.get("policy_violated"),
                "remediation": f.get("remediation"),
                "status": "open",
            })
            sgg_mutations.append({"op": "upsert", "label": "SecurityFinding", "id": fid})

        critical_count = sum(1 for f in findings if f.get("severity") == "critical")
        passed = security_score >= 70 and critical_count == 0

        await self.emit("odin.events.crucible.security_done", {
            "security_score": security_score, "total_findings": len(findings),
            "critical": critical_count, "passed": passed,
            "failed_policies": failed_policies,
        })

        logger.info("security_review_complete", score=security_score, findings=len(findings),
                    critical=critical_count, passed=passed)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "findings": findings, "security_score": security_score,
                "passed_policies": passed_policies, "failed_policies": failed_policies,
                "critical_count": critical_count, "passed": passed,
            },
            sgg_mutations=sgg_mutations,
        )
