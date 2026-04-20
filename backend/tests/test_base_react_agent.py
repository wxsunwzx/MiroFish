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
