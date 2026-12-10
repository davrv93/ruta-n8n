// Interfaz del Mostrador simulado: celular del cliente a la izquierda, panel del dueño a la derecha.
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const soles = (n) => `S/ ${Number(n || 0).toFixed(2)}`;
const hora = (iso) => (iso ? new Date(iso).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' }) : '');
let E = null;               // último estado
let pestana = 'alertas';
let ultimaOperacion = localStorage.getItem('ultimaOperacion') || '';
let firmaChat = '';

function aviso(t) { const a = $('#aviso'); a.textContent = t; a.classList.add('ver'); clearTimeout(aviso.t); aviso.t = setTimeout(() => a.classList.remove('ver'), 3500); }
async function pedir(url, cuerpo) {
  const r = await fetch(url, cuerpo === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(cuerpo) });
  return r.json();
}

// ---------- refresco ----------
async function refrescar() {
  try {
    E = await pedir(`/ui/todo?telefono=${encodeURIComponent($('#telefono').value)}`);
  } catch { return; }
  $('#negocio').textContent = E.negocio.nombre;
  $('#celNegocio').textContent = E.negocio.nombre;
  $('#avatar').textContent = E.negocio.nombre.split(/\s+/).map((w) => w[0]).slice(0, 2).join('');
  $('#giro').textContent = E.negocio.rubro;
  const abiertas = E.alertas.filter((a) => !a.resuelta).length;
  $('#cAlertas').textContent = abiertas || '';
  $('#cPedidos').textContent = E.pedidos.filter((p) => p.estado === 'pendiente_pago').length || '';
  pintarChat();
  if (!document.activeElement || !$('#contenido').contains(document.activeElement)) pintarPanel();
}
async function pingN8n() {
  const r = await pedir('/ui/ping-n8n').catch(() => ({ ok: false }));
  const el = $('#estadoN8n');
  el.textContent = r.ok ? `n8n en línea · ${E?.config?.n8n_url || ''}` : `n8n no responde · ${E?.config?.n8n_url || ''}`;
  el.className = `estado-n8n ${r.ok ? 'ok' : 'mal'}`;
}

// ---------- chat ----------
function enlazar(t) {
  return esc(t).replace(/(https?:\/\/[^\s<]+)/g, (u) => `<a href="${u}" target="_blank" rel="noopener">${u.includes('/comprobantes/') ? 'Ver boleta (PDF)' : u}</a>`);
}
function pintarChat() {
  const ms = E.mensajes;
  const firma = ms.map((m) => m.id).join(',');
  if (firma === firmaChat) return;
  firmaChat = firma;
  const chat = $('#chat');
  chat.innerHTML = ms.length ? ms.map((m) => `
<div class="burbuja ${m.de}">${m.imagen_url ? `<img src="${esc(m.imagen_url)}" alt="Captura enviada">` : ''}${m.texto ? `<span class="txt">${enlazar(m.texto)}</span>` : ''}${m.adjunto_url ? `<div>${enlazar(m.adjunto_url)}</div>` : ''}<time>${hora(m.fecha)}</time></div>`).join('') : '<p class="vacio">Escribe «hola» para empezar. Tu mensaje va al webhook de n8n.</p>';
  chat.scrollTop = chat.scrollHeight;
}
async function enviarChat(cuerpo) {
  const chat = $('#chat');
  const p = document.createElement('div'); p.className = 'escribiendo'; p.textContent = 'n8n está procesando…';
  chat.appendChild(p); chat.scrollTop = chat.scrollHeight;
  const r = await pedir('/ui/chat', { telefono: $('#telefono').value, nombre: $('#nombre').value, ...cuerpo }).catch((e) => ({ ok: false, detalle: e.message }));
  p.remove();
  if (!r.ok) aviso(r.error || r.detalle || `n8n respondió ${r.status}`);
  refrescar();
}
$('#formChat').addEventListener('submit', (e) => {
  e.preventDefault();
  const t = $('#texto').value.trim(); if (!t) return;
  $('#texto').value = '';
  enviarChat({ texto: t });
});

// ---------- captura de Yape ----------
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(bytes) { let c = 0xffffffff; for (const b of bytes) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function conTexto(png, clave, texto) {           // inserta un fragmento tEXt antes de IEND
  const datos = new TextEncoder().encode(`${clave}\0${texto}`);
  const tipo = new TextEncoder().encode('tEXt');
  const trozo = new Uint8Array(12 + datos.length);
  const dv = new DataView(trozo.buffer);
  dv.setUint32(0, datos.length); trozo.set(tipo, 4); trozo.set(datos, 8);
  dv.setUint32(8 + datos.length, crc32(new Uint8Array([...tipo, ...datos])));
  const iend = png.length - 12;
  const out = new Uint8Array(png.length + trozo.length);
  out.set(png.subarray(0, iend)); out.set(trozo, iend); out.set(png.subarray(iend), iend + trozo.length);
  return out;
}
function dibujarCaptura({ monto, operacion, fecha, destinatario, borrosa, otra }) {
  const c = $('#lienzo'); const x = c.getContext('2d');
  x.filter = 'none'; x.clearRect(0, 0, c.width, c.height);
  if (otra) {
    x.fillStyle = '#9cc3a5'; x.fillRect(0, 0, 360, 600);
    x.fillStyle = '#5b8c64'; for (let i = 0; i < 9; i++) { x.beginPath(); x.arc(40 + i * 37, 420 - (i % 3) * 40, 60, 0, 7); x.fill(); }
    x.fillStyle = '#fff'; x.font = '600 22px system-ui'; x.fillText('Foto del jardín', 100, 90);
    return;
  }
  x.fillStyle = '#6c2c8f'; x.fillRect(0, 0, 360, 600);
  x.fillStyle = '#fff'; x.font = '700 20px system-ui'; x.textAlign = 'center';
  x.fillText('Yape · captura SIMULADA', 180, 46);
  x.fillStyle = '#ffffff'; x.beginPath(); x.roundRect(24, 80, 312, 440, 18); x.fill();
  x.fillStyle = '#16a34a'; x.beginPath(); x.arc(180, 140, 30, 0, 7); x.fill();
  x.strokeStyle = '#fff'; x.lineWidth = 6; x.beginPath(); x.moveTo(166, 140); x.lineTo(177, 152); x.lineTo(196, 128); x.stroke();
  x.fillStyle = '#1d1b19'; x.font = '700 22px system-ui'; x.fillText('¡Pago enviado!', 180, 205);
  x.font = '800 44px system-ui'; x.fillText(`S/ ${Number(monto).toFixed(2)}`, 180, 265);
  x.font = '400 16px system-ui'; x.fillStyle = '#4b4743';
  x.fillText(`Para: ${destinatario}`, 180, 315);
  x.fillText(new Date(fecha).toLocaleString('es-PE', { dateStyle: 'medium', timeStyle: 'short' }), 180, 345);
  x.font = '600 16px system-ui'; x.fillStyle = '#1d1b19';
  x.fillText('Nro. de operación', 180, 395);
  x.font = '700 24px ui-monospace, monospace'; x.fillText(operacion, 180, 428);
  x.font = '400 12px system-ui'; x.fillStyle = '#8a847d'; x.fillText('Documento de práctica · Ruta n8n', 180, 500);
  if (borrosa) { const img = x.getImageData(0, 0, 360, 600); x.filter = 'blur(7px)'; const t = document.createElement('canvas'); t.width = 360; t.height = 600; t.getContext('2d').putImageData(img, 0, 0); x.clearRect(0, 0, 360, 600); x.drawImage(t, 0, 0); x.filter = 'none'; }
}
$('#btnYape').addEventListener('click', () => {
  const tel = $('#telefono').value.replace(/\D/g, '');
  const pend = (E?.pedidos || []).filter((p) => p.telefono.endsWith(tel) && p.estado === 'pendiente_pago').pop();
  $('#yMonto').value = pend ? pend.total.toFixed(2) : '10.00';
  $('#dlgYape').showModal();
});
$('#dlgYape').addEventListener('close', async () => {
  if ($('#dlgYape').returnValue !== 'enviar') return;
  const variante = $('#yVariante').value;
  let monto = Number($('#yMonto').value || 0);
  if (variante === 'monto') monto = Math.max(1, Math.round((monto - 5) * 100) / 100);
  let operacion = String(Math.floor(10000000 + Math.random() * 89999999));
  if (variante === 'repetida' && ultimaOperacion) operacion = ultimaOperacion;
  const datos = { monto, operacion, fecha: new Date().toISOString(), destinatario: E.negocio.nombre, pagador: $('#nombre').value, borrosa: variante === 'borrosa', otra: variante === 'otra' };
  dibujarCaptura(datos);
  const blob = await new Promise((ok) => $('#lienzo').toBlob(ok, 'image/png'));
  let png = new Uint8Array(await blob.arrayBuffer());
  if (variante !== 'otra') png = conTexto(png, 'pago', JSON.stringify({ monto, operacion, fecha: datos.fecha, destinatario: datos.destinatario, pagador: datos.pagador, borrosa: datos.borrosa }));
  if (variante !== 'repetida') { ultimaOperacion = operacion; localStorage.setItem('ultimaOperacion', operacion); }
  let bin = ''; png.forEach((b) => { bin += String.fromCharCode(b); });
  enviarChat({ imagen_base64: btoa(bin) });
});

// ---------- encuesta ----------
$('#btnEncuesta').addEventListener('click', () => {
  const tel = $('#telefono').value.replace(/\D/g, '');
  const ps = (E?.pedidos || []).filter((p) => p.telefono.endsWith(tel));
  if (!ps.length) return aviso('Este celular todavía no tiene pedidos.');
  $('#ePedido').innerHTML = ps.map((p) => `<option>${esc(p.codigo)}</option>`).reverse().join('');
  $('#dlgEncuesta').showModal();
});
$('#dlgEncuesta').addEventListener('close', async () => {
  if ($('#dlgEncuesta').returnValue !== 'enviar') return;
  const r = await pedir('/ui/encuesta', { pedido: $('#ePedido').value, puntaje: Number($('#ePuntaje').value), comentario: $('#eComentario').value });
  aviso(r.ok ? 'Encuesta enviada a n8n.' : `Encuesta guardada, pero n8n respondió ${r.status || 'sin conexión'}.`);
  refrescar();
});

// ---------- panel ----------
const tabla = (cab, filas) => (filas.length ? `<table><thead><tr>${cab.map((c) => `<th>${c}</th>`).join('')}</tr></thead><tbody>${filas.join('')}</tbody></table>` : '<p class="vacio">Todavía no hay nada aquí.</p>');
const VISTAS = {
  alertas: () => {
    const as = [...E.alertas].reverse();
    if (!as.length) return '<p class="vacio">Sin alertas. Aquí llegan los avisos de n8n: reportes, aprobaciones, errores.</p>';
    return as.map((a) => `
      <article class="alerta ${esc(a.nivel)} ${a.resuelta ? 'resuelta' : ''}">
        <h3>${esc(a.titulo)}</h3>
        <div class="meta">${esc(a.nivel)} · ${hora(a.fecha)} · desde ${esc(a.origen)}${a.resuelta ? ` · <strong>${esc(a.resuelta.texto)}</strong> ${hora(a.resuelta.fecha)}` : ''}</div>
        ${a.detalle ? (a.detalle.trim().startsWith('<') ? `<div class="html">${a.detalle.replace(/<script/gi, '&lt;script').replace(/ on\w+=/gi, ' data-x=')}</div>` : `<pre>${esc(a.detalle)}</pre>`) : ''}
        ${!a.resuelta ? `<div class="botones">${(a.acciones || []).map((b, i) => `<button data-alerta="${a.id}" data-i="${i}" class="${i ? 'secundario' : ''}">${esc(b.texto)}</button>`).join('')}<button data-alerta="${a.id}" data-i="-1" class="secundario">Archivar</button></div>` : ''}
      </article>`).join('');
  },
  pedidos: () => tabla(['Código', 'Cliente', 'Productos', 'Total', 'Estado', 'Creado'], [...E.pedidos].reverse().map((p) => `<tr><td><strong>${esc(p.codigo)}</strong></td><td>${esc(p.telefono)}</td><td>${p.items.map((i) => `${i.cantidad} × ${esc(i.nombre)}`).join('<br>')}</td><td class="num">${soles(p.total)}</td><td><span class="estado ${esc(p.estado)}">${esc(p.estado.replace(/_/g, ' '))}</span></td><td>${hora(p.creado)}</td></tr>`)),
  pagos: () => tabla(['Operación', 'Pedido', 'Monto', 'Verificó', 'Nota', 'Registrado'], [...E.pagos].reverse().map((p) => `<tr><td>${esc(p.operacion)}</td><td>${esc(p.pedido)}</td><td class="num">${soles(p.monto)}</td><td>${esc(p.verificado_por)}${p.forzado ? ' (forzado)' : ''}</td><td>${esc(p.nota)}</td><td>${hora(p.registrado)}</td></tr>`)),
  boletas: () => tabla(['Comprobante', 'Pedido', 'Total', 'SUNAT', 'PDF'], [...E.boletas].reverse().map((b) => `<tr><td>${esc(b.serie)}-${b.numero}</td><td>${esc(b.pedido)}</td><td class="num">${soles(b.total)}</td><td><span class="estado ${esc(b.estado)}">${esc(b.estado)}</span></td><td><a href="/comprobantes/${esc(b.serie)}-${b.numero}.pdf" target="_blank">Abrir</a></td></tr>`)),
  clientes: () => tabla(['Teléfono', 'Nombre', 'Correo', 'Origen', 'Alta'], [...E.clientes].reverse().map((c) => `<tr><td>${esc(c.telefono)}</td><td>${esc(c.nombre)}</td><td>${esc(c.correo)}</td><td>${esc(c.origen)}</td><td>${hora(c.creado)}</td></tr>`)),
  encuestas: () => tabla(['Pedido', 'Puntaje', 'Comentario', 'Fecha'], [...E.encuestas].reverse().map((e) => `<tr><td>${esc(e.pedido)}</td><td>${'★'.repeat(e.puntaje)}${'☆'.repeat(5 - e.puntaje)}</td><td>${esc(e.comentario)}</td><td>${hora(e.fecha)}</td></tr>`)),
  publicaciones: () => tabla(['#', 'Canal', 'Texto', 'Aprobó', 'Fecha'], [...E.publicaciones].reverse().map((p) => `<tr><td>${p.id}</td><td>${esc(p.canal)}</td><td style="white-space:pre-wrap">${esc(p.texto)}</td><td>${esc(p.aprobado_por)}</td><td>${hora(p.fecha)}</td></tr>`)),
  catalogo: () => tabla(['SKU', 'Producto', 'Categoría', 'Precio', 'Stock'], E.productos.map((p) => `<tr><td>${esc(p.sku)}</td><td>${esc(p.nombre)}</td><td>${esc(p.categoria)}</td><td class="num">${soles(p.precio)}</td><td class="num">${p.stock}</td></tr>`)),
  ajustes: () => `
    <form class="ajustes" id="fAjustes">
      <label>URL de n8n <input name="n8n_url" value="${esc(E.config.n8n_url)}"></label>
      <div class="fila">
        <label>Webhook del chat <input name="ruta_chat" value="${esc(E.config.ruta_chat)}"></label>
        <label>Webhook de las capturas <input name="ruta_pago" value="${esc(E.config.ruta_pago)}"></label>
      </div>
      <label>Webhook de las encuestas <input name="ruta_encuesta" value="${esc(E.config.ruta_encuesta)}"></label>
      <label class="interruptor"><input type="checkbox" name="alucina" ${E.config.alucina ? 'checked' : ''}> Modelo travieso: el modelo simulado inventa un precio (para probar tus validaciones)</label>
      <label>SUNAT beta caída (probabilidad de 0 a 1) <input name="sunat_caida" type="number" step="0.1" min="0" max="1" value="${E.config.sunat_caida}"></label>
      <div><button type="submit">Guardar ajustes</button></div>
      <hr>
      <p class="nota">API del negocio: <code>http://localhost:${E.puerto}/api</code> · Modelo simulado (compatible con OpenAI): <code>http://localhost:${E.puerto}/v1</code>${E.con_api_key ? ' · la API pide <code>x-api-key</code>' : ''}${E.con_firma ? ' · lo que va a n8n lleva firma HMAC' : ''}</p>
      <div class="fila">
        <label>Giro del negocio <select name="giro">${Object.entries(E.giros).map(([k, v]) => `<option value="${k}" ${k === E.giro ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select></label>
        <div style="align-self:end"><button type="button" class="secundario" id="bReiniciar">Reiniciar datos con este giro</button></div>
      </div>
    </form>`,
};
function pintarPanel() {
  $('#contenido').innerHTML = VISTAS[pestana]();
  document.querySelectorAll('#pestanas button').forEach((b) => b.classList.toggle('activa', b.dataset.p === pestana));
}
$('#pestanas').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; pestana = b.dataset.p; pintarPanel(); });
$('#contenido').addEventListener('click', async (e) => {
  const b = e.target.closest('button[data-alerta]');
  if (b) {
    b.disabled = true;
    const r = await pedir(`/ui/alertas/${b.dataset.alerta}/accion`, { indice: Number(b.dataset.i) });
    aviso(r.resuelta?.resultado ? `Acción enviada: ${r.resuelta.resultado.slice(0, 80)}` : 'Listo.');
    return refrescar();
  }
  if (e.target.id === 'bReiniciar') {
    const giro = new FormData($('#fAjustes')).get('giro');
    await pedir('/ui/reiniciar', { giro });
    localStorage.removeItem('ultimaOperacion'); ultimaOperacion = ''; firmaChat = '';
    aviso('Datos reiniciados.'); refrescar();
  }
});
$('#contenido').addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  await pedir('/ui/config', { n8n_url: f.get('n8n_url'), ruta_chat: f.get('ruta_chat'), ruta_pago: f.get('ruta_pago'), ruta_encuesta: f.get('ruta_encuesta'), alucina: f.get('alucina') === 'on', sunat_caida: Number(f.get('sunat_caida')) });
  aviso('Ajustes guardados.'); refrescar(); pingN8n();
});
$('#telefono').addEventListener('change', () => { firmaChat = ''; refrescar(); });

refrescar().then(pingN8n);
setInterval(refrescar, 2000);
setInterval(pingN8n, 10000);
