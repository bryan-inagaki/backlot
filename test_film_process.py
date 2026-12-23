import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import backlot as b

ROOT = Path(__file__).parent
PLAN = [dict(id="01", title="Grid", seconds=5, direction="Hold"),
        dict(id="02", title="Launch", seconds=10, direction="Pan")]


class ShotList(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        projects = patch.object(b, "PROJECTS", self.root)
        projects.start()
        self.addCleanup(projects.stop)
        b.create("test", b.fresh("Test", "idea"))

    def cli(self, *args, payload=None):
        script = "import backlot as b; from pathlib import Path; import sys; b.PROJECTS=Path(sys.argv.pop(1)); sys.exit(b.main())"
        return subprocess.run([sys.executable, "-c", script, str(self.root), *args], cwd=ROOT,
                              input=json.dumps(payload).encode() if payload is not None else None, capture_output=True)

    def save(self, items, seconds=None):
        p = b.load("test")
        return b.mutate("test", lambda p: b.set_shots(p, items, p["revision"], seconds))

    def test_cli_saves_and_shows_a_plan(self):
        saved = self.cli("shots", "set", "test", "--revision", "0", "--seconds", "15", payload=PLAN)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        shown = json.loads(self.cli("shots", "show", "test").stdout)
        self.assertEqual(shown, json.loads(saved.stdout))
        self.assertEqual((shown["revision"], shown["scheduledSeconds"], shown["targetSeconds"]), (1, 15, 15))
        self.assertEqual([s["frames"] for s in shown["shots"]], [120, 240])
        p = b.load("test")
        self.assertEqual(p["stage"], "planning")
        self.assertEqual(b.changes(p, 0)["entries"], [dict(
            op="shots", revision=1, shots=["01", "02"], changed=["01", "02"], removed=[], targetFrames=360)])
        self.assertNotEqual(self.cli("shots", "set", "test", "--revision", "0", payload=PLAN).returncode, 0)
        self.assertEqual(b.load("test"), p)

    def test_reorder_insert_and_remove_keep_shot_records(self):
        self.save(PLAN)
        p = b.load("test")
        p["shots"][1].update(storyboard="/b.jpg", takes=[dict(id="a", status="unreviewed", seconds=10)])
        b.store("test", p)
        p = self.save([PLAN[1], dict(id="02b", title="Turn", frames=24, direction="")])
        self.assertEqual([s["id"] for s in p["shots"]], ["02", "02b"])
        self.assertEqual(p["shots"][0]["storyboard"], "/b.jpg")
        self.assertEqual(p["shots"][0]["takes"][0]["id"], "a")
        entry = p["activity"]["entries"][-1]
        self.assertEqual((entry["changed"], entry["removed"]), (["02b"], ["01"]))
        with self.assertRaisesRegex(ValueError, "takes or notes"):
            self.save([PLAN[0]])

    def test_studio_add_after_a_gap(self):
        self.save([PLAN[1]])
        p = b.mutate("test", lambda p: b.change(p, dict(op="add", revision=1, title="New", frames=24, direction="")))
        self.assertEqual([s["id"] for s in p["shots"]], ["02", "03"])

    def test_invalid_plans_change_nothing(self):
        self.save(PLAN)
        before = b.load("test")
        good = PLAN[0]
        for items in ([], {}, [good, good], [dict(good, seconds=0)], [dict(good, seconds=True)],
                      [dict(good, seconds=float("nan"))], [dict(good, title=" ")], [dict(good, frames=1)],
                      [dict(good, extra=1)], [dict(good, id="../x")], [dict(good, id=None)]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.save(items)
        self.assertEqual(b.load("test"), before)

    def test_replace_a_board_but_not_a_mix(self):
        self.save(PLAN)
        for name in ("a.jpg", "b.jpg", "m.wav"):
            (self.root / name).write_bytes(b"x")
        link = lambda kind, uid, name, *more: self.cli("link", "test", kind, uid, str(self.root / name), *more)
        self.assertEqual(link("storyboard", "01", "a.jpg").returncode, 0)
        self.assertNotEqual(link("storyboard", "01", "b.jpg").returncode, 0)
        self.assertEqual(link("storyboard", "01", "b.jpg", "--replace").returncode, 0)
        self.assertTrue(b.load("test")["shots"][0]["storyboard"].endswith("b.jpg"))
        self.assertNotEqual(link("mix", "m", "m.wav", "--replace").returncode, 0)

    def test_show_in_finder_opens_only_saved_films(self):
        film = self.root / "final.mp4"
        film.write_bytes(b"x")
        p = b.load("test")
        p["exports"] = [dict(id="final", path=str(film)), dict(id="gone", path=str(self.root / "no.mp4")),
                        dict(id="notes", path=str(self.root / "test/project.json"))]
        b.store("test", p)
        before = b.load("test")
        ok = subprocess.CompletedProcess([], 0)
        with patch.object(b.sys, "platform", "darwin"), patch.object(b.subprocess, "run", return_value=ok) as run:
            b.reveal("test", "final")
            self.assertEqual(run.call_args.args[0], ["/usr/bin/open", "-R", str(film.resolve())])
            for uid in ("gone", "notes", "../final", str(film), None):
                with self.subTest(uid=uid), self.assertRaises(ValueError):
                    b.reveal("test", uid)
            self.assertEqual(run.call_count, 1)
            run.return_value = subprocess.CompletedProcess([], 1)
            with self.assertRaisesRegex(ValueError, "Finder did not open"):
                b.reveal("test", "final")
        self.assertEqual(b.load("test"), before)

    def test_header_logo_is_served(self):
        handler = b.Handler.__new__(b.Handler)
        handler.command, handler.path = "GET", "/logo.svg"
        handler.headers = {"Host": "localhost:1"}
        handler.server = type("Server", (), {"server_port": 1})()
        sent = []
        handler.reply = lambda data, mime="", code=200: sent.append((data, mime))
        handler.dispatch()
        self.assertEqual(sent, [((ROOT / "web/logo.svg").read_bytes(), "image/svg+xml; charset=utf-8")])
        self.assertIn('src="/logo.svg"', (ROOT / "web/index.html").read_text())

    def test_navigation_follows_the_work(self):
        app = (ROOT / "web/app.js").read_text()
        order = [app.index(x) for x in ('[2,"Brief"]', '[0,"Shots"]', '[1,"Film & sound"]', '[3,"Feedback"]')]
        self.assertEqual(order, sorted(order))


@unittest.skipUnless(shutil.which("node"), "Node is needed for fal.mjs")
class Fal(unittest.TestCase):
    """Runs fal.mjs against a stub. Nothing here reaches the network."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        jobs = self.home / ".config/fal/jobs"
        jobs.mkdir(parents=True)
        key = self.home / ".config/fal/api-key"
        key.write_text("test:secret")
        key.chmod(0o600)
        base = "https://queue.fal.run/m/requests/req1"
        (jobs / "req1.job").write_text(json.dumps(dict(status_url=base + "/status", response_url=base)))
        self.log = self.home / "calls"
        self.log.write_text("")
        tool = self.home / ".genmedia/bin/genmedia"
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/bin/sh\necho "tool $1 $2" >> "$HOME/calls"\n'
                        'case "$2" in *odd.jpg) u=https://example.com/ref.jpg;; *) u=https://v3.fal.media/ref.jpg;; esac\n'
                        'printf \'{"cdn_url":"%s","hint":"x"}\' "$u"\n')
        tool.chmod(0o755)
        self.stub = self.home / "stub.mjs"
        self.stub.write_text("""
import {appendFileSync} from 'node:fs';
globalThis.fetch=async(url,o={})=>{
  url=String(url);
  appendFileSync(process.env.HOME+'/calls',(o.method||'GET')+' '+url+' '+(o.headers?.Authorization?'key':'nokey')+'\\n');
  const json=v=>new Response(JSON.stringify(v));
  if(url.includes('/pricing/estimate'))return json({status:'complete',confidence:'exact',currency:'USD',cost_total:process.env.COST||'0.5',items:[{endpoint_id:'alibaba/happy-wan/x'}]});
  if(url.endsWith('/requests/req1'))return json({video:{url:process.env.VIDEO||'https://v3.fal.media/out.mp4'}});
  if(url==='https://v3.fal.media/out.mp4')return new Response('film');
  if(url.startsWith('https://queue.fal.run/alibaba'))return json({request_id:'req2'});
  throw Error('Unexpected request');
};""")
        self.job = self.home / "request.json"
        self.job.write_text(json.dumps(dict(model="alibaba/happy-wan/x", seconds=5, quality="720p with sound",
                                            input=dict(prompt="p", duration=5))))

    def fal(self, *args, **env):
        return subprocess.run(["node", "--import", self.stub.as_uri(), str(ROOT / "fal.mjs"), *map(str, args)],
                              env=dict(HOME=str(self.home), PATH=os.environ["PATH"], **env), capture_output=True, text=True)

    def test_missing_key_points_to_the_setup_steps(self):
        (self.home / ".config/fal/api-key").unlink()
        done = self.fal("check")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("No fal key yet", done.stderr + done.stdout)
        self.assertEqual(self.log.read_text(), "")

    def test_download_saves_once_without_sending_the_key(self):
        out = self.home / "takes/new/take.mp4"
        done = self.fal("download", "req1", out)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(out.read_text(), "film")
        self.assertIn("GET https://v3.fal.media/out.mp4 nokey", self.log.read_text())
        self.assertNotEqual(self.fal("download", "req1", out).returncode, 0)
        other = self.home / "other.mp4"
        self.assertNotEqual(self.fal("download", "req1", other, VIDEO="https://evilfal.media/x.mp4").returncode, 0)
        self.assertFalse(other.exists())

    def test_upload_takes_one_media_file(self):
        photo = self.home / "car.jpg"
        photo.write_bytes(b"x")
        done = self.fal("upload", photo)
        self.assertEqual(json.loads(done.stdout)["url"], "https://v3.fal.media/ref.jpg")
        odd = self.home / "odd.jpg"
        odd.write_bytes(b"x")
        unclear = self.fal("upload", odd)
        self.assertIn("Do not upload it again", unclear.stderr)
        self.log.write_text("")
        for bad in (self.home / ".config/fal/api-key", self.home / "missing.jpg", self.home):
            self.assertNotEqual(self.fal("upload", bad).returncode, 0)
        self.assertEqual(self.log.read_text(), "")

    def test_one_approval_runs_one_video_at_the_approved_price(self):
        sent = lambda: self.log.read_text().count("POST https://queue.fal.run")
        approval = lambda: json.loads(self.fal("quote", self.job).stdout)["approvalId"]
        first = approval()
        self.assertEqual(sent(), 0)
        self.assertNotEqual(self.fal("submit", self.job).returncode, 0)
        self.assertNotEqual(self.fal("submit", self.job, first, COST="0.9").returncode, 0)
        self.assertEqual(sent(), 0)
        second = approval()
        self.assertEqual(self.fal("submit", self.job, second).returncode, 0)
        self.assertEqual(sent(), 1)
        self.assertNotEqual(self.fal("submit", self.job, second).returncode, 0)
        self.assertEqual(sent(), 1)


@unittest.skipUnless(shutil.which("node"), "Node is needed for the page script")
class MixPlayback(unittest.TestCase):
    def test_play_all_uses_what_each_shot_shows_for_its_planned_length(self):
        app = (ROOT / "web/app.js").read_text()
        body = app[app.index("function cutParts() {"):app.index("function openCut() {")]
        script = """
const assert=require('node:assert'), sourceLabels={Storyboard:'Storyboard',Previs:'Pre-vis',Take:'Film pick'};
const identityLabel=x=>x, tileSource=s=>s.show, selectedTake=s=>s.takes.find(t=>t.id===s.selected);
const shot=(id,frames,show,more)=>({id,title:id,frames,show,takes:[],selected:null,storyboard:'board'+id,previs:'previs'+id,...more});
const p={delivery:{fps:24},shots:[shot('01',96,'Storyboard'),shot('02',72,'Previs'),
  shot('03',120,'Take',{selected:'v2',takes:[{id:'v1',path:'a'},{id:'v2',path:'b'}]}),shot('04',24,'Take')]};
""" + body + """
assert.deepEqual(cutParts().map(x=>[x.id,x.start,x.length,x.src,x.label]),[
  ['01',0,4,'board01','Storyboard'],['02',4,3,'previs02','Pre-vis'],['03',7,5,'b','Take v2'],['04',12,1,undefined,'No picture yet']]);
"""
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_mix_starts_once_in_place_and_never_repeats(self):
        app = (ROOT / "web/app.js").read_text()
        body = app[app.index("let mixPlayer;"):app.index("document.addEventListener?.(")]
        script = """
const assert=require('node:assert'); let mixVolume=0.5, mixContext, clock=0; const log=[];
const node=()=>({connect(){},disconnect(){},gain:{},playbackRate:{},start(w,o){log.push(o)},stop(){log.push('stop')}});
globalThis.AudioContext=class{state='running';get currentTime(){return clock} resume(){return Promise.resolve()}
  createGain(){return node()} createBufferSource(){return node()} decodeAudioData(){return Promise.resolve({duration:12})}};
globalThis.fetch=async()=>({ok:true,arrayBuffer:async()=>0});
const v={muted:false,currentTime:0,playbackRate:1,paused:true,seeking:false}, a={src:'mix'};
const $=q=>q==='video'?v:a, notify=m=>log.push(m), take=()=>log.splice(0);
""" + body + """
(async()=>{
  sync(); await new Promise(r=>setTimeout(r,5));
  assert(v.muted); assert.equal(mixPlayer.volume.gain.value,0.5); assert.deepEqual(take(),[]);
  v.paused=false; v.onplaying(); assert.deepEqual(take(),[0]);
  for(let i=1;i<9;i++){ clock=i; v.currentTime=i+0.05; v.onplaying(); }
  assert.deepEqual(take(),[]); assert.equal(v.playbackRate,1);
  v.seeking=true; v.onseeking(); v.currentTime=3; v.seeking=false; v.onseeked(); v.onplaying();
  assert.deepEqual(take(),['stop',3]);
  // A speed change stays silent while the picture is held, then restarts once in place.
  v.playbackRate=2; v.onratechange(); v.ontimeupdate(); clock+=1; v.ontimeupdate(); assert.deepEqual(take(),['stop']);
  v.currentTime=3.1; v.ontimeupdate(); assert.deepEqual(take(),[3.1]);
  v.playbackRate=1; v.onratechange(); v.currentTime=3.2; v.ontimeupdate(); take();
  // Small drift is left alone. Clear drift is put right once, not repeatedly.
  clock+=2; v.currentTime=5.0; v.ontimeupdate(); assert.deepEqual(take(),[]);
  clock+=2; v.currentTime=6; v.ontimeupdate(); assert.deepEqual(take(),['stop',6]);
  clock+=.5; v.currentTime=6.1; v.ontimeupdate(); assert.deepEqual(take(),[]);
  v.muted=false; v.onvolumechange(); assert(v.muted);
  v.paused=true; v.onpause(); assert.deepEqual(take(),['stop']);
  v.paused=false; v.onplaying(); take(); stopMix(); assert.deepEqual(take(),['stop']);
  v.onplaying(); assert.deepEqual(take(),[]);
})().catch(e=>{console.error(e);process.exit(1)});
"""
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
