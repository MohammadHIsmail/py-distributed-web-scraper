FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY scraper ./scraper
RUN pip install --no-cache-dir '.[api]'
COPY migrations ./migrations
COPY config ./config
RUN useradd -m app
USER app