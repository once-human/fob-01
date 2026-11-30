"""Build the FOB-01 site: live 3D where the browser can really draw it, pre-rendered 360 frames otherwise.
Usage: build_site.py <rev.json> <frames.json> <template.pdf name> <out index.html> <out 3d.html>"""
import sys, json, re, html as H
rev_json, frames_json, pdf_name, out_index, out_3d = sys.argv[1:6]
D = json.load(open(rev_json))
REV = re.search(r'rev([A-Z])', rev_json).group(1)
base = open('/home/claude/fob_case/fob-01-revE-3d.html').read()      # carries three.js + OrbitControls inline + the 3D script
scripts = re.findall(r'<script>(.*?)</script>', base, re.S)
three_js, orbit_js, main = scripts[0], scripts[1], scripts[-1]

# ---- adapt the 3D script for rev F ----
a = main.index('const D={"layers"') + len('const D='); b = main.index(';\nconst cv=', a)
main = main[:a] + json.dumps(D) + main[b:]
main = main.replace("let R;try{R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true})}catch(e){document.querySelector('.sub').textContent='3D needs WebGL, which this viewer has turned off. Try opening the page in Chrome.';throw e}",
                    "const R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:true});")
# front print: no orange arc; a charcoal hairline 1.0 inside the dish
main = re.sub(r"\n const\[cx,cy\]=P\(X1\+SR-[\d.]+,BY\);g\.strokeStyle='#ff5a1f';.*?g\.stroke\(\)\}\);",
              "\n const hl=[];for(let k=0;k<=60;k++){const y=4-22+36*k/60,H=y>=4?14:22,f=Math.cos(Math.PI/2*Math.min(1,Math.abs(y-4)/H))**2;if(f>0.04)hl.push(P(X1-1.5-1.4*f-1.0,y))}"
              "g.strokeStyle='#3d3e44';g.lineWidth=.2*K;g.beginPath();hl.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.stroke()});", main, flags=re.S)
main = main.replace("const X1=24.2,", f"const X1={D['x1']},")
# back print: TAP over the tag well, serial lower
main = main.replace("const[a,b]=P(-4,6);", "const[a,b]=P(-3,2);").replace("txt(g,P,4,6,'TAP'", "txt(g,P,4.5,2,'TAP'")
main = main.replace("txt(g,P,0,-6,'SN 0001'", "txt(g,P,0,-14,'SN 0001'").replace(f"txt(g,P,0,-9,'PROTO REV E'", f"txt(g,P,0,-17,'PROTO REV {REV}'")
# the watch's own button hides behind the key; add the captive key (flange + orange cap) to L6's group
main = main.replace("watch.add(btn);", "btn.visible=false;watch.add(btn);")
key = f"""
const l6=parts[D.layers.findIndex(l=>l.name=='L6')];const KZ=7.8-D.layers.find(l=>l.name=='L6').z;
const flange=new THREE.Mesh(new THREE.BoxGeometry(0.8,{D['key']['flange'][0]},{D['key']['flange'][1]}),new THREE.MeshStandardMaterial({{color:0x2b2c30,roughness:.85}}));
flange.position.set({D['key']['fx']},{D['btn_y']},KZ);l6.grp.add(flange);
const cap=new THREE.Mesh(new THREE.BoxGeometry(2.0,{D['key']['cap'][0]},{D['key']['cap'][1]}),[new THREE.MeshStandardMaterial({{color:0xff5a1f,roughness:.8}}),new THREE.MeshStandardMaterial({{color:0x2b2c30,roughness:.85}}),M.char_card,M.char_card,M.char_card,M.char_card]);
cap.position.set({D['key']['cx']},{D['btn_y']},KZ);cap.castShadow=true;l6.grp.add(cap);
"""
main = main.replace("const rr=(w,h,r)=>", key + "const rr=(w,h,r)=>", 1)
# standalone live-3D page (also used to render the 360 frames)
page3d = base[:base.rindex('<script>')] + '<script>' + main + '</script></body></html>'
page3d = page3d.replace('and a ring that grows out of the top, with a side gate below where it hangs.', 'a long thumb dish with an orange key you find by feel, and a ring that grows out of the top.').replace('FOB-01 · rev E', f'FOB-01 · rev {REV}').replace('FOB-01 rev E', f'FOB-01 rev {REV}')
page3d = re.sub(r'<b>[\d.]+ × [\d.]+ × [\d.]+ mm</b>', f"<b>{D['size'][0]} × {D['size'][1]} × {D['size'][2]} mm</b>", page3d)
open(out_3d, 'w').write(page3d)
import os
if not os.path.exists(frames_json): print('3d only'); sys.exit(0)
# UI is driven by the page controller, not by this script
main = main.replace("document.querySelectorAll('.bar button').forEach(b=>b.onclick=()=>setView(+b.dataset.v));", "")
main = main.replace("addEventListener('keydown',e=>{if(['1','2','3','4'].includes(e.key))setView(+e.key)});setView(2);", "setView(2);window.__set3D=setView;")
main = re.sub(r"const nb=document\.getElementById\('nb'\),notes=document\.getElementById\('notes'\);\s*nb\.onclick=.*?;\n", "", main)
main = main.replace("const loop=t=>{", "const loop=t=>{if(window.__stop3D)return;")
# probe: did it actually draw? (some viewers expose WebGL but render nothing)
main = main.replace("requestAnimationFrame(loop);\n}", """requestAnimationFrame(loop);
setTimeout(()=>{try{const gl=R.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight,p=new Uint8Array(4);let hit=0;
 for(let i=1;i<10;i++)for(let j=1;j<10;j++){gl.readPixels(Math.floor(w*i/10),Math.floor(h*j/10),1,1,gl.RGBA,gl.UNSIGNED_BYTE,p);if(p[3]>0)hit++}
 if(!hit)window.__fallback('nothing drawn')}catch(e){window.__fallback(e)}},1600);
}""")
main = "window.__start3D=function(){try{" + main + "}catch(e){window.__fallback(e)}};"

# ---- page ----
idx = open('/home/claude/fob-01/site/index.html').read()          # rev E turntable page: head, styles, review drawer
F = json.load(open(frames_json))
fa = idx.index('<script id="frames" type="application/json">') + len('<script id="frames" type="application/json">'); fb = idx.index('</script>', fa)
idx = idx[:fa] + json.dumps(F) + idx[fb:]
# buttons carry numbers (1 case, 2 case+watch, 3 layers, 4 back) for both renderers
idx = idx.replace('<button data-v="watch" class="on"><kbd>1</kbd>Case + watch</button><button data-v="case"><kbd>2</kbd>Case</button><button data-v="layers"><kbd>3</kbd>Layers</button><button data-v="back"><kbd>4</kbd>Back</button>',
                  '<button data-v="2" class="on"><kbd>1</kbd>Case + watch</button><button data-v="1"><kbd>2</kbd>Case</button><button data-v="3"><kbd>3</kbd>Layers</button><button data-v="4"><kbd>4</kbd>Back</button>')
idx = idx.replace('<div id="stage" aria-label="FOB-01, drag to turn">', '<canvas id="c" style="position:fixed;inset:0;width:100%;height:100%;display:none;touch-action:none"></canvas><div id="stage" aria-label="FOB-01, drag to turn" style="display:none">')
# replace the turntable controller with one that picks the renderer
ctrl = r"""<script>
{
const F=JSON.parse(document.getElementById('frames').textContent);
const NAME={1:'case',2:'watch',3:'layers',4:'back'};
const img=document.getElementById('v'),stage=document.getElementById('stage'),cv=document.getElementById('c'),hint=document.querySelector('.hint'),mode=document.getElementById('mode');
let live=false,view=2,pos=0,auto=true,drag=null,last=0,tt=false;
const mark=v=>document.querySelectorAll('.bar button').forEach(b=>b.classList.toggle('on',+b.dataset.v==v));
const show=()=>{const fr=F[NAME[view]];img.src=fr[((Math.round(pos)%fr.length)+fr.length)%fr.length]};
const setView=v=>{view=v;mark(v);if(live&&window.__set3D)window.__set3D(v);else show()};
document.querySelectorAll('.bar button').forEach(b=>b.onclick=()=>setView(+b.dataset.v));
addEventListener('keydown',e=>{const m={'1':2,'2':1,'3':3,'4':4}[e.key];if(m)setView(m);if(!live&&e.key=='ArrowLeft'){auto=false;pos--;show()}if(!live&&e.key=='ArrowRight'){auto=false;pos++;show()}});
const startImages=()=>{if(tt)return;tt=true;
 stage.addEventListener('pointerdown',e=>{drag={x:e.clientX,p:pos};auto=false;stage.setPointerCapture(e.pointerId)});
 stage.addEventListener('pointermove',e=>{if(!drag)return;pos=drag.p-(e.clientX-drag.x)/18;show()});
 const end=()=>{drag=null};stage.addEventListener('pointerup',end);stage.addEventListener('pointercancel',end);
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const tick=t=>{if(!live&&auto&&!reduce&&t-last>90){pos+=1;last=t;show()}requestAnimationFrame(tick)};
 Object.values(F).flat().forEach(u=>{const i=new Image();i.src=u});requestAnimationFrame(tick)};
const useImages=()=>{live=false;window.__stop3D=true;cv.style.display='none';stage.style.display='grid';hint.textContent='Drag to turn';mode.textContent='Try live 3D';startImages();setView(view)};
const useLive=()=>{live=true;window.__stop3D=false;stage.style.display='none';cv.style.display='block';hint.textContent='Drag to orbit · scroll to zoom';mode.textContent='Rendered images';
 if(!window.__started){window.__started=true;window.__start3D()}else if(window.__set3D)window.__set3D(view)};
window.__fallback=why=>{console.log('[fob] live 3D unavailable, showing renders:',why);useImages()};
mode.onclick=()=>live?useImages():useLive();
const canGL=(()=>{try{const c=document.createElement('canvas');return !!(c.getContext('webgl2')||c.getContext('webgl'))}catch(e){return false}})();
if(canGL)useLive();else useImages();
const nb=document.getElementById('nb'),notes=document.getElementById('notes');
nb.onclick=()=>{const o=notes.classList.toggle('open');nb.setAttribute('aria-expanded',o);nb.textContent=o?'Close':'Design review'};
}
</script>"""
s = idx.index('<script>\n{\nconst F=JSON.parse'); e = idx.index('</script>', s) + len('</script>')
idx = idx[:s] + "<script>" + three_js + "</script><script>" + orbit_js + "</script><script>" + main + "</script>" + ctrl + idx[e:]
idx = idx.replace('<div class="top"><a href="print/', '<div class="top"><button id="mode">Rendered images</button><a href="print/')
open(out_index, 'w').write(idx)
print('index', len(idx)//1024, 'KB')
