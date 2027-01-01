// The real mod files, loaded as ES modules over doubles of Herdr's three libraries.
// Real Python services, disposable home. Parts run side by side: node tests/panel.mjs [part]
import {mkdtempSync,rmSync,mkdirSync,cpSync,readFileSync,readdirSync,writeFileSync,existsSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath,pathToFileURL} from "node:url";
import {spawn,spawnSync} from "node:child_process";
import assert from "node:assert/strict";
const base=fileURLToPath(new URL("../",import.meta.url)),src=join(base,"herdr"),win=process.platform==="win32";
const PY=win?["py","-3"]:["python3"],PARTS={shared,projects,workspace,task,explorer,split,dialogs,phases,pull,manager,access,engine,editor,reader};
const wait=ms=>new Promise(r=>setTimeout(r,ms));

if(!process.argv[2]){
  const done=await Promise.all(Object.keys(PARTS).map(part=>new Promise(r=>{
    const p=spawn(process.execPath,[fileURLToPath(import.meta.url),part],{encoding:"utf8"});let out="";
    p.stdout.on("data",d=>out+=d);p.stderr.on("data",d=>out+=d);p.on("close",code=>{console.log(out.trim());r(code);});})));
  process.exit(done.some(Boolean)?1:0);
}

// ---- Doubles
const home=mkdtempSync(join(tmpdir(),"mission-ui-")).replace(/\\/g,"/");
const H=globalThis.H={shared:{},spaces:[],panes:[],terminals:[],calls:[],overlays:[],notes:[],props:{},pending:0,started:0,timers:[],folder:null};
const make=(id=null)=>{
  const el={kids:[],id_:id,on:{}};
  const api={id(s){el.id_=s;return p;},child(c){el.kids.push(c);return p;},children(l){el.kids.push(...l);return p;},content(c){el.kids.push(c);return p;},
    when(x,f){return x?f(p):p;},loop(k,o){el.loop=[k,o];return p;},on_click(f){el.on.click=f;return p;},on_change(f){el.on.change=f;return p;},on_link_click(f){el.on.link=f;return p;},on_key_down(f){el.on.key=f;return p;},
    highlight_range(...m){(el.marks??=[]).push(m);return p;},text_color(c){el.ink=c;return p;},bg(c){el.fill=c;return p;},tooltip(s){el.tip=s;return p;},el};
  const p=new Proxy(el,{get(_,k){return k in api?api[k]:k==="then"?undefined:()=>p;}});
  return p;
};
class Field{constructor({value="",...o}={}){this.v=value;this.o=o;this.h={};}static new(o){return new this(o);}
  value(){return this.v;}on(k,f){this.h[k]=f;}focus(){this.focused=true;this.h.focus?.({},cx);}release(){this.released=true;}
  set_value(v){this.v=v;this.h.change?.({},cx);}set_soft_wrap(){}
  selected_range(){return this.range||{start:0,end:0};}set_selected_range(r){this.range=r;}}
const widget=()=>({new:(a)=>make(typeof a==="string"?a:null)});
Object.assign(H,{make,Field,widget,home,exec(cmd,args,{cwd}={}){
  H.pending++;H.started++;
  return new Promise(r=>{const p=spawn(cmd,args,{cwd,env:H.env});let stdout="",stderr="";p.stdout.setEncoding("utf8");
    p.stdout.on("data",d=>stdout+=d);p.stderr.on("data",d=>stderr+=d);p.on("close",code=>{H.pending--;r({code,stdout,stderr});});});}});
H.env={...process.env,HOME:home,USERPROFILE:home,MISSION_PACKAGE:base,MISSION_BOARD_DATA:home+"/data",MISSION_RUN:""};
const names={
  "gpui-kit":'const {make}=H;export class View{};export const div=()=>make(),svg=()=>make(),image=()=>make(),PathBuilder={},Background={};',
  "gpui-base":`const {make,Field,widget}=H;export const h_flex=()=>make(),v_flex=()=>make(),Button=widget(),Checkbox=widget(),Input=widget(),Textarea=widget(),Editor=widget(),
    Popup={new:(id,t)=>make(id).child(t)},ScrollHandle={new:()=>({to:[],scroll_to_item(i){this.to.push(i);},viewport_size:()=>({width:800,height:500})})},
    TextView={markdown:(id,text)=>make(id).child(text)};export class InputState extends Field{};export class TextareaState extends Field{};export class EditorState extends Field{};`,
  "herdr":`const list=(n,r)=>(...a)=>{H.calls.push([n,...a]);return r;};
    export const checking=()=>false,props=()=>H.props,theme=()=>new Proxy({},{get:(_,k)=>"#"+String(k)}),settings=()=>({font_family:"mono",font_size:13}),
    appHome=()=>H.home,home=()=>H.home,spaces=()=>H.spaces,panes=()=>H.panes,terminals=()=>H.terminals,shared=k=>H.shared[k],
    setShared=(k,v)=>{H.shared[k]=v;},run=list("run"),notify=n=>{H.notes.push(n);},openOverlay=o=>{H.overlays.push(o);},closeOverlay=()=>{H.overlays.pop();},
    exec=(...a)=>H.exec(...a),window=()=>({visible:true,platform:"windows"}),watchFolder=()=>new Promise(()=>{}),keys=()=>[],layout=()=>null,layoutOptions=()=>({}),
    knownAgents=async()=>[{key:"mission-v2",installed:true,run:["C:/paket/Armada.cmd"]}],pickFolder=async()=>H.folder,
    readTextFile=async p=>H.files&&p in H.files?H.files[p]:H.disk,writeTextFile=async(p,s,expected)=>{if(H.disk!==undefined){if(H.disk!==expected)throw Error("changed");H.disk=s;}else H.write(p,s);},
    nextCommand=()=>new Promise(()=>{}),focused=()=>H.focused??null;`};
H.write=(p,s)=>writeFileSync(p,s);
writeFileSync(home+"/package.json",'{"type":"module"}');
for(const [n,code] of Object.entries(names)){mkdirSync(home+"/node_modules/"+n,{recursive:true});
  writeFileSync(home+"/node_modules/"+n+"/package.json",'{"type":"module","main":"index.js"}');writeFileSync(home+"/node_modules/"+n+"/index.js",code);}
cpSync(src,home+"/mods",{recursive:true});

const cx={focus_handle:()=>({focus(){H.keys=this;}}),write_to_clipboard(s){H.clip=s;},open_url(u){H.calls.push(['url','open',u]);},notify(){},stop_propagation(){},sleep:()=>new Promise(()=>{}),timer:{every(_ms,f){H.timers.push(f);}},spawn(f){Promise.resolve(f(cx)).catch(e=>{H.failed=e;});}};
/** Runs timers until every service call has answered and nothing new starts. */
async function settle(){
  for(let quiet=0;quiet<2;){
    const n=H.started;
    for(const t of H.timers)t(cx);
    do await wait(8);while(H.pending);
    await wait(2);
    if(H.failed)throw H.failed;
    quiet=H.started===n?quiet+1:0;
  }
}
async function open(mod,props={}){
  const {default:C}=await import(pathToFileURL(home+"/mods/"+mod+"/main.js"));
  const v=new C();H.props=props;v.init?.({},cx);
  let at={};
  const draw=()=>{H.props=props;at={};const text=[];
    const walk=n=>{if(n===null||n===undefined)return;if(typeof n==="string"||typeof n==="number")return void text.push(String(n));
      const e=n.el;if(!e)return;if(e.id_!==null)at[e.id_]=e;e.kids.forEach(walk);};
    walk(v.render(cx));return text.join("\n");};
  const act=async(id,kind,...a)=>{draw();const e=at[id];assert(e?.on[kind],"no "+kind+" on "+id+": "+Object.keys(at).filter(k=>at[k].on[kind]).join(" "));H.props=props;e.on[kind](...a,cx);await settle();return draw();};
  await settle();draw();
  return {v,draw,at:id=>{draw();return at[id];},ids:()=>{draw();return Object.keys(at);},click:id=>act(id,"click",{click_count:1}),check:(id,on)=>act(id,"change",on)};
}
const cli=(project,...a)=>JSON.parse(spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/board.py","--project",project,...a],{encoding:"utf8",env:H.env}).stdout);
const hook=(project,run,event)=>{const r=spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/board.py","--hook"],
  {encoding:"utf8",env:{...H.env,MISSION_RUN:run,MISSION_PROJECT:project},input:JSON.stringify(event)});assert.equal(r.status,0,r.stderr);};
const project=name=>{const d=home+"/"+name;mkdirSync(d,{recursive:true});return d;};
const space=(id,folder,tabs,active=false)=>({id,name:folder.split("/").pop(),folder,active,machine:null,branch:"main",status:"idle",tabs});
const added=(...folders)=>{H.shared["mission.projects"]=Object.fromEntries(folders.map(f=>[f.toLowerCase(),true]));};
const last=n=>H.calls.filter(c=>c[1]===n).at(-1)?.[2];

// ---- Parts
async function shared(){
  const canon=readFileSync(join(src,"mission-desk/ui.js"));let copies=0;
  for(const m of readdirSync(src)){
    const f=join(src,m,"ui.js");
    if(existsSync(f)&&m!=="mission-desk"){copies++;assert(canon.equals(readFileSync(f)),m+"/ui.js differs from mission-desk/ui.js");}
  }
  assert.equal(copies,6);
  assert(readFileSync(join(src,"mission-editor/md.js")).equals(readFileSync(join(src,"mission-files/md.js"))),"mission-files/md.js differs from mission-editor/md.js");
  const layout=JSON.stringify(JSON.parse(readFileSync(join(src,"armada.json"),"utf8")));
  for(const [,m] of layout.matchAll(/"mod":"(mission-[a-z]+)"/g))assert(existsSync(join(src,m,"main.js")),m);
  assert(!/preview capture|App Preview/i.test(layout));
  const u=await import(pathToFileURL(home+"/mods/mission-desk/ui.js"));
  const c=(agent,parent,started)=>({run:"r",agent,parent,started});
  assert.deepEqual(u.tree([c("a","lead",1),c("b","a",2),c("d",null,3),c("e","gone",4)]).map(x=>x.call.agent+x.depth),["a0","b1","d0","e0"]);
  assert.deepEqual(u.tree([c("a","b",1),c("b","a",2)]).map(x=>x.call.agent),["a","b"],"a loop still lists every call once");
  assert.equal(u.elapsed(3725000),"01:02:05");assert.equal(u.elapsed(null),"—");
  assert.equal(u.callState({state:"working",started:Date.now()-7200000}),"unknown");
  // Work in progress comes first whatever the order, then what waits. A parent stays above a child that is still at work.
  const now=Date.now(),call=(agent,state,began,took,more={})=>({run:"r",agent,state,started:now-began,ended:took===null?null:now-began+took,...more});
  const list=[call("old","done",9000,5000),call("mid","done",7000,100),call("busy","working",6000,null),call("new","done",1000,900),call("asked","waiting",500,null)];
  const order=(calls,how)=>u.arrange(calls,how).map(x=>x.agent).join(" ");
  assert.equal(order(list),"busy asked new mid old");assert.equal(order(list,"old"),"busy asked old mid new");assert.equal(order(list,"long"),"busy asked old new mid");
  const family=[call("lead2","done",9000,10),call("late","done",100,10),call("kid","working",50,null,{parent:"lead2"})];
  assert.equal(u.tree(u.arrange(family)).map(x=>x.call.agent+x.depth).join(" "),"lead20 kid1 late0");
  assert.deepEqual(u.arrange([call("a","done",2,1,{parent:"b"}),call("b","done",1,1,{parent:"a"})]).length,2,"a loop ends");
  // A call belongs to the phase its card was in when it began, and a second visit is a second round.
  const at=s=>new Date(now-s*1000).toISOString(),card={route:["build","verify"],steps:[["build",90],["verify",60],["build",40],["verify",20]].map(([phase,s])=>({phase,at:at(s)}))};
  const where=(s,more)=>{const x=u.phaseAt(card,call("x","done",s*1000,1,more));return x.phase+x.round;};
  assert.deepEqual([95,80,50,30,10].map(s=>where(s)),["build1","build1","verify1","build2","verify2"]);
  assert.equal(where(80,{resumed:now-30000}),"build2","a continued engineer works in the later round");
  assert.deepEqual(u.phaseAt({route:["build"],steps:[{phase:"triage",at:at(9)}]},call("x","done",1,1)),{phase:"build",round:1});
  // One list for each card: the card in use first, then the latest. A child goes with its parent.
  const data={cards:[{id:"P-1"},{id:"P-2"},{id:"P-3"}],sessions:[],assignments:[{run:"r",id:"P-2"}],activity:[call("a","done",9000,1,{label:"Cek P-1"}),call("b","done",8000,1,{label:"Cek P-2"}),
    call("c","done",7000,1,{label:"Bagian kecil",parent:"b"}),call("d","done",100,1,{label:"Cek P-3"}),call("e","done",50,1,{label:"Riset bebas"}),call("f","waiting",5,null,{label:"Belum mulai"})]};
  assert.deepEqual(u.byCard(data,"r").map(g=>g.id+":"+g.calls.map(x=>x.agent).join("")),["P-2:bcf",":e","P-3:d","P-1:a"]);
  // Who is at work is known per card. Atlas counts only while its own terminal is busy and no agent of its session is.
  const tab={id:"t1",name:"Atlas",active:true},room={id:"s1",tabs:[tab]},pane=status=>{H.panes=[{pane:"p1",tab:"t1",terminal:"7",status}];};
  Object.assign(data,{team:{lead:"Atlas · Mission Lead",roles:{}},sessions:[{run:"r",name:"Atlas",terminal:"7",ended:null}]});
  pane("working");assert.deepEqual(u.workers(room,data),{"P-2":"Atlas bekerja"});pane("idle");assert.deepEqual(u.workers(room,data),{});
  data.activity.push(call("g","working",5,null,{label:"Cek P-3"}),call("h","working",5,null,{label:"Cek P-3"}));pane("working");assert.deepEqual(u.workers(room,data),{"P-3":"2 agent aktif"});H.panes=[];
}

async function projects(){
  const p=project("Nusantara"),q=project("Rimba Lab"),tab=id=>[{id,name:"Terminal",active:true}];
  H.spaces=[space("s1",p,tab("t1"),true),space("s2",q,tab("t2")),{...space("s3",H.home,tab("t3")),folder:"",name:"~"}];
  const tree=await open("mission-projects",{part:"tree"}),page=await open("mission-projects",{part:"empty"}),desk=await open("mission-desk",{mode:"board"});
  const names=()=>tree.ids().filter(id=>id.startsWith("project-s"));
  // Open spaces are not projects until their folder is added, and nothing is read for them.
  assert.deepEqual(names(),[]);assert.match(tree.draw(),/Belum ada proyek/);assert(!H.calls.length);
  assert.match(page.draw(),/^Belum ada proyek\n[\s\S]*Add project\n3 ruang Herdr lain/);assert.match(desk.draw(),/Tambahkan proyek/);
  await tree.click("agent-manager");assert.match(H.notes.at(-1).body,/Buka proyek dahulu/);
  H.folder=null;await page.click("add-first");assert.deepEqual(names(),[],"a cancelled picker adds nothing");
  // Adding an open folder brings its own space back; no second one is made.
  H.folder=p.toUpperCase().replace(/\//g,"\\")+"\\";await page.click("add-first");
  assert.deepEqual(names(),["project-s1"]);assert.equal(last("space.select").id,"s1");assert.equal(last("space.new"),undefined);
  assert.match(tree.draw(),/Nusantara/);assert(!/Rimba Lab|Home/.test(tree.draw()));assert.match(desk.draw(),/0 tugas/);
  // Another space on screen shows the page again instead of that space.
  H.spaces[0].active=false;H.spaces[1].active=true;assert.match(page.draw(),/^Pilih proyek\n[\s\S]*2 ruang/);assert.match(desk.draw(),/Tambahkan proyek/);
  H.folder=H.home;await tree.click("add-project");assert.deepEqual(names(),["project-s1","project-s3"],"the home space has no folder of its own");
  // A folder without a space gets one, and is a project from the start.
  const r=project("Baru");H.folder=r;await tree.click("add-project");assert.equal(last("space.new").folder,r);
  H.spaces.push(space("s4",r,tab("t4")));assert.deepEqual(names(),["project-s1","project-s3","project-s4"]);
  // Spaces on another machine come with the machine.
  H.spaces.push({...space("s5","/srv/app",tab("t5")),machine:"server"});assert(names().includes("project-s5"));
}

async function workspace(){
  const p=project("Nusantara"),q=project("Rimba Lab");
  cli(p,"init");
  const run=cli(p,"session","Atlas · Ekspor laporan").run,card=cli(p,"add","P03-01","Ekspor laporan bulanan").changed;
  H.env.MISSION_RUN=run;cli(p,"start","P03-01",card.rev,"Frontend Engineer");H.env.MISSION_RUN="";
  const agent=(id,role,label,by,byRole)=>hook(p,run,{hook_event_name:"PreToolUse",tool_name:"Agent",tool_use_id:id,tool_input:{subagent_type:"mission:"+role,description:label},agent_id:by,agent_type:byRole});
  const life=(k,a,role)=>hook(p,run,{hook_event_name:k,agent_id:a,agent_type:"mission:"+role});
  agent("d1","solution-architect","Periksa kontrak");life("SubagentStart","sa","solution-architect");
  agent("d2","security","Review akses","sa","mission:solution-architect");life("SubagentStart","sec","security");
  hook(p,run,{hook_event_name:"PostToolUse",tool_name:"Read",tool_use_id:"t1",tool_input:{file_path:p+"/app/identity.py"},agent_id:"sec",agent_type:"mission:security"});
  life("SubagentStop","sec","security");
  hook(p,run,{hook_event_name:"PostToolUse",tool_name:"Agent",tool_use_id:"d2",tool_input:{subagent_type:"mission:security"},tool_response:{agentId:"sec"},agent_id:"sa",agent_type:"mission:solution-architect"});
  agent("d3","qa","Validasi mobile");
  const db=cli(p,"snapshot");assert.equal(db.sessions[0].run,run);
  // The terminal is bound by the launcher; here the pane stands in for it.
  added(p,q);const u=await import(pathToFileURL(home+"/mods/mission-pane/ui.js"));
  H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:false},{id:"t1",name:"Atlas · Ekspor laporan",named:true,active:true}],true),space("s2",q,[{id:"t9",name:"Terminal",active:true}])];
  H.panes=[{pane:"p0",tab:"t0",terminal:"7"},{pane:"p1",tab:"t1",terminal:"8",program:{agent:true,name:"Claude"}},{pane:"p9",tab:"t9",terminal:"9"}];
  // Claude typed by hand in a project's terminal says that it is not Atlas, and offers the way there.
  const head=async(terminal,program,parent)=>{H.panes[0]={pane:"p0",tab:"t0",terminal,program,cwd:p};H.terminals=[{address:terminal,parent}];return open("mission-pane",{pane:"p0"});};
  const claude={key:"claude",agent:true,name:"Claude Code"};let bar=await head("7",claude);
  assert.match(bar.draw(),/Claude Code\n[\s\S]*Claude biasa, bukan Atlas\nBuka Atlas/);await bar.click("open-lead");assert.equal(H.overlays.pop().props.view,"session");
  for(const [program,parent] of [[{key:"shell",shell:true,name:"powershell"}],[{key:"codex",agent:true,name:"Codex"}],[claude,"8"]])assert(!/bukan Atlas/.test((await head("7",program,parent)).draw()),program.name+parent);
  const own=H.shared["mission.projects"];H.shared["mission.projects"]={};assert(!/bukan Atlas/.test((await head("7",claude)).draw()),"a folder outside PROJECTS is left alone");H.shared["mission.projects"]=own;
  const sessions=u.entry(p).data.sessions;sessions[0].terminal="7";bar=await head("7",claude);assert(/Atlas · Orchestrator/.test(bar.draw())&&!/bukan Atlas/.test(bar.draw()));sessions[0].terminal=null;
  H.panes[0]={pane:"p0",tab:"t0",terminal:"7"};H.terminals=[];
  const tree=await open("mission-projects",{part:"tree"});
  let text=tree.draw();
  for(const s of ["Agent Manager","28 profil tim","PROJECTS","Nusantara","main","primary","Terminal","New session","Rimba Lab"])assert(text.split("\n").includes(s),s+"\n"+text);
  // No terminal claims the run yet, so it is listed as history.
  assert.match(await tree.click("past-s1"),/Atlas · Ekspor laporan/);
  assert.match(tree.draw(),/Solution Architect\n·*[\s\S]*Security Engineer\n✓/);
  await tree.click("role-s1-"+run+"/sec");
  assert.deepEqual([last("tab.new").mod,last("tab.new").name],["mission-agent","Security Engineer"]);
  await tree.click("project-s2");assert.equal(last("space.select").id,"s2");assert.equal(H.shared["mission.open"].s1,true);
  await tree.click("agent-manager");assert.equal(last("tab.new").mod,"mission-manager");
  await tree.click("new-session-s1");assert.equal(H.overlays.pop().props.view,"session");
  H.folder=q.toUpperCase();await tree.click("add-project");assert.equal(last("space.select").id,"s2","an open folder is selected, not added twice");

  const detail=await open("mission-agent",{space:"s1"});text=detail.draw();
  for(const s of ["Security Engineer","Review akses","Delegasi dari","Solution Architect","Terverifikasi","app/identity.py","mission:security"])assert(text.includes(s),s+"\n"+text);
  await detail.click("tool-0");assert.deepEqual(last("tab.new").props,{file:p+"/app/identity.py",relative:"app/identity.py"});
  await detail.click("detail-role");assert.equal(H.shared["mission.manager"].role,"security");
  await detail.click("detail-lead");assert.match(H.notes.at(-1).body,/sudah ditutup/);
  assert.match(await detail.click("detail-parent"),/Mendelegasikan ke\nSecurity Engineer/);

  const desk=await open("mission-desk",{mode:"activity"});text=desk.draw();
  assert.match(text,/P03-01\nEkspor laporan bulanan\n1\/3 selesai\nSolution Architect/);assert.match(text,/Quality Engineer\nValidasi mobile\nMenunggu\n—/);assert.match(text,/1 agent aktif/);
  // Only what runs breathes: one dot and one edge here, for the architect.
  const breathing=view=>{let n=0;const walk=e=>{if(!e?.el)return;if(e.el.loop)n++;e.el.kids.forEach(walk);};H.props={};walk(view.v.render(cx));return n;};
  assert.equal(breathing(desk),2);
  await desk.click("sort");assert.match(desk.draw(),/Terbaru\n[\s\S]*Terlama\nDurasi/);await desk.click("sort-old");assert.equal(H.shared["mission.sort"],"old");assert.match(desk.draw(),/Logs\n1 agent aktif\nTerlama/);
  await desk.click("sort");await desk.click("sort-new");
  assert(!/Solution Architect/.test(await desk.click("fold-P03-01")));assert.match(await desk.click("fold-P03-01"),/Solution Architect/);
  assert.match(await desk.click("page-map"),/◆ Atlas · Mission Lead\nP03-01 · Ekspor laporan bulanan\nDikerjakan\nKartu ini belum diberi ukuran/);
  assert.equal(breathing(desk),2,"the dot and the outline of one node");
  assert.match(await desk.click("page-logs"),/Security Engineer\nRead app\/identity\.py · Selesai/);
  // An engineer that continues is at work again, under its new label, and its time starts again.
  hook(p,run,{hook_event_name:"PostToolUse",tool_name:"SendMessage",tool_use_id:"m1",tool_input:{to:"sec",summary:"P03-01 perbaiki"},tool_response:{success:true,resumedAgentId:"sec"},agent_type:"mission:lead"});
  life("SubagentStart","sec","security");await desk.v.reload?.();const again=cli(p,"snapshot").activity.find(a=>a.agent==="sec");
  assert.equal(again.state,"working");assert(again.resumed>=again.started);
  assert.equal(u.callState({...again,started:Date.now()-9e6}),"working","an old first start does not make a continued agent uncertain");
  assert.equal(u.callState({...again,resumed:Date.now()-9e6}),"unknown");assert(u.callTime({...again,started:0})<6e4);
  assert.equal(u.callLabel(again,"-"),"Dilanjutkan · P03-01 perbaiki");assert.equal(u.callLabel({},"-"),"-");
  assert.equal((await open("mission-desk",{mode:"map"})).v.page,"map","a Mission Map tab from v2.0 still opens the map");
  u.stale();await settle();const board=await open("mission-desk",{mode:"board"});text=board.draw();
  assert.match(text,/2 agent aktif/);assert.equal(breathing(board),2);assert.match(text,/Kanban Board\n1 tugas\nInbox 0/);assert.match(text,/In Progress\n1\nP03-01/);assert(!text.includes("App Preview"));
  await board.click("card-P03-01");assert.equal(H.overlays.pop().props.view,"card");
  // Another project shows its own data, and remembers nothing of this one.
  H.spaces[0].active=false;H.spaces[1].active=true;await settle();
  assert.match(desk.draw(),/Belum ada peristiwa/);assert.match(board.draw(),/0 tugas/);
}

async function task(){
  const p=project("Nusantara");cli(p,"init");cli(p,"add","P03-01","Ekspor laporan bulanan");
  added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];const u=await import(pathToFileURL(home+"/mods/mission-agent/ui.js"));
  // Each agent shows its own card, also after the session moved to another one. Without a link its title names the card.
  const own=c=>u.cardOf({cards:[{id:"P03-01"},{id:"P07-04"}]},c)?.id;
  assert.equal(own({task:null,label:"Tinjau desain P03-01"}),"P03-01");
  // A session can have another card open when it calls an agent. The title knows better.
  assert.equal(own({task:"P03-01",label:"Cek P07-04"}),"P07-04");assert.equal(own({task:"P03-01",label:"Cek P07-04 setelah P03-01"}),"P03-01","of two named cards, the recorded one");
  assert.equal(own({task:"P03-01",label:"Cek UTF-8"}),"P03-01");assert.equal(own({task:"P03-01"}),"P03-01");
  const family={cards:[{id:"P03-01"},{id:"P07-04"}],activity:[{run:"r",agent:"induk",task:"P03-01",label:"Desain P07-04"},{run:"lain",agent:"induk",label:"Cek P03-01"}]},kid=c=>u.cardOf(family,{run:"r",...c})?.id;
  assert.equal(kid({parent:"induk",task:"P03-01",label:"Cari sumber"}),"P07-04","a child goes with the agent that called it");assert.equal(kid({parent:"induk",label:"Cek P03-01"}),"P03-01","unless its own title names a card");
  assert.equal(kid({parent:"lead",task:"P03-01",label:"Cari sumber"}),"P03-01");
  assert.equal(own({task:null,label:"Cek UTF-8 dan P07-04"}),"P07-04","only a card of this project counts");
  assert.equal(own({task:null,label:"Cek UTF-8"}),undefined);assert.equal(own({task:null}),undefined);
  cli(p,"add","P07-04","Kartu lain");
  hook(p,"lama",{hook_event_name:"PreToolUse",tool_name:"Agent",tool_use_id:"o1",tool_input:{subagent_type:"mission:qa",description:"Verifikasi P03-01"}});
  hook(p,"lama",{hook_event_name:"SubagentStart",agent_id:"tua",agent_type:"mission:qa"});hook(p,"lama",{hook_event_name:"SubagentStop",agent_id:"tua",agent_type:"mission:qa"});
  hook(p,"lama",{hook_event_name:"PreToolUse",tool_name:"Agent",tool_use_id:"o2",tool_input:{subagent_type:"mission:docs",description:"Panduan P07-04"}});
  hook(p,"lama",{hook_event_name:"SubagentStart",agent_id:"baru",agent_type:"mission:docs"});
  const seen=cli(p,"snapshot");assert.equal(seen.activity.find(a=>a.agent==="tua").task,null);assert.equal(u.brief(seen,"lama").id,"P07-04","the session shows its latest card");
  H.shared["mission.agent.s1"]={key:"lama/tua"};const detail=await open("mission-agent",{space:"s1"});assert.match(detail.draw(),/Tugas\nP03-01 · Ekspor laporan bulanan/);
  await detail.click("detail-card");assert.deepEqual([H.overlays.at(-1).props.view,H.overlays.pop().props.id],["card","P03-01"]);
  // A title without a card says so, and leads nowhere.
  hook(p,"lama",{hook_event_name:"SubagentStart",agent_id:"bebas",agent_type:"mission:research"});
  H.shared["mission.agent.s1"]={key:"lama/bebas"};u.stale();const free=await open("mission-agent",{space:"s1"});assert.match(free.draw(),/Tugas\nTidak terkait kartu/);assert(!free.ids().includes("detail-card"));
  // Only P07-04 is open in this session when Atlas calls an agent for P03-01. The Board records the open card; every page shows the named one.
  const rev=cli(p,"show").cards.find(c=>c.id==="P07-04").rev;H.env.MISSION_RUN="dua";cli(p,"start","P07-04",rev,"Atlas");H.env.MISSION_RUN="";
  hook(p,"dua",{hook_event_name:"PreToolUse",tool_name:"Agent",tool_use_id:"d1",tool_input:{subagent_type:"mission:backend",description:"Server P03-01"}});hook(p,"dua",{hook_event_name:"SubagentStart",agent_id:"lain",agent_type:"mission:backend"});
  const both=cli(p,"snapshot");assert.equal(both.activity.find(a=>a.agent==="lain").task,"P07-04");assert.deepEqual(u.byCard(both,"dua").map(g=>g.id+":"+g.calls.length),["P07-04:0","P03-01:1"]);assert.equal(u.workers({id:"s1",tabs:[]},both)["P03-01"],"1 agent aktif");
  H.shared["mission.agent.s1"]={key:"dua/lain"};u.stale();assert.match((await open("mission-agent",{space:"s1"})).draw(),/Tugas\nP03-01 · Ekspor laporan bulanan/);
}

/** Lets tasks sleep for real, as the Explorer needs. */
const ticking=()=>Object.assign(cx,{sleep:wait,spawn(f){const s={done:false};Promise.resolve(f(cx)).catch(e=>{H.failed=e;}).finally(()=>s.done=true);return {is_done:()=>s.done,cancel(){}};}});
async function explorer(){
  // Windows spells the folder with backslashes and Git with slashes. The marks have to meet anyway, also below the repository root.
  const top=project("Contoh é"),git=(...a)=>{const r=spawnSync("git",["-c","user.name=uji","-c","user.email=uji@example.invalid","-c","core.autocrlf=false",...a],{cwd:top,encoding:"utf8"});assert.equal(r.status,0,a+r.stderr);};
  const put=(f,s="x\n")=>{mkdirSync(join(top,f,".."),{recursive:true});writeFileSync(join(top,f),s);};
  git("init","-q","-b","main");for(const f of ["web/src/a.js","web/src/b.js","web/src/sama.js","web/hapus/h.js","web/tetap/t.js","web/konflik.js","luar.txt"])put(f);
  put(".gitignore","node_modules/\n.env\n");git("add",".");git("commit","-qm","awal");
  git("switch","-qc","lain");put("web/konflik.js","lain\n");git("commit","-qam","lain");git("switch","-q","main");put("web/konflik.js","main\n");git("commit","-qam","main");
  spawnSync("git",["-c","user.name=uji","-c","user.email=uji@example.invalid","merge","-q","lain"],{cwd:top});
  put("web/src/a.js","y\n");put("web/src/baru.js");put("web/baru/dalam/n.js");put("web/siap.js");git("add","web/siap.js");put("web/siap2.js");git("add","web/siap2.js");put("web/siap2.js","z\n");
  rmSync(join(top,"web/hapus/h.js"));put("web/hapus/sisa.js");git("add","web/hapus/sisa.js");git("reset","-q","--","web/hapus/sisa.js");rmSync(join(top,"web/hapus/sisa.js"));put("luar.txt","y\n");
  put("web/node_modules/p/i.js");put("web/.env");
  ticking();
  const web=win?join(top,"web").replaceAll("/","\\"):join(top,"web");H.spaces=[{...space("s1",web,[{id:"t0",name:"Terminal",active:true}],true),folder:web}];
  const files=await open("mission-files",{bare:true}),until=async f=>{for(let i=0;i<400&&!f();i++)await wait(25);assert(f(),files.draw()+files.v.error);};
  await until(()=>files.at("file-src")?.tip&&files.v.ignored.size);
  files.v.context.pollAt=0;files.draw();  // On a slow computer a refresh falls due while drawing, which needs what Herdr passes to render.
  const show=async d=>{await files.click("file-"+d);await until(()=>files.v.entries.has(d));};
  for(const d of ["src","node_modules","baru","hapus"])if(files.at("file-"+d))await show(d);
  const row=id=>{const e=files.at("file-"+id),k=e.kids.map(x=>x.el||x),name=k[2];return [k[3]?.kids[0]??(k[3]?"•"+k[3].fill:""),name.ink,e.tip];};
  assert.deepEqual(row("src/a.js"),["M","#blocked","src/a.js · Modified"]);assert.deepEqual(row("src/baru.js"),["U","#ansi2","src/baru.js · Untracked"]);
  assert.deepEqual(row("siap.js"),["A","#ansi2","siap.js · Added"]);assert.deepEqual(row("siap2.js").slice(0,2),["M","#blocked"]);assert.deepEqual(row("konflik.js"),["!","#ansi1","konflik.js · Conflict"]);
  assert.deepEqual(row("src/sama.js"),["","#foreground",undefined]);assert.deepEqual(row("tetap").slice(0,2),["","#foreground"]);
  // A folder has a dot in the color of the most important change inside it.
  assert.deepEqual(row("src"),["•#blocked","#blocked","src · Contains changes"]);assert.deepEqual(row("baru").slice(0,2),["•#ansi2","#ansi2"]);
  // Ignored files are gray, also inside an ignored folder.
  for(const f of [".env","node_modules","node_modules/p"])assert.deepEqual(row(f),["","#dim",undefined]);
  const {decorate}=await import(pathToFileURL(home+"/mods/mission-files/main.js"));
  assert.deepEqual(decorate(" D web/x/h.js\0MD web/m.js\0 M luar.js\0?? web/x/y/u.js\0UU web/x/c.js\0","web/"),{files:{"x/h.js":"D","m.js":"D","x/y/u.js":"U","x/c.js":"!"},folders:{"x/y":"U",x:"!"}});
  // A document is shown for reading, follows its links here, and changes when an agent writes to it.
  put("web/baca.md");H.disk="# Judul\n\n[lain](tetap/t.md)\n";files.v.show("baca.md",cx);await until(()=>files.at("files-text-0"));assert.match(files.draw(),/baca\.md\nSplit\nBuka ↗\n# Judul/);
  H.disk="# Judul baru\n";files.v.context.pollAt=0;await until(()=>{for(const t of H.timers)t(cx);return /# Judul baru/.test(files.draw());});
  files.at("files-text-0").on.link("tetap/t.md",cx);assert.equal(files.v.file,"tetap/t.md");files.v.show(null);rmSync(join(top,"web/baca.md"));
  // Back to clean: the marks go away by themselves.
  put("web/src/a.js");rmSync(join(top,"web/src/baru.js"));files.v.context.pollAt=0;files.v.context.catchUp=true;await until(()=>{for(const t of H.timers)t(cx);return !files.at("file-src").tip;});
  assert.deepEqual(row("src/a.js"),["","#foreground",undefined]);
}

/** A file beside the terminal: where it opens, what its header says, and that it can be closed without losing work. */
async function split(){
  ticking();const p=project("Nusantara");mkdirSync(p+"/docs");for(const f of ["a.md","docs/b.md","c.md"])writeFileSync(p+"/"+f,"isi\n");H.disk="isi\n";
  H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];H.panes=[{pane:"p0",tab:"t0",terminal:"7",title:"Atlas",focused:true,room:1}];
  // Herdr answers pane commands a moment later. Splitting halves a pane; closing gives its room to the one before it.
  let n=0;const act=(cmd,a)=>{const i=H.panes.findIndex(x=>x.pane===a.pane);assert(i>=0,cmd+" on a pane that is gone: "+a.pane);
    if(cmd==="split"){const at={pane:"n"+ ++n,tab:"t0",mod:a.mod,title:a.mod,name:null,room:H.panes[i].room/=2};setTimeout(()=>H.panes.splice(i+1,0,at),70);}
    if(cmd==="rename")H.panes[i].name=a.name;if(cmd==="close"){const [x]=H.panes.splice(i,1);if(i)H.panes[i-1].room+=x.room;}
    if(cmd==="swap"){const j=H.panes.findIndex(x=>x.pane===a.target),r=[H.panes[i].room,H.panes[j].room];[H.panes[i],H.panes[j]]=[H.panes[j],H.panes[i]];[H.panes[i].room,H.panes[j].room]=r;}
    if(cmd==="focus")H.panes.forEach(x=>{x.focused=x.pane===a.pane;});};
  const push=H.calls.push;H.calls.push=function(c){if(c[0]==="run"&&c[1].startsWith("pane."))act(c[1].slice(5),c[2]);return push.call(this,c);};
  const files=await open("mission-files",{bare:true}),until=async(f,why)=>{for(let i=0;i<800&&!f();i++)await wait(25);assert(f(),why+"\n"+JSON.stringify(H.panes)+files.v.error);};
  const beside=async f=>{if(f.includes("/")&&!files.at("file-"+f)){await files.click("file-docs");await until(()=>files.at("file-"+f),f);}
    await files.click("file-"+f);await until(()=>files.at("split")&&files.v.file===f,f);await files.click("split");await until(()=>!files.v.splitting,"split");return H.panes.map(x=>x.name?.slice(p.length+1)||x.pane);};
  await until(()=>files.at("file-a.md"),"list");
  assert.deepEqual(await beside("a.md"),["p0","a.md"]);assert.deepEqual([last("pane.split").pane,last("pane.split").direction],["p0","right"],"to the right of the terminal");
  assert.equal(last("pane.split").props.relative,"a.md");
  // The same file is shown again, not opened twice. Another file takes the place of the first.
  assert.deepEqual(await beside("a.md"),["p0","a.md"]);assert.equal(n,1);assert.equal(last("pane.focus").pane,"n1");
  assert.deepEqual(await beside("docs/b.md"),["p0","docs/b.md"]);assert.equal(last("pane.split").pane,"n1");assert.equal(last("pane.close").pane,"n1");assert.deepEqual(H.panes.map(x=>x.room),[.5,.5],"the next file is as wide as the one before");
  // Its header names the file, not the tab, and has the buttons without hovering.
  let head=await open("mission-pane",{pane:"n2"});assert.match(head.draw(),/^b\.md\ndocs$/);assert(head.at("zn2")&&head.at("xn2"));
  // Unsaved work is never replaced, and × asks first.
  const edit=await open("mission-editor",{file:p.replaceAll("/","\\")+"/docs/b.md",relative:"docs/b.md"});edit.v.editor.set_value("baru\n");assert.match(edit.draw(),/Belum disimpan/);
  assert.deepEqual(await beside("a.md"),["p0","docs/b.md","a.md"]);assert.deepEqual([last("pane.split").pane,last("pane.split").direction],["n2","down"]);
  assert.deepEqual(await beside("c.md"),["p0","docs/b.md","c.md"],"the one without changes is replaced");
  assert.match(await head.click("xn2"),/Tekan × lagi untuk membuang/);assert(H.panes.some(x=>x.pane==="n2"),"one press keeps the file");
  await edit.click("save");assert.equal(H.disk,"baru\n");assert(!/Tekan ×/.test(head.draw()),"saved, so nothing to ask");
  edit.v.editor.set_value("lagi\n");head=await open("mission-pane",{pane:"n2"});await head.click("xn2");await head.click("xn2");assert(!H.panes.some(x=>x.pane==="n2"),"two presses close it");
  await edit.v.close();head=await open("mission-pane",{pane:H.panes[1].pane});await head.click("x"+H.panes[1].pane);assert.deepEqual(H.panes.map(x=>x.pane),["p0"],"one press when all is saved");
  // The terminal's own × is now under the pointer. It asks before it ends a program; an empty shell closes at once.
  Object.assign(H.panes[0],{program:{key:"claude",agent:true,name:"Claude Code"}});head=await open("mission-pane",{pane:"p0"});head.v.hovered=true;const closed=()=>H.calls.filter(c=>c[1]==="pane.close").length,was=closed();
  await head.click("xp0");assert.equal(closed(),was);const ask=H.overlays.at(-1).props;assert.deepEqual([ask.view,ask.pane,ask.name],["end","p0","Claude Code"]);
  const end=await open("mission-dialog",ask);await end.click("dialog-cancel");assert.equal(closed(),was);H.overlays.push("end");await end.click("end-go");assert.equal(closed(),was+1);assert.equal(H.panes.length,0);
  H.panes=[{pane:"p0",tab:"t0",terminal:"7",room:1,program:{key:"shell",shell:true,name:"powershell"}},{pane:"p2",tab:"t0",terminal:"8",room:1,program:{key:"shell",shell:true,name:"powershell"}}];head=await open("mission-pane",{pane:"p2"});head.v.hovered=true;await head.click("xp2");assert.equal(H.panes.length,1);
  // A page alone in its tab is closed with the tab. Beside another pane it has the buttons too, and only the first pane takes the tab's name.
  H.panes=[{pane:"e0",tab:"t0",mod:"mission-editor",title:"mission-editor",name:null}];head=await open("mission-pane",{pane:"e0"});assert(!head.at("xe0"));assert.match(head.draw(),/^Terminal\n/);
  H.panes.push({pane:"e1",tab:"t0",mod:"mission-editor",title:"mission-editor",name:null},{pane:"e2",tab:"t0",mod:"mission-manager",title:"mission-manager",name:null});
  assert(head.at("xe0"));assert.match((await open("mission-pane",{pane:"e1"})).draw(),/^Berkas\n/);assert((await open("mission-pane",{pane:"e2"})).at("xe2"));
}

async function dialogs(){
  const p=project("Nusantara");added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];
  let d=await open("mission-dialog",{view:"task"});
  assert.equal(d.v.code.value(),"MC-1");
  assert.match(await d.click("task-go"),/Isi judul tugas/);
  H.overlays.push("task");d.v.title.set_value("Pencarian semantik");d.v.code.set_value("rs-17");await d.click("task-go");
  assert.equal(H.overlays.length,0);assert(d.v.title.released);
  let card=()=>cli(p,"show").cards.find(c=>c.id==="RS-17");assert.equal(card().title,"Pencarian semantik");
  assert.equal((await open("mission-dialog",{view:"task"})).v.code.value(),"RS-18");
  d=await open("mission-dialog",{view:"card",id:"RS-17"});await d.click("card-start");assert.equal(card().stage,"active");
  assert.match(await d.click("card-pause"),/Tulis alasan jeda/);d.v.note.set_value("Menunggu data");await d.click("card-pause");assert.equal(card().stage,"paused");
  await d.click("card-start");assert.match(await d.click("card-finish"),/Tulis bukti hasil/);assert.equal(card().stage,"active");
  const {stale}=await import(pathToFileURL(home+"/mods/mission-desk/ui.js"));
  cli(p,"ask","RS-17",card().rev,join(base,"example.json"));stale();
  d=await open("mission-dialog",{view:"inbox"});assert.match(d.draw(),/SIMULASI[\s\S]*Security Engineer — hindari/);
  // Decided elsewhere first: the button press must not overwrite it.
  cli(p,"decide","RS-17",card().rev,"revise");
  assert.match(await d.click("decide-approve"),/Versi berubah/);assert.equal(card().stage,"rework");
  const rev=cli(p,"start","RS-17",card().rev,"Atlas").changed.rev;cli(p,"ask","RS-17",rev,join(base,"example.json"));stale();
  d=await open("mission-dialog",{view:"inbox",id:"RS-17"});await d.click("decide-approve");assert.equal(card().stage,"ready");assert.equal(card().choice,"approve");
  // An approved card says how the work goes on. A button that only sets a status led people to the one that closes the card.
  stale();d=await open("mission-dialog",{view:"card",id:"RS-17"});assert.match(d.draw(),/Untuk melanjutkan, tulis "lanjutkan RS-17" ke Atlas\./);assert.deepEqual(d.ids().filter(x=>x.startsWith("card-")),[]);
  // A task that was never sized is not finished either.
  cli(p,"start","RS-17",card().rev,"Atlas");stale();d=await open("mission-dialog",{view:"card",id:"RS-17"});d.v.note.set_value("approve");assert.match(await d.click("card-finish"),/Fase Triage belum tuntas/);assert.equal(card().stage,"active");
  d=await open("mission-dialog",{view:"session",space:"s1"});assert.equal(d.v.name.value(),"Atlas · New mission");
  d.v.name.set_value("  ");assert.match(await d.click("session-go"),/Isi nama sesi/);
  d.v.name.set_value("Atlas · Ekspor laporan");await d.click("session-go");
  const s=cli(p,"snapshot").sessions[0],tab=last("tab.new");
  assert.equal(s.name,"Atlas · Ekspor laporan");assert.deepEqual([tab.name,tab.folder,...tab.argv],["Atlas · Ekspor laporan",p,"C:/paket/Armada.cmd",s.run]);
}

async function phases(){
  const p=project("Nusantara");added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];cli(p,"init");
  let c=cli(p,"add","RS-1","Ekspor CSV").changed;const go=(cmd,...a)=>{const r=cli(p,cmd,"RS-1",c.rev,...a);assert(!r.error,r.error);c=r.changed;};
  const board=await open("mission-desk",{mode:"board"}),{stale}=await import(pathToFileURL(home+"/mods/mission-desk/ui.js"));
  const see=async()=>{stale();await settle();return board.draw();},dir=p+"/docs/mission/RS-1/";
  assert.match(board.draw(),/RS-1\nTriage\nEkspor CSV/);
  assert.match((await open("mission-dialog",{view:"card",id:"RS-1"})).draw(),/Ukuran belum ditentukan/);
  go("start","Atlas");go("triage","L");assert.match(await see(),/RS-1\nDiscovery · L\nEkspor CSV/);
  let d=await open("mission-dialog",{view:"card",id:"RS-1"});
  assert.match(d.draw(),/Discovery\nDesign\nBuild\nVerify\nReadiness\nRollout\nOperate[\s\S]*Yang masih dibutuhkan fase ini\nprd\.md \d+ bagian belum diisi; keputusan G1[\s\S]*Dokumen\nprd\.md\n\d+ bagian belum diisi/);
  await d.click("doc-prd.md");assert.deepEqual(last("tab.new").props,{file:p+"/docs/mission/RS-1/prd.md",relative:"docs/mission/RS-1/prd.md"});
  writeFileSync(dir+"prd.md","# PRD\n"+"Isi lengkap. ".repeat(20));
  writeFileSync(dir+"proposal.json",JSON.stringify({scope:"a",recommendation:"b",alternative:"c",risk:"d",evidence:"e",discussion:["Product — ya"]}));
  go("ask",dir+"proposal.json");assert.match(await see(),/RS-1\nG1 · L\nEkspor CSV/);
  d=await open("mission-dialog",{view:"inbox"});assert.match(d.draw(),/G1\nLayak dibangun\?\nDiscovery · L\nEkspor CSV\nDokumen\nprd\.md\nTerisi/);
  // The person decides on the document they saw, not on a later one.
  writeFileSync(dir+"prd.md","# PRD\n"+"Diubah diam-diam. ".repeat(20));assert.match(await d.click("decide-approve"),/Dokumen berubah sejak diajukan/);
  await d.click("decide-revise");c=cli(p,"show").cards[0];assert.equal(c.stage,"rework");go("start","Atlas");go("ask",dir+"proposal.json");await see();
  d=await open("mission-dialog",{view:"inbox"});await d.click("decide-approve");c=cli(p,"show").cards[0];assert.deepEqual(Object.keys(c.gates),["G1"]);
  go("start","Atlas");go("next");assert.match(await see(),/Design · L/);
  // The map shows the way of the card, each agent in its phase, and the decisions of the person between them.
  const agent=(id,role,label,kind="SubagentStart")=>{if(label)hook(p,"peta",{hook_event_name:"PreToolUse",tool_name:"Agent",tool_use_id:"u"+id,tool_input:{subagent_type:"mission:"+role,description:label}});hook(p,"peta",{hook_event_name:kind,agent_id:id,agent_type:"mission:"+role});};
  agent("sa1","solution-architect","Rancang RS-1");agent("sa1","solution-architect","","SubagentStop");agent("sec1","security","Ancaman RS-1");
  H.shared["mission.run.s1"]="peta";await see();const map=await open("mission-desk",{mode:"map"});
  const way="Discovery\nG1\nDesign\nG2\nBuild\nVerify\nReadiness\nG3\nRollout\nOperate",plain=()=>map.draw().replace(/00:\d\d/g,"T").split("Logs\n")[1].replace("1 agent aktif\n↻\n","");
  const agents="Security Engineer\nAktif · T\nSolution Architect\nSelesai · T",top="◆ Atlas · Mission Lead\nRS-1 · Ekspor CSV\nDikerjakan\n";
  assert.equal(plain(),top+way+"\nDesign\n"+agents,"the whole way in one line, then the phase at work");
  map.v.width=800;assert.equal(plain(),top+way.replace("Design\n","Design\n"+agents+"\n"),"a column for each phase");map.v.width=520;
  assert.match(map.at("gate-G1").tip,/Disetujui/);assert(!/Disetujui\.$/.test(map.at("gate-G2").tip));assert(!map.at("gate-G2").on.click);
  go("back","discovery","Ruang lingkup berubah");await see();assert.equal(plain(),top+way+"\nDiscovery\nBelum ada agent pada fase ini\nDesign\n"+agents,"the current phase stays first");assert(!/Disetujui\.$/.test(map.at("gate-G1").tip),"going back withdraws the decision");
  go("ask",dir+"proposal.json");await see();assert.match(map.draw(),/Menunggu Anda/);assert(!/agent aktif/.test(board.draw()),"a card that waits for the person stays still");await map.click("gate-G1");assert.deepEqual([H.overlays.at(-1).props.view,H.overlays.pop().props.id],["inbox","RS-1"]);
  go("decide","approve");go("start","Atlas");go("next");await see();assert(plain().endsWith("Operate\nDesign\nPutaran 2\nPutaran 1\n"+agents),plain());
  agent("sec1","security","","SubagentStop");H.shared["mission.run.s1"]=null;await see();
  const logs=await open("mission-desk",{mode:"logs"});assert.match(logs.draw(),/Ekspor CSV · Pindah fase/);assert.match(logs.draw(),/Ekspor CSV · Ukuran ditetapkan/);
  // Only the person can close a card early.
  d=await open("mission-dialog",{view:"card",id:"RS-1"});assert.match(d.draw(),/Untuk melanjutkan pekerjaan, tulis "lanjutkan RS-1" ke Atlas\.[\s\S]*Tutup tugas/);
  const now=()=>c=cli(p,"show").cards[0];
  d.v.note.set_value("approve");assert.match(await d.click("card-finish"),/Fase Design belum tuntas[\s\S]*Tekan sekali lagi untuk menutup RS-1\.[\s\S]*Ya, tutup RS-1/);assert.equal(now().stage,"active");
  // Another button takes the question back, and so does a new dialog.
  await d.click("card-pause");assert.equal(now().stage,"paused");assert.match(d.draw(),/Untuk melanjutkan, tulis "lanjutkan RS-1"/);await d.click("card-start");assert.match(d.draw(),/\nTutup tugas/);
  d=await open("mission-dialog",{view:"card",id:"RS-1"});d.v.note.set_value("Dibatalkan, cukup sampai desain");await d.click("card-finish");await d.click("card-finish");assert.deepEqual([now().stage,c.closed],["done","pengguna"]);
  // Closed by mistake: the person opens it again and the decision still counts.
  await see();d=await open("mission-dialog",{view:"card",id:"RS-1"});assert.match(d.draw(),/Ditutup oleh Anda/);assert.deepEqual(d.ids().filter(x=>x.startsWith("card-")),["card-reopen"]);
  await d.click("card-reopen");assert.deepEqual([now().stage,c.closed,c.phase,Object.keys(c.gates)],["paused",undefined,"design",["G1"]]);assert.match(H.notes.at(-1).body,/RS-1 dibuka lagi\. Untuk melanjutkan, tulis "lanjutkan RS-1" ke Atlas/);
  await see();assert.match(logs.draw(),/Ekspor CSV · Dibuka lagi oleh pengguna/);
  // A refused tool call says so instead of looking busy forever.
  const life=k=>hook(p,"r1",{hook_event_name:k,agent_id:"q",agent_type:"mission:qa"});life("SubagentStart");
  const catalog=home+"/catalog.json";writeFileSync(catalog,JSON.stringify({names:{qa:"QA"},writes:{qa:"docs"},delegates:{}}));
  const r=spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/board.py","--hook",catalog],{encoding:"utf8",env:{...H.env,MISSION_RUN:"r1",MISSION_PROJECT:p},
    input:JSON.stringify({hook_event_name:"PreToolUse",tool_name:"Write",tool_use_id:"w1",tool_input:{file_path:p+"/src/a.py"},agent_id:"q",agent_type:"mission:qa",cwd:p})});
  assert.equal(JSON.parse(r.stdout).hookSpecificOutput.permissionDecision,"deny");await see();
  H.shared["mission.agent.s1"]={run:"r1",key:"r1/q"};assert.match((await open("mission-agent",{space:"s1"})).draw(),/Write\nsrc\/a\.py\nDitolak/);
}

async function pull(){
  // The real Board and Git; a folder stands in for GitHub and a script for gh.
  const made=spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",join(base,"tests/git.py"),"--world",home+"/dunia"],{encoding:"utf8"});assert(made.stdout,made.stderr);
  const w=JSON.parse(made.stdout),p=w.project;for(const k of Object.keys(H.env))if(k.toUpperCase()==="PATH")delete H.env[k];Object.assign(H.env,w.env);
  const github=change=>writeFileSync(w.gh,JSON.stringify({...JSON.parse(readFileSync(w.gh,"utf8")),...change})),prs=()=>JSON.parse(readFileSync(w.gh,"utf8")).prs;
  added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];const board=await open("mission-desk",{mode:"board"});
  assert.match(board.draw(),/Inbox 1[\s\S]*RS-1\nPR · S\nEkspor CSV/);
  // The person sees what leaves the computer, and nothing left yet.
  let d=await open("mission-dialog",{view:"inbox"});
  assert.match(d.draw(),/PR\nKirim ke GitHub\?\nVerify · S\nRS-1: Ekspor CSV[\s\S]*rs-1-ekspor-csv → main · uji\/repo[\s\S]*2 berkas · \+2 −1 · 1 commit[\s\S]*Tujuan\nEkspor riwayat[\s\S]*Cara membatalkan[\s\S]*main belum berubah sampai Anda menekan Merge/);
  assert.deepEqual(d.ids().filter(x=>/^(pr|decide)-/.test(x)),["pr-revise","pr-send"]);assert.equal(prs().length,0);
  await d.click("pr-send");assert.equal(prs()[0].state,"OPEN");assert.match(H.notes.at(-1).body,/PR RS-1 terkirim/);assert.equal(H.notes.at(-1).title,"Armada");
  await settle();assert.match(board.draw(),/Inbox 0[\s\S]*In Progress\n1\nRS-1\nVerify · S\nEkspor CSV\n[^\n]*\nPR #7 · CI berjalan/);
  // While checks run the button is off. The panel reads GitHub again by itself after a minute.
  d=await open("mission-dialog",{view:"card",id:"RS-1"});assert.match(d.draw(),/CI masih berjalan[\s\S]*Pull request\nPR #7 · CI berjalan\nBuka di GitHub/);
  await d.click("pr-open");assert.equal(H.calls.at(-1)[2],"https://github.com/uji/repo/pull/7");await d.click("pr-merge");assert(d.draw().includes("Merge PR"));assert.equal(prs()[0].state,"OPEN");
  github({checks:[{name:"tes",status:"COMPLETED",conclusion:"FAILURE"}]});await d.click("pr-refresh");assert.match(d.draw(),/CI gagal: tes[\s\S]*PR #7 · CI gagal[\s\S]*gagal: tes/);
  github({checks:[{name:"tes",status:"COMPLETED",conclusion:"SUCCESS"}]});const real=Date.now;Date.now=()=>real()+301000;await settle();await settle();Date.now=real;assert.match(board.draw(),/Inbox 1[\s\S]*In Progress\n0\nApproval\n1\nRS-1\nMerge · S[\s\S]*PR #7 · CI lulus/);
  assert((await open("mission-dialog",{view:"inbox"})).ids().includes("pr-merge"),"a pull request that is ready waits in the Inbox");
  // Closing and merging each ask for their own second press.
  cli(p,"start","RS-1",cli(p,"show").cards[0].rev,"Atlas");const {stale}=await import(pathToFileURL(home+"/mods/mission-desk/ui.js"));stale();
  d=await open("mission-dialog",{view:"card",id:"RS-1"});d.v.note.set_value("x");assert.match(await d.click("card-finish"),/Merge PR\n[\s\S]*Ya, tutup RS-1/);
  assert.match(await d.click("pr-merge"),/Ya, merge ke main\n[\s\S]*Tutup tugas/);assert.equal(prs()[0].state,"OPEN");assert.equal(cli(p,"show").cards[0].stage,"active");d=await open("mission-dialog",{view:"card",id:"RS-1"});
  // Merging takes a second press, and a failure is told instead of hidden.
  assert(!d.draw().includes("Ya, merge"));await d.click("pr-merge");assert.match(d.draw(),/Ya, merge ke main/);assert.equal(prs()[0].state,"OPEN");
  github({fail:"merge"});assert.match(await d.click("pr-merge"),/HTTP 502/);assert.equal(prs()[0].state,"OPEN");github({fail:""});
  await d.click("pr-merge");await d.click("pr-merge");assert.equal(prs()[0].state,"MERGED");assert.match(H.notes.at(-1).body,/PR #7 di-merge ke main\. Tulis "lanjutkan RS-1" ke Atlas/);
  await settle();assert.match(board.draw(),/PR #7 · merged/);assert(!d.ids().includes("pr-merge"));assert.match((await open("mission-desk",{mode:"logs"})).draw(),/PR di-merge[\s\S]*PR dikirim ke GitHub[\s\S]*PR diajukan/);
}

async function access(){
  const p=project("Nusantara");added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];
  const prof=(...a)=>JSON.parse(spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/profiles.py","--project",p,...a],{encoding:"utf8",env:H.env}).stdout);
  const role=id=>prof("list").profiles.find(x=>x.id===id),m=await open("mission-manager",{space:"s1"});
  assert.match(m.draw(),/SPECIALISTS · 27\nKoordinasi\nSolution Architect[\s\S]*Discovery\nProduct Manager[\s\S]*Verify\nQuality Engineer[\s\S]*Release dan Operate\nRelease Manager/);
  assert(!m.draw().includes("Buatan sendiri"));
  assert.match(await m.click("role-review"),/Berkas yang boleh diubah\nDitegakkan sebelum tool dijalankan/);assert.equal(m.v.form.writes,"docs");assert(m.ids().includes("tool-WebSearch"));assert(!m.ids().includes("tool-SendMessage"),"only the orchestrator may continue an agent");
  await m.check("tool-WebSearch",true);m.v.form.writes="project";m.v.touch();await m.click("role-save");
  assert.deepEqual([role("review").writes,role("review").tools.includes("WebSearch")],["project",true]);await m.click("role-reset");assert.equal(role("review").writes,"docs");
  H.shared["mission.manager"]={create:true,at:Date.now()};await settle();m.v.form.fields.name.set_value("Penulis SEO");await m.click("role-save");
  assert.match(m.draw(),/Buatan sendiri\nPenulis SEO/);assert.equal(role("penulis-seo").writes,"docs");
}

async function engine(){
  // Two CLIs that only exist by name, and their model lists as the service caches them.
  const bin=home+"/bin";mkdirSync(bin);for(const n of ["codex","opencode"])writeFileSync(bin+"/"+n+(win?".cmd":""),"",{mode:0o755});
  const key=Object.keys(H.env).find(k=>k.toUpperCase()==="PATH");H.env={...H.env,[key]:bin+(win?";":":")+H.env[key]};
  mkdirSync(home+"/data",{recursive:true});writeFileSync(home+"/data/engines.json",JSON.stringify({codex:{at:Date.now(),models:[["gpt-uji","GPT Uji"]]},opencode:{at:Date.now(),models:[["a/b","a/b"]]}}));
  const p=project("Nusantara");added(p);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];
  const prof=(...a)=>JSON.parse(spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/profiles.py","--project",p,...a],{encoding:"utf8",env:H.env}).stdout);
  const role=id=>prof("list").profiles.find(x=>x.id===id),m=await open("mission-manager",{space:"s1"}),pick=async(id,v)=>{await m.click(id);return m.click(id+"-"+v);};
  // The approved models are visible in the sidebar and in each form.
  assert.match(m.draw(),/Atlas · Mission Lead\nOpus\nLead[\s\S]*Solution Architect\nFable[\s\S]*Backend Engineer\nSonnet/);
  assert.match(m.draw(),/Agent code\nTetap, karena role ini memanggil agent lain\nClaude Code/);assert(!m.ids().includes("role-engine"));
  await m.click("role-solution-architect");assert(!m.ids().includes("role-engine"));
  assert.match(await m.click("role-backend"),/Agent code\nClaude Code\nModel\nSonnet/);
  await m.click("role-model");assert.deepEqual(m.ids().filter(x=>x.startsWith("role-model-")&&!/popup|list/.test(x)).map(x=>x.slice(11)),["inherit","fable","opus","sonnet","haiku","…"]);
  await m.click("role-model-fable");await m.click("role-save");assert.equal(role("backend").model,"fable");
  // Another agent code: its own models, a plain warning, and back again without losing the Claude model.
  assert.match(await pick("role-engine","codex"),/Agent code\nCodex\nModel\nBawaan Codex\nIsi proyek yang dibaca role ini dikirim ke penyedia model di Codex[\s\S]*Tool web tidak tersedia/);
  await pick("role-engine","claude");assert.equal(m.v.form.model,"fable");assert.match(m.draw(),/Tersimpan · G1/);
  await pick("role-engine","codex");await pick("role-model","gpt-uji");assert.match(await m.click("role-save"),/Backend Engineer\nCodex/);assert(!/tidak ada di daftar/.test(m.draw()));
  assert.deepEqual([role("backend").engine,role("backend").model],["codex","gpt-uji"]);
  // A model that is not in the list can be typed.
  await pick("role-engine","opencode");await pick("role-model","…");m.v.form.fields.model.set_value("tanpa-penyedia");
  assert.match(await m.click("role-save"),/penyedia\/model/);m.v.form.fields.model.set_value("9router/x/y");await m.click("role-save");
  assert.deepEqual([role("backend").engine,role("backend").model],["opencode","9router/x/y"]);assert.match(m.draw(),/Model\n9router\/x\/y[\s\S]*“9router\/x\/y” tidak ada di daftar model OpenCode/);
  const {stale}=await import(pathToFileURL(home+"/mods/mission-agent/ui.js"));cli(p,"init");
  hook(p,"r1",{hook_event_name:"SubagentStart",agent_id:"b",agent_type:"mission:backend"});stale();await settle();
  H.shared["mission.agent.s1"]={run:"r1",key:"r1/b"};assert.match((await open("mission-agent",{space:"s1"})).draw(),/Agent code\nOpenCode · 9router\/x\/y/);
  await m.click("role-reset");assert.deepEqual([role("backend").engine,role("backend").model],["claude","sonnet"]);
}

async function manager(){
  const p=project("Nusantara"),q=project("Rimba");added(p,q);H.spaces=[space("s1",p,[{id:"t0",name:"Terminal",active:true}],true)];
  const prof=(...a)=>JSON.parse(spawnSync(PY[0],[...PY.slice(1),"-I","-X","utf8",home+"/mods/mission-desk/profiles.py","--project",...a],{encoding:"utf8",env:H.env}).stdout);
  const role=(id,at=p)=>prof(at,"list").profiles.find(x=>x.id===id);
  const m=await open("mission-manager",{space:"s1"}),f=()=>m.v.form.fields;
  let text=m.draw();for(const s of ["ORCHESTRATOR","SPECIALISTS · 27","Atlas · Mission Lead","Nama agent","Role / tanggung jawab","Model","Scope","Batas giliran","Delegasi","System prompt","Tools yang diizinkan","Simpan","Validasi","Duplicate","Reset","Delete"])assert(text.includes(s),s);
  assert.match(await m.click("role-frontend"),/mission:frontend  ·  Enabled  ·  Default bawaan/);
  f().name.set_value("Frontend Lead");f().turns.set_value("500");
  assert.match(await m.click("role-save"),/bilangan bulat 1 sampai 100/);assert.equal(role("frontend").source,"default");
  f().turns.set_value("30");m.v.form.model="haiku";
  assert.match(await m.click("role-validate"),/Konfigurasi valid/);assert.equal(role("frontend").source,"default","validating saves nothing");
  assert.match(await m.click("role-save"),/Tersimpan\. G0 · P0 menjadi G1 · P0/);
  assert.deepEqual([role("frontend").name,role("frontend").model,role("frontend").max_turns],["Frontend Lead","haiku",30]);
  m.v.setScope("project");f().turns.set_value("33");await m.click("role-save");
  assert.deepEqual([role("frontend").max_turns,role("frontend",q).max_turns],[33,30],"an override stays in its project");
  await m.click("role-reset");assert.equal(role("frontend").max_turns,30);
  // Lead rules, dependencies, drafts, new agents
  await m.click("role-lead");assert(m.v.form.id==="lead");await m.click("role-delete");await m.click("role-toggle");assert(m.v.form.enabled&&!H.overlays.length,"the orchestrator cannot be disabled or deleted");
  await m.click("role-security");await m.click("role-toggle");assert.match(await m.click("role-save"),/mission:security yang nonaktif/);assert(role("security").enabled);
  await m.click("role-backend");assert(prof(p,"list").drafts.some(d=>d.id==="security"),"leaving a role keeps its draft");
  await m.click("role-security");assert.equal(m.v.form.enabled,false);await m.click("role-reset");assert(role("security").enabled&&!prof(p,"list").drafts.length);
  await m.click("role-duplicate");assert.equal(f().name.value(),"Security Engineer Copy");f().name.set_value("SEO Reviewer");assert.equal(f().id.value(),"seo-reviewer");
  await m.click("role-save");assert.equal(prof(p,"list").profiles.length,29);
  await m.check("role-delegation",true);assert.match(await m.click("role-save"),/Pilih spesialis yang boleh dipanggil/);
  await m.check("delegate-research",true);await m.click("role-save");assert.deepEqual(role("seo-reviewer").delegates,["research"]);
  f().role.set_value("Peran sementara");await m.click("role-reset");assert.equal(role("seo-reviewer").delegates[0],"research","Reset keeps an agent made here");assert.notEqual(f().role.value(),"Peran sementara");
  H.shared["mission.manager"]={create:true,at:Date.now()};await settle();assert.equal(f().name.value(),"New Specialist");
  const again=await open("mission-manager",{space:"s1"});assert.notEqual(again.v.form.create,true,"reopening starts no second agent");
  // Delete and restore
  await m.click("role-delete");
  const uses=x=>({id:x.id,name:x.name,uses:x.uses,revs:x.revs});
  let d=await open("mission-dialog",{view:"remove",space:"s1",scope:"global",profile:uses(role("security"))});
  assert.match(d.draw(),/Masih dipakai oleh[\s\S]*Solution Architect/);await d.click("remove-go");assert(role("security"));
  d=await open("mission-dialog",{view:"remove",space:"s1",scope:"global",profile:uses(role("mobile"))});await d.click("remove-go");assert(!role("mobile"));
  d=await open("mission-dialog",{view:"history",space:"s1"});assert.match(d.draw(),/Mobile Engineer\nDihapus/);
  await d.click(d.ids().find(x=>x.startsWith("restore-global")));assert(role("mobile"),"history restores a deleted profile");
}

async function editor(){
  H.disk="a\r\n";
  const e=await open("mission-editor",{file:"x.py",relative:"x.py"});
  assert.equal(e.v.editor.value(),"a\n");e.v.editor.set_value("b\n");assert.match(e.draw(),/Belum disimpan/);
  await e.click("save");assert.equal(H.disk,"b\r\n");assert(!e.v.dirty);
  e.v.editor.set_value("mine\n");H.disk="external";assert.match(await e.click("save"),/Gagal menyimpan/);assert.equal(H.disk,"external");assert(e.v.dirty);
  H.spaces=[];
}

/** Markdown: how a document is cut, where its links lead, and reading, searching and editing it while an agent writes. */
async function reader(){
  const m=await import(pathToFileURL(home+"/mods/mission-editor/md.js")),kinds=d=>d.blocks.map(b=>b.kind).join(" ");
  assert.deepEqual(["a.md","B.MARKDOWN","a.mdx","md",""].map(m.isMarkdown),[true,true,false,false,false]);
  const d=m.parse(`\uFEFF---\r\ntitle: "Rencana: satu"\r\ntags:\r\n  - a\r\n  - b\r\n---\r\n# Judul *utama*\r\n\r\nTeks <nama berkas> dan \`<ID>\`, <b>tebal</b> [x](<dua kata.md>).\r\n<!-- rahasia\r\nlanjut -->\r\n![Alur](img/alur.png) ![](b.png)\r\n`
    +"> [!WARNING]\n> Awas `kode`.\n> ```sh\n> rm x\n> ```\n\n```js {1}\n# bukan judul\n<!-- tetap -->\n```\n- butir\n  ```py\n  x=1\n  ```\n\n## Judul utama\nDua\n---\n# Judul utama\n[ref]: https://example.com \"R\"\n~~~~\n```\n~~~\n~~~~\n> ```\n> terbuka\n\n# Sesudah kutipan\n");
  assert.equal(kinds(d),"meta text note code text text text text code text text");
  assert.deepEqual(d.blocks[0].rows,[["title","Rencana: satu"],["tags","- a - b"]]);
  assert.match(d.blocks[1].text,/Teks \\<nama berkas> dan `<ID>`, <b>tebal<\/b> \[x\]\(<dua kata\.md>\)\.\nGambar: Alur \(alur\.png\) Gambar: b\.png$/);assert(!d.blocks.some(b=>/rahasia|lanjut/.test(b.text)));
  assert.deepEqual([d.blocks[2].name,d.blocks[2].text],["Peringatan","Awas `kode`.\n```sh\nrm x\n```"]);
  assert.deepEqual([d.blocks[3].lang,d.blocks[3].text],["js","# bukan judul\n<!-- tetap -->"]);assert.match(d.blocks[4].text,/^- butir\n  ```py\n  x=1\n  ```$/);
  assert.equal(d.blocks[8].text,"```\n~~~");assert.match(d.blocks[1].tail,/\[ref\]: https:\/\/example\.com "R"/);assert(!d.blocks[7].tail);
  assert.deepEqual(d.toc.map(x=>x.level+x.slug+"@"+x.block),["1judul-utama@1","2judul-utama-1@5","2dua@6","1judul-utama-2@7","1sesudah-kutipan@10"]);
  assert.equal(m.slug("Apa & Siapa? (v2.1) – Ünïk_kode"),"apa--siapa-v21--ünïk_kode");
  // A search reads what the reader sees: over markup, letter case and the ends of lines.
  const f=m.parse("# A\n\nSatu **batas** waktu.\n\nDua batas\nwaktu [batas waktu](batas-waktu.md).\n\n```\nBATAS  WAKTU\n```\n",true),hits=m.find(f.blocks," Batas waktu ");
  assert.deepEqual(hits.map(h=>f.blocks[h.block].text.slice(h.start,h.end)),["batas** waktu","batas\nwaktu","batas waktu","BATAS  WAKTU"]);assert(hits[2].down>hits[1].down);
  assert.deepEqual([m.find(f.blocks," "),m.find(f.blocks,"tidak")],[[],[]]);assert.equal(m.find([{kind:"text",text:"a".repeat(900)}],"a").length,500);
  // Links: the web, this document, and files of the project. Nothing outside it, and no other programs.
  const to=(href,at="docs/a/b.md")=>m.target(at,href);
  assert.deepEqual(to("HTTPS://example.com/x"),{url:"HTTPS://example.com/x"});assert.deepEqual(to("#Judul-utama"),{heading:"Judul-utama"});
  assert.deepEqual(to("../c%20d.md?x=1#dua"),{path:"docs/c d.md",heading:"dua"});assert.deepEqual(to("/README.md"),{path:"README.md",heading:""});assert.equal(to("./100%.md").path,"docs/a/100%.md");
  for(const bad of ["mailto:a@b.example","file:///C:/x","javascript:alert(1)","C:/Windows/x","//server/x","\\\\server\\x","../../../x","..%2f..%2f..%2fx","vscode://x"])assert(to(bad).error||to(bad).path?.startsWith("docs"),bad+JSON.stringify(to(bad)));
  for(const bad of ["mailto:a@b.example","file:///C:/x","javascript:alert(1)","//server/x","\\\\server\\x","../../../x","..%2f..%2f..%2fx"])assert(to(bad).error,bad);

  ticking();const root="C:/Kerja/Nusantara",doc="# Satu\n\nIsi **awal**.\n\n```js\nlet a=1;\n```\n\n## Dua\n\nTeks dua.\n\n### Tiga\n\nTeks tiga.\n";
  H.files={[root+"/docs/a.md"]:null,[root+"/gambar.png"]:"\0"};H.disk=doc;
  H.spaces=[space("s1",root,[{id:"t0",name:"rencana.md",active:true}],true)];H.panes=[{pane:"p1",tab:"t0",mod:"mission-editor"}];H.focused={tab:"t0",pane:"p1"};
  const e=await open("mission-editor",{file:root.replaceAll("/","\\")+"\\docs\\rencana.md",relative:"docs/rencana.md",heading:"dua"}),v=e.v,to_=()=>v.scroll.to.at(-1);
  await wait(200);assert(e.at("baca")&&!e.at("save"),"opens for reading");assert.equal(H.keys,v.keys,"a document alone in its tab gets the keyboard");assert.equal(to_(),2,"opens at the heading of a link");
  // The list of headings stands beside a wide page and takes the place of a narrow one.
  assert(!e.at("daftar-isi"));v.width=1000;assert(e.at("daftar-isi")&&e.at("baca"));v.scroll.to=[];await e.click("isi-2");assert.equal(to_(),3);
  v.width=500;assert(!e.at("daftar-isi"));await e.click("outline");assert(e.at("daftar-isi")&&!e.at("baca"));await e.click("isi-0");assert(e.at("baca")&&!e.at("daftar-isi"));assert.equal(to_(),0);
  // Code is copied as it is written.
  const code=e.ids().find(x=>x.startsWith("salin-"));assert.match(await e.click(code),/Tersalin/);assert.equal(H.clip,"let a=1;");
  const follow=async href=>{e.at("teks-0").on.link(href,cx);await settle();return e.draw();},tabs=()=>H.calls.filter(c=>c[1]==="tab.new").length;
  await follow("lain.md#dua");assert.deepEqual([last("tab.new").name,last("tab.new").mod,last("tab.new").space,last("tab.new").props],["lain.md","mission-editor","s1",{file:root+"/docs/lain.md",relative:"docs/lain.md",heading:"dua"}]);
  const opened=tabs();assert.match(await follow("a.md"),/Berkas ini tidak ada: docs\/a\.md/);assert.match(await follow("../gambar.png"),/bukan berkas teks/);assert.match(await follow("../../x.md"),/Di luar proyek/);
  assert.match(await follow("file:///C:/x"),/tidak dibuka/);assert.match(await follow("#empat"),/Bagian ini tidak ada/);await follow("#tiga");assert.equal(to_(),3);assert.equal(tabs(),opened);
  await follow("https://example.com");assert.deepEqual(H.calls.at(-1),["url","open","https://example.com"]);
  // Search with Ctrl+F, Enter and Escape.
  const key=async(key,control=false)=>{e.at("editor").on.key({key,modifiers:{control}},cx);await settle();return e.draw();};
  await key("f",true);assert(v.finding.input.focused);v.finding.input.set_value("teks");assert.match(e.draw(),/1 dari 2/);v.finding.input.h.submit({},cx);assert.match(e.draw(),/2 dari 2/);await e.click("find-next");assert.match(e.draw(),/1 dari 2/);
  assert.equal(e.ids().filter(x=>x.startsWith("teks-")&&e.at(x).marks).length,2);v.finding.input.set_value("zzz");assert.match(e.draw(),/Tidak ada/);
  const input=v.finding.input;await key("escape");assert(!v.finding&&input.released);
  // What an agent writes appears by itself, also during a search. Code that did not change keeps its view.
  const kept=[...v.codes.values()][0];H.disk=doc+"\n## Empat\n\nTeks empat.\n";await v.follow(cx);assert.match(e.draw(),/Diperbarui dari disk/);assert(v.doc.toc.some(x=>x.slug==="empat"));assert.equal([...v.codes.values()][0],kept);assert(!v.dirty);
  await e.click("find");v.finding.input.set_value("teks");H.disk+="\nTeks lagi.\n";await v.follow(cx);assert.match(e.draw(),/1 dari 4/);
  // Edit, and read what is not saved yet. A change on disk never replaces it, and saving does not replace that change.
  await e.click("mode");assert(!e.at("baca")&&e.at("save")&&!v.finding);v.editor.set_value("# Punya saya\n");await e.click("mode");assert.match(e.draw(),/# Punya saya/);assert(e.at("save"),"unsaved text can be saved while reading");
  H.disk="# Dari agent\n";await v.follow(cx);assert.match(e.draw(),/juga berubah di disk/);assert.equal(v.editor.value(),"# Punya saya\n");v.error="";await v.follow(cx);assert.equal(v.error,"","said once");
  assert.match(await e.click("save"),/Gagal menyimpan/);assert.equal(H.disk,"# Dari agent\n");
  v.editor.set_value(v.base);H.disk=null;await v.follow(cx);assert.match(e.draw(),/tidak ada lagi di disk/);H.disk="# Kembali\r\n\r\nBaris.\r\n";await v.follow(cx);assert.match(e.draw(),/# Kembali/);assert(v.crlf&&!v.dirty&&!v.error);
  // Beside a terminal the keyboard stays where it is. Other files open for editing.
  H.keys=null;H.panes.push({pane:"p0",tab:"t0",terminal:"7"});await open("mission-editor",{file:root+"/rencana.md",relative:"rencana.md"});assert.equal(H.keys,null);
  const py=await open("mission-editor",{file:root+"/a.py",relative:"a.py"});assert(py.at("save")&&!py.at("mode")&&!py.at("baca"));
}

const started=Date.now();
try{await PARTS[process.argv[2]]();console.log("PASS | "+process.argv[2].padEnd(10)+((Date.now()-started)/1000).toFixed(1)+"s");process.exitCode=0;}
catch(e){console.log("FAIL | "+process.argv[2]+"\n"+(e.stack||e));process.exitCode=1;}
finally{rmSync(home,{recursive:true,force:true,maxRetries:5});process.exit();}
