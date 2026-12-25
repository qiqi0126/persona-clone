# -*- coding: utf-8 -*-
"""draft_panel.py - 草稿面板（只生成，不发送）
访问 http://127.0.0.1:8099/
"""
import io
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import draft_cli
import reply_engine

ROOT = reply_engine.ROOT
PORT = int(os.environ.get('PERSONA_PANEL_PORT', '8099'))
LOCK_PORT = int(os.environ.get('PERSONA_PANEL_LOCK_PORT', '47892'))
LOG = os.path.join(ROOT, 'data', 'drafts.jsonl')
STOP = os.path.join(ROOT, 'STOP')
STATE = os.path.join(ROOT, 'data', 'shadow_state.json')

PAGE = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>文字分身（草稿模式）</title>
<style>
 body{font-family:system-ui,'Microsoft YaHei',sans-serif;max-width:860px;margin:0 auto;padding:16px;background:#f5f6f8}
 h1{font-size:20px} .sub{color:#888;font-size:13px}
 #ctx{border:1px solid #ddd;border-radius:8px;padding:8px;background:#fff;max-height:420px;overflow:auto;font-size:14px}
 .me{color:#0b6b3a}.friend{color:#333}
 .msg{padding:3px 0;border-bottom:1px dashed #eee}
 .item{padding:10px;border:1px solid #ddd;border-radius:8px;margin:8px 0;background:#fff}
 .item .who{font-weight:bold;color:#555}
 input.text{width:100%;box-sizing:border-box;padding:8px;margin:8px 0;font-size:14px}
 button{padding:8px 16px;font-size:15px;border:0;border-radius:8px;background:#2b6cb0;color:#fff;cursor:pointer}
 button:disabled{opacity:.5} pre{white-space:pre-wrap;background:#fff;padding:10px;border:1px solid #ddd;border-radius:8px}
</style></head><body>
<h1>文字分身（草稿模式）</h1>
<div class="sub">只生成候选回复，不会自动发送。数据保存在本机。</div>
<div id="ctx">加载中...</div>
<input id="extra" class="text" placeholder="可选：对方刚说的一句（不填就用最近记录）">
<button id="btn" onclick="gen()">生成回复</button>
<button onclick="setRun(false)" style="background:#b03a2e">暂停自动回复</button>
<button onclick="setRun(true)" style="background:#2e6b3a">恢复自动回复</button>
<span id="runstate" class="sub" style="margin-left:8px"></span>
<h3>候选</h3>
<div id="out"><span class="sub">还没生成</span></div>
<script>
function esc(s){return s.replace(/[&<>]/g, function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})}
async function load(){
  try{
    const r=await fetch('/api/context'); const j=await r.json();
    document.getElementById('ctx').innerHTML=j.messages.map(m=>'<div class="msg '+m.from+'">'+esc(m.ts.slice(5,16))+' '+(m.from=='me'?'我':'对方')+': '+esc(m.text)+'</div>').join('');
    document.getElementById('ctx').scrollTop=999999;
  }catch(e){document.getElementById('ctx').textContent='加载失败 '+e;}
}
async function gen(){
  const b=document.getElementById('btn'); b.disabled=true; b.textContent='生成中...';
  try{
    const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:document.getElementById('extra').value})});
    const j=await r.json();
    let h='';
    if(j.error){h='<pre>'+esc(j.error)+'</pre>';}
    else {h='<div class="item"><div class="who">'+(j.handoff?'⚠ 转交本人':'建议回复')+'</div>'+ (j.messages||[]).map(x=>'<div>'+esc(x)+'</div>').join('') + '<div class="sub">confidence: '+j.confidence+'</div></div>';}
    document.getElementById('out').innerHTML=h;
    document.getElementById('extra').value='';
  }catch(e){document.getElementById('out').textContent='失败 '+e;}
  b.disabled=false; b.textContent='生成回复';
}
async function refreshState(){
  try{const j=await (await fetch('/api/state')).json(); document.getElementById('runstate').textContent=(j.stop?'⛔ 已暂停':'✅ 自动回复运行中');}
  catch(e){document.getElementById('runstate').textContent='';}
}
async function setRun(go){
  await fetch(go?'/api/resume':'/api/stop',{method:'POST'});
  refreshState();
}
load(); refreshState();
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype='application/json; charset=utf-8'):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/' or self.path.startswith('/?'):
            self._send(200, PAGE, 'text/html; charset=utf-8')
        elif self.path == '/api/context':
            try:
                hist = draft_cli.latest_history(30)
                self._send(200, json.dumps({'messages': hist}, ensure_ascii=False))
            except Exception as e:
                self._send(500, json.dumps({'error': repr(e)[:200]}, ensure_ascii=False))
        elif self.path == '/api/state':
            try:
                st = json.load(io.open(STATE, encoding='utf-8'))
                st2 = {'stop': os.path.exists(STOP), 'takeover_until': st.get('takeover_until', 0),
                       'handled': len(st.get('handled_ids', [])), 'sent': len(st.get('sent_ids', []))}
                self._send(200, json.dumps(st2, ensure_ascii=False))
            except Exception as e:
                self._send(200, json.dumps({'stop': os.path.exists(STOP), 'error': repr(e)[:120]}))
        else:
            self._send(404, 'not found', 'text/plain')

    def do_POST(self):
        if self.path in ('/api/stop', '/api/resume'):
            try:
                os.makedirs(os.path.dirname(STOP), exist_ok=True)
                if self.path == '/api/stop':
                    io.open(STOP, 'w', encoding='utf-8').write('STOP')
                elif os.path.exists(STOP):
                    os.remove(STOP)
                self._send(200, json.dumps({'ok': True, 'stop': os.path.exists(STOP)}))
            except Exception as e:
                self._send(500, json.dumps({'error': repr(e)[:200]}))
            return
        if self.path != '/api/generate':
            self._send(404, 'not found', 'text/plain')
            return
        try:
            ln = int(self.headers.get('Content-Length', 0))
            raw = self.rfile.read(ln) if ln else b'{}'
            body = json.loads(raw.decode('utf-8') or '{}')
            text = (body.get('text') or '').strip()
            hist = draft_cli.latest_history(30)
            if text:
                hist.append({'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'epoch': int(time.time()),
                             'from': 'friend', 'text': text, 'types': ['text']})
            reply_engine.load_context()
            res = reply_engine.generate_reply(hist)
            try:
                os.makedirs(os.path.dirname(LOG), exist_ok=True)
                with io.open(LOG, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'extra': text,
                                        'last': hist[-1]['text'][:80], 'result': res}, ensure_ascii=False) + '\n')
            except Exception:
                pass
            self._send(200, json.dumps(res, ensure_ascii=False))
        except Exception as e:
            self._send(500, json.dumps({'error': repr(e)[:300]}, ensure_ascii=False))


if __name__ == '__main__':
    import socket
    _lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        _lock.bind(('127.0.0.1', LOCK_PORT))
        _lock.listen(1)
    except OSError:
        print('another draft_panel already running -> exit')
        raise SystemExit(0)
    ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()