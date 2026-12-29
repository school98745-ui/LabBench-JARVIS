"""
เครื่องมือ 5 อย่างที่ AI เลือกใช้ได้ AI แค่เลือก ส่วนคนลงมือทำคือโค้ดในไฟล์นี้
    get_live_power      ดูค่าไฟตอนนี้
    analyze_power_log   วิเคราะห์ค่าไฟย้อนหลังเป็นนาที หรือสรุปรายวัน รายสัปดาห์ รายเดือน
    set_load_relay      เปิดหรือปิดอุปกรณ์
    set_load_if         เปิดหรือปิด ถ้าเงื่อนไขเป็นจริง
    emergency_cutoff    ตัดไฟฉุกเฉิน
"""
import re
from datetime import datetime

import board
import days
import power_log
from bank import clean

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================


# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================


def set_load(args):
    """เปิดหรือปิดอุปกรณ์ แล้วคืนคำตอบตามผลที่บอร์ดทำจริง"""
    device = args["device"]
    if device == "all":
        devices = list(board.DEVICES)
        if devices == []:
            return "ยังไม่มีอะไรเสียบอยู่เลยครับเจ้านาย กดปุ่ม ตั้งค่าปลั๊ก แล้วกรอกก่อนนะครับ"
    elif device in board.DEVICES:
        devices = [device]
    else:
        raise ValueError("ไม่มีอุปกรณ์นี้")
    name = "ทุกอย่าง" if device == "all" else board.DEVICES[device]["name"]

    # ดูก่อนว่าของจริงเปิดหรือปิดอยู่ จะได้ไม่บอกว่า "ปิดแล้ว" ทั้งที่ไม่เคยเปิด
    was_on = [d for d in board.read()["on"] if d in devices]

    if args["state"] == "OFF":
        for d in devices:
            board.turn_off(d)           # ส่งคำสั่งปิดเสมอ เผื่อไว้ก่อน
        if not was_on:
            return "ตอนนี้ไม่มีอะไรเปิดอยู่เลยครับเจ้านาย" if device == "all" else f"{name}ปิดอยู่แล้วครับเจ้านาย ไม่ได้เปิดไว้"
        return f"ปิด{name}แล้วครับเจ้านาย"
    if args["state"] != "ON":
        raise ValueError("state ต้องเป็น ON หรือ OFF")      # AI ส่งคำแปลกๆ มา ห้ามเผลอเปิด

    # แปลงเวลาเป็นวินาที
    sec = None                              # ไม่ได้บอกเวลา = เปิดค้างไว้จนกว่าจะสั่งปิด
    if args.get("amount") is not None:
        unit = {"seconds": 1, "minutes": 60, "hours": 3600}
        sec = int(float(args["amount"]) * unit[args["unit"]])

    # เปิดแล้วไฟรวมจะเกินลิมิต บอกก่อนดีกว่าปล่อยให้บอร์ดตัดแล้วล็อก
    will_on = set(board.read()["on"]) | set(devices)
    total = round(sum(board.DEVICES[d]["watt"] for d in will_on), 2)
    if total > board.LIMIT_WATT and not board.locked:
        return f"เปิดพร้อมกันไม่ได้ครับเจ้านาย ไฟรวมจะเป็น {total} วัตต์ เกินลิมิต {board.LIMIT_WATT:.0f} วัตต์ ปิดตัวอื่นก่อนแล้วสั่งใหม่ได้เลย"

    # ของร้อนห้ามเปิดค้าง ต้องบอกเวลา (บอร์ดก็ห้ามอีกชั้น)
    hot = [board.DEVICES[d]["name"] for d in devices if board.DEVICES[d].get("hot")]
    if hot and sec is None and not board.locked:
        return f"{hot[0]}เป็นของร้อน เปิดค้างไม่ได้ครับเจ้านาย ต้องบอกเวลาด้วย"

    for d in devices:
        result = board.turn_on(d, sec)
        if "locked" in result:
            return "บอร์ดล็อกอยู่ครับเจ้านาย ต้องกดปุ่มรีเซ็ตบนบอร์ดก่อน"
        if result != "OK":
            return "เปิดนานเท่านั้นไม่ได้ครับเจ้านาย เปิดได้ครั้งละ 1 วินาทีถึง 1 ชั่วโมง"
    if sec is None:
        if was_on == devices:
            return f"{name}เปิดอยู่แล้วครับเจ้านาย เปิดค้างไว้จนกว่าจะสั่งปิด"
        return f"เปิด{name}แล้วครับเจ้านาย เปิดค้างไว้จนกว่าจะสั่งปิด"
    time_text = f"{sec // 60} นาที" if sec % 60 == 0 else f"{sec} วินาที"
    if was_on == devices:
        return f"{name}เปิดอยู่แล้วครับเจ้านาย ผมตั้งเวลาใหม่เป็น {time_text} ครบเวลาจะปิดเอง"
    return f"เปิด{name} {time_text}แล้วครับเจ้านาย ครบเวลาจะปิดเอง"


def check_condition(args, looked):
    """โค้ดเช็กเงื่อนไขเอง ไม่ให้ AI เช็ก เพราะ AI เทียบตัวเลขผิดบ่อย"""
    check = args["check"]
    minutes = args.get("minutes") or 5          # คนไม่ได้บอกช่วงเวลา ใช้ 5 นาที

    # เงื่อนไขที่ตอบแค่ ใช่ หรือ ไม่ใช่
    if check == "is_on":
        return args["device"] in board.read()["on"]
    if check == "is_off":
        return args["device"] not in board.read()["on"]
    if check == "no_problem":
        looked.append(minutes)
        return power_log.summary(minutes, 5)["problems"] == []

    # เงื่อนไขที่ต้องเทียบตัวเลข
    if check == "power_now":
        looked.append(0)
        number = board.read()["power"]
    elif check == "max_power":
        looked.append(minutes)
        number = power_log.summary(minutes, 5)["max_w"]
    elif check == "spike_count":
        looked.append(minutes)
        number = power_log.summary(minutes, args.get("threshold_w", 5))["spike_count"]
    else:
        raise ValueError("ไม่รู้จักเงื่อนไขนี้")

    if args["compare"] == "over":
        return number > args["value"]
    if args["compare"] == "under":
        return number < args["value"]
    if args["compare"] == "not_over":
        return number <= args["value"]
    raise ValueError("ไม่รู้จักวิธีเทียบนี้")


def use_tool(name, args, looked, text=""):
    """ทำตามเครื่องมือที่ AI เลือก คืนข้อความ (สั่งงานเสร็จแล้ว) หรือ dict (ตัวเลขให้ AI เอาไปตอบ)"""
    if name == "get_live_power":
        looked += [0, "today"]
        now = board.read()
        # แถมยอดวันนี้กับค่าปกติของแต่ละตัว เผื่อคนถามว่า "วันนี้ใช้ไปเท่าไหร่" หรือ "พัดลมกินกี่แอมป์"
        today = power_log.period_summary("today")
        now["today"] = f"{today['total_wh']} วัตต์ชั่วโมง {today['baht']} บาท"
        now["normal"] = {d["name"]: f"{d['watt']} วัตต์ {d['watt'] / power_log.VOLT:.2f} แอมป์" for d in board.DEVICES.values()}
        return now

    if name == "analyze_power_log" and "period" in args:
        looked.append(args["period"])
        return power_log.period_summary(args["period"])

    if name == "analyze_power_log":
        minutes = args.get("minutes") or 5
        looked.append(minutes)
        # เกณฑ์นับไฟพุ่ง ใช้เลขวัตต์ที่คนพูดถึง ถ้าไม่ได้พูดใช้ 5
        found = re.findall(r"(\d+(?:\.\d+)?) *วัตต์", clean(text))
        over_watt = float(found[0]) if found else 5
        return power_log.summary(minutes, args.get("threshold_w", over_watt))

    if name == "set_load_relay":
        return set_load(args)

    if name == "set_load_if":
        if check_condition(args, looked):
            return "ตรงเงื่อนไข " + set_load(args)
        return "ไม่ตรงเงื่อนไข ผมเลยไม่ได้ทำอะไรครับเจ้านาย"

    if name == "emergency_cutoff":
        names = power_log.thai_names(board.read()["on"]) or "ไม่มี"
        board.emergency()
        return (f"ตัดไฟทุกช่องและล็อกแล้วครับเจ้านาย\nเกิดอะไรขึ้น: เจ้านายบอกว่า \"{text}\" ตอนนั้นเปิดอยู่: {names}\n"
                "ทำไมถึงทำแบบนี้: ฟังแล้วเข้าข่ายอันตราย ตัดไฟก่อนปลอดภัยกว่ารอถาม แล้วล็อกไว้กันเผลอเปิดซ้ำ\n"
                "ทำอะไรต่อ: ออกห่างจากอุปกรณ์ ถ้ามีไฟไหม้หรือคนเจ็บให้เรียกคนช่วย พอปลอดภัยแล้วค่อยกดปุ่มรีเซ็ตบนบอร์ด")

    raise ValueError("ไม่มีเครื่องมือนี้")


def describe(call):
    """แปลงคำสั่งเป็นภาษาคน ไว้ถามยืนยัน"""
    name = "ทุกอย่าง" if call["device"] == "all" else board.info(call["device"])["name"]
    text = ("เปิด" if call["state"] == "ON" else "ปิด") + name
    if call["state"] == "ON" and call.get("amount") is not None:
        unit = {"seconds": "วินาที", "minutes": "นาที", "hours": "ชั่วโมง"}
        text += f" {call['amount']:g} {unit.get(call.get('unit'), '')}"
    if call["tool"] == "set_load_if":
        text += " เฉพาะเมื่อเงื่อนไขที่บอกเป็นจริง"
    return text


def report(r, more=True):
    """รายงานตัวเลขด้วยโค้ดเอง ใช้ตอนเจออาการเสีย หรือตอนที่ AI ตอบเลขผิด"""
    if "power" in r:
        names = power_log.thai_names(r["on"]) or "ไม่มี"
        return f"ตอนนี้ใช้ไฟ {r['power']} วัตต์ {r['current']} แอมป์ อุปกรณ์ที่เปิดอยู่: {names} ครับเจ้านาย"
    if "period" in r:
        if r["devices"] == []:          # ไม่มีก็บอกตรงๆ ว่าไม่มี ห้ามเอายอดช่วงอื่นมาตอบแทน
            text = f"ไม่มีข้อมูลการใช้ไฟของ{' ' + r['period'] + ' ' if r['period'][0].isdigit() else r['period']}ครับเจ้านาย"
            return text + (f" ผมเริ่มจดตั้งแต่ {days.thai(datetime.strptime(r['first'], '%Y-%m-%d'))}" if r.get("first") else "")
        baht = f"ประมาณ {r['baht']} บาท" if r["baht"] >= 0.01 else "ค่าไฟไม่ถึง 1 สตางค์"
        text = f"สรุป {r['period']}: ใช้ไฟ {r['total_wh']} วัตต์ชั่วโมง {baht}"
        if r["before_wh"] > 0:
            text += f" (ช่วงก่อนหน้า {r['before_wh']} วัตต์ชั่วโมง)"
        for x in r["devices"]:
            long = f"{x['hours']} ชั่วโมง" if x["hours"] >= 1 else f"{max(1, round(x['hours'] * 60))} นาที"
            text += f"\n- {x['name']} เปิด {long} ใช้ {x['wh']} วัตต์ชั่วโมง (เฉลี่ย {x['watt']} วัตต์ {x['amp']} แอมป์)"
        text += f"\nกินไฟมากสุด: {r['most']}"
        if more and r["period"] == "วันนี้" and power_log.real_day:
            o = power_log.overview()
            if o["peak_hour"] is not None:
                text += f"\nช่วงที่ใช้ไฟมากสุด: {o['peak_hour']}:00 - {o['peak_hour'] + 1}:00 น. ใช้ {o['peak_wh']} วัตต์ชั่วโมง"
            if o["month_wh"] is not None:
                text += f"\nถ้าใช้แบบนี้ทั้งเดือน: ประมาณ {o['month_wh']} วัตต์ชั่วโมง {o['month_baht']} บาท"
        if r.get("have", 0) < r.get("days", 0):
            text += f"\nหมายเหตุ: ช่วงนี้มีข้อมูลแค่ {r['have']} จาก {r['days']} วัน (เริ่มจดตั้งแต่ {days.thai(datetime.strptime(r['first'], '%Y-%m-%d'))})"
        if more and r.get("price"):
            text += f"\nคิดค่าไฟหน่วยละ {' และ '.join(f'{p:g}' for p in r['price'])} บาท ปรับได้ที่หน้าการใช้ไฟ"
        return text
    text = ""
    if r["problems"]:
        text = "พบอาการผิดปกติครับเจ้านาย\n" + "\n".join("- " + p for p in r["problems"]) + "\n"
    text += (f"เฉลี่ย {r['avg_w']} วัตต์ สูงสุด {r['max_w']} วัตต์ เมื่อ {r['peak_time']} พุ่งเกินเกณฑ์ {r['spike_count']} ครั้ง "
             f"ใช้ไฟไป {r['energy_wh']} วัตต์ชั่วโมง ค่าไฟ {r['cost_baht']} บาท")
    for name in r["on_minutes"]:
        text += f" {name}เปิดไป {r['on_minutes'][name]} นาที"
    return text
