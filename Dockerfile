FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制后端代码
COPY backend/ ./backend/

# 复制前端
COPY frontend/ ./frontend/

# 创建数据目录
RUN mkdir -p data

# 暴露端口
EXPOSE 8000

# 启动（working dir 设为 backend，保证相对导入正常）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "backend"]
