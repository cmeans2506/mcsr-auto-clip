"use strict";
const $ = selector => document.querySelector(selector);
const pages = ["home", "launch", "system", "time", "pb", "uploads", "logs"];
const icons = ["M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  "M5 3v18l15-9Z", "M4 6h16M4 12h16M4 18h16M8 4v4M16 10v4M9 16v4",
  "M12 7v5l4 2M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0",
  "M6 3h12v6a6 6 0 1 1-12 0ZM6 5H2q0 6 4 6M18 5h4q0 6-4 6M12 15v5m-5 1h10",
  "M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6", "M3 4h18v16H3ZM7 9l3 3-3 3m6 0h4"
];
const labels = {
  home: "Overview|首页",
  launch: "Launch settings|启动设置",
  system: "System settings|系统设置",
  time: "Time limits|时间设置",
  pb: "Personal bests|PB 记录",
  uploads: "Uploads|投稿历史",
  logs: "Live logs|运行日志",
  running: "Running|运行中",
  stopped: "Stopped|未启动",
  starting: "Starting|正在启动",
  stopping: "Stopping|正在停止",
  error: "Service error|服务异常",
  start: "Start clipping|启动自动剪辑",
  stop: "Stop clipping|停止自动剪辑",
  ranked_job: "Ranked matches|Ranked 比赛",
  draftout_job: "Draftout matches|Draftout 比赛",
  extra_seconds_draftout: "Draftout padding per side (s)|Draftout 首尾各加（秒）",
  competitive: "Competitive|排位模式",
  quick_play: "Quick play|快速游戏",
  lobby: "Lobby|自定义房间",
  rsg_job: "Random seed runs|RSG 速通",
  use_death_clip: "Death clips|死亡剪辑",
  clean_raw_file: "Delete raw replay after clipping|剪辑后删除原始回放",
  host: "OBS host|OBS 地址",
  port: "OBS port|OBS 端口",
  password: "OBS password|OBS 密码",
  auto_start: "Start clipping on launch|启动软件时自动剪辑",
  open_web_on_start: "Open dashboard on launch|启动软件时打开管理页面",
  use_upload: "Auto upload|自动投稿",
  use_cover: "Generate covers|自动生成封面",
  use_description: "Generate description|自动生成简介",
  use_rsg_pb: "Track RSG personal bests|记录 RSG PB",
  extra_seconds_ranked: "Ranked & death padding per side (s)|Ranked 和死亡剪辑首尾各加（秒）",
  extra_seconds_rsg: "RSG padding per side (negative trims, s)|RSG 首尾各加（秒，负数为裁剪）",
  wait_for_datapack: "Command delay (s)|等待指令时间（秒）",
  death_clip_duration: "Death clip duration (s)|死亡剪辑时长（秒）",
  death_clip_ahead_seconds: "Death clip offset (s)|死亡剪辑提前时间（秒）",
  notification_enabled: "Windows notifications|Windows 消息通知",
  notify_upload_success: "Upload complete|投稿成功",
  notify_upload_failed: "Upload failed|投稿失败",
  notify_clip_success: "Clip complete|剪辑成功",
  notify_clip_failed: "Clip failed|剪辑失败",
  notify_new_pb: "New personal best|新的个人最佳成绩",
  notify_obs_disconnected: "OBS disconnected|OBS 意外断开",
  CASUAL_MATCH: "Casual|休闲模式",
  RANKED_MATCH: "Ranked|排位模式",
  PRIVATE_ROOM_MATCH: "Private room|私人房间",
  EVNET_MODE_MATCH: "Event|活动模式",
  BURIED_TREASURE: "Buried treasure|埋藏的宝藏",
  SHIPWRECK: "Shipwreck|沉船",
  VILLAGE: "Village|村庄",
  DESERT_TEMPLE: "Desert temple|沙漠神殿",
  RUINED_PORTAL: "Ruined portal|废弃传送门",
  BRIDGE: "Bridge|桥",
  STABLES: "Stables|棚",
  HOUSING: "Housing|居住区",
  TREASURE: "Treasure|藏宝室",
  "rsg.enter_nether": "Nether|进入下界",
  "rsg.enter_bastion": "Bastion|进入堡垒遗迹",
  "rsg.enter_fortress": "Fortress|进入要塞",
  "rsg.first_portal": "First portal|盲传",
  "rsg.second_portal": "Second portal|第二次传送",
  "rsg.enter_stronghold": "Stronghold|进入末地要塞",
  "rsg.enter_end": "End|进入末地",
  "rsg.credits": "Finish|完赛",
  clip_setting: "Clip|剪辑条件",
  upload_setting: "Upload|投稿条件"
};
let cfg = {},
  state = {},
  pb = {},
  uploads = [],
  logs = [],
  ranges = {},
  connected = false,
  quit = false;
let tab = "home",
  mode = "clip_setting",
  match = "RANKED_MATCH",
  queue = "competitive",
  pause = false,
  seen = 0;
const pending = new Map();
let writes = Promise.resolve(),
  saving = 0;
const zh = () => cfg.lang === "zh_CN";
const t = (en, cn) => zh() ? cn : en;
const L = k => (labels[k] || k).split("|")[zh() ? 1 : 0] || k;
const esc = s => String(s ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;");
const pad = (v, n = 2) => String(v).padStart(n, "0");
const section = (title, html) => '<section><h2>' + esc(title) + '</h2>' + html + '</section>';
const row = (label, html) => '<div class="row"><span>' + esc(label) + '</span>' + html + '</div>';
const button = (action, label, attr = "") => '<button data-action="' + action + '" ' + attr + '>' + esc(label) +
  '</button>';
const select = (id, values, value) => '<select id="' + id + '">' + values.map(k => '<option value="' + esc(k) +
  '" ' + (k === value ? "selected" : "") + '>' + esc(L(k)) + '</option>').join("") + '</select>';
const blocked = () => !["stopped", "error"].includes(state.phase) || !!state.tasks?.length;
const locked = new Set(["name", "host", "port", "password", "ranked_job", "draftout_job", "rsg_job", "use_death_clip",
  "clean_raw_file", "use_upload"
]);

function message(s = "") {
  $("#alert").textContent = s
}

function saved(s) {
  $("#saved").textContent = s
}

function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  localStorage.setItem("dark", dark ? "1" : "0")
}
setTheme(localStorage.getItem("dark") === "1");
$("#theme").onclick = () => setTheme(!document.documentElement.classList.contains("dark"));
$("#lang").onclick = () => patch({
  lang: zh() ? "en" : "zh_CN"
});

function net() {
  const el = $("#network");
  el.className = connected ? "ok" : "";
  el.textContent = connected ? t("Connected", "后端已连接") : quit ? t("App closed", "软件已退出") : t("Disconnected",
    "连接中断");
  $("#page").inert = !connected;
  $("#lang").disabled = !connected;
  showLogin();
}
async function request(route, body = {}, method = "POST") {
  if (!connected) throw Error(t("Offline", "后端未连接"));
  const res = await fetch("/api/" + route, {
    method,
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw Error(data.error === "Invalid value" ? t("Invalid input", "输入不合法") : data.error || res.statusText);
  }
}

function save(route, body, method = "PATCH") {
  saving++;
  saved(t("Saving…", "保存中…"));
  writes = writes.then(() => request(route, body, method)).then(() => {
    message();
    saved(t("Saved", "已保存"));
  }).catch(e => {
    message(e.message);
    saved(t("Save failed", "保存失败"));
    render()
  }).finally(() => saving--);
  return writes;
}
const patch = body => save("config", body);

function delayed(key, fn) {
  clearTimeout(pending.get(key)?.timer);
  const run = () => {
    pending.delete(key);
    fn()
  };
  pending.set(key, {
    timer: setTimeout(run, 500),
    run
  });
  saved(t("Editing", "编辑中"));
}

function flush() {
  for (const entry of [...pending.values()]) {
    clearTimeout(entry.timer);
    entry.run()
  }
}
window.addEventListener("beforeunload", e => {
  if (pending.size || saving) {
    flush();
    e.preventDefault();
    e.returnValue = ""
  }
});

function fields(keys) {
  return keys.map(k => {
    const v = k === "name" ? cfg.player.name : cfg[k],
      l = k === "name" ? t("Minecraft name", "玩家名称") : L(k);
    const attr = ' aria-label="' + esc(l) + '" data-key="' + k + '" ' + (locked.has(k) && blocked() ?
      "disabled" : "");
    if (typeof v === "boolean") return row(l, '<input type="checkbox" ' + attr + (v ? " checked" : "") +
      '>');
    const bounds = ranges[k];
    const rules = bounds ? 'type="number" required min="' + bounds[0] + '" max="' + bounds[1] + '"' :
      k === "password" ? 'type="password" autocomplete="new-password" placeholder="' + (cfg.password_set ?
        "********" : "") + '"' :
      k === "name" ? 'required pattern="[A-Za-z0-9_]{1,16}" maxlength="16"' : 'required maxlength="253"';
    return row(l, '<input ' + attr + ' ' + rules + ' value="' + esc(v) + '">');
  }).join("");
}

function directory() {
  return section(t("Video folder", "视频保存目录"), '<p class="path">' + esc(cfg.base_dir) +
    '</p><div class="action">' +
    button("choose", t("Choose folder", "选择目录"), blocked() ? "disabled" : "") + button("open", t(
      "Open folder", "打开目录")) + '</div>');
}

function overview() {
  const on = state.connected;
  const badge = (ok, text) => '<span class="badge ' + (ok ? "" : "off") + '">' + text + '</span>';
  const stat = (label, id) => '<div class="stat"><small>' + label + '</small><strong id="' + id +
    '"></strong></div>';
  return '<div class="hero"><small>MCSR AUTO CLIP / ' + t("SESSION", "本次运行") + '</small><h2>' + L(state.phase) +
    '</h2><p id="task"></p>' +
    button(on ? "stop" : "start", L(on ? "stop" : "start"), 'class="primary" ' + (["starting", "stopping"]
      .includes(state.phase) ? "disabled" : "")) +
    '</div><div class="stats">' + stat(t("Uptime", "运行时间"), "uptime") + stat(t("Clips", "剪辑完成"), "clips") +
    stat(t("Uploaded", "投稿成功"), "sent") +
    '</div>' + section(t("Services", "服务状态"), row("OBS WebSocket", badge(on, on ? t("Connected", "已连接") : t(
      "Disconnected", "未连接"))) + ["ranked_job", "draftout_job", "rsg_job", "use_death_clip"].map(k => row(L(k), badge(on &&
      cfg[k], !cfg[k] ? t("Disabled", "已禁用") : on ? t("Listening", "监听中") : t("Idle", "等待启动")))).join("")) +
    directory();
}

function updateHome() {
  if (!$("#uptime")) return;
  const s = state.uptime + Math.floor((Date.now() - seen) / 1000);
  $("#uptime").textContent = [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(x => pad(x)).join(":");
  $("#clips").textContent = state.counts.clip;
  $("#sent").textContent = state.counts.upload;
  $("#task").textContent = state.tasks.length ? state.tasks.map(k => ({
    service: L(state.phase),
    login: t("Signing in to Bilibili", "正在登录哔哩哔哩"),
    upload: t("Uploading", "正在投稿"),
    pb: t("Updating PB", "正在更新 PB"),
    ranked: "Ranked",
    draftout: "Draftout",
    rsg: "RSG"
  })[k] || k).join(" / ") : state.connected ? t("Waiting for a run", "等待下一场比赛") : t("No active tasks",
    "暂无进行中的任务");
}
setInterval(updateHome, 1000);
const reset = () => button("reset", t("Restore defaults", "恢复默认设置"));

function loginRow() {
  return row(t("Bilibili account", "哔哩哔哩账号"),
    button("login", t("Sign in with QR", "扫码登录"), blocked() ? "disabled" : "")) +
    (blocked() ? '<small>' + t("Stop clipping and wait for tasks to finish before switching accounts.",
      "如需切换账号，请停止剪辑并等待任务结束。") + '</small>' : '');
}

const dialog = $("#bili"), qr = $("#bili-code");
let imageUrl, imageId;
function clearQR() {
  if (imageUrl) URL.revokeObjectURL(imageUrl);
  imageUrl = imageId = null;
  qr.hidden = true;
  qr.removeAttribute("src");
}

async function loadQR(id) {
  imageId = id;
  try {
    const res = await fetch("/api/login/qr?generation=" + id, {cache:"no-store"});
    if (!res.ok) throw Error();
    const blob = await res.blob();
    if (imageId !== id || !dialog.open) return;
    imageUrl = URL.createObjectURL(blob);
    qr.src = imageUrl;
    qr.hidden = false;
  } catch {
    if (imageId === id) {
      imageId = null;
      $("#bili-info").textContent = t("Cannot load code. Retrying…", "二维码加载失败，正在重试…");
    }
  }
}

function showLogin() {
  const {phase, generation} = state.login || {};
  const active = ["requesting", "waiting", "cancelling"].includes(phase);
  if (!connected || !active && (!dialog.open || phase === "cancelled" || phase === "idle")) {
    clearQR();
    dialog.close();
    return;
  }
  if (!dialog.open) dialog.showModal();
  const success = phase === "success";
  $("#bili-title").textContent = success ? t("Signed in", "登录成功") :
    active ? t("Sign in with QR", "扫码登录") : t("Sign-in failed", "登录未完成");
  $("#bili-info").textContent = ({
    requesting: t("Requesting a QR code…", "正在获取二维码…"),
    waiting: t("Scan with the Bilibili app and confirm on your phone. Do not share this code.",
      "请使用哔哩哔哩 App 扫码，并在手机上确认登录。请勿分享二维码。"),
    cancelling: t("Cancelling…", "正在取消…"),
    expired: t("QR code expired. Request a new one.", "二维码已过期，请重新获取。"),
    failed: t("The code may have expired or the connection failed. Try again.",
      "二维码可能已失效或网络连接失败，请重新获取。"),
    success: state.phase === "error" ? t("Please start clipping again.", "请重新启动剪辑服务。") :
      t("Login saved for future uploads.", "登录信息已保存，后续投稿将使用此账号。")
  })[phase];
  $("#bili-close").textContent = active ? t("Cancel", "取消登录") : t("Done", "完成");
  $("#bili-close").disabled = phase === "cancelling";
  $("#bili-retry").hidden = active || success;
  $("#bili-retry").disabled = blocked();
  $("#bili-retry").textContent = t("New code", "重新获取");
  if (phase !== "waiting") clearQR();
  else if (generation !== imageId) {
    clearQR();
    loadQR(generation);
  }
}

$("#bili-close").onclick = async () => {
  if (["requesting","waiting","cancelling"].includes(state.login.phase)) {
    try { await request("login/cancel", {generation: state.login.generation}); }
    catch (e) { $("#bili-info").textContent = e.message; }
  } else dialog.close();
};
dialog.oncancel = e => {
  e.preventDefault();
  $("#bili-close").click();
};
$("#bili-retry").onclick = () => request("login").catch(e => $("#bili-info").textContent = e.message);

function settings() {
  return section(t("General", "通用设置"), fields(["auto_start", "open_web_on_start"])) +
    section("OBS WebSocket", fields(["host", "port", "password"]) + (cfg.password_set ? button("clear", t(
      "Clear password", "清除密码"), blocked() ? "disabled" : "") : "")) +
    section(t("Timing", "剪辑参数"), fields(Object.keys(ranges).filter(k => k !== "port"))) +
    section(t("Video & upload", "视频和投稿"), fields(["use_cover", "use_description", "use_upload",
    "use_rsg_pb"]) + loginRow()) +
    section(t("Notifications", "消息通知"), fields(Object.keys(cfg).filter(k => k.startsWith("notif")))) + reset();
}

function clock(key, ms, precise = false) {
  const parts = [Math.floor(ms / 60000), Math.floor(ms / 1000) % 60, ms % 1000];
  return '<div class="clock" data-clock="' + esc(key) + '">' + parts.slice(0, precise ? 3 : 2).map((v, i) =>
    (i === 1 ? ":" : i === 2 ? "." : "") + '<input aria-label="' + esc(L(key)) + ' ' + ["min", "sec", "ms"][
    i] + '" inputmode="numeric" required pattern="[0-9]{1,' + (i === 2 ? 3 : 2) + '}" maxlength="' + (i ===
      2 ? 3 : 2) + '" value="' + pad(v, i === 2 ? 3 : 2) + '">').join("") + '</div>';
}

function draftoutSettings(rules) {
  const rule = rules[queue];
  const toggle = (key, label) => row(label, '<input type="checkbox" data-draft="' + key + '"' +
    (rule[key] ? " checked" : "") + ">");
  return section("Draftout",
    row(t("Match type", "比赛类型"), select("queue", Object.keys(rules), queue)) +
    toggle("enabled", t("Enable this queue", "启用此比赛类型")) +
    toggle("allow_forfeit", t("Include forfeits", "允许投降局（默认仅正常完赛）")) +
    toggle("require_win", t("Require victory", "必须我方获胜")) +
    row(t("Minimum own score", "我方最低得分"), '<input type="number" required min="0" step="1" data-draft="min_score" value="' +
      rule.min_score + '">'));
}

function timing() {
  const data = cfg[mode],
    current = data.ranked[match];

  function options(key, list) {
    return '<div class="pair">' + list.map(v => '<label><input type="checkbox" data-set="' + key + '" value="' +
      v + '" ' + (current[key].includes(v) ? "checked" : "") + '>' + L(v) + '</label>').join("") + '</div>';
  }
  return '<div class="bar">' + select("mode", ["clip_setting", "upload_setting"], mode) + '<small>' + t(
      "Minutes : seconds", "分钟 : 秒") + '</small></div>' +
    section("Ranked", row(t("Match type", "比赛类型"), select("match", Object.keys(data.ranked), match)) + row(t(
        "Maximum time", "最大成绩"), clock("max", current.max_time)) +
      '<p>Seed Type</p>' + options("seed_type", ["BURIED_TREASURE", "SHIPWRECK", "VILLAGE", "DESERT_TEMPLE",
        "RUINED_PORTAL"
      ]) +
      '<p>Bastion Type</p>' + options("bastion_type", ["BRIDGE", "STABLES", "HOUSING", "TREASURE"])) +
    draftoutSettings(data.draftout) +
    section("RSG", Object.entries(data.rsg).map(([k, v]) => row(L(k), clock(k, v))).join("")) + reset();
}

function pbDate(timestamp) {
  if (!timestamp) return "";
  const date = new Date(timestamp * 1000);
  return [date.getFullYear(), pad(date.getMonth() + 1), pad(date.getDate())].join("-");
}

function pbTimestamp(value) {
  return Math.floor(new Date(value + "T00:00:00").getTime() / 1000);
}

function bests() {
  return Object.entries(pb).map(([k, v]) => section(L(k), row(t("Date", "日期"),
      '<input data-pb="time" data-id="' + k +
      '" type="date" required min="1970-01-01" max="9999-12-31" value="' + pbDate(v.time) + '">') +
    row("IGT", clock(k, v.igt, true)) + row("BVID", '<input data-pb="bvid" data-id="' + k +
      '" placeholder="BV..." pattern="BV[A-Za-z0-9]{10}" value="' + esc(v.bvid) + '">'))).join("") + reset();
}

function historyView() {
  return section("Bilibili", loginRow()) + section(L("uploads"), uploads.map(v => '<div class="record"><div>' + esc(v.title) + '<br><small>' +
    esc(v.upload_time) + ' / AV' + esc(v.aid) +
    '</small></div><a target="_blank" rel="noopener noreferrer" href="https://www.bilibili.com/video/' +
    encodeURIComponent(v.bvid) + '">' + esc(v.bvid) + '</a></div>').join("") || t("No uploads yet",
    "暂无投稿记录"));
}

function logView() {
  return '<div class="bar">' + select("level", ["INFO", "WARNING", "ERROR", "CRITICAL"], "") +
    '<select id="module"></select><input id="search" placeholder="' + t("Search logs", "搜索日志") + '">' + button(
      "pause", t("Pause", "暂停")) + button("latest", t("Latest", "回到最新")) +
    '<label><input type="checkbox" id="follow" checked> ' + t("Follow", "自动滚动") +
    '</label></div><div id="logs"></div><small id="count"></small>';
}

function showLogs() {
  const box = $("#logs");
  if (!box || pause) return;
  const mod = $("#module"),
    old = mod.value,
    top = box.scrollTop;
  mod.replaceChildren(new Option(t("All modules", "全部模块"), ""), ...[...new Set(logs.map(v => v.module))].map(
    v => new Option(v, v)));
  mod.value = old;
  const q = $("#search").value.toLowerCase(),
    lvl = $("#level").value;
  const rows = logs.filter(v => (!lvl || v.level === lvl) && (!mod.value || v.module === mod.value) && v.message
    .toLowerCase().includes(q));
  box.replaceChildren(...rows.map(v => {
    const line = document.createElement("div"),
      date = document.createElement("time");
    line.className = v.level;
    date.textContent = v.time + "  ";
    line.append(date, v.level.padEnd(9) + v.module + "  " + v.message);
    return line;
  }));
  box.scrollTop = $("#follow").checked ? box.scrollHeight : top;
  $("#count").textContent = rows.length + " / 1000";
}

function render() {
  if (!cfg.player) return;
  document.documentElement.lang = zh() ? "zh-CN" : "en";
  $("#lang").textContent = zh() ? "English" : "中文";
  $("#version").textContent = state.version;
  $("nav").innerHTML = pages.map((k, i) => '<a class="' + (k === tab ? "active" : "") + '" href="#' + k +
    '"><svg viewBox="0 0 24 24"><path d="' + icons[i] + '"/></svg>' + L(k) + '</a>').join("");
  $("h1").textContent = L(tab);
  net();
  const views = {
    home: overview,
    launch: () => section(t("Player & modes", "玩家和模式"), fields(["name", "ranked_job", "draftout_job", "rsg_job",
      "use_death_clip", "clean_raw_file"
    ])) + directory(),
    system: settings,
    time: timing,
    pb: bests,
    uploads: historyView,
    logs: logView
  };
  $("#page").innerHTML = views[tab]();
  if (tab === "logs") {
    pause = false;
    $("#level").add(new Option(t("All levels", "全部等级"), "", true, true), 0);
    showLogs()
  }
  updateHome();
}

function navigate() {
  flush();
  tab = pages.includes(location.hash.slice(1)) ? location.hash.slice(1) : "home";
  render()
}
window.onhashchange = navigate;
navigate();


$("#page").addEventListener("focusout", ({
  target
}) => {
  if (target.closest(".clock") && target.validity.valid) target.value = pad(Number(target.value), target
    .maxLength);
});

function invalid(input, key) {
  clearTimeout(pending.get(key)?.timer);
  pending.delete(key);
  saved(t("Invalid value", "输入不合法"));
  input.reportValidity();
}
$("#page").oninput = ({
  target: x
}) => {
  if (x.id === "search" || x.id === "level" || x.id === "module" || x.id === "follow") {
    showLogs();
    return
  }
  const k = x.dataset.key;
  if (k) {
    if (x.type === "checkbox") {
      patch({
        [k]: x.checked
      });
      return
    }
    if (k === "host") {
      const host = x.value;
      let valid = host.split(".").every(label => /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$/.test(label));
      if (/^[0-9.]+$/.test(host)) valid = host.split(".").length === 4 && host.split(".").every(n => /^(0|[1-9][0-9]{0,2})$/.test(n) && +n <= 255);
      if (host.includes(":")) {
        try { new URL("http://[" + host + "]/"); valid = /^[a-fA-F0-9:.]+$/.test(host); }
        catch { valid = false; }
      }
      x.setCustomValidity(valid ? "" : t("Invalid host", "地址格式错误"));
    }
    if (!x.checkValidity()) return invalid(x, k);
    const value = x.type === "number" ? x.valueAsNumber : x.value;
    delayed(k, () => patch(k === "name" ? {
      player: {
        name: value
      }
    } : {
      [k]: value
    }));
    return;
  }
  if (x.dataset.draft) {
    const field = x.dataset.draft;
    if (!x.checkValidity()) return invalid(x, field);
    const value = x.type === "checkbox" ? x.checked : x.valueAsNumber;
    const data = {[mode]: {draftout: {[queue]: {[field]: value}}}};
    if (x.type === "checkbox") patch(data);
    else delayed(field, () => patch(data));
    return;
  }
  if (x.dataset.set) {
    const values = [...document.querySelectorAll('[data-set="' + x.dataset.set + '"]:checked')].map(el => el
      .value);
    patch({
      [mode]: {
        ranked: {
          [match]: {
            [x.dataset.set]: values
          }
        }
      }
    });
    return;
  }
  if (x.dataset.pb) {
    const key = x.dataset.id,
      field = x.dataset.pb;
    if (field === "time") x.setCustomValidity(x.value && !(pbTimestamp(x.value) > 0) ? t(
      "Choose a later date", "请选择更晚的日期") : "");
    if (field === "bvid") x.setCustomValidity(x.value && !pb[key].igt && !pending.has(key) ? t(
      "Enter a time first", "请先填写成绩") : "");
    if (!x.checkValidity()) return invalid(x, key + field);
    const data = {
      key,
      [field]: field === "time" ? pbTimestamp(x.value) : (x.value || null)
    };
    delayed(key + field, () => save("pb", data));
    return;
  }
  const clockBox = x.closest(".clock");
  if (clockBox) {
    const key = clockBox.dataset.clock,
      inputs = [...clockBox.querySelectorAll("input")];
    for (const [i, el] of inputs.entries()) {
      el.setCustomValidity(+el.value > (i === 2 ? 999 : 59) ? "0 - " + (i === 2 ? 999 : 59) : "");
      if (!el.checkValidity()) return invalid(el, key);
    }
    const [m, s, ms = 0] = inputs.map(el => Number(el.value)), value = m * 60000 + s * 1000 + ms;
    if (tab === "pb") delayed(key, () => save("pb", {
      key,
      igt: value
    }));
    else {
      const data = {
        [mode]: key === "max" ? {
          ranked: {
            [match]: {
              max_time: value
            }
          }
        } : {
          rsg: {
            [key]: value
          }
        }
      };
      delayed(key, () => patch(data));
    }
  }
};
$("#page").onchange = ({
  target: x
}) => {
  if (x.id === "mode" || x.id === "match" || x.id === "queue") {
    flush();
    if (x.id === "mode") mode = x.value;
    else if (x.id === "queue") queue = x.value;
    else match = x.value;
    render()
  }
};
$("#page").onclick = async ({
  target: x
}) => {
  const a = x.dataset.action;
  if (!a) return;
  if (a === "pause") {
    pause = !pause;
    x.textContent = pause ? t("Resume", "继续") : t("Pause", "暂停");
    showLogs();
    return
  }
  if (a === "latest") {
    $("#follow").checked = true;
    pause = false;
    $('[data-action="pause"]').textContent = t("Pause", "暂停");
    showLogs();
    return
  }
  try {
    flush();
    await writes;
    if (a === "clear") patch({
      password: ""
    });
    if (a === "reset" && confirm(t("Restore defaults for this section?", "确认恢复本页默认值？"))) save(tab === "pb" ?
      "pb/reset" : "config/reset", {
        section: tab
      }, "POST");
    if (["start", "stop", "open", "choose", "login"].includes(a)) await request(({
      open: "folder/open",
      choose: "folder/select"
    })[a] || a);
  } catch (e) {
    message(e.message)
  }
};
let redraw = 0;

function receive(kind, data) {
  if (kind === "init") {
    ({
      config: cfg,
      status: state,
      pb,
      uploads,
      logs,
      ranges
    } = data);
    seen = Date.now();
    connected = true;
    message();
    render();
    return;
  }
  if (kind === "service.error") {
    message(data);
    return
  }
  if (kind === "app.stopping") {
    quit = true;
    connected = false;
    net();
    message(t("Application closed. Reopen from the tray.", "软件已退出，请重新启动。"));
    return
  }
  if (kind === "log") {
    if (!logs.length || logs.at(-1).id < data.id) logs.push(data);
    if (logs.length > 1000) logs.shift();
    if (!redraw) redraw = setTimeout(() => {
      redraw = 0;
      showLogs()
    }, 150);
    return;
  }
  if (kind === "status.updated") {
    const before = blocked(),
      phase = state.phase;
    state = data;
    seen = Date.now();
    showLogin();
    if ((phase !== state.phase || before !== blocked()) && ["home", "system", "launch", "uploads"].includes(tab)) render();
    else updateHome();
    return;
  }
  if (kind === "uploads") {
    uploads = data;
    if (tab === "uploads") render();
    return
  }
  if (kind === "pb.updated") {
    pb = data;
    if (tab === "pb") syncInputs();
    return
  }
  if (kind === "config.updated") {
    const lang = cfg.lang;
    cfg = data;
    if (lang !== cfg.lang || tab === "home") render();
    else if (["system", "launch", "time"].includes(tab)) syncInputs();
  }
}
// Keep the active editor and caret when another page updates unrelated fields.
function syncInputs() {
  const focus = document.activeElement;
  if (!$("#page").contains(focus) || focus.tagName !== "INPUT" || focus.type === "checkbox") return render();
  const inputs = [...document.querySelectorAll("#page input")],
    index = inputs.indexOf(focus);
  const dirty = pending.has(focus.dataset.key || focus.closest(".clock")?.dataset.clock ||
    (focus.dataset.id + focus.dataset.pb)) || !focus.validity.valid;
  const pos = focus.selectionStart;
  render();
  const replacement = document.querySelectorAll("#page input")[index];
  if (!replacement || replacement.disabled) return;
  if (dirty) {
    replacement.value = focus.value;
    if (focus.validity.customError) replacement.setCustomValidity(focus.validationMessage);
  }
  replacement.focus({
    preventScroll: true
  });
  if (pos !== null) replacement.setSelectionRange(pos, pos);
}
function connect() {
  const source = new EventSource("/api/events");
  for (const kind of ["init", "log", "status.updated", "config.updated", "pb.updated", "uploads",
                      "service.error", "app.stopping"]) {
    source.addEventListener(kind, event => {
      if (kind === "app.stopping") source.close();
      receive(kind, JSON.parse(event.data));
    });
  }
  source.onerror = () => {
    connected = false;
    net();
  };
}
net();
connect();
