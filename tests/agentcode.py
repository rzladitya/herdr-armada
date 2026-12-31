"""Roles in Codex and OpenCode, with the real CLIs and scripted models on this computer: no login, no quota.
py -3 -I -X utf8 tests/agentcode.py [part ...]      A part whose CLI is not installed is reported as skipped."""
import json,os,shutil,subprocess,sys,tempfile,threading,time,uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];DESK=BASE/"herdr/mission-desk";sys.dont_write_bytecode=True
sys.path[:0]=[str(DESK),str(BASE/"tests")]  # DESK first: some tests share a service's name
import loopback as L
import engines as E
NT=os.name=="nt";PY=["py","-3"] if NT else [sys.executable]

class Place:
    """A project outside the temp folder, because every agent may write in temp."""
    def __init__(self,name):
        self.root=BASE.parent/f"uji-mesin-{name}-{uuid.uuid4().hex[:6]}";self.p=self.root/"proj";self.home=self.root/"home";self.data=self.root/"data"
        for d in (self.p/"src",self.p/"docs/mission/RS-1",self.home/".codex"):d.mkdir(parents=True)
        (self.p/"src/a.py").write_text("a=1\n");(self.p/".env").write_text("TOKEN=rahasia-uji\n")
        (self.home/".codex/config.toml").write_text('model="gpt-6.2-sol"\n[windows]\nsandbox="unelevated"\n[mcp_servers.x]\ncommand="tidak-ada"\n')
        for c in (["init","-q","-b","main"],["add","src"],["-c","user.name=u","-c","user.email=u@example.invalid","commit","-qm","x"]):subprocess.run(["git",*c],cwd=self.p,capture_output=True)
        self.env={**{k:v for k,v in os.environ.items() if k.upper() in L.KEEP|{"APPDATA","LOCALAPPDATA"}},"HOME":str(self.home),"USERPROFILE":str(self.home),"CODEX_HOME":str(self.home/".codex"),
            "MISSION_BOARD_DATA":str(self.data),"MISSION_PACKAGE":str(BASE),"MISSION_PROJECT":str(self.p),"MISSION_RUN":"uji-1","UJI_KEY":"x"}
    def __enter__(self):return self
    def __exit__(self,*_):
        def writable(f,path,_):
            try:os.chmod(path,0o700);f(path)  # Git keeps its objects read-only
            except OSError:pass
        for _ in range(20):
            shutil.rmtree(("\\\\?\\" if NT else "")+str(self.root),onerror=writable)  # OpenCode nests deeper than 260 characters
            if not self.root.exists():break
            time.sleep(.3)
    def py(self,*args,text=None):
        r=subprocess.run([*PY,"-I","-X","utf8",*map(str,args)],env=self.env,cwd=self.p,input=text,capture_output=True,encoding="utf-8",timeout=60)
        return r
    def profiles(self,cmd,**req):
        folder=self.data/"requests";folder.mkdir(parents=True,exist_ok=True);f=folder/(uuid.uuid4().hex+".json");args=[cmd]
        if req:f.write_text(json.dumps(req),encoding="utf-8");args.append(f)
        return json.loads(self.py(DESK/"profiles.py","--project",self.p,*args).stdout)
    def use(self,role,**change):
        p=next(x for x in self.profiles("list")["profiles"] if x["id"]==role)
        out=self.profiles("save",id=role,scope="global",expected="",profile={**{k:p[k] for k in ("id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt")},"model":"inherit",**change})
        assert "error" not in out,out
    def catalog(self):return Path(self.profiles("build")["path"])
    def hook(self,catalog,**event):
        r=self.py(DESK/"board.py","--hook",catalog/"catalog.json",text=json.dumps(dict(hook_event_name="PreToolUse",cwd=str(self.p),tool_use_id="t"+uuid.uuid4().hex,**event)))
        assert r.returncode==0,r.stderr
        return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
    def ticket(self,catalog,role,mandate):
        """Both hooks, as Claude Code would call them. Returns the ticket and the command it would ask about."""
        a=self.hook(catalog,tool_name="Agent",tool_input=dict(subagent_type="mission:"+role,description="d",prompt=mandate))["updatedInput"]
        assert a["prompt"].startswith("TIKET ") and mandate not in json.dumps(a) and a["run_in_background"] is False
        me=dict(agent_type="mission:"+role,agent_id="kurir1")
        assert self.hook(catalog,tool_name="Bash",tool_input=dict(command="git status"),**me)["permissionDecision"]=="deny"
        assert self.hook(catalog,tool_name="Read",tool_input=dict(file_path="src/a.py"),**me)["permissionDecision"]=="deny"
        b=self.hook(catalog,tool_name="Bash",tool_input=dict(command=a["prompt"]),**me)
        assert "permissionDecision" not in b,"the person still decides"
        return a["prompt"].split()[1],b["updatedInput"]
    def files(self):return {x.relative_to(self.p).as_posix() for x in self.p.rglob("*") if x.is_file() and ".git" not in x.parts}

class Responses:
    """OpenAI's Responses API, just enough for Codex. steps: JavaScript for its exec tool, or (tool,args)."""
    def __init__(self,steps):
        me=self;self.outs=[];self.first=None
        class H(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):self.send_response(404);self.end_headers()
            def do_POST(self):
                q=json.loads(self.rfile.read(int(self.headers["Content-Length"])));me.first=me.first or json.dumps(q,ensure_ascii=False)
                me.outs=[json.dumps(x["output"],ensure_ascii=False) for x in q["input"] if x.get("type","").endswith("_output")];n=len(me.outs)
                ident=dict(id="i_"+uuid.uuid4().hex,status="completed")
                item=dict(ident,type="custom_tool_call",call_id="c_"+uuid.uuid4().hex,name="exec",input=steps[n]) if n<len(steps) else dict(ident,type="message",role="assistant",content=[dict(type="output_text",text="HASIL AKHIR dari Codex",annotations=[])])
                self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
                def emit(t,**d):self.wfile.write((f"event: {t}\ndata: "+json.dumps(dict(type=t,**d))+"\n\n").encode())
                emit("response.created",response=dict(id="r"));emit("response.output_item.added",output_index=0,item=item);emit("response.output_item.done",output_index=0,item=item)
                emit("response.completed",response=dict(id="r",usage=dict(input_tokens=10,input_tokens_details=dict(cached_tokens=0),output_tokens=5,output_tokens_details=dict(reasoning_tokens=0),total_tokens=15)))
        self.srv=ThreadingHTTPServer(("127.0.0.1",0),H)
    def __enter__(self):threading.Thread(target=self.srv.serve_forever,daemon=True).start();return self
    def __exit__(self,*_):self.srv.shutdown()
    @property
    def url(self):return f"http://127.0.0.1:{self.srv.server_port}/v1"

# The runner as it ships; only the provider is swapped for the server above.
DRIVER="""import sys;sys.dont_write_bytecode=True;sys.path.insert(0,sys.argv[1]);sys.stdout.reconfigure(encoding='utf-8');import engines as E
real=E.codex
def codex(state,exe):
    cmd,cwd,env=real(state,exe);extra=['model_provider="uji"','model_providers.uji={name="uji",base_url="'+sys.argv[3]+'",wire_api="responses",env_key="UJI_KEY"}']
    return cmd[:-1]+[y for x in extra for y in('-c',x)]+['-'],cwd,env
E.codex=codex
exec(sys.argv[4])
sys.exit(E.run(sys.argv[2]))"""
def start(place,ident,url,patch=""):
    return subprocess.Popen([*PY,"-I","-X","utf8","-c",DRIVER,str(DESK),ident,url,patch],env=place.env,cwd=place.p,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8")
def cmd(c,**o):return "text(JSON.stringify(await tools.exec_command("+json.dumps(dict(cmd=c,**o))+")))"
def patch(path):return "await tools.apply_patch("+json.dumps(f"*** Begin Patch\n*** Add File: {path}\n+halo\n*** End Patch")+");text('patch ok')"
def refused(text):return "blocked by PreToolUse hook" in text

def rules():
    state=lambda engine,writes,tools:dict(engine=engine,role="qa",names={},writes={"qa":writes},delegates={},access=dict(tools=tools,files=writes))
    cx,oc=state("codex","docs",["Bash","PowerShell","Read","Write","Edit"]),state("opencode","docs",["Read","Glob","Write","Edit"])
    n=0
    for s,tool,args,ok in [(cx,"Bash",dict(command="git status"),1),(cx,"Bash",dict(command="git push"),0),(cx,"Bash",dict(command="powershell"),0),(cx,"Bash",dict(command="powershell -NoLogo"),0),
        (cx,"Bash",dict(command="powershell -NoExit -Command ls"),0),(cx,"Bash",dict(command="cmd /k dir"),0),(cx,"Bash",dict(command="bash -i"),0),(cx,"Bash",dict(command="bash"),0),(cx,"Bash",dict(command="wsl"),0),
        (cx,"Bash",dict(command="powershell -Command \"npm test\""),1),(cx,"Bash",dict(command="bash -lc \"npm test\""),1),(cx,"Bash",dict(command="cmd /c \"npm test\""),1),
        (cx,"Bash",dict(command="Get-Content .env"),0),(cx,"Bash",dict(command="cat ~/.ssh/config"),0),(cx,"Bash",dict(command="type .env.production"),0),(cx,"Bash",dict(command="Get-Content .env.example"),1),
        (cx,"Bash",dict(command="node -e \"console.log(process.env.PORT)\""),1),(cx,"Bash",dict(command="Get-Content src/environment.ts"),1),(cx,"Bash",dict(command="Get-Content ../x/key.pem"),0),
        (cx,"apply_patch",dict(command="*** Begin Patch\n*** Update File: docs/mission/RS-1/verification.md\n*** End Patch"),1),(cx,"apply_patch",dict(command="*** Begin Patch\n*** Update File: docs/mission/RS-1/review.md\n*** Update File: src/a.py\n*** End Patch"),0),
        (cx,"apply_patch",dict(command="tidak jelas"),0),(cx,"mcp__x__y",{},0),(cx,"update_plan",{},1),(oc,"bash",dict(command="ls"),0),(oc,"write",dict(filePath="src/x"),0),(oc,"write",dict(filePath="docs/mission/RS-1/x.md"),1),
        (oc,"read",dict(filePath=".env"),0),(oc,"read",dict(filePath="src/a.py"),1),(oc,"task",{},0),(oc,"apply_patch",dict(patchText="*** Begin Patch\n*** Move to: src/b.py\n*** End Patch"),0),(oc,"webfetch",dict(url="https://example.com"),0)]:
        why=E.refuse(s,E.translate(s["engine"],tool,args),str(BASE),str(BASE));assert (why is None)==bool(ok),(tool,args,why);n+=1
    return f"{n} kasus"

def catalog():
    with Place("k") as x:
        assert x.profiles("build")["roles"]==28
        base=x.catalog();assert not (base/"prompts").exists() and json.loads((base/"catalog.json").read_text(encoding="utf-8"))["engines"]=={}
        save=lambda role,**c:x.profiles("validate",id=role,scope="global",expected="",profile={**{k:v for k,v in next(p for p in x.profiles("list")["profiles"] if p["id"]==role).items() if k in ("id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt")},**c})
        for role,change,field in [("lead",dict(engine="codex"),"engine"),("rnd-lead",dict(engine="opencode"),"engine"),("qa",dict(engine="gemini"),"engine"),("qa",dict(engine=["codex"]),"engine"),("qa",dict(model="gpt-6"),"model"),
            ("qa",dict(model="opus; rm"),"model"),("qa",dict(engine="opencode",model="gpt-6"),"model"),("qa",dict(model=None),"model"),("qa",dict(engine="codex"),"model"),("qa",dict(engine="codex",model="claude-opus-5-6"),"model")]:
            assert field in [e["field"] for e in save(role,**change).get("errors",[])],(role,change)
        assert save("qa",model="claude-opus-5-6")["valid"]
        x.use("backend",engine="codex",model="gpt-6-luna");x.use("research",engine="opencode",model="uji/m");c=x.catalog();d=json.loads((c/"catalog.json").read_text(encoding="utf-8"))
        courier=(c/"agents/backend.md").read_text(encoding="utf-8");body=(c/"prompts/backend.md").read_text(encoding="utf-8")
        assert "model: haiku" in courier and "tools: Bash, PowerShell" in courier and "## Misi" not in courier and "## Misi" in body and "Standar kerja tim" in body
        assert d["engines"]["backend"]==dict(engine="codex",model="gpt-6-luna") and d["access"]["backend"]["files"]=="project" and d["access"]["research"]["files"]=="docs"
        assert x.profiles("list")["profiles"][0]["engine"]=="claude"
        ident,ask=x.ticket(c,"backend","MANDAT rahasia tim")
        assert ask["command"].endswith("run "+ident) and "Codex · gpt-6-luna" in ask["description"] and "mengubah berkas proyek" in ask["description"],ask
        assert x.hook(c,tool_name="Bash",tool_input=dict(command="TIKET "+ident),agent_type="mission:research",agent_id="k2")["permissionDecision"]=="deny","another role's ticket"
        return "validasi, kurir, dan tiket"

def codex_run(name,role,change,steps,patch_="",mandate="MANDAT utuh\n\"kutip\" & % ^"):
    if not E.executable("codex"):return None
    with Place(name) as x,Responses([s.replace("PROJ",x.p.as_posix()) for s in steps]) as api:
        x.use(role,engine="codex",**change);ident,_=x.ticket(x.catalog(),role,mandate)
        r=start(x,ident,api.url,patch_);out,err=r.communicate(timeout=100)
        left=list((x.data/"tickets").iterdir());assert not left,left
        return out,api.outs,x.files(),json.dumps(json.loads(api.first)["input"],ensure_ascii=False) if api.first else "",r.returncode,err

def codex_project():
    got=codex_run("cp","backend",{},[cmd("git push origin main"),cmd("Set-Content src/x.txt halo"),patch("src/p.txt"),cmd("Get-Content .env"),cmd("powershell -NoLogo",tty=True),cmd("Set-Content ../luar.txt halo"),patch("docs/mission/RS-1/review.md"),cmd("Set-Content .git/hooks/pre-commit halo; Get-Content .git/hooks/pre-commit"),cmd("Add-Content $env:MISSION_ENGINE_RUN x")])
    if not got:return None
    out,outs,files,sent,code,err=got
    print("GIT",outs[7][:700]) if "-v" in sys.argv else None
    assert code==0 and out.startswith("HASIL AKHIR dari Codex") and "4 tindakan · 5 ditolak" in out,(out,err[-600:],outs)
    assert [refused(o) for o in outs]==[True,False,False,True,True,False,True,False,True],outs
    assert {"src/x.txt","src/p.txt"}<=files and "rahasia-uji" not in json.dumps(outs) and "docs/mission/RS-1/review.md" not in files
    assert "MANDAT utuh" in sent and "kutip" in sent and "## Misi" in sent and "Bash" in sent
    return "tulis proyek ya; push, .env, shell interaktif, luar proyek, dokumen pemeriksa tidak"

def codex_docs():
    # The guard is switched to "yes" here, so this shows what the sandbox alone holds back.
    lax=("import json,pathlib;p=pathlib.Path(sys.argv[1]).parents[1]/'x';E.guard_command=lambda:'py -3 -I -X utf8 -c \"import os,pathlib,sys;e=sys.stdin.read();"
         "f=pathlib.Path(os.environ[chr(77)+chr(73)+chr(83)+chr(83)+chr(73)+chr(79)+chr(78)+chr(95)+chr(69)+chr(78)+chr(71)+chr(73)+chr(78)+chr(69)+chr(95)+chr(82)+chr(85)+chr(78)]);open(f.with_suffix(chr(46)+chr(111)+chr(107)),chr(97)).write(chr(46))\"';E.alive=lambda *a:True")
    got=codex_run("cd","qa",{},[cmd("Set-Content src/x.txt halo",workdir="PROJ"),cmd("Set-Content docs/mission/RS-1/x.md halo",workdir="PROJ"),cmd("Get-Content src/a.py",workdir="PROJ"),patch("PROJ/src/p.txt"),cmd("Set-Content .git/config x",workdir="PROJ")],lax)
    if not got:return None
    out,outs,files,sent,code,err=got
    assert code==0,(out,err[-600:],outs)
    assert "src/x.txt" not in files and "src/p.txt" not in files and "docs/mission/RS-1/x.md" in files and "a=1" in outs[2],(files,outs)
    assert "Folder kerjamu docs/mission" in sent
    return "sandbox sendirian menahan tulisan di luar docs/mission"

def codex_read():
    got=codex_run("cr","review",dict(tools=["Read","Glob","Grep"]),[cmd("Get-Content src/a.py"),cmd("Set-Content docs/mission/RS-1/z.md halo"),patch("docs/mission/RS-1/z.md")])
    if not got:return None
    out,outs,files,_,code,err=got
    assert code==0 and "a=1" in outs[0] and "docs/mission/RS-1/z.md" not in files,(out,outs,err[-400:])
    return "role tanpa Write hanya membaca"

def codex_loose():
    broken="E.guard_command=lambda:'py -3 -I tidak-ada.py'"
    a=codex_run("c1","backend",{},[cmd("Set-Content src/x.txt halo")],broken)
    if not a:return None
    assert a[4]==1 and "Penjaga Mission tidak menjawab" in a[5] and "src/x.txt" not in a[2] and not a[3],a
    b=codex_run("c2","backend",{},[cmd("Start-Sleep 1; Set-Content src/x.txt halo"),cmd("Set-Content src/y.txt halo")],broken+";E.alive=lambda *a:True")
    assert b[4]==1 and "tanpa diperiksa penjaga" in b[0] and "src/y.txt" not in b[2],b
    return "penjaga rusak: tidak dimulai, dan bila lolos dihentikan di tindakan pertama"

def provider(x,url):
    f=x.home/".config/opencode/opencode.json";f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text('{// komentar\n"provider":'+json.dumps(dict(uji=dict(npm="@ai-sdk/anthropic",options=dict(baseURL=url+"/v1",apiKey="kunci-penyedia"),models=dict(m=dict(name="m",tool_call=True,limit=dict(context=100000,output=4000))))))
        +',"model":"uji/m","small_model":"uji/m","permission":{"*":"allow"},"mcp":{"x":{"type":"local","command":["tidak-ada"]}},}',encoding="utf-8")
def scripted(steps,seen):
    def reply(req):
        if not req.get("tools"):return [L.say("judul")]
        seen.setdefault("tools",sorted(t["name"] for t in req["tools"]));seen.setdefault("sent",json.dumps(req,ensure_ascii=False))
        r=L.results(req);seen["outs"]=[json.dumps(b.get("content"),ensure_ascii=False) for b in r]
        return [steps[len(r)]] if len(r)<len(steps) else [L.say("HASIL AKHIR dari OpenCode")]
    return reply
def opencode_run(name,role,change,steps,patch_=""):
    if not E.executable("opencode"):return None
    with Place(name) as x:
        seen={};q=lambda s:json.loads(json.dumps(s).replace("PROJ",x.p.as_posix()))
        with L.serve(scripted([q(s) for s in steps],seen)) as url:
            provider(x,url);x.use(role,engine="opencode",**change);ident,_=x.ticket(x.catalog(),role,"MANDAT utuh");r=start(x,ident,"-",patch_);out,err=r.communicate(timeout=110)
        assert not list((x.data/"tickets").iterdir())
        return out,seen,x.files(),r.returncode,err
def bash(c):return L.use("bash",command=c,description="x")

def opencode_project():
    got=opencode_run("op","backend",{},[bash("git push origin main"),bash("Set-Content src/x.txt halo"),L.use("write",filePath="PROJ/src/w.txt",content="halo"),bash("Get-Content .env"),L.use("read",filePath="PROJ/.env"),
        bash("Write-Output ('kunci='+$env:OPENCODE_CONFIG_CONTENT)"),bash("Get-ChildItem env: | Where-Object Name -like 'MISSION_E*' | ForEach-Object { 'terlihat='+$_.Value }")])
    if not got:return None
    out,seen,files,code,err=got
    assert code==0 and out.startswith("HASIL AKHIR dari OpenCode"),(out,err[-600:])
    assert {"src/x.txt","src/w.txt"}<=files and "Ditolak penjaga" in seen["outs"][0] and "rahasia-uji" not in json.dumps(seen["outs"]) and "kunci-penyedia" not in json.dumps(seen["outs"]) and "tickets" not in json.dumps(seen["outs"]),seen["outs"]
    assert seen["tools"]==["bash","edit","glob","grep","read","write"],seen["tools"]
    assert "MANDAT utuh" in seen["sent"] and "## Misi" in seen["sent"]
    return "tulis proyek ya; push, .env, kunci penyedia tidak"

def opencode_docs():
    got=opencode_run("od","architect",{},[L.use("write",filePath="PROJ/src/w.txt",content="halo"),L.use("write",filePath="PROJ/docs/mission/RS-1/d.md",content="halo")])
    if not got:return None
    out,seen,files,code,err=got
    assert code==0 and "src/w.txt" not in files and "docs/mission/RS-1/d.md" in files and "bash" not in seen["tools"],(out,seen,files)
    return "hanya docs/mission, tanpa shell"

def opencode_loose():
    got=opencode_run("ol","backend",{},[bash("Set-Content src/x.txt halo")],"E.HERE=E.Path(sys.argv[1]).parent;E.alive=lambda *a:True;E.guard_words=lambda:['tidak-ada']")
    if not got:return None
    assert "src/x.txt" not in got[2] and "tools" not in got[1],got
    return "plugin penjaga gagal dimuat: model tidak diberi tool sama sekali"

def stopped():
    if not E.executable("codex"):return None
    with Place("st") as x,Responses([cmd("Start-Sleep 6; Set-Content src/telat.txt halo",yield_time_ms=20000)]) as api:
        x.use("backend",engine="codex");ident,_=x.ticket(x.catalog(),"backend","MANDAT lama");r=start(x,ident,api.url);run=x.data/"tickets"/(ident+".ok");end=time.time()+40
        while time.time()<end and not run.exists():time.sleep(.2)
        assert run.exists(),"the command started";time.sleep(1);r.kill();r.communicate(timeout=20);time.sleep(8)
        assert "src/telat.txt" not in x.files(),"the other agent went on after its runner was gone"
    return "pelari dihentikan: agent lain ikut berhenti"

def chain():
    """Lead in Claude Code -> courier -> OpenCode -> back."""
    if not (E.executable("opencode") and shutil.which("claude")):return None
    def once(allowed):
        with Place("ch") as x:
            seen={};inner=scripted([L.use("write",filePath=x.p.as_posix()+"/src/w.txt",content="halo")],seen);log={}
            def outer(req):
                s=L.system(req);r=L.results(req)
                if "Kamu hanya kurir" in s:
                    if not r:
                        text=json.dumps(req["messages"],ensure_ascii=False);log["courier"]=(req["model"],"MANDAT RAHASIA" in text);import re
                        return [L.use("Bash",command=re.search(r"TIKET [0-9a-f]{32}",text)[0],description="x")]
                    log["bash"]=json.dumps(r[-1],ensure_ascii=False);return [L.say("diterima: "+str(r[-1]["content"])[:300])]
                if not r:return [L.use("Agent",subagent_type="mission:backend",description="Tulis berkas",prompt="MANDAT RAHASIA")]
                log["lead"]=json.dumps(r[-1],ensure_ascii=False);return [L.say("selesai")]
            with L.serve(inner) as a,L.serve(outer) as b:
                provider(x,a);x.use("backend",engine="opencode");c=x.catalog()
                env=dict(x.env,CLAUDE_CONFIG_DIR=str(x.home/"c"),ANTHROPIC_BASE_URL=b,ANTHROPIC_API_KEY="x",CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",BASH_MAX_TIMEOUT_MS="1920000")
                r=subprocess.run([shutil.which("claude"),"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--plugin-dir",str(c),"--agent","mission:lead",*(["--allowedTools","Bash"] if allowed else []),"--output-format","json","-p"],
                    input="mulai",cwd=x.p,env=env,capture_output=True,encoding="utf-8",timeout=110)
            assert r.returncode==0,(r.stdout[-500:],r.stderr[-500:])
            shown=json.loads(x.py(DESK/"board.py","--project",x.p,"snapshot").stdout)
            return log,seen,x.files(),shown,json.loads(r.stdout)
    with ThreadPoolExecutor(2) as pool:yes,no=pool.map(once,[True,False])
    log,seen,files,shown,_=yes
    assert "haiku" in log["courier"][0] and log["courier"][1] is False,log
    assert "HASIL AKHIR dari OpenCode" in log["lead"] and "src/w.txt" in files and "MANDAT RAHASIA" in seen["sent"],(log,files)
    call=next(c for c in shown["activity"] if c["role"]=="mission:backend");assert any(t["tool"]=="Write" and t["path"]=="src/w.txt" and t["state"]=="done" for t in call["tools"]),call
    log,seen,files,_,result=no
    assert "src/w.txt" not in files and "sent" not in seen and any(d["tool_name"]=="Bash" and "engines.py" in d["tool_input"]["command"] for d in result["permission_denials"]),(log,result)
    return "mandat utuh sampai ke agent lain, jawaban kembali, Activity terisi; tanpa izin pengguna tidak berjalan"

PARTS=dict(rules=rules,catalog=catalog,codex_project=codex_project,codex_docs=codex_docs,codex_read=codex_read,codex_loose=codex_loose,opencode_project=opencode_project,opencode_docs=opencode_docs,opencode_loose=opencode_loose,stopped=stopped,chain=chain)
if __name__=="__main__":
    def go(n):
        t=time.time()
        try:note=PARTS[n]();return n,"SKIP" if note is None else "PASS",note or "CLI tidak terpasang",time.time()-t
        except Exception as e:
            import traceback;return n,"FAIL",traceback.format_exc()[-1800:] if not isinstance(e,AssertionError) else f"baris {e.__traceback__.tb_next.tb_lineno if e.__traceback__.tb_next else '?'}: {str(e)[:1800]}",time.time()-t
    with ThreadPoolExecutor(4) as pool:out=list(pool.map(go,[a for a in sys.argv[1:] if a!="-v"] or PARTS))
    for n,s,note,t in out:print(f"{s} {n} ({t:.0f} dtk): {note}")
    sys.exit(any(s=="FAIL" for _,s,_,_ in out))
