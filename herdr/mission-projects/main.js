// The sidebar: brand row, Agent Manager, and the project > session > specialist tree. Also the status bar and the page shown without a project.
import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { checking, keys, layout, openOverlay, pickFolder, props, run, setShared, shared, spaces, theme, window } from "herdr";
import { expanded, findNode, toggleSidebar } from "./sidebar.js";
import { alert, branchOf, brief, button, callKey, callState, callsOf, canonical, clickable, clock, context, currentRun, dialog, dot, ellipsis, entry, fg, follow, helpers,
  icon, localPath, openAgent, openLead, openManager, openMod, pickRun, projects, roleName, row, sessionName, short, show, states, stop, tabsOf, tone, tree } from "./ui.js";

const TILES=["#784354","#3b536e","#805044","#486156","#72622e","#524976"];
const initials=name=>{
  const words=(name==="~"?"Home":name).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  return (words.length>1?words[0][0]+words[1][0]:(words[0]||"?").slice(0,2)).toUpperCase();
};
const ACTIVE=space=>({working:"working",blocked:"blocked"})[space.status];

export default class Projects extends View {
  init(_,cx){
    this.part=props()?.part||"tree";
    this.width=258;
    if(checking()||this.part==="top"||this.part==="empty")return;
    const watched=()=>this.part==="status"?[localPath(context())]:projects().filter(s=>s.active||this.open(s)).map(localPath);
    follow(this,cx,watched);
  }
  open(space){
    const saved=shared("mission.open")?.[space.id];
    return saved??space.active;
  }
  setOpen(key,id,value){setShared(key,{...shared(key),[id]:value});}

  // ---- Rows
  line(id,fn,{on=false,h=31,indent=0}={}){
    const t=theme();
    return clickable(row(h).pl(8+indent).pr(7).rounded(5).when(on,x=>x.bg(t.selected)),id,fn);
  }
  chevron(id,open,fn){
    const t=theme();
    return div().id(id).size(20).flex_none().flex().items_center().justify_center().rounded(4).cursor_pointer()
      .hover(s=>s.bg(t.raised)).accessibility_label(open?"Ciutkan":"Buka").on_mouse_down("left",stop)
      .on_click((_e,cx)=>{cx.stop_propagation();fn();cx.notify();}).child(icon(open?"chevron-down":"chevron-right",t.dim,13));
  }

  addProject(cx){
    cx.spawn(async()=>{
      try {
        const folder=await pickFolder({prompt:"Buka proyek lokal"});
        if(!folder)return;
        setShared("mission.projects",{...shared("mission.projects"),[canonical(folder)]:true});
        const match=spaces().find(s=>!s.machine&&canonical(localPath(s))===canonical(folder));
        if(match)run("space.select",{id:match.id});
        else run("space.new",{machine:"",folder,name:folder.split(/[\\/]/).filter(Boolean).pop(),tab:"Terminal"});
      } catch {alert("Tidak dapat membuka folder proyek.");}
    });
  }

  specialists(out,space,data,calls,selected,base){
    const t=theme();
    for(const {call,depth} of tree(calls)){
      const state=callState(call),key=callKey(call);
      const mark=state==="done"?"✓":state==="working"?"Aktif":state==="waiting"?"···":state==="closed"?"!":"?";
      out.push(this.line("role-"+space.id+"-"+key,()=>openAgent(space,data,call),{h:29,indent:base+Math.min(depth,2)*18,on:key===selected})
        .tooltip([call.label,states[state],call.parent&&!call.verified?"Induk sementara":""].filter(Boolean).join(" · "))
        .child(dot(tone(state))).child(ellipsis(roleName(data,call.role),t.muted,12.5)).child(fg(mark,state==="working"?t.muted:tone(state),10.5)));
    }
  }

  project(out,space,index){
    const t=theme(),open=this.open(space),path=localPath(space),data=entry(path).data;
    const live=ACTIVE(space)||(data.activity.some(c=>callState(c)==="working")?"working":null);
    out.push(this.line("project-"+space.id,()=>{
      // The project being left stays open, as the person had it.
      const from=context();
      setShared("mission.open",{...(from?{[from.id]:true}:{}),...shared("mission.open"),[space.id]:true});
      run("space.select",{id:space.id});
    },{on:space.active,h:39})
      .tooltip(space.folder||space.name)
      .on_mouse_down("right",()=>openOverlay({mod:"sheet-side",kind:"popup",width:216,height:260,props:{menu:"space",space:space.id}}))
      .child(h_flex().size(23).flex_none().rounded(5).items_center().justify_center().bg(TILES[index%TILES.length])
        .text_size(10).font_semibold().text_color("#f3e9ee").child(initials(space.name)))
      .child(ellipsis(space.name==="~"?"Home":space.name,t.foreground,13.5,true))
      .when(Boolean(live),x=>x.child(dot(t[live])))
      .child(this.chevron("fold-"+space.id,open,()=>this.setOpen("mission.open",space.id,!open))));
    if(!open)return;
    const items=[];
    const branch=branchOf(space);
    if(branch)items.push(row(28).px(8).child(icon("git-branch",t.dim,13)).child(fg(branch,t.muted,12).min_w(0).truncate())
      .when(/^(main|master)$/.test(branch),x=>x.child(fg("primary",t.muted,10).px(6).py(1).rounded(4).border_1().border_color(t.border))));
    const tabs=tabsOf(space,data),current=currentRun(space,data);
    const detail=space.active&&tabs.find(x=>x.tab.active)?.mod==="mission-agent"?shared("mission.agent."+space.id)?.key:null;
    for(const x of tabs.filter(x=>!x.agent&&!x.mod))
      items.push(this.line("terminal-"+x.tab.id,()=>show(space,x.tab.id),{on:space.active&&x.tab.active})
        .child(icon("terminal",t.dim,13)).child(ellipsis(x.tab.name,t.muted,12.5)));
    const shown=new Set();
    for(const x of tabs.filter(x=>x.agent)){
      const id=x.session?.run,main=Boolean(id)&&id===current,calls=id?callsOf(data,id):[];
      if(id)shown.add(id);
      const folded=Boolean(shared("mission.folded")?.[x.tab.id]),on=space.active&&x.tab.active;
      const extra=helpers(x.session);
      const name=main?short(data.team.lead)+" · Orchestrator":x.session?sessionName(x.session,x.tab,data):x.tab.name;
      const state=calls.some(c=>callState(c)==="working")?"working":x.tab.status||"idle";
      items.push(this.line("session-"+x.tab.id,()=>{if(id)setShared("mission.run."+space.id,null);show(space,x.tab.id);},{on})
        .when(on,l=>l.border_l(2).border_color(t.accent)).tooltip(x.tab.name)
        .child(fg("◆",x.session?t.accent:t.dim,11)).child(ellipsis(name,on?t.foreground:t.muted,13,on))
        .child(dot(state==="idle"?t.idle:tone(state)))
        .when(calls.length+extra.length>0,l=>l.child(this.chevron("fold-"+x.tab.id,!folded,()=>this.setOpen("mission.folded",x.tab.id,!folded)))));
      if(main){
        const b=brief(data,id);
        items.push(row(24).pl(29).pr(8).child(ellipsis((b.id?b.id+" · ":"")+b.title,t.muted,11.5).tooltip(b.title)));
      }
      if(folded||!calls.length&&!extra.length)continue;
      const kids=[];
      this.specialists(kids,space,data,calls,detail,4);
      for(const h of extra)kids.push(this.line("helper-"+h.address,()=>run("agent.focus",{terminal:h.address}),{h:29,indent:4})
        .tooltip("Terminal mandiri").child(icon("terminal",t.dim,12)).child(ellipsis(h.name||h.program?.name||h.address,t.muted,12.5))
        .child(dot(tone(h.status))));
      items.push(v_flex().ml(17).border_l(1).border_color(t.border).children(kids));
    }
    // Runs whose terminal is gone, or that started before sessions were recorded.
    const past=[...new Set(data.activity.map(c=>c.run))].filter(r=>!shown.has(r));
    if(past.length){
      const seen=Boolean(shared("mission.past")?.[space.id]);
      items.push(this.line("past-"+space.id,()=>this.setOpen("mission.past",space.id,!seen),{h:29})
        .child(icon("clock",t.dim,13)).child(ellipsis("Riwayat sesi",t.dim,12)).child(fg(past.length,t.dim,11))
        .child(icon(seen?"chevron-down":"chevron-right",t.dim,13)));
      if(seen)for(const id of past.slice(0,8)){
        const b=brief(data,id),s=data.sessions.find(s=>s.run===id),calls=callsOf(data,id);
        items.push(this.line("run-"+id,()=>{pickRun(space,id);if(!space.active)run("space.select",{id:space.id});},{h:29,indent:14,on:id===current})
          .tooltip(calls.length+" panggilan · "+clock(calls[0].started))
          .child(fg("◇",t.dim,11)).child(ellipsis(s?.name||(b.id?b.id+" · ":"")+b.title,t.muted,12)));
        if(id===current){
          const kids=[];
          this.specialists(kids,space,data,calls,detail,4);
          items.push(v_flex().ml(31).border_l(1).border_color(t.border).children(kids));
        }
      }
    }
    if(path&&space.folder)items.push(this.line("new-session-"+space.id,()=>dialog("session",{space:space.id},440,214),{h:30})
      .child(icon("plus",t.muted,13)).child(fg("New session",t.muted,12.5)));
    out.push(v_flex().ml(19).pl(5).mb(6).border_l(1).border_color(t.border).children(items));
  }

  // ---- Parts
  top(){
    const t=theme(),narrow=this.width<160,w=window(),mac=w?.platform==="macos";
    const toggle=clickable(div().size(26).flex_none().flex().items_center().justify_center().rounded(6),"sidebar-toggle",toggleSidebar)
      .tooltip(narrow?"Buka sidebar":"Ciutkan sidebar").on_mouse_down("left",stop).child(icon("sidebar",t.dim,15));
    const v=h_flex().id("brand").size_full().items_center().on_size_change((s,cx)=>{if(this.width!==s.width){this.width=s.width;cx.notify();}});
    if(narrow)return v.justify_center().child(toggle);
    const bound=keys().find(k=>k.section==="global"&&k.action==="app.palette")?.keys?.split(/\s+/)[0];
    return v.pl(mac&&!w?.fullscreen?84:13).pr(6).gap(8)
      .child(svg("mods/mission-projects/brand.svg").w(20).h(14).flex_none().text_color(t.accent))
      .child(fg("Armada",t.foreground,14,true)).child(ellipsis("di Herdr",t.muted,11.5))
      .child(clickable(row(24).px(6).gap(5).rounded(5),"palette",()=>run("app.palette")).tooltip("Cari atau jalankan perintah"+(bound?" · "+bound:""))
        .on_mouse_down("left",stop).child(icon("search",t.dim,14)))
      .child(toggle);
  }
  status(){
    const t=theme(),space=context(),data=entry(localPath(space)).data;
    const run_=currentRun(space,data),session=data.sessions.find(s=>s.run===run_);
    const item=(glyph,text,color=t.muted)=>h_flex().gap(6).items_center().min_w(0).child(glyph).child(fg(text,color,11).truncate());
    return h_flex().id("status-bar").size_full().px(13).gap(16).items_center().border_t(1).border_color(t.border)
      .child(item(dot(t.done,6),space?.machine?space.machine:"Local workspace"))
      .when(Boolean(branchOf(space)),x=>x.child(item(icon("git-branch",t.dim,12),branchOf(space))))
      .child(fg("Armada",t.muted,11)).child(div().flex_1())
      .when(Boolean(session?.version),x=>x.child(fg("Katalog sesi "+session.version,t.dim,11).tooltip("Versi profil agent ketika sesi dimulai")))
      .when(Boolean(data.team.version),x=>x.child(fg("Katalog berikutnya "+data.team.version,t.dim,11)));
  }
  tree(){
    const t=theme(),narrow=this.width<160,space=context(),data=entry(localPath(space)).data;
    const v=v_flex().id("projects").size_full().min_h(0).overflow_hidden().px(narrow?3:9).pt(12).gap(6).text_color(t.foreground)
      .on_size_change((s,cx)=>{if(this.width!==s.width){this.width=s.width;cx.notify();}});
    const managing=Boolean(space)&&tabsOf(space,data).some(x=>x.tab.active&&x.mod==="mission-manager");
    const manager=clickable((narrow?h_flex().size(36).justify_center():h_flex().h(57).px(12).gap(10)).flex_none().items_center().rounded(7).border_1()
      .border_color(managing?t.accent:t.accent+"44").bg(t.accent+(managing?"24":"14")),"agent-manager",
      ()=>space?openManager(space):alert("Buka proyek dahulu lewat tombol +.")).tooltip("Agent Manager");
    if(narrow)manager.child(icon("settings",t.accent,16));
    else manager.child(v_flex().flex_1().min_w(0).gap(3)
      .child(h_flex().gap(8).items_center().child(icon("settings",t.accent,14)).child(fg("Agent Manager",t.accent,13.5,true)))
      .child(fg(data.team.count?data.team.count+" profil tim":data.team.error?"Periksa konfigurasi":"Profil tim",t.muted,11.5)))
      .child(fg("↗",t.dim,13));
    v.child(manager);
    const add=clickable(div().size(24).flex_none().flex().items_center().justify_center().rounded(5).border_1().border_color(t.input),
      "add-project",cx=>this.addProject(cx)).tooltip("Add project").child(icon("plus",t.foreground,13));
    v.child(narrow?h_flex().justify_center().child(add):row(34).pl(7).pr(3).child(ellipsis("PROJECTS",t.muted,11,true)).child(add));
    const list=v_flex().id("project-list").flex_1().min_h(0).overflow_y_scrollbar().gap(2).pb(8),rows=[];
    for(const [i,s] of projects().entries()){
      if(narrow)rows.push(clickable(h_flex().h(34).justify_center().items_center().rounded(5).when(s.active,x=>x.bg(t.selected)),
        "project-"+s.id,()=>run("space.select",{id:s.id})).tooltip(s.name)
        .child(h_flex().size(23).rounded(5).items_center().justify_center().bg(TILES[i%TILES.length]).text_size(10).font_semibold().child(initials(s.name))));
      else this.project(rows,s,i);
    }
    if(!rows.length&&!narrow)rows.push(fg("Belum ada proyek. Tekan + untuk memilih root folder.",t.dim,12).p(8));
    return v.child(list.children(rows));
  }
  empty(){
    const t=theme(),some=projects().length>0,others=spaces().length-projects().length;
    return v_flex().id("no-project").size_full().items_center().justify_center().gap(12).p(24).bg(t.background)
      .child(fg(some?"Pilih proyek":"Belum ada proyek",t.foreground,17,true))
      .child(fg(some?"Klik proyek di sidebar atau tambahkan yang baru.":"Pilih folder root untuk mulai. Hanya proyek yang Anda tambahkan yang tampil di sini.",t.muted,13).text_center())
      .child(button("add-first","Add project",cx=>this.addProject(cx),{kind:"primary",glyph:"plus",h:32}))
      .when(others>0,x=>x.child(fg(others+" ruang Herdr lain tetap berjalan di latar. Pilih foldernya untuk memakainya lagi.",t.dim,12).text_center()));
  }
  render(){return this.part==="empty"?this.empty():this.part==="top"?this.top():this.part==="status"?this.status():this.tree();}
}
