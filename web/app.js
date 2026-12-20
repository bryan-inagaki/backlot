"use strict";
const $ = (q) => document.querySelector(q),
  esc = (v) =>
    String(v ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
let p,
  pid,
  index = 0,
  tab = 0,
  mode = "Take",
  tid,
  film,
  mix,
  timer,
  initialEditor;
const find = (a, id) => a.find((x) => x.id === id),
  current = () => p.shots[index],
  chosen = (s) => find(s.takes, s.selected) || s.takes.at(-1);
const options = (a, id, label = (x) => x.label) =>
  a
    .map(
      (x) =>
        `<option value="${esc(x.id)}" ${x.id === id ? "selected" : ""}>${esc(label(x))}</option>`,
    )
    .join("");
const btn = (a, t, c = "") =>
  `<button data-a="${a}" class="${c}">${t}</button>`;
const clock = (f) =>
  [
    Math.floor(f / p.delivery.fps / 60),
    Math.floor(f / p.delivery.fps) % 60,
    f % p.delivery.fps,
  ]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
const duration = (f) => +(f / p.delivery.fps).toFixed(2) + "s";
const video = (src, poster) =>
  src
    ? `<video controls playsinline preload="metadata" ${poster ? 'poster="' + poster + '"' : ""} src="${src}"></video>`
    : "Media unavailable";
function notify(msg) {
  clearTimeout(timer);
  $("output").textContent = msg;
  $("output").hidden = false;
  timer = setTimeout(() => ($("output").hidden = true), 4200);
}
async function api(url, data) {
  const r = await fetch(
    url,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const json = await r.json();
  if (!r.ok) throw Error(json.error);
  return json;
}
async function save(op, fields = {}) {
  p = await api("/save", {
    project: pid,
    revision: p.revision,
    op,
    shot: current()?.id,
    ...fields,
  });
  render();
  notify("Saved to " + p.title);
}
async function load(id) {
  const list = await api("/projects");
  pid = id || list[0]?.id;
  $("#projects").innerHTML = options(list, pid, (x) => x.title);
  if (!pid) {
    $("main").innerHTML =
      "<h1>Plan your first film</h1>" + btn("new", "New project", "gold");
    return;
  }
  p = await api("/project/" + pid);
  tab = 0;
  film = p.selectedExport || p.exports[0]?.id;
  mix = p.audio.selectedMix || "";
  jump(pid === "summit-point" && p.shots.length >= 15 ? 14 : 0);
}
function jump(n) {
  index = n;
  tid = chosen(current() || { takes: [] })?.id;
  mode = "Take";
  render();
}
function render() {
  document.querySelectorAll("video,audio").forEach((el) => el.pause());
  document.title = p.title + " · Backlot";
  $("nav").innerHTML = ["Shots", "Film & sound", "Brief"]
    .map((x, i) => btn("tab" + i, x, i === tab ? "active" : ""))
    .join("");
  const total =
    p.shots.reduce((a, s) => a + s.frames, 0) +
    Object.values(p.bumpers || {}).reduce((a, b) => a + b, 0);
  const count = p.shots.filter((s) => s.selected).length;
  $("main").innerHTML =
    `<div class="row spread intro"><h1>${esc(p.title)}</h1><div class="stats">${count} / ${p.shots.length} selected　 ·　 ${p.delivery.fps} fps　 ·　 ${clock(total)} ${total === p.delivery.targetFrames ? "" : " / " + clock(p.delivery.targetFrames)}</div></div>` +
    [shots, screening, brief][tab]();
  if (tab === 1) sync();
}
function shots() {
  const s = current();
  if (!s)
    return (
      '<section class="empty"><h2>Build your shot list</h2><p>Give each shot a length and describe the action and camera movement.</p>' +
      btn("add", "＋ First shot", "gold") +
      "</section>"
    );
  const t = find(s.takes, tid),
    start = p.shots
      .slice(0, index)
      .reduce((a, b) => a + b.frames, p.bumpers?.head || 0);
  const display =
    mode === "Storyboard"
      ? `<img src="${s.storyboard}" alt="Storyboard">`
      : mode === "Previs"
        ? video(s.previs)
        : t
          ? video(t.path, t.poster)
          : "<div>Attach a take from Terminal<code>python3 backlot.py attach " +
            pid +
            " " +
            esc(s.id) +
            " v1 /path/to/take.mp4</code></div>";
  return `<div class="grid"><div><div class="viewer">${display}</div>
 <div class="row spread bar"><div class="row">${[
   "Take",
   s.previs && "Previs",
   s.storyboard && "Storyboard",
 ]
   .filter(Boolean)
   .map((x) => btn(x, x, x === mode ? "active" : ""))
   .join(
     "",
   )}</div><small>${clock(start)} – ${clock(start + s.frames)}</small></div></div>
 <aside><div class="row spread"><b>SHOT ${esc(s.id)}　/　${duration(s.frames)}</b>${btn("edit", "Edit plan", "plain")}</div><h2>${esc(s.title)}</h2>
 ${
   t && mode === "Take"
     ? `<div class="row"><select id="takes" aria-label="Take">${options(s.takes, tid, (x) => (s.selected === x.id ? "✓ " : "") + x.id.toUpperCase() + " · " + x.status)}</select>${s.selected === tid ? '<span class="good">✓ Selected</span>' : t.status === "approved" ? btn("select", "Select", "gold") : ""}</div>
 <p>${t.width} × ${t.height}　 ·　 ${+t.seconds.toFixed(2)}s ${Math.round(t.seconds * p.delivery.fps) !== s.frames ? " · Timing differs" : ""}</p>
 <div class="row actions">${[
   ["approved", "Approve"],
   ["changes", "Needs work"],
   ["rejected", "Reject"],
 ]
   .map(([v, l]) => btn(v, l, t.status === v ? "active" : ""))
   .join("")}</div>`
     : ""
 }
 <hr><div class="row spread"><strong>Review notes</strong><small>${s.notes.length}</small></div>
 <form id="note" class="row"><input name="note" required maxlength="4000" placeholder="Add a note for ${esc((mode === "Take" && tid) || "this shot")}" aria-label="Review note"><button>Save</button></form>
 ${s.notes
   .slice()
   .reverse()
   .map(
     (n) => "<p><b>" + esc(n.take || "Shot") + "</b> " + esc(n.text) + "</p>",
   )
   .join("")}
 <details ${t ? "" : "open"}><summary>Shot direction</summary><p>${esc(s.direction || "No direction yet.")}</p></details></aside></div>
 <div class="row spread strip"><strong>Shot list　<small>${p.shots.length}</small></strong><div class="row">${btn("prev", "←")}${btn("next", "→")}${btn("add", "＋ Shot")}</div></div>
 <div class="tiles">${p.shots
   .map((x, i) => {
     const src = chosen(x)?.poster || x.storyboard;
     return `<button data-a="jump${i}" class="tile ${index === i ? "on" : ""}"><div>${src ? '<img src="' + src + '" alt="">' : ""}<em>${esc(x.id)}</em>${x.selected ? "<span>✓</span>" : ""}</div>${esc(x.title)}</button>`;
   })
   .join("")}</div>`;
}
function screening() {
  const f = find(p.exports, film),
    a = p.audio;
  if (!f && !mix) mix = a.mixes[0]?.id;
  return `<div class="grid"><div><div class="viewer">${f ? video(f.path) : "No film attached"}</div><p>Existing exports stay unchanged when you edit the shot list or choose a mix.</p></div><aside><b>PICTURE</b>
 ${f ? `<select id="film" aria-label="Film">${options(p.exports, film, (x) => x.id + " · " + x.label)}</select><p>${f.status === "rejected" ? "Rejected experiment · preview only" : p.selectedExport === film ? "✓ Selected film" : btn("export", "Select film")}</p>` : ""}
 <hr><b>SOUND</b>${
   a.mixes.length
     ? `<select id="mix" aria-label="Mix">${options([...(f ? [{ id: "", label: "Embedded film audio" }] : []), ...a.mixes], mix, (x) => x.id + " · " + x.label)}</select><p>${!mix ? "Using embedded audio" : mix === a.selectedMix ? "✓ Selected mix" : btn("mix", "Select mix", "gold")}</p>
 ${mix ? '<audio id="sound" src="' + find(a.mixes, mix).path + '" ' + (f ? "" : "controls") + "></audio>" : ""}${f && mix ? "<p>Play the film to hear this mix. The player stays muted while the separate soundtrack plays.</p>" : ""}`
     : "<p>No mixes attached.</p>"
 }
 ${a.stems.map((x) => "<p>" + esc(x.label) + '</p><audio controls preload="none" src="' + x.path + '"></audio>').join("")}</aside></div>`;
}
function sync() {
  const v = $("video"),
    a = $("#sound");
  if (!v || !a) return;
  v.muted = true;
  v.onvolumechange = () => {
    v.muted = true;
    a.volume = v.volume;
  };
  v.onpause = v.onwaiting = v.onseeking = () => a.pause();
  v.onplaying = () => {
    a.currentTime = v.currentTime;
    a.playbackRate = v.playbackRate;
    a.play().catch(() => notify("Check mix playback"));
  };
  v.onratechange = () => (a.playbackRate = v.playbackRate);
  v.ontimeupdate = () => {
    if (!a.paused && Math.abs(v.currentTime - a.currentTime) > 0.12)
      a.currentTime = v.currentTime;
  };
}
function brief() {
  return `<section><b>PROJECT BRIEF</b><h2>${esc(p.brief || p.title)}</h2><p>Target · ${clock(p.delivery.targetFrames)} at ${p.delivery.fps} fps</p>${btn("brief", "Edit brief")}<hr><h3>Continuity</h3>${p.continuity.map((x) => "<p>" + esc(x) + "</p>").join("")}<div class="refs">${p.references.map((x) => '<a target="_blank" href="' + x.path + '"><img src="' + x.path + '" alt="">' + esc(x.label) + "</a>").join("")}</div></section>`;
}
function modal(op) {
  const s = op === "edit" ? current() : null;
  const input = (name, label, value = "", type = "text") =>
    `<label>${label}<input required type="${type}" name="${name}" value="${esc(value)}"></label>`;
  const area = (name, label, value) =>
    `<label>${label}<textarea name="${name}" rows="5">${esc(value)}</textarea></label>`;
  $("dialog").innerHTML =
    `<form id="${op}"><h2>${{ new: "New project", edit: "Edit shot", add: "New shot", brief: "Edit brief" }[op]}</h2>
 ${op === "new" ? input("title", "Title") + input("project", "Folder ID · lowercase, hyphens allowed") + input("fps", "Frames per second", 24, "number") + input("seconds", "Target seconds", 60, "number") + area("brief", "Brief", "") : op === "brief" ? area("brief", "Brief", p.brief) + area("continuity", "Continuity · one per line", p.continuity.join("\n")) : input("title", "Shot title", s?.title) + input("frames", "Frames at " + p.delivery.fps + " fps", s?.frames || 3 * p.delivery.fps, "number") + area("direction", "Action and camera", s?.direction)}
 <div class="row spread"><button type="button" data-a="cancel">Cancel</button><button class="gold">Save</button></div></form>`;
  const originals = op === "brief"
    ? { brief: p.brief, continuity: p.continuity }
    : op === "edit" ? { title: s.title, direction: s.direction } : {};
  initialEditor = Object.fromEntries(
    Object.entries(originals).map(([key, original]) => [
      key, { original, displayed: $("dialog").querySelector('[name="' + key + '"]').value },
    ]),
  );
  $("dialog").showModal();
}
document.onclick = async (e) => {
  const a = e.target.closest("[data-a]")?.dataset.a;
  if (!a) return;
  if (a === "cancel") return $("dialog").close();
  if (["new", "edit", "add", "brief"].includes(a)) return modal(a);
  if (a.startsWith("tab")) tab = +a.slice(3);
  else if (a.startsWith("jump")) return jump(+a.slice(4));
  else if (["prev", "next"].includes(a))
    return jump(
      (index + (a === "next" ? 1 : -1) + p.shots.length) % p.shots.length,
    );
  else if (["Take", "Storyboard", "Previs"].includes(a)) mode = a;
  else if (["select", "mix", "export"].includes(a))
    return save(a, { id: a === "mix" ? mix : a === "export" ? film : tid });
  else return save("review", { id: tid, status: a });
  render();
};
document.onchange = (e) => {
  const v = e.target.value;
  switch (e.target.id) {
    case "projects":
      return load(v);
    case "takes":
      tid = v;
      mode = "Take";
      break;
    case "film":
      film = v;
      mix = "";
      break;
    case "mix":
      mix = v;
      break;
    default:
      return;
  }
  render();
};
document.onsubmit = async (e) => {
  e.preventDefault();
  const op = e.target.id,
    d = Object.fromEntries(new FormData(e.target));
  try {
    if (op === "new") {
      await api("/create", d);
      await load(d.project);
    } else if (op === "note")
      await save("note", { ...d, id: mode === "Take" ? tid : null });
    else if (op === "brief" || op === "edit") {
      for (const [key, { original, displayed }] of Object.entries(initialEditor)) {
        if (d[key] === displayed) d[key] = original;
      }
      if (op === "brief") {
        if (typeof d.continuity === "string")
          d.continuity = d.continuity.split("\n").map((x) => x.trim()).filter(Boolean);
        await save("brief", d);
      } else {
        await save("plan", { ...d, frames: +d.frames });
      }
    }
    else {
      await save(op === "edit" ? "plan" : "add", { ...d, frames: +d.frames });
      if (op === "add") jump(p.shots.length - 1);
    }
    $("dialog").close();
  } catch (err) {
    alert(err.message);
  }
};
window.onunhandledrejection = (e) => notify(e.reason.message);
load();
