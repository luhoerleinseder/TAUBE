#!/usr/bin/env python3
"""
Drone‑Receiver (RX) – simuliert das, was auf der TAUBE‑Drohne läuft.
* UDP‑basiertes LoRa‑Emulations‑Protokoll (ARM, DIS, PKT)
* Motor‑Steuerung über mock‑PCA9685 (I²C)
* Video‑Stream über ffmpeg (RTP) – Test‑Pattern
"""

import socket, threading, subprocess, time, sys, os

# --------------------------------------------------------------
# 1️⃣ Import – echte Bibliotheken oder Mocks
# --------------------------------------------------------------
try:
    import spidev
    import RPi.GPIO as GPIO
    import busio, board
    from picamera2 import Picamera2
except Exception:
    # Sim‑Modus → Mocks aus src/mock_hw.py verwenden
    from src.mock_hw import MockSPI as spidev_SpiDev
    from src.mock_hw import MockGPIO as GPIO
    from src.mock_hw import MockI2C as busio_I2C
    from src.mock_hw import MockCamera as Picamera2

# --------------------------------------------------------------
# 2️⃣ LoRa‑Empfänger (UDP)
# --------------------------------------------------------------
class LoraRX:
    PORT = 4422
    BUF = 1024
    def __init__(self, host="0.0.0.0"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, self.PORT))
        print(f"[LORA] listening on {host}:{self.PORT}")

    def recv(self):
        data, _ = self.sock.recvfrom(self.BUF)
        if len(data) < 6:
            return None, None
        return data[0], data[1:6]

# --------------------------------------------------------------
# 3️⃣ Motor‑Controller (PCA9685)
# --------------------------------------------------------------
class MotorController:
    def __init__(self, address=0x40):
        self.i2c = busio_I2C('SCL', 'SDA')
        from adafruit_pca9685 import PCA9685
        self.pca = PCA9685(self.i2c, address=address)
        self.pca.frequency = 50
        print("[MOTOR] PCA9685 ready")

    def set(self, ch: int, val: int):
        if not (0 <= ch <= 15): raise ValueError("Channel 0‑15")
        if not (0 <= val <= 4095): raise ValueError("PWM 0‑4095")
        self.pca.channels[ch].duty_cycle = val
        print(f"[MOTOR] ch{ch}=PWM{val}")

    def stop_all(self):
        for c in range(4):
            self.set(c, 0)
        print("[MOTOR] all stopped")

# --------------------------------------------------------------
# 4️⃣ Video‑Streamer (ffmpeg‑Test‑Pattern → RTP)
# --------------------------------------------------------------
class VideoStreamer:
    def __init__(self, port=5600):
        self.port = port
        self.proc = None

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
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        print(f"[VIDEO] ffmpeg → rtp://127.0.0.1:{self.port}")

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait()
            print("[VIDEO] stopped")

# --------------------------------------------------------------
# 5️⃣ Haupt‑Logik
# --------------------------------------------------------------
class DroneReceiver:
    def __init__(self):
        GPIO.setmode(GPIO.BCM)          # mock oder real – kein Unterschied
        self.lora = LoraRX()
        self.motors = MotorController()
        self.video = VideoStreamer()
        self.armed = False
        self.running = True

    def handle(self, ptype, payload):
        if ptype == 0x01:               # ARM
            self.armed = True
            print("[CTRL] ARMED")
        elif ptype == 0x02:             # DISARM
            self.armed = False
            self.motors.stop_all()
            print("[CTRL] DISARMED")
        elif ptype == 0x03:             # PKT
            if not self.armed:
                print("[WARN] PKT, aber nicht ARMED")
                return
            # 4‑Byte‑Motor‑Werte + 1‑Byte‑Checksum
            mv = list(payload[:4])
            chk = payload[4]
            if (sum(mv) & 0xFF) != chk:
                print("[WARN] Checksum‑Fehler")
                return
            for ch, v in enumerate(mv):
                pwm = int(v / 255 * 4095)
                self.motors.set(ch, pwm)
            print(f"[CTRL] PKT → motors {mv}")
        else:
            print(f"[WARN] unknown pkt 0x{ptype:02X}")

    def lora_loop(self):
        while self.running:
            ptype, payload = self.lora.recv()
            if ptype is None: continue
            self.handle(ptype, payload)

    def start(self):
        self.video.start()
        t = threading.Thread(target=self.lora_loop, daemon=True)
        t.start()
        print("[SYSTEM] DroneReceiver läuft – Ctrl‑C zum Beenden")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt:
            print("\n[SHUTDOWN] cleaning up …")
            self.running = False
            self.video.stop()
            self.motors.stop_all()
            GPIO.cleanup()
            sys.exit(0)

if __name__ == "__main__":
    DroneReceiver().start()
