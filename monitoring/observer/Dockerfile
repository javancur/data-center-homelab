FROM python:3.12.12-slim
WORKDIR /app
RUN pip install --no-cache-dir 'psycopg[binary]==3.2.12'
COPY server.py .
USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python", "server.py"]
