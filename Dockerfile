FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -m app && mkdir -p /app/data && chown app /app/data
COPY alembic.ini ./
COPY migrations ./migrations
USER app
EXPOSE 8000
CMD ["devteam", "serve", "--host", "0.0.0.0", "--port", "8000"]
