"""Real Claude Code CLI over a built catalog. The only model endpoint is a temporary loopback fixture:
no login, no quota. Two catalogs run side by side: the shipped one, and one edited like the Agent Manager does."""
import argparse,json,os,re,shutil,subprocess,sys,tempfile,time,uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode=True;sys.path.insert(0,str(Path(__file__).resolve().parent))
import loopback
from loopback import KEEP

if not __debug__:raise RuntimeError("Run without -O")
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--display-project",type=Path,help="Show synthetic metadata in a dedicated offline demo project")
options=parser.parse_args()
display=options.display_project.resolve(strict=True) if options.display_project else None
if display and not (display/".mission-offline-demo").is_file():
    parser.error("A dedicated demo folder marked .mission-offline-demo is required.")
root=Path(__file__).resolve().parents[1]
desk=root/"herdr/mission-desk"
exe=shutil.which("claude")
READ={"Read","Glob","Grep"}
ENGINEERS={"backend","data","database","frontend","ml","mobile","platform","prototype"}
COORDINATORS={"solution-architect","rnd-lead"}
RUN=ENGINEERS|{"lead","qa","perf","eval","security"}
WEB={"research","finops","security"}
FABLE={"solution-architect","rnd-lead"}
OPUS={"lead","architect","security","privacy","database"}

def service(env,project,script,*args):
    r=subprocess.run([sys.executable,"-I","-X","utf8",str(desk/script),"--project",str(project),*args],env=env,capture_output=True,encoding="utf-8")
    assert r.stdout.strip(),r.stderr
    v=json.loads(r.stdout)
    assert "error" not in v,v
    return v

def read_agents(folder):
    out={}
    for file in sorted((folder/"agents").glob("*.md")):
        _,header,body=file.read_text(encoding="utf-8").split("---\n",2)
        fields=dict(line.split(": ",1) for line in header.strip().splitlines())
        assert fields["name"]==file.stem and body.strip() and json.loads(fields["description"]).strip(),file
        assert "{{" not in body,("placeholder left",file)
        out[file.stem]=dict(tools=fields["tools"].split(", "),model=fields.get("model"),turns=fields.get("maxTurns"),body=body)
    return out

def edit(env,project,ident,create=False,scope="global",**change):
    """What the Agent Manager sends for one save."""
    listing=service(env,project,"profiles.py","list")
    now=next((p for p in listing["profiles"] if p["id"]==ident),None)
    base=now or dict(id=ident,name="",role="",engine="claude",model="inherit",tools=["Read","Glob","Grep"],writes="docs",delegates=[],max_turns=8,enabled=True,prompt="")
    body={k:base[k] for k in("id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt")}|change
    file=Path(service(env,project,"profiles.py","requests")["path"])/(uuid.uuid4().hex+".json")
    file.write_text(json.dumps(dict(id=ident,scope=scope,create=create,expected=now["revs"][scope] if now else "",profile=body)),encoding="utf-8")
    return service(env,project,"profiles.py","save",str(file))

def fixture(agents,children,seen,fail):
    def reply(req):
        match=re.search(r"LOCAL_TEST_([a-z0-9-]+)",json.dumps(req["messages"][0]))
        role=match[1] if match else "lead"
        if display:time.sleep(1.0)
        seen[role]=dict(tools=[t["name"] for t in req.get("tools",[])],model=req["model"])
        # The whole profile prompt must arrive, not only its first line.
        if agents[role]["body"].strip() not in loopback.system(req).replace("\r\n","\n"):fail.append("Missing profile prompt: "+role)
        back=loopback.results(req)
        errors=[str(b.get("content"))[:350] for b in back if b.get("is_error")]
        if errors and not fail:fail.extend(errors)
        todo=children.get(role,[])[len(back):]
        if not todo or fail:return [loopback.say("LOCAL_OK_"+role)]
        # The orchestrator keeps to its limit of three; a coordinator holds two slots.
        now=todo[:1 if sum(x in children for x in todo[:3]) else 3] if role=="lead" else todo[:2]
        return [loopback.use("Agent",run_in_background=False,description="Offline test "+sub,subagent_type="mission:"+sub,prompt="LOCAL_TEST_"+sub) for sub in now]
    return reply

def shipped(env,project):
    folder=Path(service(env,project,"profiles.py","build")["path"])
    agents=read_agents(folder)
    assert len(agents)==28
    for name,a in agents.items():
        assert a["model"]==("fable" if name in FABLE else "opus" if name in OPUS else "sonnet"),(name,a["model"])
        expected=READ|{"Write","Edit"}
        if name in COORDINATORS|{"lead"}:expected.add("Agent")
        if name in RUN:expected|={"Bash","PowerShell"}
        if name in WEB:expected|={"WebSearch","WebFetch"}
        if name=="lead":expected|={"TaskStop","SendMessage"}
        assert len(a["tools"])==len(set(a["tools"])) and set(a["tools"])==expected,(name,a["tools"])
        assert (a["turns"] is None)==(name=="lead"),name
        if name!="lead":
            for part in ("## Misi","## Masukan wajib","## Cara kerja","## Hasil","## Selesai bila","## Eskalasi","## Akses","## Standar kerja tim"):assert a["body"].count(part)==1,(name,part)
            # What the prompt promises must be what the tools and the guard allow.
            assert ("mengubah berkas proyek, hanya dalam cakupan" in a["body"])==(name in ENGINEERS|{"docs"}),name
            assert ("**Shell:**" in a["body"])==(name in RUN) and ("**Web:**" in a["body"])==(name in WEB) and ("**Delegasi:**" in a["body"])==(name in COORDINATORS),name
        if "Agent" in expected:assert "run_in_background: false" in a["body"],name
    rules=json.loads((folder/"catalog.json").read_text(encoding="utf-8"))
    assert {n for n,w in rules["writes"].items() if w=="project"}==ENGINEERS|{"docs"}
    refs=lambda n:set(re.findall(r"mission:([a-z0-9-]+)",agents[n]["body"]))
    assert refs("lead")==set(agents)-{"lead"} and all(refs(n)<=agents.keys() for n in agents)
    children={"solution-architect":["research","security"],"rnd-lead":["eval","finops"]}
    return folder,agents,children,{n:a["model"] for n,a in agents.items()}

def edited(env,project):
    """Renamed orchestrator, a cheaper model, a new coordinator, a disabled role and an unsaved draft."""
    edit(env,project,"lead",name="Nova · Mission Lead")
    edit(env,project,"frontend",name="Frontend Lead",model="haiku",max_turns=5)
    edit(env,project,"seo-reviewer",create=True,name="SEO Reviewer",role="Tinjau struktur halaman publik.",tools=["Read","Glob","Grep","Agent"],
         delegates=["uxr","analytics"],max_turns=6,prompt="Kamu bagian dari tim yang dipimpin {{nama}}. Tinjau struktur halaman.\n\n{{standar}}")
    edit(env,project,"mobile",enabled=False)
    edit(env,project,"backend",scope="project",model="opus")
    built=service(env,project,"profiles.py","build")
    folder=Path(built["path"]);agents=read_agents(folder)
    assert built["version"]=="G4 · P1" and "mobile" not in agents and len(agents)==28,(built,len(agents))
    assert "Nova" in agents["seo-reviewer"]["body"] and "mission:seo-reviewer (SEO Reviewer)" in agents["lead"]["body"] and "mission:mobile" not in agents["lead"]["body"]
    assert "mission:uxr" in agents["seo-reviewer"]["body"] and agents["frontend"]["turns"]=="5"
    return folder,agents,{"seo-reviewer":["uxr","analytics"],"solution-architect":["research","security"]},{"frontend":"haiku","backend":"opus"}

def scenario(name,setup):
    began=time.time();out=[]
    with tempfile.TemporaryDirectory(prefix="mission-offline-",ignore_cleanup_errors=True) as home:
        env={k:v for k,v in os.environ.items() if k.upper() in KEEP}
        env.update(HOME=home,USERPROFILE=home,CLAUDE_CONFIG_DIR=home+"/config",ANTHROPIC_API_KEY="local-placeholder",NO_PROXY="127.0.0.1",
            CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="2",CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS="3",MISSION_PACKAGE=str(root))
        project=display or Path(home)/"proyek";project.mkdir(exist_ok=True)
        folder,agents,children,models=setup(env,project)
        nested={x for kids in children.values() for x in kids}
        children["lead"]=[x for x in children]+sorted(set(agents)-{"lead"}-children.keys()-nested)
        manifest=json.loads(subprocess.check_output([exe,"plugin","validate",str(folder),"--json"],encoding="utf-8"))
        assert manifest["success"] and set(manifest["provides"]["agents"])=={"mission:"+n for n in agents}
        out.append(f"{len(agents)} profil: nama, tools, batas giliran, rujukan, plugin valid")
        if display:env["MISSION_BOARD_DATA"]=str(Path.home()/".herdr-mission")
        board=lambda *a:service(env,project,"board.py",*a)
        board("init")
        run=board("session","Uji offline · "+name)["run"]
        env.update(MISSION_RUN=run,MISSION_PROJECT=str(project))
        if display:
            card=board("add","LAB-"+str(int(time.time())%100000000),"Uji offline · delegasi bertingkat 28 profil")["changed"]
            card=board("start",card["id"],card["rev"],"Mission Lead")["changed"]
        seen,fail={},[]
        with loopback.serve(fixture(agents,children,seen,fail)) as env["ANTHROPIC_BASE_URL"]:
            r=subprocess.run([exe,"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--plugin-dir",str(folder),"--agent","mission:lead",
                "--tools","Agent,Read,Glob,Grep","--output-format","stream-json","--verbose","-p","uji tim"],
                env=env,cwd=project,capture_output=True,encoding="utf-8",errors="replace",timeout=130)
        assert not fail and r.returncode==0 and set(seen)==set(agents),(name,fail[:3],r.returncode,set(agents)-set(seen),r.stderr[-400:],r.stdout[-500:])
        for role,x in seen.items():
            assert set(x["tools"])-{"DeferredToolPlaceholder"}==set(agents[role]["tools"])&(READ|{"Agent"}),(role,x)
            if role in models:assert models[role] in x["model"],(role,x["model"])
        out.append(f"{len(seen)} agent dipanggil CLI Claude, prompt utuh, tools sesuai"+(", model "+", ".join(f"{n}× {m}" for m,n in Counter(seen[k]["model"] for k in models).most_common())))
        ids,parents,returned={},{},set()
        for event in (json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")):
            for part in event.get("message",{}).get("content",[]):
                if not isinstance(part,dict):continue
                if part["type"]=="tool_use" and part["name"]=="Agent":
                    role=part["input"]["subagent_type"].split(":")[1]
                    ids[part["id"]]=role;parents[role]=event.get("parent_tool_use_id")
                if part["type"]=="tool_result" and not part.get("is_error") and part["tool_use_id"] in ids:
                    assert "LOCAL_OK_"+ids[part["tool_use_id"]] in str(part["content"]),part["tool_use_id"]
                    returned.add(part["tool_use_id"])
            if event["type"]=="result":assert not event.get("is_error") and "LOCAL_OK_lead" in event.get("result",""),event
        assert len(ids)==len(agents)-1 and set(ids)==returned,(len(ids),len(returned))
        snap=board("snapshot");rows={c["role"].split(":")[-1]:c for c in snap["activity"] if c["run"]==run}
        assert len(rows)==len(agents)-1 and all(c["state"]=="done" and c.get("verified") for c in rows.values()),[(k,c["state"],c.get("verified")) for k,c in rows.items()]
        for parent,kids in children.items():
            for kid in kids:
                assert (ids[parents[kid]] if parents[kid] else "lead")==parent,(kid,parent)
                assert rows[kid]["parent"]==("lead" if parent=="lead" else rows[parent]["agent"]) and rows[kid]["label"]=="Offline test "+kid,kid
        assert next(s for s in snap["sessions"] if s["run"]==run)["ended"]
        out.append(f"{len(ids)} panggilan kembali; induk sama di CLI dan Mission Map; bertingkat: "+"; ".join(k+" → "+", ".join(v) for k,v in children.items() if k!="lead"))
        if display:board("finish",card["id"],card["rev"],"CLI Claude lokal: 28 profil, 27 panggilan, dua cabang bertingkat. Respons sintetis, tanpa kuota.")
    return "\n".join(f"PASS | {name:8} | {x}" for x in out)+f"\nPASS | {name:8} | {time.time()-began:.1f}s"

launcher=(root/"Armada.cmd").read_text(encoding="utf-8")
assert "--agent mission:lead" in launcher and "--tools" not in launcher and "profiles.py\" launch" in launcher
runs={"bawaan":shipped} if display else {"bawaan":shipped,"diubah":edited}
with ThreadPoolExecutor(2) as pool:
    jobs={n:pool.submit(scenario,n,f) for n,f in runs.items()}
for n,job in jobs.items():
    print(job.result() if not job.exception() else f"FAIL | {n} | {job.exception()!r}",flush=True)
sys.exit(any(j.exception() for j in jobs.values()))
