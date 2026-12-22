# Image dasar relatif minimal
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/cafe.db

# Buat user non-root (least privilege), tanpa shell login
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app

# Install dependency dulu agar layer ter-cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app . .

# Folder data database, hanya dapat ditulis oleh user app
RUN mkdir -p /data && chown app:app /data

USER app
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/')" || exit 1

# SECRET_KEY, ADMIN_PASSWORD, USER_PASSWORD diberikan saat runtime (bukan di image)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
