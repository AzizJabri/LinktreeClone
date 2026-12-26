FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Static files are baked into the image; the dummy values below exist only for this step.
RUN DJANGO_SECRET=build-only DATABASE_URL=sqlite:////tmp/build.db python manage.py collectstatic --noinput \
    && useradd --system app
USER app

ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn linktree.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --no-control-socket --access-logfile -"]
