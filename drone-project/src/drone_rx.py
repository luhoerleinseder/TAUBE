cat > ~/drone-project/src/drone_rx.py <<'EOF'
#!/usr/bin/env python3
"""
Drone‑Receiver (RX) – Simuliert das, was auf der TAUBE‑Drohne läuft.
* UDP‑basiertes LoRa‑Emulations‑Protokoll (ARM, DIS, PKT)
* Motor‑Steuerung über mock‑PCA9685 (I²C)
* Video‑Stream über ffmpeg (RTP) – Test‑Pattern
"""

import socket
import struct
import threading
import subprocess
import time
import sys
import os

# --------------------------------------------------------------
# 1️⃣ Import‑Block: echte Bibliotheken oder Mocks
# --------------------------------------------------------------
try:
    import spidev                 # reale Bibliothek
    import RPi.GPIO as GPIO       # reale Bibliothek
    import busio, board           # reale Bibliothek für I²C
    from picamera2 import Picamera2  # reale Bibliothek für Kamera
except Exception:  # Falls wir auf dem Pi ohne HW laufen → Mocks benutzen
    from src.mock_hw import MockSPI as spidev_SpiDev
    from src.mock_hw import MockGPIO as GPIO
    from src.mock_hw import MockI2C as busio_I2C
    from src.mock_hw import MockCamera as Picamera2

# --------------------------------------------------------------
# 2️⃣ LoRa‑Empfänger (UDP‑basiert)
# --------------------------------------------------------------
class LoraRX:
    """Hört auf UDP‑Port 4422 und dekodiert die 6‑Byte‑Pakete."""
    PORT = 4422
    BUF_SIZE = 1024

    def __init__(self, host="0.0.0.0"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, self.PORT))
        print(f"[LORA] Listening on {host}:{self.PORT}")

    def recv_packet(self):
        data, addr = self.sock.recvfrom(self.BUF_SIZE)
        if len(data) < 6:
            print("[LORA] Unter‑minimale Paketgröße")
            return None, None
        # Paketstruktur: 1‑Byte‑Typ + 5‑Byte‑Payload
        pkt_type = data[0]
        payload = data[1:6]
        return pkt_type, payload

# --------------------------------------------------------------
# 3️⃣ Motor‑Controller (PCA9685 über I²C)
# --------------------------------------------------------------
class MotorController:
    """Steuert 4 Motoren (Channels 0‑3) über die PCA9685‑Leiste."""
    def __init__(self, address=0x40, busnum=1):
        # I²C‑Bus öffnen (Mock oder real)
        self.i2c = busio_I2C('SCL', 'SDA')
        from adafruit_pca9685 import PCA9685
        self.pca = PCA9685(self.i2c, address=address)
        self.pca.frequency = 50  # typische Servo‑Frequenz
        print("[MOTOR] PCA9685 initialisiert (Adresse 0x{:02X})".format(address))

    def set_speed(self, channel: int, value: int):
        """
        Setzt den PWM‑Wert für einen Motor.
        value: 0 – 4095 (12‑Bit)
        """
        if not (0 <= channel <= 15):
            raise ValueError("Channel muss 0‑15 sein")
        if not (0 <= value <= 4095):
            raise ValueError("PWM‑Wert muss 0‑4095 sein")
        self.pca.channels[channel].duty_cycle = value
        print(f"[MOTOR] Channel {channel} → PWM {value}")

    def stop_all(self):
        for ch in range(4):   # wir benutzen nur 0‑3
            self.set_speed(ch, 0)
        print("[MOTOR] Alle Motoren gestoppt")

# --------------------------------------------------------------
# 4️⃣ Video‑Streamer (ffmpeg‑Test‑Pattern → RTP)
# --------------------------------------------------------------
class VideoStreamer:
    """
    Startet ffmpeg, das ein Test‑Pattern (640×480 @ 30 fps) erzeugt
    und über RTP (UDP) auf localhost:5600 sendet.
    """
    def __init__(self, port=5600):
        self.port = port
        self.process = None

    def start(self):
        cmd = [
            "ffmpeg",
            "-re",
            "-f", "lavfi",
            "-i", "testsrc=size=640x480:rate=30",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "zerolatency",
            "-f", "rtp",
            f"rtp://127.0.0.1:{self.port}"
        ]
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        print(f"[VIDEO] ffmpeg gestartet → RTP @ rtp://127.0.0.1:{self.port}")

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process.wait()
            print("[VIDEO] ffmpeg beendet")

# --------------------------------------------------------------
# 5️⃣ Haupt‑Logik (Thread für LoRa + Video‑Thread)
# --------------------------------------------------------------
class DroneReceiver:
    def __init__(self):
        # GPIO‑Setup (Mock oder real)
        GPIO.setmode(GPIO.BCM)
        # (Falls du später echte Pins nutzt, hier konfigurieren)
        self.lora = LoraRX()
        self.motors = MotorController()
        self.video = VideoStreamer()
        self.armed = False
        self.running = True

    def handle_packet(self, pkt_type: int, payload: bytes):
        """
        pkt_type: 0x01 = ARM, 0x02 = DIS, 0x03 = PKT (Payload 5 Byte)
        """
        if pkt_type == 0x01:          # ARM
            self.armed = True
            print("[CTRL] ARMED")
        elif pkt_type == 0x02:        # DISARM
            self.armed = False
            self.motors.stop_all()
            print("[CTRL] DISARMED")
        elif pkt_type == 0x03:        # PKT – 5‑Byte‑Steuerdaten
            if not self.armed:
                print("[WARN] PKT erhalten, aber Drohne nicht bewaffnet")
                return
            # Beispiel‑Interpretation: 4 Motor‑Werte (0‑255) + 1‑Byte‑Checksumme
            motor_vals = payload[:4]
            checksum = payload[4]
            if (sum(motor_vals) & 0xFF) != checksum:
                print("[WARN] Checksum‑Fehler")
                return
            # PWM‑Wert von 0‑255 → 0‑4095 skalieren
            for ch, val in enumerate(motor_vals):
                pwm = int(val / 255 * 4095)
                self.motors.set_speed(ch, pwm)
            print(f"[CTRL] PKT → Motorwerte {list(motor_vals)}")
        else:
            print(f"[WARN] Unbekannter Pakettyp: 0x{pkt_type:02X}")

    def loRa_thread(self):
        while self.running:
            try:
                pkt_type, payload = self.lora.recv_packet()
                if pkt_type is None:
                    continue
                self.handle_packet(pkt_type, payload)
            except Exception as e:
                print("[ERROR] LoRa‑Thread:", e)

    def start(self):
        # Video‑Thread starten
        self.video.start()
        # LoRa‑Thread starten
        t = threading.Thread(target=self.loRa_thread, daemon=True)
        t.start()
        print("[SYSTEM] DroneReceiver läuft – drücke Ctrl‑C zum Stoppen")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[SHUTDOWN] Beende alles …")
            self.running = False
            self.video.stop()
            self.motors.stop_all()
            GPIO.cleanup()
            sys.exit(0)


if __name__ == "__main__":
    dr = DroneReceiver()
    dr.start()
EOF
