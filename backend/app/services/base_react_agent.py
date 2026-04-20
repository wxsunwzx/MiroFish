"""
BaseReACTAgent — reusable ReACT loop base class.

Extracted from ReportAgent. Subclasses define tools, system_prompt, and _execute_tool().
"""

import json
import re
import logging
from typing import Dict, Any, List, Optional, Set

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
