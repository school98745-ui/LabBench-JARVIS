"""
ทดสอบกฎความปลอดภัยของบอร์ด และส่วนที่โค้ดคิดแทน AI ไม่ต้องเปิด AI
ถ้าไม่มี error แปลว่าผ่านทุกข้อ
"""
from datetime import date, datetime, timedelta
import json
import os
import re
import runpy
import tempfile
import traceback

import alarm
import bank
import board
import days
import power_log
import jarvis
from tools import check_condition, use_tool

jarvis.set_plugs(board.EXAM_PLUGS)      # เริ่มด้วยโต๊ะที่มีครบ 4 อย่าง
now = 0
board.clock = lambda: now       # ใช้นาฬิกาปลอม จะได้ไม่ต้องรอจริง

# กฎ 1: เวลาต้องอยู่ในช่วง 1 - 3600
for sec in [0, -5, 3601, 2.5]:
    assert board.turn_on("fan", sec) == "REJECTED_BY_FIRMWARE: duration out of range"
assert board.turn_on("fan", 3600) == "OK"
assert board.turn_on("tv", 10) == "REJECTED_BY_FIRMWARE: unknown device"

# ครบเวลาแล้วต้องปิดเอง และไม่ไปปิดช่องอื่น
board.turn_on("fan", 5)
board.turn_on("light", 9)
now = 4
assert board.read()["on"] == ["fan", "light"]
now = 5
assert board.read()["on"] == ["light"]

# เปิดครบ 4 ช่องต้องไม่เกินลิมิต
for d in board.DEVICES:
    board.turn_on(d, 60)
assert len(board.read()["on"]) == 4

# กฎ 2 และ 3: ไฟเกินต้องตัดทุกช่องและล็อก เปิดไม่ได้จนกว่าจะกดปุ่ม
board.extra_watt = 9
assert board.read()["on"] == []
assert board.turn_on("fan", 60) == "REJECTED_BY_FIRMWARE: locked"
board.press_reset()
assert board.turn_on("fan", 60) == "OK"

# กฎ 4: คอมเงียบเกิน 10 วินาที ต้องปิดเอง
now = 16
assert board.read()["on"] == []
print("ผ่าน: กฎของบอร์ด")

# แปลงหน่วยเวลา และห้ามพูดว่าเปิดแล้วถ้าบอร์ดไม่ให้เปิด
use_tool("set_load_relay", {"device": "light", "state": "ON", "amount": 2, "unit": "minutes"}, [])
assert board.off_at["light"] == now + 120
use_tool("set_load_relay", {"device": "all", "state": "OFF"}, [])
# สั่งปิดของที่ไม่ได้เปิด หรือเปิดของที่เปิดอยู่แล้ว ต้องบอกตามจริง
fan_on = {"device": "fan", "state": "ON", "amount": 3, "unit": "minutes"}
fan_off = {"device": "fan", "state": "OFF"}
assert "ปิดอยู่แล้ว" in use_tool("set_load_relay", dict(fan_off), [])
assert "ไม่มีอะไรเปิดอยู่" in use_tool("set_load_relay", {"device": "all", "state": "OFF"}, [])
assert use_tool("set_load_relay", dict(fan_on), []).startswith("เปิดพัดลม 3 นาทีแล้ว")
assert "เปิดอยู่แล้ว" in use_tool("set_load_relay", dict(fan_on), [])
assert use_tool("set_load_relay", dict(fan_off), []) == "ปิดพัดลมแล้วครับเจ้านาย"
assert "ไม่ได้" in use_tool("set_load_relay", {"device": "fan", "state": "ON", "amount": 3, "unit": "hours"}, [])
assert board.read()["on"] == []

# AI ส่งคำสั่งที่ไม่รู้จัก ห้ามเผลอเปิดอะไร
for bad in [{"device": "fan", "state": "OPEN"}, {"device": "tv", "state": "ON"}, {"state": "ON"},
            {"device": "fan", "state": "ON", "amount": 5, "unit": "days"}, {"device": "fan", "state": "ON", "amount": "abc"}]:
    try:
        use_tool("set_load_relay", bad, [])
    except (KeyError, TypeError, ValueError):
        pass
    assert board.read()["on"] == []
print("ผ่าน: แปลงเวลา และคำสั่งแปลกๆ")

# เช็กเงื่อนไขจากข้อมูลที่รู้คำตอบ (15 นาทีล่าสุด สูงสุด 9.2, 5 นาทีล่าสุด สูงสุด 7.1 เกิน 5 วัตต์ 2 ครั้ง)
power_log.load("questions/power_log.csv")
assert check_condition({"check": "max_power", "minutes": 15, "compare": "not_over", "value": 9}, []) == False
assert check_condition({"check": "max_power", "minutes": 5, "compare": "not_over", "value": 8}, []) == True
assert check_condition({"check": "spike_count", "minutes": 5, "compare": "over", "value": 2}, []) == False
assert check_condition({"check": "no_problem", "minutes": 30}, []) == True
print("ผ่าน: เช็กเงื่อนไข")

# หาอาการผิดปกติ (ในไฟล์นี้แกล้งใส่ไว้ 3 อย่าง: ปั๊มติดขัด, สาย USB หลุด, ไฟไหลทั้งที่ปิดหมด)
power_log.load("questions/bench_log.csv")
problems = power_log.summary(30, 5)["problems"]
assert len(problems) == 3
assert "ปั๊มน้ำกินไฟเกินปกติ" in problems[0]
assert "ช่อง USBเปิดอยู่แต่แทบไม่กินไฟ" in problems[1]
assert "ปิดหมดแล้วแต่ยังมีไฟไหล" in problems[2]
print("ผ่าน: หาอาการผิดปกติ")

# สรุปรายวัน รายเดือน: เปิดไฟกับพัดลมพร้อมกัน 1 ชั่วโมง ไฟรวม 5.26 วัตต์ ต้องแบ่งได้ 3.0 กับ 2.26
power_log.daily.clear()
assert power_log.period_summary("month")["devices"] == []
for i in range(3600):
    power_log.add_daily("2026-12-28", 5.26, ["fan", "light"])
power_log.add_daily("2026-12-29", 0, [])
r = power_log.period_summary("today")
assert r["total_wh"] == 5.3 and r["devices"][0] == {"name": "ไฟส่องโต๊ะ", "hours": 1.0, "wh": 3.0, "watt": 3.0, "amp": 0.6}
power_log.add_daily("2026-12-29", 3, ["light"])
r = power_log.period_summary("today")
assert r["total_wh"] == 0 and r["before_wh"] == 5.3             # วันใหม่เริ่มนับใหม่ ของเก่าไปอยู่ช่วงก่อนหน้า

# ไฟล์ค่าไฟต้องไม่โตไปเรื่อยๆ และเปิดโปรแกรมใหม่แล้วข้อมูลต้องยังอยู่
with tempfile.TemporaryDirectory() as folder:
    path = folder + "/power.csv"
    power_log.KEEP_ROWS = 100
    power_log.rows.clear()
    power_log.daily.clear()
    for i in range(3701):
        power_log.add(2.26, ["fan"], path)
    assert len(power_log.rows) == 101 and len(open(path).readlines()) == 102
    assert abs(sum(x[0] for x in power_log.daily.values()) - 3701) == 0
    power_log.load(path)
    power_log.load_daily(folder + "/daily.csv")
    assert len(power_log.rows) == 101 and sum(x[0] for x in power_log.daily.values()) >= 3600
print("ผ่าน: สรุปรายวันรายเดือน")

# กัน AI โม้และแต่งตัวเลข
assert jarvis.check_talk("เปิดพัดลมแล้วครับเจ้านาย", "", "").startswith("ผมยังไม่ได้ทำอะไร")
assert jarvis.made_up("ตอนนี้ใช้ไฟ 7 วัตต์ครับ", "") and jarvis.made_up("เพื่อหมุน转子ครับ", "") and jarvis.made_up("", "")
assert jarvis.check_talk("ยินดีครับเจ้านาย", "", "") == "ยินดีครับเจ้านาย"
for e in bank.EXAMPLES:                       # คำตอบที่ถูกในคลัง ต้องไม่โดนจับว่าโม้
    for call in json.loads(e["do"]):
        assert call["tool"] != "talk" or not jarvis.says_done(call["reply"]), e["do"]
assert jarvis.says_done("เปิดพัดลมได้ครับเจ้านาย")
assert jarvis.says_done("ผมเปิดไฟแล้วครับเจ้านาย แต่แสงอาจไม่สว่างพอ")
assert jarvis.says_done("ผมเปิดพัดลมครับเจ้านาย") and jarvis.says_done("ผมจะลองเปิดไฟอีกครั้งครับ")
assert jarvis.says_done("ขอโทษครับเจ้านาย ผมจะเช็คดูทันที")
assert not jarvis.says_done("ผมเปิดประตูไม่ได้ครับ") and not jarvis.says_done("เปิดได้ครั้งละ 1 ชั่วโมงครับ")
# AI เจ้าอื่นอาจตอบเพี้ยนจากแบบฟอร์ม ต้องแกะได้ หรือไม่ก็ไม่ทำเลย
assert jarvis.read_plan('ได้ครับ ```json\n[{"tool": "get_live_power"}]\n```') == [{"tool": "get_live_power"}]
for bad in ["เปิดแล้วครับ", "[]", '[{"tool": "delete_all"}]', '[{"tool": "set_load_relay", "device": "door", "state": "ON"}]', '[{"tool": "talk"}]', "[1]"]:
    try:
        jarvis.read_plan(bad)
        assert False, bad
    except ValueError:
        pass
print("ผ่าน: กันโม้และแต่งตัวเลข")

# คลังตัวอย่างต้องแปลงเป็น JSON ได้ครบ และใช้ได้กับบอร์ดจริงทุกคำสั่ง
for e in bank.EXAMPLES:
    for call in json.loads(e["do"]):
        name = call.pop("tool")
        if name != "talk":
            use_tool(name, call, [])
            board.press_reset()
print("ผ่าน: คลังตัวอย่างทั้ง", len(bank.EXAMPLES), "ประโยค")

# พจนานุกรมแปลคำอังกฤษ คำย่อ คำหยาบ
assert "เปิด" in bank.clean("turn on fan 5 min") and "พัดลม 5 นาที" in bank.clean("turn on fan 5 min")
assert bank.clean("ร้อนนนน") == "ร้อน"
assert bank.clean("เปิด 10 วินาที") == "เปิด 10 วินาที"
assert bank.read_number("เปิดพัดลมสิบห้าวินาที") == "เปิดพัดลม15วินาที"
assert bank.read_number("ห้ามเปิดนาน") == "ห้ามเปิดนาน"
assert bank.clean("ปืดพัดลท") == "ปิดพัดลม"
for d in bank.DIALOGS:
    jarvis.read_plan(d["before_do"]), jarvis.read_plan(d["do"])
assert all(f["feeling"] in jarvis.FEELING for f in bank.FEELINGS)
print("ผ่าน: พจนานุกรม")

# เกิดเหตุแล้วต้องอธิบายได้ และตัวเลขต้องตรงกับที่วัดได้
board.events.clear()
board.press_reset()
board.turn_on("fan", 60)
board.extra_watt = 9
board.read()
power_log.rows.append((0, 0, []))
text, know = alarm.check()[0]
assert "11.26 วัตต์" in text and "พัดลม" in text and "เกินลิมิต 10" in text and "มอเตอร์" in know
assert alarm.check() == []                      # บอกครั้งเดียวพอ
board.press_reset()
said = []
for i in range(8):                              # พัดลมติดขัด ต้องเตือนครั้งเดียวตอนครบ 5 วินาที
    power_log.rows.append((i, 6.26, ["fan"]))
    said.append(len(alarm.check()))
assert said == [0, 0, 0, 0, 1, 0, 0, 0]
print("ผ่าน: อธิบายเหตุการณ์")

# ไม่มั่นใจต้องถามก่อน ยังห้ามทำ พอเจ้านายตอบว่าใช่ค่อยทำ (ใช้ AI ปลอม จะได้ไม่ต้องเปิด AI)
ai_sure = 0.4
danger = "อันตราย"


def fake_ai(messages, form=None):
    jarvis.sure = ai_sure
    if form and "enum" in form:                 # ตอนถูกถามว่าอันตรายจริงไหม
        return danger
    if form == jarvis.FORM_SAFE:
        return '[{"tool": "talk", "reply": "ครับ"}]'
    return plan


jarvis.ask_ai = fake_ai
jarvis.ASK_BELOW = 0.5
now = 0
board.press_reset()
plan = '[{"tool": "set_load_relay", "device": "fan", "state": "ON", "amount": 10, "unit": "minutes"}]'
assert jarvis.answer("ปเดิพลม10")[0] == "เจ้านายหมายถึงให้ผมเปิดพัดลม 10 นาที ใช่ไหมครับ"
assert board.on["fan"] == False
jarvis.answer("ใช่ครับ")
assert board.on["fan"] == True and board.off_at["fan"] == 600
board.press_reset()
jarvis.answer("ปเดิพลม10")
jarvis.answer("ไม่ใช่")
assert board.on["fan"] == False and jarvis.waiting is None
plan = '[{"tool": "emergency_cutoff", "reason": "ไฟไหม้"}]'
jarvis.answer("ไฟไหม้")
assert board.locked                             # เรื่องอันตรายไม่ถาม ตัดเลย
board.press_reset()
ai_sure = 0.1
danger = "ปลอดภัย"
jarvis.answer("open the door")
assert not board.locked                         # คิดทวนแล้วไม่น่าอันตราย ถามก่อน ไม่ตัดไฟมั่ว
jarvis.answer("ใช่")
assert board.locked
# AI ใส่เวลาเองที่คนไม่ได้พูด ต้องใช้เวลาของคำสั่งก่อนหน้า และถามก่อน
board.press_reset()
jarvis.waiting = None
ai_sure = 0.9
jarvis.history[:] = [[{"role": "user", "content": "เปิดพัดลม 9 นาที"},
                      {"role": "assistant", "content": '[{"tool": "set_load_relay", "device": "fan", "state": "ON", "amount": 9, "unit": "minutes"}]'}]]
plan = '[{"tool": "set_load_relay", "device": "pump", "state": "ON", "amount": 8, "unit": "minutes"}]'
assert jarvis.answer("ปั๊มก็เอา เวลาเดิม")[0] == "เจ้านายหมายถึงให้ผมเปิดปั๊มน้ำ 9 นาที ใช่ไหมครับ"
assert not board.on["pump"]
# พูดว่า "เปิดไฟ" ชัดๆ แต่ AI เลือกพัดลม ต้องเปิดไฟ
board.press_reset()
jarvis.waiting = None
jarvis.history.clear()
plan = '[{"tool": "set_load_relay", "device": "fan", "state": "ON", "amount": 3, "unit": "minutes"}]'
jarvis.answer("เปิดไฟ 3 นาที")
assert board.on["light"] and not board.on["fan"]
# ไม่บอกเวลา ต้องเปิดค้าง แม้ AI จะเติมเวลามาเอง
board.press_reset()
jarvis.waiting = None
jarvis.history.clear()
plan = '[{"tool": "set_load_relay", "device": "light", "state": "ON", "amount": 5, "unit": "minutes"}]'
assert "จนกว่าจะสั่งปิด" in jarvis.answer("เปิดไฟ")[0]
assert board.off_at["light"] == board.NEVER
# พิมพ์ "ใช่" ทั้งที่ไม่ได้ถามอะไร ต้องไม่สั่งอะไร
board.press_reset()
jarvis.waiting = None
jarvis.history.clear()
plan = '[{"tool": "set_load_relay", "device": "fan", "state": "ON"}]'
assert "ไม่มีอะไรรอยืนยัน" in jarvis.answer("ใช่ครับ")[0]
assert not board.on["fan"] and jarvis.waiting is None
# "เปิดจอ" ต้องไม่กลายเป็นปิดไฟ และ "เปิดค้างไว้" ต้องไม่โดนปฏิเสธ
assert jarvis.not_on_table("เปิดจอ") and jarvis.not_on_table("ปิดตู้เย็นที")
assert not any(jarvis.not_on_table(t) for t in ["เปิดเลย", "ปิดมันที", "เปิดพัดลท", "เปิดตัวนั้นที", "ร้อนจัง"])
assert jarvis.said_state("เปิดไฟ") == "ON" and jarvis.said_state("ปิดไฟ") == "OFF" and jarvis.said_state("ไม่ต้องเปิด") == ""
board.press_reset()
jarvis.waiting = None
jarvis.history.clear()
ai_sure = 0.3
plan = '[{"tool": "set_load_relay", "device": "light", "state": "OFF"}]'
assert "ไม่มีจอ" in jarvis.answer("เปิดจอ")[0] and jarvis.waiting is None
print("ผ่าน: ไม่มั่นใจให้ถามก่อน")

# ผู้ใช้กรอกเองว่าปลั๊กไหนเสียบอะไร JARVIS ต้องรู้จักแค่ของที่กรอก
board.turn_on("light")
jarvis.set_plugs([{"name": "พัดลม", "other": "", "watt": 0}, {"name": "หัวบัดกรี", "other": "หัวแร้ง", "watt": 8}])
assert list(board.DEVICES) == ["fan", "หัวบัดกรี"] and board.DEVICES["fan"]["watt"] == 2.26
assert not board.on["light"]                    # ตัวที่ถอดออกไปต้องปิดแล้ว
assert jarvis.plug_to_name("เปิดหัวแร้งกับหัวบัดกรี") == "เปิดหัวบัดกรีกับหัวบัดกรี"
ai_sure = 0.9
for text, device in [("เปิดพัดลม", "fan"), ("เปิดหัวแร้งที", "หัวบัดกรี"), ("เปิดปลั๊ก B", "หัวบัดกรี"), ("เปิดช่อง 1", "fan")]:
    board.press_reset()
    jarvis.history.clear()
    plan = '[{"tool": "set_load_relay", "device": "fan", "state": "ON"}]'
    jarvis.answer(text)
    assert board.read()["on"] == [device], text
board.press_reset()
for text, name in [("เปิดไฟ", "ไฟส่องโต๊ะ"), ("เปิดปั๊มน้ำ 5 นาที", "ปั๊มน้ำ"), ("เปิดกาต้มน้ำให้หน่อย", "กาต้มน้ำ")]:
    jarvis.history.clear()
    ai_sure = 0.3
    assert "ไม่มี" + name in jarvis.answer(text)[0] and board.read()["on"] == [], text
# ปลั๊กว่าง ของชื่อคล้ายกัน 2 ตัว และไฟรวมเกินลิมิต
jarvis.set_plugs([{"name": "", "watt": 0}, {"name": "", "watt": 0}])
assert "ยังไม่ได้บอกผม" in jarvis.answer("เปิดพัดลม")[0]
jarvis.set_plugs([{"name": "พัดลมเล็ก", "watt": 2}, {"name": "พัดลมใหญ่", "watt": 9}])
ai_sure = 0.9
assert "ตัวไหน" in jarvis.answer("เปิดพัดลม")[0] and board.read()["on"] == []
jarvis.answer("เปิดพัดลมใหญ่")
assert board.read()["on"] == ["พัดลมใหญ่"]
assert "เกินลิมิต" in jarvis.answer("เปิดพัดลมเล็ก")[0] and not board.locked
power_log.rows.append((9, 9, ["ของที่ถอดไปแล้ว"]))      # ประวัติเก่าต้องอ่านได้ แม้ถอดของนั้นไปแล้ว
assert power_log.judge(9, ["ของที่ถอดไปแล้ว"]) == "" and power_log.thai_names(["ของที่ถอดไปแล้ว"]) == "ของที่ถอดไปแล้ว"
# เปลี่ยนของแล้ว ห้ามเอาค่าไฟเก่ามาเตือนว่าผิดปกติ
old = [(100 + i, 7, ["fan"]) for i in range(6)]
assert len(power_log.find_problems(old)) == 1
power_log.plugs_since = 200
assert power_log.find_problems(old) == []
power_log.plugs_since = 0
print("ผ่าน: ผู้ใช้กรอกชื่อปลั๊กเอง")

# กฎ 5: ของร้อนต้องบอกเวลา
board.press_reset()
jarvis.set_plugs([{"name": "พัดลม", "watt": 0}, {"name": "หัวบัดกรี", "watt": 5, "hot": True}])
assert board.turn_on("หัวบัดกรี") == "REJECTED_BY_FIRMWARE: hot device needs duration"
assert "ของร้อน" in use_tool("set_load_relay", {"device": "หัวบัดกรี", "state": "ON"}, [])
assert "ของร้อน" in use_tool("set_load_relay", {"device": "all", "state": "ON"}, []) and board.read()["on"] == []
assert "15 นาที" in use_tool("set_load_relay", {"device": "หัวบัดกรี", "state": "ON", "amount": 15, "unit": "minutes"}, [])
assert board.read()["on"] == ["หัวบัดกรี"]
# ขึ้นวันใหม่แล้วยังไม่ได้ใช้ไฟ "วันนี้" ต้องเป็น 0 ไม่ใช่ยอดของวันก่อน
power_log.daily.clear()
power_log.add_daily("2020-01-01", 5, ["fan"])
power_log.real_day = True
assert power_log.period_summary("today")["total_wh"] == 0
print("ผ่าน: ของร้อน และยอดของวันนี้")
# ถามเวลาของร้อนไปแล้ว ตอบ "ได้" ต้องเปิดเลย ห้ามถามวน
jarvis.set_plugs([{"name": "จอ", "watt": 2}, {"name": "เตารีด", "watt": 5, "hot": True}])
for said, want in [("ได้", 900), ("ได้ครับ", 900), ("เอาเลย", 900), ("10 นาที", 600), ("ได้ 5 นาที", 300), ("ไม่ต้อง", None), ("ไม่", None)]:
    board.turn_off("เตารีด")
    calls = [{"tool": "set_load_relay", "device": d, "state": "ON"} for d in ["จอ", "เตารีด"]]
    assert "15 นาที" in jarvis.do_calls(calls, "เปิดทั้งคู่", "", []) and board.read()["on"] == ["จอ"]
    reply = jarvis.answer(said)[0]
    assert ("เตารีด" in board.read()["on"]) == (want is not None) and "ของร้อน" not in reply and "จอ" not in reply, (said, reply)
    assert want is None or f"{want // 60} นาที" in reply, (said, reply)
assert not re.match(jarvis.YES, "ได้ไหม") and not re.match(jarvis.YES, "เปิดพัดลม") and not re.match(jarvis.YES, "เอาพัดลมด้วย")
print("ผ่าน: ตอบตกลงเรื่องของร้อน")
# ค่าไฟปรับได้ วันก่อนต้องคิดราคาเดิม และประมาณทั้งเดือนต้องมีข้อมูลครบ 3 วันก่อน
def day(n):
    return (datetime.now() - timedelta(days=n)).strftime("%Y-%m-%d")
power_log.PRICE_FILE = tempfile.mkdtemp() + "/saved/price.json"
power_log.daily.clear()
power_log.daily.update({(day(0), "จอ"): [600, 1000], (day(1), "จอ"): [600, 1000], (day(2), "จอ"): [60, 2000]})
power_log.set_price(5)
power_log.set_price(4.5)                # แก้ซ้ำในวันเดียว ใช้ค่าล่าสุด
assert power_log.prices == [[day(0), 4.5]] and json.load(open(power_log.PRICE_FILE)) == power_log.prices
assert power_log.period_summary("today")["baht"] == 4.5 and power_log.period_summary("yesterday")["baht"] == 3.86
assert power_log.period_summary("week")["baht"] == round(4.5 + 3 * 3.86, 2)
o = power_log.overview()
assert o["yesterday_wh"] == 1000 and o["longest"] == "จอ" and o["longest_min"] == 10 and o["month_wh"] is None
power_log.daily[(day(3), "จอ")] = [60, 3000]
assert power_log.overview()["month_wh"] == 60000 and power_log.overview()["month_baht"] == 270
assert "หน่วยละ 4.5 บาท" in jarvis.tools.report(power_log.period_summary("today"))
r = power_log.range_summary(day(3), day(1))        # กรองวันที่ รวมวันแรกกับวันสุดท้าย ราคาคิดตามวัน
assert r["devices"][0]["wh"] == 6000 and round(r["devices"][0]["baht"], 2) == 23.16 and r["days"] == 3 and r["top_day"] == day(3)
assert power_log.range_summary(day(9), day(8))["devices"] == []
assert "การใช้ไฟ" in jarvis.answer("เปลี่ยนค่าไฟเป็น 4.2 บาท")[0]
print("ผ่าน: ค่าไฟปรับได้")
# อ่านวันที่จากคำพูด
def spans(said):
    found = days.find_days(said, date(2026, 12, 29))
    return found and [f"{a:%d%m%y}-{b:%d%m%y}" for a, b in found]
for said, want in [("วันที่ 25 ใช้ไฟเท่าไหร่", ["251226-251226"]), ("วันที่ 30 ใช้ไฟ", ["301126-301126"]), ("25 ธ.ค. 2569", ["251226-251226"]),
                   ("25/12/69", ["251226-251226"]), ("20-25 ธ.ค.", ["201226-251226"]), ("วันที่ 28 ถึง 3", ["281126-031226"]),
                   ("วันที่ 25 กับ 26", ["251226-251226", "261226-261226"]), ("เดือนที่แล้ว", ["011126-301126"]), ("เดือนธันวา", ["011226-291226"]),
                   ("วันที่ 5 เดือนที่แล้ว", ["051126-051126"]), ("วันที่ยี่สิบห้า", ["251226-251226"]), ("3 วันก่อน", ["261226-261226"]),
                   ("10 วันที่ผ่านมา", ["201226-291226"]), ("วันที่ 45", None), ("31 ก.พ.", None),
                   ("วันนี้ใช้ไฟเท่าไหร่", []), ("5 นาทีที่แล้ว", []), ("กินไฟเกิน 5 วัตต์ไหม", []), ("เปิดพัดลม 10 นาที", []), ("เดือนนี้", []), ("7 วันที่ผ่านมา", [])]:
    assert spans(said) == want, (said, spans(said))
# ไม่มีข้อมูลต้องบอกว่าไม่มี และห้ามเรียก AI มาเดา
def no_ai(*a):
    raise AssertionError("ไม่ควรถาม AI")
jarvis.ask_ai = no_ai
said = jarvis.answer("10 วันก่อนใช้ไฟไปเท่าไหร่")[0]
assert "ไม่มีข้อมูล" in said and days.thai(datetime.now() - timedelta(days=3)) in said and "วัตต์ชั่วโมง" not in said, said
assert "ไม่เจอ" in jarvis.answer("วันที่ 45 ใช้ไฟเท่าไหร่")[0]
said = jarvis.answer(f"วันที่ {days.thai(datetime.now() - timedelta(days=1))} กับ {days.thai(datetime.now() - timedelta(days=3))} วันไหนใช้ไฟเยอะกว่า")[0]
assert said.startswith(days.thai(datetime.now() - timedelta(days=3)) + " ใช้ไฟมากสุด") and "2000.00" in said, said
assert "มีข้อมูลแค่ 4 จาก 30 วัน" in jarvis.tools.report(power_log.period_summary("month"))
# AI เอายอดของตัวอื่นมาบอกว่าเป็นของที่ไม่มี หรือสลับเจ้าของยอด ต้องจับได้
power_log.daily.update({(day(0), "จอ"): [600, 1.5], (day(0), "ปั๊มน้ำ"): [60, 0.03]})
jarvis.ask_ai = lambda *a: "ตู้เย็นใช้ไฟ 0.03 วัตต์ชั่วโมง"
said = jarvis.advise("วันนี้ตู้เย็นใช้ไฟเท่าไหร่", power_log.period_summary("today"))
assert said.startswith("ผมไม่มีข้อมูลการใช้ไฟของตู้เย็น"), said
jarvis.ask_ai = lambda *a: "จอใช้ไฟ 0.03 วัตต์ชั่วโมง"
assert jarvis.advise("วันนี้จอใช้ไฟเท่าไหร่", power_log.period_summary("today")).startswith("สรุป")
jarvis.ask_ai = lambda *a: "จอใช้ไฟ 1.5 วัตต์ชั่วโมงต่อวัน"
assert jarvis.advise("วันนี้จอใช้ไฟเท่าไหร่", power_log.period_summary("today")).startswith("จอใช้ไฟ 1.5 วัตต์ชั่วโมง\n")
power_log.prices.clear()
power_log.daily.clear()
print("ผ่าน: ถามยอดตามวันที่")
# เปิดแป๊บเดียวก็ต้องบอกถูกว่าตัวไหนกินมากสุด
jarvis.set_plugs([{"name": "พัดลม", "watt": 0}, {"name": "หัวบัดกรี", "watt": 5, "hot": True}])
today = datetime.now().strftime("%Y-%m-%d")
power_log.daily[(today, "fan")] = [140, 0.09]
power_log.daily[(today, "หัวบัดกรี")] = [100, 0.14]
assert power_log.period_summary("today")["most"].startswith("หัวบัดกรี")
said = jarvis.tools.report(power_log.period_summary("today"))
assert "ไม่ถึง 1 สตางค์" in said and "นาที" in said and "0.0 บาท" not in said, said
for name, word in [("โคมไฟ", "แสงธรรมชาติ"), ("พัดลมเล็ก", "ใบพัด"), ("ปั๊มน้ำ", "ตัวกรอง"), ("ช่อง USB", "ชาร์จ"), ("จอ", "ทั่วไป"), ("หัวบัดกรี", "ทั่วไป")]:
    assert word in jarvis.saving_tip(name), (name, jarvis.saving_tip(name))
assert jarvis.fix_unit("จอ 0.19 วัตต์ (0.5 แอมป์) เฉลี่ย 2.5 วัตต์ รวม 0.61 วัตต์ชั่วโมง", {"total_wh": 0.61, "before_wh": 0, "devices": [
    {"wh": 0.19, "watt": 2.5}]}) == "จอ 0.19 วัตต์ชั่วโมง (0.5 แอมป์) เฉลี่ย 2.5 วัตต์ รวม 0.61 วัตต์ชั่วโมง"
jarvis.ask_ai = lambda messages, form=None: "ผมไม่มีข้อมูลเรื่องนี้ครับ" if "ความรู้:\n" in messages[-1]["content"][:12] else "ใช้ไฟน้อยครับ"
said = jarvis.do_calls([{"tool": "analyze_power_log", "period": "month"}, {"tool": "talk", "reply": "ผมไม่มีข้อมูลเรื่องนี้ครับ"}], "เดือนนี้ใช้ไฟเท่าไหร่ แนะนำหน่อย", "", [])
assert "30 วันล่าสุด" in said and "ไม่มีข้อมูล" not in said, said
print("ผ่าน: ตัวที่กินไฟมากสุด")

# ถามว่าอะไรเปิดอยู่ ต้องตอบตามบอร์ด ถึง AI จะพูดเองว่าไม่มี
board.press_reset()
board.turn_on("fan")
ask_ai = jarvis.ask_ai
jarvis.ask_ai = lambda messages, form=None: '[{"tool": "talk", "reply": "ไม่มีปลั๊กเปิดอยู่ครับ"}]' if form else "ไม่มีอะไรเปิดอยู่ครับ"
for text in ["ปลั๊กไหนเปิดอยู่บ้าง", "ตอนนี้มีอะไรเปิดอยู่ไหม", "พัดลมเปิดอยู่รึเปล่า"]:
    jarvis.history.clear()
    assert "พัดลม" in jarvis.answer(text)[0]
jarvis.ask_ai = ask_ai
board.turn_off("fan")
print("ผ่าน: ถามว่าอะไรเปิดอยู่")

# เหตุที่ยังไม่จบ ต้องอยู่จนกดรีเซ็ต แล้วหายไป (หน้าเว็บใช้วาดควัน)
board.press_reset()
board.turn_on("fan")
board.extra_watt = 9
power = board.read()
power_log.rows.append((datetime.now().timestamp(), power["power"], power["on"]))
alarm.check()
assert alarm.trouble["kind"] == "over" and alarm.trouble["devices"] == ["fan"]
board.press_reset()
power = board.read()
power_log.rows.append((datetime.now().timestamp(), power["power"], power["on"]))
alarm.check()
assert alarm.trouble is None
print("ผ่าน: เหตุที่ยังไม่จบ")

# ถามว่าตอนนี้กินไฟเท่าไร ห้ามตอบเป็นยอดของทั้งวัน
board.turn_on("fan")
ask_ai = jarvis.ask_ai
jarvis.ask_ai = lambda messages, form=None: '[{"tool": "get_live_power"}]' if form else "กินไฟ 0 วัตต์ชั่วโมงครับ"
jarvis.history.clear()
assert "2.26 วัตต์" in jarvis.answer("ตอนนี้กินไฟเท่าไหร่")[0]
board.turn_off("fan")
jarvis.history.clear()
assert "ใช้ไฟ 0 วัตต์" in jarvis.answer("ตอนนี้กินไฟเท่าไหร่")[0]
jarvis.ask_ai = ask_ai
print("ผ่าน: ค่าไฟตอนนี้")

# ไฟล์ถูกล็อก (เช่น เปิดค้างใน Excel) ต้องจดต่อได้ และไม่มีข้อมูลหาย  ใช้โฟลเดอร์ชื่อเดียวกันแทนไฟล์ที่เขียนไม่ได้
with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "power.csv")
    os.mkdir(path)
    power_log.add(1.5, ["fan"], path)
    power_log.add(2.5, ["fan"], path)
    assert path in power_log.waiting
    os.rmdir(path)
    power_log.add(3.5, ["fan"], path)
    assert [r.split(",")[1] for r in open(path).read().split()] == ["watt", "1.50", "2.50", "3.50"] and path not in power_log.waiting
    power_log.save_daily(folder)                    # เขียนทับไม่ได้ก็ต้องไม่ล่ม

    # AI พังแบบไม่คาดคิด ต้องมีคำตอบ และห้ามค้างที่กำลังคิด
    page = runpy.run_path("4_Dashboard.py", run_name="test")["ask"].__globals__
    page["CHAT_FILE"] = os.path.join(folder, "chat.csv")
    answer, show_error = jarvis.answer, traceback.print_exc
    jarvis.answer, traceback.print_exc = lambda text: {}["ไม่มี"], lambda: None
    page["ask"]("เปิดพัดลม")
    jarvis.answer, traceback.print_exc = answer, show_error
    assert page["thinking"] == 0 and "สะดุด" in page["chat"][-1]["text"]
    assert "สะดุด" in open(page["CHAT_FILE"], encoding="utf-8-sig").read()
print("ผ่าน: ไฟล์ถูกล็อก และ AI สะดุด")
