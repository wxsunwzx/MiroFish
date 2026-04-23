"""
Knowledge Graph Adapter Unit Tests

Tests the kg_adapter module API signatures and configuration.
Run with: uv run pytest tests/test_kg_adapter.py -v
"""
import asyncio
import threading
import pytest
from unittest.mock import Mock, patch
import os


class TestZepCloudAdapterAPI:
    """Test ZepCloudAdapter API calls match Zep Cloud SDK"""

    def test_create_graph_signature(self):
        """Test create_graph accepts graph_id and name"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.create_graph)
        params = list(sig.parameters.keys())
        assert 'self' in params
        assert 'graph_id' in params
        assert 'name' in params

    def test_add_episode_signature(self):
        """Test add_episode accepts graph_id and text"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.add_episode)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'text' in params

    def test_add_episodes_batch_signature(self):
        """Test add_episodes_batch accepts graph_id and texts"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.add_episodes_batch)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'texts' in params

    def test_set_ontology_signature(self):
        """Test set_ontology accepts graph_id and ontology"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.set_ontology)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'ontology' in params

    def test_search_signature(self):
        """Test search accepts graph_id, query and limit"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.search)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'query' in params
        assert 'limit' in params

    def test_get_nodes_signature(self):
        """Test get_nodes accepts graph_id, limit and cursor"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.get_nodes)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'limit' in params
        assert 'cursor' in params

    def test_get_edges_signature(self):
        """Test get_edges accepts graph_id, limit and cursor"""
        from app.services.kg_adapter import ZepCloudAdapter
        import inspect

        sig = inspect.signature(ZepCloudAdapter.get_edges)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'limit' in params
        assert 'cursor' in params


class TestGraphitiAdapterAPI:
    """Test GraphitiAdapter API signatures"""

    def test_create_graph_signature(self):
        """Test create_graph accepts graph_id and name"""
        from app.services.kg_adapter import GraphitiAdapter
        import inspect

        sig = inspect.signature(GraphitiAdapter.create_graph)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params

    def test_add_episode_signature(self):
        """Test add_episode accepts graph_id and text"""
        from app.services.kg_adapter import GraphitiAdapter
        import inspect

        sig = inspect.signature(GraphitiAdapter.add_episode)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'text' in params

    def test_add_episodes_batch_signature(self):
        """Test add_episodes_batch accepts graph_id and texts"""
        from app.services.kg_adapter import GraphitiAdapter
        import inspect

        sig = inspect.signature(GraphitiAdapter.add_episodes_batch)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'texts' in params

    def test_search_signature(self):
        """Test search accepts graph_id, query and limit"""
        from app.services.kg_adapter import GraphitiAdapter
        import inspect

        sig = inspect.signature(GraphitiAdapter.search)
        params = list(sig.parameters.keys())
        assert 'graph_id' in params
        assert 'query' in params
        assert 'limit' in params


class TestAdapterFactory:
    """Test adapter factory function"""

    def test_factory_returns_adapter(self):
        """Test factory returns an adapter"""
        from app.config import Config
        from app.services import kg_adapter

        kg_adapter.reset_adapter()
        with patch.object(Config, "KNOWLEDGE_GRAPH_MODE", "cloud"):
            with patch.object(kg_adapter.ZepCloudAdapter, "__init__", return_value=None):
                adapter = kg_adapter.get_knowledge_graph_adapter(force_refresh=True)

        assert isinstance(adapter, kg_adapter.ZepCloudAdapter)
        kg_adapter.reset_adapter()

    def test_cloud_mode(self):
        """Test knowledge graph mode is valid"""
        from app.config import Config

        assert Config.KNOWLEDGE_GRAPH_MODE in ['cloud', 'local']


def _make_graphiti_adapter_for_batch_tests():
    with patch('app.services.kg_adapter.GraphitiAdapter.__init__', return_value=None):
        from app.services.kg_adapter import GraphitiAdapter
        adapter = GraphitiAdapter()
        adapter._graph_id_to_group = {"graph-1": "graph-1"}
        adapter._entity_types = None
        adapter.client = Mock()
        return adapter


def test_graphiti_add_episodes_batch_retries_and_returns_error_entries():
    adapter = _make_graphiti_adapter_for_batch_tests()
    adapter.client.add_episode = Mock(return_value=Mock())
    success_result = Mock()
    success_result.episode = Mock(uuid_="ep-1")
    adapter._run_async = Mock(side_effect=[
        Exception("504 Gateway Time-out"),
        success_result,
        Exception("still failing"),
        Exception("still failing"),
        Exception("still failing"),
    ])

    with patch('app.services.kg_adapter.time.sleep', return_value=None):
        results = adapter.add_episodes_batch("graph-1", ["a", "b"], batch_size=1)

    assert len(results) == 2
    assert results[0]["uuid"] == "ep-1"
    assert results[1]["uuid"] is None
    assert "still failing" in results[1]["error"]


def test_graphiti_add_episodes_batch_submits_each_chunk_once_to_executor():
    adapter = _make_graphiti_adapter_for_batch_tests()
    adapter._add_episode_with_retry = Mock(side_effect=[
        {"uuid": "ep-1"},
        {"uuid": "ep-2"},
        {"uuid": "ep-3"},
    ])

    submitted = []

    class FakeFuture:
        def __init__(self, fn, *args, **kwargs):
            self._result = fn(*args, **kwargs)

        def result(self):
            return self._result

    class FakeExecutor:
        def __init__(self, max_workers):
            self.max_workers = max_workers

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def submit(self, fn, *args, **kwargs):
            submitted.append((fn, args, kwargs))
            return FakeFuture(fn, *args, **kwargs)

    with patch('app.services.kg_adapter.ThreadPoolExecutor', FakeExecutor):
        results = adapter.add_episodes_batch("graph-1", ["a", "b", "c"], batch_size=3)

    assert [item["uuid"] for item in results] == ["ep-1", "ep-2", "ep-3"]
    assert len(submitted) == 3


def test_graphiti_add_episodes_batch_handles_concurrent_async_calls():
    from app.services.kg_adapter import GraphitiAdapter

    adapter = _make_graphiti_adapter_for_batch_tests()
    GraphitiAdapter._event_loop = asyncio.new_event_loop()

    barrier = threading.Barrier(2)
    results = []
    errors = []

    async def fake_work(value):
        await asyncio.sleep(0.05)
        return value

    def run_in_thread(value):
        try:
            barrier.wait(timeout=1)
            results.append(adapter._run_async(fake_work(value), timeout=1))
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=run_in_thread, args=("first",)),
        threading.Thread(target=run_in_thread, args=("second",)),
    ]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["first", "second"]
    assert errors == []


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
