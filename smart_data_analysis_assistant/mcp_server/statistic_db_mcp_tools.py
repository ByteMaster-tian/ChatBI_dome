"""
    TEXT2SQL 数据库查询MCP
    list_table_tools:获取表名、表字段及注释等信息
    db_sql_tool:执行SQL并返回数据库SQL执行结果
"""
import sys
sys.path.append("/Users/darker/Python_project/ChatBI/smart_data_analysis_assistant/mcp_server")
from mcp.server import FastMCP
from langchain_community.utilities import SQLDatabase
from dotenv import load_dotenv
import asyncio
import os
load_dotenv()

db_name = os.getenv("DB_NAME")
db_password = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
database = os.getenv("DB")

qwen_api_key = os.getenv("DASHSCOPE_API_KEY")

# 定义MCP服务
mcp = FastMCP(name="search_db_mcp", instructions="数据库查询MCP", host="0.0.0.0", port=9004)

# 定义数据库连接对象
db = SQLDatabase.from_uri(f"mysql+pymysql://{db_name}:{db_password}@{db_host}:{db_port}/{database}")

def get_table_commit():
    """
    获取数据库中所有的表及其字段注释信息
    :return: 表及表字段注释信息
    """
    # 查询SQL
    query = """
        SELECT
        t.TABLE_SCHEMA AS database_name,
        t.TABLE_NAME AS table_name,
        t.TABLE_COMMENT AS table_comment,
        c.ORDINAL_POSITION AS column_order,
        c.COLUMN_NAME AS column_name,
        c.COLUMN_TYPE AS column_type,
        c.IS_NULLABLE AS is_nullable,
        c.COLUMN_COMMENT AS column_comment
    FROM INFORMATION_SCHEMA.TABLES t
    JOIN INFORMATION_SCHEMA.COLUMNS c
        ON t.TABLE_SCHEMA = c.TABLE_SCHEMA
       AND t.TABLE_NAME = c.TABLE_NAME
    WHERE t.TABLE_SCHEMA = 'business'
      AND t.TABLE_TYPE = 'BASE TABLE'
    ORDER BY t.TABLE_NAME, c.ORDINAL_POSITION
    """

    # 执行SQL
    result = db._execute(query)

    # 解析查询结果，构建表结构信息
    tables = {}
    for row in result:
        tabel_name = row.get("table_name", "")
        tabel_comment = row.get("table_comment", "")
        column_name = row.get("column_name", "")
        column_type = row.get("column_type", "")
        column_comment = row.get("column_comment", "")
        if tabel_name not in tables:
            tables[tabel_name] = {
                "table_comment": tabel_comment,
                "column": []
            }
        tables[tabel_name]["column"].append({
            "column_name": column_name,
            "column_type": column_type,
            "column_comment": column_comment
        })

    return tables

# 构建MCP 工具
@mcp.tool()
async def list_tables_tool()->str:
    """
    输入是空字符串，返回数据库中的所有表及其结构信息，包括表和字段的注释
    :return:数据库中所有表及其结构的格式化字符串
    """
    tables = get_table_commit()
    result = []

    for table_name, table_info in tables.items():
        # 表信息
        table_str = f"表名：{table_name}"
        if table_info["table_comment"]:
            table_str += f" [注释：{table_info['table_comment']}]"

        # 表字段信息
        columns_str = []
        for column in table_info["column"]:
            col_str = f" - {column['column_name']}({column['column_type']})"
            if column['column_comment']:
                col_str += f"[注释：{column['column_comment']}]"
            columns_str.append(col_str)

        result.append(table_str+'\n'+'\n'.join(columns_str))
    return "\n\n".join(result)

# 构建SQL执行工具
@mcp.tool()
def db_sql_tool(query: str)->str:
    """
    执行SQL查询并返回结果。如果查询不正确，将返回错误信息；如果返回错误信息，将重写查询语句，检查后重试
    :param query:非空的要执行的SQL查询语句
    :return:查询结果或错误信息
    """
    result = db.run_no_throw(query)
    if not result:
        return "错误：查询失败。请修改查询语句后重试"
    else:
        return result

if __name__ == "__main__":
    mcp.run(transport="streamable-http")