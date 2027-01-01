import { View, div } from "gpui-kit";
import { h_flex, v_flex, EditorState, Editor } from "gpui-base";
import { props, checking, nextCommand, readTextFile, setShared, writeTextFile, theme, settings } from "herdr";

const langs={tsx:"js",ts:"js",jsx:"js",mjs:"js",toml:"yaml",jsonc:"json",vue:"html"};
const normal=s=>s.replace(/\r\n/g,"\n");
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
    if(checking() || !this.path) return;
    this.load(cx);
    cx.spawn(async cx=>{
      for(;;){
        const cmd=await nextCommand();
        if(cmd==="focus") this.editor?.focus();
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
  load(cx) {
    if(this.busy || this.dirty) return;
    this.busy=true;
    cx.spawn(async cx=>{
      try {
        const text=await readTextFile(this.path);
        if(text===null || text.includes("\0"))throw Error("Unavailable");
        if(this.dirty)return;
        this.editor?.release();
        this.base=text;
        this.crlf=text.includes("\r\n") && !text.replace(/\r\n/g,"").includes("\n");
        const ext=this.path.split(".").pop().toLowerCase(), t=theme();
        this.editor=EditorState.new({language:langs[ext]||ext,value:this.crlf?normal(text):text,readonly:false,
          soft_wrap:this.wrap,line_numbers:true,folding:true,font_family:settings().font_family,
          syntax:{keyword:t.ansi5,string:t.ansi2,comment:t.dim,function:t.ansi3,type:t.ansi4,number:t.ansi6}});
        this.editor.on("change",(_,cx)=>{
          this.mark(this.value()!==this.base);
          this.message=this.error="";
          cx.notify();
        });
        this.message=this.error="";
      } catch { this.error="Tidak dapat membaca berkas UTF-8 (maks. 1 MiB)."; }
      finally {this.busy=false;cx.notify();}
    });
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
  render(){
    const t=theme(), f=settings();
    const button=(id,name,fn,hot)=>div().id(id).flex_none().rounded(4).px(8).py(3).bg(hot?t.accent:t.raised)
      .text_color(hot?t.accent_foreground:t.foreground).cursor_pointer().hover(s=>s.opacity(.8))
      .on_click((_,cx)=>{fn(cx);cx.notify();}).child(name);
    // One bar below the code. The header above names the file already.
    const bar=h_flex().h(34).flex_none().px(12).items_center().gap(8).border_t(1).border_color(t.border)
      .child(div().flex_none().text_color(this.dirty?t.blocked:this.message?t.done:t.dim).child(this.dirty?"Belum disimpan":this.message||(this.crlf?"CRLF":"UTF-8")))
      .child(div().flex_1().min_w(0).truncate().text_color(t.dim).child(props()?.relative||this.path||""))
      .child(button("wrap",this.wrap?"Wrap ✓":"Wrap",()=>{this.wrap=!this.wrap;this.editor?.set_soft_wrap(this.wrap);}))
      .when(!this.dirty,x=>x.child(button("reload","Muat ulang",cx=>this.load(cx))))
      .child(button("save",this.busy?"…":"Simpan",cx=>this.save(cx),this.dirty));
    const v=v_flex().size_full().min_h(0).overflow_hidden().bg(t.background).text_color(t.foreground).text_size(12)
      .on_key_down((e,cx)=>{if(e.modifiers.control && e.key==="s"){cx.stop_propagation();this.save(cx);}});
    if(this.editor)v.child(Editor.new(this.editor).font_family(f.font_family).text_size(f.font_size).flex_1().min_h(0));
    else v.child(div().flex_1());
    if(this.error)v.child(div().flex_none().px(12).py(5).text_color(t.blocked).child(this.error));
    return v.child(bar);
  }
}
