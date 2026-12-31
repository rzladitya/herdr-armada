"""Live test with real models. It uses your Claude quota; --budget caps the spend. Synthetic scenario, no file changes.

py -3 -I -X utf8 tests/live.py --project <folder>                  "uji tim": Atlas, one coordinator, two nested specialists
py -3 -I -X utf8 tests/live.py --project <folder> --all --model haiku   every specialist once
"""
import argparse,json,os,shutil,subprocess,sys,time
from pathlib import Path

if not __debug__:raise RuntimeError("Run without -O")
sys.stdout.reconfigure(encoding="utf-8",line_buffering=True)
a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument("--project",type=Path,default=Path.cwd())
a.add_argument("--all",action="store_true");a.add_argument("--model")
a.add_argument("--budget",type=float,default=3);a.add_argument("--run",help="Session ID from board.py session")
a.add_argument("--report",type=Path)
o=a.parse_args();project=o.project.resolve(strict=True)
root=Path(__file__).resolve().parents[1];desk=root/"herdr/mission-desk"
env=dict(os.environ,MISSION_PACKAGE=str(root),MISSION_PROJECT=str(project),CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="2",CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS="3")
def service(script,*args):
    return subprocess.run([sys.executable,"-I","-X","utf8",str(desk/script),*args],env=env,capture_output=True,encoding="utf-8",check=True).stdout.strip()
def board(*args):
    v=json.loads(service("board.py","--project",str(project),*args));assert "error" not in v,v;return v
board("init")
run=env["MISSION_RUN"]=o.run or board("session","Atlas · Uji langsung")["run"]
digest=service("profiles.py","launch").split()[0]
catalog=Path(env.get("MISSION_BOARD_DATA",Path.home()/".herdr-mission"))/"catalogs"/digest
team={f.stem for f in (catalog/"agents").glob("*.md")}-{"lead"}
nested={"solution-architect":["research","security"],"rnd-lead":["eval","finops"]} if o.all else {"solution-architect":["research","security"]}
prompt="uji tim" if not o.all else """Uji langsung seluruh tim dengan skenario tertutup. Semua data simulasi. Gunakan Agent saja dan jangan membaca berkas.
Skenario: aplikasi web kecil akan menambah tombol ekspor CSV pada halaman riwayat akses pengguna.
1. Panggil mission:solution-architect sendirian. Minta ia memanggil mission:research dan mission:security.
2. Setelah ia kembali, panggil mission:rnd-lead sendirian. Minta ia memanggil mission:eval dan mission:finops.
3. Lalu panggil setiap spesialis lain dalam katalog tepat satu kali, tiga per gelombang, sampai semuanya terpanggil. Jangan memanggil ulang empat peran pada langkah 1 dan 2.
Minta setiap agent menjawab paling banyak dua kalimat: nama perannya, lalu satu pemeriksaan terpenting untuk skenario ini dari sudut perannya.
Terakhir, tulis daftar peran yang benar-benar mengembalikan hasil dan yang tidak."""
expected=team if o.all else {"solution-architect","research","security"}
cmd=[shutil.which("claude"),"--strict-mcp-config","--no-session-persistence","--plugin-dir",str(catalog),"--agent","mission:lead","--tools","Agent,Read,Glob,Grep",
     "--max-budget-usd",str(o.budget),"--output-format","stream-json","--verbose"]
if o.model:cmd+=["--model",o.model]
print(f"\n  Atlas · Uji langsung   {'27 spesialis' if o.all else 'uji tim'}   batas ${o.budget:g}\n  sesi {run}   katalog {digest}\n")
began=time.time();calls={};other=[];final={};init={};used={}
p=subprocess.Popen(cmd+["-p"],env=env,cwd=project,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,encoding="utf-8",errors="replace")
p.stdin.write(prompt);p.stdin.close()
for line in p.stdout:
    try:e=json.loads(line)
    except ValueError:continue
    if e.get("type")=="system" and e.get("subtype")=="init":init=e
    if e.get("type")=="result":final=e
    if e.get("type")=="assistant" and not e.get("parent_tool_use_id") and (e["message"].get("model") or "").startswith("claude-"):
        used.setdefault("lead",set()).add(e["message"]["model"])
    for part in (e.get("message") or {}).get("content") or []:
        if not isinstance(part,dict):continue
        if part.get("type")=="tool_use":
            who=calls[e["parent_tool_use_id"]]["role"] if e.get("parent_tool_use_id") in calls else "lead"
            if part["name"]=="Agent":
                role=str(part["input"].get("subagent_type")).split(":")[-1]
                calls[part["id"]]=dict(role=role,by=who,began=time.time())
                print(f"  {time.time()-began:5.0f}s  {who} → {role}")
            elif part["name"]=="SubagentHandback":
                # Newer Claude Code delivers a subagent's report through this call; the Agent result only points at it.
                calls[e["parent_tool_use_id"]]["report"]=" ".join(str(v) for v in part["input"].values() if isinstance(v,str))
            else:other.append((who,part["name"]));print(f"  {time.time()-began:5.0f}s  {who} memakai {part['name']}")
        if part.get("type")=="tool_result" and part.get("tool_use_id") in calls:
            c=calls[part["tool_use_id"]];text=part.get("content")
            # The messages of a nested agent are not streamed, but the result of every Agent call names the model that ran.
            ran=e.get("tool_use_result")
            if isinstance(ran,dict) and ran.get("resolvedModel"):used.setdefault(c["role"],set()).add(ran["resolvedModel"])
            text=text if isinstance(text,str) else " ".join(x.get("text","") for x in text or [] if isinstance(x,dict))
            c.update(ok=not part.get("is_error"),sec=round(time.time()-c["began"]),text=c.pop("report","") or text.split("agentId:")[0].strip())
            print(f"  {time.time()-began:5.0f}s  {'✓' if c['ok'] else '✗'} {c['role']} ({c['sec']}s)  {' '.join(c['text'].split())[:150]}")
p.wait()
rows=[r for r in board("snapshot")["activity"] if r["run"]==run]
by={r["role"].split(":")[-1]:r for r in rows};agents={r["agent"]:r["role"].split(":")[-1] for r in rows if r.get("agent")}
back={c["role"] for c in calls.values() if c.get("ok") and c["text"]}
checks=[("sesi selesai tanpa kesalahan",p.returncode==0 and not final.get("is_error")),
    (f"{len(expected)} peran mengembalikan jawaban",expected<=back),
    ("hanya memakai Agent, tanpa membaca berkas",not other),
    ("tidak ada peran di luar katalog",{c["role"] for c in calls.values()}<=team),
    ("delegasi bertingkat sesuai permintaan",all(any(c["role"]==k and c["by"]==lead for c in calls.values()) for lead,kids in nested.items() for k in kids)),
    ("Mission Map mencatat semua panggilan selesai",expected<=by.keys() and all(by[r]["state"]=="done" for r in expected)),
    ("induk di Mission Map terverifikasi",all(by.get(k,{}).get("verified") and agents.get(by[k].get("parent"))==lead for lead,kids in nested.items() for k in kids))]
def wanted(role):return next(x[6:].strip() for x in (catalog/"agents"/(role+".md")).read_text(encoding="utf-8").splitlines() if x.startswith("model:"))
asked={r:o.model if r=="lead" and o.model else wanted(r) for r in expected|{"lead"}}
checks.append(("model tiap peran sesuai Agent Manager",all(used.get(r) and (m=="inherit" or all(m in x for x in used[r])) for r,m in asked.items())))
print()
for name,good in checks:print(f"  {'PASS' if good else 'FAIL'}  {name}")
if expected-back:print("  belum kembali:",", ".join(sorted(expected-back)))
models={k:round(v.get("costUSD",0),3) for k,v in (final.get("modelUsage") or {}).items()}
print("  model:",", ".join(f"{r} {'+'.join(sorted(m))}" for r,m in used.items()))
print(f"\n  {len(calls)} panggilan, {time.time()-began:.0f}s, ${final.get('total_cost_usd',0):.2f}  {models}\n\n{final.get('result','')}\n")
if o.report:
    o.report.write_text(json.dumps(dict(run=run,catalog=digest,model=init.get("model"),seconds=round(time.time()-began),cost=final.get("total_cost_usd"),models=models,used={r:sorted(m) for r,m in used.items()},
        checks={n:bool(g) for n,g in checks},calls=[{k:c.get(k) for k in("role","by","ok","sec","text")} for c in calls.values()],result=final.get("result")),ensure_ascii=False,indent=1),encoding="utf-8")
sys.exit(not all(g for _,g in checks))
