import unittest, tempfile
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
