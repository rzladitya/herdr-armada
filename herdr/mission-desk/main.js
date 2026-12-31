// The bottom row: Agent Activity, Mission Map and Logs on the left, the Kanban Board on the right.
import { View, div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { checking, props, setShared, shared, theme } from "herdr";
import { brief, callKey, callLabel, callState, callTime, callsOf, clickable, clock, context, currentRun, dialog, dot, elapsed, ellipsis, entry, fg, follow, gates, icon,
  localPath, mergeable, openAgent, openLead, phaseOf, pullOf, roleName, row, short, stages, stale, states, tone, tree, waits } from "./ui.js";

const LANES=[["Backlog",["backlog","ready","rework","paused"],"idle"],["In Progress",["active"],"working"],
  ["Approval",["approval"],"blocked"],["Done",["done","rejected"],"done"]];
// Events that leave a card in the same lane, so its stage would not say what happened.
const EVENTS={triage:"Ukuran ditetapkan",next:"Pindah fase",back:"Kembali ke fase sebelumnya",diff:"Diff diambil",close:"Ditutup pengguna",reopen:"Dibuka lagi oleh pengguna",
  branch:"Branch diaktifkan",commit:"Perubahan di-commit",sync:"Branch utama digabungkan ke branch kartu",pr:"PR diajukan",publish:"PR dikirim ke GitHub",merge:"PR di-merge"};
const PAGES=[["activity","Activity","layers"],["map","Mission Map","git-compare"],["logs","Logs","file-text"]];

export default class MissionDesk extends View {
  init(_,cx){
    this.mode=props()?.mode==="board"?"board":"activity";
    // A tab opened for one page keeps it; the bottom row follows the last choice.
    this.page=PAGES.some(p=>p[0]===props()?.mode&&p[0]!=="activity")?props().mode:shared("mission.page")||"activity";
    this.width=520;
    if(checking())return;
    follow(this,cx,()=>[localPath(context())],()=>this.mode==="activity"&&this.working()>0);
  }
  data(){return entry(localPath(context())).data;}
  working(){return this.data().activity.filter(c=>callState(c)==="working").length;}

  // ---- Activity
  activity(v,space,data,run){
    const t=theme(),calls=callsOf(data,run),work=brief(data,run),done=calls.filter(c=>callState(c)==="done").length;
    v.child(row(38).px(13).border_b(1).border_color(t.border).when(Boolean(work.id),x=>x.child(fg(work.id,t.foreground,12.5,true)))
      .child(ellipsis(work.title,t.muted,12.5)).child(fg(done+"/"+calls.length+" selesai",calls.length&&done===calls.length?t.done:t.muted,12)));
    if(work.card?.note)v.child(row(28).px(13).bg(t.surface).child(ellipsis(work.card.note,t.muted,11.5).tooltip(work.card.note)));
    if(!calls.length)v.child(fg("Belum ada delegasi pada sesi ini.",t.dim,12.5).p(14));
    for(const {call:c,depth} of tree(calls)){
      const state=callState(c),last=c.tools?.[0];
      const label=callLabel(c,last?last.tool+" "+(last.path||""):"Judul delegasi tidak terekam");
      v.child(clickable(row(49).px(13).border_b(1).border_color(t.border),"call-"+callKey(c),()=>openAgent(space,data,c))
        .child(div().w(Math.min(depth,2)*16).flex_none()).child(dot(tone(state)))
        .child(v_flex().flex_1().min_w(0).gap(2).child(fg(roleName(data,c.role),t.foreground,12.5,true).truncate())
          .child(fg(label,t.muted,11.5).truncate()))
        .when(Boolean(c.parent)&&!c.verified&&state!=="waiting"&&this.width>=430,x=>x.child(fg("Sementara",t.dim,11).tooltip("Hubungan induk belum terbukti")))
        .child(fg(states[state],tone(state),12).w(this.width<380?62:82).flex_none())
        .when(this.width>=330,x=>x.child(fg(elapsed(callTime(c)),t.dim,12).w(56).flex_none())));
    }
  }

  // ---- Mission Map
  map(v,space,data,run){
    const t=theme(),calls=callsOf(data,run),work=brief(data,run);
    const top=calls.filter(c=>!calls.some(p=>p.agent&&p.agent===c.parent));
    const node=c=>{
      const state=callState(c);
      return clickable(v_flex().p(9).gap(4).min_w(0).rounded(6).bg(t.surface).border_1().border_color(t.border),"node-"+callKey(c),()=>openAgent(space,data,c))
        .tooltip([c.label,c.verified?"Induk terverifikasi":"Induk sementara"].filter(Boolean).join(" · "))
        .child(h_flex().gap(6).items_center().child(dot(tone(state))).child(ellipsis(roleName(data,c.role),t.foreground,12.5)))
        .child(fg(states[state]+(c.parent&&!c.verified&&state!=="waiting"?" · Sementara":""),t.muted,11));
    };
    const cols=Math.max(1,Math.min(top.length,Math.floor((this.width-26)/155),4));
    const box=v_flex().p(13).items_center();
    box.child(clickable(v_flex().w(190).p(9).gap(4).items_center().rounded(6).bg(t.accent+"14").border_1().border_color(t.accent),"map-lead",
      ()=>{openLead(space,data,run);}).child(fg("◆ "+data.team.lead,t.foreground,12.5,true).truncate()).child(fg(work.id||work.title,t.muted,11).truncate()));
    if(top.length)box.child(div().w(1).h(12).bg(t.accent));
    const grid=h_flex().w_full().gap(8).items_start();
    // Two roots under a coordinator with children stay in one column, so every line reads downwards.
    const lanes=Array.from({length:cols},()=>[]);
    for(const c of top)lanes.reduce((a,b)=>b.length<a.length?b:a).push(c,...calls.filter(k=>c.agent&&k.parent===c.agent&&k!==c));
    for(const lane of lanes){
      const col=v_flex().flex_1().min_w(0).gap(7).pt(8).border_t(1).border_color(t.accent);
      for(const c of lane){
        const nested=calls.some(p=>p.agent&&p.agent===c.parent);
        col.child(nested?div().ml(8).pl(6).border_l(1).border_color(t.dim).child(node(c)):node(c));
      }
      grid.child(col);
    }
    if(top.length)box.child(grid);
    else box.child(fg("Belum ada delegasi pada sesi ini.",t.dim,12.5).pt(14));
    v.child(box);
  }

  // ---- Logs
  logs(v,data){
    const t=theme(),events=data.logs.map(e=>({at:Date.parse(e.time),who:e.id,label:e.title+" · "+(EVENTS[e.event]||stages[e.stage]||e.stage)+" · "+e.owner}));
    for(const c of data.activity){
      const who=roleName(data,c.role),label=c.label||c.task||"";
      events.push({at:c.started,who,label:(label?label+" · ":"")+(c.state==="waiting"?"Diminta":"Dipanggil")});
      if(c.resumed)events.push({at:c.resumed,who,label:(label?label+" · ":"")+"Dilanjutkan"});
      if(c.ended)events.push({at:c.ended,who,label:(label?label+" · ":"")+states[c.state]});
      for(const e of c.tools||[])events.push({at:e.at,who,label:e.tool+(e.path?" "+e.path:"")+" · "+(states[e.state]||"Aktif")});
    }
    const today=new Date().toDateString();
    for(const e of events.sort((a,b)=>b.at-a.at).slice(0,150)){
      const time=new Date(e.at).toDateString()===today?clock(e.at,false):clock(e.at);
      v.child(row(29).px(13).border_b(1).border_color(t.border).child(fg(time,t.dim,11).w(78).flex_none())
        .child(fg(e.who,t.foreground,12,true).flex_none().max_w(150).truncate()).child(ellipsis(e.label,t.muted,12).tooltip(e.label)));
    }
    if(!events.length)v.child(fg("Belum ada peristiwa untuk proyek ini.",t.dim,12.5).p(14));
  }

  // ---- Board
  board(v,data){
    const t=theme(),room=this.width-20,narrow=room<4*118;
    const strip=h_flex().gap(8).p(9).items_stretch().flex_1().min_h(0);
    for(const [name,list,color] of LANES){
      // A pull request on its way is work in progress, except while only the person's Merge is left.
      const at=c=>waits(c)?"approval":c.stage==="ready"&&c.pull?"active":c.stage,cards=data.cards.filter(c=>list.includes(at(c)));
      const lane=v_flex().h_full().min_h(0).rounded(6).bg(t.canvas);
      if(narrow)lane.w(140).flex_none();else lane.flex_1().min_w(0);
      lane.child(row(31).px(8).child(dot(t[color])).child(ellipsis(name,t.foreground,12,true)).child(fg(cards.length,t.dim,11.5)));
      const stack=v_flex().id("lane-"+name).flex_1().min_h(0).overflow_y_scrollbar().px(6).pb(8).gap(7);
      for(const c of cards){
        const ask=waits(c),gate=mergeable(c)?"Merge":ask&&(c.proposal?.gate||c.proposal?.kind==="pr"&&"PR"),pull=pullOf(c),phase=gate?gate+" · "+c.size:c.size||c.stage!=="done"?phaseOf(c):"";
        stack.child(clickable(v_flex().flex_none().gap(5).p(8).rounded(6).bg(t.raised).border_1().border_color(ask?t.blocked+"99":t.border)
          .opacity(["done","rejected"].includes(c.stage)?.78:1),"card-"+c.id,()=>dialog(ask?"inbox":"card",{id:c.id},ask?620:c.size?560:500,ask?600:c.size?470:340))
          .child(h_flex().flex_wrap().gap(4).items_center().justify_between().child(fg(c.id,t.dim,11).flex_none())
            .when(Boolean(phase),x=>x.child(fg(phase,gate?t.blocked:t.accent,10.5,true).flex_none().tooltip(gate?gates[gate]||(gate==="Merge"?"CI lulus. Tinggal menunggu Anda menekan Merge.":"Kirim ke GitHub?"):"Fase dan ukuran tugas"))))
          .child(fg(c.title,t.foreground,12.5,true))
          .child(h_flex().gap(6).items_center().child(dot(t[color],6)).child(ellipsis(c.owner,t.muted,11)))
          .when(Boolean(pull),x=>x.child(h_flex().gap(6).items_center().child(icon("git-branch",pull.color,11)).child(ellipsis(pull.text,pull.color,11))))
          .when(!["backlog","active","approval","done"].includes(c.stage)&&!(c.stage==="ready"&&c.pull),x=>x.child(fg(stages[c.stage],t.dim,10.5))));
      }
      strip.child(lane.child(stack));
    }
    v.child(narrow?h_flex().id("board-strip").items_stretch().flex_1().min_h(0).overflow_x_scrollbar().child(strip):strip);
  }

  render(){
    const t=theme(),space=context(),project=localPath(space),e=entry(project),data=e.data;
    const v=v_flex().id("mission-"+this.mode).size_full().min_h(0).min_w(0).overflow_hidden().bg(t.background).text_color(t.foreground)
      .on_size_change((s,cx)=>{if(s.width!==this.width){this.width=s.width;cx.notify();}});
    const nav=row(38).px(8).border_b(1).border_color(t.border).gap(4);
    const reload=()=>clickable(div().size(26).flex_none().flex().items_center().justify_center().rounded(5),"reload-"+this.mode,()=>stale(project))
      .tooltip("Muat ulang").child(fg("↻",t.dim,15));
    if(this.mode==="board"){
      const waiting=data.cards.filter(waits);
      nav.pl(13).child(icon("panel-left",t.foreground,14)).child(fg("Kanban Board",t.foreground,13,true).flex_none())
        .child(ellipsis(data.cards.length+" tugas",t.muted,11.5).text_center());
      if(project)nav.child(clickable(row(26).px(9).rounded(5).border_1().border_color(waiting.length?t.blocked+"88":t.input),"inbox",()=>dialog("inbox",{},620,600))
          .tooltip("Decision Inbox").child(fg("Inbox "+waiting.length,waiting.length?t.blocked:t.muted,12)))
        .child(clickable(div().size(26).flex_none().flex().items_center().justify_center().rounded(5),"new-task",()=>dialog("task",{},460,262))
          .tooltip("Tugas baru").child(icon("plus",t.muted,14)));
    } else {
      for(const [key,title,glyph] of PAGES){
        const on=this.page===key;
        nav.child(clickable(h_flex().h(38).gap(6).px(8).items_center().flex_none().border_b(2).border_color(on?t.accent:t.background),"page-"+key,
          ()=>{this.page=key;setShared("mission.page",key);}).child(icon(glyph,on?t.accent:t.dim,13)).child(fg(title,on?t.foreground:t.muted,12.5)));
      }
      const n=this.working();
      nav.child(div().flex_1().min_w(0)).when(this.width>=400,x=>x.child(fg(n+" agent aktif",n?t.working:t.dim,11.5).truncate()));
    }
    v.child(nav.child(reload()));
    if(!project)return v.child(fg("Panel ini membaca proyek lokal. Tambahkan proyek lewat tombol + di sidebar.",t.muted,12.5).p(14));
    if(e.error)v.child(fg(e.error,t.blocked,12).px(13).py(6));
    if(data.team.error)v.child(fg("Agent Manager: "+data.team.error,t.blocked,12).px(13).py(6));
    if(!e.stamp)return v.child(fg("Memuat…",t.dim,12.5).p(14));
    if(this.mode==="board"){this.board(v,data);return v;}
    const run=currentRun(space,data),body=v_flex().id("scroll-"+this.page+"-"+space.id).flex_1().min_h(0).overflow_y_scrollbar();
    if(this.page==="logs")this.logs(body,data);
    else if(!run)body.child(fg("Belum ada sesi "+short(data.team.lead)+" di proyek ini. Tekan New session pada sidebar, atau ketik atlas di terminal.",t.dim,12.5).p(14));
    else this[this.page==="map"?"map":"activity"](body,space,data,run);
    return v.child(body);
  }
}
