from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from build_graph import make_graph

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# 定义消息体
class UserInput(BaseModel):
    user_id: str
    message: str
    history: list[dict]

@app.post("/chatbi_service")
async def chatbi_service(user_input: UserInput):
    print("user_input:", user_input)
    user_id = user_input.user_id
    user_message = user_input.message
    history = user_input.history

    history.append({"role": "user", "content": user_message})
    print(f"用户ID:{user_id}, 本轮输入：{user_message},历史记录：{history}")

    async with make_graph() as graph:
        print("成功创建图")
        async for event in graph.astream({"messages": history},
                                         stream_mode="values"):
            print("event:", event)
            messages = event.get("messages")
            event["messages"][-1].pretty_print()
            if messages:
                if isinstance(messages, list):
                    message = messages[-1]
                if message.__class__.__name__ == "AIMessage":
                    if message.content and not message.tool_calls:
                        result = message.content
                        print("本轮回复：",result)
                        return {"result": result}
                else:
                    print("中间处理消息：", message)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9008)