FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY studio ./studio
RUN uv sync --frozen --no-dev

RUN groupadd --system --gid 1000 onto \
    && useradd --system --uid 1000 --gid onto --create-home onto \
    && mkdir -p /data \
    && chown -R onto:onto /data /app

ENV ONTO_MODE=server \
    ONTO_DATA=/data \
    UV_NO_SYNC=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

EXPOSE 8030
VOLUME ["/data"]
USER onto

# Chỉ chạy một worker: khoá ghi dữ liệu nằm trong tiến trình.
CMD ["uvicorn", "studio.app:app", "--host", "0.0.0.0", "--port", "8030", "--workers", "1"]
