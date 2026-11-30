"""Render turntable frames from a FOB 3D page (headless Chrome, SwiftShader). Usage: render_frames.py page.html out.json"""
import sys, json, math
from playwright.sync_api import sync_playwright
src, out = sys.argv[1], sys.argv[2]
s = open(src).read()
# expose internals for the renderer
s = s.replace("const loop=t=>{", "window.__fob={cam,ctl,R,S,setView,get:()=>cv};const loop=t=>{")
s = s.replace("R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true})", "R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:true})")
open('/tmp/tt/render.html', 'w').write(s)
N = 30
views = {"2": "watch", "1": "case", "3": "layers", "4": "back"}
frames = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--use-angle=swiftshader'])
    pg = b.new_page(viewport={'width': 900, 'height': 720}, device_scale_factor=1)
    pg.on('pageerror', lambda e: print('PAGEERROR', e))
    pg.goto('file:///tmp/tt/render.html'); pg.wait_for_timeout(2500)
    pg.add_style_tag(content='.head,.bar,.notes-btn,aside{display:none!important}')
    for key, name in views.items():
        pg.evaluate(f"__fob.setView({key}); __fob.ctl.autoRotate=false")
        pg.wait_for_timeout(2600)
        n = N if name != "back" else 12
        RAD, TZ = (285, 38) if name == 'layers' else (165, 0)
        fr = []
        for i in range(n):
            a = 2*math.pi*i/n
            url = pg.evaluate(f"""() => {{ const f=__fob, t=f.ctl.target.clone(), r={RAD}, el=0.82; t.z+={TZ};
                f.cam.position.set(t.x + r*Math.cos(el)*Math.sin({a}+0.6), t.y - r*Math.cos(el)*Math.cos({a}+0.6), t.z + r*Math.sin(el));
                f.cam.lookAt(t); f.ctl.update(); f.R.render(f.S, f.cam); return f.get().toDataURL('image/webp', 0.82); }}""")
            fr.append(url)
        frames[name] = fr
        print(name, n, sum(len(u) for u in fr)//1024, 'KB')
    b.close()
json.dump(frames, open(out, 'w'))
