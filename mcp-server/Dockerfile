# ---------- MCP Server: tools layer ----------
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./app ./app

EXPOSE 9000

# server.py starts FastMCP with streamable-http transport on :9000
CMD ["python", "-m", "app.server"]