# --------------------------------------------------------------
# Basis‑Image – python‑slim (klein, aber enthält pip)
# --------------------------------------------------------------
FROM python:3.11-slim

# System‑Pakete, die OpenCV/ffmpeg benötigen
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Quellcode & requirements kopieren
COPY ../src/ ./src/
COPY ../requirements.txt .

# Python‑Abhängigkeiten installieren
RUN pip install --no-cache-dir -r requirements.txt

# Standard‑Befehl (kann von docker‑compose überschrieben werden)
CMD ["python3", "src/drone_rx.py"]
