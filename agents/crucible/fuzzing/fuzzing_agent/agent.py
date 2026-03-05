"""
ODIN Fuzzing Agent (Layer 4 — The Crucible)

Generates fuzz test cases and Hypothesis property tests to expose edge cases,
crashes, and unexpected behaviour in the built codebase.

Task types:
  fuzzing.generate    → generate fuzz cases + property tests for codebase
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.crucible.red_team.red_team_agent.prompts import FUZZING_SYSTEM_PROMPT

logger = structlog.get_logger("odin.fuzzing")


class FuzzingAgent(OdinAgent):
    """
    Automated fuzz testing: boundary values, type coercion, Unicode bombs,
    deeply nested structures, and Hypothesis-style invariant checks.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="fuzzing",
            consumes=["odin.tasks.fuzzing.>"],
            produces=["odin.results.fuzzing", "odin.events.crucible.fuzzing_done"],
            sgg_reads=["Feature"],
            sgg_writes=["FuzzResult"],
            description="Generates fuzz cases and property tests to expose edge case crashes.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "fuzzing.generate":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")

        model = self.config.get("model", "gemini/gemini-2.0-flash")
        files: list[dict] = task.payload.get("files", [])
        file_summaries = [{"path": f.get("path"), "content": f.get("content", "")[:1500]} for f in files]

        logger.info("generating_fuzz_cases", targets=len(files))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": FUZZING_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({"files": file_summaries}, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.4,
        )

        result = json.loads(response.choices[0].message.content)
        fuzz_cases: list[dict] = result.get("fuzz_cases", [])
        property_tests: list[dict] = result.get("property_tests", [])

        # Write fuzz result to SGG
        fuzz_id = await self.graph.upsert_node("FuzzResult", {
            "fuzz_case_count": len(fuzz_cases),
            "property_test_count": len(property_tests),
            "critical_count": sum(1 for fc in fuzz_cases if fc.get("risk") == "critical"),
            "fuzz_cases_json": json.dumps(fuzz_cases),
            "property_tests_json": json.dumps(property_tests),
        })

        await self.emit("odin.events.crucible.fuzzing_done", {
            "fuzz_cases": len(fuzz_cases),
            "property_tests": len(property_tests),
            "critical_cases": sum(1 for fc in fuzz_cases if fc.get("risk") == "critical"),
        })

        logger.info("fuzzing_complete", cases=len(fuzz_cases), property_tests=len(property_tests))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"fuzz_cases": fuzz_cases, "property_tests": property_tests,
                  "fuzz_result_id": fuzz_id},
        )
