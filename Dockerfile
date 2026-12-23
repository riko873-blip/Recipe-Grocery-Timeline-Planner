FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web .
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MEAL_DB=/data/meals.db
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server server
COPY --from=web /web/dist web/dist
EXPOSE 9930
HEALTHCHECK --interval=60s --timeout=10s --start-period=60s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9930/api/health', timeout=8)"]
CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "9930", "--no-access-log"]
