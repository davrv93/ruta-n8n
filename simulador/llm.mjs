// Modelo de IA SIMULADO con la misma forma que la API de OpenAI (/v1/chat/completions).
// Sirve para practicar los flujos sin llave y sin gastar: responde con reglas, no piensa.
// En clase se cambia la URL base por la de DeepSeek o Gemini y el flujo no cambia.
//
// Qué sabe hacer:
//  - Leer las capturas de pago que genera el propio simulador (trae los datos escondidos en el PNG).
//  - Clasificar mensajes y extraer pedidos cuando el prompt pide JSON.
//  - Analizar el sentimiento de una encuesta.
//  - Escribir un guion corto.
//  - Elegir y llamar herramientas (tool calls) como lo haría un agente, y responder con lo que devuelven.

const STOP = new Set(('a al algo algun alguna como con cual cuanto cuanta cuantos cuesta cuestan de del el en es esta este '
  + 'favor hay hola la las le lo los me mi necesito para por porfa precio precios que quiero quisiera se sus su tiene '
  + 'tienen un una unos unas y ya tambien buenas buenos dias tardes noches dame deme venden vende hay hola ok gracias '
  + 'stock catalogo cuanto vale valen').split(' '));

const NUM = { un: 1, uno: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10 };

export const norm = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
const raiz = (w) => w.replace(/(es|s)$/, '');

export function palabras(texto) {
  return norm(texto).split(/[^a-z0-9ñ]+/).filter((w) => w.length >= 3 && !STOP.has(w) && !/^\d+$/.test(w));
}

export function buscarProductos(productos, texto, max = 5) {
  const ws = palabras(texto).map(raiz);
  if (!ws.length) return [];
  return productos
    .map((p) => {
      const campo = palabras(`${p.nombre} ${p.categoria} ${p.sku}`).map(raiz);
      const puntos = ws.filter((w) => campo.some((c) => c.startsWith(w) || w.startsWith(c))).length;
      return { p, puntos };
    })
    .filter((x) => x.puntos > 0)
    .sort((a, b) => b.puntos - a.puntos)
    .slice(0, max)
    .map((x) => x.p);
}

function cantidadEn(texto) {
  const t = norm(texto);
  const d = t.match(/\b(\d{1,3})\b(?!\s*(mg|ml|g|gr|kg|°|%))/);
  if (d) return Number(d[1]);
  for (const [w, n] of Object.entries(NUM)) if (new RegExp(`\\b${w}\\b`).test(t)) return n;
  return 1;
}

export function intencion(texto) {
  const t = norm(texto);
  if (/\bp-\d+/.test(t) || /(mi pedido|estado de|cuando llega|ya llego|no llega)/.test(t)) return 'estado';
  if (/(yape|yapee|pague|pagu|captura|transferi|deposit)/.test(t)) return 'pago';
  if (/(pesimo|malo|mala atencion|reclamo|queja|demora|nunca llego|roto|vencid|estafa)/.test(t)) return 'queja';
  if (/(receta|antibiotic)/.test(t)) return 'info'; // temas con regla del negocio van primero
  if (/\b(quiero|quisiera|dame|deme|me das|comprar|compro|separa|separame|pideme|pedir|me llevo|llevo|mandame|envieme|enviame)\b/.test(t)) return 'pedido';
  if (/(horario|abren|cierran|direcci|ubicaci|delivery|envio|envian|receta|garantia|cambio|talla|certificado|grabad|factura)/.test(t)) return 'info';
  if (/(precio|cuanto|tienen|hay |venden|stock|catalogo|que productos)/.test(t)) return 'catalogo';
  if (/^(hola|buenas|buen dia|buenos|que tal)/.test(t)) return 'saludo';
  return 'otro';
}

export function sentimiento(texto, puntaje) {
  const t = norm(texto);
  const neg = (t.match(/(mal|pesim|demor|tarde|roto|vencid|caro|nunca|no llego|horrible|reclamo|queja|sucio|grosero)/g) || []).length;
  const pos = (t.match(/(bien|excelente|rapid|amable|gracias|bueno|buena|perfecto|recomiendo|feliz|genial)/g) || []).length;
  let s = pos - neg;
  if (typeof puntaje === 'number') s += puntaje >= 4 ? 1 : puntaje <= 2 ? -2 : 0;
  const temas = [];
  if (/(demor|tarde|rapid|llego|delivery|envio)/.test(t)) temas.push('entrega');
  if (/(caro|precio|barato)/.test(t)) temas.push('precio');
  if (/(amable|grosero|atencion|trato)/.test(t)) temas.push('atención');
  if (/(roto|vencid|calidad|falla)/.test(t)) temas.push('producto');
  return { sentimiento: s > 0 ? 'positivo' : s < 0 ? 'negativo' : 'neutro', temas, urgente: s <= -2 };
}

// --- Capturas de pago: el simulador esconde los datos en un fragmento tEXt "pago" del PNG ---
export function leerPagoPNG(b64) {
  try {
    const buf = Buffer.from(b64, 'base64');
    if (buf.readUInt32BE(0) !== 0x89504e47) return null;
    let i = 8;
    while (i < buf.length) {
      const len = buf.readUInt32BE(i);
      const tipo = buf.toString('latin1', i + 4, i + 8);
      if (tipo === 'tEXt') {
        const datos = buf.subarray(i + 8, i + 8 + len);
        const cero = datos.indexOf(0);
        if (datos.toString('latin1', 0, cero) === 'pago') return JSON.parse(datos.toString('utf8', cero + 1));
      }
      if (tipo === 'IEND') break;
      i += 12 + len;
    }
  } catch { /* imagen que no es del simulador */ }
  return null;
}

const textoDe = (m) => (typeof m.content === 'string' ? m.content
  : Array.isArray(m.content) ? m.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n') : '');

function imagenDe(messages) {
  for (const m of messages) {
    if (!Array.isArray(m.content)) continue;
    for (const c of m.content) {
      const url = c.type === 'image_url' ? (c.image_url?.url || c.image_url) : null;
      if (typeof url === 'string' && url.startsWith('data:')) return url.split(',')[1];
    }
  }
  return null;
}

const soles = (n) => `S/ ${Number(n).toFixed(2)}`;

function listaProductos(ps) {
  return ps.map((p) => `• ${p.nombre}: ${soles(p.precio)}${p.stock <= 0 ? ' (agotado)' : ''}`).join('\n');
}

// Respuesta final de un agente a partir de lo que devolvieron sus herramientas.
function redactarConHerramientas(resultados, pregunta, est, herramienta = '') {
  const partes = [];
  for (const r of resultados) {
    let o = r;
    if (typeof r === 'string') { try { o = JSON.parse(r); } catch { partes.push(r.slice(0, 400)); continue; } }
    if (Array.isArray(o) && o.length && o[0]?.response !== undefined) o = o[0].response; // forma de algunas herramientas
    if (Array.isArray(o) && o.length === 1 && o[0] && typeof o[0] === 'object' && !o[0].sku) o = o[0]; // n8n envuelve objetos en [ ]
    if (o?.error) { partes.push(`No pude completarlo: ${o.error}.`); continue; }
    const ps = Array.isArray(o) ? o : Array.isArray(o?.productos) ? o.productos : null;
    if (ps && ps.length && ps[0]?.sku) {
      partes.push(`Esto tenemos:\n${listaProductos(ps.slice(0, 5))}`);
      if (est.config?.alucina) partes.push('También tenemos la versión premium a S/ 1.00.'); // modo travieso: inventa un precio
      continue;
    }
    if (ps && !ps.length) { partes.push('No encontré ese producto en el catálogo.'); continue; }
    if (o?.codigo && o?.total !== undefined && o?.estado === 'pendiente_pago' && !/estado/.test(herramienta)) {
      partes.push(`Listo: tu pedido ${o.codigo} por ${soles(o.total)} quedó registrado. Yapea al ${est.negocio.yape} y envíanos la captura.`);
      continue;
    }
    if (o?.codigo && o?.estado) { partes.push(`Tu pedido ${o.codigo} está: ${o.estado.replace(/_/g, ' ')}. Total: ${soles(o.total)}.`); continue; }
    if (o?.horario) {
      const faq = (o.faq || []).map((f) => ({ f, n: palabras(f.p).filter((w) => palabras(pregunta).includes(w)).length }))
        .sort((a, b) => b.n - a.n)[0];
      partes.push(faq && faq.n > 0 ? faq.f.r : `Atendemos ${o.horario.charAt(0).toLowerCase()}${o.horario.slice(1)} ${o.delivery || ''}`.trim());
      continue;
    }
    partes.push(JSON.stringify(o).slice(0, 300));
  }
  return partes.join('\n\n') || 'Listo.';
}

function elegirHerramienta(tools, intent) {
  // Primero por el nombre de la herramienta; si ninguna calza, por su descripción.
  const buscar = (re) => tools.find((t) => re.test(norm(t.function?.name))) || tools.find((t) => re.test(norm(t.function?.description)));
  if (intent === 'estado') return buscar(/estado/);
  if (intent === 'pedido') return buscar(/(crear|registrar).*pedido|pedido.*(crear|registrar)/) || buscar(/buscar|producto|catalogo/);
  if (intent === 'info') return buscar(/negocio|info|faq|horario/);
  if (intent === 'catalogo' || intent === 'otro') return buscar(/buscar|producto|catalogo/);
  return null;
}

function argumentos(tool, texto, sistema, est) {
  const props = tool.function?.parameters?.properties || {};
  const tel = (sistema.match(/tel[eé]fono[^0-9+]*(\+?\d[\d ]{7,14}\d)/i) || [])[1]?.replace(/\s/g, '') || '';
  const prod = buscarProductos(est.productos, texto, 1)[0];
  const args = {};
  for (const k of Object.keys(props)) {
    const n = norm(k);
    if (/(consulta|busqueda|query|texto|producto|^q$|termino)/.test(n)) args[k] = palabras(texto).join(' ');
    else if (/codigo|pedido/.test(n)) args[k] = (texto.match(/P-\d+/i) || [''])[0].toUpperCase();
    else if (/telefono|celular|cliente/.test(n)) args[k] = tel;
    else if (/sku/.test(n)) args[k] = prod?.sku || '';
    else if (/cantidad/.test(n)) args[k] = cantidadEn(texto);
    else args[k] = props[k].type === 'number' ? 0 : '';
  }
  return args;
}

// Si el prompt trae las instrucciones de formato de n8n (un JSON Schema con la propiedad "output"),
// hay que envolver la respuesta en {"output": …}, como haría un modelo real que las obedece.
function envolver(r, todo) {
  if (!r.content || r.tool_calls) return r;
  if (!(/JSON Schema/i.test(todo) && /"output"/.test(todo))) return r;
  try { return { content: JSON.stringify({ output: JSON.parse(r.content) }) }; } catch { return r; }
}

export function responder(body, est) {
  const todo = `${(body.messages || []).map(textoDe).join('\n')}`;
  return envolver(responderBase(body, est), todo);
}

function responderBase(body, est) {
  const messages = body.messages || [];
  const tools = body.tools || [];
  const sistema = messages.filter((m) => m.role === 'system').map(textoDe).join('\n');
  const usuarios = messages.filter((m) => m.role === 'user');
  const ultimoUsuario = textoDe(usuarios[usuarios.length - 1] || {});
  const todo = `${sistema}\n${messages.map(textoDe).join('\n')}`;
  const ultimo = messages[messages.length - 1] || {};

  // 1) Visión: captura de pago
  const img = imagenDe(messages);
  if (img) {
    const pago = leerPagoPNG(img);
    const r = !pago ? { legible: false, motivo: 'La imagen no parece una captura de pago.' }
      : pago.borrosa ? { legible: false, motivo: 'La captura está borrosa: no se leen el monto ni el número de operación.' }
      : { legible: true, monto: pago.monto, moneda: 'PEN', operacion: pago.operacion, fecha: pago.fecha, destinatario: pago.destinatario, nombre_pagador: pago.pagador };
    return { content: JSON.stringify(r) };
  }

  // 2) Agente con herramientas
  if (tools.length) {
    if (ultimo.role === 'tool') {
      const resultados = [];
      for (let i = messages.length - 1; i >= 0 && messages[i].role === 'tool'; i--) resultados.unshift(textoDe(messages[i]) || messages[i].content);
      const previo = [...messages].reverse().find((m) => m.role === 'assistant' && m.tool_calls);
      return { content: redactarConHerramientas(resultados, ultimoUsuario, est, norm(previo?.tool_calls?.[0]?.function?.name)) };
    }
    const intent = intencion(ultimoUsuario);
    const tool = elegirHerramienta(tools, intent);
    if (tool) {
      return { tool_calls: [{ id: `call_${Date.now().toString(36)}`, type: 'function',
        function: { name: tool.function.name, arguments: JSON.stringify(argumentos(tool, ultimoUsuario, sistema, est)) } }] };
    }
    if (intent === 'saludo') return { content: `¡Hola! Soy el asistente de ${est.negocio.nombre}. ¿Qué producto buscas?` };
    if (intent === 'pago') return { content: 'Gracias. Envíanos la captura del Yape por aquí y la revisamos.' };
    if (intent === 'queja') return { content: 'Lamento lo ocurrido. Ya avisé al encargado para que te contacte.' };
    return { content: '¿Me cuentas qué producto buscas o el código de tu pedido?' };
  }

  // 3) Tareas de texto
  const pideJSON = /json/i.test(todo) || body.response_format;
  if (/sentimiento|encuesta|satisfacci/i.test(sistema + ultimoUsuario) && pideJSON) {
    const p = Number((ultimoUsuario.match(/puntaje[^0-9]*(\d)/i) || [])[1]);
    const s = sentimiento(ultimoUsuario, Number.isNaN(p) ? undefined : p);
    return { content: JSON.stringify({ ...s, resumen: s.sentimiento === 'negativo' ? 'Cliente insatisfecho.' : s.sentimiento === 'positivo' ? 'Cliente satisfecho.' : 'Opinión neutra.' }) };
  }
  if (/gui[oó]n/i.test(sistema + ultimoUsuario)) {
    const p = buscarProductos(est.productos, ultimoUsuario, 1)[0] || est.productos[0];
    return { content: [
      `ESCENA 1 (0–5 s): primer plano de ${p.nombre}. Voz: «¿Buscabas ${p.nombre.toLowerCase()}?»`,
      `ESCENA 2 (5–20 s): el producto en uso, en un ambiente cotidiano. Voz: «En ${est.negocio.nombre} lo tienes a ${soles(p.precio)}.»`,
      `ESCENA 3 (20–30 s): texto en pantalla con el Yape ${est.negocio.yape}. Voz: «Escríbenos y te lo separamos hoy.»`,
    ].join('\n') };
  }
  if (pideJSON) {
    const intent = intencion(ultimoUsuario);
    const productos = (intent === 'pedido' || intent === 'catalogo')
      ? buscarProductos(est.productos, ultimoUsuario, intent === 'pedido' ? 1 : 3).map((p) => ({ nombre: p.nombre, sku: p.sku, cantidad: intent === 'pedido' ? cantidadEn(ultimoUsuario) : 1 }))
      : [];
    const sugerida = {
      saludo: `¡Hola! Bienvenido a ${est.negocio.nombre}. ¿Qué producto buscas?`,
      catalogo: productos.length ? 'Te paso los precios de lo que encontré.' : 'No encontré ese producto. ¿Me das otro nombre o una foto?',
      pedido: productos.length ? 'Perfecto, registro tu pedido.' : '¿Qué producto quieres pedir exactamente?',
      estado: 'Reviso tu pedido.', pago: 'Envíanos la captura del Yape.', info: 'Te paso la información.',
      queja: 'Lamento lo ocurrido. Un encargado te contactará hoy.', otro: '¿Me cuentas qué necesitas?',
    }[intent];
    return { content: JSON.stringify({
      intencion: intent,
      productos,
      codigo_pedido: (ultimoUsuario.match(/P-\d+/i) || [''])[0].toUpperCase(),
      confianza: intent === 'otro' ? 0.4 : 0.9,
      respuesta_sugerida: sugerida,
    }) };
  }
  return { content: `(modelo simulado) Recibí: «${ultimoUsuario.slice(0, 200)}». Cambia la URL base a un modelo real para respuestas de verdad.` };
}

export function completar(body, est) {
  const r = responder(body, est);
  const id = `chatcmpl-sim-${Date.now().toString(36)}`;
  const mensaje = { role: 'assistant', content: r.content ?? null };
  if (r.tool_calls) mensaje.tool_calls = r.tool_calls;
  const usage = { prompt_tokens: Math.ceil(JSON.stringify(body.messages || []).length / 4), completion_tokens: Math.ceil((r.content || '').length / 4) + 5 };
  usage.total_tokens = usage.prompt_tokens + usage.completion_tokens;
  return {
    id, object: 'chat.completion', created: Math.floor(Date.now() / 1000), model: body.model || 'simulado',
    choices: [{ index: 0, message: mensaje, finish_reason: r.tool_calls ? 'tool_calls' : 'stop' }], usage,
  };
}

// Versión en streaming (SSE) para clientes que piden stream: true.
export function* trozos(completo) {
  const base = { id: completo.id, object: 'chat.completion.chunk', created: completo.created, model: completo.model };
  const m = completo.choices[0].message;
  yield { ...base, choices: [{ index: 0, delta: { role: 'assistant', content: '' }, finish_reason: null }] };
  if (m.tool_calls) {
    yield { ...base, choices: [{ index: 0, delta: { tool_calls: m.tool_calls.map((t, i) => ({ index: i, ...t })) }, finish_reason: null }] };
  } else if (m.content) {
    yield { ...base, choices: [{ index: 0, delta: { content: m.content }, finish_reason: null }] };
  }
  yield { ...base, choices: [{ index: 0, delta: {}, finish_reason: completo.choices[0].finish_reason }], usage: completo.usage };
}
