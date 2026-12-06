FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser
COPY incident_service incident_service
COPY memory_engine memory_engine
COPY dashboard dashboard
COPY demo_target demo_target
RUN mkdir -p /app/logs && chown appuser:appuser /app/logs
USER appuser
EXPOSE 8000
CMD ["uvicorn", "incident_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
