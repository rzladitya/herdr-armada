// Dialogs: new session, new task, one card, Decision Inbox, ending a terminal, deleting a profile, and profile history.
import { View, div } from "gpui-kit";
import { h_flex, v_flex, InputState } from "gpui-base";
import { checking, closeOverlay, props, run, setShared, spaces, theme } from "herdr";
import { alert, board, button, clickable, clock, context, dot, ellipsis, entry, fg, follow, gates, icon, input, localPath, mergeable, newSession, openFile, phaseOf, phases, profiles, pullOf, row, short, stages, tone, waits } from "./ui.js";

const LABELS=[["recommendation","Rekomendasi"],["scope","Ruang lingkup"],["alternative","Alternatif"],["risk","Risiko"],["evidence","Bukti"]];
const PR_LABELS=[["summary","Tujuan"],["tests","Bukti tes"],["risk","Risiko"],["rollback","Cara membatalkan"]];
const ACTIONS={create:"Dibuat",save:"Disimpan",remove:"Dihapus",reset:"Dikembalikan ke dasar",restore:"Dipulihkan"};

export default class MissionDialog extends View {
  init(_,cx){
    const p=this.p=props()||{};
    this.view=p.view;this.warn="";this.busy=false;
    if(checking())return;
    this.space=spaces().find(s=>s.id===p.space)||context();
    this.project=localPath(this.space);
    follow(this,cx,()=>[this.project]);
    const data=entry(this.project).data,field=value=>{const s=InputState.new({value});s.on("submit",(_e,cx)=>this.submit(cx));return s;};
    if(this.view==="session"){this.name=field(short(data.team.lead)+" · New mission");this.name.focus();}
    if(this.view==="task"){this.title=field("");this.code=field(this.nextId(data));this.title.focus();}
    if(this.view==="card"||this.view==="inbox")this.note=field("");
    if(this.view==="history")this.load(cx);
  }
  close(){for(const s of [this.name,this.title,this.code,this.note])s?.release();closeOverlay(props().overlay);}
  /** Continues the numbering the project already uses, e.g. P03-01 after P03-00. */
  nextId(data){
    const last=data.cards.map(c=>c.id).find(id=>/-\d+$/.test(id)),[,prefix,number]=/^(.*)-(\d+)$/.exec(last||"MC-0");
    const top=Math.max(...data.cards.filter(c=>c.id.startsWith(prefix+"-")).map(c=>Number(c.id.slice(prefix.length+1))),Number(number));
    return prefix+"-"+String(top+1).padStart(number.length,"0");
  }
  act(cx,work,done){
    if(this.busy)return;
    this.busy=true;this.warn="";this.sure=false;
    cx.spawn(async cx=>{
      try {await work();done?done():this.close();}
      catch(e){this.warn=e.message||"Tindakan gagal.";}
      this.busy=false;this.wait="";cx.notify();
    });
  }
  /** For commands that wait for GitHub, which can take a while. */
  online(cx,work,done){if(!this.busy)this.wait="Menghubungi GitHub…";this.act(cx,work,done);}
  load(cx){this.act(cx,async()=>{this.history=(await profiles(this.project,"history")).history;},()=>{});}
  submit(cx){
    if(this.view==="session"){
      const name=this.name.value().trim();
      if(!name)return void (this.warn="Isi nama sesi.");
      this.act(cx,()=>newSession(this.space,name));
    }
    if(this.view==="task"){
      const title=this.title.value().trim(),id=this.code.value().trim().toUpperCase();
      if(!title)return void (this.warn="Isi judul tugas.");
      this.act(cx,async()=>{await board(this.project,"init");await board(this.project,"add",id,title);});
    }
  }
  frame(title,body,actions){
    const t=theme(),v=v_flex().id("mission-dialog").size_full().min_h(0).bg(t.popover).text_color(t.foreground);
    v.child(row(48).px(18).child(ellipsis(title,t.foreground,14.5,true)));
    v.child(v_flex().id("dialog-body").flex_1().min_h(0).overflow_y_scrollbar().px(18).pb(12).gap(10).children(body));
    if(this.wait)v.child(fg(this.wait,t.working,12).px(18).py(6));
    if(this.warn)v.child(fg(this.warn,t.blocked,12).px(18).py(6));
    return v.child(h_flex().flex_none().flex_wrap().px(18).py(12).gap(8).justify_end().border_t(1).border_color(t.border).children(actions));
  }
  field(label,control){return v_flex().gap(6).child(fg(label,theme().muted,12,true)).child(control);}
  text(label,value){const t=theme();return v_flex().gap(3).pt(4).child(fg(label,t.muted,11.5,true)).child(fg(value,t.foreground,12.5));}
  cancel(name="Batal"){return button("dialog-cancel",name,()=>this.close(),{kind:"quiet"});}

  /** The way of this card from idea to live, with a mark for what is behind it. */
  steps(c){
    const t=theme(),at=c.route.indexOf(c.phase),over=c.stage==="done"&&!c.closed;
    return h_flex().flex_wrap().gap(5).items_center().children(c.route.map((p,i)=>{
      const past=i<at||over,now=i===at&&!over;
      return h_flex().h(24).px(8).gap(5).items_center().rounded(5).border_1().border_color(now?t.accent:t.border).bg(now?t.accent+"1c":t.background)
        .when(past,x=>x.child(icon("check",t.done,11))).child(fg(phases[p],now?t.foreground:past?t.muted:t.dim,11.5,now));
    }));
  }
  /** Documents open in the editor, so a decision can rest on what they say. */
  files(c,names){
    const t=theme(),docs=(c.docs||[]).filter(d=>!names||names.includes(d.path));
    if(!docs.length)return null;
    return v_flex().gap(4).pt(4).child(fg("Dokumen",t.muted,11.5,true)).children(docs.map(d=>d.branch?
      row(29).px(9).rounded(5).border_1().border_color(t.border).id("doc-"+d.name).tooltip("Dokumen ini ada di branch "+d.branch+". Minta Atlas membuka branch itu untuk membacanya di editor.")
        .child(icon("file-text",t.dim,13)).child(ellipsis(d.name,t.muted,12.5)).child(fg((d.missing||"Terisi")+" · di branch kartu",d.missing?t.dim:t.done,11.5).flex_none()):
      clickable(row(29).px(9).rounded(5).border_1().border_color(t.border),"doc-"+d.name,()=>{openFile(this.space,this.project,d.path);this.close();}).tooltip("Buka di editor")
        .child(icon("file-text",t.accent,13)).child(ellipsis(d.name,t.foreground,12.5)).child(fg(d.missing||"Terisi",d.missing?t.dim:t.done,11.5).flex_none())));
  }
  /** The pull request as GitHub last reported it. */
  pull(c){
    const t=theme(),p=c.pull,state=pullOf(c);
    return v_flex().gap(4).pt(4).child(fg("Pull request",t.muted,11.5,true))
      .child(clickable(row(31).px(9).rounded(5).border_1().border_color(t.border),"pr-open",cx=>cx.open_url(p.url)).tooltip("Buka di GitHub")
        .child(icon("git-branch",state.color,13)).child(ellipsis(state.text,t.foreground,12.5,true)).child(fg("Buka di GitHub",t.accent,11.5).flex_none()))
      .child(fg(p.error?"GitHub belum terbaca: "+p.error:"Dibaca "+clock(p.at)+(p.failed?.length?" · gagal: "+p.failed.join(", "):""),p.error?t.blocked:t.dim,11));
  }
  card(data,c=data.cards.find(c=>c.id===this.p.id),head=[]){
    const t=theme();
    if(!c)return this.frame("Tugas",[fg("Tugas tidak ditemukan.",t.muted)],[this.cancel("Tutup")]);
    const ready=mergeable(c),closed=c.stage==="done"&&c.closed&&"Ditutup oleh Anda",sent=c.stage==="ready"&&c.pull?.state==="OPEN"&&(ready?"Menunggu Anda menekan Merge":"PR terkirim");
    const body=[...head,h_flex().gap(8).items_center().child(dot(tone({active:"working",approval:"blocked",done:"done"}[ready?"approval":c.stage]))).child(fg(sent||closed||stages[c.stage]||c.stage,t.foreground,12.5,true)).child(fg("Pemilik "+c.owner,t.muted,12.5))];
    if(c.route)body.push(this.steps(c));
    else if(c.phase)body.push(fg("Ukuran belum ditentukan. "+short(data.team.lead)+" menetapkannya saat tugas dimulai.",t.muted,12.5));
    if(c.note)body.push(this.text("Catatan",c.note));
    if(c.left?.length)body.push(this.text("Yang masih dibutuhkan fase ini",c.left.join("; ")));
    if(c.pull)body.push(this.pull(c));
    if(c.branch)body.push(this.text("Branch",c.branch+" → "+c.trunk));
    if(c.change)body.push(this.text("Perubahan",c.change.files_count+" berkas · +"+c.change.added+" −"+c.change.removed+" · revisi "+c.change.revision));
    const files=this.files(c);if(files)body.push(files);
    if(c.proposal&&c.proposal.kind!=="pr")for(const [k,name] of LABELS)body.push(this.text(name,c.proposal[k]));
    const lead=data.team.lead,go=(cmd,...args)=>cx=>this.act(cx,()=>board(this.project,cmd,c.id,c.rev,...args),()=>{this.note.set_value("");});
    const onward='tulis "lanjutkan '+c.id+'" ke '+short(lead)+".";
    // Closing is how a card without phases ends. Any other card would stop halfway, so that takes a second press.
    const early=!!c.phase&&(!c.route||c.left?.length>0||c.phase!==c.route.at(-1));
    const needs=(cmd)=>cx=>{
      const note=this.note.value().trim();
      if(!note)this.warn=cmd==="close"?"Tulis bukti hasil atau alasan sebelum menutup tugas.":"Tulis alasan jeda.";
      else if(cmd==="close"&&early&&this.sure!=="close"){this.warn="";this.sure="close";}
      else go(cmd,note)(cx);
    };
    const actions=[this.cancel("Tutup")];
    // The Board checks all of this again before it merges; here it only decides whether the button is live.
    const open=c.pull?.state==="OPEN"&&["active","ready","paused"].includes(c.stage);
    if(c.pull?.state==="OPEN")actions.push(button("pr-refresh","Periksa CI",cx=>this.online(cx,()=>board(this.project,"refresh",c.id),()=>{}),{off:this.busy}));
    if(open)actions.push(button("pr-merge",this.sure==="merge"?"Ya, merge ke "+c.trunk:"Merge PR",cx=>{
      if(this.sure!=="merge")return void (this.sure="merge");
      this.online(cx,()=>board(this.project,"merge",c.id,c.rev),()=>alert("PR #"+c.pull.number+" di-merge ke "+c.trunk+". Tulis \"lanjutkan "+c.id+"\" ke "+short(lead)+".","success"));
    },{kind:"primary",off:!ready||this.busy}));
    if(this.sure==="merge")body.push(fg("Merge menggabungkan semua commit kartu ini menjadi satu commit di "+c.trunk+" pada GitHub. Tekan sekali lagi untuk melanjutkan.",t.blocked,12));
    // Start only changes the status. After a decision the work goes on in the lead's terminal, so the card says that instead.
    if(!ready&&["ready","paused"].includes(c.stage))body.push(fg((c.pull?.state==="OPEN"?"Bila PR ini perlu diperbaiki, ":"Untuk melanjutkan, ")+onward,t.foreground,12.5));
    if(!ready&&["backlog","rework","paused"].includes(c.stage))actions.push(button("card-start","Mulai",go("start",lead),{kind:"primary"}));
    if(c.stage==="active"){
      body.push(this.field("Bukti atau alasan",input(this.note)));
      const sure=early&&this.sure==="close";
      if(early)body.push(sure?fg("Fase "+phases[c.phase]+" belum tuntas dan pekerjaannya berhenti di sini. Tekan sekali lagi untuk menutup "+c.id+".",t.blocked,12)
        :fg("Kolom ini hanya untuk menjeda atau menutup. Untuk melanjutkan pekerjaan, "+onward,t.dim,11.5));
      actions.push(button("card-pause","Jeda",needs("pause")),button("card-finish",sure?"Ya, tutup "+c.id:"Tutup tugas",needs("close"),{kind:early?sure?"danger":"":"primary"}));
    }
    if(closed)actions.push(button("card-reopen","Buka lagi",cx=>this.act(cx,()=>board(this.project,"reopen",c.id,c.rev),()=>alert(c.id+" dibuka lagi. Untuk melanjutkan, "+onward,"success"))));
    body.push(fg("Diperbarui "+clock(c.updated),t.dim,11));
    return this.frame(c.id+" · "+c.title,body,actions);
  }
  inbox(data){
    const t=theme(),cards=data.cards.filter(waits),c=cards.find(c=>c.id===(this.pick||this.p.id))||cards[0];
    if(!c)return this.frame("Decision Inbox",[fg("Tidak ada keputusan tertunda.",t.muted,13)],[this.cancel("Tutup")]);
    const body=[];
    if(cards.length>1)body.push(v_flex().gap(2).children(cards.map(x=>clickable(row(30).px(9).rounded(5).when(x===c,l=>l.bg(t.selected)),"inbox-"+x.id,()=>{this.pick=x.id;this.sure=false;this.warn="";})
      .child(dot(t.blocked)).child(ellipsis(x.id+" · "+x.title,t.foreground,12.5)))));
    const gate=c.proposal?.gate;
    if(mergeable(c))return this.card(data,c,body);
    if(c.proposal?.kind==="pr")return this.send(data,c,body);
    if(gate)body.push(h_flex().gap(8).items_center().child(fg(gate,t.blocked,12.5,true).px(7).py(2).rounded(5).border_1().border_color(t.blocked+"88")).child(fg(gates[gate],t.foreground,13,true)).child(fg(phaseOf(c),t.muted,12)));
    body.push(fg(c.title,t.foreground,14,true));
    if(c.proposal){
      const files=this.files(c,Object.keys(c.proposal.docs||{}));if(files)body.push(files);
      for(const [k,name] of LABELS)body.push(this.text(name,c.proposal[k]));
      body.push(fg("Hasil diskusi",t.muted,11.5,true).pt(6));
      for(const note of c.proposal.discussion)body.push(fg(note,t.foreground,12.5));
    }
    body.push(fg("Keputusan dicatat untuk revisi "+c.rev.slice(0,8)+" dan tidak menjalankan kode.",t.dim,11));
    const decide=(choice,word)=>cx=>this.act(cx,()=>board(this.project,"decide",c.id,c.rev,choice),()=>{this.pick=null;alert(c.id+" "+word+". Beri tahu "+short(data.team.lead)+" untuk melanjutkan.","success");});
    return this.frame("Decision Inbox · "+c.id,body,[this.cancel("Tutup"),button("decide-reject","Tolak",decide("reject","ditolak"),{kind:"danger"}),
      button("decide-revise","Revisi",decide("revise","perlu revisi")),button("decide-approve","Setujui",decide("approve","disetujui"),{kind:"primary"})]);
  }
  /** A pull request that waits for the person. Pressing the button is what sends the code to GitHub. */
  send(data,c,body){
    const t=theme(),p=c.proposal,open=c.pull?.state==="OPEN",lead=short(data.team.lead);
    body.push(h_flex().gap(8).items_center().child(fg("PR",t.blocked,12.5,true).px(7).py(2).rounded(5).border_1().border_color(t.blocked+"88"))
      .child(fg(open?"Perbarui PR #"+c.pull.number+"?":"Kirim ke GitHub?",t.foreground,13,true)).child(fg(phaseOf(c),t.muted,12)),fg(p.title,t.foreground,14,true),
      this.text("Branch",p.branch+" → "+p.trunk+" · "+p.repository),
      this.text("Perubahan",c.change.files_count+" berkas · +"+c.change.added+" −"+c.change.removed+" · "+p.commits+" commit · revisi "+p.revision));
    for(const [k,name] of PR_LABELS)body.push(this.text(name,p[k]));
    const files=this.files(c);if(files)body.push(files);
    body.push(fg((open?"Kirim PR menambahkan commit baru ke PR yang sudah terbuka.":"Kirim PR mengunggah branch ini ke "+p.repository+" dan membuka PR.")+" "+p.trunk+" belum berubah sampai Anda menekan Merge.",t.dim,11.5));
    return this.frame("Decision Inbox · "+c.id,body,[this.cancel("Tutup"),
      button("pr-revise","Revisi",cx=>this.act(cx,()=>board(this.project,"decide",c.id,c.rev,"revise"),()=>{this.pick=null;alert(c.id+" perlu revisi. Beri tahu "+lead+" apa yang harus diubah.","success");}),{off:this.busy}),
      button("pr-send","Kirim PR",cx=>this.online(cx,()=>board(this.project,"publish",c.id,c.rev),()=>{this.pick=null;alert("PR "+c.id+" terkirim. CI berjalan di GitHub; statusnya muncul di kartu.","success");}),{kind:"primary",off:this.busy})]);
  }
  remove(){
    const t=theme(),p=this.p.profile,uses=p.uses,where=this.p.scope==="project"?"katalog proyek "+this.space.name:"katalog semua proyek tanpa override";
    const body=[fg(p.name+" (mission:"+p.id+") dihapus dari "+where+" untuk sesi berikutnya. Sesi yang berjalan tidak berubah.",t.foreground,13),
      fg("Versi sebelumnya tersimpan dan bisa dipulihkan lewat Riwayat.",t.muted,12.5)];
    if(uses.length){
      body.push(fg("Masih dipakai oleh",t.blocked,12,true).pt(6));
      for(const u of uses)body.push(fg(u.name+" · "+u.where.join(" dan "),t.foreground,12.5));
      body.push(fg("Ubah profil tersebut dahulu, lalu hapus.",t.muted,12.5));
    }
    const go=cx=>this.act(cx,()=>profiles(this.project,"remove",{id:p.id,scope:this.p.scope,expected:p.revs[this.p.scope]}),
      ()=>{setShared("mission.manager",{role:"lead",at:Date.now()});this.close();});
    return this.frame("Hapus "+p.name+"?",body,[this.cancel(),button("remove-go","Hapus",go,{kind:"danger",off:uses.length>0})]);
  }
  versions(){
    const t=theme(),list=this.history||[];
    const back=v=>cx=>this.act(cx,()=>profiles(this.project,"restore",{scope:v.scope,version:v.version}),()=>{setShared("mission.manager",{role:v.id,at:Date.now()});this.load(cx);});
    const body=list.map(v=>row(41).border_b(1).border_color(t.border).child(fg((v.scope==="project"?"P":"G")+v.version,t.dim,12,true).w(36).flex_none())
      .child(v_flex().flex_1().min_w(0).child(fg(v.name,t.foreground,12.5,true).truncate()).child(fg(ACTIONS[v.action]+" · "+clock(v.at),t.muted,11).truncate()))
      .child(v.current?fg("Berlaku",t.done,12):button("restore-"+v.scope+v.version,"Pulihkan",back(v),{h:27})));
    if(!body.length)body.push(fg(this.busy?"Memuat…":"Belum ada perubahan. Semua profil memakai default bawaan.",t.muted,13));
    return this.frame("Riwayat profil",body,[this.cancel("Tutup")]);
  }
  render(){
    const t=theme();
    if(checking())return div().child("Mission");
    const data=entry(this.project).data,go=(id,name)=>button(id,this.busy?"Memproses…":name,cx=>this.submit(cx),{kind:"primary",off:this.busy});
    if(this.view==="session")return this.frame("New session",[fg(this.space.name,t.muted,12.5),this.field("Nama sesi",input(this.name))],[this.cancel(),go("session-go","Buka "+short(data.team.lead))]);
    if(this.view==="task")return this.frame("Tugas baru",[this.field("Judul tugas",input(this.title)),this.field("ID",input(this.code))],[this.cancel(),go("task-go","Tambah")]);
    if(this.view==="card")return this.card(data);
    if(this.view==="inbox")return this.inbox(data);
    if(this.view==="remove")return this.remove();
    if(this.view==="end")return this.frame("Akhiri "+this.p.name+"?",[fg("Menutup terminal ini menghentikan programnya, termasuk pekerjaan yang sedang berjalan.",t.foreground,13)],
      [this.cancel(),button("end-go","Akhiri",()=>{run("pane.close",{pane:this.p.pane});this.close();},{kind:"danger"})]);
    return this.versions();
  }
}
