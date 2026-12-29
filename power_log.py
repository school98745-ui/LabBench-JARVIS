"""
สมุดจดค่าไฟ มี 2 เล่ม
    power.csv  จดวินาทีละ 1 แถว ใช้ดูย้อนหลังเป็นนาทีและหาอาการผิดปกติ
    daily.csv  จดยอดรวมวันละ 1 แถวต่ออุปกรณ์ ใช้สรุปรายวัน รายสัปดาห์ รายเดือน
"""
import csv
import json
import os
import time
from datetime import datetime, timedelta

from board import KNOWN, LIMIT_WATT, info

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

BAHT_PER_UNIT = 3.86    # ค่าไฟหน่วยละกี่บาท ถ้าผู้ใช้ยังไม่ได้ตั้งเอง (บ้านอยู่อาศัย เฉลี่ย ยังไม่รวม VAT ประกาศ กกพ. งวด ม.ค. - เม.ย. 2570)
PRICE_FILE = "saved/price.json"     # ราคาที่ผู้ใช้ตั้งในหน้าเว็บ
FORECAST_DAYS = 3       # ต้องมีข้อมูลครบกี่วันก่อน ถึงจะประมาณยอดทั้งเดือน
VOLT = 5                # แรงดันของโต๊ะ ใช้แปลงวัตต์เป็นแอมป์
KEEP_ROWS = 86400       # เก็บค่าไฟรายวินาทีไว้กี่แถว (1 วัน) เก่ากว่านี้ลบทิ้ง เหลือแค่ยอดรวมใน daily.csv
PROBLEM_SEC = 5         # ผิดปกติติดกันกี่วินาทีถึงจะนับ (ไฟพุ่งแวบเดียวตอนเริ่มหมุนถือว่าปกติ)

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

rows = []               # แต่ละแถวคือ (เวลา, วัตต์, ช่องที่เปิดอยู่)
real_day = False         # True = "วันนี้" คือวันนี้จริงๆ  False = วันสุดท้ายในไฟล์ (ใช้ตอนสอบ)
plugs_since = 0         # ผู้ใช้เปลี่ยนของที่เสียบล่าสุดเมื่อไร
waiting = {}            # ข้อความที่ยังเขียนลงไฟล์ไม่ได้ {ชื่อไฟล์: ข้อความ}
daily = {}              # ยอดรวมรายวัน {("2026-12-29", "fan"): [เปิดกี่วินาที, กี่วัตต์ชั่วโมง]}


prices = []             # ราคาที่ผู้ใช้ตั้ง [[เริ่มใช้วันไหน, หน่วยละกี่บาท], ...] เรียงตามวัน


def price_on(day):
    """ค่าไฟหน่วยละกี่บาทในวันนั้น การไฟฟ้าขึ้นราคาทีหลัง ยอดของวันก่อนๆ จะได้ไม่เปลี่ยนตาม"""
    old = [p[1] for p in prices if p[0] <= day]
    return old[-1] if old else BAHT_PER_UNIT


def set_price(baht):
    """ตั้งราคาใหม่ เริ่มใช้ตั้งแต่วันนี้"""
    today = datetime.now().strftime("%Y-%m-%d")
    prices[:] = [p for p in prices if p[0] < today] + [[today, baht]]
    os.makedirs(os.path.dirname(PRICE_FILE), exist_ok=True)
    with open(PRICE_FILE, "w", encoding="utf-8") as f:
        json.dump(prices, f)


def cost(part):
    """คิดเป็นเงินกี่บาท  part = ส่วนหนึ่งของ daily"""
    return sum(part[k][1] / 1000 * price_on(k[0]) for k in part)


def load(path):
    """อ่านค่าไฟจากไฟล์ CSV"""
    rows.clear()
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((float(r["time"]), float(r["watt"]), r["on"].split()))


def write(path, text, head):
    """เขียนต่อท้ายไฟล์  ถ้าไฟล์ถูกล็อกอยู่ (เช่น เปิดค้างใน Excel) เก็บไว้ก่อน รอบหน้าค่อยเขียนรวมกัน  head = หัวตารางของไฟล์ใหม่"""
    waiting[path] = waiting.get(path, "") + text
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        new_file = not os.path.exists(path)
        with open(path, "a", encoding="utf-8", newline="") as f:
            f.write((head if new_file else "") + waiting[path])
        del waiting[path]
    except OSError:
        pass


def add(watt, devices, path):
    """จดค่าไฟเพิ่ม 1 แถว เก็บลงไฟล์ด้วย"""
    now = time.time()
    rows.append((now, watt, devices))
    write(path, f"{now:.0f},{watt:.2f},{' '.join(devices)}\n", "time,watt,on\n")
    add_daily(datetime.now().strftime("%Y-%m-%d"), watt, devices)
    if len(rows) % 60 == 0:             # เขียนยอดรวมลงไฟล์นาทีละครั้งพอ
        save_daily(os.path.dirname(path) + "/daily.csv")

    if len(rows) >= KEEP_ROWS + 3600 and path not in waiting:   # ชั่วโมงละครั้ง ลบแถวเก่าทิ้ง ไฟล์จะได้ไม่โตไปเรื่อยๆ
        del rows[:-KEEP_ROWS]
        write_new(path, "time,watt,on\n" + "".join(f"{t:.0f},{w:.2f},{' '.join(on)}\n" for t, w, on in rows))


def write_new(path, text):
    """เขียนทับทั้งไฟล์  ถ้าไฟล์ถูกล็อกอยู่ก็ข้ามไปก่อน ข้อมูลยังอยู่ในเครื่อง รอบหน้าเขียนใหม่"""
    try:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    except OSError:
        pass


def load_saved():
    """เปิดโปรแกรมใหม่ เอาข้อมูลเก่ากลับมาใช้ต่อ"""
    if os.path.exists("saved/power.csv"):
        load("saved/power.csv")
    load_daily("saved/daily.csv")
    if os.path.exists(PRICE_FILE):
        with open(PRICE_FILE, encoding="utf-8") as f:
            prices[:] = json.load(f)


def add_daily(day, watt, devices):
    """บวกการใช้ไฟ 1 วินาทีเข้ายอดของวันนั้น"""
    # มีมิเตอร์ตัวเดียววัดไฟรวม ถ้าเปิดหลายตัวจึงต้องแบ่งตามวัตต์ปกติของแต่ละตัว (เป็นค่าประมาณ)
    should = sum(info(d)["watt"] for d in devices) or 1
    for d in devices:
        total = daily.setdefault((day, d), [0, 0])
        total[0] += 1
        total[1] += watt * info(d)["watt"] / should / 3600


def save_daily(path):
    write_new(path, "day,device,sec,wh\n" + "".join(f"{day},{d},{sec},{wh:.4f}\n" for (day, d), (sec, wh) in sorted(daily.items())))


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
    last = datetime.strptime(max(day for day, d in daily), "%Y-%m-%d") if daily and not real_day else datetime.now()
    want = [(last - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(skip, skip + days * 2)]
    return day_summary(name, want[:days], want[days:])   # ช่วงที่ถาม กับช่วงก่อนหน้าที่ยาวเท่ากัน ไว้เทียบ


def day_summary(name, this, before=()):
    """สรุปการใช้ไฟของวันใน this  before = วันของช่วงก่อนหน้า ไว้เทียบ"""
    devices = []
    for d in in_order(d for day, d in daily):              # รวมของที่เคยเสียบแต่ถอดไปแล้วด้วย
        part = [daily[(day, d)] for day in this if (day, d) in daily]
        sec, wh = sum(p[0] for p in part), sum(p[1] for p in part)
        if sec > 0:
            digit = 1 if wh >= 1 and not real_day else 2            # เปิดแป๊บเดียว ต้องบอกละเอียดขึ้น ไม่งั้นได้ 0.0
            devices.append({"name": info(d)["name"], "hours": round(sec / 3600, 1 if sec >= 3600 else 2), "wh": round(wh, digit),
                            "watt": round(wh / sec * 3600, 1), "amp": round(wh / sec * 3600 / VOLT, 2)})
    devices.sort(key=lambda x: x["wh"], reverse=True)
    total = sum(x["wh"] for x in devices)
    result = {"period": name, "total_wh": round(total, 1 if total >= 1 and not real_day else 2), "baht": round(cost({k: daily[k] for k in daily if k[0] in this}), 2),
              "before_wh": round(sum(daily[k][1] for k in daily if k[0] in before), 1), "devices": devices}
    if real_day:                        # บอกตามตรงว่ามีข้อมูลกี่วัน เริ่มจดเมื่อไร และคิดราคาเท่าไร
        have = {k[0] for k in daily if k[0] in this}
        result.update(days=len(this), have=len(have), first=min((k[0] for k in daily), default=None), price=sorted({price_on(d) for d in have}))
    if devices:                                         # ตัวที่กินไฟสุด เป็นเพราะเปิดนาน หรือเพราะกินวัตต์สูง
        top = devices[0]
        longest = top["hours"] == max(x["hours"] for x in devices)
        strongest = top["watt"] == max(x["watt"] for x in devices)
        why = "เปิดนานที่สุดและกินวัตต์สูงที่สุด" if longest and strongest else "เปิดนานที่สุด" if longest else "กินวัตต์สูง" if strongest else "ทั้งเปิดนานและกินวัตต์ค่อนข้างสูง"
        result["most"] = f"{top['name']} เพราะ{why}"
        # ตัวเลขไว้ให้ AI ใช้แนะนำ: ถ้าเปิดตัวที่กินไฟสุดน้อยลงวันละ 1 ชั่วโมง 30 วันจะลดได้เท่าไร
        result["save_wh"] = round(top["watt"] * 30, 1)
    return result


def overview():
    """เรื่องที่ควรรู้ของวันนี้ นอกจากยอดรวม: เทียบเมื่อวาน ชั่วโมงที่ใช้มากสุด ตัวที่เปิดนานสุด และประมาณทั้งเดือน"""
    now = datetime.now()
    today, yesterday = now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")
    result = {"yesterday_wh": None, "peak_hour": None, "peak_wh": 0, "longest": None, "longest_min": 0, "month_wh": None, "month_baht": None}
    if any(k[0] == yesterday for k in daily):
        result["yesterday_wh"] = round(sum(daily[k][1] for k in daily if k[0] == yesterday), 2)

    hours = [0] * 24                    # วัตต์ชั่วโมงของแต่ละชั่วโมงวันนี้ (จดทุก 1 วินาที จึงหาร 3600)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    for t, watt, on in reversed(rows):
        if t < midnight:
            break
        hours[datetime.fromtimestamp(t).hour] += watt / 3600
    if max(hours) > 0:
        result["peak_hour"], result["peak_wh"] = hours.index(max(hours)), round(max(hours), 2)

    used = {d: daily[(day, d)][0] for day, d in daily if day == today and daily[(day, d)][0] > 0}
    if used:
        top = max(used, key=used.get)
        result["longest"], result["longest_min"] = info(top)["name"], max(1, round(used[top] / 60))

    # ประมาณทั้งเดือนจากวันที่จบแล้ว ไม่เอาวันนี้มารวมเพราะยังไม่จบวัน
    first = min((k[0] for k in daily), default=today)
    first = max(first, (now - timedelta(days=30)).strftime("%Y-%m-%d"))
    days = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(first, "%Y-%m-%d")).days
    if days >= FORECAST_DAYS:
        per_day = sum(daily[k][1] for k in daily if first <= k[0] < today) / days
        result["month_wh"] = round(per_day * 30, 1)
        result["month_baht"] = round(per_day * 30 / 1000 * price_on(today), 2)
    return result


def range_summary(start, end):
    """ยอดของช่วงวันที่ที่เลือก start กับ end เขียนแบบ 2026-12-29 (รวมทั้งสองวัน)"""
    part = {k: v for k, v in list(daily.items()) if start <= k[0] <= end}
    devices = []
    for d in in_order(d for day, d in part):
        mine = {k: part[k] for k in part if k[1] == d}
        devices.append({"name": info(d)["name"], "sec": sum(v[0] for v in mine.values()),
                        "wh": sum(v[1] for v in mine.values()), "baht": cost(mine)})
    devices.sort(key=lambda x: x["wh"], reverse=True)
    days = {}
    for (day, d), (sec, wh) in part.items():
        days[day] = days.get(day, 0) + wh
    top = max(days, key=days.get) if days else None
    return {"devices": devices, "days": len(days), "top_day": top, "top_wh": days.get(top, 0),
            "first": min((k[0] for k in list(daily)), default=None)}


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
            "cost_baht": round(energy / 1000 * price_on(datetime.now().strftime("%Y-%m-%d")), 4),
            "on_minutes": on_minutes,
            "problems": find_problems(part)}
