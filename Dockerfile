FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN groupadd -r polargrid && useradd -r -g polargrid polargrid
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip install gunicorn psycopg2-binary
COPY . .
RUN python manage.py collectstatic --noinput --settings=config.settings || true
RUN chown -R polargrid:polargrid /app
USER polargrid
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health/')" || exit 1
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8080", "--workers", "3", "--timeout", "120", "--access-logfile", "-"]
