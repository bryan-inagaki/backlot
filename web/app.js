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
  initialEditor,
  editor,
  loading = false,
  loadSequence = 0,
  saving = false,
  questionIndex = 0,
  feedbackDraft,
  undoEdit,
  moreOpen = false,
  reviewSession,
  reviewReloadRequired = false;
const find = (a, id) => a.find((x) => x.id === id),
  current = () => p.shots[index],
  selectedTake = s => s.selected != null && context(p, s.id, s.selected) &&
    find(s.takes, s.selected)?.status === "approved" ? find(s.takes, s.selected) : null,
  chosen = s => selectedTake(s) || s.takes.slice().reverse().find(t => validTake(s, t.id)) || s.takes.at(-1);
const pickerOps = ["use", "remove", "reject", "restore", "undo"];
function clearUndo() { undoEdit = null; }
function pickerExpected(op, s, t) {
  const old = s.selected ?? null;
  if (op === "undo") return undoEdit?.before;
  return {
    selected: op === "use" ? t.id : op === "remove" || (op === "reject" && old === t.id) ? null : old,
    status: {use: "approved", reject: "rejected", restore: "unreviewed"}[op] ?? t.status
  };
}
const options = (a, id, label = (x) => x.label) =>
  a
    .map(
      (x) =>
        `<option value="${esc(x.id)}" ${x.id === id ? "selected" : ""}>${esc(label(x))}</option>`,
    )
    .join("");
const mutationActions = new Set(["new", "edit", "add", "select", "mix", "export",
  "unreviewed", "approved", "changes", "rejected", "add-feedback", ...pickerOps]);
const btn = (a, t, c = "") =>
  `<button data-a="${a}" class="${c}"${reviewReloadRequired && mutationActions.has(a) ? " disabled" : ""}>${t}</button>`;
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
  const controller = new AbortController();
  let timeout;
  try {
    const request = (async () => {
      const r = await fetch(url, data ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
        signal: controller.signal,
      } : { signal: controller.signal });
      const json = await r.json();
      if (!r.ok) throw Error(json.error);
      return json;
    })();
    return await Promise.race([request, new Promise((_, reject) => {
      timeout = setTimeout(() => {
        controller.abort();
        reject(Error(data
          ? "Save timed out. The server may have saved the change. Reload before retrying."
          : "Load timed out. Try loading the project again."));
      }, 10000);
    })]);
  } finally {
    clearTimeout(timeout);
  }
}
function validateProject(project, expectedId) {
  const object = value => value && typeof value === "object" && !Array.isArray(value);
  const records = value => Array.isArray(value) && value.every(object);
  const textList = value => Array.isArray(value) && value.every(x => typeof x === "string");
  if (!object(project) || typeof project.title !== "string" ||
      !Number.isInteger(project.revision) || project.revision < 0 ||
      !object(project.delivery) || !Number.isFinite(project.delivery.fps) ||
      project.delivery.fps <= 0 || !Number.isFinite(project.delivery.targetFrames) ||
      !records(project.shots) || !records(project.references) ||
      !records(project.exports) || !object(project.audio) ||
      !records(project.audio.mixes) || !records(project.audio.stems) ||
      !textList(project.continuity) || !textList(project.openQuestions) ||
      !Object.values(sections).every(([, fields]) => Object.keys(fields).every(key =>
        key === "continuity" || key === "openQuestions" || typeof project[key] === "string")) ||
      !project.shots.every(s => records(s.takes) && records(s.notes))) {
    throw Error("Invalid project response. Reload before editing.");
  }
  if (project.project !== expectedId) throw Error("Unexpected project identity. Reload before retrying.");
  validateReview(project);
  if (project.feedback !== undefined && (!records(project.feedback) ||
      new Set(project.feedback.map(x => x.id)).size !== project.feedback.length ||
      !project.feedback.every(x => Number.isInteger(x.id) && x.id > 0 &&
        x.id === x.createdRevision && x.id <= project.revision &&
        ["open", "deferred", "resolved"].includes(x.state) &&
        ["correction", "flag"].includes(x.kind) && typeof x.text === "string" &&
        creativeNonblank.test(x.text) && x.take != null && context(project, x.shot, x.take)))) {
    throw Error("Invalid feedback response. Reload before editing.");
  }
}
function installProject(project, newProject) {
  validateProject(project, newProject ?? pid);
  const previous = { p, pid, index, tab, mode, tid, film, mix, questionIndex, reviewReloadRequired };
  try {
    p = project;
    questionIndex = 0;
    if (newProject !== undefined) {
      reviewReloadRequired = false;
      pid = newProject;
      if (newProject !== previous.pid) tab = p.shots.length ? 0 : 2;
      film = p.selectedExport || p.exports[0]?.id;
      mix = p.audio.selectedMix || "";
      jump(pid === "summit-point" && p.shots.length >= 15 ? 14 : 0);
    } else {
      const previousShot = previous.p.shots[previous.index]?.id;
      const nextIndex = p.shots.findIndex(s => s.id === previousShot);
      if (nextIndex !== -1) index = nextIndex;
      render();
    }
  } catch (err) {
    ({ p, pid, index, tab, mode, tid, film, mix, questionIndex, reviewReloadRequired } = previous);
    if (p) render();
    throw err;
  }
}
function matchingNotes(project, shot, take, text) {
  const s = context(project, shot, take);
  if (!s) throw Error("Feedback target is missing or ambiguous.");
  return s.notes.filter(n => (n.take ?? null) === take && n.text === text).length;
}
async function save(op, fields = {}, draft) {
  if (saving || loading || reviewReloadRequired) return;
  const project = draft?.project ?? pid;
  const revision = draft?.revision ?? p.revision;
  const picker = pickerOps.includes(op);
  const review = op === "review" || op === "select";
  const shot = current();
  const take = (picker || review) && find(shot.takes, fields.id);
  const before = picker && take && {selected: shot.selected ?? null, status: take.status};
  const expected = picker && take && pickerExpected(op, shot, take);
  if ((picker || review) && ((picker && !expected) || !validTake(shot, fields.id) ||
      (shot.selected != null && !selectedTake(shot)))) return notify("Invalid take choice or target. Repair or reload the project.");
  clearUndo();
  moreOpen = false;
  freezeEditor(true);
  try {
    if (draft && (draft !== feedbackDraft || project !== pid ||
        revision !== p.revision || !context(p, draft.shot, draft.id)))
      throw Error("Feedback target or project changed.");
    const updated = await api("/save", {
      project,
      revision,
      op,
      ...(op === "feedbackTransition" ? {} : {shot: current()?.id}),
      ...fields,
    });
    if (project !== pid) throw Error("Project changed during save.");
    if (updated.revision !== revision + 1) throw Error("Unexpected save revision.");
    validateProject(updated, project);
    if (draft && op === "note") {
      const count = draft.notes.filter(n => (n.take ?? null) === fields.id && n.text === fields.note).length;
      if (matchingNotes(updated, fields.shot, fields.id, fields.note) !== count + 1)
        throw Error("Unexpected note result.");
    }
    if (op === "correction") {
      const item = find(updated.feedback || [], revision + 1);
      if (item?.kind !== "correction" || item.state !== "open" ||
          item.shot !== fields.shot || item.take !== fields.id || item.text !== fields.note)
        throw Error("Unexpected correction result.");
    }
    if (op === "review" && fields.status === "changes" &&
        !(updated.feedback || []).some(x => x.kind === "flag" && x.state !== "resolved" &&
          x.shot === current()?.id && x.take === fields.id))
      throw Error("Unexpected flag result.");
    if (op === "feedbackTransition") {
      const item = find(updated.feedback || [], fields.item);
      if (item?.state !== {defer: "deferred", resolve: "resolved", reopen: "open"}[fields.action])
        throw Error("Unexpected feedback result.");
    }
    if (review) {
      const result = context(updated, shot.id, fields.id);
      const status = op === "review" ? fields.status : take.status;
      const selected = op === "select" ? take.id :
        status !== "approved" && shot.selected === take.id ? null : shot.selected ?? null;
      if (!result || find(result.takes, fields.id)?.status !== status ||
          (result.selected ?? null) !== selected)
        throw Error("Unexpected review result. Reload before retrying.");
    }
    if (picker) {
      const result = context(updated, shot.id, fields.id);
      if (!result || (result.selected ?? null) !== expected.selected ||
          find(result.takes, fields.id)?.status !== expected.status ||
          (expected.selected !== null && (!context(updated, shot.id, expected.selected) ||
            find(result.takes, expected.selected)?.status !== "approved")))
        throw Error("Unexpected take decision. Reload before retrying.");
    }
    installProject(updated);
    if (picker && op !== "undo") {
      undoEdit = {id: fields.id, shot: shot.id, revision: updated.revision, before};
      render();
    }
    notify("Saved to " + p.title);
    return true;
  } catch (err) {
    if (["note", "correction", "feedbackTransition", "review", "select", ...pickerOps].includes(op)) {
      reviewReloadRequired = true;
      render();
      if (feedbackDraft) {
        $("#feedback-error").textContent = err.message + " Copy your text before reloading.";
        $("#feedback-reload").hidden = false;
      }
    }
    throw err;
  } finally {
    freezeEditor(false);
    if (feedbackDraft && reviewReloadRequired) {
      $("#feedback-submit").disabled = true;
      $("#feedback-correction").disabled = true;
      $("#feedback-scope").disabled = true;
    }
  }
}
async function load(id) {
  if (saving || (feedbackDraft && !confirm("Discard feedback draft if reload succeeds?")) || (editor && Object.keys(editorPatch()).length
      && !confirm("Discard unsaved brief edits if the project reload succeeds?"))) {
    $("#projects").value = pid;
    return;
  }
  if (reviewReloadRequired && !id) id = pid;
  clearUndo(); moreOpen = false;
  const sequence = ++loadSequence;
  loading = true;
  $("main").inert = $("nav").inert = true;
  $("dialog").inert = true;
  let list;
  try {
    list = await api("/projects");
    const next = id || list[0]?.id;
    if (reviewReloadRequired && next !== pid) {
      if (sequence !== loadSequence) return;
      // Resolve the affected project's uncertain decision before leaving it.
      // A failed recovery read must not prevent access to a healthy project.
      try {
        validateProject(await api("/project/" + encodeURIComponent(pid)), pid);
      } catch (err) {
        if (feedbackDraft) throw err;
        if (sequence === loadSequence) notify("Could not reload the prior project. " + err.message);
      }
      if (sequence !== loadSequence) return;
    }
    const project = next ? await api("/project/" + encodeURIComponent(next)) : null;
    if (sequence !== loadSequence) return;
    const projectOptions = options(list, next, (x) => x.title);
    if (next) {
      installProject(project, next);
    } else {
      pid = next;
      p = null;
      $("nav").innerHTML = "";
      $("main").innerHTML =
        "<h1>Plan your first film</h1>" + btn("new", "New project", "gold");
    }
    if (reviewSession || feedbackDraft) $("dialog").close();
    feedbackDraft = null;
    reviewSession = null;
    $("#projects").innerHTML = projectOptions;
    if (editor) {
      editor = null;
      $("dialog").close();
    }
  } catch (err) {
    if (sequence !== loadSequence) return;
    if (p) {
      $("#projects").value = pid;
      render();
      notify("Could not load project. " + err.message);
    } else {
      if (list) $("#projects").innerHTML = options(list, id || list[0]?.id, x => x.title);
      $("main").innerHTML = "<p>Could not load project. " + esc(err.message) + "</p>" + btn("reload", "Retry");
    }
  } finally {
    if (sequence === loadSequence) {
      loading = false;
      $("main").inert = $("nav").inert = false;
      $("dialog").inert = false;
    }
  }
}
function jump(n) {
  if (n !== index) clearUndo();
  moreOpen = false;
  index = n;
  tid = chosen(current() || { takes: [] })?.id;
  mode = "Take";
  render();
  window.scrollTo?.(0, 0);
}
function render() {
  const navigation = ["Shots", "Film & sound", "Brief", "Feedback"]
    .map((x, i) => btn("tab" + i, x, i === tab ? "active" : ""))
    .join("");
  const total =
    p.shots.reduce((a, s) => a + s.frames, 0) +
    Object.values(p.bumpers || {}).reduce((a, b) => a + b, 0);
  const count = p.shots.filter(s => selectedTake(s)).length;
  const content =
    (reviewReloadRequired ? '<p role="alert" class="review-reload">Save result uncertain. Reload the project before making changes. ' +
      btn("reload", "Reload project") + "</p>" : "") +
    (tab === 2 || tab === 0 ? "" : `<div class="row spread intro"><h1>${esc(p.title)}</h1><div class="stats">${count} / ${p.shots.length} selected　 ·　 ${p.delivery.fps} fps　 ·　 ${clock(total)} ${total === p.delivery.targetFrames ? "" : " / " + clock(p.delivery.targetFrames)}</div></div>`) +
    [shots, screening, brief, feedback][tab]();
  document.querySelectorAll("video,audio").forEach((el) => el.pause());
  document.title = p.title + " · Backlot";
  $("nav").innerHTML = navigation;
  $("main").innerHTML = content;
  if (tab === 0) {
    const rail = $("#takes"), card = $('.take-card[aria-pressed="true"]');
    if (rail?.getBoundingClientRect && card?.getBoundingClientRect) {
      const visible = rail.getBoundingClientRect(), target = card.getBoundingClientRect();
      if (target.bottom > visible.bottom) rail.scrollTop += target.bottom - visible.bottom;
      else if (target.top < visible.top) rail.scrollTop -= visible.top - target.top;
    }
  }
  $("header button[data-a=new]").disabled = reviewReloadRequired;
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
  const selected = selectedTake(s);
  const invalid = s.selected != null && !selected;
  const available = mode === "Take" && t && validTake(s, tid);
  const canDecide = available && !invalid && !reviewReloadRequired;
  const active = selected?.id === tid && !!selected;
  const more = canDecide && moreOpen ? `<div class="take-menu"><strong>${esc(identityLabel(t.id))}</strong>
    ${active ? btn("remove", "Remove from film") : ""}
    ${t.status === "rejected" ? btn("restore", "Restore take") : btn("reject", active ? "Reject and remove from film" : "Reject take")}
    ${btn("approved", "Approve")}${btn("changes", active ? "Needs work and remove from film" : "Needs work")}
    ${btn("more", "Close")}</div>` : "";
  const cards = s.takes.map((x) => {
    const valid = validTake(s, x.id);
    return `<button class="take-card" data-a="preview" data-take="${esc(JSON.stringify(x.id))}" aria-label="${esc(identityLabel(x.id))} · ${esc(x.status)}${selected === x ? " · In film" : ""}" aria-pressed="${valid && mode === "Take" && tid === x.id ? "true" : "false"}" ${valid ? "" : "disabled"}>${x.poster ? '<img alt="" src="' + esc(x.poster) + '">' : '<div class="no-poster">No poster</div>'}
      <div class="card-label">${esc(identityLabel(x.id))}${selected === x ? '<span class="film-badge">✓ In film</span>' : x.status === "rejected" || x.status === "changes" ? '<span class="preview-badge">' + (x.status === "changes" ? 'Needs work' : 'Rejected') + '</span>' : ""}</div></button>`;
  }).join("");
  return `<div class="row spread shot-heading"><div><small>SHOT ${esc(identityLabel(s.id))} / ${duration(s.frames)}</small><h2>${esc(s.title)}</h2></div>
  <button class="film-shortcut" data-a="chosen" ${selected ? "" : "disabled"}>${selected ? "✓ In film · " + esc(identityLabel(selected.id)) : invalid ? "Invalid choice" : "No take in film"}</button></div>
  ${invalid ? '<p role="alert">Invalid choice. Repair the stored selection before making take decisions.</p>' : ""}
  ${s.takes.some(x => !validTake(s,x.id)) ? '<p role="alert">Some take IDs are missing or ambiguous.</p>' : ""}
  <div class="grid take-workspace"><div><div class="viewer">${display}</div>
 ${s.previs || s.storyboard ? `<div class="row spread bar"><div class="row">${[
   "Take",
   s.previs && "Previs",
   s.storyboard && "Storyboard",
 ]
   .filter(Boolean)
   .map((x) => btn(x, x, x === mode ? "active" : ""))
   .join(
     "",
   )}</div><small>${clock(start)} – ${clock(start + s.frames)}</small></div>` : ""}
  <div class="row spread take-now"><div>Viewing <strong>${esc(mode === "Take" ? (t || tid != null ? identityLabel(tid) : "No take") : mode)}</strong>
  ${available ? `<span class="${active ? "film-badge" : "preview-badge"}">${active ? "In film" : "Preview"}</span>` : ""}
  <span class="visually-hidden">${filmIdentity(s)}</span></div>
  ${available ? `<small>${t.status === "changes" ? "Needs work" : esc(t.status)} · ${clock(start)} – ${clock(start + s.frames)} · ${t.width} × ${t.height} · ${+t.seconds.toFixed(2)}s ${Math.round(t.seconds * p.delivery.fps) !== s.frames ? " · Timing differs" : ""}</small>` : ""}</div>
  <div class="row actions take-actions">${canDecide && !active ? btn("use", t.status === "rejected" ? "Restore & use this take" : "Use this take", "gold") : ""}
  ${btn("add-feedback", "Add feedback", active ? "gold" : "")}${canDecide ? btn("more", "More") : ""}</div>${more}
  ${undoEdit && !invalid && undoEdit.shot === s.id ? `<div class="row undo-edit"><span>Saved · ${esc(identityLabel(undoEdit.id))}</span>${btn("undo", "Undo")}</div>` : ""}
  </div><aside class="take-sidebar"><div class="row spread"><div><strong>Takes · ${s.takes.length}</strong><br><small>Tap to preview</small></div>${btn("edit", "Edit plan", "plain")}</div><div id="takes">${cards}</div></aside></div>
  <section class="shot-feedback"><hr><strong>Feedback</strong>${feedbackGroups(s.id, true)}
  <details ${t ? "" : "open"}><summary>Shot direction</summary><p>${esc(s.direction || "No direction yet.")}</p></details></section>
 <div class="row spread strip"><strong>Shot list　<small>${p.shots.length}</small></strong><div class="row">${btn("prev", "←")}${btn("next", "→")}${btn("add", "＋ Shot")}</div></div>
 <div class="tiles">${p.shots
   .map((x, i) => {
     const src = chosen(x)?.poster || x.storyboard;
     return `<button data-a="jump${i}" class="tile ${index === i ? "on" : ""}"><div>${src ? '<img src="' + src + '" alt="">' : ""}<em>${esc(identityLabel(x.id))}</em>${selectedTake(x) ? "<span>✓</span>" : ""}</div>${esc(x.title)}</button>`;
   })
   .join("")}</div>`;
}
function validTake(s, take) {
  return typeof take === "string" && !!context(p, s.id, take);
}
function context(project, shot, take) {
  const shots = project.shots.filter(s => s.id === shot);
  if (typeof shot !== "string" || !shot.trim() || shots.length !== 1) return null;
  const s = shots[0];
  if (take != null && (typeof take !== "string" || !take.trim() ||
      s.takes.filter(t => t.id === take).length !== 1)) return null;
  return s;
}
function feedbackGroups(shot, compact = false) {
  const work = (p.feedback || []).filter(x => shot === undefined || x.shot === shot);
  const notes = p.shots.filter(s => shot === undefined || s.id === shot)
    .flatMap(s => s.notes.map(n => ({...n, shot: s.id})));
  const groups = [["Open", work.filter(x => x.state === "open")],
    ["Deferred", work.filter(x => x.state === "deferred")],
    ["Resolved", work.filter(x => x.state === "resolved")], ["Observations", notes]];
  if (compact && groups.every(([, items]) => !items.length)) return "<p>No feedback yet.</p>";
  return groups.filter(([, items]) => !compact || items.length).map(([label, items]) => '<section class="feedback-group"><h3>' + label +
    "</h3>" + (items.length ? items.map(item => {
      const available = context(p, item.shot, item.take);
      const attrs = ' data-shot="' + esc(JSON.stringify(item.shot)) + '"' +
        (item.take != null ? ' data-take="' + esc(JSON.stringify(item.take)) + '"' : "");
      const blocked = item.kind === "flag" && item.state === "resolved" && work.some(x =>
        x.kind === "flag" && x.state !== "resolved" && x.shot === item.shot && x.take === item.take);
      const actions = {open: ["defer", "resolve"], deferred: ["resolve", "reopen"], resolved: blocked ? [] : ["reopen"]};
      return '<article class="feedback-item"><small>Shot ' + esc(identityLabel(item.shot)) +
        (item.take == null ? "" : " · Take " + esc(identityLabel(item.take))) +
        (item.state ? " · " + (item.kind === "flag" ? "Flag" : "Correction") + " · " + esc(item.state) : "") + '</small><p>' + esc(item.text) + '</p><div class="row">' +
        (available ? '<button data-a="feedback-context"' + attrs + '>Open in Shots</button>' : '<small>Context unavailable</small>') +
        (actions[item.state] || []).map(action => '<button data-a="feedback-' + action +
          '" data-item="' + item.id + '"' + (reviewReloadRequired ? " disabled" : "") + '>' +
          action[0].toUpperCase() + action.slice(1) + '</button>').join("") + '</div></article>';
    }).join("") : '<p class="muted">None</p>') + "</section>").join("");
}
function feedback() {
  return '<h2>Feedback</h2>' + feedbackGroups();
}
function identityLabel(id) {
  if (typeof id !== "string" || !id.trim()) return "[Missing ID]";
  const unusual = /^\s|\s$| {2,}|[\p{Cc}\p{Cf}\u2028\u2029"\\]|[^\S ]/u;
  if (!unusual.test(id)) return id;
  return JSON.stringify(id).replace(/[\p{Cc}\p{Cf}\p{Z}]/gu, char =>
    char.split("").map(unit => "\\u" + unit.charCodeAt(0).toString(16).padStart(4, "0")).join(""));
}
function filmIdentity(s) {
  const selected = selectedTake(s);
  if (s.selected != null && !selected)
    return "Invalid choice <strong>" + esc(identityLabel(s.selected)) + "</strong>. Repair the stored selection.";
  return "In film <strong>" + esc(selected ? identityLabel(selected.id) : "None") + "</strong>";
}
function feedbackIdentity(s, viewing, take) {
  return '<div class="feedback-identity"><div>Shot <strong>' + esc(identityLabel(s.id)) +
    '</strong></div><div>Viewing <strong>' +
    esc(viewing === "Take" ? (find(s.takes, take) || take != null ? identityLabel(take) : "No take") : viewing) +
    '</strong></div><div>' + filmIdentity(s) + '</div></div>';
}
function updateFeedbackScope() {
  const draft = feedbackDraft;
  $("#feedback-target").textContent = draft.id === null ? "Target: Whole shot" : "Target: Take " + identityLabel(draft.id);
  $("#feedback-correction").hidden = draft.id === null;
  $("#feedback-scope").hidden = draft.take === null;
  $("#feedback-scope").textContent = draft.id === null ? "Return to viewed take" : "Note for whole shot instead";
}
function feedbackModal() {
  if (reviewReloadRequired || feedbackDraft) return;
  const s = current(), shot = s?.id, take = mode === "Take" ? tid ?? null : null;
  if ((mode === "Take" && take === null && s?.takes.length) ||
      !context(p, shot, take)) return notify("Feedback target is missing or ambiguous.");
  feedbackDraft = {project: pid, revision: p.revision, shot, take, id: take,
    notes: s.notes.map(n => ({...n}))};
  $("dialog").innerHTML = '<form id="feedback-editor"><h2>Add feedback</h2>' +
    feedbackIdentity(s, mode, tid) + '<p class="feedback-identity" id="feedback-target"></p>' +
    '<label>Feedback text<textarea required maxlength="4000" name="note" rows="5"></textarea></label>' +
    '<p role="alert" id="feedback-error"></p><div class="row shot-feedback-actions">' +
    '<button type="button" id="feedback-scope" data-a="feedback-scope"></button>' +
    '<button type="button" id="feedback-reload" hidden data-a="reload">Reload project</button>' +
    '<button type="button" data-a="cancel">Cancel</button>' +
    '<button id="feedback-submit" class="gold" value="note">Save note</button>' +
    '<button id="feedback-correction" value="correction">Request correction</button></div></form>';
  updateFeedbackScope();
  $("dialog").showModal();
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
const sections = {
  concept: ["Concept", { brief: "Concept" }],
  questions: ["Outstanding questions", { openQuestions: "Questions" }],
  action: ["Next action", { nextAction: "Next action" }],
  intent: ["Audience and intent", { audience: "Audience", intent: "Intent", desiredEmotionalResponse: "Desired emotional response" }],
  story: ["Story and subjects", { storyBeats: "Story beats", charactersAndSubjects: "Characters and subjects", locations: "Locations" }],
  image: ["Image", { visualStyle: "Visual style", cinematography: "Cinematography", lighting: "Lighting" }],
  sound: ["Sound", { sound: "Sound", music: "Music", dialogue: "Dialogue" }],
  delivery: ["Delivery goals", { durationGoal: "Duration goal", aspectRatio: "Aspect ratio", deliveryRequirements: "Delivery requirements" }],
  constraints: ["Constraints", { constraints: "Constraints", exclusions: "Exclusions" }],
  continuity: ["Continuity", { continuity: "Continuity" }],
};
const creativeLabels = Object.assign({}, ...Object.entries(sections)
  .filter(([id]) => !["questions", "action", "continuity"].includes(id))
  .map(([, [, fields]]) => fields));
const creativeKeys = Object.keys(creativeLabels);
const creativeContent = project => Object.fromEntries(creativeKeys.map(key => [key, project[key]]));
const sameCreative = (a, b) => creativeKeys.every(key => a[key] === b[key]);
// Match Python str.isspace(), used by the saved record's nonblank check.
const creativeNonblank = /[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/;
const hasCreative = content => creativeKeys.some(key => creativeNonblank.test(content[key]));
function validateReview(project) {
  const keys = (value, expected) => value && typeof value === "object" &&
    !Array.isArray(value) && Object.keys(value).length === expected.length &&
    expected.every(k => Object.hasOwn(value, k));
  const validCopy = copy => keys(copy, creativeKeys) &&
    creativeKeys.every(k => typeof copy[k] === "string") && hasCreative(copy);
  const r = project.briefReview;
  let revision = 0;
  if (!keys(r, ["status", "submission", "approvals"]) ||
      !["draft", "inReview", "approved"].includes(r.status) ||
      !(project.reviewWarning === null || typeof project.reviewWarning === "string") ||
      !Array.isArray(r.approvals) ||
      !r.approvals.every((a, i) => {
        if (!keys(a, ["number", "revision", "creative"]) || a.number !== i + 1 ||
            !Number.isInteger(a.revision) || a.revision <= revision ||
            a.revision > project.revision || !validCopy(a.creative)) return false;
        revision = a.revision;
        return true;
      }) ||
      (r.status === "inReview" ? !validCopy(r.submission) ||
        !sameCreative(r.submission, project) : r.submission !== null) ||
      (r.status === "approved" && (!r.approvals.length ||
        !sameCreative(r.approvals.at(-1).creative, project)))) {
    throw Error("Invalid brief review response. Reload before editing.");
  }
}
function copyText(content, current) {
  const empty = creativeKeys.filter(key => content[key] === "" && (!current || current[key] === ""));
  const fields = creativeKeys.filter(key => !empty.includes(key)).map(key => {
    const value = content[key];
    const changed = current && value !== current[key];
    return '<section class="review-field"><h3>' + creativeLabels[key] + '</h3>' +
      '<p>' + (value === "" ? '<em>Empty</em>' : esc(value)) + '</p>' +
      (changed ? '<strong>Current</strong><p>' +
        (current[key] === "" ? '<em>Cleared</em>' : esc(current[key])) + '</p>' : '') + '</section>';
  }).join("");
  return fields + (!current && empty.length ?
    '<p class="muted review-empty">Empty fields · ' + empty.map(key => creativeLabels[key]).join(", ") + '</p>' : "");
}
function reviewControls() {
  const r = p.briefReview;
  const disabled = reviewReloadRequired;
  const action = (name, label, extra = false) =>
    '<button type="button" data-a="brief-review-' + name + '"' +
    (disabled || extra ? ' disabled' : '') + '>' + label + '</button>';
  return '<div class="brief-review"><div class="row review-buttons">' +
    '<span class="review-status">' + ({draft: "Draft", inReview: "In Review", approved: "Approved"}[r.status]) + '</span>' +
    (r.status === "draft" ? action("submit", "Submit for review", !hasCreative(p)) :
     r.status === "inReview" ? action("request-changes", "Request changes") +
       action("inspect", "Approve this brief") : '') + '</div>' +
    '<p class="muted">Creative changes reopen review.</p>' +
    (p.reviewWarning ? '<p role="status">' + esc(p.reviewWarning) + '</p>' : '') + '</div>';
}
function approvalHistory() {
  const approvals = p.briefReview.approvals;
  if (!approvals.length) return "";
  return '<details class="approval-history"><summary>Approval history · ' + approvals.length + '</summary>' +
    [...approvals].reverse().map(a => '<details><summary>Approval ' + a.number +
      (a === approvals.at(-1) ? ' · Latest' : '') + ' · Revision ' + a.revision +
      '</summary>' + copyText(a.creative, p) + '</details>').join("") + '</details>';
}
function inspectReview() {
  if (saving || loading || editor || reviewReloadRequired || p.briefReview.status !== "inReview") return;
  reviewSession = { project: pid, revision: p.revision };
  $("dialog").innerHTML = '<div class="review-inspection"><h2>Approve submitted brief?</h2>' +
    '<p>Approval records this saved creative direction.</p>' + copyText(p.briefReview.submission) +
    '<div class="row spread"><button type="button" data-a="cancel">Cancel</button>' +
    '<button type="button" class="gold" data-a="brief-review-approve">Approve this brief</button></div></div>';
  $("dialog").showModal();
}
async function decideBrief(action) {
  if (loading || saving || editor || reviewReloadRequired) return;
  const project = pid, revision = p.revision;
  if (action === "approve" && (!reviewSession || reviewSession.project !== project ||
      reviewSession.revision !== revision)) return;
  if (action === "submit" ? p.briefReview.status !== "draft" || !hasCreative(p) :
      !["request-changes", "approve"].includes(action) || p.briefReview.status !== "inReview") return;
  const previous = p.briefReview, content = creativeContent(p);
  clearUndo();
  freezeEditor(true);
  try {
    const updated = await api("/save", {project, revision, op: "briefReview", action});
    if (pid !== project) return;
    validateProject(updated, project);
    const expected = {submit: "inReview", "request-changes": "draft", approve: "approved"}[action];
    const next = updated.briefReview;
    if (updated.revision !== revision + 1 || next.status !== expected ||
        !sameCreative(content, updated) ||
        next.approvals.length !== previous.approvals.length + (action === "approve" ? 1 : 0) ||
        !previous.approvals.every((a, i) => next.approvals[i].number === a.number &&
          next.approvals[i].revision === a.revision && sameCreative(next.approvals[i].creative, a.creative)) ||
        (action === "approve" && next.approvals.at(-1).revision !== updated.revision)) {
      throw Error("Unexpected review result.");
    }
    installProject(updated);
    reviewSession = null;
    $("dialog").close();
    notify("Brief review saved");
  } catch (err) {
    if (pid !== project) return;
    reviewReloadRequired = true;
    reviewSession = null;
    $("dialog").close();
    render();
    notify(err.message + " Reload the project before deciding again.");
  } finally {
    freezeEditor(false);
    if (pid === project) render();
  }
}
function editSection(id) {
  return `<button data-a="section-${id}" class="plain" aria-label="Edit ${sections[id][0]}"${reviewReloadRequired ? " disabled" : ""}>Edit</button>`;
}
function availableQuestions() {
  return p.openQuestions.filter(q => q.trim());
}
function questionList(questions) {
  return "<ol>" + questions.map(q => "<li><p>" + esc(q) + "</p></li>").join("") + "</ol>";
}
function workingArea() {
  const questions = availableQuestions();
  const legacy = p.openQuestionsReadOnly;
  const action = p.nextAction.trim();
  const isDefault = !p.nextActionExplicit &&
    ["Plan the first shot.", "Review the shot list and reference coverage."].includes(p.nextAction);
  const actionLabel = isDefault ? "Suggested next action" : "Next action";
  let questionContent = "<p class='muted'>No open questions recorded.</p>";
  if (legacy) {
    questionContent = "<p>Legacy non-text questions are read-only. Other sections can still be edited.</p>" +
      questionList(p.openQuestions);
  } else if (questions.length) {
    questionContent = `<p class="focused-question" id="focused-question" aria-live="polite">${esc(questions[questionIndex])}</p>
      <div class="question-controls">
      ${questions.length > 1 ? '<div class="row question-nav"><button data-a="browse-prev" aria-label="Previous question">←</button><button data-a="browse-next" aria-label="Next question">→</button></div>' : ""}
      <details><summary>All questions</summary>${questionList(p.openQuestions)}</details></div>`;
  }
  const questionBlock = `<div class="working-questions"><div class="row spread"><h2>Open questions</h2>
    <div class="row">${questions.length && !legacy ? `<span class="question-count" id="question-count">${questionIndex + 1} / ${questions.length}</span>` : ""}
    ${legacy ? "" : editSection("questions")}</div></div>${questionContent}</div>`;
  const actionBlock = `<div class="working-action"><div class="row spread"><h2>${actionLabel}</h2>${editSection("action")}</div>
    <p class="${action && !isDefault && !questions.length ? "focused-question" : "muted"}">${action ? esc(p.nextAction) : "No next action recorded."}</p></div>`;
  return '<div class="brief-working">' +
    (questions.length || legacy || !action || isDefault ? questionBlock + actionBlock : actionBlock + questionBlock) + '</div>';
}
function browseQuestion(delta) {
  if (p.openQuestionsReadOnly) return;
  const questions = availableQuestions();
  if (!questions.length) return;
  questionIndex = (questionIndex + delta + questions.length) % questions.length;
  $("#focused-question").textContent = questions[questionIndex];
  $("#question-count").textContent = (questionIndex + 1) + " / " + questions.length;
}
function briefSection(id) {
  const [title, fields] = sections[id];
  const content = Object.entries(fields).filter(([key]) =>
    key !== "desiredEmotionalResponse" && (Array.isArray(p[key]) ? p[key].length : p[key].trim())).map(([key, label]) => {
    const value = p[key];
    return (Object.keys(fields).length > 1 ? "<strong>" + label + "</strong>" : "") +
      (Array.isArray(value)
        ? value.map(x => "<p>" + esc(x) + "</p>").join("")
        : "<p>" + esc(value) + "</p>");
  }).join("");
  const prompt = id === "intent" ? "Add audience or intent." : "Not recorded.";
  return `<section class="brief-section"><div class="row spread"><h3>${title}</h3>${editSection(id)}</div><div>${content || "<p>" + prompt + "</p>"}</div></section>`;
}
function brief() {
  const delivery = p.delivery;
  const format = delivery.width && delivery.height ? esc(delivery.width) + " × " + esc(delivery.height) : "Resolution unset";
  const concept = p.brief.trim() ? p.brief : "";
  const long = concept.length > 550 || concept.split("\n").length > 8;
  const treatment = long
    ? `<div class="treatment"><p class="concept-text treatment-preview">${esc(concept.split("\n").slice(0, 8).join("\n").slice(0, 550))}…</p><details><summary>Read full treatment</summary><p class="concept-text">${esc(concept)}</p></details></div>`
    : `<p class="concept-text">${esc(concept || "Start with a sentence about your film.")}</p>`;
  const references = p.references.map(x => x.path
    ? '<a target="_blank" href="' + esc(x.path) + '"><img src="' + esc(x.path) + '" alt="">' + esc(x.label) + '</a>'
    : '<p>' + esc(x.label) + '</p>').join("") || "<p>No references recorded.</p>";
  return `<div class="brief-page"><div class="brief-opening"><div class="brief-lead">
    <div class="row brief-kicker"><p class="brief-eyebrow">Creative brief</p><p class="brief-meta">${duration(delivery.targetFrames)} · ${esc(delivery.fps)} fps · ${format}</p></div>
    <h1>${esc(p.title)}</h1>
    ${reviewControls()}
    <div class="row spread"><h2>Concept</h2>${editSection("concept")}</div>${treatment}
    ${p.desiredEmotionalResponse.trim() ? `<div class="row spread"><h2>Intended feeling</h2>${editSection("intent")}</div><p class="brief-feeling">${esc(p.desiredEmotionalResponse)}</p>` : ""}
    </div>${workingArea()}</div>
    ${["intent", "story", "image", "sound", "constraints", "continuity"].map(briefSection).join("")}
    <section class="brief-section"><h3>References</h3><div class="refs">${references}</div></section>
    ${briefSection("delivery")}
    ${approvalHistory()}
    <section class="brief-section"><h3>Actual delivery</h3><p>Target · ${clock(delivery.targetFrames)} at ${esc(delivery.fps)} fps · ${format}</p></section>
    </div>`;
}
function textArea(name, label, value) {
  // The extra newline protects a literal leading newline in HTML textareas.
  return '<label>' + label + '<textarea name="' + name + '" rows="4">\n' + esc(value) + '</textarea></label>';
}
function sectionModal(id) {
  if (loading || saving || reviewReloadRequired || (id === "questions" && p.openQuestionsReadOnly)) return;
  const [title, fields] = sections[id];
  editor = { project: pid, revision: p.revision, id, fields, originals: {}, questions: [], nextActionTouched: false };
  let controls = "";
  if (id === "questions") {
    controls = '<div id="question-list"></div><button type="button" data-a="question-add">Add question</button>';
  } else {
    controls = Object.entries(fields).map(([key, label]) =>
      textArea(key, label, key === "continuity" ? p.continuity.join("\n") : p[key] ?? "")).join("");
  }
  $("dialog").innerHTML = '<form id="section-editor"><h2>' + title + '</h2>' + controls +
    '<p id="editor-status" role="status"></p><div class="row spread"><button type="button" data-a="cancel">Cancel</button><button class="gold">Save</button></div></form>';
  if (id === "questions") {
    for (const question of p.openQuestions) addQuestion(question);
  } else {
    for (const key of Object.keys(fields)) {
      const control = $("dialog").querySelector('[name="' + key + '"]');
      editor.originals[key] = { original: p[key] ?? "", displayed: control.value };
    }
  }
  $("dialog").showModal();
}
function addQuestion(value = "", inserted = false) {
  const row = document.createElement("div");
  row.className = "question-row";
  row.innerHTML = textArea("question", "Question", value) +
    '<button type="button" data-a="question-remove">Remove question</button>';
  $("#question-list").append(row);
  const control = row.querySelector("textarea");
  const item = { row, control, original: value, displayed: control.value };
  editor.questions.push(item);
  if (inserted) control.focus();
}
function editorPatch() {
  if (!editor) return {};
  if (editor.id === "questions") {
    const list = editor.questions.map(q => q.control.value === q.displayed ? q.original : q.control.value);
    return JSON.stringify(list) === JSON.stringify(p.openQuestions) ? {} : { openQuestions: list };
  }
  const patch = {};
  for (const [key, entry] of Object.entries(editor.originals)) {
    const value = $("dialog").querySelector('[name="' + key + '"]').value;
    if (value !== entry.displayed || (key === "nextAction" && editor.nextActionTouched)) {
      patch[key] = key === "continuity" ? value.split("\n").map(x => x.trim()).filter(Boolean) : value;
    }
  }
  return patch;
}
function showEditorStatus(message) {
  $("#editor-status").textContent = message;
}
function discardEditor() {
  if (saving || loading) return false;
  if (editor && Object.keys(editorPatch()).length && !confirm("Discard unsaved brief edits?")) return false;
  if (feedbackDraft && !confirm("Discard feedback draft?")) return false;
  feedbackDraft = null;
  editor = null;
  reviewSession = null;
  $("dialog").close();
  return true;
}
function freezeEditor(locked) {
  saving = locked;
  $("main").inert = $("nav").inert = locked;
  $("dialog").querySelectorAll("button, textarea, input").forEach(el => el.disabled = locked);
  $("#projects").disabled = locked;
  document.querySelectorAll(".review-buttons button").forEach(el => {
    if (locked) { el.dataset.wasDisabled = String(el.disabled); el.disabled = true; }
    else if (el.dataset.wasDisabled !== undefined) {
      el.disabled = el.dataset.wasDisabled === "true"; delete el.dataset.wasDisabled;
    }
  });
}
async function submitSection() {
  if (saving || loading || reviewReloadRequired || !editor || editor.reloadRequired) return;
  const patch = editorPatch();
  if (!Object.keys(patch).length) {
    editor = null;
    $("dialog").close();
    return;
  }
  const session = editor;
  const body = JSON.stringify({project: session.project, revision: session.revision, op: "briefPatch", patch});
  if (new TextEncoder().encode(body).length > 65536) {
    showEditorStatus("Request exceeds 65,536 bytes. Shorten or split the edit.");
    return;
  }
  clearUndo();
  freezeEditor(true);
  showEditorStatus("Saving…");
  const controller = new AbortController();
  let timeout;
  try {
    const result = await Promise.race([
      (async () => {
        const r = await fetch("/save", { method: "POST", headers: {"Content-Type": "application/json"}, body, signal: controller.signal });
        const record = await r.json();
        if (!r.ok) throw Error(record.error);
        return record;
      })(),
      new Promise((_, reject) => { timeout = setTimeout(() => { controller.abort(); reject(Error("Save timed out.")); }, 10000); })
    ]);
    if (editor !== session || pid !== session.project) return;
    installProject(result);
    editor = null;
    $("dialog").close();
    notify("Saved to " + p.title);
  } catch (err) {
    session.reloadRequired = true;
    showEditorStatus(err.message + " The server may have saved the change. Copy your draft before reloading the project.");
    const status = $("#editor-status");
    if (!status.querySelector("button")) {
      const reload = document.createElement("button");
      reload.type = "button";
      reload.dataset.a = "reload";
      reload.textContent = "Reload project";
      status.append(" ", reload);
    }
  } finally {
    clearTimeout(timeout);
    freezeEditor(false);
    if (editor?.reloadRequired) $("dialog").querySelector('button.gold').disabled = true;
  }
}
function modal(op) {
  if (loading || saving || reviewReloadRequired) return;
  const s = op === "edit" ? current() : null;
  const input = (name, label, value = "", type = "text") =>
    `<label>${label}<input required type="${type}" name="${name}" value="${esc(value)}"></label>`;
  const area = (name, label, value) =>
    `<label>${label}<textarea name="${name}" rows="5">${esc(value)}</textarea></label>`;
  $("dialog").innerHTML =
    `<form id="${op}"><h2>${{ new: "New project", edit: "Edit shot", add: "New shot", brief: "Edit brief" }[op]}</h2>
 ${op === "new" ? input("title", "Title") + input("project", "Folder ID · lowercase, hyphens allowed") + input("fps", "Frames per second", 24, "number") + input("seconds", "Target seconds", 60, "number") + area("brief", "Brief", "") : input("title", "Shot title", s?.title) + input("frames", "Frames at " + p.delivery.fps + " fps", s?.frames || 3 * p.delivery.fps, "number") + area("direction", "Action and camera", s?.direction)}
 <div class="row spread"><button type="button" data-a="cancel">Cancel</button><button class="gold">Save</button></div></form>`;
  const originals = op === "edit" ? { title: s.title, direction: s.direction } : {};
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
  if (saving) return;
  if (a === "reload") return load(pid || $("#projects").value);
  if (loading) return;
  if (a === "cancel") return discardEditor();
  if (feedbackDraft) {
    if (a === "feedback-scope" && !reviewReloadRequired && feedbackDraft.take !== null) {
      feedbackDraft.id = feedbackDraft.id === null ? feedbackDraft.take : null;
      updateFeedbackScope();
    }
    return;
  }
  if (a.startsWith("brief-review-")) {
    if (editor) return;
    const action = a.slice(13);
    return action === "inspect" ? inspectReview() : decideBrief(action);
  }
  if (editor) {
    if (a === "question-add") addQuestion("", true);
    else if (a === "question-remove") {
      const row = e.target.closest(".question-row");
      editor.questions = editor.questions.filter(q => q.row !== row);
      row.remove();
    } else if (!discardEditor()) return;
    if (a.startsWith("question-")) {
      if (!editor.reloadRequired) showEditorStatus(Object.keys(editorPatch()).length ? "Unsaved edits" : "");
      return;
    }
  }
  if (a.startsWith("section-")) return sectionModal(a.slice(8));
  if (["new", "edit", "add"].includes(a)) return modal(a);
  if (a === "browse-prev" || a === "browse-next") return browseQuestion(a === "browse-prev" ? -1 : 1);
  if (a === "add-feedback") return feedbackModal();
  if (a === "preview" || a === "chosen") {
    const s = current();
    const raw = e.target.closest("[data-a]").dataset.take;
    const target = a === "chosen" ? selectedTake(s)?.id : raw ? JSON.parse(raw) : null;
    if (typeof target !== "string" || !context(p, s.id, target)) return notify("Take target is missing or ambiguous.");
    tid = target; mode = "Take"; moreOpen = false;
    render();
    $('.take-card[aria-pressed="true"]')?.focus?.({preventScroll: true});
    return;
  }
  if (a === "more") { moreOpen = !moreOpen; return render(); }
  if (pickerOps.includes(a)) {
    if (a === "undo") {
      if (!undoEdit || undoEdit.shot !== current()?.id || undoEdit.revision !== p.revision) return;
      return save(a, {id: undoEdit.id}).catch(err => notify(err.message));
    }
    if (mode !== "Take" || !validTake(current(), tid)) return;
    return save(a, {id: tid}).catch(err => notify(err.message));
  }
  if (a === "feedback-context") {
    const dataset = e.target.closest("[data-a]").dataset;
    const shot = JSON.parse(dataset.shot);
    const take = dataset.take === undefined ? null : JSON.parse(dataset.take);
    const s = context(p, shot, take);
    if (!s) return;
    if (tab !== 0 || current() !== s) clearUndo();
    moreOpen = false;
    tab = 0;
    index = p.shots.indexOf(s);
    tid = take ?? chosen(s)?.id;
    mode = "Take";
    render();
    window.scrollTo?.(0, 0);
    return;
  }
  if (a.startsWith("feedback-")) return save("feedbackTransition", {
    item: Number(e.target.closest("[data-a]").dataset.item), action: a.slice(9)
  });
  if (a.startsWith("tab")) {
    const next = +a.slice(3);
    if (tab === 2 && next !== tab) questionIndex = 0;
    if (tab !== next) clearUndo();
    moreOpen = false;
    tab = next;
  }
  else if (a.startsWith("jump")) return jump(+a.slice(4));
  else if (["prev", "next"].includes(a))
    return jump(
      (index + (a === "next" ? 1 : -1) + p.shots.length) % p.shots.length,
    );
  else if (["Take", "Storyboard", "Previs"].includes(a)) { mode = a; moreOpen = false; }
  else if (["select", "mix", "export"].includes(a))
    return save(a, { id: a === "mix" ? mix : a === "export" ? film : tid });
  else if (mode === "Take" && validTake(current(), tid) &&
      (current().selected == null || selectedTake(current())))
    return save("review", { id: tid, status: a }).catch(err => notify(err.message));
  render();
};
document.onchange = (e) => {
  const v = e.target.value;
  if (saving) { if (e.target.id === "projects") e.target.value = pid; return; }
  if (loading && e.target.id !== "projects") return;
  if (feedbackDraft && e.target.id !== "projects") return;
  switch (e.target.id) {
    case "projects":
      return load(v);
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
  if (saving || loading || reviewReloadRequired) return;
  if (feedbackDraft && e.target.id !== "feedback-editor") return;
  if (e.target.id === "section-editor") return submitSection();
  const op = e.target.id,
    d = Object.fromEntries(new FormData(e.target));
  try {
    if (op === "new") {
      freezeEditor(true);
      try {
        await api("/create", d);
      } finally {
        freezeEditor(false);
      }
      await load(d.project);
    } else if (op === "feedback-editor") {
      const draft = feedbackDraft;
      const note = d.note.replace(/^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g, "");
      if (!draft || !note || [...note].length > 4000) throw Error("Enter feedback text (up to 4000 characters).");
      const op = e.submitter?.value === "correction" ? "correction" : "note";
      if (op === "correction" && draft.id === null) throw Error("Correction requires a take target.");
      if (!await save(op, {note, shot: draft.shot, id: draft.id}, draft)) return;
      feedbackDraft = null;
    }
    else if (op === "edit") {
      for (const [key, { original, displayed }] of Object.entries(initialEditor)) {
        if (d[key] === displayed) d[key] = original;
      }
      await save("plan", { ...d, frames: +d.frames });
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
document.oninput = (e) => {
  if (!editor || saving) return;
  if (e.target.name === "nextAction") editor.nextActionTouched = true;
  if (!editor.reloadRequired) showEditorStatus(Object.keys(editorPatch()).length ? "Unsaved edits" : "");
};
$("dialog").oncancel = (e) => {
  if (saving || editor || reviewSession || feedbackDraft) { e.preventDefault(); discardEditor(); }
};
window.onbeforeunload = (e) => {
  if (saving || feedbackDraft || (editor && Object.keys(editorPatch()).length)) {
    e.preventDefault();
    e.returnValue = "";
  }
};
window.onunhandledrejection = (e) => notify(e.reason.message);
load();
