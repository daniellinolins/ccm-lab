FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ingestion.py embeddings.py retrieval.py rag.py conference.py agent.py workflow.py jobs.py worker.py evaluate.py master.py library_docs.py .
COPY static ./static
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "2", "--timeout", "1920", "app:app"]
