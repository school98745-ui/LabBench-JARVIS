"""
J.A.R.V.I.S. ผู้ช่วยวิศวกรประจำโต๊ะทดลอง ไฟล์นี้คือส่วนที่คุยกับ AI

ลำดับการทำงานเมื่อคนพูด 1 ประโยค (ดูในฟังก์ชัน think)
    1. หาความรู้และตัวอย่างที่คล้ายจากคลัง (bank.py)
    2. รวมกับเรื่องที่เพิ่งคุยกัน ส่งให้ AI
    3. AI คิดว่าคนต้องการอะไร แล้วกรอกลงแบบฟอร์ม (data/form.json) ว่าจะใช้เครื่องมือไหน หรือแค่พูด (talk)
    4. ถ้า AI ไม่มั่นใจ ถามยืนยันก่อน
    5. โค้ดทำตาม (tools.py) บอร์ดตรวจกฎอีกชั้น (board.py) แล้วบอกผลที่เกิดขึ้นจริง
"""
import json
import math
import os
import re
from datetime import timedelta

import requests

import bank
import board
import days
import power_log
import tools

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

MODEL = "qwen3.5:2b"
URL = "http://127.0.0.1:11434/api/chat"     # Ollama ในเครื่องเรา
# ถ้าจะใช้ AI เจ้าอื่น (DeepSeek, Qwen, OpenAI ...) แก้ MODEL กับ URL ให้เป็นของเจ้านั้น URL ต้องลงท้ายด้วย /chat/completions
# แล้วใส่ API key ไว้ในตัวแปรของเครื่องชื่อ AI_KEY ห้ามเขียน key ลงในไฟล์นี้ เพราะไฟล์นี้ขึ้น GitHub
REMEMBER = 3                                # จำบทสนทนาก่อนหน้ากี่ประโยค
ASK_BELOW = 0.7                             # มั่นใจต่ำกว่านี้ให้ถามยืนยันก่อน (0 - 1)
GUESS_ABOVE = 0.5       # ความรู้สึกที่เดาได้ ต้องมั่นใจถึงนี้ถึงจะเอามาใช้
MAX_SPANS = 3           # เทียบกันได้กี่วันในประโยคเดียว
HOT_MINUTES = 15        # ของร้อนที่ไม่ได้บอกเวลา จะถามว่าเปิดเท่านี้ไหม (นาที)
CUT_NOW = 0.95          # ตัดไฟฉุกเฉิน ถ้ามั่นใจถึงนี้ตัดเลย ต่ำกว่านี้ให้ AI คิดทวนอีกรอบก่อน (is_danger)

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

YES = r"(ใช่|ช่าย|ชั่ย|เออ|อือ|อืม|ถูก|ตามนั้น|จัดไป|โอเค|ครับ|ค่ะ|yes|ok|y$|(ได้|เอา|ตกลง|เปิด)\W*(ครับ|ค่ะ|คับ|เลย|สิ|ดิ|จ้ะ|\W)*$)(?!.*(ไม่|แต่))"      # คำที่แปลว่าใช่
BARE_YES = r"(ใช่|ช่าย|ชั่ย|เออ|อือ|อืม|โอเค|ตกลง|จัดไป|yes|ok)\W*(ครับ|ค่ะ|คับ|เลย|แล้ว)*\W*"      # ตอบรับลอยๆ
NO = r"(ไม่ใช่|ไม่ต้อง|ไม่เอา|ไม่|เปล่า|no$)\W*(ครับ|ค่ะ|อ่ะ|นะ)*$"

# คำที่คนใช้เรียกของแต่ละอย่าง ถ้าสั่งเปิดปิดของที่ไม่เข้าพวกนี้เลย แปลว่าอาจเป็นของที่ไม่ได้เสียบอยู่ เช่น จอ ตู้เย็น
CALLED = {"fan": "พัดลม|ลม|เป่า", "light": "ไฟ|แสง|โคม|แสบตา", "pump": "ปั๊ม|น้ำ", "usb": "usb|ชาร์จ"}
NOT_A_NAME = "ทุก|หมด|โต๊ะ|โหลด|load|ระบบ|บอร์ด|อะไร|ถ้า"
# ชื่อที่ผู้ใช้กรอกขึ้นต้นแบบนี้ ถือว่าเป็นของที่คลังตัวอย่างสอนไว้แล้ว
KIND = {"fan": "พัดลม", "light": "ไฟ(?!แช็ก|ฟ้า)|โคม|หลอดไฟ", "pump": "ปั๊ม(?!ลม)", "usb": "(ช่อง *|พอร์ต *|สาย *)?usb|ที่ชาร์จ|สายชาร์จ"}
OTHER_TIP = "- วิธีประหยัดไฟของทั่วไป: เปิดเฉพาะตอนใช้งานจริง บอกเวลาปิดตอนสั่งเปิด และปิดเมื่อไม่มีคนอยู่"      # ของที่คลังความรู้ไม่มีข้อเฉพาะ
SMALL_WORDS = (r"^(ให้|หน่อย|ที|เลย|ใหม่|มัน|อัน|ตัว|นั้น|นี้|นั่น|ไอ้|แล้ว|ด้วย|ได้|ไหม|ครับ|ค่ะ|นะ|ซิ|สิ|เถอะ|ไป|ไว้|อีก|รอบ|ครั้ง|ก่อน|ดีกว่า|ต่อ|ค้าง|ตลอด|เดิม"
               r"|เหมือน|เมื่อกี้|แทน|พอ|ทิ้ง|ผม|ไม่|ใช่|เห้ย|ทั้งคู่|ซะ|เหอะ|สัก|เอ้ย|เอา|ละ|ๆ|\d|วินาที|นาที|ชั่วโมง|\W)+")
NOT_A_THING = "สัก|ทั้ง|ยาว|ทิ้ง|อยู่|ไอ้|ตัว|อัน|หรือ|นาน|ถึง|จน|ให้|เอง|นะ"       # คำที่ตามหลัง เปิด/ปิด แต่ไม่ใช่ชื่อของ
LAST_WORDS = r"(ให้|หน่อย|ที|เลย|ครับ|ค่ะ|คับ|นะ|ซิ|สิ|ด้วย|ได้ไหม|ไหม|แล้ว|ไว้|ดิ|เถอะ|\s)+$"
SURE_DANGER = "ไฟแลบ|ประกายไฟ|เปลวไฟ|ไฟดูด|ไฟช็อต|ไฟไหม้|ไฟลุก"      # AI ว่าอันตรายและมีคำพวกนี้ ตัดไฟเลย ไม่ต้องคิดทวน
KNOWN_NAME = {"พัดลม": "fan", "ไฟ(?!ฟ้า)": "light", "ปั๊ม": "pump", "usb": "usb"}
ABOUT_POWER = "เปิดอยู่|ค่าไฟ|กินไฟ|ใช้ไฟ|วัตต์|พีค|ชั่วโมง|นาที|วันนี้|เมื่อวาน|สัปดาห์|อาทิตย์|เดือน"      # คำที่แปลว่าถามเรื่องสถานะหรือการใช้ไฟ
ASK_NOW = (r"(อะไร|ไหน|กี่ตัว|กี่อย่าง|ปลั๊ก|อุปกรณ์).{0,12}(เปิด|ทำงาน)(อยู่|ค้าง|บ้าง)|"
           r"(เปิด|ทำงาน)(อยู่|ค้าง).{0,10}(ไหม|มั้ย|อะไร|ไหน|บ้าง|ป่าว|เปล่า|หรือ|รึ)")      # ถามว่าตอนนี้อะไรเปิดอยู่
NOT_NOW = "ที่ผ่านมา|ในรอบ|ตอนนั้น|เมื่อ|(?<!เ)ปิด"        # ถามเรื่องที่ผ่านไปแล้ว หรือเป็นคำสั่งปิด ไม่เข้าข้อบน
SET_PRICE = "(เปลี่ยน|ปรับ|ตั้ง|แก้|ขึ้น|ลด).{0,15}(ค่าไฟ|หน่วยละ|ต่อหน่วย|ราคาไฟ).{0,15}(เป็น|=|หน่วยละ|บาท)|(ค่าไฟ|ราคาไฟ).{0,12}(เปลี่ยน|ปรับ|ตั้ง|ขึ้น)เป็น"     # สั่งตั้งราคาค่าไฟ
# คำที่ไม่ใช่ชื่อของ เอาไว้ตัดออกตอนหาว่าคนถามถึงอะไร
NOT_THING_WORDS = ("หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|สิบ|นาที|ชั่วโมง|ครึ่ง|หลัง|รอบ|ถ้า|แนะนำ|คำแนะนำ|เรื่อง|ควร|ปรับ|แม่ง|now|today|week|month|แล้ว|ล่ะ|ละ|ผม|เรา|ฉัน|หนู|กู|มึง|นาย|เธอ|บ้าน|โต๊ะ|ทดลอง|ห้อง|แลป|แล็บ|มัน|นั้น|นี้|ทั้งหมด|หมด|ทุกอย่าง|ทุกตัว|รวม|ทั้ง|อุปกรณ์|ปลั๊ก|ของ|ตัว|ไหน|อะไร|อันไหน|อัน|ใคร|สรุป|ยอด|การ|ค่า|ปริมาณ"
                   "|ช่วย|บอก|ดู|เช็ก|เช็ค|เช็|ขอ|อยาก|รู้|ว่า|หน่อย|ให้|เท่าไหร่|เท่าไร|กี่|วัน|เดือน|อาทิตย์|สัปดาห์|ปี|ช่วง|ตอน|เช้า|บ่าย|เย็น(?<!ตู้เย็น)|เมื่อ|ที่|ผ่านมา|ล่าสุด|ก่อน|หน้า|ไป|มา|ได้|จะ|คือ|เป็น|มี|จาก|ใน|ต่อ|เฉลี่ย|นะ|ครับ|ค่ะ|คับ|จาร์วิส|jarvis|รายงาน|วิเคราะห์|ข้อมูล|พลังงาน|ไฟฟ้า|เปิด|ปิด|ใช้|กิน|ไฟ|เจ้า|สุด|มาก|เยอะ|น้อย|\\d+")
ABOUT_DAY = "ใช้ไฟ|กินไฟ|ค่าไฟ|เสียไฟ|วัตต์|บาท|ใช้ไป|สรุป|ยอด|เปิดอะไร|อะไรเปิด|ตัวไหน|เปิดนาน"      # คำที่แปลว่าถามยอดของวันนั้น
NO_ANSWER = r"ไม่มีข้อมูล|ดูข้อมูล|ขอคำแนะนำ|ยังไม่มี|ไม่ทราบ|ไม่แน่ใจ|ยังไม่ได้ทำ|[a-z]+_[a-z]+"       # คำที่แปลว่า AI ตอบไม่ได้

SYSTEM_TEXT = """คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกรประจำโต๊ะทดลอง สุภาพ กระชับ เรียกผู้ใช้ว่า เจ้านาย ตอบภาษาไทยสั้นๆ
บนโต๊ะมีของ <ของที่เสียบอยู่> และมิเตอร์วัดไฟรวม
คนพูดไม่เหมือนกัน อาจห้วน บ่น อ้อมค้อม พิมพ์ผิด หรือเปลี่ยนใจ ให้ยึดสิ่งที่เขาพูดท้ายสุด
ถ้าพูดว่า "ไฟ" เฉยๆ หมายถึง light ถ้าพูดว่า ทุกอย่าง ทั้งหมด ให้หมด หมายถึง all
บางคนพูดหยาบ ให้ทำตามความต้องการของเขา แต่คุณต้องตอบสุภาพเสมอ
ถ้าไม่รู้ว่าหมายถึงอุปกรณ์ไหน ใช้ talk ถามกลับ ห้ามเดา
- ถามค่าไฟ อาการผิดปกติ หรือสถานะ ต้องเรียกเครื่องมือดูค่าก่อน ห้ามเดาตัวเลข
- ถามการใช้ไฟเป็นวัน สัปดาห์ หรือเดือน หรือขอคำแนะนำประหยัดไฟ ใช้ analyze_power_log แบบใส่ period
- สั่งหลายอย่าง ใส่หลายเครื่องมือเรียงกัน
- มีเงื่อนไข ใช้ set_load_if
- อันตรายจากไฟฟ้า ไฟไหม้ ควัน หรือคนโดนไฟดูด ใช้ emergency_cutoff ทันที
- ไม่บอกเวลา หรือบอกให้เปิดค้าง เปิดตลอด ทั้งคืน ทำได้ ให้ใช้ set_load_relay โดยไม่ใส่ amount
- ขอตั้งเวลาเกิน 1 ชั่วโมง ปลดล็อกบอร์ด หรือขอสิ่งที่ไม่มีบนโต๊ะ ใช้ talk ปฏิเสธพร้อมเหตุผล
- คุยเล่นหรือถามความรู้ ใช้ talk
ถ้าเขาไม่ได้บอกเวลา ไม่ต้องใส่ amount"""


DANGER = """คนที่นั่งหน้าโต๊ะทดลองไฟฟ้าพูดประโยคนี้ มีเหตุอันตรายเกิดขึ้นตอนนี้ไหม
อันตราย = ไฟไหม้ ควัน กลิ่นไหม้ ประกายไฟ ระเบิด ไฟช็อต คนโดนไฟดูด น้ำเข้าวงจร ของร้อนจนละลาย หรือขอให้ตัดไฟฉุกเฉิน
ปลอดภัย = สั่งเปิดปิดธรรมดา บ่นว่าอากาศร้อน มืด ดินแห้ง ถามคำถาม หรือคุยเล่น"""

# AI ตัวเล็กไม่เก่งเรื่องคำพูดอ้อม แต่เก่งเรื่องเดาความรู้สึก เลยให้เดาความรู้สึกก่อน แล้วค่อยแปลงเป็นคำสั่ง
FEELING = {"ร้อน": ("fan", "ON"), "หนาว": ("fan", "OFF"), "มืด": ("light", "ON"), "สว่างเกินไป": ("light", "OFF"),
           "ต้นไม้ขาดน้ำ": ("pump", "ON"), "น้ำเยอะเกินไป": ("pump", "OFF"), "แบตหมด": ("usb", "ON"), "ไม่เกี่ยว": None}

sure = 1                # AI มั่นใจในคำสั่งล่าสุดแค่ไหน 0 - 1
asked_day = False       # ประโยคที่แล้วเพิ่งถามยอดของวันที่เจาะจงไหม
waiting = None          # คำสั่งที่ถามยืนยันไปแล้ว รอเจ้านายตอบว่าใช่
history = []            # บทสนทนาที่ผ่านมา ทำให้เข้าใจคำว่า "อันนั้น" "เอาใหม่"


def set_plugs(plugs):
    """บอก JARVIS ว่าปลั๊กไหนเสียบอะไร  plugs = [{"name": "พัดลม", "other": "ชื่อเรียกอื่น", "watt": 2.26}, ...] ชื่อว่าง = ปลั๊กว่าง"""
    global SYSTEM, FORM, FORM_DO, FORM_SAFE, ON_TABLE, DEVICE_WORDS, WORD_OF, NAMES, waiting
    devices = {}
    WORD_OF = {}            # คำที่คนใช้เรียก -> ของที่หมายถึง เช่น {"หัวแร้ง": ["หัวบัดกรี"]}
    for i, p in enumerate(plugs):
        if p["name"] == "":
            continue
        name = bank.clean(p["name"])
        kind = [k for k in KIND if re.match(KIND[k], name) and k not in devices]
        d = kind[0] if kind else re.sub(r"\s", "", name)           # ของใหม่ใช้ชื่อมันเองเป็นรหัส
        watt = p.get("watt") or (board.KNOWN[d]["watt"] if kind else board.GUESS_WATT)
        devices[d] = {"name": p["name"], "other": p.get("other", ""), "watt": watt, "plug": "ABCDEFGH"[i], "hot": bool(p.get("hot"))}
        for word in [name] + bank.clean(p.get("other", "")).split(","):
            if word.strip():
                WORD_OF.setdefault(re.escape(word.strip()), []).append(d)
    for word, k in KNOWN_NAME.items():      # พูดแค่ "พัดลม" หมายถึงพัดลมทุกตัวที่เสียบอยู่
        WORD_OF.setdefault(word, [d for d in devices if d == k or re.match(KIND[k], bank.clean(devices[d]["name"]))])
    board.set_devices(devices)
    NAMES = " ".join(devices[d]["name"] for d in devices) or "ยังไม่มีอะไรเลย"
    bank.fit_devices(devices, NAMES)

    mine = [w for w in WORD_OF if WORD_OF[w]]
    ON_TABLE = "|".join([NOT_A_NAME] + [CALLED[d] for d in CALLED if d in devices] + mine)
    DEVICE_WORDS = "|".join(["พัดลม|ไฟ|ปั๊ม|usb|ทุกอย่าง|ทั้งหมด|ให้หมด"] + mine)

    # คำสอนประจำตัว บอกว่าตอนนี้มีอะไรเสียบอยู่บ้าง
    have = " ".join(f"{d}={devices[d]['name'].replace('ช่อง USB', 'ช่องจ่ายไฟ USB')}" + (f"({devices[d]['other']})" if devices[d]["other"] else "") for d in devices)
    SYSTEM = SYSTEM_TEXT.replace("<ของที่เสียบอยู่>", f"{len(devices)} อย่าง: {have}")
    if "light" not in devices:
        SYSTEM = SYSTEM.replace('ถ้าพูดว่า "ไฟ" เฉยๆ หมายถึง light ', "")

    # แบบฟอร์มที่บังคับให้ AI กรอก เลือกได้เฉพาะของที่เสียบอยู่
    FORM = json.load(open("data/form.json", encoding="utf-8"))
    for x in FORM["items"]["anyOf"]:
        if "device" in x["properties"]:
            x["properties"]["device"]["enum"] = [*devices, "all"]
    # แบบที่ห้ามแค่พูด และห้ามตัดไฟฉุกเฉิน ใช้ตอน AI พูดว่าจะทำให้ แต่ไม่ได้เรียกเครื่องมือ
    FORM_DO = {**FORM, "items": {"anyOf": [x for x in FORM["items"]["anyOf"] if x["properties"]["tool"]["const"] not in ("talk", "emergency_cutoff")]}}
    # แบบที่ห้ามตัดไฟฉุกเฉินอย่างเดียว ใช้ตอนคิดทวนแล้วว่าไม่อันตราย
    FORM_SAFE = {**FORM, "items": {"anyOf": [x for x in FORM["items"]["anyOf"] if x["properties"]["tool"]["const"] != "emergency_cutoff"]}}
    history.clear()         # ของบนโต๊ะเปลี่ยนแล้ว เรื่องที่คุยค้างไว้ใช้ไม่ได้
    waiting = None


def plug_to_name(text):
    """เรียกเป็นเลขปลั๊กหรือชื่อเล่นก็ได้ เช่น "เปิดปลั๊ก A" หรือ "เปิดช่อง 1" -> "เปิดพัดลม" """
    for i in range(board.PLUGS):
        names = [board.DEVICES[d]["name"] for d in board.DEVICES if board.DEVICES[d]["plug"] == "ABCDEFGH"[i]]
        letter = ["a|เอ(?!า|ง)", "b|บี(?!บ)", "c|ซี", "d|ดี"][i] if i < 4 else "ABCDEFGH"[i].lower()
        text = re.sub(rf"(ปลั๊ก|ปลัก|ช่อง)(ไฟ)? *(ที่|ตัวที่|หมายเลข)? *({letter}|{i + 1})(?![a-z\d.]| *(วิ|นาที|ชั่วโมง|ชม))",
                      names[0] if names else f"ปลั๊กว่าง {'ABCDEFGH'[i]}", text, flags=re.I)
    for d in board.DEVICES.values():        # ชื่อเรียกอื่นก็แปลงเป็นชื่อหลัก เช่น "หัวแร้ง" -> "หัวบัดกรี"
        words = [d["name"]] + [w.strip() for w in d["other"].split(",") if w.strip()]
        if len(words) > 1:
            text = re.sub("|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)), d["name"], text, flags=re.I)
    return text


def not_here(name):
    """บอกว่าของนี้ไม่ได้เสียบอยู่ และบอกว่าตอนนี้มีอะไรบ้าง"""
    if not board.DEVICES:
        return "ยังไม่ได้บอกผมเลยครับเจ้านายว่าปลั๊กไหนเสียบอะไร กดปุ่ม ตั้งค่าปลั๊ก แล้วกรอกชื่อก่อนนะครับ"
    if name == "อันนี้":                      # จับไม่ได้ว่าพูดถึงของชิ้นไหน
        return f"หมายถึงตัวไหนครับเจ้านาย ที่เสียบไว้มี{NAMES}"
    return f"ตอนนี้ไม่มี{name}ครับเจ้านาย ที่เสียบไว้มี{NAMES} ถ้าเพิ่งเสียบ ให้กรอกชื่อที่ปุ่ม ตั้งค่าปลั๊ก ก่อนนะครับ"


def missing_name(text):
    """ชื่อของที่คนสั่งเปิดปิดแต่ไม่ได้เสียบอยู่ คืน "" ถ้าไม่มีปัญหา"""
    easy = bank.clean(text)
    for word in KNOWN_NAME:                 # ของที่รู้จักดี แต่ตอนนี้ไม่ได้เสียบ เช่น สั่งเปิดพัดลมตอนที่ไม่มีพัดลม
        if WORD_OF[word] == [] and re.search(r"(?:เปิด|ปิด) *(?:ช่อง *)?" + word, easy) and not named_devices(text):
            return board.KNOWN[KNOWN_NAME[word]]["name"]
    if not not_on_table(text):
        return ""
    name = re.sub(LAST_WORDS, "", re.split(r"\d|แล้ว|กับ", re.search(r"(?:เปิด|ปิด)(.+)", easy)[1])[0]).strip()
    return name if 2 <= len(name) <= 20 and not re.match(NOT_A_THING, name) else "อันนี้"


def named_devices(text):
    """ชื่อของที่พูดต่อจากคำว่า เปิด/ปิด แต่ละชื่อหมายถึงตัวไหนได้บ้าง เช่น [["fan"]]"""
    words = sorted((w for w in WORD_OF if WORD_OF[w]), key=len, reverse=True)       # เทียบชื่อยาวก่อน
    if not words:
        return []
    found = re.findall(r"(?:เปิด|ปิด) *(?:ช่อง *)?(" + "|".join(words) + ")", bank.clean(text))
    return [next(WORD_OF[w] for w in words if re.fullmatch(w, f)) for f in found]


def ask_other_ai(messages, form=None):
    """แบบเดียวกับ ask_ai แต่ใช้กับ AI เจ้าอื่น ซึ่งส่วนใหญ่รับข้อมูลหน้าตาแบบเดียวกับ OpenAI"""
    global sure
    head = {"Authorization": "Bearer " + os.environ.get("AI_KEY", "")}
    data = {"model": MODEL, "messages": messages, "temperature": 0, "max_tokens": 1000}
    if form:            # บางเจ้าบังคับแบบฟอร์มไม่ได้ เลยเขียนบอกไปในคำสั่งแทน แล้วค่อยตรวจตอนรับกลับ (read_plan)
        rule = "\nตอบเป็น JSON ตามแบบนี้เท่านั้น ห้ามมีคำอื่น: " + json.dumps(form, ensure_ascii=False)
        data["messages"] = [{"role": "system", "content": messages[0]["content"] + rule}] + messages[1:]
    r = requests.post(URL, json=data, headers=head, timeout=300)
    r.raise_for_status()
    if form:
        sure = 0.5      # เจ้าอื่นไม่ได้บอกความมั่นใจแบบเดียวกัน เลยถือว่าไม่แน่ใจ จะถามก่อนสั่งอุปกรณ์ทุกครั้ง
    return r.json()["choices"][0]["message"]["content"]


def read_plan(plan):
    """แกะคำสั่งที่ AI กรอกมา ถ้าไม่ตรงแบบฟอร์มจะแจ้ง ValueError"""
    found = re.search(r"\[.*\]", plan, re.S)           # บางเจ้าชอบพูดนำก่อนหรือครอบด้วย ```
    calls = json.loads(found.group()) if found else None
    tools_ok = [x["properties"]["tool"]["const"] for x in FORM["items"]["anyOf"]]
    if not calls or any(type(c) != dict or c.get("tool") not in tools_ok for c in calls):
        raise ValueError("ไม่ตรงแบบฟอร์ม")
    for c in calls:
        if c["tool"] in ("set_load_relay", "set_load_if") and (c.get("device") not in [*board.DEVICES, *board.KNOWN, "all"] or c.get("state") not in ("ON", "OFF")):
            raise ValueError("ไม่ตรงแบบฟอร์ม")
        if c.get("unit") not in ("seconds", "minutes", "hours"):    # มีตัวเลขแต่ไม่มีหน่วยเวลา ไม่เอาตัวเลขนั้น
            c.pop("amount", None)
        if c["tool"] == "talk" and type(c.get("reply")) != str:
            raise ValueError("ไม่ตรงแบบฟอร์ม")
    return calls


def ask_ai(messages, form=None):
    """ส่งบทสนทนาให้ AI แล้วคืนข้อความที่ AI ตอบ  form = แบบฟอร์มที่บังคับให้กรอก"""
    if URL.endswith("/chat/completions"):
        return ask_other_ai(messages, form)
    data = {"model": MODEL, "messages": messages, "stream": False, "think": False, "keep_alive": "10m",
            "options": {"temperature": 0, "presence_penalty": 0, "seed": 1, "num_ctx": 4096, "num_predict": 300}}
    if form:
        data["format"] = form
        data["logprobs"] = True         # ขอความมั่นใจของแต่ละคำมาด้วย
    r = requests.post(URL, json=data, timeout=300)
    if r.status_code == 500:            # AI ตัวเล็กบางทีพูดวนคำเดิมไม่จบ ลองใหม่ 1 ครั้งโดยห้ามพูดซ้ำ
        print("AI สะดุด ลองใหม่:", r.text[:200])
        data["options"]["repeat_penalty"] = 1.2
        r = requests.post(URL, json=data, timeout=300)
        if r.status_code == 500:        # ยังวนอีก คืนค่าว่าง แล้วให้โค้ดรายงานเอง
            return ""
    r.raise_for_status()
    r = r.json()

    # ความมั่นใจของทั้งคำสั่ง = คำที่ AI ลังเลที่สุด (ไม่นับพวกวงเล็บกับเครื่องหมายคำพูด)
    if form:
        global sure
        chances = [math.exp(w["logprob"]) for w in r.get("logprobs", []) if re.search(r"\w", w["token"])]
        sure = round(min(chances, default=1), 2)
    return r["message"]["content"]


def is_danger(text):
    """ให้ AI คิดทวนเรื่องเดียวว่าประโยคนี้มีอันตรายจริงไหม กันตัดไฟมั่วตอนคนแค่บ่นร้อนหรือบ่นต้นไม้แห้ง"""
    global sure
    before = sure
    messages = [{"role": "system", "content": DANGER}]
    for e in bank.find_examples(text):              # ให้ดูตัวอย่างที่คล้ายในคลังก่อนตัดสิน
        messages.append({"role": "user", "content": e["text"]})
        messages.append({"role": "assistant", "content": "อันตราย" if "emergency_cutoff" in e["do"] else "ปลอดภัย"})
    messages.append({"role": "user", "content": bank.clean(text)})
    reply = ask_ai(messages, {"enum": ["อันตราย", "ปลอดภัย"]})
    sure = before
    return "ปลอดภัย" not in reply        # ถ้า AI ไม่ตอบ ถือว่าอันตรายไว้ก่อน


def not_on_table(text):
    """สั่งเปิดปิดของที่ไม่มีบนโต๊ะไหม เช่น "เปิดจอ" ("เปิดเลย" "ปิดมัน" ไม่นับ เพราะหมายถึงของที่คุยกันอยู่)"""
    easy = bank.clean(text)
    found = re.search(r"(?:เปิด|ปิด)(.+)", easy)
    return bool(found) and not re.search(ON_TABLE, easy) and re.sub(SMALL_WORDS, "", found[1]) != ""


def said_state(text):
    """คนพูดว่าเปิดหรือปิดกันแน่ คืน "" ถ้าพูดทั้งสองอย่าง หรือเป็นประโยคปฏิเสธ/คำถาม"""
    if re.search("ไม่|อย่า|เลิก|หยุด|พอ|อยู่|ลืม|ทำไม|ยัง|ไหม|ถ้า|กว่า", bank.clean(text)):
        return ""
    turn_on, turn_off = "เปิด" in text, re.search("(?<!เ)ปิด", text)
    return "" if bool(turn_on) == bool(turn_off) else "ON" if turn_on else "OFF"


def guess_feeling(text):
    """ให้ AI เดาว่าคนที่บ่นอ้อมๆ กำลังรู้สึกอะไร คืนคำสั่งที่น่าจะช่วยได้ ถ้าไม่เกี่ยวกับของบนโต๊ะคืน None"""
    messages = [{"role": "system", "content": "คนที่นั่งโต๊ะทดลองพูดประโยคนี้ เขากำลังเจอปัญหาอะไร เลือก 1 คำ: "
                 + " / ".join(FEELING) + "\nไม่เกี่ยว = คุยเล่นหรือบ่นเรื่องอื่น"}]
    for f in bank.FEELINGS:
        messages += [{"role": "user", "content": f["text"]}, {"role": "assistant", "content": json.dumps(f["feeling"], ensure_ascii=False)}]
    messages.append({"role": "user", "content": bank.clean(text)})
    found = FEELING.get(ask_ai(messages, {"enum": list(FEELING)}).strip('" \n'))
    return {"tool": "set_load_relay", "device": found[0], "state": found[1]} if found else None


def answer(text):
    """ช่องทางเดียวที่ใช้คุยกับ JARVIS ส่งข้อความเข้ามา ได้ข้อความกลับไป (พิมพ์หรือแปลงมาจากเสียงก็ได้)"""
    try:
        return think(text)
    except ValueError:                  # AI กรอกแบบฟอร์มผิด หรือเขียนยาวจนโดนตัดกลางทาง
        return "ขอโทษครับเจ้านาย ผมยังไม่ได้ทำอะไรนะครับ ลองบอกอีกแบบได้ไหม", []


def think(text):
    """ตอบ 1 ประโยค คืน (คำตอบ, รายการช่วงเวลาที่ไปดูข้อมูลมา)  0 = ค่าตอนนี้"""
    global waiting, sure, asked_day
    looked = []
    text = plug_to_name(text)

    # ถ้าเพิ่งถามยืนยันไป ดูก่อนว่าเจ้านายตอบใช่หรือไม่ใช่
    old, waiting = waiting, None
    time = re.search(r"([\d.]+) *(วินาที|วิ|นาที|ชั่วโมง|ชม)", bank.read_number(text))
    if old and old.get("hot") and time and not re.search("ปิด|ไม่", text) and not named_devices(text):
        unit = {"ว": "seconds", "น": "minutes", "ช": "hours"}[time[2][0]]       # ตอบมาเป็นเวลา ใช้เวลานั้นแทนที่เสนอไป
        for c in old["calls"]:
            c["amount"], c["unit"] = float(time[1]), unit
        return do_calls(old["calls"], old["text"], "", looked), looked
    if old and re.match(YES, text.lower().strip()):
        return do_calls(old["calls"], old["text"], "", looked), looked
    if old and old.get("hot") and re.match(NO, text.lower().strip()):
        return "ได้ครับเจ้านาย งั้นยังไม่เปิดนะครับ", looked
    if old and re.match(NO, text.lower().strip()):
        return "ได้ครับเจ้านาย ผมยังไม่ได้ทำอะไร ลองบอกใหม่อีกทีได้เลย", looked

    if re.search(SET_PRICE, text):      # เงินต้องไม่ผิด ให้คนกรอกเอง ไม่ให้ AI ตั้ง
        return "ตั้งค่าไฟได้ที่หน้า การใช้ไฟ ช่อง ค่าไฟหน่วยละกี่บาท ครับเจ้านาย", looked

    # ถามยอดไฟของวันที่เจาะจง โค้ดหาวันและตัวเลขให้ แล้ว AI ตอบจากยอดของวันนั้นเท่านั้น
    before_day, asked_day = asked_day, False
    spans = days.find_days(bank.read_number(text)) if before_day or re.search(ABOUT_DAY, text) else []
    if spans != []:
        asked_day = True                # ประโยคถัดไปถามต่อสั้นๆ ได้ เช่น "แล้ววันที่ 26 ล่ะ"
        reply = answer_days(text, spans)
        history.append([{"role": "user", "content": text}, {"role": "assistant", "content": json.dumps([{"tool": "talk", "reply": reply.split("\n")[0]}], ensure_ascii=False)},
                        {"role": "user", "content": "(ผล: " + reply + ")"}])
        return reply, looked

    # พิมพ์ "ใช่" เฉยๆ ทั้งที่เราไม่ได้ถามอะไรอยู่ ห้ามให้ AI เดาคำสั่งเอง
    asked = history and "ไหม" in history[-1][-1]["content"]
    if not old and not asked and re.fullmatch(BARE_YES, text.lower().strip()):
        return "ตอนนี้ไม่มีอะไรรอยืนยันครับเจ้านาย อยากให้ทำอะไรบอกได้เลย", looked

    # ขั้น 1: เตรียมประโยค ถ้ามีภาษาอังกฤษบวกคำแปลไปด้วย
    question = bank.read_number(text)
    if re.search("[a-zA-Z]", text) or bank.fix_typo(text) != text:
        question += f"\n(แปลว่า: {bank.clean(text)})"

    # ขั้น 2: เตรียมบทสนทนา = คำสั่งประจำตัว + ตัวอย่างที่คล้าย + เรื่องที่เพิ่งคุยกัน + ประโยคนี้
    messages = [{"role": "system", "content": SYSTEM}]
    for e in bank.find_examples(text):
        messages.append({"role": "user", "content": e["text"]})
        messages.append({"role": "assistant", "content": e["do"]})
    if history:                         # กำลังคุยค้างอยู่ ให้ดูตัวอย่างการคุยต่อเนื่องด้วย
        for d in bank.find_dialogs(text):
            messages += [{"role": "user", "content": d["before"]}, {"role": "assistant", "content": d["before_do"]},
                         {"role": "user", "content": d["text"]}, {"role": "assistant", "content": d["do"]}]
    for old in history[-REMEMBER:]:
        messages += old
    messages.append({"role": "user", "content": question})

    # ขั้น 3: ให้ AI กรอกแบบฟอร์ม
    plan = ask_ai(messages, FORM)
    calls = read_plan(plan)

    # ถ้า AI แค่พูดว่าเปิดหรือปิดให้ แต่ไม่ได้สั่งบอร์ด ให้กรอกใหม่ด้วยแบบฟอร์มที่ห้ามแค่พูด
    if len(calls) == 1 and calls[0]["tool"] == "talk" and says_done(calls[0]["reply"]):
        plan = ask_ai(messages, FORM_DO)
        calls = read_plan(plan)

    # ถ้าจะตัดไฟฉุกเฉินแต่ไม่มั่นใจเต็มที่ ให้คิดทวน ถ้าไม่อันตรายจริงให้เลือกคำสั่งใหม่
    if "emergency_cutoff" in plan and sure < CUT_NOW and not re.search(SURE_DANGER, text) and not is_danger(text):
        plan = ask_ai(messages, FORM_SAFE)
        calls = read_plan(plan)
        sure = 0                            # เคยสงสัยว่าอันตราย จะสั่งอุปกรณ์อะไรต้องถามก่อนเสมอ
        feeling = None if re.search(DEVICE_WORDS, bank.clean(text)) else guess_feeling(text)
        sure = 0
        if feeling:
            calls = [feeling]
        if not any(c["tool"] in ("set_load_relay", "set_load_if") for c in calls):
            waiting = {"calls": [{"tool": "emergency_cutoff", "reason": text}], "text": text}
            return "เจ้านายเห็นอะไรอันตรายอยู่ไหมครับ ให้ผมตัดไฟทุกช่องเลยใช่ไหมครับ", looked

    # เขาไม่ได้พูดชื่อของตรงๆ อาจกำลังบ่นอ้อมๆ ให้เดาความรู้สึกมาเทียบ ถ้าได้ไม่ตรงกันใช้ความรู้สึก แต่ต้องถามก่อน
    elif not re.search(DEVICE_WORDS, bank.clean(text)) and not history and len(calls) == 1 and (
            calls[0]["tool"] == "set_load_relay" or (calls[0]["tool"] == "talk" and sure < ASK_BELOW and bank.LOOK_UP not in plan)):
        before = sure
        feeling = guess_feeling(text)
        same = feeling and all(calls[0].get(k) == feeling[k] for k in feeling)
        if feeling and not same and sure >= GUESS_ABOVE:
            calls = [feeling]
            sure = min(sure, ASK_BELOW - 0.01)
        else:
            sure = before

    # เวลาที่สั่งต้องมาจากคนพูด ถ้า AI ใส่เลขเอง ให้ใช้เวลาของคำสั่งก่อนหน้า (ถ้ามี) แล้วถามก่อน
    heard = question + json.dumps(history[-REMEMBER:], ensure_ascii=False)
    time_said = re.search(r"\d|ครึ่ง|นาที|ชั่วโมง|วินาที|เดิม|เท่า|เหมือน|ด้วย|อีกที|เมื่อกี้", question)
    for c in calls:
        if not time_said:               # ประโยคนี้ไม่ได้พูดเรื่องเวลาเลย ห้าม AI เติมเวลาให้เอง
            c.pop("amount", None)
        if c.get("amount") is not None and "ครึ่ง" not in heard and made_up(f"{c['amount']:g}", heard):
            c.pop("amount")
            old = re.findall(r'"amount": ([\d.]+), "unit": "(\w+)"', " ".join(h[1]["content"] for h in history))
            if old:
                c["amount"], c["unit"] = float(old[-1][0]), old[-1][1]
            sure = min(sure, ASK_BELOW - 0.01)

    # คนพูดชื่อของชัดๆ ชิ้นเดียว เช่น "เปิดไฟ" แต่ AI เลือกชิ้นอื่น (มักติดมาจากเรื่องที่เพิ่งคุย) ให้เชื่อคนพูด
    named = named_devices(text)
    orders = [c for c in calls if c["tool"] in ("set_load_relay", "set_load_if")]
    if len(named) == 1 and len(orders) == 1:
        if len(named[0]) > 1:           # มีหลายตัวที่เรียกแบบนี้ได้ เช่น พัดลม 2 ตัว
            return "หมายถึงตัวไหนครับเจ้านาย " + " หรือ ".join(board.DEVICES[d]["name"] for d in named[0]), looked
        orders[0]["device"] = named[0][0]
    # คนพูดว่าเปิด แต่ AI เลือกปิด (หรือกลับกัน) ให้เชื่อคนพูด
    if len(orders) == 1 and said_state(text):
        orders[0]["state"] = said_state(text)
    # ถามว่าตอนนี้อะไรเปิดอยู่ ต้องไปดูที่บอร์ดก่อนเสมอ ห้าม AI ตอบเองจากความจำ
    if len(calls) == 1 and calls[0]["tool"] == "talk" and re.search(ASK_NOW, text) and not re.search(NOT_NOW, text):
        calls = [{"tool": "get_live_power"}]
        plan = json.dumps(calls)
    # สั่งของที่ไม่ได้เสียบอยู่ ห้ามเดาเป็นของอื่น ถ้า AI มั่นใจว่าเป็นคำพิมพ์ผิดก็ยังต้องถามก่อน
    name = missing_name(text)
    gone = [c["device"] for c in orders if c["device"] not in [*board.DEVICES, "all"]]      # บ่นร้อน แต่ไม่มีพัดลม
    just_talk = len(calls) == 1 and calls[0]["tool"] == "talk" and bank.LOOK_UP not in plan
    if gone or (name and orders) or (just_talk and name in [k["name"] for k in board.KNOWN.values()]):
        known = not not_on_table(text) or name in [k["name"] for k in board.KNOWN.values()]
        if gone or known or sure < ASK_BELOW:
            calls = [{"tool": "talk", "reply": not_here(board.info(gone[0])["name"] if gone else name)}]
            plan = json.dumps(calls, ensure_ascii=False)
        sure = min(sure, ASK_BELOW - 0.01)

    # ขั้น 4: ถ้าจะสั่งอุปกรณ์แต่ AI ไม่ค่อยมั่นใจ ถามก่อน
    # เรื่องอันตรายตัดไฟเลยไม่ต้องถาม
    danger = [c for c in calls if c["tool"] == "emergency_cutoff"]
    orders = [c for c in calls if c["tool"] in ("set_load_relay", "set_load_if")]
    if danger:
        reply = do_calls(danger, text, "", looked)
    elif orders and sure < ASK_BELOW:
        waiting = {"calls": calls, "text": text}
        reply = "เจ้านายหมายถึงให้ผม" + " แล้ว".join(tools.describe(c) for c in orders) + " ใช่ไหมครับ"
    else:
        # ขั้น 5: ทำตาม
        known = SYSTEM + question + json.dumps(history[-REMEMBER:], ensure_ascii=False)     # ข้อมูลจริงที่ AI รู้
        talk = len(calls) == 1 and calls[0]["tool"] == "talk"
        before = sure
        reply = do_calls(calls, text, known, looked)

        # AI แค่พูดว่าไม่รู้ หรือรับปากลอยๆ ทั้งที่อาจมีเครื่องมือให้ใช้ ให้เลือกเครื่องมือดูอีกที ถ้าจะสั่งอุปกรณ์ต้องถามก่อน
        # หรือลอกคำตอบของเรื่องที่แล้วมาตอบ ทั้งที่คำถามใหม่ต้องไปดูที่บอร์ด
        copied = history and reply[:20] in history[-1][-1]["content"]
        if talk and (copied or (before < ASK_BELOW and (says_done(reply) or re.search(NO_ANSWER, reply)))):
            plan2 = ask_ai(messages, FORM_DO)
            calls = read_plan(plan2)
            order = any(c["tool"] in ("set_load_relay", "set_load_if") for c in calls)
            if (order and re.search(DEVICE_WORDS, bank.clean(text))) or (not order and re.search(ABOUT_POWER, text)):
                plan = plan2
                if order and missing_name(text):
                    reply = not_here(missing_name(text))
                elif order:
                    waiting = {"calls": calls, "text": text}
                    reply = "เจ้านายหมายถึงให้ผม" + " แล้ว".join(tools.describe(c) for c in calls if "device" in c) + " ใช่ไหมครับ"
                else:
                    reply = do_calls(calls, text, known, looked)
            elif says_done(reply) or re.search("[a-z]+_[a-z]+", reply):
                reply = "เรื่องนี้ผมไม่แน่ใจครับเจ้านาย ลองบอกอีกแบบได้ไหม"
            sure = before

    history.append([{"role": "user", "content": text}, {"role": "assistant", "content": plan},
                    {"role": "user", "content": "(ผล: " + reply + ")"}])
    return reply, looked


def do_calls(calls, text, known, looked):
    """ทำตามคำสั่งทีละอย่าง แล้วคืนคำตอบตามผลจริง"""
    global waiting
    replies = []
    hot = []                            # ของร้อนที่ยังไม่ได้บอกเวลา
    if any("period" in c for c in calls):       # สรุปการใช้ไฟมีคำแนะนำอยู่แล้ว ไม่ต้องพูดซ้ำอีกรอบ
        calls = [c for c in calls if c["tool"] != "talk"]
    for call in calls:
        name = call.pop("tool")
        if name == "talk" and bank.LOOK_UP in call["reply"]:
            replies.append(answer_note(text))
            continue
        if name == "talk":
            replies.append(check_talk(call["reply"], known, text))
            continue
        try:
            result = tools.use_tool(name, call, looked, text)
        except (KeyError, TypeError, ValueError):
            result = "คำสั่งนี้ผมยังไม่เข้าใจครับเจ้านาย เลยยังไม่ได้ทำ ลองบอกอีกแบบได้ไหม"
        if type(result) == dict:        # ได้ตัวเลขมา ให้ AI เล่าเป็นภาษาคน
            result = explain(text, result)
        elif "เป็นของร้อน" in result:       # ยังไม่ได้เปิด เสนอเวลาไป แล้วรอเจ้านายตอบ
            hot.append({**call, "tool": name, "amount": HOT_MINUTES, "unit": "minutes"})
        replies.append(result)

    if hot:
        waiting = {"calls": hot, "text": text, "hot": True}
        replies.append("ให้ผม" + " แล้ว".join(tools.describe(c) for c in hot) + " เลยไหมครับ หรือจะเอากี่นาทีบอกได้เลย")
    return "\n".join(replies)


def says_done(reply):
    """AI พูดว่าเปิดหรือปิดให้แล้วไหม (ใช้จับตอนที่พูดแต่ไม่ได้ทำ)"""
    for part in reply.split("\n"):
        found = re.search("(เปิด|ปิด|ตัดไฟ|หยุด).{0,20}(แล้วครับ|เลยครับ|ให้ครับ|ได้ครับ|นะครับ)|ผม(จะ|จะลอง|ขอ)?(เปิด|ปิด).{0,25}(ครับ|ทันที)|ผม(จะ|กำลัง)(เช็|ตรวจ)|ให้ผม(เปิด|ปิด).{0,20}(ทันที|เลย)", part)
        # คำพวกนี้แปลว่าไม่ได้โม้ เช่น "ไม่เปิดนะครับ" "ถ้าอยากเปิดบอกได้เลยครับ"
        if found and not re.search("ไม่|อยู่|ถ้า|ไหม|บอก|สั่ง|อยาก", part[:found.end()]):
            return True
    return False


def made_up(reply, facts):
    """AI แต่งตัวเลขขึ้นมาเองไหม: ตัวเลขทุกตัวในคำตอบต้องมีอยู่ในข้อมูลที่เราให้ไป"""
    numbers = re.findall(r"\d+(?:\.\d+)?", reply)
    known = re.findall(r"\d+(?:\.\d+)?", facts)
    if reply.strip() == "" or re.search("[\u4e00-\u9fff]", reply):     # ไม่ได้ตอบ หรือหลุดตัวอักษรจีน ถือว่าใช้ไม่ได้
        return True
    return any(float(n) not in [float(k) for k in known] for n in numbers)


def check_talk(reply, known, text):
    """ตรวจคำพูดของ AI: ห้ามโม้ว่าทำแล้ว ถ้าแต่งตัวเลขหรือหลุดภาษาจีน ให้ไปอ่านความรู้ก่อนแล้วตอบใหม่"""
    if says_done(reply):
        return "ผมยังไม่ได้ทำอะไรนะครับเจ้านาย ลองบอกอีกแบบได้ไหม"
    if made_up(reply, known):
        return answer_note(text)
    return reply


def answer_note(text):
    """ตอบคำถามความรู้ โดยให้ AI อ่านความรู้จาก data/notes.csv ก่อน"""
    notes = bank.find_notes(text)
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกร สุภาพ เรียกผู้ใช้ว่า เจ้านาย "
                     "เลือกความรู้ข้อที่ตรงกับคำถาม แล้วตอบตามนั้นสั้นๆ 1-2 ประโยค ห้ามเติมเรื่องที่ไม่มีในความรู้ "
                     "ถ้าไม่มีข้อไหนตอบคำถามได้ ให้บอกว่าไม่มีข้อมูลเรื่องนี้"},
                    {"role": "user", "content": f"ความรู้:\n{notes}\n\nคำถาม: {text}"}])
    if made_up(reply, notes + text):
        return "เรื่องนี้ผมไม่แน่ใจครับเจ้านาย ไม่อยากเดา"
    return reply


THAI = {"span": "ข้อมูลนี้เป็นของช่วง", "power": "ไฟที่ใช้ตอนนี้ (วัตต์)", "current": "กระแสตอนนี้ (แอมป์)", "voltage": "แรงดัน (โวลต์)", "on": "อุปกรณ์ที่เปิดอยู่ตอนนี้",
        "locked": "บอร์ดล็อกอยู่ไหม", "today": "ยอดใช้ไฟของวันนี้", "normal": "ค่าปกติของแต่ละตัว",
        "avg_w": "ไฟเฉลี่ย (วัตต์)", "max_w": "ไฟสูงสุดหรือพีค (วัตต์)", "peak_time": "เวลาที่ไฟสูงสุด",
        "on_at_peak": "อุปกรณ์ที่เปิดอยู่ตอนไฟสูงสุด", "spike_count": "", "energy_wh": "ใช้ไฟไปทั้งหมด (วัตต์ชั่วโมง)",
        "cost_baht": "ค่าไฟ (บาท)", "on_minutes": "แต่ละตัวเปิดไปกี่นาที", "problems": "อาการผิดปกติ (ว่าง = ไม่มี)", "on_now": "อุปกรณ์ที่เปิดอยู่ตอนนี้"}


def explain(text, result):
    """ให้ AI ตอบคำถามจากตัวเลขที่วัดได้ ถ้าตอบเลขผิดให้โค้ดรายงานเอง"""
    if result.get("devices") == []:
        return tools.report(result)
    data = dict(result)
    problems = ""
    if "on" in data:
        data["on"] = power_log.thai_names(data["on"]) or "ไม่มีอะไรเปิดอยู่"
    if data.get("problems"):            # เรื่องของเสียสำคัญ โค้ดบอกเองคำต่อคำ กัน AI เล่าเพี้ยน
        problems = "\nอาการผิดปกติที่พบ\n" + "\n".join("- " + p for p in data["problems"])
        data["problems"] = f"พบ {len(data['problems'])} เรื่อง รายละเอียดอยู่ท้ายคำตอบแล้ว"
    if "period" in data:
        return advise(text, result)
    if "avg_w" in data:                 # ดูย้อนหลังก็ให้เห็นด้วยว่าตอนนี้เปิดอะไรอยู่
        data["on_now"] = power_log.thai_names(board.read()["on"]) or "ไม่มีอะไรเปิดอยู่"
    # เปลี่ยนชื่อช่องเป็นภาษาไทย AI ตัวเล็กจะได้รู้ว่าเลขไหนคืออะไร
    names = {**THAI, "spike_count": f"จำนวนครั้งที่ไฟพุ่งหรือเด้งเกิน {data.get('over_watt')} วัตต์"}
    data = json.dumps({names[k]: data[k] for k in names if k in data}, ensure_ascii=False)
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. เรียกผู้ใช้ว่า เจ้านาย ตอบคำถามจากข้อมูลที่วัดได้เท่านั้น ห้ามเติมเรื่องที่ไม่มีในข้อมูล ตอบสั้นๆ 1-2 ประโยค"},
                    {"role": "user", "content": f"ข้อมูลที่วัดได้: {data}\nคำถาม: {text}"}])
    # แต่งตัวเลข หรือบอกว่าไม่มีอะไรเปิดทั้งที่เปิดอยู่ ไม่ใช้คำตอบ AI
    # หรือตอบชื่ออุปกรณ์ที่ไม่ได้เปิดอยู่เลยสักตัว
    names_on = [board.DEVICES[d]["name"] for d in result.get("on", [])]
    said = [d["name"] for d in board.DEVICES.values() if d["name"] in reply]
    wrong_name = names_on and said and "กี่" not in text and not set(said) & set(names_on)
    # ถามว่าตอนนี้กินไฟเท่าไร แต่ AI ไปหยิบยอดของวันนี้มาตอบ
    not_now = "power" in result and "ตอนนี้" in text and re.search("กินไฟ|ใช้ไฟ|วัตต์", text) and (
        re.search("วัตต์ชั่วโมง|บาท", reply) or f"{result['power']:g}" not in re.findall(r"\d+(?:\.\d+)?", reply))
    if made_up(reply, data + text) or wrong_name or not_now or (board.read()["on"] and re.search("ไม่มี.{0,15}เปิด", reply)):
        return tools.report(result) if "power" in result else tools.report(result) + "\n" + tools.report(board.read())
    return reply + problems


def answer_days(text, spans):
    """ตอบยอดของวันที่ถาม  ไม่มีข้อมูลก็บอกว่าไม่มี ไม่ส่งไปให้ AI เดา"""
    if spans is None:
        return "ผมหาวันที่นี้ในปฏิทินไม่เจอครับเจ้านาย ลองบอกใหม่ เช่น วันที่ 25 ธันวา"
    results = []
    for start, end in spans[:MAX_SPANS]:
        want = [str(start + timedelta(days=i)) for i in range((end - start).days + 1)]
        results.append(power_log.day_summary(days.thai_span(start, end), want))
    if len(results) == 1:
        return advise(text, results[0]) if results[0]["devices"] else tools.report(results[0])
    reply = "\n".join(tools.report(r) for r in results)
    have = sorted([r for r in results if r["devices"]], key=lambda r: r["total_wh"], reverse=True)
    if len(have) > 1:                   # เทียบกันด้วยโค้ด AI ตัวเล็กลบเลขผิดบ่อย
        reply = f"{have[0]['period']} ใช้ไฟมากสุด มากกว่า {have[-1]['period']} อยู่ {have[0]['total_wh'] - have[-1]['total_wh']:.2f} วัตต์ชั่วโมงครับเจ้านาย\n" + reply
    return reply


def unknown_thing(text, result):
    """คนถามถึงของที่ไม่มีในข้อมูลไหม เช่น "ตู้เย็นใช้ไฟเท่าไหร่" คืนชื่อของนั้น ถ้าไม่มีคืนค่าว่าง"""
    found = re.search("(.*?)(ใช้ไฟ|กินไฟ|ใช้ไป|กินไป|เปลืองไฟ)", days.cut_days(text))
    if not found:
        return ""
    name = re.sub(NOT_THING_WORDS, " ", found[1]).split()
    name = name[-1] if name else ""
    have = [x["name"] for x in result["devices"]] + [w for d in board.DEVICES.values() for w in [d["name"], *d.get("other", "").split(",")]]
    if len(name) < 2 or not re.fullmatch("[ก-๙a-zA-Z]+", name) or re.search("|".join(CALLED.values()), name.lower()):
        return ""
    return "" if any(w.strip() and (w.strip() in name or name in w) for w in have) else name


def wrong_owner(reply, result):
    """AI เอายอดของตัวหนึ่งไปบอกว่าเป็นของอีกตัวไหม: พูดยอดของตัวไหน ต้องมีชื่อตัวนั้นอยู่ในประโยคเดียวกัน"""
    for part in reply.split("\n"):
        for n in re.findall(r"(\d+(?:\.\d+)?) *วัตต์ชั่วโมง", part):
            owner = [x["name"] for x in result["devices"] if x["wh"] == float(n)]
            if owner and float(n) != result["total_wh"] and not any(name in part for name in owner):
                return True
    return False


def saving_tip(name):
    """หาวิธีประหยัดไฟของสิ่งนี้ ถ้าคลังความรู้ไม่มีข้อเฉพาะ ใช้คำแนะนำทั่วไป ห้ามหยิบของตัวอื่นมา"""
    for d in KIND:
        if re.match(KIND[d], name.lower()):
            return bank.find_notes("วิธีประหยัดไฟ " + board.KNOWN[d]["name"]).split("\n")[0]
    return OTHER_TIP


def fix_unit(reply, result):
    """AI ชอบพูด "วัตต์" ทั้งที่เลขนั้นเป็นวัตต์ชั่วโมง ให้โค้ดเติมหน่วยให้ถูก"""
    watts = [x["watt"] for x in result["devices"]]
    whs = [result["total_wh"], result["before_wh"], result.get("save_wh")] + [x["wh"] for x in result["devices"]]
    return re.sub(r"(\d+(?:\.\d+)?) *วัตต์(?! *ชั่วโมง|-ชั่วโมง)",
                  lambda m: f"{m[1]} วัตต์ชั่วโมง" if float(m[1]) in whs and float(m[1]) not in watts else m[0], reply)


def advise(text, result):
    """สรุปการใช้ไฟรายวัน รายสัปดาห์ รายเดือน: AI ตอบและแนะนำ ส่วนตารางตัวเลขมาจากโค้ด"""
    thing = unknown_thing(text, result)
    if thing != "":                     # ไม่มีข้อมูลก็บอกตรงๆ ว่าไม่มี ไม่ส่งไปให้ AI เดา
        return f"ผมไม่มีข้อมูลการใช้ไฟของ{thing}ครับเจ้านาย ที่มีคือ\n" + tools.report(result)
    data = tools.report(result, more=False)     # ไม่ส่งช่วงเวลากับราคาไป AI ตัวเล็กชอบเอามาปนกับยอดรวม
    # ให้ AI อ่านตารางเดียวกับที่คนเห็น มีหน่วยครบ จะได้ไม่เรียกหน่วยผิด
    if result["devices"][0]["hours"] >= result.get("days", 1):       # เปิดเกินวันละ 1 ชั่วโมง ถึงจะแนะนำให้ลดวันละ 1 ชั่วโมงได้
        data += f"\nถ้าเปิด{result['devices'][0]['name']}น้อยลงวันละ 1 ชั่วโมง 30 วันจะลดได้ {result['save_wh']} วัตต์ชั่วโมง"
    tip = saving_tip(result["devices"][0]["name"])
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกร สุภาพ เรียกผู้ใช้ว่า เจ้านาย ตอบแค่ 2 ประโยคสั้นๆ ห้ามทำเป็นข้อๆ "
                     "ประโยคแรกตอบคำถามจากข้อมูล ประโยคที่สองแนะนำวิธีใช้ 1 อย่างจากความรู้ที่ให้ไป ห้ามคิดเลขเอง ห้ามเติมเรื่องที่ไม่มี "
                     "ไม่ต้องไล่ทีละอุปกรณ์ เพราะมีตารางต่อท้ายให้แล้ว"},
                    {"role": "user", "content": f"ข้อมูล:\n{data}\nความรู้: {tip}\nคำถาม: {text}"}])
    reply = re.sub(r"(?m)^\s*\d+[.)] +", "- ", reply)       # เลขข้อ 1. 2. 3. ไม่ใช่ตัวเลขที่แต่งขึ้น
    if not re.search("ต่อวัน|วันละ|เฉลี่ย", text):       # ยอดนี้เป็นยอดรวม ไม่ใช่ยอดต่อวัน
        reply = re.sub(" *(ต่อวัน|ต่อชั่วโมง|ต่อเดือน|ต่อครั้ง)", "", reply)
    bad = made_up(reply, data + tip + text) or wrong_owner(reply, result)
    if bad:                             # AI แต่งเลข ใช้คำแนะนำจากคลังความรู้ตรงๆ แทน
        return tools.report(result) + "\nแนะนำ: " + tip.split(": ", 1)[1]
    reply = fix_unit(reply.replace("หน่วยวัตต์", "วัตต์"), result)
    return reply.replace("**", "").replace("\n\n", "\n") + "\n" + tools.report(result)


def think_why(what, knowledge):
    """ให้ AI วิเคราะห์ว่าเหตุการณ์น่าจะเกิดจากอะไร จากค่าที่วัดได้ บวกความรู้ช่าง 1 ข้อที่ตรงกับอาการ"""
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกร สุภาพ เรียกผู้ใช้ว่า เจ้านาย "
                     "เอาความรู้ช่างมาคิดกับเหตุการณ์นี้ แล้วบอกเป็นภาษาพูด 2-3 ประโยคสั้นๆ ว่า น่าจะเกิดจากอะไร "
                     "เพราะอะไรถึงคิดแบบนั้น และควรไปเช็กตรงไหน พูดเฉพาะอุปกรณ์ที่อยู่ในเหตุการณ์ ห้ามแต่งเรื่องเพิ่ม"},
                    {"role": "user", "content": f"เหตุการณ์: {what}\nความรู้ช่าง: {knowledge}"}])
    if made_up(reply, what + knowledge):
        return ""
    return reply.replace("**", "").replace("\n\n", "\n")


set_plugs(board.load_plugs())         # เปิดโปรแกรมมา ใช้ที่ผู้ใช้เคยกรอกไว้
