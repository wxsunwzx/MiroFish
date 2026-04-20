"""
GraphitiAdapter CRUD unit tests.
Run with: cd backend && uv run pytest tests/test_graphiti_crud.py -v

Tests use mocked Neo4j driver to verify Cypher queries are correct.
"""
import pytest
from unittest.mock import Mock, MagicMock, patch


def _make_adapter_with_mock_driver():
    """Create a GraphitiAdapter with mocked Neo4j sync driver."""
    with patch('app.services.kg_adapter.GraphitiAdapter.__init__', return_value=None):
        from app.services.kg_adapter import GraphitiAdapter
        adapter = GraphitiAdapter()
        adapter._sync_driver = Mock()
        adapter._graph_id_to_group = {"test_graph": "test_graph"}
        adapter._entity_types = None
        return adapter


class TestCreateNode:
    def test_creates_entity_node(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        mock_record = {"uuid": "some-uuid"}
        mock_session.run.return_value.single.return_value = mock_record
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        result = adapter.create_node(
            graph_id="test_graph",
            name="Alice",
            entity_type="Person",
            description="A researcher"
        )

        assert result is not None
        assert mock_session.run.called
        cypher = mock_session.run.call_args[0][0]
        assert "CREATE" in cypher
        assert "Entity" in cypher

    def test_returns_uuid(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        mock_record = {"uuid": "test-uuid-123"}
        mock_session.run.return_value.single.return_value = mock_record
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        result = adapter.create_node(graph_id="test_graph", name="Bob", entity_type="Person")
        assert "uuid" in result


class TestUpdateNode:
    def test_updates_node_properties(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        mock_session.run.return_value.single.return_value = {"uuid": "n1"}
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        result = adapter.update_node("test_graph", "n1", {"name": "Alice2", "summary": "Updated"})
        assert mock_session.run.called


class TestDeleteNode:
    def test_deletes_node_and_edges(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        adapter.delete_node("test_graph", "n1")
        assert mock_session.run.called
        cypher = mock_session.run.call_args[0][0]
        assert "DELETE" in cypher or "DETACH DELETE" in cypher


class TestCreateEdge:
    def test_creates_relationship(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        mock_record = {"uuid": "e1"}
        mock_session.run.return_value.single.return_value = mock_record
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        result = adapter.create_edge(
            graph_id="test_graph",
            source_node_uuid="n1",
            target_node_uuid="n2",
            edge_type="KNOWS",
            description="Alice knows Bob"
        )
        assert result is not None
        assert mock_session.run.called


class TestDeleteEdge:
    def test_deletes_edge(self):
        adapter = _make_adapter_with_mock_driver()
        mock_session = MagicMock()
        adapter._sync_driver.session.return_value.__enter__ = Mock(return_value=mock_session)
        adapter._sync_driver.session.return_value.__exit__ = Mock(return_value=False)

        adapter.delete_edge("test_graph", "e1")
        assert mock_session.run.called


class TestAbcDefaults:
    def test_base_class_has_crud_methods(self):
        """Verify base class has CRUD method signatures."""
        from app.services.kg_adapter import KnowledgeGraphAdapter
        assert hasattr(KnowledgeGraphAdapter, 'create_node')
        assert hasattr(KnowledgeGraphAdapter, 'update_node')
        assert hasattr(KnowledgeGraphAdapter, 'delete_node')
        assert hasattr(KnowledgeGraphAdapter, 'create_edge')
        assert hasattr(KnowledgeGraphAdapter, 'delete_edge')
