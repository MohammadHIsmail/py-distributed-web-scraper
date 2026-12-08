ARG PLAYWRIGHT_VERSION=1.49.0
FROM mcr.microsoft.com/playwright/python:v${PLAYWRIGHT_VERSION}-noble
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY scraper ./scraper
RUN pip install --no-cache-dir '.[worker]'
COPY migrations ./migrations
COPY config ./config
COPY prompts ./prompts
COPY graph ./graph