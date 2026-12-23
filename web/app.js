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
  expanded = false,
  preset = "Mix",
  sourcePreferences = new Map(),
  mixVolume = 1,
  mixContext,
  preferenceSessions = new Map(),
  preferenceStorageFailed = false,
  unavailableShot,
  film,
  mix,
  timer,
  initialEditor,
  editor,
  loading = false,
  loadSequence = 0,
  saving = false,
  questionIndex = 0,
  drafts = new Map(),
  mediaReady = false,
  historyOpen = false,
  undoEdit,
  fixTarget = null, closedHere = {place: "", ids: new Set()}, directionOpen = false,
  reviewSession,
  reviewReloadRequired = false,
  updateBlocked = false, updateEpoch = 0, updatePending = false, updateTimer,
  updateFailures = 0, newTakes = new Set(), outdatedMedia = false, briefForm,
  composing = false, pressedRevision, screeningStems = new Map();
const writesBlocked = () => reviewReloadRequired || updateBlocked;
const takeKey = (shot,take) => JSON.stringify([shot,take]);
function stemEntries(records) {
  const occurrences = new Map();
  return records.map(stem => {
    if (stem.id != null) return [JSON.stringify(["id",stem.id]),stem];
    const base = JSON.stringify(["legacy",stem.label,stem.path]);
    const occurrence = occurrences.get(base) || 0;
    occurrences.set(base,occurrence+1);
    return [JSON.stringify([base,occurrence]),stem];
  });
}
const newMarker = (shot,take) => newTakes.has(takeKey(shot,take)) ? '<span class="new-badge">New</span>' : "";
function stopUpdates() { updateEpoch++; clearTimeout(updateTimer); }
function scheduleUpdate(delay = 2000) {
  clearTimeout(updateTimer);
  if (pid && !document.hidden) updateTimer = setTimeout(checkUpdates, delay);
}
function updateStatus() {
  const status = $("#update-status");
  const message = updateBlocked ? "Project updates unavailable. Saving paused." : "";
  if (status) status.textContent = message;
  const dialogue = $("dialog");
  if (dialogue.open) {
    let notice = dialogue.querySelector("#dialog-update-status");
    if (!notice) {
      notice = document.createElement("p");
      notice.id = "dialog-update-status";
      notice.setAttribute("role","status");
      dialogue.prepend(notice);
    }
    notice.textContent = message;
    const submit = dialogue.querySelector("button.gold");
    if (submit) submit.disabled = writesBlocked() || !!editor?.stale || !!editor?.reloadRequired ||
      (briefForm && briefForm.revision !== p.revision) || false;
    const continuation = dialogue.querySelector('[data-a="continue-section"]');
    if (continuation) continuation.disabled = writesBlocked();
  }
}
async function checkUpdates() {
  if (document.hidden || !pid || loading || saving || updatePending) return scheduleUpdate();
  const opening = updateEpoch, project = pid, revision = p.revision;
  updatePending = true;
  try {
    const snapshot = await api("/project/" + encodeURIComponent(project));
    if (opening !== updateEpoch || loading || saving || project !== pid) return;
    validateProject(snapshot, project);
    validateUpdateMedia(snapshot);
    if (snapshot.revision < revision) throw Error("Project revision regressed");
    const wasBlocked = updateBlocked;
    updateBlocked = false;
    updateFailures = 0;
    if (snapshot.revision > revision) {
      const previous = {p,index,questionIndex,unavailableShot,outdatedMedia};
      try { applyUpdate(snapshot); }
      catch (err) {
        ({p,index,questionIndex,unavailableShot,outdatedMedia} = previous);
        throw err;
      }
    }
    else {
      let refreshed = false;
      for (const draft of drafts.values()) if (!draft.error && !reviewReloadRequired &&
          draft.revision !== revision && draft.reread !== revision) {
        draft.reread = revision; refreshed = true;
      }
      if (wasBlocked || refreshed) render(true);
    }
  } catch (err) {
    if (opening !== updateEpoch || loading || saving || project !== pid) return;
    updateBlocked = true;
    updateFailures++;
    render(true);
  } finally {
    updatePending = false;
    updateStatus();
    scheduleUpdate(Math.min(10000, 2000 * 2 ** updateFailures));
  }
}
function validateUpdateMedia(snapshot) {
  const media = value => value == null || (typeof value === "string" &&
    value.startsWith("/media/" + snapshot.project + "/") &&
    /^[a-f0-9]{64}$/.test(value.split("/").at(-1)) &&
    value.split("/").length === 4);
  const string = value => typeof value === "string";
  const clips = (records, optionalId = false) => records.every(x =>
    string(x.label) && media(x.path) && ((optionalId && x.id == null) || (string(x.id) && x.id.trim()))) &&
    new Set(records.filter(x => x.id != null).map(x => x.id)).size === records.filter(x => x.id != null).length;
  const selection = (records,id) => id == null || (string(id) && records.some(item => item.id === id));
  if (!clips(snapshot.references,true) || !clips(snapshot.exports) ||
      !clips(snapshot.audio.mixes) || !clips(snapshot.audio.stems,true) ||
      !selection(snapshot.exports,snapshot.selectedExport) ||
      !selection(snapshot.audio.mixes,snapshot.audio.selectedMix) ||
      !snapshot.exports.every(x => ["approved","unreviewed","rejected","changes"].includes(x.status) &&
        (x.mix === "" || selection(snapshot.audio.mixes,x.mix))) ||
      !snapshot.shots.every(shot => string(shot.title) && string(shot.direction) &&
        Number.isInteger(shot.frames) && shot.frames > 0 &&
        media(shot.storyboard) && media(shot.previs) &&
        shot.takes.every(take => media(take.path) && media(take.poster) &&
          Number.isFinite(take.seconds) && take.seconds >= 0 &&
          (take.status === undefined || string(take.status))) &&
        shot.notes.every(note => string(note.text) && (note.take == null || string(note.take)))) ||
      !Object.values(snapshot.bumpers || {}).every(Number.isFinite)) {
    throw Error("Invalid project contents. Reload before editing.");
  }
}
function markArrivals(before,snapshot) {
  let arrivals = 0;
  for (const shot of snapshot.shots) for (const take of shot.takes) {
    if (!context(before,shot.id,take.id) && context(snapshot,shot.id,take.id)) {
      newTakes.add(takeKey(shot.id,take.id)); arrivals++;
    }
  }
  for (const key of newTakes) if (!context(snapshot,...JSON.parse(key))) newTakes.delete(key);
  return arrivals;
}
function applyUpdate(snapshot) {
  const before = p, oldShot = current(), question = availableQuestions()[questionIndex];
  const oldSource = mode === "Take" ? find(oldShot?.takes || [],tid)?.path :
    mode === "Previs" ? oldShot?.previs : oldShot?.storyboard;
  const arrivals = markArrivals(before,snapshot);
  clearUndo();
  if (reviewSession) {
    reviewSession = null; $("dialog").close();
    notify("Project changed. Inspect the current submission again.");
  }
  if (editor) refreshEditor(snapshot);
  if (briefForm && briefForm.revision !== snapshot.revision) {
    $("dialog").querySelector("button.gold").disabled = true;
    $("dialog").querySelector("#shot-form-status").textContent = "Project changed. Copy your input and reopen this form.";
  }
  p = snapshot;
  const shotId = unavailableShot ?? oldShot?.id;
  index = p.shots.findIndex(s => s.id === shotId && context(p,shotId,null));
  unavailableShot = index < 0 ? shotId : undefined;
  const nextSource = mode === "Take" ? find(current()?.takes || [],tid)?.path :
    mode === "Previs" ? current()?.previs : current()?.storyboard;
  if (expanded && oldSource && oldSource !== nextSource) outdatedMedia = true;
  if (tab === 1) {
    for (const [key,stem] of [...stemEntries(before.audio.stems),...stemEntries(snapshot.audio.stems)]) {
      if (!screeningStems.has(key)) screeningStems.set(key,stem);
    }
  }
  if (tab === 1 && (find(before.exports,film)?.path !== find(p.exports,film)?.path ||
      find(before.audio.mixes,mix)?.path !== find(p.audio.mixes,mix)?.path)) outdatedMedia = true;
  questionIndex = Math.max(0,availableQuestions().indexOf(question));
  for (const draft of drafts.values()) if (!draft.error && !reviewReloadRequired && draft.revision !== p.revision) draft.reread = p.revision;
  render(true);
  if (arrivals) notify(arrivals === 1 ? "New take attached" : arrivals + " new takes attached");
}

const find = (a, id) => a.find((x) => x.id === id),
  current = () => p.shots[index],
  selectedTake = s => s.selected != null && context(p, s.id, s.selected) &&
    find(s.takes, s.selected)?.status === "approved" ? find(s.takes, s.selected) : null,
  chosen = s => selectedTake(s) || s.takes.at(-1);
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
const mutationActions = new Set(["new", "edit", "add", "mix", "export", ...pickerOps]);
const btn = (a, t, c = "") =>
  `<button type="button" data-a="${a}" class="${c}"${(writesBlocked() || (outdatedMedia && ["mix","export",...pickerOps].includes(a))) && mutationActions.has(a) ? " disabled" : ""}>${t}</button>`;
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
    ? `<video controls playsinline preload="auto" ${poster ? 'poster="' + esc(poster) + '"' : ""} src="${esc(src)}"></video>`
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
  if (!records(project.feedback) ||
      new Set(project.feedback.map(x => x.id)).size !== project.feedback.length ||
      !project.feedback.every(x => Number.isInteger(x.id) && x.id > 0 &&
        x.id === x.createdRevision && x.id <= project.revision &&
        ["open", "deferred", "resolved", "discarded"].includes(x.state) &&
        ["correction", "flag"].includes(x.kind) && typeof x.text === "string" &&
        creativeNonblank.test(x.text) && x.take != null && context(project, x.shot, x.take))) {
    throw Error("Invalid feedback response. Reload before editing.");
  }
}
function installProject(project, newProject, inPlace = false) {
  validateProject(project, newProject ?? pid);
  const previous = { p, pid, index, tab, mode, tid, film, mix, questionIndex, reviewReloadRequired, expanded, preset, unavailableShot, sourcePreferences, preferenceStorageFailed };
  try {
    p = project;
    questionIndex = 0;
    if (newProject !== undefined) {
      reviewReloadRequired = false;
      pid = newProject;
      if (newProject !== previous.pid) tab = p.shots.length ? 0 : 2;
      film = p.selectedExport || p.exports[0]?.id;
      mix = p.audio.selectedMix || (!film && p.audio.mixes[0]?.id) || "";
      tid = undefined;
      index = 0; expanded = false; preset = "Mix"; unavailableShot = undefined;
      readPreferences(); render();
    } else {
      const previousShot = unavailableShot ?? previous.p.shots[previous.index]?.id;
      const nextIndex = context(p,previousShot,null) ? p.shots.findIndex(s => s.id === previousShot) : -1;
      if (nextIndex !== -1) {
        index = nextIndex; unavailableShot = undefined;
        if (mode !== "Take" && previous.tid === undefined && !previous.p.shots[previous.index]?.takes.length && current().takes.length)
          tid = chosen(current())?.id;
      }
      else { unavailableShot = previousShot; index = -1; }
      render(inPlace);
    }
  } catch (err) {
    ({ p, pid, index, tab, mode, tid, film, mix, questionIndex, reviewReloadRequired, expanded, preset, unavailableShot, sourcePreferences, preferenceStorageFailed } = previous);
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
  if (saving || loading || writesBlocked() || (outdatedMedia && (draft || pickerOps.includes(op) || ["mix","export"].includes(op)))) return;
  const project = draft?.project ?? pid;
  const revision = draft?.revision ?? p.revision;
  const picker = pickerOps.includes(op);
  const shot = current();
  const take = picker && find(shot.takes, fields.id);
  const before = picker && take && {selected: shot.selected ?? null, status: take.status};
  const expected = picker && take && pickerExpected(op, shot, take);
  if (picker && (!expected || !validTake(shot, fields.id) ||
      (shot.selected != null && !selectedTake(shot)))) return notify("Invalid take choice or target. Repair or reload the project.");
  clearUndo();
  freezeEditor(true);
  try {
    if (draft && (draft !== activeDraft() || project !== pid ||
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
    if (draft) {
      const result = context(updated, draft.shot, draft.id);
      if (!result || !sameDecisions(result, draft))
        throw Error("Unexpected feedback decision result.");
    }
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
    if (op === "feedbackTransition") {
      const item = find(updated.feedback || [], fields.item);
      if (item?.state !== {discard: "discarded", resolve: "resolved", reopen: "open"}[fields.action])
        throw Error("Unexpected feedback result.");
    }
    if (picker) {
      const result = context(updated, shot.id, fields.id);
      if (!result || (result.selected ?? null) !== expected.selected ||
          find(result.takes, fields.id)?.status !== expected.status ||
          (expected.selected !== null && (!context(updated, shot.id, expected.selected) ||
            find(result.takes, expected.selected)?.status !== "approved")))
        throw Error("Unexpected take decision. Reload before retrying.");
    }
    const key = draft && draftKey(draft.shot, draft.id);
    if (draft) { drafts.delete(key); fixTarget = null; }
    if (op === "feedbackTransition") closedHere.ids[fields.action === "reopen" ? "delete" : "add"](fields.item);
    // Feedback never touches the footage, so keep the open player and its position.
    try { installProject(updated, undefined, !!draft || op === "feedbackTransition"); }
    catch (err) {
      if (draft) drafts.set(key, draft);
      throw err;
    }
    if (draft && $("#feedback-text")) {
      $("#feedback-text").value = activeDraft()?.text ?? "";
      updateMediaControls();
    }
    if (picker && op !== "undo") {
      undoEdit = {id: fields.id, shot: shot.id, revision: updated.revision, before};
      render();
    }
    notify("Saved to " + p.title);
    return true;
  } catch (err) {
    {
      reviewReloadRequired = true;
      render();
      if (draft) { draft.error = err.message; render(); }
    }
    throw err;
  } finally {
    freezeEditor(false);
    if (tab === 0) updateMediaControls();
    // The pressed button was replaced by its opposite. Keep the keyboard on that request.
    if (op === "feedbackTransition") $(`button.note-act.main[data-item="${Number(fields.item)}"]`)?.focus?.({preventScroll: true});
  }
}
async function load(id) {
  if (saving || (id !== pid && drafts.size && !confirm("Discard feedback drafts if project switch succeeds?")) || (editor && (Object.keys(editorPatch()).length || editor.previousWording)
      && !confirm("Discard unsaved brief edits if the project reload succeeds?"))) {
    $("#projects").value = pid;
    return;
  }
  if (reviewReloadRequired && !id) id = pid;
  stopUpdates();
  clearUndo();
  const sequence = ++loadSequence;
  loading = true;
  $("main").inert = $("nav").inert = true;
  $("dialog").inert = true;
  let list, next;
  try {
    list = await api("/projects");
    next = id || list[0]?.id;
    if (reviewReloadRequired && next !== pid) {
      if (sequence !== loadSequence) return;
      // Resolve the affected project's uncertain decision before leaving it.
      // A failed recovery read must not prevent access to a healthy project.
      try {
        validateProject(await api("/project/" + encodeURIComponent(pid)), pid);
      } catch (err) {
        if (drafts.size) throw err;
        if (sequence === loadSequence) notify("Could not reload the prior project. " + err.message);
      }
      if (sequence !== loadSequence) return;
    }
    const project = next ? await api("/project/" + encodeURIComponent(next)) : null;
    if (sequence !== loadSequence) return;
    const projectOptions = options(list, next, (x) => x.title);
    if (next) {
      if (next === pid && p) {
        validateProject(project,next);
        validateUpdateMedia(project);
        if (project.revision < p.revision) throw Error("Project revision regressed");
        const previousProject = p;
        outdatedMedia = false;
        closedHere.place = "";
        installProject(project);
        const arrivals = markArrivals(previousProject,project);
        if (arrivals) notify(arrivals === 1 ? "New take attached" : arrivals + " new takes attached");
        updateBlocked = false;
        reviewReloadRequired = false;
        for (const draft of drafts.values()) draft.reread = project.revision;
        render();
      } else {
        installProject(project, next);
        updateBlocked = false; newTakes.clear(); outdatedMedia = false;
        drafts.clear(); fixTarget = null;
        render();
      }
    } else {
      pid = next;
      p = null;
      $("nav").innerHTML = "";
      $("main").innerHTML =
        "<h1>Plan your first film</h1>" + btn("new", "New project", "gold");
    }
    briefForm = null;
    if (reviewSession) $("dialog").close();
    reviewSession = null;
    $("#projects").innerHTML = projectOptions;
    if (editor) {
      editor = null;
      $("dialog").close();
    }
  } catch (err) {
    if (sequence !== loadSequence) return;
    if (p) {
      const failedCurrentRead = (next ?? id) === pid;
      if (failedCurrentRead) updateBlocked = true;
      $("#projects").value = pid;
      render(failedCurrentRead);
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
      scheduleUpdate();
    }
  }
}
const sourceModes = ["Storyboard", "Previs", "Take"];
const sourceLabels = {Storyboard:"Storyboard", Previs:"Pre-vis", Take:"Film pick"};
const preferenceKey = () => "backlot.shot-sources." + pid;
function readPreferences() {
  const session = preferenceSessions.get(pid);
  if (session) {
    sourcePreferences = session.preferences;
    preferenceStorageFailed = session.failed;
    return;
  }
  sourcePreferences = new Map();
  preferenceStorageFailed = false;
  try {
    const raw = localStorage.getItem(preferenceKey());
    let entries;
    try { entries = JSON.parse(raw || "[]"); } catch (_) { return; }
    if (Array.isArray(entries)) for (const entry of entries) {
      if (Array.isArray(entry) && entry.length === 2 && context(p,entry[0],null) &&
          sourceModes.includes(entry[1])) sourcePreferences.set(...entry);
    }
  } catch (_) { preferenceStorageFailed = true; }
  finally { preferenceSessions.set(pid, {preferences:sourcePreferences, failed:preferenceStorageFailed}); }
}
function setPreference(s, source) {
  if (preset !== "Mix" || !context(p,s?.id,null) || !sourceModes.includes(source)) return;
  sourcePreferences.set(s.id,source);
  try {
    localStorage.setItem(preferenceKey(),JSON.stringify([...sourcePreferences].filter(([id]) => context(p,id,null))));
    preferenceStorageFailed = false;
  } catch (_) { preferenceStorageFailed = true; }
  preferenceSessions.set(pid, {preferences:sourcePreferences, failed:preferenceStorageFailed});
}
function tileSource(s) {
  if (preset !== "Mix") return preset === "Boards" ? "Storyboard" : preset;
  return (context(p,s.id,null) && sourcePreferences.get(s.id)) || (selectedTake(s) ? "Take" : s.previs ? "Previs" : s.storyboard ? "Storyboard" : "Take");
}
function followSource(s) {
  mode = tileSource(s);
  tid = selectedTake(s)?.id;
  // Open on footage rather than a reference while nothing is chosen, so feedback stays in view.
  if (preset !== "Mix" || s.selected != null || (sourcePreferences.get(s.id) ?? "Take") !== "Take") return;
  const takes = s.takes.filter(t => validTake(s,t.id));
  const reviewed = takes.filter(t => t.status === "changes" || s.notes.some(n => n.take === t.id) ||
    p.feedback.some(x => x.shot === s.id && x.take === t.id));
  const take = reviewed.at(-1) ?? takes.at(-1);
  if (take) { mode = "Take"; tid = take.id; }
}
function revealTile(focus = false) {
  const tile = $(`.shot-tile[data-a="jump${index}"]`);
  tile?.scrollIntoView?.({block:"nearest",inline:"nearest"});
  if (focus) tile?.focus?.({preventScroll:true});
}
function collapse() {
  outdatedMedia = false;
  expanded = false; historyOpen = false; directionOpen = false;
  render(); revealTile(true);
}
function jump(n, toggle = false) {
  if (!p.shots[n]) return;
  if (expanded && n === index && toggle) return collapse();
  if (expanded && n === index && !outdatedMedia) return;
  outdatedMedia = false;
  if (n !== index) clearUndo();
  directionOpen = false;
  index = n; expanded = true; unavailableShot = undefined;
  followSource(current());
  if (mode === "Take") newTakes.delete(takeKey(current().id,tid));
  historyOpen = false;
  render(); revealTile();
}
function render(inPlace = false) {
  if (outdatedMedia) inPlace = true;
  keepClosedInPlace();
  if (tab === 1 && !inPlace) screeningStems = new Map(stemEntries(p.audio.stems));
  // Shown in the order of the work. The numbers are the pages' fixed IDs.
  const navigation = [[2,"Brief"], [0,"Shots"], [1,"Film & sound"], [3,"Feedback"]]
    .map(([i, x]) => btn("tab" + i, x, i === tab ? "active" : ""))
    .join("");
  const total =
    p.shots.reduce((a, s) => a + s.frames, 0) +
    Object.values(p.bumpers || {}).reduce((a, b) => a + b, 0);
  const count = p.shots.filter(s => selectedTake(s)).length;
  const content =
    '<div id="update-status" role="status">' + (updateBlocked ? "Project updates unavailable. Saving paused." : "") + '</div>' +
    (outdatedMedia ? '<p id="playback-outdated" role="status">Playback source outdated or unavailable. Choose a source again before deciding.</p>' : "") +
    (reviewReloadRequired ? '<p id="review-reload" role="alert" class="review-reload">Save result uncertain. Reload the project before making changes. ' +
      btn("reload", "Reload project") + "</p>" : "") +
    (tab === 2 || tab === 0 ? "" : `<div class="row spread intro"><h1>${esc(p.title)}</h1><div class="stats">${count} / ${p.shots.length} selected　 ·　 ${p.delivery.fps} fps　 ·　 ${clock(total)} ${total === p.delivery.targetFrames ? "" : " / " + clock(p.delivery.targetFrames)}</div></div>`) +
    [shots, screening, brief, feedback][tab]() + orphanDrafts();
  if (!inPlace) document.querySelectorAll("video,audio").forEach((el) => el.pause());
  document.title = p.title + " · Backlot";
  if (!inPlace) $("nav").innerHTML = navigation;
  const gridScroll = $("#shot-list")?.scrollTop || 0;
  const oldStrip = $("#takes"), stripShot = oldStrip?.dataset?.shot, stripScroll = oldStrip?.scrollLeft;
  if (inPlace) {
    const template = document.createElement("template");
    template.innerHTML = content;
    const focused = document.activeElement;
    const selection = typeof focused?.selectionStart === "number" ?
      [focused.selectionStart,focused.selectionEnd,focused.selectionDirection] : null;
    patchChildren($("main"), template.content);
    if (focused?.isConnected && document.activeElement !== focused) {
      focused.focus({preventScroll:true});
      if (selection) focused.setSelectionRange(...selection);
    }
  } else $("main").innerHTML = content;
  if ($("#shot-list")) $("#shot-list").scrollTop = gridScroll;
  if (tab === 0) {
    const text = $("#feedback-text");
    if (!inPlace && text && activeDraft()) text.value = activeDraft().text;
    if (!inPlace) mediaReady = false;
    const player = $("#shot-video")?.querySelector?.("video");
    if (player && !inPlace) {
      const update = () => {
        if (!player.isConnected) return;
        mediaReady = !player.error && player.readyState >= 2 && player.videoWidth > 0;
        if (player.error || (player.readyState >= 1 && !player.videoWidth)) player.replaceWith(document.createTextNode("Media unavailable"));
        updateMediaControls();
      };
      player.addEventListener("loadedmetadata", update);
      player.addEventListener("canplay", update);
      player.addEventListener("loadeddata", update);
      player.addEventListener("error", update);
      update();
    }
    bindTileMedia();
    fitDirection();
    const board = $("#shot-video")?.querySelector?.("img");
    if (board) board.addEventListener("error", () => board.replaceWith(document.createTextNode("Storyboard unavailable")));
    updateMediaControls();

  }
  if (tab === 0 && !inPlace) {
    const rail = $("#takes"), card = $('.take-card[aria-pressed="true"]');
    if (rail?.dataset && rail.dataset.shot === stripShot) rail.scrollLeft = stripScroll;
    if (rail?.getBoundingClientRect && card?.getBoundingClientRect) {
      const visible = rail.getBoundingClientRect(), target = card.getBoundingClientRect();
      if (target.right > visible.right) rail.scrollLeft += target.right - visible.right;
      else if (target.left < visible.left) rail.scrollLeft -= visible.left - target.left;
    }
  }
  if (tab === 3) bindTileMedia();
  $("header button[data-a=new]").disabled = writesBlocked();
  if (tab !== 1) { if (!cutOpen) stopMix(); }
  else if (!inPlace) sync();
}
function nodeKey(node) {
  if (node.nodeType !== 1) return "";
  return node.id || node.dataset.stable || (node.matches(".shot-tile") ? "tile" : "") || (node.dataset.a && JSON.stringify([
    node.dataset.a, node.dataset.take, node.dataset.shot, node.dataset.item
  ])) || "";
}
function patchChildren(parent, replacement) {
  let cursor = parent.firstChild;
  for (const next of [...replacement.childNodes]) {
    const key = nodeKey(next);
    const match = node => node.nodeType === next.nodeType &&
      node.nodeName === next.nodeName && nodeKey(node) === key;
    let old = cursor && match(cursor) ? cursor : key ?
      [...parent.childNodes].find(match) : null;
    if (!old) {
      parent.insertBefore(next, cursor);
      continue;
    }
    if (old !== cursor) parent.insertBefore(old,cursor);
    cursor = old.nextSibling;
    if (old.nodeType === 3) {
      if (old.data !== next.data) old.data = next.data;
      continue;
    }
    if (old.nodeType !== 1) continue;
    if (old.id === "shot-video" || old.id === "film-viewer" || (tab === 1 && old.matches("video,audio"))) continue;
    if (old.matches("textarea,input")) continue;
    for (const attribute of [...old.attributes]) {
      if (attribute.name !== "open" && !next.hasAttribute(attribute.name)) old.removeAttribute(attribute.name);
    }
    for (const attribute of next.attributes) {
      if (old.getAttribute(attribute.name) !== attribute.value) old.setAttribute(attribute.name,attribute.value);
    }
    patchChildren(old,next);
    if (old.tagName === "SELECT") old.value = next.value;
  }
  while (cursor) {
    const following = cursor.nextSibling;
    cursor.remove(); cursor = following;
  }
}
function bindTileMedia() {
  for (const img of document.querySelectorAll(".take-card img,.shot-tile img,.fb-shot img")) {
    img.addEventListener("error", () => {
      const fallback = document.createElement("span");
      fallback.className = "no-poster";
      fallback.textContent = img.closest(".source-card") ? "Unavailable" : img.closest(".shot-cell")?.querySelector(".source-Storyboard") ? "Storyboard unavailable" : "No poster";
      img.replaceWith(fallback);
    }, {once:true});
  }
  for (const clip of document.querySelectorAll(".source-card video")) {
    clip.addEventListener("error", () => {
      const fallback = document.createElement("span");
      fallback.className = "no-poster";
      fallback.textContent = "Unavailable";
      clip.replaceWith(fallback);
    }, {once:true});
  }
  for (const clip of document.querySelectorAll(".shot-tile video")) {
    const placeholder = clip.nextElementSibling;
    const showFrame = () => {
      if (clip.readyState >= 2 && clip.videoWidth > 0 && !clip.error) {
        clip.classList.add("frame-ready");
        placeholder.hidden = true;
      }
    };
    clip.addEventListener("loadedmetadata", () => {
      if (clip.readyState < 2 && Number.isFinite(clip.duration) && clip.duration > 0)
        clip.currentTime = Math.min(0.1, clip.duration / 2);
    }, {once:true});
    clip.addEventListener("loadeddata", showFrame, {once:true});
    clip.addEventListener("seeked", showFrame, {once:true});
    clip.addEventListener("error", () => {
      clip.remove();
      placeholder.hidden = false;
      placeholder.textContent = "Pre-vis unavailable";
    }, {once:true});
    showFrame();
  }
}
function startingMode(s) {
  return s?.takes.length ? "Take" : s?.previs ? "Previs" : s?.storyboard ? "Storyboard" : "Take";
}
function shots() {
  const s = current();
  const tiles = p.shots.map((shot,i) => {
    const source = tileSource(shot), choice = selectedTake(shot);
    const poster = source === "Take" ? choice?.poster : source === "Storyboard" ? shot.storyboard : null;
    const asset = source === "Take" ? choice?.path : source === "Storyboard" ? shot.storyboard : shot.previs;
    const label = source === "Take" && choice ? "Take · "+identityLabel(choice.id) : sourceLabels[source];
    const gap = source === "Take" ? (choice ? "Media unavailable" : "No take in film") : sourceLabels[source]+" unavailable";
    const picture = source === "Previs" && asset ? `<video muted playsinline preload="auto" aria-label="Pre-vis" src="${esc(asset)}#t=0.1"></video><span class="preview-fallback">Pre-vis · No preview</span>` : asset && poster ? `<img alt="" src="${esc(poster)}">` : asset ? `<span>${sourceLabels[source]} · No poster</span>` : `<span>${gap}</span>`;
    return `<div class="shot-cell" data-stable="${esc(JSON.stringify(shot.id))}"><button class="shot-tile" data-a="jump${i}" aria-pressed="${expanded && index===i}" ${expanded && index===i ? 'aria-current="true"' : ""}><div class="tile-picture">${picture}${shot.takes.some(t => newTakes.has(takeKey(shot.id,t.id))) ? '<span class="new-badge">New</span>' : ""}${source === "Take" && choice && openFixes(shot.id,choice.id) ? `<span class="fix-badge">${fixLabel(openFixes(shot.id,choice.id))}</span>` : ""}</div><div class="tile-title"><strong>${esc(identityLabel(shot.id))}</strong> ${esc(shot.title)}</div>${shot.takes.length>1 ? `<small>${shot.takes.length} takes</small>` : ""}</button>
      ${preset==="Mix" && context(p,shot.id,null) ? `<select class="source-${source}" data-source-index="${i}" aria-label="Source for ${esc(identityLabel(shot.id))}">${sourceModes.map(m=>`<option value="${m}" ${source===m?"selected":""}>${esc(m===source ? label : sourceLabels[m])}</option>`).join("")}</select>` : `<span class="tile-source source-${source}">${esc(label)}</span>`}</div>`;
  }).join("");
  const toolbar = `<div class="row spread shots-toolbar"><h2>Shot list</h2><div class="row presets">${[["Mix","My mix"],["Boards","Boards"],["Previs","Pre-vis"],["Take","Film picks"]].map(([id,label])=>`<button data-a="preset-${id}" aria-pressed="${preset===id}">${label}</button>`).join("")}</div><div class="row">${p.shots.length ? `<button type="button" data-a="play-cut" title="Play every shot in order, as shown below">▶ Play all</button>` : ""}${btn("add","＋ Add shot")}</div></div>`;
  const grid = `<div id="shot-list"><div class="shot-grid">${tiles}</div></div>`;
  const warning = preferenceStorageFailed ? '<small>Source preferences are available for this session only.</small>' : "";
  const wrap = detail => `<section class="unified-shots">${toolbar}${warning}${detail}${grid}</section>`;
  if (!expanded) return wrap(undoEdit && s && undoEdit.shot===s.id && (selectedTake(s) || s.selected == null) ? `<div class="row undo-edit">Saved · ${esc(identityLabel(undoEdit.id))} ${undoButton()}</div>` : "");
  if ((!s || !context(p,s.id,null)) && outdatedMedia) return wrap(`<div class="shot-desk"><div id="shot-video" class="viewer"></div><article class="shot-detail"><p>Shot context unavailable · ${esc(identityLabel(unavailableShot))} ${btn("collapse","Collapse")}</p></article></div>`);
  if (!s || !context(p,s.id,null)) return wrap(`<p>Shot context unavailable · ${esc(identityLabel(unavailableShot ?? s?.id))} ${btn("collapse","Collapse")}</p>`);
  const t = validTake(s, tid) ? find(s.takes, tid) : null, selected = selectedTake(s);
  const invalid = s.selected != null && !selected;
  const available = mode === "Take" && t && validTake(s, tid);
  const canDecide = available && !invalid && !writesBlocked() && !outdatedMedia;
  const active = selected === t && !!selected;
  const direction = (s.direction || "").trim() ? s.direction : "";
  const start = p.shots.slice(0, index).reduce((a,b) => a+b.frames, p.bumpers?.head || 0);
  const display = mode === "Storyboard" ? (s.storyboard ? `<img src="${esc(s.storyboard)}" alt="Storyboard">` : "Storyboard unavailable") :
    mode === "Previs" ? (s.previs ? video(s.previs) : "Pre-vis unavailable") : t ? video(t.path, t.poster) : s.takes.length || tid != null ? "Take context unavailable" : "No take attached";
  const poster = x => x?.poster ? `<img alt="" src="${esc(x.poster)}">` : '<span class="no-poster">No poster</span>';
  const sources = [["Storyboard","Board",s.storyboard],["Previs","Pre-vis",s.previs]]
    .filter(([id,,path]) => path || mode === id).map(([id,label,path]) => {
      const picture = !path ? '<span class="no-poster">Missing</span>' : id === "Previs" ?
        `<video muted playsinline preload="metadata" tabindex="-1" src="${esc(path)}#t=0.1"></video>` : `<img alt="" src="${esc(path)}">`;
      return `<button class="take-card source-card" data-a="${id}" aria-pressed="${mode === id}">${picture}<div class="card-label"><span>${label}</span></div></button>`;
    }).join("");
  const cards = s.takes.map(x => {
    const valid = validTake(s,x.id);
    return `<button class="take-card" data-a="preview" data-take="${esc(JSON.stringify(x.id))}" aria-pressed="${mode === "Take" && valid && tid === x.id}" ${valid ? "" : "disabled"}>${poster(x)}${newMarker(s.id,x.id)}
    <div class="card-label"><span>${esc(identityLabel(x.id))}</span>${selected === x ? '<span class="film-badge" role="img" aria-label="In film" title="In film">✓</span>' : ""}</div>${valid && openFixes(s.id,x.id) ? '<span class="fix-dot" role="img" aria-label="Fix requested" title="Fix requested"></span>' : ""}</button>`;
  }).join("");
  const problems = [invalid ? filmIdentity(s) : "",
    s.takes.some(x => !validTake(s,x.id)) ? "Some take IDs are missing or ambiguous." : ""].filter(Boolean);
  return wrap(`<div class="shot-desk"><div class="viewer" id="shot-video">${display}</div>
    <article class="shot-detail">
    <div class="shot-heading"><h2><small>${esc(identityLabel(s.id))}</small> ${esc(s.title)}</h2><div class="row shot-nav">
    <button data-a="prev" aria-label="Previous shot" ${index === 0 ? "disabled" : ""}>‹</button><button data-a="next" aria-label="Next shot" ${index === p.shots.length-1 ? "disabled" : ""}>›</button><button data-a="collapse" aria-label="Close shot" title="Close">×</button></div>
    <div class="shot-plan"><p id="shot-direction" class="${directionOpen ? "open" : ""}">${direction ? esc(direction) : "No shot direction"}</p>
    <button type="button" data-a="direction" aria-expanded="${directionOpen}" aria-controls="shot-direction" ${directionOpen ? "" : "hidden"}>${directionOpen ? "Less" : "More"}</button>
    ${btn("edit",direction ? "Edit" : "Add")}<small>${clock(start)} – ${clock(start+s.frames)}</small></div></div>
    <div class="review-controls">
    ${problems.map(text => `<p role="alert">${text}</p>`).join("")}
    ${sources || cards ? `<div id="takes" data-shot="${esc(JSON.stringify(s.id))}">${sources}${sources && cards ? '<span class="strip-gap"></span>' : ""}${cards}</div>` : ""}
    ${decisionRow(s, available ? t : null, {invalid, active, canDecide})}
    </div>
    <div class="review-notes">${available ? inlineFeedback(s,t) : ""}<div class="note-list">${available ? noteList(s,t.id) : ""}
    ${historyOpen ? `<section class="shot-history"><h3>Shot history</h3>${noteList(s,null)}</section>` : ""}</div></div>
    </article></div>`);
}
// Plays every shot in order, using whatever the shot grid is showing. Nothing is rendered.
let cutOpen = false;
function cutParts() {
  let start = 0;
  return p.shots.map(s => {
    const kind = tileSource(s), choice = selectedTake(s);
    const src = kind === "Take" ? choice?.path : kind === "Storyboard" ? s.storyboard : s.previs;
    const part = {id:s.id, title:s.title, kind, src, start, length:s.frames / p.delivery.fps,
      label: !src ? "No picture yet" : kind === "Take" ? "Take " + identityLabel(choice.id) : sourceLabels[kind]};
    start += part.length;
    return part;
  });
}
function openCut() {
  if (cutOpen || !p?.shots.length) return;
  $("#shot-video video")?.pause();
  const parts = cutParts(), total = parts.at(-1).start + parts.at(-1).length;
  const head = (p.bumpers?.head || 0) / p.delivery.fps, mixes = p.audio.mixes.filter(m => m.path);
  const time = s => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2,"0");
  const box = document.createElement("dialog");
  box.className = "cut";
  box.setAttribute("aria-label","Play all shots");
  box.innerHTML = `<div class="cut-screen"><video playsinline preload="auto"></video><video playsinline preload="auto"></video><img alt=""><p></p></div>
    <div class="cut-strip">${parts.map(x => `<button type="button" title="${esc(identityLabel(x.id) + " " + x.title)}"><strong>${esc(identityLabel(x.id))}</strong><small>${esc(x.label)}</small><i></i></button>`).join("")}</div>
    <div class="cut-bar"><button type="button" class="gold cut-play">Pause</button><b class="cut-title"></b><span class="cut-time"></span>
    ${mixes.length ? `<select aria-label="Sound"><option value="">Sound from each take</option>${mixes.map(m => `<option value="${esc(m.id)}">${esc(m.label)}</option>`).join("")}</select>` : ""}
    <button type="button" class="cut-close">Close</button></div>`;
  document.body.append(box);
  const find1 = q => box.querySelector(q), videos = [...box.querySelectorAll("video")], image = find1("img"),
    card = find1("p"), strip = [...box.querySelectorAll(".cut-strip button")], loaded = new Map();
  // The page's security policy blocks style attributes, so set widths here.
  strip.forEach((b,n) => { b.style.flex = parts[n].length + " 1 0px"; });
  let at = 0, now = -1, active, playing = false, held = 0, entered = 0, last = 0, frame, withMix = false;
  const moving = part => part?.src && part.kind !== "Storyboard";
  const prepare = (v,part) => {
    if (loaded.get(v) === part) return;
    loaded.set(v,part);
    v.src = part.src;
    v.load();
  };
  // The mix follows this clock exactly as it follows a film on the Film & sound page.
  const film = {paused:true, seeking:false, ended:false, muted:false, playbackRate:1, get currentTime() { return head + at; }};
  const run = v => v.play().catch(err => {
    // Without a recent click Safari allows only silent video.
    if (err.name === "NotAllowedError" && !v.muted) { v.muted = true; v.play().catch(() => {}); }
  });
  function show(i) {
    const part = parts[i], local = at - part.start;
    now = i;
    active?.pause();
    active = undefined;
    if (moving(part)) {
      active = videos.find(v => loaded.get(v) === part) || videos[0];
      prepare(active,part);
      if (Math.abs(active.currentTime - local) > 0.05) active.currentTime = local;
      active.muted = withMix || part.kind !== "Take";
      entered = active.currentTime;
      if (playing) run(active);
    }
    for (const v of videos) v.hidden = v !== active;
    image.hidden = !part.src || !!active;
    if (!image.hidden) image.src = part.src;
    card.hidden = !!part.src;
    card.textContent = identityLabel(part.id) + " " + part.title;
    const next = parts.slice(i + 1).find(moving);
    if (next) prepare(videos.find(v => v !== active),next);
    strip.forEach((b,n) => b.setAttribute("aria-current",n === i));
    find1(".cut-title").textContent = identityLabel(part.id) + " " + part.title + " · " + part.label;
  }
  function paint() {
    find1(".cut-time").textContent = time(at) + " / " + time(total);
    find1(".cut-play").textContent = playing ? "Pause" : at >= total ? "Play again" : "Play";
    strip.forEach((b,n) => { b.querySelector("i").style.width = Math.max(0,Math.min(1,(at - parts[n].start) / parts[n].length)) * 100 + "%"; });
  }
  function stop() {
    playing = false;
    film.paused = true;
    active?.pause();
    film.onpause?.();
    paint();
  }
  function play() {
    if (at >= total) { at = 0; show(0); }
    playing = true;
    film.paused = false;
    last = performance.now();
    if (active) run(active);
    film.onplaying?.();
    paint();
  }
  function go(seconds) {
    at = Math.max(0,Math.min(total,seconds));
    film.onseeking?.();
    show(Math.max(0,parts.findLastIndex(x => x.start <= at + 1e-6)));
    film.onseeked?.();
    paint();
  }
  function tick(stamp) {
    frame = requestAnimationFrame(tick);
    const step = Math.min(0.25,Math.max(0,(stamp - last) / 1000));
    last = stamp;
    if (!playing) return;
    // Wait for a video that is still loading, but never for one that is broken or shorter than its shot.
    // Without a mix, also wait for its first frame to move so the end of the shot is not cut off.
    const waiting = active && !active.error && !active.ended &&
      (active.readyState < 3 || (!withMix && held < 1 && active.currentTime === entered)) &&
      !(at - parts[now].start >= active.duration - 0.1);
    if (waiting) {
      held += step;
      if (held > 0.15) film.onwaiting?.();
      return;
    }
    if (held) { held = 0; film.onplaying?.(); }
    at += step;
    film.ontimeupdate?.();
    if (at >= total) { at = total; stop(); return; }
    const i = parts.findLastIndex(x => x.start <= at + 1e-6);
    if (i !== now) show(i);
    paint();
  }
  const hide = () => { if (document.hidden) stop(); };
  find1(".cut-play").onclick = find1(".cut-screen").onclick = () => playing ? stop() : play();
  find1(".cut-close").onclick = () => box.close();
  strip.forEach((b,n) => { b.onclick = () => { go(parts[n].start); if (!playing) play(); }; });
  if (mixes.length) find1("select").onchange = e => {
    const chosen = find(mixes,e.target.value);
    withMix = !!chosen;
    stopMix();
    if (chosen) sync(film,chosen.path);
    if (active) active.muted = withMix || parts[now].kind !== "Take";
  };
  box.onkeydown = e => {
    if (e.target.closest("select")) return;
    if (e.key === " ") { e.preventDefault(); playing ? stop() : play(); }
    else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      const i = now + (e.key === "ArrowRight" ? 1 : -1);
      if (parts[i]) go(parts[i].start);
    }
  };
  // Keep a button press from also firing the space bar shortcut.
  box.onkeyup = e => { if (e.key === " " && !e.target.closest("select")) e.preventDefault(); };
  box.onclose = () => {
    cancelAnimationFrame(frame);
    playing = false;
    stopMix();
    for (const v of videos) { v.pause(); v.removeAttribute("src"); v.load(); }
    document.removeEventListener("visibilitychange",hide);
    box.remove();
    cutOpen = false;
  };
  document.addEventListener("visibilitychange",hide);
  cutOpen = true;
  box.showModal();
  find1(".cut-play").focus();
  // Loading both players during the click lets Safari play them, with sound, later in the film.
  const first = parts.filter(moving);
  videos.forEach((v,n) => first[n] ? prepare(v,first[n]) : v.load());
  show(0);
  play();
  frame = requestAnimationFrame(tick);
}
function undoButton(named) {
  const id = esc(identityLabel(undoEdit.id));
  return `<button type="button" data-a="undo" class="undo-link" aria-label="Undo last decision on ${id}"${writesBlocked() || outdatedMedia ? " disabled" : ""}>Undo${named ? " · " + id : ""}</button>`;
}
function decisionRow(s, t, {invalid, active, canDecide}) {
  const undo = undoEdit && !invalid && undoEdit.shot === s.id ? undoButton(t?.id !== undoEdit.id) : "";
  if (!t) {
    const prompt = mode === "Take" ? (s.takes.length ? btn("inspect-takes","Inspect takes") : "") :
      s.takes.length ? '<span class="take-facts">Pick a take to decide or leave notes.</span>' : "";
    return prompt || undo ? `<div class="verdict">${prompt}${undo}</div>` : "";
  }
  const id = esc(identityLabel(t.id)), off = canDecide ? "" : " disabled", rejected = t.status === "rejected";
  const film = active ?
    `<button data-a="remove" class="v-film" aria-pressed="true" aria-label="✓ In film. Remove ${id} from the film" title="Remove from film"${off}>✓ In film</button>` :
    `<button data-a="use" class="v-film" aria-pressed="false" aria-label="Use in film. Approve and choose ${id}" data-media-required disabled>Use in film</button>`;
  const reject = rejected ?
    `<button data-a="restore" class="v-reject" aria-pressed="true" aria-label="Rejected. Return ${id} to unreviewed" title="Return to unreviewed"${off}>Rejected</button>` :
    `<button data-a="reject" class="v-reject" aria-pressed="false" aria-label="Reject ${id}${active ? " and remove it from the film" : ""}"${off}>Reject</button>`;
  const fixes = openFixes(s.id,t.id);
  // The row's own buttons already say In film and Rejected.
  const status = t.status === "changes" ? "Needs work" : t.status === "approved" ? (active ? "" : "Approved") :
    ["rejected","unreviewed",undefined].includes(t.status) ? "" : esc(t.status);
  const facts = [fixes ? `<b>${fixLabel(fixes)}</b>` : "", status, undo ? "" : +Number(t.seconds).toFixed(2)+"s",
    Math.round(t.seconds*p.delivery.fps) !== s.frames ? "<b>Timing differs</b>" : ""].filter(Boolean).join(" · ");
  return `<div class="verdict" role="group" aria-label="Decision on ${id}">${invalid ? "" : `<div class="verdict-choices">${film}${reject}</div>`}
    <button type="button" data-a="fix" class="add-fix" data-media-required disabled>+ Request fix</button>
    <span class="take-facts">${facts}</span>${undo}</div>`;
}
function validTake(s, take) {
  return !!s && typeof take === "string" && !!context(p, s.id, take);
}
function context(project, shot, take) {
  const shots = project.shots.filter(s => s.id === shot);
  if (typeof shot !== "string" || !shot.trim() || shots.length !== 1) return null;
  const s = shots[0];
  if (take != null && (typeof take !== "string" || !take.trim() ||
      s.takes.filter(t => t.id === take).length !== 1)) return null;
  return s;
}
const isClosed = item => ["resolved","discarded"].includes(item.state);
const newestFirst = (a,b) => b.id - a.id;
const openFixes = (shot,take) => p.feedback.filter(x => x.shot === shot && x.take === take && !isClosed(x)).length;
const fixLabel = n => n > 1 ? n + " fixes requested" : "Fix requested";
// Requests closed here stay in place with Undo until the filmmaker leaves this take or page.
function keepClosedInPlace() {
  const place = JSON.stringify(tab === 0 && expanded && mode === "Take" ? [pid,current()?.id,tid] : [pid,"tab" + tab]);
  if (closedHere.place !== place) closedHere = {place, ids: new Set()};
}
const isListed = item => !isClosed(item) || closedHere.ids.has(item.id);
function noteRow(item) {
  if (!item.state) return `<article class="note-row"><p><span>${esc(item.text)}</span></p></article>`;
  const text = item.kind === "flag" ? "Marked needs work, no details" : esc(item.text);
  const blocked = isClosed(item) && item.kind === "flag" && p.feedback.some(x => x.kind === "flag" &&
    !isClosed(x) && x.shot === item.shot && x.take === item.take);
  const act = (action,label,main = "") => `<button type="button" class="note-act${main}" data-a="feedback-${action}" data-item="${item.id}" aria-label="${label}: ${text}"${writesBlocked() ? " disabled" : ""}>${label}</button>`;
  const actions = !isClosed(item) ? act("discard","Discard") + act("resolve","Mark fixed"," main") :
    blocked ? "" : act("reopen",closedHere.ids.has(item.id) ? "Undo" : "Reopen"," main");
  const label = {resolved: "✓ Fixed", discarded: "Discarded"}[item.state] ?? "To fix";
  return `<article class="note-row ${isClosed(item) ? "closed " + item.state : ""}" data-stable="feedback-${item.id}"><p><small class="note-kind">${label}</small><span>${text}</span></p>${actions}</article>`;
}
function closedLine(items, rows, id) {
  if (!items.length) return "";
  const count = (state,label) => { const n = items.filter(x => x.state === state).length; return n ? n + " " + label : ""; };
  return `<details class="closed-notes" id="${id}"><summary>${[count("resolved","fixed"),count("discarded","discarded")].filter(Boolean).join(" · ")}</summary>${rows}</details>`;
}
function noteList(s, take) {
  const work = p.feedback.filter(x => x.shot === s.id && x.take === take).sort(newestFirst);
  const closed = work.filter(x => !isListed(x));
  const notes = s.notes.filter(n => (n.take ?? null) === take).map(({text}) => ({text})).reverse();
  return ([...work.filter(isListed),...notes].map(noteRow).join("") ||
    (closed.length ? "" : `<p class="no-notes">${take === null ? "No shot notes." : "No notes on this take yet."}</p>`)) +
    closedLine(closed,closed.map(noteRow).join(""),"closed-take");
}
function feedbackGroups(section, items) {
  const groups = new Map();
  for (const item of items) {
    const key = JSON.stringify([item.shot,item.take ?? null]);
    if (!groups.has(key)) groups.set(key,[]);
    groups.get(key).push(item);
  }
  // Shot order, then take order. Whole-shot and unavailable targets follow the takes.
  const last = n => n < 0 ? Infinity : n;
  const order = ([key]) => {
    const [shot,take] = JSON.parse(key), at = p.shots.findIndex(s => s.id === shot);
    return [last(at),last((p.shots[at]?.takes ?? []).findIndex(t => t.id === take))];
  };
  return [...groups].map(group => [order(group),group]).sort(([a],[b]) => a[0] === b[0] ? (a[1] === b[1] ? 0 : a[1] - b[1]) : a[0] - b[0])
    .map(([,[key,rows]]) => {
      const [shot,take] = JSON.parse(key), s = context(p,shot,null), target = context(p,shot,take);
      const t = target && take !== null ? find(s.takes,take) : null, picture = t ? t.poster : target?.storyboard;
      const inner = `${picture ? `<img alt="" src="${esc(picture)}">` : '<span class="no-poster">No poster</span>'}<span><strong>${esc(identityLabel(shot))}</strong> ${esc(s?.title)}<small>${take === null ? "Whole shot" : esc(identityLabel(take))}${
        !target ? " · Unavailable" : t && selectedTake(s) === t ? ' <em>✓ In film</em>' : t ? " · Not in film" : ""}</small></span>`;
      return `<section class="fb-group" data-stable="${section}-${esc(key)}">${target ? `<button type="button" class="fb-shot" data-a="feedback-context" data-shot="${esc(JSON.stringify(shot))}"${
        take === null ? "" : ` data-take="${esc(JSON.stringify(take))}"`} title="Open in Shots">${inner}</button>` : `<div class="fb-shot">${inner}</div>`}<div>${rows.map(noteRow).join("")}</div></section>`;
    }).join("");
}
function feedback() {
  const work = [...p.feedback].sort(newestFirst), listed = work.filter(isListed), closed = work.filter(x => !isListed(x));
  const inFilm = x => { const s = context(p,x.shot,x.take); return !!s && selectedTake(s)?.id === x.take; };
  const count = items => items.filter(x => !isClosed(x)).length;
  const film = listed.filter(inFilm), other = listed.filter(x => !inFilm(x));
  const notes = p.shots.flatMap(s => s.notes.map(n => ({text: n.text, take: n.take, shot: s.id})).reverse());
  return `<div class="fb"><h2>To fix <small>${count(film)}</small></h2>${feedbackGroups("film",film) || '<p class="no-notes">Nothing to fix in the current film.</p>'}
    ${other.length ? `<details class="closed-notes" id="other-takes"><summary>${count(other)} on takes not in the film</summary>${feedbackGroups("other",other)}</details>` : ""}
    ${closedLine(closed,feedbackGroups("closed",closed),"closed-all")}
    <h2>Notes <small>${notes.length}</small></h2>${feedbackGroups("notes",notes) || '<p class="no-notes">No notes yet.</p>'}</div>`;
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
function orphanDrafts() {
  return [...drafts.values()].filter(d => d.project === pid && (!context(p,d.shot,d.id) || !find(context(p,d.shot,d.id)?.takes || [],d.id)?.path)).map(d =>
    '<section data-stable="'+esc(draftKey(d.shot,d.id))+'"><h3>Unavailable draft target · '+esc(identityLabel(d.shot))+' · '+esc(identityLabel(d.id))+'</h3><p>'+(d.kind === "correction" ? "Fix request" : "Note")+'. Copy your text or discard this draft.</p><textarea readonly>\n'+esc(d.text)+'</textarea><button data-a="discard-orphan" data-key="'+esc(draftKey(d.shot,d.id))+'">Discard draft</button></section>').join("");
}
function draftKey(shot, take) { return JSON.stringify([pid, shot, take]); }
function activeDraft() { return drafts.get(draftKey(current()?.id, tid)); }
function decisionBaseline(s) {
  return {selected: s.selected ?? null, reviews: s.takes.map(t => [t.id, t.status])};
}
function sameDecisions(s, draft) {
  const baseline = decisionBaseline(s);
  const equal = (left,right) => {
    if (left === right) return true;
    if (!left || !right || typeof left !== "object" || typeof right !== "object" ||
        Array.isArray(left) !== Array.isArray(right)) return false;
    const keys = Object.keys(left);
    return keys.length === Object.keys(right).length &&
      keys.every(key => Object.hasOwn(right,key) && equal(left[key],right[key]));
  };
  return equal(baseline.selected,draft.selected) && equal(baseline.reviews,draft.reviews);
}
// A draft keeps its kind. Before any text exists, fixTarget holds the take being asked about.
function draftKind() {
  return activeDraft()?.kind ?? (fixTarget === draftKey(current()?.id,tid) ? "correction" : "note");
}
function newDraft(s, id, text, kind) {
  return {project: pid, revision:p.revision, shot:s.id, id, text, kind,
    notes:s.notes.map(n => ({...n})), ...decisionBaseline(s)};
}
function inlineFeedback(s,t) {
  const draft = activeDraft(), stale = draft && (draft.revision !== p.revision || draft.error || draft.reread !== undefined);
  const id = esc(identityLabel(t.id)), fixing = draftKind() === "correction";
  return `<form id="feedback-editor"><label class="sr" for="feedback-text">${fixing ? "What needs fixing on" : "Note on"} ${id}</label>
    <div id="feedback-composer" ${draft ? "" : "hidden"}><div class="note-entry"><textarea id="feedback-text" name="note" rows="1" maxlength="4000" placeholder="${fixing ? "What needs fixing on" : "Note on"} ${id}${fixing ? "?" : "…"}">${esc(draft?.text || "")}</textarea>
    <button type="button" data-a="discard-draft" title="Discard draft" aria-label="Discard draft" ${draft ? "" : "hidden"}>×</button></div></div>
    <div class="note-buttons" ${draft || fixing ? "" : "hidden"}><button type="button" data-a="fix-cancel" ${fixing ? "" : "hidden"}>Cancel</button><button id="feedback-submit" value="${fixing ? "correction" : "note"}" disabled>${fixing ? "Save fix request" : "Save note"}</button></div>
    ${stale ? '<p role="alert">'+esc(draft.error || "Draft is out of date.")+' Reread and compare the latest take, decisions and feedback before continuing.</p>'+
      btn("reload","Reread project")+(draft.reread === p.revision ? '<button type="button" data-a="continue-draft" data-media-required disabled>Continue on this take</button>' : "") : ""}
    </form>`;
}
function updateMediaControls() {
  const playable = expanded && current() && mode === "Take" && mediaReady && validTake(current(),tid);
  const draft = activeDraft();
  const composer = $("#feedback-composer");
  if (composer) composer.hidden = !playable && !draft;
  const discard = $('[data-a="discard-draft"]');
  if (discard) discard.hidden = !draft;
  for (const el of document.querySelectorAll("[data-media-required]")) el.disabled = !playable || writesBlocked() || outdatedMedia || saving;
  const submit = $("#feedback-submit");
  if (submit) submit.disabled = !playable || writesBlocked() || outdatedMedia || !draft || !creativeNonblank.test(draft.text) ||
    draft.revision !== p.revision || !!draft.error || draft.reread !== undefined;
  syncComposer();
}
function syncComposer() {
  const field = $("#feedback-text"), form = field?.closest?.("form");
  if (!form) return;
  const draft = activeDraft(), fixing = draftKind() === "correction", id = identityLabel(tid);
  form.classList.toggle("fixing",fixing);
  form.querySelector("label").textContent = (fixing ? "What needs fixing on " : "Note on ") + id;
  field.placeholder = fixing ? "What needs fixing on " + id + "?" : "Note on " + id + "…";
  form.querySelector(".note-buttons").hidden = !draft && !fixing;
  form.querySelector('[data-a="fix-cancel"]').hidden = !fixing;
  const submit = form.querySelector("#feedback-submit");
  submit.value = fixing ? "correction" : "note";
  submit.textContent = fixing ? "Save fix request" : "Save note";
  field.style.height = "auto";
  field.style.height = Math.min(106,Math.max(38,field.scrollHeight)) + "px";
}
// Offer More only when the two-line direction is cut off.
function fitDirection() {
  const text = $("#shot-direction"), more = $('[data-a="direction"]');
  if (text && more) more.hidden = !directionOpen && !(text.scrollHeight > text.clientHeight + 1);
}
function videoFiles() {
  if (!p.exports.length) return "";
  // The chosen film first, then the newest.
  const films = [...p.exports].reverse().sort((a,b) => (b.id === p.selectedExport) - (a.id === p.selectedExport));
  return `<b>VIDEO FILES</b><ul class="video-files">${films.map(x => `<li><span>${esc(x.label)}${x.id === p.selectedExport ? '<small class="good">✓ Selected film</small>' : x.status === "rejected" ? "<small>Rejected</small>" : ""}</span>${x.path ? `<button type="button" class="link" data-a="reveal" data-film="${esc(x.id)}" aria-label="Show ${esc(x.label)} in Finder">Show in Finder</button>` : "<small>File missing</small>"}</li>`).join("")}</ul><hr>`;
}
async function revealFilm(id) {
  try {
    const r = await fetch("/reveal", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({project:pid, film:id})});
    if (!r.ok) throw Error(r.status === 404 ? "Restart Backlot to use this link." : (await r.json()).error);
  } catch (err) { notify(err.message); }
}
function screening() {
  const f = find(p.exports, film),
    a = p.audio;
  const m = find(a.mixes,mix);
  const latestStems = new Map(stemEntries(a.stems));
  return `<div class="grid"><div><div class="viewer" id="film-viewer">${f ? video(f.path) : "No film attached"}</div><p>Existing exports stay unchanged when you edit the shot list or choose a mix.</p></div><aside>${videoFiles()}<b>PICTURE</b>
 ${p.exports.length ? `<select id="film" aria-label="Film">${!f ? '<option value="" selected disabled>Previous film unavailable</option>' : ""}${options(p.exports, film, (x) => x.id + " · " + x.label)}</select><p>${!f ? "Choose a film to inspect" : f.status === "rejected" ? "Rejected experiment · preview only" : p.selectedExport === film ? "✓ Selected film" : btn("export", "Select film")}</p>` : ""}
 <hr><b>SOUND</b>${
   (a.mixes.length || (outdatedMedia && mix))
     ? `<select id="mix" aria-label="Mix">${mix && !m ? '<option value="'+esc(mix)+'" selected disabled>Previous mix unavailable</option>' : ""}${options([{ id: "", label: f ? "Embedded film audio" : "Choose a mix" }, ...a.mixes], mix, (x) => x.id + " · " + x.label)}</select><p>${!mix ? (f ? "Using embedded audio" : "No mix selected") : !m ? "Previous mix unavailable" : mix === a.selectedMix ? "✓ Selected mix" : btn("mix", "Select mix", "gold")}</p>
 ${m || (outdatedMedia && mix) ? '<audio id="sound" preload="' + (f ? "none" : "auto") + '" src="' + esc(m?.path) + '" ' + (f ? "" : "controls") + "></audio>" : ""}${f && mix ? `<label>Mix volume<input type="range" id="mix-volume" min="0" max="1" step="0.05" value="${mixVolume}"></label><p>Play the film to hear this mix. The player shows as muted because the picture's own sound is off. Use this slider for the mix.</p>` : ""}`
     : "<p>No mixes attached.</p>"
 }
 ${[...screeningStems].map(([identity,stem]) => {
    const latest = latestStems.get(identity);
    const stale = latest?.path !== stem.path || !latest;
    const key = esc(identity);
    return '<div class="stem-player" data-stem="'+key+'" data-stable="' + esc(JSON.stringify(["stem",identity])) +
      '"><p>' + esc(latest?.label ?? stem.label) + '</p><audio controls preload="none" src="' + esc(stem.path) +
      '"></audio>' + (stale ? '<p role="status">Previous stem playback '+(latest ? 'outdated' : 'unavailable')+
      '</p><button data-a="refresh-stem" data-stem="'+key+'">'+(latest ? 'Load current stem' : 'Dismiss unavailable stem')+'</button>' : '') + '</div>';
  }).join("")}</aside></div>`;
}
// The mix is decoded up front and started once at the picture's position. Correcting two
// media players against each other makes Safari cut or repeat the sound.
let mixPlayer;
function stopMix() {
  mixPlayer?.stop();
  mixPlayer = undefined;
}
function sync(v = $("video"), src = $("#sound")?.src) {
  stopMix();
  if (!v || !src || typeof AudioContext === "undefined") return;
  v.muted = true;
  const context = mixContext ??= new AudioContext(), volume = context.createGain();
  volume.connect(context.destination);
  volume.gain.value = mixVolume;
  // Safari allows sound only after a click. This runs in the click that opened the page or chose the mix.
  context.resume();
  let buffer, source, startedAt = 0, offset = 0, seen = 0, closed = false;
  const position = () => offset + (context.currentTime - startedAt) * v.playbackRate;
  const pause = () => {
    if (!source) return;
    source.stop();
    source.disconnect();
    source = undefined;
  };
  const start = () => {
    if (closed || !buffer || v.paused || v.seeking || v.ended) return;
    if (context.state !== "running") {
      context.resume().then(() => { if (context.state === "running") start(); });
      return;
    }
    // Safari can repeat "playing" without stopping. Leave sound that is already in place.
    if (source && Math.abs(position() - v.currentTime) < 0.15) return;
    pause();
    if (v.currentTime >= buffer.duration) return;
    source = context.createBufferSource();
    source.buffer = buffer;
    source.playbackRate.value = v.playbackRate;
    source.connect(volume);
    offset = v.currentTime;
    startedAt = context.currentTime;
    source.start(0,offset);
  };
  mixPlayer = {
    volume,
    position: () => source ? position() : null,
    stop() { closed = true; pause(); volume.disconnect(); },
  };
  v.onvolumechange = () => {
    if (!v.muted) v.muted = true;
  };
  v.onpause = v.onwaiting = v.onseeking = v.onended = pause;
  v.onplaying = v.onseeked = start;
  // Safari holds the picture for a moment after a speed change without saying so. Stay silent until it moves.
  v.onratechange = () => { pause(); seen = v.currentTime; };
  // Put the sound back in place only when it is clearly off, and never more than once a second.
  v.ontimeupdate = () => {
    if (v.currentTime === seen) return;
    seen = v.currentTime;
    if (!source || (Math.abs(position() - seen) > 0.25 && context.currentTime - startedAt > 1)) start();
  };
  fetch(src).then(r => { if (!r.ok) throw Error("Mix unavailable"); return r.arrayBuffer(); })
    .then(data => context.decodeAudioData(data))
    .then(decoded => { buffer = decoded; start(); })
    .catch(() => { if (!closed) notify("Could not load the mix"); });
}
document.addEventListener?.("click",() => { if (mixPlayer) mixContext.resume(); },true);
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
  const disabled = writesBlocked();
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
    [...approvals].reverse().map(a => '<details data-stable="approval-' + a.number + '"><summary>Approval ' + a.number +
      (a === approvals.at(-1) ? ' · Latest' : '') + ' · Revision ' + a.revision +
      '</summary>' + copyText(a.creative, p) + '</details>').join("") + '</details>';
}
function inspectReview() {
  if (saving || loading || editor || writesBlocked() || p.briefReview.status !== "inReview") return;
  reviewSession = { project: pid, revision: p.revision };
  $("dialog").innerHTML = '<div class="review-inspection"><h2>Approve submitted brief?</h2>' +
    '<p>Approval records this saved creative direction.</p>' + copyText(p.briefReview.submission) +
    '<div class="row spread"><button type="button" data-a="cancel">Cancel</button>' +
    '<button type="button" class="gold" data-a="brief-review-approve">Approve this brief</button></div></div>';
  $("dialog").showModal();
}
async function decideBrief(action) {
  if (loading || saving || editor || writesBlocked()) return;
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
  briefForm = null;
  editor = { project: pid, revision: p.revision, id, fields, originals: {}, questions: [], questionsBaseline: p.openQuestions.slice(), nextActionTouched: false };
  let controls = "";
  if (id === "questions") {
    controls = '<div id="question-list"></div><button type="button" data-a="question-add">Add question</button>';
  } else {
    controls = Object.entries(fields).map(([key, label]) =>
      textArea(key, label, key === "continuity" ? p.continuity.join("\n") : p[key] ?? "")).join("");
  }
  $("dialog").innerHTML = '<form id="section-editor"><p id="dialog-update-status" role="status">' + (updateBlocked ? 'Project updates unavailable. Saving paused.' : '') + '</p><h2>' + title + '</h2>' + controls +
    '<p id="editor-status" role="status"></p><div class="row spread"><button type="button" data-a="cancel">Cancel</button><button class="gold"' + (writesBlocked() ? ' disabled' : '') + '>Save</button></div></form>';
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
    return JSON.stringify(list) === JSON.stringify(editor.questionsBaseline) ? {} : { openQuestions: list };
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
function refreshEditor(snapshot) {
  if (editor.reloadRequired) return;
  const patch = editorPatch(), dirty = Object.keys(patch).length || composing || editor.stale;
  const compare = [];
  if (editor.id === "questions") {
    if (!dirty && JSON.stringify(editor.questionsBaseline) !== JSON.stringify(snapshot.openQuestions)) {
      for (const q of editor.questions) q.row.remove();
      editor.questions = [];
      editor.questionsBaseline = snapshot.openQuestions.slice();
      for (const question of snapshot.openQuestions) addQuestion(question);
    } else if (JSON.stringify(editor.questionsBaseline) !== JSON.stringify(snapshot.openQuestions))
      compare.push(["Questions",snapshot.openQuestions]);
  } else for (const [key, entry] of Object.entries(editor.originals)) {
    const control = $("dialog").querySelector('[name="' + key + '"]');
    const value = snapshot[key];
    if (!Object.hasOwn(patch,key) && !(composing && control === document.activeElement)) {
      control.value = key === "continuity" ? value.join("\n") : value;
      editor.originals[key] = {original:value,displayed:control.value};
    } else if (JSON.stringify(entry.original) !== JSON.stringify(value)) compare.push([editor.fields[key],value]);
  }
  if (!dirty && !editor.reloadRequired) editor.revision = snapshot.revision;
  else {
    editor.stale = true;
    const status = $("#editor-status");
    editor.latest = snapshot;
    status.innerHTML = '<p>Project changed. Compare saved wording before continuing.</p>' +
      compare.map(([label,value]) => '<p><strong>Saved '+esc(label)+'</strong></p><p class="saved-wording">'+esc(Array.isArray(value)?value.join("\n"):value)+'</p>').join("") +
      btn("continue-section","Continue with my wording") + (compare.length ? btn("section-use-saved","Use saved text") : "") + (editor.previousWording ? btn("section-restore-wording","Restore previous wording") : "");
    $("dialog").querySelector("button.gold").disabled = true;
  }
  if (editor.id === "questions" && snapshot.openQuestionsReadOnly) editor.reloadRequired = true;
}
function showEditorStatus(message) {
  const status = $("#editor-status");
  status.textContent = message;
  if (editor?.previousWording) {
    const restore = document.createElement("button");
    restore.type = "button";
    restore.dataset.a = "section-restore-wording";
    restore.textContent = "Restore previous wording";
    status.append(" ",restore);
  }
}
function discardEditor() {
  if (saving || loading) return false;
  if (editor && (Object.keys(editorPatch()).length || editor.previousWording) && !confirm("Discard unsaved brief edits?")) return false;
  editor = null;
  briefForm = null;
  reviewSession = null;
  $("dialog").close();
  return true;
}
function freezeEditor(locked) {
  if (locked) stopUpdates();
  saving = locked;
  if (!locked) scheduleUpdate(0);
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
  if (saving || loading || writesBlocked() || !editor || editor.reloadRequired || editor.revision !== p.revision) return;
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
    if (result.revision !== session.revision + 1) throw Error("Unexpected save revision.");
    installProject(result);
    editor = null;
    $("dialog").close();
    notify("Saved to " + p.title);
  } catch (err) {
    session.reloadRequired = true;
    showEditorStatus(err.message + " The server may have saved the change. Copy your draft before reloading the project.");
    const status = $("#editor-status");
    if (!status.querySelector('[data-a="reload"]')) {
      const reload = document.createElement("button");
      reload.type = "button";
      reload.dataset.a = "reload";
      reload.textContent = "Reload project";
      status.append(" ", reload);
    }
  } finally {
    clearTimeout(timeout);
    freezeEditor(false);
    if (editor?.reloadRequired || editor?.stale) $("dialog").querySelector('button.gold').disabled = true;
  }
}
function modal(op) {
  if (loading || saving || writesBlocked()) return;
  const s = op === "edit" ? current() : null;
  briefForm = {project:pid,revision:p?.revision,shot:s?.id};
  const input = (name, label, value = "", type = "text") =>
    `<label>${label}<input required type="${type}" name="${name}" value="${esc(value)}"></label>`;
  const area = (name, label, value) =>
    `<label>${label}<textarea name="${name}" rows="5">${esc(value)}</textarea></label>`;
  $("dialog").innerHTML =
    `<form id="${op}"><h2>${{ new: "New project", edit: "Edit shot", add: "New shot", brief: "Edit brief" }[op]}</h2>
 ${op === "new" ? input("title", "Title") + input("project", "Folder ID · lowercase, hyphens allowed") + input("fps", "Frames per second", 24, "number") + input("seconds", "Target seconds", 60, "number") + area("brief", "Brief", "") : input("title", "Shot title", s?.title) + input("frames", "Frames at " + p.delivery.fps + " fps", s?.frames || 3 * p.delivery.fps, "number") + area("direction", "Shot direction · action and camera", s?.direction)}
 <p id="shot-form-status" role="status"></p><div class="row spread"><button type="button" data-a="cancel">Cancel</button><button class="gold">Save</button></div></form>`;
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
  if (pressedRevision !== undefined && pressedRevision !== p?.revision) { pressedRevision = undefined; return; }
  pressedRevision = undefined;
  if (a === "reload") return load(pid || $("#projects").value);
  if (loading) return;
  if (a === "play-cut") return openCut();
  if (a === "reveal") return revealFilm(e.target.closest("[data-a]").dataset.film);
  if (a === "cancel") return discardEditor();
  if (a === "refresh-stem") {
    const control = e.target.closest("[data-a]");
    const id = control.dataset.stem;
    const latest = new Map(stemEntries(p.audio.stems)).get(id);
    const player = control.closest(".stem-player")?.querySelector("audio");
    if (player) { player.pause(); player.remove(); }
    if (latest) screeningStems.set(id,latest);
    else screeningStems.delete(id);
    render(true);
    return;
  }
  if (a === "discard-orphan") {
    if (confirm("Discard this draft?")) { drafts.delete(e.target.closest("[data-a]").dataset.key); render(); }
    return;
  }
  if (a === "discard-draft") {
    if (confirm("Discard this draft?")) { drafts.delete(draftKey(current().id,tid)); fixTarget = null; const text = $("#feedback-text"); if (text) text.value = ""; render(); }
    return;
  }
  if (a === "continue-draft") {
    const draft = activeDraft();
    if (!writesBlocked() && !outdatedMedia && draft?.reread === p.revision && mediaReady && validTake(current(),tid)) {
      drafts.set(draftKey(current().id,tid),newDraft(current(),tid,draft.text,draft.kind)); render(true);
    }
    return;
  }
  if (a.startsWith("brief-review-")) {
    if (editor) return;
    const action = a.slice(13);
    return action === "inspect" ? inspectReview() : decideBrief(action);
  }
  if (editor) {
    if (a === "section-use-saved" || a === "section-restore-wording") {
      if (writesBlocked() || editor.reloadRequired) return;
      const previous = editorPatch();
      const values = a === "section-use-saved" ? Object.fromEntries(Object.keys(previous).map(key => [key,p[key]])) : editor.previousWording;
      if (!values) return;
      editor.previousWording = previous;
      if (editor.id === "questions") {
        for (const q of editor.questions) q.row.remove();
        editor.questions = [];
        for (const value of values.openQuestions || p.openQuestions) addQuestion(value);
      } else for (const [key,value] of Object.entries(values)) {
        const control = $("dialog").querySelector('[name="' + key + '"]');
        control.value = Array.isArray(value) ? value.join("\n") : value;
      }
      editor.stale = true; refreshEditor(p);
      return;
    }
    if (a === "continue-section") {
      if (writesBlocked() || editor.reloadRequired || !editor.stale) return;
      editor.revision = p.revision;
      if (editor.id === "questions") {
        editor.questionsBaseline = p.openQuestions.slice();
      } else for (const key of Object.keys(editor.originals)) {
        const original = p[key];
        const displayed = (Array.isArray(original) ? original.join("\n") : original).replace(/\r\n?/g,"\n");
        editor.originals[key] = {original,displayed};
      }
      editor.stale = false;
      $("dialog").querySelector("button.gold").disabled = false;
      showEditorStatus("Continue editing, then save separately.");

      return;
    }
    if (a === "question-add") addQuestion("", true);
    else if (a === "question-remove") {
      const row = e.target.closest(".question-row");
      editor.questions = editor.questions.filter(q => q.row !== row);
      row.remove();
    } else if (!discardEditor()) return;
    if (a.startsWith("question-")) {
      if (!editor.reloadRequired && !editor.stale) showEditorStatus(Object.keys(editorPatch()).length ? "Unsaved edits" : "");
      return;
    }
  }
  if (a.startsWith("section-")) return sectionModal(a.slice(8));
  if (["new", "edit", "add"].includes(a)) return modal(a);
  if (a === "browse-prev" || a === "browse-next") return browseQuestion(a === "browse-prev" ? -1 : 1);
  if (a === "direction") { directionOpen = !directionOpen; return render(true); }
  if (a === "preview") {
    if (!expanded || !current()) return;
    const s = current();
    const raw = e.target.closest("[data-a]").dataset.take;
    const target = raw ? JSON.parse(raw) : null;
    if (typeof target !== "string" || !context(p, s.id, target)) return notify("Take target is missing or ambiguous.");
    outdatedMedia = false;
    newTakes.delete(takeKey(s.id,target));
    tid = target; mode = "Take";
    if (selectedTake(s)) setPreference(s,mode);
    render();
    $('.take-card[aria-pressed="true"]')?.focus?.({preventScroll: true});
    return;
  }
  if (pickerOps.includes(a)) {
    if (a === "undo") {
      if (!current() || !undoEdit || undoEdit.shot !== current()?.id || undoEdit.revision !== p.revision) return;
      return save(a, {id: undoEdit.id}).catch(err => notify(err.message));
    }
    if (!expanded || !current() || mode !== "Take" || !validTake(current(), tid) || outdatedMedia || (a === "use" && !mediaReady)) return;
    return save(a, {id: tid}).catch(err => notify(err.message));
  }
  if (a === "feedback-context") {
    const dataset = e.target.closest("[data-a]").dataset;
    const shot = JSON.parse(dataset.shot);
    const take = dataset.take === undefined ? null : JSON.parse(dataset.take);
    const s = context(p, shot, take);
    if (!s) return;
    if (tab !== 0 || current() !== s) clearUndo();
    directionOpen = false;
    outdatedMedia = false;
    tab = 0;
    index = p.shots.indexOf(s); expanded = true; unavailableShot = undefined;
    tid = take ?? chosen(s)?.id;
    mode = take == null ? startingMode(s) : "Take";
    historyOpen = take == null;
    if (mode === "Take") newTakes.delete(takeKey(s.id,tid));
    render();
    revealTile();
    if (historyOpen) $(".shot-history")?.scrollIntoView?.({block:"nearest"});
    return;
  }
  if (a === "fix" || a === "fix-cancel") {
    if (!expanded || !current() || mode !== "Take" || !validTake(current(),tid)) return;
    if (a === "fix" && (!mediaReady || writesBlocked() || outdatedMedia)) return;
    const draft = activeDraft(), kind = a === "fix" ? "correction" : "note";
    if (draft) draft.kind = kind;
    fixTarget = a === "fix" ? draftKey(current().id,tid) : null;
    updateMediaControls();
    $("#feedback-text")?.focus?.({preventScroll:true});
    return;
  }
  if (a.startsWith("feedback-")) return save("feedbackTransition", {
    item: Number(e.target.closest("[data-a]").dataset.item), action: a.slice(9)
  });
  if (a.startsWith("tab")) {
    const next = +a.slice(3);
    if (tab === 2 && next !== tab) questionIndex = 0;
    if (tab !== next) { outdatedMedia = false; clearUndo(); if (next === 0) expanded = false; }
    tab = next;
  }
  else if (a === "collapse") return collapse();
  else if (a.startsWith("preset-")) {
    outdatedMedia = false;
    preset = a.slice(7);
    if (expanded && current()) followSource(current());
    render(); if (expanded) revealTile(); return;
  }
  else if (a === "inspect-takes") {
    outdatedMedia = false;
    tid = selectedTake(current())?.id ?? current().takes.at(-1)?.id;
    mode = "Take";
    newTakes.delete(takeKey(current().id,tid));
  }
  else if (a.startsWith("jump")) return jump(+a.slice(4),true);
  else if (["prev", "next"].includes(a))
    return jump(
      Math.max(0, Math.min(p.shots.length - 1, index + (a === "next" ? 1 : -1))),
    );
  else if (["Storyboard","Previs"].includes(a)) {
    if (!expanded || !current()) return;
    outdatedMedia = false;
    mode = a; setPreference(current(),a);
  }
  else if (["mix", "export"].includes(a))
    return !outdatedMedia && save(a, { id: a === "mix" ? mix : film });
  render();
};
document.onchange = (e) => {
  const v = e.target.value;
  if (saving) { if (e.target.id === "projects") e.target.value = pid; return; }
  if (loading && e.target.id !== "projects") return;
  if (e.target.dataset?.sourceIndex !== undefined) {
    const i = Number(e.target.dataset.sourceIndex);
    const gridScroll = $("#shot-list")?.scrollTop || 0;
    const restoreSourceFocus = () => {
      $(`select[data-source-index="${i}"]`)?.focus?.({preventScroll:true});
      const grid = $("#shot-list");
      if (grid) grid.scrollTop = gridScroll;
    };
    setPreference(p.shots[i],v);
    if (expanded && index === i) { outdatedMedia = false; mode = v; if (v === "Take" && !validTake(current(),tid)) followSource(current()); }
    if (expanded && index !== i) {
      const oldGrid = $("#shot-list");
      if (oldGrid) {
        const temporary = document.createElement("div");
        temporary.innerHTML = shots();
        const nextGrid = temporary.querySelector("#shot-list");
        oldGrid.children[0].replaceWith(nextGrid.children[0]);
        bindTileMedia();
        if (preferenceStorageFailed) notify("Source preferences are available for this session only.");
        restoreSourceFocus();
        return;
      }
    }
    render();
    restoreSourceFocus();
    return;
  }
  switch (e.target.id) {
    case "projects":
      return load(v);
    case "film":
      outdatedMedia = false;
      film = v;
      mix = "";
      break;
    case "mix":
      outdatedMedia = false;
      mix = v;
      break;
    default:
      return;
  }
  render();
};
document.onsubmit = async (e) => {
  e.preventDefault();
  if (saving || loading || writesBlocked() || (pressedRevision !== undefined && pressedRevision !== p?.revision)) return;
  if (e.target.id === "section-editor") return submitSection();
  pressedRevision = undefined;
  if (briefForm && e.target.id !== "feedback-editor" && (briefForm.project !== pid || briefForm.revision !== p?.revision)) return;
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
      const draft = activeDraft();
      if (outdatedMedia || !mediaReady || mode !== "Take" || draft?.revision !== p.revision || draft?.error || draft?.reread !== undefined) return;
      const note = d.note.replace(/^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g, "");
      if (!draft || !note || [...note].length > 4000) throw Error("Enter feedback text (up to 4000 characters).");
      const op = draft.kind;
      if (op === "correction" && draft.id === null) throw Error("Correction requires a take target.");
      if (!await save(op, {note, shot: draft.shot, id: draft.id}, draft)) return;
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
    briefForm = null;
    $("dialog").close();
  } catch (err) {
    alert(err.message);
  }
};
document.oninput = (e) => {
  if (e.target.id === "mix-volume") {
    mixVolume = Number(e.target.value);
    if (mixPlayer) mixPlayer.volume.gain.value = mixVolume;
    return;
  }
  if (e.target.id === "feedback-text" && !saving) {
    const key = draftKey(current().id,tid);
    const kind = draftKind(), draft = activeDraft() || newDraft(current(),tid,e.target.value,kind);
    draft.text = e.target.value;
    if (draft.text) drafts.set(key,draft);
    else { drafts.delete(key); fixTarget = kind === "correction" ? key : null; }
    updateMediaControls();
    return;
  }
  if (!editor || saving) return;
  if (e.target.name === "nextAction") editor.nextActionTouched = true;
  if (!editor.reloadRequired && !editor.stale) showEditorStatus(Object.keys(editorPatch()).length ? "Unsaved edits" : "");
};
$("dialog").oncancel = (e) => {
  if (saving || editor || reviewSession || briefForm) { e.preventDefault(); discardEditor(); }
};
document.onkeydown = e => {
  if (saving || loading || tab !== 0 || !expanded || e.altKey || e.ctrlKey || e.shiftKey || e.metaKey || $("dialog").open) return;
  if (e.target.closest?.("input,textarea,select,video,audio,[contenteditable],dialog")) return;
  if (e.key === "Escape") { e.preventDefault(); collapse(); }
  else if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); jump(index+(e.key==="ArrowRight"?1:-1)); }
};
window.onbeforeunload = (e) => {
  if (saving || drafts.size || (editor && (Object.keys(editorPatch()).length || editor.previousWording))) {
    e.preventDefault();
    e.returnValue = "";
  }
};
window.onunhandledrejection = (e) => notify(e.reason.message);
load();
window.addEventListener?.("resize", () => { if (p && tab === 0) fitDirection(); });
if (document.addEventListener) {
  document.addEventListener("visibilitychange", () => { if (!document.hidden) scheduleUpdate(0); });
  window.addEventListener("online", () => scheduleUpdate(0));
  document.addEventListener("pointerdown", () => { pressedRevision = p?.revision; }, true);
  document.addEventListener("keydown", () => { pressedRevision = p?.revision; }, true);
  document.addEventListener("compositionstart", () => { composing = true; });
  document.addEventListener("compositionend", () => { composing = false; });
}
