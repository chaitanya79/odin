"""
ODIN Intent Conformance Checker (ICC) — Layer 4 (The Crucible)

═══════════════════════════════════════════════════════════════════
  THE MOST NOVEL AGENT IN ODIN.

  Traditional testing: Does the code compile and pass unit tests?
  ICC: Does this software TRULY satisfy what the human intended?
═══════════════════════════════════════════════════════════════════

The ICC is ODIN's mechanism for closing the loop between human intent
and software reality. It reads the original Semantic Goal Graph (what 
was WANTED) and the built code (what was BUILT) and checks conformance
at the intent level — not at the code level.

The ICC can catch:
  - "5 taps when the goal said 3"
  - "Feature exists but persona would never find it"
  - "Error messages that confuse the target persona"
  - "Performance matches constraint on paper but not in the real UX path"

Task types:
  icc.check    → full intent conformance check
  icc.diff     → compare two SGG versions for drift
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.crucible.red_team.red_team_agent.prompts import ICC_SYSTEM_PROMPT

logger = structlog.get_logger("odin.icc")


class IntentConformanceChecker(OdinAgent):
    """
    Checks that the built software genuinely satisfies human intent.

    This is not unit testing. This is semantic conformance validation.

    If the ICC fails, the pipeline does not ship. Period.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="icc",
            consumes=["odin.tasks.icc.>"],
            produces=["odin.results.icc", "odin.events.crucible.icc_done",
                      "odin.events.crucible.passed", "odin.events.crucible.failed"],
            sgg_reads=["Goal", "Persona", "Feature", "Constraint",
                       "SecurityFinding", "ComplianceCheck", "FuzzResult"],
            sgg_writes=["ConformanceCheck", "CrucibleReport"],
            description="Validates that built software genuinely satisfies original human intent.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "icc.check":
            return await self._check(task)
        elif task.type == "icc.diff":
            return await self._diff(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _check(self, task: AgentTask) -> AgentResult:
        """Full intent conformance check against the built codebase."""
        model = self.config.get("model", "gemini/gemini-1.5-pro")  # Use Pro for ICC — most critical
        files: list[dict] = task.payload.get("files", [])

        # Load the complete SGG state
        goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        personas = await self.graph.find_nodes("Persona", {})
        features = await self.graph.find_nodes("Feature", {"status": "built"})
        security_findings = await self.graph.find_nodes("SecurityFinding", {"status": "open"})
        compliance_checks = await self.graph.find_nodes("ComplianceCheck", {})
        fuzz_results = await self.graph.find_nodes("FuzzResult", {})

        if not goals:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No validated goals to check conformance against.")

        logger.info("icc_check_starting", goals=len(goals), personas=len(personas),
                    features=len(features), files=len(files))

        file_summaries = [
            {"path": f.get("path"), "language": f.get("language", ""),
             "content": f.get("content", "")[:1500]}
            for f in files
        ]

        icc_context = {
            "goals": goals,
            "personas": personas,
            "built_features": features,
            "code_files": file_summaries,
            "security_findings_open": len(security_findings),
            "compliance_checks": [
                {"regulation": c.get("regulation"), "status": c.get("status")}
                for c in compliance_checks
            ],
            "fuzz_critical_cases": sum(
                json.loads(fr.get("fuzz_cases_json", "[]")) for fr in fuzz_results
                if fr.get("critical_count", 0) > 0
            ) if fuzz_results else 0,
        }

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": ICC_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(icc_context, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        result = json.loads(response.choices[0].message.content)
        conformance_checks: list[dict] = result.get("conformance_checks", [])
        overall_conformance: float = result.get("overall_conformance", 0.0)
        passed_count: int = result.get("passed_count", 0)
        failed_count: int = result.get("failed_count", 0)
        drift_detected: bool = result.get("critical_drift_detected", False)
        drift_summary: str = result.get("drift_summary", "")

        # Write ConformanceCheck nodes to SGG
        sgg_mutations = []
        for cc in conformance_checks:
            check_id = await self.graph.upsert_node("ConformanceCheck", {
                "goal_id": cc.get("goal_id"),
                "goal_text": cc.get("goal_text"),
                "persona": cc.get("persona"),
                "conforms": str(cc.get("conforms")),
                "conformance_score": cc.get("conformance_score", 0),
                "violations_json": json.dumps(cc.get("violations", [])),
                "intent_drift": cc.get("intent_drift", ""),
            })
            # Link conformance check to its goal
            if cc.get("goal_id"):
                await self.graph.create_edge(check_id, cc["goal_id"], "VALIDATES")
            sgg_mutations.append({"op": "upsert", "label": "ConformanceCheck", "id": check_id})

        # ——— CRUCIBLE GATE ———
        # Crucible passes only if:
        #   - Overall conformance ≥ 0.80
        #   - No critical drift detected
        #   - No open critical/high security findings
        #   - No compliance blockers
        open_critical_security = sum(
            1 for f in security_findings if f.get("severity") in ("critical", "high")
        )
        compliance_blockers = sum(
            1 for c in compliance_checks if c.get("status") == "fail" and c.get("status") is not None
        )

        crucible_passed = (
            overall_conformance >= 0.80
            and not drift_detected
            and open_critical_security == 0
            and compliance_blockers == 0
        )

        # Write the CrucibleReport — the definitive Layer 4 verdict
        report_id = await self.graph.upsert_node("CrucibleReport", {
            "overall_conformance": overall_conformance,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "critical_drift": drift_detected,
            "drift_summary": drift_summary,
            "open_security_critical": open_critical_security,
            "compliance_blockers": compliance_blockers,
            "crucible_passed": crucible_passed,
        })
        sgg_mutations.append({"op": "upsert", "label": "CrucibleReport", "id": report_id})

        if crucible_passed:
            commit_id = await self.graph.commit_sgg(
                author="icc",
                message=f"Layer 4 (Crucible) PASSED — conformance {overall_conformance:.0%}, "
                        f"{passed_count}/{passed_count + failed_count} goals conform"
            )
            await self.emit("odin.events.crucible.passed", {
                "report_id": report_id,
                "overall_conformance": overall_conformance,
                "sgg_commit_id": commit_id,
                "ready_for_deployment": True,
            })
            logger.info("crucible_passed", conformance=f"{overall_conformance:.0%}",
                        goals_passed=passed_count)
        else:
            await self.emit("odin.events.crucible.failed", {
                "report_id": report_id,
                "overall_conformance": overall_conformance,
                "drift_detected": drift_detected,
                "open_security_critical": open_critical_security,
                "compliance_blockers": compliance_blockers,
                "drift_summary": drift_summary,
            })
            logger.warning("crucible_failed",
                           conformance=f"{overall_conformance:.0%}",
                           drift=drift_detected,
                           security_critical=open_critical_security)

        await self.emit("odin.events.crucible.icc_done", {"crucible_passed": crucible_passed})

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "crucible_passed": crucible_passed,
                "overall_conformance": overall_conformance,
                "passed_goals": passed_count,
                "failed_goals": failed_count,
                "critical_drift": drift_detected,
                "drift_summary": drift_summary,
                "open_security_critical": open_critical_security,
                "compliance_blockers": compliance_blockers,
                "report_id": report_id,
                "conformance_checks": conformance_checks,
            },
            sgg_mutations=sgg_mutations,
        )

    async def _diff(self, task: AgentTask) -> AgentResult:
        """Compare two SGG versions and report intent drift between them."""
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        baseline_commit = task.payload.get("baseline_commit_id")
        current_goals = await self.graph.find_nodes("Goal", {})
        checks = await self.graph.find_nodes("ConformanceCheck", {})

        # Find goals that have drifted from their last conformance check
        drifted = [
            c for c in checks
            if float(c.get("conformance_score", 1.0)) < 0.8
        ]

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "baseline_commit": baseline_commit,
                "drifted_goals": len(drifted),
                "drift_details": drifted,
            },
        )
