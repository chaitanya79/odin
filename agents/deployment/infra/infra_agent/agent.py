"""
ODIN Infrastructure Agent (Layer 5 — Living Deployment)

Generates production-grade IaC (Kubernetes, Helm, OpenTofu, Dockerfiles, CI/CD)
from the Architecture Contract in the SGG. Output is immediately deployable.

Task types:
  infra.generate    → generate IaC for the full selected architecture
"""
from __future__ import annotations

import json, os, sys
import litellm, structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from .prompts import INFRA_SYSTEM_PROMPT

logger = structlog.get_logger("odin.infra")


class InfraAgent(OdinAgent):
    """
    Nobody hand-writes YAML anymore. Ever.
    The InfraAgent generates all IaC from first principles, guided by the AC.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id, agent_type="infra",
            consumes=["odin.tasks.infra.>", "odin.events.crucible.passed"],
            produces=["odin.results.infra", "odin.events.deployment.infra_ready"],
            sgg_reads=["Architecture", "TechStack", "Constraint"],
            sgg_writes=["InfraManifest"],
            description="Generates Kubernetes, Helm, OpenTofu, Dockerfiles and CI/CD from the AC.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "infra.generate":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._generate(task)

    async def _generate(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        architectures = await self.graph.find_nodes("Architecture", {"status": "selected"})
        stacks = await self.graph.find_nodes("TechStack", {})
        constraints = await self.graph.find_nodes("Constraint", {"hard": True})
        crucible_reports = await self.graph.find_nodes("CrucibleReport", {"crucible_passed": "True"})

        if not architectures:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No selected architecture. Run Layers 1-4 first.")

        arch = architectures[0]
        stack = stacks[0] if stacks else {}
        stack_components = json.loads(stack.get("stack_json", "[]"))

        logger.info("generating_infra", components=len(stack_components))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": INFRA_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "architecture": arch,
                    "tech_stack": stack_components,
                    "language": stack.get("language_primary"),
                    "infra_provider": stack.get("infra_provider"),
                    "container_runtime": stack.get("container_runtime"),
                    "hard_constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=8192,
        )

        result = json.loads(response.choices[0].message.content)
        files: list[dict] = result.get("files", [])
        deployment_order: list[str] = result.get("deployment_order", [])
        env_vars: list[str] = result.get("environment_variables_required", [])

        manifest_id = await self.graph.upsert_node("InfraManifest", {
            "architecture_id": arch.get("id"),
            "file_count": len(files),
            "deployment_order_json": json.dumps(deployment_order),
            "env_vars_json": json.dumps(env_vars),
            "files_json": json.dumps([f["path"] for f in files]),
        })

        await self.emit("odin.events.deployment.infra_ready", {
            "manifest_id": manifest_id,
            "file_count": len(files),
            "deployment_order": deployment_order,
        })

        logger.info("infra_generated", files=len(files), manifest_id=manifest_id)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "manifest_id": manifest_id,
                "files": files,
                "deployment_order": deployment_order,
                "environment_variables_required": env_vars,
            },
        )
