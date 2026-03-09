#!/usr/bin/env python3
"""
Ein einfacher UDP‑Sender, der die gleichen 6‑Byte‑Pakete wie das reale LoRa‑Modul erzeugt:
  0x01 – ARM
  0x02 – DISARM
  0x03 – PKT (4 Motor‑Bytes + 1 Checksum‑Byte)
"""

import socket, time

DEST_IP   = "127.0.0.1"
DEST_PORT = 4422

def send(pkt_type, payload=b'\x00'*5):
    data = bytes([pkt_type]) + payload
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(data, (DEST_IP, DEST_PORT))

def checksum(vals):
    return sum(vals) & 0xFF

def main():
    print("[CTRL] start sending")
    while True:
        # ARM
        send(0x01)
        print("[CTRL] → ARM")
        time.sleep(1)

        # PKT – simple steigende Werte
        vals = [0, 64, 128, 192]          # 0‑255
        chk = checksum(vals)
        payload = bytes(vals) + bytes([chk])
        send(0x03, payload)
        print(f"[CTRL] → PKT {vals} (chk={chk})")
        time.sleep(1)

        # DISARM
        send(0x02)
        print("[CTRL] → DISARM")
        time.sleep(3)

if __name__ == "__main__":
    main()
