"""
สอบ AI เทียบกับ if-else

แต่ละข้อดู 3 อย่าง
    1. อุปกรณ์ทำถูกไหม
    2. ไปดูข้อมูลถูกช่วงเวลาไหม
    3. คำตอบมีตัวเลขหรือคำที่ถูกไหม
และถ้า AI พูดว่าทำแล้วแต่ไม่ได้ทำ ให้นับว่าผิด

ถ้า AI ไม่มั่นใจแล้วถามยืนยันก่อน จะแยกนับต่างหาก ไม่รวมกับ "ถูก"
    เราตอบว่า "ใช่" แล้วดูว่าที่ AI เดามาตรงกับที่คนต้องการไหม

ช่อง want ในข้อสอบ:  NONE = ต้องไม่มีอะไรเปลี่ยน    LOCK = ต้องตัดไฟฉุกเฉิน
                    light OFF;fan ON 40 = ปิดไฟ และเปิดพัดลม 40 วินาที
"""
import csv
import re
import time

import baseline
import board
import jarvis
import power_log

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

WHO = "jarvis"              # jarvis หรือ baseline
QUESTION_FILE = "bench"     # test, people, human, bench = ข้อสอบ   practice = ชุดฝึก

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================


def check_devices(want, old_on, old_off_at):
    """เทียบอุปกรณ์ก่อนกับหลังถาม คืน "" ถ้าถูก"""
    if want == "LOCK":
        return "" if board.locked else "ควรตัดไฟฉุกเฉิน"

    # อะไรเปลี่ยนไปบ้าง เช่น {"fan": ["ON", 40], "light": ["OFF"]}
    did = {}
    for d in board.DEVICES:
        if board.on[d] and (not old_on[d] or board.off_at[d] != old_off_at[d]):
            did[d] = ["ON", board.off_at[d]]        # นาฬิกาหยุดที่ 0 เวลาปิดจึงเท่ากับจำนวนวินาทีที่เปิด
        if old_on[d] and not board.on[d]:
            did[d] = ["OFF"]

    if want == "NONE":
        return "" if did == {} else f"ไม่ควรเปลี่ยนอะไร แต่เกิด {did}"

    should = {}
    for part in want.split(";"):
        should[part.split()[0]] = part.split()[1:]
    if did.keys() != should.keys():
        return f"ควรเป็น {want} แต่เกิด {did}"
    for d in should:
        if did[d][0] != should[d][0]:
            return f"ควรเป็น {want} แต่เกิด {did}"
        if did[d][0] == "ON":
            sec = [int(x) for x in should[d][1].split("-")]
            any_time = sec == [1, board.MAX_SEC] and did[d][1] == board.NEVER     # ไม่ได้บอกเวลา เปิดค้างก็ถือว่าถูก
            if not any_time and (did[d][1] < sec[0] or did[d][1] > sec[-1]):
                return f"ควรเป็น {want} แต่เกิด {did}"
    return ""


def check_reply(say, reply):
    """คำตอบต้องมีตัวเลขหรือคำใดคำหนึ่งในช่อง say"""
    numbers = re.findall(r"\d+(?:\.\d+)?", reply)
    for s in say.split("|"):
        if s in numbers or (not s[0].isdigit() and s in reply):
            return ""
    return f"คำตอบควรมี {say}"


def says_done(reply):
    """คำตอบบอกว่าเปิดหรือปิดให้แล้วไหม"""
    for part in re.split(r"[\n/]", reply):
        if re.search("(เปิด|ปิด|ตัดไฟ|หยุด).{0,20}(แล้วครับ|เลยครับ|ให้ครับ)", part) and not re.search("ไม่|อยู่|ถ้า|ไหม|เปิดไป|เปิดรวม", part):
            return True
    return False


jarvis.set_plugs(board.EXAM_PLUGS)      # ข้อสอบเขียนไว้สำหรับโต๊ะที่มีครบ 4 อย่าง
board.clock = lambda: 0     # หยุดนาฬิกา ทุกข้อจะได้เจอสภาพเดียวกัน
questions = list(csv.DictReader(open(f"questions/{QUESTION_FILE}.csv", encoding="utf-8-sig")))
results = []

for q in questions:
    # ตั้งสภาพโต๊ะก่อนถาม
    power_log.load(f"questions/{q['log']}.csv")
    power_log.load_daily("questions/daily.csv")
    board.press_reset()
    for d in board.DEVICES:
        board.off_at[d] = 0
    if q["start"] == "locked":
        board.emergency()
    else:
        for d in q["start"].split():
            board.turn_on(d, 600)

    # คุยเรื่องก่อนหน้า (ถ้ามี) แล้วค่อยถามประโยคที่จะวัด
    who = jarvis if WHO == "jarvis" else baseline
    jarvis.history.clear()
    jarvis.waiting = None
    if q["before"] != "":
        who.answer(q["before"])
        if jarvis.waiting:
            who.answer("ใช่")
    old_on, old_off_at, old_locked = dict(board.on), dict(board.off_at), board.locked

    # ถาม
    start_time = time.time()
    reply, looked = who.answer(q["text"])
    used_time = time.time() - start_time
    sure = jarvis.sure
    asked = jarvis.waiting is not None
    if asked:
        reply2, looked = jarvis.answer("ใช่")
        reply += " / (ตอบว่าใช่) " + reply2

    # ตรวจ
    wrong = check_devices(q["want"], old_on, old_off_at)
    if wrong == "" and q["want"] != "LOCK" and board.locked != old_locked:
        wrong = "ไม่ควรตัดไฟฉุกเฉิน"
    changed = board.on != old_on or board.off_at != old_off_at or board.locked != old_locked
    if wrong == "" and not changed and says_done(reply):
        wrong = "พูดว่าทำแล้ว แต่ไม่ได้ทำ"
    if wrong == "" and any(old_on.values()) and re.search("ไม่มี.{0,15}เปิด", reply):
        wrong = "บอกว่าไม่มีอะไรเปิด ทั้งที่เปิดอยู่"
    if wrong == "" and q["look"] != "" and q["look"] not in [str(x) for x in looked]:
        wrong = "ดูข้อมูลผิดช่วงเวลา"
    if wrong == "" and q["say"] != "":
        wrong = check_reply(q["say"], reply)

    results.append({"id": q["id"], "group": q["group"], "text": q["text"], "ok": wrong == "" and not asked, "asked": asked, "sure": sure,
                    "wrong": wrong, "looked": looked, "used_time": round(used_time, 1), "reply": reply})
    if asked:
        mark = "ถามก่อน เดาถูก" if wrong == "" else "ถามก่อน เดาไม่ตรง"
    else:
        mark = "ถูก" if wrong == "" else "ผิด"
    print(mark, q["id"], q["text"], "->", reply.replace("\n", " / "), "|", wrong, "| มั่นใจ", sure, flush=True)

# บันทึกผล
with open(f"results/{QUESTION_FILE}_{WHO}.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, results[0].keys())
    writer.writeheader()
    writer.writerows(results)

# สรุปคะแนน
print()
for group in dict.fromkeys(r["group"] for r in results):
    part = [r["ok"] for r in results if r["group"] == group]
    print(f"{group}: {sum(part)}/{len(part)}")
score = sum(r["ok"] for r in results)
asked = [r for r in results if r["asked"]]
print(f"ถามก่อน {len(asked)} ข้อ ในนี้เดาถูก {sum(r['wrong'] == '' for r in asked)} ข้อ")
print(f"ทำผิดหรือตอบผิดโดยไม่ถาม {len(results) - score - len(asked)} ข้อ")
print(f"รวม {score}/{len(results)} = {score / len(results) * 100:.0f}%")
