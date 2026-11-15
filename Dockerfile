# UNTESTED: written without a running Docker daemon. See PROGRESS.md.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
COPY evaluation ./evaluation
RUN pip install --no-cache-dir opencv-python-headless numpy psutil fastapi uvicorn
# YOLO is optional and large; build with --build-arg WITH_YOLO=1 to include it.
ARG WITH_YOLO=0
RUN if [ "$WITH_YOLO" = "1" ]; then pip install --no-cache-dir ultralytics; fi
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["python", "-m", "app.web", "--db", "/data/incidents.db", "--host", "0.0.0.0", "--port", "8000"]
