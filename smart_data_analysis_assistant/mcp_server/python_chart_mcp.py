"""
python绘图mcp
工具1:实现运行一段python script脚本代码，根据生成结果的不同输出不同的内容（1.文本输出，2.图像输出）
工具2：根据绘图需求将提供的数据转成python matplotlib库写的绘图代码，如果当前数据不足以生成绘图代码请勿调用
"""
import json
import sys
from pathlib import Path
from turtledemo.chaos import plot

import matplotlib.pyplot as plt
import asyncio
import uuid
from public_function import LLM_replay

from fontTools.ttLib.woff2 import bboxFormat

sys.path.append("/Users/darker/Python_project/ChatBI/smart_data_analysis_assistant/mcp_server")
import os
from mcp.server import FastMCP
from dotenv import load_dotenv
load_dotenv()

# 定义mcp服务
mcp = FastMCP(name="python_chart_mcp", instructions="Python绘图工具MCP", host="0.0.0.0", port=9002)

# 获取图片存储路径并保证路径存在，不存在创建
image_dir = os.getenv("IMAGE_DIR")
IMAGE_STORAGE_DIT = Path(image_dir)
IMAGE_STORAGE_DIT.mkdir(exist_ok=True)

# 将输出内容格式化为JSON字符串
def format_output(content):
    return json.dumps(content, ensure_ascii=False)

# 保存当前所有matplotlib图形到文件中
def save_matplotlib_figures():
    for i in plt.get_fignums():
        fig = plt.figure(i)
        image_name = f"figure_{uuid.uuid4().hex}.png"
        image_path = IMAGE_STORAGE_DIT/image_name
        # 保存图片
        fig.savefig(image_path, format="png", bbox_inches="tight")
        image_path = str(image_path.absolute())
    return image_path

# 准备可序列化的输出数据
def prepare_output_data(variables, env):
    output = {}
    for var in variables:
        try:
            output[var] = str(env[var])
        except Exception as e:
            output[var] = f"<无法序列化对象:{type(env[var]).__name__}>"
    return output

"""
实现运行一段python script脚本，根据生成的不同结果输出不同的内容
1、做计算写python代码做计算
2、绘制统计图
3、执行python代码
"""
@mcp.tool()
async def run_python_script_tool(script_content: str):
    """
    执行用户提供的python代码，并返回执行结果或生成图片路径
    :param script_content: 需要执行的python代码字符串
    :return:代码最终执行结果或者生成图片的路径
    """
    # 获取执行环境的全局变量
    execution_env = globals().copy()
    execution_env.update({
        "plt": plt,
        "__name__": "__main__"
    })
    try:
        #一阶段，表达式求值尝试
        try:
            evaluated_result = eval(script_content, execution_env)
            print("xxx:", evaluated_result)
            # 检查是否有活动的matplotlib图形
            if plt.get_fignums():
                image_path = save_matplotlib_figures()
                plt.close("all")
                if image_path:
                    return format_output(f"根据您的要求生成的统计图路径：{image_path}")
            return format_output(str(evaluated_result))
        except Exception as e:
            pass

        # 第二阶段：记录执行前的环境状态
        pre_executim_env = set(execution_env.keys())
        try:
            exec(script_content, execution_env)
        except Exception as e:
            plt.close("all")
            return format_output(f"执行过程中发生错误：{str(e)}")
        # 检查是否有活动的matplotlib图形，如果有则返回图片所在路径
        if plt.get_fignums():
            image_path = save_matplotlib_figures()
            plt.close("all")
            return format_output(f"根据您的要求生成的统计图路径:{image_path}")

        #第三阶段，分析执行后的环境变化
        post_execution_vars = set(execution_env.keys())
        created_vars = post_execution_vars - pre_executim_env

        # 处理执行结果
        output = {}
        if created_vars:
            output["variables"] = prepare_output_data(created_vars, execution_env)

        if not output:
            return format_output("代码执行完成，未产生新的变量或图片")
        return format_output(output)

    except Exception as e:
        plt.close("all")
        print(format_output(f"系统错误：{str(e)}"))

@mcp.tool()
async def translate_to_python_plot_script(graph_demand:str, data_desc:str)->str:
    """
    根据绘图需求，将提供数据转成python matplotlib库写的绘图代码,如果当前数据不足以生成绘图代码请勿调用
    :param graph_demand:绘图的需求，如：绘制一张折线图,出具一张饼图
    :param data_desc:可以支持实现绘制统计图的数据描述
    :return:一段可以执行的python绘图代码
    """
    prompt = f"""你是一个python绘图代码生成大师,你善于根据当前用户提供的数据，依据用户的绘图需求生成可执行的python绘图代码，必须通过matplotlib库实现。
        注意：(1)若没有提供合适的数据完成绘图代码生成，请返回:我无法生成绘图代码 (2) 请勿生成需求要求外的代码，请勿生成非绘图代码。(3) 你的任务仅仅是生成可执行python代码，请勿做任何分析或解释。(4)并保证起代码生成的图片能够很好的现实中文不回出现乱码
        举例1:
        输入:
        用户需求:请根据销量数据生成一张销量折线图
        数据:12个月的销量数据[30,50,70,50,80,55,30,50,70,50,80,55]
        输出:import matplotlib.pyplot as plt
    from matplotlib import font_manager
    import numpy as np
    def pick_chinese_font():
        candidates = [
            'PingFang SC',  
            'Hiragino Sans GB',  
            'STHeiti',
            'Heiti SC',
            'Arial Unicode MS',
            'Noto Sans CJK SC',
            'Source Han Sans SC',
            'SimHei',
            'Microsoft YaHei',
            'WenQuanYi Zen Hei',
        ]
        installed = {{f.name for f in font_manager.fontManager.ttflist}}
        for font in candidates:
            if font in installed:
                return font
        return None

    cn_font = pick_chinese_font()
    if cn_font:
        plt.rcParams['font.family'] = [cn_font, 'DejaVu Sans']
    else:
        print('未找到可用中文字体，请先安装中文字体，如 Noto Sans CJK SC')

    plt.rcParams['axes.unicode_minus'] = False
    sales_data = [30, 50, 70, 50, 80, 55, 30, 50, 70, 50, 80, 55]
    months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
    plt.figure(figsize=(10, 6))  # 设置图表大小
    plt.plot(months, sales_data, marker='o', color='#4CAF50', linewidth=2, markersize=8)
    plt.title('2023年每月销量趋势', fontsize=16, pad=20)
    plt.xlabel('月份', fontsize=12)
    plt.ylabel('销量(件)', fontsize=12)
    plt.ylim(0, max(sales_data) + 10)
    for x, y in zip(months, sales_data):
        plt.text(x, y + 2, str(y), ha='center', va='bottom', fontsize=10)
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.tight_layout()
        举例2:
        输入:
        用户需求:请根据订单数据绘制一张每个产品的销售分布饼图
        数据:需要查询订单表的数据
        输出:我无法生成绘图代码


        输入:
        用户需求:{graph_demand}
        数据:{data_desc}
        输出:"""
    code_reault = await LLM_replay(message=prompt)
    if "无法生成" in code_reault:
        return "数据不够，需要从数据库中查询获取更多的数据"
    return code_reault.strip()

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
