"""
一个MCP client实现多个MCP server连接+调用实战
"""
import json
from http.client import responses

from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client
from contextlib import AsyncExitStack
from openai import AsyncOpenAI, timeout
from mcp import ClientSession
import asyncio
import os
import sys
sys.path.append("/Users/darker/Python_project/ChatBI/smart_data_analysis_assistant/mcp_server")
from dotenv import load_dotenv
load_dotenv()

class MCPClient:
    def __init__(self):
        """初始化MCP StreamTable Http客户端"""
        self.exit_stack = AsyncExitStack()
        self.api_key = os.getenv("DEEPSEEK_API_KEY")
        self.base_url = "https://api.deepseek.com"
        self.model = "deepseek-chat"
        if not self.api_key:
            raise ValueError("未找到API_KEY, 请在.env文件中添加配置API_KEY")
        self.client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        self.sessions = {} # 存储多个服务端会话
        self.tools_map = {} # 工具映射：工具名称->(服务端 ID, 端点URL)

    async def connect_to_server(self, server_id: str, endpoint_url: str, protocal_type: str):
        """
        连接MCP SSE/Stream http/stdio服务器
        :param server_id:服务端表示
        :param endpoint_url:服务端url
        """
        if server_id in self.sessions:
            raise ValueError(f"服务端{server_id} 已经连接")
        if protocal_type == "sse":
            model_trnsport = await self.exit_stack.enter_async_context(sse_client(endpoint_url, sse_read_timeout=100, timeout=120))
            print("sse_transport:", model_trnsport)
            read_stream, write_stream = model_trnsport
        else:
            model_transport = await self.exit_stack.enter_async_context(streamable_http_client(endpoint_url))
            read_stream, write_stream, transport = model_transport
        session = await self.exit_stack.enter_async_context(ClientSession(read_stream, write_stream))
        await session.initialize()
        self.sessions[server_id] ={
            "session": session,
            "read_stream": read_stream,
            "write_stream": write_stream,
            "endpoint_url": endpoint_url,
            "protocal_type": protocal_type
        }
        print(f"已连接到 MCP {protocal_type} 服务器：{server_id}")
        print("self.sessions:", self.sessions)

        # 更新工具映射
        responce = await session.list_tools()
        print("repsonce:", responce)
        for tool in responce.tools:
            self.tools_map[tool.name] = (server_id, endpoint_url)

    async def list_tools(self):
        """列出所有服务端工具"""
        if not self.sessions:
            print("没有已连接服务端")
            return
        print("已连接的服务端工具列表：")
        for tool_name, (server_id, _) in self.tools_map.items():
            print(f"工具：{tool_name}, 来源服务端:{server_id}")

    async def process_query(self, messages: list)->str:
        """
        处理用户查询，支持多次工具调用
        :param message:消息历史列表
        :return:最终响应内容
        """
        result = []

        # 构建统一的工具列表
        available_tools = []
        for tool_name, (server_id, _)  in self.tools_map.items():
            session = self.sessions[server_id]["session"]
            response = await session.list_tools()
            for tool in response.tools:
                if tool.name == tool_name:
                    # 规范函数名
                    safe_name = tool.name.replace("-", "_")
                    available_tools.append({
                        "type": "function",
                        "function":{
                            "name": safe_name,
                            "description": tool.description,
                            "parameters": tool.inputSchema
                        }
                    })
        print("整合服务端工具列表：", available_tools)

        # 循环工具调用
        while True:
            # 请求模型处理
            responce = await self.client.chat.completions.create(
                model=self.model,
                messages=messages[-8:],      # 取历史8轮消息以免上下文过长
                tools=available_tools,
                tool_choice="auto",
                max_tokens=8192,
                temperature=0,
                stream=False,
                timeout=60
            )
            print("模型响应：", responce)

            # 检查是否需要调用工具
            if responce.choices[0].finish_reason == "tool_calls":
                tool_calls = responce.choices[0].message.tool_calls
                print("工具调用请求：", tool_calls)
                for tool_call in tool_calls:
                    original_tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    # 根据工具名称找到对应的服务端
                    server_info = self.tools_map.get(original_tool_name)
                    if not server_info:
                        raise ValueError(f"未找到工具 {original_tool_name} 对应的服务端")
                    server_id, _ = server_info
                    session = self.sessions[server_id]["session"]
                    print(f"\n调用工具 {original_tool_name} (服务端：{server_id}) 参数：{tool_args}\n")
                    tool_result = await session.call_tool(original_tool_name, tool_args)
                    print("tool_result:", tool_result)
                    # 将工具调用结果添加到消息历史中
                    result.append(tool_result.content[0].text)
                # 用户问题与工具得到的答案拼在一起组成上下文
                messages=([{"role": "user", "content":f"原始问题：{messages}\n工具结果：{json.dumps(result)}"}])
            else:
                # 没有工具调用直接返回响应
                return responce.choices[0].message.content

    async def chat_loop(self):
        """运行交互式聊天循环"""
        print("Multi MCP客户端已启动，输入exit退出")
        while True:
            try:
                query = input("问：").strip()
                if query.lower() == "exit":
                    break
                responce = await  self.process_query([{"role": "user", "content": query}])
                print(f"AI回复：{responce}")
            except Exception as e:
                print(f"发生错误：{str(e)}")

    async def clean(self):
        """清理所有的资源"""
        await self.exit_stack.aclose()
        self.sessions.clear()
        self.tools_map.clear()

async def main():
    # 初始化MCP客户端
    client = MCPClient()
    server_url = "127.0.0.1"
    try:
        # 连接数据库分析MCP服务器
        await client.connect_to_server(
            "search_dn_mcp",
            f"http://{server_url}:9004/sse",
            "sse"
        )

        # 连接Python代码执行图形数据分析MCP服务器
        await client.connect_to_server(
            "python_chart_mcp",
            f"http://{server_url}:9002/mcp",
            "streamable-http"
        )

        # 连接机器学习数据分析MCP服务器
        await client.connect_to_server(
            "machine_learning_mcp",
            f"http://{server_url}:9003/mcp",
            "streamable-http"
        )

        # 列出可用工具
        await client.list_tools()

        # 运行交互式循环聊天
        await client.chat_loop()


    finally:
        # 清理资源
        await client.clean()


if __name__ == "__main__":
    asyncio.run(main())