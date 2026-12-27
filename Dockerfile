FROM python:3.13.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
RUN useradd --create-home app && mkdir data reports outbox && chown app:app data reports outbox
COPY . .
USER app
CMD ["python","-m","uvicorn","api:app","--host","0.0.0.0","--no-access-log"]
