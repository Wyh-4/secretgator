# SecretGator 网关中间件（自托管 LLM 数据过滤层）
FROM python:3.11-slim

WORKDIR /app

COPY requirements-gateway.txt ./
RUN pip install --no-cache-dir -r requirements-gateway.txt

COPY app ./app

# 全部配置走环境变量（见仓库根目录 .env.example）
EXPOSE 8766
CMD ["python", "-m", "app.gateway_server"]
