"""
บอร์ดจำลอง ใช้แทน ESP32 + รีเลย์ 4 ช่อง ระหว่างรอของจริง

กฎความปลอดภัยอยู่ในไฟล์นี้ ไม่ได้อยู่ที่ AI เพราะ AI ตอบผิดได้
    กฎ 1: เปิดได้ครั้งละ 1 - 3600 วินาที
    กฎ 2: ไฟรวมเกิน 10 วัตต์ ตัดทุกช่องและล็อกทันที
    กฎ 3: ล็อกแล้วต้องกดปุ่มบนบอร์ดเท่านั้น
    กฎ 4: คอมเงียบเกิน 10 วินาที ปิดทุกช่องเอง
"""
import time

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

# อุปกรณ์ที่ต่อกับรีเลย์: ชื่อไทย และกินไฟปกติกี่วัตต์ (ค่าสมมติ พอมีของจริงให้วัดแล้วแก้)
DEVICES = {
    "fan":   {"name": "พัดลม",       "watt": 2.26},
    "light": {"name": "ไฟส่องโต๊ะ",   "watt": 3.00},
    "pump":  {"name": "ปั๊มน้ำ",      "watt": 1.90},
    "usb":   {"name": "ช่อง USB",    "watt": 2.50},
}
VOLT = 5.02
MAX_SEC = 3600          # กฎ 1
LIMIT_WATT = 10.0       # กฎ 2
SILENT_SEC = 10         # กฎ 4

# ==================== ตั้งค่า (แก้ไขตรงนี้) ====================

NEVER = float("inf")                    # เวลาปิดของช่องที่เปิดค้างไว้ (ไม่ได้ตั้งเวลา)
clock = time.time                       # นาฬิกาของบอร์ด

# สถานะของบอร์ด
on = {d: False for d in DEVICES}        # ช่องไหนเปิดอยู่
off_at = {d: 0 for d in DEVICES}        # แต่ละช่องต้องปิดเองตอนไหน
locked = False                          # ล็อกอยู่ไหม
last_msg = 0                            # คอมติดต่อมาล่าสุดเมื่อไร
extra_watt = 0                          # ไฟที่กินเกินปกติ ใช้จำลองอุปกรณ์เสีย
events = []                             # เหตุการณ์ที่เกิดขึ้น รอให้ alarm.py เอาไปบอกคน


def get_watt():
    """ไฟรวมทุกช่องที่เปิดอยู่"""
    total = sum(DEVICES[d]["watt"] for d in DEVICES if on[d])
    if total > 0:
        total += extra_watt
    return round(total, 2)


def add_event(what, devices):
    """จดว่าเกิดอะไร ตอนนั้นเปิดอะไรอยู่ และกินไฟเท่าไร (ต้องจดก่อนปิด)"""
    events.append({"what": what, "on": devices, "watt": get_watt()})


def all_off():
    for d in DEVICES:
        on[d] = False


def check_rules():
    """บอร์ดตรวจกฎเอง ทำงานทุกครั้งที่คอมติดต่อมา"""
    global locked, last_msg
    if get_watt() > LIMIT_WATT:                 # กฎ 2
        add_event("over", [d for d in DEVICES if on[d]])
        all_off()
        locked = True
    for d in DEVICES:                           # ครบเวลา
        if on[d] and clock() >= off_at[d]:
            add_event("time_up", [d])
            on[d] = False
    if clock() - last_msg > SILENT_SEC:         # กฎ 4
        if any(on.values()):
            add_event("silent", [d for d in DEVICES if on[d]])
        all_off()
    last_msg = clock()


def read():
    """อ่านค่าตอนนี้"""
    check_rules()
    watt = get_watt()
    return {"voltage": VOLT, "current": round(watt / VOLT, 2), "power": watt,
            "on": [d for d in DEVICES if on[d]], "locked": locked}


def turn_on(device, sec=None):
    """เปิด 1 ช่อง คืนค่า OK หรือเหตุผลที่บอร์ดไม่รับ"""
    check_rules()
    if device not in DEVICES:
        return "REJECTED_BY_FIRMWARE: unknown device"
    if locked:                                          # กฎ 3
        return "REJECTED_BY_FIRMWARE: locked"
    if sec is not None and (type(sec) != int or sec < 1 or sec > MAX_SEC):    # กฎ 1
        return "REJECTED_BY_FIRMWARE: duration out of range"
    off_at[device] = NEVER if sec is None else clock() + sec
    on[device] = True
    return "OK"


def turn_off(device):
    """ปิด 1 ช่อง ปิดได้เสมอ"""
    check_rules()
    if device not in DEVICES:
        return "REJECTED_BY_FIRMWARE: unknown device"
    on[device] = False
    return "OK"


def emergency():
    """ตัดไฟฉุกเฉินทุกช่องและล็อก"""
    global locked
    all_off()
    locked = True


def press_reset():
    """ปุ่มจริงบนบอร์ด AI เรียกใช้ไม่ได้"""
    global locked, extra_watt
    all_off()
    locked = False
    extra_watt = 0
