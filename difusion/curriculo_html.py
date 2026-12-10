#!/usr/bin/env python3
"""Convierte CURRICULO.md en difusion/curriculo.html (A4, mismo estilo del brochure).

    python3 -m pip install markdown      # una vez
    python3 difusion/curriculo_html.py && node difusion/render.cjs
"""
import pathlib
import re

import markdown

RAIZ = pathlib.Path(__file__).resolve().parent.parent
md = (RAIZ / "CURRICULO.md").read_text(encoding="utf-8")

# El título va en la portada; el resto es el cuerpo.
titulo, cuerpo = md.split("\n", 1)
titulo = titulo.lstrip("# ").strip()
html = markdown.markdown(cuerpo, extensions=["tables", "sane_lists"])
# Cada curso empieza en página nueva.
html = re.sub(r"<h2>(Curso \d)", r'<h2 class="salto">\1', html)
# Los enlaces relativos (PROYECTO.md) apuntan al repo público.
html = html.replace('href="PROYECTO.md"', 'href="https://github.com/davrv93/ruta-n8n/blob/main/PROYECTO.md"')

CSS = """
@font-face{font-family:Inter;src:url(fuentes/Inter-var.woff2) format('woff2');font-weight:100 900}
@font-face{font-family:"JetBrains Mono";src:url(fuentes/JetBrainsMono-latin-var.woff2) format('woff2');font-weight:100 800}
@page{size:A4;margin:16mm 17mm 18mm}
:root{--noche:#1A1D4E;--oro:#E8B83E;--suave:#5C6080;--violeta:#5A4FCF;--coral:#EA4B71;--linea:#E3DDD0}
*{box-sizing:border-box}
body{font-family:Inter,sans-serif;color:var(--noche);font-size:10.6pt;line-height:1.5;margin:0}
.portada{background:var(--noche);color:#fff;border-radius:14px;padding:26px 30px;margin-bottom:18px;
  background:radial-gradient(circle at 92% 0%,#4A47A8 0,#2E3176 25%,transparent 50%),var(--noche)}
.portada .marca{display:flex;align-items:center;gap:10px;font-weight:700;font-size:12pt}
.portada .marca img{width:34px;height:34px;filter:brightness(0) invert(1)}
.portada h1{font-size:22pt;line-height:1.1;margin:16px 0 6px;letter-spacing:-.01em}
.portada p{margin:0;color:#D6D8F2;font-size:10.5pt}
.portada .chips{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}
.portada .chips span{background:var(--oro);color:var(--noche);border-radius:999px;padding:4px 11px;font-size:9pt;font-weight:700}
h2{font-size:15pt;margin:22px 0 8px;padding-bottom:5px;border-bottom:3px solid var(--oro);break-after:avoid}
h2 + p, h3 + p{break-after:avoid}
h2.salto{break-before:page;margin-top:0}
h3{font-size:12pt;margin:16px 0 4px;color:var(--violeta);break-after:avoid}
p{margin:6px 0}
ul{margin:4px 0 8px;padding-left:18px}
li{margin:2px 0;break-inside:avoid}
table{border-collapse:collapse;width:100%;margin:8px 0 12px;font-size:9.6pt;break-inside:auto}
th,td{text-align:left;vertical-align:top;padding:5px 8px;border-bottom:1px solid var(--linea)}
th{font-size:8.6pt;letter-spacing:.06em;text-transform:uppercase;color:var(--suave);border-bottom:2px solid var(--noche)}
tr{break-inside:avoid}
code{font-family:"JetBrains Mono",monospace;font-size:8.8pt;background:#F1EEE6;border-radius:4px;padding:1px 4px}
strong{font-weight:700}
a{color:var(--violeta)}
hr{border:0;margin:0}
"""

pagina = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>{titulo} · JMD Learning</title><style>{CSS}</style></head><body>
<div class="portada">
  <div class="marca"><img src="img/jmd-logo.svg" alt="">JMD Learning</div>
  <h1>{titulo}</h1>
  <p>Currículo de la ruta: 3 cursos y 8 clases en vivo para construir un negocio que atiende, vende, cobra y factura con n8n e IA.</p>
  <div class="chips"><span>Básico · 3 clases</span><span>Medio · 2 clases</span><span>Avanzado · 3 clases</span><span>Mar y mié · 5 al 27 de enero · 8:30 p. m.</span></div>
</div>
{html}
</body></html>"""
(RAIZ / "difusion" / "curriculo.html").write_text(pagina, encoding="utf-8")
print("difusion/curriculo.html")
