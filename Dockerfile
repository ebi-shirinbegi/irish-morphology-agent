FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml prepare.sh data.sha256 ./
COPY configs ./configs
COPY src ./src
COPY scripts ./scripts
COPY examples ./examples

ENV PYTHONPATH=/app/src
RUN sh prepare.sh

EXPOSE 8765
CMD ["uvicorn", "irish_agent.api_server:app", "--host", "0.0.0.0", "--port", "8765"]
