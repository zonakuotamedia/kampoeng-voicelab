import asyncio, json, os, edge_tts
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VOICES = None

async def synth(text, voice, rate, pitch):
    c = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%", pitch=f"{pitch:+d}Hz")
    out = b""
    async for ch in c.stream():
        if ch["type"] == "audio":
            out += ch["data"]
    return out

HTML = """<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kampoeng VoiceLab</title><style>
*{box-sizing:border-box;margin:0}
body{font-family:system-ui,sans-serif;color:#eef;min-height:100vh;padding:20px 16px 60px;
background:radial-gradient(circle at 10% 0,rgba(109,40,217,0.67),transparent 45%),radial-gradient(circle at 90% 30%,rgba(6,182,212,0.67),transparent 40%),#0b0b1a}
.w{max-width:640px;margin:auto}
h1{font-size:30px;font-weight:800;background:linear-gradient(90deg,#c084fc,#22d3ee);-webkit-background-clip:text;color:transparent}
.sub{opacity:.6;margin:4px 0 18px}
.card{background:rgba(255,255,255,0.07);border:1px solid rgba(255,255,255,0.13);backdrop-filter:blur(14px);border-radius:22px;padding:16px;margin-bottom:14px}
textarea,input,select{width:100%;background:rgba(0,0,0,0.25);border:1px solid rgba(255,255,255,0.13);border-radius:14px;color:#fff;padding:12px;font-size:15px;outline:none}
textarea{min-height:130px;resize:vertical}
textarea:focus,input:focus{border-color:#a78bfa}
.row{display:flex;gap:8px;margin-bottom:10px}
.chip{flex:1;padding:9px;border-radius:99px;border:1px solid rgba(255,255,255,0.19);background:none;color:#fff;font-size:14px}
.chip.on{background:linear-gradient(90deg,#8b5cf6,#06b6d4);border-color:transparent}
#voices{display:grid;grid-template-columns:1fr 1fr;gap:8px;max-height:230px;overflow:auto}
.v{padding:12px;border-radius:14px;background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.09)}
.v small{display:block;opacity:.6;margin-top:3px}
.v.on{border-color:#22d3ee;background:rgba(34,211,238,0.13);box-shadow:0 0 16px rgba(34,211,238,0.33)}
label{display:flex;justify-content:space-between;font-size:14px;opacity:.85;margin:8px 0 2px}
input[type=range]{padding:0;accent-color:#a78bfa}
#go{width:100%;padding:16px;border:0;border-radius:18px;font-size:17px;font-weight:700;color:#fff;
background:linear-gradient(90deg,#8b5cf6,#ec4899,#06b6d4);box-shadow:0 8px 30px rgba(139,92,246,0.53)}
#go:disabled{opacity:.6}
.pl{display:flex;align-items:center;gap:14px;padding:6px 2px 14px}
#pp{flex:none;width:56px;height:56px;border-radius:50%;border:0;font-size:22px;color:#fff;
background:linear-gradient(135deg,#8b5cf6,#ec4899);box-shadow:0 6px 22px rgba(236,72,153,0.53);padding-left:3px}
#pp:active{transform:scale(.93)}
.mid{flex:1;min-width:0}
#wave{display:flex;align-items:center;gap:3px;height:44px;cursor:pointer}
#wave i{flex:1;border-radius:99px;background:rgba(255,255,255,0.2);transition:background .15s}
#wave i.f{background:linear-gradient(180deg,#22d3ee,#a78bfa)}
.tm{display:flex;justify-content:space-between;font-size:12px;opacity:.6;margin-top:6px}
#dl{display:block;text-align:center;padding:12px;border-radius:14px;border:1px solid #22d3ee;color:#22d3ee;text-decoration:none}
</style></head><body><div class="w">
<h1>🎙️ Kampoeng VoiceLab</h1><p class="sub">Teks jadi suara, langsung mudah dan tanpa ribet</p>
<div class="card"><textarea id="t" placeholder="Ketik teks di sini…" oninput="c.textContent=this.value.length+' karakter'"></textarea>
<small id="c" style="opacity:.5">0 karakter</small></div>
<div class="card">
<div class="row"><button class="chip on" onclick="G('all',this)">Semua</button>
<button class="chip" onclick="G('Female',this)">♀ Perempuan</button>
<button class="chip" onclick="G('Male',this)">♂ Laki-laki</button></div>
<div class="row"><select id="lang" onchange="R()"></select><input id="q" placeholder="Cari nama…" oninput="R()"></div>
<div id="voices"></div></div>
<div class="card">
<label>Kecepatan <span id="rv">0%</span></label>
<input type="range" id="rate" min="-50" max="100" value="0" oninput="rv.textContent=this.value+'%'">
<label>Nada <span id="pv">0Hz</span></label>
<input type="range" id="pitch" min="-50" max="50" value="0" oninput="pv.textContent=this.value+'Hz'"></div>
<button id="go" onclick="gen()">✨ Buat Suara</button>
<div class="card" id="out" hidden style="margin-top:14px">
<div class="pl"><button id="pp" onclick="tog()">▶</button>
<div class="mid"><div id="wave"></div>
<div class="tm"><span id="cu">0:00</span><span id="du">0:00</span></div></div></div>
<audio id="a" hidden></audio>
<a id="dl">⬇ Unduh MP3</a></div></div>
<script>
let V=[],g='all',sel=null;
const $=s=>document.querySelector(s);
const A=$('#a'),W=$('#wave');
W.innerHTML=Array.from({length:34},()=>`<i style="height:${20+Math.random()*80}%"></i>`).join('');
const fmt=s=>isFinite(s)?Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0'):'0:00';
function tog(){A.paused?A.play():A.pause()}
A.onplay=()=>$('#pp').textContent='⏸';
A.onpause=()=>$('#pp').textContent='▶';
A.ondurationchange=()=>$('#du').textContent=fmt(A.duration);
A.ontimeupdate=()=>{
 const p=isFinite(A.duration)&&A.duration?A.currentTime/A.duration:0;
 $('#cu').textContent=fmt(A.currentTime);
 [...W.children].forEach((b,i)=>b.classList.toggle('f',i/W.children.length<p));
};
W.onclick=e=>{const r=W.getBoundingClientRect();
 if(isFinite(A.duration))A.currentTime=(e.clientX-r.left)/r.width*A.duration};
$('#dl').onclick=e=>{if(window.App&&App.saveMp3){e.preventDefault();const f=new FileReader();f.onload=()=>App.saveMp3(f.result.split(',')[1],sel+'.mp3');f.readAsDataURL(window.LB)}};
fetch('/voices').then(r=>r.json()).then(d=>{V=d;
 const L=[...new Set(V.map(v=>v.l))].sort();
 $('#lang').innerHTML=L.map(l=>`<option ${l=='id-ID'?'selected':''}>${l}</option>`).join('');
 sel=(V.find(v=>v.l=='id-ID')||V[0]).s;R();});
function G(x,b){g=x;document.querySelectorAll('.chip').forEach(c=>c.classList.remove('on'));b.classList.add('on');R()}
function P(s){sel=s;R()}
function R(){
 const q=$('#q').value.toLowerCase(),l=$('#lang').value;
 const f=V.filter(v=>v.l==l&&(g=='all'||v.g==g)&&v.n.toLowerCase().includes(q));
 $('#voices').innerHTML=f.map(v=>`<div class="v ${v.s==sel?'on':''}" onclick="P('${v.s}')"><b>${v.n}</b><small>${v.g=='Female'?'♀ Perempuan':'♂ Laki-laki'}</small></div>`).join('')||'<p>Tidak ada suara</p>';
}
async function gen(){
 const t=$('#t').value.trim();
 if(!t)return alert('Isi teks dulu');
 const b=$('#go');b.disabled=true;b.textContent='Memproses…';
 try{
  const r=await fetch('/tts',{method:'POST',body:JSON.stringify({text:t,voice:sel,rate:+$('#rate').value,pitch:+$('#pitch').value})});
  if(!r.ok)throw new Error(await r.text());
  const bl=await r.blob();window.LB=bl;const u=URL.createObjectURL(bl);
  $('#out').hidden=false;
  A.src=u;A.play();$('#dl').href=u;$('#dl').download=sel+'.mp3';
 }catch(e){alert('Gagal: '+e.message)}
 b.disabled=false;b.textContent='✨ Buat Suara';
}
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global VOICES
        if self.path == "/voices":
            try:
                if VOICES is None:
                    raw = asyncio.run(edge_tts.list_voices())
                    VOICES = [{"s": v["ShortName"], "g": v["Gender"], "l": v["Locale"],
                               "n": v["ShortName"].split("-", 2)[2].replace("Neural", "")}
                              for v in raw]
                self.send(200, json.dumps(VOICES).encode(), "application/json")
            except Exception as e:
                self.send(500, str(e).encode(), "text/plain")
        else:
            self.send(200, HTML.encode(), "text/html; charset=utf-8")

    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            d["text"] = d["text"][:3000]
            audio = asyncio.run(synth(d["text"], d["voice"], d["rate"], d["pitch"]))
            self.send(200, audio, "audio/mpeg")
        except Exception as e:
            self.send(500, str(e).encode(), "text/plain")

print("Buka di browser: http://localhost:8000  (Ctrl+C untuk berhenti)")
ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8000))), H).serve_forever()
