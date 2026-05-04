from langchain_core.messages import AIMessage

from build_graph import make_graph
import asyncio

#设置同一个是thread_id的对话
thread_config={"configurable":{"thread_id":"session_1"}}
whole_history=[] #存储纯文本会话消息

async def run_graph():
    """执行工作流"""
    async with make_graph() as graph:
        while True:
            user_input = input("用户输入：")
            whole_history.append({"role":"user", "content": user_input})

            final_text = None
            if user_input.lower() in ["q", "exit", "quit"]:
                print("对话结束")
                break
            else:
                print("本轮输入消息:", whole_history)
                # event_message_list = whole_history
                async for event in graph.astream({"messages": whole_history.copy()},
                                                 stream_mode="values"):
                    last_msg = event["messages"][-1]
                    print("当前事件结果：",last_msg.content)

                    # 当前事件不是工具类消息则更新历史记录
                    if last_msg.content and isinstance(last_msg,AIMessage) and not last_msg.tool_calls:
                        final_text = last_msg.content if isinstance(last_msg.content, str) else str(last_msg.content)
                    if final_text:
                        whole_history.append({"role":"assistant", "content": final_text})

                #     event_message_list.append(event["messages"][-1])
                # print("="*100)
                # print(event_message_list)

if __name__ == "__main__":
    asyncio.run(run_graph())