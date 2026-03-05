"""
ODIN Documentation Scribe Agent (Layer 3 — The Forge)

Listens for completed features and generates:
- README sections for each feature
- OpenAPI / endpoint documentation
- Architecture Decision Records (ADRs)
- Commit-level changelogs

Task types:
  scribe.document    → generate docs for a completed feature
  scribe.changelog   → generate changelog for all features in this build
"""
from __future__ import annotations

import json
import os
import sys

import litellm
import structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.forge.feature_forge.feature_forge_agent.prompts import SCRIBE_PROMPT

logger = structlog.get_logger("odin.scribe")


class DocumentationScribeAgent(OdinAgent):
    """
    Writes documentation as code is built — not after.
    Every feature gets README, API docs, and ADRs automatically.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="scribe",
            consumes=["odin.tasks.scribe.>", "odin.events.forge.feature_complete"],
            produces=["odin.results.scribe"],
            sgg_reads=["Feature", "Goal"],
            sgg_writes=["Documentation"],
            description="Generates README, API docs, and ADRs for each completed feature.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "scribe.document":
            return await self._document(task)
        elif task.type == "scribe.changelog":
            return await self._changelog(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _document(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        files: list[dict] = task.payload.get("files", [])
        goal_text: str = task.payload.get("goal_text", "")
        goal_id: str = task.payload.get("goal_id", "")
        notes: str = task.payload.get("notes", "")

        if not files:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No files to document.")

        logger.info("documenting_feature", goal_id=goal_id, file_count=len(files))

        # Summarise file contents (truncate large files for token efficiency)
        file_summaries = [
            {"path": f["path"], "description": f.get("description", ""),
             "language": f.get("language", ""),
             "preview": f.get("content", "")[:500]}
            for f in files
        ]

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": SCRIBE_PROMPT},
                {"role": "user", "content": json.dumps({
                    "goal": goal_text,
                    "files": file_summaries,
                    "implementation_notes": notes,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        result = json.loads(response.choices[0].message.content)

        # Write Documentation node to SGG
        doc_id = await self.graph.upsert_node("Documentation", {
            "goal_id": goal_id,
            "readme_section": result.get("readme_section", ""),
            "api_docs": result.get("api_docs", ""),
            "adr_count": len(result.get("adrs", [])),
            "adrs_json": json.dumps(result.get("adrs", [])),
        })

        if goal_id:
            await self.graph.create_edge(doc_id, goal_id, "DOCUMENTS")

        logger.info("documentation_written", goal_id=goal_id, doc_id=doc_id,
                    adrs=len(result.get("adrs", [])))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "doc_id": doc_id,
                "readme_section": result.get("readme_section", ""),
                "api_docs": result.get("api_docs", ""),
                "adrs": result.get("adrs", []),
            },
        )

    async def _changelog(self, task: AgentTask) -> AgentResult:
        """Generate a complete changelog for all features built in this session."""
        features = await self.graph.find_nodes("Feature", {"status": "built"})
        docs = await self.graph.find_nodes("Documentation", {})

        changelog_lines = ["# ODIN Build Changelog\n"]
        for f in features:
            changelog_lines.append(f"- **{f.get('component', 'Feature')}** ({f.get('role', '')}): "
                                   f"{f.get('file_count', 0)} files, "
                                   f"{f.get('line_count', 0)} lines")

        changelog = "\n".join(changelog_lines)

        await self.graph.upsert_node("Documentation", {
            "type": "changelog",
            "readme_section": changelog,
        })

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"changelog": changelog, "feature_count": len(features)},
        )
