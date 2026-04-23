# GraphRAG Build Resilience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make GraphRAG build survive transient chunk failures in local mode, increase throughput with configurable concurrency, and expose configurable batch sizing.

**Architecture:** Keep the existing build API and task lifecycle, but move robustness into the builder and local adapter. The builder aggregates skipped chunks without aborting, while the local Graphiti adapter performs bounded concurrent chunk ingestion with retry and exponential backoff.

**Tech Stack:** Flask, Python 3.11+, pytest, `concurrent.futures`, existing Graphiti/Zep adapters

---

### Task 1: Add failing builder tests

**Files:**
- Modify: `backend/tests/test_graph_builder.py`
- Test: `backend/tests/test_graph_builder.py`

- [ ] **Step 1: Write the failing test**

```python
def test_add_text_batches_skips_failed_chunks_and_continues():
    service = _make_service()
    service.kg.add_episodes_batch.side_effect = [
        [{"uuid": "ep-1"}],
        [{"uuid": None, "error": "504 Gateway Time-out"}],
        [{"uuid": "ep-3"}],
    ]

    result = service.add_text_batches("graph-1", ["a", "b", "c"], batch_size=1)

    assert result["episode_uuids"] == ["ep-1", "ep-3"]
    assert result["skipped_count"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest backend/tests/test_graph_builder.py::test_add_text_batches_skips_failed_chunks_and_continues -v`
Expected: FAIL because `add_text_batches` currently raises on any batch error and returns a list instead of a stats object.

- [ ] **Step 3: Expand tests for sleep policy and all-failed behavior**

```python
def test_add_text_batches_skips_sleep_in_local_mode():
    ...

def test_add_text_batches_raises_when_all_chunks_fail():
    ...
```

- [ ] **Step 4: Run targeted builder tests**

Run: `uv run pytest backend/tests/test_graph_builder.py -v`
Expected: FAIL for the new behavior, PASS for unchanged existing coverage.

### Task 2: Add failing adapter tests

**Files:**
- Modify: `backend/tests/test_kg_adapter.py`
- Test: `backend/tests/test_kg_adapter.py`

- [ ] **Step 1: Write the failing test**

```python
def test_graphiti_add_episodes_batch_retries_and_returns_error_entries():
    adapter = GraphitiAdapter.__new__(GraphitiAdapter)
    ...
    results = adapter.add_episodes_batch("graph-1", ["a", "b"])
    assert len(results) == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest backend/tests/test_kg_adapter.py::test_graphiti_add_episodes_batch_retries_and_returns_error_entries -v`
Expected: FAIL because current implementation is serial, non-configurable, and lacks retry behavior.

- [ ] **Step 3: Expand tests for bounded concurrency parameters**

```python
def test_graphiti_add_episodes_batch_submits_each_chunk_once_to_executor():
    ...
```

- [ ] **Step 4: Run adapter tests**

Run: `uv run pytest backend/tests/test_kg_adapter.py -v`
Expected: FAIL only in the new scenarios.

### Task 3: Implement config and builder changes

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/api/graph.py`
- Modify: `backend/app/services/graph_builder.py`
- Test: `backend/tests/test_graph_builder.py`

- [ ] **Step 1: Add config defaults**

```python
GRAPH_BUILD_BATCH_SIZE = int(os.environ.get('GRAPH_BUILD_BATCH_SIZE', '3'))
GRAPH_BUILD_MAX_RETRIES = int(os.environ.get('GRAPH_BUILD_MAX_RETRIES', '2'))
GRAPH_BUILD_RETRY_BACKOFF_SECONDS = float(os.environ.get('GRAPH_BUILD_RETRY_BACKOFF_SECONDS', '1'))
GRAPHITI_ADD_EPISODE_CONCURRENCY = int(os.environ.get('GRAPHITI_ADD_EPISODE_CONCURRENCY', '8'))
```

- [ ] **Step 2: Read batch size from request/config**

```python
batch_size = int(data.get('batch_size', Config.GRAPH_BUILD_BATCH_SIZE))
...
episode_result = builder.add_text_batches(..., batch_size=batch_size, ...)
```

- [ ] **Step 3: Return structured batch stats and warning summary**

```python
return {
    "episode_uuids": episode_uuids,
    "successful_count": len(episode_uuids),
    "skipped_count": skipped_count,
    "errors": skipped_errors,
}
```

- [ ] **Step 4: Run builder tests to verify they pass**

Run: `uv run pytest backend/tests/test_graph_builder.py -v`
Expected: PASS

### Task 4: Implement local adapter retry and concurrency

**Files:**
- Modify: `backend/app/services/kg_adapter.py`
- Test: `backend/tests/test_kg_adapter.py`

- [ ] **Step 1: Add a per-chunk helper with retries**

```python
def _add_episode_with_retry(...):
    for attempt in range(max_retries + 1):
        try:
            ...
        except Exception as exc:
            ...
```

- [ ] **Step 2: Add bounded executor-based concurrency**

```python
with ThreadPoolExecutor(max_workers=concurrency) as executor:
    futures = [...]
```

- [ ] **Step 3: Preserve result order and error entries**

```python
results[index] = future.result()
```

- [ ] **Step 4: Run adapter tests to verify they pass**

Run: `uv run pytest backend/tests/test_kg_adapter.py -v`
Expected: PASS

### Task 5: Run final focused verification

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/api/graph.py`
- Modify: `backend/app/services/graph_builder.py`
- Modify: `backend/app/services/kg_adapter.py`
- Modify: `backend/tests/test_graph_builder.py`
- Modify: `backend/tests/test_kg_adapter.py`

- [ ] **Step 1: Run focused regression suite**

Run: `uv run pytest backend/tests/test_graph_builder.py backend/tests/test_kg_adapter.py -v`
Expected: PASS

- [ ] **Step 2: Sanity-check task result fields**

Run: `uv run pytest backend/tests/test_graph_builder.py -k skipped -v`
Expected: PASS
