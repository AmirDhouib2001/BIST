FROM python:3.12-slim

WORKDIR /app

# Dépendances système (psycopg2, reportlab)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Caches RAG / arXiv (montés en volume en dev)
RUN mkdir -p .rag_cache .arxiv_cache reports

ENV CREWAI_TELEMETRY_OPT_OUT=true

EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
