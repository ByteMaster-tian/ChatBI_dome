# 操作手册

## 一、导入python运行环境
>在这里提供两种环境配置方式，uv方式以及conda方式，一般来将推荐使用uv构建环境，因为conda构建环境比较重。

```shell
# uv方式构建环境
# 1、进入项目目录，在命令行
# 2、创建uv环境
uv venv --python 3.10

# 3、激活虚拟环境
.venv\Scripts\activate.bat  # Windows CMD
source .venv/bin/activate   # macOS / Linux

# 4、安装 requirements.txt 中的依赖
uv pip install -r requirements.txt
```

```shell
# conda构建环境
conda env create -f environment.yml
```

# 二、配置前置数据以及大模型
projec_data目录下有多个excel文件，其中有多个表；将这些表导入到关系型数据库中建议导入到mysql中因为本项目中使用的是mysql连接包。


**特别注意：excel中表名导入数据库表之后对应的表字段注释一定要标注清楚，方便后续大模型理解。**

找到.env文件对其中大模型相关配置信息进行配置：
```shell
DASHSCOPE_API_KEY="阿里千问密钥"
DASHSCOPE_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
DEEPSEEK_API_KEY="deepseek密钥"
DEEPSEEK_BASE_URL="https://api.deepseek.com"
DB_NAME="数据库用户名称"
DB_PASSWORD="数据库密码"
DB_HOST="127.0.0.1"
DB_PORT="3306"
DB="business"
IMAGE_DIR="图片报表存放位置"
```
需要给千问以及deepseek上供20-30元才能调用他们的API。（想要换GPT等其他国外模型也可以）
# 三、启动MCP服务
运行ChatBI/smart_data_analysis_assistant/mcp_server目录下的所有文件：
注意：[multi_mcp_client.py](smart_data_analysis_assistant/mcp_server/multi_mcp_client.py)和[public_function.py](smart_data_analysis_assistant/mcp_server/public_function.py)不需要启动这些是测试方法
![img.png](assat/img.png)
![img_1.png](assat/img_1.png)
![img_2.png](assat/img_2.png)
等等依次全部启动。

# 四、启动主程序测试运行效果
执行程序：ChatBI/ChatBI_graph/execute_graph.py
```text
问题实例：
    #查询健身手套价格是多少
    #查询运动类商品有多少
    #查询用户王一珂的在线平均时长为多久 她的在线平均时长为多久
    #运动用品平均价格与食品平均价格哪个高
    #抽纸近12个月的总销量和洗手液的总销量哪个更高
    #分析一下王一珂的用户画像，通过其购买的物品、职业和个人描述的数据来分析
    #王一珂和梦彤的消费习惯有什么不同
    #查询一下保鲜袋历史12个月的销量，基于此预测一下未来的销量
    #我想写一段冒泡排序 写一段python代码，实现冒泡排序
    #王一珂的在线平均时长为多久
    #查询商品洗碗布的月销量数据，实现绘制一张以月为维度的销量柱状图
    #查询商品洗碗布的月销量数据，绘制一张以月为维度的销量柱状图
    #查询银耳的用户评论和星级数据，并分析评论好坏与星级两者的相关性，是否是星级越高用户越满意
```
问题查询演示截图：
问题：查询健身手套价格是多少
![img_3.png](assat/img_3.png)

问题：查询商品洗碗布的月销量数据，绘制一张以月为维度的销量柱状图
![img_4.png](assat/img_4.png)
![img_5.png](assat/img_5.png)
