FROM python:3.13.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 1000 --create-home opsledger
COPY --chown=opsledger:opsledger app.py policies.py grounding.py clarification.py operations.py wsgi.py ./
COPY --chown=opsledger:opsledger templates/ templates/
USER opsledger
ENV PORT=7860 OPS_DB=/home/opsledger/opsledger.sqlite3 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 wsgi:app"]
