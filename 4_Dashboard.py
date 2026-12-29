"""
หน้าเว็บ J.A.R.V.I.S. คุยกับ AI และดูค่าไฟได้ ใช้ได้ทั้งคอมและมือถือ

วิธีใช้: python 4_Dashboard.py  แล้วหน้าเว็บจะเปิดขึ้นมาเอง (ต้องเปิด AI ก่อน)

ไฟล์นี้เป็นตัวกลาง: หน้าเว็บ (dashboard.html) ขอข้อมูลมา เราก็ไปถามบอร์ดหรือถาม AI แล้วส่งกลับ
    /state   ขอแชต ค่าไฟ และสถานะ (หน้าเว็บขอมาทุก 1 วินาที)
    /ask     ส่งประโยคที่พิมพ์มา รับไว้แล้วตอบทันทีว่าได้รับ พอ AI คิดเสร็จคำตอบจะไปอยู่ใน /state
    /button  กดปุ่มบนหน้าเว็บ
    /plugs   บันทึกว่าปลั๊กไหนเสียบอะไร

ข้อมูลที่เกิดจากการใช้งานอยู่ในโฟลเดอร์ saved ทั้งหมด (chat.csv แชต, power.csv ค่าไฟ, daily.csv ยอดรวมรายวัน) ย้ายเครื่องก็ยกไปทั้งโฟลเดอร์
"""
import csv
import json
import os
import re
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

import alarm
import board
import jarvis
import power_log

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

PORT = 8000
GRAPH_MIN = 5           # กราฟย้อนหลังกี่นาที
CHAT_FILE = "saved/chat.csv"
KEEP_CHAT = 100         # หน้าเว็บแสดงแชตล่าสุดกี่ข้อความ (ในไฟล์เก็บครบทุกข้อความ)
MAX_LETTER = 1000       # รับข้อความยาวสุดกี่ตัวอักษร
STUCK_WATT = 4          # ปุ่มจำลองของติดขัด: กินไฟเพิ่มกี่วัตต์
OVER_WATT = 9           # ปุ่มจำลองไฟเกิน: กินไฟเพิ่มกี่วัตต์ (เกินลิมิต บอร์ดจะตัดเอง)

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

chat = []                       # ข้อความในแชต ทุกเครื่องที่เปิดเว็บเห็นเหมือนกัน
chat_count = 0                  # ข้อความทั้งหมดกี่อันแล้ว ใช้เป็นเลขประจำข้อความ
chat_busy = threading.Lock()    # เขียนแชตทีละข้อความ กันเขียนทับกัน
ai_busy = threading.Lock()      # AI ตอบได้ทีละคน คนอื่นต้องรอคิว
plugs = (board.load_plugs() + [{"name": "", "other": "", "watt": 0}] * board.PLUGS)[:board.PLUGS]       # ที่ผู้ใช้กรอกไว้ในหน้าเว็บ
thinking = 0                    # มีกี่คำถามที่ AI ยังตอบไม่เสร็จ


def add_chat(when, who, text):
    global chat_count
    chat_count += 1
    chat.append({"id": chat_count, "time": when, "who": who, "text": text})
    del chat[:-KEEP_CHAT]


def load_chat():
    """เปิดโปรแกรมใหม่ เอาแชตเก่ากลับมาแสดง"""
    if os.path.exists(CHAT_FILE):
        with open(CHAT_FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                add_chat(r["time"], r["who"], r["text"])


def say(who, text):
    """เพิ่มข้อความลงแชต และจดลงไฟล์  who = me (คน), ai, alarm (เตือนภัย)"""
    when = time.strftime("%Y-%m-%d %H:%M:%S")
    with chat_busy:
        add_chat(when, who, text)
        os.makedirs(os.path.dirname(CHAT_FILE), exist_ok=True)
        new_file = not os.path.exists(CHAT_FILE)
        with open(CHAT_FILE, "a", encoding="utf-8-sig" if new_file else "utf-8", newline="") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(["time", "who", "text"])
            w.writerow([when, who, text])


def ask(text):
    """ถาม AI แล้วเอาคำตอบลงแชต"""
    global thinking
    thinking += 1
    with ai_busy:
        try:
            reply, looked = jarvis.answer(text)
        except requests.ConnectionError:
            reply = "ติดต่อ AI ไม่ได้ครับ ให้คนที่อยู่หน้าคอมเปิด start_ai.bat ก่อน"
        except requests.RequestException:
            reply = "AI ตอบไม่สำเร็จ ลองพิมพ์ใหม่อีกครั้งครับ"
    say("ai", reply)
    thinking -= 1


def analyze(text, know):
    """ให้ AI วิเคราะห์สาเหตุ แล้วพิมพ์ต่อในแชต"""
    what = text.split("เกิดอะไรขึ้น: ")[1].split("\n")[0]
    try:
        reply = jarvis.think_why(what, know)
    except requests.RequestException:
        reply = ""                                  # ติดต่อ AI ไม่ได้ คนยังได้คำเตือนจากโค้ดครบอยู่แล้ว
    if reply != "":
        say("ai", "ผมวิเคราะห์สาเหตุให้ครับ\n" + reply)


def save_power():
    """จดค่าไฟทุก 1 วินาที เฝ้าเหตุผิดปกติ และทำให้บอร์ดรู้ว่าคอมยังอยู่"""
    while True:
        now = board.read()
        for e in board.events:                      # จดค่าตอนไฟเกินด้วย ไม่งั้นบอร์ดตัดก่อนแล้วกราฟไม่เห็น
            if e["what"] == "over":
                power_log.add(e["watt"], e["on"], "saved/power.csv")
        power_log.add(now["power"], now["on"], "saved/power.csv")
        for text, know in alarm.check():
            if "เกิดอะไรขึ้น" in text:                 # ให้ AI รู้เรื่องด้วย คนจะได้ถามต่อได้
                say("alarm", text)
                jarvis.history.append([{"role": "user", "content": "(บอร์ดแจ้งเตือน: " + text + ")"}])
            else:
                say("ai", text)
            if know != "":                          # AI คิดนาน แยกไปทำอีกทาง ไม่งั้นบอร์ดนึกว่าคอมเงียบ
                threading.Thread(target=analyze, args=(text, know), daemon=True).start()
        time.sleep(1)


def get_state():
    """รวมทุกอย่างที่หน้าเว็บต้องแสดง"""
    now = board.read()
    devices = []
    for d in board.DEVICES:
        left = 0
        if board.on[d]:                 # None = เปิดค้าง ไม่ได้ตั้งเวลา
            left = None if board.off_at[d] == board.NEVER else round(board.off_at[d] - board.clock())
        devices.append({"plug": board.DEVICES[d]["plug"], "name": board.DEVICES[d]["name"], "on": board.on[d], "left": left})
    start = time.time() - GRAPH_MIN * 60
    graph = [[round(r[0]), r[1]] for r in power_log.rows if r[0] > start]
    return {"now": now, "devices": devices, "plugs": plugs, "graph": graph, "limit": board.LIMIT_WATT, "minutes": GRAPH_MIN,
            "summary": power_log.summary(GRAPH_MIN, 5), "chat": chat, "thinking": thinking > 0}


def save_plugs(text):
    """รับชื่อปลั๊กที่ผู้ใช้กรอกมา คืนข้อความบอกว่าผิดตรงไหน ถ้าบันทึกได้คืนค่าว่าง"""
    global plugs
    try:
        new = [{"name": " ".join(str(p["name"]).split()), "other": " ".join(str(p["other"]).split()),
                "watt": float(p["watt"] or 0)} for p in json.loads(text)]
    except (ValueError, KeyError, TypeError):
        return "จำนวนวัตต์ต้องเป็นตัวเลข"
    if len(new) != board.PLUGS:
        return f"ต้องส่งมาครบ {board.PLUGS} ปลั๊ก"
    for i, p in enumerate(new):
        plug = "ปลั๊ก " + "ABCDEFGH"[i]
        if p["name"] == "":
            continue
        if not re.fullmatch(r"[ก-๙a-zA-Z0-9 ]{2,20}", p["name"]) or not re.fullmatch(r"[ก-๙a-zA-Z0-9 ,]{0,40}", p["other"]):
            return plug + ": ชื่อใช้ได้แค่ตัวอักษรกับตัวเลข 2 - 20 ตัว"
        if re.search("เปิด|ปิด|ทุกอย่าง|ทั้งหมด|ปลั๊ก", p["name"] + p["other"]):
            return plug + ": ชื่อห้ามมีคำว่า เปิด ปิด ทุกอย่าง ทั้งหมด ปลั๊ก เพราะ AI จะสับสนกับคำสั่ง"
        if not 0 <= p["watt"] <= board.LIMIT_WATT:
            return plug + f": กินไฟได้ไม่เกิน {board.LIMIT_WATT:.0f} วัตต์ มากกว่านี้บอร์ดจะตัดไฟ"
    names = [w.strip().lower() for p in new if p["name"] for w in [p["name"], *p["other"].split(",")] if w.strip()]
    if len(set(names)) < len(names):
        return "มีชื่อซ้ำกัน ตั้งให้ต่างกันนิดนึง เช่น พัดลมเล็ก กับ พัดลมใหญ่"
    if not ai_busy.acquire(blocking=False):
        return "AI กำลังตอบอยู่ รอให้ตอบเสร็จแล้วกดใหม่"
    try:
        jarvis.set_plugs(new)
        board.save_plugs(new)
        plugs = new
        power_log.plugs_since = time.time()
    finally:
        ai_busy.release()
    now = " ".join(f"ปลั๊ก {d['plug']} = {d['name']}" for d in board.DEVICES.values()) or "ทุกปลั๊กว่าง"
    say("ai", f"รับทราบครับเจ้านาย ตอนนี้ {now}")
    return ""


def press(button):
    if button in ("stuck", "over") and not any(board.on[d] for d in board.DEVICES):
        say("ai", "ตอนนี้ไม่มีอะไรเปิดอยู่ครับเจ้านาย เลยยังไม่เห็นอาการ ลองเปิดอะไรสักอย่างก่อน")
    if button == "stuck":
        board.extra_watt = STUCK_WATT
    elif button == "over":
        board.extra_watt = OVER_WATT
    elif button == "emergency":
        board.add_event("emergency", board.read()["on"])
        board.emergency()
    elif button == "reset":
        board.press_reset()
        board.add_event("reset", [])


class Web(BaseHTTPRequestHandler):
    def send(self, data, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data.encode("utf-8"))

    def do_GET(self):           # หน้าเว็บขอดูข้อมูล
        if self.path == "/state":
            self.send(json.dumps(get_state(), ensure_ascii=False), "application/json")
        elif self.path == "/":
            self.send(open("dashboard.html", encoding="utf-8").read(), "text/html")
        else:
            self.send_error(404)

    def do_POST(self):          # หน้าเว็บส่งข้อมูลมา
        # รับเฉพาะที่ส่งมาจากหน้าเว็บของเรา กันเว็บอื่นแอบส่งคำสั่งแทน
        size = int(self.headers.get("Content-Length", 0))
        if self.headers.get("X-Jarvis") != "1" or size > MAX_LETTER * 4:
            self.send_error(403)
            return
        text = self.rfile.read(size).decode("utf-8").strip()[:MAX_LETTER]
        if self.path == "/ask" and text != "":
            say("me", text)
            threading.Thread(target=ask, args=(text,), daemon=True).start()
        elif self.path == "/button":
            press(text)
        elif self.path == "/plugs":
            self.send(json.dumps({"error": save_plugs(text)}, ensure_ascii=False), "application/json")
            return
        self.send("{}", "application/json")

    def log_message(self, *args):
        pass                    # ไม่ต้องพิมพ์ทุกครั้งที่หน้าเว็บขอข้อมูล


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Web)      # เปิดได้เฉพาะเครื่องนี้ ถ้าจะเปิดจากนอกบ้านใช้ start_online.bat
    load_chat()
    power_log.load_saved()
    if os.path.exists(board.PLUG_FILE):
        power_log.plugs_since = os.path.getmtime(board.PLUG_FILE)
    threading.Thread(target=save_power, daemon=True).start()
    time.sleep(1)
    if board.DEVICES:
        say("ai", "สวัสดีครับเจ้านาย อยากให้เปิดปิดอะไร หรืออยากรู้เรื่องค่าไฟ พิมพ์มาได้เลย")
    else:
        say("ai", "สวัสดีครับเจ้านาย ก่อนเริ่ม ช่วยกดปุ่ม ตั้งค่าปลั๊ก แล้วบอกผมหน่อยว่าปลั๊กไหนเสียบอะไร")
    print(f"เปิดหน้าเว็บที่ http://127.0.0.1:{PORT}  (กด Ctrl+C เพื่อปิด)")
    webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("ปิดแล้ว")
