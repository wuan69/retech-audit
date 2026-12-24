# Demo container; do not deploy as a verified audit service.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AUDIT_MODE=mock
COPY requirements-khmt2.txt requirements-ml.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements-khmt2.txt
RUN useradd --create-home appuser
COPY --chown=appuser:appuser backend/ backend/
COPY --chown=appuser:appuser frontend/ frontend/
COPY --chown=appuser:appuser scripts/launcher.py scripts/launcher.py
COPY --chown=appuser:appuser tests/ tests/
COPY --chown=appuser:appuser data/ data/
RUN mkdir -p /app/backend/data/audits && chown -R appuser:appuser /app/backend/data /app/data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import os,urllib.request as u;u.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/health',timeout=3)"
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
