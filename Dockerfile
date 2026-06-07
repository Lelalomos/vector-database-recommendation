FROM python:3.11-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace

COPY vector_db/requirements-qdrant.txt /tmp/requirements-qdrant.txt

RUN pip install --no-cache-dir -r /tmp/requirements-qdrant.txt

COPY . /workspace

CMD ["pytest", "-q", "tests/test_qdrant_integration.py", "tests/test_qdrant_csv_import.py", "tests/test_qdrant_auth.py"]
