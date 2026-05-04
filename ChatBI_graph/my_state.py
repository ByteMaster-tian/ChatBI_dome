from typing import TypedDict, Annotated, List
from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages

class BIState(TypedDict):
    # 手动管理消息
    messages: Annotated[list[AnyMessage], add_messages]