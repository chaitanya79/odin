"""
Tests for the ODIN Agent Runtime base class.
"""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from odin_runtime.types import AgentIdentity, AgentTask, AgentResult, AgentStatus
from odin_runtime.agent import OdinAgent


class EchoAgent(OdinAgent):
    """Minimal test agent that echoes its task payload back as result data."""
    async def on_task(self, task: AgentTask) -> AgentResult:
        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data=task.payload,
        )


def make_identity(agent_type="echo") -> AgentIdentity:
    return AgentIdentity(
        spiffe_id=f"spiffe://odin.local/agent/{agent_type}-01",
        agent_type=agent_type,
        layer=1,
    )


@pytest.fixture
def mock_bus():
    bus = MagicMock()
    bus.publish = AsyncMock()
    bus.subscribe = AsyncMock(return_value=MagicMock(unsubscribe=AsyncMock()))
    return bus


@pytest.fixture
def mock_graph():
    graph = MagicMock()
    graph.find_nodes = AsyncMock(return_value=[])
    graph.upsert_node = AsyncMock(return_value="test-goal-id")
    return graph


@pytest.fixture
def echo_agent(mock_bus, mock_graph):
    return EchoAgent(identity=make_identity(), bus=mock_bus, graph=mock_graph)


class TestOdinAgentInit:
    def test_initial_status_is_idle(self, echo_agent):
        assert echo_agent.status == AgentStatus.IDLE

    def test_identity_stored(self, echo_agent):
        assert echo_agent.identity.agent_type == "echo"
        assert echo_agent.identity.layer == 1


class TestAgentTaskHandling:
    @pytest.mark.asyncio
    async def test_echo_agent_returns_payload(self, echo_agent, mock_bus):
        task = AgentTask(type="echo.test", payload={"msg": "hello odin"})
        await echo_agent._handle_task(task.model_dump())
        # Result published to bus
        mock_bus.publish.assert_called_once()
        topic, result_data = mock_bus.publish.call_args[0]
        assert "odin.results.echo" in topic
        assert result_data["success"] is True
        assert result_data["data"]["msg"] == "hello odin"

    @pytest.mark.asyncio
    async def test_status_returns_to_idle_after_task(self, echo_agent, mock_bus):
        task = AgentTask(type="echo.test", payload={})
        await echo_agent._handle_task(task.model_dump())
        assert echo_agent.status == AgentStatus.IDLE

    @pytest.mark.asyncio
    async def test_error_handler_returns_failed_result(self, mock_bus, mock_graph):
        class CrashAgent(OdinAgent):
            async def on_task(self, task):
                raise ValueError("deliberate crash")

        agent = CrashAgent(identity=make_identity("crash"), bus=mock_bus, graph=mock_graph)
        task = AgentTask(type="crash.test", payload={})
        await agent._handle_task(task.model_dump())

        _, result_data = mock_bus.publish.call_args[0]
        assert result_data["success"] is False
        assert "deliberate crash" in result_data["error"]


class TestAgentContract:
    def test_default_contract_has_agent_type(self, echo_agent):
        contract = echo_agent.contract()
        assert contract.agent_type == "echo"
        assert contract.agent_id == echo_agent.identity.id
