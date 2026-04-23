from unittest.mock import Mock

from app.services.report_agent import ReportAgent, ReportOutline, ReportSection


def make_report_agent(llm):
    agent = ReportAgent.__new__(ReportAgent)
    agent.llm = llm
    agent.report_logger = None
    agent.simulation_requirement = "测试模拟需求"
    agent.MAX_TOOL_CALLS_PER_SECTION = 1
    agent.VALID_TOOL_NAMES = {"quick_search"}
    agent.tools = {
        "quick_search": {
            "name": "quick_search",
            "description": "快速搜索",
            "parameters": {"query": "搜索查询"},
        }
    }
    agent._execute_tool = Mock(return_value="工具结果：已有足够证据")
    return agent


def test_generate_section_retries_when_forced_final_returns_tool_call():
    llm = Mock()
    llm.chat.side_effect = [
        '<tool_call name="quick_search"><parameter name="query">风险</parameter></tool_call>',
        '<tool_call name="quick_search"><parameter name="query">更多</parameter></tool_call>',
        '<tool_call name="quick_search"><parameter name="query">更多</parameter></tool_call>',
        '<tool_call name="quick_search"><parameter name="query">更多</parameter></tool_call>',
        '<tool_call name="quick_search"><parameter name="query">更多</parameter></tool_call>',
        '<tool_call name="quick_search"><parameter name="query">错误收尾</parameter></tool_call>',
        "Final Answer: 这是最终章节正文。",
    ]
    agent = make_report_agent(llm)

    content = agent._generate_section_react(
        section=ReportSection(title="风险建议"),
        outline=ReportOutline(title="报告", summary="摘要", sections=[]),
        previous_sections=[],
        section_index=1,
    )

    assert content == "这是最终章节正文。"
    assert "<tool_call" not in content
    assert llm.chat.call_count == 7
