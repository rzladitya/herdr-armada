"""One card, one branch, one pull request. Used by board.py; the only file that writes to Git or talks to GitHub.

Agents may ask for a branch, a commit and a pull request. Sending the branch and merging it are separate commands that
guard.py refuses to every agent, so those two only happen when the person presses the button.
Nothing here rewrites history: no force push, no rebase, no reset of the person's files.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from urllib.parse import quote

import lifecycle as flow
from lifecycle import FOLDER, SKIP, git

# Formats that are a credential and nothing else. A line that ends in the comment gitleaks:allow is a known example.
LEAK=re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|\b(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{36}|\bgithub_pat_[A-Za-z0-9_]{40,}|\bsk-ant-[\w-]{20,}"
                r"|\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}|\bsk_live_[A-Za-z0-9]{16,}|\bAKIA[0-9A-Z]{16}\b|\bAIza[\w-]{35}|\bxox[abp]-[\w-]{20,}")
FIELDS=("summary","tests","risk","rollback")


# ---- Reading --------------------------------------------------------------------------------
def text(root,*args,check=True):
    return git(root,*args,check=check).decode("utf-8","replace").strip()


def here(root):
    """The branch that is checked out, or an empty string."""
    return text(root,"symbolic-ref","--short","-q","HEAD",check=False)


def github(root):
    """owner/name of the GitHub repository behind origin, or an empty string."""
    found=re.search(r"github\.com[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$",text(root,"config","--get","remote.origin.url",check=False))
    return found[1] if found else ""


def network(root,*args,timeout=60,check=True):
    """Git with the network, using the login of the gh CLI and never waiting for a password."""
    env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="never")
    login=["-c","credential.helper=","-c","credential.helper=!gh auth git-credential"] if github(root) and shutil.which("gh") else []
    return start(["git",*login,*args],root,env,timeout,check)


def start(cmd,root,env=None,timeout=60,check=True):
    try:
        r=subprocess.run(cmd,cwd=root,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=timeout,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        raise ValueError(f"{Path(cmd[0]).stem} tidak selesai dalam {timeout} detik. Periksa jaringan, lalu coba lagi.") from None
    if r.returncode and check:
        said=[l for l in r.stderr.decode("utf-8","replace").strip().splitlines() if l.strip()]
        raise ValueError(f"{Path(cmd[0]).stem} gagal: "+" ".join(said[-3:] or ["tanpa pesan"])[:400])
    return r.stdout.decode("utf-8","replace").strip() if not r.returncode else ""


def gh(root,*args,**k):
    exe=shutil.which("gh")
    if not exe:
        raise ValueError("GitHub CLI (gh) tidak ditemukan. Pasang, lalu jalankan gh auth login.")
    return start([exe,*args],root,dict(os.environ,GH_PROMPT_DISABLED="1",GH_NO_UPDATE_NOTIFIER="1",NO_COLOR="1"),**k)


def trunk(root):
    """(name, commit, is it current) that work starts from. GitHub knows its default branch; the copy on this computer can be old."""
    name,fresh="",True
    if text(root,"config","--get","remote.origin.url",check=False):
        try:
            found=re.search(r"^ref: refs/heads/(\S+)\s+HEAD",network(root,"ls-remote","--symref","origin","HEAD",timeout=30),re.M)
            name=found[1] if found else ""
            if name:
                network(root,"fetch","--quiet","origin","+refs/heads/"+name+":refs/remotes/origin/"+name)
        except ValueError:
            name,fresh="",False  # Offline: work can still start from what is here.
    name=name or text(root,"symbolic-ref","--short","-q","refs/remotes/origin/HEAD",check=False).removeprefix("origin/")
    for ref in ([f"refs/remotes/origin/{name}",f"refs/heads/{name}"] if name else [])+["refs/heads/main","refs/heads/master"]:
        at=text(root,"rev-parse","--verify","-q",ref+"^{commit}",check=False)
        if at:
            return name or ref.rsplit("/",1)[1],at,fresh
    return here(root),text(root,"rev-parse","HEAD"),fresh


def pending(root,card=None):
    """Files that are not committed. Task documents count only for their own card, build leftovers never do."""
    out=git(root,"status","--porcelain=v1","-z","--untracked-files=all","--no-renames").decode("utf-8","replace").split("\0")
    top=text(root,"rev-parse","--show-prefix")
    files=[]
    for line in filter(None,out):
        path=line[3:]
        if top and path.startswith(top):
            path=path[len(top):]
        parts=path.split("/")
        if parts[:2]==FOLDER.split("/") and not (card and parts[2:3]==[card["id"]] and not path.endswith(".patch")):
            continue
        if {"__pycache__",".pytest_cache","node_modules"}&set(parts) or path.endswith(".pyc") or parts[-1] in (".coverage",".DS_Store"):
            continue
        files.append(path)
    return sorted(files)


def some(files):
    return ", ".join(files[:6])+(f" dan {len(files)-6} lainnya" if len(files)>6 else "")


# ---- Branch and commits ---------------------------------------------------------------------
def slug(card):
    words=unicodedata.normalize("NFKD",card["title"]).encode("ascii","ignore").decode().lower()
    return (card["id"].lower()+"-"+re.sub(r"[^a-z0-9]+","-",words).strip("-"))[:48].strip("-")


def begin(root,card,adopt=False):
    """Puts a card on a branch of its own, made from the newest trunk. Work that is not committed yet stops it,
    unless the person said it belongs to this card: then it comes along, and Git refuses if that would overwrite anything."""
    if (card.get("pull") or {}).get("state")=="MERGED":
        card.update(branch=None,base=None,change=None,pull=None)  # More work after a merge is a new pull request.
    if card.get("branch"):
        return switch(root,card)
    if not text(root,"rev-parse","--verify","-q","HEAD^{commit}",check=False):
        return None  # No commit yet, so there is nothing to branch from.
    left=pending(root)
    if left and not adopt:
        raise ValueError(f"Ada {len(left)} perubahan yang belum di-commit di branch {here(root) or 'tanpa nama'}: {some(left)}. "
                         "Tanya pengguna. Bila perubahan itu bagian dari kartu ini, ulangi dengan --adopt. Bila milik kartu lain, pakai commit untuk kartu itu. Jangan membuangnya.")
    name,base,fresh=trunk(root)
    ahead=text(root,"rev-list","--count",f"{base}..refs/heads/{name}",check=False)
    if ahead not in ("","0"):
        raise ValueError(f"{name} di komputer ini punya {ahead} commit yang belum ada di GitHub. Pengguna perlu mengirimnya dahulu, supaya PR hanya berisi tugas ini.")
    both=sorted(set(left)&set(text(root,"diff","--name-only","--relative","HEAD",base).splitlines()))
    if both:
        raise ValueError(f"{some(both)} juga berubah di {name} terbaru, jadi tidak bisa dibawa tanpa menimpa. Pengguna perlu meng-commit pekerjaannya dahulu, lalu menggabungkannya dengan {name}.")
    branch=slug(card)
    for n in range(2,20):
        at=text(root,"rev-parse","--verify","-q","refs/heads/"+branch,check=False)
        if not at or at==base:
            break
        branch=slug(card)+f"-{n}"
    git(root,"switch","--quiet",*([branch] if at else ["--no-track","-c",branch,base]))
    card.update(branch=branch,trunk=name,base=base,repository=github(root),**({} if fresh else dict(note=f"GitHub tidak terjangkau. Branch dibuat dari salinan {name} di komputer ini, yang bisa saja lama.")))


def switch(root,card):
    if not card.get("branch"):
        raise ValueError("Kartu ini belum punya branch. Branch dibuat ketika masuk fase build.")
    if here(root)==card["branch"]:
        return
    left=pending(root)
    if left:
        raise ValueError(f"Masih ada perubahan yang belum di-commit di branch {here(root)}: {some(left)}. Selesaikan dahulu sebelum pindah ke {card['branch']}.")
    git(root,"switch","--quiet",card["branch"])


def leaks(root,*command):
    """file:line of every added line that holds a credential. The value itself is never repeated."""
    found,name,number=[],"",0
    for line in git(root,*command,"--no-ext-diff","--no-textconv","--no-color","-U0","--no-renames").decode("utf-8","replace").splitlines():
        if line.startswith("+++ "):
            name=line[6:]
        elif line.startswith("@@"):
            number=int(re.search(r"\+(\d+)",line)[1])
        elif line.startswith("+"):
            if LEAK.search(line) and "gitleaks:allow" not in line:
                found.append(f"{name}:{number}")
            number+=1
    return sorted(set(found))


def private(path):
    """Files that never belong in a repository. Keys in a text format are found by their content instead."""
    parts=path.lower().split("/")
    stem,kind=os.path.splitext(parts[-1])
    return parts[-1].startswith(".env") and not re.search(r"example|sample|template|contoh",parts[-1]) or kind in (".pfx",".p12") or \
        parts[-1] in (".netrc",".pypirc","id_rsa","id_ed25519") or bool({".ssh",".aws",".gnupg"}&set(parts)) or \
        kind in ("",".json",".yml",".yaml",".toml",".ini",".txt") and re.fullmatch(r"secrets?|credentials?",stem) is not None


def refuse_secrets(files,lines):
    named=[f for f in files if private(f)]
    if named:
        raise ValueError("Berkas ini tampak seperti rahasia dari namanya: "+some(named)+". Masukkan ke .gitignore, atau ganti namanya bila memang bukan rahasia.")
    if lines:
        raise ValueError("Ada kredensial di "+some(lines)+". Hapus nilainya dan ganti kunci itu bila asli. Contoh yang disengaja diberi komentar gitleaks:allow.")


def commit(root,card,message):
    """Commits what is left on the card's branch, its documents included. Hooks of the project run as usual."""
    if here(root)!=card.get("branch"):
        raise ValueError(f"Branch aktif {here(root)}, sedangkan kartu ini di {card.get('branch') or 'tanpa branch'}. Pakai branch dahulu.")
    broken=[f for f in text(root,"diff","--name-only","--diff-filter=U").splitlines() if f]
    if broken:
        raise ValueError("Konflik belum diselesaikan: "+some(broken)+".")
    left=pending(root,card)
    if not left:
        return False
    refuse_secrets([f for f in left if (Path(root)/f).exists()],[])
    skip=[f":(exclude,glob)**/{s}" for s in SKIP]+[f":(exclude,glob)**/{s}/**" for s in SKIP]
    git(root,"add","-A","--",".",":(exclude)"+FOLDER,*skip)
    if any(f.startswith(FOLDER+"/") for f in left):
        git(root,"add","-A","--",f"{FOLDER}/{card['id']}",*[f"{FOLDER}/.gitignore"]*(Path(root)/FOLDER/".gitignore").is_file())
    found=leaks(root,"diff","--cached")
    if found:
        git(root,"reset","--quiet")
        refuse_secrets([],found)
    if subprocess.run(["git","diff","--cached","--quiet"],cwd=root,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).returncode==0:
        return False
    git(root,"commit","--quiet","-m",f"{card['id']}: {message}")
    return True


def sync(root,card):
    """Brings the newest trunk into the card's branch with a merge commit. What was reviewed before no longer counts."""
    if card.get("phase")!="build":
        raise ValueError("Kembali ke build dahulu, karena hasil penggabungan harus diperiksa lagi.")
    switch(root,card)
    left=pending(root,card)
    if left:
        raise ValueError("Commit dahulu: "+some(left)+".")
    name,tip,fresh=trunk(root)
    if not fresh:
        raise ValueError("GitHub tidak terjangkau. Coba lagi ketika jaringan tersedia.")
    if text(root,"merge-base","HEAD",tip)==tip:
        raise ValueError(f"Branch ini sudah memuat {name} terbaru.")
    git(root,"merge","--no-edit","--quiet",tip,check=False)
    broken=[f for f in text(root,"diff","--name-only","--diff-filter=U").splitlines() if f]
    if not broken and text(root,"merge-base","HEAD",tip)!=tip:
        raise ValueError(f"{name} tidak bisa digabungkan. Jalankan git status untuk melihat sebabnya.")
    card.update(base=tip,change=None,note=("Konflik dengan "+name+" di "+some(broken)+". Engineer menyelesaikannya, lalu commit.") if broken else name+" terbaru sudah digabungkan.")


# ---- Pull request ---------------------------------------------------------------------------
def body(root,card,info,sha):
    """What a reviewer on GitHub needs, with the facts taken from the Board instead of from the author."""
    change=card.get("change") or {}
    # Full addresses at the reviewed commit: a relative link in a pull request does not lead to a file.
    at=f"https://github.com/{card['repository']}/blob/{sha}/"+quote(text(root,"rev-parse","--show-prefix"))
    proof=[f"- Tes: {info['tests']}"]
    for doc in flow.listing(root,card):
        verdict=re.search(r"^\W*Putusan\W+(\w+)",(Path(root)/doc["path"]).read_text(encoding="utf-8-sig"),re.M|re.I) if doc["name"] in flow.VERDICT else None
        if verdict:
            proof.append(f"- [{doc['name']}]({at}{quote(doc['path'])}): {verdict[1].upper()} pada revisi `{change.get('revision','-')}`")
    others=[f"[{d['name']}]({at}{quote(d['path'])})" for d in flow.listing(root,card) if d["name"] not in flow.VERDICT and not d["missing"]]
    return "\n".join(["## Tujuan",info["summary"],"","## Perubahan",f"{change.get('files_count',0)} berkas, +{change.get('added',0)} −{change.get('removed',0)}. Kartu {card['id']}, ukuran {card['size']}.",
        *(["","Dokumen: "+", ".join(others)] if others else []),"","## Bukti",*proof,"","## Risiko",info["risk"],"","## Cara membatalkan",info["rollback"],"",
        "---","Disiapkan oleh tim agent Armada. Review AI tidak menggantikan persetujuan manusia; keputusan merge ada pada pengguna.",""])


def request(root,card,info):
    """A pull request for the Inbox. It is tied to one commit, so the person decides on exactly what will be sent."""
    where=github(root)
    if not card.get("branch"):
        raise ValueError("Kartu ini tidak punya branch, jadi tidak bisa dijadikan PR.")
    if not where:
        raise ValueError("Repositori ini tidak terhubung ke GitHub (remote origin). PR tidak tersedia; laporkan branch-nya kepada pengguna.")
    card["repository"]=where
    if card.get("phase") not in ("verify","readiness"):
        raise ValueError("PR diajukan setelah kode diperiksa, pada fase verify atau readiness.")
    left=[x for x in flow.unfinished(root,card) if not x.startswith(("PR ","CI ","keputusan","launch.md"))]
    if left:
        raise ValueError("PR belum bisa diajukan: "+"; ".join(left)+".")
    commit(root,card,"catatan pemeriksaan")
    # A push sends every commit, so a key that was added and removed again still counts.
    sent=f"{card['base']}..HEAD"
    refuse_secrets(sorted(set(text(root,"log","--format=","--name-only","--diff-filter=A",sent).splitlines())),leaks(root,"log","--format=","-p",sent))
    if pending(root,card):
        raise ValueError("Masih ada yang belum di-commit: "+some(pending(root,card))+".")
    sha=text(root,"rev-parse","HEAD")
    return dict(kind="pr",repository=where,branch=card["branch"],trunk=card["trunk"],sha=sha,revision=card["change"]["revision"],
                commits=int(text(root,"rev-list","--count",f"{card['base']}..{sha}")),title=f"{card['id']}: {card['title']}",body=body(root,card,info,sha),
                **{k:info[k] for k in FIELDS})


def publish(root,card):
    """The person pressed Kirim PR: sends the branch and opens the pull request, or updates the one that is open."""
    ask=card.get("proposal") or {}
    if ask.get("kind")!="pr":
        raise ValueError("Tidak ada PR yang menunggu keputusan pada kartu ini.")
    if text(root,"rev-parse","--verify","-q","refs/heads/"+ask["branch"],check=False)!=ask["sha"]:
        raise ValueError("Branch berubah sejak diajukan. Pilih Revisi, lalu minta usulan baru.")
    if github(root)!=ask["repository"]:
        raise ValueError("Remote origin berubah sejak diajukan. Pilih Revisi, lalu minta usulan baru.")
    if ask["branch"]==ask["trunk"]:
        raise ValueError("Branch kartu sama dengan branch utama.")
    network(root,"push","--quiet","origin",f"{ask['sha']}:refs/heads/{ask['branch']}",timeout=100)
    repo=("--repo",ask["repository"])
    open_=json.loads(gh(root,"pr","list",*repo,"--head",ask["branch"],"--state","open","--json","number") or "[]")
    with tempfile.TemporaryDirectory(prefix="armada-") as td:
        file=Path(td)/"pr.md"
        file.write_text(ask["body"],encoding="utf-8",newline="\n")
        if open_:
            number=open_[0]["number"]
            gh(root,"pr","edit",str(number),*repo,"--title",ask["title"],"--body-file",str(file))
        else:
            url=gh(root,"pr","create",*repo,"--base",ask["trunk"],"--head",ask["branch"],"--title",ask["title"],"--body-file",str(file))
            number=int(re.search(r"/pull/(\d+)",url)[1])
    return look(root,dict(number=number,repository=ask["repository"],sent=ask["sha"],revision=ask["revision"]))


def look(root,pull):
    """Reads the pull request and its checks from GitHub."""
    v=json.loads(gh(root,"pr","view",str(pull["number"]),"--repo",pull["repository"],"--json","number,url,state,headRefOid,mergeable,statusCheckRollup",timeout=40))
    failed,waiting,passed=[],0,0
    for c in v.get("statusCheckRollup") or []:
        result=(c.get("conclusion") or "").upper() if c.get("status","COMPLETED").upper()=="COMPLETED" else ""
        result=result or {"SUCCESS":"SUCCESS","FAILURE":"FAILURE","ERROR":"FAILURE"}.get((c.get("state") or "").upper(),"")
        if result in ("SUCCESS","NEUTRAL","SKIPPED"):
            passed+=1
        elif result:
            failed.append(c.get("name") or c.get("context") or "tanpa nama")
        else:
            waiting+=1
    expected=bool(text(root,"grep","-l","-E",r"\b(push|pull_request)\b",pull["sent"],"--",":(top).github/workflows",check=False))
    ci="failed" if failed else "running" if waiting or not passed and expected else "passed" if passed else "none"
    return dict(pull,url=v["url"],state=v["state"],head=v["headRefOid"],conflict=v.get("mergeable")=="CONFLICTING",ci=ci,failed=sorted(set(failed))[:5],
                passed=passed,at=int(time.time()*1000),error="")


def missing(card,change=True):
    """What the pull request still lacks before the card may move on. Everything here starts with PR or CI."""
    pull=card.get("pull")
    if not pull or pull["state"]=="CLOSED":
        return ["PR belum dikirim" if not pull else f"PR #{pull['number']} ditutup tanpa merge; ajukan lagi"]
    left=[]
    if change and card.get("change") and pull["revision"]!=card["change"]["revision"]:
        left.append(f"PR #{pull['number']} belum memuat revisi {card['change']['revision']}; ajukan lagi")
    if pull["state"]=="MERGED":
        return left
    if pull["head"]!=pull["sent"]:
        left.append(f"PR #{pull['number']} berisi commit yang belum diperiksa tim")
    if pull["conflict"]:
        left.append(f"PR #{pull['number']} berkonflik dengan {card['trunk']}; kembali ke build lalu sync")
    if pull["ci"]=="failed":
        left.append("CI gagal: "+", ".join(pull["failed"]))
    elif pull["ci"]=="running":
        left.append("CI masih berjalan")
    return left or [f"PR #{pull['number']} belum di-merge pengguna"]


def merge(root,card):
    """The person pressed Merge. GitHub Free cannot protect a private branch, so the same conditions are checked here."""
    if not card.get("pull"):
        raise ValueError("PR belum dikirim.")
    card["pull"]=pull=look(root,card["pull"])
    if pull["state"]!="OPEN":
        raise ValueError(f"PR #{pull['number']} sudah {'di-merge' if pull['state']=='MERGED' else 'ditutup'}.")
    left=[x for x in flow.unfinished(root,card) if not x.endswith("belum di-merge pengguna")]
    if card["phase"]!=("verify" if flow.route(card)[-1]=="verify" else "readiness"):
        left.append("fase masih "+card["phase"])
    if left:
        raise ValueError("Belum bisa di-merge: "+"; ".join(left)+".")
    repo=("--repo",pull["repository"])
    gh(root,"pr","merge",str(pull["number"]),*repo,"--squash","--match-head-commit",pull["sent"],"--subject",f"{card['id']}: {card['title']} (#{pull['number']})",timeout=100)
    card["pull"]=look(root,pull)
    # Tidying up is a convenience: whatever does not work here is left as it is.
    try:
        network(root,"push","--quiet","origin","--delete",card["branch"],check=False)
        name,tip,_=trunk(root)
        if here(root)==card["branch"] and not pending(root):
            git(root,"fetch","--quiet",".",f"{tip}:refs/heads/{name}")  # Refused by Git unless it is a fast-forward.
            git(root,"switch","--quiet",name)
    except ValueError:
        pass
