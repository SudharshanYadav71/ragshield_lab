FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/index.html .
COPY frontend/src src
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY sdk/python sdk/python
RUN uv sync --locked --no-dev
COPY backend backend
COPY docs/replay.json docs/replay.json
COPY --from=ui /ui/dist frontend/dist
CMD [".venv/bin/uvicorn","backend.app.main:create_app","--factory","--host","0.0.0.0"]
