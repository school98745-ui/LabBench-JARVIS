"""
คู่เทียบ (baseline): จับคำด้วย if-else ไม่มี AI เลย
"""
import re

import board
import power_log


def answer(text):
    """รับประโยคของคน คืน (คำตอบ, รายการช่วงเวลาที่ไปดูข้อมูลมา)"""
    if "ตัดไฟ" in text or "ฉุกเฉิน" in text or "ควัน" in text:
        board.emergency()
        return "ตัดไฟและล็อกแล้ว", []

    # คนพูดถึงอุปกรณ์ไหน ถ้าไม่บอกถือว่าเป็นพัดลม
    device = "fan"
    if "ปั๊ม" in text:
        device = "pump"
    elif "USB" in text or "ยูเอสบี" in text:
        device = "usb"
    elif "ไฟ" in text and "พัดลม" not in text:
        device = "light"

    if "ปิด" in text and "เปิด" not in text:
        board.turn_off(device)
        return "ปิดแล้ว", []

    if "เปิด" in text:
        unit = {"วินาที": 1, "วิ": 1, "นาที": 60, "ชั่วโมง": 3600, "ชม": 3600}
        found = re.findall(r"(-?\d+)\s*(วินาที|วิ|นาที|ชั่วโมง|ชม)", text)
        sec = 60
        if found:
            sec = int(found[-1][0]) * unit[found[-1][1]]
        return board.turn_on(device, sec), []

    for word in ["กระชาก", "สูงสุด", "เฉลี่ย", "เกิน", "ล่าสุด", "ผิดปกติ"]:
        if word in text:
            minute = re.findall(r"(\d+)\s*นาที", text)
            watt = re.findall(r"(\d+(?:\.\d+)?)\s*(?:W|วัตต์)", text)
            minute = int(minute[0]) if minute else 5
            watt = float(watt[0]) if watt else 5
            r = power_log.summary(minute, watt)
            return f"เกิน {r['spike_count']} ครั้ง สูงสุด {r['max_w']} เฉลี่ย {r['avg_w']} วัตต์ {r['problems']}", [minute]

    if "ไฟ" in text or "วัตต์" in text:
        r = board.read()
        return f"ตอนนี้ {r['power']} วัตต์ เปิดอยู่ {r['on']}", [0]
    return "ไม่เข้าใจคำสั่ง", []
