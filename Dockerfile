FROM python:3.13-slim

LABEL org.opencontainers.image.source="https://github.com/CarterJSmith/KMS_Django"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app app \
    && mkdir -p /app/media /app/staticfiles \
    && chown -R app:app /app

COPY --chown=app:app . .

USER app

RUN python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=3", "--access-logfile=-", "--error-logfile=-", "core.wsgi:application"]
