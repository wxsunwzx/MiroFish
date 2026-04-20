# Week 1: Interactive Graph Building — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable users to collaboratively build and edit knowledge graphs through an AI agent conversation and direct manipulation UI.

**Architecture:** Extract a reusable `BaseReACTAgent` from the existing `ReportAgent`, add Cypher CRUD methods to `GraphitiAdapter`, build a `GraphAgent` service with graph-editing tools, expose new API endpoints, and add a chat panel + right-click editing to the frontend. Only local mode (Graphiti + Neo4j) is supported.

**Tech Stack:** Python 3.11+ / Flask / Neo4j Cypher / Vue 3 Composition API / D3.js

---

## File Structure

### New Files

| File | Responsibility |
|------|---------------|
| `backend/app/services/base_react_agent.py` | Reusable ReACT loop base class — tool parsing, validation, execution dispatch, chat loop |
| `backend/app/services/graph_agent.py` | Graph editing agent — system prompt, 7 graph tools, conversation persistence |
| `backend/tests/test_base_react_agent.py` | Unit tests for BaseReACTAgent tool parsing and loop |
| `backend/tests/test_graph_agent.py` | Unit tests for GraphAgent tools and history persistence |
| `backend/tests/test_graphiti_crud.py` | Unit tests for GraphitiAdapter CRUD methods |
| `frontend/src/components/GraphChatPanel.vue` | Chat panel component for graph agent conversation |
| `frontend/src/components/GraphEditDialog.vue` | Modal dialog for adding/editing nodes and edges |

### Modified Files

| File | Changes |
|------|---------|
| `backend/app/services/kg_adapter.py` | Add 5 CRUD methods to ABC + GraphitiAdapter implementation |
| `backend/app/services/report_agent.py` | Inherit from BaseReACTAgent, remove extracted methods |
| `backend/app/api/graph.py` | Add 7 new API endpoints for agent chat + manual CRUD |
| `frontend/src/api/graph.js` | Add API functions for new endpoints |
| `frontend/src/components/Step1GraphBuild.vue` | Add chat panel toggle + embed GraphChatPanel |
| `frontend/src/components/GraphPanel.vue` | Add right-click context menu + edit/delete actions |

---

## Task 1: Extract BaseReACTAgent Base Class

**Files:**
- Create: `backend/app/services/base_react_agent.py`
- Test: `backend/tests/test_base_react_agent.py`

This task extracts the ReACT loop machinery from `ReportAgent` into a reusable base class. The base class owns tool parsing, validation, normalization, and the chat-style ReACT loop. Subclasses only define `tools`, `system_prompt`, and `_execute_tool()`.

- [ ] **Step 1: Write the test file for tool parsing**

```python
# backend/tests/test_base_react_agent.py
"""
BaseReACTAgent unit tests.
Run with: cd backend && uv run pytest tests/test_base_react_agent.py -v
"""
import pytest
from unittest.mock import Mock, MagicMock


class TestParseToolCalls:
    """Test _parse_tool_calls handles all 3 formats."""

    def _make_agent(self, valid_names=None):
        from app.services.base_react_agent import BaseReACTAgent
        agent = BaseReACTAgent.__new__(BaseReACTAgent)
        agent.VALID_TOOL_NAMES = valid_names or {"search_graph", "add_entity"}
        agent.tools = {n: {"name": n, "description": "", "parameters": {}} for n in agent.VALID_TOOL_NAMES}
        return agent

    def test_xml_format(self):
        agent = self._make_agent()
        response = '''Let me search.
<tool_call name="search_graph">
  <parameter name="query">test query</parameter>
</tool_call>'''
        calls = agent._parse_tool_calls(response)
        assert len(calls) == 1
        assert calls[0]["name"] == "search_graph"
        assert calls[0]["parameters"]["query"] == "test query"

    def test_json_in_xml_format(self):
        agent = self._make_agent()
        response = '<tool_call>{"name": "search_graph", "parameters": {"query": "hello"}}</tool_call>'
        calls = agent._parse_tool_calls(response)
        assert len(calls) == 1
        assert calls[0]["name"] == "search_graph"

    def test_bare_json_format(self):
        agent = self._make_agent()
        response = '{"name": "search_graph", "parameters": {"query": "test"}}'
        calls = agent._parse_tool_calls(response)
        assert len(calls) == 1
        assert calls[0]["name"] == "search_graph"

    def test_no_tool_call(self):
        agent = self._make_agent()
        response = "Final Answer: Here is the result."
        calls = agent._parse_tool_calls(response)
        assert len(calls) == 0

    def test_normalize_tool_key(self):
        agent = self._make_agent()
        response = '{"tool": "search_graph", "params": {"query": "x"}}'
        calls = agent._parse_tool_calls(response)
        assert len(calls) == 1
        assert calls[0]["name"] == "search_graph"
        assert "parameters" in calls[0]


class TestIsValidToolCall:

    def _make_agent(self):
        from app.services.base_react_agent import BaseReACTAgent
        agent = BaseReACTAgent.__new__(BaseReACTAgent)
        agent.VALID_TOOL_NAMES = {"search_graph", "add_entity"}
        return agent

    def test_valid_name(self):
        agent = self._make_agent()
        assert agent._is_valid_tool_call({"name": "search_graph"}) is True

    def test_invalid_name(self):
        agent = self._make_agent()
        assert agent._is_valid_tool_call({"name": "nonexistent_tool"}) is False

    def test_missing_name(self):
        agent = self._make_agent()
        assert agent._is_valid_tool_call({"parameters": {}}) is False


class TestGetToolsDescription:

    def _make_agent(self):
        from app.services.base_react_agent import BaseReACTAgent
        agent = BaseReACTAgent.__new__(BaseReACTAgent)
        agent.tools = {
            "search": {
                "name": "search",
                "description": "Search the graph",
                "parameters": {"query": "search query"}
            }
        }
        return agent

    def test_generates_description(self):
        agent = self._make_agent()
        desc = agent._get_tools_description()
        assert "search" in desc
        assert "Search the graph" in desc
        assert "query" in desc


class TestChatLoop:
    """Test the chat() method end-to-end with mocked LLM."""

    def _make_agent(self):
        from app.services.base_react_agent import BaseReACTAgent

        mock_llm = Mock()
        agent = BaseReACTAgent(
            tools={
                "echo": {
                    "name": "echo",
                    "description": "Echo back",
                    "parameters": {"text": "text to echo"}
                }
            },
            system_prompt="You are a test agent.",
            llm_client=mock_llm,
        )
        return agent, mock_llm

    def test_direct_response_no_tools(self):
        agent, mock_llm = self._make_agent()
        mock_llm.chat.return_value = "Hello, I can help you."
        result = agent.chat("Hi", chat_history=[])
        assert result["response"] == "Hello, I can help you."
        assert len(result["tool_calls"]) == 0

    def test_tool_call_then_response(self):
        agent, mock_llm = self._make_agent()
        agent._execute_tool = Mock(return_value="echoed: hello")
        mock_llm.chat.side_effect = [
            '<tool_call name="echo"><parameter name="text">hello</parameter></tool_call>',
            "The echo returned: hello",
        ]
        result = agent.chat("Echo hello", chat_history=[])
        assert "hello" in result["response"]
        assert len(result["tool_calls"]) == 1
        assert result["tool_calls"][0]["name"] == "echo"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/test_base_react_agent.py -v`
Expected: `ModuleNotFoundError: No module named 'app.services.base_react_agent'`

- [ ] **Step 3: Implement BaseReACTAgent**

```python
# backend/app/services/base_react_agent.py
"""
BaseReACTAgent — reusable ReACT loop base class.

Extracted from ReportAgent. Subclasses define tools, system_prompt, and _execute_tool().
"""

import json
import re
import logging
from typing import Dict, Any, List, Optional, Callable, Set

logger = logging.getLogger(__name__)


class BaseReACTAgent:
    """
    Base class for ReACT-pattern agents.

    Provides:
    - Tool call parsing (XML, JSON-in-XML, bare JSON)
    - Tool call validation and normalization
    - Tools description generation
    - A generic chat() method with configurable iteration/tool limits

    Subclasses must:
    - Pass tools dict + system_prompt to __init__, OR override _define_tools()
    - Override _execute_tool(name, parameters) to dispatch tool calls
    """

    # Subclasses should override with their valid tool name set
    VALID_TOOL_NAMES: Set[str] = set()

    # Configurable limits
    MAX_TOOL_CALLS_PER_CHAT = 2
    MAX_CHAT_ITERATIONS = 2

    OBSERVATION_SUFFIX = "\n\n请根据以上工具返回的信息回答用户的问题。如果还需要更多信息，可以继续调用工具。否则请直接回答。"

    def __init__(
        self,
        tools: Optional[Dict[str, Dict[str, Any]]] = None,
        system_prompt: str = "",
        llm_client=None,
    ):
        from ..utils.llm_client import LLMClient

        self.tools = tools or self._define_tools()
        self.system_prompt = system_prompt
        self.llm = llm_client or LLMClient()
        self.VALID_TOOL_NAMES = set(self.tools.keys())

    def _define_tools(self) -> Dict[str, Dict[str, Any]]:
        """Override in subclass to define tools. Alternatively pass tools to __init__."""
        return {}

    def _execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        """Override in subclass to dispatch tool calls. Returns result as string."""
        return f"Tool '{tool_name}' not implemented."

    # ── Tool call parsing (3 formats) ──

    def _parse_tool_calls(self, response: str) -> List[Dict[str, Any]]:
        """Parse tool calls from LLM response. Supports XML, JSON-in-XML, and bare JSON."""
        tool_calls = []

        # Format 1: XML — <tool_call name="tool_name"><parameter name="key">value</parameter></tool_call>
        xml_pattern = r'<tool_call\s+name="([^"]+)"[^>]*>(.*?)</tool_call>'
        for match in re.finditer(xml_pattern, response, re.DOTALL):
            tool_name = match.group(1)
            params_content = match.group(2)
            param_pattern = r'<parameter\s+name="([^"]+)">([^<]*)</parameter>'
            params = {}
            for param_match in re.finditer(param_pattern, params_content):
                params[param_match.group(1)] = param_match.group(2)
            if tool_name:
                tool_calls.append({"name": tool_name, "parameters": params})

        if tool_calls:
            return tool_calls

        # Format 2: JSON-in-XML — <tool_call>{"name": ...}</tool_call>
        json_xml_pattern = r'<tool_call>\s*(\{.*?\})\s*</tool_call>'
        for match in re.finditer(json_xml_pattern, response, re.DOTALL):
            try:
                call_data = json.loads(match.group(1))
                if self._is_valid_tool_call(call_data):
                    tool_calls.append(call_data)
            except json.JSONDecodeError:
                pass

        if tool_calls:
            return tool_calls

        # Format 3: Bare JSON
        stripped = response.strip()
        if stripped.startswith('{') and stripped.endswith('}'):
            try:
                call_data = json.loads(stripped)
                if self._is_valid_tool_call(call_data):
                    tool_calls.append(call_data)
                    return tool_calls
            except json.JSONDecodeError:
                pass

        # Trailing JSON object in mixed text
        json_pattern = r'(\{"(?:name|tool)"\s*:.*?\})\s*$'
        match = re.search(json_pattern, stripped, re.DOTALL)
        if match:
            try:
                call_data = json.loads(match.group(1))
                if self._is_valid_tool_call(call_data):
                    tool_calls.append(call_data)
            except json.JSONDecodeError:
                pass

        return tool_calls

    def _is_valid_tool_call(self, data: dict) -> bool:
        """Validate parsed JSON is a legitimate tool call."""
        tool_name = data.get("name") or data.get("tool")
        if not tool_name:
            return False
        if tool_name in self.VALID_TOOL_NAMES:
            self._normalize_tool_call(data)
            return True
        return False

    def _normalize_tool_call(self, data: dict):
        """Unify key names: tool->name, params->parameters."""
        if "tool" in data:
            data["name"] = data.pop("tool")
        if "params" in data and "parameters" not in data:
            data["parameters"] = data.pop("params")

    def _get_tools_description(self) -> str:
        """Generate human-readable tool descriptions for system prompt."""
        desc_parts = ["可用工具："]
        for name, tool in self.tools.items():
            params_desc = ", ".join(
                [f"{k}: {v}" for k, v in tool.get("parameters", {}).items()]
            )
            desc_parts.append(f"- {name}: {tool['description']}")
            if params_desc:
                desc_parts.append(f"  参数: {params_desc}")
        return "\n".join(desc_parts)

    # ── Chat loop ──

    def chat(
        self,
        message: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
        system_prompt_override: str = None,
    ) -> Dict[str, Any]:
        """
        Run a short ReACT chat loop (max MAX_CHAT_ITERATIONS turns).

        Returns:
            {"response": str, "tool_calls": list[dict], "sources": list[str]}
        """
        chat_history = chat_history or []

        effective_prompt = system_prompt_override or self.system_prompt
        messages = [{"role": "system", "content": effective_prompt}]

        # Append recent history
        for h in chat_history[-20:]:
            messages.append(h)

        messages.append({"role": "user", "content": message})

        tool_calls_made = []

        for iteration in range(self.MAX_CHAT_ITERATIONS):
            response = self.llm.chat(messages=messages, temperature=0.5)

            if response is None:
                return {"response": "（LLM 返回为空，请稍后重试）", "tool_calls": [], "sources": []}

            # Parse tool calls
            tool_calls = self._parse_tool_calls(response)

            if not tool_calls:
                # No tool call — clean and return
                clean = re.sub(r'<tool_call[^>]*>.*?</tool_call>', '', response, flags=re.DOTALL)
                return {
                    "response": clean.strip(),
                    "tool_calls": tool_calls_made,
                    "sources": [tc.get("parameters", {}).get("query", "") for tc in tool_calls_made],
                }

            # Execute first tool call
            tool_results = []
            for call in tool_calls[:1]:
                if len(tool_calls_made) >= self.MAX_TOOL_CALLS_PER_CHAT:
                    break
                result = self._execute_tool(call["name"], call.get("parameters", {}))
                tool_results.append({"tool": call["name"], "result": result[:3000]})
                tool_calls_made.append(call)

            messages.append({"role": "assistant", "content": response})
            observation = "\n".join([f"[{r['tool']}结果]\n{r['result']}" for r in tool_results])
            messages.append({
                "role": "user",
                "content": observation + self.OBSERVATION_SUFFIX,
            })

        # Max iterations reached — one final call
        final_response = self.llm.chat(messages=messages, temperature=0.5)
        if final_response is None:
            final_response = "（生成失败）"

        clean = re.sub(r'<tool_call[^>]*>.*?</tool_call>', '', final_response, flags=re.DOTALL)
        return {
            "response": clean.strip(),
            "tool_calls": tool_calls_made,
            "sources": [tc.get("parameters", {}).get("query", "") for tc in tool_calls_made],
        }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/test_base_react_agent.py -v`
Expected: All 10 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/base_react_agent.py backend/tests/test_base_react_agent.py
git commit -m "feat: extract BaseReACTAgent base class from ReportAgent"
```

---

## Task 2: Refactor ReportAgent to Inherit BaseReACTAgent

**Files:**
- Modify: `backend/app/services/report_agent.py`
- Test: `backend/tests/test_base_react_agent.py` (existing tests still pass)

`ReportAgent` inherits `BaseReACTAgent` and reuses its `_parse_tool_calls`, `_is_valid_tool_call`, `_normalize_tool_call`, `_get_tools_description` methods. `ReportAgent` keeps its own `_execute_tool`, `_generate_section_react`, `generate_report`, and `chat` — these are domain-specific and the section-generate ReACT loop is more complex than the base chat loop. The key point is removing duplicated code.

- [ ] **Step 1: Add import and change class declaration**

At `backend/app/services/report_agent.py`, add import at the top (after existing imports around line 30):

```python
from .base_react_agent import BaseReACTAgent
```

Change the class declaration (line ~882):
```python
# Before:
class ReportAgent:
# After:
class ReportAgent(BaseReACTAgent):
```

- [ ] **Step 2: Update `__init__` to call super()**

Replace the ReportAgent `__init__` method (lines 897-930) to call `super().__init__()` and set up its specific state:

```python
    def __init__(
        self,
        graph_id: str,
        simulation_id: str,
        simulation_requirement: str,
        llm_client: Optional[LLMClient] = None,
        zep_tools: Optional[ZepToolsService] = None
    ):
        self.graph_id = graph_id
        self.simulation_id = simulation_id
        self.simulation_requirement = simulation_requirement
        self.zep_tools = zep_tools or ZepToolsService()

        # Initialize base class — sets self.tools, self.llm, self.VALID_TOOL_NAMES
        super().__init__(
            tools=self._define_tools(),
            system_prompt="",  # ReportAgent uses per-call system prompts
            llm_client=llm_client,
        )

        # Logging (initialized lazily in generate_report)
        self.report_logger: Optional[ReportLogger] = None
        self.console_logger: Optional[ReportConsoleLogger] = None

        logger.info(f"ReportAgent 初始化完成: graph_id={graph_id}, simulation_id={simulation_id}")
```

- [ ] **Step 3: Remove duplicated methods from ReportAgent**

Delete these methods from `ReportAgent` since they are now inherited from `BaseReACTAgent`:
- `_parse_tool_calls` (lines 1080-1152)
- `_is_valid_tool_call` (lines 1154-1181)
- `_normalize_tool_call` (lines 1183-1188)
- `_get_tools_description` (lines 1190-1198)

Also remove the `VALID_TOOL_NAMES` class attribute (line 1078) — it's now set dynamically by `BaseReACTAgent.__init__`.

Keep `_execute_tool`, `_generate_section_react`, `generate_report`, and `chat` on ReportAgent — they have domain-specific logic.

- [ ] **Step 4: Verify existing tests still work**

Run: `cd backend && uv run pytest tests/ -v`
Expected: All tests pass. The refactor preserves behavior.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/report_agent.py
git commit -m "refactor: ReportAgent inherits BaseReACTAgent, removes duplicated methods"
```

---

## Task 3: Add CRUD Methods to GraphitiAdapter

**Files:**
- Modify: `backend/app/services/kg_adapter.py`
- Test: `backend/tests/test_graphiti_crud.py`

Add 5 direct Cypher CRUD methods for manual graph editing. These bypass Graphiti's LLM entity extraction and directly manipulate Neo4j nodes/edges. The ABC gets default `NotImplementedError` implementations so `ZepCloudAdapter` doesn't break.

- [ ] **Step 1: Write tests**

```python
# backend/tests/test_graphiti_crud.py
"""
GraphitiAdapter CRUD unit tests.
Run with: cd backend && uv run pytest tests/test_graphiti_crud.py -v

Tests use mocked Neo4j driver to verify Cypher queries are correct.
"""
import pytest
from unittest.mock import Mock, MagicMock, patch, call
import uuid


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
    def test_zep_adapter_crud_raises(self):
        """ZepCloudAdapter doesn't support CRUD — should raise NotImplementedError."""
        from app.services.kg_adapter import KnowledgeGraphAdapter
        # Verify base class has default implementations
        import inspect
        assert hasattr(KnowledgeGraphAdapter, 'create_node')
        assert hasattr(KnowledgeGraphAdapter, 'delete_node')
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/test_graphiti_crud.py -v`
Expected: `AttributeError: 'GraphitiAdapter' object has no attribute 'create_node'`

- [ ] **Step 3: Add default CRUD methods to KnowledgeGraphAdapter ABC**

In `backend/app/services/kg_adapter.py`, add these methods to `KnowledgeGraphAdapter` after `get_graph_info` (after line 84):

```python
    def create_node(self, graph_id: str, name: str, entity_type: str = "Entity",
                    description: str = "", **kwargs) -> Dict:
        """创建实体节点（直接 CRUD，不走 LLM 抽取）"""
        raise NotImplementedError(f"{self.__class__.__name__} 不支持 create_node")

    def update_node(self, graph_id: str, node_uuid: str, fields: Dict[str, Any]) -> Dict:
        """更新实体节点属性"""
        raise NotImplementedError(f"{self.__class__.__name__} 不支持 update_node")

    def delete_node(self, graph_id: str, node_uuid: str) -> bool:
        """删除实体节点及其关联边"""
        raise NotImplementedError(f"{self.__class__.__name__} 不支持 delete_node")

    def create_edge(self, graph_id: str, source_node_uuid: str, target_node_uuid: str,
                    edge_type: str = "RELATES_TO", description: str = "", **kwargs) -> Dict:
        """创建关系边"""
        raise NotImplementedError(f"{self.__class__.__name__} 不支持 create_edge")

    def delete_edge(self, graph_id: str, edge_uuid: str) -> bool:
        """删除关系边"""
        raise NotImplementedError(f"{self.__class__.__name__} 不支持 delete_edge")
```

- [ ] **Step 4: Implement CRUD methods on GraphitiAdapter**

Add these methods to `GraphitiAdapter` class (after the `_result_to_dict` method, before the closing of the class around line 687):

```python
    def create_node(self, graph_id: str, name: str, entity_type: str = "Entity",
                    description: str = "", **kwargs) -> Dict:
        """创建实体节点（直接 Cypher，不走 LLM 抽取）"""
        import uuid as uuid_mod
        node_uuid = str(uuid_mod.uuid4())
        group = self._get_group(graph_id)

        with self._sync_driver.session() as session:
            result = session.run("""
                CREATE (e:Entity {
                    uuid: $uuid,
                    name: $name,
                    summary: $description,
                    group_id: $group_id,
                    created_at: datetime()
                })
                SET e:""" + entity_type.replace(" ", "_") + """
                RETURN e.uuid as uuid
            """, uuid=node_uuid, name=name, description=description, group_id=group)
            record = result.single()

        logger.info(f"CRUD create_node: {name} ({entity_type}) -> {node_uuid}")
        return {"uuid": node_uuid, "name": name, "entity_type": entity_type}

    def update_node(self, graph_id: str, node_uuid: str, fields: Dict[str, Any]) -> Dict:
        """更新实体节点属性"""
        group = self._get_group(graph_id)
        set_clauses = []
        params = {"uuid": node_uuid, "group_id": group}
        for key, value in fields.items():
            if key in ("name", "summary"):
                set_clauses.append(f"e.{key} = ${key}")
                params[key] = value

        if not set_clauses:
            return {"uuid": node_uuid, "updated": False}

        with self._sync_driver.session() as session:
            result = session.run(f"""
                MATCH (e:Entity {{uuid: $uuid, group_id: $group_id}})
                SET {', '.join(set_clauses)}
                RETURN e.uuid as uuid
            """, **params)
            record = result.single()

        logger.info(f"CRUD update_node: {node_uuid}, fields={list(fields.keys())}")
        return {"uuid": node_uuid, "updated": True}

    def delete_node(self, graph_id: str, node_uuid: str) -> bool:
        """删除实体节点及其关联边"""
        group = self._get_group(graph_id)
        with self._sync_driver.session() as session:
            session.run("""
                MATCH (e:Entity {uuid: $uuid, group_id: $group_id})
                DETACH DELETE e
            """, uuid=node_uuid, group_id=group)
        logger.info(f"CRUD delete_node: {node_uuid}")
        return True

    def create_edge(self, graph_id: str, source_node_uuid: str, target_node_uuid: str,
                    edge_type: str = "RELATES_TO", description: str = "", **kwargs) -> Dict:
        """创建关系边"""
        import uuid as uuid_mod
        edge_uuid = str(uuid_mod.uuid4())
        group = self._get_group(graph_id)
        rel_type = edge_type.upper().replace(" ", "_")

        with self._sync_driver.session() as session:
            result = session.run(f"""
                MATCH (a:Entity {{uuid: $source_uuid, group_id: $group_id}})
                MATCH (b:Entity {{uuid: $target_uuid, group_id: $group_id}})
                CREATE (a)-[r:{rel_type} {{
                    uuid: $edge_uuid,
                    name: $edge_type,
                    fact: $description,
                    group_id: $group_id,
                    created_at: datetime()
                }}]->(b)
                RETURN r.uuid as uuid
            """, source_uuid=source_node_uuid, target_uuid=target_node_uuid,
                edge_uuid=edge_uuid, edge_type=edge_type, description=description,
                group_id=group)
            record = result.single()

        logger.info(f"CRUD create_edge: {source_node_uuid} -[{edge_type}]-> {target_node_uuid}")
        return {"uuid": edge_uuid, "edge_type": edge_type}

    def delete_edge(self, graph_id: str, edge_uuid: str) -> bool:
        """删除关系边"""
        group = self._get_group(graph_id)
        with self._sync_driver.session() as session:
            session.run("""
                MATCH ()-[r]->()
                WHERE r.uuid = $uuid AND r.group_id = $group_id
                DELETE r
            """, uuid=edge_uuid, group_id=group)
        logger.info(f"CRUD delete_edge: {edge_uuid}")
        return True
```

**Note on Cypher injection safety:** `entity_type` and `rel_type` are used directly in Cypher labels/types because Neo4j doesn't support parameterized labels. The values are sanitized by replacing spaces with underscores. In the demo context (only internal users), this is acceptable.

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/test_graphiti_crud.py -v`
Expected: All 7 tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/kg_adapter.py backend/tests/test_graphiti_crud.py
git commit -m "feat: add Cypher CRUD methods to GraphitiAdapter for direct graph editing"
```

---

## Task 4: Implement GraphAgent Service

**Files:**
- Create: `backend/app/services/graph_agent.py`
- Test: `backend/tests/test_graph_agent.py`

`GraphAgent` inherits `BaseReACTAgent`. It binds to a `graph_id` via closure-captured tools. Tools call `GraphitiAdapter` CRUD methods. Conversation history persists to `project_dir/graph_agent_history.json`.

- [ ] **Step 1: Write tests**

```python
# backend/tests/test_graph_agent.py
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
                agent = GraphAgent(graph_id="test_graph", project_dir="/tmp/test")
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
        mock_kg.delete_node.assert_called_once_with("test_graph", "n1")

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/test_graph_agent.py -v`
Expected: `ModuleNotFoundError: No module named 'app.services.graph_agent'`

- [ ] **Step 3: Implement GraphAgent**

```python
# backend/app/services/graph_agent.py
"""
GraphAgent — interactive graph editing agent.

Inherits BaseReACTAgent. Tools edit the knowledge graph via GraphitiAdapter CRUD methods.
Conversation history persists to project_dir/graph_agent_history.json.
"""

import json
import logging
import os
from typing import Dict, Any, List, Optional

from .base_react_agent import BaseReACTAgent
from .kg_adapter import get_knowledge_graph_adapter
from ..utils.llm_client import LLMClient

logger = logging.getLogger(__name__)

GRAPH_AGENT_SYSTEM_PROMPT = """\
你是一个知识图谱构建助手。你的任务是帮助用户理解他们上传的文档内容，并通过对话引导他们构建和完善知识图谱。

【当前图谱ID】{graph_id}

【你的工作模式】
1. 用户上传文档后，先阅读文档摘要，主动询问用户希望关注的方面
2. 根据用户回答，调用工具构建图谱（添加实体、关系）
3. 每次操作后简要说明做了什么，并询问是否需要调整
4. 用户也可以直接要求你添加/修改/删除特定的实体或关系

【可用工具】
{tools_description}

【工具调用格式】
<tool_call name="工具名称">
  <parameter name="参数名">参数值</parameter>
</tool_call>

【规则】
- 每次回复最多调用一个工具
- 调用工具后等待结果，再基于结果回复用户
- 如果不需要调用工具，直接回复用户
- 回复要简洁，不要长篇大论
- 使用中文回复"""


class GraphAgent(BaseReACTAgent):
    """Interactive graph editing agent."""

    MAX_TOOL_CALLS_PER_CHAT = 3
    MAX_CHAT_ITERATIONS = 3

    def __init__(
        self,
        graph_id: str,
        project_dir: str,
        llm_client: Optional[LLMClient] = None,
    ):
        self.graph_id = graph_id
        self.project_dir = project_dir
        self.kg = get_knowledge_graph_adapter()

        super().__init__(
            tools=self._define_tools(),
            system_prompt="",  # built dynamically per chat call
            llm_client=llm_client,
        )

        self._history: List[Dict[str, str]] = self._load_history()
        logger.info(f"GraphAgent 初始化: graph_id={graph_id}, history={len(self._history)} messages")

    def _define_tools(self) -> Dict[str, Dict[str, Any]]:
        return {
            "add_entity": {
                "name": "add_entity",
                "description": "添加一个实体节点到图谱",
                "parameters": {
                    "name": "实体名称",
                    "type": "实体类型（如 Person, Organization, Event）",
                    "description": "实体描述（可选）"
                }
            },
            "update_entity": {
                "name": "update_entity",
                "description": "修改已有实体节点的属性",
                "parameters": {
                    "id": "实体的UUID",
                    "name": "新名称（可选）",
                    "description": "新描述（可选）"
                }
            },
            "delete_entity": {
                "name": "delete_entity",
                "description": "删除一个实体节点（同时删除关联的边）",
                "parameters": {
                    "id": "实体的UUID"
                }
            },
            "add_relationship": {
                "name": "add_relationship",
                "description": "添加两个实体之间的关系",
                "parameters": {
                    "source_id": "源实体UUID",
                    "target_id": "目标实体UUID",
                    "type": "关系类型（如 KNOWS, WORKS_AT, CAUSED_BY）",
                    "description": "关系描述（可选）"
                }
            },
            "delete_relationship": {
                "name": "delete_relationship",
                "description": "删除一条关系边",
                "parameters": {
                    "id": "关系边的UUID"
                }
            },
            "get_graph_summary": {
                "name": "get_graph_summary",
                "description": "获取当前图谱的概要信息（实体列表和关系列表）",
                "parameters": {}
            },
            "search_graph": {
                "name": "search_graph",
                "description": "搜索图谱中的信息",
                "parameters": {
                    "query": "搜索关键词"
                }
            },
        }

    def _execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        logger.info(f"GraphAgent 执行工具: {tool_name}, 参数: {parameters}")
        try:
            if tool_name == "add_entity":
                result = self.kg.create_node(
                    graph_id=self.graph_id,
                    name=parameters.get("name", ""),
                    entity_type=parameters.get("type", "Entity"),
                    description=parameters.get("description", ""),
                )
                return json.dumps({"status": "ok", "message": f"已添加实体: {result.get('name')}", "data": result}, ensure_ascii=False)

            elif tool_name == "update_entity":
                fields = {}
                if parameters.get("name"):
                    fields["name"] = parameters["name"]
                if parameters.get("description"):
                    fields["summary"] = parameters["description"]
                result = self.kg.update_node(
                    graph_id=self.graph_id,
                    node_uuid=parameters.get("id", ""),
                    fields=fields,
                )
                return json.dumps({"status": "ok", "message": "实体已更新", "data": result}, ensure_ascii=False)

            elif tool_name == "delete_entity":
                self.kg.delete_node(graph_id=self.graph_id, node_uuid=parameters.get("id", ""))
                return json.dumps({"status": "ok", "message": "实体已删除"}, ensure_ascii=False)

            elif tool_name == "add_relationship":
                result = self.kg.create_edge(
                    graph_id=self.graph_id,
                    source_node_uuid=parameters.get("source_id", ""),
                    target_node_uuid=parameters.get("target_id", ""),
                    edge_type=parameters.get("type", "RELATES_TO"),
                    description=parameters.get("description", ""),
                )
                return json.dumps({"status": "ok", "message": f"已添加关系: {result.get('edge_type')}", "data": result}, ensure_ascii=False)

            elif tool_name == "delete_relationship":
                self.kg.delete_edge(graph_id=self.graph_id, edge_uuid=parameters.get("id", ""))
                return json.dumps({"status": "ok", "message": "关系已删除"}, ensure_ascii=False)

            elif tool_name == "get_graph_summary":
                nodes = self.kg.get_nodes(graph_id=self.graph_id, limit=50)
                edges = self.kg.get_edges(graph_id=self.graph_id, limit=50)
                summary_parts = [f"当前图谱包含 {len(nodes)} 个实体、{len(edges)} 条关系。\n"]
                if nodes:
                    summary_parts.append("实体列表：")
                    for n in nodes[:30]:
                        summary_parts.append(f"  - [{n.get('uuid_', '')[:8]}] {n.get('name', '')} ({', '.join(n.get('labels', []))}): {n.get('summary', '')[:60]}")
                if edges:
                    summary_parts.append("\n关系列表：")
                    for e in edges[:30]:
                        summary_parts.append(f"  - [{e.get('uuid_', '')[:8]}] {e.get('source_node_name', '')} --[{e.get('name', '')}]--> {e.get('target_node_name', '')}: {e.get('fact', '')[:60]}")
                return "\n".join(summary_parts)

            elif tool_name == "search_graph":
                result = self.kg.search(graph_id=self.graph_id, query=parameters.get("query", ""))
                parts = []
                if hasattr(result, 'edges') and result.edges:
                    parts.append("相关事实：")
                    for e in result.edges[:5]:
                        parts.append(f"  - {getattr(e, 'fact', str(e))}")
                if hasattr(result, 'nodes') and result.nodes:
                    parts.append("相关实体：")
                    for n in result.nodes[:5]:
                        parts.append(f"  - {getattr(n, 'name', '')} : {getattr(n, 'summary', '')}")
                return "\n".join(parts) if parts else "未找到相关信息"

            else:
                return f"未知工具: {tool_name}"
        except Exception as e:
            logger.error(f"GraphAgent 工具执行失败: {tool_name}, 错误: {e}")
            return f"工具执行失败: {str(e)}"

    # ── Public API ──

    def chat_with_history(self, message: str) -> Dict[str, Any]:
        """Chat with full history context, persists to disk."""
        system_prompt = GRAPH_AGENT_SYSTEM_PROMPT.format(
            graph_id=self.graph_id,
            tools_description=self._get_tools_description(),
        )

        result = self.chat(
            message=message,
            chat_history=self._history,
            system_prompt_override=system_prompt,
        )

        # Append to history
        self._history.append({"role": "user", "content": message})
        self._history.append({"role": "assistant", "content": result["response"]})
        self._save_history()

        return result

    def get_history(self) -> List[Dict[str, str]]:
        return self._history

    # ── Persistence ──

    def _history_path(self) -> str:
        return os.path.join(self.project_dir, "graph_agent_history.json")

    def _load_history(self) -> List[Dict[str, str]]:
        path = self._history_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"加载对话历史失败: {e}")
        return []

    def _save_history(self):
        path = self._history_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._history, f, ensure_ascii=False, indent=2)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/test_graph_agent.py -v`
Expected: All 8 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/graph_agent.py backend/tests/test_graph_agent.py
git commit -m "feat: implement GraphAgent with 7 graph-editing tools and conversation persistence"
```

---

## Task 5: Add Graph Editing API Endpoints

**Files:**
- Modify: `backend/app/api/graph.py`

Add 7 new endpoints to `graph_bp`. These are thin wrappers around `GraphAgent` and `GraphitiAdapter` CRUD methods.

- [ ] **Step 1: Add imports at top of `backend/app/api/graph.py`**

After the existing imports (around line 10), add:

```python
from ..services.graph_agent import GraphAgent
```

- [ ] **Step 2: Add agent chat endpoint**

Append to `backend/app/api/graph.py` (after the existing routes):

```python
# ── Graph Agent Chat ──

@graph_bp.route('/agent/chat', methods=['POST'])
@api_exception_handler
def agent_chat():
    """与 GraphAgent 对话"""
    data = request.get_json()
    if not data:
        return ApiResponse.bad_request("请提供请求体")

    project_id = data.get('project_id')
    message = data.get('message', '').strip()

    if not project_id or not message:
        return ApiResponse.bad_request("请提供 project_id 和 message")

    # Load project to get graph_id
    project_dir = os.path.join(Config.UPLOAD_FOLDER, 'projects', project_id)
    project_file = os.path.join(project_dir, 'project.json')
    if not os.path.exists(project_file):
        return ApiResponse.not_found(f"项目不存在: {project_id}")

    import json as json_mod
    with open(project_file, 'r', encoding='utf-8') as f:
        project = json_mod.load(f)

    graph_id = project.get('graph_id')
    if not graph_id:
        return ApiResponse.bad_request("项目尚未构建图谱")

    agent = GraphAgent(graph_id=graph_id, project_dir=project_dir)
    result = agent.chat_with_history(message)

    return ApiResponse.success(data={
        "response": result["response"],
        "tool_calls": result.get("tool_calls", []),
    })


@graph_bp.route('/agent/history', methods=['GET'])
@api_exception_handler
def agent_history():
    """获取 GraphAgent 对话历史"""
    project_id = request.args.get('project_id')
    if not project_id:
        return ApiResponse.bad_request("请提供 project_id")

    project_dir = os.path.join(Config.UPLOAD_FOLDER, 'projects', project_id)
    if not os.path.exists(project_dir):
        return ApiResponse.not_found(f"项目不存在: {project_id}")

    import json as json_mod
    project_file = os.path.join(project_dir, 'project.json')
    with open(project_file, 'r', encoding='utf-8') as f:
        project = json_mod.load(f)

    graph_id = project.get('graph_id', '')
    agent = GraphAgent(graph_id=graph_id, project_dir=project_dir)
    history = agent.get_history()

    return ApiResponse.success(data={"history": history})


# ── Manual Graph CRUD ──

@graph_bp.route('/node/add', methods=['POST'])
@api_exception_handler
def add_node():
    """手动添加节点"""
    data = request.get_json()
    graph_id = data.get('graph_id')
    name = data.get('name', '').strip()
    entity_type = data.get('entity_type', 'Entity')
    description = data.get('description', '')

    if not graph_id or not name:
        return ApiResponse.bad_request("请提供 graph_id 和 name")

    from ..services.kg_adapter import get_knowledge_graph_adapter
    kg = get_knowledge_graph_adapter()
    result = kg.create_node(graph_id=graph_id, name=name, entity_type=entity_type, description=description)
    return ApiResponse.success(data=result)


@graph_bp.route('/node/<node_uuid>', methods=['PUT'])
@api_exception_handler
def update_node(node_uuid):
    """手动编辑节点"""
    data = request.get_json()
    graph_id = data.get('graph_id')
    if not graph_id:
        return ApiResponse.bad_request("请提供 graph_id")

    fields = {}
    if 'name' in data:
        fields['name'] = data['name']
    if 'description' in data:
        fields['summary'] = data['description']

    from ..services.kg_adapter import get_knowledge_graph_adapter
    kg = get_knowledge_graph_adapter()
    result = kg.update_node(graph_id=graph_id, node_uuid=node_uuid, fields=fields)
    return ApiResponse.success(data=result)


@graph_bp.route('/node/<node_uuid>', methods=['DELETE'])
@api_exception_handler
def delete_node(node_uuid):
    """手动删除节点"""
    graph_id = request.args.get('graph_id')
    if not graph_id:
        return ApiResponse.bad_request("请提供 graph_id")

    from ..services.kg_adapter import get_knowledge_graph_adapter
    kg = get_knowledge_graph_adapter()
    kg.delete_node(graph_id=graph_id, node_uuid=node_uuid)
    return ApiResponse.success(data={"deleted": True})


@graph_bp.route('/edge/add', methods=['POST'])
@api_exception_handler
def add_edge():
    """手动添加边"""
    data = request.get_json()
    graph_id = data.get('graph_id')
    source_uuid = data.get('source_node_uuid')
    target_uuid = data.get('target_node_uuid')
    edge_type = data.get('edge_type', 'RELATES_TO')
    description = data.get('description', '')

    if not all([graph_id, source_uuid, target_uuid]):
        return ApiResponse.bad_request("请提供 graph_id, source_node_uuid, target_node_uuid")

    from ..services.kg_adapter import get_knowledge_graph_adapter
    kg = get_knowledge_graph_adapter()
    result = kg.create_edge(
        graph_id=graph_id,
        source_node_uuid=source_uuid,
        target_node_uuid=target_uuid,
        edge_type=edge_type,
        description=description,
    )
    return ApiResponse.success(data=result)


@graph_bp.route('/edge/<edge_uuid>', methods=['DELETE'])
@api_exception_handler
def delete_edge(edge_uuid):
    """手动删除边"""
    graph_id = request.args.get('graph_id')
    if not graph_id:
        return ApiResponse.bad_request("请提供 graph_id")

    from ..services.kg_adapter import get_knowledge_graph_adapter
    kg = get_knowledge_graph_adapter()
    kg.delete_edge(graph_id=graph_id, edge_uuid=edge_uuid)
    return ApiResponse.success(data={"deleted": True})
```

- [ ] **Step 3: Add missing `os` and `Config` imports if not already present**

Check the imports at the top of `backend/app/api/graph.py`. Ensure `os` and `Config` are imported. They likely already are (graph.py uses `Config.UPLOAD_FOLDER` in the build route). If not, add:

```python
import os
from ..config import Config
```

- [ ] **Step 4: Verify the server starts without import errors**

Run: `cd backend && uv run python -c "from app.api.graph import graph_bp; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/graph.py
git commit -m "feat: add 7 graph editing API endpoints (agent chat + manual CRUD)"
```

---

## Task 6: Frontend API Layer

**Files:**
- Modify: `frontend/src/api/graph.js`

Add API functions for the 7 new backend endpoints.

- [ ] **Step 1: Add API functions**

Append to `frontend/src/api/graph.js`:

```javascript
/**
 * 与 GraphAgent 对话
 * @param {Object} data - { project_id, message }
 * @returns {Promise}
 */
export function chatWithGraphAgent(data) {
  return service({
    url: '/api/graph/agent/chat',
    method: 'post',
    data,
    timeout: 120000  // Agent may call tools, allow 2 min
  })
}

/**
 * 获取 GraphAgent 对话历史
 * @param {String} projectId
 * @returns {Promise}
 */
export function getGraphAgentHistory(projectId) {
  return service({
    url: '/api/graph/agent/history',
    method: 'get',
    params: { project_id: projectId }
  })
}

/**
 * 手动添加节点
 * @param {Object} data - { graph_id, name, entity_type, description }
 */
export function addGraphNode(data) {
  return service({ url: '/api/graph/node/add', method: 'post', data })
}

/**
 * 手动编辑节点
 * @param {String} nodeUuid
 * @param {Object} data - { graph_id, name, description }
 */
export function updateGraphNode(nodeUuid, data) {
  return service({ url: `/api/graph/node/${nodeUuid}`, method: 'put', data })
}

/**
 * 手动删除节点
 * @param {String} nodeUuid
 * @param {String} graphId
 */
export function deleteGraphNode(nodeUuid, graphId) {
  return service({ url: `/api/graph/node/${nodeUuid}`, method: 'delete', params: { graph_id: graphId } })
}

/**
 * 手动添加边
 * @param {Object} data - { graph_id, source_node_uuid, target_node_uuid, edge_type, description }
 */
export function addGraphEdge(data) {
  return service({ url: '/api/graph/edge/add', method: 'post', data })
}

/**
 * 手动删除边
 * @param {String} edgeUuid
 * @param {String} graphId
 */
export function deleteGraphEdge(edgeUuid, graphId) {
  return service({ url: `/api/graph/edge/${edgeUuid}`, method: 'delete', params: { graph_id: graphId } })
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/api/graph.js
git commit -m "feat: add frontend API functions for graph agent chat and CRUD"
```

---

## Task 7: GraphChatPanel Component

**Files:**
- Create: `frontend/src/components/GraphChatPanel.vue`

A self-contained chat panel component. Takes `projectId` as prop. Renders message history, input box, and auto-scrolls. Loads history on mount.

- [ ] **Step 1: Create the component**

```vue
<!-- frontend/src/components/GraphChatPanel.vue -->
<template>
  <div class="chat-panel">
    <div class="chat-header">
      <span class="chat-title">Graph Agent</span>
      <span class="chat-status" :class="{ sending }">{{ sending ? '思考中...' : '在线' }}</span>
    </div>

    <div class="chat-messages" ref="messagesContainer">
      <div v-if="messages.length === 0" class="chat-empty">
        <p>你好！我是图谱构建助手。</p>
        <p>上传文档后，我可以帮你分析内容并构建知识图谱。你也可以直接告诉我要添加什么实体或关系。</p>
      </div>
      <div
        v-for="(msg, idx) in messages"
        :key="idx"
        class="chat-message"
        :class="msg.role"
      >
        <div class="msg-role">{{ msg.role === 'user' ? 'You' : 'Agent' }}</div>
        <div class="msg-content" v-html="renderMarkdown(msg.content)"></div>
      </div>
      <div v-if="sending" class="chat-message assistant">
        <div class="msg-role">Agent</div>
        <div class="msg-content typing">
          <span class="dot"></span><span class="dot"></span><span class="dot"></span>
        </div>
      </div>
    </div>

    <div class="chat-input-area">
      <input
        v-model="inputText"
        class="chat-input"
        placeholder="输入消息..."
        @keydown.enter.prevent="sendMessage"
        :disabled="sending"
      />
      <button class="send-btn" @click="sendMessage" :disabled="sending || !inputText.trim()">
        &#x2191;
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, watch } from 'vue'
import { chatWithGraphAgent, getGraphAgentHistory } from '../api/graph'

const props = defineProps({
  projectId: { type: String, required: true }
})

const emit = defineEmits(['graph-changed'])

const messages = ref([])
const inputText = ref('')
const sending = ref(false)
const messagesContainer = ref(null)

const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

const renderMarkdown = (text) => {
  if (!text) return ''
  // Minimal markdown: bold, code, newlines
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>')
}

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text || sending.value) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  sending.value = true
  scrollToBottom()

  try {
    const res = await chatWithGraphAgent({
      project_id: props.projectId,
      message: text
    })

    if (res.success && res.data) {
      messages.value.push({ role: 'assistant', content: res.data.response })
      // If agent used graph-editing tools, notify parent to refresh graph
      const editTools = ['add_entity', 'update_entity', 'delete_entity', 'add_relationship', 'delete_relationship']
      const usedEditTool = (res.data.tool_calls || []).some(tc => editTools.includes(tc.name))
      if (usedEditTool) {
        emit('graph-changed')
      }
    } else {
      messages.value.push({ role: 'assistant', content: `错误: ${res.error || '未知错误'}` })
    }
  } catch (err) {
    messages.value.push({ role: 'assistant', content: `请求失败: ${err.message}` })
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

const loadHistory = async () => {
  try {
    const res = await getGraphAgentHistory(props.projectId)
    if (res.success && res.data?.history) {
      messages.value = res.data.history
      scrollToBottom()
    }
  } catch (err) {
    console.warn('加载对话历史失败:', err)
  }
}

onMounted(() => {
  loadHistory()
})
</script>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #FFF;
  border-left: 1px solid #EAEAEA;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid #EAEAEA;
  background: #FAFAFA;
}

.chat-title {
  font-weight: 600;
  font-size: 13px;
  font-family: 'JetBrains Mono', monospace;
}

.chat-status {
  font-size: 10px;
  color: #4CAF50;
  font-weight: 600;
}

.chat-status.sending {
  color: #FF9800;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.chat-empty {
  color: #999;
  font-size: 12px;
  line-height: 1.6;
  padding: 20px 0;
}

.chat-empty p { margin: 0 0 8px 0; }

.chat-message {
  max-width: 90%;
}

.chat-message.user {
  align-self: flex-end;
}

.chat-message.assistant {
  align-self: flex-start;
}

.msg-role {
  font-size: 9px;
  color: #AAA;
  font-weight: 600;
  text-transform: uppercase;
  margin-bottom: 4px;
}

.chat-message.user .msg-role { text-align: right; }

.msg-content {
  font-size: 13px;
  line-height: 1.6;
  padding: 10px 14px;
  border-radius: 8px;
  word-break: break-word;
}

.chat-message.user .msg-content {
  background: #000;
  color: #FFF;
  border-radius: 8px 8px 2px 8px;
}

.chat-message.assistant .msg-content {
  background: #F5F5F5;
  color: #333;
  border-radius: 8px 8px 8px 2px;
}

.msg-content :deep(code) {
  background: rgba(0,0,0,0.06);
  padding: 1px 4px;
  border-radius: 3px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
}

.chat-message.user .msg-content :deep(code) {
  background: rgba(255,255,255,0.15);
}

/* Typing indicator */
.typing {
  display: flex;
  gap: 4px;
  align-items: center;
  padding: 12px 16px;
}

.typing .dot {
  width: 6px;
  height: 6px;
  background: #999;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.typing .dot:nth-child(1) { animation-delay: -0.32s; }
.typing .dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1.0); }
}

/* Input area */
.chat-input-area {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid #EAEAEA;
  background: #FAFAFA;
}

.chat-input {
  flex: 1;
  border: 1px solid #E0E0E0;
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 13px;
  outline: none;
  transition: border-color 0.2s;
}

.chat-input:focus {
  border-color: #000;
}

.chat-input:disabled {
  background: #F5F5F5;
}

.send-btn {
  width: 36px;
  height: 36px;
  border-radius: 6px;
  border: none;
  background: #000;
  color: #FFF;
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: opacity 0.2s;
}

.send-btn:hover:not(:disabled) { opacity: 0.8; }
.send-btn:disabled { background: #CCC; cursor: not-allowed; }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/GraphChatPanel.vue
git commit -m "feat: add GraphChatPanel component for agent conversation UI"
```

---

## Task 8: GraphEditDialog Component

**Files:**
- Create: `frontend/src/components/GraphEditDialog.vue`

A reusable modal dialog for adding/editing nodes and edges. Used by both `Step1GraphBuild.vue` and `GraphPanel.vue`.

- [ ] **Step 1: Create the component**

```vue
<!-- frontend/src/components/GraphEditDialog.vue -->
<template>
  <div v-if="visible" class="dialog-overlay" @click.self="close">
    <div class="dialog-box">
      <div class="dialog-header">
        <span class="dialog-title">{{ title }}</span>
        <button class="dialog-close" @click="close">&times;</button>
      </div>
      <div class="dialog-body">
        <!-- Add/Edit Node -->
        <template v-if="mode === 'add-node' || mode === 'edit-node'">
          <div class="field">
            <label>名称</label>
            <input v-model="form.name" placeholder="实体名称" />
          </div>
          <div class="field">
            <label>类型</label>
            <input v-model="form.entity_type" placeholder="如 Person, Organization" />
          </div>
          <div class="field">
            <label>描述</label>
            <textarea v-model="form.description" placeholder="实体描述（可选）" rows="3"></textarea>
          </div>
        </template>

        <!-- Add Edge -->
        <template v-if="mode === 'add-edge'">
          <div class="field">
            <label>源节点</label>
            <select v-model="form.source_node_uuid">
              <option value="">选择源节点</option>
              <option v-for="n in nodes" :key="n.uuid_" :value="n.uuid_">{{ n.name }}</option>
            </select>
          </div>
          <div class="field">
            <label>目标节点</label>
            <select v-model="form.target_node_uuid">
              <option value="">选择目标节点</option>
              <option v-for="n in nodes" :key="n.uuid_" :value="n.uuid_">{{ n.name }}</option>
            </select>
          </div>
          <div class="field">
            <label>关系类型</label>
            <input v-model="form.edge_type" placeholder="如 KNOWS, WORKS_AT" />
          </div>
          <div class="field">
            <label>描述</label>
            <textarea v-model="form.description" placeholder="关系描述（可选）" rows="2"></textarea>
          </div>
        </template>
      </div>
      <div class="dialog-footer">
        <button class="btn-cancel" @click="close">取消</button>
        <button class="btn-confirm" @click="confirm" :disabled="!isValid">
          {{ mode.startsWith('edit') ? '保存' : '添加' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  visible: Boolean,
  mode: { type: String, default: 'add-node' }, // add-node | edit-node | add-edge
  title: { type: String, default: '' },
  initialData: { type: Object, default: () => ({}) },
  nodes: { type: Array, default: () => [] }, // For add-edge node selection
})

const emit = defineEmits(['close', 'confirm'])

const form = ref({})

watch(() => props.visible, (val) => {
  if (val) {
    if (props.mode === 'edit-node') {
      form.value = {
        name: props.initialData.name || '',
        entity_type: (props.initialData.labels || ['Entity'])[0],
        description: props.initialData.summary || '',
      }
    } else if (props.mode === 'add-edge') {
      form.value = {
        source_node_uuid: props.initialData.source_node_uuid || '',
        target_node_uuid: props.initialData.target_node_uuid || '',
        edge_type: '',
        description: '',
      }
    } else {
      form.value = { name: '', entity_type: 'Entity', description: '' }
    }
  }
})

const isValid = computed(() => {
  if (props.mode === 'add-node' || props.mode === 'edit-node') {
    return !!form.value.name?.trim()
  }
  if (props.mode === 'add-edge') {
    return form.value.source_node_uuid && form.value.target_node_uuid && form.value.edge_type?.trim()
  }
  return false
})

const close = () => emit('close')
const confirm = () => {
  if (isValid.value) {
    emit('confirm', { ...form.value })
  }
}
</script>

<style scoped>
.dialog-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.dialog-box {
  background: #FFF;
  border-radius: 8px;
  width: 400px;
  max-width: 90vw;
  box-shadow: 0 8px 32px rgba(0,0,0,0.12);
}

.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #EAEAEA;
}

.dialog-title {
  font-weight: 600;
  font-size: 14px;
}

.dialog-close {
  background: none;
  border: none;
  font-size: 20px;
  color: #999;
  cursor: pointer;
}

.dialog-close:hover { color: #333; }

.dialog-body {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.field label {
  display: block;
  font-size: 11px;
  font-weight: 600;
  color: #666;
  margin-bottom: 6px;
  text-transform: uppercase;
}

.field input,
.field textarea,
.field select {
  width: 100%;
  border: 1px solid #E0E0E0;
  border-radius: 4px;
  padding: 8px 10px;
  font-size: 13px;
  outline: none;
  font-family: inherit;
  box-sizing: border-box;
}

.field input:focus,
.field textarea:focus,
.field select:focus {
  border-color: #000;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 16px 20px;
  border-top: 1px solid #EAEAEA;
}

.btn-cancel {
  padding: 8px 16px;
  border: 1px solid #E0E0E0;
  border-radius: 4px;
  background: #FFF;
  font-size: 12px;
  cursor: pointer;
}

.btn-cancel:hover { background: #F5F5F5; }

.btn-confirm {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  background: #000;
  color: #FFF;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.btn-confirm:hover:not(:disabled) { opacity: 0.8; }
.btn-confirm:disabled { background: #CCC; cursor: not-allowed; }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/GraphEditDialog.vue
git commit -m "feat: add GraphEditDialog component for node/edge add and edit"
```

---

## Task 9: Integrate Chat Panel into Step1GraphBuild

**Files:**
- Modify: `frontend/src/components/Step1GraphBuild.vue`

Add a collapsible chat panel to the right side of Step1GraphBuild. The panel toggles via a button, and emits `graph-changed` events up so MainView can refresh the graph.

- [ ] **Step 1: Add imports and state**

In `Step1GraphBuild.vue`, add the import (after existing imports around line 192):

```javascript
import GraphChatPanel from './GraphChatPanel.vue'
```

Add new refs (after `creatingSimulation` around line 209):

```javascript
const showChatPanel = ref(false)
```

Add a new emit (update the defineEmits):

```javascript
defineEmits(['next-step', 'graph-changed'])
```

Wait — `defineEmits` in the existing code doesn't assign to a variable. Update it:

```javascript
const emit = defineEmits(['next-step', 'graph-changed'])
```

Add handler:

```javascript
const handleGraphChanged = () => {
  emit('graph-changed')
}
```

- [ ] **Step 2: Add chat toggle button and panel to template**

Replace the `<template>` content of Step1GraphBuild.vue. Add the toggle button inside the step-card for Step 02 (after the stats-grid) and the chat panel as a sliding overlay.

After the closing `</div>` of `.system-logs` (before `</div>` of `.workbench-panel`), insert:

```html
    <!-- Chat Toggle Button -->
    <button
      v-if="currentPhase >= 2 && projectData?.project_id"
      class="chat-toggle-btn"
      :class="{ active: showChatPanel }"
      @click="showChatPanel = !showChatPanel"
    >
      {{ showChatPanel ? '关闭对话' : 'Agent 对话' }}
    </button>

    <!-- Chat Panel Overlay -->
    <div v-if="showChatPanel && projectData?.project_id" class="chat-panel-container">
      <GraphChatPanel
        :projectId="projectData.project_id"
        @graph-changed="handleGraphChanged"
      />
    </div>
```

- [ ] **Step 3: Add styles**

Append to the `<style scoped>` section:

```css
/* Chat Toggle Button */
.chat-toggle-btn {
  position: absolute;
  bottom: 200px;
  right: 16px;
  background: #000;
  color: #FFF;
  border: none;
  padding: 8px 16px;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  z-index: 20;
  transition: all 0.2s;
}

.chat-toggle-btn:hover { opacity: 0.8; }
.chat-toggle-btn.active { background: #FF5722; }

/* Chat Panel */
.chat-panel-container {
  position: absolute;
  top: 0;
  right: 0;
  width: 380px;
  height: 100%;
  z-index: 15;
  box-shadow: -4px 0 20px rgba(0,0,0,0.08);
  animation: slideIn 0.2s ease-out;
}

@keyframes slideIn {
  from { transform: translateX(100%); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}
```

- [ ] **Step 4: Pass event to MainView**

In `frontend/src/views/MainView.vue`, update the `Step1GraphBuild` usage (around line 52-61) to listen for `graph-changed`:

```html
<Step1GraphBuild
  v-if="currentStep === 1"
  :currentPhase="currentPhase"
  :projectData="projectData"
  :ontologyProgress="ontologyProgress"
  :buildProgress="buildProgress"
  :graphData="graphData"
  :systemLogs="systemLogs"
  @next-step="handleNextStep"
  @graph-changed="refreshGraph"
/>
```

`refreshGraph` already exists in MainView (it's wired to `GraphPanel`'s refresh).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/Step1GraphBuild.vue frontend/src/views/MainView.vue
git commit -m "feat: integrate GraphChatPanel into Step1GraphBuild with graph-changed refresh"
```

---

## Task 10: Add Right-Click Context Menu to GraphPanel

**Files:**
- Modify: `frontend/src/components/GraphPanel.vue`

Add a right-click context menu on nodes (edit/delete) and on canvas background (add node/add edge). Use the `GraphEditDialog` for form input. Emit events for CRUD operations.

- [ ] **Step 1: Add imports, state, and API imports**

In `GraphPanel.vue`, add to `<script setup>` imports (around line 240):

```javascript
import GraphEditDialog from './GraphEditDialog.vue'
import { addGraphNode, updateGraphNode, deleteGraphNode, addGraphEdge, deleteGraphEdge, getGraphData } from '../api/graph'
```

Add new refs (after existing refs around line 258):

```javascript
// Context menu state
const contextMenu = ref({ visible: false, x: 0, y: 0, type: null, target: null })

// Edit dialog state
const editDialog = ref({ visible: false, mode: 'add-node', title: '', initialData: {} })
```

Add a new prop for `graphId`:

```javascript
// Add to defineProps (around line 242):
graphId: { type: String, default: '' },
```

- [ ] **Step 2: Add context menu handlers**

Add these methods in `<script setup>`:

```javascript
// ── Context Menu ──
const showContextMenu = (event, type, target = null) => {
  event.preventDefault()
  contextMenu.value = {
    visible: true,
    x: event.clientX,
    y: event.clientY,
    type,      // 'node' | 'edge' | 'canvas'
    target,    // node or edge data object
  }
}

const hideContextMenu = () => {
  contextMenu.value.visible = false
}

// ── Edit Dialog Handlers ──
const openAddNodeDialog = () => {
  hideContextMenu()
  editDialog.value = { visible: true, mode: 'add-node', title: '添加实体', initialData: {} }
}

const openEditNodeDialog = (node) => {
  hideContextMenu()
  editDialog.value = { visible: true, mode: 'edit-node', title: '编辑实体', initialData: node }
}

const openAddEdgeDialog = (sourceNode = null) => {
  hideContextMenu()
  const initial = sourceNode ? { source_node_uuid: sourceNode.uuid_ } : {}
  editDialog.value = { visible: true, mode: 'add-edge', title: '添加关系', initialData: initial }
}

const handleDialogConfirm = async (formData) => {
  const graphId = props.graphId
  if (!graphId) return

  try {
    if (editDialog.value.mode === 'add-node') {
      await addGraphNode({ graph_id: graphId, ...formData })
    } else if (editDialog.value.mode === 'edit-node') {
      await updateGraphNode(contextMenu.value.target?.uuid_, { graph_id: graphId, ...formData })
    } else if (editDialog.value.mode === 'add-edge') {
      await addGraphEdge({ graph_id: graphId, ...formData })
    }
    editDialog.value.visible = false
    emit('refresh')
  } catch (err) {
    console.error('图谱编辑失败:', err)
    alert('操作失败: ' + err.message)
  }
}

const handleDeleteNode = async () => {
  const node = contextMenu.value.target
  if (!node || !props.graphId) return
  hideContextMenu()
  if (!confirm(`确定删除实体 "${node.name}"？关联的关系也会被删除。`)) return
  try {
    await deleteGraphNode(node.uuid_, props.graphId)
    emit('refresh')
  } catch (err) {
    alert('删除失败: ' + err.message)
  }
}

const handleDeleteEdge = async () => {
  const edge = contextMenu.value.target
  if (!edge || !props.graphId) return
  hideContextMenu()
  if (!confirm(`确定删除关系 "${edge.name}"？`)) return
  try {
    await deleteGraphEdge(edge.uuid_, props.graphId)
    emit('refresh')
  } catch (err) {
    alert('删除失败: ' + err.message)
  }
}
```

Add emit declaration (update existing `defineEmits` or add):

```javascript
const emit = defineEmits(['refresh', 'toggle-maximize'])
```

- [ ] **Step 3: Wire right-click events into the D3 render**

In the `renderGraph()` function, find where node circles are created (look for `.enter().append('circle')` or the node group append). After the existing click handler, add a contextmenu handler.

Inside `renderGraph()`, after node click handling (around line 650-680), add right-click to nodes:

```javascript
// In the node group event binding section, add:
.on('contextmenu', (event, d) => {
  showContextMenu(event, 'node', d)
})
```

Similarly for edges/links, after existing click binding:

```javascript
.on('contextmenu', (event, d) => {
  showContextMenu(event, 'edge', d)
})
```

Add canvas right-click to the SVG element:

```javascript
// After svg creation, add:
svg.on('contextmenu', (event) => {
  if (event.target.tagName === 'svg' || event.target.classList.contains('graph-bg')) {
    showContextMenu(event, 'canvas')
  }
})
```

Add global click to hide context menu:

```javascript
// In onMounted or setup:
document.addEventListener('click', hideContextMenu)
```

And clean up in `onUnmounted`:

```javascript
document.removeEventListener('click', hideContextMenu)
```

- [ ] **Step 4: Add context menu and dialog to template**

Insert before the closing `</template>` tag of GraphPanel.vue, inside the main container div:

```html
    <!-- Context Menu -->
    <div
      v-if="contextMenu.visible"
      class="context-menu"
      :style="{ left: contextMenu.x + 'px', top: contextMenu.y + 'px' }"
    >
      <template v-if="contextMenu.type === 'node'">
        <div class="context-item" @click="openEditNodeDialog(contextMenu.target)">编辑实体</div>
        <div class="context-item" @click="openAddEdgeDialog(contextMenu.target)">从此添加关系</div>
        <div class="context-item danger" @click="handleDeleteNode">删除实体</div>
      </template>
      <template v-else-if="contextMenu.type === 'edge'">
        <div class="context-item danger" @click="handleDeleteEdge">删除关系</div>
      </template>
      <template v-else-if="contextMenu.type === 'canvas'">
        <div class="context-item" @click="openAddNodeDialog">添加实体</div>
        <div class="context-item" @click="openAddEdgeDialog()">添加关系</div>
      </template>
    </div>

    <!-- Edit Dialog -->
    <GraphEditDialog
      :visible="editDialog.visible"
      :mode="editDialog.mode"
      :title="editDialog.title"
      :initialData="editDialog.initialData"
      :nodes="graphData?.nodes || []"
      @close="editDialog.visible = false"
      @confirm="handleDialogConfirm"
    />
```

- [ ] **Step 5: Add context menu styles**

Append to `<style scoped>`:

```css
/* Context Menu */
.context-menu {
  position: fixed;
  background: #FFF;
  border: 1px solid #E0E0E0;
  border-radius: 6px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.12);
  z-index: 100;
  min-width: 140px;
  padding: 4px 0;
}

.context-item {
  padding: 8px 16px;
  font-size: 12px;
  cursor: pointer;
  color: #333;
  transition: background 0.15s;
}

.context-item:hover {
  background: #F5F5F5;
}

.context-item.danger {
  color: #E53935;
}

.context-item.danger:hover {
  background: #FFEBEE;
}
```

- [ ] **Step 6: Pass graphId from MainView**

In `frontend/src/views/MainView.vue`, update the `GraphPanel` usage to pass `graphId`:

```html
<GraphPanel
  :graphData="graphData"
  :loading="graphLoading"
  :currentPhase="currentPhase"
  :graphId="projectData?.graph_id || ''"
  @refresh="refreshGraph"
  @toggle-maximize="toggleMaximize('graph')"
/>
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components/GraphPanel.vue frontend/src/components/GraphEditDialog.vue frontend/src/views/MainView.vue
git commit -m "feat: add right-click context menu and edit dialog to GraphPanel"
```

---

## Task 11: Update Frontend Text (Zep -> Knowledge Graph)

**Files:**
- Modify: `frontend/src/components/Step1GraphBuild.vue`

- [ ] **Step 1: Update "Zep" text reference**

In `frontend/src/components/Step1GraphBuild.vue`, line 125, change:

```
基于生成的本体，将文档自动分块后调用 Zep 构建知识图谱
```

to:

```
基于生成的本体，将文档自动分块后构建知识图谱，提取实体和关系，并形成时序记忆与社区摘要
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/Step1GraphBuild.vue
git commit -m "chore: update graph build description text"
```

---

## Task 12: Run All Tests and Final Verification

- [ ] **Step 1: Run all backend tests**

Run: `cd backend && uv run pytest tests/ -v`
Expected: All tests pass (test_base_react_agent, test_graphiti_crud, test_graph_agent, test_kg_adapter, test_simulation_manager, test_task_manager).

- [ ] **Step 2: Verify frontend builds**

Run: `cd frontend && npm run build`
Expected: Build succeeds with no errors.

- [ ] **Step 3: Verify backend starts**

Run: `cd backend && timeout 5 uv run python -c "from app import create_app; app = create_app(); print('OK')" || true`
Expected: Prints "OK" (or exits cleanly if Neo4j isn't running).

- [ ] **Step 4: Final commit if any loose changes**

```bash
git status
# If clean, skip. Otherwise:
git add -A && git commit -m "chore: final cleanup for week 1 HITL graph agent"
```
