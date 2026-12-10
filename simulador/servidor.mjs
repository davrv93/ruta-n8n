#!/usr/bin/env node
// Mostrador simulado: el negocio de práctica de la Ruta n8n.
// Solo Node 20+ sin dependencias, así que corre igual en Windows, Mac y Linux:
//   node simulador/servidor.mjs            → http://localhost:5690
// Variables opcionales: PUERTO, GIRO (botica | ropa | repuestos | academia), N8N_URL,
// SIM_API_KEY (exige el encabezado x-api-key en /api) y SIM_SECRETO (firma HMAC lo que manda a n8n).

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { estadoInicial, GIROS } from './semillas.mjs';
import { completar, trozos, buscarProductos, norm } from './llm.mjs';
import { boletaPDF } from './pdf.mjs';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const DATOS = path.join(DIR, 'datos');
const ARCHIVO = path.join(DATOS, 'estado.json');
const IMAGENES = path.join(DATOS, 'imagenes');
const PUERTO = Number(process.env.PUERTO || 5690);
const API_KEY = process.env.SIM_API_KEY || '';
const SECRETO = process.env.SIM_SECRETO || '';
fs.mkdirSync(IMAGENES, { recursive: true });

let est;
try { est = JSON.parse(fs.readFileSync(ARCHIVO, 'utf8')); } catch { est = estadoInicial(process.env.GIRO || 'botica'); }
est.config = {
  n8n_url: process.env.N8N_URL || 'http://localhost:5678',
  ruta_chat: 'mostrador-chat', ruta_pago: 'mostrador-pago', ruta_encuesta: 'mostrador-encuesta',
  alucina: false, sunat_caida: 0,
  ...(est.config || {}),
};
let guardarPendiente = null;
const guardar = () => {
  clearTimeout(guardarPendiente);
  guardarPendiente = setTimeout(() => fs.writeFileSync(ARCHIVO, JSON.stringify(est, null, 1)), 150);
};

// ---------- utilidades ----------
const ahora = () => new Date().toISOString();
const r2 = (n) => Math.round(n * 100) / 100;
export function telefono(t) {
  const d = String(t || '').replace(/\D/g, '');
  if (d.length === 9 && d.startsWith('9')) return `51${d}`;
  return d;
}
const cliente = (tel) => est.clientes.find((c) => c.telefono === tel);
const pedidoPor = (codigo) => est.pedidos.find((p) => p.codigo.toUpperCase() === String(codigo).toUpperCase());

function enviar(res, status, cuerpo, tipo = 'application/json; charset=utf-8') {
  const datos = Buffer.isBuffer(cuerpo) ? cuerpo : Buffer.from(typeof cuerpo === 'string' ? cuerpo : JSON.stringify(cuerpo, null, 1));
  res.writeHead(status, { 'content-type': tipo, 'content-length': datos.length, 'access-control-allow-origin': '*',
    'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET,POST,PATCH,OPTIONS' });
  res.end(datos);
}
const error = (res, status, mensaje, extra = {}) => enviar(res, status, { error: mensaje, ...extra });

function leerCuerpo(req) {
  return new Promise((ok, mal) => {
    const partes = []; let total = 0;
    req.on('data', (c) => { total += c.length; if (total > 15e6) { mal(new Error('Cuerpo demasiado grande')); req.destroy(); } else partes.push(c); });
    req.on('end', () => {
      const txt = Buffer.concat(partes).toString('utf8');
      if (!txt) return ok({});
      try { ok(JSON.parse(txt)); } catch { mal(new Error('El cuerpo no es JSON válido')); }
    });
  });
}

function mensaje(tel, de, texto, extra = {}) {
  const m = { id: ++est.contadores.mensaje, telefono: tel, de, texto: texto || '', fecha: ahora(), ...extra };
  est.mensajes.push(m);
  if (est.mensajes.length > 2000) est.mensajes.splice(0, est.mensajes.length - 2000);
  guardar();
  return m;
}

function alerta({ nivel = 'info', titulo, detalle = '', acciones = [], origen = 'n8n' }) {
  const a = { id: ++est.contadores.alerta, nivel, titulo: titulo || '(sin título)', detalle, acciones, origen, fecha: ahora(), resuelta: null };
  est.alertas.push(a); guardar();
  return a;
}

async function aN8n(ruta, cuerpo) {
  const url = `${est.config.n8n_url.replace(/\/$/, '')}/webhook/${ruta}`;
  const texto = JSON.stringify(cuerpo);
  const headers = { 'content-type': 'application/json' };
  if (SECRETO) {
    const marca = String(Math.floor(Date.now() / 1000));
    headers['x-marca-tiempo'] = marca;
    headers['x-firma'] = `sha256=${crypto.createHmac('sha256', SECRETO).update(`${marca}.${texto}`).digest('hex')}`;
  }
  try {
    const r = await fetch(url, { method: 'POST', headers, body: texto, signal: AbortSignal.timeout(120000) });
    const cuerpoTxt = await r.text();
    let json = null; try { json = JSON.parse(cuerpoTxt); } catch { /* texto plano */ }
    return { ok: r.ok, status: r.status, url, json, texto: cuerpoTxt.slice(0, 2000) };
  } catch (e) {
    return { ok: false, status: 0, url, texto: `n8n no responde en ${url} (${e.cause?.code || e.message})` };
  }
}

// La respuesta de n8n puede venir como {respuesta}, {texto}, {output}, [{...}] o texto plano.
function textoRespuesta(r) {
  if (!r.ok) return ''; // un error de n8n no se le muestra al cliente como si fuera el negocio
  let j = r.json;
  if (Array.isArray(j)) j = j[0];
  if (j && typeof j === 'object') return j.respuesta || j.texto || j.output || j.text || j.message || '';
  return r.ok ? r.texto : '';
}

// ---------- API del negocio (la que usa n8n) ----------
async function api(req, res, url, partes) {
  if (API_KEY && req.headers['x-api-key'] !== API_KEY) return error(res, 401, 'Falta el encabezado x-api-key o no coincide');
  const m = req.method;
  const [, , recurso, id, sub] = partes; // ['', 'api', recurso, id, sub]
  const q = Object.fromEntries(url.searchParams);

  if (recurso === 'health' && m === 'GET') {
    return enviar(res, 200, { ok: true, negocio: est.negocio.nombre, giro: est.giro, hora: ahora(),
      pedidos: est.pedidos.length, pendientes_pago: est.pedidos.filter((p) => p.estado === 'pendiente_pago').length,
      alertas_abiertas: est.alertas.filter((a) => !a.resuelta).length, stock_agotado: est.productos.filter((p) => p.stock <= 0).length });
  }
  if (recurso === 'negocio' && m === 'GET') return enviar(res, 200, est.negocio);

  if (recurso === 'productos') {
    if (m === 'GET' && id) {
      const p = est.productos.find((x) => x.sku.toUpperCase() === id.toUpperCase());
      return p ? enviar(res, 200, p) : error(res, 404, `No existe el producto ${id}`);
    }
    if (m === 'GET') {
      let ps = est.productos;
      if (q.categoria) ps = ps.filter((p) => norm(p.categoria) === norm(q.categoria));
      if (q.q) ps = buscarProductos(ps, q.q, 10);
      return enviar(res, 200, ps);
    }
    if (m === 'PATCH' && id) {
      const p = est.productos.find((x) => x.sku.toUpperCase() === id.toUpperCase());
      if (!p) return error(res, 404, `No existe el producto ${id}`);
      const b = await leerCuerpo(req);
      if (b.precio !== undefined) p.precio = r2(Number(b.precio));
      if (b.stock !== undefined) p.stock = Math.max(0, Math.floor(Number(b.stock)));
      guardar(); return enviar(res, 200, p);
    }
  }

  if (recurso === 'clientes') {
    if (m === 'GET' && id) { const c = cliente(telefono(id)); return c ? enviar(res, 200, c) : error(res, 404, 'Cliente no encontrado'); }
    if (m === 'GET') return enviar(res, 200, est.clientes);
    if (m === 'POST') {
      const b = await leerCuerpo(req);
      const tel = telefono(b.telefono);
      if (tel.length < 9) return error(res, 422, 'Teléfono inválido: se esperan 9 dígitos que empiecen con 9');
      const existe = cliente(tel);
      if (existe) { // idempotente: el mismo teléfono no crea otro cliente
        Object.assign(existe, Object.fromEntries(Object.entries({ nombre: b.nombre, correo: b.correo }).filter(([, v]) => v)));
        guardar(); return enviar(res, 200, { ...existe, repetido: true });
      }
      const c = { telefono: tel, nombre: String(b.nombre || `Cliente ${tel.slice(-4)}`).trim(), correo: b.correo || '',
        origen: b.origen || 'n8n', etiquetas: b.etiquetas || [], creado: ahora() };
      est.clientes.push(c); guardar();
      return enviar(res, 201, c);
    }
  }

  if (recurso === 'pedidos') {
    if (m === 'GET' && id && !sub) {
      const p = pedidoPor(id);
      // Con ?telefono= solo se ve el pedido si es de ese cliente: nadie consulta pedidos ajenos.
      if (!p || (q.telefono !== undefined && p.telefono !== telefono(q.telefono))) return error(res, 404, `No existe el pedido ${id} para este número`);
      return enviar(res, 200, p);
    }
    if (m === 'GET') {
      let ps = est.pedidos;
      if (q.estado) ps = ps.filter((p) => p.estado === q.estado);
      if (q.telefono) ps = ps.filter((p) => p.telefono === telefono(q.telefono));
      if (q.desde) ps = ps.filter((p) => p.creado >= q.desde);
      if (q.hasta) ps = ps.filter((p) => p.creado <= q.hasta);
      return enviar(res, 200, ps);
    }
    if (m === 'POST' && id && sub === 'estado') {
      const p = pedidoPor(id); if (!p) return error(res, 404, `No existe el pedido ${id}`);
      const b = await leerCuerpo(req);
      const validos = ['pendiente_pago', 'pagado', 'en_preparacion', 'enviado', 'entregado', 'anulado'];
      if (!validos.includes(b.estado)) return error(res, 422, `Estado inválido. Usa uno de: ${validos.join(', ')}`);
      if (b.estado === 'anulado' && p.estado !== 'anulado') for (const it of p.items) { const pr = est.productos.find((x) => x.sku === it.sku); if (pr) pr.stock += it.cantidad; }
      p.estado = b.estado; p.historial.push({ estado: b.estado, fecha: ahora(), nota: b.nota || '' }); guardar();
      return enviar(res, 200, p);
    }
    if (m === 'POST' && !id) {
      const b = await leerCuerpo(req);
      const tel = telefono(b.telefono);
      if (tel.length < 9) return error(res, 422, 'Falta el teléfono del cliente');
      const items = Array.isArray(b.items) ? b.items : b.sku ? [{ sku: b.sku, cantidad: b.cantidad }] : [];
      if (!items.length) return error(res, 422, 'El pedido no tiene productos: manda items [{sku, cantidad}]');
      const lineas = []; const problemas = [];
      for (const it of items) {
        const pr = est.productos.find((x) => x.sku.toUpperCase() === String(it.sku || '').toUpperCase());
        const cant = Math.floor(Number(it.cantidad || 1));
        if (!pr) { problemas.push(`No existe el SKU «${it.sku}»`); continue; }
        if (!(cant > 0)) { problemas.push(`Cantidad inválida para ${pr.sku}`); continue; }
        if (pr.stock < cant) { problemas.push(`Solo quedan ${pr.stock} de ${pr.nombre}`); continue; }
        lineas.push({ sku: pr.sku, nombre: pr.nombre, precio: pr.precio, cantidad: cant });
      }
      if (problemas.length) return error(res, 422, problemas.join('; '), { problemas });
      for (const l of lineas) est.productos.find((x) => x.sku === l.sku).stock -= l.cantidad;
      if (!cliente(tel)) est.clientes.push({ telefono: tel, nombre: b.nombre || `Cliente ${tel.slice(-4)}`, correo: '', origen: 'pedido', etiquetas: [], creado: ahora() });
      const p = { codigo: `P-${String(++est.contadores.pedido).padStart(4, '0')}`, telefono: tel, items: lineas,
        total: r2(lineas.reduce((s, l) => s + l.precio * l.cantidad, 0)), estado: 'pendiente_pago', canal: b.canal || 'chat',
        nota: b.nota || '', creado: ahora(), historial: [{ estado: 'pendiente_pago', fecha: ahora(), nota: 'creado' }] };
      est.pedidos.push(p); guardar();
      return enviar(res, 201, p);
    }
  }

  if (recurso === 'pagos') {
    if (m === 'GET') {
      let ps = est.pagos;
      if (q.operacion) ps = ps.filter((p) => p.operacion === String(q.operacion));
      if (q.pedido) ps = ps.filter((p) => p.pedido === String(q.pedido).toUpperCase());
      return enviar(res, 200, ps);
    }
    if (m === 'POST') {
      const b = await leerCuerpo(req);
      const p = pedidoPor(b.pedido);
      if (!p) return error(res, 404, `No existe el pedido ${b.pedido}`);
      const op = String(b.operacion || '').trim();
      if (!op) return error(res, 422, 'Falta el número de operación');
      const previo = est.pagos.find((x) => x.operacion === op);
      if (previo) return error(res, 409, `La operación ${op} ya se usó para el pedido ${previo.pedido}`, { pago_existente: previo });
      if (p.estado !== 'pendiente_pago') return error(res, 409, `El pedido ${p.codigo} ya no espera pago (está ${p.estado})`);
      const monto = r2(Number(b.monto));
      if (Math.abs(monto - p.total) > 0.009 && !b.forzado) return error(res, 422, `El monto ${monto.toFixed(2)} no coincide con el total ${p.total.toFixed(2)}`, { total: p.total });
      const pago = { operacion: op, pedido: p.codigo, monto, metodo: b.metodo || 'yape', fecha_pago: b.fecha || ahora(),
        verificado_por: b.verificado_por || 'ia', nota: b.nota || '', forzado: !!b.forzado, registrado: ahora() };
      est.pagos.push(pago);
      p.estado = 'pagado'; p.historial.push({ estado: 'pagado', fecha: ahora(), nota: `operación ${op}` });
      guardar();
      return enviar(res, 201, { pago, pedido: p });
    }
  }

  if (recurso === 'sunat' && id === 'boleta' && m === 'POST') {
    const b = await leerCuerpo(req);
    const p = pedidoPor(b.pedido);
    if (!p) return error(res, 404, `No existe el pedido ${b.pedido}`);
    if (!['pagado', 'en_preparacion', 'enviado', 'entregado'].includes(p.estado)) return error(res, 422, `El pedido ${p.codigo} no está pagado`);
    const ya = est.boletas.find((x) => x.pedido === p.codigo);
    if (ya) return enviar(res, 200, { ...ya, repetido: true }); // idempotente: reintentar no emite otra boleta
    const simular = req.headers['x-simular'] || q.simular;
    if (simular === 'caida' || Math.random() < Number(est.config.sunat_caida || 0)) return error(res, 503, 'SUNAT beta no responde (simulado). Reintenta en unos segundos.');
    const numero = ++est.contadores.boleta;
    const serie = 'B001';
    const hash = crypto.createHash('sha256').update(`${serie}-${numero}-${p.codigo}-${p.total}`).digest('base64').slice(0, 28);
    const bol = { serie, numero, pedido: p.codigo, total: p.total, fecha: ahora(), estado: 'ACEPTADA', codigo_respuesta: '0',
      descripcion: `La Boleta número ${serie}-${numero} ha sido aceptada (SUNAT beta simulada)`, hash,
      pdf_url: `http://localhost:${PUERTO}/comprobantes/${serie}-${numero}.pdf` };
    est.boletas.push(bol); guardar();
    return enviar(res, 201, bol);
  }
  if (recurso === 'boletas' && m === 'GET') return enviar(res, 200, q.pedido ? est.boletas.filter((x) => x.pedido === q.pedido.toUpperCase()) : est.boletas);

  if (recurso === 'mensajes') {
    if (m === 'GET') {
      let ms = est.mensajes;
      if (q.telefono) ms = ms.filter((x) => x.telefono === telefono(q.telefono));
      if (q.desde) ms = ms.filter((x) => x.id > Number(q.desde));
      return enviar(res, 200, ms.slice(-200));
    }
    if (m === 'POST') { // n8n le escribe al cliente (como si fuera WhatsApp)
      const b = await leerCuerpo(req);
      const tel = telefono(b.telefono);
      if (tel.length < 9) return error(res, 422, 'Falta el teléfono');
      if (!b.texto && !b.adjunto_url) return error(res, 422, 'Falta el texto');
      return enviar(res, 201, mensaje(tel, 'negocio', b.texto, b.adjunto_url ? { adjunto_url: b.adjunto_url } : {}));
    }
  }

  if (recurso === 'encuestas' && m === 'GET') return enviar(res, 200, est.encuestas);
  if (recurso === 'alertas') {
    if (m === 'GET') return enviar(res, 200, q.abiertas ? est.alertas.filter((a) => !a.resuelta) : est.alertas);
    if (m === 'POST') {
      const b = await leerCuerpo(req);
      if (!b.titulo) return error(res, 422, 'Falta el título');
      return enviar(res, 201, alerta(b));
    }
  }
  if (recurso === 'publicaciones') {
    if (m === 'GET') return enviar(res, 200, est.publicaciones);
    if (m === 'POST') {
      const b = await leerCuerpo(req);
      if (!b.texto) return error(res, 422, 'Falta el texto');
      const pub = { id: est.publicaciones.length + 1, canal: b.canal || 'redes', texto: b.texto, aprobado_por: b.aprobado_por || '', fecha: ahora() };
      est.publicaciones.push(pub); guardar();
      return enviar(res, 201, pub);
    }
  }
  return error(res, 404, `Ruta no encontrada: ${m} ${url.pathname}`);
}

// ---------- endpoints de la interfaz (navegador) ----------
async function ui(req, res, url, partes) {
  const [, , accion, id, sub] = partes;
  if (accion === 'todo') {
    const tel = url.searchParams.get('telefono');
    return enviar(res, 200, { ...est, mensajes: tel ? est.mensajes.filter((x) => x.telefono === telefono(tel)).slice(-150) : est.mensajes.slice(-150),
      giros: Object.fromEntries(Object.entries(GIROS).map(([k, g]) => [k, g.nombre])), puerto: PUERTO, con_api_key: !!API_KEY, con_firma: !!SECRETO });
  }
  if (accion === 'config' && req.method === 'POST') {
    const b = await leerCuerpo(req);
    for (const k of ['n8n_url', 'ruta_chat', 'ruta_pago', 'ruta_encuesta']) if (typeof b[k] === 'string' && b[k].trim()) est.config[k] = b[k].trim();
    if (b.alucina !== undefined) est.config.alucina = !!b.alucina;
    if (b.sunat_caida !== undefined) est.config.sunat_caida = Math.min(1, Math.max(0, Number(b.sunat_caida) || 0));
    guardar(); return enviar(res, 200, est.config);
  }
  if (accion === 'ping-n8n') {
    try {
      const r = await fetch(`${est.config.n8n_url.replace(/\/$/, '')}/healthz`, { signal: AbortSignal.timeout(3000) });
      return enviar(res, 200, { ok: r.ok, status: r.status });
    } catch { return enviar(res, 200, { ok: false, status: 0 }); }
  }
  if (accion === 'chat' && req.method === 'POST') {
    const b = await leerCuerpo(req);
    const tel = telefono(b.telefono);
    if (tel.length < 9) return error(res, 422, 'Pon un teléfono de 9 dígitos que empiece con 9');
    const extra = {};
    if (b.imagen_base64) {
      const nombre = `${Date.now()}.png`;
      fs.writeFileSync(path.join(IMAGENES, nombre), Buffer.from(b.imagen_base64, 'base64'));
      extra.imagen_url = `/imagenes/${nombre}`;
    }
    mensaje(tel, 'cliente', b.texto || (b.imagen_base64 ? '' : ''), extra);
    const ruta = b.imagen_base64 ? est.config.ruta_pago : est.config.ruta_chat;
    const r = await aN8n(ruta, { telefono: tel, nombre: b.nombre || '', texto: b.texto || '',
      ...(b.imagen_base64 ? { imagen_base64: b.imagen_base64, mime: 'image/png' } : {}), fecha: ahora() });
    const txt = textoRespuesta(r);
    if (txt) mensaje(tel, 'negocio', txt, { via: 'respuesta del webhook' });
    if (!r.ok) alerta({ nivel: 'error', titulo: `n8n respondió ${r.status || 'sin conexión'} en /webhook/${ruta}`, detalle: r.texto, origen: 'simulador' });
    return enviar(res, 200, { ok: r.ok, status: r.status, url: r.url, respuesta: txt, detalle: r.ok ? undefined : r.texto });
  }
  if (accion === 'encuesta' && req.method === 'POST') {
    const b = await leerCuerpo(req);
    const p = pedidoPor(b.pedido);
    if (!p) return error(res, 404, 'Ese pedido no existe');
    const e = { pedido: p.codigo, telefono: p.telefono, puntaje: Math.min(5, Math.max(1, Number(b.puntaje) || 3)), comentario: String(b.comentario || ''), fecha: ahora() };
    est.encuestas.push(e); guardar();
    const r = await aN8n(est.config.ruta_encuesta, e);
    return enviar(res, 200, { ok: r.ok, status: r.status, encuesta: e, detalle: r.ok ? undefined : r.texto });
  }
  if (accion === 'alertas' && id && sub === 'accion' && req.method === 'POST') {
    const a = est.alertas.find((x) => x.id === Number(id));
    if (!a) return error(res, 404, 'Alerta no encontrada');
    const b = await leerCuerpo(req);
    const acc = a.acciones?.[Number(b.indice)];
    if (!acc) { a.resuelta = { texto: 'Archivada', fecha: ahora() }; guardar(); return enviar(res, 200, a); }
    let resultado;
    try { const r = await fetch(acc.url, { method: acc.metodo || 'GET', signal: AbortSignal.timeout(30000) }); resultado = `${r.status} ${(await r.text()).slice(0, 200)}`; }
    catch (e) { resultado = `sin respuesta (${e.cause?.code || e.message})`; }
    a.resuelta = { texto: acc.texto, fecha: ahora(), resultado }; guardar();
    return enviar(res, 200, a);
  }
  if (accion === 'reiniciar' && req.method === 'POST') {
    const b = await leerCuerpo(req);
    const config = est.config;
    est = estadoInicial(b.giro || est.giro); est.config = config;
    for (const f of fs.readdirSync(IMAGENES)) fs.unlinkSync(path.join(IMAGENES, f));
    guardar(); return enviar(res, 200, { ok: true, giro: est.giro });
  }
  return error(res, 404, 'Acción de interfaz no encontrada');
}

// ---------- servidor ----------
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml' };

const servidor = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  const partes = url.pathname.split('/').map(decodeURIComponent);
  try {
    if (req.method === 'OPTIONS') return enviar(res, 204, '');
    if (partes[1] === 'api') return await api(req, res, url, partes);
    if (partes[1] === 'ui') return await ui(req, res, url, partes);
    if (partes[1] === 'v1') {
      if (partes[2] === 'models') return enviar(res, 200, { object: 'list', data: [{ id: 'simulado', object: 'model', owned_by: 'ruta-n8n' }, { id: 'simulado-vision', object: 'model', owned_by: 'ruta-n8n' }] });
      if (partes[2] === 'chat' && partes[3] === 'completions' && req.method === 'POST') {
        const b = await leerCuerpo(req);
        const c = completar(b, est);
        if (!b.stream) return enviar(res, 200, c);
        res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive' });
        for (const t of trozos(c)) res.write(`data: ${JSON.stringify(t)}\n\n`);
        res.end('data: [DONE]\n\n');
        return;
      }
      return error(res, 404, 'El modelo simulado solo implementa /v1/models y /v1/chat/completions');
    }
    if (partes[1] === 'comprobantes') {
      const mm = (partes[2] || '').match(/^(B\d{3})-(\d+)\.pdf$/);
      const bol = mm && est.boletas.find((x) => x.serie === mm[1] && x.numero === Number(mm[2]));
      if (!bol) return error(res, 404, 'Comprobante no encontrado');
      const p = pedidoPor(bol.pedido);
      return enviar(res, 200, boletaPDF({ negocio: est.negocio, boleta: bol, pedido: p, cliente: cliente(p.telefono) }), 'application/pdf');
    }
    if (partes[1] === 'imagenes') {
      const f = path.join(IMAGENES, path.basename(partes[2] || ''));
      return fs.existsSync(f) ? enviar(res, 200, fs.readFileSync(f), 'image/png') : error(res, 404, 'Imagen no encontrada');
    }
    const rel = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
    const f = path.join(DIR, 'web', path.normalize(rel).replace(/^(\.\.[/\\])+/, ''));
    if (f.startsWith(path.join(DIR, 'web')) && fs.existsSync(f) && fs.statSync(f).isFile()) {
      return enviar(res, 200, fs.readFileSync(f), TIPOS[path.extname(f)] || 'application/octet-stream');
    }
    return error(res, 404, `No encontrado: ${url.pathname}`);
  } catch (e) {
    return error(res, 400, e.message);
  }
});

servidor.listen(PUERTO, () => {
  console.log(`Mostrador simulado · ${est.negocio.nombre} (${est.giro})`);
  console.log(`  Panel y chat:       http://localhost:${PUERTO}/`);
  console.log(`  API del negocio:    http://localhost:${PUERTO}/api/…${API_KEY ? '  (pide x-api-key)' : ''}`);
  console.log(`  Modelo simulado:    http://localhost:${PUERTO}/v1  (compatible con OpenAI)`);
  console.log(`  Manda el chat a:    ${est.config.n8n_url}/webhook/${est.config.ruta_chat}`);
});
