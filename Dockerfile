FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY scope_engine ./scope_engine
COPY examples ./examples

RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 scope \
    && chown -R scope:scope /app

USER scope
ENTRYPOINT ["scope-plan"]
CMD ["--help"]
