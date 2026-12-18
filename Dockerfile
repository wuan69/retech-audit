# Demo container; do not deploy as a verified audit service.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AUDIT_MODE=mock
COPY requirements-khmt2.txt .
RUN pip install --no-cache-dir -r requirements-khmt2.txt
RUN useradd --create-home appuser
COPY --chown=appuser:appuser backend/ backend/
COPY --chown=appuser:appuser frontend/ frontend/
COPY --chown=appuser:appuser tests/ tests/
COPY --chown=appuser:appuser data/pricing_rules.json data/pricing_rules.json
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
