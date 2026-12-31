"""The installer from a git clone: first install, a second run, restore, and a failure halfway. Herdr and Claude Code are scripted.
No Herdr window, no account, no user data."""
import contextlib,io,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path

sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory(prefix="armada é ") as td:
    td=Path(os.path.realpath(td));clone,app,dest,bin_=td/"clone",td/"herdr-app",td/"Armada",td/"bin"
    shutil.copytree(root,clone,ignore=shutil.ignore_patterns(".git","__pycache__","*.d.ts","jsconfig.json"))
    git=lambda *a:subprocess.run(["git","-c","user.name=uji","-c","user.email=uji@example.com","-c","commit.gpgsign=false",*a],cwd=clone,check=True,capture_output=True)
    git("init","-q");git("add","-A");git("commit","-qm","uji")
    for d in (app/"mods/tabs",app/"layouts",bin_):d.mkdir(parents=True)
    (app/"mods/tabs/main.js").write_text("// bawaan");(app/"layouts/main.json").write_text("{}")
    (app/"programs.json").write_text(json.dumps(dict(programs=dict(claude=dict(name="Claude")))))
    os.environ.update(HERDR_APP_HOME=str(app),MISSION_BOARD_DATA=str(td/"data"),ARMADA_BIN=str(bin_),
        PATH=os.pathsep.join([str(bin_)]+[p for p in os.environ["PATH"].split(os.pathsep) if not list(Path(p or ".").glob("atlas.*"))]))  # An installed Armada has one.

    sys.path.insert(0,str(clone));import install as I
    state=dict(layout="main",errors=[])
    def call(*cmd,env=None):
        if cmd[:2]==("herdr-app","status"):return json.dumps(state)
        if cmd==("herdr-app","--version"):return "herdr-app 0.1.21"
        if cmd[:2]==("herdr-app","check"):assert (Path(cmd[2])/"mod.json").is_file();return "ok"
        if cmd[:2]==("herdr-app","do"):state["layout"]=cmd[-1];return ""
        if cmd[0]=="claude":return json.dumps(dict(success=True,provides=dict(agents=[p.stem for p in Path(cmd[3],"agents").glob("*.md")])))
        return real(*cmd,env=env)
    real,I.call=I.call,call
    I.time.sleep=lambda s:None
    def snap():return {p.relative_to(app).as_posix():p.read_bytes() for p in app.rglob("*") if p.is_file() and p.name!="programs.json"}
    def programs():return json.loads((app/"programs.json").read_text(encoding="utf-8"))["programs"]
    def quiet(f,*a):
        with contextlib.redirect_stdout(io.StringIO()):return f(*a)
    backups=lambda:sorted((td/"herdr-app-backups").glob("*"))
    before=snap()

    quiet(I.install,dest)
    assert not (dest/".git").exists() and not (dest/".github").exists() and (dest/"Armada.cmd").is_file()
    assert programs()["claude"]=={"name":"Claude"} and programs()["mission-v2"]["run"]==[(dest/"Armada.cmd").as_posix()]
    assert (app/"layouts/armada.json").is_file() and (bin_/"atlas.cmd").is_file() and all((app/"mods"/m).is_dir() for m in I.MODS)
    print("PASS pasang dari git clone")

    first=backups()[0];again=first.with_name("satu");first.rename(again)
    quiet(I.install,dest);print("PASS pasang ulang di atas salinan yang sama")

    quiet(I.restore,again)
    assert snap()==before and "mission-v2" not in programs() and not (bin_/"atlas.cmd").exists();print("PASS dipulihkan ke keadaan semula")

    (dest/"catatan.txt").write_text("milik pengguna")
    try:quiet(I.install,dest)
    except FileExistsError:assert snap()==before
    else:raise AssertionError("folder yang isinya berbeda ditimpa")
    print("PASS folder yang isinya berbeda tidak ditimpa")

    def broken(entry,put=I.launcher):
        put(entry)
        if entry:raise RuntimeError("gagal di tengah")
    I.launcher=broken
    for old in backups():
        if old!=again:old.rename(old.with_name("dua"))
    try:quiet(I.install,td/"Armada 2")
    except RuntimeError as e:assert "gagal di tengah" in str(e)
    else:raise AssertionError("kegagalan tidak dilaporkan")
    assert snap()==before and "mission-v2" not in programs() and not (bin_/"atlas.cmd").exists();print("PASS kegagalan di tengah dibatalkan")
    os.chdir(root)
