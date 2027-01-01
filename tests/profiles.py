"""Agent Manager service through its real command line. Temporary storage, no model, no user data.
Parts share nothing, so they run side by side. Name one or more parts to run only those."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import json,os,sqlite3,subprocess,sys,tempfile,time
base=Path(__file__).resolve().parents[1]
script=str(base/"herdr/mission-desk/profiles.py")
board=str(base/"herdr/mission-desk/board.py")
KEYS=("id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt")
NEW=dict(id="seo-2",name="SEO Specialist",role="Periksa metadata.",engine="claude",model="haiku",tools=["Read","Grep"],writes="docs",delegates=[],max_turns=6,enabled=True,prompt="Periksa metadata halaman.")

def world(td):
    w=SimpleNamespace(root=Path(td).resolve(),checks=0,n=0)
    w.a,w.b=w.root/"proyek satu",w.root/"proyek & dua"
    w.a.mkdir(); w.b.mkdir()
    w.env={k:v for k,v in os.environ.items() if not k.startswith(("MISSION_","HC_","CLAUDE"))}
    w.env["MISSION_BOARD_DATA"]=str(w.root/"data")
    def ok(value,name):
        assert value,name
        w.checks+=1
    def raw(project,cmd,*args):
        r=subprocess.run([sys.executable,"-I","-X","utf8",script,"--project",str(project) if project else "",cmd,*args],
                         env=w.env,capture_output=True,encoding="utf-8",timeout=60)
        assert r.stdout.strip(),(cmd,r.stderr)
        return json.loads(r.stdout)
    def put(request,name=None):
        w.n+=1
        path=w.root/"data/requests"/f"{name or w.n}.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(request,ensure_ascii=False),encoding="utf-8")
        return path
    def ask(project,cmd,**request):
        path=put(request); out=raw(project,cmd,str(path))
        assert not path.exists(),"request file kept"
        return out
    def get(ident,project=None):
        return next((p for p in raw(project or w.a,"list")["profiles"] if p["id"]==ident),None)
    def body(p,**change): return dict({k:p[k] for k in KEYS},**change)
    def save(p,scope="global",project=None,**change):
        return ask(project or w.a,"save",id=p["id"],scope=scope,expected=p["revs"][scope],profile=body(p,**change))
    def text(project,name): return (Path(raw(project,"build")["path"])/f"agents/{name}.md").read_text(encoding="utf-8")
    def refused(p,word,**change):
        r=save(p,**change); ok(word in json.dumps(r.get("errors",[]),ensure_ascii=False),(change,r))
    w.__dict__.update(ok=ok,raw=raw,put=put,ask=ask,get=get,body=body,save=save,text=text,refused=refused)
    return w

def shipped(w):
    start=w.raw(w.a,"list")
    w.ok(len(start["profiles"])==28 and start["profiles"][0]["id"]=="lead" and not start["problems"],"28 defaults")
    w.ok(start["version"]=="G0 · P0" and all(p["source"]=="default" and p["builtin"] for p in start["profiles"]),"default source")
    w.ok(not (w.root/"data/agents.sqlite3").exists(),"reading writes nothing")

def roles(quarter):
    """Every role: valid as shipped, editable, visible in the built catalog, resettable."""
    def part(w):
        for p in w.raw(w.a,"list")["profiles"][quarter::4]:
            i=p["id"]
            w.ok(w.ask(w.a,"validate",id=i,scope="global",expected="",profile=w.body(p)).get("valid"),"validate "+i)
            saved=w.save(p,role=p["role"]+" Uji."); w.ok("error" not in saved,(i,saved.get("error")))
            now=next(x for x in saved["profiles"] if x["id"]==i); w.ok(now["source"]=="global" and now["role"].endswith("Uji."),"saved "+i)
            w.ok("Uji." in w.text(w.a,i).split("---")[1],"built "+i)
            back=w.ask(w.a,"reset",id=i,scope="global",expected=now["revs"]["global"])
            w.ok(next(x for x in back["profiles"] if x["id"]==i)["source"]=="default","reset "+i)
    return part

def rules(w):
    fe,lead,rnd=w.get("frontend"),w.get("lead"),w.get("rnd-lead")
    for turns in (0,101,1.5,"8",True,None): w.refused(fe,"giliran",max_turns=turns)
    for word,change in (("wajib",dict(name=" ")),("wajib",dict(role="")),("wajib",dict(prompt="")),("titik",dict(name="A. B")),
            ("kontrol",dict(name="A\nB")),("diawali claude-",dict(model="gpt")),("Agent code",dict(engine="gemini")),("penyedia/model",dict(engine="opencode",model="gpt")),("Bawaan Codex",dict(engine="codex",model="opus")),("tool",dict(tools=[])),("tool",dict(tools=["Read","Skill"])),("berkas yang boleh",dict(writes="semua")),
            ("boleh dipanggil",dict(tools=["Read","Agent"])),("tool Agent",dict(delegates=["qa"])),("belum ada",dict(prompt="Minta mission:hantu."))):
        w.refused(fe,word,**change)
    w.ok("tidak dapat diubah" in w.ask(w.a,"save",id="frontend",scope="global",expected="",profile=w.body(fe,id="qa"))["error"],"ID is stable")
    for change in (dict(enabled=False),dict(delegates=[]),dict(tools=["Read"]),dict(engine="codex",model="inherit")): w.refused(lead,"Orchestrator",**change)
    w.refused(rnd,"harus memakai Claude Code",engine="codex",model="inherit")
    w.refused(fe,"hanya untuk orchestrator",tools=[*fe["tools"],"SendMessage"])
    w.ok(w.ask(w.a,"validate",id="frontend",scope="global",expected="",profile=w.body(fe,model="claude-opus-5-6")).get("valid"),"a full model ID")
    w.ok("Orchestrator" in w.ask(w.a,"remove",id="lead",scope="global",expected="")["error"],"lead stays")
    for word,to in (("dua lapis","solution-architect"),("tidak dapat","rnd-lead"),("tidak dapat","lead"),("belum ada","hantu")):
        w.refused(rnd,word,delegates=[to])
    for cmd in ("remove","disable"):
        r=w.ask(w.a,"remove",id="research",scope="global",expected="") if cmd=="remove" else w.save(w.get("research"),enabled=False)
        w.ok({e["id"] for e in r["errors"]}>={"solution-architect","rnd-lead"},cmd+" is blocked by users")
    w.ok({u["id"] for u in w.get("research")["uses"]}>={"solution-architect","rnd-lead"},"users are listed")
    w.ok(w.raw(w.a,"list")["version"]=="G0 · P0","refused changes leave no version")
    w.ok("error" not in w.save(lead,max_turns=40,name="Nara · Mission Lead"),"lead limit is optional, name is free")
    text=w.text(w.a,"lead"); w.ok("maxTurns: 40" in text and "Kamu Nara," in text,"lead changes are built")
    cat=Path(w.raw(w.a,"build")["path"]); w.ok("{{" not in "".join(f.read_text(encoding="utf-8") for f in (cat/"agents").glob("*.md")),"placeholders filled")

def layers(w):
    fe=w.get("frontend")
    w.ok("error" not in w.save(fe,model="haiku"),"first writer"); w.ok("berubah" in w.save(fe,model="opus")["error"],"stale writer")
    now=w.get("frontend"); w.ok(now["model"]=="haiku","stale write changed nothing")
    paths=[str(w.put(dict(id="frontend",scope="global",expected=now["revs"]["global"],profile=w.body(now,role=f"Balapan {i}")),f"rival{i}")) for i in range(6)]
    with ThreadPoolExecutor(6) as pool: results=list(pool.map(lambda p:w.raw(w.a,"save",p),paths))
    w.ok(sum("error" not in r for r in results)==1,"one of six concurrent writers wins")
    w.ok("error" not in w.save(w.get("qa"),"project",model="opus",role="Uji khusus proyek"),"override")
    w.ok(w.get("qa")["source"]=="project" and w.get("qa")["model"]=="opus","override in A")
    w.ok(w.get("qa",w.b)["source"]=="default" and w.get("qa",w.b)["model"]=="sonnet","B unchanged")
    A,B=w.raw(w.a,"build"),w.raw(w.b,"build")
    w.ok(A["digest"]!=B["digest"] and A["version"]=="G2 · P1" and B["version"]=="G2 · P0",("effective versions",A,B))
    w.ok("model: opus" in w.text(w.a,"qa") and "model: sonnet" in w.text(w.b,"qa"),"only A has the override")
    w.ok("Uji khusus proyek" in w.text(w.a,"lead") and "Uji khusus proyek" not in w.text(w.b,"lead"),"lead catalog follows")
    old=Path(A["path"])/"agents/qa.md"; before=old.read_bytes(); w.save(w.get("qa"),"project",model="haiku")
    w.ok(old.read_bytes()==before and w.raw(w.a,"build")["digest"]!=A["digest"],"a running session keeps its catalog")
    again=w.raw(w.a,"build"); w.ok(again["digest"]==w.raw(w.a,"build")["digest"],"same configuration, same folder")
    d=w.ask(w.a,"draft",id="frontend",scope="global",profile=w.body(w.get("frontend"),prompt="Setengah jadi",max_turns=None))
    w.ok(d["drafts"][0]["data"]["prompt"]=="Setengah jadi" and w.get("frontend")["prompt"]!="Setengah jadi","draft is separate")
    w.ok("Setengah jadi" not in w.text(w.a,"frontend"),"draft is not built"); w.ok(not w.ask(w.a,"discard",id="frontend",scope="global")["drafts"],"discard")
    outside=w.root/"x.json"; outside.write_text("{}"); w.ok("error" in w.raw(w.a,"save",str(outside)) and outside.exists(),"request location")
    qa=Path(again["path"])/"agents/qa.md"; qa.write_text("diubah"); w.ok("berubah" in w.raw(w.a,"build")["error"],"tampering is reported")

def custom(w):
    a,b=w.a,w.b
    made=w.ask(a,"save",id="seo-2",scope="global",expected="",create=True,draft="new-1",profile=NEW)
    w.ok("error" not in made and len(made["profiles"])==29,"create")
    w.ok("sudah dipakai" in w.ask(a,"save",id="seo-2",scope="global",expected="",create=True,profile=NEW)["error"],"unique ID")
    for bad in ("SEO","-seo","seo-","s","seo--2","a"*41,"seo 2"):
        w.ok("error" in w.ask(a,"save",id=bad,scope="global",expected="",create=True,profile=dict(NEW,id=bad)),"bad ID "+bad)
    w.ok("mission:seo-2 (SEO Specialist)" in w.text(a,"lead"),"new role in catalog")
    w.ok("error" not in w.save(w.get("rnd-lead"),delegates=["research","eval","perf","finops","seo-2"]),"R&D Lead may call it")
    w.ok("mission:seo-2" in w.text(a,"rnd-lead"),"coordinator prompt lists it")
    drop=lambda:w.ask(a,"remove",id="seo-2",scope="global",expected=w.get("seo-2")["revs"]["global"])
    w.ok("R&D Lead" in drop()["error"],"removal names the user")
    w.ask(a,"reset",id="rnd-lead",scope="global",expected=w.get("rnd-lead")["revs"]["global"])
    w.ok("error" not in w.save(w.get("rnd-lead",b),"project",b,delegates=["research","seo-2"]),"B override uses it")
    r=drop(); w.ok("proyek & dua" in r["error"],("the other project is named",r))
    w.ask(b,"reset",id="rnd-lead",scope="project",expected=w.get("rnd-lead",b)["revs"]["project"])
    w.ok("error" not in w.save(w.get("seo-2"),enabled=False),"disable")
    cat=Path(w.raw(a,"build")["path"]); w.ok(not (cat/"agents/seo-2.md").exists() and "seo-2" not in w.text(a,"lead"),"disabled role leaves catalog")
    w.ok(len(drop()["profiles"])==28,"delete")
    h=w.raw(a,"history","--id","seo-2")["history"]; w.ok([x["action"] for x in h]==["remove","save","create"],"history")
    w.ok(len(w.ask(a,"restore",scope="global",version=h[0]["version"])["profiles"])==29 and w.get("seo-2")["enabled"] is False,"restore brings it back as it was")
    w.ok("error" not in w.ask(b,"remove",id="mobile",scope="project",expected=""),"hide in B")
    w.ok(w.get("mobile",b) is None and w.get("mobile"),"only B")
    w.ok("Riwayat" in w.ask(b,"save",id="mobile",scope="project",expected="",create=True,profile=dict(NEW,id="mobile"))["error"],"no silent reuse")
    v=w.raw(b,"history","--id","mobile")["history"][0]["version"]; w.ask(b,"restore",scope="project",version=v); w.ok(w.get("mobile",b),"back in B")

def access(w):
    """The prompt and the guard's rules both follow from the saved settings."""
    qa=w.text(w.a,"qa"); w.ok("hanya untuk `docs/mission/<ID>/`" in qa and "**Shell:** jalankan tes" in qa and "**Web:**" not in qa,"QA as shipped")
    checks=[p["id"] for p in w.raw(w.a,"list")["profiles"] if "Bash" in p["tools"] and p["writes"]=="docs" and p["id"]!="lead"]
    w.ok(set(checks)=={"qa","security","perf","eval"} and all("paling lama 5 menit" in w.text(w.a,i) for i in checks),("checkers limit their measurements",checks))
    w.ok("paling lama 5 menit" not in w.text(w.a,"backend") and "5 menit per tugas" in w.text(w.a,"lead"),"engineers have no such limit, and Atlas knows it")
    rules=lambda p:json.loads((Path(w.raw(p,"build")["path"])/"catalog.json").read_text(encoding="utf-8"))
    w.ok(rules(w.a)["writes"]["qa"]=="docs" and rules(w.a)["writes"]["backend"]=="project","rules as shipped")
    w.ok("error" not in w.save(w.get("qa"),"project",writes="project",tools=["Read","Write","WebSearch"]),"change access")
    qa=w.text(w.a,"qa"); w.ok("mengubah berkas proyek, hanya dalam cakupan" in qa and "**Web:**" in qa and "**Shell:**" not in qa,"prompt follows")
    w.ok(rules(w.a)["writes"]["qa"]=="project" and rules(w.b)["writes"]["qa"]=="docs","guard rules follow, per project")
    w.ok(rules(w.a)["delegates"]["rnd-lead"]==["research","eval","perf","finops"] and "lead" not in rules(w.a)["delegates"]["lead"],"delegation rules")
    # A profile saved by v2.1 has no such setting. It keeps the access it had.
    db=sqlite3.connect(w.root/"data/agents.sqlite3")
    old=lambda i,tools:json.dumps(dict(id=i,name=i.title(),role="Lama.",model="inherit",tools=tools,delegates=[],max_turns=5,enabled=True,prompt="Lama."))
    with db: db.executemany("INSERT INTO profiles VALUES ('',?,'r',?)",[("penulis",old("penulis",["Read","Write"])),("pembaca",old("pembaca",["Read"]))])
    db.close(); r=rules(w.b)["writes"]; w.ok(r["penulis"]=="project" and r["pembaca"]=="docs","profiles from v2.1")

def launcher(w):
    if os.name!="nt": return
    b=w.b; bin=w.root/"bin"; bin.mkdir(); out=w.root/"out.txt"
    (bin/"claude.cmd").write_text('@echo off\r\n(echo %*& echo %MISSION_RUN%& echo "%MISSION_PROJECT%"& echo %CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH% %CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS%)>"%OUT%"\r\n')
    def call(*args): return json.loads(subprocess.run([sys.executable,"-I","-X","utf8",board,"--project",str(b),*args],env=w.env,capture_output=True,check=True).stdout)
    call("init"); name='Atlas · Uji & "nama"'; run=call("session",name)["run"]
    e=dict(w.env,PATH=str(bin)+os.pathsep+w.env["PATH"],OUT=str(out),HC_TERMINAL_ID="t9z")
    def start(*args): return subprocess.run(["cmd","/d","/c",str(base/"Armada.cmd"),*args],env=e,cwd=b,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
    r=start(run); w.ok(r.returncode==0,("launcher",r.stdout,r.stderr))
    lines=out.read_text(encoding="oem").splitlines(); built=w.raw(b,"build"); out.unlink()
    w.ok(built["digest"] in lines[0] and "--agent mission:lead" in lines[0] and lines[1]==run and lines[3]=="2 3",("launcher arguments",lines))
    s=call("snapshot")["sessions"]; w.ok(len(s)==1 and s[0]["terminal"]=="t9z" and s[0]["name"]==name and s[0]["version"]==built["version"],"session is linked")
    w.ok(s[0]["ended"],"a session is over when Claude is gone, also when Claude itself did not say so")
    w.ok(start().returncode==0 and [x["terminal"] for x in call("snapshot")["sessions"]].count("t9z")==1,"terminal belongs to the newest session")
    (bin/"claude.cmd").write_text((bin/"claude.cmd").read_text()+"exit /b 7\r\n"); w.ok(start().returncode==7,"the exit code of Claude is kept")
    # The atlas command: from any folder inside a project, the session belongs to the project.
    deep=b/"src/dalam"; deep.mkdir(parents=True); app=w.root/"herdr"; app.mkdir(); e["HERDR_APP_HOME"]=str(app); e["USERPROFILE"]=str(w.root/"rumah"); (w.root/"rumah").mkdir()
    def said():
        try: return out.read_bytes().decode("utf-8").splitlines()  # The console's code page can be changed by any program that shares it.
        except UnicodeDecodeError: return out.read_text(encoding="oem").splitlines()
    def found(cwd,*args):
        out.unlink(missing_ok=True); r=subprocess.run(["cmd","/d","/c",str(base/"Armada.cmd"),*args],env=e,cwd=cwd,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
        return Path(said()[2].strip('"')) if out.exists() else r.stderr.decode("utf-8")
    got=found(deep); w.ok(got==deep,("a folder without Git or registration is its own project",got))
    (b/".git").mkdir(); w.ok(found(deep)==b and found(b)==b,"the root of the repository")
    w.ok(found(deep,run)==deep,"New session already opens the root, so it is taken as it is")
    (app/"shared.json").write_text(json.dumps({"mission.projects":{str(b/"src").replace("\\","/").lower():True}}),encoding="utf-8")
    w.ok(found(deep)==b/"src" and found(b)==b,"a folder added in Herdr wins over the repository around it")
    for place in (w.root/"rumah",Path(b.anchor)): r=found(place); w.ok("bukan folder proyek" in str(r) and "Agent Manager" not in str(r),("no project here",place,r))
    out.write_text(""); r=start("bad.id"); w.ok(r.returncode==3 and not out.read_text() and b"ID sesi" in r.stderr,("bad session ID stops the launch",r))
    (Path(built["path"])/"agents/lead.md").write_text("rusak"); r=start(); w.ok(r.returncode==3 and not out.read_text() and b"Agent Manager" in r.stderr,"broken catalog stops the launch")

def race(w):
    """Sessions opened together build the same catalog: one folder, no leftovers."""
    with ThreadPoolExecutor(6) as pool: built=list(pool.map(lambda _:w.raw(w.b,"build"),range(6)))
    w.ok(len({x["digest"] for x in built})==1 and all(x["roles"]==28 for x in built),("same catalog",built))
    w.ok([x.name for x in Path(built[0]["path"]).parent.iterdir()]==[built[0]["digest"]],"no staging folder is left")

PARTS=dict(shipped=shipped,**{f"roles{i}":roles(i) for i in range(4)},rules=rules,layers=layers,custom=custom,access=access,launcher=launcher,race=race)
def one(name):
    began=time.time()
    with tempfile.TemporaryDirectory(prefix="mission profiles é ") as td:
        w=world(td); PARTS[name](w)
        return f"PASS  {name:9} {w.checks:3} checks  {time.time()-began:.1f}s"
if __name__=="__main__":
    with ThreadPoolExecutor(5) as pool:
        jobs={n:pool.submit(one,n) for n in (sys.argv[1:] or PARTS)}
    for name,job in jobs.items():
        print(job.result() if not job.exception() else f"FAIL  {name}  {job.exception()!r}")
    sys.exit(any(j.exception() for j in jobs.values()))
