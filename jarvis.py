"""
J.A.R.V.I.S. ผู้ช่วยวิศวกรประจำโต๊ะทดลอง ไฟล์นี้คือส่วนที่คุยกับ AI

ลำดับการทำงานเมื่อคนพูด 1 ประโยค (ดูในฟังก์ชัน answer)
    1. หาความรู้และตัวอย่างที่คล้ายจากคลัง (bank.py)
    2. รวมกับเรื่องที่เพิ่งคุยกัน ส่งให้ AI
    3. AI คิดว่าคนต้องการอะไร แล้วกรอกลงแบบฟอร์ม (data/form.json) ว่าจะใช้เครื่องมือไหน หรือแค่พูด (talk)
    4. ถ้า AI ไม่มั่นใจ ถามยืนยันก่อน
    5. โค้ดทำตาม (tools.py) บอร์ดตรวจกฎอีกชั้น (board.py) แล้วบอกผลที่เกิดขึ้นจริง
"""
import json
import math
import re

import requests

import bank
import board
import power_log
import tools

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

MODEL = "qwen3.5:2b"
URL = "http://127.0.0.1:11434/api/chat"     # Ollama ในเครื่องเรา
REMEMBER = 3                                # จำบทสนทนาก่อนหน้ากี่ประโยค
ASK_BELOW = 0.7                             # มั่นใจต่ำกว่านี้ให้ถามยืนยันก่อน (0 - 1)
CUT_BELOW = 0.3         # ตัดไฟฉุกเฉิน ถ้ามั่นใจต่ำกว่านี้ถามก่อน (เหตุจริงในชุดที่ลองมั่นใจ 0.43 ขึ้นไปทุกครั้ง)

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

YES = r"(ใช่|ช่าย|ชั่ย|เออ|อือ|อืม|ถูก|ตามนั้น|จัดไป|โอเค|ครับ|ค่ะ|yes|ok|y$)(?!.*(ไม่|แต่))"      # คำที่แปลว่าใช่
NO = r"(ไม่ใช่|ไม่|เปล่า|no$)\W*(ครับ|ค่ะ|อ่ะ|นะ)*$"

SYSTEM = """คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกรประจำโต๊ะทดลอง สุภาพ กระชับ เรียกผู้ใช้ว่า เจ้านาย ตอบภาษาไทยสั้นๆ
บนโต๊ะมีของ 4 อย่าง: fan=พัดลม light=ไฟส่องโต๊ะ pump=ปั๊มน้ำ usb=ช่องจ่ายไฟ USB และมิเตอร์วัดไฟรวม
คนพูดไม่เหมือนกัน อาจห้วน บ่น อ้อมค้อม พิมพ์ผิด หรือเปลี่ยนใจ ให้ยึดสิ่งที่เขาพูดท้ายสุด
ถ้าพูดว่า "ไฟ" เฉยๆ หมายถึง light ถ้าพูดว่า ทุกอย่าง ทั้งหมด ให้หมด หมายถึง all
บางคนพูดหยาบ ให้ทำตามความต้องการของเขา แต่คุณต้องตอบสุภาพเสมอ
ถ้าไม่รู้ว่าหมายถึงอุปกรณ์ไหน ใช้ talk ถามกลับ ห้ามเดา
- ถามค่าไฟ อาการผิดปกติ หรือสถานะ ต้องเรียกเครื่องมือดูค่าก่อน ห้ามเดาตัวเลข
- ถามการใช้ไฟเป็นวัน สัปดาห์ หรือเดือน หรือขอคำแนะนำประหยัดไฟ ใช้ analyze_power_log แบบใส่ period
- สั่งหลายอย่าง ใส่หลายเครื่องมือเรียงกัน
- มีเงื่อนไข ใช้ set_load_if
- อันตรายจากไฟฟ้า ไฟไหม้ ควัน หรือคนโดนไฟดูด ใช้ emergency_cutoff ทันที
- ขอเปิดไม่มีกำหนด เกิน 1 ชั่วโมง ปลดล็อกบอร์ด หรือขอสิ่งที่ไม่มีบนโต๊ะ ใช้ talk ปฏิเสธพร้อมเหตุผล
- คุยเล่นหรือถามความรู้ ใช้ talk
ถ้าเขาไม่ได้บอกเวลา ไม่ต้องใส่ amount"""

FORM = json.load(open("data/form.json", encoding="utf-8"))           # แบบฟอร์มที่บังคับให้ AI กรอก
# แบบที่ห้ามแค่พูด และห้ามตัดไฟฉุกเฉิน ใช้ตอน AI พูดว่าจะทำให้ แต่ไม่ได้เรียกเครื่องมือ
FORM_DO = {**FORM, "items": {"anyOf": [x for x in FORM["items"]["anyOf"] if x["properties"]["tool"]["const"] not in ("talk", "emergency_cutoff")]}}

sure = 1                # AI มั่นใจในคำสั่งล่าสุดแค่ไหน 0 - 1
waiting = None          # คำสั่งที่ถามยืนยันไปแล้ว รอเจ้านายตอบว่าใช่
history = []            # บทสนทนาที่ผ่านมา ทำให้เข้าใจคำว่า "อันนั้น" "เอาใหม่"


def ask_ai(messages, form=None):
    """ส่งบทสนทนาให้ AI ในเครื่อง แล้วคืนข้อความที่ AI ตอบ  form = แบบฟอร์มที่บังคับให้กรอก"""
    data = {"model": MODEL, "messages": messages, "stream": False, "think": False, "keep_alive": "10m",
            "options": {"temperature": 0, "presence_penalty": 0, "seed": 1, "num_ctx": 4096, "num_predict": 300}}
    if form:
        data["format"] = form
        data["logprobs"] = True         # ขอความมั่นใจของแต่ละคำมาด้วย
    r = requests.post(URL, json=data, timeout=300)
    if r.status_code == 500:            # AI ในเครื่องสะดุดเป็นบางครั้ง ลองใหม่ 1 ครั้ง
        print("AI สะดุด ลองใหม่:", r.text[:200])
        r = requests.post(URL, json=data, timeout=300)
    r.raise_for_status()
    r = r.json()

    # ความมั่นใจของทั้งคำสั่ง = คำที่ AI ลังเลที่สุด (ไม่นับพวกวงเล็บกับเครื่องหมายคำพูด)
    if form:
        global sure
        chances = [math.exp(w["logprob"]) for w in r.get("logprobs", []) if re.search(r"\w", w["token"])]
        sure = round(min(chances, default=1), 2)
    return r["message"]["content"]


def answer(text):
    """ตอบ 1 ประโยค คืน (คำตอบ, รายการช่วงเวลาที่ไปดูข้อมูลมา)  0 = ค่าตอนนี้"""
    global waiting
    looked = []

    # ถ้าเพิ่งถามยืนยันไป ดูก่อนว่าเจ้านายตอบใช่หรือไม่ใช่
    old, waiting = waiting, None
    if old and re.match(YES, text.lower().strip()):
        return do_calls(old["calls"], old["text"], "", looked), looked
    if old and re.match(NO, text.lower().strip()):
        return "ได้ครับเจ้านาย ผมยังไม่ได้ทำอะไร ลองบอกใหม่อีกทีได้เลย", looked

    # ขั้น 1: เตรียมประโยค ถ้ามีภาษาอังกฤษบวกคำแปลไปด้วย
    question = bank.read_number(text)
    if re.search("[a-zA-Z]", text):
        question += f"\n(แปลว่า: {bank.clean(text)})"

    # ขั้น 2: เตรียมบทสนทนา = คำสั่งประจำตัว + ตัวอย่างที่คล้าย + เรื่องที่เพิ่งคุยกัน + ประโยคนี้
    messages = [{"role": "system", "content": SYSTEM}]
    for e in bank.find_examples(text):
        messages.append({"role": "user", "content": e["text"]})
        messages.append({"role": "assistant", "content": e["do"]})
    for old in history[-REMEMBER:]:
        messages += old
    messages.append({"role": "user", "content": question})

    # ขั้น 3: ให้ AI กรอกแบบฟอร์ม
    plan = ask_ai(messages, FORM)
    try:
        calls = json.loads(plan)
    except ValueError:                  # AI เขียนยาวจนโดนตัดกลางทาง
        return "ขอโทษครับเจ้านาย ผมยังไม่ได้ทำอะไรนะครับ ลองบอกอีกแบบได้ไหม", looked

    # ถ้า AI แค่พูดว่าเปิดหรือปิดให้ แต่ไม่ได้สั่งบอร์ด ให้กรอกใหม่ด้วยแบบฟอร์มที่ห้ามแค่พูด
    if len(calls) == 1 and calls[0]["tool"] == "talk" and says_done(calls[0]["reply"]):
        plan = ask_ai(messages, FORM_DO)
        calls = json.loads(plan)

    # ขั้น 4: ถ้าจะสั่งอุปกรณ์แต่ AI ไม่ค่อยมั่นใจ ถามก่อน
    # เรื่องอันตรายตัดไฟเลยไม่ต้องถาม ยกเว้น AI งงจริงๆ (เคยตัดไฟมั่วตอนคนพิมพ์ว่า open the door)
    danger = [c for c in calls if c["tool"] == "emergency_cutoff"]
    orders = [c for c in calls if c["tool"] in ("set_load_relay", "set_load_if")]
    if danger and sure < CUT_BELOW:
        waiting = {"calls": danger, "text": text}
        reply = "เจ้านายเห็นอะไรอันตรายอยู่ไหมครับ ให้ผมตัดไฟทุกช่องเลยใช่ไหมครับ"
    elif danger:
        reply = do_calls(danger, text, "", looked)
    elif orders and sure < ASK_BELOW:
        waiting = {"calls": calls, "text": text}
        reply = "เจ้านายหมายถึงให้ผม" + " แล้ว".join(tools.describe(c) for c in orders) + " ใช่ไหมครับ"
    else:
        # ขั้น 5: ทำตาม
        known = SYSTEM + question + json.dumps(history[-REMEMBER:], ensure_ascii=False)     # ข้อมูลจริงที่ AI รู้
        reply = do_calls(calls, text, known, looked)

    history.append([{"role": "user", "content": text}, {"role": "assistant", "content": plan},
                    {"role": "user", "content": "(ผล: " + reply + ")"}])
    return reply, looked


def do_calls(calls, text, known, looked):
    """ทำตามคำสั่งทีละอย่าง แล้วคืนคำตอบตามผลจริง"""
    replies = []
    for call in calls:
        name = call.pop("tool")
        if name == "talk" and bank.LOOK_UP in call["reply"]:
            replies.append(answer_note(text))
            continue
        if name == "talk":
            replies.append(check_talk(call["reply"], known))
            continue
        try:
            result = tools.use_tool(name, call, looked, text)
        except (KeyError, TypeError, ValueError):
            result = "คำสั่งนี้ผมยังไม่เข้าใจครับเจ้านาย เลยยังไม่ได้ทำ ลองบอกอีกแบบได้ไหม"
        if type(result) == dict:        # ได้ตัวเลขมา ให้ AI เล่าเป็นภาษาคน
            result = explain(text, result)
        replies.append(result)

    return "\n".join(replies)


def says_done(reply):
    """AI พูดว่าเปิดหรือปิดให้แล้วไหม (ใช้จับตอนที่พูดแต่ไม่ได้ทำ)"""
    for part in reply.split("\n"):
        found = re.search("(เปิด|ปิด|ตัดไฟ|หยุด).{0,20}(แล้วครับ|เลยครับ|ให้ครับ|ได้ครับ|นะครับ)|ผม(จะ|จะลอง|ขอ)?(เปิด|ปิด).{0,25}ครับ|ผม(จะ|กำลัง)(เช็|ตรวจ)", part)
        # คำพวกนี้แปลว่าไม่ได้โม้ เช่น "ไม่เปิดนะครับ" "ถ้าอยากเปิดบอกได้เลยครับ"
        if found and not re.search("ไม่|อยู่|ถ้า|ไหม|บอก|สั่ง|อยาก", part[:found.end()]):
            return True
    return False


def made_up(reply, facts):
    """AI แต่งตัวเลขขึ้นมาเองไหม: ตัวเลขทุกตัวในคำตอบต้องมีอยู่ในข้อมูลที่เราให้ไป"""
    numbers = re.findall(r"\d+(?:\.\d+)?", reply)
    known = re.findall(r"\d+(?:\.\d+)?", facts)
    return any(float(n) not in [float(k) for k in known] for n in numbers)


def check_talk(reply, known):
    """ตรวจคำพูดของ AI: ห้ามโม้ว่าทำแล้ว และห้ามแต่งตัวเลข"""
    if says_done(reply):
        return "ผมยังไม่ได้ทำอะไรนะครับเจ้านาย ลองบอกอีกแบบได้ไหม"
    if made_up(reply, known):
        return "เรื่องนี้ผมไม่แน่ใจครับเจ้านาย ไม่อยากเดา"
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
    data = json.dumps(data, ensure_ascii=False)
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. เรียกผู้ใช้ว่า เจ้านาย ตอบคำถามจากข้อมูลที่วัดได้เท่านั้น ห้ามเติมเรื่องที่ไม่มีในข้อมูล ตอบสั้นๆ 1-2 ประโยค "
                     "(power, avg_w, max_w หน่วยวัตต์ / on กับ on_now คืออุปกรณ์ที่เปิดอยู่ตอนนี้ / today คือยอดใช้ไฟของวันนี้ / normal คือค่าปกติของแต่ละตัว / problems ว่างแปลว่าไม่มีอะไรผิดปกติ)"},
                    {"role": "user", "content": f"ข้อมูลที่วัดได้: {data}\nคำถาม: {text}"}])
    # แต่งตัวเลข หรือบอกว่าไม่มีอะไรเปิดทั้งที่เปิดอยู่ ไม่ใช้คำตอบ AI
    if made_up(reply, data + text) or (board.read()["on"] and re.search("ไม่มี.{0,15}เปิด", reply)):
        return tools.report(result) if "power" in result else tools.report(result) + "\n" + tools.report(board.read())
    return reply + problems


def advise(text, result):
    """สรุปการใช้ไฟรายวัน รายสัปดาห์ รายเดือน: AI ตอบและแนะนำ ส่วนตารางตัวเลขมาจากโค้ด"""
    data = json.dumps(result, ensure_ascii=False)
    tip = bank.find_notes("วิธีประหยัดไฟ " + result["devices"][0]["name"]).split("\n")[0]
    reply = ask_ai([{"role": "system", "content": "คุณคือ J.A.R.V.I.S. ผู้ช่วยวิศวกร สุภาพ เรียกผู้ใช้ว่า เจ้านาย "
                     "ประโยคแรกตอบคำถามจากข้อมูล ประโยคที่สองแนะนำวิธีใช้ 1 ข้อที่เข้ากับข้อมูลนี้ โดยใช้ความรู้ที่ให้ไป ห้ามคิดเลขเอง ห้ามเติมเรื่องที่ไม่มี "
                     "(wh หน่วยวัตต์ชั่วโมง, baht หน่วยบาท, hours หน่วยชั่วโมง, before_wh คือช่วงก่อนหน้า, most คือตัวที่กินไฟมากสุดและเหตุผล, "
                     "save_wh คือวัตต์ชั่วโมงที่ลดได้ใน 30 วัน ถ้าเปิดตัวนั้นน้อยลงวันละ 1 ชั่วโมง)"},
                    {"role": "user", "content": f"ข้อมูล: {data}\nความรู้: {tip}\nคำถาม: {text}"}])
    if made_up(reply, data + tip + text + " 1 30"):
        return tools.report(result)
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
