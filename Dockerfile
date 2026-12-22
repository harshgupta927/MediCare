FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system medicare \
    && useradd --system --gid medicare --home-dir /app medicare

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY --chown=medicare:medicare . .

RUN mkdir -p /app/media \
    && python manage.py collectstatic --noinput \
    && chown medicare:medicare /app /app/media

USER medicare

EXPOSE 8000

CMD ["sh", "-c", "test -n \"$SECRET_KEY\" || { echo 'SECRET_KEY must be set in .env'; exit 1; }; test -n \"$DATABASE_URL\" || { echo 'DATABASE_URL must be set to the existing Supabase PostgreSQL URL'; exit 1; }; exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile - --error-logfile - --timeout 60"]
