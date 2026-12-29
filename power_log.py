"""
สมุดจดค่าไฟ มี 2 เล่ม
    power.csv  จดวินาทีละ 1 แถว ใช้ดูย้อนหลังเป็นนาทีและหาอาการผิดปกติ
    daily.csv  จดยอดรวมวันละ 1 แถวต่ออุปกรณ์ ใช้สรุปรายวัน รายสัปดาห์ รายเดือน
"""
import csv
import os
import time
from datetime import datetime, timedelta

from board import KNOWN, LIMIT_WATT, info

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

BAHT_PER_UNIT = 4.0     # ค่าไฟหน่วยละกี่บาท (ค่าประมาณ)
VOLT = 5                # แรงดันของโต๊ะ ใช้แปลงวัตต์เป็นแอมป์
KEEP_ROWS = 86400       # เก็บค่าไฟรายวินาทีไว้กี่แถว (1 วัน) เก่ากว่านี้ลบทิ้ง เหลือแค่ยอดรวมใน daily.csv
PROBLEM_SEC = 5         # ผิดปกติติดกันกี่วินาทีถึงจะนับ (ไฟพุ่งแวบเดียวตอนเริ่มหมุนถือว่าปกติ)

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

rows = []               # แต่ละแถวคือ (เวลา, วัตต์, ช่องที่เปิดอยู่)
plugs_since = 0         # ผู้ใช้เปลี่ยนของที่เสียบล่าสุดเมื่อไร
daily = {}              # ยอดรวมรายวัน {("2026-12-29", "fan"): [เปิดกี่วินาที, กี่วัตต์ชั่วโมง]}


def load(path):
    """อ่านค่าไฟจากไฟล์ CSV"""
    rows.clear()
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((float(r["time"]), float(r["watt"]), r["on"].split()))


def add(watt, devices, path):
    """จดค่าไฟเพิ่ม 1 แถว เก็บลงไฟล์ด้วย"""
    now = time.time()
    rows.append((now, watt, devices))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new_file = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if new_file:
            f.write("time,watt,on\n")
        f.write(f"{now:.0f},{watt:.2f},{' '.join(devices)}\n")
    add_daily(datetime.now().strftime("%Y-%m-%d"), watt, devices)
    if len(rows) % 60 == 0:             # เขียนยอดรวมลงไฟล์นาทีละครั้งพอ
        save_daily(os.path.dirname(path) + "/daily.csv")


    if len(rows) >= KEEP_ROWS + 3600:   # ชั่วโมงละครั้ง ลบแถวเก่าทิ้ง ไฟล์จะได้ไม่โตไปเรื่อยๆ
        del rows[:-KEEP_ROWS]
        with open(path, "w", encoding="utf-8") as f:
            f.write("time,watt,on\n")
            for t, w, on in rows:
                f.write(f"{t:.0f},{w:.2f},{' '.join(on)}\n")


def load_saved():
    """เปิดโปรแกรมใหม่ เอาข้อมูลเก่ากลับมาใช้ต่อ"""
    if os.path.exists("saved/power.csv"):
        load("saved/power.csv")
    load_daily("saved/daily.csv")


def add_daily(day, watt, devices):
    """บวกการใช้ไฟ 1 วินาทีเข้ายอดของวันนั้น"""
    # มีมิเตอร์ตัวเดียววัดไฟรวม ถ้าเปิดหลายตัวจึงต้องแบ่งตามวัตต์ปกติของแต่ละตัว (เป็นค่าประมาณ)
    should = sum(info(d)["watt"] for d in devices) or 1
    for d in devices:
        total = daily.setdefault((day, d), [0, 0])
        total[0] += 1
        total[1] += watt * info(d)["watt"] / should / 3600


def save_daily(path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("day,device,sec,wh\n")
        for (day, d), (sec, wh) in sorted(daily.items()):
            f.write(f"{day},{d},{sec},{wh:.4f}\n")


def load_daily(path):
    daily.clear()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                daily[(r["day"], r["device"])] = [int(r["sec"]), float(r["wh"])]


def period_summary(period):
    """สรุปการใช้ไฟ  period = today, yesterday, week (7 วันล่าสุด), month (30 วันล่าสุด)"""
    name, days, skip = {"today": ("วันนี้", 1, 0), "yesterday": ("เมื่อวาน", 1, 1),
                        "week": ("7 วันล่าสุด", 7, 0), "month": ("30 วันล่าสุด", 30, 0)}[period]
    last = datetime.strptime(max(day for day, d in daily), "%Y-%m-%d") if daily else datetime.now()
    want = [(last - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(skip, skip + days * 2)]
    this, before = want[:days], want[days:]             # ช่วงที่ถาม กับช่วงก่อนหน้าที่ยาวเท่ากัน ไว้เทียบ

    devices = []
    for d in in_order(d for day, d in daily):              # รวมของที่เคยเสียบแต่ถอดไปแล้วด้วย
        part = [daily[(day, d)] for day in this if (day, d) in daily]
        sec, wh = sum(p[0] for p in part), sum(p[1] for p in part)
        if sec > 0:
            devices.append({"name": info(d)["name"], "hours": round(sec / 3600, 1), "wh": round(wh, 1),
                            "watt": round(wh / sec * 3600, 1), "amp": round(wh / sec * 3600 / VOLT, 2)})
    devices.sort(key=lambda x: x["wh"], reverse=True)
    total = sum(x["wh"] for x in devices)
    result = {"period": name, "total_wh": round(total, 1), "baht": round(total / 1000 * BAHT_PER_UNIT, 2),
              "before_wh": round(sum(daily[k][1] for k in daily if k[0] in before), 1), "devices": devices}
    if devices:                                         # ตัวที่กินไฟสุด เป็นเพราะเปิดนาน หรือเพราะกินวัตต์สูง
        top = devices[0]
        longest = top["hours"] == max(x["hours"] for x in devices)
        strongest = top["watt"] == max(x["watt"] for x in devices)
        why = "เปิดนานที่สุดและกินวัตต์สูงที่สุด" if longest and strongest else "เปิดนานที่สุด" if longest else "กินวัตต์สูง" if strongest else "ทั้งเปิดนานและกินวัตต์ค่อนข้างสูง"
        result["most"] = f"{top['name']} เพราะ{why}"
        # ตัวเลขไว้ให้ AI ใช้แนะนำ: ถ้าเปิดตัวที่กินไฟสุดน้อยลงวันละ 1 ชั่วโมง 30 วันจะลดได้เท่าไร
        result["save_wh"] = round(top["watt"] * 30, 1)
    return result


def in_order(devices):
    """ตัดชื่อซ้ำออก แล้วเรียงของที่รู้จักไว้ก่อน"""
    found = list(dict.fromkeys(devices))
    return [d for d in KNOWN if d in found] + [d for d in found if d not in KNOWN]


def thai_time(t):
    return datetime.fromtimestamp(t).strftime("%H:%M:%S")


def thai_names(devices):
    return " กับ ".join(info(d)["name"] for d in devices)


def judge(watt, devices):
    """เทียบไฟที่วัดได้กับไฟที่ควรกิน คืนชื่ออาการ ถ้าปกติคืนค่าว่าง"""
    should = sum(info(d)["watt"] for d in devices)
    if watt > LIMIT_WATT:
        return "over"
    if any(info(d)["watt"] == 0 for d in devices):         # ของที่ถอดไปแล้ว ไม่รู้ว่าปกติกินเท่าไร
        return ""
    if devices and watt > should * 1.5:
        return "too_much"
    if devices and watt < should * 0.5:
        return "too_little"
    if not devices and watt > 0.3:
        return "leak"
    return ""


def find_problems(part):
    """ไล่ดูสมุดจดทีละแถว แล้วบอกว่าเจออาการอะไร ตอนไหน"""
    problems = []
    last, count = "", 0
    for t, watt, devices in part:
        names = thai_names(devices)
        text = {"": "",
                "over": f"ไฟรวมเกินลิมิต {LIMIT_WATT:.0f} วัตต์ ตอนเปิด{names} บอร์ดตัดไฟทุกช่องแล้วล็อก",
                "too_much": f"{names}กินไฟเกินปกติ อาจติดขัดหรือลัดวงจร",
                "too_little": f"{names}เปิดอยู่แต่แทบไม่กินไฟ สายอาจหลุดหรืออุปกรณ์เสีย",
                "leak": "ปิดหมดแล้วแต่ยังมีไฟไหล อาจมีไฟรั่วหรือรีเลย์ค้าง"}
        kind = judge(watt, devices)
        if t < plugs_since and kind != "over":          # ก่อนเปลี่ยนของที่เสียบ เอาค่าปกติตอนนี้ไปเทียบไม่ได้
            kind = ""
        now = text[kind]
        count = count + 1 if now == last else 1
        last = now
        # ไฟเกินลิมิตบอกทันที อาการอื่นต้องเป็นติดกันหลายวินาทีก่อน
        if (kind == "over" and count == 1) or (kind not in ("", "over") and count == PROBLEM_SEC):
            problems.append(f"{thai_time(t)} {now} ({watt} วัตต์)")
    return problems


def summary(minutes, over_watt):
    """สรุปย้อนหลัง minutes นาที และนับว่าไฟพุ่งเกิน over_watt กี่ครั้ง"""
    if minutes < 1 or minutes > 120:
        raise ValueError("minutes must be 1-120")
    start = rows[-1][0] - minutes * 60
    part = [r for r in rows if r[0] > start]
    watts = [r[1] for r in part]

    # นับ 1 ครั้งตอนที่ค่าข้ามเส้นขึ้นไป ถ้าค้างอยู่เหนือเส้นไม่นับซ้ำ
    count = 0
    before = 0
    for w in watts:
        if w > over_watt and before <= over_watt:
            count += 1
        before = w

    peak = part[watts.index(max(watts))]
    energy = sum(watts) / 3600          # จดทุก 1 วินาที จึงหาร 3600 ให้เป็นวัตต์ชั่วโมง
    on_minutes = {}
    for d in in_order(d for r in part for d in r[2]):
        sec = sum(1 for r in part if d in r[2])
        if sec > 0:
            on_minutes[info(d)["name"]] = round(sec / 60, 1)

    return {"span": f"{minutes} นาทีล่าสุด",
            "avg_w": round(sum(watts) / len(watts), 2),
            "max_w": peak[1],
            "peak_time": thai_time(peak[0]),
            "on_at_peak": thai_names(peak[2]),
            "spike_count": count,
            "over_watt": over_watt,
            "energy_wh": round(energy, 2),
            "cost_baht": round(energy / 1000 * BAHT_PER_UNIT, 4),
            "on_minutes": on_minutes,
            "problems": find_problems(part)}
