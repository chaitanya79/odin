"""
ODIN Simulation Agent (Layer 2 — Strategic Mind)

Scores each architecture blueprint against the SGG constraints and
selects the best one. Writes the recommendation back into the SGG.

Task types:
  simulation.score    → score blueprints and select winner
"""
from __future__ import annotations

import json
import sys, os
import litellm
import structlog

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../../core/graph"))

from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentResult, AgentTask
from agents.strategic.architect.architect_agent.prompts import SIMULATION_SYSTEM_PROMPT

logger = structlog.get_logger("odin.simulation")


class SimulationAgent(OdinAgent):
    """
    Runs simulations across all candidate blueprints and picks the winner.
    No human architect needed to decide — the data decides.
    """

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="simulation",
            consumes=["odin.tasks.simulation.>", "odin.events.strategic.blueprints_ready"],
            produces=["odin.results.simulation", "odin.events.strategic.architecture_selected"],
            sgg_reads=["Architecture", "Constraint"],
            sgg_writes=["Architecture"],
            description="Scores blueprint candidates against constraints and selects the winner.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        if task.type != "simulation.score":
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error=f"Unknown task: {task.type}")
        return await self._score(task)

    async def _score(self, task: AgentTask) -> AgentResult:
        model = self.config.get("model", "gemini/gemini-2.0-flash")

        blueprints: list[dict] = task.payload.get("blueprints", [])
        constraints = await self.graph.find_nodes("Constraint", {})

        if not blueprints:
            blueprints = await self.graph.find_nodes("Architecture", {"status": "candidate"})

        if not blueprints:
            return AgentResult(task_id=task.id, agent_id=self.identity.id,
                               success=False, error="No blueprints to simulate.")

        logger.info("simulating", blueprint_count=len(blueprints), constraints=len(constraints))

        response = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": SIMULATION_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "blueprints": blueprints,
                    "constraints": constraints,
                }, indent=2)},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        result = json.loads(response.choices[0].message.content)
        simulations: list[dict] = result.get("simulations", [])
        recommended_id = result.get("recommended_blueprint_id")
        rationale = result.get("recommendation_rationale", "")

        # Mark winner in SGG
        sgg_mutations = []
        for sim in simulations:
            bp_id = sim.get("blueprint_id")
            is_winner = bp_id == recommended_id
            await self.graph.upsert_node("Architecture", {
                "blueprint_id": bp_id,
                "status": "selected" if is_winner else "rejected",
                "simulation_score": sim.get("overall_score", 0),
                "recommended": is_winner,
                "selection_rationale": rationale if is_winner else "",
            })
            sgg_mutations.append({"op": "update", "label": "Architecture",
                                   "blueprint_id": bp_id, "status": "selected" if is_winner else "rejected"})

        await self.emit("odin.events.strategic.architecture_selected", {
            "blueprint_id": recommended_id,
            "rationale": rationale,
        })

        logger.info("architecture_selected", blueprint=recommended_id)

        return AgentResult(
            task_id=task.id, agent_id=self.identity.id, success=True,
            data={
                "recommended_blueprint_id": recommended_id,
                "rationale": rationale,
                "simulations": simulations,
            },
            sgg_mutations=sgg_mutations,
        )
