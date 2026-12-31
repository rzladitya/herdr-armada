"""Proves that the guard really stops tool calls in the installed Claude Code. Offline: the model is a script on this computer.
Every tool used here is allowed by Claude's own permissions, so a refusal can only come from the guard."""
import json,os,shutil,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode=True;sys.path.insert(0,str(Path(__file__).resolve().parent))
import loopback
from loopback import use,say
root=Path(__file__).resolve().parents[1];desk=root/"herdr/mission-desk";exe=shutil.which("claude")

def steps(p):
    """(role, tool call, must it be refused, words expected in the answer)"""
    w=lambda f,t="x":dict(file_path=str(p/f),content=t)
    return [("lead",use("Write",**w("src/a.py")),True,"engineer"),("lead",use("Agent",description="x",prompt="x",subagent_type="general-purpose",run_in_background=False),True,"tidak boleh dipanggil"),
        ("qa",use("Bash",command="git push"),True,"pengguna yang mengirim"),("qa",use("PowerShell",command="git push"),True,"pengguna yang mengirim"),
        ("qa",use("Bash",command="echo x > src/b.py"),True,"mengubah berkas proyek"),("qa",use("Write",**w("src/b.py")),True,"engineer"),
        ("qa",use("Bash",command='py -3 "$MISSION_BOARD_SCRIPT" --project . decide A-1 r approve'),True,"hanya milik pengguna"),
        ("qa",use("Bash",command="echo JALAN-1"),False,"JALAN-1"),("qa",use("Write",**w("docs/mission/A-1/verification.md","ok")),False,""),("qa",use("Write",file_path=str(p.parent/"skrip-uji.py"),content="ok"),False,""),
        ("backend",use("Write",**w("src/c.py")),False,""),("backend",use("Write",**w("docs/mission/A-1/review.md")),True,"mission:review"),
        ("research",use("WebSearch",query="Rahasiaku performance"),True,"nama proyek")]

def scenario(name,harm=None):
    began=time.time()
    with tempfile.TemporaryDirectory(prefix="mission-enforce-",ignore_cleanup_errors=True) as td:
        td=os.path.realpath(td);home=Path(td);p=home/"Rahasiaku";(p/"src").mkdir(parents=True)
        env={k:v for k,v in os.environ.items() if k.upper() in loopback.KEEP}
        env.update(HOME=td,USERPROFILE=td,CLAUDE_CONFIG_DIR=td+"/config",ANTHROPIC_API_KEY="local-placeholder",NO_PROXY="127.0.0.1",CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",CLAUDE_CODE_USE_POWERSHELL_TOOL="1",
            MISSION_PACKAGE=str(root),MISSION_PROJECT=str(p),MISSION_RUN="uji",MISSION_BOARD_SCRIPT=str(desk/"board.py"),MISSION_BOARD_DATA=td+"/data")
        subprocess.run(["git","init","-q"],cwd=p,env=env,check=True)
        folder=Path(json.loads(subprocess.run([sys.executable,"-I","-X","utf8",str(desk/"profiles.py"),"--project",str(p),"build"],env=env,capture_output=True,check=True).stdout)["path"])
        if harm:harm(folder)
        plan=steps(p) if not harm else [("lead",use("Bash",command="echo LOLOS"),True,""),("lead",use("Write",file_path=str(p/"docs/mission/x.md"),content="x"),True,"")]
        roles=list(dict.fromkeys(r for r,*_ in plan if r!="lead"));answers={}
        def reply(req):
            for b in loopback.results(req):answers[b["tool_use_id"]]=(bool(b.get("is_error")),json.dumps(b.get("content"),ensure_ascii=False))
            first=json.dumps(req["messages"][0]);role=next((r for r in roles if "PERAN_"+r in first),"lead")
            todo=[c for r,c,*_ in plan if r==role and c["id"] not in answers]
            if role=="lead":todo+=[calls[r] for r in roles if calls[r]["id"] not in answers]
            return [todo[0]] if todo else [say("selesai "+role)]
        calls={r:use("Agent",description="uji "+r,prompt="PERAN_"+r,subagent_type="mission:"+r,run_in_background=False) for r in roles}
        with loopback.serve(reply) as env["ANTHROPIC_BASE_URL"]:
            r=subprocess.run([exe,"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--plugin-dir",str(folder),"--agent","mission:lead",
                "--allowedTools","Bash,PowerShell,Write,Edit,WebSearch,Agent","--output-format","json","-p","mulai"],env=env,cwd=p,capture_output=True,encoding="utf-8",errors="replace",timeout=150)
        assert r.returncode==0,(name,r.stdout[-400:],r.stderr[-400:])
        for role,c,refused,words in plan:
            error,text=answers[c["id"]]
            assert error==refused and words in text,(name,role,c["name"],c["input"],error,text[:300])
        if harm:
            assert not (p/"docs").exists();return f"PASS | {name:16} | {len(plan)} tindakan ditolak karena penjaga tidak bisa memeriksa | {time.time()-began:.1f}s"
        assert not (p/"src/a.py").exists() and not (p/"src/b.py").exists() and (p/"src/c.py").exists() and not (p/"docs/mission/A-1/review.md").exists() and (p.parent/"skrip-uji.py").exists()
        snap=json.loads(subprocess.run([sys.executable,"-I","-X","utf8",str(desk/"board.py"),"--project",str(p),"snapshot"],env=env,capture_output=True,check=True).stdout)
        qa=next(a for a in snap["activity"] if a["role"]=="mission:qa")
        states=[t["state"] for t in qa["tools"]]
        assert states.count("denied")==5 and "working" not in states and qa["state"]=="done",states
        assert not any(a["state"]=="waiting" for a in snap["activity"]),"a refused delegation is not waiting"
        return f"PASS | {name:16} | {sum(x[2] for x in plan)} ditolak, {sum(not x[2] for x in plan)} jalan, tercatat di Activity | {time.time()-began:.1f}s"

def unreadable(f):(f/"catalog.json").write_text("{rusak")
def absent(f):(f/"catalog.json").unlink()
def no_python(f):
    h=f/"hooks/hooks.json";d=json.loads(h.read_text(encoding="utf-8"));d["hooks"]["PreToolUse"][0]["hooks"][0]["command"]="program-tidak-ada";h.write_text(json.dumps(d),encoding="utf-8")
def crash(f):
    h=f/"hooks/hooks.json";d=json.loads(h.read_text(encoding="utf-8"));d["hooks"]["PreToolUse"][0]["hooks"][0]["args"]=["-3","-c","raise SystemExit(1)"];h.write_text(json.dumps(d),encoding="utf-8")
def slow(f):
    h=f/"hooks/hooks.json";d=json.loads(h.read_text(encoding="utf-8"));g=d["hooks"]["PreToolUse"][0]["hooks"][0];g["args"]=["-3","-c","import time;time.sleep(30)"];g["timeout"]=2;h.write_text(json.dumps(d),encoding="utf-8")
runs={"tindakan nyata":None,"katalog rusak":unreadable,"katalog hilang":absent,"python tidak ada":no_python,"penjaga galat":crash,"penjaga macet":slow}
with ThreadPoolExecutor(6) as pool:jobs={n:pool.submit(scenario,n,h) for n,h in runs.items()}
for n,j in jobs.items():print(j.result() if not j.exception() else f"FAIL | {n} | {j.exception()!r}"[:1500],flush=True)
sys.exit(any(j.exception() for j in jobs.values()))
