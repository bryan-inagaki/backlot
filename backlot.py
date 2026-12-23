#!/usr/bin/env python3
"""Backlot • local production records, review and handoff. No generation client."""

import fcntl, time, uuid
from contextlib import contextmanager
import argparse, csv, hashlib, json, mimetypes, os, re, subprocess, sys, tempfile, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
PROJECTS = ROOT / "projects"
TEMPLATE = ROOT / ".agents/skills/backlot/assets/project.json"
LOCK = threading.Lock()
MEDIA = {}
STATES = ("unreviewed", "approved", "changes", "rejected")
BRIEF_FIELDS = (
    "intent", "audience", "desiredEmotionalResponse", "storyBeats",
    "charactersAndSubjects", "locations", "visualStyle", "cinematography",
    "lighting", "sound", "music", "dialogue", "durationGoal", "aspectRatio",
    "deliveryRequirements", "constraints", "exclusions",
)
CREATIVE_FIELDS = ("brief", *BRIEF_FIELDS)
TEXT_FIELDS = (*CREATIVE_FIELDS, "nextAction")
LIMIT = 65536
LOCK_TIMEOUT = 2.0
FIRST_ACTION = "Plan the first shot."


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def slug(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", value),
        "Use a short lowercase ID with letters, numbers and hyphens.",
    )
    return value


def folder(pid):
    return PROJECTS / slug(pid)


def load(pid):
    return json.loads((folder(pid) / "project.json").read_text(encoding="utf-8"))


def store(pid, p):
    target = folder(pid)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target, delete=False) as f:
            temp = Path(f.name)
            json.dump(p, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, target / "project.json")
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


@contextmanager
def project_lock(pid):
    with (folder(pid) / ".write.lock").open("a") as lock:
        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                require(time.monotonic() < deadline, "Project is busy. Reread and try again.")
                time.sleep(0.025)
        yield


def revision(value):
    require(type(value) is int and value >= 0, "Revision must be a nonnegative integer.")
    return value


def cli_revision(value):
    if not re.fullmatch(r"[0-9]+", value):
        raise argparse.ArgumentTypeError("revision must be a nonnegative integer")
    return int(value)


def current_revision(p):
    return revision(p.get("revision", 0))


def expect_revision(p, value):
    require(revision(value) == current_revision(p),
            "Project changed. Reread or refresh before saving.")


FEEDBACK_FIELDS = ("id", "kind", "text", "shot", "take", "createdRevision", "state")
FEEDBACK_STATES = ("open", "deferred", "resolved", "discarded")
UNRESOLVED = ("open", "deferred")
# Each action maps the states it accepts to the state it leaves behind.
FEEDBACK_ACTIONS = {
    "defer": (("open",), "deferred"),
    "resolve": (UNRESOLVED, "resolved"),
    "discard": (UNRESOLVED, "discarded"),
    "reopen": (("deferred", "resolved", "discarded"), "open"),
}
FLAG_TEXT = "Needs work"


def target(items, uid):
    matches = [item for item in items if item.get("id") == uid]
    require(len(matches) == 1 and isinstance(uid, str) and bool(uid.strip()),
            "Missing or ambiguous feedback target.")
    return matches[0]


def feedback_record(p):
    items = p.get("feedback", [])
    error = "Invalid project feedback. Restore a valid project backup before continuing."
    require(isinstance(items, list), error)
    ids, flags = set(), set()
    for item in items:
        require(isinstance(item, dict) and all(key in item for key in FEEDBACK_FIELDS), error)
        require(type(item["id"]) is int and item["id"] == item["createdRevision"]
                and type(item["createdRevision"]) is int
                and 0 < item["id"] <= current_revision(p) and item["id"] not in ids
                and item["kind"] in ("correction", "flag")
                and isinstance(item["text"], str) and 0 < len(item["text"]) <= 4000
                and item["text"] == item["text"].strip()
                and (item["kind"] != "flag" or item["text"] == FLAG_TEXT)
                and item["state"] in FEEDBACK_STATES, error)
        s = target(p["shots"], item["shot"])
        target(s["takes"], item["take"])
        ids.add(item["id"])
        if item["kind"] == "flag" and item["state"] in UNRESOLVED:
            pair = (item["shot"], item["take"])
            require(pair not in flags, error)
            flags.add(pair)
    return items


def new_feedback(p, kind, text, shot, take):
    n = current_revision(p) + 1
    item = dict(id=n, kind=kind, text=text, shot=shot, take=take,
                createdRevision=n, state="open")
    p.setdefault("feedback", []).append(item)
    return item


def unresolved_flag(p, shot, take):
    return any(item["kind"] == "flag" and item["state"] in UNRESOLVED
               and item["shot"] == shot and item["take"] == take
               for item in feedback_record(p))


PICKER_OPS = ("use", "remove", "reject", "restore")


def activity_record(p):
    n = current_revision(p)
    record = p.get("activity", {"baseline": n, "entries": []})
    error = "Invalid project activity. Restore a valid project backup before continuing."
    require(isinstance(record, dict) and set(record) == {"baseline", "entries"}, error)
    baseline, entries = record["baseline"], record["entries"]
    require(type(baseline) is int and 0 <= baseline <= n
            and isinstance(entries, list) and len(entries) == n - baseline, error)
    # Each operation has a closed set of details; arbitrary request or media fields
    # must never become part of the activity log.
    text = lambda v: isinstance(v, str)
    identifier = lambda v: text(v) and bool(v.strip())
    optional_id = lambda v: v is None or identifier(v)
    note = lambda v: text(v) and 0 < len(v) <= 4000 and v == v.strip()
    item_id = lambda v: type(v) is int and v > 0
    frames = lambda v: type(v) is int and v > 0
    status = lambda v: v in STATES
    def fields(allowed):
        return lambda v: (isinstance(v, list) and all(text(x) and x in allowed for x in v)
                          and len(v) == len(set(v)))
    brief_fields = fields((*TEXT_FIELDS, "openQuestions"))
    id_list = lambda v: isinstance(v, list) and all(identifier(x) for x in v) and len(v) == len(set(v))
    schemas = {
        "add": {"shot": identifier, "frames": frames},
        "plan": {"shot": identifier, "previousFrames": frames, "frames": frames,
                 "fields": fields(("title", "frames", "direction"))},
        "shots": {"shots": id_list, "changed": id_list, "removed": id_list, "targetFrames": frames},
        "note": {"shot": identifier, "take": optional_id, "note": note},
        "review": {"shot": identifier, "take": identifier, "previousStatus": status,
                   "status": status, "clearedSelection": optional_id},
        "correction": {"shot": identifier, "take": identifier, "item": item_id,
                       "text": note, "state": lambda v: v == "open"},
        "feedbackTransition": {"shot": identifier, "take": identifier, "item": item_id,
                               "previousState": lambda v: v in FEEDBACK_STATES,
                               "state": lambda v: v in FEEDBACK_STATES},
        "select": {"shot": identifier, "previous": optional_id, "selected": identifier},
        "mix": {"previous": optional_id, "selected": identifier},
        "export": {"previous": optional_id, "selected": identifier},
        "attach": {"shot": identifier, "take": identifier, "status": lambda v: v == "unreviewed"},
        "link": {"kind": lambda v: v in ("reference", "storyboard", "previs", "stem", "mix", "film"),
                 "id": identifier},
        "brief": {"fields": lambda v: fields(("brief", "continuity"))(v) and len(v) == 2},
        "briefPatch": {"fields": lambda v: v == ["continuity"] or (brief_fields(v) and bool(v))},
        "briefReview": {"action": lambda v: v in ("submit", "request-changes", "approve")},
    }
    picker_schema = {"shot": identifier, "take": identifier, "previousStatus": status,
                     "status": status, "previousSelected": optional_id, "selected": optional_id}
    schemas.update({op: picker_schema for op in PICKER_OPS})
    schemas["undo"] = dict(picker_schema, reversedRevision=item_id)
    for expected, entry in enumerate(entries, baseline + 1):
        require(isinstance(entry, dict) and type(entry.get("revision")) is int
                and entry["revision"] == expected and text(entry.get("op"))
                and entry["op"] in schemas, error)
        schema = schemas[entry["op"]]
        if entry["op"] == "review" and "item" in entry:
            schema = dict(schema, item=item_id, state=lambda v: v == "open")
            require(entry.get("status") == "changes" and entry["item"] == expected, error)
        if entry["op"] == "correction":
            require(entry.get("item") == expected, error)
        if entry["op"] == "feedbackTransition":
            require(any(entry.get("previousState") in before and entry.get("state") == after
                        for before, after in FEEDBACK_ACTIONS.values()), error)
        require(set(entry) == {"revision", "op", *schema}
                and all(check(entry[key]) for key, check in schema.items()), error)
        if entry["op"] == "feedbackTransition":
            require(entry["item"] < expected, error)
            if entry["item"] > baseline:
                creation = entries[entry["item"] - baseline - 1]
                require(creation["op"] in ("review", "correction")
                        and creation.get("item") == entry["item"]
                        and creation["shot"] == entry["shot"]
                        and creation["take"] == entry["take"], error)
        if entry["op"] in (*PICKER_OPS, "undo"):
            op = entry["op"]
            before, after = entry["previousStatus"], entry["status"]
            old, new, take = entry["previousSelected"], entry["selected"], entry["take"]
            require((old != take or before == "approved") and
                    (new != take or after == "approved"), error)
            if op == "use":
                require(old != take and new == take and after == "approved", error)
            elif op == "remove":
                require(old == take and new is None and before == after == "approved", error)
            elif op == "reject":
                require(before != "rejected" and after == "rejected" and
                        new == (None if old == take else old), error)
            elif op == "restore":
                require(before == "rejected" and after == "unreviewed" and old == new, error)
            else:
                require(expected > baseline + 1 and entry["reversedRevision"] == expected - 1, error)
                prior = entries[expected - baseline - 2]
                require(prior["op"] in PICKER_OPS and
                        all(entry[k] == prior[v] for k, v in (
                            ("shot", "shot"), ("take", "take"),
                            ("status", "previousStatus"), ("previousStatus", "status"),
                            ("selected", "previousSelected"), ("previousSelected", "selected"))), error)
        if entry["op"] == "plan":
            require(("frames" in entry["fields"]) == (entry["previousFrames"] != entry["frames"]), error)
        elif entry["op"] == "review" and entry["clearedSelection"] is not None:
            require(entry["clearedSelection"] == entry["take"] and entry["status"] != "approved", error)
    return record


def changes(p, since):
    brief_record(p)
    n = current_revision(p)
    require(revision(since) <= n, "Requested revision is in the future.")
    record = activity_record(p)
    return dict(revision=n, baseline=record["baseline"], complete=since >= record["baseline"],
                entries=[entry for entry in record["entries"] if entry["revision"] > since])


def reviewed_through(p, activity):
    if "reviewedThrough" not in p:
        return None
    n = p["reviewedThrough"]
    require(type(n) is int and activity["baseline"] <= n <= current_revision(p),
            "Invalid reviewedThrough checkpoint. Restore a valid project backup before continuing.")
    return n


def film_choice(s):
    """The shot's chosen take ID, or None when there is no valid choice."""
    try:
        return valid_choice(s)
    except ValueError:
        return None


def review_notes(p):
    """Every saved observation in shot order, and how many records had no text."""
    notes, skipped = [], 0
    ids = [s["id"] for s in p["shots"]]
    for s in p["shots"]:
        chosen = film_choice(s) if ids.count(s["id"]) == 1 else None
        for n in s.get("notes", []):
            if not (isinstance(n, dict) and isinstance(n.get("text"), str) and n["text"].strip()):
                skipped += 1
                continue
            take = n.get("take")
            if take is not None and not isinstance(take, str):
                take = ""  # Same label as Studio. Opaque legacy values stay on disk.
            note = dict(shot=s["id"], take=take, text=n["text"],
                        inFilm=take is not None and take == chosen)
            if ids.count(s["id"]) != 1 or (take is not None and (
                    not take.strip() or sum(t["id"] == take for t in s["takes"]) != 1)):
                note["targetMissing"] = True
            notes.append(note)
    return notes, skipped


def review_snapshot(pid, p):
    error = "Invalid project record. Restore a valid project backup before continuing."
    require(isinstance(p, dict) and isinstance(p.get("title"), str)
            and isinstance(p.get("delivery"), dict)
            and isinstance(p.get("audio"), dict)
            and isinstance(p.get("continuity"), list), error)
    for items in (p, p["audio"]):
        keys = ("shots", "references", "exports") if items is p else ("stems", "mixes")
        for key in keys:
            require(isinstance(items.get(key), list)
                    and all(isinstance(item, dict) for item in items[key]), error)
    for s in p["shots"]:
        require(isinstance(s, dict) and isinstance(s.get("id"), str)
                and bool(s["id"].strip()) and isinstance(s.get("takes"), list)
                and isinstance(s.get("notes", []), list), error)
        for take in s["takes"]:
            require(isinstance(take, dict) and isinstance(take.get("id"), str)
                    and bool(take["id"].strip()) and take.get("status") in STATES, error)
    try:
        brief_record(p)
        activity = activity_record(p)
        through = reviewed_through(p, activity)
    except (KeyError, TypeError, AttributeError):
        raise ValueError(error) from None
    cursor = through if through is not None else 0
    items = sorted(feedback_record(p), key=lambda item: item["createdRevision"])
    texts = {item["id"]: item["text"] for item in items}
    chosen = {s["id"]: film_choice(s) for s in p["shots"]}
    notes, skipped = review_notes(p)
    return dict(project=pid, revision=current_revision(p), reviewedThrough=through,
                baseline=activity["baseline"], complete=cursor >= activity["baseline"],
                entries=[dict(entry, text=texts.get(entry["item"]))
                         if entry["op"] == "feedbackTransition" else entry
                         for entry in activity["entries"] if entry["revision"] > cursor],
                **{state: [dict({key: item[key] for key in FEEDBACK_FIELDS},
                                inFilm=item["take"] == chosen[item["shot"]])
                           for item in items if item["state"] == state]
                   for state in UNRESOLVED},
                notes=notes, skippedNotes=skipped)


def confirm_review(pid, through):
    with project_lock(pid):
        p = load(pid)
        snapshot = review_snapshot(pid, p)
        require(snapshot["baseline"] <= revision(through) <= snapshot["revision"],
                "Review revision is outside saved activity coverage. Reread the project.")
        previous = snapshot["reviewedThrough"]
        require(previous is None or through >= previous,
                "Review checkpoint cannot move backwards. Reread the project.")
        if through != previous:
            p["reviewedThrough"] = through
            try:
                store(pid, p)
            except OSError as err:
                raise ValueError("Could not confirm review. Reread the checkpoint before retrying: " + str(err)) from err
        return dict(project=pid, reviewedThrough=through, revision=snapshot["revision"])


def mutate(pid, apply):
    with project_lock(pid):
        p = load(pid)
        n = current_revision(p)
        activity = activity_record(p)
        reviewed_through(p, activity)
        record = brief_record(p)
        p["briefReview"] = record["briefReview"]
        event = apply(p)
        p["revision"] = n + 1
        p["briefReview"], _ = review_record(p)
        activity["entries"].append(dict(event, revision=n + 1))
        p["activity"] = activity
        activity_record(p)
        feedback_record(p)
        store(pid, p)
        return p


def brief_record(p):
    feedback_record(p)
    record = {"revision": current_revision(p)}
    for key in TEXT_FIELDS:
        value = p.get(key, "")
        require(isinstance(value, str), "Invalid stored " + key + ": expected text.")
        record[key] = value
    questions = p.get("openQuestions", [])
    require(isinstance(questions, list), "Invalid stored openQuestions: expected a list.")
    record["openQuestions"] = questions
    record["briefReview"], record["reviewWarning"] = review_record(p)
    return record


def creative_copy(p):
    content = {key: p.get(key, "") for key in CREATIVE_FIELDS}
    require(all(isinstance(value, str) for value in content.values()),
            "Invalid creative text. Repair the project record before continuing.")
    return content


def nonblank(content):
    return any(value.strip() for value in content.values())


def review_record(p):
    error = "Invalid brief review metadata. Restore a valid project backup before continuing."
    current = creative_copy(p)
    record = p.get("briefReview", {"status": "draft", "submission": None, "approvals": []})
    require(isinstance(record, dict) and set(record) == {"status", "submission", "approvals"}, error)
    status, submission, approvals = record["status"], record["submission"], record["approvals"]
    require(status in ("draft", "inReview", "approved") and isinstance(approvals, list), error)

    def valid_copy(content):
        return (isinstance(content, dict) and set(content) == set(CREATIVE_FIELDS)
                and all(isinstance(v, str) for v in content.values()) and nonblank(content))

    require(valid_copy(submission) if status == "inReview" else submission is None, error)
    previous = 0
    for number, snapshot in enumerate(approvals, 1):
        require(isinstance(snapshot, dict) and set(snapshot) == {"number", "revision", "creative"}, error)
        require(type(snapshot["number"]) is int and snapshot["number"] == number
                and type(snapshot["revision"]) is int
                and previous < snapshot["revision"] <= current_revision(p)
                and valid_copy(snapshot["creative"]), error)
        previous = snapshot["revision"]
    require(status != "approved" or bool(approvals), error)
    if ((status == "inReview" and submission != current)
            or (status == "approved" and approvals[-1]["creative"] != current)):
        return {"status": "draft", "submission": None, "approvals": approvals}, (
            "Saved creative direction differs from its review copy. Review has reopened as Draft.")
    return record, None


def review_brief(p, action, expected):
    expect_revision(p, expected)
    record, warning = review_record(p)
    status = record["status"]
    content = creative_copy(p)
    if action == "submit" and status == "draft":
        require(nonblank(content), "Add some creative text before submitting for review.")
        p["briefReview"] = dict(record, status="inReview", submission=content)
    elif action == "request-changes" and status == "inReview":
        p["briefReview"] = dict(record, status="draft", submission=None)
    elif action == "approve" and status == "inReview" and not warning:
        snapshot = dict(number=len(record["approvals"]) + 1,
                        revision=current_revision(p) + 1, creative=record["submission"])
        p["briefReview"] = dict(record, status="approved", submission=None,
                                approvals=[*record["approvals"], snapshot])
    else:
        raise ValueError("Review action unavailable. Reread the saved brief before deciding.")
    return dict(op="briefReview", action=action)


def update_brief(p, patch, expected):
    expect_revision(p, expected)
    record = brief_record(p)
    require(isinstance(patch, dict) and patch, "Provide a nonempty JSON object of editable keys.")
    for key, value in patch.items():
        require(key in (*TEXT_FIELDS, "openQuestions"), "Unknown or protected brief key.")
        if key == "openQuestions":
            require(all(isinstance(x, str) for x in record[key]),
                    "Legacy openQuestions contains non-text entries; omit it to edit other fields.")
            require(isinstance(value, list) and all(isinstance(x, str) for x in value),
                    "openQuestions must be a list of strings.")
        else:
            require(isinstance(value, str), key + " must be text.")
    p.update(patch)
    if "nextAction" in patch:
        p["nextActionExplicit"] = True
    return dict(op="briefPatch", fields=list(patch))


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key.")
        result[key] = value
    return result


def read_patch():
    payload = sys.stdin.buffer.read(LIMIT + 1)
    require(len(payload) <= LIMIT, "Patch exceeds 65,536 bytes. Submit smaller patches.")
    try:
        patch = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_keys)
        json.dumps(patch, ensure_ascii=False).encode("utf-8")
        return patch
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Provide a valid UTF-8 JSON object.") from None


def fresh(title, brief, fps=24, seconds=60):
    require(
        isinstance(title, str) and 0 < len(title.strip()) < 121,
        "Enter a project title.",
    )
    require(
        isinstance(brief, str) and 0 < fps <= 120 and 0 < seconds <= 86400,
        "Invalid project settings.",
    )
    p = json.loads(TEMPLATE.read_text())
    p.update(
        title=title.strip(),
        brief=brief,
        revision=0,
        history=[],
        nextAction=FIRST_ACTION,
    )
    p["delivery"].update(fps=fps, targetFrames=round(fps * seconds))
    return p


def create(pid, p):
    folder(pid).mkdir(parents=True, exist_ok=False)
    p.setdefault("activity", {"baseline": current_revision(p), "entries": []})
    store(pid, p)


def pick(items, uid):
    item = next((x for x in items if x["id"] == uid), None)
    require(item is not None, "Unknown selection.")
    return item


def shot(uid, title, frames, direction):
    require(
        isinstance(title, str)
        and title.strip()
        and isinstance(direction, str)
        and type(frames) is int
        and frames > 0,
        "Enter a shot title and positive frame count.",
    )
    return dict(
        id=uid,
        title=title.strip(),
        frames=frames,
        direction=direction,
        takes=[],
        selected=None,
        notes=[],
    )


def begin_planning(p, first):
    if p["stage"] == "discovery":
        p["stage"] = "planning"
        if first and not p.get("nextActionExplicit") and (
            "nextAction" not in p or p["nextAction"] == FIRST_ACTION
        ):
            p["nextAction"] = "Review the shot list and reference coverage."


def set_shots(p, items, expected, seconds=None):
    """Replace the ordered shot list, keeping the record of every shot that stays."""
    expect_revision(p, expected)
    fps = p["delivery"]["fps"]

    def count(value):
        require(type(value) in (int, float) and 0 < value <= 86400, "Enter positive seconds.")
        return max(1, round(value * fps))

    require(isinstance(items, list) and items, "Provide a JSON array with every shot in order.")
    old = {s["id"]: s for s in p["shots"]}
    require(len(old) == len(p["shots"]), "Duplicate shot ID.")
    result, changed = [], []
    for item in items:
        require(isinstance(item, dict) and set(item) in (
            {"id", "title", "direction", "seconds"}, {"id", "title", "direction", "frames"}),
            "Each shot needs id, title, direction and either seconds or frames.")
        uid = item["id"]
        require(isinstance(uid, str) and all(s["id"] != uid for s in result), "Duplicate or invalid shot ID.")
        if uid not in old:
            slug(uid)
        planned = shot(uid, item["title"],
                       count(item["seconds"]) if "seconds" in item else item["frames"], item["direction"])
        s = old.get(uid, planned)
        fields = ("title", "frames", "direction")
        if uid not in old or any(s[k] != planned[k] for k in fields):
            changed.append(uid)
        s.update({k: planned[k] for k in fields})
        result.append(s)
    kept = {s["id"] for s in result}
    removed = [uid for uid in old if uid not in kept]
    for uid in removed:
        require(not old[uid]["takes"] and not old[uid].get("notes"),
                "Shot " + uid + " has takes or notes. Keep it in the list.")
    if seconds is not None:
        p["delivery"]["targetFrames"] = count(seconds)
    p["shots"] = result
    begin_planning(p, not old)
    return dict(op="shots", shots=[s["id"] for s in result], changed=changed, removed=removed,
                targetFrames=p["delivery"]["targetFrames"])


def show_shots(pid, p):
    brief_record(p)
    fps = p["delivery"]["fps"]
    return dict(project=pid, revision=current_revision(p), fps=fps,
                scheduledSeconds=round((sum(p.get("bumpers", {}).values())
                                        + sum(s["frames"] for s in p["shots"])) / fps, 3),
                targetSeconds=round(p["delivery"]["targetFrames"] / fps, 3),
                shots=[dict(id=s["id"], title=s["title"], direction=s["direction"], frames=s["frames"],
                            seconds=round(s["frames"] / fps, 3), storyboard=s.get("storyboard"),
                            previs=s.get("previs"), selected=s["selected"],
                            takes=[dict(id=t["id"], status=t["status"], path=t.get("path")) for t in s["takes"]])
                       for s in p["shots"]])


def valid_choice(s):
    selected = s.get("selected")
    if selected is not None:
        matches = [take for take in s["takes"] if take.get("id") == selected]
        require(isinstance(selected, str) and bool(selected.strip()) and len(matches) == 1
                and matches[0].get("status") == "approved",
                "Invalid choice. Repair the stored selection before making take decisions.")
    return selected


def picker_change(p, data):
    op = data["op"]
    require(set(data) == {"project", "revision", "op", "shot", "id"}, "Invalid take action payload.")
    s = target(p["shots"], data["shot"])
    take = target(s["takes"], data["id"])
    old = valid_choice(s)
    before = take["status"]
    new, after = old, before
    event = dict(op=op, shot=s["id"], take=take["id"], previousSelected=old,
                 previousStatus=before)
    if op == "use":
        require(old != take["id"], "Take is already in film.")
        new, after = take["id"], "approved"
    elif op == "remove":
        require(old == take["id"], "Take is not in film.")
        new = None
    elif op == "reject":
        require(before != "rejected", "Take is already rejected.")
        new, after = (None if old == take["id"] else old), "rejected"
    elif op == "restore":
        require(before == "rejected", "Take is not rejected.")
        after = "unreviewed"
    else:
        entries = activity_record(p)["entries"]
        require(entries and entries[-1]["op"] in PICKER_OPS, "No eligible edit to undo.")
        prior = entries[-1]
        require(prior["shot"] == s["id"] and prior["take"] == take["id"] and
                prior["status"] == before and prior["selected"] == old,
                "Undo target or state changed. Reread the project.")
        new, after = prior["previousSelected"], prior["previousStatus"]
        event["reversedRevision"] = prior["revision"]
        if new is not None:
            restored = target(s["takes"], new)
            require((after if restored is take else restored["status"]) == "approved",
                    "Undo would restore an invalid choice.")
    require(before in STATES, "Invalid take status.")
    s["selected"], take["status"] = new, after
    return dict(event, selected=new, status=after)


def change(p, data):
    expect_revision(p, data.get("revision"))
    feedback_record(p)
    op = data["op"]
    require(not {"feedback", "state", "kind", "createdRevision", "item"} & data.keys()
            or (op == "feedbackTransition" and set(data) ==
                {"project", "revision", "op", "item", "action"}), "Protected feedback metadata.")
    require(not {"briefReview", "reviewWarning", "submission", "approvals", "reviewedThrough"} & data.keys()
            and (op == "review" or "status" not in data),
            "Review metadata is protected.")
    if op == "briefReview":
        require(set(data) == {"project", "revision", "op", "action"}, "Invalid review action payload.")
        return review_brief(p, data["action"], data["revision"])
    event = dict(op=op)
    shots = p["shots"]
    if op in (*PICKER_OPS, "undo"):
        event = picker_change(p, data)
    elif op == "feedbackTransition":
        require(set(data) == {"project", "revision", "op", "item", "action"}
                and type(data["item"]) is int, "Invalid feedback action.")
        item = next((x for x in feedback_record(p) if x["id"] == data["item"]), None)
        require(item is not None, "Unknown feedback item.")
        previous = item["state"]
        action = data["action"]
        require(isinstance(action, str) and action in FEEDBACK_ACTIONS, "Unknown feedback action.")
        allowed, state = FEEDBACK_ACTIONS[action]
        require(previous in allowed, "Invalid feedback transition.")
        if item["kind"] == "flag" and previous not in UNRESOLVED and state == "open":
            require(not unresolved_flag(p, item["shot"], item["take"]), "An unresolved flag already exists.")
        item["state"] = state
        event.update(item=item["id"], shot=item["shot"], take=item["take"], previousState=previous, state=state)
    elif op == "add":
        # A saved shot list can leave gaps in the numbering.
        number = len(shots) + 1
        while any(x["id"] == f"{number:02}" for x in shots):
            number += 1
        uid = f"{number:02}"
        first = not shots
        shots.append(shot(uid, data["title"], data["frames"], data["direction"]))
        event.update(shot=uid, frames=shots[-1]["frames"])
        begin_planning(p, first)
    elif op == "briefPatch":
        patch = data.get("patch")
        if isinstance(patch, dict) and set(patch) == {"continuity"}:
            brief_record(p)
            require(isinstance(patch["continuity"], list)
                    and all(isinstance(x, str) for x in patch["continuity"]),
                    "Invalid continuity.")
            p["continuity"] = patch["continuity"]
        else:
            update_brief(p, patch, data.get("revision"))
        event["fields"] = list(patch)
    elif op == "brief":
        brief_record(p)
        require(
            isinstance(data["brief"], str)
            and isinstance(data["continuity"], list)
            and all(isinstance(x, str) for x in data["continuity"]),
            "Invalid brief.",
        )
        p.update(brief=data["brief"], continuity=data["continuity"])
        event["fields"] = ["brief", "continuity"]
    elif op == "mix":
        previous = p["audio"].get("selectedMix")
        p["audio"]["selectedMix"] = pick(p["audio"]["mixes"], data["id"])["id"]
        event.update(previous=previous, selected=p["audio"]["selectedMix"])
    elif op == "export":
        item = pick(p["exports"], data["id"])
        require(
            item["status"] != "rejected",
            "Rejected experiment. Retain it for comparison only.",
        )
        event.update(previous=p.get("selectedExport"), selected=item["id"])
        p["selectedExport"] = item["id"]
    else:
        s = pick(shots, data["shot"])
        event["shot"] = s["id"]
        if op == "plan":
            updated = shot(s["id"], data["title"], data["frames"], data["direction"])
            # Older versions accepted True as a positive one-frame duration.
            if s["frames"] is True:
                s["frames"] = 1
            fields = [k for k in ("title", "frames", "direction") if updated[k] != s[k]]
            event.update(previousFrames=s["frames"], frames=updated["frames"], fields=fields)
            for k in fields:
                s[k] = updated[k]
        elif op in ("note", "correction"):
            require(isinstance(data.get("note"), str), "Enter feedback text.")
            note = data["note"].strip()
            require(0 < len(note) <= 4000, "Enter a note (up to 4000 characters).")
            s = target(shots, data["shot"])
            take = target(s["takes"], data["id"])["id"] if data.get("id") is not None else None
            if op == "correction":
                require(set(data) == {"project", "revision", "op", "shot", "id", "note"}
                        and take is not None, "Correction requires a take target.")
                item = new_feedback(p, "correction", note, s["id"], take)
                event.update(item=item["id"], text=note, state="open", take=take)
            else:
                s["notes"].append(dict(text=note, take=take))
                event.update(note=note, take=take)
        elif op == "review":
            s = target(shots, data["shot"])
            valid_choice(s)
            take = target(s["takes"], data["id"])
            require(data["status"] in STATES, "Unknown review state.")
            event.update(take=take["id"], previousStatus=take["status"],
                         status=data["status"], clearedSelection=None)
            take["status"] = data["status"]
            if take["status"] != "approved" and s.get("selected") == take["id"]:
                event["clearedSelection"] = s["selected"]
                s["selected"] = None
            if data["status"] == "changes":
                target(shots, s["id"])
                target(s["takes"], take["id"])
                if not unresolved_flag(p, s["id"], take["id"]):
                    item = new_feedback(p, "flag", FLAG_TEXT, s["id"], take["id"])
                    event.update(item=item["id"], state="open")
        elif op == "select":
            s = target(shots, data["shot"])
            valid_choice(s)
            take = target(s["takes"], data["id"])
            require(
                take["status"] == "approved", "Approve this take before selecting it."
            )
            event.update(previous=s.get("selected"), selected=take["id"])
            s["selected"] = take["id"]
        else:
            raise ValueError("Unknown action.")
    p["revision"] = current_revision(p) + 1
    return event


def probe(path):
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=duration,nb_frames,width,height,avg_frame_rate",
            "-of",
            "json",
            str(path),
        ]
    )
    streams = json.loads(raw)["streams"]
    require(streams, "No video stream found.")
    v = streams[0]
    return dict(
        seconds=float(v["duration"]),
        width=v["width"],
        height=v["height"],
        sourceFrames=int(v.get("nb_frames", 0)),
        rate=v["avg_frame_rate"],
    )


def poster(pid, sid, path, duration):
    dest = folder(pid) / "thumbs" / f"{sid}-{uuid.uuid4().hex}.jpg"
    dest.parent.mkdir(exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-ss",
            str(duration * 0.5),
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-vf",
            "scale=480:-2",
            "-q:v",
            "3",
            str(dest),
        ],
        check=True,
    )
    return str(dest.relative_to(folder(pid)))


def add_take(pid, p, s, path, uid):
    slug(uid)
    require(all(t["id"] != uid for t in s["takes"]), "Take already exists.")
    path = Path(path).expanduser().resolve(strict=True)
    require(path.suffix.lower() in (".mp4", ".mov", ".webm"), "Use MP4, MOV or WebM.")
    meta = probe(path)
    thumb = poster(pid, s["id"] + "-" + uid, path, meta["seconds"])
    s["takes"].append(
        dict(
            id=uid,
            label=path.stem,
            path=str(path),
            poster=thumb,
            status="unreviewed",
            **meta,
        )
    )


def attach_take(pid, sid, path, uid):
    p = load(pid)
    brief_record(p)
    reviewed_through(p, activity_record(p))
    s = pick(p["shots"], sid)
    add_take(pid, p, s, path, uid)
    take = s["takes"][-1]

    def commit_take(latest):
        target = pick(latest["shots"], sid)
        require(all(t["id"] != uid for t in target["takes"]), "Take already exists.")
        target["takes"].append(take)
        return dict(op="attach", shot=target["id"], take=take["id"], status=take["status"])

    mutate(pid, commit_take)


def link(p, args, meta=None, resolved_path=None):
    kind = args.kind
    require(not getattr(args, "replace", False) or kind in ("storyboard", "previs"),
            "Only a storyboard or previs can be replaced. Use a new ID.")
    path = resolved_path if resolved_path is not None else Path(args.path).expanduser().resolve(strict=True)
    suffixes = {
        "image": (".jpg", ".jpeg", ".png", ".webp"),
        "video": (".mp4", ".mov", ".webm"),
        "audio": (".mp3", ".wav", ".m4a"),
    }
    format_name = (
        "image"
        if kind in ("reference", "storyboard")
        else "audio"
        if kind in ("mix", "stem")
        else "video"
    )
    require(
        path.is_file() and path.suffix.lower() in suffixes[format_name],
        "Unsupported " + format_name + " file.",
    )
    if kind in ("previs", "storyboard"):
        s = pick(p["shots"], args.id)
        require(not s.get(kind) or getattr(args, "replace", False),
                "Shot already has a " + kind + ". Use --replace to swap it.")
        s[kind] = str(path)
        return dict(op="link", kind=kind, id=s["id"])
    items = {
        "reference": p["references"],
        "stem": p["audio"]["stems"],
        "mix": p["audio"]["mixes"],
        "film": p["exports"],
    }[kind]
    uid = slug(args.id)
    require(all(x.get("id") != uid for x in items), "ID already in use.")
    entry = dict(id=uid, label=args.label or path.stem, path=str(path))
    if kind == "film":
        if args.mix:
            pick(p["audio"]["mixes"], args.mix)
        entry.update(status="unreviewed", mix=args.mix, **(meta if meta is not None else probe(path)))
    items.append(entry)
    return dict(op="link", kind=kind, id=entry["id"])


def summit(src):
    pid = "summit-point"
    require(
        not folder(pid).exists(),
        "Summit Point already exists. Import will not overwrite it.",
    )
    src = Path(src).expanduser().resolve()
    film = src / "film"
    score = film / "score"
    cuts = json.loads((score / "cuts.json").read_text())
    rows = list(csv.DictReader((film / "shot-list.csv").read_text().splitlines()))
    require(
        len(cuts) == 18 and len(rows) == 16 and sum(x["frames"] for x in cuts) == 1440,
        "Unexpected Summit Point timeline.",
    )
    p = fresh(
        "Summit Point",
        "A solo lap of Summit Point Main with the 1995 Ford Probe GT in 4OGS Racing livery.",
    )
    p.update(
        stage="review",
        nextAction="Review the selected film or audition the alternate Shot 02 mix.",
        selectedExport="v2",
        bumpers={"head": cuts[0]["frames"], "tail": cuts[-1]["frames"]},
    )
    p["delivery"].update(width=1280, height=720)
    p["continuity"] = [
        "Use the current cyan, purple and white #427 livery.",
        "Keep the offset hood scoop facing forward.",
        "The selected film retains the purple rear. White overlays were rejected for edge jitter.",
    ]
    p["references"] = [
        dict(label=label, path=str(src / "happywan" / file))
        for label, file in [
            ("Front and livery", "current.jpg"),
            ("Passenger side", "1178.jpg"),
            ("Rear before Summit", "1177.jpg"),
        ]
    ]
    folder(pid).mkdir(parents=True)
    try:
        for row, cut in zip(rows, cuts[1:-1]):
            uid = row["Shot"].zfill(2)
            prompt = (film / "prompts" / (uid + ".txt")).read_text().strip()
            s = shot(uid, row["Title"], cut["frames"], prompt)
            s.update(
                storyboard=str(src / "summit-427/frames" / f"{uid}.jpg"),
                previs=str(film / "previs" / f"{uid}.mp4"),
                quoteUSD=float(row["Quoted USD"]),
                plannedFrames=int(row["Frames"]),
            )
            paths = [film / row["File"]] + sorted(
                (film / "revisions" / uid).glob(uid + "-*-[vV]*.mp4")
            )
            for file in paths:
                tid = (
                    "original" if file == paths[0] else file.stem.split("-")[-1].lower()
                )
                add_take(pid, p, s, file, tid)
                if file == Path(cut["path"]) or str(file).endswith(
                    "/film/" + cut["path"].split("/film/")[-1]
                ):
                    s["selected"] = tid
                    s["takes"][-1]["status"] = "approved"
            require(s["selected"], "No selected take for " + uid)
            p["shots"].append(s)
        for uid, name, label in [
            ("v2", "427-Garage-Review-v2", "Purple rear"),
            ("v3", "427-Summit-White-Rear-v3", "White rear"),
            ("v4", "427-Summit-White-Rear-v4", "White rear · stabilized"),
        ]:
            f = score / (name + ".mp4")
            p["exports"].append(
                dict(
                    id=uid,
                    label=label,
                    path=str(f),
                    mix="v2" if uid == "v2" else "v3",
                    status="approved" if uid == "v2" else "rejected",
                    **probe(f),
                )
            )
        p["audio"]["mixes"] = [
            dict(id=uid, label=label, path=str(score / f"427-Garage-Preview-{uid}.m4a"))
            for uid, label in [
                ("v2", "Garage rock · original"),
                ("v3", "Garage rock · Shot 02 whoosh"),
            ]
        ]
        p["audio"]["selectedMix"] = "v2"
        p["audio"]["stems"] = [
            dict(label=l, path=str(score / f))
            for l, f in [
                ("Engine and effects", "427-Track-v2.wav"),
                ("Music", "427-Garage-Score-v2.wav"),
            ]
        ]
        p["activity"] = {"baseline": current_revision(p), "entries": []}
        store(pid, p)
    except Exception:
        import shutil

        shutil.rmtree(folder(pid) / "thumbs", ignore_errors=True)
        if not any(folder(pid).iterdir()):
            folder(pid).rmdir()
        raise


def check(pid, p):
    issues = []
    fps = p["delivery"]["fps"]
    frame = sum(p.get("bumpers", {}).values())
    for s in p["shots"]:
        frame += s["frames"]
        if not s["selected"]:
            issues.append("Shot " + s["id"] + " needs a selection.")
            continue
        t = pick(s["takes"], s["selected"])
        if t["status"] != "approved" or round(t["seconds"] * fps) != s["frames"]:
            issues.append("Check approval or timing on " + s["id"])
    if p.get("selectedExport"):
        film = pick(p["exports"], p["selectedExport"])
        if film["status"] == "rejected":
            issues.append("Selected export was rejected.")
        if round(film["seconds"] * fps) != frame:
            issues.append("Export duration differs from the shot list.")
    if frame != p["delivery"]["targetFrames"]:
        issues.append(
            f"{frame} frames scheduled, target {p['delivery']['targetFrames']}."
        )
    _, files = public(pid, p)
    issues.extend("Missing media: " + str(f) for f in files.values() if not f.is_file())
    return issues


def reveal(pid, uid):
    """Show one of the project's saved films in Finder. Never takes a path from the browser."""
    film = pick(load(pid)["exports"], uid)
    path = (folder(pid) / film["path"]).resolve()
    require(path.suffix.lower() in (".mp4", ".mov", ".webm") and path.is_file(),
            "This video file is missing. It may have been moved or deleted.")
    require(sys.platform == "darwin", "Opening the folder works on a Mac only.")
    try:
        done = subprocess.run(["/usr/bin/open", "-R", str(path)], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        done = None
    require(done is not None and done.returncode == 0,
            "Finder did not open. Close Backlot, then start it by double-clicking Backlot.command.")


def public(pid, p):
    files = {}

    def walk(o):
        if isinstance(o, list):
            return [walk(x) for x in o]
        if not isinstance(o, dict):
            return o
        out = {}
        for key, val in o.items():
            if key in ("path", "storyboard", "previs", "poster") and val:
                f = (folder(pid) / val).resolve()
                require(
                    f.suffix.lower()
                    in {
                        ".mp4",
                        ".mov",
                        ".webm",
                        ".m4a",
                        ".wav",
                        ".mp3",
                        ".jpg",
                        ".jpeg",
                        ".png",
                        ".webp",
                    },
                    "Unsupported media",
                )
                token = hashlib.sha256(str(f).encode()).hexdigest()
                files[token] = f
                out[key] = "/media/" + pid + "/" + token if f.is_file() else None
            else:
                out[key] = walk(val)
        return out

    brief = brief_record(p)
    # Questions are notes, including opaque legacy entries, never media.
    record = walk({key: value for key, value in p.items() if key not in ("openQuestions", "briefReview", "reviewWarning", "history", "activity", "feedback", "shots", "reviewedThrough")})
    record["feedback"] = [{key: item[key] for key in FEEDBACK_FIELDS} for item in feedback_record(p)]
    record["shots"] = []
    for s in p["shots"]:
        visible = walk({key: value for key, value in s.items() if key != "notes"})
        visible["notes"] = [
            dict(text=n["text"], **({"take": n["take"] if isinstance(n["take"], str) else ""}
                                    if n.get("take") is not None else {}))
            for n in s.get("notes", []) if isinstance(n, dict) and isinstance(n.get("text"), str)
        ]
        record["shots"].append(visible)
    questions = brief["openQuestions"]
    record.update({key: brief[key] for key in TEXT_FIELDS})
    record["openQuestions"] = [
        item if isinstance(item, str) else "[Legacy non-text question]"
        for item in questions
    ]
    record["openQuestionsReadOnly"] = any(not isinstance(item, str) for item in questions)
    record["project"] = pid
    record["revision"] = brief["revision"]
    record["briefReview"] = brief["briefReview"]
    record["reviewWarning"] = brief["reviewWarning"]
    return record, files


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime="application/json", code=200):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def media(self, f):
        size = f.stat().st_size
        start = 0
        end = size - 1
        header = self.headers.get("Range")
        if header:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
            if not m or not any(m.groups()):
                return self.send_error(416)
            a, b = m.groups()
            if a:
                start = int(a)
                end = min(int(b), end) if b else end
            else:
                start = max(0, size - int(b))
            if not 0 <= start <= end:
                return self.send_error(416)
        self.send_response(206 if header else 200)
        self.send_header("Accept-Ranges", "bytes")
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header(
            "Content-Type",
            mimetypes.guess_type(str(f))[0] or "application/octet-stream",
        )
        left = end - start + 1
        self.send_header("Content-Length", str(left))
        self.end_headers()
        if self.command == "HEAD":
            return
        with f.open("rb") as fp:
            fp.seek(start)
            while left:
                chunk = fp.read(min(262144, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def dispatch(self):
        host = self.headers.get("Host")
        require(
            host
            in (
                "127.0.0.1:" + str(self.server.server_port),
                "localhost:" + str(self.server.server_port),
            ),
            "Invalid host.",
        )
        path = urlparse(self.path).path
        if self.command == "POST":
            require(
                self.headers.get("Origin") == "http://" + host
                and self.headers.get("Content-Type") == "application/json",
                "Local requests only.",
            )
            n = int(self.headers["Content-Length"])
            require(0 < n <= LIMIT, "Request exceeds 65,536 bytes or is empty. Shorten or split the edit.")
            data = json.loads(self.rfile.read(n), object_pairs_hook=unique_keys)
            pid = slug(data["project"])
            if path == "/reveal":
                require(set(data) == {"project", "film"}, "Invalid request.")
                reveal(pid, data["film"])
                return self.reply({"opened": True})
            if path == "/create":
                require(not {"briefReview", "reviewWarning", "submission", "approvals", "status", "reviewedThrough"} & data.keys(),
                        "Review metadata is protected.")
                p = fresh(
                    data["title"],
                    data["brief"],
                    int(data["fps"]),
                    float(data["seconds"]),
                )
                create(pid, p)
            elif path == "/save":
                p = mutate(pid, lambda p: change(p, data))
            else:
                return self.send_error(404)
            return self.reply(public(pid, p)[0])
        if path in ("/", "/style.css", "/app.js", "/logo.svg"):
            f = ROOT / "web" / ("index.html" if path == "/" else path[1:])
            return self.reply(
                f.read_bytes(), mimetypes.guess_type(f.name)[0] + "; charset=utf-8"
            )
        if path == "/projects":
            return self.reply(
                [
                    dict(id=f.parent.name, title=load(f.parent.name)["title"])
                    for f in sorted(PROJECTS.glob("*/project.json"))
                ]
            )
        if path.startswith("/project/"):
            pid = slug(path[9:])
            return self.reply(public(pid, load(pid))[0])
        if path.startswith("/media/"):
            _, _, pid, key = path.split("/")
            stamp = (folder(pid) / "project.json").stat().st_mtime_ns
            with LOCK:
                if pid not in MEDIA or MEDIA[pid][0] != stamp:
                    MEDIA[pid] = (stamp, public(pid, load(pid))[1])
                path = MEDIA[pid][1][key]
            return self.media(path)
        self.send_error(404)

    def do_GET(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except FileExistsError:
            self.reply({"error": "Project already exists."}, code=409)
        except (KeyError, FileNotFoundError):
            self.reply({"error": "Record or media missing."}, code=404)
        except (TypeError, ValueError, OverflowError) as err:
            self.reply({"error": str(err)}, code=400)
        except OSError:
            self.reply({"error": "Could not save the project. Reread before retrying."}, code=500)

    do_HEAD = do_POST = do_GET


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)
    serve = cmds.add_parser("serve")
    serve.add_argument("--port", type=int, default=4270)
    serve.add_argument("--open", action="store_true")
    cmds.add_parser("import-summit").add_argument("source")
    new = cmds.add_parser("new")
    new.add_argument("project")
    new.add_argument("title")
    attach = cmds.add_parser("attach")
    for k in ("project", "shot", "take", "path"):
        attach.add_argument(k)
    media = cmds.add_parser("link")
    media.add_argument("project")
    media.add_argument(
        "kind", choices=["storyboard", "previs", "reference", "mix", "stem", "film"]
    )
    media.add_argument("id")
    media.add_argument("path")
    media.add_argument("--label")
    media.add_argument("--mix")
    media.add_argument("--replace", action="store_true")
    plan = cmds.add_parser("shots").add_subparsers(dest="shots_action", required=True)
    plan.add_parser("show").add_argument("project")
    save = plan.add_parser("set")
    save.add_argument("project")
    save.add_argument("--revision", required=True, type=cli_revision)
    save.add_argument("--seconds", type=float)
    cmds.add_parser("check").add_argument("project")
    activity = cmds.add_parser("changes")
    activity.add_argument("project")
    activity.add_argument("--since", required=True, type=cli_revision)
    review = cmds.add_parser("review").add_subparsers(dest="review_action", required=True)
    review.add_parser("show").add_argument("project")
    confirm = review.add_parser("confirm")
    confirm.add_argument("project")
    confirm.add_argument("--through", required=True, type=cli_revision)
    brief = cmds.add_parser("brief").add_subparsers(dest="brief_action", required=True)
    brief.add_parser("show").add_argument("project")
    update = brief.add_parser("update")
    update.add_argument("project")
    update.add_argument("--revision", required=True, type=cli_revision)
    for action in ("submit", "request-changes", "approve"):
        command = brief.add_parser(action)
        command.add_argument("project")
        command.add_argument("--revision", required=True, type=cli_revision)
    brief.add_parser("approvals").add_argument("project")
    inspect = brief.add_parser("inspect")
    inspect.add_argument("project")
    inspect.add_argument("number", type=int)
    args = cli.parse_args()
    if args.action == "serve":
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as http:
            url = "http://127.0.0.1:" + str(http.server_port)
            print("Backlot • " + url, flush=True)
            if args.open:
                webbrowser.open(url)
            http.serve_forever()
    elif args.action == "import-summit":
        summit(args.source)
    elif args.action == "new":
        create(args.project, fresh(args.title, ""))
    elif args.action == "changes":
        print(json.dumps(changes(load(args.project), args.since), ensure_ascii=False))
    elif args.action == "review":
        if args.review_action == "show":
            record = review_snapshot(args.project, load(args.project))
            print(json.dumps(record, ensure_ascii=False))
        else:
            try:
                record = confirm_review(args.project, args.through)
                print(json.dumps(record, ensure_ascii=False))
            except KeyboardInterrupt:
                sys.exit("Review confirmation interrupted. Reread the checkpoint before retrying.")
    elif args.action == "brief":
        if args.brief_action == "show":
            p = load(args.project)
            record = brief_record(p)
            if any(not isinstance(x, str) for x in record["openQuestions"]):
                print("Warning: legacy openQuestions contains non-text entries.", file=sys.stderr)
            record["latestApproval"] = (record["briefReview"]["approvals"][-1]["number"]
                                        if record["briefReview"]["approvals"] else None)
            if record["reviewWarning"]:
                print(record["reviewWarning"], file=sys.stderr)
            record["delivery"] = {k: p["delivery"].get(k) for k in
                                  ("fps", "width", "height", "targetFrames")}
            print(json.dumps(record, ensure_ascii=False))
        elif args.brief_action == "update":
            patch = read_patch()
            p = mutate(args.project, lambda p: update_brief(p, patch, args.revision))
            print(json.dumps({"revision": p["revision"]}))
        elif args.brief_action in ("approvals", "inspect"):
            approvals = brief_record(load(args.project))["briefReview"]["approvals"]
            if args.brief_action == "inspect":
                require(0 < args.number <= len(approvals), "Unknown approval number.")
                print(json.dumps(approvals[args.number - 1], ensure_ascii=False))
            else:
                print(json.dumps([{"number": a["number"], "revision": a["revision"]}
                                  for a in approvals]))
        else:
            p = mutate(args.project, lambda p: review_brief(p, args.brief_action, args.revision))
            print(json.dumps(brief_record(p), ensure_ascii=False))
    elif args.action == "shots":
        if args.shots_action == "set":
            items = read_patch()
            p = mutate(args.project, lambda p: set_shots(p, items, args.revision, args.seconds))
        else:
            p = load(args.project)
        print(json.dumps(show_shots(args.project, p), ensure_ascii=False))
    elif args.action == "link":
        meta = None
        path = Path(args.path).expanduser().resolve(strict=True)
        if args.kind == "film":
            require(path.is_file() and path.suffix.lower() in (".mp4", ".mov", ".webm"),
                    "Unsupported video file.")
            p = load(args.project)
            brief_record(p)
            reviewed_through(p, activity_record(p))
            meta = probe(path)
        mutate(args.project, lambda p: link(p, args, meta, path))
    elif args.action == "attach":
        attach_take(args.project, args.shot, args.path, args.take)
    elif args.action == "check":
        p = load(args.project)
        brief_record(p)
        issues = check(args.project, p)
        print(
            p["title"],
            len(p["shots"]),
            "shots,",
            sum(len(s["takes"]) for s in p["shots"]),
            "takes",
        )
        print(
            "\n".join(issues)
            if issues
            else "Timing, selected takes and media paths verified."
        )
        return bool(issues)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
