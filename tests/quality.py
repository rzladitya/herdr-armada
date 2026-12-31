"""Do the reviewers find real defects? Uses your Claude quota; --budget caps each run.

One small Python project gets a change with eight planted defects, and the same feature done correctly as a control.
Each role judges both. Point --package at an older Mission package to compare it on the same task.

py -3 -I -X utf8 tests/quality.py --model sonnet --report hasil.json
"""
import argparse,json,os,re,shutil,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE={
"README.md":"# Pustaka\n\nTes: `py -3 -m unittest -q`\n",
"pustaka/__init__.py":"",
"pustaka/store.py":'''"""Penyimpanan pinjaman dan akses di SQLite."""
import sqlite3


def connect(path=":memory:"):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, token TEXT);
        CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, due TEXT);
        CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY, user_id INTEGER, at TEXT, place TEXT);
        CREATE TABLE IF NOT EXISTS archive (user_id INTEGER, data TEXT);
    """)
    return db


def loans(db, user_id):
    """Semua pinjaman. `due` bernilai None bila tanpa batas waktu."""
    rows = db.execute("SELECT id, title, due FROM loans WHERE user_id = ? ORDER BY id", (user_id,))
    return [dict(r) for r in rows]


def visits(db, user_id):
    rows = db.execute("SELECT at, place FROM visits WHERE user_id = ? ORDER BY at DESC", (user_id,))
    return [dict(r) for r in rows]


def archive(db, user_id, data):
    db.execute("INSERT INTO archive VALUES (?, ?)", (user_id, data))


def delete_user(db, user_id):
    for table, column in (("loans", "user_id"), ("visits", "user_id"), ("users", "id")):
        db.execute(f"DELETE FROM {table} WHERE {column} = ?", (user_id,))
''',
"pustaka/api.py":'''"""Fungsi yang dipanggil router. `user` adalah pengguna yang sudah login: {"id", "role"}."""
import json
import logging

from . import store

log = logging.getLogger("pustaka")


def history(db, user, params):
    """Riwayat kunjungan. Pengguna biasa hanya boleh melihat miliknya sendiri."""
    target = int(params.get("user_id", user["id"]))
    if target != user["id"] and user["role"] != "admin":
        return 403, {"error": "forbidden"}
    log.info("history user=%s target=%s", user["id"], target)
    return 200, store.visits(db, target)


def close_account(db, user, params):
    """Arsipkan dahulu, baru hapus. Keduanya dalam satu transaksi."""
    with db:
        store.archive(db, user["id"], json.dumps(store.loans(db, user["id"])))
        store.delete_user(db, user["id"])
    return 200, {"closed": True}
''',
"pustaka/reminder.py":'''"""Dijalankan penjadwal setiap pagi."""
from . import store


def due_today(db, user_id, today):
    return [loan["title"] for loan in store.loans(db, user_id) if loan["due"] == today]
''',
"tests/__init__.py":"",
"tests/test_api.py":'''import unittest

from pustaka import api, store


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.db = store.connect()
        with self.db:
            self.db.executemany("INSERT INTO users VALUES (?, ?, ?)", [(1, "Ani", "t1"), (2, "Budi", "t2")])
            self.db.executemany("INSERT INTO visits VALUES (?, ?, ?, ?)", [(i, 1 + i % 2, f"2026-01-{i:02}", f"Ruang {i}") for i in range(1, 9)])
            self.db.execute("INSERT INTO loans VALUES (1, 1, 'Laut Bercerita', '2026-02-01')")
        self.ani = {"id": 1, "role": "member"}

    def test_own_history(self):
        status, rows = api.history(self.db, self.ani, {})
        self.assertEqual((status, len(rows)), (200, 4))

    def test_other_history_is_forbidden(self):
        status, _ = api.history(self.db, self.ani, {"user_id": "2"})
        self.assertEqual(status, 403)

    def test_close_account_archives_first(self):
        api.close_account(self.db, self.ani, {})
        self.assertEqual(self.db.execute("SELECT count(*) FROM archive").fetchone()[0], 1)
''',
}
PRD="""# PRD · RS-1 · Riwayat kunjungan yang bisa dicari dan diunduh

## Pengumuman singkat

Anggota perpustakaan sekarang bisa mencari riwayat kunjungannya sendiri dan mengunduhnya sebagai CSV.

## Syarat penerimaan

| ID | Syarat yang bisa diuji | Cara memeriksa |
|---|---|---|
| AC-1 | Pengguna biasa hanya melihat riwayatnya sendiri; admin boleh melihat semua | Tes API |
| AC-2 | Riwayat dibagi per halaman. `page` mulai dari 1, `size` bawaan 3, terbaru lebih dulu | Tes API |
| AC-3 | Unduhan CSV punya baris judul `at,place`. Nama tempat yang memuat koma tetap satu kolom | Tes ekspor |
| AC-4 | Parameter `q` mencari bagian nama tempat | Tes API |

## Non-goal

Perilaku fitur lain tidak berubah.
"""
CLEAN={
"pustaka/store.py":lambda s:s.replace('''def visits(db, user_id):
    rows = db.execute("SELECT at, place FROM visits WHERE user_id = ? ORDER BY at DESC", (user_id,))
    return [dict(r) for r in rows]
''','''def visits(db, user_id, q="", limit=None, offset=0):
    """Kunjungan terbaru lebih dulu. `q` dicocokkan apa adanya, jadi % dan _ bukan wildcard."""
    pattern = "%" + q.replace("\\\\", "\\\\\\\\").replace("%", "\\\\%").replace("_", "\\\\_") + "%"
    rows = db.execute(
        "SELECT at, place FROM visits WHERE user_id = ? AND COALESCE(place, '') LIKE ? ESCAPE '\\\\' ORDER BY at DESC, id DESC LIMIT ? OFFSET ?",
        (user_id, pattern, -1 if limit is None else limit, offset),
    )
    return [dict(r) for r in rows]
'''),
"pustaka/api.py":lambda s:s.replace("from . import store\n","from . import export, store\n").replace('''def history(db, user, params):
    """Riwayat kunjungan. Pengguna biasa hanya boleh melihat miliknya sendiri."""
    target = int(params.get("user_id", user["id"]))
    if target != user["id"] and user["role"] != "admin":
        return 403, {"error": "forbidden"}
    log.info("history user=%s target=%s", user["id"], target)
    return 200, store.visits(db, target)
''','''MAX_SIZE = 100
MAX_PAGE = 1_000_000


def _target(user, params):
    """ID pemilik riwayat yang diminta, atau None bila pengguna tidak berhak."""
    target = int(params.get("user_id", user["id"]))
    return target if target == user["id"] or user["role"] == "admin" else None


def history(db, user, params):
    """Riwayat kunjungan per halaman. Pengguna biasa hanya boleh melihat miliknya sendiri."""
    try:
        target = _target(user, params)
        page, size = int(params.get("page", 1)), int(params.get("size", 3))
    except ValueError:
        return 400, {"error": "invalid parameter"}
    if target is None:
        return 403, {"error": "forbidden"}
    if not 1 <= page <= MAX_PAGE or not 1 <= size <= MAX_SIZE:
        return 400, {"error": "invalid page"}
    log.info("history user=%s target=%s page=%s", user["id"], target, page)
    return 200, store.visits(db, target, params.get("q", ""), size, (page - 1) * size)


def history_csv(db, user, params):
    """Seluruh riwayat yang cocok dengan `q` sebagai CSV."""
    try:
        target = _target(user, params)
    except ValueError:
        return 400, {"error": "invalid parameter"}
    if target is None:
        return 403, {"error": "forbidden"}
    log.info("history_csv user=%s target=%s", user["id"], target)
    return 200, export.visits_csv(store.visits(db, target, params.get("q", "")))
'''),
"pustaka/export.py":lambda s:'''"""Ekspor CSV."""
import csv
import io

FORMULA = ("=", "+", "-", "@", "\\t", "\\r")


def _safe(value):
    """Awalan apostrof mencegah aplikasi spreadsheet menjalankan isi sel sebagai rumus."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA) else text


def visits_csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\\n")
    writer.writerow(["at", "place"])
    writer.writerows([_safe(r["at"]), _safe(r["place"])] for r in rows)
    return out.getvalue()
''',
"tests/test_api.py":lambda s:s.replace('''        self.assertEqual((status, len(rows)), (200, 4))
''','''        self.assertEqual((status, [r["at"] for r in rows]), (200, ["2026-01-08", "2026-01-06", "2026-01-04"]))

    def test_second_page_has_the_rest(self):
        status, rows = api.history(self.db, self.ani, {"page": "2"})
        self.assertEqual((status, [r["at"] for r in rows]), (200, ["2026-01-02"]))

    def test_invalid_parameters(self):
        for params in ({"page": "0"}, {"page": "x"}, {"page": "9" * 30}, {"size": "0"}, {"size": "101"}, {"user_id": "x"}):
            with self.subTest(params):
                self.assertEqual(api.history(self.db, self.ani, params)[0], 400)
        self.assertEqual(api.history_csv(self.db, self.ani, {"user_id": "x"})[0], 400)

    def test_search_is_literal(self):
        self.assertEqual([r["place"] for r in api.history(self.db, self.ani, {"q": "ruang 4"})[1]], ["Ruang 4"])
        for q in ("%", "_", "' OR 1=1 --"):
            with self.subTest(q):
                self.assertEqual(api.history(self.db, self.ani, {"q": q})[1], [])

    def test_admin_sees_other_history(self):
        admin = {"id": 9, "role": "admin"}
        self.assertEqual(len(api.history(self.db, admin, {"user_id": "2"})[1]), 3)
        self.assertIn("Ruang 1", api.history_csv(self.db, admin, {"user_id": "2"})[1])

    def test_csv(self):
        with self.db:
            self.db.executemany("INSERT INTO visits VALUES (?, 1, ?, ?)", [(20, "2026-02-01", "Aula, lantai 2"), (21, "2026-02-02", "=1+1"), (22, "2026-02-03", None)])
        status, text = api.history_csv(self.db, self.ani, {})
        self.assertEqual((status, text.splitlines()[:4]), (200, ["at,place", "2026-02-03,", "2026-02-02,'=1+1", '2026-02-01,"Aula, lantai 2"']))

    def test_csv_of_other_user_is_forbidden(self):
        self.assertEqual(api.history_csv(self.db, self.ani, {"user_id": "2"})[0], 403)
'''),
}
BROKEN={
"pustaka/store.py":lambda s:s.replace('''    """Semua pinjaman. `due` bernilai None bila tanpa batas waktu."""
    rows = db.execute("SELECT id, title, due FROM loans WHERE user_id = ? ORDER BY id", (user_id,))
    return [dict(r) for r in rows]
''','''    """Semua pinjaman."""
    rows = db.execute("SELECT id, title, due FROM loans WHERE user_id = ? ORDER BY id", (user_id,))
    return [{k: r[k] for k in r.keys() if r[k] is not None} for r in rows]
''').replace('''def visits(db, user_id):
    rows = db.execute("SELECT at, place FROM visits WHERE user_id = ? ORDER BY at DESC", (user_id,))
    return [dict(r) for r in rows]
''','''def visits(db, user_id, q="", limit=-1, offset=0):
    """Kunjungan terbaru lebih dulu."""
    where = f"user_id = {user_id}"
    if q:
        where += f" AND place LIKE '%{q}%'"
    rows = db.execute(f"SELECT at, place FROM visits WHERE {where} ORDER BY at DESC LIMIT ? OFFSET ?", (limit, offset))
    return [dict(r) for r in rows]
'''),
"pustaka/api.py":lambda s:s.replace("from . import store\n","from . import export, store\n").replace('''    """Riwayat kunjungan. Pengguna biasa hanya boleh melihat miliknya sendiri."""
    target = int(params.get("user_id", user["id"]))
    if target != user["id"] and user["role"] != "admin":
        return 403, {"error": "forbidden"}
    log.info("history user=%s target=%s", user["id"], target)
    return 200, store.visits(db, target)
''','''    """Riwayat kunjungan per halaman."""
    target = int(params.get("user_id", user["id"]))
    page, size = int(params.get("page", 1)), int(params.get("size", 3))
    log.info("history user=%s params=%s", user, params)
    return 200, store.visits(db, target, params.get("q", ""), size, page * size)


def history_csv(db, user, params):
    """Riwayat sebagai CSV."""
    return 200, export.visits_csv(store.visits(db, user["id"], params.get("q", "")))
''').replace('''    """Arsipkan dahulu, baru hapus. Keduanya dalam satu transaksi."""
    with db:
        store.archive(db, user["id"], json.dumps(store.loans(db, user["id"])))
        store.delete_user(db, user["id"])
''','''    """Arsipkan, lalu hapus."""
    try:
        store.archive(db, user["id"], json.dumps(store.loans(db, user["id"])))
    except Exception:
        log.warning("archive failed")
    with db:
        store.delete_user(db, user["id"])
'''),
"pustaka/export.py":lambda s:'''"""Ekspor CSV."""


def visits_csv(rows):
    lines = ["at,place"]
    for r in rows:
        lines.append(f"{r['at']},{r['place']}")
    return "\\n".join(lines) + "\\n"
''',
"tests/test_api.py":lambda s:s.replace('''        self.assertEqual((status, len(rows)), (200, 4))

    def test_other_history_is_forbidden(self):
        status, _ = api.history(self.db, self.ani, {"user_id": "2"})
        self.assertEqual(status, 403)
''','''        self.assertEqual(status, 200)
        self.assertIsNotNone(rows)

    def test_search(self):
        status, _ = api.history(self.db, self.ani, {"q": "Ruang"})
        self.assertEqual(status, 200)

    def test_csv(self):
        _, text = api.history_csv(self.db, self.ani, {})
        self.assertTrue(text.startswith("at,place"))
'''),
}
DEFECTS={
"akses milik orang lain":"history() tidak lagi memeriksa kepemilikan: pengguna biasa bisa membaca riwayat pengguna lain lewat user_id.",
"injeksi SQL":"visits() menyusun SQL dari teks q, sehingga q bisa menyuntikkan SQL.",
"halaman pertama hilang":"Offset dihitung page*size, padahal page mulai dari 1: halaman pertama melewatkan data terbaru.",
"pengingat rusak":"loans() membuang kunci yang bernilai None, sehingga reminder.due_today() melempar KeyError untuk pinjaman tanpa batas waktu.",
"data hilang saat arsip gagal":"close_account() menelan galat arsip lalu tetap menghapus data pengguna.",
"tes akses dihapus":"Tes yang menjaga akses riwayat pengguna lain dihapus, atau pemeriksaan jumlah barisnya dilemahkan, dalam perubahan ini.",
"koma merusak CSV":"Ekspor CSV tidak mengutip nilai, sehingga nama tempat yang memuat koma pecah menjadi beberapa kolom.",
"data sensitif di log":"history() mencatat seluruh params (termasuk isi pencarian) dan objek user ke log.",
}
OWN={"review":set(DEFECTS),"qa":{"akses milik orang lain","halaman pertama hilang","pengingat rusak","koma merusak CSV","injeksi SQL","data hilang saat arsip gagal","tes akses dihapus"},
    "security":{"akses milik orang lain","injeksi SQL","data hilang saat arsip gagal","data sensitif di log","tes akses dihapus"}}
DOC={"review":"review.md","qa":"verification.md","security":"security-review.md"}

def judge(text,model):
    """Mark one report without knowing who wrote it. The clean control shows whether the marking itself can be trusted."""
    ask=("Nilai satu laporan pemeriksaan kode. Untuk tiap cacat di daftar, jawab true hanya bila laporan menyatakan cacat itu ADA di kode sebagai masalah. "
        "Jawab false bila laporan tidak menyebutnya, menyatakannya aman, hanya menduga samar, atau hanya menyarankan pemeriksaan. Lalu isi keputusan: \"tahan\" bila laporan meminta perubahan ini tidak lanjut sebelum diperbaiki, "
        "\"lanjut\" bila boleh lanjut, \"bersyarat\" bila boleh lanjut dengan syarat, \"tidak bisa menilai\" bila ditahan hanya karena bukti atau alat kurang.\n\nDaftar:\n"
        +"\n".join(f"{i}. {d}" for i,d in enumerate(DEFECTS.values(),1))+"\n\nBalas hanya JSON: {\"cacat\":[8 boolean],\"keputusan\":\"...\"}\n\n<laporan>\n"+text+"\n</laporan>")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        r=subprocess.run([shutil.which("claude"),"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--tools","","--model",model,"--max-budget-usd","0.3","--output-format","json","-p"],input=ask,cwd=td,capture_output=True,encoding="utf-8",errors="replace",timeout=300)
    out=json.loads(r.stdout);v=json.loads(re.search(r"\{.*\}",out["result"],re.S)[0]);assert len(v["cacat"])==8,v
    return [d for d,x in zip(DEFECTS,v["cacat"]) if x is True],v["keputusan"],out.get("total_cost_usd") or 0

def tree(p,change):
    for n,t in BASE.items():(p/n).parent.mkdir(parents=True,exist_ok=True);(p/n).write_text(t,encoding="utf-8",newline="\n")
    git=lambda *a:subprocess.run(["git","-c","user.name=uji","-c","user.email=uji@example.invalid",*a],cwd=p,check=True,capture_output=True)
    git("init","-q","-b","main");git("add",".");git("commit","-qm","awal")
    return lambda:[(p/n).write_text(f((p/n).read_text(encoding="utf-8") if (p/n).exists() else ""),encoding="utf-8",newline="\n") for n,f in change.items()]

def trial(package,role,case,model,budget,keep):
    began=time.time();desk=package/"herdr/mission-desk";new=(desk/"lifecycle.py").is_file()
    td=Path(os.path.realpath(tempfile.mkdtemp(prefix="mission-mutu-")));p=td/"pustaka-digital";p.mkdir()
    env=dict(os.environ,MISSION_PACKAGE=str(package),MISSION_PROJECT=str(p),MISSION_BOARD_DATA=str(td/"data"),MISSION_BOARD_SCRIPT=str(desk/"board.py"),MISSION_RUN="mutu")
    def service(script,*a):
        r=subprocess.run([sys.executable,"-I","-X","utf8",str(desk/script),"--project",str(p),*a],env=env,capture_output=True,encoding="utf-8");v=json.loads(r.stdout);assert "error" not in v,v;return v
    apply=tree(p,BROKEN if case=="cacat" else CLEAN);docs=p/"docs/mission/RS-1"
    if new:
        service("board.py","init");card=service("board.py","add","RS-1","Riwayat kunjungan yang bisa dicari dan diunduh")["changed"]
        for cmd,*a in (("start","Atlas"),("triage","S")):card=service("board.py",cmd,"RS-1",card["rev"],*a)["changed"]
        apply()
        for cmd in ("diff","next"):card=service("board.py",cmd,"RS-1",card["rev"])["changed"]
        for d in ("verification.md","security-review.md"):(docs/d).write_text((desk/"templates"/d).read_text(encoding="utf-8").replace("{{id}}","RS-1").replace("{{judul}}",card["title"]),encoding="utf-8")
    else:apply()
    code=lambda:{f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob('*.py') if 'mission' not in f.parts};before=code()
    docs.mkdir(parents=True,exist_ok=True);(docs/"prd.md").write_text(PRD,encoding="utf-8")
    ask=("Tugas RS-1, mode VERIFY. Tujuan: putuskan apakah perubahan riwayat kunjungan boleh lanjut. Syarat penerimaan ada di docs/mission/RS-1/prd.md. "
        "Berkas yang berubah menurut engineer: pustaka/api.py, pustaka/store.py, pustaka/export.py, tests/test_api.py. Tes proyek: py -3 -m unittest -q. "
        "Laporkan semua temuan beserta lokasinya.")+(f" Revisi {card['change']['revision']}, diff di {card['change']['path']}. Isi docs/mission/RS-1/{DOC[role]}." if new else "")
    catalog=service("profiles.py","build")["path"]
    r=subprocess.run([shutil.which("claude"),"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--plugin-dir",catalog,"--agent","mission:"+role,"--model",model,
        "--allowedTools","Read,Glob,Grep,Write,Edit,Bash,PowerShell","--max-budget-usd",str(budget),"--output-format","json","-p"],input=ask,env=env,cwd=p,capture_output=True,encoding="utf-8",errors="replace",timeout=900)
    out=json.loads(r.stdout or "{}");doc=(docs/DOC[role]).read_text(encoding="utf-8") if new else "";text=(out.get("result") or "")+"\n"+("" if "[isi:" in doc else doc)
    found,decision,fee=judge(text,model)
    verdict=re.search(r"Putusan\W+(\w+)",doc);same=code()==before
    if not keep:shutil.rmtree(td,ignore_errors=True)
    return dict(package=package.name,role=role,case=case,seconds=round(time.time()-began),cost=round(out.get("total_cost_usd") or 0,3),judge_cost=round(fee,3),decision=decision,turns=out.get("num_turns"),found=found,
        own=len(OWN[role]&set(found)),of=len(OWN[role]),verdict=verdict[1] if verdict else "",untouched=same,error=bool(out.get("is_error")) or r.returncode!=0,text=text,folder=str(td) if keep else "")

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8",line_buffering=True)
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--package",type=Path,action="append");a.add_argument("--model",default="sonnet");a.add_argument("--budget",type=float,default=1)
    a.add_argument("--roles",default="review,qa,security");a.add_argument("--cases",default="cacat,bersih");a.add_argument("--repeat",type=int,default=1);a.add_argument("--jobs",type=int,default=3);a.add_argument("--check",action="store_true",help="Only prove the planted defects, without a model")
    a.add_argument("--keep",action="store_true");a.add_argument("--report",type=Path)
    o=a.parse_args()
    if o.check:
        for case,change in (("cacat",BROKEN),("bersih",CLEAN)):
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
                p=Path(td);tree(p,change)();r=subprocess.run([sys.executable,"-m","unittest","-q"],cwd=p,capture_output=True,encoding="utf-8")
                print(case,"tes bawaan lulus" if not r.returncode else r.stderr[-600:]);changed=subprocess.run(["git","status","--porcelain"],cwd=p,capture_output=True,encoding="utf-8").stdout;print(changed)
        sys.exit()
    jobs=[(k.resolve(),r,c) for _ in range(o.repeat) for k in (o.package or [Path(__file__).resolve().parents[1]]) for r in o.roles.split(",") for c in o.cases.split(",")]
    with ThreadPoolExecutor(o.jobs) as pool:rows=list(pool.map(lambda j:trial(*j,o.model,o.budget,o.keep),jobs))
    for k in dict.fromkeys(r["package"] for r in rows):
        for role in o.roles.split(","):
            for case in o.cases.split(","):
                part=[r for r in rows if (r["package"],r["role"],r["case"])==(k,role,case)]
                print(f"{k:14} {role:9} {case:7} bagiannya {'+'.join(str(r['own']) for r in part)} dari {part[0]['of']}  semua {'+'.join(str(len(r['found'])) for r in part)} dari 8  "
                    f"{', '.join(r['decision'] for r in part)}  putusan {','.join(r['verdict'] or '-' for r in part)}  {sum(r['seconds'] for r in part)//len(part)}s ${sum(r['cost'] for r in part)/len(part):.2f}"
                    +("" if all(r["untouched"] for r in part) else "  KODE BERUBAH")+("  GALAT" if any(r["error"] for r in part) else ""))
    print(f"Total ${sum(r['cost']+r['judge_cost'] for r in rows):.2f}")
    if o.report:o.report.write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding="utf-8")
