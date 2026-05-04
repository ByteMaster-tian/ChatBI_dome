from dotenv import load_dotenv
from langgraph.prebuilt import ToolNode, create_react_agent
load_dotenv()
import os
from typing import TypedDict, Annotated, Literal
from langchain_core.messages import AnyMessage, SystemMessage, AIMessage
from langgraph.graph import add_messages, StateGraph
from my_state import BIState
from langgraph.constants import END,START
from contextlib import asynccontextmanager
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from my_llm import llm
from tools_node import generate_query_system_prompt
from langgraph.graph.state import CompiledStateGraph
import matplotlib.image as mpimg
from io import BytesIO
from matplotlib import pyplot as plt
from langchain_core.tools import StructuredTool


# 构建图
server_url = "127.0.0.1"
mcp_server_config = {
    # 数据库查询MCP
    "search_db_mcp":{
        "url":f"http://{server_url}:9004/mcp",
        "transport": "streamable_http",
        "timeout": 2000,
        "sse_read_timeout": 2000
    },
    # 机器学习MCP
    "machine_learning_mcp":{
        "url":f"http://{server_url}:9003/mcp",
        "transport": "streamable_http",
        "timeout": 2000,
        "sse_read_timeout": 2000
    },
    # 生成python代码，执行python程序的MCP
    "python_chart_mcp":{
        "url":f"http://{server_url}:9002/mcp",
        "transport": "streamable_http",
        "timeout": 2000,
        "sse_read_timeout": 2000
    },
    #业务分流MCP
    "ywfl_mcp":{
        "url":f"http://{server_url}:9005/mcp",
        "transport": "streamable_http",
        "timeout": 2000,
        "sse_read_timeout": 2000
    }
}

class PythonState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]

# 可视化展示图
def show_graph(graph: CompiledStateGraph, file_name: str):
    graph_png = graph.get_graph().draw_mermaid_png()
    img = mpimg.imread(BytesIO(graph_png), format="png")
    plt.imshow(img)
    plt.axis("off")
    png_path = "/Users/darker/Python_project/ChatBI/ChatBI_graph/plt_plot/"+file_name
    plt.imsave(png_path, img)

# 业务分流路由条件
def should_continue_ywfl(state: BIState) -> Literal[END, "call_python_coder","call_list_tables"]:
    """条件路由的动态边"""
    messages = state["messages"]
    last_message = messages[-1]
    content = last_message.content
    if isinstance(content, list):
        text = content[0].get("text", "") if content else ""
    else:
        text = content
    print("ywfl_last_message:", last_message.content[0].get("text"))
    if text == "纯python编码":
        return "call_python_coder"
    elif text == "业务数据查询分析":
        return "call_list_tables"
    else:
        return END

# 统一message格式
def normalize_content(content):
    """将列表格式的 content 转换为纯字符串"""
    if isinstance(content, list):
        text_parts = []
        for block in content:
            if isinstance(block, dict) and "text" in block:
                text_parts.append(block["text"])
            elif isinstance(block, str):
                text_parts.append(block)
        return "\n".join(text_parts)
    return content

def normalize_messages(messages):
    """确保所有消息的 content 都是字符串格式"""
    normalized = []
    for msg in messages:
        if isinstance(msg.content, list):
            new_content = normalize_content(msg.content)
            # 使用 copy 方法创建新消息，保留其他属性
            msg = msg.copy(update={"content": new_content})
        normalized.append(msg)
    return normalized

# 路由逻辑->下游可能的节点
def should_continue(state: BIState)->Literal[END, "call_select_deep_data_analysis"]:
    messages = state["messages"]
    last_message = messages[-1]
    print("should_continue last_message1:", last_message)
    print("should_continue last_message.tool_calls:", last_message.tool_calls)
    if not last_message.tool_calls:
        return END
    else:
        if "query" not in last_message.tool_calls[0]["args"]:
            print("触发MCP但是没有成功返回SQL")
            return END
        return "call_select_deep_data_analysis"


def wrap_mcp_tool(mcp_tool):
    """包装 MCP 工具，确保返回的 content 是字符串格式"""

    async def wrapped_func(**kwargs):
        result = await mcp_tool.ainvoke(kwargs)
        if isinstance(result, list):
            text_parts = []
            for block in result:
                if isinstance(block, dict) and "text" in block:
                    text_parts.append(block["text"])
                elif isinstance(block, str):
                    text_parts.append(block)
            return "\n".join(text_parts)
        return result

    return StructuredTool.from_function(
        coroutine=wrapped_func,  # 异步函数
        name=mcp_tool.name,  # 这里可以用 name 参数
        description=mcp_tool.description,
        args_schema=mcp_tool.args_schema
    )
# 构建图，快速创建异步上下文管理工具
@asynccontextmanager
async def make_graph():
    """定义并编译工作流"""
    client = MultiServerMCPClient(mcp_server_config)    # 接收一个MCP服务器组对象
    print(client)
    tools = []
    # 并行启动四个回话
    async with client.session("python_chart_mcp") as python_chart_session,\
        client.session("ywfl_mcp") as ywfl_session,\
        client.session("machine_learning_mcp") as machine_learning_session,\
        client.session("search_db_mcp") as search_db_session:
        # 加载所有MCP工具
        python_chart_server_tools = await load_mcp_tools(python_chart_session)
        ywfl_server_tools = await load_mcp_tools(ywfl_session)
        machine_learning_server_tools = await load_mcp_tools(machine_learning_session)
        search_db_server_tools = await load_mcp_tools(search_db_session)
        tools.extend(python_chart_server_tools)
        tools.extend(ywfl_server_tools)
        tools.extend(machine_learning_server_tools)
        tools.extend(search_db_server_tools)
        print("所有tools列表：", tools)
        # 解析tool获取工具变量
        for one_tool in tools:
            print("one_tool:",one_tool)
            if one_tool.name == "list_tables_tool":
                list_tables_tool=one_tool
            elif one_tool.name == "db_sql_tool":
                db_sql_tool=one_tool
            elif one_tool.name == "ywfl_mcp":
                ywfl_tool = one_tool
            elif one_tool.name == "run_python_script_tool":
                run_python_script_tool=one_tool
            elif one_tool.name == "translate_to_python_plot_script":
                translate_to_python_plot_script_tool = one_tool
            elif one_tool.name == "analysis_product_reviews_tool":
                analysis_product_reviews_tool = one_tool
            elif one_tool.name == "reviews_stars_correlation_test_tool":
                reviews_stars_correlation_test_tool=one_tool
            elif one_tool.name == "sales_predict_tool":
                sales_predict_tool=one_tool
            else: print(f"遇到其他tools：{one_tool.name}")

        def call_identify_intention(state: BIState):
            """业务分流节点"""
            call_identify_system_message = [SystemMessage(content="""你是一个对话智能助手,你具有语言技能和工具调用技能。
            若用户希望做数据分析、查询业务数据、机器学习建模、做计算、绘制统计图表、写代码等工作，你需要调用`ywfl_tool`工具来实现下游任务分流，
            若用户做纯咨询则使用对话技能完成自由对话""")]
            print("多轮对话开始节点BISTATE消息列表检查点:", state["messages"])
            llm_with_tools = llm.bind_tools([ywfl_tool])
            print("是否合并为list:",state["messages"])
            ywfl_result = llm_with_tools.invoke(call_identify_system_message+state["messages"])
            print("业务分流模块参数提取：", ywfl_result)
            return {"messages": [ywfl_result]}
        identify_intention_tool_node = ToolNode([ywfl_tool], name="identify_intention_tool_node")

        def call_normalize_messages(state: BIState):
            """清洗消息中的 content 格式，确保都是字符串"""
            normalized = normalize_messages(state["messages"])
            return {"messages": normalized}

        def call_python_coder(state: BIState):
            """python直接写程序，自动执行节点"""
            llm_with_tools = llm.bind_tools([run_python_script_tool])
            python_coder_result = llm_with_tools.invoke(state["messages"], parallel_tool_calls=True)
            print("python写程序+执行结果：", python_coder_result)
            return {"messages": [python_coder_result]}
        python_run_tool_node = ToolNode([run_python_script_tool], name="python_run_tool_node")

        def call_list_tables(state: BIState):
            """获取数据库节点信息"""
            tool_call = {
                "name": "list_tables_tool",
                "args":{},
                "id": "tool1",
                "type": "tool_call"
            }
            print("call_list_tables state['messages']:", state["messages"])
            tool_call_message = AIMessage(content="", tool_calls=[tool_call])
            return {"messages": [tool_call_message]}
        list_tables_tool_node = ToolNode([list_tables_tool], name="list_tables_tool_node")

        # 构建数据分析、机器学习、绘图的一个runnable编译完的字图
        # 包装所有需要传给 create_react_agent 的 MCP 工具
        wrapped_db_sql_tool = wrap_mcp_tool(db_sql_tool)
        wrapped_run_python_script_tool = wrap_mcp_tool(run_python_script_tool)
        wrapped_reviews_stars_tool = wrap_mcp_tool(reviews_stars_correlation_test_tool)
        wrapped_translate_tool = wrap_mcp_tool(translate_to_python_plot_script_tool)
        wrapped_analysis_tool = wrap_mcp_tool(analysis_product_reviews_tool)
        wrapped_sales_predict_tool = wrap_mcp_tool(sales_predict_tool)

        data_analysis_agent = create_react_agent(model=llm,
                                                 tools=[wrapped_db_sql_tool,
                                                        wrapped_run_python_script_tool,
                                                        wrapped_reviews_stars_tool,
                                                        wrapped_translate_tool,
                                                        wrapped_analysis_tool,
                                                        wrapped_sales_predict_tool],
                                                 prompt=generate_query_system_prompt,
                                                 name="data_analysis_agent",
                                                 debug=True)
        workflow = StateGraph(BIState)
        workflow.add_node(call_python_coder)
        workflow.add_node(python_run_tool_node)
        workflow.add_node(call_identify_intention)
        workflow.add_node(identify_intention_tool_node)
        workflow.add_node(call_list_tables)
        workflow.add_node(list_tables_tool_node)
        workflow.add_node(data_analysis_agent)
        workflow.add_node(call_normalize_messages)
        workflow.add_edge(START, "call_identify_intention")
        workflow.add_edge("call_identify_intention", "identify_intention_tool_node")
        workflow.add_conditional_edges("identify_intention_tool_node", should_continue_ywfl)
        workflow.add_edge("call_python_coder", "python_run_tool_node")
        workflow.add_edge("python_run_tool_node", END)
        workflow.add_edge("call_list_tables", "list_tables_tool_node")
        workflow.add_edge("list_tables_tool_node", "call_normalize_messages")
        workflow.add_edge("call_normalize_messages", "data_analysis_agent")
        workflow.add_edge("data_analysis_agent", END)
        print("正在创建LangGraph图....")
        try:
            graph = workflow.compile()
        except Exception as e:
            print("创建图出现错误：", str(e))
        show_graph(graph, "ChatBI_graph.png")
        yield graph


if __name__ == "__main__":
    import asyncio
    asyncio.run(make_graph())

