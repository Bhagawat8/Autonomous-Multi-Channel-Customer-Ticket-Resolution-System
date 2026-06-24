# Stage 1: Build the React frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Stage 2: Create the production Python runtime
FROM python:3.12-slim
WORKDIR /app

# Copy python dependencies and package files
COPY pyproject.toml requirements.txt README.md ./
COPY apex_agent ./apex_agent

# Install dependencies and local package in editable mode
RUN pip install --no-cache-dir -r requirements.txt \
  && pip install --no-cache-dir .

# Copy static frontend files built in Stage 1
COPY --from=frontend-builder /app/static ./static

# Copy database resources and data files
COPY data/ ./data/

ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "apex_agent.web.main"]
