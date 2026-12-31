import { View, div } from "gpui-kit";
import { h_flex, v_flex, EditorState, Editor } from "gpui-base";
import { props, checking, nextCommand, readTextFile, writeTextFile, theme, settings } from "herdr";

const langs={tsx:"js",ts:"js",jsx:"js",mjs:"js",toml:"yaml",jsonc:"json",vue:"html"};
const normal=s=>s.replace(/\r\n/g,"\n");
export default class MissionEditor extends View {
  init(_,cx) {
    this.path=props()?.file;
    this.message="";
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
          this.dirty=this.value()!==this.base;
          this.message="";
          cx.notify();
        });
        this.message="";
      } catch { this.message="Tidak dapat membaca berkas UTF-8 (maks. 1 MiB)."; }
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
        this.dirty=this.value()!==value;
        this.message=this.dirty?"":"Tersimpan";
      } catch {
        this.message="Gagal menyimpan. Periksa izin atau perubahan di disk. Salin suntingan sebelum menutup tab.";
      } finally { this.busy=false;cx.notify(); }
    });
  }
  render(){
    const t=theme(), f=settings();
    const button=(id,name,fn,hot)=>div().id(id).rounded(4).px(10).py(5).bg(hot?t.accent:t.raised)
      .text_color(hot?t.accent_foreground:t.foreground).cursor_pointer().hover(s=>s.opacity(.8))
      .on_click((_,cx)=>{fn(cx);cx.notify();}).child(name);
    const bar=h_flex().h(40).px(12).items_center().gap(8).border_b(1).border_color(t.border)
      .child(div().flex_1().min_w(0).truncate().child((this.dirty?"●  ":"")+(props()?.relative||this.path||"Editor")))
      .child(button("wrap",this.wrap?"Wrap ✓":"Wrap",()=>{this.wrap=!this.wrap;this.editor?.set_soft_wrap(this.wrap);}))
      .child(button("save",this.busy?"…":"Simpan",cx=>this.save(cx),this.dirty));
    if(!this.dirty)bar.child(button("reload","Muat ulang",cx=>this.load(cx)));
    const v=v_flex().size_full().min_h(0).overflow_hidden().bg(t.background).text_color(t.foreground).text_size(12)
      .on_key_down((e,cx)=>{if(e.modifiers.control && e.key==="s"){cx.stop_propagation();this.save(cx);}})
      .child(bar);
    if(this.editor)v.child(Editor.new(this.editor).font_family(f.font_family).text_size(f.font_size).flex_1().min_h(0));
    if(this.message||this.dirty)v.child(div().px(12).py(5).text_color(this.dirty?t.blocked:t.done)
      .child(this.message||"Belum disimpan  ·  Simpan sebelum menutup tab"));
    return v.child(div().px(12).py(6).border_t(1).border_color(t.border).text_color(t.dim).truncate()
      .child((this.crlf?"CRLF":"UTF-8")+"   /   "+(this.path||"")));
  }
}
