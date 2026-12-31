"""Agent Manager service: layered profiles, validation, history and catalog builds. Local only. Python >=3.9.

Layers, last one wins per role:  package default  <  global  <  project override.
A session never reads these tables. It loads an immutable catalog folder built when it starts.
"""
import argparse
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time
import uuid

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
import engines

TOOLS=("Read","Glob","Grep","Write","Edit","Bash","PowerShell","WebSearch","WebFetch","Agent","TaskStop","SendMessage")
WRITES=("project","docs")
ID=re.compile(r"[a-z](?:[a-z0-9]|-(?=[a-z0-9])){1,38}")
REF=re.compile(r"mission:([a-z][a-z0-9]*(?:-[a-z0-9]+)*)")
LEAD="lead"
CATALOG="{{katalog}}"
NAME="{{nama}}"
STANDARD="{{standar}}"
FIELDS=("id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt")


class Rejected(ValueError):
    def __init__(self,errors):
        self.errors=errors
        super().__init__(errors[0]["message"])


def storage():
    return Path(os.environ.get("MISSION_BOARD_DATA",str(Path.home()/".herdr-mission")))


def package():
    """The stable package holds default profiles and hooks. The mod copy finds it through the launcher entry."""
    own=Path(os.environ.get("MISSION_PACKAGE",HERE.parents[1]))
    if (own/".claude-plugin/plugin.json").is_file():
        return own
    programs=json.loads((own/"programs.json").read_text(encoding="utf-8-sig"))
    root=Path(programs["programs"]["mission-v2"]["run"][0]).parent
    if not (root/".claude-plugin/plugin.json").is_file():
        raise ValueError("Paket Armada tidak ditemukan. Periksa entri mission-v2 di programs.json.")
    return root


def parse(path):
    """Reads a package profile. Its description is `Name. Role`, so the two stay one field for Claude."""
    _,header,body=path.read_text(encoding="utf-8").replace("\r\n","\n").split("---\n",2)
    raw=dict(line.split(": ",1) for line in header.strip().splitlines())
    name,role=json.loads(raw["description"]).split(". ",1)
    return dict(id=raw["name"],name=name,role=role,engine=raw.get("engine","claude"),model=raw.get("model","inherit"),
                tools=raw["tools"].split(", "),writes=raw["writes"],delegates=json.loads(raw.get("delegates","[]")),
                max_turns=int(raw["maxTurns"]) if "maxTurns" in raw else None,enabled=True,prompt=body.strip())


@lru_cache(maxsize=1)
def defaults():
    found=[parse(p) for p in sorted((package()/"agents").glob("*.md"))]
    order=[i for ids in groups().values() for i in ids]
    return {p["id"]:p for p in sorted(found,key=lambda p:order.index(p["id"]))}


@lru_cache(maxsize=1)
def groups():
    """Shipped roles by the phase they mostly work in."""
    return json.loads((package()/"agents/order.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def standard(name):
    return (package()/"standards"/(name+".md")).read_text(encoding="utf-8").strip()


def connect(write=False):
    path=storage()/"agents.sqlite3"
    if not write and not path.is_file():
        db=sqlite3.connect(":memory:")
    else:
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        db=sqlite3.connect(path,timeout=4)
    db.execute("CREATE TABLE IF NOT EXISTS profiles (scope TEXT, id TEXT, rev TEXT, data TEXT, PRIMARY KEY(scope,id))")
    db.execute("""CREATE TABLE IF NOT EXISTS versions (scope TEXT, version INTEGER, id TEXT, action TEXT,
                  at INTEGER, before TEXT, after TEXT, PRIMARY KEY(scope,version))""")
    db.execute("CREATE TABLE IF NOT EXISTS drafts (scope TEXT, id TEXT, data TEXT, at INTEGER, PRIMARY KEY(scope,id))")
    return db


def scope_key(project):
    return os.path.normcase(str(Path(project).resolve(strict=True)))


def rows(db,scope):
    return {i:dict(rev=rev,data=json.loads(data)) for i,rev,data in
            db.execute("SELECT id,rev,data FROM profiles WHERE scope=? ORDER BY rowid",(scope,))}


def effective(db,project="",change=None):
    """Every role seen from one project, deleted ones included. change=(scope,id,data|None) previews an edit."""
    out={i:dict(p,source="default") for i,p in defaults().items()}
    for scope in ("",project) if project else ("",):
        layer={i:r["data"] for i,r in rows(db,scope).items()}
        if change and change[0]==scope:
            layer.pop(change[1],None)
            if change[2] is not None:
                layer[change[1]]=change[2]
        for i,data in layer.items():
            merged=dict(out.get(i,{}),**data)
            merged["deleted"]=bool(data.get("deleted"))
            # Saved before v2.2, when a role with Write or a shell could change anything.
            merged.setdefault("writes","project" if {"Write","Edit","Bash","PowerShell"}&set(merged.get("tools",())) else "docs")
            # Saved before v2.3, when every role ran in Claude Code.
            merged.setdefault("engine","claude")
            out[i]=dict(merged,id=i,source="project" if scope else "global")
    return out


def active(profiles):
    return {i:p for i,p in profiles.items() if not p.get("deleted") and p["enabled"]}


def short(name):
    return name.split(" · ")[0]


def uses(profiles,target):
    """Roles that would break without target. The Lead's generated catalog follows on its own."""
    found=[]
    for i,p in active(profiles).items():
        where=[label for hit,label in ((target in p["delegates"],"delegasi"),
               (target in REF.findall(p["prompt"]),"prompt")) if hit]
        if i!=target and where:
            found.append(dict(id=i,name=p["name"],where=where))
    return found


def schema(p):
    """Field rules for one profile."""
    e=[]
    def bad(field,message): e.append(dict(field=field,message=message))
    def text(field,label,limit,lines=False):
        v=p.get(field)
        if not isinstance(v,str) or not v.strip():
            return bad(field,label+" wajib diisi.")
        if len(v)>limit:
            bad(field,f"{label} maksimal {limit} karakter.")
        if any(ord(c)<32 and not (lines and c in "\n\t") for c in v):
            bad(field,label+" berisi karakter kontrol.")
    if set(p)!=set(FIELDS):
        bad("id","Format profil tidak dikenal.")
        return e
    if not isinstance(p["id"],str) or not ID.fullmatch(p["id"]):
        bad("id","ID memakai huruf kecil, angka dan tanda hubung, 2 sampai 39 karakter, diawali huruf.")
    text("name","Nama agent",60)
    text("role","Role",400)
    text("prompt","System prompt",40000,True)
    if isinstance(p["name"],str) and ". " in p["name"]:
        bad("name","Nama agent tidak boleh memuat titik diikuti spasi.")
    if p["engine"] not in tuple(engines.ENGINES):
        bad("engine","Agent code tidak didukung.")
    elif p["engine"]!="claude" and (p["id"]==LEAD or isinstance(p["tools"],list) and "Agent" in p["tools"]):
        bad("engine",("Orchestrator" if p["id"]==LEAD else "Role yang memanggil agent lain")+" harus memakai Claude Code.")
    if not isinstance(p["model"],str) or not engines.MODEL.fullmatch(p["model"]):
        bad("model","Isi model dengan huruf, angka, dan tanda . : / - saja, tanpa spasi.")
    elif p["engine"]=="claude" and p["model"] not in engines.CLAUDE and not p["model"].startswith("claude-"):
        bad("model","Untuk Claude Code pilih dari daftar, atau ketik ID lengkap yang diawali claude-.")
    elif p["engine"]=="codex" and (p["model"] in engines.CLAUDE[1:] or p["model"].startswith("claude-")):
        bad("model","Ini model Claude. Pilih model Codex, atau Bawaan Codex.")
    elif p["engine"]=="opencode" and p["model"]!="inherit" and "/" not in p["model"]:
        bad("model","Model OpenCode ditulis penyedia/model, misalnya openai/gpt-6-luna.")
    if p["writes"] not in WRITES:
        bad("writes","Pilih berkas yang boleh diubah.")
    if not isinstance(p["enabled"],bool):
        bad("enabled","Status tidak valid.")
    tools,delegates=p["tools"],p["delegates"]
    if not isinstance(tools,list) or not tools or len(set(map(str,tools)))!=len(tools) or not set(map(str,tools))<=set(TOOLS):
        bad("tools","Pilih sedikitnya satu tool dari daftar yang didukung.")
        tools=[]
    if not isinstance(delegates,list) or not all(isinstance(d,str) for d in delegates) or len(set(delegates))!=len(delegates):
        bad("delegates","Daftar delegasi tidak valid.")
        delegates=[]
    turns=p["max_turns"]
    if turns is None:
        if p["id"]!=LEAD:
            bad("max_turns","Batas giliran wajib diisi untuk spesialis.")
    elif type(turns) is not int or not 1<=turns<=100:
        bad("max_turns","Batas giliran berupa bilangan bulat 1 sampai 100.")
    if "SendMessage" in tools and p["id"]!=LEAD:
        bad("tools","SendMessage hanya untuk orchestrator.")
    if p["id"]==LEAD:
        if not p["enabled"] or "Agent" not in tools or delegates!=["*"]:
            bad("delegates","Orchestrator harus aktif dan memiliki izin delegasi.")
    elif ("Agent" in tools)!=bool(delegates):
        bad("delegates","Pilih spesialis yang boleh dipanggil." if "Agent" in tools
            else "Izin delegasi memerlukan tool Agent.")
    return e


def graph(profiles,where=""):
    """Rules between profiles: every reference resolves, and delegation stays within two layers."""
    e=[]
    live=active(profiles)
    def bad(field,p,message):
        e.append(dict(field=field,id=p["id"],message=where+message))
    def missing(ref):
        p=profiles.get(ref)
        return "belum ada" if p is None else "sudah dihapus" if p.get("deleted") else "nonaktif"
    for i,p in live.items():
        for ref in sorted(set(REF.findall(p["prompt"]))-live.keys()):
            bad("prompt",p,f"Prompt {p['name']} merujuk mission:{ref} yang {missing(ref)}.")
        for ref in p["delegates"] if i!=LEAD else ():
            if ref not in live:
                bad("delegates",p,f"{p['name']} mendelegasikan ke mission:{ref} yang {missing(ref)}.")
            elif ref in (LEAD,i):
                bad("delegates",p,f"{p['name']} tidak dapat mendelegasikan ke {live[ref]['name']}.")
            elif "Agent" in live[ref]["tools"]:
                bad("delegates",p,f"{p['name']} ke {live[ref]['name']} melebihi batas dua lapis delegasi.")
    return e


def check_change(db,scope,ident,data,project):
    """Applies a change in memory and checks every catalog it reaches, not only the one on screen."""
    if scope:
        return graph(effective(db,scope,(scope,ident,data)))
    errors=graph(effective(db,"",("",ident,data)))
    for (other,) in db.execute("SELECT DISTINCT scope FROM profiles WHERE scope<>'' ORDER BY scope").fetchall():
        label="" if other==project else f"[{Path(other).name}] "
        for x in graph(effective(db,other,("",ident,data)),label):
            if not any(x["message"].endswith(y["message"]) for y in errors):
                errors.append(x)
    return errors


def version(db,scope):
    return db.execute("SELECT COALESCE(MAX(version),0) FROM versions WHERE scope=?",(scope,)).fetchone()[0]


def label(db,project):
    return f"G{version(db,'')}"+(f" · P{version(db,project)}" if project else "")


def apply(db,scope,ident,data,action):
    """One change, one new version. The previous content stays in the version row."""
    old=db.execute("SELECT data FROM profiles WHERE scope=? AND id=?",(scope,ident)).fetchone()
    new=None if data is None else json.dumps(data,ensure_ascii=False,sort_keys=True)
    if (old[0] if old else None)==new:
        raise ValueError("Tidak ada perubahan untuk disimpan.")
    if new is None:
        db.execute("DELETE FROM profiles WHERE scope=? AND id=?",(scope,ident))
    else:
        db.execute("""INSERT INTO profiles VALUES (?,?,?,?) ON CONFLICT(scope,id)
                      DO UPDATE SET rev=excluded.rev,data=excluded.data""",(scope,ident,uuid.uuid4().hex,new))
    db.execute("INSERT INTO versions VALUES (?,?,?,?,?,?,?)",
               (scope,version(db,scope)+1,ident,action,int(time.time()*1000),old[0] if old else None,new))
    db.execute("DELETE FROM drafts WHERE scope=? AND id=?",(scope,ident))


def outcome(action,before,after):
    """What restoring a version brings back: its content, or for a removal the role as it was before."""
    kept=before if action=="remove" else after
    return json.loads(kept) if kept else None


def history(db,project,ident):
    layers={s:rows(db,s) for s in {"",project}}
    out=[]
    for s,v,i,action,at,before,after in db.execute("""SELECT scope,version,id,action,at,before,after FROM versions
            WHERE scope IN ('',?) AND (?='' OR id=?) ORDER BY at DESC,version DESC LIMIT 60""",(project,ident,ident)):
        name=json.loads(after or before)["name"]
        out.append(dict(scope="project" if s else "global",version=v,id=i,action=action,at=at,name=name,
                        current=layers[s].get(i,{}).get("data")==outcome(action,before,after)))
    return dict(history=out)


def listing(db,project):
    """What the Agent Manager shows for one project."""
    profiles=effective(db,project)
    layers={s:rows(db,s) for s in {"",project}}
    base=effective(db,"")
    out=[]
    for i,p in profiles.items():
        if p.get("deleted"):
            continue
        out.append(dict({k:p[k] for k in FIELDS},source=p["source"],builtin=i in defaults(),uses=uses(profiles,i),
                        revs={"global":layers[""].get(i,{}).get("rev",""),"project":layers[project].get(i,{}).get("rev","") if project else ""},
                        **{"global":{k:base[i][k] for k in FIELDS} if i in base and not base[i].get("deleted") else None}))
    deleted=[dict(id=i,name=p["name"],scope=p["source"]) for i,p in profiles.items() if p.get("deleted")]
    drafts=[dict(scope="project" if s else "global",id=i,data=json.loads(d),at=at) for s,i,d,at in
            db.execute("SELECT scope,id,data,at FROM drafts WHERE scope IN ('',?) ORDER BY at",(project,))]
    return dict(version=label(db,project),profiles=out,deleted=deleted,drafts=drafts,
                problems=graph(profiles),groups=groups(),tools=TOOLS,engines=engines.known())


def names(db,project):
    """Small summary for the sidebar and activity panels."""
    p={i:x for i,x in effective(db,project).items()}
    return dict(count=sum(not x.get("deleted") for x in p.values()),lead=p[LEAD]["name"],version=label(db,project),
                roles={i:x["name"] for i,x in p.items()},
                engines={i:engines.describe(x) for i,x in p.items() if not x.get("deleted") and x["engine"]!="claude"})


def access(p):
    """What the role may do, written from its settings, so that the prompt cannot contradict the tools."""
    has=set(p["tools"])-({"WebSearch","WebFetch"} if p["engine"]=="codex" else {"WebSearch"} if p["engine"]=="opencode" else set())
    writer=bool({"Write","Edit"}&has)
    parts=["tulis-proyek" if writer and p["writes"]=="project" else "tulis-dokumen" if writer else "baca"]
    if {"Bash","PowerShell"}&has:
        parts.append("shell-proyek" if p["writes"]=="project" else "shell-periksa")
    if {"WebSearch","WebFetch"}&has:
        parts.append("web")
    if p["delegates"]:
        parts.append("koordinator")
    return "## Akses\n\n"+"\n".join(map(standard,parts))+"\n\n"+standard("umum")


def compose(p,profiles):
    """The prompt a session gets: placeholders filled, plus the delegation list for coordinators."""
    live=active(profiles)
    line=lambda x:f"- mission:{x['id']} ({x['name']}): {x['role']}"
    if p["id"]==LEAD:
        specialists="\n".join(line(x) for i,x in live.items() if i!=LEAD)
        body=p["prompt"] if CATALOG in p["prompt"] else p["prompt"]+"\n\n## Katalog\n\n"+CATALOG
        return body.replace(NAME,short(p["name"])).replace(CATALOG,specialists)
    body=p["prompt"].replace(STANDARD,access(p)).replace(NAME,short(live[LEAD]["name"]))
    if p["delegates"]:
        body+=("\n\n## Spesialis yang boleh dipanggil\n\nHanya peran berikut. Tetapkan run_in_background: false "
               "pada setiap panggilan Agent dan tunggu hasil akhirnya.\n\n"+"\n".join(line(live[d]) for d in p["delegates"]))
    return body


def limits(p):
    """What another agent code has to enforce for this role."""
    has=set(p["tools"])
    # Codex reads files through its shell, so it always has one. The sandbox and the guard still set what it may change.
    shells,edits={"Bash","PowerShell"},{"Write","Edit"}
    files=p["writes"] if has&(shells|edits) else "read"
    if has&shells or p["engine"]=="codex":
        has|=shells
    if has&edits:
        has|=edits
    return dict(files=files,tools=sorted(has),turns=p["max_turns"])


def render(p,profiles):
    head=["name: "+p["id"],"description: "+json.dumps(p["name"]+". "+p["role"],ensure_ascii=False)]
    if p["engine"]!="claude":
        # The role itself runs elsewhere. This only carries the mandate over and the answer back.
        return "---\n"+"\n".join(head+["tools: Bash, PowerShell","model: haiku","maxTurns: 6"])+"\n---\n"+engines.COURIER.format(name=p["name"],engine=engines.describe(p))+"\n"
    head.append("tools: "+", ".join(p["tools"]))
    if p["model"]!="inherit":
        head.append("model: "+p["model"])
    if p["max_turns"]:
        head.append(f"maxTurns: {p['max_turns']}")
    return "---\n"+"\n".join(head)+"\n---\n"+compose(p,profiles)+"\n"


def build(db,project):
    """Writes the effective catalog as a Claude plugin in a folder named by its content. Never edits an old one."""
    root=package()
    profiles=effective(db,project)
    problems=graph(profiles)
    if problems:
        raise Rejected(problems)
    live=active(profiles)
    board=(root/"herdr/mission-desk/board.py").as_posix()
    # Only the service path is fixed here. Claude Code fills in the catalog folder that the guard reads its rules from.
    hooks=(root/"hooks/hooks.json").read_text(encoding="utf-8").replace("${CLAUDE_PLUGIN_ROOT}/herdr/mission-desk/board.py",board)
    files={f"agents/{i}.md":render(p,profiles) for i,p in live.items()}
    files[".claude-plugin/plugin.json"]=(root/".claude-plugin/plugin.json").read_text(encoding="utf-8")
    files["hooks/hooks.json"]=hooks
    others={i:p for i,p in live.items() if p["engine"]!="claude"}
    files.update({f"prompts/{i}.md":compose(p,profiles)+"\n" for i,p in others.items()})
    files["catalog.json"]=json.dumps(dict(engines={i:dict(engine=p["engine"],model=p["model"]) for i,p in others.items()},access={i:limits(p) for i,p in others.items()},
        version=label(db,project),names={i:p["name"] for i,p in live.items()},writes={i:p["writes"] for i,p in live.items()},
        delegates={i:sorted(live.keys()-{LEAD}) if i==LEAD else p["delegates"] for i,p in live.items()}),
        ensure_ascii=False,sort_keys=True,indent=1)
    digest=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:20]
    folder=storage()/"catalogs"
    target=folder/digest
    def intact():
        return target.is_dir() and all((target/n).is_file() and (target/n).read_text(encoding="utf-8")==t for n,t in files.items())
    if not intact():
        if target.exists():
            raise ValueError(f"Katalog {digest} berubah di luar Agent Manager. Pindahkan folder itu lalu coba lagi.")
        staged=folder/(digest+"."+uuid.uuid4().hex+".tmp")
        for name,content in files.items():
            (staged/name).parent.mkdir(parents=True,exist_ok=True)
            (staged/name).write_text(content,encoding="utf-8",newline="\n")
        for left in range(9,-1,-1):
            try:
                staged.rename(target)
                break
            except OSError:
                # Another session finished the same build first, or a scanner still holds a new file.
                if intact():
                    shutil.rmtree(staged,ignore_errors=True)
                    break
                if not left:
                    raise
                time.sleep(.1)
    return dict(digest=digest,path=str(target),version=label(db,project),roles=len(live))


def levels_up(folder):
    """How far above a terminal's folder its project starts: the nearest folder added in Herdr, else the root of the Git
    repository, else the folder itself. A number, because cmd.exe would garble a path with letters outside its code page."""
    plain=lambda p:str(p).replace("\\","/").rstrip("/").lower()  # The way ui.js writes its keys.
    try:
        app=Path(os.environ.get("HERDR_APP_HOME") or Path.home()/".config/herdr-app")
        added=json.loads((app/"shared.json").read_text(encoding="utf-8-sig")).get("mission.projects") or {}
    except (OSError,ValueError,AttributeError):
        added={}
    chain=[folder,*folder.parents]
    for known in (lambda p:added.get(plain(p)),lambda p:(p/".git").exists()):
        for n,p in enumerate(chain):
            if known(p):
                return n
    return 0


def launch(db):
    """Called by Armada.cmd. Builds the catalog, links the session, and prints the catalog's folder name and the way to the project."""
    folder,up=Path(os.environ["MISSION_PROJECT"]),0
    if os.environ.get("MISSION_FIND"):
        up=levels_up(folder)
        folder=[folder,*folder.parents][up]
        if folder==Path(folder.anchor) or scope_key(folder)==scope_key(Path.home()):
            raise ValueError(f"{folder} bukan folder proyek. Masuk dahulu ke folder proyeknya, lalu ketik atlas lagi.")
    project=scope_key(folder)
    built=build(db,project)
    import board
    board.start_session(project,os.environ["MISSION_RUN"],os.environ.get("HC_TERMINAL_ID"),built["digest"],built["version"])
    return built["digest"]+" "+("\\".join([".."]*up) or ".")


def request(path):
    """The mod hands long prompts over in a file, because a Windows command line cannot hold them."""
    path=Path(path).resolve(strict=True)
    if path.parent!=(storage()/"requests").resolve() or path.stat().st_size>400000:
        raise ValueError("Berkas permintaan tidak valid.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    finally:
        path.unlink()


def run(args):
    if args.cmd=="requests":
        folder=storage()/"requests"
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        return dict(path=folder.as_posix())
    if args.cmd=="engines":
        return dict(engines=engines.known(refresh=True))
    project=scope_key(args.project) if args.project else ""
    req=request(args.request) if getattr(args,"request",None) else {}
    db=connect(write=args.cmd not in ("list","history","validate","build","launch"))
    try:
        with db:
            db.execute("BEGIN IMMEDIATE" if args.cmd in ("save","remove","reset","restore","draft","discard") else "BEGIN")
            if args.cmd=="list":
                return listing(db,project)
            if args.cmd=="build":
                return build(db,project)
            if args.cmd=="launch":
                return launch(db)
            if args.cmd=="history":
                return history(db,project,args.id)
            scope=project if req["scope"]=="project" else ""
            restored=None
            if req["scope"]=="project" and not project:
                raise ValueError("Pilih proyek untuk membuat override.")
            if args.cmd=="restore":
                row=db.execute("SELECT id,action,before,after FROM versions WHERE scope=? AND version=?",(scope,req["version"])).fetchone()
                if not row:
                    raise ValueError("Versi tidak ditemukan.")
                ident,restored=row[0],outcome(*row[1:])
            else:
                ident=req["id"]
            if args.cmd in ("draft","discard") and not (isinstance(ident,str) and re.fullmatch(r"[a-z0-9-]{1,60}",ident)):
                raise ValueError("ID draft tidak valid.")
            if args.cmd=="draft":
                db.execute("INSERT OR REPLACE INTO drafts VALUES (?,?,?,?)",
                           (scope,ident,json.dumps(req["profile"],ensure_ascii=False),int(time.time()*1000)))
                return listing(db,project)
            if args.cmd=="discard":
                db.execute("DELETE FROM drafts WHERE scope=? AND id=?",(scope,ident))
                return listing(db,project)
            before=effective(db,project)
            data=restored if args.cmd=="restore" else None
            if args.cmd in ("save","validate"):
                data=req["profile"]
                errors=schema(data)
                if not errors and data["engine"]!="claude" and not engines.shutil.which(data["engine"]):
                    errors.append(dict(field="engine",message=engines.ENGINES[data["engine"]]+" belum terpasang di komputer ini."))
                if data.get("id")!=ident:
                    errors.append(dict(field="id",message="ID role tidak dapat diubah."))
                elif req.get("create"):
                    if ident in before:
                        errors.append(dict(field="id",message=f"ID mission:{ident} "+("milik role yang dihapus. Pulihkan lewat Riwayat."
                            if before[ident].get("deleted") else "sudah dipakai.")))
                elif ident not in before or before[ident].get("deleted"):
                    errors.append(dict(field="id",message="Role ini sudah dihapus."))
                if errors:
                    raise Rejected(errors)
            elif args.cmd=="remove":
                if ident==LEAD:
                    raise ValueError("Orchestrator utama tidak dapat dihapus.")
                if ident not in before or before[ident].get("deleted"):
                    raise ValueError("Role tidak ditemukan.")
                # A lower layer needs a marker that hides it. A role with no lower layer just goes; history keeps it.
                below=ident in defaults() or bool(scope and ident in rows(db,""))
                data=dict(deleted=True,name=before[ident]["name"]) if below else None
            elif args.cmd=="reset":
                if not scope and ident not in defaults():
                    raise ValueError("Role buatan sendiri tidak mempunyai default bawaan.")
                if ident not in rows(db,scope):
                    raise ValueError("Role ini sudah mengikuti "+("profil global." if scope else "default bawaan."))
            if args.cmd!="restore":
                have=rows(db,scope).get(ident,{}).get("rev","")
                if req.get("expected","")!=have:
                    raise ValueError("Konfigurasi berubah sejak dibuka. Muat ulang sebelum menyimpan.")
            errors=check_change(db,scope,ident,data,project)
            known={x["message"] for x in graph(before)}
            errors=[x for x in errors if x["message"] not in known or x.get("id")==ident]
            if errors:
                raise Rejected(errors)
            if args.cmd=="validate":
                return dict(valid=True,version=label(db,project))
            apply(db,scope,ident,data,"create" if req.get("create") else args.cmd)
            if req.get("draft"):
                db.execute("DELETE FROM drafts WHERE scope=? AND id=?",(scope,req["draft"]))
            return dict(listing(db,project),changed=ident)
    finally:
        db.close()


def arguments():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project",default="")
    sub=parser.add_subparsers(dest="cmd",required=True)
    for name in ("requests","engines","list","build","launch","validate","save","remove","reset","restore","draft","discard","history"):
        cmd=sub.add_parser(name)
        if name=="history":
            cmd.add_argument("--id",default="")
        elif name not in ("requests","engines","list","build","launch"):
            cmd.add_argument("request")
    return parser.parse_args()


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result=run(arguments())
        print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=False))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        message=str(exc) or type(exc).__name__
        if "launch" in sys.argv[1:]:
            # stdout belongs to the launcher here, so the reason goes to the terminal.
            print(message if "folder proyek" in message else "Katalog agent tidak dapat dibuat. "+message+" Periksa Agent Manager.",file=sys.stderr)
        else:
            print(json.dumps(dict(error=message,errors=getattr(exc,"errors",[])),ensure_ascii=False))
        sys.exit(1)
