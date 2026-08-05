FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV FLASK_APP=app.py
ENV DATABASE_PATH=/data/shimekiri_rescue.db
EXPOSE 5000

CMD ["python", "app.py"]
