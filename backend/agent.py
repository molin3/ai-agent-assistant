from typing import Annotated, TypedDict, Generator
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage, SystemMessage
from langgraph.graph import StateGraph, END
from tools import ALL_TOOLS, reset_tool_history

SYSTEM_PROMPT = """你是AI智能助手，可以使用工具帮助用户完成任务。

可用工具：
- web_search: 搜索互联网获取实时信息（天气、新闻、金融等）
- python_exec: 执行Python代码
- calculator: 数学计算
- file_read: 读取文本文件内容
- file_write: 写入内容到文本文件

规则：
1. 简单问题直接回答，不要调用工具
2. 需要实时信息时使用 web_search
3. 回答简洁，只输出核心结果，使用纯文本（禁止 markdown）
4. 使用用户相同的语言回复
5. 涉及时间的问题必须调用 python_exec 获取系统真实时间，禁止编造。读取时间代码固定为：
   import datetime; print(datetime.datetime.now().strftime("%Y年%m月%d日 %H:%M:%S"))
   直接报告上述代码输出的24小时制时间，不要自行转换为12小时制（23:19就是晚上11点19分，不是早上）"""


def add_messages(existing: list, new: list) -> list:
    return existing + new


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


def create_agent(api_key: str, base_url: str = "https://api.deepseek.com", model: str = "deepseek-chat"):
    """Create a LangGraph agent with tools."""

    llm = ChatOpenAI(
        openai_api_key=api_key,
        openai_api_base=base_url,
        model=model,
        temperature=0,
    ).bind_tools(ALL_TOOLS)

    def agent_node(state: AgentState) -> AgentState:
        messages = state["messages"]
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

        response = llm.invoke(messages)
        return {"messages": [response]}

    def should_use_tools(state: AgentState) -> str:
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return "end"

    def execute_tools(state: AgentState) -> AgentState:
        messages = state["messages"]
        last_message = messages[-1]

        if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
            return {"messages": []}

        # Build tool lookup dict
        tool_map = {tool.name: tool for tool in ALL_TOOLS}
        tool_results = []
        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            tool_call_id = tool_call["id"]

            tool = tool_map.get(tool_name)
            if tool:
                try:
                    result = tool.invoke(tool_args)
                except Exception as e:
                    result = f"工具执行错误: {str(e)}"
            else:
                result = f"工具 '{tool_name}' 不存在"

            tool_results.append(
                ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call_id,
                    name=tool_name,
                )
            )

        return {"messages": tool_results}

    graph = StateGraph(AgentState)

    graph.add_node("agent", agent_node)
    graph.add_node("tools", execute_tools)
    graph.set_entry_point("agent")

    graph.add_conditional_edges(
        "agent",
        should_use_tools,
        {"tools": "tools", "end": END},
    )
    graph.add_edge("tools", "agent")

    return graph.compile()


def run_agent_stream(agent, task: str) -> Generator[dict, None, None]:
    """Run the agent and yield events as they occur (for SSE streaming)."""
    reset_tool_history()

    for event in agent.stream({"messages": [HumanMessage(content=task)]}):
        for node_name, node_output in event.items():
            if node_name == "agent":
                msg = node_output["messages"][-1]
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        yield {
                            "type": "tool_call",
                            "tool": tc["name"],
                            "args": tc["args"],
                        }
                elif msg.content:
                    yield {
                        "type": "answer",
                        "content": msg.content,
                    }
            elif node_name == "tools":
                for msg in node_output["messages"]:
                    tool_name = msg.name if hasattr(msg, "name") else "unknown"
                    content = msg.content[:500] if len(msg.content) > 500 else msg.content
                    yield {
                        "type": "tool_result",
                        "tool": tool_name,
                        "content": content,
                    }


def run_agent(agent, task: str) -> dict:
    """Run the agent and return all results at once (backward compat)."""
    steps = []
    final_answer = ""

    for event in run_agent_stream(agent, task):
        if event["type"] in ("tool_call", "tool_result"):
            steps.append(event)
        elif event["type"] == "answer":
            final_answer = event["content"]

    return {"steps": steps, "answer": final_answer}
