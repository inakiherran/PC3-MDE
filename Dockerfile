FROM python:3.11-slim

WORKDIR /app

# Evita bytecode y buffers en logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Instala dependencias del sistema mínimas
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Instala dependencias de Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia el código de la API
COPY app ./app
COPY main.py .

EXPOSE 80

CMD ["waitress-serve", "--port=80", "--call", "app:create_app"]
