FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libraqm0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV HOST=0.0.0.0 HF_HOME=/app/models
CMD ["python", "-m", "studio", "serve"]
