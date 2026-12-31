"""From idea to live service: phases, documents, decisions, and the diff that evidence is tied to. Used by board.py.

A card made before v2.2 has no phase and keeps its old rules.
"""
from contextlib import contextmanager
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
from typing import Any

HERE=Path(__file__).resolve().parent
FOLDER="docs/mission"
FULL=("discovery","design","build","verify","readiness","rollout","operate")
ROUTES={"S":("build","verify"),"M":FULL,"L":FULL}
GATES={"discovery":"G1","design":"G2","readiness":"G3"}
VERDICT={"verification.md","review.md","security-review.md"}
SKIP=("__pycache__","*.pyc",".pytest_cache","node_modules",".coverage",".DS_Store")


def secret(path):
    """Files whose content must not be copied into a patch. Source code about passwords or tokens stays visible to reviewers."""
    parts=path.lower().split("/")
    stem,kind=os.path.splitext(parts[-1])
    return stem.startswith(".env") or kind in (".pem",".key",".pfx",".p12",".env") or bool({".ssh",".aws",".gnupg"}&set(parts)) or \
        parts[-1] in (".npmrc",".netrc",".pypirc","id_rsa","id_ed25519") or \
        kind in ("",".json",".yml",".yaml",".toml",".ini",".cfg",".conf",".txt",".csv",".xml",".properties") and \
        bool(re.search(r"secret|credential|password|token|private.?key",stem))


def route(card):
    steps=ROUTES[card["size"]]
    return steps[:steps.index(card["until"])+1] if card.get("until") in steps else steps


def gate(card,phase=None):
    """The decision a phase ends with. Size M skips G1; size S has none."""
    phase=phase or card.get("phase")
    if card.get("size") not in ("M","L") or phase=="discovery" and card["size"]=="M":
        return None
    return GATES.get(phase)


def documents(card,phase=None):
    phase=phase or card.get("phase")
    small,large=card.get("size")=="S",card.get("size")=="L"
    return {"discovery":["prd.md"],"design":["design.md","test-plan.md"]+["threat-model.md"]*large,
            "verify":["review.md"]+["verification.md"]*(not small)+["security-review.md"]*large,
            "readiness":["launch.md"],"rollout":["rollout.md"],"operate":["outcome.md"]}.get(phase,[])


def folder(root,card):
    return Path(root)/FOLDER/card["id"]


def prepare(root,card):
    """Puts the outlines of this phase in the project. A document that exists is never touched."""
    names=documents(card)
    if not names:
        return
    target=folder(root,card)
    target.mkdir(parents=True,exist_ok=True)
    ignore=Path(root)/FOLDER/".gitignore"
    if not ignore.exists():
        ignore.write_text("*.patch\nproposal*.json\n",encoding="utf-8",newline="\n")
    for name in names:
        if not (target/name).exists():
            text=(HERE/"templates"/name).read_text(encoding="utf-8").replace("{{id}}",card["id"]).replace("{{judul}}",card["title"])
            (target/name).write_text(text,encoding="utf-8",newline="\n")


def papers(root,card):
    """The card's documents as {name: content}. While another branch is checked out they come from the card's own branch."""
    at=folder(root,card)
    disk={p.name:p.read_bytes() for p in at.glob("*.md")} if at.is_dir() else {}
    if card.get("stage") in ("done","rejected") or not elsewhere(root,card):
        return disk
    packed=git(root,"archive","--format=tar","refs/heads/"+card["branch"],"--",f"{FOLDER}/{card['id']}",check=False)
    kept={}
    if packed:
        with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
            kept={Path(m.name).name:tar.extractfile(m).read() for m in tar if m.isfile() and m.name.endswith(".md")}
    return {**kept,**disk} if merged(card) else {**disk,**kept}


def merged(card):
    return (card.get("pull") or {}).get("state")=="MERGED"


def words(content):
    return content.decode("utf-8-sig","replace")


def missing(content):
    """What still has to happen to one document, or an empty string."""
    if content is None:
        return "belum ada"
    left=words(content).count("[isi:")
    return f"{left} bagian belum diisi" if left else "masih kosong" if len(words(content).strip())<120 else ""


def digest(content):
    """Git on Windows rewrites line endings when it switches branches; that is not a change to the document."""
    return hashlib.sha256(content.replace(b"\r\n",b"\n")).hexdigest()


def altered(have,docs):
    """Whether a document differs from the one the person decided on. Decisions before v3 hashed the raw bytes."""
    return any(have.get(Path(p).name) is None or h not in (digest(have[Path(p).name]),hashlib.sha256(have[Path(p).name]).hexdigest()) for p,h in docs.items())


def listing(root,card,have=None):
    """Documents of a card for the panels, in the order they are made."""
    if not card.get("size"):
        return []
    have=papers(root,card) if have is None else have
    names=[n for phase in route(card) for n in documents(card,phase)]
    names+=sorted(n for n in have if n not in names)
    away=lambda n:{} if (folder(root,card)/n).is_file() else dict(branch=card["branch"])
    return [dict(name=n,path=f"{FOLDER}/{card['id']}/{n}",missing=missing(have[n]),**away(n)) for n in names if n in have]


# ---- Evidence from Git ----------------------------------------------------------------------
def git(root,*args,env=None,check=True):
    r=subprocess.run(["git","-c","core.quotepath=false","-c","core.fsmonitor=false","-c","core.safecrlf=false",*args],cwd=root,env=env,
                     stdin=subprocess.DEVNULL,capture_output=True,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if r.returncode and check:
        raise ValueError("Git gagal: "+(r.stderr.decode("utf-8","replace").strip().splitlines() or ["tanpa pesan"])[-1][:200])
    return r.stdout if not r.returncode else b""


def head(root):
    """Commit that work starts from. None means there is no Git here; an empty repository starts from the empty tree."""
    try:
        if git(root,"rev-parse","--is-inside-work-tree",check=False).strip()!=b"true":
            return None
        found=git(root,"rev-parse","--verify","-q","HEAD^{commit}",check=False) or git(root,"hash-object","-t","tree","--stdin")
    except OSError:
        return None
    return found.decode().strip()


@contextmanager
def staged(root):
    """The working tree, untracked files included, in a temporary index and object store. The repository is only read."""
    with tempfile.TemporaryDirectory(prefix="mission-") as td:
        where=lambda n:(Path(root)/git(root,"rev-parse","--git-path",n).decode().strip()).resolve()
        index,objects=Path(td)/"index",Path(td)/"objects"
        objects.mkdir()
        if where("index").is_file():
            shutil.copyfile(where("index"),index)
        env=dict(os.environ,GIT_INDEX_FILE=str(index),GIT_OBJECT_DIRECTORY=str(objects),GIT_ALTERNATE_OBJECT_DIRECTORIES=str(where("objects")))
        git(root,"add","-A","--",".",":(exclude)"+FOLDER,*[f":(exclude,glob)**/{s}" for s in SKIP],*[f":(exclude,glob)**/{s}/**" for s in SKIP],env=env)
        yield env


def contents(raw):
    """Digest and {file: blob} from git diff --raw -z."""
    raw=raw.decode("utf-8","replace").split("\0")
    files={raw[i+1]:raw[i].split()[3] for i in range(0,len(raw)-1,2)}
    return dict(digest=hashlib.sha256("\n".join(f"{k}\t{v}" for k,v in sorted(files.items())).encode("utf-8")).hexdigest()[:12],files=files)


def compare(root,base,patch=False):
    """What changed since base: a digest over every file's content, the list of files, and the patch on request."""
    with staged(root) as env:
        options=("--cached","--no-ext-diff","--no-textconv","--no-color","--relative")
        out:dict[str,Any]=contents(git(root,"diff",*options,"--raw","--no-renames","--no-abbrev","-z",base,"--",".",":(exclude)"+FOLDER,env=env))
        files=out["files"]
        if patch:
            hidden=sorted(f for f in files if secret(f))
            scope=[base,"--",".",":(exclude)"+FOLDER,*[":(exclude,literal)"+f for f in hidden]]
            stat=[line.split("\t") for line in git(root,"diff",*options,"--numstat","--no-renames",*scope,env=env).decode("utf-8","replace").splitlines()]
            out.update(patch=git(root,"diff",*options,"-M",*scope,env=env),hidden=hidden,
                       added=sum(int(s[0]) for s in stat if s[0].isdigit()),removed=sum(int(s[1]) for s in stat if s[1].isdigit()))
        return out


def capture(root,card,now):
    """Writes changes.patch for the reviewers. It comes from Git, not from whoever wrote the code."""
    if card.get("phase") not in ("build","verify"):
        raise ValueError("Diff dibuat pada fase build atau verify. Bila kode berubah setelah itu, kembali dahulu dengan back.")
    if elsewhere(root,card):
        raise ValueError(elsewhere(root,card)+".")
    if not card.get("base"):
        raise ValueError("Folder ini bukan repositori Git. Diff tidak dapat dibuat; sebutkan berkas yang berubah kepada pemeriksa.")
    found=compare(root,card["base"],patch=True)
    if not found["files"]:
        raise ValueError("Belum ada perubahan terhadap basis "+card["base"][:10]+".")
    target=folder(root,card)/"changes.patch"
    target.parent.mkdir(parents=True,exist_ok=True)
    lines=[f"# {card['id']} · diff dibuat Board langsung dari Git",f"# Revisi: {found['digest']} · basis {card['base'][:12]} · {now}",
           f"# {len(found['files'])} berkas · +{found['added']} -{found['removed']}"]
    if found["hidden"]:
        lines.append("# Isi tidak disertakan karena namanya menandakan rahasia: "+", ".join(found["hidden"]))
    target.write_bytes(("\n".join(lines)+"\n\n").encode("utf-8")+found["patch"])
    size=found["added"]+found["removed"]
    return dict(revision=found["digest"],files=found["files"],files_count=len(found["files"]),added=found["added"],removed=found["removed"],hidden=found["hidden"],at=now,
                path=f"{FOLDER}/{card['id']}/changes.patch",**(dict(advice="Lebih dari 1000 baris. Pertimbangkan memecah tugas supaya review tetap teliti.") if size>1000 else {}))


def elsewhere(root,card):
    """Why the files on disk are not this card's files, or an empty string."""
    import repo
    now=repo.here(root) if card.get("branch") else ""
    return f"branch aktif {now or 'tanpa nama'}, sedangkan kartu ini di {card['branch']}; jalankan branch" if card.get("branch") and now!=card["branch"] else ""


def moved(root,card):
    """Files whose content differs from the captured revision: on disk, or on the card's branch while another one is checked out."""
    now=contents(git(root,"diff","--no-ext-diff","--no-textconv","--no-color","--relative","--raw","--no-renames","--no-abbrev","-z",card["base"],"refs/heads/"+card["branch"],
                     "--",".",":(exclude)"+FOLDER)) if elsewhere(root,card) else compare(root,card["base"])
    if now["digest"]==card["change"]["revision"]:
        return []
    old=card["change"]["files"]
    return sorted(f for f in old.keys()|now["files"].keys() if old.get(f)!=now["files"].get(f))


# ---- Rules between phases -------------------------------------------------------------------
def unfinished(root,card,deep=True,have=None):
    """Everything that keeps a card in its phase. deep also compares the code on disk with the reviewed revision."""
    phase,left=card["phase"],[]
    have=papers(root,card) if have is None else have
    for name in documents(card):
        problem=missing(have.get(name))
        if problem:
            left.append(f"{name} {problem}")
    if card.get("base") and phase in ("build","verify","readiness"):
        change=card.get("change")
        if not change:
            left.append("diff belum dibuat")
        else:
            if deep and not merged(card):
                files=moved(root,card)
                if files:
                    left.append("kode berubah sejak diff revisi "+change["revision"]+": "+", ".join(files[:5])+(" …" if len(files)>5 else ""))
            for name in documents(card):
                if name in VERDICT and not missing(have.get(name)) and change["revision"] not in words(have[name]):
                    left.append(f"{name} tidak menyebut revisi {change['revision']}")
    for name in documents(card):
        if name in VERDICT and not missing(have.get(name)):
            verdict=re.search(r"^\W*Putusan\W+(\w+)",words(have[name]),re.M|re.I)
            if not verdict or verdict[1].upper()!="LULUS":
                left.append(f"putusan {name}: {verdict[1].upper() if verdict else 'tidak ada'}")
    if card.get("repository") and (phase=="readiness" or phase=="verify"==route(card)[-1]):
        import repo
        left+=repo.missing(card)
    wanted=gate(card)
    if wanted:
        given=(card.get("gates") or {}).get(wanted)
        if not given:
            left.append(f"keputusan {wanted} belum disetujui pengguna")
        elif altered(have,given["docs"]):
            left.append(f"dokumen berubah setelah {wanted} disetujui; ajukan ulang")
    return left


def triage(root,card,size,until):
    if size not in ROUTES:
        raise ValueError("Ukuran harus S, M atau L.")
    if card.get("size") and "SML".index(size)<"SML".index(card["size"]):
        raise ValueError("Ukuran hanya bisa dinaikkan. Pengguna dapat menutup kartu ini dan membuat yang baru.")
    if until and until not in ROUTES[size]:
        raise ValueError("Fase akhir tidak ada pada ukuran ini: "+", ".join(ROUTES[size])+".")
    if card.get("size")==size and card.get("until")==(until or ROUTES[size][-1]):
        raise ValueError("Ukuran dan fase akhir sudah sama.")
    if card.get("size")==size and until and FULL.index(until)<FULL.index(card["phase"]):
        raise ValueError("Fase itu sudah lewat.")
    if card.get("size")==size and FULL.index(until or ROUTES[size][-1])<FULL.index(card["until"]):
        raise ValueError("Fase akhir hanya bisa diperpanjang. Pengguna dapat menutup kartu lebih awal lewat panel.")
    fresh=card.get("size")!=size
    card.update(size=size,until=until or ROUTES[size][-1])
    if fresh:
        card.update(phase=route(card)[0],gates={},change=None)
        enter(root,card)


def enter(root,card):
    adopt=card.pop("adopt",False)
    if adopt and (card["phase"]!="build" or card.get("branch")):
        raise ValueError("--adopt hanya dipakai ketika kartu pertama kali masuk build.")
    if card["phase"]=="build" and (card.get("branch") or not card.get("base")):
        start=head(root)
        if start:
            import repo
            repo.begin(root,card,adopt)
        card["base"]=card.get("base") or start
    prepare(root,card)


def at_home(root,card):
    if elsewhere(root,card) and not merged(card):
        raise ValueError(elsewhere(root,card)+".")


def advance(root,card):
    at_home(root,card)
    left=unfinished(root,card)
    if left:
        raise ValueError(f"Fase {card['phase']} belum selesai: "+"; ".join(left)+".")
    steps=route(card)
    if card["phase"]==steps[-1]:
        raise ValueError("Ini fase terakhir. Gunakan finish.")
    card["phase"]=steps[steps.index(card["phase"])+1]
    enter(root,card)


def back(root,card,phase):
    """Returns to earlier work. Decisions made on that work or after it no longer count."""
    steps=route(card)
    if phase!="build":
        at_home(root,card)
    if phase not in steps or steps.index(phase)>=steps.index(card["phase"]):
        raise ValueError("Pilih fase sebelumnya: "+", ".join(steps[:steps.index(card["phase"])])+".")
    card["phase"]=phase
    keep=steps[:steps.index(phase)]
    card["gates"]={g:v for g,v in (card.get("gates") or {}).items() if any(gate(card,p)==g for p in keep)}
    enter(root,card)


def proposal(root,card,info):
    """Binds a request in the Inbox to its decision and to the exact documents it is about."""
    asked=None if info.get("gate") is False else gate(card)
    names=documents(card) if asked else []
    have=papers(root,card)
    left=[f"{n} {missing(have.get(n))}" for n in names if missing(have.get(n))]
    if asked=="G3":
        left+=[x for x in unfinished(root,card) if not x.startswith("keputusan") and x not in left and "ajukan ulang" not in x and not x.endswith("belum di-merge pengguna")]
    if left:
        raise ValueError(f"{asked} belum bisa diajukan: "+"; ".join(left)+".")
    names=names or [d["name"] for d in listing(root,card,have) if not d["missing"]]
    return dict(gate=asked,docs={f"{FOLDER}/{card['id']}/{n}":digest(have[n]) for n in names})


def approved(root,card,now):
    asked=(card.get("proposal") or {}).get("gate")
    if not asked:
        return
    docs=card["proposal"]["docs"]
    if altered(papers(root,card),docs):
        raise ValueError("Dokumen berubah sejak diajukan. Pilih Revisi, lalu minta usulan baru.")
    card["gates"]=dict(card.get("gates") or {},**{asked:dict(at=now,docs=docs)})
