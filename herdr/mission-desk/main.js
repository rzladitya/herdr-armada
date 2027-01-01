// The bottom row: Agent Activity, Mission Map and Logs on the left, the Kanban Board on the right.
import { View, div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { checking, props, setShared, shared, theme } from "herdr";
import { SORTS, arrange, byCard, callKey, callLabel, callState, callTime, clickable, clock, context, currentRun, dialog, dot, elapsed, ellipsis, entry, fg, follow, gates, halo, icon, leadBusy,
  localPath, mergeable, openAgent, openCard, openLead, phaseAt, phaseOf, phases, picker, pullOf, pulse, roleName, row, short, stages, stale, states, tone, tree, waits, workers } from "./ui.js";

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
    this.width=520;this.folds={};this.card=null;this.menu=null;
    if(checking())return;
    follow(this,cx,()=>[localPath(context())],()=>this.mode==="activity"&&this.working()>0);
  }
  data(){return entry(localPath(context())).data;}
  working(){return this.data().activity.filter(c=>callState(c)==="working").length;}

  // ---- Activity
  sorter(){return div().w(104).flex_none().child(picker(this,"sort",SORTS,shared("mission.sort")||"new",how=>setShared("mission.sort",how),{h:26,min:120}));}
  activity(v,space,data,run){
    const t=theme(),groups=byCard(data,run),how=shared("mission.sort")||"new";
    if(!groups.length)v.child(fg("Belum ada delegasi pada sesi ini.",t.dim,12.5).p(14));
    groups.forEach(({id,card,calls},i)=>{
      const done=calls.filter(c=>callState(c)==="done").length,key=run+"/"+id,open=this.folds[key]??(i===0||calls.some(c=>callState(c)==="working"));
      v.child(clickable(row(38).px(13).border_b(1).border_color(t.border).bg(t.surface),"fold-"+(id||"none"),()=>{this.folds[key]=!open;})
        .child(icon(open?"chevron-down":"chevron-right",t.dim,12)).child(fg(id||"Tanpa kartu",t.foreground,12.5,true).flex_none())
        .child(ellipsis(card?.title||"",t.muted,12.5)).child(fg(done+"/"+calls.length+" selesai",calls.length&&done===calls.length?t.done:t.muted,12).flex_none()));
      if(!open)return;
      if(card?.note)v.child(row(28).px(13).child(ellipsis(card.note,t.muted,11.5).tooltip(card.note)));
      if(!calls.length)v.child(fg("Belum ada delegasi untuk kartu ini.",t.dim,12.5).p(14));
      for(const {call:c,depth} of tree(arrange(calls,how)))v.child(this.line(space,data,c,depth));
    });
  }
  line(space,data,c,depth){
    const t=theme(),state=callState(c),live=state==="working",last=c.tools?.[0];
    const label=callLabel(c,last?last.tool+" "+(last.path||""):"Judul delegasi tidak terekam");
    return clickable(row(49).relative().px(13).border_b(1).border_color(t.border),"call-"+callKey(c),()=>openAgent(space,data,c))
      .when(live,x=>x.child(pulse(div().absolute().left_0().top_0().bottom_0().w(2).bg(t.working))))
      .child(div().w(Math.min(depth,2)*16).flex_none()).child(pulse(dot(tone(state)),live))
      .child(v_flex().flex_1().min_w(0).gap(2).child(fg(roleName(data,c.role),t.foreground,12.5,true).truncate())
        .child(fg(label,t.muted,11.5).truncate()))
      .when(Boolean(c.parent)&&!c.verified&&state!=="waiting"&&this.width>=430,x=>x.child(fg("Sementara",t.dim,11).tooltip("Hubungan induk belum terbukti")))
      .child(fg(states[state],tone(state),12).w(this.width<380?62:82).flex_none())
      .when(this.width>=330,x=>x.child(fg(elapsed(callTime(c)),t.dim,12).w(56).flex_none()));
  }

  // ---- Mission Map: the way of one card through its phases, with the agents that worked in each
  map(v,space,data,run){
    const t=theme(),groups=byCard(data,run),at=groups.find(g=>this.card===run+"/"+g.id)||groups[0];
    if(!at)return void v.child(fg("Belum ada delegasi pada sesi ini.",t.dim,12.5).p(14));
    const c=at.card,asks=c&&waits(c),lead=!asks&&at===groups[0]&&leadBusy(space,data,run),name=g=>(g.id||"Tanpa kartu")+(g.card?" · "+g.card.title:"");
    const head=row(44).px(13).child(clickable(h_flex().relative().h(28).px(9).gap(6).items_center().flex_none().rounded(6).bg(t.accent+"14").border_1().border_color(t.accent),"map-lead",
      ()=>{openLead(space,data,run);}).tooltip("Buka terminal").child(fg("◆ "+(this.width<460?short(data.team.lead):data.team.lead),t.foreground,12,true)).when(lead,x=>x.child(halo(t.working))));
    if(groups.length>1)head.child(div().flex_1().min_w(0).max_w(440).child(picker(this,"map-card",groups.map(g=>[g.id,name(g)]),at.id,id=>{this.card=run+"/"+id;},{h:28})));
    else head.child(ellipsis(name(at),t.muted,12.5));
    if(asks)head.child(clickable(h_flex().ml_auto().h(26).px(8).items_center().flex_none().rounded(5).border_1().border_color(t.blocked+"88"),"map-ask",()=>openCard(c)).child(fg("Menunggu Anda",t.blocked,12)));
    else if(c)head.child(fg(lead?short(data.team.lead)+" bekerja":stages[c.stage],lead?t.working:t.muted,12).ml_auto().flex_none());
    v.child(head);
    if(c?.route)v.child(this.route(space,data,c,at.calls,lead));
    else v.child(fg(c?"Kartu ini belum diberi ukuran, jadi belum punya fase.":"Agent ini tidak terkait kartu.",t.dim,12).px(13).pb(8))
      .child(h_flex().flex_wrap().items_start().px(13).pb(13).gap(7).children(arrange(at.calls).map(x=>this.node(space,data,x).w(168))));
  }
  node(space,data,c){
    const t=theme(),state=callState(c),live=state==="working",time=callTime(c);
    return clickable(v_flex().relative().p(8).gap(3).min_w(0).rounded(6).bg(t.surface).border_1().border_color(t.border),"node-"+callKey(c),()=>openAgent(space,data,c))
      .tooltip([roleName(data,c.role),callLabel(c,""),c.parent&&!c.verified?"Induk sementara":""].filter(Boolean).join(" · "))
      .child(h_flex().gap(6).items_center().child(pulse(dot(tone(state)),live)).child(ellipsis(roleName(data,c.role),t.foreground,12)))
      .child(fg(states[state]+(time===null?"":" · "+elapsed(time)),live?t.working:t.muted,11).truncate()).when(live,x=>x.child(halo(t.working)));
  }
  route(space,data,c,calls,lead){
    const t=theme(),now=c.route.indexOf(c.phase),over=c.stage==="done"&&!c.closed,asks=waits(c),placed=calls.map(call=>({call,...phaseAt(c,call)}));
    const stops=c.route.map((phase,i)=>{
      const own=placed.filter(x=>x.phase===phase),here=i===now&&!over,visits=c.steps.filter(s=>s.phase===phase).length;
      return {phase,own,here,visits,past:i<now||over,live:here&&lead||own.some(x=>callState(x.call)==="working"),wide:own.length>0||here,gate:c.ends[phase]};
    });
    const label=s=>{
      const color=s.here&&asks?t.blocked:s.live?t.working:t.accent;
      return h_flex().relative().h(28).px(8).gap(5).items_center().rounded(6).border_1().border_color(s.here?color:t.border).bg(s.here?color+"16":t.surface)
        .when(s.past,x=>x.child(icon("check",t.done,11))).when(!s.past&&(s.here||s.live),x=>x.child(pulse(dot(color,6),s.live)))
        .child(fg(phases[s.phase],s.here?t.foreground:s.past?t.muted:t.dim,12,s.here).truncate()).when(s.live,x=>x.child(halo(t.working)));
    };
    // A decision of the person stands between two phases.
    const gate=s=>{
      const asked=s.here&&asks&&c.proposal?.gate===s.gate,given=c.gates?.[s.gate]||s.past;
      const el=fg(s.gate,asked?t.blocked:given?t.done:t.dim,10.5,true).flex_none();
      return asked?clickable(el,"gate-"+s.gate,()=>openCard(c)).tooltip(gates[s.gate]+" Giliran Anda."):el.id("gate-"+s.gate).tooltip(gates[s.gate]+(given?" Disetujui.":""));
    };
    const agents=(s,flat)=>{
      const box=v_flex().gap(6).min_w(0);
      for(const round of [...new Set([...s.here?[s.visits]:[],...s.own.map(x=>x.round)])].sort((a,b)=>b-a)){
        const list=tree(arrange(s.own.filter(x=>x.round===round).map(x=>x.call)));
        if(s.visits>1)box.child(fg("Putaran "+round,round===s.visits?t.muted:t.dim,10.5,true));
        if(!list.length)continue;
        const part=(flat?h_flex().flex_wrap().items_start():v_flex()).gap(6).min_w(0).opacity(round<s.visits?.65:1);
        for(const {call,depth} of list)part.child(flat?this.node(space,data,call).w(150):depth?div().ml(8).pl(6).border_l(1).border_color(t.dim).child(this.node(space,data,call)):this.node(space,data,call));
        box.child(part);
      }
      return box;
    };
    // Each phase has its own column while they all fit. On a narrow panel the way is one line, and the agents follow below it, the current phase first.
    const slim=s=>phases[s.phase].length*6.5+20,need=stops.reduce((n,s)=>n+(s.wide?132:slim(s))+(s.gate?40:20),0);
    if(need<=this.width-26){
      const flow=h_flex().w_full().items_start().px(13).pb(13).gap(6);
      stops.forEach((s,i)=>{
        flow.child(s.wide?v_flex().flex_1().min_w(0).max_w(300).gap(7).child(label(s)).child(agents(s,false)):label(s).flex_none());
        if(s.gate||i<stops.length-1)flow.child(h_flex().h(28).gap(3).items_center().flex_none().when(Boolean(s.gate),x=>x.child(gate(s))).when(i<stops.length-1,x=>x.child(icon("chevron-right",t.dim,11))));
      });
      return flow;
    }
    const way=h_flex().flex_wrap().items_center().px(13).pb(10).gap_x(3).gap_y(1);
    stops.forEach((s,i)=>{
      way.child(s.here?label(s).h(23).px(7):h_flex().h(23).gap(3).items_center().when(s.past,x=>x.child(icon("check",t.done,10))).when(s.live,x=>x.child(pulse(dot(t.working,6)))).child(fg(phases[s.phase],s.past?t.muted:t.dim,11.5)))
        .when(Boolean(s.gate),x=>x.child(gate(s))).when(i<stops.length-1,x=>x.child(icon("chevron-right",t.dim,10)));
    });
    const rows=stops.filter(s=>s.wide).reverse().sort((a,b)=>b.here-a.here).map(s=>h_flex().items_start().gap(8)
      .child(fg(phases[s.phase],s.here?t.foreground:t.muted,12,s.here).w(70).pt(s.visits>1?0:7).flex_none())
      .child(s.own.length?agents(s,true).flex_1():fg(lead&&s.here?short(data.team.lead)+" bekerja":"Belum ada agent pada fase ini",lead&&s.here?t.working:t.dim,12).pt(7)));
    return v_flex().child(way).child(v_flex().px(13).pb(13).gap(10).children(rows));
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
  board(v,space,data){
    const t=theme(),busy=space?workers(space,data):{},room=this.width-20,narrow=room<4*118;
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
        const who=!ask&&c.stage!=="done"&&busy[c.id];
        stack.child(clickable(v_flex().relative().flex_none().gap(5).p(8).rounded(6).bg(t.raised).border_1().border_color(ask?t.blocked+"99":t.border)
          .opacity(["done","rejected"].includes(c.stage)?.78:1),"card-"+c.id,()=>openCard(c))
          .child(h_flex().flex_wrap().gap(4).items_center().justify_between().child(fg(c.id,t.dim,11).flex_none())
            .when(Boolean(phase),x=>x.child(fg(phase,gate?t.blocked:t.accent,10.5,true).flex_none().tooltip(gate?gates[gate]||(gate==="Merge"?"CI lulus. Tinggal menunggu Anda menekan Merge.":"Kirim ke GitHub?"):"Fase dan ukuran tugas"))))
          .child(fg(c.title,t.foreground,12.5,true))
          .child(h_flex().gap(6).items_center().child(pulse(dot(who?t.working:color==="working"?t.idle:t[color],6),Boolean(who))).child(ellipsis(who||c.owner,who?t.working:t.muted,11)))
          .when(Boolean(pull),x=>x.child(h_flex().gap(6).items_center().child(icon("git-branch",pull.color,11)).child(ellipsis(pull.text,pull.color,11))))
          .when(!["backlog","active","approval","done"].includes(c.stage)&&!(c.stage==="ready"&&c.pull),x=>x.child(fg(stages[c.stage],t.dim,10.5)))
          .when(Boolean(who),x=>x.child(halo(t.working))));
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
      const n=this.working(),sort=this.page==="activity"&&Boolean(project);
      nav.child(div().flex_1().min_w(0)).when(this.width>=(sort?520:400),x=>x.child(fg(n+" agent aktif",n?t.working:t.dim,11.5).mr(6).truncate()))
        .when(sort&&this.width>=430,x=>x.child(this.sorter()));
    }
    v.child(nav.child(reload()));
    if(!project)return v.child(fg("Panel ini membaca proyek lokal. Tambahkan proyek lewat tombol + di sidebar.",t.muted,12.5).p(14));
    if(e.error)v.child(fg(e.error,t.blocked,12).px(13).py(6));
    if(data.team.error)v.child(fg("Agent Manager: "+data.team.error,t.blocked,12).px(13).py(6));
    if(!e.stamp)return v.child(fg("Memuat…",t.dim,12.5).p(14));
    if(this.mode==="board"){this.board(v,space,data);return v;}
    const run=currentRun(space,data),body=v_flex().id("scroll-"+this.page+"-"+space.id).flex_1().min_h(0).overflow_y_scrollbar();
    if(this.page==="logs")this.logs(body,data);
    else if(!run)body.child(fg("Belum ada sesi "+short(data.team.lead)+" di proyek ini. Tekan New session pada sidebar, atau ketik atlas di terminal.",t.dim,12.5).p(14));
    else {
      if(this.page==="activity"&&this.width<430)body.child(row(36).px(13).justify_end().child(this.sorter()));
      this[this.page==="map"?"map":"activity"](body,space,data,run);
    }
    return v.child(body);
  }
}
