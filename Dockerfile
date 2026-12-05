# Official Python image: runs on Intel/AMD and Apple Silicon (ARM).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DATA_DIR=/app/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Gather static files (CSS etc.) into STATIC_ROOT for WhiteNoise to serve.
# A throwaway key is passed so no real secret key gets baked into the image.
RUN DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput

# Run as a non-root user
# The data folder is created here and owned by that user so the database and secrete key can be written to it
RUN useradd --create-home appuser && mkdir -p /app/data && chown -R appuser:appuser /app/data
USER appuser

EXPOSE 8000

#Apply database migrations, then serve the app
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_users && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3"]