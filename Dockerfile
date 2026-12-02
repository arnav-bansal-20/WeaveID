FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --gid 10001 weaveid \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin weaveid

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=weaveid:weaveid scripts/ ./scripts/
RUN mkdir -p /app/data && chown weaveid:weaveid /app/data

USER 10001:10001

CMD ["python", "scripts/download_datasets.py"]
