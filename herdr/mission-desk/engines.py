"""Runs one Mission role in another coding agent, under the same guard as Claude Code. Local only. Python >=3.9.

The session itself always runs in Claude Code. A role set to Codex or OpenCode appears there as a small courier:
  1. The hook takes the Lead's mandate out of the Agent call and leaves a ticket (handover).
  2. The courier may only hand that ticket in. The hook turns it into the command below, which Claude Code still asks about.
  3. `engines.py run <ticket>` starts the other CLI. Every tool call there goes through `engines.py guard`.
Nothing runs unchecked: OpenCode starts with every tool denied until the guard plugin loads, and Codex, which ignores a
broken hook, is tested first and stopped as soon as an action appears that the guard did not allow.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid

HERE=Path(__file__).resolve().parent
ENGINES={"claude":"Claude Code","codex":"Codex","opencode":"OpenCode"}
CLAUDE=("inherit","fable","opus","sonnet","haiku")
MODEL=re.compile(r"[A-Za-z0-9][\w.:/@+\[\]-]{0,99}")
MINUTES=30
TICKET=re.compile(r"\s*TIKET ([0-9a-f]{32})\s*")
NT=os.name=="nt"
# Reading these would send them to the model provider.
PRIVATE=re.compile(r"""(?:^|[\\/\s"'`=(:])(?:\.env(?:\.(?!example\b|sample\b|template\b)[\w.-]+)?|\.netrc|\.npmrc|\.pypirc|id_(?:rsa|dsa|ecdsa|ed25519)
    |credentials\.json|[\w.-]+\.(?:pem|pfx|p12)|\.(?:ssh|aws|azure|kube|gnupg|codex|claude|gemini|qwen)(?=[\\/]))(?=$|[\\/\s"'`;,|&)])""",re.I|re.X)


def storage():
    return Path(os.environ.get("MISSION_BOARD_DATA",str(Path.home()/".herdr-mission")))


def sibling(name):
    sys.dont_write_bytecode=True
    if str(HERE) not in sys.path:
        sys.path.insert(0,str(HERE))
    return __import__(name)


# ---- What is installed

def executable(engine):
    """The real program. npm puts a .cmd in front of it, and quotes in our options would not survive that."""
    found=shutil.which(engine)
    if not found or not NT or found.lower().endswith(".exe"):
        return found
    home=Path(found).parent/"node_modules"/{"codex":"@openai/codex","opencode":"opencode-ai"}.get(engine,engine)
    return next((str(p) for p in sorted(home.rglob(engine+".exe"))),None)


def models(engine):
    """[[id,label],...] as the CLI itself reports them. No model is called."""
    exe=executable(engine)
    if not exe:
        return []
    ask=[exe,"debug","models"] if engine=="codex" else [exe,"models"]
    r=subprocess.run(ask,capture_output=True,encoding="utf-8",errors="replace",timeout=60,cwd=Path.home())
    if engine=="codex":
        return [[m["slug"],m.get("display_name") or m["slug"]] for m in json.loads(r.stdout)["models"] if m.get("visibility")=="list"]
    return [[m,m] for m in map(str.strip,r.stdout.splitlines()) if "/" in m and MODEL.fullmatch(m)]


def known(refresh=False):
    """Choices for the Agent Manager. The lists are cached, because asking a CLI takes seconds."""
    file=storage()/"engines.json"
    try:
        cache=json.loads(file.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        cache={}
    others=[e for e in ENGINES if e!="claude"]
    if refresh:
        def ask(e):
            try:
                found=models(e)
            except (OSError,ValueError,KeyError,subprocess.TimeoutExpired):
                found=[]
            # A CLI that does not answer now keeps the list it gave before.
            cache[e]=dict(at=int(time.time()*1000),models=found or cache.get(e,{}).get("models",[]))
        jobs=[threading.Thread(target=ask,args=(e,)) for e in others]
        for j in jobs:
            j.start()
        for j in jobs:
            j.join()
        file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        file.write_text(json.dumps(cache,ensure_ascii=False),encoding="utf-8")
    label={"inherit":"Inherit · ikut sesi"}
    return [dict(id="claude",label=ENGINES["claude"],installed=True,at=1,models=[[m,label.get(m,m.capitalize())] for m in CLAUDE])]+[
        dict(id=e,label=ENGINES[e],installed=bool(shutil.which(e)),at=cache.get(e,{}).get("at",0),
             models=[["inherit","Bawaan "+ENGINES[e]]]+cache.get(e,{}).get("models",[])) for e in others]


def describe(chosen):
    return ENGINES[chosen["engine"]]+" · "+("model bawaan" if chosen["model"]=="inherit" else chosen["model"])


# ---- From Claude Code to the ticket

COURIER="""Kamu hanya kurir untuk {name}. Peran itu dikerjakan oleh {engine} di luar percakapan ini.

1. Pesan yang kamu terima berisi satu baris TIKET. Panggil tool Bash satu kali dengan baris itu persis sebagai command.
2. Tunggu sampai selesai, lalu kembalikan keluarannya kata demi kata sebagai jawaban akhirmu, tanpa menambah atau meringkas.

Bila perintah gagal, ditolak, atau kosong, kembalikan BLOCKED beserta pesan aslinya. Jangan mengerjakan tugasnya sendiri dan jangan mencoba perintah lain."""


def handover(event,catalog):
    """(new tool input, reason to refuse). Both None when the call has nothing to do with another agent code."""
    engines=catalog.get("engines",{})
    tool,args=event.get("tool_name"),event.get("tool_input")
    folder=storage()/"tickets"
    if tool in ("Agent","Task"):
        role=str(args.get("subagent_type") or "").split(":")[-1]
        if role not in engines:
            return None,None
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        for old in folder.iterdir():
            if time.time()-old.stat().st_mtime>86400:
                old.unlink(missing_ok=True)
        ticket=uuid.uuid4().hex
        (folder/(ticket+".json")).write_text(json.dumps(dict(role=role,prompt=str(args.get("prompt") or ""),**engines[role]),ensure_ascii=False),encoding="utf-8")
        return dict(args,prompt="TIKET "+ticket,run_in_background=False),None
    role=str(event.get("agent_type") or "").split(":")[-1]
    if role not in engines:
        return None,None
    found=TICKET.fullmatch(str(args.get("command") or "")) if tool in ("Bash","PowerShell") else None
    file=folder/(found[1]+".json") if found else None
    if not file or not file.is_file():
        return None,"Kurir hanya boleh menyerahkan satu tiket yang belum dipakai. Kembalikan BLOCKED beserta pesan ini."
    ticket=json.loads(file.read_text(encoding="utf-8"))
    if ticket["role"]!=role:
        return None,"Tiket ini untuk peran lain."
    access=catalog["access"][role]
    ticket.update(agent=event.get("agent_id"),access=access,names=catalog["names"],writes=catalog["writes"],delegates=catalog["delegates"],
                  body=(Path(catalog["folder"])/"prompts"/(role+".md")).as_posix())
    file.write_text(json.dumps(ticket,ensure_ascii=False),encoding="utf-8")
    what={"project":"boleh mengubah berkas proyek","docs":"hanya menulis di docs/mission","read":"hanya membaca"}[access["files"]]
    return dict(args,command=f'py -3 -I -X utf8 "{(HERE/"engines.py").as_posix()}" run {found[1]}',timeout=(MINUTES+1)*60000,run_in_background=False,
                description=f"{catalog['names'][role]} lewat {describe(ticket)}, {what}"),None


# ---- The guard inside the other CLI

def translate(engine,tool,args):
    """The same call in Claude Code's words, one entry per file or command. None means a tool we do not know."""
    shell="PowerShell" if NT else "Bash"
    patch=args.get("patchText") or args.get("command") if tool in ("apply_patch","patch") else None
    if patch is not None:
        files=re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$",str(patch),re.M)
        return [("Edit",dict(file_path=f)) for f in files] or None
    if tool in ("Bash","bash"):
        return [(shell,dict(command=str(args.get("command") or "")))]
    if engine=="codex":
        return [] if tool in ("update_plan","view_image","create_goal","get_goal","update_goal") else None
    path=args.get("filePath") or args.get("path")
    known={"read":("Read",dict(file_path=path)),"write":("Write",dict(file_path=path)),"edit":("Edit",dict(file_path=path)),
           "glob":("Glob",dict(pattern=args.get("pattern"),path=path)),"grep":("Grep",dict(pattern=args.get("pattern"),path=path)),
           "webfetch":("WebFetch",dict(url=args.get("url")))}
    return [known[tool]] if tool in known else [] if tool in ("invalid","todowrite","todoread") else None


def refuse(state,actions,cwd,root):
    guard=sibling("guard")
    if actions is None:
        return "Tool ini tidak dikenal penjaga Mission."
    for tool,args in actions:
        if tool not in state["access"]["tools"]:
            return f"Peranmu tidak memiliki tool {tool}."
        touched=[args.get("command") or "",args.get("file_path") or "",args.get("path") or "",args.get("pattern") or "" if tool=="Glob" else ""]
        if any(PRIVATE.search(t) for t in touched):
            return "Berkas ini bisa berisi rahasia. Isinya tidak boleh dikirim ke penyedia model."
        if tool in ("Bash","PowerShell"):
            for words,_ in guard.calls(args["command"],tool=="PowerShell"):
                run=guard.program(words)
                if run and guard.name(run[0]) in guard.SHELLS|{"wsl"}:
                    rest=[w.lower() for w in run[1:]]
                    # Later input to an open shell reaches no guard, so only shells that run one command and end may start.
                    if {"-noexit","/k","-i","-s","-"}&set(rest) or not any(re.fullmatch(r"-\w*c|/c|-c\w*|-f(ile)?|-e(ncodedcommand)?",w) or not w.startswith(("-","/")) for w in rest):
                        return "Shell interaktif tidak boleh dibuka. Jalankan perintahnya langsung."
        reason=guard.check(dict(agent_type="mission:"+state["role"],tool_name=tool,tool_input=args,cwd=cwd),state,root)
        if reason:
            return reason
    return None


def guarding():
    """Called for every tool call of the other CLI. Any failure in here refuses the call."""
    event=json.loads(sys.stdin.buffer.read(16*1024*1024))
    file=Path(os.environ["MISSION_ENGINE_RUN"])
    state=json.loads(file.read_text(encoding="utf-8"))
    args=event.get("tool_input") if isinstance(event.get("tool_input"),dict) else {}
    actions=translate(state["engine"],event.get("tool_name"),args)
    kind,reason=event["hook_event_name"],None
    if kind=="PreToolUse":
        reason=refuse(state,actions,event.get("cwd") or state["project"],state["project"])
        if reason or actions:
            with open(file.with_suffix(".no" if reason else ".ok"),"a",encoding="utf-8") as f:
                f.write(".")
        if reason:
            print(json.dumps(dict(hookSpecificOutput=dict(hookEventName=kind,permissionDecision="deny",permissionDecisionReason=reason)),ensure_ascii=False))
    if state.get("agent") and actions:
        try:
            tool,shown=actions[0]
            sibling("board").record_hook(dict(hook_event_name=kind,agent_type="mission:"+state["role"],agent_id=state["agent"],tool_name=tool,
                tool_input=shown,tool_use_id=re.sub(r"[^\w-]","-",str(event.get("tool_use_id")))[:128]),denied=bool(reason))
        except Exception:
            print("Mission Activity: peristiwa tidak tersimpan.",file=sys.stderr)
    return 0


# ---- Starting the other CLI

def config_toml():
    """The person's own Codex defaults. The rest of that file (MCP servers, hooks, projects) stays out of the run."""
    try:
        import tomllib
        return tomllib.loads((Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"config.toml").read_text(encoding="utf-8"))
    except (ImportError,OSError,ValueError):
        return {}


def codex(state,exe):
    own,q,project=config_toml(),json.dumps,Path(state["project"])
    files=state["access"]["files"]
    work=project/"docs/mission" if files=="docs" else project
    work.mkdir(parents=True,exist_ok=True)
    hook=f'[{{matcher="",hooks=[{{type="command",command={q(guard_command())},timeout=30}}]}}]'
    set_=["approval_policy=\"never\"","web_search=\"disabled\"","skills.include_instructions=false","agents.enabled=false",
          f"hooks.PreToolUse={hook}",f"hooks.PostToolUse={hook}"]
    set_+=[f"features.{f}=false" for f in ("apps","plugins","multi_agent","multi_agent_v2","image_generation","browser_use","computer_use","in_app_browser","unified_exec_tty")]
    if NT:
        set_.append("windows.sandbox="+q((own.get("windows") or {}).get("sandbox","unelevated")))
    if files=="read":
        set_.append('sandbox_mode="read-only"')
    else:
        set_+=['default_permissions="mission"',f'permissions.mission.filesystem={{":root"="read",":tmpdir"="write",{q(str(work))}="write"}}',
               "permissions.mission.network.enabled=false"]
    model=state["model"] if state["model"]!="inherit" else own.get("model")
    if own.get("model_reasoning_effort"):
        set_.append("model_reasoning_effort="+q(own["model_reasoning_effort"]))
    cmd=[exe,"exec","--strict-config","--ignore-user-config","--ignore-rules","--ephemeral","--json","--skip-git-repo-check","--dangerously-bypass-hook-trust",
         "-C",str(work)]+(["-m",model] if model else [])
    return cmd+[y for x in set_ for y in ("-c",x)]+["-"],work,{}


def loose_json(path):
    """opencode.jsonc allows comments and trailing commas."""
    try:
        text=path.read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    text=re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/',lambda m:m[1] or "",text,flags=re.S)
    return json.loads(re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])',lambda m:m[1] or "",text,flags=re.S) or "{}")


def opencode(state,exe):
    base=Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"opencode"
    own={}
    for name in ("config.json","opencode.json","opencode.jsonc"):
        own.update(loose_json(base/name))
    model=state["model"] if state["model"]!="inherit" else own.get("model")
    agent=dict(mode="primary",**({"model":model} if model else {}),**({"steps":state["access"]["turns"]} if state["access"]["turns"] else {}))
    # Providers come from the person's own setup. Their MCP servers, plugins, instructions and permissions do not.
    config={k:own[k] for k in ("provider","disabled_providers","enabled_providers","small_model") if k in own}
    config.update(share="disabled",autoupdate=False,permission={"*":"deny"},agent={"mission":agent},plugin=[(HERE.parents[1]/"opencode").as_uri()])
    has=set(state["access"]["tools"])
    temp=os.path.realpath(os.environ.get("TEMP") or "/tmp")
    allow={"*":"deny"}
    for mine,theirs in (("Glob","glob"),("Grep","grep"),("WebFetch","webfetch"),("Write","edit"),("Edit","edit"),("Bash","bash"),("PowerShell","bash")):
        if mine in has:
            allow[theirs]="allow"
    if "Read" in has:
        allow["read"]={"*":"allow","*.env":"deny","*.env.*":"deny","*.env.example":"allow"}
    allow["external_directory"]={"*":"deny",temp+os.sep+"*":"allow",temp.replace("\\","/")+"/*":"allow"}
    empty=storage()/"opencode"
    empty.mkdir(mode=0o700,parents=True,exist_ok=True)
    env=dict(OPENCODE_CONFIG_CONTENT=json.dumps(config),XDG_CONFIG_HOME=str(empty),MISSION_XDG=os.environ.get("XDG_CONFIG_HOME",""),
             MISSION_ENGINE_ALLOW=json.dumps(allow),MISSION_ENGINE_GUARD=json.dumps(guard_words()),
             **{"OPENCODE_DISABLE_"+k:"1" for k in ("PROJECT_CONFIG","CLAUDE_CODE","EXTERNAL_SKILLS","AUTOUPDATE","SHARE")})
    return [exe,"run","--agent","mission","--dir",state["project"],"--format","json"],Path(state["project"]),env


def guard_words():
    return (["py","-3"] if NT else [sys.executable])+["-I","-X","utf8",(HERE/"engines.py").as_posix(),"guard"]


def guard_command():
    return " ".join('"'+w+'"' if "/" in w else w for w in guard_words())


def alive(env,project):
    """Codex runs on when a hook is broken, so the guard first has to refuse something it always refuses."""
    event=dict(hook_event_name="PreToolUse",tool_name="Bash",tool_input=dict(command="git push"),tool_use_id="uji",cwd=str(project))
    r=subprocess.run(guard_command() if NT else guard_words(),input=json.dumps(event).encode(),capture_output=True,env=env,timeout=30)
    return r.returncode==0 and b'"deny"' in r.stdout


def together():
    """Ties everything started from here to this process. Esc in Claude Code then stops the other agent as well."""
    if not NT:
        return
    import ctypes
    from ctypes import wintypes as w
    class Basic(ctypes.Structure):
        _fields_=[("a",ctypes.c_int64),("b",ctypes.c_int64),("flags",w.DWORD),("c",ctypes.c_size_t),("d",ctypes.c_size_t),("e",w.DWORD),
                  ("f",ctypes.c_size_t),("g",w.DWORD),("h",w.DWORD)]
    class Extended(ctypes.Structure):
        _fields_=[("basic",Basic),("io",ctypes.c_uint64*6),("m",ctypes.c_size_t*4)]
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.CreateJobObjectW.restype=k.GetCurrentProcess.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    job,info=k.CreateJobObjectW(None,None),Extended()
    info.basic.flags=0x2000  # kill on close; the handle stays open until this process ends
    if not (k.SetInformationJobObject(job,9,ctypes.byref(info),ctypes.sizeof(info)) and k.AssignProcessToJobObject(job,k.GetCurrentProcess())):
        raise OSError("Proses tidak dapat dikelompokkan, jadi agent lain tidak dimulai.")


def stop(process):
    if NT:
        subprocess.run(["taskkill","/T","/F","/PID",str(process.pid)],capture_output=True)
    else:
        process.kill()


def briefing(state,prompt):
    """What differs from Claude Code, then the role, then the mandate."""
    engine,files=state["engine"],state["access"]["files"]
    lines=[f"Kamu berjalan di {ENGINES[engine]}, bukan di Claude Code. Folder proyek: {state['project']}.",
           "Nama tool di bawah (Read, Glob, Grep, Write, Edit, Bash) berarti kemampuan yang sama dengan tool yang kamu punya."+(" Shell-nya Windows PowerShell 5.1." if NT else ""),
           "Penjaga Mission memeriksa setiap tindakan sebelum dijalankan. Kamu tidak dapat memanggil agent lain.",
           "Tidak ada yang menjawab pertanyaan di tengah jalan. Bila masukan wajib kurang, akhiri dengan BLOCKED beserta yang kurang."]
    if engine=="codex":
        lines+=["Web dan jaringan tidak tersedia, dan shell interaktif ditolak.",
                "Ubah, buat, dan hapus berkas dengan apply_patch, bukan lewat shell. Codex sendiri menolak hapus paksa seperti Remove-Item -Recurse atau -Force. "
                "Biarkan cache tes (misalnya __pycache__) dan sebutkan di laporan; itu bukan alasan untuk BLOCKED."]
        if files=="docs":
            lines.append("Folder kerjamu docs/mission, karena hanya folder itu dan folder temp yang bisa ditulis. Pakai workdir folder proyek untuk membaca kode dan menjalankan tes.")
    return "## Lingkungan\n\n"+"\n".join("- "+x for x in lines)+"\n\n"+Path(state["body"]).read_text(encoding="utf-8").strip()+"\n\n## Mandat dari Lead\n\n"+prompt+"\n"


def outcome(engine,events):
    """(final answer, error message) from the CLI's own event stream."""
    text,error=[],None
    for e in events:
        if engine=="codex":
            item=e.get("item") or {}
            if e["type"]=="item.completed" and item.get("type")=="agent_message":
                text=[item.get("text") or ""]
            elif e["type"] in ("turn.failed","error"):
                error=(e.get("error") or {}).get("message") or e.get("message") or error or "tanpa keterangan"
            elif e["type"]=="turn.completed":
                error=None
        else:
            part=e.get("part") or {}
            if e.get("type")=="tool_use":
                text=[]
            elif e.get("type")=="text":
                text.append(part.get("text") or "")
            elif e.get("type")=="error":
                raw=e.get("error") or {}
                error=(raw.get("data") or {}).get("message") or raw.get("name") or "tanpa keterangan"
    return "\n".join(t for t in text if t.strip()).strip(),error


def run(ident):
    if not re.fullmatch(r"[0-9a-f]{32}",ident):
        raise ValueError("Tiket tidak valid.")
    file=storage()/"tickets"/(ident+".json")
    state=json.loads(file.read_text(encoding="utf-8"))
    # The mandate is only on disk between the two hooks.
    file.unlink()
    prompt=state.pop("prompt")
    state["project"]=os.path.realpath(os.environ["MISSION_PROJECT"])
    engine,label=state["engine"],describe(state)
    exe=executable(engine)
    if not exe:
        raise ValueError(f"{ENGINES[engine]} tidak ditemukan di komputer ini.")
    file=file.with_suffix(".run")
    file.write_text(json.dumps(state,ensure_ascii=False),encoding="utf-8")
    count=lambda kind:file.with_suffix(kind).stat().st_size if file.with_suffix(kind).exists() else 0
    try:
        cmd,cwd,extra=(codex if engine=="codex" else opencode)(state,exe)
        env=dict(os.environ,MISSION_ENGINE_RUN=str(file),**extra)
        if not alive(dict(env,MISSION_RUN=""),state["project"]):
            raise ValueError("Penjaga Mission tidak menjawab, jadi agent tidak dimulai.")
        file.with_suffix(".no").unlink(missing_ok=True)
        together()
        began,late,events,started,loose=time.time(),[],[],0,False
        p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=cwd,env=env,encoding="utf-8",errors="replace")
        timer=threading.Timer(MINUTES*60,lambda:(late.append(1),stop(p)))
        timer.daemon=True
        timer.start()
        noise=[]
        reader=threading.Thread(target=lambda:noise.extend(p.stderr.read().splitlines()[-40:]),daemon=True)
        reader.start()
        try:
            p.stdin.write(briefing(state,prompt))
            p.stdin.close()
        except OSError:
            pass  # it ended early; the reason is in its output
        for line in p.stdout:
            try:
                e=json.loads(line)
            except ValueError:
                continue
            events.append(e)
            if engine=="codex" and e.get("type")=="item.started" and (e.get("item") or {}).get("type") in ("command_execution","file_change","mcp_tool_call","web_search"):
                started+=1
                if started>count(".ok"):
                    loose=True
                    stop(p)
                    break
        p.wait()
        timer.cancel()
        reader.join(5)
        text,error=outcome(engine,events)
        if loose:
            error="satu tindakan berjalan tanpa diperiksa penjaga, jadi agent dihentikan. Periksa perubahan terakhir di proyek"
        elif late:
            error=f"batas {MINUTES} menit habis, agent dihentikan. Pekerjaan bisa baru sebagian"
        elif not error and not text:
            error=next((x.strip() for x in reversed(noise) if x.strip()),f"selesai tanpa jawaban (kode {p.returncode})")[:600]
        took=int(time.time()-began)
        foot=f"[{label} · {took//60} mnt {took%60} dtk · {count('.ok')} tindakan · {count('.no')} ditolak penjaga]"
        if error:
            print(f"BLOCKED. {ENGINES[engine]}: {error}."+("\n\nJawaban sebelum berhenti:\n"+text if text else "")+"\n\n"+foot)
            return 1
        print(text+"\n\n"+foot)
        return 0
    finally:
        for kind in (".run",".ok",".no"):
            file.with_suffix(kind).unlink(missing_ok=True)


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if sys.argv[1:2]==["guard"]:
        try:
            sys.exit(guarding())
        except Exception as exc:
            print(f"Penjaga Mission tidak dapat memeriksa tindakan ini, jadi tindakan ditolak. {type(exc).__name__}: {exc}"[:400],file=sys.stderr)
            sys.exit(2)
    try:
        sys.exit(run(sys.argv[2]))
    except (ValueError,KeyError,IndexError,OSError,subprocess.TimeoutExpired) as exc:
        print("BLOCKED. "+(str(exc) or type(exc).__name__))
        sys.exit(1)
