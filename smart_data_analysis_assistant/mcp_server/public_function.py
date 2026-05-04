import os
import sys
sys.path.append("/Users/darker/Python_project/ChatBI/smart_data_analysis_assistant/mcp_server")
from dotenv import load_dotenv
load_dotenv()
from openai import AsyncOpenAI
import asyncio

# 定义大模型调用函数，处理文本模型生成任务
async def LLM_replay(message):
    """
    prompt_template:大模型调用的提示词模板
    message:大模型调用的用户输入
    """
    llm_client = AsyncOpenAI(api_key=os.getenv("DASHSCOPE_API_KEY"), base_url=os.getenv("DASHSCOPE_BASE_URL"))
    result = await llm_client.chat.completions.create(
        model="qwen-plus",
        messages=[{
            "role": "user",
            "content": message
        }],
        max_tokens=8192,
        temperature=0
    )

    return result.choices[0].message.content