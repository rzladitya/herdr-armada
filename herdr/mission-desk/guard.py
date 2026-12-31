"""Rules that must hold even when a prompt is ignored. board.py calls check() before every tool call of a Mission session.

This stops mistakes. It is not a sandbox: a script or test that an agent starts can still do what the user account can.
"""
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

DOCS="docs/mission"
# Evidence is worth something only if its author did not write the code. Other documents are open to every role.
OWNERS={"review.md":"review","verification.md":"qa","security-review.md":"security","threat-model.md":"security"}

SHELLS={"bash","sh","zsh","dash","pwsh","powershell","cmd"}
WRAPPERS={"sudo","env","time","nohup","exec","command","xargs","nice","timeout","call","start","start-process","npx","bunx","uvx","dlx","winpty"}
GIT_VALUE={"-C","-c","--git-dir","--work-tree","--namespace","--exec-path","--config-env"}
GIT_READ=set("""diff log show status blame rev-parse rev-list ls-files ls-tree grep merge-base cat-file describe shortlog diff-tree
    diff-index name-rev for-each-ref show-ref help version check-ignore count-objects whatchanged""".split())
GIT_LIST={"branch":(),"tag":(),"remote":(),"stash":("list","show"),"worktree":("list",),"config":("get","list")}
GH_READ={("pr","view"),("pr","diff"),("pr","checks"),("pr","list"),("pr","status"),("run","view"),("run","list"),("run","watch"),
    ("issue","view"),("issue","list"),("repo","view"),("release","list"),("release","view"),("workflow","list"),("workflow","view")}
# Program → subcommands that publish or change something outside this computer. "*" is every subcommand.
OUTSIDE={k:set(v.split()) for k,v in {"npm":"publish unpublish deprecate dist-tag","pnpm":"publish","yarn":"publish","bun":"publish",
    "twine":"upload","cargo":"publish yank","gem":"push","poetry":"publish","uv":"publish","docker":"push login","podman":"push login",
    "helm":"install upgrade uninstall rollback push","kubectl":"apply create delete edit patch replace scale set rollout drain cordon exec run label annotate",
    "terraform":"apply destroy import","tofu":"apply destroy import","pulumi":"up destroy","netlify":"deploy","firebase":"deploy",
    "wrangler":"deploy publish","serverless":"deploy remove","sls":"deploy remove","eas":"submit update","vercel":"*","fly":"*","flyctl":"*",
    "heroku":"*","railway":"*","fastlane":"*","ansible-playbook":"*","semantic-release":"*","gh-pages":"*","aws":"*","gcloud":"*","az":"*"}.items()}
RUNNERS={"npm","pnpm","yarn","bun","make","just","task"}
FETCH={"curl","wget","iwr","irm","invoke-webrequest","invoke-restmethod"}
AGENTS={"claude","claude-code","codex","opencode","gemini","qwen","atlas","armada"}  # Each opens an agent that this guard does not watch.
REMOTE={"ssh","scp","sftp","ftp","telnet","nc","ncat"}
COPY={"cp","copy","copy-item","cpi","xcopy","robocopy","rsync"}
CHANGE=COPY|set("""rm rmdir mv tee touch mkdir ln truncate dd chmod chown patch unlink shred del erase ren move md rd mklink set-content
    add-content clear-content out-file new-item remove-item move-item rename-item set-item set-itemproperty tee-object sc ac ni ri mi rni
    export-csv export-clixml expand-archive compress-archive""".split())
PACKAGES={"npm":"install i add update uninstall remove rm version init link","pnpm":"add update remove rm link","yarn":"add up upgrade remove link",
    "bun":"add update remove link","pip":"install uninstall","pip3":"install uninstall","uv":"add remove sync","poetry":"add remove update","cargo":"add remove update"}
REWRITE={"--fix","--write","--in-place","--updatesnapshot","--update-snapshots","--update-snapshot","--snapshot-update"}
FORMATTERS={("black",),("isort",),("ruff","format"),("cargo","fmt"),("go","fmt"),("dotnet","format")}
GENERIC=set("app apps web api www site website backend frontend server client mobile desktop project projects proyek test tests demo sample code repo main work data docs tools".split())
EMAIL=re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
SECRET=re.compile(r"\b(?:sk-|sk_live_|ghp_|gho_|github_pat_|xox[abp]-|AKIA|AIza|eyJ)[\w-]{10,}|-----BEGIN")


# ---- Reading a command line -----------------------------------------------------------------
def name(word):
    return re.sub(r"\.(exe|cmd|bat|ps1)$","",re.split(r"[\\/]",word)[-1].lower())


def calls(text,ps=False,depth=0):
    """[(words, redirect targets)] for every program a command line starts, inside `sh -c "…"` and $(…) as well."""
    found=[]
    if depth>4:
        raise ValueError("Perintah bertingkat terlalu dalam untuk diperiksa.")
    nested=[]
    if ps:
        text=re.sub(r"@(['\"])\r?\n.*?\r?\n\1@","''",text,flags=re.S)
    else:
        def heredoc(m):
            if re.search(r"\b(?:ba|z|da)?sh\b[^\n|;&]*$",text[:m.start()].split("\n")[-1]):
                nested.append(m[4])
            return " "+m[3]+"\n"
        text=re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2(?=\s|$)",heredoc,text,flags=re.S)
    escape="`" if ps else "\\"
    words,targets,word,redirect,i=[],[],None,False,0
    def end_word():
        nonlocal word,redirect
        if word is not None:
            (targets if redirect else words).append(word)
        word,redirect=None,False
    def end_call():
        nonlocal words,targets
        end_word()
        if words or targets:
            found.append((words,targets))
        words,targets=[],[]
    def substitution(at):
        """Text inside $( … ) starting after the bracket, and the position behind it."""
        level,j=1,at
        while j<len(text) and level:
            level+={"(":1,")":-1}.get(text[j],0); j+=1
        return text[at:j-1],j
    while i<len(text):
        c=text[i]
        if c in "'\"":
            j,part=i+1,""
            while j<len(text) and text[j]!=c:
                if c=='"' and text[j]==escape and j+1<len(text):
                    j+=1
                elif c=='"' and text.startswith("$(",j):
                    inner,j=substitution(j+2); nested.append(inner); part+="$"
                    continue
                part+=text[j]; j+=1
            if c=='"' and not ps:
                nested+=re.findall(r"`([^`]*)`",part)
            word=(word or "")+part; i=j+1
            continue
        if text.startswith("$(",i):
            inner,i=substitution(i+2); nested.append(inner); word=(word or "")+"$"
            continue
        if text.startswith("${",i) and "}" in text[i:]:
            j=text.index("}",i)+1; word=(word or "")+text[i:j]; i=j
            continue
        if c==escape and i+1<len(text):
            if text[i+1] not in "\r\n":
                word=(word or "")+text[i+1]
            i+=3 if text.startswith("\r\n",i+1) else 2
            continue
        if c=="#" and word is None:
            i=text.find("\n",i) if "\n" in text[i:] else len(text)
            continue
        if c==">":
            if word is not None and word.isdigit():
                word=None
            end_word(); i+=1
            while i<len(text) and text[i] in ">|":
                i+=1
            merge=re.match(r"&(\d+|-)",text[i:])
            if merge:
                i+=merge.end()
            else:
                i+=text.startswith("&",i); redirect=True
            continue
        if c=="&" and text.startswith("&>",i):
            i+=1
        elif c in ";|&()\n" or (c=="`" and not ps) or (c in "{}" and (ps or word is None and (c=="}" or text[i+1:i+2].isspace()))):
            end_call(); i+=1
        elif c.isspace() or c=="<":
            end_word() if word is not None else None; i+=1
        else:
            word=(word or "")+c; i+=1
    end_call()
    for words,_ in list(found):
        for k,w in enumerate(words):
            rest=words[k+1:]
            if name(w) in SHELLS:
                for n,option in enumerate(rest):
                    low=option.lower()
                    if re.fullmatch(r"-e(nc?|ncodedc?o?m?m?a?n?d?)?",low) and name(w) in ("pwsh","powershell"):
                        raise ValueError("Perintah tersandi tidak dapat diperiksa.")
                    if low in ("/c","/k","-command") or re.fullmatch(r"-[a-z]*c",low):
                        nested.append(" ".join(rest[n+1:] if name(w) in ("cmd","pwsh","powershell") else rest[n+1:n+2]))
                        break
            elif name(w) in ("eval","iex","invoke-expression") and k==0:
                nested.append(" ".join(rest))
    for inner in nested:
        found+=calls(inner,ps,depth+1)
    return found


def program(words):
    """The words from the real program on, past assignments, wrappers and their options."""
    i=2 if len(words)>2 and words[0].startswith("$") and words[1]=="=" else 0
    wrapped=False
    while i<len(words):
        w=words[i]
        if re.match(r"[A-Za-z_]\w*=",w):
            i+=1
        elif name(w) in WRAPPERS:
            wrapped=True; i+=1
        elif wrapped and (w.startswith("-") or w=="{}" or re.fullmatch(r"\d+(\.\d+)?[smhd]?",w)):
            i+=1
        else:
            break
    return words[i:]


def git_calls(words):
    """(subcommand, arguments, all words) for each git in the call."""
    for k,w in enumerate(words):
        if name(w)!="git":
            continue
        rest=words[k+1:]; i=0
        while i<len(rest) and rest[i].startswith("-"):
            i+=2 if rest[i] in GIT_VALUE else 1
        if i<len(rest):
            yield rest[i].lower(),rest[i+1:],rest


# ---- Rules ----------------------------------------------------------------------------------
def inside(path,folder):
    return path==folder or folder in path.parents


def resolve(value,cwd):
    if os.name=="nt" and re.match(r"/[A-Za-z](/|$)",value):  # Git Bash writes C:/x as /c/x.
        value=value[1]+":"+(value[2:] or "/")
    path=Path(os.path.expanduser(value))
    return Path(os.path.realpath(path if path.is_absolute() else Path(cwd)/path))


def outside(path,root):
    """In the temp folder and not in the project, which may itself be in temp."""
    return not inside(path,root) and inside(path,Path(os.path.realpath(tempfile.gettempdir())))


def temporary(text,ps):
    """Variables that can only hold a fresh or temporary path: set once, to such a path, and named nowhere else."""
    if ps:
        text=re.sub(r"@(['\"])\r?\n.*?\r?\n\1@","''",text,flags=re.S)
        value=r"(?:Join-Path\s+\$env:te?mp\b[^;|\n]*|\"?\$env:te?mp[\\/][^;|\n$]*|New-TemporaryFile|\[(?:System\.)?IO\.Path\]::GetTemp(?:Path|FileName)\(\))\s*(?=[;\n]|$)"
        found=re.findall(r"\$(\w+)\s*=\s*("+value+")",text,re.I)
        flags=re.I
    else:
        text=re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2(?=\s|$)",lambda m:m[0] if re.search(r"\b(?:ba|z|da)?sh\b[^\n|;&]*$",text[:m.start()].split("\n")[-1]) else " "+m[3]+"\n",text,flags=re.S)
        value=r"\"?(?:\$\(mktemp(?:\s+(?:-d|--directory|-t\s+[\w.-]+|/tmp/[\w./-]+))*\)|`mktemp(?:\s+-d)?`|(?:/tmp|\$\{?TMPDIR\}?)/[\w./-]+)\"?(?=[\s;&|]|$)"
        found=re.findall(r"(?<![\w$-])(\w+)=("+value+")",text)
        flags=0
    safe=set()
    for var,given in found:
        named=len(re.findall((r"\$"+var+r"\s*(?:[-+*/%]|\?\?)?=(?!=)|(?:foreach\s*\(\s*|\[ref\]\s*)\$"+var+r"\b|" if ps else "")+r"(?<![\w$:{-])"+var+r"(?!\w)",text,flags))
        if named==1 and ".." not in given:
            safe.add(var.lower() if ps else var)
    return safe


def scratch(target,cwd,root,temps=()):
    """True when a shell may write there without touching the product: temp, null, or the task documents."""
    low=target.replace("\\","/").lower()
    if low in ("/dev/null","$null","nul","/dev/stdout","/dev/stderr"):
        return True
    if ".." in low.split("/"):
        return False
    if re.match(r"(/tmp|\$\{?tmp(dir)?\}?|\$\{?temp\}?|\$env:te?mp|%te?mp%)(/|$)",low):
        return True
    held=re.match(r"\$\{?(\w+)\}?(?=[\\/]|$)([^$%`]*)$",target)
    if held and (held[1] in temps or held[1].lower() in temps and not target.startswith("${")):
        return True
    if "$" in low or "%" in low:
        return False
    path=resolve(target,cwd)
    return inside(path,root/DOCS) or outside(path,root)


def local(url):
    host=(urlsplit(url if "://" in url else "http://"+url).hostname or "").lower()
    return host in ("localhost","::1","0.0.0.0","host.docker.internal") or host.endswith(".localhost") or host.startswith("127.")


def outward(words):
    """Why a call would publish, deploy or contact another machine. Applies to every role."""
    run=program(words)
    for sub,_,rest in git_calls(words):
        if sub in ("push","merge","send-email") or any(w.startswith("alias.") for w in rest):
            return f"git {sub} tidak diizinkan untuk agent. Lead mengajukan PR lewat Board; pengguna yang mengirim dan menggabungkannya."
    if not run:
        return None
    first,rest=name(run[0]),[w.lower() for w in run[1:]]
    plain=[w for w in rest if not w.startswith("-")]
    if first in ("gh","glab") and tuple(plain[:2]) not in GH_READ and plain[:1]!=["help"]:
        return f"{first} hanya boleh untuk membaca PR, run CI, issue, atau rilis."
    if first in OUTSIDE and ("*" in OUTSIDE[first] or OUTSIDE[first]&set(plain[:2])):
        return f"{first} {' '.join(plain[:1])}".strip()+" mengubah sistem di luar komputer ini. Rilis dan deployment dijalankan pengguna atau pipeline."
    if first in RUNNERS and any(re.fullmatch(r"(deploy|release|publish)([:_-].*)?",w) for w in plain):
        return "Skrip rilis atau deployment dijalankan pengguna atau pipeline, bukan agent."
    if first in AGENTS and not (rest and set(rest)<={"--version","-v","--help","-h"}):
        return f"{first} membuka agent lain di luar penjaga tim. Panggil spesialis lewat tool Agent."
    if first in REMOTE:
        return f"{first} menghubungi mesin lain."
    if first in FETCH:
        urls=[w for w in run[1:] if "://" in w]
        if any(not local(u) for u in urls) or not (urls or any(re.match(r"(localhost|127\.|\[::1\]|0\.0\.0\.0)",w) for w in rest)):
            return f"{first} hanya boleh ke localhost, dengan alamat yang tertulis langsung."
    return None


def changes(words,targets,cwd,root,temps=()):
    """Why a call would change project files. Applies to roles that may only write task documents."""
    for t in targets:
        if not scratch(t,cwd,root,temps):
            return f"Pengalihan keluaran ke {t} bisa mengubah berkas proyek. Pakai path lengkap di folder temp, atau {DOCS}/<ID>/."
    for sub,args,_ in git_calls(words):
        plain=[a for a in args if not a.startswith("-")]
        listing=sub in GIT_LIST and (not plain and sub!="stash" or plain and plain[0] in GIT_LIST[sub] or sub=="config" and any(a in ("--get","--list","-l") for a in args))
        listing=listing or sub=="hash-object" and not any(re.match(r"-[a-zA-Z]*w",a) for a in args)
        if not (sub in GIT_READ or listing) or any(a.startswith("--output") for a in args):
            return f"git {sub} mengubah repositori. Peranmu hanya boleh membaca Git."
    run=program(words)
    if not run:
        return None
    first,rest=name(run[0]),run[1:]
    low=[w.lower() for w in rest]
    plain=[w for w in rest if not w.startswith("-") and not (os.name=="nt" and re.fullmatch(r"/[a-zA-Z]",w))]
    if first in CHANGE:
        # PowerShell: what follows these options is a kind, an encoding or the content, never a path.
        paths=[w for k,w in enumerate(rest) if w in plain and not (k and re.fullmatch(r"-(itemtype|type|encoding|value)",low[k-1]))]
        if first in ("set-content","add-content") and not any(re.match(r"-[pl]",w) for w in low):
            paths=paths[:1]
        if not (paths and all(scratch(t,cwd,root,temps) for t in (paths[-1:] if first in COPY else paths))):
            return f"{first} bisa mengubah berkas proyek. Peranmu hanya boleh menulis di {DOCS}/<ID>/ atau folder temp dengan path lengkap."
    if first in ("sed","perl","ruby") and any(re.match(r"-[a-zA-Z]*i|--in-place",w) for w in rest) or first=="gofmt" and "-w" in rest:
        return f"{first} menyunting berkas di tempat. Laporkan perbaikannya, jangan menerapkannya."
    if REWRITE&{w.split("=")[0] for w in low} or first in ("jest","vitest") and "-u" in rest:
        return "Opsi ini menulis ulang kode atau ekspektasi tes. Jalankan tanpa opsi tersebut dan laporkan hasilnya."
    if any((first,*low[:len(f)-1])==f for f in FORMATTERS) and not {"--check","--diff","--verify-no-changes","-n"}&set(low):
        return f"{' '.join(run[:2])} menulis ulang kode. Tambahkan --check."
    if first in ("python","python3","py") and "pip" in low[:4]:
        first,plain="pip",plain[plain.index("pip")+1:] if "pip" in plain else plain
    if first in PACKAGES and set(w.lower() for w in plain[:1])&set(PACKAGES[first].split()):
        return f"{first} {plain[0]} mengubah dependensi. Pakai yang sudah terpasang atau npm ci; bila kurang, laporkan ke Lead."
    return None


def branch(folder):
    """(branch that is checked out, is it the trunk). Read from Git's own files, so no process is started for every call."""
    for at in (folder,*folder.parents):
        git=at/".git"
        try:
            if git.is_file():
                git=(at/git.read_text(encoding="utf-8").split(":",1)[1].strip()).resolve()
            if not git.is_dir():
                continue
            common=git/(git/"commondir").read_text(encoding="utf-8").strip() if (git/"commondir").is_file() else git
            head=(git/"HEAD").read_text(encoding="utf-8").strip().removeprefix("ref: refs/heads/")
            default=common/"refs/remotes/origin/HEAD"
            trunks={"main","master"}|({default.read_text(encoding="utf-8").strip().removeprefix("ref: refs/remotes/origin/")} if default.is_file() else set())
            packed=(common/"packed-refs").read_text(encoding="utf-8") if (common/"packed-refs").is_file() else ""
            born=(common/"refs/heads"/head).is_file() or f" refs/heads/{head}\n" in packed
            return head,head in trunks and born
        except (OSError,IndexError):
            return "",True
    return "",False


def engineer(words,cwd):
    """Which Git commands an engineer may run: read, stage, and commit on the card's own branch. The Board does the rest."""
    for sub,args,rest in git_calls(words):
        low=[a.lower() for a in args]
        plain=[a for a in args if not a.startswith("-")]
        force="--force" in low or any(re.match(r"-[a-zA-Z]*f",a) for a in args)
        if sub in GIT_READ or sub in ("init","apply") or sub in ("add","mv","rm") and not force:
            continue
        if sub in GIT_LIST and (plain[0] in GIT_LIST[sub] if plain else sub!="stash" and not {"-d","-m","-f","-c","--delete","--move","--force","--copy"}&set(low)) \
                or sub=="config" and {"--get","--list","-l"}&set(args) or sub=="hash-object" and not any(re.match(r"-[a-zA-Z]*w",a) for a in args):
            continue
        # A refspec or an address could move main or bring in another repository.
        if sub=="fetch" and all(re.fullmatch(r"[\w-]+" if k==0 else r"[\w./-]+",a) for k,a in enumerate(plain)):
            continue
        at=resolve(next((w for k,w in enumerate(rest) if k and rest[k-1]=="-C"),"."),cwd)
        if sub in ("commit","revert"):
            if any(re.match(r"(?i)(GIT_(DIR|WORK_TREE)=|--git-dir|--work-tree|core\.hookspath)",w) for w in words):
                return "Commit dijalankan langsung di folder proyek, tanpa mengganti lokasi Git atau hook."
            if {"--amend","--no-verify"}&set(low) or sub=="commit" and any(re.match(r"-[a-ln-z]*n",a) for a in args):
                return "Commit dibuat baru dan tanpa melewati hook proyek. Hapus --amend atau --no-verify."
            now,main=branch(at)
            if main:
                return f"Commit langsung ke {now or 'branch ini'} tidak diizinkan. Minta Lead menjalankan branch untuk kartunya."
            continue
        if sub=="restore" and "--staged" in low and not {"--worktree","-w"}&set(low):
            continue
        # Unstaging names files. Anything else after reset could be a commit, and that would move the branch.
        files=args[args.index("--")+1:] if "--" in args else None
        if sub=="reset" and not set(low)-{"-q","--quiet","--mixed","--","head",*[a.lower() for a in plain]} and \
                all(a=="HEAD" or a in (files or []) or files is None and (at/a).exists() for a in plain):
            continue
        return f"git {sub} bisa membuang pekerjaan atau memindahkan branch. Yang tersedia: membaca, add, commit, rm, mv, revert, restore --staged. Branch dan pembaruan dari branch utama diatur Lead lewat Board."
    return None


def board_rules(text,every):
    if re.search(r"board\.py|MISSION_BOARD_SCRIPT",text,re.I) and any({"decide","close","reopen","publish","merge"}&{w.lower() for w in words} for words,_ in every):
        return "Keputusan, pengiriman PR, merge, serta menutup dan membuka lagi kartu hanya milik pengguna, lewat panel Herdr."
    if re.search(r"(work|agents)\.sqlite3|\.herdr-mission|mission-desk[\\/]+(?:profiles|engines|repo)\.py|MISSION_ENGINE",text,re.I):
        return "Data Board dan profil agent hanya diubah lewat Board CLI atau Agent Manager."
    return None


def shell(role,text,writes,cwd,root,ps):
    every=calls(text,ps)
    temps=temporary(text,ps)
    reason=board_rules(text,every)
    foreign=[f for f,owner in OWNERS.items() if owner!=role and re.search(r"(?<![\w-])"+re.escape(f),text)]
    for words,targets in every:
        reason=reason or outward(words)
        if writes!="project":
            reason=reason or changes(words,targets,cwd,root,temps)
        else:
            reason=reason or engineer(words,cwd)
        if foreign and (any(name(t) in foreign for t in targets) or program(words) and name(program(words)[0]) in CHANGE|{"sed","perl"}):
            reason=reason or f"{foreign[0]} hanya diisi oleh mission:{OWNERS[foreign[0]]}, supaya pemeriksanya bukan pembuat kode."
    return reason


def write(role,value,writes,cwd,root,names):
    if not isinstance(value,str) or not value:
        return "Path berkas tidak ada."
    path=resolve(value,cwd)
    data=Path(os.path.realpath(os.environ.get("MISSION_BOARD_DATA",str(Path.home()/".herdr-mission"))))
    package=Path(os.path.realpath(Path(__file__).resolve().parents[2]))
    settings=".claude" in path.parts and (path.name.startswith("settings") or "hooks" in path.parts)
    if ".git" in path.parts or settings or inside(path,data) or inside(path,Path.home()/".claude") or (inside(path,package) and not inside(root,package)):
        return "Berkas ini mengatur izin, riwayat, atau Mission sendiri. Agent tidak boleh mengubahnya."
    folder=root/DOCS
    if inside(path,folder):
        owner=OWNERS.get(path.name.lower())
        if path.suffix.lower()==".patch":
            return "Diff dibuat oleh Board dari Git. Minta Lead menjalankan perintah diff."
        if owner and owner in names and owner!=role:
            return f"{path.name} hanya diisi oleh mission:{owner}, supaya pemeriksanya bukan pembuat kode."
        return None
    if writes!="project" and not outside(path,root):
        return f"Peranmu hanya boleh menulis di {DOCS}/<ID>/, atau di folder temp dengan path lengkap. Perubahan kode dikerjakan engineer lewat Lead."
    return None


def web(text,root,limit):
    """Search words and addresses leave this computer, so they may not carry anything about the project or a person."""
    if len(text)>limit:
        return "Kueri terlalu panjang. Kirim kata kunci umum, bukan kode atau isi dokumen."
    if EMAIL.search(text) or SECRET.search(text) or re.search(r"\b[A-Za-z]:\\|/(home|Users)/",text):
        return "Kueri memuat alamat email, rahasia, atau path lokal. Tulis ulang tanpa itu."
    for word in {root.name,Path.home().name}:
        if len(word)>3 and word.lower() not in GENERIC and re.search(r"(?<!\w)"+re.escape(word)+r"(?!\w)",text,re.I):
            return "Kueri memuat nama proyek atau nama pengguna. Tulis ulang dengan istilah umum."
    return None


def follow(role,target,catalog,crew):
    """Continuing an agent keeps what it knows. Good for a maker who fixes its own work, wrong for a checker who must judge afresh.
    crew(agent) gives (role, its card, the cards this session works on), or None. SendMessage can also reach other sessions; that stays shut."""
    if role!="lead":
        return "Hanya orchestrator yang melanjutkan agent. Kembalikan hasilmu ke pengirim tugas."
    found=crew(target) if crew and isinstance(target,str) else None
    if not found:
        return "SendMessage hanya untuk melanjutkan engineer yang sudah dipanggil di sesi ini. Isi `to` dengan ID agent dari hasil panggilannya, atau panggil agent baru lewat tool Agent."
    who,card,cards=found
    who=who.split(":")[-1]
    name=catalog["names"].get(who,who)
    if catalog["writes"].get(who)!="project" or who in OWNERS.values():
        return f"{name} selalu dipanggil baru, supaya penilaiannya tidak terbawa kesimpulan lama. Yang boleh dilanjutkan hanya peran yang mengubah berkas proyek. Pakai tool Agent."
    if who in catalog.get("engines",{}):
        return f"{name} berjalan lewat agent code lain, dan percakapannya tidak disimpan. Panggil baru lewat tool Agent."
    if card not in (cards or [None]):
        return f"{name} dipanggil untuk {card or 'tugas tanpa kartu'}, sedangkan yang sedang jalan {', '.join(cards) or 'tidak ada'}. Untuk pekerjaan lain, panggil agent baru lewat tool Agent."
    return None


def check(event,catalog,root,crew=None):
    """The reason to refuse one tool call, in words the agent can act on, or None."""
    role=str(event.get("agent_type") or "mission:lead").split(":")[-1]
    tool,args=event.get("tool_name"),event.get("tool_input")
    args=args if isinstance(args,dict) else {}
    root=Path(os.path.realpath(root))
    cwd=event.get("cwd") or str(root)
    writes=catalog["writes"].get(role,"docs")
    if tool in ("Agent","Task"):
        target=str(args.get("subagent_type") or "")
        allowed=catalog["delegates"].get(role,[])
        if not target.startswith("mission:") or target.split(":",1)[1] not in allowed:
            return (f"{target or 'Agent tanpa peran'} tidak boleh dipanggil dari mission:{role}. Pilih: "+", ".join("mission:"+a for a in allowed)) if allowed \
                else "Peranmu tidak mendelegasikan. Kembalikan pertanyaan ke pengirim tugas."
    elif tool=="SendMessage":
        return follow(role,args.get("to"),catalog,crew)
    elif tool in ("Write","Edit","NotebookEdit"):
        return write(role,args.get("file_path") or args.get("notebook_path"),writes,cwd,root,catalog["names"])
    elif tool in ("Bash","PowerShell"):
        return shell(role,str(args.get("command") or ""),writes,cwd,root,tool=="PowerShell")
    elif tool=="WebSearch":
        return web(str(args.get("query") or ""),root,300)
    elif tool=="WebFetch":
        url=urlsplit(str(args.get("url") or ""))
        if url.scheme not in ("http","https") or "@" in url.netloc or len(url.query)>200:
            return "Alamat harus http atau https, tanpa kredensial dan tanpa data panjang di dalamnya."
        return web(url.geturl(),root,1000)
    return None
