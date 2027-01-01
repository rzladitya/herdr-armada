// Markdown for reading: cuts a document into blocks for Herdr's own Markdown view. Copied into mission-files; a test checks that both are the same.
import { div } from "gpui-kit";
import { h_flex, v_flex, TextView } from "gpui-base";

export const isMarkdown=path=>/\.(md|markdown)$/i.test(path||"");
const HTML=new Set("a b br code dd del details div dl dt em h1 h2 h3 h4 h5 h6 hr i img ins kbd li mark ol p picture pre q s small source span strong sub summary sup table tbody td tfoot th thead tr tt u ul".split(" "));
const NOTES={NOTE:"Catatan",TIP:"Tips",IMPORTANT:"Penting",WARNING:"Peringatan",CAUTION:"Awas"};
const base=path=>path.split(/[?#]/)[0].split("/").pop();
const pictured=(alt,path)=>"Gambar: "+(alt.trim()&&alt.trim()!==base(path)?alt.trim()+" ("+base(path)+")":base(path)||"tanpa nama");
/** Changes a line outside its `code`. */
const outside=(line,change)=>line.split(/(`+[^`]*`+)/).map((part,i)=>i%2?part:change(part)).join("");
/** Herdr draws no pictures here, so they are named. A <placeholder> is not HTML and has to stay readable. */
const tidy=part=>part
  .replace(/!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?[^)]*\)/g,(_,alt,path)=>pictured(alt,path))
  .replace(/!\[([^\]]+)\]\[[^\]]*\]/g,(_,alt)=>"Gambar: "+alt)
  .replace(/<img\b[^>]*>/gi,tag=>pictured(tag.match(/\balt="([^"]*)"/i)?.[1]||"",tag.match(/\bsrc="([^"]*)"/i)?.[1]||""))
  .replace(/(\]\()?<\/?([A-Za-z][\w-]*)(?:\s[^<>]*)?\/?>/g,(tag,link,name)=>link||HTML.has(name.toLowerCase())?tag:"\\"+tag);
const plain=text=>text.replace(/!?\[([^\]]*)\]\([^)]*\)/g,"$1").replace(/[`*]|~~|<\/?[A-Za-z][\w-]*(?:\s[^<>]*)?\/?>/g,"").replace(/\\(\W)/g,"$1").trim();
/** The name GitHub gives a heading in links. */
export const slug=title=>title.toLowerCase().replace(/[^\p{L}\p{M}\p{N}\p{Pc}\- ]/gu,"").replace(/ /g,"-");

/** {blocks, toc}. Blocks: meta (rows), text, note (name, text) and code (lang, text). A section is one block, so text can be selected across
 *  its paragraphs. `fine` cuts between paragraphs as well, to scroll closer to a word. */
export function parse(source,fine=false){
  let text=source.replace(/^\uFEFF/,"").replace(/\r\n?/g,"\n");
  const blocks=[],toc=[],slugs={},refs=[];
  const front=text.match(/^---\n([\s\S]*?)\n(?:---|\.\.\.)[ \t]*(?:\n|$)/);
  if(front&&/^[\w.-]+:(\s|$)/m.test(front[1])){
    const rows=[];
    for(const line of front[1].split("\n")){
      const row=line.match(/^([\w.-]+):\s*(.*)$/);
      if(row)rows.push([row[1],row[2].replace(/^(["'])(.*)\1$/,"$2")]);
      else if(rows.length&&line.trim())rows.at(-1)[1]=(rows.at(-1)[1].replace(/^[|>][-+]?$/,"")+" "+line.trim()).trim();
    }
    blocks.push({kind:"meta",rows});text=text.slice(front[0].length);
  }
  let now=[],hidden=false,fence=null;
  const flush=()=>{const s=now.join("\n").replace(/^(\s*\n)+|\s+$/g,"");if(s)blocks.push({kind:"text",text:s});now=[];};
  const head=(level,title)=>{title=plain(title);const name=slug(title),n=slugs[name]=(slugs[name]??-1)+1;toc.push({level,title,slug:n?name+"-"+n:name,block:blocks.length});};
  const lines=text.split("\n");
  for(let i=0;i<lines.length;i++){
    let line=lines[i];
    if(fence?.quoted&&!/^\s*>/.test(line))fence=null;
    if(fence){
      const end=line.match(/^[\s>]*(`{3,}|~{3,})\s*$/);
      const closes=end&&end[1][0]===fence.mark[0]&&end[1].length>=fence.mark.length;
      if(fence.block){if(closes)blocks.push({kind:"code",lang:fence.lang,text:fence.lines.join("\n")});else fence.lines.push(line);}
      else now.push(line);
      if(closes)fence=null;
      continue;
    }
    if(hidden){const end=line.indexOf("-->");if(end<0)continue;hidden=false;line=line.slice(end+3);if(!line.trim())continue;}
    const open=line.match(/^(\s*(?:>\s*|[-*+]\s+|\d+[.)]\s+)*)(`{3,}|~{3,})\s*([^\s`]*)[^`]*$/);
    if(open){
      // Only a fence at the margin is a block of its own. One inside a list or a quote stays with it.
      fence={mark:open[2],lang:open[3].toLowerCase(),block:!open[1],quoted:open[1].includes(">"),lines:[]};
      if(fence.block)flush();else now.push(line);
      continue;
    }
    if(line.includes("<!--")){
      const shown=outside(line,part=>{const s=part.replace(/<!--.*?-->/g,""),at=s.indexOf("<!--");if(at<0)return s;hidden=true;return s.slice(0,at);});
      if(shown!==line&&!shown.trim())continue;
      line=shown;
    }
    if(/^ {0,3}\[[^\]^][^\]]*\]:\s+(<[^>]*>|\S+)(\s+("[^"]*"|'[^']*'|\([^)]*\)))?\s*$/.test(line)){refs.push(line.trim());continue;}
    const note=line.match(/^ {0,3}>\s?\[!(\w+)\]\s*$/),name=note&&NOTES[note[1].toUpperCase()];
    if(name){
      const inner=[];
      while(/^ {0,3}>/.test(lines[i+1]||""))inner.push(outside(lines[++i].replace(/^ {0,3}>\s?/,""),tidy));
      flush();blocks.push({kind:"note",type:note[1].toUpperCase(),name,text:inner.join("\n").trim()});
      continue;
    }
    const atx=line.match(/^ {0,3}(#{1,6})(?:\s+(.*?))?(?:\s+#+)?\s*$/);
    const under=!atx&&/^[^\s>#|*+\-\d]/.test(line)&&/^\s*$|^ {0,3}#{1,6}\s/.test(lines[i-1]||"")&&(lines[i+1]||"").match(/^(=+|--+)\s*$/);
    if(atx||under){flush();head(atx?atx[1].length:under[1][0]==="="?1:2,(atx?atx[2]:line)||"");now.push(outside(line,tidy));if(under)now.push(lines[++i]);continue;}
    // Text at the margin after an empty line starts anew; a list goes on with its next item.
    if(fine&&now.length&&!(lines[i-1]||"").trim()&&/^\S/.test(line)&&!/^([-*+]|\d+[.)])\s/.test(line))flush();
    now.push(outside(line,tidy));
  }
  if(fence?.block)blocks.push({kind:"code",lang:fence.lang,text:fence.lines.join("\n")});
  flush();
  if(refs.length)for(const b of blocks)if((b.kind==="text"||b.kind==="note")&&b.text.includes("["))b.tail="\n\n"+refs.join("\n");
  return {blocks,toc};
}

/** What a reader sees of Markdown, and where each letter is in the source: a search passes over markup and the ends of lines. */
function seen(source,code){
  let text="";const at=[];
  const skip=/\]\([^)]*\)|[`*]|~~|\[(?=[^\]]*\]\()|\\(?=\W)|<\/?[A-Za-z][\w-]*(?:\s[^<>]*)?\/?>/g;
  for(let i=0;i<source.length;){
    skip.lastIndex=i;const m=code?null:skip.exec(source),end=m?m.index:source.length;
    for(;i<end;i++){const c=source[i],gap=/\s/.test(c);if(gap&&(!text||text.at(-1)===" "))continue;text+=gap?" ":c;at.push(i);}
    if(m)i=m.index+m[0].length;
  }
  return {text,at};
}
/** Each place a word is at: the block, its range in the block's text, and how far down the block that is (0 to 1). */
export function find(blocks,query,most=500){
  const low=s=>{const l=s.toLowerCase();return l.length===s.length?l:s;},word=low(query.trim().replace(/\s+/g," ")),out=[];
  if(word)blocks.forEach((b,block)=>{
    if(b.kind==="meta")return;
    const {text,at}=seen(b.text,b.kind==="code"),all=low(text);
    for(let i=all.indexOf(word);i>=0&&out.length<most;i=all.indexOf(word,i+word.length)){
      const start=at[i];out.push({block,start,end:at[i+word.length-1]+1,down:b.text.length?start/b.text.length:0});
    }
  });
  return out;
}

/** Where a link leads: {url} on the web, {path} in the project with an optional heading, {heading} in this document, or {error}. */
export function target(relative,href){
  if(/^https?:\/\//i.test(href))return {url:href};
  if(/^[a-z][a-z\d+.-]+:/i.test(href)||/^(\/\/|\\)/.test(href))return {error:"Jenis tautan ini tidak dibuka: "+href.slice(0,80)};
  let [path,heading=""]=href.split("#");path=path.split("?")[0];
  try{path=decodeURIComponent(path);heading=decodeURIComponent(heading);}catch{}
  if(!path)return {heading};
  const parts=path.startsWith("/")?[]:relative.replace(/\\/g,"/").split("/").slice(0,-1);
  for(const p of path.replace(/\\/g,"/").split("/")){
    if(p===".."){if(!parts.length)return {error:"Di luar proyek: "+path};parts.pop();}
    else if(p&&p!==".")parts.push(p);
  }
  return {path:parts.join("/"),heading};
}

/** One block as an element. `o`: t (theme), id, link(url,cx), marks ([start,end,color] in the text) and code(block), which draws code its own way. */
export function draw(b,o){
  const t=o.t,text=(source,lead=0)=>{
    const view=TextView.markdown(o.id,source).selectable(true).on_link_click((url,cx)=>o.link(url,cx));
    for(const [start,end,color] of o.marks||[])view.highlight_range(lead+start,lead+end,color);
    return view;
  };
  if(b.kind==="meta")return v_flex().py(8).px(12).gap(3).rounded(6).border(1).border_color(t.border).text_size(12)
    .children(b.rows.map(([k,v])=>h_flex().items_start().gap(10).child(div().w(120).flex_none().truncate().text_color(t.dim).child(k)).child(div().flex_1().min_w(0).text_color(t.muted).child(v||"–"))));
  if(b.kind==="note"){
    const ink={TIP:t.done,WARNING:t.blocked,CAUTION:t.ansi1}[b.type]||t.working;
    return v_flex().pl(14).py(4).gap(4).border_l(3).border_color(ink).child(div().font_semibold().text_color(ink).child(b.name)).child(text(b.text+(b.tail||"")));
  }
  if(b.kind==="code"){
    const own=!o.marks?.length&&o.code?.(b);if(own)return own;
    const mark="`".repeat(Math.max(3,...(b.text.match(/`+/g)||[]).map(x=>x.length+1))),open=mark+b.lang+"\n";
    return text(open+b.text+"\n"+mark,open.length);
  }
  return text(b.text+(b.tail||""));
}
/** The space above a block, as Herdr's view leaves between the same parts of one text. */
export const space=(b,before)=>!before?0:b.kind==="text"&&/^ {0,3}#{1,6}\s/.test(b.text)?/^ {0,3}##?\s/.test(b.text)?28:20
  :before.kind==="text"&&/^ {0,3}#{1,6}\s[^\n]*$/.test(before.text)?7:10;
