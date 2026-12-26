# Build from the root of the repository: docker build -f backend/Dockerfile .
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY backend/data backend/data
# The backend writes uploaded bills and the SQLite file here.
# A public server sets ARCHITEC_STORAGE_DIR to /storage and mounts a volume there.
RUN useradd --create-home app && mkdir -p backend/data/uploads /storage && chown -R app backend/data /storage
USER app
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
