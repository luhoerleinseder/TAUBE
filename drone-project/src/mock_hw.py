"""
Mock‑Hardware‑Layer für die Drohne.
Ersetzt spidev, RPi.GPIO, busio (I²C) und picamera2 durch reine Python‑Implementierungen.
Damit kann das gesamte System ohne echte Hardware laufen.
"""

# --------------------------------------------------------------
# 1️⃣ Mock‑SPI (spidev)
# --------------------------------------------------------------
class MockSPI:
    def __init__(self, *_, **__) -> None:
        self.max_speed_hz = 0
        self.mode = 0
    def open(self, bus: int, device: int) -> None: pass
    def xfer2(self, data): return data
    def close(self): pass

# --------------------------------------------------------------
# 2️⃣ Mock‑GPIO (RPi.GPIO)
# --------------------------------------------------------------
class MockGPIO:
    BOARD = "BOARD"
    BCM   = "BCM"
    OUT   = "OUT"
    IN    = "IN"
    HIGH  = 1
    LOW   = 0
    PUD_UP   = "PUD_UP"
    PUD_DOWN = "PUD_DOWN"

    def __init__(self):
        self._mode = None
        self._state = {}
        self._direction = {}

    def setmode(self, mode): self._mode = mode
    def setup(self, channel, direction, pull_up_down=None, initial=None):
        self._direction[channel] = direction
        self._state[channel] = initial if initial is not None else self.LOW
    def output(self, channel, state): self._state[channel] = state
    def input(self, channel): return self._state.get(channel, self.LOW)
    def cleanup(self): self.__init__()

# --------------------------------------------------------------
# 3️⃣ Mock‑I2C (busio.I2C) – nutzt das echte busio‑Modul intern
# --------------------------------------------------------------
class MockI2C:
    def __init__(self, scl, sda, frequency=400000):
        import busio, board
        self.i2c = busio.I2C(getattr(board, scl), getattr(board, sda), frequency=frequency)
    def __enter__(self): return self.i2c
    def __exit__(self, exc_type, exc_val, exc_tb): return False

# --------------------------------------------------------------
# 4️⃣ Mock‑Camera (picamera2) – liefert synthetische Frames
# --------------------------------------------------------------
class MockCamera:
    def __init__(self, *_, **__):
        self._running = False
        self._counter = 0
    def start(self): self._running = True
    def stop(self):  self._running = False
    def capture_array(self):
        import numpy as np
        colors = [(255,0,0), (0,255,0), (0,0,255), (127,127,127)]
        col = colors[self._counter % len(colors)]
        self._counter += 1
        return np.full((480,640,3), col, dtype=np.uint8)
