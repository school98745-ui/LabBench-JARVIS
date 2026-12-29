"""
อ่านวันที่จากคำพูด เช่น "วันที่ 25" "20 ถึง 25 ธ.ค." "เดือนที่แล้ว" "3 วันก่อน"

ใช้โค้ดอ่าน ไม่ให้ AI อ่าน เพราะวันที่ผิดวันเดียว ยอดไฟก็ผิดหมด
"""
import re
from datetime import date, timedelta

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

MONTHS = [r"ม\.?ค\.?|มกรา(?:คม)?", r"ก\.?พ\.?|กุมภา(?:พันธ์)?", r"มี\.?ค\.?|มีนา(?:คม)?", r"เม\.?ย\.?|เมษา(?:ยน)?",
          r"พ\.?ค\.?|พฤษภา(?:คม)?", r"มิ\.?ย\.?|มิถุนา(?:ยน)?", r"ก\.?ค\.?|กรกฎา(?:คม)?", r"ส\.?ค\.?|สิงหา(?:คม)?",
          r"ก\.?ย\.?|กันยา(?:ยน)?", r"ต\.?ค\.?|ตุลา(?:คม)?", r"พ\.?ย\.?|พฤศจิกา(?:ยน)?", r"ธ\.?ค\.?|ธันวา(?:คม)?"]
SHORT = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

ANY_MONTH = "(?:" + "|".join(MONTHS) + ")(?![ก-๙])"
YEAR = r"(?: *(?:/|ปี|พ\.?ศ\.?)? *(\d{4}|\d{2})(?![\d.]| *(?:วัตต์|บาท|นาที|วัน|ชั่วโมง)))?"
DAY = rf"(\d{{1,2}})(?!\d)(?: *(?:/ *(\d{{1,2}})|({ANY_MONTH})){YEAR})?"      # วัน เดือน(เลข) เดือน(ชื่อ) ปี


# เลขไทยที่เป็นคำ 1 - 31 เช่น ยี่สิบห้า -> 25
ONES = ["", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
TENS = ["", "สิบ", "ยี่สิบ", "สามสิบ"]
NUMBERS = {TENS[n // 10] + ("เอ็ด" if n > 10 and n % 10 == 1 else ONES[n % 10]): n for n in range(1, 32)}
THAI_NUMBER = "|".join(sorted(NUMBERS, key=len, reverse=True))


def month_number(name):
    return [bool(re.fullmatch(m, name)) for m in MONTHS].index(True) + 1


def year_number(text):
    """ปีที่คนพูด เป็น พ.ศ. หรือ ค.ศ. ก็ได้ พูดย่อก็ได้ เช่น 2569, 69, 2026"""
    year = int(text)
    if year < 100:
        year += 2500 if year >= 60 else 2000
    return year - 543 if year > 2400 else year


def make_day(d, m, y, today):
    """รวมเป็นวันที่ ถ้าไม่ได้บอกเดือนหรือปี ใช้ครั้งล่าสุดที่ผ่านมาแล้ว  คืน None ถ้าไม่มีวันนั้นจริง"""
    for back in range(1 if m and y else 5 if m else 3):
        year, month = y or today.year, m or today.month
        if m and not y:
            year -= back
        elif not m:
            month -= back
            year, month = (year, month) if month > 0 else (year - 1, month + 12)
        try:
            day = date(year, month, d)
        except ValueError:
            continue
        if day <= today or y:
            return day
    return None


def whole_month(year, month):
    after = date(year + month // 12, month % 12 + 1, 1)
    return date(year, month, 1), after - timedelta(days=1)


def find_days(text, today=None):
    """หาช่วงวันในประโยค คืนรายการของ (วันแรก, วันสุดท้าย)  ไม่เจอคืน []  วันที่ไม่มีจริงคืน None"""
    today = today or date.today()
    text = text.replace("24/7", "")
    text = re.sub(rf"(วันที่ *|ถึง *)({THAI_NUMBER})", lambda m: m[1] + str(NUMBERS[m[2]]) + " ", text)
    if re.search(r"วันที่ *\d", text):       # วันที่ 5 เดือนที่แล้ว -> 5 พ.ย. 2569
        last = today.replace(day=1) - timedelta(days=1)
        text = re.sub(" *เดือน(ที่แล้ว|ก่อน)", f" {SHORT[last.month - 1]} {last.year} ", text)
        text = re.sub(" *เดือนนี้", f" {SHORT[today.month - 1]} {today.year} ", text)

    # พูดเทียบกับวันนี้
    if re.search("วานซืน", text):
        return [(today - timedelta(days=2),) * 2]
    found = re.search(r"(\d{1,3}) *วัน(ก่อน|ที่แล้ว)", text)
    if found:
        return [(today - timedelta(days=int(found[1])),) * 2]
    found = re.search(r"(\d{1,3}) *วัน(ล่าสุด|ที่ผ่านมา|หลังสุด)|ย้อนหลัง *(\d{1,3}) *วัน", text)
    if found and int(found[1] or found[3]) not in (7, 30):         # 7 กับ 30 วันมีเครื่องมือให้ AI เลือกอยู่แล้ว
        return [(today - timedelta(days=max(1, int(found[1] or found[3])) - 1), today)]
    if re.search("เดือน(ที่แล้ว|ก่อน)", text):
        end = today.replace(day=1) - timedelta(days=1)
        return [(end.replace(day=1), end)]
    if re.search("ปี(ที่แล้ว|ก่อน)", text):
        return [(date(today.year - 1, 1, 1), date(today.year - 1, 12, 31))]
    if "ปีนี้" in text:
        return [(date(today.year, 1, 1), today)]

    # ช่วงวัน เช่น วันที่ 20 ถึง 25 ธ.ค.
    m = re.search(rf"(วันที่ *)?{DAY} *(?:จนถึง|ถึง|-|–) *(?:วันที่ *)?{DAY}", text)
    if m and (m[1] or m[3] or m[4] or m[7] or m[8]):
        m2 = int(m[7]) if m[7] else month_number(m[8]) if m[8] else None
        y2 = year_number(m[9]) if m[9] else None
        end = make_day(int(m[6]), m2, y2, today)
        m1 = int(m[3]) if m[3] else month_number(m[4]) if m[4] else None
        y1 = year_number(m[5]) if m[5] else None
        start = make_day(int(m[2]), m1, y1, end) if end else None
        return [(start, end)] if start and end and start <= end else None

    # วันเดียว หรือหลายวันคั่นด้วย กับ เช่น วันที่ 25 กับ 26
    spans = []
    for m in re.finditer(rf"(วันที่ *|(?<=กับ)|(?<=กับ )|(?<=และ)|(?<=และ ))?{DAY}", text):
        if not (m[3] or m[4]) and (m[1] is None or ("วันที่" not in m[1] and not spans)):
            continue                    # เลขเฉยๆ ไม่ใช่วันที่
        if not (m[3] or m[4]) and re.match(r" *(วัตต์|บาท|นาที|ชั่วโมง|วัน(?!ไหน)|ตัว(?!ไหน)|\.\d)", text[m.end():]):
            continue
        month = int(m[3]) if m[3] else month_number(m[4]) if m[4] else None
        day = make_day(int(m[2]), month, year_number(m[5]) if m[5] else None, today)
        if day is None:
            return None
        spans.append((day, day))
    if spans:
        return spans

    # ทั้งเดือน เช่น เดือนธันวา
    m = re.search(rf"(?:เดือน *({ANY_MONTH})|({'|'.join(x.split('|')[1] for x in MONTHS)})){YEAR}", text)
    if m:
        month = month_number(m[1] or m[2])
        year = year_number(m[3]) if m[3] else today.year if month <= today.month else today.year - 1
        start, end = whole_month(year, month)
        return [(start, min(end, today) if start <= today else end)]
    return []


def cut_days(text):
    """ตัดส่วนที่เป็นวันที่ออกจากประโยค"""
    return re.sub(rf"(วันที่ *|(?<=ถึง)|(?<=กับ)|(?<=-))? *{DAY}|เดือน *{ANY_MONTH}|(เดือน|ปี|อาทิตย์|สัปดาห์|วัน)(ที่แล้ว|ก่อน|นี้|ล่าสุด|ที่ผ่านมา|ไหน)|เมื่อวาน(ซืน|นี้)?|ถึง|กับ", " ", text)


def thai(day):
    return f"{day.day} {SHORT[day.month - 1]} {day.year + 543}"


def thai_span(start, end):
    return thai(start) if start == end else f"{thai(start)} ถึง {thai(end)}"
