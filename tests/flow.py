"""Board rules through the real command line: decisions, phases, documents and Git evidence. No model, no user data.
Parts share nothing, so they run side by side."""
import json,os,re,sqlite3,subprocess,sys,tempfile,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root=Path(__file__).resolve().parents[1]
script=str(root/'herdr/mission-desk/board.py')
IDEA=dict(scope='Uji',recommendation='A',alternative='B',risk='C',evidence='D',discussion=['QA — setuju'])

class World:
    def __init__(self,td):
        self.temp=Path(os.path.realpath(td)); self.env=dict(os.environ,HOME=td,USERPROFILE=td,MISSION_RUN=''); self.env.pop('MISSION_BOARD_DATA',None)
    def call(self,*args,project='alpha',ok=True):
        r=subprocess.run([sys.executable,'-I','-X','utf8',script,'--project',str(self.temp/project),*args],capture_output=True,env=self.env)
        assert (r.returncode==0)==ok or ok is None,(args,r.stdout.decode(),r.stderr.decode())
        return json.loads(r.stdout)
    def git(self,*args): return subprocess.run(['git','-c','user.name=uji','-c','user.email=uji@example.invalid',*args],cwd=self.p,check=True,capture_output=True).stdout.decode()
    def begin(self,git=True):
        self.p=self.temp/'alpha'; (self.p/'src').mkdir(parents=True); (self.p/'src/app.py').write_text('a=1\n')
        if git: self.git('init','-q','-b','main'); self.git('add','.'); self.git('commit','-qm','awal')
        self.call('init'); self.c=self.call('add','RS-1','Pencarian')['changed']; self.do('start','Atlas'); return self
    def do(self,cmd,*args,refuse=None):
        out=self.call(cmd,'RS-1',self.c['rev'],*args,ok=refuse is None)
        if refuse: assert refuse in out['error'],(cmd,refuse,out['error']); return out['error']
        self.c=out['changed']
    @property
    def docs(self): return self.p/'docs/mission/RS-1'
    def fill(self,*names,verdict='LULUS',revision=None):
        for n in names:
            text=(self.docs/n).read_text(encoding='utf-8')
            text=re.sub(r'Putusan: \[isi:[^\]]*\]','Putusan: '+verdict,text)
            text=re.sub(r'Revisi: \[isi:[^\]]*\]','Revisi: '+(revision or (self.c.get('change') or {}).get('revision','-')),text)
            (self.docs/n).write_text(re.sub(r'\[isi:[^\]]*\]','diisi untuk uji',text),encoding='utf-8')
    def decide(self,choice='approve',**extra):
        f=self.docs/'proposal.json'; f.write_text(json.dumps(dict(IDEA,**extra))); self.do('ask',str(f)); asked=self.c['proposal']['gate']
        self.do('decide',choice); self.do('start','Atlas'); return asked

def decisions(w):
    global temp
    temp,call=w.temp,w.call
    for folder in ('alpha','beta'):
        (temp/folder).mkdir()
        assert 'error' in call('show',project=folder,ok=False)
        call('init',project=folder)
        call('add','RS-17',folder,project=folder)
    a=call('show')['cards'][0]
    assert a['title']=='alpha' and len(call('show')['cards'])==1
    call('add','RS-17','duplicate',ok=False)
    call('add','../evil','invalid',ok=False)
    call('start','RS-17',a['rev'],'test',project='beta',ok=False)
    def update(k,*args):
        nonlocal a
        a=call(k,a['id'],a['rev'],*args)['changed']
    update('start','Solution Architect')
    update('pause','belum ada data')
    update('start','R&D Lead')
    call('ask','RS-17',a['rev'],str(root/'.claude-plugin/plugin.json'),ok=False)
    update('ask',str(root/'example.json'))
    old=a['rev']
    assert len(call('inbox')['cards'])==1
    assert call('inbox',project='beta')['cards']==[]
    call('finish','RS-17',old,'bypass',ok=False)
    update('decide','revise')
    update('start','Mission Lead')
    call('finish','RS-17',a['rev'],'skip',ok=False)
    update('ask',str(root/'example.json'))
    call('decide','RS-17',old,'approve',ok=False)
    with ThreadPoolExecutor(max_workers=2) as pool:
        res=list(pool.map(lambda _:call('decide','RS-17',a['rev'],'approve',ok=None),range(2)))
    assert sum('error' in x for x in res)==1
    a=call('show')['cards'][0]
    assert a['stage']=='ready'
    update('start','Engineer')
    assert 'ukuran' in call('finish',a['id'],a['rev'],'tes lokal selesai',ok=False)['error']
    update('close','tes lokal selesai')
    assert a['stage']=='done' and call('inbox')['cards']==[]
    assert len(call('history','RS-17')['history'])==11
    assert call('show',project='beta')['cards'][0]['stage']=='backlog'
    call('start','RS-17',a['rev'],'reopen',ok=False)
    a=call('add','RS-22','reject scenario')['changed']
    update('start','Lead')
    update('ask',str(root/'example.json'))
    update('decide','reject')
    assert a['stage']=='rejected'
    call('start',a['id'],a['rev'],'retry',ok=False)
    assert not list((temp/'alpha').iterdir())

def small(w):
    """Size S: build, one independent review, done."""
    w.begin(); w.do('next',refuse='ukuran'); w.do('triage','X',refuse='S, M atau L'); w.do('triage','S')
    assert w.c['phase']=='build' and w.c['base'] and not (w.p/'docs').exists()
    w.do('diff',refuse='Belum ada perubahan'); w.do('next',refuse='diff belum dibuat')
    (w.p/'src/app.py').write_text('a=2\n'); (w.p/'src/baru file é.py').write_text('b=1\n'); (w.p/'.env').write_text('KUNCI=RAHASIA_1'); (w.p/'src/password.py').write_text('def reset(): pass\n'); (w.p/'credentials.json').write_text('RAHASIA_2')
    (w.p/'__pycache__').mkdir(); (w.p/'__pycache__/x.pyc').write_text('x')
    before=w.git('status','--porcelain'),(w.p/'.git/index').read_bytes(),sum(1 for f in (w.p/'.git/objects').rglob('*') if f.is_file())
    w.do('diff')
    after=w.git('status','--porcelain').replace('?? docs/\n',''),(w.p/'.git/index').read_bytes(),sum(1 for f in (w.p/'.git/objects').rglob('*') if f.is_file())
    assert before==after,'capturing a diff leaves the repository alone'
    patch=(w.docs/'changes.patch').read_text(encoding='utf-8')
    assert '+a=2' in patch and 'baru file é.py' in patch and 'def reset' in patch and 'RAHASIA' not in patch and 'credentials.json' in patch and 'pycache' not in patch,patch
    assert w.c['change']['revision'] in patch.splitlines()[1] and 'files' not in w.c['change'] and w.c['change']['hidden']==['.env','credentials.json'],w.c['change']
    w.do('next'); assert w.c['phase']=='verify' and [f.name for f in sorted(w.docs.glob('*.md'))]==['review.md']
    w.do('finish','selesai',refuse='bagian belum diisi'); w.fill('review.md',verdict='BLOKIR'); w.do('finish','selesai',refuse='putusan review.md: BLOKIR')
    # The code moves after it was reviewed: the old verdict no longer counts.
    w.do('back','build','Perbaiki temuan'); (w.p/'src/app.py').write_text('a=3\n'); w.do('next',refuse='kode berubah sejak diff'); w.do('diff'); w.do('next')
    text=(w.docs/'review.md').read_text(encoding='utf-8').replace('BLOKIR','LULUS'); (w.docs/'review.md').write_text(text,encoding='utf-8')
    w.do('finish','selesai',refuse='tidak menyebut revisi'); (w.docs/'review.md').write_text(re.sub('Revisi: .*','Revisi: '+w.c['change']['revision'],text),encoding='utf-8')
    (w.p/'src/app.py').write_text('a=4\n'); assert 'src/app.py' in w.do('finish','selesai',refuse='kode berubah'); (w.p/'src/app.py').write_text('a=3\n')
    # Committing the reviewed code changes nothing about its content.
    w.git('add','src'); w.git('commit','-qm','ubah'); w.do('next',refuse='fase terakhir'); w.do('finish','review lulus'); assert w.c['stage']=='done'
    snap=w.call('snapshot')['cards'][0]; assert snap['route']==['build','verify'] and snap['ends']=={} and [s['phase'] for s in snap['steps']]==['build','verify','build','verify'] and [d['name'] for d in snap['docs']]==['review.md'] and snap['left']==[]

def medium(w):
    """Size M: G2 and G3, bound to the exact documents, then live."""
    w.begin(); w.do('triage','M'); assert w.c['phase']=='discovery' and 'RS-1' in (w.docs/'prd.md').read_text(encoding='utf-8') and '*.patch' in (w.p/'docs/mission/.gitignore').read_text()
    w.do('next',refuse='prd.md'); w.fill('prd.md'); w.do('next'); assert w.c['phase']=='design' and not (w.docs/'threat-model.md').exists()
    f=w.docs/'proposal.json'; f.write_text(json.dumps(IDEA)); w.do('ask',str(f),refuse='G2 belum bisa diajukan')
    assert w.decide(gate=False) is None and not w.c['gates'],'a side question passes no gate'
    w.fill('design.md','test-plan.md'); w.do('next',refuse='G2 belum disetujui')
    f.write_text(json.dumps(IDEA)); w.do('ask',str(f)); (w.docs/'design.md').write_text('ubah diam-diam '*20,encoding='utf-8'); w.do('decide','approve',refuse='Dokumen berubah'); w.do('decide','revise'); w.do('start','Atlas')
    w.do('finish','x',refuse='Ajukan ulang'); assert w.decide()=='G2' and set(w.c['gates'])=={'G2'}
    (w.docs/'design.md').write_text('ubah sesudah disetujui '*20,encoding='utf-8'); w.do('next',refuse='ajukan ulang'); assert w.decide()=='G2'
    # Closed by mistake right after the decision. The person opens it again and the decision still counts.
    w.do('close','approve'); w.do('start','Atlas',refuse='Transisi ditolak'); w.do('reopen'); assert (w.c['stage'],w.c['phase'],set(w.c['gates']),w.c.get('closed'))==('paused','design',{'G2'},None),w.c
    w.do('reopen',refuse='Transisi ditolak'); w.do('start','Atlas'); w.do('next')
    assert w.c['phase']=='build'; (w.p/'src/app.py').write_text('a=2\n'); w.do('diff'); w.do('next'); w.fill('review.md','verification.md'); w.do('next')
    w.do('diff',refuse='fase build atau verify'); (w.p/'src/app.py').write_text('a=9\n'); w.fill('launch.md'); w.do('ask',str(f),refuse='kode berubah'); (w.p/'src/app.py').write_text('a=2\n')
    w.do('back','design','Desain keliru'); assert w.c['gates']=={},'going back withdraws the decision'; assert w.decide()=='G2'; w.do('next'); w.do('next'); w.do('next')
    w.do('triage','S',refuse='hanya bisa dinaikkan'); w.do('triage','M','--until','readiness',refuse='hanya bisa diperpanjang'); assert w.decide()=='G3'; w.do('next')
    w.do('next',refuse='rollout.md'); w.fill('rollout.md'); w.do('finish','x',refuse='masih di fase rollout'); w.do('next'); w.fill('outcome.md'); w.do('finish','Hasil diukur'); assert w.c['stage']=='done'; w.do('reopen',refuse='selesai lewat alurnya')
    snap=w.call('snapshot')['cards'][0]; assert snap['ends']=={'design':'G2','readiness':'G3'} and [s['phase'] for s in snap['steps']]==['discovery','design','build','verify','readiness','design','build','verify','readiness','rollout','operate'],snap['steps']

def large(w):
    """Size L adds G1, a threat model and a security review. A project without a service may stop at readiness."""
    w.begin(); w.do('triage','S'); w.do('triage','L','--until','readiness'); w.fill('prd.md'); w.do('next',refuse='G1 belum disetujui'); assert w.decide()=='G1'; w.do('next')
    w.fill('design.md','test-plan.md'); f=w.docs/'proposal.json'; w.do('ask',str(f),refuse='threat-model.md'); w.fill('threat-model.md'); assert w.decide()=='G2'; w.do('next')
    (w.p/'src/app.py').write_text('a=2\n'); w.do('diff'); w.do('next'); w.fill('review.md','verification.md'); w.do('next',refuse='security-review.md'); w.fill('security-review.md'); w.do('next')
    w.fill('launch.md'); w.do('finish','x',refuse='G3 belum disetujui'); assert w.decide()=='G3'; w.do('finish','Siap dirilis'); assert w.c['stage']=='done'

def places(w):
    """No Git, an empty repository, a project in a subfolder, and cards made by v2.1."""
    w.begin(git=False); w.do('triage','S'); assert w.c['base'] is None; w.do('diff',refuse='bukan repositori Git'); w.do('next'); w.fill('review.md'); w.do('finish','tanpa Git')
    w.git('init','-q'); w.c=w.call('add','RS-2','x')['changed']; go=lambda cmd,*a:w.call(cmd,'RS-2',w.c['rev'],*a)['changed']
    w.c=go('start','A'); w.c=go('triage','S'); w.c=go('diff'); assert w.c['change']['added']==1,w.c['change']
    w.git('add','src'); w.git('commit','-qm','x'); 
    sub='alpha/src'; w.call('init',project=sub); c=w.call('add','S-1','sub',project=sub)['changed']
    def files(): (w.p/'src/dalam').mkdir(); (w.p/'src/dalam/b.py').write_text('b=1\n'); (w.p/'luar.txt').write_text('luar')
    for cmd,*a in (('start','A'),('triage','S'),('diff',)):
        if cmd=='diff': files()
        c=w.call(cmd,'S-1',c['rev'],*a,project=sub)['changed']
    text=(w.p/'src/docs/mission/S-1/changes.patch').read_text(encoding='utf-8'); assert 'a/dalam/b.py' in text and 'luar' not in text,text
    w.call('init',project='alpha'); db=sqlite3.connect(w.temp/'.herdr-mission/work.sqlite3'); key=os.path.normcase(str(w.p))
    old=dict(id='P-1',title='Kartu lama',stage='active',owner='Atlas',proposal=None,choice=None,note='',rev='r1',updated='2026-12-31T00:00:00+00:00')
    with db: db.execute('INSERT INTO cards VALUES (?,?,?)',(key,'P-1',json.dumps(old)))
    db.close(); snap=w.call('snapshot'); assert any(c['id']=='P-1' and 'route' not in c for c in snap['cards'])
    f=w.temp/'i.json'; f.write_text(json.dumps(IDEA)); c=w.call('ask','P-1','r1',str(f))['changed']; assert c['proposal']['gate'] is None
    c=w.call('decide','P-1',c['rev'],'approve')['changed']; c=w.call('start','P-1',c['rev'],'A')['changed']; assert w.call('finish','P-1',c['rev'],'aturan lama')['changed']['stage']=='done'

PARTS=dict(decisions=decisions,small=small,medium=medium,large=large,places=places)
def one(name):
    began=time.time()
    with tempfile.TemporaryDirectory(prefix='mission test ',ignore_cleanup_errors=True) as td: PARTS[name](World(td))
    return f'PASS | {name:9} | {time.time()-began:.1f}s'
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool: jobs={n:pool.submit(one,n) for n in (sys.argv[1:] or PARTS)}
    for n,j in jobs.items(): print(j.result() if not j.exception() else f'FAIL | {n} | {j.exception()!r}')
    sys.exit(any(j.exception() for j in jobs.values()))
