// Render sin ventana (chrome-headless-shell de HyperFrames + playwright-core):
// brochure en PDF y PNG por página, flyer en PNG y JPG. Uso: node render.cjs
const { chromium } = require(process.env.HOME + '/Documents/jmd/lms/web/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');

const raiz = path.join(process.env.HOME, '.cache/hyperframes/chrome/chrome-headless-shell');
const version = fs.readdirSync(raiz).sort().pop();
const CH = path.join(raiz, version, 'chrome-headless-shell-mac-arm64/chrome-headless-shell');
const DIR = __dirname;
const OUT = path.join(DIR, 'salida');
fs.mkdirSync(OUT, { recursive: true });

// Cuánto espacio libre queda entre el último bloque de contenido y el pie de cada hoja (negativo = se pisa).
const revisar = (p) => p.evaluate(() => [...document.querySelectorAll('.hoja, .lienzo-flyer')].map((h, i) => {
  const pie = h.querySelector('footer');
  const tope = pie ? pie.getBoundingClientRect().top : h.getBoundingClientRect().bottom;
  let max = 0;
  h.querySelectorAll('*').forEach((e) => {
    if (e.closest('footer') || e.closest('.vitrina')) return;
    const r = e.getBoundingClientRect();
    if (r.height) max = Math.max(max, r.bottom);
  });
  return { hoja: i + 1, libre: Math.round(tope - max), imgs: [...h.querySelectorAll('img')].every((x) => x.complete && x.naturalWidth > 0) };
}));

(async () => {
  const b = await chromium.launch({ executablePath: CH, headless: true, args: ['--allow-file-access-from-files'] });
  const errores = [];

  let p = await b.newPage({ viewport: { width: 794, height: 1123 }, deviceScaleFactor: 2 });
  p.on('pageerror', (e) => errores.push(e.message));
  await p.goto('file://' + DIR + '/brochure.html', { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  console.log('brochure', JSON.stringify(await revisar(p)));
  await p.pdf({ path: OUT + '/Brochure-Ruta-n8n-JMD.pdf', preferCSSPageSize: true, printBackground: true });
  const hojas = await p.$$('.hoja');
  for (let i = 0; i < hojas.length; i++) await hojas[i].screenshot({ path: `${OUT}/Brochure-Ruta-n8n-pag${i + 1}.png` });

  if (fs.existsSync(DIR + '/flyer.html')) {
    p = await b.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
    p.on('pageerror', (e) => errores.push(e.message));
    await p.goto('file://' + DIR + '/flyer.html', { waitUntil: 'networkidle' });
    await p.evaluate(() => document.fonts.ready);
    const ancho = await p.evaluate(() => document.documentElement.scrollWidth);
    console.log('flyer', JSON.stringify(await revisar(p)), ancho > 1080 ? 'DESBORDA' : 'ancho ok');
    await p.screenshot({ path: OUT + '/Flyer-Ruta-n8n-1080x1350.png' });
    await p.screenshot({ path: OUT + '/Flyer-Ruta-n8n-whatsapp.jpg', type: 'jpeg', quality: 90 });
  }
  // Documentos largos: currículo (instructor) y agenda (alumnos), con número de página al pie.
  for (const [html, pdf] of [['curriculo.html', 'Curriculo-Ruta-n8n-JMD.pdf'], ['agenda.html', 'Agenda-Ruta-n8n-JMD.pdf']]) {
    if (!fs.existsSync(DIR + '/' + html)) continue;
    p = await b.newPage();
    p.on('pageerror', (e) => errores.push(e.message));
    await p.goto('file://' + DIR + '/' + html, { waitUntil: 'networkidle' });
    await p.evaluate(() => document.fonts.ready);
    await p.pdf({
      path: OUT + '/' + pdf, preferCSSPageSize: true, printBackground: true,
      displayHeaderFooter: true, headerTemplate: '<span></span>',
      footerTemplate: '<div style="width:100%;font:8px Helvetica,Arial,sans-serif;color:#5C6080;padding:0 17mm;display:flex;justify-content:space-between"><span>Ruta n8n · JMD Learning · jmd-learn.online</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>',
    });
    console.log(pdf, 'listo');
  }
  console.log('errores JS:', errores.length ? errores : 'ninguno');
  await b.close();
})();
