// The header above a pane: which session or terminal this is, where it runs, and how many specialists are at work.
import { View, div, svg, image } from "gpui-kit";
import { h_flex } from "gpui-base";
import { checking, panes, props, run, shared, spaces, terminals, theme } from "herdr";
import { button, callKey, callState, cardOf, clickable, dialog, dot, ellipsis, entry, fg, follow, icon, localPath, openManager, projects, short, states, tabsOf, tone } from "./ui.js";

/** A program started by its full path is named by its file. */
const plain=name=>/^[A-Za-z]:\\|^\\\\|^\//.test(name||"")?name.split(/[\\/]/).pop().replace(/\.exe$/i,""):name;
/** Files with changes that are not on disk, as their editors list them. All mods share one VM. */
const unsaved=globalThis[Symbol.for("mission.unsaved")]??=new Map();

export default class PaneHeader extends View {
  init(_,cx){
    this.hovered=false;this.sure=false;
    if(!checking())follow(this,cx,()=>[localPath(this.at()?.space)]);
  }
  at(){
    const pane=panes().find(p=>p.pane===props()?.pane),space=pane&&spaces().find(s=>s.tabs.some(t=>t.id===pane.tab));
    return pane&&space?{pane,space}:null;
  }
  act(pane,id,glyph,label,fn){
    return clickable(div().p(4).rounded(4),id+pane.pane,cx=>{cx.stop_propagation();fn();}).tooltip(label).child(svg("mods/pane/"+glyph+".svg").size(14).text_color(theme().dim));
  }
  /** Enlarge and close stay in view on a page or a file beside other panes: nothing else on screen puts it away. */
  tools(t,pane){
    // A file the Explorer did not name could be any of the unsaved ones, so ask then too.
    const files=[...unsaved.values()],risky=pane.mod==="mission-editor"&&(pane.name?files.includes(pane.name):files.length>0);
    const close=()=>{if(risky&&!this.sure)this.sure=true;else run("pane.close",{pane:pane.pane});};
    return h_flex().flex_none().gap(4).items_center().when(risky&&this.sure,x=>x.child(fg("Tekan × lagi untuk membuang",t.blocked,12)))
      .when(pane.zoomed,x=>x.child(fg("Diperbesar",t.accent,11.5)))
      .child(this.act(pane,"z",pane.zoomed?"unzoom":"zoom",pane.zoomed?"Kembalikan":"Perbesar",()=>run("pane.zoom",{pane:pane.pane}))).child(this.act(pane,"x","close","Tutup",close));
  }
  /** Mission's own tabs carry their title and main action here, so they need no second bar. */
  page(t,pane,space,data){
    const beside=panes().filter(p=>p.tab===pane.tab),split=beside.length>1;
    const bar=h_flex().id("pane-head-"+pane.pane).size_full().px(20).gap(10).items_center().bg(t.background).border_b(1).border_color(t.border)
      .on_hover((h,cx)=>{if(!h&&this.sure){this.sure=false;cx.notify();}});
    const end=()=>split?bar.child(this.tools(t,pane)):bar;
    const title=(glyph,text)=>bar.child(icon(glyph,t.foreground,14)).child(fg(text,t.foreground,13.5,true).flex_none());
    if(pane.mod==="mission-manager"){
      title("settings","Agent Manager").child(ellipsis("Profil lokal · "+data.team.count+" roles",t.muted,12))
        .child(button("role-new","New Agent",()=>openManager(space,null,true),{glyph:"plus",h:30}));
      return end();
    }
    if(pane.mod==="mission-agent"){
      const key=shared("mission.agent."+space.id)?.key,call=data.activity.find(c=>callKey(c)===key),id=call&&cardOf(data,call)?.id,state=call&&callState(call);
      title("monitor","Agent Detail").child(ellipsis(space.name+(id?" / "+id:""),t.muted,12));
      if(call)bar.child(dot(tone(state))).child(fg(states[state],tone(state),12));
      return end();
    }
    if(pane.mod==="mission-editor"&&pane.name){
      const root=localPath(space).replace(/\\/g,"/")+"/",at=pane.name.toLowerCase().startsWith(root.toLowerCase())?pane.name.slice(root.length):pane.name,cut=at.lastIndexOf("/");
      title("file-text",at.slice(cut+1)).when([...unsaved.values()].includes(pane.name),x=>x.child(dot(t.blocked)));
      bar.child(ellipsis(at.slice(0,Math.max(0,cut)),t.muted,12));
      return end();
    }
    // The tab is named after its first pane only.
    const own=beside[0]?.pane===pane.pane,tab=own?space.tabs.find(x=>x.id===pane.tab)?.name||pane.title:pane.mod==="mission-editor"?"Berkas":pane.name||pane.title;
    title("file-text",tab).child(ellipsis(space.name,t.muted,12));
    return end();
  }
  render(){
    const at=this.at(),t=theme();
    if(!at)return div();
    const {pane,space}=at,data=entry(localPath(space)).data;
    if(pane.mod)return this.page(t,pane,space,data);
    const session=tabsOf(space,data).find(x=>x.tab.id===pane.tab)?.session;
    const mine=session&&pane.terminal===session.terminal;
    const calls=mine?data.activity.filter(c=>c.run===session.run&&callState(c)==="working").length:0;
    const title=mine?short(data.team.lead)+" · Orchestrator":pane.name||((pane.program?.agent||pane.program?.shell)&&plain(pane.program.name))||(pane.title!==pane.terminal&&plain(pane.title))||plain(pane.program?.name)||"Terminal";
    const p=pane.program;
    // Claude typed by hand has no team, guard or Board, yet it looks the same. One that an agent started is the agent's own.
    const alone=!mine&&p?.key==="claude"&&Boolean(entry(localPath(space)).raw)&&projects().some(s=>s.id===space.id)&&!terminals().some(x=>x.address===pane.terminal&&x.parent);
    const pic=mine?fg("◆",t.accent,12):p?.icon?(p.tint?svg(p.icon).size(14).flex_none().text_color(t.muted):image(p.icon).size(14).flex_none()):null;
    const act=(id,glyph,label,cmd,args={})=>this.act(pane,id,glyph,label,()=>run(cmd,{pane:pane.pane,...args}));
    // Closing the pane beside this one puts this × under the pointer, so a second click must not end a session.
    const close=()=>p?.shell?run("pane.close",{pane:pane.pane}):dialog("end",{space:space.id,pane:pane.pane,name:title},440,190);
    return h_flex().id("pane-head-"+pane.pane).size_full().px(20).gap(9).items_center().bg(t.background).border_b(1).border_color(t.border)
      .on_hover((h,cx)=>{this.hovered=h;cx.notify();}).on_click(()=>run("pane.focus",{pane:pane.pane}))
      .when(Boolean(pic),x=>x.child(pic)).child(fg(title,pane.focused?t.foreground:t.muted,13,true).flex_none().max_w(280).truncate())
      .child(ellipsis((pane.cwd||"").replace(/\\/g,"/"),t.muted,12))
      .when(alone,x=>x.child(fg("Claude biasa, bukan "+short(data.team.lead),t.blocked,12).flex_none())
        .child(button("open-lead","Buka "+short(data.team.lead),()=>dialog("session",{space:space.id},440,214),{h:27})))
      .when(pane.zoomed,x=>x.child(fg("Diperbesar",t.accent,11.5)))
      .when(calls>0,x=>x.child(dot(t.working)).child(fg(calls+" agent aktif",t.working,12)))
      .when(!calls&&pane.status==="working",x=>x.child(dot(t.working)).child(fg("Aktif",t.working,12)))
      .when(pane.status==="blocked",x=>x.child(dot(t.blocked)).child(fg("Menunggu Anda",t.blocked,12)))
      .when(this.hovered,x=>x.child(act("r","split-right","Bagi ke kanan","pane.split",{direction:"right"})).child(act("d","split-down","Bagi ke bawah","pane.split",{direction:"down"}))
        .child(act("z",pane.zoomed?"unzoom":"zoom","Perbesar","pane.zoom")).child(this.act(pane,"x","close","Tutup pane",close)));
  }
}
