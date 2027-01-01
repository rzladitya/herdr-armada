import { View, div } from "gpui-kit";
import { h_flex, v_flex, EditorState, Editor, InputState, Input, ScrollHandle } from "gpui-base";
import { props, checking, focused, nextCommand, panes, readTextFile, run, setShared, spaces, writeTextFile, theme, settings, window } from "herdr";
import { draw, find, isMarkdown, parse, space, target } from "./md.js";

const langs={tsx:"js",ts:"js",jsx:"js",mjs:"js",toml:"yaml",jsonc:"json",vue:"html"};
const normal=s=>s.replace(/\r\n/g,"\n");
// Code in a document: the height of a row, and the room one letter takes at most.
const ROW=20,LETTER=8.1;
/** How many rows code takes when long lines wrap at a word, rather one too many than one too few. */
const rows=(text,room)=>{
  const most=Math.max(20,Math.floor(room/LETTER));
  return text.split("\n").reduce((n,line)=>{
    let at=0,more=1;
    for(const word of line.match(/\s+|[^\s]+/g)||[]){
      let wide=0;for(const c of word)wide+=c==="\t"?4:c>"\u2e7f"?2:1;
      if(at+wide>most&&at){more++;at=0;}
      more+=Math.floor(Math.max(0,wide-1)/most);at+=wide>most?wide%most:wide;
    }
    return n+more;
  },0);
};
/** Which editor has changes that are not on disk, by file. The pane header and the Explorer read it: all mods share one VM. */
const unsaved=globalThis[Symbol.for("mission.unsaved")]??=new Map();
export default class MissionEditor extends View {
  init(_,cx) {
    this.path=props()?.file;
    this.message="";
    this.error="";
    this.busy=false;
    this.dirty=false;
    this.wrap=false;
    // Markdown opens for reading. The text being read is always the editor's, with changes that are not saved yet.
    this.md=isMarkdown(this.path);this.read=this.md;
    this.doc={blocks:[],toc:[]};this.codes=new Map();this.heights={};this.width=0;
    this.keys=cx.focus_handle();this.scroll=ScrollHandle.new();
    if(checking() || !this.path) return;
    this.load(cx,props()?.heading);
    if(this.md)cx.spawn(async cx=>{for(;;){await cx.sleep(2000);if(window()?.visible!==false)await this.follow(cx);}});
    cx.spawn(async cx=>{
      for(;;){
        const cmd=await nextCommand();
        if(cmd==="focus"){if(this.read)this.keys.focus();else this.editor?.focus();}
        if(cmd==="save") this.save(cx);
        cx.notify();
      }
    });
  }
  mark(dirty) {
    if(dirty===this.dirty)return;
    this.dirty=dirty;
    if(dirty)unsaved.set(this,this.path.replace(/\\/g,"/"));else unsaved.delete(this);
    setShared("mission.unsaved",unsaved.size); // draws the headers again
  }
  async close(){this.mark(false);}
  load(cx,heading) {
    if(this.busy || this.dirty) return;
    this.busy=true;
    cx.spawn(async cx=>{
      try {
        const text=await readTextFile(this.path);
        if(text===null || text.includes("\0"))throw Error("Unavailable");
        if(this.dirty)return;
        this.editor?.release();
        this.keep(text);
        const ext=this.path.split(".").pop().toLowerCase(), t=theme();
        this.editor=EditorState.new({language:langs[ext]||ext,value:this.crlf?normal(text):text,readonly:false,
          soft_wrap:this.wrap,line_numbers:true,folding:true,font_family:settings().font_family,syntax:this.syntax(t)});
        this.editor.on("change",(_,cx)=>{
          this.mark(this.value()!==this.base);
          this.message=this.error="";
          cx.notify();
        });
        this.message=this.error="";
        if(this.read){this.build();if(this.alone())this.keys.focus();}
        if(heading){cx.notify();await cx.sleep(150);this.seek(heading,cx);}
      } catch { this.error="Tidak dapat membaca berkas UTF-8 (maks. 1 MiB)."; }
      finally {this.busy=false;cx.notify();}
    });
  }
  /** Whether this is the one pane of the tab in use, so the keyboard can go to it. A pane is not told which one it is. */
  alone(){
    const tab=focused()?.tab,here=panes().filter(p=>p.tab===tab),name=spaces().flatMap(s=>s.tabs).find(x=>x.id===tab)?.name;
    return here.length===1&&here[0].mod==="mission-editor"&&name===this.path.split(/[\\/]/).pop();
  }
  syntax(t){return {keyword:t.ansi5,string:t.ansi2,comment:t.dim,function:t.ansi3,type:t.ansi4,number:t.ansi6};}
  keep(text){
    this.base=text;
    this.crlf=text.includes("\r\n") && !text.replace(/\r\n/g,"").includes("\n");
  }
  value(){
    const text=this.editor.value();
    return this.crlf?normal(text).replace(/\n/g,"\r\n"):text;
  }
  save(cx){
    if(!this.editor || !this.dirty || this.busy)return;
    const value=this.value(), expected=this.base;
    this.busy=true;
    cx.spawn(async cx=>{
      try {
        await writeTextFile(this.path,value,expected);
        this.base=value;
        this.mark(this.value()!==value);
        this.error="";
        this.message=this.dirty?"":"Tersimpan";
      } catch {
        this.error="Gagal menyimpan. Periksa izin atau perubahan di disk. Salin suntingan sebelum menutup.";
      } finally { this.busy=false;cx.notify(); }
    });
  }
  /** Shows what an agent writes to the document. Changes that are not saved stay as they are. */
  async follow(cx){
    if(!this.editor||this.busy)return;
    let text;
    try{text=await readTextFile(this.path);}catch{return;}
    if(this.busy||text===this.base||text===this.lost)return;
    this.lost=undefined;
    if(text===null||this.dirty){
      this.lost=text; // said once for each change
      this.error=text===null?"Berkas ini tidak ada lagi di disk. Mungkin terhapus, atau ada di branch lain."
        :"Berkas ini juga berubah di disk. Suntingan Anda tidak ditimpa. Salin dulu, lalu buka ulang berkasnya.";
    }else{
      const place=this.editor.selected_range();
      this.keep(text);
      this.editor.set_value(this.crlf?normal(text):text);
      const most=this.editor.value().length;
      this.editor.set_selected_range({start:Math.min(place.start,most),end:Math.min(place.end,most)});
      this.mark(false);
      if(this.read){this.build();if(this.finding)this.search(cx,false);}
      this.error="";this.message="Diperbarui dari disk";
    }
    cx.notify();
  }

  // ---- Reading
  /** Cuts the text into blocks. Code keeps its view while it stays the same. */
  build(){
    this.doc=parse(this.value(),!!this.finding);
    const old=this.codes,t=theme(),seen={};this.codes=new Map();
    for(const b of this.doc.blocks.filter(b=>b.kind==="code").slice(0,100)){
      const name=b.lang+"\n"+b.text,key=(seen[name]=(seen[name]||0)+1)+name;
      b.view=key;
      this.codes.set(key,old.get(key)||EditorState.new({language:langs[b.lang]||b.lang||"txt",value:b.text,readonly:true,soft_wrap:true,line_numbers:false,folding:false,
        font_family:settings().font_family,font_size:13,syntax:this.syntax(t)}));
      old.delete(key);
    }
    for(const view of old.values())view.release();
  }
  turn(read,cx){
    if(read===this.read||!this.editor)return;
    this.read=read;
    if(read){this.build();this.keys.focus();}
    else{this.unfind();this.editor.focus();}
    cx.notify();
  }
  /** Scrolls to a place in a block: to the top of the view, or `share` of the view below it. Herdr can only bring a child into view,
   *  so an empty child as tall as the view stands there for a moment, without taking room. */
  go(block,cx,down=0,share=0){
    const high=this.scroll.viewport_size().height,stand={block,high,y:(this.heights[block]||0)*down-high*share};
    this.stand=stand;this.scroll.scroll_to_item(block);cx.notify();
    cx.spawn(async cx=>{await cx.sleep(80);if(this.stand===stand){this.stand=null;cx.notify();}});
  }
  seek(heading,cx){
    const at=this.doc.toc.find(x=>x.slug===heading.toLowerCase());
    if(at)this.go(at.block,cx);else this.error="Bagian ini tidak ada: #"+heading;
    cx.notify();
  }
  /** Web links open in the browser, files of this project in a tab. Nothing else opens. */
  link(href,cx){
    const file=this.path.replace(/\\/g,"/"),given=(props()?.relative||"").replace(/\\/g,"/"),whole=given&&file.endsWith("/"+given);
    const relative=whole?given:file.split("/").pop(),to=target(relative,href);
    this.error="";
    if(to.url)return cx.open_url(to.url);
    if(to.error){this.error=to.error;return cx.notify();}
    if(!to.path||to.path===relative)return to.heading?this.seek(to.heading,cx):cx.notify();
    const full=file.slice(0,-relative.length)+to.path;
    cx.spawn(async cx=>{
      let text=null;
      try{text=await readTextFile(full);}catch{text=undefined;}
      if(typeof text==="string"&&!text.includes("\0"))run("tab.new",{name:to.path.split("/").pop(),space:spaces().find(s=>s.active)?.id,mod:"mission-editor",props:{file:full,relative:to.path,heading:to.heading||undefined}});
      else this.error=(text===null?"Berkas ini tidak ada: ":"Ini bukan berkas teks yang bisa dibuka di sini: ")+to.path;
      cx.notify();
    });
  }
  // A search cuts the text finer, so the view can scroll closer to each word.
  look(cx){
    if(!this.read||!this.editor)return;
    if(!this.finding){
      const input=InputState.new({placeholder:"Cari di dokumen"});
      this.finding={input,hits:[],at:0};
      input.on("change",(_,cx)=>this.search(cx));
      input.on("submit",(_,cx)=>this.step(1,cx));
      this.build();
    }
    this.finding.input.focus();cx.notify();
  }
  unfind(){
    if(!this.finding)return;
    this.finding.input.release();this.finding=null;
    if(this.read){this.build();this.keys.focus();}
  }
  search(cx,move=true){
    const f=this.finding;
    f.hits=find(this.doc.blocks,f.input.value());f.at=move?0:Math.min(f.at,Math.max(0,f.hits.length-1));
    if(move&&f.hits.length)this.step(0,cx);
    cx.notify();
  }
  step(by,cx){
    const f=this.finding,n=f.hits.length;if(!n)return;
    f.at=(f.at+by+n)%n;const hit=f.hits[f.at];
    this.go(hit.block,cx,hit.down,1/3);
  }
  button(id,name,fn,hot){
    const t=theme();
    return div().id(id).flex_none().rounded(4).px(8).py(3).bg(hot?t.accent:t.raised)
      .text_color(hot?t.accent_foreground:t.foreground).cursor_pointer().hover(s=>s.opacity(.8))
      .on_click((_,cx)=>{fn(cx);cx.notify();}).child(name);
  }
  code(b,i,t){
    const view=this.codes.get(b.view);if(!view)return null;
    // A code view can scroll past its end by half its height. Drawn twice as tall and cut off, it has nowhere to go, so the wheel moves the page.
    const high=rows(b.text,(this.room||600)-36)*ROW;
    return v_flex().w_full().rounded(6).overflow_hidden().bg(t.raised).pb(4)
      .child(h_flex().h(28).px(12).items_center().text_size(11.5).text_color(t.dim).child(div().flex_1().child(b.lang||"teks"))
        .child(div().id("salin-"+i).px(6).py(2).rounded(4).text_color(t.muted).cursor_pointer().hover(s=>s.bg(t.hover)).on_click((_,cx)=>{
          cx.write_to_clipboard(b.text);this.copied=b.view;cx.notify();
          cx.spawn(async cx=>{await cx.sleep(1500);if(this.copied===b.view){this.copied=null;cx.notify();}});
        }).child(this.copied===b.view?"Tersalin":"Salin")))
      .child(div().px(12).h(high+10).overflow_hidden().child(Editor.new(view).font_family(settings().font_family).text_size(13).line_height(ROW+"px").h(high*2+100)));
  }
  page(t){
    const f=this.finding,hit=f?.hits[f.at],zoom=settings().zoom||1;
    const page=v_flex().id("baca").flex_1().min_w(0).h_full().overflow_y_scrollbar().track_scroll(this.scroll).px(28).pt(20).pb(40).text_size(14);
    this.doc.blocks.forEach((b,i)=>{
      const s=this.stand;
      if(s?.block===i)page.child(div().flex_none().h(s.high).mt(s.y).mb(-s.y-s.high));
      const marks=f?.hits.filter(h=>h.block===i).map(h=>[h.start,h.end,h===hit?t.accent+"99":t.accent+"40"]);
      page.child(div().id("blok-"+i).flex_none().w_full().max_w(840).mt(space(b,this.doc.blocks[i-1])).on_size_change((z,cx)=>{this.heights[i]=z.height/zoom;const room=z.width/zoom;if(room!==this.room){this.room=room;cx.notify();}})
        .child(draw(b,{t,id:"teks-"+i,marks,link:(url,cx)=>this.link(url,cx),code:b=>this.code(b,i,t)})));
    });
    if(!this.doc.blocks.length&&this.editor)page.child(div().text_color(t.dim).child("Berkas ini kosong."));
    return page;
  }
  outline(t,wide){
    const least=Math.min(...this.doc.toc.map(x=>x.level));
    const list=v_flex().id("daftar-isi").overflow_y_scrollbar().p(10).gap(1).text_size(12)
      .child(div().px(6).pb(6).text_color(t.dim).child("Daftar isi"))
      .children(this.doc.toc.map((x,i)=>div().id("isi-"+i).flex_none().w_full().truncate().pl(6+12*Math.min(3,x.level-least)).pr(6).py(4).rounded(4).cursor_pointer()
        .text_color(x.level===least?t.foreground:t.muted).hover(s=>s.bg(t.hover)).tooltip(x.title)
        .on_click((_,cx)=>{if(!wide)this.listed=false;this.go(x.block,cx);}).child(x.title||"–")));
    return wide?list.w(240).flex_none().h_full().border_l(1).border_color(t.border):list.flex_1().h_full().text_size(13);
  }
  render(){
    const t=theme(), f=settings(), reading=this.read&&!!this.editor, wide=this.width>=900, tight=this.width>0&&this.width<260;
    const listed=reading&&this.doc.toc.length>0&&(this.listed??(wide&&this.doc.toc.length>2));
    // One bar below the code. The header above names the file already.
    const bar=h_flex().h(34).flex_none().px(tight?4:12).items_center().gap(tight?4:8).border_t(1).border_color(t.border)
      .when(!tight||this.dirty||!!this.message,x=>x.child(div().flex_none().text_color(this.dirty?t.blocked:this.message?t.done:t.dim).child(this.dirty?"Belum disimpan":this.message||(this.crlf?"CRLF":"UTF-8"))))
      .child(div().flex_1().min_w(0).truncate().text_color(t.dim).child(props()?.relative||this.path||""))
      .when(reading,x=>x.when(this.doc.toc.length>0,x=>x.child(this.button("outline",listed?"Daftar isi ✓":"Daftar isi",()=>{this.listed=!listed;})))
        .child(this.button("find","Cari",cx=>this.finding?this.unfind():this.look(cx))))
      .when(!this.read,x=>x.child(this.button("wrap",this.wrap?"Wrap ✓":"Wrap",()=>{this.wrap=!this.wrap;this.editor?.set_soft_wrap(this.wrap);}))
        .when(!this.dirty,x=>x.child(this.button("reload","Muat ulang",cx=>this.load(cx)))))
      .when(this.md,x=>x.child(this.button("mode",this.read?"Edit":"Baca",cx=>this.turn(!this.read,cx))))
      .when(!this.read||this.dirty,x=>x.child(this.button("save",this.busy?"…":"Simpan",cx=>this.save(cx),this.dirty)));
    const v=v_flex().id("editor").size_full().min_h(0).overflow_hidden().bg(t.background).text_color(t.foreground).text_size(12).track_focus(this.keys)
      .on_size_change((s,cx)=>{const w=s.width/(f.zoom||1);if(w!==this.width){this.width=w;cx.notify();}})
      .on_key_down((e,cx)=>{
        if(e.modifiers.control && e.key==="s"){cx.stop_propagation();this.save(cx);}
        else if(this.read && e.modifiers.control && e.key==="f"){cx.stop_propagation();this.look(cx);}
        else if(this.finding && e.key==="escape"){cx.stop_propagation();this.unfind();cx.notify();}
      });
    if(this.finding){
      const {hits,at,input}=this.finding,asked=input.value().trim();
      v.child(h_flex().h(40).flex_none().px(12).gap(8).items_center().border_b(1).border_color(t.border)
        .child(Input.new(input).flex_1().min_w(0).max_w(360).h(28).px(8).rounded(5).bg(t.raised).border(1).border_color(t.border))
        .child(div().flex_none().text_color(asked&&!hits.length?t.blocked:t.dim).child(hits.length?(at+1)+" dari "+hits.length:asked?"Tidak ada":""))
        .child(this.button("find-back","↑",cx=>this.step(-1,cx))).child(this.button("find-next","↓",cx=>this.step(1,cx)))
        .child(this.button("find-close","×",()=>this.unfind())));
    }
    if(reading)v.child(h_flex().flex_1().min_h(0).when(wide||!listed,x=>x.child(this.page(t))).when(listed,x=>x.child(this.outline(t,wide))));
    else if(this.editor)v.child(Editor.new(this.editor).font_family(f.font_family).text_size(f.font_size).flex_1().min_h(0));
    else v.child(div().flex_1());
    if(this.error)v.child(div().flex_none().px(12).py(5).text_color(t.blocked).child(this.error));
    return v.child(bar);
  }
}
