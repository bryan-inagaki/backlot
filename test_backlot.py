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
        complete = {key: key + " ✨" for key in b.BRIEF_FIELDS}
        complete.update(brief="\n  original\r\n", nextAction="")
        self.assertEqual(self.update(1, complete).returncode, 0)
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
        b.mutate("test", lambda p: b.change(p, dict(op="brief", revision=1,
                  brief="new", continuity=p["continuity"])))
        updated = b.mutate("test", lambda p: b.change(p, dict(op="add", revision=2,
                     title="A", frames=24, direction="D")))
        for key in ("openQuestions", "unknown", "continuity"):
            self.assertEqual(updated[key], p[key])
        self.assertEqual(updated["nextAction"], b.FIRST_ACTION)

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
