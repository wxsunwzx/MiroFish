from unittest.mock import Mock, patch

import pytest

from app.config import Config
from app.services.graph_builder import GraphBuilderService


def _make_service():
    service = GraphBuilderService.__new__(GraphBuilderService)
    service.kg = Mock()
    service.task_manager = Mock()
    return service


def test_add_text_batches_collects_episode_uuids():
    service = _make_service()
    service.kg.add_episodes_batch.return_value = [
        {"uuid": "ep-1"},
        {"uuid": "ep-2"},
    ]

    with patch("app.services.graph_builder.time.sleep", return_value=None):
        result = service.add_text_batches(
            graph_id="graph-1",
            chunks=["a", "b"],
            batch_size=2,
        )

    assert result["episode_uuids"] == ["ep-1", "ep-2"]
    assert result["successful_count"] == 2
    assert result["skipped_count"] == 0


def test_add_text_batches_skips_failed_chunks_and_continues():
    service = _make_service()
    service.kg.add_episodes_batch.side_effect = [
        [{"uuid": "ep-1"}],
        [{"uuid": None, "error": "504 Gateway Time-out"}],
        [{"uuid": "ep-3"}],
    ]

    with patch("app.services.graph_builder.time.sleep", return_value=None):
        result = service.add_text_batches(
            graph_id="graph-1",
            chunks=["a", "b", "c"],
            batch_size=1,
        )

    assert result["episode_uuids"] == ["ep-1", "ep-3"]
    assert result["successful_count"] == 2
    assert result["skipped_count"] == 1
    assert "504 Gateway Time-out" in result["errors"][0]


def test_add_text_batches_raises_when_all_chunks_fail():
    service = _make_service()
    service.kg.add_episodes_batch.return_value = [
        {"uuid": None, "error": "504 Gateway Time-out"},
    ]

    with patch("app.services.graph_builder.time.sleep", return_value=None):
        with pytest.raises(RuntimeError, match="全部文本块失败"):
            service.add_text_batches(
                graph_id="graph-1",
                chunks=["a"],
                batch_size=1,
            )


def test_add_text_batches_skips_sleep_in_local_mode():
    service = _make_service()
    service.kg.add_episodes_batch.return_value = [{"uuid": "ep-1"}]

    with patch.object(Config, "KNOWLEDGE_GRAPH_MODE", "local"):
        with patch("app.services.graph_builder.time.sleep") as sleep_mock:
            service.add_text_batches(
                graph_id="graph-1",
                chunks=["a"],
                batch_size=1,
            )

    sleep_mock.assert_not_called()


def test_add_text_batches_keeps_sleep_in_cloud_mode():
    service = _make_service()
    service.kg.add_episodes_batch.return_value = [{"uuid": "ep-1"}]

    with patch.object(Config, "KNOWLEDGE_GRAPH_MODE", "cloud"):
        with patch("app.services.graph_builder.time.sleep") as sleep_mock:
            service.add_text_batches(
                graph_id="graph-1",
                chunks=["a"],
                batch_size=1,
            )

    sleep_mock.assert_called_once_with(1)
