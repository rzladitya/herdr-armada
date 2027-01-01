// Shared by the Mission mods. Herdr cannot import across mod folders, so each folder holds
// this same file; tests/panel.mjs fails when a copy differs. Edit the one in mission-desk.
import { div, svg } from "gpui-kit";
import { h_flex, v_flex, Button, Checkbox, Input, Popup } from "gpui-base";
import { appHome, exec, home, knownAgents, notify, openOverlay, panes, run, setShared, shared, spaces, terminals, theme, watchFolder, window, writeTextFile } from "herdr";

// ---- Drawing -------------------------------------------------------------------------------
export const fg=(msg,color,size=12.5,bold=false)=>div().text_size(size).text_color(color)
  .when(bold,v=>v.font_semibold()).child(String(msg));
export const ellipsis=(msg,color,size=12.5,bold=false)=>fg(msg,color,size,bold).min_w(0).flex_1().truncate();
export const icon=(name,color,size=14)=>svg("mods/workspace-chrome/"+name+".svg").size(size).flex_none().text_color(color);
export const dot=(color,size=7)=>div().size(size).rounded(size/2).flex_none().bg(color);
export const row=(h=32)=>h_flex().h(h).flex_none().items_center().gap(8);
export const stop=(_e,cx)=>cx.stop_propagation();
/** Work in progress breathes; the text beside it stays still. Herdr draws this by itself, so no timer redraws the window. */
export const pulse=(el,on=true)=>on?el.loop("opacity",{from:1,to:.2,period:1600}):el;
/** A breathing outline over a box that is `relative()`. */
export const halo=(color,radius=6)=>pulse(div().absolute().inset_0().rounded(radius).border_1().border_color(color));
export const clickable=(el,id,fn)=>el.id(id).cursor_pointer().hover(s=>s.bg(theme().hover))
  .on_click((e,cx)=>{fn(cx,e);cx.notify();});
/** kind: "primary", "danger", "quiet" or "" */
export const button=(id,text,fn,{kind="",h=29,glyph="",off=false}={})=>{
  const t=theme();
  const ink=off?t.dim:kind==="primary"?t.accent_foreground:kind==="danger"?t.ansi1:t.foreground;
  const el=Button.new(id).flex().items_center().justify_center().gap(6).h(h).px(11).flex_none().rounded(6).text_size(12.5)
    .text_color(ink).accessibility_label(text).on_mouse_down("left",stop)
    .on_click((_e,cx)=>{if(off)return;fn(cx);cx.notify();});
  if(kind==="primary")el.bg(off?t.raised:t.accent).font_semibold().hover(s=>s.opacity(.88));
  else if(kind==="quiet")el.hover(s=>s.bg(t.hover));
  else el.bg(t.raised).border_1().border_color(kind==="danger"?t.ansi1+"66":t.input).hover(s=>s.bg(t.hover));
  el.focus(s=>s.border_1().border_color(t.accent));
  if(glyph)el.child(icon(glyph,ink,13));
  return el.child(div().child(text));
};
export const input=(state,h=34)=>{
  const t=theme();
  return Input.new(state).h(h).w_full().px(9).rounded(6).bg(t.background).border_1().border_color(t.input)
    .text_color(t.foreground).text_size(12.5);
};
export const check=(id,label,on,fn,off=false)=>{
  const t=theme();
  return Checkbox.new(id).checked(on).flex().items_center().gap(7).h(27).px(8).flex_none().rounded(5)
    .bg(t.raised).border_1().border_color(t.input).opacity(off?.55:1).text_size(12).font_medium().text_color(t.foreground)
    .accessibility_label(label).cursor_pointer().hover(s=>s.bg(t.hover)).focus(s=>s.border_color(t.accent))
    .on_change((value,cx)=>{if(off)return;fn(value,cx);cx.notify();})
    .child(div().size(14).flex().items_center().justify_center().rounded(3).border_1()
      .border_color(on?t.accent:t.dim).bg(on?t.accent:t.background).when(on,x=>x.child(icon("check",t.accent_foreground,11))))
    .child(div().child(label));
};
/** A dropdown. `view.menu` names the open one; options are [value, label]. */
export const picker=(view,id,options,value,fn,{h=34,min=210}={})=>{
  const t=theme(),open=view.menu===id,at=options.findIndex(o=>o[0]===value);
  const choose=(v,cx)=>{view.menu=null;if(v!==value)fn(v,cx);cx.notify();};
  const trigger=Button.new(id).flex().w_full().h(h).px(9).items_center().rounded(6).bg(t.background).border_1()
    .border_color(open?t.accent:t.input).text_size(12.5).text_color(t.foreground).focus(s=>s.border_color(t.accent))
    .on_click((_e,cx)=>{view.menu=open?null:id;cx.notify();})
    .on_key_down((e,cx)=>{
      const step={up:-1,down:1}[e.key];
      if(step){cx.stop_propagation();fn(options[(at+step+options.length)%options.length][0],cx);cx.notify();}
      else if(e.key==="escape"&&open){cx.stop_propagation();view.menu=null;cx.notify();}
    })
    .child(div().flex_1().min_w(0).truncate().child(options[at]?.[1]??String(value))).child(icon("chevron-down",t.muted,13));
  const popup=Popup.new(id+"-popup",trigger).anchor("top_left");
  if(open){
    const list=v_flex().id(id+"-list").h(Math.min(330,options.length*29+10)).overflow_y_scrollbar().p(4).min_w(min).rounded(7).bg(t.popover).border_1().border_color(t.input).shadow_lg()
      .on_mouse_down_out((_e,cx)=>{if(view.menu===id){view.menu=null;cx.notify();}});
    for(const [v,label] of options)list.child(row(29).px(8).rounded(5).id(id+"-"+v).cursor_pointer().text_size(12.5)
      .text_color(t.foreground).when(v===value,x=>x.bg(t.selected)).hover(s=>s.bg(t.hover))
      .on_mouse_down("left",stop).on_click((_e,cx)=>choose(v,cx)).child(label));
    popup.content(div().pt(4).child(list));
  }
  return div().w_full().child(popup);
};
export const elapsed=ms=>{
  if(ms===null||!Number.isFinite(ms))return "—";
  const s=Math.max(0,Math.floor(ms/1000)),h=Math.floor(s/3600);
  return [h||null,Math.floor(s/60)%60,s%60].filter(n=>n!==null).map(n=>String(n).padStart(2,"0")).join(":");
};
/** Local time as 31/12 19:05, or with seconds only. Herdr's engine has no locale data. */
export const clock=(at,full=true)=>{
  const d=new Date(at),two=n=>String(n).padStart(2,"0"),time=[d.getHours(),d.getMinutes()].map(two).join(":");
  return full?two(d.getDate())+"/"+two(d.getMonth()+1)+" "+time:time+":"+two(d.getSeconds());
};
export const alert=(body,level="warning")=>notify({title:"Armada",body,level});

// ---- Names ---------------------------------------------------------------------------------
export const stages={backlog:"Antrean",active:"Dikerjakan",approval:"Menunggu keputusan",ready:"Disetujui, siap mulai",
  rework:"Perlu revisi",paused:"Dijeda",done:"Selesai",rejected:"Ditolak"};
export const states={working:"Aktif",done:"Selesai",denied:"Ditolak",waiting:"Menunggu",closed:"Tanpa hasil",unknown:"Belum pasti",
  idle:"Siaga",blocked:"Menunggu Anda",failed:"Gagal"};
export const phases={triage:"Triage",discovery:"Discovery",design:"Design",build:"Build",verify:"Verify",readiness:"Readiness",rollout:"Rollout",operate:"Operate"};
export const gates={G1:"Layak dibangun?",G2:"Desain disetujui?",G3:"Go atau no-go?"};
/** Verify · M, or nothing for cards made before v2.2. */
export const phaseOf=c=>c.size?(phases[c.phase]||c.phase)+" · "+c.size:c.phase?phases[c.phase]:"";
/** "PR #7 · CI lulus" and its color, or nothing for a card without a pull request. */
export const pullOf=({pull:p})=>{
  if(!p)return null;
  const t=theme(),ci={passed:["CI lulus",t.done],running:["CI berjalan",t.working],failed:["CI gagal",t.ansi1]}[p.ci]||["tanpa CI",t.muted];
  const [text,color]=p.state==="MERGED"?["merged",t.done]:p.state==="CLOSED"?["ditutup",t.ansi1]:p.conflict?["konflik",t.ansi1]:ci;
  return {text:"PR #"+p.number+" · "+text,color};
};
/** Only the person's Merge is left. The Board checks everything again before it merges. */
export const mergeable=c=>c.pull?.state==="OPEN"&&["active","ready","paused"].includes(c.stage)&&c.left?.length===1&&c.left[0].endsWith("belum di-merge pengguna");
/** What waits for the person: a proposal, or a pull request that is ready to merge. */
export const waits=c=>c.stage==="approval"||mergeable(c);
export const tone=state=>{const t=theme();
  return ({working:t.working,done:t.done,waiting:t.blocked,blocked:t.blocked,closed:t.ansi1,denied:t.blocked,failed:t.ansi1})[state]||t.dim;};
export const short=name=>String(name||"Atlas").split(" · ")[0];
export const canonical=p=>String(p||"").replace(/\\/g,"/").replace(/\/$/,"").toLowerCase();
/** Folders the person added with +. Herdr's other spaces stay out; another machine's spaces come with that machine. */
export const projects=()=>spaces().filter(s=>s.machine||shared("mission.projects")?.[canonical(localPath(s))]);
/** The project on screen, if the active space is one. */
export const context=()=>projects().find(s=>s.active);
/** The branch of the space, also while a tab without a terminal is open. */
export const branchOf=space=>space?.branch||panes().find(p=>p.branch&&space?.tabs.some(t=>t.id===p.tab))?.branch||"";
export const localPath=s=>s&&!s.machine?(s.folder||home()):"";

// ---- Local services ------------------------------------------------------------------------
const windows=()=>/^[A-Za-z]:[\\/]/.test(appHome())||appHome().startsWith("\\\\");
async function python(script,project,args,timeout=20000){
  const dir=appHome(),win=windows();
  const argv=["-I","-X","utf8",dir+"/mods/mission-desk/"+script,"--project",project,...args];
  const r=await exec(win?"py":"python3",win?["-3",...argv]:argv,{cwd:dir,timeout});
  if(!r.stdout?.trim())throw Error("Python tidak merespons. Periksa py -3 dan folder mod.");
  let v;
  try {v=JSON.parse(r.stdout.trim());} catch {throw Error("Respons layanan lokal tidak valid.");}
  if(v.error)throw Object.assign(Error(v.error),{errors:v.errors||[]});
  if(r.code)throw Error("Layanan lokal berhenti dengan kode "+r.code+".");
  return v;
}
/** Board, inbox and sessions. Every change makes the shared snapshot stale. */
export async function board(project,cmd,...args){
  try {return await python("board.py",project,[cmd,...args],["publish","merge","refresh"].includes(cmd)?400000:20000);}
  finally {if(cmd!=="snapshot"&&cmd!=="history")stale(project);}
}
/** Agent Manager. Requests travel in a private file, since a prompt can outgrow a command line. */
export async function profiles(project,cmd,request){
  if(!request)return python("profiles.py",project,[cmd]);
  const {path}=await python("profiles.py",project,["requests"]);
  const file=path+"/"+Date.now().toString(36)+"-"+Math.random().toString(36).slice(2)+".json";
  await writeTextFile(file,JSON.stringify(request),null);
  try {return await python("profiles.py",project,[cmd,file]);}
  finally {if(!["validate","draft","discard"].includes(cmd))stale();}
}

// ---- One snapshot per project, shared by every panel ---------------------------------------
const store=globalThis[Symbol.for("mission.store")]??=new Map();
export const blank=()=>({cards:[],logs:[],activity:[],sessions:[],assignments:[],registered:false,
  team:{count:0,lead:"Atlas · Mission Lead",roles:{},version:""}});
export function entry(path){
  if(!store.has(path))store.set(path,{data:blank(),raw:"",stamp:0,due:0,mark:0,loading:0,error:""});
  return store.get(path);
}
export function stale(path){
  for(const [key,e] of store)if(!path||canonical(key)===canonical(path)){e.mark++;e.due=0;}
}
async function refresh(path,cx){
  const e=entry(path),mark=e.mark;
  e.loading=Date.now();
  try {
    const data=await python("board.py",path,["snapshot"]),raw=JSON.stringify(data);
    if(raw!==e.raw||e.error){e.data=data;e.raw=raw;e.error="";e.stamp++;}
  } catch(error){e.error=error.message||"Periksa Python dan izin folder.";e.stamp++;}
  e.loading=0;
  e.due=e.mark!==mark?0:Date.now()+(e.error?15000:30000);
  cx.notify();
}
/** Keeps a view current: file events first, a slow poll as fallback, one tick a second while work runs. */
export function follow(view,cx,paths,ticking=()=>false){
  let seen="",second=0;
  cx.timer.every(300,cx=>{
    if(window()?.visible===false)return;
    const now=Date.now(),list=[...new Set(paths().filter(Boolean))];
    for(const path of list){
      const e=entry(path);
      // A panel that closed mid-read leaves its mark behind; take over after the service timeout.
      if(now>=e.due&&now-e.loading>25000)cx.spawn(cx=>refresh(path,cx));
      // Only an open pull request is read again: each minute while its checks run, else each five minutes.
      for(const c of e.data.cards){
        const p=c.pull,asked=e.asked??={};
        if(p?.state!=="OPEN"||["done","rejected"].includes(c.stage)||now-Math.max(p.at,asked[c.id]||0)<(p.ci==="running"?60000:300000))continue;
        asked[c.id]=now;
        cx.spawn(()=>board(path,"refresh",c.id).catch(()=>{}));
      }
    }
    const sum=list.map(p=>p+entry(p).stamp).join("|");
    if(sum!==seen||(ticking()&&now-second>=1000)){seen=sum;second=now;cx.notify();}
  });
  cx.spawn(async cx=>{
    let dir;
    for(;;){
      try {
        dir??=(await python("profiles.py","",["requests"])).path.replace(/\/requests$/,"");
        const changed=await watchFolder(dir);
        if(changed.some(p=>/(work|agents)\.sqlite3(-journal|-wal)?$/.test(p)))stale();
        await cx.sleep(200);
      } catch {await cx.sleep(12000);}
    }
  });
}

// ---- Sessions and calls --------------------------------------------------------------------
const HOUR=3600000;
export const callKey=c=>c.run+"/"+(c.agent||c.tool||c.started);
/** When the present run of this agent began: a continued one starts counting again. */
const since=c=>c.resumed||c.started;
export const callState=c=>c.state==="working"&&Date.now()-since(c)>HOUR?"unknown":c.state;
export const callTime=c=>c.state==="closed"||c.state==="waiting"?null:(c.ended||Date.now())-since(c);
export const callLabel=(c,none)=>(c.resumed?"Dilanjutkan · ":"")+(c.label||none);
/** The coding agent that runs a role, as its profile says now. */
export const engineName=(data,role)=>data.team.engines?.[String(role||"").split(":").pop()]||"Claude Code";
export const roleName=(data,role)=>{const id=String(role||"").split(":").pop();return data.team.roles[id]||id;};
export const callsOf=(data,run)=>data.activity.filter(c=>c.run===run).sort((a,b)=>a.started-b.started);
/** Calls in tree order: [{call, depth, known}]. An unproven parent keeps the call at the top. */
export function tree(calls){
  const out=[],seen=new Set();
  const visit=(c,depth)=>{
    if(seen.has(c))return;
    seen.add(c);out.push({call:c,depth});
    if(c.agent)for(const child of calls)if(child.parent===c.agent&&child!==c)visit(child,depth+1);
  };
  for(const c of calls)if(!calls.some(p=>p.agent&&p.agent===c.parent&&p!==c))visit(c,0);
  for(const c of calls)visit(c,0);
  return out;
}
const atWork=c=>callState(c)==="working";
/** The card a call is listed under. One that Claude asked for but has not started goes with its session. */
function homeOf(data,call){
  return cardOf(data,call)?.id||call.state==="waiting"&&data.assignments.filter(a=>a.run===call.run).at(-1)?.id||"";
}
/** The calls of a run by card: the card in use first, then the one worked on last. */
export function byCard(data,run){
  const now=brief(data,run).id,groups=new Map(now?[[now,[]]]:[]);
  for(const c of callsOf(data,run)){const id=homeOf(data,c);groups.set(id,[...groups.get(id)||[],c]);}
  const last=g=>Math.max(0,...g.calls.map(since));
  return [...groups].map(([id,calls])=>({id,calls,card:data.cards.find(c=>c.id===id)||null}))
    .sort((a,b)=>(b.id===now)-(a.id===now)||last(b)-last(a));
}
export const SORTS=[["new","Terbaru"],["old","Terlama"],["long","Durasi"]];
/** Calls at work first, then calls that wait, then the rest in the chosen order. A parent is at work while its child is. */
export function arrange(calls,how="new"){
  const rank=(c,seen)=>{
    if(seen.has(c))return 0;
    seen.add(c);
    return Math.max({working:2,waiting:1,unknown:1}[callState(c)]||0,...calls.filter(k=>c.agent&&k.parent===c.agent).map(k=>rank(k,seen)));
  };
  const ranks=new Map(calls.map(c=>[c,rank(c,new Set())]));
  const by=how==="old"?(a,b)=>since(a)-since(b):how==="long"?(a,b)=>(callTime(b)||0)-(callTime(a)||0):(a,b)=>since(b)-since(a);
  return [...calls].sort((a,b)=>ranks.get(b)-ranks.get(a)||by(a,b));
}
/** The phase of its card that a call worked in, and which visit to that phase it was. */
export function phaseAt(card,call){
  const visits={};let hit=null;
  for(const s of card.steps){
    visits[s.phase]=(visits[s.phase]||0)+1;
    if(!hit||Date.parse(s.at)<=since(call))hit={phase:s.phase,round:visits[s.phase]};
  }
  return hit&&card.route.includes(hit.phase)?hit:{phase:card.route[0],round:1};
}
/** Atlas itself is at work: its terminal is busy and none of its agents is. */
export const leadBusy=(space,data,run)=>!data.activity.some(c=>c.run===run&&atWork(c))&&
  tabsOf(space,data).some(x=>x.session?.run===run&&x.pane?.status==="working");
/** Who works on which card now: card ID to "2 agent aktif" or "Atlas bekerja". */
export function workers(space,data){
  const count={},out={};
  for(const c of data.activity)if(atWork(c)){const id=homeOf(data,c);count[id]=(count[id]||0)+1;}
  for(const s of data.sessions)if(!s.ended&&leadBusy(space,data,s.run))out[brief(data,s.run).id]=short(data.team.lead)+" bekerja";
  for(const id in count)out[id]=count[id]+" agent aktif";
  return out;
}
const localId=t=>t&&!String(t).includes("/")?String(t):null;
/** The tabs of a space, each with the Mission session its terminal belongs to, if any. */
export function tabsOf(space,data){
  const all=panes();
  return space.tabs.map(tab=>{
    const own=all.filter(p=>p.tab===tab.id);
    const session=data.sessions.find(s=>!s.ended&&s.terminal&&own.some(p=>localId(p.terminal)===s.terminal))||null;
    const pane=own.find(p=>session&&localId(p.terminal)===session.terminal)||own.find(p=>p.program?.agent)||own.find(p=>p.terminal)||own[0];
    return {tab,session,pane,mod:own.length&&own.every(p=>p.mod)?own[0].mod:null,agent:Boolean(session||pane?.program?.agent)};
  });
}
export const sessionName=(session,tab,data)=>tab?.named?tab.name:session?.name||short(data.team.lead)+" · Mission";
/** Which run the panels show: an explicit pick, else the open tab's session, else the latest one. */
export function currentRun(space,data){
  if(!space)return null;
  const tabs=tabsOf(space,data),open=tabs.find(x=>x.tab.active),pick=shared("mission.run."+space.id);
  const known=run=>data.sessions.some(s=>s.run===run)||data.activity.some(c=>c.run===run);
  if(pick&&known(pick.run)&&(!open?.session||pick.tab===open.tab.id))return pick.run;
  return open?.session?.run||data.activity[0]?.run||tabs.find(x=>x.session)?.session.run||null;
}
export function pickRun(space,run){
  setShared("mission.run."+space.id,{run,tab:space.tabs.find(t=>t.active)?.id||null});
}
/** The card one call works on: the one its title names, or the title of the agent that called it; else the one its session had open.
    The title comes first, since a session can have another card open when it makes the call. */
export function cardOf(data,call){
  const line=[];
  for(let c=call;c&&line.length<8;c=c.parent&&data.activity?.find(p=>p.run===call.run&&p.agent===c.parent))line.push(c);
  let id;
  for(const c of line){
    const named=((c.label||"").match(/\b[A-Z][A-Z0-9]{0,11}-\d{1,8}\b/g)||[]).filter(x=>data.cards.some(k=>k.id===x));
    if(named.length){id=named.includes(c.task)?c.task:named[0];break;}
  }
  id??=line.find(c=>c.task)?.task;
  return id?data.cards.find(c=>c.id===id)||{id,title:""}:null;
}
/** The card a run works on, and a short title for it. */
export function brief(data,run){
  const own=data.assignments.filter(a=>a.run===run).map(a=>a.id);
  const id=own.at(-1)||callsOf(data,run).map(c=>cardOf(data,c)?.id).filter(Boolean).at(-1);
  const card=data.cards.find(c=>c.id===id);
  if(card)return {card,id:card.id,title:card.title};
  const name=data.sessions.find(s=>s.run===run)?.name||"";
  return {card:null,id:id||"",title:name.split(" · ").slice(1).join(" · ")||name||(id?"":"Belum ada kartu tugas")};
}
/** Agents that a session started in terminals of their own. */
export const helpers=session=>session?.terminal?terminals().filter(t=>localId(t.parent)===session.terminal&&t.state!=="finished"):[];

// ---- Navigation ----------------------------------------------------------------------------
export function show(space,tabId){
  if(!space.active)run("space.select",{id:space.id});
  if(tabId)run("tab.select",{id:tabId});
}
/** One tab per mod and project: opening again returns to it. */
export function openMod(space,mod,name,props={}){
  const pane=panes().find(p=>p.mod===mod&&space.tabs.some(t=>t.id===p.tab));
  if(!space.active)run("space.select",{id:space.id});
  if(!pane)return run("tab.new",{space:space.id,name,mod,props});
  if(space.tabs.find(t=>t.id===pane.tab)?.name!==name)run("tab.rename",{id:pane.tab,name});
  run("tab.select",{id:pane.tab});
}
export function openAgent(space,data,call){
  setShared("mission.agent."+space.id,{run:call.run,key:callKey(call)});
  pickRun(space,call.run);
  openMod(space,"mission-agent",roleName(data,call.role),{space:space.id});
}
/** role: which profile to show. create: start a new draft instead. */
export function openManager(space,role,create=false){
  if(role||create)setShared("mission.manager",{role:role?String(role).split(":").pop():null,create,at:Date.now()});
  openMod(space,"mission-manager","Agent Manager",{space:space.id});
}
export const openFile=(space,project,path)=>run("tab.new",{space:space.id,name:path.split("/").pop(),mod:"mission-editor",
  props:{file:project+"/"+path,relative:path}});
export const dialog=(kind,props={},width=460,height=300)=>
  openOverlay({mod:"mission-dialog",kind:"dialog",width,height,props:{...props,view:kind}});
/** A card opens as a decision while it waits for one. */
export const openCard=c=>{const ask=waits(c);dialog(ask?"inbox":"card",{id:c.id},ask?620:c.size?560:500,ask?600:c.size?470:340);};
/** Goes to the terminal of a run. False when that session is no longer open. */
export function openLead(space,data,run){
  const hit=tabsOf(space,data).find(x=>x.session?.run===run);
  if(!hit)return false;
  setShared("mission.run."+space.id,null);
  show(space,hit.tab.id);
  return true;
}
/** Registers a named session, then opens the launcher in the project root. */
export async function newSession(space,name){
  const folder=localPath(space);
  if(!folder||!space.folder)throw Error("Pilih root proyek lokal lewat tombol + di Projects.");
  const program=(await knownAgents()).find(p=>p.key==="mission-v2");
  if(!program?.installed)throw Error("Launcher Armada tidak ditemukan. Periksa entri mission-v2 di programs.json.");
  await board(folder,"init");
  const {run:id}=await board(folder,"session",name);
  setShared("mission.run."+space.id,null);
  run("tab.new",{space:space.id,folder:space.folder,name,argv:[...program.run,id]});
}
