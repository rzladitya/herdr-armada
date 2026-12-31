"""A scripted stand-in for the model API on this computer: no login, no quota. reply(request) returns content blocks."""
import json,threading,uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

KEEP={"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","PROGRAMFILES","PROGRAMFILES(X86)","SYSTEMDRIVE"}

def use(name,**args):return dict(type="tool_use",name=name,id="toolu_"+uuid.uuid4().hex,input=args)
def say(text):return dict(type="text",text=text)
def results(req):return [b for m in req["messages"] if isinstance(m["content"],list) for b in m["content"] if b["type"]=="tool_result"]
def system(req):
    s=req.get("system") or ""
    return s if isinstance(s,str) else "".join(b.get("text","") for b in s if isinstance(b,dict))

@contextmanager
def serve(reply):
    class Local(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            if "/v1/messages" not in self.path:return self.send_error(404)
            req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "count_tokens" in self.path:
                self.send_response(200);self.end_headers();self.wfile.write(b'{"input_tokens":100}');return
            blocks=reply(req);usage={"input_tokens":100,"output_tokens":20}
            msg=dict(type="message",role="assistant",id="msg_"+uuid.uuid4().hex,model=req["model"],content=[],usage=usage,stop_reason=None,stop_sequence=None)
            reason="tool_use" if blocks[0]["type"]=="tool_use" else "end_turn"
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream" if req.get("stream") else "application/json")
            self.end_headers()
            if not req.get("stream"):
                msg.update(content=blocks,stop_reason=reason);self.wfile.write(json.dumps(msg).encode());return
            def emit(kind,**data):self.wfile.write(("event: "+kind+"\ndata: "+json.dumps(dict(type=kind,**data))+"\n\n").encode())
            emit("message_start",message=msg)
            for i,b in enumerate(blocks):
                tool=b["type"]=="tool_use"
                emit("content_block_start",index=i,content_block=dict(b,input={}) if tool else say(""))
                emit("content_block_delta",index=i,delta=dict(type="input_json_delta",partial_json=json.dumps(b["input"])) if tool else dict(type="text_delta",text=b["text"]))
                emit("content_block_stop",index=i)
            emit("message_delta",delta=dict(stop_reason=reason,stop_sequence=None),usage=usage)
            emit("message_stop")
    with ThreadingHTTPServer(("127.0.0.1",0),Local) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:yield "http://127.0.0.1:"+str(srv.server_port)
        finally:srv.shutdown()
