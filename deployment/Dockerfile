FROM node:24-slim AS ui
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/index.html .
COPY frontend/src src
COPY independent_evaluation/study.mjs /build/independent_evaluation/study.mjs
COPY docs/evidence-defence/dated-facts-v1.json /build/docs/evidence-defence/dated-facts-v1.json
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY sdk/python sdk/python
RUN uv sync --locked --no-dev
COPY backend backend
COPY docs/replay.json docs/replay.json
COPY docs/evidence-defence/employee-study-v1.json docs/evidence-defence/employee-study-v1.json
COPY --from=ui /build/frontend/dist frontend/dist
CMD [".venv/bin/uvicorn","backend.app.main:create_app","--factory","--host","0.0.0.0"]
