FROM python:3.11-slim

# Prevent python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

WORKDIR /app

# Install system dependencies needed for sqlite3 FTS5
RUN apt-get update && apt-get install -y --no-install-recommends \
    sqlite3 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY cloud_legal_agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code and canonical templates
COPY cloud_legal_agent/templates/ /app/templates/
COPY cloud_legal_agent/config.py \
     cloud_legal_agent/db_retriever.py \
     cloud_legal_agent/drafting_engine.py \
     cloud_legal_agent/firebase_client.py \
     cloud_legal_agent/agent_engine.py \
     cloud_legal_agent/audio_transcriber.py \
     cloud_legal_agent/memory_store.py \
     cloud_legal_agent/security.py \
     cloud_legal_agent/bot.py ./

# Ensure corpus.db is bundled in the container image
# Note: when building from repository root, run:
# docker build -t legal-advisor-bot -f cloud_legal_agent/Dockerfile .
COPY corpus.db /app/corpus.db

EXPOSE 8080

CMD ["python", "bot.py"]
