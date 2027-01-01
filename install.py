"""Install or upgrade Armada 3.4.2 (formerly Mission Control) for Herdr App 0.1.21 on Windows, with a backup that can be restored.

py -3 -I -X utf8 install.py                      install, or upgrade from an earlier Armada or Mission Control v2
py -3 -I -X utf8 install.py --restore <backup>   put the previous mods, layout and launcher back
"""
import argparse,hashlib,json,os,shutil,sqlite3,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SOURCE=Path(__file__).resolve().parent
APP=Path(os.environ.get("HERDR_APP_HOME",Path.home()/".config/herdr-app")).resolve(strict=True)
DATA=Path(os.environ.get("MISSION_BOARD_DATA",Path.home()/".herdr-mission"))
MODS=["mission-"+m for m in ("desk","projects","agent","manager","dialog","pane","tabs","editor","files")]
LAYOUT,OLD="armada","mission-control-v2"
ITEMS=["mods/"+m for m in MODS]+["layouts/"+LAYOUT+".svg","layouts/"+LAYOUT+".json"]
RETIRED=["layouts/"+OLD+".svg","layouts/"+OLD+".json"]  # The same screen under its former name.
ATLAS=Path(os.environ.get("ARMADA_BIN") or Path.home()/".local/bin")/"atlas.cmd"  # The word atlas in any terminal.
REPO={".git",".github"}  # Part of the repository, not of the package.
SKIP=shutil.ignore_patterns("*.d.ts","jsconfig.json","__pycache__","*.pyc",*REPO)

def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def call(*cmd,env=None):
    r=subprocess.run(cmd,encoding="utf-8",capture_output=True,timeout=60,env=env)
    if r.returncode:raise RuntimeError(" ".join(cmd[:3])+": "+(r.stderr or r.stdout).strip()[-600:])
    return r.stdout.strip()
def status():return json.loads(call("herdr-app","status"))
def healthy(gone=()):
    """gone: our mods that are not installed at this moment. Herdr reports every open tab that still shows one."""
    bad=[e for e in status()["errors"] if not any(e.startswith("mod "+m+":") for m in gone)]+[p.name for p in APP.glob("*.error")]
    if bad:raise RuntimeError(f"Herdr melaporkan masalah: {bad}")
def contents(folder):
    return {p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*")
            if p.is_file() and p.suffix!=".pyc" and p.name!="jsconfig.json" and not p.name.endswith(".d.ts") and not REPO&set(p.relative_to(folder).parts)}
def same(a,b):return contents(a)==contents(b) if a.is_dir() else b.is_file() and a.read_bytes()==b.read_bytes()
def copy(a,b):
    b.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(a,b,ignore=SKIP) if a.is_dir() else shutil.copyfile(a,b)
def swap(new,target,old):
    """Moves target aside to old, then new into place. Each step is one rename on the same drive."""
    old.parent.mkdir(parents=True,exist_ok=True)
    had=target.exists()
    if had:target.replace(old)
    try:
        if new:new.replace(target)
    except OSError:
        if had:old.replace(target)
        raise
def launcher(entry):
    """Changes only our own entry, and only while programs.json is the file that was read."""
    file=APP/"programs.json";raw=file.read_bytes();config=read(file)
    if entry:config["programs"]["mission-v2"]=entry
    else:config["programs"].pop("mission-v2",None)
    staged=file.with_suffix(".mission.tmp")
    staged.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
    if file.read_bytes()!=raw:staged.unlink();raise RuntimeError("programs.json berubah selama pemasangan")
    staged.replace(file)

def ours():return ATLAS.is_file() and b"Armada.cmd" in ATLAS.read_bytes()
def atlas(text):
    """Writes the atlas command, or takes ours away. A program of someone else with that name is never touched."""
    if ATLAS.is_file() and not ours():return
    if text is None:ATLAS.unlink(missing_ok=True)
    else:ATLAS.write_text(text,encoding="utf-8",newline="")
def shortcut(dest):
    """What atlas.cmd has to say, or None with the reason why this computer gets none."""
    there=[os.path.normcase(p.rstrip("\\/")) for p in os.environ["PATH"].split(os.pathsep)]
    other=shutil.which("atlas")
    if other and not ours():why=f"nama itu sudah dipakai {other}"
    elif not ATLAS.parent.is_dir() or os.path.normcase(str(ATLAS.parent)) not in there:why=f"{ATLAS.parent} tidak ada di PATH"
    else:
        path=str(dest/"Armada.cmd").replace("%","%%");home=str(Path.home())
        if path.lower().startswith(home.lower()+os.sep):path="%USERPROFILE%"+path[len(home):]
        return f'@echo off\r\nrem Membuka Atlas untuk proyek tempat terminal ini berada. Ditulis oleh pemasang Armada.\r\n"{path}"\r\n'
    print("Perintah atlas tidak dipasang: "+why+". Pakai New session di sidebar.")

def activate(layout):call("herdr-app","do","layout.switch","--name",layout)

def preflight():
    healthy([m for m in MODS if not (APP/"mods"/m).exists()])
    if call("herdr-app","--version")!="herdr-app 0.1.21":raise RuntimeError("Paket ini untuk Herdr App 0.1.21")
    def plugin():
        with tempfile.TemporaryDirectory() as td:
            env=dict(os.environ,MISSION_BOARD_DATA=td,MISSION_PACKAGE=str(SOURCE))
            built=json.loads(call(sys.executable,"-I","-X","utf8",str(SOURCE/"herdr/mission-desk/profiles.py"),"--project",td,"build",env=env))
            result=json.loads(call("claude","plugin","validate",built["path"],"--json"))
            if not result["success"] or len(result["provides"]["agents"])!=28:raise RuntimeError("Katalog agent tidak valid")
            return "Katalog 28 agent valid"
    with ThreadPoolExecutor(4) as pool:
        jobs=[pool.submit(call,"herdr-app","check",str(SOURCE/"herdr"/m)) for m in MODS]+[pool.submit(plugin)]
        for j in jobs:print(j.result())

def install(dest):
    preflight()
    if dest.exists() and not same(SOURCE,dest):raise FileExistsError(f"{dest} sudah ada dengan isi berbeda. Pindahkan dahulu.")
    before=status()["layout"];programs=read(APP/"programs.json")["programs"]
    backup=APP.parent/"herdr-app-backups"/time.strftime("%Y%m%d-%H%M%S-before-armada-3.4.2");backup.mkdir(parents=True)
    shutil.copy2(APP/"programs.json",backup/"programs.json")
    for name in ("work.sqlite3","agents.sqlite3"):
        if (DATA/name).is_file():
            a,b=sqlite3.connect((DATA/name).as_uri()+"?mode=ro",uri=True),sqlite3.connect(backup/name)
            a.backup(b);a.close();b.close()
    old=ATLAS.read_bytes().decode("utf-8") if ours() else None
    (backup/"mission.json").write_text(json.dumps(dict(layout=before,entry=programs.get("mission-v2"),had=[i for i in ITEMS+RETIRED if (APP/i).exists()],package=str(dest),atlas=old),indent=2),encoding="utf-8")
    print("Cadangan:",backup,flush=True)
    if not dest.exists():copy(SOURCE,dest)
    if not same(SOURCE,dest):raise RuntimeError("Salinan paket tidak identik")
    for i in ITEMS:copy(SOURCE/"herdr"/i.split("/",1)[1],backup/"new"/i)
    done=[]
    try:
        for i in ITEMS:swap(backup/"new"/i,APP/i,backup/i);done.append(i)
        launcher(dict(name="Armada",icon="icons/claude.svg",run=[(dest/"Armada.cmd").as_posix()]))
        word=shortcut(dest)
        if word:atlas(word)
        time.sleep(2);healthy()
        if before==OLD:activate(LAYOUT);time.sleep(1)
        for i in RETIRED:swap(None,APP/i,backup/i);done.append(i)
        time.sleep(1);healthy()
    except BaseException:
        print("Pemasangan gagal. Mengembalikan keadaan semula.",flush=True)
        for i in [x for x in done if x in RETIRED]:swap(backup/i if (backup/i).exists() else None,APP/i,backup/"failed"/i)
        if before==OLD and status()["layout"]!=OLD:time.sleep(1);activate(OLD)
        for i in reversed([x for x in done if x in ITEMS]):swap(backup/i if (backup/i).exists() else None,APP/i,backup/"failed"/i)
        launcher(programs.get("mission-v2"));atlas(old)
        raise
    shutil.rmtree(backup/"new")
    for i in ITEMS:
        if not same(SOURCE/"herdr"/i.split("/",1)[1],APP/i):raise RuntimeError("Isi terpasang berbeda: "+i)
    print("Terpasang:",dest);print("Layout sebelumnya:",before)
    if word:print("Perintah atlas:",ATLAS)
    if before not in (LAYOUT,OLD):print("Aktifkan: herdr-app do layout.switch --name "+LAYOUT)

def restore(backup):
    info=read(backup/"mission.json");aside=backup/time.strftime("replaced-%H%M%S");staged=aside/"new"
    for i in info["had"]:copy(backup/i,staged/i)
    for i in RETIRED:swap(staged/i if i in info["had"] else None,APP/i,aside/i)
    if status()["layout"]==LAYOUT and "layouts/"+LAYOUT+".json" not in info["had"]:time.sleep(1);activate(info["layout"]);time.sleep(1)
    for i in reversed(ITEMS):swap(staged/i if i in info["had"] else None,APP/i,aside/i)
    launcher(info["entry"]);atlas(info.get("atlas"))
    time.sleep(2);healthy([m for m in MODS if "mods/"+m not in info["had"]])
    if "mods/mission-manager" not in info["had"]:print("Tutup tab Agent Manager dan Agent Detail yang masih terbuka; keduanya tidak ada di versi ini.")
    print("Dipulihkan dari",backup);print("Versi yang dilepas:",aside)
    print("Riwayat di",DATA,"tidak diubah.")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--dest",type=Path,default=Path.home()/"Documents/Armada-3.4.2")
    a.add_argument("--restore",type=Path)
    o=a.parse_args()
    restore(o.restore.resolve(strict=True)) if o.restore else install(o.dest.resolve())
