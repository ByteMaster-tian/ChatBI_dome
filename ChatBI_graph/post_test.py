import requests

server_api_url = "127.0.0.1"
api_url = f"http://{server_api_url}:9008/chatbi_service"

input_message = {
    "user_id": "ABC",
    "message": "面包和鱿鱼丝哪个贵",
    "history": []
}

result = requests.post(api_url, json=input_message, timeout=1000)
print("result:", result.json())


input_message={
    "user_id":"ABC",
    "message":"查询一下瓜子的单价", #你好 查询一下瓜子的单价 查询一下瓜子的单价 面包和鱿鱼丝哪个贵
    "history":[{"role":"user","content":"面包和鱿鱼丝哪个贵"},{"role":"assistant","content":"面包贵一些"}]
}
result=requests.post(api_url,json=input_message,timeout=20000)
print("result:",result.json())