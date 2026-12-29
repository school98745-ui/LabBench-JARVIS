// ภาพโต๊ะแล็บด้านบน วาดตามสถานะจริงของปลั๊ก
// เปิดอยู่ = หัวปลั๊กเสียบ ของทำงาน    ปิดอยู่ = หัวปลั๊กเลื่อนลงมาวางหน้ารู    ปลั๊กว่าง = ไม่มีของตั้งอยู่
// ส่วนที่อยู่ในกลุ่ม class="live" จะค่อยๆ ปรากฏตอนเปิด และค่อยๆ หายตอนปิด (เวลาอยู่ใน style.css)
const TABLE = 752;                      // ความสูงที่ของวางบนโต๊ะ
const PLACE = [1110, 2090];             // ของปลั๊ก A อยู่ซ้าย ของปลั๊ก B อยู่ขวา
const MELT = [1312, 1820];              // จุดที่สายละลายตอนไฟเกิน
const SOCKET = [1356, 1506];            // ตำแหน่งรูปลั๊ก A และ B

const COLORS = `<defs>
<linearGradient id="wall" x2="0" y2="1"><stop stop-color="#07151a"/><stop offset=".7" stop-color="#14343d"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#ffb45c" stop-opacity=".75"/><stop offset=".5" stop-color="#f08a2b" stop-opacity=".32"/><stop offset="1" stop-color="#f08a2b" stop-opacity="0"/></radialGradient>
<linearGradient id="wood"><stop stop-color="#3b2516"/><stop offset=".66" stop-color="#c98549"/><stop offset="1" stop-color="#6d4325"/></linearGradient>
<linearGradient id="white" x2="0" y2="1"><stop stop-color="#fffaf2"/><stop offset="1" stop-color="#d2c8b9"/></linearGradient>
<linearGradient id="black" x2="0" y2="1"><stop stop-color="#465054"/><stop offset="1" stop-color="#171d1f"/></linearGradient>
<linearGradient id="teal" x2="1" y2="1"><stop stop-color="#4bb5aa"/><stop offset="1" stop-color="#1b5a57"/></linearGradient>
<linearGradient id="steel" x2="0" y2="1"><stop stop-color="#eef2f2"/><stop offset="1" stop-color="#667275"/></linearGradient>
<linearGradient id="light" x2="0" y2="1"><stop stop-color="#ffe7b0" stop-opacity=".8"/><stop offset="1" stop-color="#ffe7b0" stop-opacity="0"/></linearGradient>
<pattern id="hole" width="44" height="44" patternUnits="userSpaceOnUse"><circle cx="30" cy="16" r="4" fill="#041014"/></pattern>
<filter id="blur" x="-3" y="-3" width="7" height="7"><feGaussianBlur stdDeviation="9"/></filter>
</defs>`;

const lamp_dot = (x, y, r, color) => `<circle cx="${x}" cy="${y}" r="${r * 2}" fill="${color}" filter="url(#blur)"/><circle cx="${x}" cy="${y}" r="${r}" fill="${color}"/>`;
const light = (x, y, r, color) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#8d8a83"/><g class="live">${lamp_dot(x, y, r, color)}</g>`;
const shadow = (x, w) => `<ellipse cx="${x}" cy="${TABLE + 3}" rx="${w}" ry="9" fill="#1a0d05" opacity=".5"/>`;

const BACK = `<rect y="-200" width="2400" height="1300" fill="url(#wall)"/><rect y="-200" width="2400" height="940" fill="url(#hole)" opacity=".4"/>
<ellipse cx="1600" cy="600" rx="900" ry="480" fill="url(#glow)"/>
<rect y="734" width="2400" height="78" fill="url(#wood)"/><rect y="812" width="2400" height="300" fill="#24160d"/><rect y="808" width="2400" height="6" fill="#efb27a" opacity=".45"/>`;

// ปลั๊กพ่วง รีเลย์ และ ESP32
const BOARD = `${shadow(1430, 180)}${shadow(1714, 105)}
<path d="M1590 668C1606 668 1606 650 1630 650M1590 684C1608 684 1608 672 1630 672M1590 700C1606 700 1608 694 1630 694" stroke="#c8372d" stroke-width="5" fill="none"/>
<rect x="1626" y="618" width="176" height="134" rx="12" fill="#12614c"/><rect x="1629" y="621" width="170" height="128" rx="10" fill="none" stroke="#5fc3a2" stroke-width="2" opacity=".6"/>
<path d="M1640 736h148" stroke="#e8c15a" stroke-width="14" stroke-dasharray="6 6"/>
<rect x="1742" y="634" width="48" height="66" rx="5" fill="url(#steel)"/><path d="M1748 642h36v8h-36v8h36" stroke="#333c3e" stroke-width="3" fill="none"/>
<path d="M1746 592a30 30 0 0 1 40 0M1732 574a52 52 0 0 1 68 0" stroke="#fff2dc" stroke-width="6" fill="none" stroke-linecap="round"/><circle cx="1766" cy="606" r="6" fill="#fff2dc"/>
<path d="M1300 752C1240 790 1310 806 1292 840" stroke="#e9e0d2" stroke-width="13" fill="none" stroke-linecap="round"/>
<rect x="1272" y="600" width="318" height="152" rx="34" fill="url(#white)"/><rect x="1276" y="604" width="310" height="144" rx="31" fill="none" stroke="#fff" stroke-width="3" opacity=".7"/>`;

function socket(x, letter) {        // รูปลั๊ก 1 รู มีไฟบอกสถานะ และรีเลย์ของมัน
  const relay = letter == "A" ? 1640 : 1690;
  return `<circle cx="${x}" cy="672" r="50" fill="#e8dfd1" stroke="#b3a895" stroke-width="3"/>
    <path d="M${x - 14} 660v24M${x + 14} 660v24" stroke="#4a443b" stroke-width="7" stroke-linecap="round"/>
    <text x="${x - 60}" y="638" text-anchor="middle" font-weight="700" font-size="32" fill="#9a4c06">${letter}</text>
    ${light(x + 56, 628, 7, "#4dffa0")}<g class="bad">${lamp_dot(x + 56, 628, 7, "#ff4b3a")}</g>
    <rect x="${relay}" y="636" width="42" height="58" rx="5" fill="#2b6fc4"/><path d="M${relay + 5} 641h32" stroke="#9cc6f5" stroke-width="5" stroke-linecap="round"/>${light(relay + 21, 708, 5, "#4dffa0")}`;
}

// สายไฟ: ช่วงต้นอยู่กับที่ ช่วงปลาย 4 ตัวเลขเลื่อนตามหัวปลั๊ก  in = เสียบอยู่  out = เลื่อนลงมาแล้ว
const CABLE = [
  { color: "#4bb5aa", start: "M1188 744C1230 744 1225 794 1275 790S1325 750 1290 756S1290 806 1340 794S", in: [1376, 730, 1356, 690], out: [1352, 816, 1356, 796] },
  { color: "#f08a2b", start: "M2012 744C1950 744 1960 800 1900 794S1862 756 1898 760S1890 806 1800 794S", in: [1530, 830, 1506, 690], out: [1512, 822, 1506, 796] },
];
const DROP = 104;                       // หัวปลั๊กเลื่อนลงมาไกลแค่ไหน

function cable(i) {
  const c = CABLE[i], x = SOCKET[i];
  return `<path class="wire" stroke="#0a0f11" stroke-width="15" fill="none" stroke-linecap="round" opacity=".45" transform="translate(0 4)"/>
    <path class="wire" stroke="${c.color}" stroke-width="11" fill="none" stroke-linecap="round"/>
    <path class="wire" stroke="#fff" stroke-width="2.500" fill="none" opacity=".45" transform="translate(0 -2)"/>
    <g class="plug_head"><path class="pin" d="M${x - 13} 650v-22M${x + 13} 650v-22" stroke="#d9dfdf" stroke-width="7" stroke-linecap="round"/>
    <rect x="${x - 30}" y="646" width="60" height="52" rx="16" fill="${c.color}"/><path d="M${x - 14} 660h28" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".6"/></g>`;
}

function move_plug(i, amount) {         // amount 0 = หลุดลงมา  1 = เสียบสุด
  const c = CABLE[i], item = document.querySelector("#scene .item" + i);
  const end = c.out.map((n, k) => (n + (c.in[k] - n) * amount).toFixed(1));
  item.querySelectorAll(".wire").forEach(w => w.setAttribute("d", c.start + end.join(" ")));
  item.querySelector(".plug_head").setAttribute("transform", `translate(0 ${((1 - amount) * DROP).toFixed(1)})`);
  item.querySelector(".pin").setAttribute("opacity", Math.min(1, (1 - amount) * 4));
}

// ---------- ของที่เสียบ วาดจากจุดกลางของฐาน (0, 0) ----------
function turn(count, shape) {           // วาดชิ้นเดิมหมุนรอบจุดกลาง
  return Array.from({ length: count }, (_, k) => `<g transform="rotate(${k * 360 / count})">${shape}</g>`).join("");
}

const ITEMS = {
  hot: `<path d="M-36 0q0-26 36-26h36q36 0 36 26z" fill="url(#black)"/><path d="M-14-22l8-66q14-14 34 0l10 66z" fill="none" stroke="#9aa5a8" stroke-width="7"/>
    <g transform="translate(-20 -28) rotate(-50)"><path d="M0 0l38-6v12z" fill="#aab3b5"/><g class="live"><circle cx="4" r="20" fill="#ff7a1c" filter="url(#blur)"/><path d="M0 0l38-6v12z" fill="#ffcf8a"/></g><rect x="36" y="-7" width="64" height="14" rx="4" fill="url(#steel)"/><rect x="98" y="-16" width="20" height="32" rx="6" fill="#252c2f"/><rect x="116" y="-14" width="96" height="28" rx="14" fill="#f08a2b"/><path d="M130-6h66" stroke="#ffd09a" stroke-width="6" stroke-linecap="round"/></g>`,
  fan: `<g transform="scale(.88)"><path d="M-11-124h22l6 124h-34z" fill="url(#black)"/><path d="M-82 0q0-30 82-30t82 30z" fill="url(#black)"/>
    <g transform="translate(0 -184)"><circle r="118" fill="#0b1c21" opacity=".55"/><g class="spin">${turn(4, '<path d="M0-16c-18-40-6-88 34-92 36-2 50 34 26 62-16 18-38 28-60 30z" fill="url(#teal)"/>')}</g>
    ${turn(24, '<path d="M0 24V116" stroke="#dfe5e3" stroke-width="2" opacity=".4"/>')}<circle r="70" fill="none" stroke="#dfe5e3" stroke-width="3" opacity=".5"/><circle r="118" fill="none" stroke="#eef2ef" stroke-width="9"/><circle r="25" fill="url(#white)"/><circle r="8" fill="#f08a2b"/></g></g>`,
  lamp: `<path class="live" d="M-84-176L-170 0H60L-10-206z" fill="url(#light)"/><path d="M-62 0q0-24 62-24t62 24z" fill="url(#black)"/><path d="M0-20L46-130L-20-226" stroke="url(#steel)" stroke-width="12" fill="none" stroke-linejoin="round" stroke-linecap="round"/><circle cx="46" cy="-130" r="11" fill="#f08a2b"/>
    <path d="M-14-250l28 38-26 14-76 26q-20-60 74-78z" fill="url(#teal)"/><path d="M-84-172l74-32" stroke="#8d8a83" stroke-width="13" stroke-linecap="round"/><path class="live" d="M-84-172l74-32" stroke="#fff3cf" stroke-width="13" stroke-linecap="round"/>`,
  pump: `<path d="M-70-120h140l-12 120h-116z" fill="#bfe3ea" opacity=".35"/><path d="M-66-78h132l-8 78h-116z" fill="#46a9c9" opacity=".75"/><path d="M-70-120l12 120h116l12-120" fill="none" stroke="#e8f6f8" stroke-width="6" stroke-linejoin="round"/>
    <rect x="-34" y="-46" width="62" height="40" rx="12" fill="url(#black)"/><path d="M0-46v-128q0-26 30-26t30 26v18" stroke="#e8f6f8" stroke-width="10" fill="none" stroke-linecap="round"/><g class="live"><path class="drip" d="M60-140v50" stroke="#7fd4ee" stroke-width="9" stroke-linecap="round" stroke-dasharray="12 14"/></g>`,
  usb: `<path d="M-52 0q0-18 52-18t52 18z" fill="url(#black)"/><g transform="rotate(6)"><rect x="-54" y="-206" width="108" height="194" rx="18" fill="url(#black)"/><rect x="-45" y="-194" width="90" height="170" rx="10" fill="#10181b"/><rect class="live" x="-45" y="-194" width="90" height="170" rx="10" fill="#1d5560"/>
    <rect x="-24" y="-140" width="44" height="64" rx="9" fill="none" stroke="#dfe5e3" stroke-width="5"/><path d="M-9-148h14" stroke="#dfe5e3" stroke-width="7" stroke-linecap="round"/><rect class="live" x="-16" y="-112" width="28" height="28" rx="4" fill="#4dffa0"/></g>`,
  screen: `<path d="M-52 0q0-16 52-16t52 16z" fill="url(#black)"/><path d="M-12-60h24v50h-24z" fill="url(#steel)"/><rect x="-128" y="-206" width="256" height="152" rx="16" fill="url(#black)"/><rect x="-116" y="-194" width="232" height="128" rx="8" fill="#10181b"/>
    <g class="live"><rect x="-116" y="-194" width="232" height="128" rx="8" fill="#1d5560"/><path d="M-98-100C-70-100-66-160-36-160S0-104 28-110 60-172 98-150" stroke="#ffb45c" stroke-width="7" fill="none" stroke-linecap="round"/></g>`,
  other: `<rect x="-78" y="-112" width="156" height="112" rx="26" fill="url(#white)"/><rect x="-60" y="-94" width="120" height="50" rx="14" fill="#14343d"/>${light(-26, -69, 8, "#ffd08a")}${light(26, -69, 8, "#ffd08a")}<path d="M-20-24q20 14 40 0" stroke="#9a4c06" stroke-width="6" fill="none" stroke-linecap="round"/>`,
};
const KIND = [[/บัดกรี|หัวแร้ง|ฮีต|ฮีท|เตา|ความร้อน|ปืนกาว|กาวร้อน/, "hot"], [/พัดลม|fan/i, "fan"], [/ชาร์จ|แบต|usb|มือถือ|โทรศัพท์/i, "usb"],
  [/ปั๊ม|น้ำ|pump/i, "pump"], [/ไฟ|โคม|หลอด|led|lamp|light/i, "lamp"], [/จอ|มอนิเตอร์|ทีวี|screen|monitor|tv/i, "screen"], [/./, "other"]];

// ---------- ภาพตอนเกิดเหตุ ----------
function smoke(x, y, count, size) {     // ควันลอยขึ้น
  return Array.from({ length: count }, (_, k) =>
    `<circle class="smoke" style="animation-delay:${-k * 3.2 / count}s" cx="${x + (k % 3 - 1) * size * .5}" cy="${y - k * 16}" r="${size + k * 3}" fill="#eef1f0" opacity=".5" filter="url(#blur)"/>`).join("");
}

function melted(i) {                    // สายไหม้ดำ ละลายหยดลงบนโต๊ะ
  const x = MELT[i];
  return `<ellipse cx="${x}" cy="796" rx="62" ry="13" fill="#1a100b"/><path d="M${x - 58} 790q14-22 34-10t30-6 28 6 26 12q-6 14-30 12t-44 2-44-16z" fill="#33201a"/>
    <ellipse cx="${x}" cy="788" rx="26" ry="7" fill="#ff6a1c" filter="url(#blur)"/><path d="M${x - 22} 788q22-10 44 0" stroke="#ff9d3c" stroke-width="5" fill="none" stroke-linecap="round"/>
    <path d="M${x - 34} 800v12M${x + 26} 802v16" stroke="#33201a" stroke-width="11" stroke-linecap="round"/>` + smoke(x, 772, 6, 20);
}

function incident(plugs, event) {       // ควัน สายละลาย หรือประกายไฟ ตามเหตุที่เกิด
  let svg = "";
  if (event.kind == "leak") svg += '<path class="flash" d="M1690 600l-16 30h22l-14 32" stroke="#ffe27a" stroke-width="8" fill="none" stroke-linejoin="round" stroke-linecap="round"/>';
  plugs.forEach((d, i) => {
    if (!event.plugs.includes(d.plug)) return;
    if (event.kind == "over") svg += melted(i) + smoke(PLACE[i], 600, 9, 36);
    if (event.kind == "too_much") svg += smoke(PLACE[i], 590, 3, 15) + smoke(MELT[i], 772, 2, 9);
  });
  return svg;
}

// ---------- การเคลื่อนไหว ----------
// plug = หัวปลั๊กเสียบแค่ไหน  speed = พัดลมหมุนเร็วแค่ไหน  (0 ถึง 1)  want_ = ค่าที่กำลังขยับไปหา
const move = [0, 1].map(() => ({ plug: 0, want_plug: 0, speed: 0, want_speed: 0, angle: 0 }));
const still = matchMedia("(prefers-reduced-motion: reduce)");       // เครื่องที่ตั้งไว้ว่าไม่เอาภาพเคลื่อนไหว
let names = "", happened = "", last_time = 0, running = false;

function step(time) {
  const sec = Math.min((time - last_time) / 1000, .05);
  let busy = false;
  last_time = time;
  move.forEach((m, i) => {
    const item = document.querySelector("#scene .item" + i);
    if (!item) return;
    if (m.plug != m.want_plug) {        // ค่อยๆ เลื่อน ใกล้ถึงแล้วช้าลง
      m.plug += (m.want_plug - m.plug) * (still.matches ? 1 : Math.min(1, sec * 5));
      if (Math.abs(m.want_plug - m.plug) < .003) m.plug = m.want_plug;
      move_plug(i, m.plug);
      busy = true;
    }
    if (m.want_speed == 0 || m.plug > .9) m.speed += (m.want_speed - m.speed) * Math.min(1, sec * 1.3);     // เสียบถึงก่อน แล้วค่อยเริ่มหมุน
    const fan = item.querySelector(".spin");
    if (fan && !still.matches && (m.want_speed > 0 || m.speed > .01)) {
      m.angle = (m.angle + m.speed * 420 * sec) % 360;
      fan.setAttribute("transform", `rotate(${m.angle.toFixed(1)})`);
      busy = true;
    }
  });
  running = busy;
  if (busy) requestAnimationFrame(step);
}

function draw_scene(plugs, event) {
  const scene = document.getElementById("scene");
  plugs = plugs.slice(0, 2);
  const fresh = names != JSON.stringify(plugs.map(d => d.name));
  if (fresh) {                          // เปลี่ยนของที่เสียบ วาดใหม่ทั้งภาพ
    names = JSON.stringify(plugs.map(d => d.name));
    scene.innerHTML = COLORS + BACK + BOARD + plugs.map((d, i) => `<g class="slot${i}">${socket(SOCKET[i], d.plug)}</g>`).join("")
      + '<path id="mouth" stroke="#9a4c06" stroke-width="6" fill="none" stroke-linecap="round"/>'
      + plugs.map((d, i) => d.name ? `<g class="slot${i} item${i}">${shadow(PLACE[i], 105)}${cable(i)}<g transform="translate(${PLACE[i]} ${TABLE})">${ITEMS[KIND.find(k => k[0].test(d.name))[1]]}</g></g>` : "").join("")
      + '<g id="incident"></g>';
    happened = "";
  }
  const now = JSON.stringify(event && [event.kind, event.plugs]);
  if (now != happened) {
    happened = now;
    document.getElementById("incident").innerHTML = event ? incident(plugs, event) : "";
    document.getElementById("mouth").setAttribute("d", event ? "M1417 726q14-14 28 0" : "M1417 716q14 14 28 0");
  }
  plugs.forEach((d, i) => {
    const hurt = event && event.plugs.includes(d.plug), m = move[i];
    scene.querySelectorAll(".slot" + i).forEach(g => {
      g.classList.toggle("on", !!d.on);
      g.classList.toggle("hurt", !!hurt || !!event && event.kind == "emergency");
    });
    if (!d.name) return;
    m.want_plug = d.on || (hurt && event.kind == "over") ? 1 : 0;       // ไฟเกินแล้วบอร์ดตัด หัวปลั๊กยังเสียบคาอยู่
    if (hurt && event.kind == "too_little") m.want_plug = .5;           // สายอาจหลุด
    m.want_speed = d.on ? 1 : 0;
    if (fresh) {                        // เพิ่งเปิดหน้าเว็บ ไม่ต้องเล่นภาพตอนเสียบ
      m.plug = m.want_plug;
      m.speed = m.want_speed;
      move_plug(i, m.plug);
    }
  });
  if (!running) {
    running = true;
    last_time = performance.now();
    requestAnimationFrame(step);
  }
}
