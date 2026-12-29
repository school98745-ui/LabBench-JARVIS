"""
คุยกับ J.A.R.V.I.S. (เปิด start_ai.bat ก่อน)

พิมพ์ over  = จำลองว่าอุปกรณ์กินไฟเกิน
พิมพ์ reset = กดปุ่มรีเซ็ตบนบอร์ด
พิมพ์ q     = ออก
"""
import threading
import time

import requests

import alarm
import board
import power_log
from jarvis import answer


def save_power():
    """จดค่าไฟทุก 1 วินาที และทำให้บอร์ดรู้ว่าคอมยังอยู่"""
    while True:
        now = board.read()
        power_log.add(now["power"], now["on"], "saved/power.csv")
        for text, know in alarm.check():
            print("\nJARVIS:", text)
        time.sleep(1)


power_log.load_saved()
power_log.real_day = True
threading.Thread(target=save_power, daemon=True).start()
print("พิมพ์คุยได้เลย (over / reset / q)")

while True:
    text = input("คุณ: ").strip()
    if text == "q":
        break
    elif text == "over":
        board.extra_watt = 9
        print("จำลองว่าอุปกรณ์กินไฟเกินแล้ว ถ้าเปิดอะไรอยู่บอร์ดจะตัดเอง")
    elif text == "reset":
        board.press_reset()
        board.add_event("reset", [])
    elif text != "":
        try:
            reply, looked = answer(text)
            print("JARVIS:", reply)
        except requests.ConnectionError:
            print("ติดต่อ AI ไม่ได้ เปิด start_ai.bat ทิ้งไว้ก่อน")
