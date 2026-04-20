from unittest.mock import Mock, patch

import pytest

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
        episode_uuids = service.add_text_batches(
            graph_id="graph-1",
            chunks=["a", "b"],
            batch_size=2,
        )

    assert episode_uuids == ["ep-1", "ep-2"]


def test_add_text_batches_raises_when_batch_contains_episode_errors():
    service = _make_service()
    service.kg.add_episodes_batch.return_value = [
        {"uuid": "ep-1"},
        {"uuid": None, "error": "504 Gateway Time-out"},
    ]

    with patch("app.services.graph_builder.time.sleep", return_value=None):
        with pytest.raises(RuntimeError, match="文本块失败"):
            service.add_text_batches(
                graph_id="graph-1",
                chunks=["a", "b"],
                batch_size=2,
            )
