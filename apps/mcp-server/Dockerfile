FROM python:3.14.6-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "mcp>=1.12,<2" "httpx>=0.28,<1"
COPY server.py .
USER 65532:65532
ENTRYPOINT ["python", "server.py"]
