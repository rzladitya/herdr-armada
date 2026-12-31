// Agent Manager: edits the profiles that the next Mission session will load. profiles.py owns every rule;
// this view only collects the form, keeps a local draft, and shows what the service answered.
import { View, div } from "gpui-kit";
import { h_flex, v_flex, InputState, Textarea, TextareaState } from "gpui-base";
import { checking, props, setShared, settings, shared, spaces, theme } from "herdr";
import { button, check, clickable, context, dialog, dot, ellipsis, entry, fg, follow, icon, input, localPath, picker, profiles, row } from "./ui.js";

const TOOLS=["Read","Glob","Grep","Write","Edit","Bash","PowerShell","WebSearch","WebFetch","Agent","TaskStop","SendMessage"];
const TYPE="…"; // the last model choice: type an ID instead of picking one
const WRITES=[["project","Berkas proyek"],["docs","Hanya docs/mission"]];
const KEYS=["id","name","role","engine","model","tools","writes","delegates","max_turns","enabled","prompt"];
const pickKeys=p=>Object.fromEntries(KEYS.map(k=>[k,p[k]]));
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const slug=s=>s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g,"-").replace(/^[^a-z]+|-+$/g,"").slice(0,36).replace(/-$/,"");

export default class AgentManager extends View {
  init(_,cx){
    this.width=1050;this.height=600;this.list=null;this.form=null;this.errors=[];this.message=null;this.busy=false;this.menu=null;this.asked=0;
    if(checking())return;
    this.search=InputState.new({placeholder:"Cari nama atau role..."});
    this.search.on("change",(_e,cx)=>cx.notify());
    follow(this,cx,()=>[this.project()]);
    cx.timer.every(500,cx=>this.tick(cx));
  }
  space(){return spaces().find(s=>s.id===props()?.space)||context();}
  project(){return localPath(this.space());}

  // ---- Data
  tick(cx){
    const e=entry(this.project()),pick=shared("mission.manager");
    if(!this.busy&&e.stamp&&(this.list===null||e.data.team.version!==this.version)){
      this.version=e.data.team.version;
      this.work(cx,async()=>{this.receive(await profiles(this.project(),"list"));});
    } else if(this.list&&pick?.at>this.asked){
      this.asked=pick.at;
      // Answered once. Without this, opening the tab again would start another new agent.
      if(pick.create){setShared("mission.manager",{role:null,at:pick.at});this.create(cx);}
      else if(pick.role&&this.form?.key!==pick.role){this.keepDraft(cx);this.open(pick.role);}
      cx.notify();
    } else if(this.form&&!this.busy&&Date.now()-(this.edited||0)>900)this.keepDraft(cx);
  }
  work(cx,fn){
    if(this.busy)return;
    this.busy=true;
    cx.spawn(async cx=>{
      try {await fn();}
      catch(e){this.errors=e.errors||[];this.message={text:e.message||"Layanan profil gagal.",bad:true};}
      this.busy=false;cx.notify();
    });
  }
  receive(list){
    this.list=list;this.version=list.version;
    // Unsaved typing survives a change made elsewhere. Saving it then reports the conflict.
    if(this.form&&this.dirty())return;
    const note=this.message;
    this.open(this.form?.key||shared("mission.manager")?.role||"lead");
    this.message=note;
  }
  profile(id){return this.list?.profiles.find(p=>p.id===id);}

  // ---- Form
  release(){for(const k of ["name","role","model","turns","prompt","id"])this.form?.fields[k]?.release();}
  open(key,scope){
    const draft=this.list.drafts.find(d=>d.id===key&&(!scope||d.scope===scope)),p=this.profile(key);
    if(!p&&!draft)return key==="lead"?null:this.open("lead");
    scope=draft?.scope||scope||(p.source==="project"?"project":"global");
    const base=p?pickKeys(scope==="global"&&p.global?p.global:p):null;
    const {rev,...kept}=draft?.data||{};
    this.fill({key,scope,create:!p,base,rev:draft?rev??"":p.revs[scope],values:draft?kept:base,stored:Boolean(draft)});
    this.errors=[];this.message=null;
  }
  fill({key,scope,create,base,rev,values,stored}){
    this.release();
    const text=(name,value)=>{
      const s=(name==="prompt"?TextareaState:InputState).new({value:String(value??"")});
      s.on("change",(_e,cx)=>{this.edited=Date.now();if(name==="name"&&this.form.create&&!this.form.idTouched)this.form.fields.id.set_value(slug(s.value()));cx.notify();});
      return s;
    };
    const fields={name:text("name",values.name),role:text("role",values.role),model:text("model",values.model),turns:text("turns",values.max_turns),prompt:text("prompt",values.prompt)};
    this.form={key,scope,create,base,rev,stored,fields,id:values.id,engine:values.engine||"claude",model:values.model,typing:false,tools:[...values.tools],delegates:[...values.delegates],writes:values.writes||base?.writes||"docs",enabled:values.enabled};
    if(create){
      fields.id=InputState.new({value:values.id});
      fields.id.on("focus",()=>{this.form.idTouched=true;});
      fields.id.on("change",(_e,cx)=>{this.edited=Date.now();cx.notify();});
    }
    this.sent=stored?JSON.stringify(this.values()):null;
  }
  values(){
    const f=this.form,turns=f.fields.turns.value().trim();
    return {id:f.create?f.fields.id.value().trim():f.id,name:f.fields.name.value().trim(),role:f.fields.role.value().trim(),engine:f.engine,model:f.typing?f.fields.model.value().trim():f.model,
      tools:TOOLS.filter(t=>f.tools.includes(t)),writes:f.writes,delegates:[...f.delegates],max_turns:turns===""?null:/^\d+$/.test(turns)?Number(turns):turns,
      enabled:f.enabled,prompt:f.fields.prompt.value().trim()};
  }
  dirty(){
    if(!this.form)return false;
    if(this.form.create)return true;
    const a=this.values(),b=this.form.base;
    return KEYS.some(k=>k==="tools"?!same([...a.tools].sort(),[...b.tools].sort()):!same(a[k],b[k]));
  }
  /** Mirrors unsaved edits into the drafts table, so closing the tab loses nothing. */
  keepDraft(cx){
    const f=this.form;
    if(!f)return;
    const body=this.values(),raw=JSON.stringify(body),dirty=this.dirty();
    if(dirty?raw===this.sent:!f.stored)return;
    this.sent=dirty?raw:null;f.stored=dirty;
    cx.spawn(async cx=>{
      try {
        const list=await profiles(this.project(),dirty?"draft":"discard",{id:f.key,scope:f.scope,...(dirty?{profile:{...body,rev:f.rev}}:{})});
        this.list=list;
      } catch(e){this.message={text:"Draft tidak tersimpan. "+(e.message||""),bad:true};}
      cx.notify();
    });
  }
  touch(){this.edited=Date.now();this.message=null;}

  // ---- Actions
  send(cx,cmd){
    const f=this.form,body=this.values(),before=this.list.version;
    this.errors=[];this.message=null;
    this.work(cx,async()=>{
      const out=await profiles(this.project(),cmd,{id:body.id,scope:f.scope,expected:f.rev,profile:body,create:f.create,draft:f.key});
      if(cmd==="validate"){this.message={text:"Konfigurasi valid."};return;}
      this.list=out;this.version=out.version;this.form.create=false;
      this.open(body.id);
      this.message={text:"Tersimpan. "+before+" menjadi "+out.version+", berlaku untuk sesi berikutnya."};
    });
  }
  reset(cx){
    const f=this.form;
    if(f.create)return this.discard(cx);
    const p=this.profile(f.key);
    this.work(cx,async()=>{
      if(f.stored)this.list=await profiles(this.project(),"discard",{id:f.key,scope:f.scope});
      // A role made here has no layer under it: Reset goes back to its saved version, never removes it.
      const under=f.scope==="project"?Boolean(p.global):p.builtin,layered=under&&Boolean(p.revs[f.scope]);
      if(layered){
        const out=await profiles(this.project(),"reset",{id:f.key,scope:f.scope,expected:p.revs[f.scope]});
        this.list=out;this.version=out.version;
      }
      f.stored=false;this.open(f.key);
      this.message={text:layered?(f.scope==="project"?"Override proyek dilepas. Profil mengikuti lapisan global.":"Profil kembali ke default bawaan."):under?"Draft dibuang. Profil sudah memakai pengaturan dasar.":"Draft dibuang. Profil kembali ke versi tersimpan."};
    });
  }
  discard(cx){
    const f=this.form;
    this.work(cx,async()=>{
      this.list=await profiles(this.project(),"discard",{id:f.key,scope:f.scope});
      f.stored=false;f.create=false;this.open(this.profile(f.key)?f.key:"lead");
    });
  }
  create(cx,from){
    this.keepDraft(cx);
    const taken=id=>this.list.profiles.some(p=>p.id===id)||this.list.deleted.some(p=>p.id===id)||this.list.drafts.some(d=>d.data.id===id);
    const unique=id=>{let n=2,out=id;while(taken(out))out=id+"-"+n++;return out;};
    const values=from?{...from,id:unique(from.id==="lead"?"lead-copy":from.id),name:from.name+" Copy",delegates:from.id==="lead"?[]:from.delegates,
        tools:from.id==="lead"?from.tools.filter(t=>t!=="Agent"):from.tools,max_turns:from.max_turns??20}
      :{id:unique("specialist"),name:"New Specialist",role:"Jelaskan tanggung jawab agent ini.",engine:"claude",model:"inherit",tools:["Read","Glob","Grep","Write","Edit"],writes:"docs",delegates:[],max_turns:16,enabled:true,
        prompt:"Kamu bagian dari tim yang dipimpin {{nama}}, Mission Lead. Kerjakan hanya ruang lingkup yang diberikan, sertakan bukti, dan laporkan hasil serta risiko secara singkat.\n\n{{standar}}"};
    this.fill({key:"new-"+Date.now().toString(36),scope:"global",create:true,base:null,rev:"",values,stored:false});
    this.errors=[];this.message={text:"Draft baru. Tekan Simpan untuk memasukkannya ke katalog."};this.edited=Date.now();this.form.fields.name.focus();
  }
  setScope(scope){
    const f=this.form,p=this.profile(f.key);
    if(f.create){f.scope=scope;return this.touch();}
    if(scope==="global"&&!p.global)return void (this.message={text:"Role ini hanya ada pada proyek ini.",bad:true});
    if(!this.dirty())return this.open(f.key,scope);
    f.scope=scope;f.rev=p.revs[scope];f.base=pickKeys(scope==="global"?p.global:p);this.sent=null;this.touch();
  }
  engine(id){return this.list.engines.find(e=>e.id===id)||{id,label:id,installed:false,at:0,models:[]};}
  setEngine(id,cx){
    const f=this.form;
    // A model name means nothing to another agent code, unless it is the one this form started with.
    f.engine=id;f.typing=false;f.model=id===(f.base?.engine||"claude")?f.base?.model||"inherit":"inherit";
    this.touch();
    if(id!=="claude"&&this.engine(id).installed&&Date.now()-this.engine(id).at>86400000)this.loadModels(cx);
  }
  /** Asks the installed CLIs for their models. It takes a few seconds, so the form stays usable meanwhile. */
  loadModels(cx){
    if(this.loading)return;
    this.loading=true;
    cx.spawn(async cx=>{
      try {const {engines}=await profiles(this.project(),"engines");this.list={...this.list,engines};}
      catch(e){this.message={text:"Daftar model tidak terbaca. "+(e.message||""),bad:true};}
      this.loading=false;cx.notify();
    });
  }
  setModel(id,cx){
    const f=this.form;
    if(id===TYPE){f.typing=true;f.fields.model.set_value(f.model==="inherit"?"":f.model);f.fields.model.focus();}
    else f.model=id;
    this.touch();
  }
  setTool(tool,on){
    const f=this.form;
    f.tools=on?[...new Set([...f.tools,tool])]:f.tools.filter(t=>t!==tool);
    if(tool==="Agent"&&!on)f.delegates=[];
    this.touch();
  }

  // ---- Drawing
  item(key,name,{color,tag="",tagColor,note=""}={}){
    const t=theme(),on=this.form?.key===key;
    return clickable(row(33).mx(7).px(8).rounded(5).when(on,x=>x.bg(t.selected)),"role-"+key,cx=>{if(!on){this.keepDraft(cx);this.open(key);}})
      .child(dot(color)).child(ellipsis(name,on?t.foreground:t.muted,12.5,on)).when(Boolean(note),x=>x.child(fg(note,t.dim,10.5))).when(Boolean(tag),x=>x.child(fg(tag,tagColor||t.muted,10.5).px(5).py(1).rounded(4).border_1().border_color(t.border)));
  }
  sidebar(){
    const t=theme(),find=this.search.value().trim().toLowerCase(),hit=p=>(p.name+" "+p.role+" "+p.id).toLowerCase().includes(find);
    const drafts=this.list.drafts,all=this.list.profiles.filter(hit);
    const line=p=>this.item(p.id,p.name,{color:p.enabled?t.done:t.idle,note:p.engine!=="claude"?this.engine(p.engine).label:p.model==="inherit"?"":p.model.replace(/^claude-/,"").replace(/^./,c=>c.toUpperCase()),...(drafts.some(d=>d.id===p.id)?{tag:"Draft",tagColor:t.blocked}:p.id==="lead"?{tag:"Lead"}:p.source==="project"?{tag:"Proyek",tagColor:t.accent}:!p.enabled?{tag:"Nonaktif"}:{})});
    const heading=text=>row(29).px(14).child(fg(text,t.dim,11,true)),phase=text=>row(25).px(14).child(fg(text,t.dim,11));
    const others=all.filter(p=>p.id!=="lead"),fresh=drafts.filter(d=>!this.profile(d.id)&&hit({role:"",...d.data}));
    const list=v_flex().id("role-list").flex_1().min_h(0).overflow_y_scrollbar().pb(10).gap(1).child(heading("ORCHESTRATOR")).children(all.filter(p=>p.id==="lead").map(line))
      .child(heading("SPECIALISTS · "+others.length));
    const shipped=Object.values(this.list.groups).flat();
    for(const [name,ids] of [...Object.entries(this.list.groups),["Buatan sendiri",others.filter(p=>!shipped.includes(p.id)).map(p=>p.id)]]){
      const part=others.filter(p=>ids.includes(p.id));
      if(part.length)list.child(phase(name)).children(part.map(line));
    }
    if(fresh.length||this.form?.create){
      list.child(heading("DRAFT BARU"));
      if(this.form?.create&&!fresh.some(d=>d.id===this.form.key))list.child(this.item(this.form.key,this.form.fields.name.value()||"Tanpa nama",{color:t.blocked}));
      for(const d of fresh)list.child(this.item(d.id,d.id===this.form?.key?this.form.fields.name.value()||"Tanpa nama":d.data.name||"Tanpa nama",{color:t.blocked}));
    }
    if(this.list.deleted.length)list.child(clickable(row(31).mx(7).px(8).rounded(5),"deleted",()=>dialog("history",{space:this.space().id},560,470))
      .child(icon("clock",t.dim,12)).child(ellipsis(this.list.deleted.length+" profil dihapus",t.dim,12)));
    return v_flex().w(this.width<700?172:245).flex_none().h_full().min_h(0).border_r(1).border_color(t.border).bg(t.canvas)
      .child(div().p(10).border_b(1).border_color(t.border).child(input(this.search,33))).child(list);
  }
  field(label,key,control,hint){
    const t=theme(),wrong=this.errors.filter(e=>e.field===key&&(!e.id||e.id===this.values().id));
    return v_flex().gap(6).min_w(0).flex_1().child(h_flex().gap(8).items_center().child(fg(label,t.muted,12,true)).when(Boolean(hint),x=>x.child(ellipsis(hint,t.dim,11)))).child(control)
      .children(wrong.map(e=>fg(e.message,t.ansi1,11.5)));
  }
  editor(){
    const t=theme(),f=this.form,v=this.values(),lead=f.id==="lead"&&!f.create,p=this.profile(f.key),wide=this.width>=760;
    const pair=(a,b)=>(wide?h_flex().items_start():v_flex()).gap(12).child(a).child(b);
    const body=v_flex().id("role-form-"+f.key+f.scope).flex_1().min_h(0).overflow_y_scrollbar().px(19).py(14).gap(11);
    body.child(h_flex().gap(11).items_center().child(div().size(37).flex_none().flex().items_center().justify_center().rounded(7).bg(t.accent+"1c").border_1().border_color(t.accent+"55")
        .child(icon(lead?"layers":"settings",t.accent,17)))
      .child(v_flex().flex_1().min_w(0).gap(2).child(fg(v.name||"Tanpa nama",t.foreground,17,true).truncate())
        .child(fg("mission:"+(v.id||"…")+"  ·  "+(f.enabled?"Enabled":"Disabled")+(p?"  ·  "+({default:"Default bawaan",global:"Global",project:"Override proyek"}[p.source]):""),t.muted,11.5).truncate()))
      .child(button("role-toggle",f.enabled?"Disable":"Enable",()=>{f.enabled=!f.enabled;this.touch();},{off:lead,h:31})));
    const problems=this.list.problems;
    if(problems.length)body.child(v_flex().gap(4).p(10).rounded(6).bg(t.blocked+"18").child(fg("Katalog belum dapat dibuka. Perbaiki rujukan berikut.",t.blocked,12,true)).children(problems.slice(0,4).map(e=>fg(e.message,t.foreground,12))));
    body.child(pair(this.field("Nama agent","name",input(f.fields.name)),this.field("Role / tanggung jawab","role",input(f.fields.role))));
    if(f.create)body.child(this.field("ID","id",input(f.fields.id),"Tetap sesudah disimpan"));
    const engine=this.engine(f.engine),away=f.engine!=="claude",calls=lead||f.tools.includes("Agent")&&!away;
    const listed=engine.models.some(m=>m[0]===f.model)?engine.models:[...engine.models,[f.model,f.model]];
    body.child(pair(this.field("Agent code","engine",calls?fg("Claude Code",t.foreground,12.5).h(34).pt(8)
        :picker(this,"role-engine",this.list.engines.map(e=>[e.id,e.label+(e.installed?"":" · belum terpasang")]),f.engine,(x,cx)=>this.setEngine(x,cx)),calls?"Tetap, karena role ini memanggil agent lain":""),
      this.field("Model","model",f.typing?h_flex().gap(8).items_center().child(div().flex_1().min_w(0).child(input(f.fields.model))).child(button("model-list","Daftar",()=>{f.typing=false;this.touch();},{kind:"quiet",h:32}))
        :picker(this,"role-model",[...listed,[TYPE,"Ketik ID model…"]],f.model,(x,cx)=>this.setModel(x,cx)),this.loading?"Membaca daftar model…":f.typing?{claude:"Misalnya claude-opus-5-6",codex:"Nama model Codex",opencode:"penyedia/model"}[f.engine]:"")));
    if(away)body.child(fg("Isi proyek yang dibaca role ini dikirim ke penyedia model di "+engine.label+". Penjaga Mission tetap memeriksa setiap tindakannya."
      +(f.engine==="codex"?" Tool web tidak tersedia di Codex.":""),t.blocked,12));
    // Only the format of a typed name is checked, so a name the CLI does not list is pointed out before it is saved.
    if(away&&v.model&&engine.models.length>1&&!engine.models.some(m=>m[0]===v.model))
      body.child(fg("“"+v.model+"” tidak ada di daftar model "+engine.label+" di komputer ini. Periksa ejaannya. Nama yang salah membuat role ini BLOCKED.",t.blocked,12));
    const scope=this.field("Scope","scope",picker(this,"role-scope",[["global","Global"],["project",this.space().name]],f.scope,x=>this.setScope(x)));
    const on=f.tools.includes("Agent"),edits=f.tools.some(x=>["Write","Edit","Bash","PowerShell"].includes(x));
    body.child(pair(scope,this.field("Berkas yang boleh diubah","writes",edits?picker(this,"role-writes",WRITES,f.writes,x=>{f.writes=x;this.touch();}):fg("Hanya membaca. Aktifkan Write, Edit, atau shell untuk mengatur ini.",t.dim,12),edits?"Ditegakkan sebelum tool dijalankan":"")));
    body.child(pair(this.field("Batas giliran","max_turns",input(f.fields.turns),lead?"Kosong berarti tanpa batas":f.engine==="codex"?"Tidak dipakai Codex; batasnya 30 menit":"1 sampai 100"),
      this.field("Delegasi",on?"-":"delegates",h_flex().h(34).items_center().child(check("role-delegation","Izinkan panggil agent lain",on,x=>this.setTool("Agent",x),lead)))));
    if(on)body.child(this.field("Boleh memanggil","delegates",lead?fg("Semua spesialis aktif. Kedalaman delegasi paling banyak dua lapis, dengan tiga agent bersamaan.",t.muted,12)
      :h_flex().flex_wrap().gap(6).children(this.list.profiles.filter(x=>x.id!=="lead"&&x.id!==f.id&&(f.delegates.includes(x.id)||x.enabled&&!x.tools.includes("Agent")))
        .map(x=>check("delegate-"+x.id,x.name,f.delegates.includes(x.id),y=>{f.delegates=y?[...f.delegates,x.id]:f.delegates.filter(d=>d!==x.id);this.touch();}))),
      lead?"":f.delegates.length+" dipilih"));
    body.child(this.field("System prompt","prompt",Textarea.new(f.fields.prompt).w_full().h(Math.max(100,Math.min(420,this.height-456))).p(9).rounded(6).bg(t.background).border_1().border_color(t.input)
      .text_color(t.foreground).text_size(12.5).font_family(settings().font_family),f.id==="lead"?"{{nama}} dan {{katalog}} diisi ketika sesi dimulai":"{{standar}} diisi aturan akses dan standar kerja tim ketika sesi dimulai"));
    body.child(this.field("Tools yang diizinkan","tools",h_flex().flex_wrap().gap(7).children(TOOLS.filter(x=>lead||x!=="SendMessage").map(x=>check("tool-"+x,x,f.tools.includes(x),y=>this.setTool(x,y),lead&&x==="Agent")))));
    if(p?.uses.length)body.child(fg("Dipakai oleh "+p.uses.map(u=>u.name).join(", ")+".",t.dim,11.5));
    body.child(fg("Katalog Orchestrator diperbarui setelah validasi. Perubahan berlaku untuk sesi berikutnya.",t.dim,11.5));
    const other=this.errors.filter(e=>e.id&&e.id!==v.id);
    const bar=v_flex().flex_none().border_t(1).border_color(t.border).bg(t.canvas);
    if(this.message)bar.child(fg(this.message.text,this.message.bad?t.ansi1:t.done,12).px(14).pt(9));
    for(const e of other.slice(0,3))if(e.message!==this.message?.text)bar.child(fg(e.message,t.ansi1,12).px(14).pt(3));
    bar.child(h_flex().flex_wrap().gap(8).px(13).py(9).items_center()
      .child(button("role-save",this.busy?"Memproses…":"Simpan",cx=>this.send(cx,"save"),{kind:"primary",h:32,off:this.busy||!this.dirty()}))
      .child(button("role-validate","Validasi",cx=>this.send(cx,"validate"),{h:32,off:this.busy}))
      .child(button("role-duplicate","Duplicate",cx=>this.create(cx,v),{kind:"quiet",h:32,off:this.busy}))
      .child(button("role-reset",f.create?"Buang draft":"Reset",cx=>this.reset(cx),{kind:"quiet",h:32,off:this.busy}))
      .child(button("role-history","Riwayat",()=>dialog("history",{space:this.space().id},560,470),{kind:"quiet",h:32}))
      .child(button("role-delete","Delete",()=>dialog("remove",{space:this.space().id,scope:f.scope,profile:{id:p.id,name:p.name,uses:p.uses,revs:p.revs}},480,330),{kind:"danger",h:32,off:lead||f.create||this.busy}))
      .child(div().flex_1()).child(fg(this.dirty()?"Draft · lokal":"Tersimpan · "+this.list.version,this.dirty()?t.blocked:t.dim,11.5)));
    return v_flex().flex_1().min_w(0).h_full().min_h(0).child(body).child(bar);
  }
  render(){
    const t=theme(),v=v_flex().id("agent-manager-view").size_full().min_h(0).bg(t.background).text_color(t.foreground)
      .on_size_change((s,cx)=>{if(s.width!==this.width||s.height!==this.height){this.width=s.width;this.height=s.height;cx.notify();}});
    if(checking()||!this.list||!this.form)return v.child(fg(this.message?.text||"Memuat profil…",this.message?.bad?t.ansi1:t.dim,13).p(20));
    return v.child(h_flex().flex_1().min_h(0).items_stretch().child(this.sidebar()).child(this.editor()));
  }
}
