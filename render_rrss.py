#!/usr/bin/env python3
"""Creatividades RRSS Equinoccio Viajes (feed 3:4 1080x1440 + historia 9:16 1080x1920).

Uso:  python3 render_rrss.py piezas.json carpeta_salida
piezas.json:
{"piezas": [
  {"id": "of1", "tipo": "oferta",
   "foto_h": "/ruta/foto_horizontal.jpg", "foto_v": "/ruta/foto_vertical.jpg",
   "etiqueta": "Puente de diciembre",          # ocasión (opcional)
   "destino": "Berlín",                         # 1-3 palabras
   "subtitulo": "Mercados navideños al completo",
   "linea1": "5-8 diciembre · 4 días",          # fechas / duración
   "linea2": "Vuelo directo desde Bilbao",      # salida / lo esencial
   "precio": "695€", "precio_nota": "por persona"},   # admite \n para 2 líneas
  {"id": "c1", "tipo": "consejo",
   "foto_h": "...", "foto_v": "...",
   "kicker": "Curiosidades",                    # Consejo viajero, 10 imprescindibles...
   "titulo": "5 cosas que no debes perderte en Berlín en Navidad",
   "bajada": "Del vino caliente al mercado más bonito de la ciudad.",
   "cta": "Lee el artículo completo"}
]}
Genera <id>_feed.jpg y <id>_story.jpg. foto_v es opcional (usa foto_h recortada).
"""
import json, sys, pathlib, html
from playwright.sync_api import sync_playwright

KIT = pathlib.Path(__file__).resolve().parent
NAVY, YELLOW = "#172661", "#FCDE01"

CSS = f"""
@font-face {{ font-family: 'Bitter'; src: url('{(KIT/'fonts/Bitter.ttf').as_uri()}'); font-weight: 100 900; }}
@font-face {{ font-family: 'Inter'; src: url('{(KIT/'fonts/Inter-Regular.otf').as_uri()}'); font-weight: 400; }}
@font-face {{ font-family: 'Inter'; src: url('{(KIT/'fonts/Inter-Medium.otf').as_uri()}'); font-weight: 500; }}
@font-face {{ font-family: 'Inter'; src: url('{(KIT/'fonts/Inter-SemiBold.otf').as_uri()}'); font-weight: 600; }}
@font-face {{ font-family: 'Inter'; src: url('{(KIT/'fonts/Inter-Bold.otf').as_uri()}'); font-weight: 700; }}
@font-face {{ font-family: 'Inter'; src: url('{(KIT/'fonts/Inter-ExtraBold.otf').as_uri()}'); font-weight: 800; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ width:var(--w); height:var(--h); overflow:hidden; background:{NAVY}; font-family:'Inter',sans-serif; color:#fff; }}
.c {{ position:relative; width:var(--w); height:var(--h); overflow:hidden; }}
.photo {{ position:absolute; inset:0; background-size:cover; background-position:center; }}
.tag {{ position:absolute; right:64px; top:76px; background:{YELLOW}; color:{NAVY}; font-weight:800; font-size:26px;
        letter-spacing:.08em; text-transform:uppercase; padding:16px 26px; border-radius:999px; box-shadow:0 8px 24px rgba(0,0,0,.3); }}
/* línea del ecuador: 0° */
.eq {{ position:absolute; left:0; right:0; height:4px; background:{YELLOW}; }}
.eq span {{ position:absolute; right:64px; top:-40px; font:600 22px 'Inter'; letter-spacing:.2em; color:{YELLOW}; }}
.ticket {{ position:absolute; left:48px; right:48px; background:{NAVY}; border-radius:28px; display:flex;
          box-shadow:0 18px 50px rgba(0,0,0,.45);
          -webkit-mask: radial-gradient(circle 26px at var(--cut) 0, #0000 98%, #000) top/100% 51% no-repeat,
                        radial-gradient(circle 26px at var(--cut) 100%, #0000 98%, #000) bottom/100% 51% no-repeat; }}
.t-main {{ flex:1; padding:46px 44px 44px 52px; min-width:0; }}
.t-stub {{ width:var(--stub); padding:46px 30px 44px; border-left:4px dashed rgba(197,203,227,.45);
          display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center; }}
.lbl {{ font:600 22px 'Inter'; letter-spacing:.22em; text-transform:uppercase; color:#C5CBE3; }}
.dest {{ font-family:'Bitter'; font-weight:900; line-height:.95; margin:10px 0 12px; color:#fff; white-space:nowrap; }}
.sub {{ font:600 32px/1.2 'Inter'; color:{YELLOW}; margin-bottom:22px; }}
.ln {{ font:500 28px/1.45 'Inter'; color:#E9EBF3; display:flex; gap:14px; align-items:center; }}
.ln i {{ font-style:normal; color:{YELLOW}; width:30px; text-align:center; }}
.price {{ font-family:'Bitter'; font-weight:900; color:{YELLOW}; line-height:1; margin:10px 0 6px; white-space:nowrap; }}
.pnote {{ font:500 22px/1.3 'Inter'; color:#C5CBE3; }}
.foot {{ position:absolute; left:0; right:0; text-align:center; font:600 26px 'Inter'; letter-spacing:.06em; color:#fff; }}
.foot b {{ color:{YELLOW}; font-weight:700; }}
.kicker {{ display:inline-block; background:{YELLOW}; color:{NAVY}; font:800 26px 'Inter'; letter-spacing:.12em;
          text-transform:uppercase; padding:14px 24px; border-radius:10px; }}
.title {{ font-family:'Bitter'; font-weight:800; line-height:1.06; color:#fff; margin:30px 0 22px; }}
.title em {{ font-style:normal; color:{YELLOW}; }}
.bajada {{ font:500 32px/1.4 'Inter'; color:#C5CBE3; }}
.cta {{ display:inline-flex; align-items:center; gap:16px; font:700 28px 'Inter'; color:{NAVY}; background:#fff;
       padding:20px 30px; border-radius:999px; }}
.cta span {{ color:{NAVY}; font-size:30px; }}
.mer {{ position:absolute; inset:0; opacity:.07;
       background-image: repeating-linear-gradient(90deg, #fff 0 2px, transparent 2px 120px),
                         repeating-linear-gradient(0deg, #fff 0 2px, transparent 2px 120px); }}
"""

DEST_JS = """
() => {
  const el = document.querySelector('[data-fit]'); if (!el) return;
  const W = el.parentElement.clientWidth - parseFloat(getComputedStyle(el.parentElement).paddingLeft) - parseFloat(getComputedStyle(el.parentElement).paddingRight) - 12;
  const fits = () => { const r=document.createRange(); r.selectNodeContents(el); const rw=r.getBoundingClientRect().width; return rw <= W && el.scrollWidth <= W + 12; };
  el.style.whiteSpace='nowrap'; let s=150; el.style.fontSize=s+'px';
  while (s > 84 && !fits()) { s-=2; el.style.fontSize=s+'px'; }
  if (fits()) return;
  // dos líneas como máximo
  el.style.whiteSpace='normal'; el.style.lineHeight='1'; s=110; el.style.fontSize=s+'px';
  const lines = () => Math.round(el.getBoundingClientRect().height / s);
  const wordsFit = () => { const sp=el.innerHTML; return true; };
  while (s > 40 && (lines() > 2 || el.scrollWidth > W + 12 || [...el.textContent.split(' ')].some(w => { const t=document.createElement('span'); t.style.cssText='position:absolute;visibility:hidden;white-space:nowrap;font:inherit'; t.textContent=w; el.appendChild(t); const ww=t.getBoundingClientRect().width; t.remove(); return ww > W; }))) { s-=2; el.style.fontSize=s+'px'; }
}
"""

TITLE_JS = """
([maxPx, minPx, maxH]) => {
  const el = document.querySelector('[data-fitt]'); if (!el) return;
  let s = maxPx; el.style.fontSize = s + 'px';
  while (s > minPx && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > maxH)) { s -= 2; el.style.fontSize = s + 'px'; }
}
"""

FIT_JS = """
([sel, maxPx, minPx, maxW, maxH]) => {
  for (const el of document.querySelectorAll(sel)) {
    if (!el.querySelector(':scope > .fitspan')) { const sp=document.createElement('span'); sp.className='fitspan'; sp.style.display='inline-block'; sp.style.whiteSpace=getComputedStyle(el).whiteSpace; while (el.firstChild) sp.appendChild(el.firstChild); el.appendChild(sp); if (!maxH) { sp.style.whiteSpace='nowrap'; } }
    const sp = el.querySelector(':scope > .fitspan');
    const W = (maxW || el.clientWidth) - 12;
    let s = maxPx; el.style.fontSize = s + 'px';
    const tooBig = () => sp.getBoundingClientRect().width > W || el.scrollWidth > W + 12 || (maxH && el.scrollHeight > maxH)
      || [...sp.querySelectorAll('*'), sp].some(n => n.scrollWidth > W + 12);
    while (s > minPx && tooBig()) { s -= 2; el.style.fontSize = s + 'px'; }
  }
}
"""

def esc(s): return html.escape(s or "")

def emph(title):
    # *texto* -> resaltado en amarillo
    t = esc(title); out, on = "", False
    for part in t.split("*"):
        out += (f"<em>{part}</em>" if on else part); on = not on
    return out

def oferta(p, fmt):
    feed = fmt == "feed"
    w, h = 1080, (1440 if feed else 1920)
    foto = p.get("foto_v") if (not feed and p.get("foto_v")) else p["foto_h"]
    stub = 300
    tk_bottom = 120 if feed else 400
    eq_top = h - (560 if feed else 820)
    tag = f'<div class="tag">{esc(p.get("etiqueta"))}</div>' if p.get("etiqueta") else ""
    l2 = f'<div class="ln"><i>✈</i>{esc(p.get("linea2"))}</div>' if p.get("linea2") else ""
    foot_top = h - (78 if feed else 320)
    return w, h, f"""
<div class="c" style="--w:{w}px;--h:{h}px">
  <div class="photo" style="background-image:url('{pathlib.Path(foto).resolve().as_uri()}')"></div>
  <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(23,38,97,.55) 0%,rgba(23,38,97,0) 22%,rgba(23,38,97,0) 45%,rgba(23,38,97,.92) 78%,{NAVY} 100%)"></div>
  {tag}
  <div class="ticket" style="bottom:{tk_bottom}px;--cut:calc(100% - {stub}px);--stub:{stub}px">
    <div class="t-main">
      <div class="lbl">Destino</div>
      <div class="dest" data-fit>{esc(p['destino'])}</div>
      <div class="sub">{esc(p.get('subtitulo'))}</div>
      <div class="ln"><i>◷</i>{esc(p.get('linea1'))}</div>
      {l2}
    </div>
    <div class="t-stub">
      <div class="lbl">Desde</div>
      <div class="price" data-fitp>{esc(p['precio'])}</div>
      <div class="pnote">{esc(p.get('precio_nota') or 'por persona').replace(chr(10), '<br>')}</div>
    </div>
  </div>
  <div class="foot" style="top:{foot_top}px">equinoccioviajes.com · <b>{'Enlace en bio' if feed else 'Reserva tu plaza'}</b></div>
</div>"""

def consejo(p, fmt):
    feed = fmt == "feed"
    w, h = 1080, (1440 if feed else 1920)
    foto = p.get("foto_v") if (not feed and p.get("foto_v")) else p["foto_h"]
    ph = 700 if feed else 1060
    top_pad = ph + 70
    bajada = f'<div class="bajada">{esc(p.get("bajada"))}</div>' if p.get("bajada") else ""
    cta_top = h - (150 if feed else 380)
    return w, h, f"""
<div class="c" style="--w:{w}px;--h:{h}px">
  <div class="mer"></div>
  <div class="photo" style="bottom:auto;height:{ph}px;background-image:url('{pathlib.Path(foto).resolve().as_uri()}')"></div>
  <div style="position:absolute;left:0;right:0;top:0;height:{ph}px;background:linear-gradient(180deg,rgba(23,38,97,.5) 0%,rgba(23,38,97,0) 30%,rgba(23,38,97,0) 70%,rgba(23,38,97,.6) 100%)"></div>
  <div class="eq" style="top:{ph}px"></div>
  <div style="position:absolute;left:64px;right:64px;top:{top_pad}px">
    <div class="kicker">{esc(p.get('kicker') or 'Consejo viajero')}</div>
    <div class="title" data-fitt>{emph(p['titulo'])}</div>
    {bajada}
  </div>
  <div style="position:absolute;left:64px;top:{cta_top}px" class="cta">{esc(p.get('cta') or 'Lee el artículo completo')} <span>→</span></div>
  <div class="foot" style="top:{cta_top+30}px;left:auto;right:64px;text-align:right;font-size:24px;color:#C5CBE3">{'Enlace en bio' if feed else 'equinoccioviajes.com'}</div>
</div>""", (h - top_pad - (230 if feed else 470))

def main():
    spec = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for p in spec["piezas"]:
            for fmt in ("feed", "story"):
                maxh = None
                if p["tipo"] == "oferta":
                    w, h, body = oferta(p, fmt)
                else:
                    w, h, body, maxh = consejo(p, fmt)
                pg = b.new_page(viewport={"width": w, "height": h})
                hf = out / f"_{p['id']}_{fmt}.html"
                hf.write_text(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body style='--w:{w}px;--h:{h}px'>{body}</body></html>", encoding="utf-8")
                pg.goto(hf.resolve().as_uri())
                pg.wait_for_load_state("networkidle")
                bad = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).length")
                if bad: raise SystemExit(f"ERROR: {bad} imagen(es) sin cargar en {p['id']}")
                pg.evaluate("document.fonts.ready")
                if p["tipo"] == "oferta":
                    pg.evaluate(DEST_JS)
                    pg.evaluate(FIT_JS, ["[data-fitp]", 96, 40, 240, 0])
                else:
                    t_max = 84 if fmt == "feed" else 96
                    bh = pg.evaluate("(document.querySelector('.bajada')||{offsetHeight:0}).offsetHeight")
                    pg.evaluate(TITLE_JS, [t_max, 44, maxh - bh - 60])
                f = out / f"{p['id']}_{fmt}.jpg"
                pg.screenshot(path=str(f), type="jpeg", quality=88)
                pg.close(); hf.unlink()
                print(f, f.stat().st_size)
        b.close()

if __name__ == "__main__":
    main()
