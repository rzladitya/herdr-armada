"""Synthetic hooks, real process boundary. No model, no user data."""
from pathlib import Path
import sqlite3,json,os,sys,tempfile,subprocess
base=Path(__file__).resolve().parents[1]
cmd=[sys.executable,"-I","-X","utf8",str(base/"herdr/mission-desk/board.py")]
with tempfile.TemporaryDirectory(prefix="mission utf8 ") as td:
    root=Path(td)
    p=root/"a's proyek é"
    p.mkdir()
    q=root/"b"
    q.mkdir()
    env=dict(os.environ,USERPROFILE=td,HOME=td,MISSION_RUN="demo1",MISSION_PROJECT=str(p))
    def call(*args,cwd=p,stdin=None):
        result=subprocess.run([*cmd,*args],env=env,cwd=cwd,input=stdin,capture_output=True,check=True)
        return json.loads(result.stdout) if result.stdout else None
    def hook(kind,agent="a",role="mission:research"):
        call("--hook",stdin=json.dumps(dict(hook_event_name=kind,agent_type=role,agent_id=agent,
          last_assistant_message="NEVER_STORE_THIS",cwd=str(q))).encode("utf8"))
    def data():return call("snapshot")
    assert data()["cards"]==[] and not (root/".herdr-mission").exists()
    hook("SubagentStart",role="unrelated")
    assert not data()["activity"]
    hook("SubagentStart")
    assert not data()["registered"] and data()["activity"][0]["state"]=="working"
    hook("SubagentStop")
    assert data()["activity"][0]["state"]=="done"
    call("init")
    card=call("add","RS-17","Pencarian semantik")["changed"]
    call("start","RS-17",card["rev"],"Solution Architect")
    hook("SubagentStart","b")
    assert data()["activity"][0]["task"]=="RS-17"
    env["MISSION_RUN"]="demo2"
    hook("SubagentStart","c")
    assert any(a["state"]=="working" and a["task"] is None for a in data()["activity"])
    hook("SessionEnd")
    assert sum(a["state"]=="closed" for a in data()["activity"])==1
    assert call("snapshot",cwd=q)["activity"]==[]
    env["MISSION_RUN"]="demo1"
    hook("SubagentStop","b")
    assert sum(a["state"]=="done" for a in data()["activity"])==2
    assert len(data()["logs"])==2
    def tool(kind,tool_id,name,args,agent=None,role=None,response=None):
        call("--hook",stdin=json.dumps(dict(hook_event_name=kind,tool_use_id=tool_id,
            tool_name=name,tool_input=args,agent_id=agent,agent_type=role,tool_response=response)).encode())
    env["MISSION_RUN"]="nested"
    tool("PreToolUse","dispatch1","Agent",dict(subagent_type="mission:solution-architect",description="Rancang fitur",prompt="NEVER_STORE_THIS"))
    hook("SubagentStart","coord","mission:solution-architect")
    tool("PreToolUse","dispatch2","Agent",dict(subagent_type="mission:frontend",description="Buat panel"),"coord","mission:solution-architect")
    hook("SubagentStart","child","mission:frontend")
    active=next(a for a in data()["activity"] if a["agent"]=="child")
    assert active["parent"]=="coord" and active["label"]=="Buat panel" and not active["verified"]
    args=dict(file_path=str(p/"panel.tsx"),content="NEVER_STORE_THIS")
    tool("PreToolUse","edit","Write",args,"child","mission:frontend")
    tool("PostToolUse","edit","Write",args,"child","mission:frontend")
    tool("PostToolUse","hidden","Read",dict(file_path=str(p/".env")),"child","mission:frontend")
    tool("PostToolUse","outside","Edit",dict(file_path=str(q/"outside.py")),"child","mission:frontend")
    # The person did not allow this one, so Claude Code never reports its end. It must not look busy after the agent stopped.
    tool("PreToolUse","unanswered","WebFetch",dict(url="https://example.com"),"child","mission:frontend")
    def state():
        db=sqlite3.connect(root/".herdr-mission/work.sqlite3")
        try:return db.execute("SELECT state FROM tool_events WHERE tool_id='unanswered'").fetchone()[0]
        finally:db.close()
    assert state()=="working"
    hook("SubagentStop","child","mission:frontend")
    assert state()=="closed"
    tool("PostToolUse","dispatch2","Agent",dict(subagent_type="mission:frontend"),"coord","mission:solution-architect",dict(agentId="child"))
    child=next(a for a in data()["activity"] if a["agent"]=="child")
    assert child["verified"] and child["state"]=="done"
    assert {t["path"] for t in child["tools"]}=={"panel.tsx",None}
    assert any(t["tool"]=="Write" and t["state"]=="done" for t in child["tools"])
    assert b"NEVER_STORE_THIS" not in (root/".herdr-mission/work.sqlite3").read_bytes()
    # Named sessions: registered before the launcher runs, bound to a terminal when Claude starts.
    named=call("session","Atlas · Ekspor laporan")["run"]
    first=next(x for x in data()["sessions"] if x["run"]==named)
    assert first["name"]=="Atlas · Ekspor laporan" and not first["started"] and not first["ended"]
    env["MISSION_RUN"]=named
    tool("PreToolUse","slow","Agent",dict(subagent_type="mission:qa",description="Validasi desktop"))
    waiting=[a for a in data()["activity"] if a["run"]==named]
    assert [(a["state"],a["label"]) for a in waiting]==[("waiting","Validasi desktop")],waiting
    hook("SubagentStart","late","mission:qa")
    assert [a["state"] for a in data()["activity"] if a["run"]==named]==["working"]
    call("--hook",stdin=json.dumps(dict(hook_event_name="SessionEnd",reason="clear")).encode())
    assert not next(x for x in data()["sessions"] if x["run"]==named)["ended"]
    call("--hook",stdin=json.dumps(dict(hook_event_name="SessionEnd",reason="logout")).encode())
    assert next(x for x in data()["sessions"] if x["run"]==named)["ended"]
    print("PASS | event lifecycle, root binding, nested graph, tool activity, isolation, sessions, waiting calls, no transcript")
