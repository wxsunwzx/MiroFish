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
