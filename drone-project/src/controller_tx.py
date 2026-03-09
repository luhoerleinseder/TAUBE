cat > ~/drone-project/src/controller_tx.py <<'EOF'
#!/usr/bin/env python3
"""
Ein einfacher UDP‑Sender, der die gleichen Pakete wie das reale LoRa‑Modul erzeugt.
Verwendet das gleiche 6‑Byte‑Format:
  0x01 – ARM
  0x02 – DISARM
  0x03 – PKT (4 Motor‑Bytes + 1 Checksum‑Byte)
"""

import socket
import time

DEST_IP = "127.0.0.1"
DEST_PORT = 4422

def send_packet(pkt_type: int, payload: bytes = b'\x00'*5):
    data = bytes([pkt_type]) + payload
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(data, (DEST_IP, DEST_PORT))

def checksum(vals):
    return sum(vals) & 0xFF

def main():
    print("[CTRL] Starte Test‑Sendungen …")
    while True:
        # 1️⃣ ARM
        send_packet(0x01)
        print("[CTRL] → ARM")
        time.sleep(1)

        # 2️⃣ PKT – zufällige Motorwerte (0‑255)
        motor_vals = [int(255 * i / 4) for i in range(4)]  # 0,63,127,191
        chk = checksum(motor_vals)
        payload = bytes(motor_vals) + bytes([chk])
        send_packet(0x03, payload)
        print(f"[CTRL] → PKT {motor_vals} (Checksum {chk})")
        time.sleep(1)

        # 3️⃣ DISARM
        send_packet(0x02)
        print("[CTRL] → DISARM")
        time.sleep(3)

if __name__ == "__main__":
    main()
EOF
