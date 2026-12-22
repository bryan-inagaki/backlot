import unittest, tempfile, json, subprocess, sys, threading
from pathlib import Path
from unittest.mock import patch
import backlot as b
import io
from types import SimpleNamespace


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

    def test_studio_external_updates_guard_revision_and_opening(self):
        project = b.public("test", b.load("test"))[0]
        script = r"""
const fs = require("node:fs"), vm = require("node:vm");
const snapshot = JSON.parse(fs.readFileSync(0,"utf8"));
const nodes = new Map();
let answer, finish;
const document = {
  querySelector(key) {
    if (!nodes.has(key)) nodes.set(key,{});
    return nodes.get(key);
  },
  querySelectorAll(){return [];}
};
const ctx = vm.createContext({document,window:{},snapshot,AbortController,
  fetch: async url => ({ok:true,json:async () => {
    if (url === "/projects") return [{id:"test",title:"Test"}];
    if (answer === "hold") return new Promise(resolve => {finish=resolve;});
    if (answer === "offline") throw Error("offline");
    return answer;
  }}),
  answerWith: value => {answer=value;}, finishRead: async value => {
    await new Promise(resolve=>setImmediate(resolve)); finish(value);
  },
  setTimeout(){},clearTimeout(){},structuredClone,confirm:()=>true});
const source = fs.readFileSync(process.argv[1],"utf8");
vm.runInContext(source,ctx);
(async () => {
  await new Promise(resolve=>setImmediate(resolve));
  await vm.runInContext(`
    (async()=>{
      p=structuredClone(snapshot);pid="test";
      tab=2;loading=false;
      render = ()=>{};
      notify = ()=>{};
      const before=p;
      answerWith({...p,revision:p.revision+2,brief:"external"});
      await checkUpdates();
      if(p.brief!=="external" || p.revision!==before.revision+2) throw Error("skipped revision not applied");
      const trusted=p;
      answerWith({...trusted,brief:"equal"});
      await checkUpdates();
      if(p!==trusted) throw Error("equal revision changed content");
      answerWith({...trusted,revision:trusted.revision-1});
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("regressed revision accepted");
      answerWith({...trusted,revision:trusted.revision+1,project:"wrong"});
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("wrong project accepted");
      answerWith({...trusted,revision:trusted.revision+1,shots:[{frames:1,takes:[],notes:[]}]});
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("invalid snapshot accepted");
      answerWith({...trusted,revision:trusted.revision+1,feedback:undefined});
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("incomplete feedback snapshot accepted");
      const invalidMedia={...trusted,revision:trusted.revision+1,
        exports:[{id:{forged:true},label:"Bad",status:"approved",path:null}]};
      answerWith(invalidMedia);
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("invalid media identity accepted");
      answerWith({...trusted,revision:trusted.revision+1,selectedExport:"missing"});
      await checkUpdates();
      if(!updateBlocked || p!==trusted) throw Error("invalid saved selection accepted");
      const invalidUrl={...trusted,revision:trusted.revision+1,
        references:[{label:"Bad",path:"https://example.invalid/clip.jpg"}]};
      answerWith(invalidUrl);
      await checkUpdates();
      await load("test");
      if(!updateBlocked || p!==trusted) throw Error("explicit reload bypassed background media validation");
      answerWith(trusted);
      await checkUpdates();
      if(updateBlocked || p!==trusted) throw Error("valid equal revision failed recovery");
      answerWith({...trusted,revision:trusted.revision-1});
      await load("test");
      if(!updateBlocked || p!==trusted) throw Error("explicit regressed load did not suspend writes");
      answerWith(trusted); await checkUpdates();
      answerWith({...trusted,revision:trusted.revision+1,references:[{label:"Bad",path:"/private.jpg"}]});
      await load("test");
      if(!updateBlocked || p!==trusted) throw Error("unblocked explicit reload accepted invalid media");
      answerWith(trusted); await checkUpdates();
      reviewReloadRequired=true;
      answerWith("offline");
      await checkUpdates();
      if(!updateBlocked || !reviewReloadRequired) throw Error("disconnect did not lock writes");
      answerWith("hold");
      const pending=checkUpdates();
      await Promise.resolve(); await Promise.resolve();
      stopUpdates();
      await finishRead({...trusted,revision:trusted.revision+3});
      await pending;
      if(!updateBlocked || p!==trusted) throw Error("obsolete result installed");
      answerWith({...trusted,revision:trusted.revision+4});
      await checkUpdates();
      if(updateBlocked || !reviewReloadRequired || p.revision!==trusted.revision+4)
        throw Error("automatic recovery cleared explicit save lock");
      reviewReloadRequired=false;
      tab=1;
      const path1="/media/test/"+"a".repeat(64),path2="/media/test/"+"b".repeat(64);
      film=undefined;mix="";
      answerWith({...p,revision:p.revision+1,audio:{...p.audio,mixes:[{id:"mix",label:"First mix",path:path1}]}});
      await checkUpdates();
      if(updateBlocked || mix || !screening().includes("Choose a mix") || screening().includes('id="sound"'))
        throw Error("first arrival automatically selected mix");
      answerWith({...p,revision:p.revision+1,exports:[{id:"film",label:"Legacy export",status:"approved",path:path1,mix:""}]});
      await checkUpdates();
      if(updateBlocked || p.exports[0].mix!=="") throw Error("empty optional export mix rejected");
      const stems=[{id:"changed",label:"Music",path:path1},{label:"Legacy stem",path:path1}];
      p={...p,audio:{...p.audio,stems}};
      screeningStems=new Map(stemEntries(stems));
      answerWith({...p,revision:p.revision+1,audio:{...p.audio,stems:[{id:"changed",label:"Music",path:path2}]}});
      await checkUpdates();
      const screen=screening();
      if(updateBlocked || !screen.includes("Previous stem playback outdated") ||
         !screen.includes("Previous stem playback unavailable") || !screen.includes(path1) ||
         !screen.includes("Legacy stem")) throw Error("stem updates did not preserve and identify older playback");
      const creative=creativeContent(p);
      p={...p,briefReview:{...p.briefReview,approvals:[{number:1,revision:1,creative},{number:2,revision:2,creative}]}};
      const history=approvalHistory();
      if(!history.includes('data-stable="approval-1"') || !history.includes('data-stable="approval-2"') ||
         history.indexOf('approval-2')>history.indexOf('approval-1'))
        throw Error("approval history lost stable identity for newly prepended approvals");
      p={...p,briefReview:{...p.briefReview,approvals:[]}};
      tab=0; expanded=true; index=0; tid=undefined; mode="Take";
      const empty={id:"s",title:"Shot",direction:"",frames:24,takes:[],selected:null,notes:[]};
      p={...p,shots:[empty]};
      answerWith({...p,revision:p.revision+1,shots:[{...empty,takes:[{id:"first",seconds:1,status:"unreviewed",path:path1}]}]});
      await checkUpdates();
      const shotMarkup=shots();
      if(updateBlocked || !shotMarkup.includes('data-a="inspect-takes"') ||
         !shotMarkup.split('id="takes"')[1]?.includes('<span class="new-badge">New</span>'))
        throw Error("first arrival did not appear in the strip with a New marker");
      tid="first"; outdatedMedia=true;
      drafts.set(draftKey("s","first"),newDraft(current(),"first","discard me"));
      $("#feedback-text").value="discard me";
      await document.onclick({target:{closest:()=>({dataset:{a:"discard-draft"}})}});
      if(activeDraft() || $("#feedback-text").value) throw Error("discard retained outdated draft text");
      outdatedMedia=false;
      const previous=p;
      const more={...current(),takes:[...current().takes,{id:"second",seconds:1,path:path2}]};
      answerWith({...p,revision:p.revision+1,shots:[more]});
      await load("test");
      if(updateBlocked || p===previous || !newTakes.has(takeKey("s","second")))
        throw Error("explicit same-project load missed unseen take or legacy absent review status");
      answerWith({...p,revision:p.revision+1,shots:[{...current(),takes:[...current().takes,{id:"third",seconds:1,status:"legacy-review",path:path2}]}]});
      await checkUpdates();
      if(updateBlocked || current().takes.at(-1).status!=="legacy-review")
        throw Error("legacy unknown take review state blocked automatic update");
      const firstOrphan=newDraft(current(),"gone-a","first retained wording");
      const secondOrphan=newDraft(current(),"gone-b","second retained wording");
      drafts.set(draftKey("s","gone-a"),firstOrphan); drafts.set(draftKey("s","gone-b"),secondOrphan);
      const orphans=orphanDrafts();
      if(!orphans.includes('data-stable="'+esc(draftKey("s","gone-a"))+'"') ||
         !orphans.includes('data-stable="'+esc(draftKey("s","gone-b"))+'"'))
        throw Error("orphan draft sections lack exact stable target identities");


    })()
  `,ctx);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        result = subprocess.run(["node", "-e", script, str(b.ROOT / "web/app.js")],
                                input=json.dumps(project).encode(), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_brief_review_lifecycle(self):
        def cli(action, revision):
            return self.cli("brief", action, "test", "--revision", str(revision))
        def studio(revision, action, **extra):
            return b.mutate("test", lambda p: b.change(p, dict(
                project="test", op="briefReview", revision=revision, action=action, **extra)))
        def state():
            return b.brief_record(b.load("test"))["briefReview"]
        self.assertEqual(state()["status"], "draft")
        self.assertNotEqual(cli("approve", 0).returncode, 0)
        self.assertNotEqual(cli("request-changes", 0).returncode, 0)
        with self.assertRaises(ValueError):
            studio(0, "approve")
        self.assertEqual(cli("submit", 0).returncode, 0)
        pending = state()["submission"]
        self.assertEqual(set(pending), set(b.CREATIVE_FIELDS))
        self.assertEqual(pending["brief"], "  概念\r\n")
        self.assertEqual(pending["intent"], "")
        self.assertNotEqual(cli("submit", 1).returncode, 0)
        with self.assertRaises(ValueError):
            studio(1, "approve", approvals=[])
        with self.assertRaises(ValueError):
            studio(0, "approve")
        studio(1, "approve")
        self.assertEqual(state()["approvals"], [{"number": 1, "revision": 2, "creative": pending}])
        self.assertNotEqual(cli("approve", 2).returncode, 0)
        self.assertEqual(self.update(2, {"brief": pending["brief"], "nextAction": "note"}).returncode, 0)
        self.assertEqual(state()["status"], "approved")
        b.mutate("test", lambda p: b.change(p, dict(op="briefPatch", revision=3, patch={"intent": "new"})))
        self.assertEqual(state()["status"], "draft")
        studio(4, "submit")
        self.assertEqual(cli("request-changes", 5).returncode, 0)
        b.mutate("test", lambda p: b.change(p, dict(op="briefPatch", revision=6, patch={"intent": ""})))
        self.assertEqual(state()["status"], "draft")
        studio(7, "submit")
        self.assertEqual(cli("approve", 8).returncode, 0)
        self.assertEqual([a["revision"] for a in state()["approvals"]], [2, 9])
        for n in (1, 2):
            result = self.cli("brief", "inspect", "test", str(n))
            self.assertEqual(json.loads(result.stdout)["creative"], pending)
        self.assertEqual(json.loads(self.cli("brief", "approvals", "test").stdout),
                         [{"number": 1, "revision": 2}, {"number": 2, "revision": 9}])
        b.mutate("test", lambda p: b.change(p, dict(op="brief", revision=9, brief="changed", continuity=[])))
        self.assertEqual(state()["status"], "draft")
        self.assertEqual(len(state()["approvals"]), 2)

    def test_cli_creative_edits_reopen_review(self):
        for start in ("inReview", "approved"):
            with self.subTest(start=start):
                b.store("test", b.fresh("Test", " Original "))
                self.assertEqual(self.cli("brief", "submit", "test", "--revision", "0").returncode, 0)
                revision = 1
                if start == "approved":
                    self.assertEqual(self.cli("brief", "approve", "test", "--revision", "1").returncode, 0)
                    revision = 2
                read = lambda: json.loads(self.cli("brief", "show", "test").stdout)
                approvals = read()["briefReview"]["approvals"]
                self.assertEqual(read()["briefReview"]["status"], start)
                self.assertEqual(self.update(revision, {"brief": "Original"}).returncode, 0)
                record = read()
                self.assertEqual(record["briefReview"], {
                    "status": "draft", "submission": None, "approvals": approvals})
                self.assertIsNone(record["reviewWarning"])
                self.assertEqual(self.update(revision + 1, {"brief": " Original "}).returncode, 0)
                self.assertEqual(read()["briefReview"]["status"], "draft")

    def test_malformed_and_mismatched_review(self):
        original = b.load("test")
        copy = b.creative_copy(original)
        cases = [None, {}, {"status": "nonsense", "submission": None, "approvals": []},
                 {"status": "approved", "submission": None, "approvals": []},
                 {"status": "draft", "submission": copy, "approvals": []},
                 {"status": "inReview", "submission": {"brief": "partial"}, "approvals": []},
                 {"status": "inReview", "submission": dict.fromkeys(copy, " "), "approvals": []},
                 {"status": "draft", "submission": None, "approvals": [
                     {"number": 1, "revision": 0, "creative": copy}]},
                 {"status": "draft", "submission": None, "approvals": [
                     {"number": 1, "revision": 1, "creative": dict(copy, path="/hidden/file.mp4")}]}]
        for malformed in cases:
            with self.subTest(malformed=malformed):
                b.store("test", dict(original, briefReview=malformed))
                before = (self.root / "test/project.json").read_bytes()
                with self.assertRaisesRegex(ValueError, "Restore"):
                    b.public("test", b.load("test"))
                self.assertNotEqual(self.update(0, {"brief": "new"}).returncode, 0)
                self.assertEqual((self.root / "test/project.json").read_bytes(), before)
        b.store("test", dict(original, brief="offline", briefReview={
            "status": "inReview", "submission": copy, "approvals": []}))
        record = b.brief_record(b.load("test"))
        self.assertEqual(record["briefReview"]["status"], "draft")
        self.assertTrue(record["reviewWarning"])
        self.assertTrue(b.load("test")["briefReview"]["submission"])
        self.assertNotEqual(self.cli("brief", "approve", "test", "--revision", "0").returncode, 0)
        self.assertEqual(self.update(0, {"nextAction": "note"}).returncode, 0)
        self.assertIsNone(b.brief_record(b.load("test"))["reviewWarning"])
        self.assertEqual(b.load("test")["briefReview"]["status"], "draft")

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

    def test_studio_partial_save_route(self):
        project = b.load("test")
        project["continuity"] = ["original\r\ncontinuity"]
        original = "/hidden/movie.mp4"
        legacy = ["first\r\nline", {"nested": {"path": original, "poster": "/hidden/code.exe"}}, "last"]
        project["openQuestions"] = legacy
        b.store("test", project)
        def request(path, data=None):
            # Exercise the real handler without needing to bind a socket.
            handler = object.__new__(b.Handler)
            handler.server = SimpleNamespace(server_port=8765)
            handler.command = "POST" if data is not None else "GET"
            handler.path = path
            body = data.encode() if isinstance(data, str) else data or b""
            handler.headers = {"Host": "127.0.0.1:8765",
                               "Origin": "http://127.0.0.1:8765",
                               "Content-Type": "application/json",
                               "Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            replies = []
            handler.reply = lambda data, mime="application/json", code=200: replies.append((code, data))
            handler.do_GET()
            self.assertEqual(len(replies), 1)
            return replies[0]

        def save(revision, patch):
            body = json.dumps(dict(project="test", revision=revision, op="briefPatch", patch=patch),
                              ensure_ascii=False).encode()
            return request("/save", body)

        code, record = request("/project/test")
        self.assertEqual(code, 200)
        self.assertEqual(record["openQuestions"], [legacy[0], "[Legacy non-text question]", legacy[2]])
        self.assertTrue(record["openQuestionsReadOnly"])
        self.assertEqual(b.public("test", b.load("test"))[1], {})
        self.assertEqual(save(0, {"openQuestions": []})[0], 400)
        creative_patch = {key: "  literal <img> 🌊\r\n" for key in b.TEXT_FIELDS}
        creative_patch["nextAction"] = b.FIRST_ACTION
        code, record = save(0, creative_patch)
        self.assertEqual(code, 200)
        self.assertEqual(b.load("test")["openQuestions"], legacy)
        self.assertEqual(record["continuity"], project["continuity"])
        cli = json.loads(self.cli("brief", "show", "test").stdout)
        for key in creative_patch:
            self.assertEqual(cli[key], record[key])
            self.assertEqual(record[key], creative_patch[key])
        self.assertEqual(save(0, {"intent": "stale"})[0], 400)
        self.assertEqual(save(1, {"brief": "🌊" * 16384})[0], 400)
        self.assertEqual(save(1, {"intent": "", "brief": ""})[0], 200)
        self.assertEqual(b.load("test")["revision"], 2)
        body = json.dumps(dict(project="test", revision=2, op="add", title="First", frames=24, direction="Pan"))
        self.assertEqual(request("/save", body)[0], 200)
        self.assertEqual(b.load("test")["nextAction"], b.FIRST_ACTION)

        # Model a subsequent production with text-only notes and selected media.
        populated = b.load("test")
        populated["openQuestions"] = ["Earlier question\r\nsecond line"]
        reference = self.root / "reference.jpg"
        take = self.root / "take.mp4"
        mix = self.root / "mix.wav"
        export = self.root / "film.mp4"
        for path in (reference, take, mix, export):
            path.touch()
        populated["references"] = [{"label": "Rear view", "path": str(reference)}]
        populated["delivery"].update(width=1920, height=1080, fps=24, targetFrames=1440)
        populated["shots"][0].update(selected="v1", takes=[{
            "id": "v1", "status": "approved", "path": str(take), "seconds": 1,
        }])
        populated["audio"].update(selectedMix="mix", mixes=[{
            "id": "mix", "label": "Final mix", "path": str(mix),
        }])
        populated["exports"] = [{
            "id": "film", "label": "Final cut", "path": str(export), "status": "approved",
        }]
        populated["selectedExport"] = "film"
        b.store("test", populated)
        code, before = request("/project/test")
        self.assertEqual(code, 200)
        questions = ["Earlier question\r\nsecond line", "  Unicode 🌊 <img>\nAnother line"]
        code, after = save(3, {"openQuestions": questions, "intent": "Refined intent"})
        self.assertEqual(code, 200)
        self.assertEqual(after["revision"], 4)
        self.assertEqual(after["openQuestions"], questions)
        self.assertFalse(after["openQuestionsReadOnly"])
        cli = json.loads(self.cli("brief", "show", "test").stdout)
        self.assertEqual(cli["openQuestions"], questions)
        self.assertEqual(cli["intent"], "Refined intent")
        self.assertEqual(cli["delivery"], populated["delivery"])
        saved = b.load("test")
        for key in ("references", "delivery", "shots", "audio", "exports", "selectedExport", "continuity"):
            self.assertEqual(after[key], before[key])
            self.assertEqual(saved[key], populated[key])
        self.assertEqual(save(4, {"openQuestions": []})[0], 200)
        self.assertEqual(json.loads(self.cli("brief", "show", "test").stdout)["openQuestions"], [])
        def decide(revision, action, **extra):
            return request("/save", json.dumps(dict(
                project="test", revision=revision, op="briefReview", action=action, **extra)))
        for payload in (dict(op="briefPatch", patch={"intent": "forged"}),
                        dict(op="brief", brief="forged", continuity=[])):
            self.assertEqual(request("/save", json.dumps(dict(
                project="test", revision=5, status="approved", **payload)))[0], 400)
        self.assertEqual(b.load("test")["revision"], 5)
        self.assertEqual(decide(5, "approve")[0], 400)
        self.assertEqual(decide(5, "request-changes")[0], 400)
        self.assertEqual(decide(5, "submit")[0], 200)
        self.assertEqual(decide(6, "submit")[0], 400)
        self.assertEqual(decide(6, "approve", submission={})[0], 400)
        with patch.object(b.os, "replace", side_effect=OSError("write failure")):
            self.assertEqual(decide(6, "approve")[0], 500)
        self.assertEqual(request("/project/test")[1]["briefReview"]["status"], "inReview")
        code, result = decide(6, "approve")
        self.assertEqual(code, 200)
        self.assertEqual(result["briefReview"]["approvals"][0]["revision"], 7)
        self.assertEqual(decide(7, "approve")[0], 400)
        self.assertEqual(save(7, {"nextAction": "working note"})[1]["briefReview"]["status"], "approved")
        self.assertEqual(save(8, {"intent": "changed"})[1]["briefReview"]["status"], "draft")
        self.assertEqual(decide(9, "submit")[0], 200)
        self.assertEqual(decide(10, "request-changes")[1]["briefReview"]["status"], "draft")
        self.assertEqual(b.load("test")["shots"], populated["shots"])

    def test_feedback_controls(self):
        p = b.load("test")
        s = b.shot("09", "Corner", 24, "")
        s["takes"] = [dict(id="a", status="approved", seconds=1, width=1920, height=1080),
                      dict(id="b", status="changes", seconds=1, width=1920, height=1080)]
        s["selected"] = "a"
        s["notes"] = [{"text": "<literal>", "take": "missing"}]
        p["shots"] = [b.shot("10", "Finish", 24, ""), s]
        p["revision"] = 2
        p["feedback"] = [
            dict(id=1, createdRevision=1, kind="correction", text="Needs work", shot="09", take="a", state="open"),
            dict(id=2, createdRevision=2, kind="flag", text="Needs work", shot="09", take="b", state="open"),
        ]
        script = r"""
const fs = require("node:fs"), vm = require("node:vm");
const project = JSON.parse(fs.readFileSync(0, "utf8"));
const nodes = new Map(), requests = [], reads = [];
for (const take of project.shots[1].takes) take.path = "/media/test/"+"a".repeat(64);
let player, mediaReplacement;
const sourceControls = new Map();
function rebuildSourceControls(html) {
  sourceControls.clear();
  for (const match of html.matchAll(/<select[^>]*data-source-index="(\d+)"/g)) {
    const control = {dataset:{sourceIndex:match[1]}, closest(q){return q.includes("select")?this:null;}, focus(options) {
      if (!options?.preventScroll) throw Error("Source focus scrolled the grid");
      document.activeElement = this;
    }};
    sourceControls.set(match[1],control);
  }
  document.activeElement = null;
}
const shotGrid = {scrollTop:0,children:[{replaceWith(next){
  rebuildSourceControls(next.html);
  shotGrid.scrollTop = 0;
}}]};
const useButton = {};
const main = {
  set innerHTML(html) {
    this.html = html;
    rebuildSourceControls(html);
    shotGrid.scrollTop = 0;
    if (player) player.isConnected = false;
    player = null;
    mediaReplacement = null;
    if (html.includes('id="shot-video"><video')) {
      const listeners = {};
      player = {isConnected:true,readyState:0,videoWidth:0,error:null,pause(){},
        addEventListener(name,listener){listeners[name]=listener;},
        dispatch(name){listeners[name]?.();},
        replaceWith(text){this.isConnected=false;mediaReplacement=text;player=null;}
      };
    }
  },
  get innerHTML() { return this.html; }
};
nodes.set("main",main);
nodes.set("#shot-video",{querySelector:selector=>selector==="video"?player:null});
let draft = "", failure = "", alertText = "", allowDiscard = true, releaseSave;
const dialog = {
  open: false,
  set innerHTML(html) { this.html = html; draft = ""; },
  showModal() { this.open = true; },
  close() { this.open = false; },
  querySelectorAll() { return []; }
};
nodes.set("dialog", dialog);
const document = {
  querySelector(key) {
    if(key==="#shot-list") return shotGrid;
    const source=key.match(/^select\[data-source-index="(\d+)"\]$/);
    if(source) return sourceControls.get(source[1]);
    if (!nodes.has(key)) nodes.set(key, {});
    return nodes.get(key);
  },
  createElement(tag) {return tag === "template" ? {set innerHTML(html){this.content={html};}} : {querySelector(){return {children:[{html:this.innerHTML}]};}};},
  querySelectorAll(selector) {
    if (selector === "[data-media-required]") return main.html?.includes('data-a="use"') ? [useButton] : [];
    return [];
  },
  createTextNode(text){return text;}
};
const storage = new Map();
let storageFailure = "";
const context = vm.createContext({document, window:{}, project, AbortController,
  setStorageFailure: value=>{storageFailure=value;},
  localStorage: {
    getItem:key=>{if(storageFailure==="both") throw Error("Blocked storage"); return storage.get(key);},
    setItem:(key,value)=>{if(storageFailure) throw Error("Failed storage write"); storage.set(key,value);}
  },
  requests, reads, useButton, currentPlayer:()=>player, replacement:()=>mediaReplacement,
  fireMedia: (event, readyState, error=null) => {
    if (!player) throw Error("No attached media available");
    player.readyState=readyState;
    player.videoWidth=1920;
    player.error=error;
    player.dispatch(event);
  },
  setDraft: value => { draft = value; }, setFailure: value => { failure = value; },
  confirm: () => allowDiscard, setDiscard: value => { allowDiscard = value; },
  releasePending: () => releaseSave(),
  draftText: () => draft, alertText: () => alertText,
  FormData: class { constructor() { return [["note", draft]]; } },
  alert: message => { alertText = message; },
  fetch: async (url, options) => {
    if (url !== "/save") reads.push(url);
    if (url !== "/save" && failure === "load") throw Error("Load failed");
    if (url !== "/save") return {ok:true, json:async () =>
      url === "/projects" ? [{id:"test",title:"Test"},{id:"other",title:"Other"},{id:"focus",title:"Focus"}] :
        failure === "wrong-load" ? {...structuredClone(project), project:"other"} :
        {...structuredClone(project),project:url.slice("/project/".length)}};
    const data = JSON.parse(options.body);
    requests.push(data);
    if (failure === "pending") await new Promise(resolve => { releaseSave = resolve; });
    if (failure === "network") throw Error("Connection lost");
    if (failure === "stale") return {ok:false, json:async () => ({error:"Project changed. Reread or refresh before saving."})};
    if (data.revision !== project.revision || data.project !== "test") throw Error("Wrong save identity");
    const shot = project.shots.find(x => x.id === data.shot);
    const revision = ++project.revision;
    if (data.op === "note") {
      if (failure !== "mismatch") shot.notes.push({text:data.note,take:data.id});
    }
    else if (data.op === "correction") project.feedback.push({id:revision,createdRevision:revision,
      kind:"correction",text:data.note,shot:data.shot,take:data.id,state:"open"});
    else if (data.op === "feedbackTransition") {
      project.feedback.find(x => x.id === data.item).state = {discard:"discarded",resolve:"resolved",reopen:"open"}[data.action];
    } else if (data.op === "use") {
      const t = shot.takes.find(t => t.id === data.id);
      t.status = "approved";
      if (failure !== "picker-mismatch") shot.selected = t.id;
    } else throw Error("Unexpected request");
    return {ok:true, json:async () => {
      const updated=structuredClone(project);
      if (failure === "wrong-project") updated.project="other";
      if (failure === "decision-mismatch") updated.shots.find(x=>x.id===data.shot).takes[0].status="rejected";
      if (failure === "choice-mismatch") updated.shots.find(x=>x.id===data.shot).selected={legacy:["different"]};
      return updated;
    }};
  },
  setTimeout() {}, clearTimeout() {}});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
// This fixture stores markup instead of real DOM nodes. Model an in-place patch
// without replacing its existing media fixture. Browser checks cover node identity.
vm.runInContext("patchChildren = (parent, replacement) => { parent.html = replacement.html; }", context);
(async () => {
  await new Promise(resolve => setImmediate(resolve));
  await vm.runInContext(`
    (async () => {
      const click = dataset => document.onclick({target:{closest:() => ({dataset})}});
      if (expanded || preset !== "Mix" || !$("main").innerHTML.includes("shot-grid") ||
          $("main").innerHTML.includes('id="shot-video"')) throw Error("Initial grid was expanded");
      const originalPatch=patchChildren;
      let restoredFocus=false;
      const movedControl={isConnected:true,focus(options) {
        restoredFocus=options.preventScroll;document.activeElement=this;
      }};
      document.activeElement=movedControl;
      patchChildren=(parent,replacement)=>{originalPatch(parent,replacement);document.activeElement=null;};
      render(true);
      patchChildren=originalPatch;
      if(!restoredFocus || document.activeElement!==movedControl)
        throw Error("in-place render lost focus when a control moved");
      const openingRevision = p.revision;
      await click({a:"jump1"});
      if (!expanded || tid !== "a") throw Error("Default film pick unavailable");
      await click({a:"Storyboard"});
      if (sourcePreferences.get("09") !== "Storyboard" || sourcePreferences.has("10"))
        throw Error("Per-shot source preference not isolated");
      await click({a:"preset-Take"});
      if (mode !== "Take" || tid !== "a" || !expanded) throw Error("Preset did not follow selection");
      await click({a:"preset-Mix"});
      if (mode !== "Storyboard" || !expanded || !$("main").innerHTML.includes("Storyboard unavailable"))
        throw Error("My mix source gap not restored");
      if (new Map(JSON.parse(localStorage.getItem(preferenceKey()))).get("09") !== "Storyboard")
        throw Error("Source choice not persisted");
      document.onkeydown({key:"ArrowLeft",target:{closest:()=>null},preventDefault(){}});
      if (index !== 0 || !expanded) throw Error("Keyboard navigation failed");
      document.onkeydown({key:"ArrowLeft",target:{closest:()=>null},preventDefault(){}});
      if (index !== 0) throw Error("Keyboard navigation wrapped");
      document.onkeydown({key:"Escape",target:{closest:()=>null},preventDefault(){}});
      if (expanded) throw Error("Escape did not collapse");
      await click({a:"jump1"});
      await click({a:"collapse"});
      if (expanded || currentPlayer() || p.revision !== openingRevision || requests.length)
        throw Error("Collapse or view switch wrote project");
      const changeSource = (i,value) => {
        const selector='select[data-source-index="'+i+'"]';
        const control=$(selector);
        control.focus({preventScroll:true});
        control.value=value;
        $("#shot-list").scrollTop=123;
        const before=index, wasExpanded=expanded, beforePlayer=currentPlayer();
        document.onchange({target:control});
        const replacement=$(selector);
        if (replacement===control || document.activeElement!==replacement || $("#shot-list").scrollTop!==123)
          throw Error("Source change lost focus or grid position");
        if (expanded!==wasExpanded || index!==before) throw Error("Source change navigated shots");
        if (expanded && i!==index && currentPlayer()!==beforePlayer) throw Error("Unrelated source replaced player");
        let intercepted=false;
        document.onkeydown({key:"ArrowRight",target:document.activeElement,
          preventDefault(){intercepted=true;}});
        if (intercepted || index!==before) throw Error("Arrow left focused source control");
      };
      await load("focus");
      changeSource(1,"Storyboard");
      await click({a:"jump1"});
      changeSource(1,"Take");
      changeSource(0,"Storyboard");
      await click({a:"collapse"});
      await load("test");
      setStorageFailure("write");
      await click({a:"jump1"});
      await click({a:"Previs"});
      if (!preferenceStorageFailed || sourcePreferences.get("09")!=="Previs") throw Error("Failed write lost preference");
      setStorageFailure("both");
      await load("other");
      if (pid!=="other" || sourcePreferences.has("09")) throw Error("Preference crossed project identity");
      await click({a:"jump1"});
      await click({a:"Storyboard"});
      await load("test");
      if (pid!=="test" || sourcePreferences.get("09")!=="Previs" || !preferenceStorageFailed)
        throw Error("Failed-write preference lost on project switch");
      await load("other");
      if (sourcePreferences.get("09")!=="Storyboard" || !preferenceStorageFailed)
        throw Error("Blocked-read preference lost on project switch");
      setStorageFailure("");
      await load("test");
      await click({a:"tab3"});
      const html = $("main").innerHTML;
      if (!html.includes("To fix") || !html.includes("Marked needs work, no details") ||
          !html.includes("missing · Unavailable") || !html.includes("&lt;literal&gt;") || html.includes("<literal>") ||
          html.includes("Defer"))
        throw Error("Missing feedback groups or unsafe observation");
      await click({a:"feedback-context",shot:JSON.stringify("09"),take:JSON.stringify("b")});
      if (tab !== 0 || current().id !== "09" || tid !== "b") throw Error("Wrong context");
      const controls = $("main").innerHTML;
      if (!controls.includes("Note on b") || !controls.includes("Use in film") ||
          !controls.includes('<span>a</span><span class="film-badge" role="img" aria-label="In film"') ||
          !controls.includes("+ Request fix") || !controls.includes("shot-grid") ||
          controls.includes('data-a="more"') || controls.includes('data-a="changes"') ||
          controls.includes('data-a="approved"')) throw Error("Missing inline review controls");
      const openedPlayer=currentPlayer();
      for (const element of ["textarea","video","select"]) {
        let prevented=false;
        document.onkeydown({key:"Escape",target:{closest:q=>q.includes(element)?{}:null},preventDefault(){prevented=true;}});
        if (prevented || !expanded || currentPlayer()!==openedPlayer) throw Error("Shot closed on protected Escape");
      }
      const ready = () => fireMedia("loadeddata", 2);
      if (!useButton.disabled || !$("#feedback-composer").hidden) throw Error("Unloaded media allowed review");
      fireMedia("loadedmetadata",1);
      if (mediaReady || !useButton.disabled || !$("#feedback-composer").hidden) throw Error("Metadata alone allowed review");
      await click({a:"use"});
      if (requests.length) throw Error("Metadata alone allowed use");
      ready();
      if (!mediaReady || useButton.disabled || $("#feedback-composer").hidden) throw Error("Playable media did not enable review");
      const type = text => {
        if (!mediaReady) ready();
        setDraft(text);
        document.oninput({target:{id:"feedback-text",value:text}});
      };
      const submit = async (value = "note") => {
        if (!mediaReady && currentPlayer()) ready();
        if (value === "correction") await click({a:"fix"});
        return document.onsubmit({preventDefault(){},target:{id:"feedback-editor"},submitter:{value}});
      };
      type("Draft B");
      fireMedia("error",0,{code:3});
      if (mediaReady || replacement()!=="Media unavailable" || !useButton.disabled ||
          $("#feedback-composer").hidden || activeDraft().text!=="Draft B" || !$("#feedback-submit").disabled)
        throw Error("Failed media lost draft or allowed a write");
      await submit();
      if (requests.length) throw Error("Failed media allowed note");
      await click({a:"preview",take:JSON.stringify("a")});
      type("Draft A");
      await click({a:"Storyboard"});
      if ($("main").innerHTML.includes('id="feedback-editor"')) throw Error("Reference offered composer");
      await click({a:"preview",take:JSON.stringify("a")});
      if (tid !== "a" || activeDraft().text !== "Draft A") throw Error("Reference lost draft");
      await click({a:"preview",take:JSON.stringify("b")});
      if (activeDraft().text !== "Draft B") throw Error("Draft moved target");
      setDraft("Draft B");
      await submit("correction");
      if (activeDraft() || current().selected !== "a" || current().takes[1].status !== "changes" ||
          p.feedback.at(-1).text !== "Draft B") throw Error("Correction changed review or failed confirmation");
      await click({a:"preview",take:JSON.stringify("a")});
      if (activeDraft().text !== "Draft A" || activeDraft().revision === p.revision) throw Error("Parked draft rebased");
      setDraft("Draft A");
      await submit();
      if (requests.length !== 1) throw Error("Stale draft submitted");
      await click({a:"reload"});
      if (!activeDraft().reread) throw Error("Fresh read lost draft");
      ready();
      await click({a:"continue-draft"});
      if (activeDraft().revision !== p.revision || requests.length !== 1) throw Error("Continue saved or failed to rebase");
      await submit();
      if (activeDraft() || current().notes.at(-1).text !== "Draft A") throw Error("Reconciled note failed");
      for (let i=0;i<2;i++) { type("Same note"); await submit(); }
      if (current().notes.filter(n=>n.text==="Same note").length!==2) throw Error("Repeated note lost");
      type("Same note");
      setFailure("mismatch");
      await submit();
      if (!reviewReloadRequired || activeDraft().text !== "Same note") throw Error("Unconfirmed note lost draft");
      setFailure("load");
      await click({a:"reload"});
      if (!activeDraft() || activeDraft().text !== "Same note") throw Error("Failed read lost draft");
      setFailure("");
      await click({a:"reload"});
      ready();
      await click({a:"continue-draft"});
      await click({a:"discard-draft"});
      await click({a:"preview",take:JSON.stringify("b")});
      type("Pending");
      setFailure("pending");
      const pending=submit();
      const sent=requests.length;
      await click({a:"prev"});
      const pendingReads=reads.length;
      await document.onchange({target:{id:"projects",value:"other"}});
      if (reads.length!==pendingReads || pid!=="test" || activeDraft().text!=="Pending") throw Error("Pending project switch lost draft");
      await submit();
      if (requests.length!==sent || tid!=="b") throw Error("Pending submission not protected");
      releasePending(); await pending;
      setFailure("");
      if (activeDraft()) throw Error("Confirmed draft not cleared");
      ready();
      await click({a:"use"});
      if (current().selected!=="b" || !undoEdit) throw Error("Use failed");
      await click({a:"Previs"});
      if (!$("main").innerHTML.includes('data-a="undo"') || $("main").innerHTML.includes('data-a="use"')) throw Error("Reference decision state incorrect");
      await click({a:"next"});
      if (current().id!=="09") throw Error("Next wrapped");
      await click({a:"prev"});
      if (current().id!=="10") throw Error("Previous failed");
      await click({a:"prev"});
      if (current().id!=="10") throw Error("Previous wrapped");
      current().notes.push({text:"Historical note"});
      await click({a:"tab3"});
      await click({a:"feedback-context",shot:JSON.stringify("10")});
      if (!$("main").innerHTML.includes("Shot history") || !$("main").innerHTML.includes("Historical note")) throw Error("Legacy history lost");
      if ($("main").innerHTML.includes('id="takes"')) throw Error("Empty shot displayed take strip");
      await click({a:"feedback-context",shot:JSON.stringify("09"),take:JSON.stringify("b")});
      for (const op of ["note","correction"]) {
        type("Wrong project " + op);
        const before=p;
        setFailure("wrong-project");
        await submit(op);
        if (p!==before || !reviewReloadRequired || activeDraft().text!=="Wrong project "+op)
          throw Error("Wrong project result installed");
        setFailure("wrong-load");
        await click({a:"reload"});
        if (p!==before || !reviewReloadRequired || !activeDraft()) throw Error("Wrong load discarded draft");
        setFailure("");
        await click({a:"reload"});
        await click({a:"discard-draft"});
      }
      type("Decision mismatch");
      const original=p;
      setFailure("decision-mismatch");
      await submit();
      if (p!==original || !reviewReloadRequired || activeDraft().text!=="Decision mismatch") throw Error("Changed review was accepted");
      setFailure("");
      await click({a:"reload"});
      await click({a:"discard-draft"});
      for (const failure of ["network","stale"]) {
        type("Recoverable "+failure);
        setFailure(failure);
        await submit();
        if (!reviewReloadRequired || activeDraft().text!=="Recoverable "+failure) throw Error("Failure lost draft");
        setFailure("");
        await click({a:"reload"});
        await click({a:"discard-draft"});
      }
      type("Concurrent attachment draft");
      project.shots[1].takes.push({...project.shots[1].takes[0],id:"attached"});
      project.revision++;
      await submit();
      if (!reviewReloadRequired || activeDraft().text!=="Concurrent attachment draft") throw Error("Attachment lost draft");
      setDiscard(false);
      const cancelledReads=reads.length;
      await document.onchange({target:{id:"projects",value:"other"}});
      if (reads.length!==cancelledReads || pid!=="test" || activeDraft().text!=="Concurrent attachment draft") throw Error("Cancelled project switch discarded draft");
      setDiscard(true);
      await click({a:"reload"});
      if (!activeDraft().reread || !current().takes.some(x=>x.id==="attached")) throw Error("Fresh read did not preserve attachment and draft");
      ready();
      await click({a:"continue-draft"});
      await submit();
      if (activeDraft()) throw Error("Explicit reconciliation failed");
      const legacy=current();
      const cr="legacy"+String.fromCharCode(13), lf="legacy"+String.fromCharCode(10);
      legacy.takes.push({...legacy.takes[0],id:cr},{...legacy.takes[0],id:lf});
      legacy.notes.push({text:"Carriage return target",take:cr});
      await click({a:"tab3"});
      const legacyMarkup=$("main").innerHTML.split("Carriage return target")[0];
      const attrs=[...legacyMarkup.matchAll(/data-shot="([^"]*)" data-take="([^"]*)"/g)].at(-1);
      const decode=value=>value.replaceAll("&quot;",'"').replaceAll("&amp;","&");
      await click({a:"feedback-context",shot:decode(attrs[1]),take:decode(attrs[2])});
      if (tid!==cr || !$("main").innerHTML.includes("Note on "+esc(JSON.stringify(cr)))) throw Error("Legacy ID changed");
      const shotId=" Shot  A ";
      const token=String.fromCharCode(92)+"u0020";
      const expectedShot='"'+token+"Shot"+token+token+"A"+token+'"';
      const slash="legacy"+String.fromCharCode(92)+"n";
      const supplementary="legacy"+String.fromCodePoint(0xe0001);
      const ids=["A B","A  B"," A B","A B ","A"+String.fromCharCode(160)+"B",lf,slash,supplementary];
      const labels=["A B",'"A'+token+token+'B"','"'+token+'A'+token+'B"',
        '"A'+token+'B'+token+'"','"A'+String.fromCharCode(92)+'u00a0B"',JSON.stringify(lf),JSON.stringify(slash),
        '"legacy'+String.fromCharCode(92)+'udb40'+String.fromCharCode(92)+'udc01"'];
      legacy.id=shotId;
      for (const id of ids) if (!legacy.takes.some(x=>x.id===id)) legacy.takes.push({...legacy.takes[0],id,status:"approved"});
      legacy.selected=ids[1];
      for (let i=0;i<ids.length;i++) {
        const id=ids[i], label=esc(labels[i]);
        await click({a:"preview",take:JSON.stringify(id)});
        const html=$("main").innerHTML;
        if (tid!==id || !html.includes("<small>"+esc(expectedShot)+"</small>") || !html.includes("<strong>"+esc(expectedShot)+"</strong>") ||
            !html.includes('class="card-label"><span>'+label+'</span>') ||
            !html.includes('aria-label="Decision on '+label+'"') ||
            !html.includes("Note on "+label) ||
            !html.includes('class="card-label"><span>'+esc(labels[1])+'</span><span class="film-badge" role="img" aria-label="In film"'))
          throw Error("Whitespace identity changed in shot, take, choice or note labels");
      }
      legacy.id="09";
      legacy.selected="missing";
      render();
      if (!$("main").innerHTML.includes("Invalid choice") || $("main").innerHTML.includes('data-a="use"')) throw Error("Invalid selection enabled writes");
      legacy.selected="b";
      for (const bad of ["", "null", JSON.stringify("missing")]) {
        const before=tid;
        await click({a:"preview",take:bad});
        if (tid!==before) throw Error("Invalid preview changed target");
      }
      await click({a:"reload"});
      await click({a:"preview",take:JSON.stringify("a")});
      ready();
      setFailure("picker-mismatch");
      const before=p;
      await click({a:"use"});
      if (p!==before || !reviewReloadRequired || undoEdit) throw Error("Picker mismatch installed");
      setFailure("");
      await click({a:"reload"});
      await click({a:"feedback-context",shot:JSON.stringify("09"),take:JSON.stringify("a")});
      ready();
      await click({a:"use"});
      const eligible=undoEdit;
      await click({a:"next"});
      if (!eligible || undoEdit!==eligible) throw Error("Boundary navigation removed Undo");
      await click({a:"reload"});
      if (undoEdit) throw Error("Reload retained Undo");
      await click({a:"tab3"});
      await click({a:"feedback-discard",item:"1"});
      if (p.feedback.find(x=>x.id===1).state!=="discarded") throw Error("Feedback transition failed");
      const single=project.shots[0];
      single.takes=[{...project.shots[1].takes[0],id:"solo"}];
      project.revision++;
      await click({a:"reload"});
      await click({a:"tab0"});
      await click({a:"jump0"});
      if (!$("main").innerHTML.includes('id="takes"') || !$("main").innerHTML.includes("Note on solo"))
        throw Error("Single take did not offer compact capture");
      type("Single take note");
      await submit();
      if (current().notes.at(-1)?.text!=="Single take note") throw Error("Single take note not saved");
      project.shots=[];
      project.feedback=[];
      project.revision++;
      await click({a:"reload"});
      if (current()) throw Error("Empty reload retained a shot");
      project.shots=[single];
      project.revision++;
      await click({a:"reload"});
      if (current()?.id!==single.id || !$("main").innerHTML.includes("Note on solo")) throw Error("External first shot hidden");
      project.shots[0].takes=[];
      project.revision++;
      await click({a:"reload"});
      await click({a:"tab0"});
      if (tid!=="solo" || !$("main").innerHTML.includes("Take context unavailable")) throw Error("Vanished preview silently retargeted");
      await click({a:"reload"});
      project.shots.push({...single,id:"empty",takes:[],selected:null,storyboard:"/media/test/"+"b".repeat(64)});
      project.revision++;
      await click({a:"reload"});
      await click({a:"jump1"});
      if (tid!==undefined || mode!=="Storyboard") throw Error("Empty shot remembers another take");
      project.shots[1].takes=[{id:"first",status:"unreviewed",path:"/media/test/"+"c".repeat(64),seconds:1}];
      project.revision++;
      await click({a:"reload"});
      if (mode!=="Storyboard") throw Error("Attachment changed reference view");
      await click({a:"preview",take:JSON.stringify("first")});
      if (tid!=="first" || !$("main").innerHTML.includes("Note on first") || !currentPlayer()) throw Error("First attached take unreachable");
      project.shots[1].takes=[
        {id:"duplicate",status:"approved",path:"/media/test/"+"d".repeat(64),seconds:1},
        {id:"unique",status:"approved",path:"/media/test/"+"e".repeat(64),seconds:1},
        {id:"duplicate",status:"unreviewed",path:"/media/test/"+"f".repeat(64),seconds:1}];
      project.revision++;
      await click({a:"reload"});
      await click({a:"jump0"});
      await click({a:"jump1"});
      if (tid!=="unique") throw Error("Opening the shot did not skip ambiguous takes");
      await click({a:"inspect-takes"});
      if (tid!=="duplicate" || currentPlayer() || !$("main").innerHTML.includes("Take context unavailable")) throw Error("Ambiguous default displayed another take");
      await click({a:"preview",take:JSON.stringify("unique")});
      if (!currentPlayer() || !$("main").innerHTML.includes("/media/test/"+"e".repeat(64))) throw Error("Unique take unavailable");
      for (const status of [undefined,"legacy-review"]) {
        project.shots[1].takes=[
          {id:"legacy",status,path:"/media/test/"+"0".repeat(64),seconds:1},
          {id:"unique",status:"approved",path:"/media/test/"+"e".repeat(64),seconds:1}];
        project.shots[1].selected="legacy";
        project.revision++;
        await click({a:"reload"});
        if (p.revision!==project.revision || !$("main").innerHTML.includes("Invalid choice") ||
            $("main").innerHTML.includes('data-a="use"')) throw Error("Malformed legacy status blocked project or enabled decisions");
      }
      project.shots[1].selected={legacy:["choice",{id:"legacy"}]};
      project.revision++;
      await click({a:"reload"});
      const baseline=p.revision;
      type("Legacy invalid choice note");
      await submit();
      if (reviewReloadRequired || activeDraft() || p.revision!==baseline+1 ||
          current().notes.at(-1).text!=="Legacy invalid choice note") throw Error("Unchanged malformed choice prevented feedback confirmation");
      type("Different malformed choice note");
      const confirmed=p;
      setFailure("choice-mismatch");
      await submit();
      if (p!==confirmed || !reviewReloadRequired || activeDraft().text!=="Different malformed choice note")
        throw Error("Changed malformed choice was accepted");



    })()
  `, context);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        result = subprocess.run(["node", "-e", script, str(b.ROOT / "web/app.js")],
                                input=json.dumps(b.public("test", p)[0]).encode(),
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_take_picker_decisions(self):
        p = b.load("test")
        s = b.shot("09", "Corner", 24, "")
        s.update(selected="a", takes=[dict(id="a", status="approved"),
                                     dict(id="b", status="changes"),
                                     dict(id="c", status="rejected")])
        p["shots"] = [s]
        b.store("test", p)

        def save(op, take, **fields):
            data = dict(project="test", revision=b.load("test")["revision"],
                        op=op, shot="09", id=take)
            data.update(fields)
            b.mutate("test", lambda latest: b.change(latest, data))
            return b.load("test")

        def check(op, take, selected, status):
            p = save(op, take)
            self.assertEqual(p["shots"][0]["selected"], selected)
            self.assertEqual(b.target(p["shots"][0]["takes"], take)["status"], status)
            result = self.cli("changes", "test", "--since", str(p["revision"] - 1))
            self.assertEqual(result.returncode, 0, result.stderr)
            entry, = json.loads(result.stdout)["entries"]
            self.assertEqual((entry["op"], entry["shot"], entry["take"], entry["selected"], entry["status"]),
                             (op, "09", take, selected, status))
            return p

        check("use", "b", "b", "approved")
        check("undo", "b", "a", "changes")
        check("use", "c", "c", "approved")
        check("remove", "c", None, "approved")
        check("undo", "c", "c", "approved")
        check("reject", "c", None, "rejected")
        check("undo", "c", "c", "approved")
        check("reject", "c", None, "rejected")
        check("restore", "c", None, "unreviewed")
        last = check("undo", "c", None, "rejected")
        for op, take, fields in [
            ("undo", "c", {}), ("use", "missing", {}), ("use", "a", {"selected": "c"}),
            ("use", "a", {"revision": last["revision"] - 1}), ("remove", "a", {}),
            ("restore", "a", {}), ("reject", "c", {}),
        ]:
            with self.assertRaises(ValueError):
                save(op, take, **fields)
            self.assertEqual(b.load("test"), last)
        selected = check("use", "a", "a", "approved")
        with self.assertRaises(ValueError):
            save("undo", "b")
        self.assertEqual(b.load("test"), selected)
        save("review", "b", status="approved")
        with self.assertRaises(ValueError):
            save("undo", "a")
        bad = b.load("test")
        bad["shots"][0]["selected"] = "missing"
        b.store("test", bad)
        for op in ("use", "remove", "reject", "restore", "undo", "select"):
            with self.assertRaises(ValueError):
                save(op, "b")
            self.assertEqual(b.load("test"), bad)
        # Entries cannot swap statuses or reverse an unrelated take.
        for field, value in (("take", "b"), ("selected", "a"), ("reversedRevision", 1)):
            malformed = json.loads(json.dumps(last))
            malformed["activity"]["entries"][-1][field] = value
            with self.assertRaises(ValueError):
                b.activity_record(malformed)

    def test_feedback_lifecycle(self):
        p = b.load("test")
        first = b.shot("09", "Corner", 24, "")
        first["takes"] = [dict(id="a", status="approved"), dict(id="b", status="approved")]
        first["selected"] = "b"
        first["notes"] = [{"text": "Legacy", "take": "missing", "path": "/secret.exe"}]
        p["shots"] = [first, b.shot("10", "Finish", 24, "")]
        b.store("test", p)

        def save(op, **fields):
            return b.mutate("test", lambda latest: b.change(latest, dict(
                project="test", revision=latest["revision"], op=op, **fields)))

        save("note", shot="09", id=None, note="Shot observation")
        p = save("correction", shot="09", id="a", note="<script>literal</script>")
        correction = p["feedback"][0]["id"]
        p = save("review", shot="09", id="b", status="changes")
        flag = p["feedback"][1]["id"]
        self.assertIsNone(p["shots"][0]["selected"])
        self.assertEqual(p["shots"][0]["takes"][0]["status"], "approved")
        p["shots"].reverse()
        b.store("test", p)
        p = save("feedbackTransition", item=correction, action="defer")
        p = save("feedbackTransition", item=flag, action="resolve")
        p = save("review", shot="09", id="b", status="changes")
        new_flag = p["feedback"][-1]["id"]
        self.assertNotEqual(flag, new_flag)
        p = save("feedbackTransition", item=new_flag, action="defer")
        p = save("review", shot="09", id="b", status="changes")
        self.assertEqual(len(p["feedback"]), 3)
        self.assertEqual(p["feedback"][-1]["state"], "deferred")
        with self.assertRaises(ValueError):
            save("feedbackTransition", item=flag, action="reopen")
        self.assertEqual(b.load("test"), p)
        p = save("feedbackTransition", item=correction, action="reopen")
        p = save("select", shot="09", id="a")
        p = save("correction", shot="09", id="a", note="First selected correction")
        selected_correction = p["feedback"][-1]["id"]
        p = save("correction", shot="09", id="a", note="Independent correction")
        second = p["feedback"][-1]["id"]
        self.assertNotEqual(selected_correction, second)
        self.assertEqual(p["feedback"][-1]["text"], "Independent correction")
        self.assertEqual(p["feedback"][0]["state"], "open")
        selected_shot = p["shots"][1]
        p = save("feedbackTransition", item=second, action="resolve")
        self.assertEqual(p["shots"][1], selected_shot)
        self.assertEqual(p["feedback"][0]["state"], "open")
        self.assertEqual(p["feedback"][-1]["state"], "resolved")
        self.assertEqual(p["feedback"][-2]["state"], "open")
        self.assertEqual(p["feedback"][-2]["text"], "First selected correction")
        visible, files = b.public("test", p)
        self.assertEqual(visible["feedback"][0]["text"], "<script>literal</script>")
        self.assertEqual(visible["shots"][1]["notes"][0], {"text": "Legacy", "take": "missing"})
        self.assertFalse(files)
        with self.assertRaises(ValueError):
            b.mutate("test", lambda latest: b.change(latest, dict(
                project="test", revision=p["revision"] - 1, op="feedbackTransition",
                item=correction, action="resolve")))
        with patch.object(b, "store", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                save("feedbackTransition", item=correction, action="resolve")
        self.assertEqual(b.load("test"), p)
        path = self.root / "replacement.mp4"
        path.touch()
        with patch.object(b, "probe", return_value={"seconds": 1}), \
             patch.object(b, "poster", return_value="thumbs/private.jpg"):
            b.attach_take("test", "09", path, "replacement")
        self.assertEqual(b.load("test")["feedback"], p["feedback"])
        self.assertEqual(visible["shots"][1]["selected"], "a")
        self.assertNotIn("activity", visible)
        reloaded = b.load("test")
        self.assertEqual(reloaded["feedback"], p["feedback"])
        entries = b.changes(reloaded, 0)["entries"]
        self.assertEqual(entries[:5], [
            dict(revision=1, op="note", shot="09", take=None, note="Shot observation"),
            dict(revision=2, op="correction", shot="09", take="a", item=2,
                 text="<script>literal</script>", state="open"),
            dict(revision=3, op="review", shot="09", take="b", item=3, state="open",
                 previousStatus="approved", status="changes", clearedSelection="b"),
            dict(revision=4, op="feedbackTransition", shot="09", take="a", item=2,
                 previousState="open", state="deferred"),
            dict(revision=5, op="feedbackTransition", shot="09", take="b", item=3,
                 previousState="open", state="resolved"),
        ])
        self.assertEqual(entries[5], dict(revision=6, op="review", shot="09", take="b", item=6,
                         state="open", previousStatus="changes", status="changes", clearedSelection=None))
        self.assertEqual(entries[6], dict(revision=7, op="feedbackTransition", shot="09", take="b",
                         item=6, previousState="open", state="deferred"))
        self.assertEqual(entries[8], dict(revision=9, op="feedbackTransition", shot="09", take="a",
                         item=2, previousState="deferred", state="open"))
        self.assertEqual(entries[10:13], [
            dict(revision=11, op="correction", shot="09", take="a", item=11,
                 text="First selected correction", state="open"),
            dict(revision=12, op="correction", shot="09", take="a", item=12,
                 text="Independent correction", state="open"),
            dict(revision=13, op="feedbackTransition", shot="09", take="a", item=12,
                 previousState="open", state="resolved"),
        ])
        # A transition must reference its actual prior creation within the known history.
        for item, take in ((1, "a"), (2, "b")):
            invalid_activity = json.loads(json.dumps(reloaded))
            transition = invalid_activity["activity"]["entries"][3]
            transition.update(item=item, take=take)
            with self.assertRaises(ValueError):
                b.changes(invalid_activity, 0)
        invalid = dict(p)
        invalid["feedback"] = p["feedback"] + [p["feedback"][0]]
        with self.assertRaises(ValueError):
            b.public("test", invalid)

    def test_discarded_feedback(self):
        p = b.load("test")
        s = b.shot("09", "Corner", 24, "")
        s.update(selected="a", takes=[dict(id="a", status="approved"), dict(id="b", status="approved")])
        p["shots"] = [s]
        b.store("test", p)
        manifest = b.folder("test") / "project.json"

        def save(op, **fields):
            return b.mutate("test", lambda latest: b.change(latest, dict(
                project="test", revision=latest["revision"], op=op, **fields)))

        def move(item, action):
            return save("feedbackTransition", item=item, action=action)

        def refuse(item, action, reason="Invalid feedback transition|Unknown feedback action"):
            before = manifest.read_bytes()
            with self.assertRaisesRegex(ValueError, reason):
                move(item, action)
            self.assertEqual(manifest.read_bytes(), before)

        p = save("correction", shot="09", id="a", note="Glare")
        footage = p["shots"]
        item = p["feedback"][0]["id"]
        # Every state accepts only its own actions.
        actions = {
            "open": {"defer": "deferred", "resolve": "resolved", "discard": "discarded"},
            "deferred": {"resolve": "resolved", "discard": "discarded", "reopen": "open"},
            "resolved": {"reopen": "open"},
            "discarded": {"reopen": "open"},
        }
        reach = {"open": [], "deferred": ["defer"], "resolved": ["resolve"], "discarded": ["discard"]}
        for state, allowed in actions.items():
            for action in ("defer", "resolve", "discard", "reopen", "drop"):
                with self.subTest(state=state, action=action):
                    if b.load("test")["feedback"][0]["state"] != "open":
                        move(item, "reopen")
                    for step in reach[state]:
                        move(item, step)
                    if action not in allowed:
                        refuse(item, action)
                        continue
                    p = move(item, action)
                    self.assertEqual(p["feedback"][0], dict(id=item, kind="correction", text="Glare", shot="09",
                                     take="a", createdRevision=item, state=allowed[action]))
                    self.assertEqual(b.changes(p, p["revision"] - 1)["entries"], [dict(
                        revision=p["revision"], op="feedbackTransition", shot="09", take="a", item=item,
                        previousState=state, state=allowed[action])])
                    self.assertEqual(p["shots"], footage)
        for before, after in (("resolved", "discarded"), ("discarded", "resolved"),
                              ("discarded", "deferred"), ("discarded", "discarded")):
            forged = json.loads(json.dumps(p))
            forged["activity"]["entries"][-1].update(previousState=before, state=after)
            with self.assertRaises(ValueError):
                b.changes(forged, 0)

        # A discarded flag is closed, so a later Needs work save makes a new one.
        p = save("review", shot="09", id="b", status="changes")
        old = p["feedback"][-1]["id"]
        move(old, "discard")
        p = move(old, "reopen")
        self.assertEqual(p["feedback"][-1]["state"], "open")
        p = move(old, "discard")
        self.assertEqual(b.public("test", p)[0]["feedback"][-1]["state"], "discarded")
        p = save("review", shot="09", id="b", status="changes")
        new = p["feedback"][-1]["id"]
        self.assertNotEqual(old, new)
        refuse(old, "reopen", "unresolved flag already exists")
        move(new, "defer")
        refuse(old, "reopen", "unresolved flag already exists")
        move(new, "resolve")
        self.assertEqual(next(x for x in move(old, "reopen")["feedback"] if x["id"] == old)["state"], "open")

    def test_review_summary_matches_feedback(self):
        p = b.load("test")
        film = b.shot("20", "Film", 24, "")
        film.update(selected="a", takes=[dict(id="a", status="approved"), dict(id="b", status="unreviewed"),
                                         dict(id="twin", status="unreviewed"), dict(id="twin", status="unreviewed")],
                    notes=[dict(text="Whole shot"), dict(text="On b", take="b", path="/private/x.mp4"),
                           None, dict(take="a"), dict(text=5), dict(text="  "),
                           dict(text="Lost", take="gone"), dict(text="Twin", take="twin"),
                           dict(text="Opaque", take={"path": "/private/y.mp4"})])
        broken = b.shot("10", "Unapproved choice", 24, "")
        # Same take ID as the other shot's film pick, but this choice is not valid.
        broken.update(selected="a", takes=[dict(id="a", status="unreviewed")], notes=[dict(text="Other a", take="a")])
        p["shots"] = [film, broken]
        b.store("test", p)

        def save(op, **fields):
            return b.mutate("test", lambda latest: b.change(latest, dict(
                project="test", revision=latest["revision"], op=op, **fields)))

        def show():
            result = self.cli("review", "show", "test")
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        for take, text in (("a", "Glare"), ("a", "Flicker"), ("a", "Reframe"), ("b", "Too slow")):
            save("correction", shot="20", id=take, note=text)
        save("correction", shot="10", id="a", note="Wrong livery")
        save("review", shot="20", id="b", status="changes")
        save("feedbackTransition", item=2, action="resolve")
        save("feedbackTransition", item=3, action="discard")
        save("feedbackTransition", item=4, action="defer")
        p = save("note", shot="20", id="a", note="Newest")
        manifest = b.folder("test") / "project.json"
        before = manifest.read_bytes()
        report = show()
        self.assertEqual(manifest.read_bytes(), before)
        self.assertEqual([(x["id"], x["inFilm"]) for x in report["open"]], [(1, True), (5, False), (6, False)])
        self.assertEqual([(x["id"], x["inFilm"]) for x in report["deferred"]], [(4, False)])
        self.assertEqual([(e["item"], e["state"], e["text"]) for e in report["entries"]
                          if e["op"] == "feedbackTransition"],
                         [(2, "resolved", "Flicker"), (3, "discarded", "Reframe"), (4, "deferred", "Too slow")])
        notes = [
            dict(shot="20", take=None, text="Whole shot", inFilm=False),
            dict(shot="20", take="b", text="On b", inFilm=False),
            dict(shot="20", take="gone", text="Lost", inFilm=False, targetMissing=True),
            dict(shot="20", take="twin", text="Twin", inFilm=False, targetMissing=True),
            dict(shot="20", take="", text="Opaque", inFilm=False, targetMissing=True),
            dict(shot="20", take="a", text="Newest", inFilm=True),
            dict(shot="10", take="a", text="Other a", inFilm=False),
        ]
        self.assertEqual(report["notes"], notes)
        self.assertEqual(report["skippedNotes"], 4)
        self.assertNotIn("/private/", json.dumps(report))
        # Confirming clears the changes, never the outstanding work or the notes.
        self.assertEqual(self.cli("review", "confirm", "test", "--through", str(p["revision"])).returncode, 0)
        after = show()
        self.assertEqual(after["entries"], [])
        for key in ("open", "deferred", "notes", "skippedNotes"):
            self.assertEqual(after[key], report[key])
        # Another film choice moves inFilm with it.
        save("use", shot="20", id="b")
        self.assertEqual([(x["id"], x["inFilm"]) for x in show()["open"]], [(1, False), (5, False), (6, True)])

    def test_studio_fix_requests(self):
        take = lambda uid, status="unreviewed", seconds=1: dict(id=uid, status=status, seconds=seconds)
        first = b.shot("01", "Corner", 24, "Pan across the <grid>")
        first.update(selected="a", takes=[take("a", "approved", 3), take("b")])
        second = b.shot("02", "Bridge", 24, "")
        second["takes"] = [take("x"), take("y"), take("z"), take("dup"), take("dup")]
        second["notes"] = [dict(text="Look here", take="y"), dict(text="<b>Old</b>"), dict(text="Lost", take="gone")]
        third = b.shot("03", "Finish", 24, "")
        third.update(selected="missing", takes=[take("m")])
        p = b.load("test")
        p.update(shots=[first, second, third], revision=9, feedback=[
            dict(id=i, createdRevision=i, kind=kind, text=text, shot=shot, take=uid, state=state)
            for i, kind, text, shot, uid, state in (
                (1, "correction", "Older <i>glare</i>", "01", "a", "deferred"),
                (2, "flag", "Needs work", "01", "b", "open"),
                (3, "correction", "Done already", "01", "a", "resolved"),
                (4, "correction", "Dropped", "01", "a", "discarded"))])
        p.pop("activity")
        project = b.public("test", p)[0]
        project["shots"][1]["previs"] = "/media/test/" + "a" * 64
        script = r"""
const fs = require("node:fs"), vm = require("node:vm");
const server = JSON.parse(fs.readFileSync(0,"utf8"));
const nodes = new Map(), requests = [];
let failure = false, value = "";
const patched = {set innerHTML(html){this.content={html};}};
const document = {
  querySelector(key){ if(!nodes.has(key)) nodes.set(key,{}); return nodes.get(key); },
  querySelectorAll(){ return []; }, createElement(){ return patched; }
};
document.querySelector("dialog").querySelectorAll = () => [];
document.querySelector("dialog").close = () => {};
document.querySelector("dialog").querySelector = () => null;
const ctx = vm.createContext({document,window:{},server,requests,AbortController,structuredClone,
  setTimeout(){},clearTimeout(){},confirm:()=>true,alert(){},
  localStorage:{getItem(){return null;},setItem(){}},
  FormData: class { constructor(){ return [["note",value]]; } },
  setValue: v => {value=v;}, fail: v => {failure=v;},
  fetch: async (url,options) => {
    if (url === "/projects") return {ok:true,json:async()=>[{id:"test",title:"Test"}]};
    if (url !== "/save") return {ok:true,json:async()=>structuredClone(server)};
    const d = JSON.parse(options.body); requests.push(d);
    if (failure) throw Error("offline");
    const n = ++server.revision, shot = server.shots.find(s=>s.id===d.shot), t = shot?.takes.find(t=>t.id===d.id);
    if (d.op === "note") shot.notes.push({text:d.note,take:d.id});
    else if (d.op === "correction") server.feedback.push({id:n,createdRevision:n,kind:"correction",text:d.note,shot:d.shot,take:d.id,state:"open"});
    else if (d.op === "feedbackTransition") server.feedback.find(x=>x.id===d.item).state = {discard:"discarded",resolve:"resolved",reopen:"open"}[d.action];
    else if (d.op === "use") { shot.selected=d.id; t.status="approved"; }
    else if (d.op === "remove") shot.selected=null;
    else throw Error("Unexpected operation "+d.op);
    return {ok:true,json:async()=>structuredClone(server)};
  }});
vm.runInContext(fs.readFileSync(process.argv[1],"utf8"),ctx);
vm.runInContext("patchChildren = (parent,next) => { parent.innerHTML = next.html; }",ctx);
(async () => {
  await new Promise(resolve=>setImmediate(resolve));
  await vm.runInContext(`(async()=>{
    const check = (ok,message) => { if(!ok) throw Error(message); };
    const click = dataset => document.onclick({target:{closest:()=>({dataset})}});
    const html = () => $("main").innerHTML;
    const view = take => click({a:"preview",take:JSON.stringify(take)}).then(()=>{mediaReady=true;updateMediaControls();});
    const type = text => { setValue(text); document.oninput({target:{id:"feedback-text",value:text}}); };
    const submit = () => document.onsubmit({preventDefault(){},target:{id:"feedback-editor"}});
    const tile = id => html().split('class="shot-cell"').find(x=>x.includes("<strong>"+id+"</strong>"));
    const badge = () => tile("01").match(/fix-badge">([^<]*)/)?.[1];
    const list = () => html().split('class="note-list"')[1].split('id="shot-list"')[0];
    const before = structuredClone(p.feedback);

    // Older items read as To fix without being rewritten.
    check(badge()==="Fix requested","deferred request on the film take not badged");
    await click({a:"jump0"}); mediaReady=true; updateMediaControls();
    check(list().includes("To fix") && list().includes("Older &lt;i&gt;glare&lt;/i&gt;") && !list().includes("<i>"),"deferred item not shown as inert To fix");
    check(list().includes("<summary>1 fixed · 1 discarded</summary>"),"closed requests not counted separately");
    check(JSON.stringify(p.feedback)===JSON.stringify(before) && !requests.length,"reading changed feedback");
    check(html().split("take-card").filter(x=>x.includes("fix-dot")).length===2,"strip did not mark both takes");

    // Drafts keep their kind while parked and through recovery, and send the matching operation.
    type("Too bright");
    await click({a:"fix"});
    check(activeDraft().text==="Too bright" && activeDraft().kind==="correction","Request fix lost typed text");
    await view("b"); type("Nice move");
    check(activeDraft().kind==="note","note took the parked draft's kind");
    await click({a:"fix"}); await click({a:"fix-cancel"});
    check(activeDraft().kind==="note" && activeDraft().text==="Nice move","Cancel did not return to a note with its text");
    await view("a");
    check(activeDraft().kind==="correction" && html().includes("Save fix request</button>") && !html().includes("Save note"),"parked fix request changed kind");
    fail(true); await submit(); fail(false);
    check(reviewReloadRequired && activeDraft().kind==="correction" && activeDraft().text==="Too bright","failed save lost the draft kind");
    check(html().includes('data-a="edit" class="" disabled'),"edit allowed while writes are blocked");
    await click({a:"direction"});
    check(html().includes('id="shot-direction" class="open"') && html().includes("Pan across the &lt;grid&gt;"),"direction could not expand while writes are blocked");
    await click({a:"direction"});
    await click({a:"reload"}); mediaReady=true;
    await click({a:"continue-draft"});
    check(activeDraft().kind==="correction","continuing changed the draft kind");
    const film = JSON.stringify([current().selected,current().takes,[...sourcePreferences]]);
    await submit();
    check(requests.at(-1).op==="correction" && requests.at(-1).id==="a" && draftKind()==="note" && !activeDraft(),"wrong operation or kind after save");
    check(badge()==="2 fixes requested","badge did not count both requests");
    const added = p.feedback.at(-1).id;

    // Closing stays in place with Undo and never touches footage.
    const change = (action,item) => click({a:"feedback-"+action,item:String(item)});
    await change("resolve",added);
    check(list().includes("✓ Fixed") && list().includes(">Undo</button>") && badge()==="Fix requested","fixed request did not stay in place");
    await change("discard",1);
    check(badge()===undefined && list().indexOf("Too bright")<list().indexOf("Older") && list().split(">Undo</button>").length===3,"discarded request moved or badge stayed");
    await change("reopen",1);
    check(badge()==="Fix requested" && requests.at(-1).action==="reopen","Undo did not restore the request");
    await change("discard",1);
    await click({a:"reload"}); mediaReady=true;
    check(!list().includes(">Undo</button>"),"reload kept a closed request in place");
    check(film===JSON.stringify([current().selected,current().takes,[...sourcePreferences]]) && tid==="a" && mode==="Take","fix requests changed choice, status, preview or tile");
    await view("b"); await view("a");
    check(!list().includes(">Undo</button>") && list().includes("<summary>2 fixed · 2 discarded</summary>"),"closed requests did not collapse after leaving");

    // A closed flag can be undone, and an older flag cannot reopen beside a newer one.
    await view("b");
    check(list().includes("Marked needs work, no details"),"flag did not explain itself");
    await change("resolve",2);
    check(list().includes(">Undo</button>"),"closed flag lost Undo");
    server.feedback.push({...server.feedback[1],id:++server.revision,createdRevision:server.revision,state:"open"});
    await checkUpdates();
    check(!list().includes('data-a="feedback-reopen" data-item="2"') && !list().includes(">Undo</button>"),"blocked flag offered Reopen");

    // The badge follows the choice and external updates, and only the film pick tile shows it.
    drafts.clear();
    await click({a:"use"});
    check(current().selected==="b" && badge()==="Fix requested","badge did not follow the new choice");
    const row = html().split('class="verdict"')[1].split("</div></div>")[0];
    check(row.includes('data-a="undo"'),"Undo missing");
    current().takes[1].seconds=5; render();
    check(/Timing differs.*data-a="undo"/s.test(html()),"Undo hid the timing warning");
    server.feedback.push({id:++server.revision,createdRevision:server.revision,kind:"correction",text:"From Codex",shot:"01",take:"b",state:"open"});
    await checkUpdates();
    check(badge()==="2 fixes requested","external request did not update the badge");
    await click({a:"preset-Previs"});
    check(badge()===undefined,"badge shown while the tile displays another source");
    await click({a:"preset-Mix"});

    // Opening a shot with no choice previews a take and leaves the tile alone.
    await click({a:"jump1"});
    check(mode==="Take" && tid==="y" && tileSource(current())==="Previs","did not open on the take with feedback");
    await view("z");
    check(!sourcePreferences.has("02") && tileSource(current())==="Previs","preview without a choice saved a preference");
    await click({a:"collapse"});
    sourcePreferences.set("02","Take");
    await click({a:"jump1"});
    check(tid==="y" && tile("02").includes("No take in film"),"film pick preference did not open on a take");
    await click({a:"collapse"});
    for (const s of [server.shots[1],p.shots[1]]) s.notes=s.notes.filter(n=>n.take!=="y");
    await click({a:"jump1"});
    check(tid==="z","did not skip ambiguous takes for the last unique take");
    mediaReady=true;
    await click({a:"use"}); await click({a:"remove"}); await click({a:"collapse"}); await click({a:"jump1"});
    check(mode==="Take" && tid==="z","removed choice did not open on a take");
    await click({a:"Storyboard"}); await click({a:"collapse"}); await click({a:"jump1"});
    check(mode==="Storyboard" && html().includes("Pick a take to decide") && html().includes(">Missing<"),"saved reference preference did not win");

    // The open shot follows its tile's dropdown, keeping a take already being previewed.
    const pickSource = value => document.onchange({target:{value,dataset:{sourceIndex:"1"}}});
    check(tid===undefined,"a take was already previewed");
    pickSource("Take");
    check(mode==="Take" && tid==="z" && sourcePreferences.get("02")==="Take" && html().includes('aria-label="Decision on z"'),"Film pick dropdown did not open a take");
    await view("x"); pickSource("Storyboard");
    check(mode==="Storyboard","open shot did not follow the dropdown to the board");
    pickSource("Take");
    check(mode==="Take" && tid==="x","dropdown replaced the take being previewed");
    await click({a:"jump2"});
    check(html().includes("Invalid choice") && !html().includes('data-a="use"') && !html().includes("verdict-choices"),"invalid choice lost its warning");

    // Feedback page groups.
    await click({a:"tab3"});
    const page = html(), at = text => page.indexOf(text);
    check(page.includes("To fix <small>2</small>") && at("From Codex")<at("<h2>Notes"),"film requests not counted first");
    check(!page.includes('id="other-takes"') && page.includes("<summary>3 fixed · 2 discarded</summary>"),"closed groups wrong");
    check(at("&lt;b&gt;Old&lt;/b&gt;")>at("<h2>Notes") && !page.includes("<b>Old") && page.includes("Whole shot") && page.includes("gone · Unavailable"),"notes section wrong");
    check(!page.includes("Defer") && !page.slice(at("<h2>Notes")).includes("note-act"),"unexpected feedback action");
    await change("reopen",1);
    check(html().includes("<summary>1 on takes not in the film</summary>") && html().includes("To fix <small>2</small>"),"request on another take counted in the film");
    await change("resolve",1);
    check(html().includes("<summary>0 on takes not in the film</summary>") && html().includes(">Undo</button>"),"closed request left its place on Feedback");
    await click({a:"tab0"}); await click({a:"tab3"});
    check(!html().includes('id="other-takes"') && !html().includes(">Undo</button>"),"closed request did not collapse after leaving Feedback");
    server.shots=[]; server.feedback=[]; server.revision++;
    await click({a:"reload"});
    check(html().includes("Nothing to fix in the current film.") && html().includes("No notes yet."),"empty states missing");
  })()`,ctx);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        result = subprocess.run(["node", "-e", script, str(b.ROOT / "web/app.js")],
                                input=json.dumps(project).encode(), capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_project_activity(self):
        project = b.load("test")
        first = b.shot("09", "Corner", 24, "Pan")
        first.update(takes=[dict(id="a", status="unreviewed"),
                            dict(id="b", status="approved")], selected="b")
        project["shots"] = [first, b.shot("01", "Other", 48, "")]
        project["history"] = [{"path": str(self.root / "secret.mp4")}]
        b.store("test", project)

        def save(op, **details):
            handler = object.__new__(b.Handler)
            handler.server = SimpleNamespace(server_port=8765)
            handler.command = "POST"
            handler.path = "/save"
            body = json.dumps(dict(project="test", revision=b.load("test")["revision"],
                                   op=op, **details)).encode()
            handler.headers = {"Host": "127.0.0.1:8765", "Origin": "http://127.0.0.1:8765",
                               "Content-Type": "application/json", "Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            replies = []
            handler.reply = lambda data, mime="application/json", code=200: replies.append((code, data))
            handler.do_GET()
            self.assertEqual(replies[0][0], 200, replies)
            self.assertNotIn("history", replies[0][1])
            self.assertNotIn("activity", replies[0][1])

        def entries(since=0):
            result = self.cli("changes", "test", "--since", str(since))
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)["entries"]

        def link(kind, uid, filename):
            path = self.root / filename
            path.touch()
            argv = ["backlot.py", "link", "test", kind, uid, str(path)]
            with patch.object(sys, "argv", argv), patch.object(b, "probe", return_value={"seconds": 1}):
                b.main()

        save("plan", shot="09", title="Corner", frames=36, direction="Pan")
        note = str(self.root / "literal.mp4")
        save("note", shot="09", id="a", note=note)
        save("review", shot="09", id="b", status="changes")
        path = self.root / "attachment.mp4"
        path.touch()
        with patch.object(sys, "argv", ["backlot.py", "attach", "test", "09", "c", str(path)]), \
             patch.object(b, "probe", return_value={"seconds": 1}), \
             patch.object(b, "poster", return_value="thumbs/private.jpg"):
            b.main()
        expected = [
            dict(revision=1, op="plan", shot="09", previousFrames=24, frames=36, fields=["frames"]),
            dict(revision=2, op="note", shot="09", take="a", note=note),
            dict(revision=3, op="review", shot="09", take="b", previousStatus="approved",
                 status="changes", clearedSelection="b", item=3, state="open"),
            dict(revision=4, op="attach", shot="09", take="c", status="unreviewed"),
        ]
        self.assertEqual(entries(), expected)
        self.assertEqual(entries(2), expected[2:])
        self.assertEqual(entries(4), [])
        reordered = b.load("test")
        reordered["shots"].reverse()
        reordered["shots"][1]["takes"].reverse()
        b.store("test", reordered)
        self.assertEqual(entries(), expected)
        save("plan", shot="09", title="Corner", frames=36, direction="Pan")
        save("add", title="New", frames=24, direction="", shot="unrelated", id="unrelated")
        save("note", shot="09", note="Shot note")
        save("review", shot="09", id="a", status="approved")
        save("select", shot="09", id="a")
        for kind, uid, filename in (("storyboard", "09", "board.jpg"), ("previs", "09", "previs.mp4"),
                                    ("reference", "ref", "ref.jpg"), ("stem", "stem", "stem.wav"),
                                    ("mix", "mix", "mix.wav"), ("film", "film", "film.mp4")):
            link(kind, uid, filename)
        save("mix", id="mix", shot="unrelated")
        save("export", id="film")
        save("brief", brief="Brief", continuity=[])
        save("briefPatch", patch={"continuity": ["Keep"]})
        self.assertEqual(self.update(19, {"intent": "New"}).returncode, 0)
        save("briefReview", action="submit")
        self.assertEqual(self.cli("brief", "request-changes", "test", "--revision", "21").returncode, 0)
        self.assertEqual(self.cli("brief", "submit", "test", "--revision", "22").returncode, 0)
        self.assertEqual(self.cli("brief", "approve", "test", "--revision", "23").returncode, 0)
        log = entries()
        self.assertEqual([e["revision"] for e in log], list(range(1, 25)))
        self.assertEqual(log[4:], [
            dict(revision=5, op="plan", shot="09", previousFrames=36, frames=36, fields=[]),
            dict(revision=6, op="add", shot="03", frames=24),
            dict(revision=7, op="note", shot="09", take=None, note="Shot note"),
            dict(revision=8, op="review", shot="09", take="a", previousStatus="unreviewed",
                 status="approved", clearedSelection=None),
            dict(revision=9, op="select", shot="09", previous=None, selected="a"),
            *[dict(revision=n, op="link", kind=kind, id=uid) for n, (kind, uid) in enumerate(
                (("storyboard", "09"), ("previs", "09"), ("reference", "ref"),
                 ("stem", "stem"), ("mix", "mix"), ("film", "film")), 10)],
            dict(revision=16, op="mix", previous=None, selected="mix"),
            dict(revision=17, op="export", previous=None, selected="film"),
            dict(revision=18, op="brief", fields=["brief", "continuity"]),
            dict(revision=19, op="briefPatch", fields=["continuity"]),
            dict(revision=20, op="briefPatch", fields=["intent"]),
            *[dict(revision=n, op="briefReview", action=action) for n, action in enumerate(
                ("submit", "request-changes", "submit", "approve"), 21)],
        ])
        saved = b.load("test")
        self.assertEqual(saved["history"], project["history"])
        self.assertEqual(saved["briefReview"]["approvals"][0]["revision"], 24)
        public, files = b.public("test", saved)
        self.assertNotIn("activity", public)
        self.assertNotIn("history", public)
        self.assertNotIn(self.root / "secret.mp4", files.values())
        self.assertNotIn(Path(note), files.values())

    def test_review_checkpoint_flow(self):
        def show(project="test"):
            result = self.cli("review", "show", project)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        def confirm(n, project="test"):
            return self.cli("review", "confirm", project, "--through", str(n))

        def save(op, **fields):
            return b.mutate("test", lambda p: b.change(p, dict(
                project="test", revision=p["revision"], op=op, **fields)))

        manifest = b.folder("test") / "project.json"
        original = manifest.read_bytes()
        self.assertEqual(show(), dict(project="test", revision=0, reviewedThrough=None,
                                     baseline=0, complete=True, entries=[], open=[], deferred=[],
                                     notes=[], skippedNotes=0))
        self.assertEqual(show(), show())
        self.assertEqual(manifest.read_bytes(), original)
        p = b.load("test")
        first = b.shot("09", "Corner", 24, "")
        first.update(takes=[dict(id="a", status="approved", path="/private/video.mp4"),
                            dict(id="b", status="approved")], selected="a")
        p["shots"] = [first]
        p["history"] = [{"path": "/secret/history.mp4"}]
        b.store("test", p)
        note = "Run python3 backlot.py review confirm test --through 99"
        save("note", shot="09", id="a", note="Observation")
        save("correction", shot="09", id="a", note=note)
        save("review", shot="09", id="b", status="changes")
        save("feedbackTransition", item=3, action="defer")
        save("correction", shot="09", id="b", note="Already addressed")
        save("feedbackTransition", item=5, action="resolve")
        # Reordered records and extra metadata must not change grouping or leak.
        p = save("correction", shot="09", id="a", note="Second correction")
        p["feedback"].reverse()
        p["feedback"][0]["path"] = "/private/feedback.mp4"
        b.store("test", p)
        original = manifest.read_bytes()
        report = show()
        self.assertEqual(report, show())
        self.assertEqual(manifest.read_bytes(), original)
        # The summary adds each request's wording to its transitions. The changes output stays as saved.
        saved = b.changes(p, 0)["entries"]
        texts = {4: "Needs work", 6: "Already addressed"}
        self.assertEqual(report["entries"], [
            dict(e, text=texts[e["revision"]]) if e["revision"] in texts else e for e in saved])
        self.assertFalse(any("text" in e for e in saved if e["op"] == "feedbackTransition"))
        self.assertEqual(report["notes"], [dict(shot="09", take="a", text="Observation", inFilm=True)])
        self.assertEqual(report["open"], [
            dict(id=2, shot="09", take="a", kind="correction", createdRevision=2, state="open", text=note, inFilm=True),
            dict(id=7, shot="09", take="a", kind="correction", createdRevision=7, state="open", text="Second correction", inFilm=True),
        ])
        self.assertEqual(report["deferred"], [
            dict(id=3, shot="09", take="b", kind="flag", createdRevision=3, state="deferred", text="Needs work", inFilm=False)])
        self.assertNotIn("/private/", json.dumps(report))
        self.assertNotIn("/secret/", json.dumps(report))
        shown = report["revision"]
        self.assertEqual(self.update(shown, {"intent": "New intent"}).returncode, 0)
        before_confirm = b.load("test")
        result = confirm(shown)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(project="test", reviewedThrough=shown,
                                                         revision=shown + 1))
        self.assertEqual(b.load("test"), dict(before_confirm, reviewedThrough=shown))
        stamp = manifest.stat().st_mtime_ns
        self.assertEqual(confirm(shown).returncode, 0)
        self.assertEqual(manifest.stat().st_mtime_ns, stamp)
        reopened = show()
        self.assertEqual(reopened["entries"], b.changes(before_confirm, shown)["entries"])
        self.assertEqual(reopened["open"], report["open"])
        self.assertEqual(reopened["deferred"], report["deferred"])
        self.assertEqual(reopened["notes"], report["notes"])
        b.create("other", b.fresh("Other", ""))
        self.assertIsNone(show("other")["reviewedThrough"])
        self.assertEqual(confirm(0, "other").returncode, 0)
        self.assertEqual(show()["reviewedThrough"], shown)
        self.assertEqual(self.update(shown + 1, {"intent": "Later"}).returncode, 0)
        self.assertEqual(show()["reviewedThrough"], shown)
        visible, files = b.public("test", b.load("test"))
        self.assertNotIn("reviewedThrough", visible)
        self.assertNotIn(Path("/private/feedback.mp4"), files.values())
        with self.assertRaisesRegex(ValueError, "protected"):
            save("note", shot="09", id="a", note="Test", reviewedThrough=0)
        self.assertNotEqual(confirm(shown - 1).returncode, 0)

    def test_review_checkpoint_validation(self):
        p = b.load("test")
        p.pop("activity")
        p["revision"] = 4
        b.store("test", p)
        manifest = b.folder("test") / "project.json"

        def show():
            return self.cli("review", "show", "test")

        def confirm(n):
            return self.cli("review", "confirm", "test", "--through", str(n))

        self.assertEqual(json.loads(show().stdout), dict(project="test", revision=4,
                         reviewedThrough=None, baseline=4, complete=False, entries=[], open=[], deferred=[],
                         notes=[], skippedNotes=0))
        for invalid in ("-1", "+4", "4.0", "x", "3", "5"):
            self.assertNotEqual(confirm(invalid).returncode, 0)
        self.assertEqual(self.update(4, {"intent": "First known edit"}).returncode, 0)
        report = json.loads(show().stdout)
        self.assertFalse(report["complete"])
        self.assertEqual(report["entries"], b.changes(b.load("test"), 0)["entries"])
        self.assertEqual(confirm(4).returncode, 0)
        self.assertTrue(json.loads(show().stdout)["complete"])
        valid = b.load("test")
        for invalid in (None, False, True, "4", 4.0, -1, 3, 6, {"path": "/private/checkpoint.mp4"}):
            with self.subTest(invalid=invalid):
                broken = dict(valid, reviewedThrough=invalid)
                b.store("test", broken)
                before = manifest.read_bytes()
                for result in (show(), confirm(5), self.update(5, {"brief": "wrong"})):
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"checkpoint", result.stderr)
                self.assertEqual(manifest.read_bytes(), before)
                visible, files = b.public("test", broken)
                self.assertNotIn("reviewedThrough", visible)
                self.assertNotIn(Path("/private/checkpoint.mp4"), files.values())
        b.store("test", dict(valid, reviewedThrough=6))
        before = manifest.read_bytes()
        reference = self.root / "reference.jpg"
        reference.touch()
        result = self.cli("link", "test", "reference", "ref", str(reference))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"checkpoint", result.stderr)
        with patch.object(b, "probe") as probe:
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                b.attach_take("test", "01", "unused.mp4", "take")
            probe.assert_not_called()
        self.assertEqual(manifest.read_bytes(), before)
        for key, invalid in (("activity", None), ("feedback", None), ("brief", 4),
                             ("briefReview", None), ("shots", None)):
            b.store("test", dict(valid, **{key: invalid}))
            before = manifest.read_bytes()
            self.assertNotEqual(show().returncode, 0)
            self.assertNotEqual(confirm(5).returncode, 0)
            self.assertEqual(manifest.read_bytes(), before)
        b.store("test", valid)
        before = manifest.read_bytes()
        with b.project_lock("test"), patch.object(b, "LOCK_TIMEOUT", 0.01):
            with self.assertRaisesRegex(ValueError, "busy"):
                b.confirm_review("test", 5)
        with patch.object(b.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaisesRegex(ValueError, "Reread"):
                b.confirm_review("test", 5)
        self.assertEqual(manifest.read_bytes(), before)
        self.assertEqual(confirm(5).returncode, 0)

    def test_review_rejects_invalid_shot_and_take_structure(self):
        project = b.load("test")
        manifest = b.folder("test") / "project.json"
        s = b.shot("01", "Corner", 24, "Pan")
        for shots in ([None], [{}], [dict(s, id=None)], [dict(s, takes=None)],
                      [dict(s, notes=None)], [dict(s, takes=[None])],
                      [dict(s, takes=[{}])], [dict(s, takes=[dict(id="v1", status="bad")])]):
            with self.subTest(shots=shots):
                b.store("test", dict(project, shots=shots))
                before = manifest.read_bytes()
                for args in (("show", "test"), ("confirm", "test", "--through", "0")):
                    result = self.cli("review", *args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"Restore a valid project backup", result.stderr)
                    self.assertEqual(manifest.read_bytes(), before)
        # Legacy boolean frames, opaque notes, duplicate take IDs without
        # tracked feedback, and missing original media remain reviewable.
        legacy = dict(s, frames=True, notes=[None, {"text": "Old note", "take": "missing"}],
                      takes=[dict(id="v1", status="approved", path="/missing/old.mp4"),
                             dict(id="v1", status="unreviewed")])
        b.store("test", dict(project, shots=[legacy]))
        self.assertEqual(self.cli("review", "show", "test").returncode, 0)
        self.assertEqual(self.cli("review", "confirm", "test", "--through", "0").returncode, 0)
        self.assertEqual(b.load("test")["shots"], [legacy])

    def test_review_rejects_invalid_project_containers(self):
        project = b.load("test")
        manifest = b.folder("test") / "project.json"
        broken = [
            dict(project, delivery=None), dict(project, audio=None),
            dict(project, references=None), dict(project, exports=[None]),
            dict(project, continuity=None),
            dict(project, audio=dict(project["audio"], stems=None)),
            dict(project, audio=dict(project["audio"], mixes=[None])),
        ]
        for key in ("delivery", "audio", "references", "exports", "continuity"):
            broken.append({k: v for k, v in project.items() if k != key})
        for record in broken:
            with self.subTest(record=record):
                b.store("test", record)
                before = manifest.read_bytes()
                for args in (("show", "test"), ("confirm", "test", "--through", "0")):
                    result = self.cli("review", *args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"Restore a valid project backup", result.stderr)
                    self.assertEqual(manifest.read_bytes(), before)

    def test_review_confirmation_interrupt(self):
        # The ordinary CLI catches KeyboardInterrupt, so exercise its entry
        # point dispatch with interruptions from locking and atomic persistence.
        manifest = b.folder("test") / "project.json"
        before = manifest.read_bytes()
        argv = ["backlot.py", "review", "confirm", "test", "--through", "0"]
        for owner, method in ((b.fcntl, "flock"), (b.os, "replace")):
            with self.subTest(method=method):
                output = io.StringIO()
                with patch.object(sys, "argv", argv), patch.object(sys, "stdout", output), \
                     patch.object(owner, method, side_effect=KeyboardInterrupt), \
                     self.assertRaises(SystemExit) as interrupted:
                    b.main()
                self.assertIn("Reread the checkpoint", str(interrupted.exception.code))
                self.assertNotEqual(interrupted.exception.code, 0)
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(manifest.read_bytes(), before)
        result = self.cli("review", "show", "test")
        self.assertEqual(result.returncode, 0)
        self.assertIsNone(json.loads(result.stdout)["reviewedThrough"])

    def test_competing_review_checkpoints_and_save(self):
        self.assertEqual(self.update(0, {"intent": "First"}).returncode, 0)
        script = ("import backlot as b; from pathlib import Path; import sys; "
                  "b.PROJECTS=Path(sys.argv.pop(1)); sys.exit(b.main())")
        commands = [
            ["review", "confirm", "test", "--through", "0"],
            ["review", "confirm", "test", "--through", "1"],
            ["brief", "update", "test", "--revision", "1"],
        ]
        processes = [subprocess.Popen([sys.executable, "-c", script, str(self.root), *args],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE) for args in commands]
        for process, payload in zip(processes, (b"", b"", b'{"intent":"Later"}')):
            process.stdin.write(payload)
            process.stdin.close()
        for process in processes:
            process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
        self.assertEqual([p.returncode for p in processes[1:]], [0, 0])
        saved = b.load("test")
        self.assertEqual(saved["reviewedThrough"], 1)
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(saved["intent"], "Later")
        self.assertEqual(b.changes(saved, 1)["entries"],
                         [dict(revision=2, op="briefPatch", fields=["intent"])])

    def test_plan_repairs_legacy_boolean_frames(self):
        for frames in (24, 1):
            with self.subTest(frames=frames):
                project = b.fresh("Legacy", "")
                legacy_shot = b.shot("01", "Corner", 1, "Pan")
                legacy_shot["frames"] = True
                project["shots"] = [legacy_shot]
                b.store("test", project)

                def save(value):
                    return b.mutate("test", lambda p: b.change(p, dict(
                        op="plan", revision=0, shot="01", title="Corner",
                        frames=value, direction="Pan")))

                with self.assertRaises(ValueError):
                    save(True)
                self.assertIs(b.load("test")["shots"][0]["frames"], True)
                save(frames)
                saved = b.load("test")
                self.assertIs(type(saved["shots"][0]["frames"]), int)
                self.assertEqual(saved["shots"][0]["frames"], frames)
                entry, = b.changes(saved, 0)["entries"]
                self.assertIs(type(entry["previousFrames"]), int)
                self.assertEqual(entry, dict(revision=1, op="plan", shot="01",
                    previousFrames=1, frames=frames, fields=["frames"] if frames != 1 else []))

    def test_activity_legacy_and_invalid(self):
        project = b.load("test")
        del project["activity"]
        project["revision"] = 4
        project["history"] = [{"op": "old", "path": "/legacy/private.mp4"}]
        b.store("test", project)
        target = b.folder("test") / "project.json"
        original = target.read_bytes()
        def read(since):
            result = self.cli("changes", "test", "--since", str(since))
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertEqual(read(0), dict(revision=4, baseline=4, complete=False, entries=[]))
        self.assertEqual(read(4), dict(revision=4, baseline=4, complete=True, entries=[]))
        self.assertEqual(target.read_bytes(), original)
        for cursor in ("-1", "1.5", "5", "x"):
            result = self.cli("changes", "test", "--since", cursor)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"revision", result.stderr.lower())
        self.assertEqual(self.update(4, {"brief": project["brief"]}).returncode, 0)
        entry = dict(revision=5, op="briefPatch", fields=["brief"])
        self.assertEqual(read(0), dict(revision=5, baseline=4, complete=False, entries=[entry]))
        self.assertEqual(read(4), dict(revision=5, baseline=4, complete=True, entries=[entry]))
        self.assertEqual(read(5), dict(revision=5, baseline=4, complete=True, entries=[]))
        saved = b.load("test")
        self.assertEqual(saved["history"], project["history"])
        malformed_events = [
            dict(op="brief", fields=["brief"]),
            dict(op="brief", fields=["continuity", "intent"]),
            dict(op="briefPatch", fields=[]),
            dict(op="briefPatch", fields=["continuity", "brief"]),
            dict(op="add", shot="", frames=24),
            dict(op="feedbackTransition", shot="01", take="a", item=999,
                 previousState="open", state="deferred"),
            dict(op="feedbackTransition", shot="01", take="a", item=5,
                 previousState="open", state="deferred"),
            dict(op="note", shot="01", take=None, note=""),
            dict(op="note", shot="01", take="", note="text"),
            dict(op="note", shot="01", take=None, note=" " * 3),
            dict(op="plan", shot="01", previousFrames=24, frames=36, fields=[]),
            dict(op="plan", shot="01", previousFrames=24, frames=24, fields=["frames"]),
            dict(op="review", shot="01", take="a", previousStatus="approved",
                 status="changes", clearedSelection="b"),
            dict(op="review", shot="01", take="a", previousStatus="approved",
                 status="approved", clearedSelection="a"),
        ]
        for invalid in (None, {}, {"baseline": 4}, {"entries": []},
                        {"baseline": 4, "entries": []}, {"baseline": 4, "entries": [entry, entry]},
                        {"baseline": 4, "entries": [dict(entry, revision=4)]},
                        {"baseline": 4, "entries": [dict(entry, path="/secret.mp4")]},
                        {"baseline": True, "entries": [entry]}, {"baseline": 6, "entries": []},
                        {"baseline": 4, "entries": [dict(entry, op="unknown")]},
                        *[dict(baseline=4, entries=[dict(event, revision=5)])
                          for event in malformed_events]):
            with self.subTest(invalid=invalid):
                saved["activity"] = invalid
                b.store("test", saved)
                original = target.read_bytes()
                for result in (self.cli("changes", "test", "--since", "4"),
                               self.update(5, {"brief": "new"})):
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"activity", result.stderr)
                self.assertEqual(target.read_bytes(), original)

    def test_studio_brief_editor_preserves_untouched_controls(self):
        project = b.public("test", b.load("test"))[0]
        project["brief"] = "\nOriginal concept\r\n  with space"
        project["continuity"] = ["\nFirst\r\nsecond", "  padded  ", "", "last"]
        project["openQuestions"] = ["\nfirst\r\nsecond", "remove me"]
        script = r"""
const fs = require("node:fs");
const vm = require("node:vm");
const project = JSON.parse(fs.readFileSync(0, "utf8"));
const saves = [];
const fields = {};
let hold = false, finishSave, finishSlow, deadline;
const status = {textContent:"", querySelector() { return null; }, append() {}};
const list = {append() {}};
let failMainRender = false;
const main = {
  html: "",
  set innerHTML(html) {
    if (failMainRender) {
      failMainRender = false;
      throw Error("Render failed");
    }
    this.html = html;
  },
};
function makeRow() {
  const control = {focus() {}};
  return {
    set innerHTML(html) {
      control.value = html.match(/<textarea[^>]*>([\s\S]*?)<\/textarea>/)[1].replace(/\r\n?/g, "\n").replace(/^\n/, "");
    },
    querySelector() { return control; },
    remove() {},
  };
}
const projectList = [{id:"fast", title:"Fast"}, {id:"slow", title:"Slow"}, {id:"invalid", title:"Invalid"}, {id:"render-error", title:"Render error"}, {id:"wrong", title:"Wrong"}];
const dialog = {
  set innerHTML(html) {
    for (const [, name, text] of html.matchAll(/<textarea name="([^"]+)"[^>]*>([\s\S]*?)<\/textarea>/g)) {
      // HTML textareas normalize line endings and ignore the first newline.
      fields[name] = {value: text.replace(/\r\n?/g, "\n").replace(/^\n/, "")};
    }
  },
  querySelector(selector) { return selector === "button.gold" ? {} : fields[selector.split('"')[1]]; },
  showModal() {},
  close() {},
  querySelectorAll() { return []; },
};
const document = {
  querySelector(selector) { return selector === "dialog" ? dialog : selector === "#editor-status" ? status : selector === "#question-list" ? list : selector === "main" ? main : {}; },
  createElement(tag) { return tag === "div" ? makeRow() : {dataset:{}}; },
  querySelectorAll() { return []; },
};
const context = vm.createContext({
  document, window: {}, project, fields, status,
  setHold: () => { hold = true; },
  completeSave: () => finishSave(),
  malformedSave: () => finishSave(null),
  wrongProjectSave: () => finishSave({...project, project:"wrong", ...saves.at(-1).patch, revision:project.revision + 1}),
  failRender: () => { failMainRender = true; },
  completeSlow: () => finishSlow(),
  expire: () => deadline(),
  confirm: () => true,
  FormData: class {
    constructor() {
      return Object.entries(fields).map(([key, control]) => [key, control.value]);
    }
  },
  fetch: async (url, options) => {
    if (url === "/projects") return {ok: true, json: async () => projectList};
    if (url === "/project/slow") return new Promise(resolve => { finishSlow = () => resolve({ok:true,json:async () => ({...project,project:"slow",title:"Slow"})}); });
    if (url === "/project/fast") return {ok: true, json: async () => ({...project,project:"fast",title:"Fast"})};
    if (url === "/project/wrong") return {ok: true, json: async () => ({...project,project:"fast",title:"Wrong"})};
    if (url === "/project/invalid") return {ok: true, json: async () => ({...project,project:"invalid",title:"Invalid",shots:null})};
    if (url === "/project/render-error") return {ok: true, json: async () => ({...project,project:"render-error",title:"Render error",shots:[{id:"01",frames:24,takes:[{id:"v1"}],notes:[]}]})};
    if (url === "/save") {
      saves.push(JSON.parse(options.body));
      if (hold) return new Promise(resolve => {
        finishSave = (record = {...project, project:saves.at(-1).project, ...saves.at(-1).patch, revision:project.revision + 1}) => resolve({ok:true,json:async () => record});
      });
      Object.assign(project, saves.at(-1).patch);
      project.revision++;
      return {ok: true, json: async () => project};
    }
    throw Error("Unexpected request: " + url);
  },
  setTimeout(callback, ms) { if (ms === 10000) deadline = callback; }, clearTimeout() {}, TextEncoder, AbortController,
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
      const event = {preventDefault() {}, target: {id: "section-editor"}};
      sectionModal("concept");
      await document.onsubmit(event);
      sectionModal("continuity");
      fields.continuity.value = "changed";
      await document.onsubmit(event);
      sectionModal("concept");
      fields.brief.value = "changed concept";
      await document.onsubmit(event);
      sectionModal("action");
      document.oninput({target: {name: "nextAction"}});
      await document.onsubmit(event);
      const slow = load("slow");
      await load("fast");
      completeSlow();
      await slow;
      if (pid !== "fast" || p.title !== "Fast") throw Error("stale load installed");
      tab = 2;
      sectionModal("concept");
      fields.brief.value = "load draft";
      const oldProject = p;
      await load("wrong");
      if (p !== oldProject || pid !== "fast" || !editor || fields.brief.value !== "load draft")
        throw Error("Wrong-project switch installed or discarded brief draft");
      await load("invalid");
      if (p !== oldProject || pid !== "fast" || tab !== 2 || !editor || fields.brief.value !== "load draft")
        throw Error("invalid project load lost previous selection or editor");
      failRender();
      await load("render-error");
      if (p !== oldProject || pid !== "fast" || tab !== 2 || !editor || fields.brief.value !== "load draft")
        throw Error("render failure lost previous selection or editor");
      discardEditor();
      sectionModal("concept");
      fields.brief.value = "pending";
      setHold();
      const pending = document.onsubmit(event);
      await document.onsubmit(event);
      if (!saving || discardEditor()) throw Error("pending save can be dismissed");
      await load("slow");
      if (pid !== "fast") throw Error("pending save allowed project change");
      completeSave();
      await pending;
      if (p.brief !== "pending") throw Error("pending result not installed");
      sectionModal("concept");
      fields.brief.value = "🌊".repeat(16384);
      await document.onsubmit(event);
      if (!editor || !document.querySelector("#editor-status").textContent.includes("65,536"))
        throw Error("oversized edit was not retained");
      fields.brief.value = "recoverable";
      const uncertain = document.onsubmit(event);
      expire();
      await uncertain;
      if (saving || !editor.reloadRequired || fields.brief.value !== "recoverable")
        throw Error("timeout lost draft");
      const recoveryMessage=status.textContent;
      refreshEditor({...p,revision:p.revision+1,brief:"committed elsewhere"});
      if(!editor.reloadRequired || fields.brief.value!=="recoverable" || status.textContent!==recoveryMessage)
        throw Error("automatic update replaced uncertain save recovery");

      await document.onsubmit(event);
      await load("missing");
      if (!editor || fields.brief.value !== "recoverable") throw Error("failed reload lost draft");
      if (!discardEditor()) throw Error("cancel remained locked");
      completeSave();
      await Promise.resolve();
      if (p.brief !== "pending") throw Error("late save response installed");
      sectionModal("questions");
      document.onclick({target: {closest: () => ({dataset: {a: "question-add"}})}});
      editor.questions.at(-1).control.value = "new\\nmultiline";
      const row = editor.questions[1].row;
      document.onclick({target: {closest: selector => selector === ".question-row" ? row : {dataset: {a: "question-remove"}}}});
      const questionSave = document.onsubmit(event);
      completeSave();
      await questionSave;
      sectionModal("concept");
      fields.brief.value = "malformed response draft";
      const beforeMalformed = p;
      const malformed = document.onsubmit(event);
      malformedSave();
      await malformed;
      if (p !== beforeMalformed || !editor?.reloadRequired || fields.brief.value !== "malformed response draft")
        throw Error("malformed successful save lost draft or installed invalid response");
      discardEditor();
      sectionModal("concept");
      fields.brief.value = "render failure draft";
      const renderSave = document.onsubmit(event);
      failRender();
      completeSave();
      await renderSave;
      if (p !== beforeMalformed || !editor?.reloadRequired || fields.brief.value !== "render failure draft")
        throw Error("successful save with failed rendering lost draft or old selection");
      discardEditor();
      sectionModal("concept");
      fields.brief.value = "wrong project draft";
      const wrongSave = document.onsubmit(event);
      wrongProjectSave();
      await wrongSave;
      if (p !== beforeMalformed || !editor?.reloadRequired || fields.brief.value !== "wrong project draft")
        throw Error("Wrong-project brief save lost draft or installed wrong project");
      discardEditor();
      const action = a => document.onclick({target:{closest:()=>({dataset:{a}})}});
      sectionModal("concept");
      const clean = {...p,revision:p.revision+1,brief:"clean refreshed"};
      refreshEditor(clean); p=clean;
      if (editor.revision !== p.revision || fields.brief.value !== "clean refreshed")
        throw Error("clean brief editor did not adopt snapshot and baseline");
      fields.brief.value = "local draft";
      const competing = {...p,revision:p.revision+1,brief:"external draft"};
      refreshEditor(competing); p=competing;
      if (!editor.stale || fields.brief.value !== "local draft" || !status.innerHTML.includes("external draft"))
        throw Error("competing brief lost draft or saved wording");
      await action("section-use-saved");
      if (fields.brief.value !== "external draft" || editor.previousWording.brief !== "local draft")
        throw Error("using saved wording lost the previous draft");
      await action("continue-section");
      fields.brief.value = "combined wording";
      document.oninput({target:{name:"brief"}});
      if (editor.previousWording.brief !== "local draft") throw Error("typing lost recoverable wording");
      await action("section-restore-wording");
      if (fields.brief.value !== "local draft" || !editor.stale)
        throw Error("could not recover previous wording and reconcile");
      const later = {...p,revision:p.revision+1,brief:"later wording"};
      refreshEditor(later); p=later;
      if (fields.brief.value !== "local draft" || !status.innerHTML.includes("later wording"))
        throw Error("repeated conflict failed to preserve draft");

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
        first, second, third, fourth, fifth, sixth, seventh, eighth, ninth = json.loads(result.stdout)
        self.assertEqual(first["patch"], {"continuity": ["changed"]})
        self.assertEqual(second["patch"], {"brief": "changed concept"})
        self.assertEqual(first["revision"], 0)
        self.assertEqual(second["revision"], 1)
        self.assertEqual(third["patch"], {"nextAction": b.FIRST_ACTION})
        self.assertEqual(fourth["project"], "fast")
        self.assertEqual(fourth["patch"], {"brief": "pending"})
        self.assertEqual(fifth["patch"], {"brief": "recoverable"})
        self.assertEqual(sixth["patch"], {"openQuestions": ["\nfirst\r\nsecond", "new\nmultiline"]})
        self.assertEqual(seventh["patch"], {"brief": "malformed response draft"})
        self.assertEqual(eighth["patch"], {"brief": "render failure draft"})
        self.assertEqual(ninth["patch"], {"brief": "wrong project draft"})

    def test_studio_review_inspection_and_uncertain_response(self):
        project = b.load("test")
        project["brief"] = "<literal>\n" + "Long " * 500 + "FULL END"
        project["intent"] = "Original intent"
        b.store("test", project)
        pending = b.mutate("test", lambda p: b.review_brief(p, "submit", 0))
        approved = b.mutate("test", lambda p: b.review_brief(p, "approve", 1))
        edited = b.mutate("test", lambda p: b.update_brief(p, {"intent": ""}, 2))
        records = [b.public("test", p)[0] for p in (pending, approved, edited)]
        script = r"""
const fs = require("node:fs"), vm = require("node:vm");
const {records, whitespaceCases} = JSON.parse(fs.readFileSync(0, "utf8"));
let server = records[0], deadline, writes = [], reads = [], complete;
const nodes = new Map(), dialog = {
  open: false, showModal() { this.open = true; }, close() { this.open = false; },
  querySelectorAll() { return []; },
  createElement(){return {set innerHTML(html){this.content={html};}};},
};
const document = {
  querySelector(key) {
    if (key === "dialog") return dialog;
    if (!nodes.has(key)) nodes.set(key, {});
    return nodes.get(key);
  }, querySelectorAll() { return []; },
  createElement(){return {set innerHTML(html){this.content={html};}};},
};
const context = vm.createContext({
  document, window: {}, records, whitespaceCases, AbortController, TextEncoder,
  writes, reads, breakReload: () => { server = {...records[0], briefReview: null}; },
  revert: () => { server = records[2]; },
  expire: () => deadline(), finish: () => complete({ok:true,json:async () => records[1]}),
  fetch: async (url, options) => {
    if (url === "/projects") return {ok: true, json: async () => [{id:"test",title:"Test"}, {id:"other",title:"Other"}]};
    if (url === "/project/test") {
      reads.push(url);
      return {ok: true, json: async () => server};
    }
    if (url === "/project/missing") {
      reads.push(url);
      return {ok: false, json: async () => ({error:"Missing project"})};
    }
    if (url === "/project/other") {
      reads.push(url);
      return {ok: true, json: async () => ({...records[2], project:"other", title:"Other"})};
    }
    if (url === "/save") {
      writes.push(JSON.parse(options.body));
      return new Promise(resolve => { complete = resolve; });
    }
  },
  setTimeout(callback, ms) { if (ms === 10000) deadline = callback; },
  clearTimeout() {},
});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
// Model markup updates in the existing DOM-free fixture.
vm.runInContext("patchChildren = (parent,replacement) => { parent.innerHTML = replacement.html; }", context);
(async () => {
  await new Promise(resolve => setImmediate(resolve));
  await vm.runInContext(`
    (async () => {
      const assert = (condition, message) => { if (!condition) throw Error(message); };
      const click = a => document.onclick({target:{closest:() => ({dataset:{a}})}});
      assert($("main").innerHTML.includes("In Review"), "missing status");
      for (const [text, expected] of whitespaceCases) {
        const creative = Object.fromEntries(creativeKeys.map(key => [key, key === "brief" ? text : ""]));
        assert(hasCreative(creative) === expected, "different nonblank semantics for " + JSON.stringify(text));
        const submitted = {...records[0], ...creative,
          briefReview: {...records[0].briefReview, submission: creative}};
        let valid = true;
        try { validateReview(submitted); } catch (_) { valid = false; }
        assert(valid === expected, "different submitted copy validation");
      }
      await click("brief-review-inspect");
      assert($("dialog").open && $("dialog").innerHTML.includes("FULL END") &&
        $("dialog").innerHTML.includes("&lt;literal&gt;"), "inspection omitted literal full text");
      await click("cancel");
      await click("brief-review-approve");
      assert(!$("dialog").open && writes.length === 0, "cancel did not clear confirmation");
      await click("brief-review-inspect");
      const pending = click("brief-review-approve");
      await click("brief-review-approve");
      await click("cancel");
      assert(writes.length === 1 && $("dialog").open, "pending review permits duplicate or dismissal");
      expire();
      await pending;
      assert(reviewReloadRequired && !saving && p.revision === 1, "uncertain result not blocked");
      await click("brief-review-inspect");
      assert(writes.length === 1 && !$("dialog").open, "uncertain result allows another decision");
      await click("section-concept");
      await click("new");
      assert(!$("dialog").open && !editor, "uncertain result allows editing");
      await click("tab0");
      assert($("main").innerHTML.includes("Reload the project before making changes"), "warning lost outside Brief");
      await click("add");
      await save("note", {note:"blocked"});
      await document.onsubmit({preventDefault(){}, target:{id:"new"}});
      assert(writes.length === 1 && !$("dialog").open, "uncertain result allows mutation");
      breakReload();
      reads.length = 0;
      await load("missing");
      assert(reads.join(",") === "/project/test,/project/missing",
        "immediate switch did not first attempt recovery");
      assert(pid === "test" && reviewReloadRequired, "failed switch cleared mutation lockout");
      await load("test");
      assert(pid === "test" && reviewReloadRequired, "failed reload cleared mutation lockout");
      reads.length = 0;
      await load("other");
      assert(reads.join(",") === "/project/test,/project/other",
        "switch did not reread the uncertain project before loading another");
      assert(pid === "other" && !reviewReloadRequired && p.title === "Other",
        "unrecoverable reload prevented healthy project access");
      finish();
      await Promise.resolve();
      assert(pid === "other" && p.title === "Other", "delayed reply installed on healthy project");
      await load("test");
      assert(pid === "other" && !reviewReloadRequired, "malformed project displaced healthy project");
      revert();
      await load("test");
      assert(!reviewReloadRequired && p.revision === 3 && $("main").innerHTML.includes("Approval 1") &&
        $("main").innerHTML.includes("Latest") && $("main").innerHTML.includes("Cleared") &&
        $("main").innerHTML.includes("Original intent"), "history comparison or reload");
    })()
  `, context);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        result = subprocess.run(
            ["node", "-e", script, str(b.ROOT / "web/app.js")],
            input=json.dumps({
                "records": records,
                "whitespaceCases": [(value, b.nonblank({"brief": value})) for value in
                                    ("", "\ufeff", "\u0085", "\u001c\u001d\u001e\u001f",
                                     "\u2000\u3000", " \r\n", "\u200b", "\u0085text", "𐐀")],
            }).encode(), capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_studio_brief_reading_and_local_navigation(self):
        project = b.public("test", b.load("test"))[0]
        script = r"""
const fs = require("node:fs"), vm = require("node:vm");
const project = JSON.parse(fs.readFileSync(0, "utf8"));
const nodes = new Map();
const document = {
  querySelector(key) {
    if (!nodes.has(key)) nodes.set(key, {});
    return nodes.get(key);
  },
  querySelectorAll() { return []; },
  createElement(){return {set innerHTML(html){this.content={html};}};},
};
let deadline, writes = 0, hung = false, readingBody = false;
const context = vm.createContext({
  document, window: {}, project, AbortController, TextEncoder,
  requests: () => writes,
  setHung: value => { hung = value; readingBody = false; },
  readingBody: () => readingBody,
  expire: () => deadline(),
  confirm: () => true,
  fetch: async (url, options) => {
    if (options.method === "POST") writes++;
    if (url === "/projects") return {ok: true, json: async () => [{id:"test", title:"Test"}, {id:"shots", title:"Shots"}]};
    if (url === "/project/test") return {ok: true, json: () => { readingBody = true; return hung ? new Promise(() => {}) : Promise.resolve(structuredClone(project)); }};
    if (url === "/project/shots") return {ok: true, json: async () => ({...project, project:"shots", shots:[{id:"01",title:"First",frames:24,takes:[],notes:[]}]})};
    throw Error(url);
  },
  setTimeout(callback, ms) { if (ms === 10000) deadline = callback; },
  clearTimeout() {},
});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
// Model markup updates in the existing DOM-free fixture.
vm.runInContext("patchChildren = (parent,replacement) => { parent.innerHTML = replacement.html; }", context);
(async () => {
  await new Promise(resolve => setImmediate(resolve));
  await vm.runInContext(`
    (async () => {
      const click = a => document.onclick({target:{closest:() => ({dataset:{a}})}});
      const assert = (test, message) => { if (!test) throw Error(message); };
      const html = () => $("main").innerHTML;
      assert(tab === 2 && !html().includes('class="stats"'), "empty film did not open Brief");
      assert(html().includes("Suggested next action"), "default labelled as saved");
      p.brief = "";
      p.nextAction = "   ";
      render();
      assert(html().includes("Start with a sentence") && !html().includes("Suggested next action"), "blank brief");
      project.brief = "<literal>" + "Long ".repeat(140) + "original finish";
      project.desiredEmotionalResponse = "Relief";
      project.openQuestions = [" ", "First <question>", "", "Last\\nquestion"];
      project.nextAction = "Review the shot list and reference coverage.";
      await load("test");
      assert(html().includes("Read full treatment") && html().includes("original finish") &&
        html().includes("&lt;literal&gt;") && !html().includes("<literal>"), "long literal treatment");
      assert(html().split("Relief").length === 2, "repeated intended feeling");
      assert(html().includes("1 / 2") && html().includes("First &lt;question&gt;") && html().includes("All questions"), "nonblank question focus");
      const before = JSON.stringify(p);
      await click("browse-next");
      assert(questionIndex === 1 && $("#focused-question").textContent === "Last\\nquestion" && $("#question-count").textContent === "2 / 2", "next question");
      await click("browse-prev");
      await click("browse-prev");
      assert(questionIndex === 1 && JSON.stringify(p) === before && requests() === 0, "local previous question");
      setHung(true);
      const pending = load("test");
      while (!readingBody()) await Promise.resolve();
      expire();
      await pending;
      assert(!loading && tab === 2 && questionIndex === 1 && JSON.stringify(p) === before, "hung reload lost focus");
      setHung(false);
      await load("test");
      assert(tab === 2 && questionIndex === 0, "same project reload changed tab or focus");
      await click("browse-next");
      await click("tab0");
      await click("tab2");
      assert(questionIndex === 0, "leaving Brief did not reset question focus");
      await click("browse-next");
      installProject(p);
      assert(questionIndex === 0, "installing save did not reset question focus");
      project.openQuestions = ["", "   "];
      project.nextActionExplicit = true;
      await load("test");
      assert(!html().includes("Suggested next action") && html().indexOf("working-action") < html().indexOf("working-questions"), "explicit default should lead working area");
      project.nextActionExplicit = false;
      project.nextAction = "  Plan the first shot.  ";
      await load("test");
      assert(!html().includes("Suggested next action") && html().includes("  Plan the first shot.  ") &&
        html().indexOf("working-action") < html().indexOf("working-questions"), "padded saved action treated as a default");
      project.openQuestions = ["[Legacy non-text question]", " ", "Another"];
      project.openQuestionsReadOnly = true;
      await load("test");
      assert(html().includes("Legacy non-text questions are read-only") && html().includes("[Legacy non-text question]") &&
        html().includes("Another") && !html().includes("question-count") && !html().includes("browse-next"), "mixed legacy display");
      await load("shots");
      assert(tab === 0 && html().includes("Shot list"), "film with shots did not open Shots");
      await click("tab2");
      await load("shots");
      assert(tab === 2, "shot film reload left Brief");
      assert(requests() === 0, "reading wrote project");
    })()
  `, context);
  console.log("reading checks complete");
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        result = subprocess.run(
            ["node", "-e", script, str(b.ROOT / "web/app.js")],
            input=json.dumps(project).encode(), capture_output=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(result.stdout.decode().strip(), "reading checks complete")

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
                    b.mutate("test", lambda p: b.update_brief(p, {"brief": "lost"}, 0))
        with patch.object(b.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                b.mutate("test", lambda p: b.update_brief(p, {"brief": "lost"}, 0))
        self.assertEqual(b.load("test"), original)
        self.assertEqual(self.update(0, {"brief":"saved"}).returncode, 0)
        self.assertNotEqual(self.update(0, {"brief":"stale"}).returncode, 0)
        self.assertEqual(b.changes(b.load("test"), 0)["entries"],
                         [dict(revision=1, op="briefPatch", fields=["brief"])])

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
        self.assertEqual(b.changes(b.load("test"), 0)["entries"],
                         [dict(revision=1, op="briefPatch", fields=["brief"])])

    def test_competing_approval_processes(self):
        self.assertEqual(self.cli("brief", "submit", "test", "--revision", "0").returncode, 0)
        script = ("import backlot as b; from pathlib import Path; import sys; "
                  "b.PROJECTS=Path(sys.argv.pop(1)); print('ready', flush=True); "
                  "sys.stdin.readline(); sys.exit(b.main())")
        args = [sys.executable, "-c", script, str(self.root), "brief", "approve",
                "test", "--revision", "1"]
        processes = [subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE) for _ in range(2)]
        for process in processes:
            self.assertEqual(process.stdout.readline(), b"ready\n")
        for process in processes:
            process.stdin.write(b"start\n")
            process.stdin.close()
        for process in processes:
            process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
        self.assertEqual(sum(process.returncode == 0 for process in processes), 1)
        saved = b.load("test")
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(saved["briefReview"]["status"], "approved")
        self.assertEqual(saved["briefReview"]["approvals"],
                         [{"number": 1, "revision": 2, "creative": b.creative_copy(saved)}])

    def test_attach_race(self):
        b.mutate("test", lambda p: b.change(p, dict(op="add", revision=0, title="A", frames=24, direction="")))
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
        self.assertEqual(b.changes(b.load("test"), 1)["entries"],
                         [dict(revision=2, op="attach", shot="01", take="take", status="unreviewed")])
