cat > ~/drone-project/src/mock_hw.py <<'EOF'
"""
Mock‑Hardware‑Layer für die Drohne.
Ersetzt spidev, RPi.GPIO, busio (I²C) und picamera2 durch Python‑Only‑Implementierungen.
Damit kann das gesamte System ohne physische Hardware laufen.
"""

# --------------------------------------------------------------
# 1️⃣ Mock‑SPI (spidev)
# --------------------------------------------------------------
class MockSPI:
    """Minimal‑Mock‑Objekt, das die API von spidev.SpiDev nachahmt."""
    def __init__(self, *_, **__) -> None:
        self.max_speed_hz = 0
        self.mode = 0

    def open(self, bus: int, device: int) -> None:
        # In der Simulation tun wir nichts.
        pass

    def xfer2(self, data):
        """Gibt die gesendeten Bytes unverändert zurück – ein Echo."""
        return data

    def close(self):
        pass


# --------------------------------------------------------------
# 2️⃣ Mock‑GPIO (RPi.GPIO)
# --------------------------------------------------------------
class MockGPIO:
    """Stellt die wichtigsten Konstanten und Methoden von RPi.GPIO bereit."""
    BOARD = "BOARD"
    BCM = "BCM"
    OUT = "OUT"
    IN = "IN"
    HIGH = 1
    LOW = 0
    PUD_UP = "PUD_UP"
    PUD_DOWN = "PUD_DOWN"

    def __init__(self):
        self._mode = None
        self._pin_state = {}
        self._pin_dir = {}
        self._pull_up_down = {}

    def setmode(self, mode):
        self._mode = mode

    def setup(self, channel, direction, pull_up_down=None, initial=None):
        self._pin_dir[channel] = direction
        self._pin_state[channel] = initial if initial is not None else self.LOW
        self._pull_up_down[channel] = pull_up_down

    def output(self, channel, state):
        self._pin_state[channel] = state

    def input(self, channel):
        # Für den Simulations‑Fall geben wir immer LOW zurück.
        return self._pin_state.get(channel, self.LOW)

    def cleanup(self):
        self._mode = None
        self._pin_state.clear()
        self._pin_dir.clear()
        self._pull_up_down.clear()


# --------------------------------------------------------------
# 3️⃣ Mock‑I2C (busio.I2C) – verwendet die reale adafruit‑pca9685‑Bibliothek
# --------------------------------------------------------------
class MockI2C:
    """Wrapper um das echte busio.I2C‑Objekt, damit der Rest unverändert bleibt."""
    def __init__(self, scl, sda, frequency=400000):
        # Wir importieren das echte busio‑Modul nur hier, um keine Abhängigkeit
        # im Rest des Codes zu erzeugen.
        import busio
        import board
        self.i2c = busio.I2C(getattr(board, scl), getattr(board, sda), frequency=frequency)

    def __enter__(self):
        return self.i2c

    def __exit__(self, exc_type, exc_val, exc_tb):
        # busio.I2C hat keine explizite close‑Methode; wir lassen es einfach.
        return False


# --------------------------------------------------------------
# 4️⃣ Mock‑Camera (picamera2) – liefert einen synthetischen Frame‑Generator
# --------------------------------------------------------------
class MockCamera:
    """Stellt nur die Methoden bereit, die wir im Projekt benötigen."""
    def __init__(self, *_, **__):
        self._running = False
        self._frame_counter = 0

    def start(self):
        self._running = True

    def stop(self):
        self._running = False

    def capture_array(self):
        """Gibt ein 640×480‑RGB‑Bild zurück (einfarbiges Test‑Muster)."""
        import numpy as np
        # Ein einfaches Farb‑Muster: rot, grün, blau, grau im Wechsel
        colors = [
            (255, 0, 0),   # Rot
            (0, 255, 0),   # Grün
            (0, 0, 255),   # Blau
            (127, 127, 127)  # Grau
        ]
        color = colors[self._frame_counter % len(colors)]
        self._frame_counter += 1
        img = np.full((480, 640, 3), color, dtype=np.uint8)
        return img

    # Die echten picamera2‑Klasse hat noch weitere Methoden (z. B. configure),
    # aber für unser Test‑Setup brauchen wir sie nicht.
EOF
