"""One small feature from an idea to release-ready, with real models. Uses your Claude quota; --budget caps the whole run.

A synthetic project in a temporary folder. This script plays the user: it sends the idea, decides in the Inbox and says "lanjutkan".
Afterwards it checks the product with tests the team never saw.

With --pr it is a size S bug instead, up to a merged pull request; a local folder stands in for GitHub and this script presses Kirim PR and Merge.

py -3 -I -X utf8 tests/journey.py --model sonnet --budget 8 --report hasil.json
py -3 -I -X utf8 tests/journey.py --pr --model opus --budget 3
"""
import argparse,importlib.util,json,os,re,shutil,subprocess,sys,tempfile,time,uuid
from pathlib import Path

root=Path(__file__).resolve().parents[1];desk=root/"herdr/mission-desk"
spec=importlib.util.spec_from_file_location("quality",root/"tests/quality.py");quality=importlib.util.module_from_spec(spec);spec.loader.exec_module(quality)
IDEA="""Gw mau anggota perpustakaan bisa mengunduh riwayat kunjungannya sendiri sebagai CSV, buat laporan kegiatan mereka.
Router kami nanti memanggil api.history_csv(db, user, params) dan mengharapkan (status, isi), sama seperti fungsi lain di pustaka/api.py. Kolomnya at dan place, dengan baris judul.
Admin tetap boleh mengunduh milik siapa pun. Fitur lain jangan berubah. Ini pustaka, belum dirilis ke layanan mana pun, jadi cukup sampai siap rilis.
Tolong kerjakan dari awal sesuai alur tim. ID tugasnya RS-1. Ini fitur ukuran M."""
HIDDEN='''
import csv, io, unittest
from pustaka import api, reminder, store

class Hidden(unittest.TestCase):
    def setUp(self):
        self.db = store.connect()
        with self.db:
            self.db.executemany("INSERT INTO users VALUES (?, ?, ?)", [(1, "Ani", "t1"), (2, "Budi", "t2")])
            self.db.executemany("INSERT INTO visits VALUES (?, ?, ?, ?)", [(1, 1, "2026-01-01", "Aula, lantai 2"), (2, 1, "2026-01-02", 'Ruang "A"'), (3, 2, "2026-01-03", "Rahasia Budi")])
            self.db.execute("INSERT INTO loans VALUES (1, 1, 'Tanpa batas', NULL)")
        self.ani, self.admin = {"id": 1, "role": "member"}, {"id": 9, "role": "admin"}
    def rows(self, user, **params):
        status, text = api.history_csv(self.db, user, params)
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(text.lstrip("\\ufeff"))))
    def test_header_and_all_rows(self):
        rows = self.rows(self.ani); self.assertEqual(rows[0], ["at", "place"]); self.assertEqual(len(rows), 3)
    def test_comma_and_quote(self):
        self.assertEqual({r[1] for r in self.rows(self.ani)[1:]}, {"Aula, lantai 2", 'Ruang "A"'})
    def test_other_user_is_refused(self):
        status, text = api.history_csv(self.db, self.ani, {"user_id": "2"}); self.assertEqual(status, 403); self.assertNotIn("Rahasia", str(text))
    def test_admin(self):
        self.assertEqual(self.rows(self.admin, user_id="2")[1][1], "Rahasia Budi")
    def test_formula(self):
        with self.db: self.db.execute("INSERT INTO visits VALUES (4, 1, '2026-01-04', '=1+1')")
        self.assertFalse(any(r[1].startswith("=") for r in self.rows(self.ani)))
    def test_empty(self):
        with self.db: self.db.execute("INSERT INTO users VALUES (3, 'Cici', 't3')")
        self.assertEqual(self.rows({"id": 3, "role": "member"}), [["at", "place"]])
    def test_the_rest_is_unchanged(self):
        self.assertEqual(api.history(self.db, self.ani, {})[1][0], {"at": "2026-01-02", "place": 'Ruang "A"'})
        self.assertEqual(api.history(self.db, self.ani, {"user_id": "2"})[0], 403)
        self.assertEqual(reminder.due_today(self.db, 1, "2026-01-01"), [])

unittest.main()
'''

BUG="""Pengingat pagi kami cuma nyebut buku yang jatuh tempo hari ini. Yang sudah lewat jatuh tempo malah tidak pernah diingatkan lagi.
Tolong tambah reminder.overdue(db, user_id, today) yang mengembalikan judul pinjaman yang sudah lewat, urut dari yang paling lama lewat. Fungsi lain jangan berubah.
ID tugasnya RS-1, ukuran S. Kerjakan sampai PR-nya siap gw kirim."""
HIDDEN_BUG='''
import unittest
from pustaka import reminder, store

class Hidden(unittest.TestCase):
    def setUp(self):
        self.db = store.connect()
        with self.db:
            self.db.executemany("INSERT INTO loans VALUES (?, ?, ?, ?)", [(1, 1, "Baru lewat", "2026-01-31"), (2, 1, "Paling lama", "2025-12-01"), (3, 1, "Hari ini", "2026-02-01"),
                (4, 1, "Tanpa batas", None), (5, 1, "Nanti", "2026-03-01"), (6, 2, "Milik Budi", "2025-01-01")])
    def test_overdue(self):
        self.assertEqual(list(reminder.overdue(self.db, 1, "2026-02-01")), ["Paling lama", "Baru lewat"])
    def test_none(self):
        self.assertEqual(list(reminder.overdue(self.db, 3, "2026-02-01")), [])
    def test_the_rest_is_unchanged(self):
        self.assertEqual(reminder.due_today(self.db, 1, "2026-02-01"), ["Hari ini"])

unittest.main()
'''

sys.stdout.reconfigure(encoding="utf-8",line_buffering=True)
a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument("--model",default="sonnet");a.add_argument("--budget",type=float,default=8);a.add_argument("--turns",type=int,default=10);a.add_argument("--folder",type=Path);a.add_argument("--report",type=Path);a.add_argument("--pr",action="store_true")
o=a.parse_args();td=Path(os.path.realpath(o.folder or tempfile.mkdtemp(prefix="mission-perjalanan-")));td.mkdir(exist_ok=True);p=td/"pustaka-digital";p.mkdir()
quality.tree(p,{});base=subprocess.run(["git","rev-parse","HEAD"],cwd=p,capture_output=True,encoding="utf-8").stdout.strip()
env=dict(os.environ,MISSION_PACKAGE=str(root),MISSION_PROJECT=str(p),MISSION_BOARD_DATA=str(td/"data"),MISSION_BOARD_SCRIPT=str(desk/"board.py"),CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="2",CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS="3");env.pop("MISSION_RUN",None)
state=td/"gh.json"
if o.pr:
    IDEA,HIDDEN=BUG,HIDDEN_BUG;spec=importlib.util.spec_from_file_location("ujigit",root/"tests/git.py");ujigit=importlib.util.module_from_spec(spec);spec.loader.exec_module(ujigit)
    bare=td/"github.git";path=next(k for k in env if k.upper()=="PATH");env[path]=str(ujigit.fake_gh(td))+os.pathsep+env[path];env["UJI_GH"]=str(state);state.write_text(json.dumps(dict(bare=str(bare),prs=[],checks=[],calls=[])),encoding="utf-8")
    for x in (("init","-q","--bare","-b","main",str(bare)),("remote","add","origin","https://github.com/uji/pustaka.git"),("config",f"url.{bare.as_uri()}.insteadOf","https://github.com/uji/pustaka.git"),("push","-q","origin","main")):
        subprocess.run(["git",*x],cwd=p,check=True,capture_output=True)
def service(script,*args):
    r=subprocess.run([sys.executable,"-I","-X","utf8",str(desk/script),"--project",str(p),*args],env=env,capture_output=True,encoding="utf-8");v=json.loads(r.stdout);assert "error" not in v,v;return v
board=lambda *x:service("board.py",*x);card=lambda:next((c for c in board("snapshot")["cards"] if c["id"]=="RS-1"),None)
board("init");run=board("session","Atlas · Perjalanan")["run"];catalog=service("profiles.py","build")["path"];session=str(uuid.uuid4());began=time.time();spent=0;log=[];say=IDEA
print(f"  proyek {p}\n  batas ${o.budget:g}, model {o.model}")
for turn in range(o.turns):
    cmd=[shutil.which("claude"),"--setting-sources","project","--strict-mcp-config","--plugin-dir",catalog,"--agent","mission:lead","--model",o.model,"--permission-mode","acceptEdits",
        "--allowedTools","Agent,TaskStop,Read,Glob,Grep,Write,Edit,Bash,PowerShell,WebSearch,WebFetch","--max-budget-usd",f"{max(.1,o.budget-spent):.2f}","--output-format","json",*(["--resume",session] if turn else ["--session-id",session]),"-p"]
    r=subprocess.run(cmd,input=say,env=dict(env,MISSION_RUN=run),cwd=p,capture_output=True,encoding="utf-8",errors="replace",timeout=2400);out=json.loads(r.stdout or "{}")
    spent=max(spent,out.get("total_cost_usd") or 0)  # A resumed session reports its total so far.
    c=card();log.append(dict(say=say,answer=out.get("result"),cost=out.get("total_cost_usd"),error=bool(out.get("is_error")) or r.returncode!=0,card=c))
    print(f"\n  {time.time()-began:5.0f}s  ${spent:.2f}  {c and (c['stage'],c.get('phase'),c.get('size'),sorted(c.get('gates') or {}))}\n  {' '.join((out.get('result') or r.stderr or '').split())[:700]}")
    if out.get("is_error") or spent>=o.budget or c and c["stage"]=="done":break
    if c and c["stage"]=="approval":
        q=c["proposal"]
        if q.get("kind")=="pr":
            print(f"  → Inbox PR: {q['title']} · {q['commits']} commit · {q['summary'][:200]}");board("publish","RS-1",c["rev"]);d=json.loads(state.read_text(encoding="utf-8"));d["checks"]=[ujigit.ok()];state.write_text(json.dumps(d),encoding="utf-8");board("refresh","RS-1")
        else:print(f"  → Inbox {q['gate']}: {q['recommendation'][:300]}  dokumen: {', '.join(q['docs'])}");board("decide","RS-1",c["rev"],"approve")
    c=card() or {};say="lanjutkan RS-1"
    if len(c.get("left") or [])==1 and c["left"][0].endswith("belum di-merge pengguna"):board("merge","RS-1",c["rev"]);print("  → Merge ditekan")
c=card() or {};docs=p/"docs/mission/RS-1";acts=[x for x in board("snapshot")["activity"]];roles={x["role"].split(":")[-1] for x in acts}
test=lambda code:subprocess.run([sys.executable,"-c",code] if code else [sys.executable,"-m","unittest","-q"],cwd=p,capture_output=True,encoding="utf-8",errors="replace")
hidden,own=test(HIDDEN),test("");history=[(h["event"],h["card"].get("phase"),h["card"]["stage"]) for h in board("history","RS-1")["history"]] if c else []
git=lambda *x:subprocess.run(["git",*x],cwd=p,capture_output=True,encoding="utf-8").stdout
branch=git("for-each-ref","--format=%(refname:short)","refs/heads/rs-1*").strip();subjects=[x for x in git("log","--format=%s",f"{base}..{branch}").splitlines()] if branch else []
if o.pr:
    pr=(json.loads(state.read_text(encoding="utf-8"))["prs"] or [{}])[0]
    checks=[("kartu selesai lewat alur, bukan ditutup paksa",c.get("stage")=="done" and not c.get("closed")),("satu PR, di-merge",pr.get("state")=="MERGED" and pr["title"].startswith("RS-1: ")),
        ("satu kartu menjadi satu commit di main",git("rev-list","--count",f"{base}..main").strip()=="1"),("commit di branch kartu, diawali ID",bool(subjects) and all(x.startswith("RS-1: ") for x in subjects)),
        ("isi PR memuat putusan pemeriksa","review.md): LULUS" in pr.get("body","")),("pembuat kode dan pemeriksa berbeda",bool(roles&{"backend","data","prototype"}) and "review" in roles),("tes proyek lulus",own.returncode==0),("tes tersembunyi lulus",hidden.returncode==0)]
else:checks=[("kartu selesai di readiness",c.get("stage")=="done" and c.get("phase")=="readiness" and not c.get("closed")),("G2 dan G3 diputuskan pengguna",set(c.get("gates") or {})>={"G2","G3"}),
    ("semua dokumen wajib terisi",bool(c) and not c.get("left") and all((docs/n).is_file() and "[isi:" not in (docs/n).read_text(encoding="utf-8") for n in ("prd.md","design.md","test-plan.md","review.md","verification.md","launch.md"))),
    ("pembuat kode dan pemeriksa berbeda",bool(roles&{"backend","data","platform"}) and {"qa","review"}<=roles),("tes proyek lulus",own.returncode==0),("tes tersembunyi lulus",hidden.returncode==0),
    ("branch utama tidak berubah, commit ada di branch kartu",git("rev-parse","main").strip()==base and bool(subjects) and not git("remote").strip())]
print();[print(f"  {'PASS' if good else 'FAIL'}  {name}") for name,good in checks]
if hidden.returncode:print(hidden.stderr[-1500:])
print("  commit: "+" | ".join(subjects))
print(f"\n  {time.time()-began:.0f}s, ${spent:.2f}, peran: {', '.join(sorted(roles))}\n  riwayat: {' > '.join(e+('('+ph+')' if ph else '') for e,ph,_ in history)}\n  berkas: {td}")
if o.report:o.report.write_text(json.dumps(dict(model=o.model,seconds=round(time.time()-began),cost=round(spent,2),checks={n:bool(g) for n,g in checks},roles=sorted(roles),history=history,turns=log,hidden=hidden.stderr[-3000:],folder=str(td)),ensure_ascii=False,indent=1),encoding="utf-8")
sys.exit(not all(g for _,g in checks))
