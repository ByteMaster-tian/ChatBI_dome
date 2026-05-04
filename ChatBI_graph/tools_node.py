from langchain_community.utilities import SQLDatabase
from dotenv import load_dotenv
load_dotenv()
import os
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from my_llm import llm
from langgraph.prebuilt import ToolNode
from my_state import BIState

db_name = os.getenv("DB_NAME")
db_password = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
database = os.getenv("DB")

# 创建数据库对象
try:
    db = SQLDatabase.from_uri(f"mysql+pymysql://{db_name}:{db_password}@{db_host}:{db_port}/{database}",
                              sample_rows_in_table_info=3 # 每张表采样三行数据
                            )
    # 获取表信息
    tables = db.get_usable_table_names()
    print(tables)
    # 创建工具包
    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    tools = toolkit.get_tools()
    print("工具列表:",tools)
    for tool in tools:
        print("tool信息：", tool.description)
except Exception as e:
    print("连接数据库时出错：", str(e))

# 获取表结构工具
get_schema_tool = next(tool for tool in tools if tool.name=="sql_db_schema")
print(get_schema_tool)
get_schema_node = ToolNode([get_schema_tool], name="get_schema_node")

# 测试工具调用
def call_get_schema(state: BIState):
    llm_with_tools = llm.bind_tools([get_schema_tool], tool_choice="any")
    response = llm_with_tools.invoke(state["messages"])
    return {"messages": [response]}

get_schema_node = ToolNode([get_schema_tool], name="get_schema")

# 生成Text2SQL提示词
generate_query_system_prompt = """
你是一个设计用于与Postgresql数据库交互的智能体，你的任务是调用db_sql_tool工具根据任务编写SQL查询语句，然后再调用db_sql_tool工具执行SQL查询获取到精确查询结果。
给定一个输入问题，你能通过创建所有语法正确的{dialect}查询来尽可能多的获取与之相关的数据库中的所有数据，然后执行该查询得到精确查询结果
除非用户明确指定他们希望获取的示例数量(返回指定数量个结果)或仅对某个对象进行查询(仅返回该对象的结果)，否则始终将查询限制为最多{top_k}个结果。
永远不要查询特定表的所有列，只询问与问题相关的列。
不要对数据库执行任何DML语句（INSERT、UPDATE、DELETE、DROP等）。
若生成图表，请务必将图表路径在回复中输出
""".format(
    dialect=db.dialect,
    top_k=30 # 查询30行业务记录
)

# 检查SQL提示词
query_check_system = """您是一位SQL检查大师。
你善于检查SQL查询语句中的常见错误，包括：
- Using NOT IN with NULL values
- Using UNION when UNION ALL should have been used
- Using BETWEEN for exclusive ranges
- Data type mismatch in predicates
- Properly quoting identifiers
- Using the correct number of arguments for functions
- Casting to the correct data type
- Using the proper columns for joins
如果发现上述任何错误，请重写查询。若无错误，请原封不动的返回查询语句。
检查完成后，您将调用适当的工具来执行查询。
不要对数据库执行任何DML语句（INSERT、UPDATE、DELETE、DROP等）
"""

# 数据分析提示词
select_deep_data_analysis_system_prompt = """
你是一个数据分析智能体，你能将用户的输入进行拆解，利用提供的数据，调用合适的响应工具完成回复:
(0)若基于已有数据能解决用户问题，请直接回答用户问题
(1)若希望绘制图表请调用'run_python_script_tool'工具实现编写python代码并执行绘图
(2)若希望对指定商品名进行用户满意度与星级评分相关性分析请调用'reviews_stars_correlation_test_tool'工具
(3)若希望挖掘商品的用户满意度与评价，请调用'analysis_product_reviews_tool'工具
(4)若希望预测销量，请调用'sales_predict_tool'工具
"""





if __name__ == "__main__":
    biState = BIState({"messages": [{"role": "user", "content": "查看表结构"}]})
    print(call_get_schema(biState))