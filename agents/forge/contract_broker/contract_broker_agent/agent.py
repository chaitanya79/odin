"""
ODIN Contract Broker Agent (Layer 3 — The Forge)

Reads the Architecture Contract from the SGG and decomposes it into
parallel forge assignments. Manages the Semantic Interface Registry
so all Forge Agents share consistent API contracts.

Task types:
  contract_broker.plan    → decompose AC into forge assignments
  contract_broker.check   → verify an interface contract before a feature is merged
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
from agents.forge.feature_forge.feature_forge_agent.prompts import CONTRACT_BROKER_PROMPT

logger = structlog.get_logger("odin.contract_broker")


class ContractBrokerAgent(OdinAgent):
    """
    The orchestrator of the Forge layer.
    Plans parallel builds; prevents interface conflicts before they are written.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="contract_broker",
            consumes=["odin.tasks.contract_broker.>", "odin.events.strategic.complete"],
            produces=["odin.results.contract_broker", "odin.events.forge.assignments_ready"],
            sgg_reads=["Goal", "Architecture", "TechStack", "Constraint"],
            sgg_writes=["ForgeAssignment"],
            description="Decomposes the Architecture Contract into parallel Forge assignments.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type == "contract_broker.plan":
            return await self._plan(task)
        elif task.type == "contract_broker.check":
            return await self._check_interface(task)
        return AgentResult(task_id=task.id, agent_id=self.identity.id,
                           success=False, error=f"Unknown task: {task.type}")

    async def _plan(self, task: AgentTask) -> AgentResult:
        """Decompose the AC into parallel forge assignments."""
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        goals = await self.graph.find_nodes("Goal", {"status": "validated"})
        architectures = await self.graph.find_nodes("Architecture", {"status": "selected"})
        stacks = await self.graph.find_nodes("TechStack", {})

        if not goals or not architectures:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="Missing goals or architecture. Run Layers 1-2 first.")

        logger.info("planning_forge", goal_count=len(goals))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": CONTRACT_BROKER_PROMPT},
                {"role": "user", "content": json.dumps({
                    "goals": goals,
                    "architecture": architectures[0],
                    "tech_stack": stacks[0] if stacks else {},
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        result = json.loads(response.choices[0].message.content)
        assignments: list[dict] = result.get("assignments", [])
        parallel_groups: list[list[str]] = result.get("parallel_groups", [])

        # Write ForgeAssignment nodes to SGG and dispatch tasks
        sgg_mutations = []
        dispatched = 0

        for assignment in assignments:
            assign_id = await self.graph.upsert_node("ForgeAssignment", {
                "goal_id": assignment.get("goal_id"),
                "component_name": assignment.get("component_name"),
                "forge_type": assignment.get("forge_type"),
                "priority": assignment.get("priority", 5),
                "status": "queued",
                "interface_contract_json": json.dumps(assignment.get("interface_contract", {})),
            })
            sgg_mutations.append({"op": "upsert", "label": "ForgeAssignment", "id": assign_id})

            # Dispatch forge task for each assignment
            forge_type = assignment.get("forge_type", "api")
            forge_task = AgentTask(
                type="forge.build",
                payload={
                    "goal_id": assignment.get("goal_id"),
                    "goal_text": assignment.get("goal_text"),
                    "component_name": assignment.get("component_name"),
                    "interface_contract": assignment.get("interface_contract", {}),
                },
                priority="high",
            )
            await self.emit(f"odin.tasks.forge.{forge_type}.forge.build", forge_task.model_dump())
            dispatched += 1

        await self.emit("odin.events.forge.assignments_ready", {
            "total_assignments": len(assignments),
            "parallel_groups": parallel_groups,
        })

        logger.info("forge_assignments_dispatched", count=dispatched,
                    parallel_groups=len(parallel_groups))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "assignment_count": len(assignments),
                "parallel_groups": parallel_groups,
                "dispatched": dispatched,
            },
            sgg_mutations=sgg_mutations,
        )

    async def _check_interface(self, task: AgentTask) -> AgentResult:
        """Validate that a completed feature's interface matches its registered contract."""
        completed_registry = task.payload.get("registry_entry", {})
        expected_contract = task.payload.get("expected_contract", {})
        goal_id = task.payload.get("goal_id", "")

        # Simple schema compatibility check:
        # In production, this would use Avro schema evolution rules
        registered_endpoints = {
            e["path"]: e for e in completed_registry.get("endpoints", [])
        }
        expected_endpoints = {
            e["path"]: e for e in expected_contract.get("endpoints", [])
        }

        conflicts = []
        for path, expected in expected_endpoints.items():
            actual = registered_endpoints.get(path)
            if not actual:
                conflicts.append(f"Missing endpoint: {path}")
            elif actual.get("method") != expected.get("method"):
                conflicts.append(f"Method mismatch on {path}: expected {expected['method']}, got {actual['method']}")

        compatible = len(conflicts) == 0

        logger.info("interface_checked", goal_id=goal_id, compatible=compatible,
                    conflicts=len(conflicts))

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={"compatible": compatible, "conflicts": conflicts, "goal_id": goal_id},
        )
