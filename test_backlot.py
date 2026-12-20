import unittest, tempfile, json, subprocess, sys, threading
from pathlib import Path
from unittest.mock import patch
import backlot as b


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        mock = patch.object(b, "PROJECTS", Path(temp.name))
        mock.start()
        self.addCleanup(mock.stop)
        self.p = b.fresh("Test", "", seconds=2)
        self.edit("add", title="Corner", frames=48, direction="Pan")
        self.s = self.p["shots"][0]
        self.t = dict(id="a", status="unreviewed", seconds=2)
        self.s["takes"].append(self.t)

    def edit(self, op, **fields):
        b.change(
            self.p,
            dict(op=op, revision=self.p["revision"], shot="01", id="a", **fields),
        )

    def test_review(self):
        with self.assertRaises(ValueError):
            self.edit("select")
        self.edit("review", status="approved")
        self.edit("select")
        self.assertFalse(b.check("test", self.p))
        self.edit("review", status="rejected")
        self.assertIsNone(self.s["selected"])
        self.assertTrue(b.check("test", self.p))

    def test_sound(self):
        self.p["exports"] = [dict(id="a", status="rejected")]
        self.p["audio"]["mixes"] = [dict(id="a")]
        self.edit("mix")
        self.assertEqual(self.p["audio"]["selectedMix"], "a")
        with self.assertRaises(ValueError):
            self.edit("export")
        self.assertIsNone(self.p["selectedExport"])

    def test_save(self):
        self.edit("note", note="Fix light")
        b.create("test", self.p)
        with self.assertRaises(FileExistsError):
            b.create("test", self.p)
        self.assertEqual(b.load("test"), self.p)
        with self.assertRaises(ValueError):
            b.change(self.p, dict(op="note", revision=0))

    def test_paths(self):
        with self.assertRaises(ValueError):
            b.folder("../a")
        self.t["path"] = "/private/local.mp4"
        record, files = b.public("test", self.p)
        self.assertNotIn("/private/local", str(record))
        self.assertEqual(len(files), 1)


class Brief(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        projects = patch.object(b, "PROJECTS", self.root)
        projects.start()
        self.addCleanup(projects.stop)
        b.create("test", b.fresh("Test", "  概念\r\n"))

    def cli(self, *args, payload=None):
        script = "import backlot as b; from pathlib import Path; import sys; b.PROJECTS=Path(sys.argv.pop(1)); sys.exit(b.main())"
        return subprocess.run([sys.executable, "-c", script, str(self.root), *args],
                              input=payload, capture_output=True)

    def update(self, n, patch):
        return self.cli("brief", "update", "test", "--revision", str(n),
                        payload=json.dumps(patch, ensure_ascii=False).encode())

    def test_cli_round_trip(self):
        result = self.update(0, {"intent": "  café\r\n", "openQuestions": ["one\ntwo"]})
        self.assertEqual(json.loads(result.stdout), {"revision": 1})
        partial = json.loads(self.cli("brief", "show", "test").stdout)
        self.assertEqual(partial["intent"], "  café\r\n")
        self.assertEqual(partial["openQuestions"], ["one\ntwo"])
        self.assertEqual(partial["brief"], "  概念\r\n")
        self.assertEqual(partial["revision"], 1)
        complete = {key: key + " ✨" for key in b.BRIEF_FIELDS}
        complete.update(brief="\n  original\r\n", nextAction="")
        self.assertEqual(self.update(1, complete).returncode, 0)
        record = json.loads(self.cli("brief", "show", "test").stdout)
        for key, expected in complete.items():
            self.assertEqual(record[key], expected)
        self.assertEqual(record["openQuestions"], ["one\ntwo"])
        self.assertEqual(record["revision"], 2)
        self.assertEqual(self.update(2, {"intent": "", "openQuestions": []}).returncode, 0)
        record = json.loads(self.cli("brief", "show", "test").stdout)
        complete.update(intent="", openQuestions=[])
        for key, expected in complete.items():
            self.assertEqual(record[key], expected)
        self.assertEqual(record["delivery"]["targetFrames"], 1440)
        self.assertEqual(record["revision"], 3)
        self.assertNotIn("shots", record)
        self.assertNotIn("history", record)
        p = b.mutate("test", lambda p: b.change(p, dict(op="add", revision=3,
                     title="Shot", frames=24, direction="Pan")))
        self.assertEqual(p["nextAction"], "")

    def test_legacy(self):
        p = b.load("test")
        for key in (*b.BRIEF_FIELDS, "revision", "nextAction"):
            p.pop(key)
        p.update(openQuestions=["first", 5], unknown={"nested": [1]}, continuity=["a\nb", " z "])
        p["references"] = [
            {"label": "Legacy", "path": "/fake/front.jpg"},
            {"id": "rear", "label": "Rear", "path": "/fake/rear.jpg", "custom": "keep"},
        ]
        take = {"id": "v1", "path": "/fake/take.mp4", "status": "approved"}
        shot = b.shot("01", "Existing shot", 24, "Static")
        shot.update(takes=[take], selected="v1", custom={"preserve": True})
        p["shots"] = [shot]
        p["audio"].update(mixes=[{"id": "mix", "path": "/fake/mix.m4a"}], selectedMix="mix")
        p["exports"] = [{"id": "film", "path": "/fake/export.mp4", "status": "approved"}]
        p["selectedExport"] = "film"
        p["history"] = [{"op": "review", "id": "v1"}]
        preserved = ("openQuestions", "unknown", "continuity", "references", "shots",
                     "audio", "exports", "selectedExport")
        b.store("test", p)
        original = (b.folder("test") / "project.json").read_bytes()
        result = self.cli("brief", "show", "test")
        record = json.loads(result.stdout)
        self.assertEqual(record["revision"], 0)
        self.assertEqual(record["intent"], "")
        self.assertIn(b"Warning", result.stderr)
        self.assertEqual((b.folder("test") / "project.json").read_bytes(), original)
        self.assertNotEqual(self.update(0, {"openQuestions": []}).returncode, 0)
        self.assertEqual(self.update(0, {"nextAction": b.FIRST_ACTION}).returncode, 0)
        for key in preserved:
            self.assertEqual(b.load("test")[key], p[key])
        b.mutate("test", lambda p: b.change(p, dict(op="brief", revision=1,
                  brief="new", continuity=p["continuity"])))
        updated = b.load("test")
        for key in preserved:
            self.assertEqual(updated[key], p[key])
        self.assertEqual(updated["history"][0], p["history"][0])
        self.assertEqual(updated["nextAction"], b.FIRST_ACTION)
        self.assertEqual(self.update(2, {"intent": "refined"}).returncode, 0)
        for key in preserved:
            self.assertEqual(b.load("test")[key], p[key])

    def test_explicit_first_action(self):
        self.assertEqual(self.update(0, {"nextAction": b.FIRST_ACTION}).returncode, 0)
        updated = b.mutate("test", lambda p: b.change(p, dict(op="add", revision=1,
                     title="A", frames=24, direction="D")))
        self.assertEqual(updated["nextAction"], b.FIRST_ACTION)

    def test_public_malformed_brief(self):
        for key, value in (("brief", 3), ("intent", []), ("openQuestions", "bad")):
            with self.subTest(key=key):
                project = b.load("test")
                project[key] = value
                with self.assertRaisesRegex(ValueError, key):
                    b.public("test", project)

    def test_film_link_uses_probed_path(self):
        original = self.root / "original.mp4"
        alternate = self.root / "alternate.mp4"
        source = self.root / "source.mp4"
        original.touch()
        alternate.touch()
        source.symlink_to(original)

        def probe(path):
            self.assertEqual(path, original.resolve())
            source.unlink()
            source.symlink_to(alternate)
            return {"seconds": 1}

        argv = ["backlot.py", "link", "test", "film", "v1", str(source)]
        with patch.object(sys, "argv", argv), patch.object(b, "probe", side_effect=probe):
            b.main()
        export = b.load("test")["exports"][0]
        self.assertEqual(export["path"], str(original.resolve()))
        self.assertEqual(export["seconds"], 1)

    def test_studio_brief_editor_preserves_untouched_controls(self):
        project = b.load("test")
        project["brief"] = "\nOriginal concept\r\n  with space"
        project["continuity"] = ["\nFirst\r\nsecond", "  padded  ", "", "last"]
        script = r"""
const fs = require("node:fs");
const vm = require("node:vm");
const project = JSON.parse(fs.readFileSync(0, "utf8"));
const saves = [];
const fields = {};
const dialog = {
  set innerHTML(html) {
    for (const [, name, text] of html.matchAll(/<textarea name="([^"]+)"[^>]*>([\s\S]*?)<\/textarea>/g)) {
      // HTML textareas normalize line endings and ignore the first newline.
      fields[name] = {value: text.replace(/\r\n?/g, "\n").replace(/^\n/, "")};
    }
  },
  querySelector(selector) { return fields[selector.split('"')[1]]; },
  showModal() {},
  close() {},
};
const document = {
  querySelector(selector) { return selector === "dialog" ? dialog : {}; },
  querySelectorAll() { return []; },
};
const context = vm.createContext({
  document, window: {}, project, fields,
  FormData: class {
    constructor() {
      return Object.entries(fields).map(([key, control]) => [key, control.value]);
    }
  },
  fetch: async (url, options) => {
    if (url === "/projects") return {ok: true, json: async () => []};
    if (url === "/save") {
      saves.push(JSON.parse(options.body));
      return {ok: true, json: async () => project};
    }
    throw Error("Unexpected request: " + url);
  },
  setTimeout() {}, clearTimeout() {},
  alert(message) { throw Error(message); },
});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
(async () => {
  // Let the actual startup load finish before opening the brief dialog.
  await new Promise(resolve => setImmediate(resolve));
  await vm.runInContext(`
    (async () => {
      p = project;
      pid = "test";
      tab = 2;
      const event = {preventDefault() {}, target: {id: "brief"}};
      modal("brief");
      fields.continuity.value = "changed";
      await document.onsubmit(event);
      modal("brief");
      fields.brief.value = "changed concept";
      await document.onsubmit(event);
    })()
  `, context);
  console.log(JSON.stringify(saves));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        result = subprocess.run(
            ["node", "-e", script, str(b.ROOT / "web/app.js")],
            input=json.dumps(project).encode(),
            capture_output=True,
            timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        first, second = json.loads(result.stdout)
        self.assertEqual(first["brief"], project["brief"])
        self.assertEqual(first["continuity"], ["changed"])
        self.assertEqual(second["brief"], "changed concept")
        self.assertEqual(second["continuity"], project["continuity"])

    def test_invalid_and_limit(self):
        def run(payload, rev="0"):
            return self.cli("brief", "update", "test", "--revision", rev, payload=payload)
        original = b.load("test")
        for payload in (b'{}', b'[]', b'{', b'{"brief":3}', b'{"revision":0}',
                        b'{"brief":"a","brief":"b"}', b'{"openQuestions":[false]}',
                        b'{"brief":"\xff"}'):
            with self.subTest(payload=payload):
                self.assertNotEqual(run(payload).returncode, 0)
                self.assertEqual(b.load("test"), original)
        self.assertNotEqual(run(b'{"brief":"new"}', "-1").returncode, 0)
        payload = b'{"brief":"ok"}'.ljust(65536)
        self.assertNotEqual(run(payload + b" ").returncode, 0)
        self.assertEqual(run(payload).returncode, 0)
        for invalid in (True, 1.0, "1", None, -1):
            p = b.load("test")
            p["revision"] = invalid
            b.store("test", p)
            self.assertNotEqual(self.update(1, {"brief": "changed"}).returncode, 0)

    def test_lock_and_atomic_failure(self):
        original = b.load("test")
        with b.project_lock("test"):
            with patch.object(b, "LOCK_TIMEOUT", 0.01):
                with self.assertRaisesRegex(ValueError, "busy"):
                    b.mutate("test", lambda p: p.update(brief="lost"))
        with patch.object(b.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                b.mutate("test", lambda p: p.update(brief="lost"))
        self.assertEqual(b.load("test"), original)
        self.assertEqual(self.update(0, {"brief":"saved"}).returncode, 0)
        self.assertNotEqual(self.update(0, {"brief":"stale"}).returncode, 0)

    def test_competing_processes(self):
        script = "import backlot as b; from pathlib import Path; import sys; b.PROJECTS=Path(sys.argv.pop(1)); sys.exit(b.main())"
        args = [sys.executable, "-c", script, str(self.root), "brief", "update",
                "test", "--revision", "0"]
        processes = [subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE) for _ in range(2)]
        for i, process in enumerate(processes):
            process.stdin.write(json.dumps({"brief": str(i)}).encode())
            process.stdin.close()
        for process in processes:
            process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
        self.assertEqual(sum(p.returncode == 0 for p in processes), 1)
        winner = next(i for i, p in enumerate(processes) if p.returncode == 0)
        self.assertEqual(b.load("test")["brief"], str(winner))

    def test_attach_race(self):
        b.mutate("test", lambda p: p["shots"].append(b.shot("01", "A", 24, "")))
        barrier = threading.Barrier(2)
        paths = [self.root / name for name in ("a.mp4", "b.mp4")]
        for path in paths:
            path.touch()
        def ffmpeg(command, **kwargs):
            Path(command[-1]).write_text(command[command.index("-i") + 1])
            barrier.wait(timeout=5)
        errors = []
        def attach(path):
            try:
                b.attach_take("test", "01", str(path), "take")
            except ValueError as err:
                errors.append(str(err))
        with patch.object(b, "probe", return_value={"seconds": 1}), patch.object(b.subprocess, "run", side_effect=ffmpeg):
            threads = [threading.Thread(target=attach, args=(path,)) for path in paths]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=5)
        self.assertEqual(len(errors), 1)
        takes = b.load("test")["shots"][0]["takes"]
        self.assertEqual(len(takes), 1)
        self.assertEqual((b.folder("test") / takes[0]["poster"]).read_text(), takes[0]["path"])
