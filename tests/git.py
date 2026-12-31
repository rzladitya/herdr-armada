"""One card, one branch, one pull request: the real Board and the real Git, with a local folder as GitHub and a scripted gh.
No network, no account, no user data. Parts share nothing, so they run side by side."""
import json,os,re,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root=Path(__file__).resolve().parents[1]
script=str(root/"herdr/mission-desk/board.py")
PR=dict(summary="Ekspor riwayat sebagai CSV.",tests="12 tes lulus.",risk="Rendah.",rollback="Revert commit squash.")
IDEA=dict(scope="Uji",recommendation="A",alternative="B",risk="C",evidence="D",discussion=["QA — setuju"])
GH='''import json,os,subprocess,sys,tempfile
state=os.environ["UJI_GH"];d=json.load(open(state,encoding="utf-8"));a=sys.argv[1:];d["calls"].append(a)
def opt(n):return a[a.index(n)+1] if n in a else None
def git(*x,cwd=d["bare"]):return subprocess.run(["git",*x],cwd=cwd,check=True,capture_output=True,encoding="utf-8").stdout.strip()
def tip(b):return git("rev-parse","refs/heads/"+b)
if d.get("fail")==a[1]:sys.stderr.write("HTTP 502: uji\\n");code=1
else:
    code=0
    if a[:2]==["pr","list"]:print(json.dumps([dict(number=p["number"]) for p in d["prs"] if p["head"]==opt("--head") and p["state"]=="OPEN"]))
    elif a[:2]==["pr","create"]:
        n=len(d["prs"])+7;tip(opt("--head"));d["prs"].append(dict(number=n,head=opt("--head"),base=opt("--base"),state="OPEN",title=opt("--title"),body=open(opt("--body-file"),encoding="utf-8").read()));print("https://github.com/uji/repo/pull/%d"%n)
    else:
        p=next(p for p in d["prs"] if str(p["number"])==a[2])
        if a[1]=="edit":p.update(title=opt("--title"),body=open(opt("--body-file"),encoding="utf-8").read())
        if a[1]=="view":
            if p["state"]=="OPEN":p["sha"]=tip(p["head"])
            print(json.dumps(dict(number=p["number"],url="https://github.com/uji/repo/pull/%d"%p["number"],state=p["state"],headRefOid=p["sha"],mergeable=d.get("mergeable","MERGEABLE"),statusCheckRollup=d["checks"])))
        if a[1]=="merge":
            assert opt("--match-head-commit")==tip(p["head"]) and "--squash" in a and "--delete-branch" not in a
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
                git("clone","-q",d["bare"],t+"/x");c=t+"/x";git("checkout","-q",p["base"],cwd=c);git("-c","user.name=gh","-c","user.email=gh@example.invalid","merge","-q","--squash","origin/"+p["head"],cwd=c)
                git("-c","user.name=gh","-c","user.email=gh@example.invalid","commit","-qm",opt("--subject"),cwd=c);git("push","-q","origin",p["base"],cwd=c)
            p["state"]="MERGED"
json.dump(d,open(state,"w",encoding="utf-8"));sys.exit(code)
'''
ok=lambda name="tes":dict(name=name,status="COMPLETED",conclusion="SUCCESS")

def fake_gh(t):
    """A gh that works on t/github.git and t/gh.json instead of the network. Returns the folder to put first on PATH."""
    bin=t/"bin";bin.mkdir();(bin/"gh.py").write_text(GH,encoding="utf-8");(bin/"gh.cmd").write_text(f'@"{sys.executable}" -I -X utf8 "%~dp0gh.py" %*\n')
    (bin/"gh").write_text(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" -I -X utf8 "$(dirname "$0")/gh.py" "$@"\n');(bin/"gh").chmod(0o755);return bin

class World:
    def __init__(self,td,remote=True,workflow=True):
        self.t=Path(os.path.realpath(td));self.p=self.t/"proyek";self.bare=self.t/"github.git";(self.p/"src").mkdir(parents=True);self.state=self.t/"gh.json"
        bin=fake_gh(self.t)
        self.env=dict(os.environ,HOME=td,USERPROFILE=td,MISSION_BOARD_DATA=td+"/data",MISSION_RUN="",UJI_GH=str(self.state),PATH=str(bin)+os.pathsep+os.environ["PATH"],GIT_CONFIG_NOSYSTEM="1")
        self.write("src/app.py","a=1\n");self.write(".gitignore","__pycache__/\n")
        if workflow:self.write(".github/workflows/ci.yml","on: [push, pull_request]\n")
        self.git("init","-q","-b","main");self.git("config","user.name","uji");self.git("config","user.email","uji@example.invalid");self.git("config","core.autocrlf","true");self.git("add",".");self.git("commit","-qm","awal")
        if remote:
            self.git("init","-q","--bare","-b","main",str(self.bare));self.git("remote","add","origin","https://github.com/uji/repo.git")
            self.git("config","url."+self.bare.as_uri()+".insteadOf","https://github.com/uji/repo.git");self.git("push","-q","origin","main")
        self.gh(bare=str(self.bare),prs=[],checks=[],calls=[]);self.cards={};self.board("init")
    def write(self,f,s):q=self.p/f;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(s,encoding="utf-8",newline="\n")
    def git(self,*a,cwd=None):
        r=subprocess.run(["git",*a],cwd=cwd or self.p,env=self.env,capture_output=True,encoding="utf-8");assert not r.returncode,(a,r.stderr);return r.stdout.strip()
    def gh(self,**k):
        d=json.loads(self.state.read_text(encoding="utf-8")) if self.state.exists() else {}
        d.update(k);self.state.write_text(json.dumps(d),encoding="utf-8");return d
    def board(self,*a,ok=True):
        r=subprocess.run([sys.executable,"-I","-X","utf8",script,"--project",str(self.p),*a],env=self.env,capture_output=True,encoding="utf-8")
        assert r.stdout,(a,r.stderr[-900:]);v=json.loads(r.stdout);assert ("error" not in v)==ok,(a,v.get("error"));return v
    def do(self,cmd,*a,id="RS-1",refuse=None):
        v=self.board(cmd,id,self.cards[id]["rev"],*a,ok=refuse is None)
        if refuse:assert refuse in v["error"],(cmd,refuse,v["error"]);return v["error"]
        self.cards[id]=v["changed"];return v["changed"]
    def new(self,title,size,id="RS-1",**k):self.cards[id]=self.board("add",id,title)["changed"];self.do("start","Atlas",id=id);return self.do("triage",size,id=id,**k)
    def fill(self,*names,id="RS-1"):
        for n in names:
            q=self.p/"docs/mission"/id/n;s=q.read_text(encoding="utf-8");s=re.sub(r"Putusan: \[isi:[^\]]*\]","Putusan: LULUS",s)
            s=re.sub(r"Revisi: (\[isi:[^\]]*\]|\w+)","Revisi: "+((self.cards[id].get("change") or {}).get("revision","-")),s);q.write_text(re.sub(r"\[isi:[^\]]*\]","diisi untuk uji",s),encoding="utf-8")
    def file(self,data,id="RS-1"):q=self.p/"docs/mission"/id/"proposal-pr.json";q.write_text(json.dumps(data),encoding="utf-8");return str(q)
    def look(self,id="RS-1"):return self.board("refresh",id)
    def here(self):return self.git("branch","--show-current")
    def built(self,title="Ekspor CSV riwayat, versi é!"):
        """A small card that has passed its review."""
        self.new(title,"S");self.write("src/app.py","a=2\n");self.write("src/csv.py","b=1\n");self.do("diff");self.do("next");self.fill("review.md")

def branch(w):
    """Work starts on its own branch, from the newest trunk, and never on top of files nobody committed."""
    w.write("src/punya_user.py","x=1\n");w.new("Ekspor CSV","S",refuse="1 perubahan yang belum di-commit di branch main: src/punya_user.py");assert w.here()=="main" and (w.p/"src/punya_user.py").exists()
    (w.p/"src/punya_user.py").unlink()
    # Someone merged on GitHub in the meantime; this computer does not know yet.
    w.git("clone","-q",str(w.bare),str(w.t/"lain"));o=w.t/"lain";(o/"src/baru.py").write_text("n=1\n");w.git("add",".",cwd=o);w.git("-c","user.name=o","-c","user.email=o@example.invalid","commit","-qm","dari GitHub",cwd=o);w.git("push","-q","origin","main",cwd=o)
    c=w.do("triage","S");assert w.here()==c["branch"]=="rs-1-ekspor-csv" and (w.p/"src/baru.py").exists() and c["trunk"]=="main" and c["repository"]=="uji/repo",c
    assert not subprocess.run(["git","config","branch.rs-1-ekspor-csv.merge"],cwd=w.p,capture_output=True).stdout,"a card branch does not track the trunk"
    # A second card waits until the first one is committed, and both keep their own files.
    w.write("src/app.py","a=2\n");w.new("Judul lain","S",id="RS-2",refuse="src/app.py");w.do("commit","ubah a");assert w.git("log","-1","--format=%s")=="RS-1: ubah a"
    w.do("commit","kosong",refuse="Tidak ada perubahan");w.do("triage","S",id="RS-2");assert w.here()=="rs-2-judul-lain" and (w.p/"src/app.py").read_text()=="a=1\n"
    w.do("diff",refuse="kartu ini di rs-1-ekspor-csv; jalankan branch");w.do("commit","x",refuse="Pakai branch dahulu");w.do("branch");assert w.here()=="rs-1-ekspor-csv";w.do("diff");assert w.cards["RS-1"]["change"]["files_count"]==1
    # Commits that exist only on this computer would travel along with the card.
    w.git("switch","-q","main");w.git("merge","-q","--ff-only","origin/main");w.write("src/lokal.py","l=1\n");w.git("add",".");w.git("commit","-qm","belum dikirim");w.new("Tiga","S",id="RS-3",refuse="punya 1 commit yang belum ada di GitHub")

def adopt(w):
    """Work that existed before the card comes along when the person says it is part of it, and is never overwritten."""
    w.git("switch","-qc","cabang-lama");w.write("src/app.py","a=7\n");w.write("src/punya_user.py","x=1\n");w.new("Rapikan akses","M");w.do("triage","L","--adopt",refuse="hanya dipakai ketika")
    w.cards["RS-2"]=w.board("add","RS-2","Ekspor CSV")["changed"];w.do("start","Atlas",id="RS-2");w.do("triage","S",id="RS-2",refuse="ulangi dengan --adopt");c=w.do("triage","S","--adopt",id="RS-2")
    assert w.here()=="rs-2-ekspor-csv" and c["base"]==w.git("rev-parse","main") and "adopt" not in c and (w.p/"src/punya_user.py").exists() and w.git("diff","--name-only")=="src/app.py",c
    w.do("diff",id="RS-2");assert w.cards["RS-2"]["change"]["files_count"]==2;w.do("commit","pekerjaan sebelum Armada",id="RS-2");assert w.git("rev-list","--count","main..HEAD")=="1" and not w.git("status","--porcelain","src") and w.git("rev-parse","cabang-lama")==c["base"]
    # main changed the same file on GitHub: Git refuses, and nothing on disk moves.
    w.git("switch","-q","cabang-lama");w.write("src/app.py","a=8\n");w.git("clone","-q",str(w.bare),str(w.t/"lain"));o=w.t/"lain";(o/"src/app.py").write_text("a=9\n");w.git("-c","user.name=o","-c","user.email=o@example.invalid","commit","-qam","lain",cwd=o);w.git("push","-q","origin","main",cwd=o)
    w.cards["RS-3"]=w.board("add","RS-3","Tiga")["changed"];w.do("start","Atlas",id="RS-3");w.do("triage","S","--adopt",id="RS-3",refuse="src/app.py juga berubah di main terbaru");assert w.here()=="cabang-lama" and (w.p/"src/app.py").read_text()=="a=8\n" and "rs-3" not in w.git("branch")

def offline(w):
    """Without a connection work can still start, and the card says so."""
    w.git("config","url."+(w.t/"tidak-ada").as_uri()+".insteadOf","https://github.com/uji/repo.git");w.git("config","--unset-all","url."+w.bare.as_uri()+".insteadOf")
    c=w.new("Ekspor","S");assert c["branch"]=="rs-1-ekspor" and "GitHub tidak terjangkau" in c["note"],c
    w.do("sync",refuse="GitHub tidak terjangkau")

def small(w):
    """Size S: review, pull request, green CI, merge by the person, done."""
    w.built();w.do("finish","x",refuse="PR belum dikirim");head=w.git("rev-parse","HEAD")
    bad=w.file(dict(PR,risk=""));w.do("pr",bad,refuse="risk:");w.do("publish",refuse="Transisi ditolak")
    c=w.do("pr",w.file(PR));q=c["proposal"];assert c["stage"]=="approval" and q["kind"]=="pr" and q["branch"]=="rs-1-ekspor-csv-riwayat-versi-e" and q["sha"]==w.git("rev-parse","HEAD")!=head and q["commits"]==1,q
    files=w.git("show","--name-only","--format=","HEAD").splitlines();assert sorted(files)==["docs/mission/.gitignore","docs/mission/RS-1/review.md","src/app.py","src/csv.py"],files
    assert "review.md): LULUS pada revisi `"+c["change"]["revision"] in q["body"] and "Revert commit squash." in q["body"] and "2 berkas, +2 −1" in q["body"],q["body"]
    assert not w.gh()["prs"] and "rs-1" not in w.git("branch",cwd=w.bare),"asking sends nothing"
    w.do("decide","approve",refuse="Pilih Kirim PR")
    # GitHub fails halfway: nothing is lost, pressing again finishes it.
    w.gh(fail="create");w.do("publish",refuse="HTTP 502");w.gh(fail="");c=w.do("publish");assert c["stage"]=="ready" and "pull" not in c
    d=w.gh();assert [p["number"] for p in d["prs"]]==[7] and d["prs"][0]["base"]=="main" and d["prs"][0]["title"]=="RS-1: Ekspor CSV riwayat, versi é!" and w.git("rev-parse",q["branch"],cwd=w.bare)==q["sha"]
    snap=lambda:next(x for x in w.board("snapshot")["cards"] if x["id"]=="RS-1")
    assert snap()["pull"]["ci"]=="running" and snap()["left"]==["CI masih berjalan"],snap()
    w.do("start","Atlas");w.do("merge",refuse="CI masih berjalan");w.gh(checks=[ok(),dict(name="lint",status="COMPLETED",conclusion="FAILURE")]);rev=w.cards["RS-1"]["rev"]
    assert w.look()["left"]==["CI gagal: lint"] and snap()["rev"]==rev,"reading GitHub leaves the card's rev alone";w.do("merge",refuse="CI gagal: lint")
    # The fix goes through review again and lands in the same pull request.
    w.do("back","build","CI gagal");w.write("src/csv.py","b=2\n");w.do("diff");w.do("next");w.fill("review.md");w.gh(checks=[ok()]);w.do("merge",refuse="belum memuat revisi");w.do("pr",w.file(PR));w.do("publish");assert len(w.gh()["prs"])==1
    w.do("start","Atlas");w.gh(mergeable="CONFLICTING");w.do("merge",refuse="berkonflik dengan main");w.gh(mergeable="MERGEABLE");w.do("finish","x",refuse="PR #7 belum di-merge pengguna")
    w.do("merge");assert w.gh()["prs"][0]["state"]=="MERGED" and w.here()=="main" and (w.p/"src/csv.py").read_text()=="b=2\n" and "rs-1" not in w.git("branch",cwd=w.bare)
    assert w.git("log","-1","--format=%s","main")=="RS-1: Ekspor CSV riwayat, versi é! (#7)" and w.git("rev-list","--count","main")=="2";w.do("merge",refuse="sudah di-merge");w.do("finish","PR 7 di-merge");assert w.cards["RS-1"]["stage"]=="done"
    assert not any("--force" in x for c in w.gh()["calls"] for x in c)

def medium(w):
    """Size M: G3 needs a green pull request; leaving readiness needs the merge. A tampered pull request is noticed."""
    f=lambda:w.file(IDEA)
    w.new("Fitur M","M");assert w.here()=="main";w.fill("prd.md");w.do("next");w.fill("design.md","test-plan.md");w.do("ask",f());w.do("decide","approve");w.do("start","Atlas");w.do("next");assert w.here()=="rs-1-fitur-m"
    w.write("src/app.py","a=5\n");w.do("commit","ubah a");w.do("diff");w.do("next");w.do("pr",w.file(PR),refuse="review.md");w.fill("review.md","verification.md");w.do("next");w.fill("launch.md")
    w.do("ask",f(),refuse="PR belum dikirim");w.do("pr",w.file(PR));w.do("decide","revise");assert w.cards["RS-1"]["stage"]=="rework";w.do("start","Atlas");w.do("pr",w.file(PR));sha=w.cards["RS-1"]["proposal"]["sha"]
    q=w.cards["RS-1"]["proposal"];link="https://github.com/uji/repo/blob/"+q["sha"]+"/";assert f"[design.md]({link}docs/mission/RS-1/design.md)" in q["body"],q["body"]
    assert set(re.findall(r"\]\(([^)]+)\)",q["body"]))=={link+f for f in w.git("ls-tree","-r","--name-only",q["sha"]).splitlines() if link+f in q["body"]}  # Every link is a file in that commit.
    w.write("src/app.py","a=6\n");w.git("commit","-qam","diam-diam");w.do("publish",refuse="Branch berubah sejak diajukan");w.git("reset","-q","--hard",sha);w.do("publish");w.do("start","Atlas")
    w.do("ask",f(),refuse="CI masih berjalan");w.gh(checks=[ok(),dict(context="deploy",state="PENDING")]);assert w.look()["pull"]["ci"]=="running";w.gh(checks=[ok(),dict(context="deploy",state="SUCCESS")]);w.look()
    w.do("merge",refuse="keputusan G3");c=w.do("ask",f());assert c["proposal"]["gate"]=="G3";w.do("decide","approve")
    # Somebody pushes to the branch outside the team.
    w.git("clone","-q",str(w.bare),str(w.t/"lain"));o=w.t/"lain";w.git("checkout","-q","rs-1-fitur-m",cwd=o);(o/"src/app.py").write_text("a=0\n");w.git("-c","user.name=o","-c","user.email=o@example.invalid","commit","-qam","tamu",cwd=o);w.git("push","-q","origin","rs-1-fitur-m",cwd=o)
    w.do("merge",refuse="commit yang belum diperiksa");w.git("push","-q","-f","origin",sha+":refs/heads/rs-1-fitur-m");w.do("merge");w.do("start","Atlas");w.do("next");assert w.cards["RS-1"]["phase"]=="rollout"
    # More work after the merge is a new branch and a new pull request.
    w.do("back","build","Ada tambahan");assert w.here()==w.cards["RS-1"]["branch"]=="rs-1-fitur-m-2" and "pull" not in next(x for x in w.board("snapshot")["cards"]) and (w.p/"src/app.py").read_text()=="a=5\n"

def two(w):
    """Two cards in one folder: each keeps its own documents and decisions while the other one is checked out, and may be merged."""
    f=lambda id:w.file(IDEA,id=id);snap=lambda id:next(c for c in w.board("snapshot")["cards"] if c["id"]==id)
    w.new("Fitur M","M");w.fill("prd.md");w.do("next");w.fill("design.md","test-plan.md");w.do("ask",f("RS-1"));w.do("decide","approve");w.do("start","Atlas");w.do("next");w.write("src/m.py","m=1\n");w.do("commit","tambah m");w.do("diff");w.do("next");w.fill("review.md","verification.md")
    w.do("commit","catatan pemeriksaan");w.new("Kecil","S",id="RS-2");assert w.here()=="rs-2-kecil" and not (w.p/"docs/mission/RS-1/design.md").exists()
    s=snap("RS-1");assert s["left"]==[] and {d["name"]:(d["missing"],d.get("branch")) for d in s["docs"]}["review.md"]==("","rs-1-fitur-m"),s
    w.do("next",refuse="kartu ini di rs-1-fitur-m; jalankan branch");w.write("src/s.py","s=1\n");w.do("commit","tambah s",id="RS-2");w.do("branch");assert "m=1" in (w.p/"src/m.py").read_text() and not (w.p/"src/s.py").exists()
    w.do("next");w.fill("launch.md");w.gh(checks=[ok()]);w.do("pr",w.file(PR));w.do("publish");w.do("start","Atlas");assert snap("RS-1")["left"]==["PR #7 belum di-merge pengguna","keputusan G3 belum disetujui pengguna"]
    # The person decides and merges the first card while the team already works on the second one.
    w.do("ask",f("RS-1"));w.do("branch",id="RS-2");w.do("decide","approve");assert snap("RS-1")["left"]==["PR #7 belum di-merge pengguna"];w.do("merge");assert w.here()=="rs-2-kecil" and w.gh()["prs"][0]["state"]=="MERGED"
    assert snap("RS-1")["left"]==[];w.do("start","Atlas");w.do("next");assert w.cards["RS-1"]["phase"]=="rollout" and (w.p/"docs/mission/RS-1/rollout.md").exists()
    # The second card does not take the first one's papers along.
    w.do("diff",id="RS-2");w.do("next",id="RS-2");w.fill("review.md",id="RS-2");w.do("pr",w.file(PR,id="RS-2"),id="RS-2");assert not any("RS-1" in x for x in w.git("diff","--name-only","main...HEAD").splitlines());w.do("publish",id="RS-2");w.do("merge",id="RS-2")
    assert w.here()=="main" and (w.p/"src/m.py").exists() and (w.p/"src/s.py").exists();w.do("start","Atlas",id="RS-2");w.do("finish","ok",id="RS-2")

def conflict(w):
    """The trunk moved: the Board merges it in, the engineer settles the conflict, and the review starts over."""
    w.built();w.do("sync",refuse="Kembali ke build");w.git("clone","-q",str(w.bare),str(w.t/"lain"));o=w.t/"lain"
    (o/"src/app.py").write_text("a=9\n");w.git("-c","user.name=o","-c","user.email=o@example.invalid","commit","-qam","lain",cwd=o);w.git("push","-q","origin","main",cwd=o)
    w.do("back","build","main bergerak");w.do("sync",refuse="Commit dahulu");w.do("commit","ekspor");c=w.do("sync");assert "Konflik dengan main di src/app.py" in c["note"] and c["change"] is None and c["base"]==w.git("rev-parse","origin/main")
    w.do("commit","x",refuse="Konflik belum diselesaikan");w.write("src/app.py","a=29\n");w.git("add","src/app.py");w.do("commit","gabungkan main");w.do("next",refuse="diff belum dibuat");w.do("diff")
    assert w.cards["RS-1"]["change"]["files_count"]==2;w.do("sync",refuse="sudah memuat main terbaru");w.do("next");w.do("finish","x",refuse="tidak menyebut revisi")

def secrets(w):
    """Keys stay on this computer, also when they were added and removed again."""
    key="ghp_"+"a1B2"*9
    w.new("Rahasia","S");w.write(".env","A=1\n");w.do("commit","x",refuse="tampak seperti rahasia dari namanya: .env");(w.p/".env").unlink();w.write(".env.example","A=\n");w.write("src/k.py","x=1\nk='"+key+"'\n")
    e=w.do("commit","x",refuse="src/k.py:2");assert key not in e and not w.git("diff","--cached","--name-only"),"nothing stays staged";w.write("src/k.py","k='"+key+"'  # gitleaks:allow\n");w.do("commit","contoh")
    w.write("src/k.py","k='"+key+"'\n");w.git("commit","-qam","engineer commit sendiri");w.write("src/k.py","k=''\n");w.git("commit","-qam","dihapus lagi");w.do("diff");w.do("next");w.fill("review.md");w.do("pr",w.file(PR),refuse="Ada kredensial di src/k.py:1")

def places(w):
    """No remote: branch and commits still work, a pull request is not asked for. No commit yet: no branch."""
    w.built("Lokal saja");assert w.cards["RS-1"]["repository"]=="" and w.here()=="rs-1-lokal-saja";w.do("pr",w.file(PR),refuse="tidak terhubung ke GitHub");w.do("finish","tanpa PR");assert w.cards["RS-1"]["stage"]=="done"
    q=w.t/"kosong";q.mkdir();w.git("init","-q",cwd=q);w.p=q;w.board("init");(q/"a.py").write_text("a=1\n");c=w.new("Awal","S",id="K-1");assert not c.get("branch") and c["base"];w.do("diff",id="K-1")

def no_ci(w):
    """A repository without checks: the pull request is enough."""
    w.built();w.do("pr",w.file(PR));w.do("publish");assert w.look()["pull"]["ci"]=="none";w.do("start","Atlas");w.do("merge");w.do("finish","ok")

PARTS=dict(branch=branch,adopt=adopt,two=two,offline=offline,small=small,medium=medium,conflict=conflict,secrets=secrets,places=places,no_ci=no_ci)
SHAPE=dict(places=dict(remote=False),no_ci=dict(workflow=False))
def one(name):
    began=time.time()
    with tempfile.TemporaryDirectory(prefix="armada git ",ignore_cleanup_errors=True) as td:PARTS[name](World(td,**SHAPE.get(name,{})))
    return f"PASS | {name:9} | {time.time()-began:.1f}s"
if sys.argv[1:2]==["--world"]:
    # For tests/panel.mjs: a project whose pull request waits in the Inbox.
    Path(sys.argv[2]).mkdir(parents=True);w=World(sys.argv[2]);w.built("Ekspor CSV");w.do("pr",w.file(PR));print(json.dumps(dict(project=w.p.as_posix(),gh=str(w.state),env={k:w.env[k] for k in ("HOME","USERPROFILE","MISSION_BOARD_DATA","UJI_GH","PATH","GIT_CONFIG_NOSYSTEM")})));sys.exit()
if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool:jobs={n:pool.submit(one,n) for n in (sys.argv[1:] or PARTS)}
    for n,j in jobs.items():print(j.result() if not j.exception() else f"FAIL | {n} | {j.exception()!r}"[:900])
    sys.exit(any(j.exception() for j in jobs.values()))
