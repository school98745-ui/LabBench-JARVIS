// ---------- ตั้งค่า ----------
const SERVER = "";      // ที่อยู่ของ 4_Dashboard.py  เว้นว่าง = อยู่ที่เดียวกับหน้าเว็บนี้
const MINUTES = [5, 15, 30];        // ของร้อนต้องเลือกเวลา มีให้เลือกกี่นาทีบ้าง
const HOT = /บัดกรี|หัวแร้ง|ฮีต|ฮีท|เตา|ความร้อน|ปืนกาว|กาวร้อน/;       // ชื่อแบบนี้ ติ๊กว่าเป็นของร้อนให้เลย

const $ = id => document.getElementById(id);
let state = null, mouse = null, last_id = 0, bubble = null, plug_asked = false, cards = "";

function send(path, text) {
  return fetch(SERVER + path, { method: "POST", headers: { "X-Jarvis": "1" }, body: text });
}

function make(tag, text, name) {        // สร้างชิ้นส่วนหน้าเว็บ 1 ชิ้น
  const x = document.createElement(tag);
  if (text) x.textContent = text;
  if (name) x.className = name;
  return x;
}

// ไอคอนปลั๊ก ใช้รูปเดียวกันทุกช่อง เพราะผู้ใช้เปลี่ยนของที่เสียบได้ตลอด ให้ชื่อเป็นตัวบอก
function plug_icon() {
  const box = make("span");
  box.innerHTML = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3v5M15 3v5M6.500 8h11v3.500a5.500 5.500 0 0 1-11 0zM12 17v4"/></svg>';
  return box;
}

// ---------- แชต ----------
function add_message(who, text, time) {
  const box = make("div", text, "msg " + who);
  if (time) box.append(make("time", time));
  $("talk").append(box);
  return box;
}

function show_chat() {
  if (state.chat.length == 0) return;
  if (state.chat.at(-1).id < last_id) {             // โปรแกรมหลักเพิ่งเปิดใหม่ เริ่มแชตใหม่
    $("talk").replaceChildren();
    last_id = 0;
  }
  const fresh = state.chat.filter(m => m.id > last_id);
  if (fresh.length == 0 && state.thinking == (bubble != null)) return;

  if (bubble) bubble.remove();
  fresh.forEach(m => add_message(m.who, m.text, m.time.slice(11, 16)));
  bubble = state.thinking ? add_message("wait", "กำลังคิด ปกติราว 15 - 20 วินาที") : null;
  last_id = state.chat.at(-1).id;
  $("talk").scrollTop = $("talk").scrollHeight;
}

async function ask(text) {
  text = text.trim();
  if (text == "") return;
  go("desk");
  try {
    const answer = await send("/ask", text);
    if (!answer.ok) throw 0;
    $("text").value = "";
    update();
  } catch {
    $("text").value = text;
    tell("ส่งไม่สำเร็จ ข้อความยังอยู่ในช่องพิมพ์ ลองส่งใหม่");
  }
}
$("form").onsubmit = e => { e.preventDefault(); ask($("text").value); };
document.querySelectorAll("[data-ask]").forEach(b => b.onclick = () => ask(b.textContent));

// ช่องแชตเปลี่ยนขนาด (หมุนจอ เปิดคีย์บอร์ด) ให้เห็นข้อความล่าสุดเสมอ
new ResizeObserver(() => { $("talk").scrollTop = $("talk").scrollHeight; }).observe($("talk"));
document.fonts.ready.then(() => { $("talk").scrollTop = $("talk").scrollHeight; });

// ปุ่มลัดของตัวเอง จำไว้ในเครื่องที่ใช้
function show_quick() {
  const mine = JSON.parse(localStorage.getItem("quick") || "[]");
  document.querySelectorAll("#quick .mine").forEach(x => x.remove());
  mine.forEach((text, i) => {
    const box = make("div", "", "mine"), use = make("button", text), del = make("button", "×");
    use.onclick = () => ask(text);
    del.setAttribute("aria-label", "ลบปุ่มลัด " + text);
    del.onclick = () => { mine.splice(i, 1); localStorage.setItem("quick", JSON.stringify(mine)); show_quick(); };
    box.append(use, del);
    $("quick").append(box);
  });
}
$("quick_add").onclick = () => {
  const text = $("text").value.trim(), mine = JSON.parse(localStorage.getItem("quick") || "[]");
  if (text == "") { $("text").placeholder = "พิมพ์คำสั่งก่อน แล้วกดบวก"; $("text").focus(); return; }
  if (!mine.includes(text)) mine.push(text);
  localStorage.setItem("quick", JSON.stringify(mine));
  $("text").value = "";
  show_quick();
};
show_quick();

// ปุ่มบวก เปิดปิดเมนูเล็ก
function show_more(open) {
  $("more").hidden = !open;
  $("plus").setAttribute("aria-expanded", open);
}
$("plus").onclick = e => { e.stopPropagation(); show_more($("more").hidden); };
$("more_plug").onclick = () => open_plugs();
document.addEventListener("click", () => show_more(false));
document.addEventListener("keydown", e => { if (e.key == "Escape") show_more(false); });

// ปุ่มไมค์ รอส่วนเสียงของเพื่อน  พอเสร็จแล้วให้เอาข้อความที่ถอดจากเสียงมาเรียก ask(ข้อความ) ตรงนี้
$("mic").onclick = () => {
  add_message("wait", "ส่วนฟังเสียงกำลังทำอยู่ครับ ตอนนี้ใช้ไมค์บนคีย์บอร์ดมือถือพูดแทนได้");
  $("talk").scrollTop = $("talk").scrollHeight;
  $("text").focus();
};

// ---------- เมนูและปุ่ม ----------
// จอแคบ ให้ภาพโต๊ะแล็บอยู่ด้านล่างของแถบบน เห็นของครบทุกชิ้น
const narrow = matchMedia("(max-width: 820px)");
narrow.onchange = () => $("scene").setAttribute("viewBox", narrow.matches ? "955 440 1320 380" : "0 342 2400 488");
narrow.onchange();

function go(page) {
  document.body.dataset.page = page;
  document.querySelectorAll("[data-go]").forEach(x => x.setAttribute("aria-pressed", x.dataset.go == page));
  if (state) draw();
  if (page == "use") show_range();
  $("talk").scrollTop = $("talk").scrollHeight;
}
document.querySelectorAll("[data-go]").forEach(b => b.onclick = () => go(b.dataset.go));

async function press(path, text) {
  try {
    const answer = await send(path, text);
    if (!answer.ok) throw 0;
  } catch { tell("กดไม่สำเร็จ ติดต่อโปรแกรมหลักไม่ได้"); return; }
  update();
}
document.querySelectorAll("[data-press]").forEach(b => b.onclick = () => press("/button", b.dataset.press));

function tell(text) {                   // บอกปัญหาที่แถบบน
  $("alert").textContent = text;
  $("alert").className = "bad";
}

// ---------- ตั้งค่าปลั๊ก ----------
function add_input(parent, title, name, value, hint) {
  const label = make("label", title, name == "name" ? "wide" : ""), input = make("input");
  Object.assign(input, { name, value, placeholder: hint, maxLength: name == "other" ? 40 : 20, autocomplete: "off" });
  if (name == "watt") input.inputMode = "decimal";
  label.append(input);
  parent.append(label);
  return input;
}

function open_plugs() {
  if (!state) return;
  $("plug_list").replaceChildren(...state.plugs.map((p, i) => {
    const box = make("fieldset");
    box.append(make("legend", "ปลั๊ก " + "ABCDEFGH"[i]));
    const name = add_input(box, "ชื่อของที่เสียบ", "name", p.name, "เช่น พัดลม");
    add_input(box, "ชื่อเรียกอื่น (ไม่ใส่ก็ได้)", "other", p.other, "เช่น หัวแร้ง, บัดกรี");
    add_input(box, "กินไฟกี่วัตต์", "watt", p.watt || "", "ไม่รู้ก็เว้นว่าง");
    const check = make("label", "", "wide check"), hot = make("input");
    Object.assign(hot, { type: "checkbox", name: "hot", checked: p.hot });
    check.append(hot, "เป็นของร้อน (ต้องบอกเวลาทุกครั้งที่เปิด)");
    box.append(check);
    name.onchange = () => { if (HOT.test(name.value)) hot.checked = true; };
    return box;
  }));
  $("plug_error").textContent = "";
  $("plug_box").showModal();
}
$("plug_open").onclick = open_plugs;
$("plug_close").onclick = () => $("plug_box").close();
$("plug_form").onsubmit = async e => {
  e.preventDefault();
  const plugs = [...document.querySelectorAll("#plug_list fieldset")].map(box =>
    Object.fromEntries([...box.querySelectorAll("input")].map(i => [i.name, i.type == "checkbox" ? i.checked : i.value.trim()])));
  try {
    const answer = await (await send("/plugs", JSON.stringify(plugs))).json();
    $("plug_error").textContent = answer.error;
    if (answer.error == "") { $("plug_box").close(); update(); }
  } catch {
    $("plug_error").textContent = "บันทึกไม่สำเร็จ ติดต่อโปรแกรมหลักไม่ได้";
  }
};

// ---------- การ์ดปลั๊ก แตะแล้วสั่งบอร์ดเลย ไม่ต้องรอ AI ----------
function time_left(sec) {
  if (sec === null) return "เปิดค้างจนกว่าจะสั่งปิด";
  return sec >= 60 ? "ปิดเองใน " + Math.floor(sec / 60) + ":" + String(sec % 60).padStart(2, "0") + " นาที" : "ปิดเองใน " + sec + " วินาที";
}

function show_plugs() {
  const list = state.plugs.map((p, i) => state.devices.find(d => d.plug == "ABCDEFGH"[i]) || { plug: "ABCDEFGH"[i] });
  const look = JSON.stringify(list.map(d => [d.name, d.on, d.hot, state.now.locked]).concat([state.event && [state.event.kind, state.event.plugs]]));
  if (look != cards) {                  // วาดใหม่เฉพาะตอนที่เปลี่ยน ปุ่มที่กำลังกดจะได้ไม่หาย
    cards = look;
    draw_scene(list, state.event);
    $("plugs").replaceChildren(...list.map(d => {
      const card = make("article", "", d.on ? "plug on" : "plug"), head = make("div", "", "head"), body = make("div");
      head.append(plug_icon());
      if (d.name && !(d.hot && !d.on)) {
        const b = make("button", "", "switch");
        b.setAttribute("role", "switch");
        b.setAttribute("aria-checked", d.on);
        b.setAttribute("aria-label", d.name);
        b.disabled = state.now.locked;
        b.onclick = () => press("/switch", d.plug + (d.on ? " OFF" : " ON"));
        head.append(b);
      }
      body.append(make("p", "ปลั๊ก " + d.plug), make("h3", d.name || "ว่าง"), make("p", "", "about"));
      card.append(make("span", d.plug, "letter"), head, body);
      if (d.hot && !d.on) {             // ของร้อนต้องเลือกเวลาก่อนเปิด
        const row = make("div", "", "minutes");
        MINUTES.forEach(m => {
          const b = make("button", m + " นาที");
          b.setAttribute("aria-label", "เปิด" + d.name + " " + m + " นาที");
          b.disabled = state.now.locked;
          b.onclick = () => press("/switch", d.plug + " ON " + m);
          row.append(b);
        });
        card.append(row);
      }
      return card;
    }));
  }
  document.querySelectorAll(".plug .about").forEach((p, i) => {
    const d = list[i];
    p.textContent = !d.name ? "กดตั้งค่าปลั๊ก แล้วกรอกชื่อ" : d.on ? time_left(d.left) : state.now.locked ? "บอร์ดล็อกอยู่" : d.hot ? "ของร้อน เลือกเวลาเพื่อเปิด" : "ปิดอยู่ ปกติกิน " + d.watt + " วัตต์";
  });
}

// ---------- การใช้ไฟของแต่ละปลั๊ก ----------
function baht(b) {
  return b == 0 ? "0 บาท" : b < 0.01 ? "ไม่ถึง 1 สตางค์" : b.toFixed(2) + " บาท";
}

function show_use() {
  const spans = ["today", "week", "month"];
  const row = (title, use) => {
    const tr = make("tr");
    tr.append(make("td", title), ...spans.map(s => {
      const td = make("td", use[s][0].toFixed(2));
      td.append(make("small", baht(use[s][1])));
      return td;
    }));
    return tr;
  };
  const list = state.devices.map(d => [d.name, d.use]);
  if (state.gone.month[0] > 0) list.push(["ของที่ถอดออกแล้ว", state.gone]);
  const total = Object.fromEntries(spans.map(s => [s, [0, 1].map(i => list.reduce((sum, x) => sum + x[1][s][i], 0))]));
  $("use_rows").replaceChildren(...list.map(x => row(x[0], x[1])));
  $("use_total").replaceChildren(row("รวม", total));

  // เรื่องที่ควรรู้ของวันนี้
  const o = state.overview;
  const facts = [
    ["ใช้ไปแล้ววันนี้", total.today[0].toFixed(2) + " วัตต์ชั่วโมง", baht(total.today[1])],
    ["เมื่อวานทั้งวัน", o.yesterday_wh === null ? "ยังไม่มีข้อมูล" : o.yesterday_wh.toFixed(2) + " วัตต์ชั่วโมง", o.yesterday_wh === null ? "" : "ไว้เทียบกับวันนี้"],
    ["ช่วงที่ใช้ไฟมากสุด", o.peak_hour === null ? "ยังไม่ได้ใช้ไฟ" : o.peak_hour + ":00 - " + (o.peak_hour + 1) + ":00 น.", o.peak_hour === null ? "" : "ใช้ไป " + o.peak_wh.toFixed(2) + " วัตต์ชั่วโมง"],
    ["เปิดนานสุด", o.longest || "ยังไม่ได้เปิดอะไร", o.longest ? o.longest_min + " นาที" : ""],
    ["ถ้าใช้แบบนี้ทั้งเดือน", o.month_wh === null ? "ยังประมาณไม่ได้" : o.month_wh.toFixed(1) + " วัตต์ชั่วโมง", o.month_wh === null ? "ต้องมีข้อมูลครบ 3 วันก่อน" : "ประมาณ " + baht(o.month_baht)],
    ["เหตุผิดปกติ", o.alarms ? o.alarms + " ครั้ง" : "ไม่มี", o.alarms ? "ดูรายละเอียดได้ในแชต" : ""],
  ];
  $("facts").replaceChildren(...facts.map(f => {
    const box = make("div");
    box.append(make("dt", f[0]), make("dd", f[1]), make("dd", f[2], "gray"));
    return box;
  }));
  if (!price_edit) $("price").value = state.price;
}

// ดูย้อนหลังตามวันที่
const day_text = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
const thai_day = day => new Date(day + "T00:00").toLocaleDateString("th-TH", { day: "numeric", month: "short", year: "numeric" });
const long_time = sec => sec < 3600 ? Math.max(1, Math.round(sec / 60)) + " นาที" : (sec / 3600).toFixed(1) + " ชั่วโมง";

async function show_range() {
  const today = new Date();
  if (!$("day_to").value && !$("day_from").value) {       // เปิดครั้งแรก ให้ดู 7 วันล่าสุด
    $("day_to").value = day_text(today);
    today.setDate(today.getDate() - 6);
    $("day_from").value = day_text(today);
  }
  const want = $("day_from").value + " " + $("day_to").value;
  let r;
  try { r = await (await send("/range", want)).json(); } catch { r = { error: "ขอข้อมูลไม่สำเร็จ ติดต่อโปรแกรมหลักไม่ได้" }; }
  if (want != $("day_from").value + " " + $("day_to").value) return;      // เลือกวันใหม่ไปแล้ว ไม่ใช้คำตอบเก่า
  const list = r.error ? [] : r.devices;
  const row = (name, sec, wh, b) => {
    const tr = make("tr"), td = make("td", wh.toFixed(2));
    td.append(make("small", baht(b)));
    tr.append(make("td", name), make("td", sec === null ? "" : long_time(sec)), td);
    return tr;
  };
  const sum = key => list.reduce((all, x) => all + x[key], 0);
  $("range_table").hidden = list.length == 0;
  $("range_rows").replaceChildren(...list.map(x => row(x.name, x.sec, x.wh, x.baht)));
  $("range_total").replaceChildren(row("รวม", null, sum("wh"), sum("baht")));
  $("range_note").textContent = r.error || (list.length == 0 ? "ช่วงนี้ไม่มีข้อมูลการใช้ไฟ" + (r.first ? " เริ่มจดตั้งแต่ " + thai_day(r.first) : "")
    : "มีข้อมูล " + r.days + " วัน ใช้มากสุดวันที่ " + thai_day(r.top_day) + " " + r.top_wh.toFixed(2) + " วัตต์ชั่วโมง");
}
$("day_from").onchange = $("day_to").onchange = show_range;

// ตั้งค่าไฟหน่วยละกี่บาท
let price_edit = false;                 // กำลังพิมพ์อยู่ อย่าเอาค่าเก่ามาทับ
$("price").oninput = () => { price_edit = true; $("price_note").textContent = ""; };
$("price_form").onsubmit = async e => {
  e.preventDefault();
  try {
    const answer = await (await send("/price", $("price").value.trim())).json();
    $("price_note").textContent = answer.error || "บันทึกแล้ว ยอดของวันนี้คิดด้วยราคานี้";
    if (answer.error == "") { price_edit = false; update(); show_range(); }
  } catch { $("price_note").textContent = "บันทึกไม่สำเร็จ ติดต่อโปรแกรมหลักไม่ได้"; }
};

// ---------- สถานะและกราฟ ----------
// ข้อความตอนเกิดเหตุ ต้องตรงกับภาพที่วาดใน scene.js  บอร์ดเห็นแค่ค่าไฟ จึงใช้คำว่า "อาจ"
const EVENTS = {
  over: e => e.names + "กินไฟ " + e.watt + " วัตต์ เกินลิมิต " + state.limit + " วัตต์ สายอาจละลายและมีควัน บอร์ดตัดไฟแล้ว",
  too_much: e => e.names + "กินไฟ " + e.watt + " วัตต์ มากกว่าปกติ สายอาจเริ่มร้อน ควรปิดแล้วตรวจดู",
  too_little: e => e.names + "เปิดอยู่แต่แทบไม่กินไฟ สายอาจหลุด ลองเสียบให้แน่น",
  leak: e => "ปิดหมดแล้วแต่ยังมีไฟไหล " + e.watt + " วัตต์ รีเลย์อาจค้าง",
  emergency: () => "มีคนกดตัดไฟฉุกเฉิน ทุกปลั๊กดับแล้ว ตรวจให้ปลอดภัยก่อนกดรีเซ็ต",
};

function show_power() {
  const now = state.now, s = state.summary, on = state.devices.filter(d => d.on).map(d => d.name);
  $("watt").textContent = now.power.toFixed(2);
  $("status").textContent = now.locked ? "บอร์ดล็อกอยู่ ตัดไฟทุกปลั๊กแล้ว" : on.length ? "กำลังเปิด " + on.join(" กับ ") : "ปิดทุกอย่างอยู่";
  $("reset").hidden = !now.locked;

  const e = state.event;
  let alert = now.current.toFixed(2) + " แอมป์ ที่ " + now.voltage + " โวลต์ (ค่าจำลอง) ปกติดี";
  if (s.problems.length) alert = "ตอนนี้ปกติแล้ว แต่ก่อนหน้านี้พบ " + s.problems.at(-1);
  if (now.locked) alert = "ตรวจให้ปลอดภัยก่อน แล้วกดปุ่มรีเซ็ตที่บอร์ด ถึงจะเปิดใหม่ได้";
  if (state.unsaved) alert = "จดลงไฟล์ไม่ได้ชั่วคราว อาจเปิดไฟล์ในโฟลเดอร์ saved ค้างไว้ ปิดไฟล์แล้วจะจดย้อนหลังให้เอง";
  const blind = state.watch_sec > 5;                // เฝ้าไฟไม่สำเร็จมาหลายวินาทีแล้ว ต้องบอก ห้ามขึ้นว่าปกติดี
  if (blind) alert = "ระบบเฝ้าไฟสะดุดมา " + state.watch_sec + " วินาทีแล้ว ปิดของที่เสียบอยู่ แล้วเปิดโปรแกรมใหม่";
  if (e) alert = EVENTS[e.kind](e);
  $("alert").textContent = alert;
  $("alert").className = now.locked || e || blind ? "bad" : "";

  $("graph_title").textContent = "ค่าไฟรวม " + state.minutes + " นาทีล่าสุด";
  $("summary").textContent = "เฉลี่ย " + s.avg_w + " วัตต์ สูงสุด " + s.max_w + " วัตต์ เมื่อ " + s.peak_time;
  draw();
}

const SMOOTH = 8;                       // ทำเส้นให้โค้ง โดยเฉลี่ยกับจุดข้างๆ ข้างละกี่วินาที (0 = เส้นตามจริง)

function smooth_points(points) {        // เฉลี่ยกับจุดข้างๆ จุดที่อยู่ใกล้มีน้ำหนักมากกว่า
  return points.map((p, i) => {
    let sum = 0, weight = 0;
    for (const near of points.slice(Math.max(0, i - SMOOTH), i + SMOOTH + 1)) {
      const far = Math.abs(near[0] - p[0]);
      if (far > SMOOTH) continue;
      const w = 1 + Math.cos(Math.PI * far / (SMOOTH + 1));
      sum += near[1] * w;
      weight += w;
    }
    return [p[0], sum / weight];
  });
}

function split_points(points) {         // ช่วงที่ไม่ได้วัดเกิน 5 วินาที ให้เว้นว่าง ไม่ลากเส้นข้าม
  const parts = [];
  points.forEach((p, i) => {
    if (i == 0 || p[0] - points[i - 1][0] > 5) parts.push([]);
    parts.at(-1).push(p);
  });
  return parts;
}

function draw() {
  const W = $("graph").clientWidth, H = $("graph").clientHeight, left = 26, right = W - 6, top = 18, bottom = H - 22;
  if (W == 0 || state.graph.length == 0) return;    // หน้านี้ซ่อนอยู่ ไม่ต้องวาด
  const points = state.graph, end = points.at(-1)[0], start = end - state.minutes * 60;
  const high = Math.max(state.limit * 1.15, ...points.map(p => p[1] * 1.1));
  const x = t => left + (t - start) / (end - start) * (right - left);
  const y = w => bottom - w / high * (bottom - top);
  const clock = t => new Date(t * 1000).toLocaleTimeString("th-TH", { hour12: false });

  let svg = "";
  for (let w = 0; w <= high; w += 5)
    svg += `<line x1="${left}" x2="${right}" y1="${y(w)}" y2="${y(w)}" stroke="var(--line)"/><text x="${left - 6}" y="${y(w) + 4}" text-anchor="end">${w}</text>`;
  svg += `<line x1="${left}" x2="${right}" y1="${y(state.limit)}" y2="${y(state.limit)}" stroke="var(--bad)" stroke-dasharray="5 4"/>`;
  if (mouse == null) svg += `<text x="${left + 4}" y="${y(state.limit) - 5}">เกิน ${state.limit} วัตต์ บอร์ดตัดไฟ</text>`;
  svg += `<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#f08a2b" stop-opacity=".32"/><stop offset="1" stop-color="#f08a2b" stop-opacity=".02"/></linearGradient></defs>`;
  for (const part of split_points(points)) {
    const line = smooth_points(part).map(p => x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1)).join("L");
    svg += `<path d="M${x(part[0][0])} ${bottom}L${line}L${x(part.at(-1)[0])} ${bottom}Z" fill="url(#fade)"/><path d="M${line}" fill="none" stroke="var(--amber)" stroke-width="2.500" stroke-linejoin="round" stroke-linecap="round"/>`;
  }
  for (const p of points.filter(p => p[1] > state.limit))       // จุดที่เกินลิมิตต้องเห็นเสมอ ห้ามหายไปกับการเฉลี่ย
    svg += `<path d="M${x(p[0])} ${bottom}V${y(p[1])}" stroke="var(--bad)" stroke-width="1.500"/><circle cx="${x(p[0])}" cy="${y(p[1])}" r="4" fill="var(--bad)"/>`;
  svg += `<text x="${left}" y="${H - 4}">${clock(start)}</text><text x="${right}" y="${H - 4}" text-anchor="end">${clock(end)}</text>`;

  if (mouse != null) {                              // แตะหรือชี้ตรงไหน บอกค่าตรงนั้น
    const p = points.reduce((a, b) => Math.abs(x(b[0]) - mouse) < Math.abs(x(a[0]) - mouse) ? b : a);
    const px = x(p[0]), side = px > W / 2 ? "end" : "start", gap = px > W / 2 ? -8 : 8;
    svg += `<line x1="${px}" x2="${px}" y1="${top}" y2="${bottom}" stroke="var(--gray)"/><circle cx="${px}" cy="${y(p[1])}" r="4" fill="var(--amber)" stroke="var(--page)" stroke-width="2"/>`;
    svg += `<text x="${px + gap}" y="${top - 5}" text-anchor="${side}" style="fill:var(--ink);font-weight:600">${p[1].toFixed(2)} วัตต์ เวลา ${clock(p[0])}</text>`;
  }
  $("graph").innerHTML = svg;
}
$("graph").onpointermove = $("graph").onpointerdown = e => { mouse = e.clientX - $("graph").getBoundingClientRect().left; if (state) draw(); };
$("graph").onpointerleave = () => { mouse = null; if (state) draw(); };
window.onresize = () => { if (state) draw(); };

// ---------- ขอข้อมูลใหม่ทุก 1 วินาที ----------
async function update() {
  if (document.hidden) return;                      // สลับไปแอปอื่นอยู่ ไม่ต้องเปลืองเน็ต
  try {
    const answer = await fetch(SERVER + "/state");
    if (!answer.ok) throw 0;
    state = await answer.json();
  } catch {
    $("status").textContent = "ขาดการติดต่อ";
    tell("ติดต่อโปรแกรมหลักไม่ได้ ตัวเลขที่เห็นเป็นค่าเก่า");
    return;
  }
  show_chat();
  show_power();
  show_plugs();
  show_use();
  if (!plug_asked && state.plugs.every(p => p.name == "")) open_plugs();      // เปิดครั้งแรก ให้กรอกก่อน
  plug_asked = true;
}
update();
setInterval(update, 1000);
document.onvisibilitychange = update;
