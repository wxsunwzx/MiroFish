"""
GraphAgent unit tests.
Run with: cd backend && uv run pytest tests/test_graph_agent.py -v
"""
import pytest
import json
import os
import tempfile
from unittest.mock import Mock, MagicMock, patch


class TestGraphAgentTools:
    """Test GraphAgent tool definitions."""

    def _make_agent(self):
        mock_kg = Mock()
        mock_kg.get_nodes.return_value = [
            {"uuid_": "n1", "name": "Alice", "labels": ["Person"], "summary": "A researcher"}
        ]
        mock_kg.get_edges.return_value = [
            {"uuid_": "e1", "name": "KNOWS", "source_node_name": "Alice", "target_node_name": "Bob", "fact": "colleagues"}
        ]
        mock_kg.create_node.return_value = {"uuid": "n2", "name": "Bob", "entity_type": "Person"}
        mock_kg.update_node.return_value = {"uuid": "n1", "updated": True}
        mock_kg.delete_node.return_value = True
        mock_kg.create_edge.return_value = {"uuid": "e2", "edge_type": "KNOWS"}
        mock_kg.delete_edge.return_value = True
        mock_kg.search.return_value = Mock(edges=[Mock(fact="test fact")], nodes=[])

        with patch('app.services.graph_agent.get_knowledge_graph_adapter', return_value=mock_kg):
            with patch('app.services.graph_agent.LLMClient') as MockLLM:
                MockLLM.return_value = Mock()
                from app.services.graph_agent import GraphAgent
                agent = GraphAgent(graph_id="test_graph", project_dir="/tmp/test_graph_agent")
                return agent, mock_kg

    def test_has_seven_tools(self):
        agent, _ = self._make_agent()
        assert len(agent.tools) == 7

    def test_add_entity_calls_create_node(self):
        agent, mock_kg = self._make_agent()
        result = agent._execute_tool("add_entity", {"name": "Bob", "type": "Person", "description": "Engineer"})
        mock_kg.create_node.assert_called_once()
        assert "Bob" in result

    def test_update_entity_calls_update_node(self):
        agent, mock_kg = self._make_agent()
        result = agent._execute_tool("update_entity", {"id": "n1", "name": "Alice2", "description": "Senior researcher"})
        mock_kg.update_node.assert_called_once()

    def test_delete_entity_calls_delete_node(self):
        agent, mock_kg = self._make_agent()
        result = agent._execute_tool("delete_entity", {"id": "n1"})
        mock_kg.delete_node.assert_called_once_with(graph_id="test_graph", node_uuid="n1")

    def test_get_graph_summary(self):
        agent, mock_kg = self._make_agent()
        result = agent._execute_tool("get_graph_summary", {})
        mock_kg.get_nodes.assert_called()
        mock_kg.get_edges.assert_called()
        assert "Alice" in result

    def test_search_graph(self):
        agent, mock_kg = self._make_agent()
        result = agent._execute_tool("search_graph", {"query": "test"})
        mock_kg.search.assert_called()


class TestConversationPersistence:
    """Test conversation history save/load."""

    def test_save_and_load_history(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mock_kg = Mock()
            with patch('app.services.graph_agent.get_knowledge_graph_adapter', return_value=mock_kg):
                with patch('app.services.graph_agent.LLMClient') as MockLLM:
                    MockLLM.return_value = Mock()
                    from app.services.graph_agent import GraphAgent
                    agent = GraphAgent(graph_id="g1", project_dir=tmpdir)

                    # Save history
                    agent._history = [
                        {"role": "user", "content": "hello"},
                        {"role": "assistant", "content": "hi there"},
                    ]
                    agent._save_history()

                    # Load in new instance
                    agent2 = GraphAgent(graph_id="g1", project_dir=tmpdir)
                    assert len(agent2._history) == 2
                    assert agent2._history[0]["content"] == "hello"

    def test_empty_dir_loads_empty_history(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mock_kg = Mock()
            with patch('app.services.graph_agent.get_knowledge_graph_adapter', return_value=mock_kg):
                with patch('app.services.graph_agent.LLMClient') as MockLLM:
                    MockLLM.return_value = Mock()
                    from app.services.graph_agent import GraphAgent
                    agent = GraphAgent(graph_id="g1", project_dir=tmpdir)
                    assert agent._history == []
