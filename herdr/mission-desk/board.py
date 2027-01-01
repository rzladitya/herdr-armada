"""Local project board. No daemon. Git and GitHub are reached only through repo.py, one command at a time. Python >=3.9."""
import argparse
import importlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import uuid
import time
from datetime import datetime, timezone


def storage():
    # The local integration suite can point its isolated Claude home at a display board.
    return Path(os.environ.get("MISSION_BOARD_DATA",str(Path.home()/'.herdr-mission')))


def sibling(name):
    """Another service file next to this one; isolated mode does not search this folder by itself."""
    sys.dont_write_bytecode=True
    here=str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0,here)
    return importlib.import_module(name)


def activity_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS calls (
        project TEXT, run TEXT, agent TEXT, role TEXT, task TEXT,
        started INTEGER, ended INTEGER, state TEXT, PRIMARY KEY(project,run,agent))""")
    db.execute("""CREATE TABLE IF NOT EXISTS assignments (
        project TEXT, id TEXT, run TEXT, PRIMARY KEY(project,id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS dispatches (
        project TEXT, run TEXT, tool TEXT, role TEXT, parent TEXT, label TEXT,
        agent TEXT, verified INTEGER DEFAULT 0, at INTEGER,
        PRIMARY KEY(project,run,tool))""")
    db.execute("""CREATE TABLE IF NOT EXISTS tool_events (
        project TEXT, run TEXT, agent TEXT, tool_id TEXT, tool TEXT, path TEXT,
        state TEXT, at INTEGER, PRIMARY KEY(project,run,agent,tool_id))""")
    # A table of its own: sessions that opened with an older Armada still write to calls.
    db.execute("""CREATE TABLE IF NOT EXISTS resumes (
        project TEXT, run TEXT, agent TEXT, at INTEGER, PRIMARY KEY(project,run,agent))""")


def session_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS sessions (
        project TEXT, run TEXT, name TEXT, created INTEGER, started INTEGER, ended INTEGER,
        terminal TEXT, catalog TEXT, version TEXT, PRIMARY KEY(project,run))""")


def start_session(project,run_id,terminal,catalog,version):
    """The launcher ties one run to its Herdr terminal and to the catalog version it loaded."""
    if not valid_id(run_id):
        raise ValueError("ID sesi tidak valid.")
    if not valid_id(terminal):
        terminal=None
    loc=storage()
    loc.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(loc/"work.sqlite3",timeout=4)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            session_schema(db)
            now=int(time.time()*1000)
            # Terminal IDs can come back after Herdr restarts. Only the newest session owns one.
            db.execute("UPDATE sessions SET terminal=NULL,ended=COALESCE(ended,?) WHERE terminal=?",(now,terminal))
            db.execute("INSERT OR IGNORE INTO sessions(project,run,name,created) VALUES (?,?,'',?)",(project,run_id,now))
            db.execute("""UPDATE sessions SET started=?,ended=NULL,terminal=?,catalog=?,version=?
                          WHERE project=? AND run=?""",(now,terminal,catalog,version,project,run_id))
            db.execute("""DELETE FROM sessions WHERE rowid IN (SELECT rowid FROM sessions WHERE project=? AND ended IS NOT NULL
                          ORDER BY created DESC LIMIT -1 OFFSET 60)""",(project,))
    finally:
        db.close()


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value)


def valid_role(value):
    return isinstance(value, str) and re.fullmatch(r"mission:[a-z0-9-]{1,40}", value)


def project_file(root, value):
    if not isinstance(value, str) or len(value)>1024:
        return None
    try:
        path=Path(value)
        path=(path if path.is_absolute() else root/path).resolve().relative_to(root)
    except (OSError, ValueError):
        return None
    if any(p.startswith(".") or re.search(r"secret|credential|password|token|private.?key|^env$",p,re.I)
           for p in path.parts):
        return None
    if path.suffix.lower() in (".pem",".key",".pfx",".p12"):
        return None
    return path.as_posix()


def crew(agent):
    """(role, its card, the cards this session works on) for an agent this session called, or None."""
    run_id,project,file=os.environ.get("MISSION_RUN"),os.environ.get("MISSION_PROJECT"),storage()/"work.sqlite3"
    if not run_id or not project or not file.exists():
        return None
    key=os.path.normcase(str(Path(project).resolve(strict=True)))
    db=sqlite3.connect(file,timeout=2)
    try:
        activity_schema(db)
        found=db.execute("SELECT role,task FROM calls WHERE project=? AND run=? AND agent=? AND state<>'closed'",(key,run_id,agent)).fetchone()
        return found and (*found,[r[0] for r in db.execute("SELECT id FROM assignments WHERE project=? AND run=?",(key,run_id))])
    finally:
        db.close()


def record_tool(db,key,run_id,root,event,kind,now,denied=False):
    tool=event.get("tool_name")
    tool_id=event.get("tool_use_id")
    agent=event.get("agent_id")
    role=event.get("agent_type")
    args=event.get("tool_input")
    if not valid_id(tool_id) or not isinstance(args,dict):
        return
    if tool in ("Agent","Task") and not denied:
        child_role=args.get("subagent_type")
        if not valid_role(child_role) or child_role=="mission:lead":
            return
        parent=agent if valid_id(agent) and role!="mission:lead" else ("lead" if not agent or role=="mission:lead" else None)
        if kind=="PreToolUse":
            label=args.get("description")
            label=" ".join(label.split())[:120] if isinstance(label,str) else ""
            db.execute("""INSERT OR IGNORE INTO dispatches(project,run,tool,role,parent,label,at)
                          VALUES (?,?,?,?,?,?,?)""",(key,run_id,tool_id,child_role,parent,label,now))
        elif kind=="PostToolUse":
            response=event.get("tool_response")
            child=response.get("agentId") if isinstance(response,dict) else None
            if valid_id(child):
                db.execute("""UPDATE dispatches SET agent=NULL, verified=0
                              WHERE project=? AND run=? AND agent=? AND tool<>? AND verified=0""",
                           (key,run_id,child,tool_id))
                db.execute("""UPDATE dispatches SET agent=?,verified=1
                              WHERE project=? AND run=? AND tool=?""",(child,key,run_id,tool_id))
        else:
            db.execute("DELETE FROM dispatches WHERE project=? AND run=? AND tool=? AND verified=0",
                       (key,run_id,tool_id))
    if tool=="SendMessage" and kind=="PostToolUse" and not denied:
        # The newest dispatch names what the agent does now. A message that revived nobody changes nothing.
        response=event.get("tool_response")
        child=response.get("resumedAgentId") if isinstance(response,dict) else None
        label=args.get("summary")
        label=" ".join(label.split())[:120] if isinstance(label,str) else ""
        found=db.execute("SELECT role FROM calls WHERE project=? AND run=? AND agent=?",(key,run_id,child)).fetchone() if valid_id(child) and label else None
        if found:
            db.execute("INSERT OR REPLACE INTO dispatches VALUES (?,?,?,?,'lead',?,?,1,?)",(key,run_id,tool_id,found[0],label,child,now))
    if not valid_id(agent) or not valid_role(role) or role=="mission:lead":
        return
    if tool not in ("Agent","Task","Read","Glob","Grep","Write","Edit","Bash","PowerShell","WebSearch","WebFetch"):
        return
    if not db.execute("SELECT 1 FROM calls WHERE project=? AND run=? AND agent=?",
                      (key,run_id,agent)).fetchone():
        return
    path=project_file(root,args.get("file_path")) if tool in ("Read","Write","Edit") else None
    state="denied" if denied else {"PreToolUse":"working","PostToolUse":"done","PostToolUseFailure":"failed"}[kind]
    db.execute("INSERT OR REPLACE INTO tool_events VALUES (?,?,?,?,?,?,?,?)",
               (key,run_id,agent,tool_id,tool,path,state,now))
    db.execute("""DELETE FROM tool_events WHERE rowid IN (SELECT rowid FROM tool_events
                  WHERE project=? AND run=? AND agent=? ORDER BY at DESC LIMIT -1 OFFSET 30)""",
               (key,run_id,agent))


def record_hook(event,denied=False):
    # Store task labels and bounded tool metadata, never prompts, commands, searches or transcripts.
    run_id=os.environ.get("MISSION_RUN")
    project=os.environ.get("MISSION_PROJECT")
    if not run_id or not project or not isinstance(event,dict):
        return
    root=Path(project).resolve(strict=True)
    key=os.path.normcase(str(root))
    kind=event.get("hook_event_name")
    role=str(event.get("agent_type",""))
    agent=str(event.get("agent_id",""))
    tools=("PreToolUse","PostToolUse","PostToolUseFailure")
    if kind not in ("SubagentStart","SubagentStop","SessionEnd",*tools):
        return
    if kind not in ("SessionEnd",*tools) and (not valid_role(role)
            or role=="mission:lead" or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}",agent)):
        return
    loc=storage()
    if kind=="SessionEnd" and not (loc/"work.sqlite3").exists():
        return
    loc.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(loc/"work.sqlite3",timeout=2)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            activity_schema(db)
            now=int(time.time()*1000)
            if kind in tools:
                record_tool(db,key,run_id,root,event,kind,now,denied)
                return
            if kind=="SessionEnd":
                db.execute("UPDATE calls SET ended=?, state='closed' WHERE project=? AND run=? AND ended IS NULL",
                           (now,key,run_id))
                db.execute("UPDATE tool_events SET state='closed' WHERE project=? AND run=? AND state='working'",(key,run_id))
                db.execute("DELETE FROM assignments WHERE project=? AND run=?",(key,run_id))
                db.execute("DELETE FROM dispatches WHERE project=? AND run=? AND agent IS NULL",(key,run_id))
                # /clear and /resume end a conversation, not the terminal session around it.
                if event.get("reason") not in ("clear","resume"):
                    session_schema(db)
                    db.execute("UPDATE sessions SET ended=? WHERE project=? AND run=?",(now,key,run_id))
                return
            tasks=db.execute("SELECT id FROM assignments WHERE project=? AND run=? LIMIT 2",
                             (key,run_id)).fetchall()
            task=tasks[0][0] if len(tasks)==1 else None
            if kind=="SubagentStart" and db.execute("""UPDATE calls SET ended=NULL, state='working'
                              WHERE project=? AND run=? AND agent=? AND ended IS NOT NULL""",(key,run_id,agent)).rowcount:
                # The same agent continues. It keeps its row, its caller and its card.
                db.execute("INSERT OR REPLACE INTO resumes VALUES (?,?,?,?)",(key,run_id,agent,now))
            elif kind=="SubagentStart":
                db.execute("INSERT OR IGNORE INTO calls VALUES (?,?,?,?,?,?,NULL,'working')",
                           (key,run_id,agent,role,task,now))
                # Start events have no caller ID. Link only an unambiguous pending dispatch,
                # labelled provisional until the Agent tool returns its exact child ID.
                pending=db.execute("""SELECT tool FROM dispatches WHERE project=? AND run=? AND role=?
                                      AND agent IS NULL AND at>=?""",(key,run_id,role,now-120000)).fetchall()
                if len(pending)==1:
                    db.execute("UPDATE dispatches SET agent=? WHERE project=? AND run=? AND tool=?",
                               (agent,key,run_id,pending[0][0]))
            else:
                # A stop without a start can be an internal Claude event. Never invent a row.
                db.execute("""UPDATE calls SET ended=?, state='done'
                              WHERE project=? AND run=? AND agent=? AND ended IS NULL""",
                           (now,key,run_id,agent))
                # A tool the person did not allow never reports back.
                db.execute("UPDATE tool_events SET state='closed' WHERE project=? AND run=? AND agent=? AND state='working'",
                           (key,run_id,agent))
            db.execute("""DELETE FROM calls WHERE rowid IN
                (SELECT rowid FROM calls WHERE project=? AND ended IS NOT NULL
                 ORDER BY ended DESC LIMIT -1 OFFSET 150)""",(key,))
            for table in ("tool_events","dispatches","resumes"):
                db.execute(f"""DELETE FROM {table} WHERE project=? AND agent IS NOT NULL AND NOT EXISTS
                          (SELECT 1 FROM calls c WHERE c.project={table}.project AND c.run={table}.run
                           AND c.agent={table}.agent)""",(key,))
    finally:
        db.close()


def read_snapshot(db,key,out):
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "calls" in tables:
        out["activity"]=[dict(zip(("role","task","started","ended","state","run","agent"),r)) for r in db.execute(
            """SELECT role,task,started,ended,state,run,agent FROM calls WHERE project=?
               ORDER BY ended IS NULL DESC, COALESCE(ended,started) DESC LIMIT 100""",(key,))]
        for call in out["activity"]:
            if "dispatches" in tables:
                dispatch=db.execute("""SELECT parent,label,verified FROM dispatches
                    WHERE project=? AND run=? AND agent=? ORDER BY verified DESC,at DESC LIMIT 1""",
                    (key,call["run"],call["agent"])).fetchone()
                if dispatch:
                    call.update(parent=dispatch[0],label=dispatch[1],verified=bool(dispatch[2]))
            if "resumes" in tables:
                again=db.execute("SELECT at FROM resumes WHERE project=? AND run=? AND agent=?",(key,call["run"],call["agent"])).fetchone()
                if again:
                    call["resumed"]=again[0]
            if "tool_events" in tables:
                call["tools"]=[dict(zip(("tool","path","state","at"),r)) for r in db.execute(
                    """SELECT tool,path,state,at FROM tool_events WHERE project=? AND run=? AND agent=?
                       ORDER BY at DESC LIMIT 8""",(key,call["run"],call["agent"]))]
    if "dispatches" in tables:
        # A call Claude has asked for but not started. Starts that could not be matched to one
        # dispatch are already listed as working, so only the surplus is really waiting.
        spare={}
        for c in out["activity"]:
            if "parent" not in c and c["state"]=="working":
                spare[c["run"],c["role"]]=spare.get((c["run"],c["role"]),0)+1
        for run_id,tool,role,parent,label,at in db.execute(
                """SELECT run,tool,role,parent,label,at FROM dispatches WHERE project=? AND agent IS NULL AND at>=?
                   ORDER BY at""",(key,int(time.time()*1000)-600000)).fetchall():
            if spare.get((run_id,role),0)>0:
                spare[run_id,role]-=1
                continue
            out["activity"].append(dict(role=role,task=None,started=at,ended=None,state="waiting",run=run_id,agent=None,
                                        tool=tool,parent=parent,label=label,verified=False,tools=[]))
    if "sessions" in tables:
        out["sessions"]=[dict(zip(("run","name","created","started","ended","terminal","version"),r)) for r in db.execute(
            """SELECT run,name,created,started,ended,terminal,version FROM sessions WHERE project=?
               ORDER BY created DESC LIMIT 40""",(key,))]
    if "assignments" in tables:
        out["assignments"]=[dict(zip(("id","run"),r)) for r in db.execute(
            "SELECT id,run FROM assignments WHERE project=?",(key,))]
    if "projects" in tables and db.execute("SELECT 1 FROM projects WHERE project=?",(key,)).fetchone():
        out["registered"]=True
        out["cards"]=[json.loads(r[0]) for r in db.execute(
            "SELECT card FROM cards WHERE project=? ORDER BY rowid DESC",(key,))]
        flow=sibling("lifecycle")
        pulls={r[0]:json.loads(r[1]) for r in db.execute("SELECT id,pull FROM pulls WHERE project=?",(key,))} if "pulls" in tables else {}
        # When each card entered a phase. Only these commands move one, so other events need not be read.
        steps={}
        for ident,raw in db.execute("SELECT id,snapshot FROM events WHERE project=? AND event IN ('triage','next','back') ORDER BY rowid",(key,)):
            moved,past=json.loads(raw),steps.setdefault(ident,[])
            if not past or past[-1]["phase"]!=moved.get("phase"):
                past.append(dict(phase=moved.get("phase"),at=moved["updated"]))
        for card in out["cards"]:
            if card["id"] in pulls:
                card["pull"]=pulls[card["id"]]
            if card.get("size"):
                have=flow.papers(out["project"],card)
                card.update(route=flow.route(card),steps=steps.get(card["id"],[]),
                            ends={p:flow.gate(card,p) for p in flow.route(card) if flow.gate(card,p)},docs=flow.listing(out["project"],card,have),
                            left=flow.unfinished(out["project"],card,False,have) if card["stage"] not in ("done","rejected") else [])
        for event,raw in db.execute("SELECT event,snapshot FROM events WHERE project=? ORDER BY rowid DESC LIMIT 100",(key,)):
            card=json.loads(raw)
            out["logs"].append(dict(event=event,id=card["id"],owner=card["owner"],stage=card["stage"],
                                    time=card["updated"],title=card["title"]))
    return out


def team(key):
    """Role names for the panels. A broken configuration must not hide the Board."""
    profiles=sibling("profiles")
    try:
        db=profiles.connect()
        try:
            return profiles.names(db,key)
        finally:
            db.close()
    except (ValueError,KeyError,OSError,sqlite3.Error) as exc:
        return dict(count=0,lead="Atlas · Mission Lead",version="",roles={},error=str(exc) or type(exc).__name__)


def clean(s, limit=160):
    if not isinstance(s, str) or not s.strip() or len(s) > limit or any(ord(c)<32 for c in s):
        raise ValueError("Teks kosong, terlalu panjang, atau berisi karakter kontrol.")
    return s.strip()


def request(path,fields=('scope','recommendation','alternative','risk','evidence'),discussion=True):
    if path.stat().st_size > 32768:
        raise ValueError("Berkas usulan terlalu besar.")
    info = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(info, dict):
        raise ValueError("Usulan harus berbentuk objek JSON.")
    result = {}
    for k in fields:
        try: result[k]=clean(info.get(k),600)
        except ValueError as exc: raise ValueError(f'{k}: {exc}') from None
    if not discussion:
        return result
    notes = info.get('discussion')
    if not isinstance(notes,list) or not 1<=len(notes)<=8:
        raise ValueError('Cantumkan 1 sampai 8 catatan diskusi.')
    result['discussion'] = [clean(x,400) for x in notes]
    result['gate'] = info.get('gate')
    return result


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path,default=Path.cwd())
    sp = p.add_subparsers(dest='cmd',required=True)
    for k, fields in {'init':(), 'show':(), 'snapshot':(), 'session':('name',), 'inbox':(), 'history':('id',), 'add':('id','title'),
                    'start':('id','rev','owner'), 'ask':('id','rev','proposal'),
                    'decide':('id','rev','choice'), 'finish':('id','rev','evidence'),
                    'pause':('id','rev','note'), 'triage':('id','rev','size'), 'next':('id','rev'),
                    'back':('id','rev','phase','note'), 'diff':('id','rev'), 'close':('id','rev','note'), 'reopen':('id','rev'),
                    'branch':('id','rev'), 'commit':('id','rev','message'), 'sync':('id','rev'), 'pr':('id','rev','proposal'),
                    'publish':('id','rev'), 'refresh':('id',), 'merge':('id','rev')}.items():
        cmd = sp.add_parser(k)
        for field in fields:
            cmd.add_argument(field)
        if k=='triage':
            cmd.add_argument('--until',help='Fase akhir yang disepakati pengguna')
        if k in ('triage','next'):
            cmd.add_argument('--adopt',action='store_true',help='Perubahan yang belum di-commit milik kartu ini, menurut pengguna')
    return p.parse_args()


ALLOWED={'start':('backlog','rework','ready','paused'),'ask':('active',),'decide':('approval',),'finish':('active',),'pause':('active',),
    'triage':('backlog','active','ready','rework','paused'),'next':('active',),'back':('active',),'diff':('active',),
    'close':('backlog','active','approval','ready','rework','paused'),'reopen':('done',),
    'branch':('active',),'commit':('active',),'sync':('active',),'pr':('active',),'publish':('approval',),'merge':('active','ready','paused')}


def change(a,root,card,now):
    """Applies one command to a card in memory. Git and documents are read here, before the database is locked."""
    flow=sibling('lifecycle')
    if card['stage'] not in ALLOWED[a.cmd]:
        raise ValueError('Transisi ditolak dari status '+card['stage']+'.')
    if getattr(a,'adopt',False):
        card['adopt']=True
    if a.cmd in ('next','back','diff','branch','commit','sync','pr') and not card.get('size'):
        raise ValueError('Tentukan ukuran tugas dahulu dengan triage.')
    if a.cmd=='start':
        card.update(stage='active',owner=clean(a.owner,80))
    elif a.cmd=='ask':
        info=request(Path(a.proposal))
        card.update(stage='approval',proposal=dict(info,**flow.proposal(root,card,info)),choice=None,note='')
    elif a.cmd=='decide':
        choices={'approve':'ready','revise':'rework','reject':'rejected'}
        if a.choice not in choices: raise ValueError('Keputusan tidak valid.')
        if (card.get('proposal') or {}).get('kind')=='pr' and a.choice!='revise': raise ValueError('Usulan ini sebuah PR. Pilih Kirim PR atau Revisi.')
        if a.choice=='approve': flow.approved(root,card,now)
        card.update(stage=choices[a.choice],choice=a.choice)
    elif a.cmd=='finish':
        if card.get('choice')=='revise':
            raise ValueError('Ajukan ulang hasil revisi sebelum menutup tugas.')
        if card.get('phase')=='triage':
            raise ValueError('Tentukan ukuran tugas dahulu dengan triage.')
        if card.get('size'):
            left=flow.unfinished(root,card)
            if card['phase']!=flow.route(card)[-1]:
                raise ValueError(f"Tugas masih di fase {card['phase']}, sedangkan fase akhirnya {flow.route(card)[-1]}. Lanjutkan dengan next.")
            if left:
                raise ValueError('Tugas belum bisa ditutup: '+'; '.join(left)+'.')
        card.update(stage='done',note=clean(a.evidence,600))
    elif a.cmd=='close':
        card.update(stage='done',note=clean(a.note,600),closed='pengguna')
    elif a.cmd=='reopen':
        # Phase, decisions and evidence are still on the card. Whether they still hold is checked by next, as always.
        if not card.pop('closed',None):
            raise ValueError('Tugas ini selesai lewat alurnya, bukan ditutup lebih awal. Buat tugas baru untuk lanjutannya.')
        card.update(stage='paused',note='')
    elif a.cmd=='pause':
        card.update(stage='paused',note=clean(a.note,600))
    elif a.cmd=='triage':
        flow.triage(root,card,a.size.upper(),a.until)
    elif a.cmd=='next':
        flow.advance(root,card)
    elif a.cmd=='back':
        flow.back(root,card,a.phase)
        card.update(note=clean(a.note,600))
    elif a.cmd=='diff':
        card.update(change=flow.capture(root,card,now))
    elif a.cmd=='branch':
        sibling('repo').switch(root,card)
    elif a.cmd=='commit':
        if not sibling('repo').commit(root,card,clean(a.message,100)): raise ValueError('Tidak ada perubahan yang perlu di-commit.')
    elif a.cmd=='sync':
        sibling('repo').sync(root,card)
    elif a.cmd=='pr':
        repo=sibling('repo')
        card.update(stage='approval',proposal=repo.request(root,card,request(Path(a.proposal),repo.FIELDS,False)),choice=None,note='')
    elif a.cmd=='publish':
        card.update(pull=sibling('repo').publish(root,card),stage='ready',choice='approve')
    elif a.cmd=='merge':
        sibling('repo').merge(root,card)


CHANGES="CREATE TABLE IF NOT EXISTS changes (project TEXT, id TEXT, files TEXT, PRIMARY KEY(project,id))"
# What GitHub says about a pull request is kept apart from the card: reading it again must not make the card's rev old.
PULLS="CREATE TABLE IF NOT EXISTS pulls (project TEXT, id TEXT, pull TEXT, PRIMARY KEY(project,id))"


def keep_pull(db,key,ident,pull):
    db.execute(PULLS)
    if pull:
        db.execute("INSERT OR REPLACE INTO pulls VALUES (?,?,?)",(key,ident,json.dumps(pull,ensure_ascii=False)))
    else:
        db.execute("DELETE FROM pulls WHERE project=? AND id=?",(key,ident))


def stored(db,key,ident):
    """One card, with the file list of its captured diff, which is kept apart so that history stays small."""
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    row=db.execute("SELECT card FROM cards WHERE project=? AND id=?",(key,ident)).fetchone() if "cards" in tables else None
    card=json.loads(row[0]) if row else None
    if card and card.get("change"):
        files=db.execute("SELECT files FROM changes WHERE project=? AND id=?",(key,ident)).fetchone()
        card["change"]["files"]=json.loads(files[0]) if files else {}
    row=db.execute("SELECT pull FROM pulls WHERE project=? AND id=?",(key,ident)).fetchone() if card and "pulls" in tables else None
    if row:
        card["pull"]=json.loads(row[0])
    return card


def run(a):
    root=a.project.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Pilih folder proyek.")
    loc=storage()
    dbpath=loc/'work.sqlite3'
    out={'project':str(root),'name':root.name or str(root)}
    if a.cmd=='snapshot':
        out.update(registered=False,activity=[],logs=[],cards=[],sessions=[],assignments=[])
        out["team"]=team(os.path.normcase(str(root)))
        if not dbpath.is_file():
            return out
    if a.cmd=='init':
        loc.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not dbpath.is_file() and a.cmd!='init':
        raise ValueError("Proyek belum diinisialisasi. Pilih Add Project.")
    key=os.path.normcase(str(root))
    if hasattr(a,'id') and not re.fullmatch('[A-Z][A-Z0-9]{0,11}-[0-9]{1,8}',a.id):
        raise ValueError('ID tidak valid. Contoh RS-17.')
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    db=sqlite3.connect(dbpath,timeout=4)
    try:
        card=None
        if a.cmd in ALLOWED:
            card=stored(db,key,a.id)
            if card:
                if a.rev!=card['rev']:
                    raise ValueError('Versi berubah. Muat ulang sebelum melanjutkan.')
                change(a,root,card,now)
        if a.cmd=='refresh':
            card=stored(db,key,a.id)
            if not card or not card.get('pull'): raise ValueError('Kartu ini belum punya PR.')
            try: pull=sibling('repo').look(root,card['pull'])
            except ValueError as exc: pull=dict(card['pull'],at=int(time.time()*1000),error=str(exc))
            with db: keep_pull(db,key,a.id,pull)
            card['pull']=pull
            out.update(pull=pull,left=sibling('lifecycle').unfinished(root,card,deep=False) if card.get('size') else [])
            return out
        with db:
            db.execute("BEGIN IMMEDIATE" if a.cmd not in ('show','inbox','history','snapshot') else "BEGIN")
            if a.cmd=='snapshot':
                return read_snapshot(db,key,out)
            if a.cmd=='init':
                db.execute("CREATE TABLE IF NOT EXISTS projects (project TEXT PRIMARY KEY)")
                db.execute("CREATE TABLE IF NOT EXISTS cards (project TEXT, id TEXT, card TEXT, PRIMARY KEY(project,id))")
                db.execute("CREATE TABLE IF NOT EXISTS events (project TEXT, id TEXT, event TEXT, snapshot TEXT)")
                db.execute("INSERT OR IGNORE INTO projects VALUES (?)",(key,))
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='projects'").fetchone() or not db.execute("SELECT 1 FROM projects WHERE project=?",(key,)).fetchone():
                raise ValueError("Proyek ini belum terdaftar. Pilih Add Project.")
            if a.cmd=='session':
                session_schema(db)
                out['run']="s-"+uuid.uuid4().hex[:20]
                db.execute("INSERT INTO sessions(project,run,name,created) VALUES (?,?,?,?)",
                           (key,out['run'],clean(a.name,80),int(time.time()*1000)))
                return out
            if a.cmd=='history':
                out['history']=[{'event':event,'card':json.loads(card)} for event,card in db.execute(
                    "SELECT event,snapshot FROM events WHERE project=? AND id=? ORDER BY rowid",(key,a.id))]
                return out
            if a.cmd not in ('show','inbox','init'):
                row=db.execute("SELECT card FROM cards WHERE project=? AND id=?",(key,a.id)).fetchone()
                if a.cmd=='add':
                    if row: raise ValueError("ID tugas sudah dipakai.")
                    card={'id':a.id,'title':clean(a.title,120),'stage':'backlog','owner':'Mission Lead',
                          'proposal':None,'choice':None,'note':'','phase':'triage','size':None}
                elif not row or not card:
                    raise ValueError("Tugas tidak ditemukan.")
                elif json.loads(row[0])['rev']!=a.rev:
                    raise ValueError('Versi berubah. Muat ulang sebelum melanjutkan.')
                files=(card.get('change') or {}).pop('files',None)
                if files is not None:
                    db.execute(CHANGES)
                    db.execute("INSERT OR REPLACE INTO changes VALUES (?,?,?)",(key,a.id,json.dumps(files,ensure_ascii=False)))
                if 'pull' in card:
                    keep_pull(db,key,a.id,card.pop('pull'))
                card.update(rev=uuid.uuid4().hex,updated=now)
                snapshot=json.dumps(card,ensure_ascii=False)
                db.execute("INSERT OR REPLACE INTO cards VALUES (?,?,?)",(key,a.id,snapshot))
                db.execute("INSERT INTO events VALUES (?,?,?,?)",(key,a.id,a.cmd,snapshot))
                activity_schema(db)
                # A card belongs to the session that works on it for as long as it is active.
                if card['stage']!='active':
                    db.execute("DELETE FROM assignments WHERE project=? AND id=?",(key,a.id))
                elif os.getenv("MISSION_RUN"):
                    db.execute("INSERT OR REPLACE INTO assignments VALUES (?,?,?)",(key,a.id,os.environ["MISSION_RUN"]))
                out['changed']=card
            cards=[json.loads(r[0]) for r in db.execute("SELECT card FROM cards WHERE project=? ORDER BY rowid DESC",(key,))]
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pulls'").fetchone():
                pulls=dict(db.execute("SELECT id,pull FROM pulls WHERE project=?",(key,)))
                cards=[dict(c,pull=json.loads(pulls[c['id']])) if c['id'] in pulls else c for c in cards]
            out['cards']=[c for c in cards if c['stage']=='approval'] if a.cmd=='inbox' else cards
            return out
    finally:
        db.close()


def hook(argv):
    """Claude Code calls this. With a catalog the call is a gate: whatever goes wrong while checking refuses the tool."""
    reason=event=changed=None
    try:
        event=json.loads(sys.stdin.buffer.read(16*1024*1024))
        if argv:
            catalog=json.loads(Path(argv[0]).read_text(encoding="utf-8"))
            reason=sibling("guard").check(event,catalog,os.environ.get("MISSION_PROJECT") or event["cwd"],crew)
            if catalog.get("engines") and not reason:
                changed,reason=sibling("engines").handover(event,dict(catalog,folder=str(Path(argv[0]).parent)))
    except Exception as exc:
        if argv:
            print(f"Penjaga Mission tidak dapat memeriksa tindakan ini, jadi tindakan ditolak. {type(exc).__name__}: {exc}"[:400],file=sys.stderr)
            return 2
    if reason:
        print(json.dumps(dict(hookSpecificOutput=dict(hookEventName="PreToolUse",permissionDecision="deny",permissionDecisionReason=reason)),ensure_ascii=False))
    elif changed:
        # No decision of our own: Claude Code asks about the new command as it would about any other.
        print(json.dumps(dict(hookSpecificOutput=dict(hookEventName="PreToolUse",updatedInput=changed)),ensure_ascii=False))
    try:
        record_hook(event,denied=bool(reason))
    except (ValueError,OSError,sqlite3.Error):
        print("Mission Activity: peristiwa tidak tersimpan.",file=sys.stderr)
    return 0


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:2]==['--hook']:
        sys.exit(hook(sys.argv[2:]))
    try:
        print(json.dumps(run(arguments()),ensure_ascii=False))
    except (ValueError,OSError,sqlite3.Error) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False))
        sys.exit(1)
