FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y pkg-config default-libmysqlclient-dev build-essential libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libffi-dev && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]