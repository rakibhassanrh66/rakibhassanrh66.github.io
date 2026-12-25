# Build from the repository root: docker build -f server/Dockerfile .
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server/ .
COPY src/data/content.json .
RUN SECRET_KEY=build python manage.py collectstatic --noinput && useradd -r app && mkdir -p /data/media /data/private && chown -R app /data
USER app
CMD ["gunicorn", "config.wsgi", "-b", "0.0.0.0:8000", "-w", "2", "--threads", "8", "--timeout", "600", "--access-logfile", "-"]
