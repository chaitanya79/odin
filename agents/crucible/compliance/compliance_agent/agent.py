"""
ODIN Compliance Agent (Layer 4 — The Crucible)

Verifies the codebase against every compliance Constraint in the SGG:
GDPR, PCI-DSS, HIPAA, SOC2, WCAG 2.1 AA.

Task types:
  compliance.check    → check all compliance constraints against built code
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.crucible.red_team.red_team_agent.prompts import COMPLIANCE_SYSTEM_PROMPT

logger = structlog.get_logger("odin.compliance")


class ComplianceAgent(OdinAgent):
    """
    Checks the built software against every compliance constraint that was
    extracted in Layer 1. No compliance debt leaves the Crucible.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="compliance",
            consumes=["odin.tasks.compliance.>"],
            produces=["odin.results.compliance", "odin.events.crucible.compliance_done"],
            sgg_reads=["Feature", "Constraint"],
            sgg_writes=["ComplianceCheck"],
            description="Verifies code against GDPR, PCI-DSS, HIPAA, SOC2, WCAG compliance constraints.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "compliance.check":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")

        model = self.config.get("model", "gemini/gemini-2.0-flash")
        files: list[dict] = task.payload.get("files", [])

        # Load compliance constraints from SGG
        compliance_constraints = await self.graph.find_nodes("Constraint", {"type": "compliance"})
        access_constraints = await self.graph.find_nodes("Constraint", {"type": "accessibility"})
        all_constraints = compliance_constraints + access_constraints

        if not all_constraints:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=True, data={"message": "No compliance constraints in SGG."})

        file_summaries = [{"path": f.get("path"), "content": f.get("content", "")[:1500]} for f in files]
        logger.info("compliance_check", constraints=len(all_constraints), files=len(files))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": COMPLIANCE_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "files": file_summaries, "compliance_constraints": all_constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        checks: list[dict] = result.get("compliance_checks", [])
        overall: str = result.get("overall_compliance", "partial")
        blocker_count: int = result.get("blocker_count", 0)

        # Write results to SGG and update Constraint statuses
        sgg_mutations = []
        for check in checks:
            check_id = await self.graph.upsert_node("ComplianceCheck", {
                "constraint_id": check.get("constraint_id"),
                "regulation": check.get("regulation"),
                "article": check.get("article"),
                "status": check.get("status"),
                "evidence": check.get("evidence", ""),
                "gap": check.get("gap", ""),
                "remediation": check.get("remediation", ""),
            })
            sgg_mutations.append({"op": "upsert", "label": "ComplianceCheck", "id": check_id})

        compliant = overall == "compliant"
        await self.emit("odin.events.crucible.compliance_done", {
            "overall": overall, "compliant": compliant,
            "blocker_count": blocker_count, "total_checks": len(checks),
            "pass_rate": sum(1 for c in checks if c.get("status") == "pass") / max(len(checks), 1),
        })

        logger.info("compliance_complete", overall=overall, checks=len(checks), blockers=blocker_count)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "compliance_checks": checks, "overall_compliance": overall,
                "blocker_count": blocker_count, "compliant": compliant,
            },
            sgg_mutations=sgg_mutations,
        )
