"""
คลังข้อมูลที่ใช้สอน AI เก็บเป็นไฟล์ CSV ในโฟลเดอร์ data เปิดด้วย Excel ได้
    examples.csv  ประโยคที่คนพูด -> คำสั่งที่ถูก
    notes.csv     ความรู้ไฟฟ้า ESP32 และโต๊ะทดลอง
    words.csv     คำอังกฤษ คำย่อ คำหยาบ -> คำกลาง
    dialogs.csv   บทสนทนา 2 ประโยคที่ประโยคหลังต้องดูประโยคแรกถึงจะเข้าใจ
    feelings.csv  ประโยคบ่นอ้อมๆ -> ความรู้สึก เช่น เหงื่อท่วม -> ร้อน

ทุกครั้งที่คนพูด เราหาตัวอย่างที่คล้ายที่สุดในคลัง ส่งไปให้ AI ดูก่อนตอบ
"""
import csv
import json
import os
import re

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

HOW_MANY = 10           # หยิบตัวอย่างที่คล้ายที่สุดมาให้ AI ดูกี่ประโยค
HOW_MANY_NOTES = 3      # หยิบความรู้ที่ใกล้คำถามที่สุดมากี่ข้อ
LOOK_UP = "ขอเปิดความรู้"  # AI ตอบคำนี้เมื่อเจอคำถามความรู้ แล้วโค้ดจะเปิด notes.csv ให้มันอ่านก่อนตอบ

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

os.chdir(os.path.dirname(os.path.abspath(__file__)))     # ให้หาไฟล์เจอไม่ว่าจะรันจากโฟลเดอร์ไหน
EXAMPLES = list(csv.DictReader(open("data/examples.csv", encoding="utf-8-sig")))
NOTES = list(csv.DictReader(open("data/notes.csv", encoding="utf-8-sig")))
DIALOGS = list(csv.DictReader(open("data/dialogs.csv", encoding="utf-8-sig")))
FEELINGS = list(csv.DictReader(open("data/feelings.csv", encoding="utf-8-sig")))
WORDS = list(csv.DictReader(open("data/words.csv", encoding="utf-8-sig")))


# เลขที่เขียนเป็นคำ 1 - 99 เช่น สิบห้า -> 15 เรียงคำยาวก่อน จะได้ไม่ไปเจอ สิบ ใน สิบห้า
ONES = ["", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
TENS = ["", "สิบ", "ยี่สิบ", "สามสิบ", "สี่สิบ", "ห้าสิบ", "หกสิบ", "เจ็ดสิบ", "แปดสิบ", "เก้าสิบ"]
NUMBERS = {TENS[n // 10] + ONES[n % 10]: n for n in range(1, 100)}
NUMBERS.update({TENS[n // 10] + "เอ็ด": n for n in range(11, 100, 10)})
NUMBER_WORD = "(" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")(?= *(วิ|นาที|ชั่วโมง|ชม|วัตต์))"


def read_number(text):
    """แปลงเลขที่เขียนเป็นคำให้เป็นตัวเลข เฉพาะที่มีหน่วยตามหลัง เช่น "สิบห้าวินาที" -> "15วินาที" """
    return re.sub(NUMBER_WORD, lambda m: str(NUMBERS[m.group(1)]), text)


def fix_typo(text):
    """แก้คำยาวที่พิมพ์ผิด 1 ตัว เช่น "พัดลท" -> "พัดลม" """
    for word in ["พัดลม", "วินาที", "ชั่วโมง"]:
        for i in range(len(word)):
            text = re.sub(word[:i] + "[ก-๙]" + word[i + 1:], word, text)
    return text


def clean(text):
    """แปลงคำอังกฤษ คำย่อ คำสะกดเพี้ยน ให้เป็นคำกลาง เช่น "turn on fan 5 min คับ" -> "เปิด พัดลม 5 นาที ครับ" """
    text = read_number(fix_typo(text.lower()))
    text = re.sub(r"([^0-9])\1{2,}", r"\1", text)       # ร้อนนนน -> ร้อน
    for w in WORDS:
        if w["word"][0].isascii():                      # คำอังกฤษต้องตรงทั้งคำ เช่น on ต้องไม่ไปโดน phone
            text = re.sub(rf"(?<![a-z]){w['word']}(?![a-z])", w["meaning"], text)
        else:
            text = re.sub(w["word"], w["meaning"], text)
    return text


def similar(a, b):
    """สองประโยคคล้ายกันแค่ไหน 0 - 1 โดยหั่นเป็นชิ้นละ 3 ตัวอักษร แล้วนับชิ้นที่ซ้ำกัน"""
    a = a.replace(" ", "")
    b = b.replace(" ", "")
    a = {a[i:i + 3] for i in range(len(a) - 2)}
    b = {b[i:i + 3] for i in range(len(b) - 2)}
    if not a or not b:
        return 0
    return len(a & b) / len(a | b)


for e in EXAMPLES:
    e["clean"] = clean(e["text"])
for n in NOTES:
    n["clean"] = clean(n["question"])
    # คำถามความรู้เป็นตัวอย่างด้วย AI จะได้รู้ว่าเจอแบบนี้ต้องขอเปิดความรู้ ไม่ใช่ตอบเอง
    EXAMPLES.append({"text": n["question"], "clean": n["clean"],
                     "do": json.dumps([{"tool": "talk", "reply": LOOK_UP}], ensure_ascii=False)})


def find_examples(text):
    """หยิบตัวอย่างที่คล้ายที่สุดจากคลัง คำตอบเดียวกันเอาไม่เกิน 2 ตัวอย่าง จะได้เห็นหลายแบบ"""
    easy = clean(text)
    examples = []
    for e in sorted(EXAMPLES, key=lambda e: similar(easy, e["clean"]), reverse=True):
        same = [x for x in examples if x["do"] == e["do"]]
        if len(same) < 2:
            examples.append(e)
        if len(examples) == HOW_MANY:
            break
    return examples[::-1]           # ตัวที่คล้ายที่สุดอยู่ท้าย ใกล้ประโยคจริง


def find_dialogs(text):
    """หยิบบทสนทนาต่อเนื่องที่คล้ายที่สุด 4 บท"""
    easy = clean(text)
    return sorted(DIALOGS, key=lambda d: similar(easy, clean(d["text"])), reverse=True)[:4][::-1]


def find_notes(text):
    """หยิบความรู้ที่ใกล้คำถามที่สุด คืนเป็นข้อความ บรรทัดละข้อ"""
    easy = clean(text)
    notes = sorted(NOTES, key=lambda n: similar(easy, n["clean"]), reverse=True)
    return "\n".join(f"- {n['question']}: {n['answer']}" for n in notes[:HOW_MANY_NOTES])
