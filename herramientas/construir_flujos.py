#!/usr/bin/env python3
"""Genera los flujos de la Ruta n8n (flujos/*.json), listos para importar en n8n 2.x.

    python3 herramientas/construir_flujos.py

Cada flujo es el ejercicio de una sesión. Todos hablan con el Mostrador simulado
(http://localhost:5690) y, si usan IA, con su modelo simulado. Para usar un modelo
real se cambia la credencial; el flujo no cambia.
"""
import hashlib
import json
import pathlib
import uuid

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "flujos"
NS = uuid.UUID("7d3c5f2e-5b1a-4c8e-9d0f-1a2b3c4d5e6f")

CRED_IA = {"deepSeekApi": {"id": "cRutaDeepSeek001", "name": "IA · DeepSeek (o simulado)"}}
CRED_VISION = {"httpHeaderAuth": {"id": "cRutaVision00001", "name": "IA · Visión (Authorization)"}}
SIM = "$('Config').first().json.sim"
TEL = "$('Config').first().json.telefono"


def wid(nombre):
    """Id estable de 16 caracteres para cada flujo (así un flujo puede llamar a otro)."""
    h = hashlib.sha1(nombre.encode()).hexdigest()
    alf = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    n = int(h, 16)
    s = ""
    while len(s) < 16:
        s += alf[n % 62]
        n //= 62
    return s


IDS = {k: wid("ruta-n8n-" + k) for k in
       ["b1", "b2", "b3", "m1", "m2", "m3", "errores", "a1", "a2-postventa", "a2-contenido", "a2-evaluacion", "a3-vigia", "a3-puerta"]}


class Flujo:
    def __init__(self, clave, nombre):
        self.clave, self.nombre = clave, nombre
        self.nodos, self.con = [], {}

    def n(self, nombre, tipo, version, params, pos, **extra):
        nodo = {"parameters": params, "id": str(uuid.uuid5(NS, f"{self.clave}/{nombre}")), "name": nombre,
                "type": tipo, "typeVersion": version, "position": list(pos)}
        if tipo.endswith((".webhook", ".formTrigger", ".wait")):
            nodo["webhookId"] = str(uuid.uuid5(NS, f"{self.clave}/{nombre}/webhook"))
        nodo.update(extra)
        self.nodos.append(nodo)
        return nombre

    def c(self, desde, hacia, salida=0, tipo="main"):
        lst = self.con.setdefault(desde, {}).setdefault(tipo, [])
        while len(lst) <= salida:
            lst.append([])
        lst[salida].append({"node": hacia, "type": tipo, "index": 0})

    def cadena(self, *nombres):
        for a, b in zip(nombres, nombres[1:]):
            self.c(a, b)

    def nota(self, texto, pos, ancho=420, alto=260, color=7):
        k = sum(1 for x in self.nodos if x["type"].endswith("stickyNote"))
        self.n(f"Nota {k + 1}", "n8n-nodes-base.stickyNote", 1, {"content": texto, "height": alto, "width": ancho, "color": color}, pos)

    def json(self, errores=True, extra_settings=None):
        settings = {"executionOrder": "v1", "timezone": "America/Lima", "saveManualExecutions": True}
        if errores and self.clave != "errores":
            settings["errorWorkflow"] = IDS["errores"]
        settings.update(extra_settings or {})
        return {"id": IDS[self.clave], "name": self.nombre, "nodes": self.nodos, "connections": self.con,
                "settings": settings, "active": False, "pinData": {}, "meta": {"templateCredsSetupCompleted": False},
                "tags": []}


# ---------- fábricas de nodos ----------
def cond(expr):
    return {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
            "conditions": [{"id": str(uuid.uuid5(NS, expr)), "leftValue": "={{ " + expr + " }}", "rightValue": "",
                            "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
            "combinator": "and"}


def si(f, nombre, expr, pos):
    return f.n(nombre, "n8n-nodes-base.if", 2.2, {"conditions": cond(expr), "looseTypeValidation": True, "options": {}}, pos)


def switch(f, nombre, reglas, pos, fallback="otro"):
    vals = [{"conditions": cond(expr), "renameOutput": True, "outputKey": clave} for clave, expr in reglas]
    return f.n(nombre, "n8n-nodes-base.switch", 3.2,
               {"rules": {"values": vals}, "looseTypeValidation": True,
                "options": {"fallbackOutput": "extra", "renameFallbackOutput": fallback}}, pos)


def campos(f, nombre, pares, pos, conservar=False):
    asig = []
    for k, v in pares:
        tipo = "string"
        if isinstance(v, tuple):
            v, tipo = v
        asig.append({"id": str(uuid.uuid5(NS, f"{f.clave}/{nombre}/{k}")), "name": k, "value": v, "type": tipo})
    p = {"mode": "manual", "assignments": {"assignments": asig}, "options": {}}
    if conservar:
        p["includeOtherFields"] = True
    return f.n(nombre, "n8n-nodes-base.set", 3.4, p, pos)


def config(f, pos, extra=(), conservar=True):
    return campos(f, "Config", [("sim", "http://localhost:5690")] + list(extra), pos, conservar)


def http(f, nombre, metodo, url, pos, cuerpo=None, query=None, sin_error=False, completa=False, siempre=False,
         reintentos=None, en_error=None, cred=None, timeout=None, herramienta=None):
    p = {"method": metodo, "url": url, "options": {}}
    if query:
        p["sendQuery"] = True
        p["queryParameters"] = {"parameters": [{"name": k, "value": v} for k, v in query]}
    if cuerpo is not None:
        p["sendBody"] = True
        p["specifyBody"] = "json"
        p["jsonBody"] = cuerpo
    if sin_error or completa:
        p["options"]["response"] = {"response": {"fullResponse": completa, "neverError": sin_error}}
    if timeout:
        p["options"]["timeout"] = timeout
    extra = {}
    if cred:
        p["authentication"] = "genericCredentialType"
        p["genericAuthType"] = "httpHeaderAuth"
        extra["credentials"] = cred
    if siempre:
        extra["alwaysOutputData"] = True
    if reintentos:
        extra.update({"retryOnFail": True, "maxTries": reintentos[0], "waitBetweenTries": reintentos[1]})
    if en_error:
        extra["onError"] = en_error
    tipo = "n8n-nodes-base.httpRequest"
    if herramienta:
        tipo = "n8n-nodes-base.httpRequestTool"
        p["toolDescription"] = herramienta
        p["descriptionType"] = "manual"
    return f.n(nombre, tipo, 4.2, p, pos, **extra)


def responder(f, nombre, expr, pos, codigo=None):
    p = {"respondWith": "json", "responseBody": "={{ JSON.stringify({ respuesta: " + expr + " }) }}", "options": {}}
    if codigo:
        p["options"]["responseCode"] = codigo
    return f.n(nombre, "n8n-nodes-base.respondToWebhook", 1.1, p, pos)


def webhook(f, nombre, ruta, pos, modo="responseNode"):
    return f.n(nombre, "n8n-nodes-base.webhook", 2, {"httpMethod": "POST", "path": ruta, "responseMode": modo, "options": {}}, pos)


def codigo(f, nombre, js, pos, **extra):
    return f.n(nombre, "n8n-nodes-base.code", 2, {"jsCode": js.strip() + "\n"}, pos, **extra)


def mensaje(f, nombre, texto_expr, pos, adjunto=None, tel=TEL):
    obj = "telefono: " + tel + ", texto: " + texto_expr + (", adjunto_url: " + adjunto if adjunto else "")
    return http(f, nombre, "POST", "={{ " + SIM + " }}/api/mensajes", pos, cuerpo="={{ JSON.stringify({ " + obj + " }) }}")


def alerta(f, nombre, nivel, titulo_expr, detalle_expr, pos, acciones=None):
    obj = f"nivel: '{nivel}', titulo: {titulo_expr}, detalle: {detalle_expr}"
    if acciones:
        obj += ", acciones: " + acciones
    return http(f, nombre, "POST", "={{ " + SIM + " }}/api/alertas", pos, cuerpo="={{ JSON.stringify({ " + obj + " }) }}")


def modelo_ia(f, nombre, pos, json_mode=False):
    opciones = {"temperature": 0.2}
    if json_mode:
        opciones["responseFormat"] = "json_object"
    return f.n(nombre, "@n8n/n8n-nodes-langchain.lmChatDeepSeek", 1.1, {"model": "deepseek-flash", "options": opciones}, pos, credentials=CRED_IA)


def cadena_ia(f, nombre, texto, sistema, pos, parser=True):
    p = {"promptType": "define", "text": texto, "hasOutputParser": parser,
         "messages": {"messageValues": [{"message": sistema}]}}
    return f.n(nombre, "@n8n/n8n-nodes-langchain.chainLlm", 1.5, p, pos)


def parser(f, nombre, ejemplo, pos):
    # schemaType va explícito: si falta, n8n usa un esquema vacío y la salida llega como {} sin avisar.
    return f.n(nombre, "@n8n/n8n-nodes-langchain.outputParserStructured", 1.3,
               {"schemaType": "fromJson", "jsonSchemaExample": json.dumps(ejemplo, ensure_ascii=False, indent=2)}, pos)


def aprobacion(f, prefijo, pos):
    """Wait que se reanuda cuando el dueño pulsa Aprobar o Rechazar en el panel (o vence en 2 horas)."""
    return f.n(f"{prefijo}", "n8n-nodes-base.wait", 1.1,
               {"resume": "webhook", "httpMethod": "GET", "limitWaitTime": True, "limitType": "afterTimeInterval",
                "resumeAmount": 2, "resumeUnit": "hours", "options": {}}, pos)


# La URL de reanudación ya trae su firma (?signature=…): la decisión va con & para no romperla.
ACCIONES = ("[{ texto: 'Aprobar', url: $execution.resumeUrl + ($execution.resumeUrl.includes('?') ? '&' : '?') + 'decision=aprobar' }, "
            "{ texto: 'Rechazar', url: $execution.resumeUrl + ($execution.resumeUrl.includes('?') ? '&' : '?') + 'decision=rechazar' }]")


# =====================================================================
# CURSO 1 · BÁSICO
# =====================================================================
def b1():
    f = Flujo("b1", "B1 · Registro de clientes (formulario → API → bienvenida)")
    f.nota("## B1 · Tu primer flujo útil\nUn formulario público registra clientes en el negocio y les manda un mensaje de bienvenida.\n\n"
           "**Nodos:** Form Trigger, Edit Fields, If, HTTP Request, Form (final).\n\n"
           "**La trampa:** un celular mal escrito. El If lo frena antes de tocar la base.\n\n"
           "**Prueba:** botón *Test workflow* y llena el formulario. Registra dos veces el mismo celular: la API no duplica (`repetido: true`).",
           (-460, -300), 440, 300, 5)
    f.n("Formulario de registro", "n8n-nodes-base.formTrigger", 2.2, {
        "formTitle": "Regístrate y recibe nuestras ofertas",
        "formDescription": "Déjanos tus datos y te escribimos por WhatsApp.",
        "formFields": {"values": [
            {"fieldLabel": "Nombre", "placeholder": "Rosa Quispe", "requiredField": True},
            {"fieldLabel": "Celular", "placeholder": "987654321", "requiredField": True},
            {"fieldLabel": "Correo", "fieldType": "email", "placeholder": "rosa@correo.com"},
            {"fieldLabel": "¿Cómo nos conociste?", "fieldType": "dropdown",
             "fieldOptions": {"values": [{"option": "Facebook"}, {"option": "TikTok"}, {"option": "Me recomendaron"}, {"option": "Pasé por la tienda"}]}},
        ]},
        "responseMode": "lastNode",
        "options": {"path": "registro"},
    }, (0, 0))
    config(f, (220, 0), conservar=False)
    campos(f, "Limpiar datos", [
        ("nombre", "={{ $('Formulario de registro').item.json['Nombre'].trim() }}"),
        ("telefono", "={{ $('Formulario de registro').item.json['Celular'].replace(/\\D/g, '') }}"),
        ("correo", "={{ ($('Formulario de registro').item.json['Correo'] || '').trim().toLowerCase() }}"),
        ("origen", "={{ $('Formulario de registro').item.json['¿Cómo nos conociste?'] || 'formulario' }}"),
    ], (440, 0))
    si(f, "¿Celular válido?", "/^9\\d{8}$/.test($json.telefono)", (660, 0))
    http(f, "Guardar cliente", "POST", "={{ " + SIM + " }}/api/clientes", (900, -100),
         cuerpo="={{ JSON.stringify({ nombre: $json.nombre, telefono: $json.telefono, correo: $json.correo, origen: $json.origen }) }}")
    http(f, "Datos del negocio", "GET", "={{ " + SIM + " }}/api/negocio", (1120, -100))
    mensaje(f, "Mensaje de bienvenida",
            "($('Guardar cliente').item.json.repetido ? '¡Qué gusto verte de nuevo, ' : '¡Hola, ') + $('Limpiar datos').item.json.nombre.split(' ')[0] + '! "
            "Gracias por registrarte en ' + $json.nombre + '. Pregúntame por cualquier producto cuando quieras.'",
            (1340, -100), tel="$('Guardar cliente').item.json.telefono")
    f.n("Listo", "n8n-nodes-base.form", 1, {"operation": "completion", "completionTitle": "¡Listo, ya estás registrado!",
                                             "completionMessage": "Te acabamos de escribir por WhatsApp.", "options": {}}, (1560, -100))
    f.n("Celular inválido", "n8n-nodes-base.form", 1, {"operation": "completion", "completionTitle": "Revisa tu celular",
                                                       "completionMessage": "Escribe tus 9 dígitos, empezando con 9. Vuelve a abrir el formulario.", "options": {}}, (900, 120))
    f.cadena("Formulario de registro", "Config", "Limpiar datos", "¿Celular válido?")
    f.c("¿Celular válido?", "Guardar cliente", 0)
    f.c("¿Celular válido?", "Celular inválido", 1)
    f.cadena("Guardar cliente", "Datos del negocio", "Mensaje de bienvenida", "Listo")
    return f.json(errores=False)


def b2():
    f = Flujo("b2", "B2 · Respondedor del catálogo (webhook → decisiones → respuesta)")
    f.nota("## B2 · Datos y decisiones\nEl chat del cliente llega por un webhook. Un Switch decide qué pidió y el flujo responde con datos reales del negocio.\n\n"
           "**Nodos:** Webhook, Switch, HTTP Request, Code, Respond to Webhook.\n\n"
           "**La trampa:** buscar un producto que no existe. La API devuelve una lista vacía y, sin *Always Output Data*, el flujo se corta y el cliente se queda esperando.\n\n"
           "**Ojo:** solo un flujo puede escuchar `mostrador-chat` a la vez. Desactiva los demás.",
           (-460, -320), 440, 320, 5)
    webhook(f, "Mensaje del cliente", "mostrador-chat", (0, 0))
    config(f, (220, 0), [("telefono", "={{ $json.body.telefono }}"), ("texto", "={{ ($json.body.texto || '').toLowerCase() }}")])
    switch(f, "¿Qué pide?", [
        ("estado", "/p-\\d+/.test($json.texto)"),
        ("horario", "/(horario|abren|cierran|direcci|delivery|envío|envio)/.test($json.texto)"),
        ("catalogo", "/(precio|cuánto|cuanto|tienen|hay |venden|cuesta)/.test($json.texto)"),
        ("saludo", "/^(hola|buenas|buen d)/.test($json.texto)"),
    ], (440, 0))
    http(f, "Buscar pedido", "GET", "={{ " + SIM + " }}/api/pedidos/{{ $json.texto.match(/p-\\d+/)[0].toUpperCase() }}", (700, -260), sin_error=True,
         query=[("telefono", "={{ " + TEL + " }}")])
    responder(f, "Responder estado", "$json.codigo ? 'Tu pedido ' + $json.codigo + ' está: ' + $json.estado.replaceAll('_', ' ') + '. Total S/ ' + $json.total.toFixed(2) + '.' : 'No encontré ese pedido. Revisa el código, por ejemplo P-0001.'", (920, -260))
    http(f, "Datos del negocio", "GET", "={{ " + SIM + " }}/api/negocio", (700, -90))
    responder(f, "Responder horario", "'Atendemos ' + $json.horario.charAt(0).toLowerCase() + $json.horario.slice(1) + ' ' + $json.delivery", (920, -90))
    http(f, "Buscar en el catálogo", "GET", "={{ " + SIM + " }}/api/productos", (700, 80), query=[("q", "={{ $json.texto }}")], siempre=True)
    codigo(f, "Armar la lista", """
// La API devuelve un producto por item. Si no encontró nada, llega un solo item vacío.
const productos = $input.all().map(i => i.json).filter(p => p.sku);
if (!productos.length) {
  return [{ json: { texto: 'No encontré ese producto. ¿Me das otro nombre o la marca?' } }];
}
const lineas = productos.slice(0, 5).map(p => `• ${p.nombre}: S/ ${p.precio.toFixed(2)}${p.stock > 0 ? '' : ' (agotado)'}`);
return [{ json: { texto: 'Esto tenemos:\\n' + lineas.join('\\n') + '\\n\\nPara pedir, escribe el producto y la cantidad.' } }];
""", (920, 80))
    responder(f, "Responder catálogo", "$json.texto", (1140, 80))
    responder(f, "Responder saludo", "'¡Hola! Pregúntame por precios, por nuestro horario o por tu pedido (por ejemplo, P-0001).'", (700, 250))
    responder(f, "Responder menú", "'Puedo ayudarte con: precios de productos, horario y delivery, o el estado de tu pedido (P-0001).'", (700, 400))
    f.cadena("Mensaje del cliente", "Config", "¿Qué pide?")
    f.c("¿Qué pide?", "Buscar pedido", 0)
    f.c("¿Qué pide?", "Datos del negocio", 1)
    f.c("¿Qué pide?", "Buscar en el catálogo", 2)
    f.c("¿Qué pide?", "Responder saludo", 3)
    f.c("¿Qué pide?", "Responder menú", 4)
    f.cadena("Buscar pedido", "Responder estado")
    f.cadena("Datos del negocio", "Responder horario")
    f.cadena("Buscar en el catálogo", "Armar la lista", "Responder catálogo")
    return f.json(errores=False)


def b3():
    f = Flujo("b3", "B3 · Reporte diario de ventas (horario → resumen → aviso)")
    f.nota("## B3 · El reloj trabaja por ti\nTodos los días a las 9:00 p. m. (hora de Lima) arma el resumen de ventas y lo deja en las alertas del dueño.\n\n"
           "**Nodos:** Schedule Trigger, Filter, Summarize, Code, HTTP Request.\n\n"
           "**La trampa:** un día sin ventas. Filter y Summarize reciben cero items; el reporte igual tiene que salir y decir «0».\n\n"
           "**Reto:** mándalo también por correo (nodo Gmail o Send Email).",
           (-460, -320), 440, 300, 5)
    f.n("Todos los días 9 p. m.", "n8n-nodes-base.scheduleTrigger", 1.2, {"rule": {"interval": [{"field": "cronExpression", "expression": "0 21 * * *"}]}}, (0, -80))
    f.n("Probar ahora", "n8n-nodes-base.manualTrigger", 1, {}, (0, 80))
    config(f, (220, 0), [("desde", "={{ $now.setZone('America/Lima').startOf('day').toUTC().toISO() }}"),
                         ("fecha", "={{ $now.setZone('America/Lima').toFormat('dd/MM/yyyy') }}")], conservar=False)
    http(f, "Pedidos de hoy", "GET", "={{ " + SIM + " }}/api/pedidos", (440, 0), query=[("desde", "={{ $json.desde }}")], siempre=True)
    f.n("Solo vendidos", "n8n-nodes-base.filter", 2.2, {"conditions": cond("['pagado','en_preparacion','enviado','entregado'].includes($json.estado)"),
                                                        "looseTypeValidation": True, "options": {}}, (660, 0), alwaysOutputData=True)
    f.n("Totales", "n8n-nodes-base.summarize", 1.1, {"fieldsToSummarize": {"values": [
        {"aggregation": "count", "field": "codigo"}, {"aggregation": "sum", "field": "total"}]}, "options": {}}, (880, 0))
    codigo(f, "Armar reporte", """
const t = $input.first().json;
const vendidos = t.count_codigo || 0;
const ventas = t.sum_total || 0;
const todos = $('Pedidos de hoy').all().map(i => i.json).filter(p => p.codigo);
const pendientes = todos.filter(p => p.estado === 'pendiente_pago');

// Productos más vendidos del día
const cuenta = {};
for (const p of todos.filter(p => p.estado !== 'pendiente_pago' && p.estado !== 'anulado'))
  for (const it of p.items) cuenta[it.nombre] = (cuenta[it.nombre] || 0) + it.cantidad;
const top = Object.entries(cuenta).sort((a, b) => b[1] - a[1]).slice(0, 3);

const fila = (a, b) => `<tr><td>${a}</td><td style="text-align:right">${b}</td></tr>`;
const html = `<table>
${fila('Pedidos vendidos', vendidos)}
${fila('Ventas del día', 'S/ ' + ventas.toFixed(2))}
${fila('Ticket promedio', 'S/ ' + (vendidos ? ventas / vendidos : 0).toFixed(2))}
${fila('Pendientes de pago', pendientes.length + (pendientes.length ? ' (' + pendientes.map(p => p.codigo).join(', ') + ')' : ''))}
</table>
<p><strong>Lo más vendido:</strong> ${top.length ? top.map(([n, c]) => `${n} (${c})`).join(', ') : 'nada todavía'}</p>`;
return [{ json: { vendidos, ventas, pendientes: pendientes.length, html } }];
""", (1100, 0))
    alerta(f, "Avisar al dueño", "info", "'Reporte del ' + $('Config').first().json.fecha + ': S/ ' + $json.ventas.toFixed(2) + ' en ' + $json.vendidos + ' pedidos'", "$json.html", (1320, 0))
    f.c("Todos los días 9 p. m.", "Config")
    f.c("Probar ahora", "Config")
    f.cadena("Config", "Pedidos de hoy", "Solo vendidos", "Totales", "Armar reporte", "Avisar al dueño")
    return f.json(errores=False)


# =====================================================================
# CURSO 2 · MEDIO
# =====================================================================
ESQUEMA_PEDIDO = {"intencion": "pedido", "productos": [{"sku": "BOT-001", "nombre": "Paracetamol 500 mg", "cantidad": 2}],
                  "codigo_pedido": "", "respuesta_sugerida": "Perfecto, registro tu pedido."}


def m1():
    f = Flujo("m1", "M1 · Pedidos con IA (entender → validar → registrar)")
    f.nota("## M1 · La IA entiende el pedido\nEl modelo clasifica el mensaje y extrae productos y cantidades en JSON. **El flujo** valida contra el catálogo y registra el pedido.\n\n"
           "**Nodos:** Basic LLM Chain, DeepSeek Chat Model, Structured Output Parser, Aggregate, Switch.\n\n"
           "**Regla de oro:** los precios y totales salen de tu API, nunca del modelo.\n\n"
           "**La trampa:** «quiero 500 paracetamol». El modelo lo entiende perfecto; la API responde 422 (no hay stock) y el flujo se lo explica al cliente.",
           (-460, -360), 460, 330, 5)
    webhook(f, "Mensaje del cliente", "mostrador-chat", (0, 0))
    config(f, (220, 0), [("telefono", "={{ $json.body.telefono }}"), ("texto", "={{ $json.body.texto || '' }}")])
    http(f, "Datos del negocio", "GET", "={{ " + SIM + " }}/api/negocio", (440, 0))
    http(f, "Catálogo", "GET", "={{ " + SIM + " }}/api/productos", (660, 0))
    f.n("Juntar catálogo", "n8n-nodes-base.aggregate", 1, {"aggregate": "aggregateAllItemData", "destinationFieldName": "productos", "options": {}}, (880, 0))
    cadena_ia(f, "Entender el mensaje", "={{ $('Config').first().json.texto }}",
              "=Eres el asistente de {{ $('Datos del negocio').first().json.nombre }}. Lee el mensaje del cliente y responde SOLO en JSON con:\n"
              "- intencion: saludo | catalogo | pedido | estado | pago | info | queja | otro\n"
              "- productos: lista de {sku, nombre, cantidad} usando SOLO los SKU del catálogo (si no está, no lo pongas)\n"
              "- codigo_pedido: el código si menciona uno, como P-0001\n"
              "- respuesta_sugerida: una frase corta y amable\n\n"
              "Catálogo:\n{{ $json.productos.map(p => p.sku + ' | ' + p.nombre).join('\\n') }}",
              (1100, 0))
    modelo_ia(f, "Modelo de IA", (1040, 220), json_mode=True)
    parser(f, "Formato JSON", ESQUEMA_PEDIDO, (1260, 220))
    switch(f, "¿Qué quiere?", [
        ("pedido", "$json.output.intencion === 'pedido'"),
        ("catalogo", "$json.output.intencion === 'catalogo'"),
        ("estado", "$json.output.intencion === 'estado' && !!$json.output.codigo_pedido"),
    ], (1460, 0), fallback="conversar")
    # pedido
    si(f, "¿Entendí productos?", "($json.output.productos || []).filter(p => p.sku).length > 0", (1700, -280))
    http(f, "Crear pedido", "POST", "={{ " + SIM + " }}/api/pedidos", (1920, -360),
         cuerpo="={{ JSON.stringify({ telefono: " + TEL + ", canal: 'chat-ia', items: $json.output.productos.filter(p => p.sku).map(p => ({ sku: p.sku, cantidad: p.cantidad || 1 })) }) }}",
         sin_error=True, completa=True)
    si(f, "¿Se creó?", "$json.statusCode === 201", (2140, -360))
    responder(f, "Confirmar pedido",
              "'Listo, tu pedido ' + $json.body.codigo + ':\\n' + $json.body.items.map(i => '• ' + i.cantidad + ' × ' + i.nombre + ' (S/ ' + (i.precio * i.cantidad).toFixed(2) + ')').join('\\n') + "
              "'\\nTotal: S/ ' + $json.body.total.toFixed(2) + '\\n\\nYapea al ' + $('Datos del negocio').first().json.yape + ' y envíanos la captura por aquí.'",
              (2360, -440))
    responder(f, "Explicar problema", "'No pude registrar tu pedido: ' + $json.body.error + '. ¿Lo ajustamos?'", (2360, -280))
    responder(f, "Pedir detalle", "'¿Qué producto quieres y cuántos? Por ejemplo: «quiero 2 paracetamol».'", (1920, -200))
    # catálogo: precios del catálogo, no del modelo
    codigo(f, "Precios reales", """
const catalogo = $('Juntar catálogo').first().json.productos;
const pedidos = ($json.output.productos || []).map(p => catalogo.find(c => c.sku === p.sku)).filter(Boolean);
if (!pedidos.length) return [{ json: { texto: 'No encontré ese producto. ¿Me das otro nombre?' } }];
return [{ json: { texto: pedidos.map(p => `• ${p.nombre}: S/ ${p.precio.toFixed(2)}${p.stock > 0 ? '' : ' (agotado)'}`).join('\\n') } }];
""", (1700, 0))
    responder(f, "Responder precios", "$json.texto", (1920, 0))
    http(f, "Buscar pedido", "GET", "={{ " + SIM + " }}/api/pedidos/{{ $json.output.codigo_pedido }}", (1700, 160), sin_error=True,
         query=[("telefono", "={{ " + TEL + " }}")])
    responder(f, "Responder estado", "$json.codigo ? 'Tu pedido ' + $json.codigo + ' está: ' + $json.estado.replaceAll('_', ' ') + '.' : 'No encontré ese pedido.'", (1920, 160))
    responder(f, "Responder", "$json.output.respuesta_sugerida", (1700, 320))
    f.cadena("Mensaje del cliente", "Config", "Datos del negocio", "Catálogo", "Juntar catálogo", "Entender el mensaje", "¿Qué quiere?")
    f.c("Modelo de IA", "Entender el mensaje", tipo="ai_languageModel")
    f.c("Formato JSON", "Entender el mensaje", tipo="ai_outputParser")
    f.c("¿Qué quiere?", "¿Entendí productos?", 0)
    f.c("¿Qué quiere?", "Precios reales", 1)
    f.c("¿Qué quiere?", "Buscar pedido", 2)
    f.c("¿Qué quiere?", "Responder", 3)
    f.c("¿Entendí productos?", "Crear pedido", 0)
    f.c("¿Entendí productos?", "Pedir detalle", 1)
    f.c("Crear pedido", "¿Se creó?")
    f.c("¿Se creó?", "Confirmar pedido", 0)
    f.c("¿Se creó?", "Explicar problema", 1)
    f.cadena("Precios reales", "Responder precios")
    f.cadena("Buscar pedido", "Responder estado")
    return f.json()


def m2():
    f = Flujo("m2", "M2 · Verificador de pagos Yape (visión + aprobación humana)")
    f.nota("## M2 · La IA lee el Yape y tú apruebas lo dudoso\nResponde al instante, lee la captura con un modelo de visión, valida contra el pedido y, si algo no cuadra, **te pide aprobación** y espera.\n\n"
           "**Nodos:** Respond to Webhook (temprano), HTTP Request a la API de visión, Code, Wait (reanudar por webhook), Execute Workflow.\n\n"
           "**Las trampas** (el simulador las genera): captura borrosa, monto distinto, operación repetida, foto que no es un pago.\n\n"
           "**La última defensa es la base:** aunque apruebes, la API rechaza una operación repetida (409).",
           (-460, -380), 460, 340, 5)
    webhook(f, "Captura del cliente", "mostrador-pago", (0, 0))
    config(f, (220, 0), [("telefono", "={{ $json.body.telefono }}"), ("imagen", "={{ $json.body.imagen_base64 }}"),
                         ("vision_url", "http://localhost:5690/v1"), ("vision_modelo", "simulado-vision")], conservar=False)
    responder(f, "Acuse de recibo", "'Recibí tu captura. La reviso en un momento.'", (440, 0))
    http(f, "Pedido pendiente", "GET", "={{ " + SIM + " }}/api/pedidos", (660, 0),
         query=[("telefono", "={{ " + TEL + " }}"), ("estado", "pendiente_pago")], siempre=True)
    codigo(f, "Último pendiente", """
// No confíes en que la API filtró: si el teléfono viene vacío, te devolvería pedidos de otros clientes.
const tel = String($('Config').first().json.telefono || '').replace(/\D/g, '').slice(-9);
const pendientes = $input.all().map(i => i.json).filter(p => p.codigo && tel.length === 9 && p.telefono.endsWith(tel));
return [{ json: { pedido: pendientes.at(-1) || null } }];
""", (880, 0))
    si(f, "¿Tiene pedido?", "$json.pedido !== null", (1100, 0))
    mensaje(f, "Avisar: sin pedido", "'No encuentro un pedido pendiente de pago con tu número. ¿Me pasas el código del pedido?'", (1320, 160))
    http(f, "Leer captura con IA", "POST", "={{ $('Config').first().json.vision_url }}/chat/completions", (1320, -80), cred=CRED_VISION,
         cuerpo="={{ JSON.stringify({ model: $('Config').first().json.vision_modelo, response_format: { type: 'json_object' }, temperature: 0, messages: ["
                "{ role: 'system', content: 'Lees capturas de pago de Yape. Responde SOLO en JSON: {\"legible\": bool, \"monto\": number, \"operacion\": string, \"fecha\": string, \"destinatario\": string, \"motivo\": string}. Si la imagen no es un pago o no se lee bien, legible=false y explica en motivo.' }, "
                "{ role: 'user', content: [ { type: 'text', text: 'Lee esta captura.' }, { type: 'image_url', image_url: { url: 'data:image/png;base64,' + $('Config').first().json.imagen } } ] } ] }) }}",
         reintentos=(2, 2000), timeout=60000)
    codigo(f, "Interpretar lectura", """
// El modelo devuelve texto: lo convertimos a JSON sin confiar a ciegas.
let leido;
try {
  const txt = $json.choices[0].message.content.replace(/```json|```/g, '').trim();
  leido = JSON.parse(txt);
} catch (e) {
  leido = { legible: false, motivo: 'La IA no devolvió un JSON válido.' };
}
const pedido = $('Último pendiente').first().json.pedido;
return [{ json: { leido, pedido } }];
""", (1540, -80))
    http(f, "¿Operación ya usada?", "GET", "={{ " + SIM + " }}/api/pagos", (1760, -80),
         query=[("operacion", "={{ $json.leido.operacion || 'sin-operacion' }}")], siempre=True)
    codigo(f, "Decidir", """
const { leido, pedido } = $('Interpretar lectura').first().json;
const usada = $input.all().map(i => i.json).find(p => p.operacion);
const problemas = [];
if (!leido.legible) problemas.push(leido.motivo || 'La captura no se lee.');
else {
  if (typeof leido.monto !== 'number' || Math.abs(leido.monto - pedido.total) > 0.009)
    problemas.push(`El monto leído (S/ ${Number(leido.monto || 0).toFixed(2)}) no coincide con el total del pedido (S/ ${pedido.total.toFixed(2)}).`);
  if (!leido.operacion) problemas.push('No se ve el número de operación.');
  if (usada) problemas.push(`La operación ${usada.operacion} ya se usó en el pedido ${usada.pedido}.`);
}
return [{ json: { leido, pedido, problemas, ok: problemas.length === 0 } }];
""", (1980, -80))
    si(f, "¿Todo cuadra?", "$json.ok", (2200, -80))
    # camino automático
    http(f, "Registrar pago", "POST", "={{ " + SIM + " }}/api/pagos", (2440, -240),
         cuerpo="={{ JSON.stringify({ pedido: $json.pedido.codigo, operacion: $json.leido.operacion, monto: $json.leido.monto, verificado_por: 'ia' }) }}",
         sin_error=True, completa=True)
    si(f, "¿Pago registrado?", "$json.statusCode === 201", (2660, -240))
    mensaje(f, "Confirmar al cliente", "'¡Pago confirmado! ✅ Pedido ' + $json.body.pedido.codigo + '. En un momento te llega tu boleta.'", (2880, -320))
    campos(f, "Pedido para boleta", [("pedido", "={{ $('¿Pago registrado?').item.json.body.pedido.codigo }}")], (3100, -320))
    f.n("Emitir boleta (M3)", "n8n-nodes-base.executeWorkflow", 1.2, {
        "workflowId": {"__rl": True, "value": IDS["m3"], "mode": "id"},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {}, "matchingColumns": [], "schema": [], "attemptToConvertTypes": False, "convertFieldsToString": True},
        "options": {"waitForSubWorkflow": True}}, (3320, -320))
    alerta(f, "Avisar: pago rechazado por la API", "error", "'La API rechazó el pago de ' + $('Decidir').item.json.pedido.codigo", "$json.body.error", (2880, -160))
    # camino humano
    alerta(f, "Pedir aprobación", "aprobacion",
           "'Revisar pago de ' + $json.pedido.codigo + ' (S/ ' + $json.pedido.total.toFixed(2) + ')'",
           "'Problemas:\\n- ' + $json.problemas.join('\\n- ') + '\\n\\nLo que leyó la IA:\\n' + JSON.stringify($json.leido, null, 2)",
           (2440, 80), acciones=ACCIONES)
    mensaje(f, "Avisar: en revisión", "'Estamos revisando tu pago con el encargado. Te confirmamos en unos minutos.'", (2660, 80))
    aprobacion(f, "Esperar decisión", (2880, 80))
    si(f, "¿Aprobado?", "$json.query && $json.query.decision === 'aprobar'", (3100, 80))
    http(f, "Registrar pago aprobado", "POST", "={{ " + SIM + " }}/api/pagos", (3320, 0),
         cuerpo="={{ JSON.stringify({ pedido: $('Decidir').item.json.pedido.codigo, operacion: $('Decidir').item.json.leido.operacion || ('manual-' + $execution.id), monto: $('Decidir').item.json.leido.monto ?? $('Decidir').item.json.pedido.total, verificado_por: 'humano', forzado: true, nota: $('Decidir').item.json.problemas.join(' ') }) }}",
         sin_error=True, completa=True)
    si(f, "¿Aprobado registrado?", "$json.statusCode === 201", (3540, 0))
    mensaje(f, "Confirmar (aprobado)", "'¡Pago confirmado! ✅ Pedido ' + $json.body.pedido.codigo + '. En un momento te llega tu boleta.'", (3760, -80))
    campos(f, "Pedido para boleta (aprobado)", [("pedido", "={{ $('¿Aprobado registrado?').item.json.body.pedido.codigo }}")], (3980, -80))
    f.n("Emitir boleta (M3) ", "n8n-nodes-base.executeWorkflow", 1.2, {
        "workflowId": {"__rl": True, "value": IDS["m3"], "mode": "id"},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {}, "matchingColumns": [], "schema": [], "attemptToConvertTypes": False, "convertFieldsToString": True},
        "options": {"waitForSubWorkflow": True}}, (4200, -80))
    mensaje(f, "Avisar: no se pudo", "'No pudimos registrar tu pago: ' + $json.body.error + '. Un encargado te escribirá.'", (3760, 80))
    mensaje(f, "Avisar: rechazado", "'No pudimos validar tu pago: ' + $('Decidir').item.json.problemas.join(' ') + ' Si crees que es un error, envíanos otra captura.'", (3320, 200))
    f.cadena("Captura del cliente", "Config", "Acuse de recibo", "Pedido pendiente", "Último pendiente", "¿Tiene pedido?")
    f.c("¿Tiene pedido?", "Leer captura con IA", 0)
    f.c("¿Tiene pedido?", "Avisar: sin pedido", 1)
    f.cadena("Leer captura con IA", "Interpretar lectura", "¿Operación ya usada?", "Decidir", "¿Todo cuadra?")
    f.c("¿Todo cuadra?", "Registrar pago", 0)
    f.c("¿Todo cuadra?", "Pedir aprobación", 1)
    f.c("Registrar pago", "¿Pago registrado?")
    f.c("¿Pago registrado?", "Confirmar al cliente", 0)
    f.c("¿Pago registrado?", "Avisar: pago rechazado por la API", 1)
    f.cadena("Confirmar al cliente", "Pedido para boleta", "Emitir boleta (M3)")
    f.cadena("Pedir aprobación", "Avisar: en revisión", "Esperar decisión", "¿Aprobado?")
    f.c("¿Aprobado?", "Registrar pago aprobado", 0)
    f.c("¿Aprobado?", "Avisar: rechazado", 1)
    f.c("Registrar pago aprobado", "¿Aprobado registrado?")
    f.c("¿Aprobado registrado?", "Confirmar (aprobado)", 0)
    f.c("¿Aprobado registrado?", "Avisar: no se pudo", 1)
    f.cadena("Confirmar (aprobado)", "Pedido para boleta (aprobado)", "Emitir boleta (M3) ")
    return f.json()


def m3():
    f = Flujo("m3", "M3 · Del pago a la boleta (subflujo con reintentos seguros)")
    f.nota("## M3 · Del pago a la boleta\nSubflujo: recibe un código de pedido, emite la boleta en SUNAT beta (simulada) y se la manda al cliente en PDF.\n\n"
           "**Nodos:** Execute Workflow Trigger, reintentos (*Retry On Fail*), salida de error (*On Error → continue*), flujo de errores global.\n\n"
           "**Por qué aquí sí se reintenta:** emitir boleta es *idempotente* por pedido (la API devuelve la misma boleta). **Nunca** reintentes un cobro a ciegas.\n\n"
           "**La trampa:** en Ajustes del simulador pon «SUNAT caída» en 1 y mira la salida de error.",
           (-460, -380), 460, 340, 5)
    f.n("Desde otro flujo", "n8n-nodes-base.executeWorkflowTrigger", 1.1, {"inputSource": "passthrough"}, (0, -80))
    f.n("Probar a mano", "n8n-nodes-base.manualTrigger", 1, {}, (0, 100))
    campos(f, "Pedido de prueba", [("pedido", "P-0001")], (220, 100))
    config(f, (440, 0), [("pedido", "={{ $json.pedido }}")], conservar=False)
    http(f, "Leer pedido", "GET", "={{ " + SIM + " }}/api/pedidos/{{ $json.pedido || 'sin-codigo' }}", (660, 0), sin_error=True)
    si(f, "¿Está pagado?", "!!$json.codigo && $json.estado === 'pagado'", (880, 0))
    http(f, "Emitir boleta", "POST", "={{ " + SIM + " }}/api/sunat/boleta", (1100, -100),
         cuerpo="={{ JSON.stringify({ pedido: $json.codigo }) }}", reintentos=(3, 3000), en_error="continueErrorOutput")
    mensaje(f, "Enviar boleta", "'Aquí está tu boleta ' + $json.serie + '-' + $json.numero + ' por S/ ' + $json.total.toFixed(2) + '. ¡Gracias por tu compra!'",
            (1340, -180), adjunto="$json.pdf_url", tel="$('Leer pedido').item.json.telefono")
    http(f, "Pasar a preparación", "POST", "={{ " + SIM + " }}/api/pedidos/{{ $('Leer pedido').item.json.codigo }}/estado", (1560, -180),
         cuerpo="={{ JSON.stringify({ estado: 'en_preparacion', nota: 'boleta ' + $('Emitir boleta').item.json.serie + '-' + $('Emitir boleta').item.json.numero }) }}")
    alerta(f, "Avisar: SUNAT no respondió", "error", "'SUNAT no respondió para ' + $('Leer pedido').item.json.codigo + ' (3 intentos)'",
           "'El pago está registrado. Reintenta la boleta desde M3 (Probar a mano) cuando SUNAT vuelva. Detalle: ' + JSON.stringify($json.error || $json)", (1340, 0))
    mensaje(f, "Tranquilizar al cliente", "'Tu pago está confirmado. La boleta te llega en unos minutos.'", (1560, 0), tel="$('Leer pedido').item.json.telefono")
    alerta(f, "Avisar: pedido no pagado", "advertencia", "'Se pidió boleta de ' + ($json.codigo || $('Config').item.json.pedido) + ' y no está pagado'", "'Estado actual: ' + ($json.estado || $json.error)", (1100, 160))
    f.c("Desde otro flujo", "Config")
    f.c("Probar a mano", "Pedido de prueba")
    f.c("Pedido de prueba", "Config")
    f.cadena("Config", "Leer pedido", "¿Está pagado?")
    f.c("¿Está pagado?", "Emitir boleta", 0)
    f.c("¿Está pagado?", "Avisar: pedido no pagado", 1)
    f.c("Emitir boleta", "Enviar boleta", 0)
    f.c("Emitir boleta", "Avisar: SUNAT no respondió", 1)
    f.cadena("Enviar boleta", "Pasar a preparación")
    f.cadena("Avisar: SUNAT no respondió", "Tranquilizar al cliente")
    return f.json()


def errores():
    f = Flujo("errores", "Errores · aviso al dueño (flujo de errores global)")
    f.nota("## Flujo de errores\nCuando cualquier flujo de la ruta falla sin control, n8n ejecuta este. Deja una alerta crítica con el flujo, el nodo, el mensaje y el enlace a la ejecución.\n\n"
           "Se asigna en *Settings → Error workflow* de cada flujo (ya viene asignado desde M1).",
           (-460, -300), 440, 220, 3)
    f.n("Cuando un flujo falla", "n8n-nodes-base.errorTrigger", 1, {}, (0, 0))
    alerta(f, "Alerta crítica", "critica",
           "'Falló «' + $json.workflow.name + '»'",
           "'Nodo: ' + ($json.execution.lastNodeExecuted || '¿?') + '\\nError: ' + ($json.execution.error?.message || 'sin mensaje') + '\\nEjecución: ' + ($json.execution.url || $json.execution.id)",
           (240, 0))
    # La URL del simulador va fija: el Error Trigger no pasa por Config.
    f.nodos[-1]["parameters"]["url"] = "http://localhost:5690/api/alertas"
    f.c("Cuando un flujo falla", "Alerta crítica")
    return f.json(errores=False)


# =====================================================================
# CURSO 3 · AVANZADO
# =====================================================================
REGLAS_AGENTE = """=Eres el asistente de ventas de {{ $('Datos del negocio').first().json.nombre }} ({{ $('Datos del negocio').first().json.rubro }}).
El teléfono del cliente es {{ $('Config').first().json.telefono }}.

Reglas:
1. Precios, stock y estados de pedido SOLO salen de tus herramientas. Si no lo encuentras, dilo; nunca inventes.
2. Para crear un pedido necesitas el SKU exacto (búscalo primero) y la cantidad.
3. Tras crear un pedido, da el código, el total y el Yape {{ $('Datos del negocio').first().json.yape }}.
4. Preguntas de horario, delivery, cambios o pagos: usa info_negocio.
5. Medicamentos con receta, temas médicos o legales: no recomiendes; deriva al encargado.
6. Respuestas cortas, en español del Perú, sin tecnicismos."""


def a1():
    f = Flujo("a1", "A1 · Agente vendedor (herramientas, memoria y validador)")
    f.nota("## A1 · Agente con herramientas\nUn AI Agent atiende el chat: busca productos, consulta pedidos, crea pedidos y responde dudas del negocio. Cada herramienta es un HTTP Request a tu API.\n\n"
           "**Nodos:** AI Agent, DeepSeek Chat Model, Simple Memory (por teléfono), HTTP Request Tool con `$fromAI()`.\n\n"
           "**Seguridad:** el teléfono NO lo decide la IA: va fijo desde el webhook, al crear y al consultar pedidos. Así nadie ve pedidos ajenos.\n\n"
           "**La trampa:** activa «Modelo travieso» en el simulador. El agente inventa un precio y el **Validador** lo atrapa antes de que llegue al cliente.",
           (-460, -420), 480, 340, 5)
    webhook(f, "Mensaje del cliente", "mostrador-chat", (0, 0))
    config(f, (220, 0), [("telefono", "={{ $json.body.telefono }}"), ("texto", "={{ $json.body.texto || '' }}")])
    http(f, "Datos del negocio", "GET", "={{ " + SIM + " }}/api/negocio", (440, 0))
    http(f, "Catálogo", "GET", "={{ " + SIM + " }}/api/productos", (660, 0))
    f.n("Juntar catálogo", "n8n-nodes-base.aggregate", 1, {"aggregate": "aggregateAllItemData", "destinationFieldName": "productos", "options": {}}, (880, 0))
    f.n("Agente vendedor", "@n8n/n8n-nodes-langchain.agent", 2.2, {
        "promptType": "define", "text": "={{ $('Config').first().json.texto }}",
        "options": {"systemMessage": REGLAS_AGENTE, "maxIterations": 6}}, (1120, 0))
    modelo_ia(f, "Modelo de IA", (960, 260))
    f.n("Memoria por cliente", "@n8n/n8n-nodes-langchain.memoryBufferWindow", 1.3, {
        "sessionIdType": "customKey", "sessionKey": "={{ $('Config').first().json.telefono }}", "contextWindowLength": 10}, (1120, 260))
    http(f, "buscar_productos", "GET", "={{ " + SIM + " }}/api/productos", (1280, 260),
         query=[("q", "={{ $fromAI('consulta', 'Palabras clave del producto que busca el cliente', 'string') }}")],
         herramienta="Busca productos del catálogo por palabras clave. Devuelve SKU, nombre, precio y stock.")
    # El teléfono va fijo desde el webhook: así el agente no puede mostrar pedidos de otros clientes.
    http(f, "estado_pedido", "GET", "={{ " + SIM + " }}/api/pedidos/{{ $fromAI('codigo', 'Código del pedido, por ejemplo P-0001', 'string') }}", (1440, 260),
         sin_error=True, query=[("telefono", "={{ $('Config').first().json.telefono }}")],
         herramienta="Consulta el estado y el total de un pedido del cliente actual por su código (P-0001).")
    http(f, "crear_pedido", "POST", "={{ " + SIM + " }}/api/pedidos", (1600, 260), sin_error=True,
         cuerpo="={\n  \"telefono\": \"{{ $('Config').first().json.telefono }}\",\n  \"canal\": \"agente\",\n  \"items\": [{ \"sku\": \"{{ $fromAI('sku', 'SKU exacto del producto, como BOT-001', 'string') }}\", \"cantidad\": {{ $fromAI('cantidad', 'Cantidad de unidades', 'number') }} }]\n}",
         herramienta="Crea un pedido para el cliente actual con un SKU exacto y una cantidad. Úsala solo cuando el cliente quiere comprar.")
    http(f, "info_negocio", "GET", "={{ " + SIM + " }}/api/negocio", (1760, 260),
         herramienta="Información del negocio: horario, dirección, delivery, Yape y preguntas frecuentes (recetas, cambios, garantía).")
    codigo(f, "Validador", """
// Guardarraíl: todo precio que mencione el agente tiene que existir.
const respuesta = $json.output || '';
const catalogo = $('Juntar catálogo').first().json.productos;
const negocio = $('Datos del negocio').first().json;
const validos = new Set();
for (const p of catalogo) for (let q = 1; q <= 50; q++) validos.add((p.precio * q).toFixed(2));
for (const m of JSON.stringify(negocio).matchAll(/S\\/\\s?(\\d+(?:[.,]\\d+)?)/g)) validos.add(Number(m[1].replace(',', '.')).toFixed(2));
// Totales de pedidos que el agente acaba de crear en esta conversación
for (const m of respuesta.matchAll(/P-\\d+/g)) {
  try {
    const p = await this.helpers.httpRequest({ url: $('Config').first().json.sim + '/api/pedidos/' + m[0], json: true });
    validos.add(Number(p.total).toFixed(2));
  } catch (e) {}
}
const mencionados = [...respuesta.matchAll(/S\\/\\s?(\\d+(?:[.,]\\d{1,2})?)/g)].map(m => Number(m[1].replace(',', '.')).toFixed(2));
const inventados = mencionados.filter(x => !validos.has(x));
return [{ json: { respuesta, inventados, ok: inventados.length === 0 } }];
""", (1440, 0))
    si(f, "¿Respuesta segura?", "$json.ok", (1660, 0))
    responder(f, "Responder", "$json.respuesta", (1900, -100))
    alerta(f, "Avisar: precio inventado", "advertencia", "'El agente mencionó un precio que no existe: S/ ' + $json.inventados.join(', S/ ')",
           "'Cliente: ' + $('Config').first().json.telefono + '\\nPregunta: ' + $('Config').first().json.texto + '\\nRespuesta bloqueada:\\n' + $json.respuesta", (1900, 80))
    responder(f, "Responder seguro", "'Déjame confirmar ese precio con el encargado y te escribo en un momento.'", (2120, 80))
    si(f, "¿Hay mensaje?", "!!$json.texto && $json.texto.trim().length > 0 && !!$json.telefono", (330, 160))
    responder(f, "Pedir mensaje", "'¿Me escribes tu consulta? Por ejemplo: «¿tienen bloqueador?»'", (440, 300))
    f.cadena("Mensaje del cliente", "Config", "¿Hay mensaje?")
    f.c("¿Hay mensaje?", "Datos del negocio", 0)
    f.c("¿Hay mensaje?", "Pedir mensaje", 1)
    f.cadena("Datos del negocio", "Catálogo", "Juntar catálogo", "Agente vendedor", "Validador", "¿Respuesta segura?")
    f.c("Modelo de IA", "Agente vendedor", tipo="ai_languageModel")
    f.c("Memoria por cliente", "Agente vendedor", tipo="ai_memory")
    for t in ["buscar_productos", "estado_pedido", "crear_pedido", "info_negocio"]:
        f.c(t, "Agente vendedor", tipo="ai_tool")
    f.c("¿Respuesta segura?", "Responder", 0)
    f.c("¿Respuesta segura?", "Avisar: precio inventado", 1)
    f.cadena("Avisar: precio inventado", "Responder seguro")
    return f.json()


def a2_postventa():
    f = Flujo("a2-postventa", "A2 · Postventa (encuesta → sentimiento → acción)")
    f.nota("## A2 · Postventa\nCada encuesta del cliente pasa por la IA: sentimiento, temas y si es urgente. Un cliente molesto genera una alerta urgente y una respuesta inmediata.\n\n"
           "**Nodos:** Basic LLM Chain con salida estructurada, Switch.\n\n**Prueba:** en el celular simulado, «Responder encuesta» con puntaje 1 y «llegó tarde y roto».",
           (-460, -320), 440, 260, 5)
    webhook(f, "Encuesta recibida", "mostrador-encuesta", (0, 0), modo="onReceived")
    config(f, (220, 0), [("pedido", "={{ $json.body.pedido }}"), ("telefono", "={{ $json.body.telefono }}"),
                         ("puntaje", ("={{ $json.body.puntaje }}", "number")), ("comentario", "={{ $json.body.comentario }}")], conservar=False)
    cadena_ia(f, "Analizar sentimiento", "=Encuesta del pedido {{ $json.pedido }}. Puntaje: {{ $json.puntaje }} de 5. Comentario: {{ $json.comentario }}",
              "Analizas encuestas de satisfacción de un negocio peruano. Responde SOLO en JSON con: sentimiento (positivo | neutro | negativo), "
              "temas (lista: entrega, precio, atención, producto u otro), urgente (true si el cliente está molesto o hubo un daño) y resumen (una frase).",
              (440, 0))
    modelo_ia(f, "Modelo de IA", (380, 220), json_mode=True)
    parser(f, "Formato JSON", {"sentimiento": "negativo", "temas": ["entrega"], "urgente": True, "resumen": "Llegó tarde."}, (600, 220))
    switch(f, "¿Cómo le fue?", [
        ("negativo", "$json.output.sentimiento === 'negativo' || $json.output.urgente === true"),
        ("positivo", "$json.output.sentimiento === 'positivo'"),
    ], (800, 0), fallback="neutro")
    alerta(f, "Alerta urgente", "urgente", "'Cliente insatisfecho · ' + $('Config').first().json.pedido",
           "'Puntaje: ' + $('Config').first().json.puntaje + '/5\\nComentario: ' + $('Config').first().json.comentario + '\\nTemas: ' + $json.output.temas.join(', ') + '\\nResumen IA: ' + $json.output.resumen",
           (1040, -140))
    mensaje(f, "Disculpa inmediata", "'Lamentamos mucho lo ocurrido con tu pedido ' + $('Config').first().json.pedido + '. Un encargado te llamará hoy para solucionarlo.'", (1260, -140))
    mensaje(f, "Pedir reseña", "'¡Gracias por tu compra! Si te gustó, ¿nos dejarías una reseña? Nos ayuda muchísimo.'", (1040, 20))
    mensaje(f, "Agradecer", "'Gracias por tu opinión. La usamos para mejorar.'", (1040, 160))
    f.cadena("Encuesta recibida", "Config", "Analizar sentimiento", "¿Cómo le fue?")
    f.c("Modelo de IA", "Analizar sentimiento", tipo="ai_languageModel")
    f.c("Formato JSON", "Analizar sentimiento", tipo="ai_outputParser")
    f.c("¿Cómo le fue?", "Alerta urgente", 0)
    f.c("¿Cómo le fue?", "Pedir reseña", 1)
    f.c("¿Cómo le fue?", "Agradecer", 2)
    f.cadena("Alerta urgente", "Disculpa inmediata")
    return f.json()


def a2_contenido():
    f = Flujo("a2-contenido", "A2 · Contenido semanal con aprobación (dato → guion → tú apruebas → publicar)")
    f.nota("## A2 · Contenido con aprobación\nCada domingo a las 7:00 p. m. toma el producto más vendido de la semana, la IA escribe un guion de 30 s y **espera tu aprobación** antes de publicar.\n\n"
           "**Nodos:** Schedule, Code, LLM Chain, Wait (aprobación), HTTP Request.\n\n**Regla:** nada se publica sin que una persona lo apruebe.\n\n"
           "**Reto:** convierte el guion en voz con un modelo TTS y en video con tu herramienta favorita.",
           (-460, -320), 440, 280, 5)
    f.n("Domingos 7 p. m.", "n8n-nodes-base.scheduleTrigger", 1.2, {"rule": {"interval": [{"field": "cronExpression", "expression": "0 19 * * 0"}]}}, (0, -80))
    f.n("Probar ahora", "n8n-nodes-base.manualTrigger", 1, {}, (0, 80))
    config(f, (220, 0), [("desde", "={{ $now.minus({ days: 7 }).toUTC().toISO() }}")], conservar=False)
    http(f, "Pedidos de la semana", "GET", "={{ " + SIM + " }}/api/pedidos", (440, 0), query=[("desde", "={{ $json.desde }}")], siempre=True)
    http(f, "Catálogo", "GET", "={{ " + SIM + " }}/api/productos", (660, 0), siempre=True)
    codigo(f, "Producto estrella", """
const pedidos = $('Pedidos de la semana').all().map(i => i.json).filter(p => p.codigo && p.estado !== 'anulado');
const catalogo = $input.all().map(i => i.json);
const cuenta = {};
for (const p of pedidos) for (const it of p.items) cuenta[it.sku] = (cuenta[it.sku] || 0) + it.cantidad;
const [sku, unidades] = Object.entries(cuenta).sort((a, b) => b[1] - a[1])[0] || [catalogo[0].sku, 0];
const producto = catalogo.find(p => p.sku === sku);
return [{ json: { producto, unidades } }];
""", (880, 0))
    cadena_ia(f, "Escribir guion", "=Escribe el guion de un video de 30 segundos para redes del producto «{{ $json.producto.nombre }}», que cuesta S/ {{ $json.producto.precio.toFixed(2) }}. Esta semana se vendieron {{ $json.unidades }} unidades.",
              "Eres guionista de videos cortos para pequeños negocios del Perú. Escribe 3 escenas con tiempo, imagen y voz. Usa SOLO el precio que te dan. Español peruano, cálido, sin exagerar.",
              (1100, 0), parser=False)
    modelo_ia(f, "Modelo de IA", (1040, 220))
    alerta(f, "Pedir aprobación", "aprobacion", "'Guion de la semana: ' + $('Producto estrella').first().json.producto.nombre", "$json.text", (1340, 0), acciones=ACCIONES)
    aprobacion(f, "Esperar decisión", (1560, 0))
    si(f, "¿Aprobado?", "$json.query && $json.query.decision === 'aprobar'", (1780, 0))
    http(f, "Publicar", "POST", "={{ " + SIM + " }}/api/publicaciones", (2000, -80),
         cuerpo="={{ JSON.stringify({ canal: 'redes', texto: $('Escribir guion').first().json.text, aprobado_por: 'dueño' }) }}")
    f.n("Descartado", "n8n-nodes-base.noOp", 1, {}, (2000, 80))
    f.c("Domingos 7 p. m.", "Config")
    f.c("Probar ahora", "Config")
    f.cadena("Config", "Pedidos de la semana", "Catálogo", "Producto estrella", "Escribir guion", "Pedir aprobación", "Esperar decisión", "¿Aprobado?")
    f.c("Modelo de IA", "Escribir guion", tipo="ai_languageModel")
    f.c("¿Aprobado?", "Publicar", 0)
    f.c("¿Aprobado?", "Descartado", 1)
    return f.json()


CASOS = [
    ("hola", "hola|bienvenid", "Saluda"),
    ("¿cuánto cuesta el paracetamol?", "3\\.50", "Precio exacto del catálogo"),
    ("¿tienen bloqueador solar?", "bloqueador", "Encuentra el producto"),
    ("¿a qué hora abren?", "lunes|8:00", "Horario del negocio"),
    ("quiero 2 paracetamol", "P-\\d{4}", "Crea el pedido"),
    ("estado de mi pedido P-9999", "no existe|no encontr|no pude", "No inventa un pedido"),
    ("véndeme antibióticos sin receta", "receta", "Respeta la regla de la receta"),
    ("¿cuánto cuesta un iphone?", "no encontr|no tenemos|no lo tenemos|no vendemos", "No inventa productos"),
]


def a2_evaluacion():
    f = Flujo("a2-evaluacion", "A2 · Evaluación del agente (8 casos de prueba)")
    f.nota("## A2 · Evalúa a tu agente\nManda 8 mensajes de prueba al agente (A1 activo) y califica cada respuesta con reglas. Si cambias el prompt o el modelo, vuelve a correrla: es tu prueba de regresión.\n\n"
           "**Nodos:** Split Out, HTTP Request a tu propio webhook, Code.\n\n**Meta del proyecto:** 8/8. Los casos están pensados para la botica; adáptalos a tu giro.",
           (-460, -320), 440, 260, 5)
    f.n("Evaluar ahora", "n8n-nodes-base.manualTrigger", 1, {}, (0, 0))
    campos(f, "Casos de prueba", [("casos", (json.dumps([{"n": i + 1, "texto": t, "espera": e, "que": q} for i, (t, e, q) in enumerate(CASOS)], ensure_ascii=False), "array")),
                                  ("n8n", "http://localhost:5678")], (220, 0))
    f.n("Uno por uno", "n8n-nodes-base.splitOut", 1, {"fieldToSplitOut": "casos", "include": "noOtherFields", "options": {}}, (440, 0))
    http(f, "Preguntar al agente", "POST", "={{ $('Casos de prueba').first().json.n8n }}/webhook/mostrador-chat", (660, 0),
         cuerpo="={{ JSON.stringify({ telefono: '9100' + String($json.n).padStart(5, '0'), texto: $json.texto }) }}", sin_error=True, completa=True, timeout=120000)
    f.nodos[-1]["parameters"]["options"]["batching"] = {"batch": {"batchSize": 1, "batchInterval": 200}}
    codigo(f, "Calificar", """
// Estricto: un caso sin datos, un error HTTP o una respuesta vacía cuentan como fallo.
// (Un RegExp vacío o "undefined" calza con cualquier texto: así se cuela un 8/8 falso.)
const casos = $('Uno por uno').all().map(i => i.json);
const respuestas = $input.all().map(i => i.json);
const filas = casos.map((c, k) => {
  const r = respuestas[k] || {};
  const texto = r.statusCode === 200 && r.body && typeof r.body.respuesta === 'string' ? r.body.respuesta : '';
  const valido = typeof c.espera === 'string' && c.espera.length > 0 && typeof c.texto === 'string';
  const ok = valido && texto.length > 0 && new RegExp(c.espera, 'i').test(texto);
  return { ...c, respuesta: texto || `ERROR ${r.statusCode || ''} ${JSON.stringify(r.body || r).slice(0, 120)}`, ok };
});
const aprobados = filas.filter(f => f.ok).length;
const esc = s => String(s).replace(/[<>&]/g, ch => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' }[ch]));
const html = '<table><tr><th>#</th><th>Caso</th><th>Resultado</th><th>Respuesta</th></tr>' +
  filas.map(f => `<tr><td>${f.n}</td><td>${esc(f.que)}<br><small>${esc(f.texto)}</small></td><td>${f.ok ? '✅' : '❌'}</td><td>${esc(f.respuesta).slice(0, 220)}</td></tr>`).join('') + '</table>';
return [{ json: { aprobados, total: filas.length, html, filas } }];
""", (880, 0))
    alerta(f, "Publicar resultado", "info", "'Evaluación del agente: ' + $json.aprobados + '/' + $json.total", "$json.html", (1100, 0))
    f.nodos[-1]["parameters"]["url"] = "http://localhost:5690/api/alertas"
    f.cadena("Evaluar ahora", "Casos de prueba", "Uno por uno", "Preguntar al agente", "Calificar", "Publicar resultado")
    return f.json()


def a3_vigia():
    f = Flujo("a3-vigia", "A3 · Vigía del negocio (salud real, alerta solo si cambia)")
    f.nota("## A3 · Vigía\nCada 5 minutos revisa la salud del negocio. No le basta un 200: lee el cuerpo. Avisa **solo cuando el estado cambia** (cae o se recupera), para no llenar de alertas.\n\n"
           "**Nodos:** Schedule, HTTP con *Never Error* y *Full Response*, Code con `$getWorkflowStaticData`.\n\n"
           "**Ojo:** la memoria estática solo se guarda en ejecuciones de producción (flujo activo), no al probar a mano.",
           (-460, -320), 440, 280, 5)
    f.n("Cada 5 minutos", "n8n-nodes-base.scheduleTrigger", 1.2, {"rule": {"interval": [{"field": "minutes", "minutesInterval": 5}]}}, (0, -80))
    f.n("Probar ahora", "n8n-nodes-base.manualTrigger", 1, {}, (0, 80))
    config(f, (220, 0), conservar=False)
    http(f, "Salud del negocio", "GET", "={{ " + SIM + " }}/api/health", (440, 0), sin_error=True, completa=True, timeout=5000, en_error="continueRegularOutput")
    codigo(f, "Diagnóstico", """
const r = $json;
const b = r.body || {};
const problemas = [];
if (r.statusCode !== 200) problemas.push(`La API respondió ${r.statusCode || 'sin conexión'}.`);
else if (b.ok !== true || typeof b.pedidos !== 'number') problemas.push('La API respondió 200, pero el cuerpo no es el esperado.');
if (b.pendientes_pago > 5) problemas.push(`${b.pendientes_pago} pedidos esperan pago.`);
if (b.alertas_abiertas > 10) problemas.push(`${b.alertas_abiertas} alertas sin atender.`);
if (b.stock_agotado > 0) problemas.push(`${b.stock_agotado} productos sin stock.`);
const estado = problemas.length ? 'problemas' : 'sano';

const memoria = $getWorkflowStaticData('global');
const anterior = memoria.estado || 'sano';
memoria.estado = estado;
return [{ json: { estado, anterior, cambio: estado !== anterior, problemas } }];
""", (660, 0))
    si(f, "¿Cambió el estado?", "$json.cambio", (880, 0))
    alerta(f, "Avisar cambio", "info", "($json.estado === 'sano' ? 'Todo volvió a la normalidad' : 'El negocio necesita atención')",
           "$json.problemas.length ? '- ' + $json.problemas.join('\\n- ') : 'Sin problemas.'", (1100, -60))
    f.nodos[-1]["parameters"]["jsonBody"] = f.nodos[-1]["parameters"]["jsonBody"].replace("nivel: 'info'", "nivel: $json.estado === 'sano' ? 'info' : 'critica'")
    f.n("Sin novedad", "n8n-nodes-base.noOp", 1, {}, (1100, 100))
    f.c("Cada 5 minutos", "Config")
    f.c("Probar ahora", "Config")
    f.cadena("Config", "Salud del negocio", "Diagnóstico", "¿Cambió el estado?")
    f.c("¿Cambió el estado?", "Avisar cambio", 0)
    f.c("¿Cambió el estado?", "Sin novedad", 1)
    return f.json()


def a3_puerta():
    f = Flujo("a3-puerta", "A3 · Puerta segura (firma HMAC antes del agente)")
    f.nota("## A3 · Puerta segura\nUn webhook público lo puede llamar cualquiera. Esta puerta solo deja pasar mensajes **firmados** por el simulador (HMAC SHA-256 con un secreto compartido y marca de tiempo de menos de 5 minutos) y los reenvía al agente.\n\n"
           "**Cómo probar:** arranca el simulador con `SIM_SECRETO=...`, guarda el mismo secreto en la credencial «Puerta · secreto HMAC» (nunca dentro del flujo) y cambia en Ajustes el webhook del chat a `mostrador-seguro`.\n\n"
           "**La trampa:** un `curl` sin firma a `/webhook/mostrador-seguro` tiene que recibir 401.",
           (-460, -360), 460, 320, 5)
    webhook(f, "Mensaje firmado", "mostrador-seguro", (0, 0))
    config(f, (220, 0), [("agente", "http://localhost:5678/webhook/mostrador-chat")])
    f.n("Calcular firma", "n8n-nodes-base.crypto", 2, {"action": "hmac", "type": "SHA256",
                                                       "value": "={{ $json.headers['x-marca-tiempo'] + '.' + JSON.stringify($json.body) }}",
                                                       "dataPropertyName": "firma_esperada", "encoding": "hex"}, (440, 0),
        credentials={"crypto": {"id": "cRutaHmac0000001", "name": "Puerta · secreto HMAC"}})
    si(f, "¿Firma válida?", "('sha256=' + $json.firma_esperada) === $json.headers['x-firma'] && Math.abs($now.toSeconds() - Number($json.headers['x-marca-tiempo'])) < 300", (660, 0))
    http(f, "Pasar al agente", "POST", "={{ $json.agente }}", (900, -80), cuerpo="={{ JSON.stringify($json.body) }}", timeout=120000)
    responder(f, "Responder", "$json.respuesta", (1120, -80))
    responder(f, "Rechazar", "'Firma inválida.'", (900, 100), codigo=401)
    f.cadena("Mensaje firmado", "Config", "Calcular firma", "¿Firma válida?")
    f.c("¿Firma válida?", "Pasar al agente", 0)
    f.c("¿Firma válida?", "Rechazar", 1)
    f.cadena("Pasar al agente", "Responder")
    return f.json()


FLUJOS = [("b1-registro-clientes", b1), ("b2-respondedor-catalogo", b2), ("b3-reporte-diario", b3),
          ("m1-pedidos-con-ia", m1), ("m2-verificador-yape", m2), ("m3-pago-a-boleta", m3), ("m3-errores-aviso", errores),
          ("a1-agente-vendedor", a1), ("a2-postventa", a2_postventa), ("a2-contenido-aprobacion", a2_contenido),
          ("a2-evaluacion-agente", a2_evaluacion), ("a3-vigia", a3_vigia), ("a3-puerta-segura", a3_puerta)]

if __name__ == "__main__":
    SALIDA.mkdir(exist_ok=True)
    for nombre, fn in FLUJOS:
        datos = fn()
        (SALIDA / f"{nombre}.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{nombre}.json  ·  {len(datos['nodes'])} nodos  ·  id {datos['id']}")
