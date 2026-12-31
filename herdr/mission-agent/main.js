// The detail of one specialist call. One tab per project; the sidebar, activity list and map point it at a call.
import { View, div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { checking, props, shared, spaces, theme } from "herdr";
import { alert, button, callKey, callLabel, callState, callTime, cardOf, clickable, clock, context, elapsed, ellipsis, engineName, entry, fg, follow, icon, localPath,
  openAgent, openCard, openFile, openLead, openManager, roleName, row, short, states, tone } from "./ui.js";

export default class AgentDetail extends View {
  init(_,cx){
    if(checking())return;
    follow(this,cx,()=>[localPath(this.space())],()=>callState(this.call()||{})==="working");
  }
  space(){return spaces().find(s=>s.id===props()?.space)||context();}
  call(){
    const space=this.space(),pick=space&&shared("mission.agent."+space.id);
    return pick?entry(localPath(space)).data.activity.find(c=>callKey(c)===pick.key):null;
  }
  render(){
    const t=theme(),space=this.space(),project=localPath(space),data=entry(project).data,c=checking()?null:this.call();
    const page=v_flex().id("agent-detail").size_full().min_h(0).bg(t.background).text_color(t.foreground);
    if(!c)return page.p(24).child(fg(entry(project).stamp?"Pilih agent pada sidebar atau Mission Map.":"Memuat aktivitas…",t.dim,13));
    const state=callState(c),card=cardOf(data,c),lead=short(data.team.lead)+" · Orchestrator";
    const parent=c.parent&&c.parent!=="lead"?data.activity.find(a=>a.run===c.run&&a.agent===c.parent):null;
    const body=v_flex().id("agent-scroll").flex_1().min_h(0).overflow_y_scrollbar().p(24).gap(13);
    body.child(fg(roleName(data,c.role),t.foreground,19,true)).child(fg(callLabel(c,"Judul delegasi tidak terekam."),t.muted,13));
    body.child(h_flex().flex_wrap().gap(9).pb(6)
      .child(button("detail-lead","Buka terminal orchestrator",()=>{if(!openLead(space,data,c.run))alert("Terminal sesi ini sudah ditutup. Riwayatnya tetap tersedia di sidebar.");},{kind:"primary",glyph:"terminal"}))
      .child(button("detail-role","Edit profil role",()=>openManager(space,c.role),{glyph:"settings"})));
    const field=(name,value,extra)=>row(35).border_b(1).border_color(t.border).child(fg(name,t.muted,12,true).w(150).flex_none()).child(value)
      .when(Boolean(extra),x=>x.child(extra));
    const proof=c.verified?fg("Terverifikasi",t.done,11.5):fg("Sementara",t.blocked,11.5).tooltip("Claude belum mengembalikan ID yang membuktikan induk ini.");
    body.child(field("Delegasi dari",parent?clickable(ellipsis(roleName(data,parent.role),t.foreground,12.5),"detail-parent",()=>openAgent(space,data,parent))
      :ellipsis(c.parent==="lead"?lead:"Induk tidak terekam",t.foreground,12.5),c.parent?proof:null));
    body.child(field("Status",fg(states[state],tone(state),12.5)));
    body.child(field("Durasi",ellipsis(elapsed(callTime(c)),t.foreground,12.5)));
    const task=ellipsis(card?[card.id,card.title].filter(Boolean).join(" · "):"Tidak terkait kartu",card?t.foreground:t.dim,12.5);
    body.child(field("Tugas",card?.rev?clickable(task,"detail-card",()=>openCard(card)).tooltip("Buka kartu"):task));
    body.child(field("Role",ellipsis(c.role,t.foreground,12.5)));
    body.child(field("Agent code",ellipsis(engineName(data,c.role),t.foreground,12.5)));
    for(const child of data.activity.filter(a=>a.run===c.run&&c.agent&&a.parent===c.agent))
      body.child(field("Mendelegasikan ke",clickable(ellipsis(roleName(data,child.role),t.foreground,12.5),"child-"+callKey(child),()=>openAgent(space,data,child)),fg(states[callState(child)],tone(callState(child)),11.5)));
    body.child(fg("Aktivitas tools",t.foreground,13,true).pt(10));
    if(!c.tools?.length)body.child(fg("Belum ada aktivitas tool yang terekam.",t.dim,12.5));
    for(const [i,e] of (c.tools||[]).entries()){
      const mark=[states[e.state]||"Aktif",tone(e.state)];
      const line=row(37).px(11).rounded(6).bg(t.surface).child(fg(e.tool,t.foreground,12.5,true).w(88).flex_none())
        .child(ellipsis(e.path||"Tanpa path berkas",e.path?t.muted:t.dim,12.5)).child(fg(mark[0],mark[1],11.5))
        .child(fg(clock(e.at,false),t.dim,11));
      body.child(e.path?clickable(line,"tool-"+i,()=>openFile(space,project,e.path)).tooltip("Buka di editor").child(icon("square-pen",t.dim,13)):line);
    }
    return page.child(body);
  }
}
