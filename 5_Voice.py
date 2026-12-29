"""
ช่องต่อเสียง: ฟังเสียง -> ข้อความ -> JARVIS -> ข้อความ -> พูดออกลำโพง
เปิด start_dashboard.bat ไว้ก่อน แล้วรันไฟล์นี้ (คุยจากตรงนี้ แชตในหน้าเว็บจะขึ้นด้วย)

คนทำเสียงแก้แค่ 2 ฟังก์ชัน: listen กับ speak  ตอนนี้ใช้การพิมพ์แทนไมค์ไปก่อน
ใช้โมเดลเสียงตัวไหนก็ได้ ขอแค่ออกมาเป็นข้อความภาษาไทย
"""
import time

import requests

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

SERVER = "http://127.0.0.1:8000"    # ที่อยู่ของ 4_Dashboard.py
WAIT_SEC = 120                      # รอคำตอบนานสุดกี่วินาที

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================


def listen():
    """ฟัง 1 ประโยค คืนเป็นข้อความ  >>> ใส่โมเดลเสียงตรงนี้ <<<"""
    return input("พูด (พิมพ์แทนไปก่อน): ")


def speak(text):
    """อ่านคำตอบออกลำโพง  >>> ใส่ตัวอ่านออกเสียงตรงนี้ <<<"""
    print("JARVIS:", text)


def ask_jarvis(text):
    """ส่งข้อความให้ JARVIS แล้วรอคำตอบ"""
    chat = requests.get(SERVER + "/state", timeout=10).json()["chat"]
    last = chat[-1]["id"] if chat else 0
    requests.post(SERVER + "/ask", data=text.encode("utf-8"), headers={"X-Jarvis": "1"}, timeout=10)
    for i in range(WAIT_SEC):
        time.sleep(1)
        state = requests.get(SERVER + "/state", timeout=10).json()
        new = [c["text"] for c in state["chat"] if c["id"] > last and c["who"] == "ai"]
        if new and not state["thinking"]:
            return "\n".join(new)
    return "JARVIS ยังไม่ตอบครับ ลองใหม่อีกที"


if __name__ == "__main__":
    print("พูดได้เลย (พิมพ์ q เพื่อออก)")
    while True:
        text = listen().strip()
        if text == "q":
            break
        if text != "":
            speak(ask_jarvis(text))
