#!/usr/bin/env python3
"""Backlot • local production records, review and handoff. No generation client."""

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
    return json.loads((folder(pid) / "project.json").read_text())


def store(pid, p):
    target = folder(pid)
    with tempfile.NamedTemporaryFile("w", dir=target, delete=False) as f:
        json.dump(p, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(f.name, target / "project.json")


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
        brief=brief.strip(),
        revision=0,
        history=[],
        nextAction="Plan the first shot.",
    )
    p["delivery"].update(fps=fps, targetFrames=round(fps * seconds))
    return p


def create(pid, p):
    folder(pid).mkdir(parents=True, exist_ok=False)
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
        and isinstance(frames, int)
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


def change(p, data):
    require(
        data.get("revision") == p.get("revision", 0),
        "Project changed. Refresh before saving.",
    )
    op = data["op"]
    shots = p["shots"]
    if op == "add":
        uid = f"{len(shots) + 1:02}"
        require(not any(x["id"] == uid for x in shots), "Duplicate shot ID.")
        shots.append(shot(uid, data["title"], data["frames"], data["direction"]))
        if p["stage"] == "discovery":
            p.update(
                stage="planning",
                nextAction="Review the shot list and reference coverage.",
            )
    elif op == "brief":
        require(
            isinstance(data["brief"], str)
            and isinstance(data["continuity"], list)
            and all(isinstance(x, str) for x in data["continuity"]),
            "Invalid brief.",
        )
        p.update(brief=data["brief"], continuity=data["continuity"])
    elif op == "mix":
        p["audio"]["selectedMix"] = pick(p["audio"]["mixes"], data["id"])["id"]
    elif op == "export":
        item = pick(p["exports"], data["id"])
        require(
            item["status"] != "rejected",
            "Rejected experiment. Retain it for comparison only.",
        )
        p["selectedExport"] = item["id"]
    else:
        s = pick(shots, data["shot"])
        if op == "plan":
            updated = shot(s["id"], data["title"], data["frames"], data["direction"])
            for k in ("title", "frames", "direction"):
                s[k] = updated[k]
        elif op == "note":
            note = data["note"].strip()
            require(0 < len(note) <= 4000, "Enter a note (up to 4000 characters).")
            if data.get("id"):
                pick(s["takes"], data["id"])
            s["notes"].append(dict(text=note, take=data.get("id")))
        elif op == "review":
            take = pick(s["takes"], data["id"])
            require(data["status"] in STATES, "Unknown review state.")
            take["status"] = data["status"]
            if take["status"] != "approved" and s["selected"] == take["id"]:
                s["selected"] = None
        elif op == "select":
            take = pick(s["takes"], data["id"])
            require(
                take["status"] == "approved", "Approve this take before selecting it."
            )
            s["selected"] = take["id"]
        else:
            raise ValueError("Unknown action.")
    p["revision"] = p.get("revision", 0) + 1
    p.setdefault("history", []).append(
        {k: data[k] for k in ("op", "shot", "id", "revision", "status") if k in data}
    )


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
    dest = folder(pid) / "thumbs" / f"{sid}.jpg"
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


def link(p, args):
    kind = args.kind
    path = Path(args.path).expanduser().resolve(strict=True)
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
        require(not s.get(kind), "Shot already has a " + kind + ".")
        s[kind] = str(path)
        return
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
        entry.update(status="unreviewed", mix=args.mix, **probe(path))
    items.append(entry)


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

    return walk(p), files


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
            require(0 < n <= 65536, "Invalid request size.")
            data = json.loads(self.rfile.read(n))
            pid = slug(data["project"])
            with LOCK:
                if path == "/create":
                    p = fresh(
                        data["title"],
                        data["brief"],
                        int(data["fps"]),
                        float(data["seconds"]),
                    )
                    create(pid, p)
                elif path == "/save":
                    p = load(pid)
                    change(p, data)
                    store(pid, p)
                else:
                    return self.send_error(404)
            return self.reply(public(pid, p)[0])
        if path in ("/", "/style.css", "/app.js"):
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
    cmds.add_parser("check").add_argument("project")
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
    elif args.action == "link":
        p = load(args.project)
        link(p, args)
        p["revision"] += 1
        store(args.project, p)
    elif args.action == "attach":
        p = load(args.project)
        s = pick(p["shots"], args.shot)
        add_take(args.project, p, s, args.path, args.take)
        p["revision"] = p.get("revision", 0) + 1
        store(args.project, p)
    elif args.action == "check":
        p = load(args.project)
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
