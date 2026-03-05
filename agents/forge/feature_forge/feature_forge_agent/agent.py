"""
ODIN Feature Forge Agent (Layer 3 — The Forge)

The workhorse of ODIN. Each Feature Forge instance is assigned one Goal from the
Architecture Contract and writes production code for it.

Specialisations (configured via config["role"]):
  api        → REST endpoints, business logic, validation
  frontend   → React/Next.js components, pages, state
  data       → Database schemas, migrations, ORM models
  infra      → Dockerfiles, K8s manifests, IaC

Task types:
  forge.build   → Build code for a specific goal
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
from .prompts import (
    FORGE_SYSTEM_PROMPT,
    API_FORGE_ROLE,
    FRONTEND_FORGE_ROLE,
    DATA_FORGE_ROLE,
    INFRA_FORGE_ROLE,
)

logger = structlog.get_logger("odin.forge")

ROLE_PROMPTS = {
    "api": API_FORGE_ROLE,
    "frontend": FRONTEND_FORGE_ROLE,
    "data": DATA_FORGE_ROLE,
    "infra": INFRA_FORGE_ROLE,
}


class FeatureForgeAgent(OdinAgent):
    """
    Builds production code for a single assigned Goal.

    Multiple FeatureForgeAgent instances run in parallel — each assigned a
    different Goal by the Contract Broker, eliminating sequential bottlenecks.
    """

    def contract(self) -> AgentContract:
        role = self.config.get("role", "api")
        return AgentContract(
            agent_id=self.identity.id,
            agent_type=f"forge_{role}",
            consumes=[f"odin.tasks.forge.{role}.>"],
            produces=["odin.results.forge", "odin.events.forge.feature_complete"],
            sgg_reads=["Goal", "Architecture", "TechStack", "Constraint"],
            sgg_writes=["Feature"],
            description=f"Feature Forge ({role.upper()}) — builds code for assigned goals.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "forge.build":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._build(task)

    async def _build(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")
        role = self.config.get("role", "api")
        role_context = ROLE_PROMPTS.get(role, API_FORGE_ROLE)

        goal_id: str = task.payload.get("goal_id", "")
        goal_text: str = task.payload.get("goal_text", "")
        component_name: str = task.payload.get("component_name", "")
        interface_contract: dict = task.payload.get("interface_contract", {})
        style_guide: str = task.payload.get("style_guide", DEFAULT_STYLE_GUIDE)

        # Load architecture context from SGG
        architectures = await self.graph.find_nodes("Architecture", {"status": "selected"})
        stacks = await self.graph.find_nodes("TechStack", {})
        constraints = await self.graph.find_nodes("Constraint", {"hard": True})

        arch = architectures[0] if architectures else {}
        stack = stacks[0] if stacks else {}

        logger.info("forging_feature", goal_id=goal_id, role=role, component=component_name)

        system_msg = f"{FORGE_SYSTEM_PROMPT}\n\n## Your Specialisation\n{role_context}"

        user_msg = json.dumps({
            "goal": {"id": goal_id, "text": goal_text},
            "component": component_name,
            "architecture": {
                "deployment_model": arch.get("deployment_model", ""),
                "name": arch.get("name", ""),
            },
            "tech_stack": {
                "language": stack.get("language_primary", "Python"),
                "infra": stack.get("infra_provider", ""),
                "stack": json.loads(stack.get("stack_json", "[]")),
            },
            "hard_constraints": constraints,
            "interface_contract": interface_contract,
            "style_guide": style_guide,
        }, indent=2)

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=8192,
        )

        result = json.loads(response.choices[0].message.content)
        files: list[dict] = result.get("files", [])
        test_files: list[dict] = result.get("test_files", [])
        registry_entry: dict = result.get("registry_entry", {})
        notes: str = result.get("notes", "")

        total_files = len(files) + len(test_files)
        total_lines = sum(
            len(f.get("content", "").split("\n"))
            for f in files + test_files
        )

        # Write Feature node to SGG
        feature_id = await self.graph.upsert_node("Feature", {
            "goal_id": goal_id,
            "component": component_name,
            "role": role,
            "file_count": total_files,
            "line_count": total_lines,
            "status": "built",
            "files_json": json.dumps([f["path"] for f in files]),
        })

        # Link Feature to its Goal
        if goal_id:
            await self.graph.create_edge(feature_id, goal_id, "IMPLEMENTS")

        # Notify the system
        await self.emit("odin.events.forge.feature_complete", {
            "goal_id": goal_id,
            "feature_id": feature_id,
            "component": component_name,
            "file_count": total_files,
            "line_count": total_lines,
        })

        logger.info("feature_built", goal_id=goal_id, files=total_files, lines=total_lines)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "goal_id": goal_id,
                "feature_id": feature_id,
                "files": files,
                "test_files": test_files,
                "registry_entry": registry_entry,
                "notes": notes,
                "stats": {"file_count": total_files, "line_count": total_lines},
            },
        )


DEFAULT_STYLE_GUIDE = """
## ODIN Code Style Guide

### Python
- Use type hints on all function signatures
- Use pydantic BaseModel for all request/response schemas
- Use async/await throughout — no blocking I/O
- Use structlog for logging: `logger.info("event_name", key=value)`
- Error messages must be lowercase, underscore-separated event names
- Max line length: 100 characters
- Docstrings: Google style

### TypeScript / React
- Use TypeScript strict mode
- Functional components with hooks only — no class components
- Use shadcn/ui components where applicable
- CSS: Tailwind utility classes, no inline styles
- All exported components must have a JSDoc comment
"""
