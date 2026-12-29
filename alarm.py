"""
คนเฝ้าระวัง: พอมีเหตุการณ์ จะบอกคนเองโดยไม่ต้องรอให้ถาม แบ่งเป็น 2 จังหวะ
    1. โค้ดบอกข้อเท็จจริงทันที: เกิดอะไร บอร์ดทำอะไรไป เพราะอะไร (เรื่องอันตรายรอ AI คิดไม่ได้)
    2. AI วิเคราะห์ตามมา: น่าจะเกิดจากอะไร ควรไปเช็กตรงไหน (ใช้เวลาคิดราว 10 วินาที)
"""
import board
import power_log
from board import LIMIT_WATT, info

# ความรู้ช่างที่ส่งให้ AI ใช้คิด เลือกข้อที่ตรงกับอาการ
MOTOR = "เป็นมอเตอร์ ถ้าใบพัดติดหรือมีเศษอุดตันจะหมุนไม่ไหว แล้วกินไฟมากกว่าปกติหลายเท่า"
NO_MOTOR = "ไม่มีส่วนที่หมุน ถ้ากินไฟเกินมักเป็นสายหรือขั้วต่อเริ่มลัดวงจร หรือของที่เสียบอยู่เสีย"
KNOWLEDGE = {"fan": "พัดลม" + MOTOR, "pump": "ปั๊มน้ำ" + MOTOR, "light": "ไฟส่องโต๊ะ" + NO_MOTOR, "usb": "ช่อง USB " + NO_MOTOR,
             "too_little": "เปิดอยู่แต่แทบไม่กินไฟ มักเป็นสายหลุด ไม่ได้เสียบอะไร หรืออุปกรณ์ขาด",
             "leak": "ปิดหมดแล้วยังมีไฟไหล มักเป็นหน้าสัมผัสรีเลย์ค้างหรือไฟรั่ว"}

OTHER = " ถ้ากินไฟเกินปกติ อาจเป็นสายหรือขั้วต่อเริ่มลัดวงจร หรือตัวมันเองเริ่มเสีย"       # ของที่ผู้ใช้กรอกมาเอง

last, count = "", 0         # อาการล่าสุด และเจอติดกันกี่วินาทีแล้ว
trouble = None              # เหตุที่ยังไม่จบ ให้หน้าเว็บวาดภาพและเขียนข้อความให้ตรงกัน


def tell_event(what, watt, devices):
    """คืน (ข้อความบอกคน, ความรู้ที่ AI ต้องใช้วิเคราะห์)  ถ้าไม่ต้องวิเคราะห์ ความรู้จะว่าง"""
    names = power_log.thai_names(devices)
    normal = round(sum(info(d)["watt"] for d in devices), 2)
    know = " / ".join(KNOWLEDGE.get(d, info(d)["name"] + OTHER) for d in devices)

    if what == "over":
        return (f"⛔ บอร์ดตัดไฟทุกช่องแล้วครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: {names}กินไฟ {watt} วัตต์ ปกติแค่ {normal} วัตต์ และเกินลิมิต {LIMIT_WATT:.0f} วัตต์\n"
                f"ทำไมต้องตัด: ไฟเกินขนาดนี้สายอาจร้อนจนละลายและมีควัน บอร์ดเลยตัดเองทันที แล้วล็อกไว้กันเผลอเปิดซ้ำ\n"
                f"ทำอะไรต่อ: ถอดปลั๊ก หาสาเหตุ แล้วค่อยกดรีเซ็ตบอร์ด", know)
    if what == "too_much":
        return (f"⚠ {names}กินไฟผิดปกติครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: {names}กินไฟ {watt} วัตต์ ปกติแค่ {normal} วัตต์ เป็นแบบนี้ติดกัน {power_log.PROBLEM_SEC} วินาทีแล้ว\n"
                f"ทำไมยังไม่ตัด: ยังไม่ถึงลิมิต {LIMIT_WATT:.0f} วัตต์ ผมเลยเตือนให้เจ้านายตัดสินใจก่อน\n"
                f"ทำอะไรต่อ: ถ้าอยากปิด พิมพ์บอกผมได้เลย", know)
    if what == "too_little":
        return (f"⚠ {names}เปิดอยู่ แต่แทบไม่กินไฟครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: {names}กินไฟแค่ {watt} วัตต์ ปกติ {normal} วัตต์", KNOWLEDGE["too_little"])
    if what == "leak":
        return (f"⚠ มีไฟไหลทั้งที่ปิดหมดแล้วครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: ทุกช่องปิดอยู่ แต่ยังวัดได้ {watt} วัตต์", KNOWLEDGE["leak"])
    if what == "emergency":
        return (f"⛔ ตัดไฟทุกช่องและล็อกแล้วครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: มีคนกดปุ่มตัดไฟฉุกเฉิน ตอนนั้นเปิดอยู่: {names or 'ไม่มี'} ({watt} วัตต์)\n"
                f"ทำไมต้องตัด: คนหน้าโต๊ะอาจเห็นอันตรายที่มิเตอร์มองไม่เห็น เลยตัดก่อนแล้วค่อยหาสาเหตุ\n"
                f"ทำอะไรต่อ: เล่าให้ผมฟังได้ว่าเห็นอะไร พอปลอดภัยแล้วค่อยกดรีเซ็ตบอร์ด", "")
    if what == "silent":
        return (f"⚠ บอร์ดปิด{names}เองครับเจ้านาย\n"
                f"เกิดอะไรขึ้น: คอมเงียบไปเกิน {board.SILENT_SEC} วินาที ไม่มีใครเฝ้าไฟ บอร์ดเลยปิดไว้ก่อน", "")
    if what == "reset":
        return "✅ ปลดล็อกบอร์ดแล้วครับเจ้านาย ทุกช่องยังปิดอยู่ สั่งเปิดใหม่ได้เลย", ""
    if what == "time_up":
        return f"⏱ ครบเวลาแล้ว ปิด{names}ให้แล้วครับเจ้านาย", ""


def check():
    """เรียกทุก 1 วินาทีหลังจดค่าไฟ คืนรายการเรื่องใหม่ที่ต้องบอกคน"""
    global last, count, trouble
    news = []
    while board.events:
        e = board.events.pop(0)
        news.append(tell_event(e["what"], e["watt"], e["on"]))
        if e["what"] in ("over", "emergency"):
            trouble = {"kind": e["what"], "devices": e["on"], "watt": e["watt"]}

    # ดูค่าไฟแถวล่าสุด ถ้าผิดปกติติดกันครบ 5 วินาที ให้เตือน 1 ครั้ง
    t, watt, devices = power_log.rows[-1]
    kind = power_log.judge(watt, devices)
    count = count + 1 if kind == last else 1
    last = kind
    if kind not in ("", "over") and count == power_log.PROBLEM_SEC:
        news.append(tell_event(kind, watt, devices))
        trouble = {"kind": kind, "devices": devices, "watt": watt}
    if kind == "" and not board.locked:         # กลับมาปกติแล้ว
        trouble = None
    return news
