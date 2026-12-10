# Ruta n8n · Automatiza tu negocio con IA

Tres cursos cortos (**Básico, Medio y Avanzado**) en vivo: 3 + 2 + 3 sesiones. Se pueden tomar por separado o como
ruta completa. Todos construyen la misma cosa: **el Mostrador**, el sistema de un negocio que atiende, vende, cobra,
factura y se cuida solo, y que le pide permiso al dueño para lo importante. Cada sesión agrega una pieza. Al terminar
las ocho, las piezas juntas son el proyecto integrador.

## Edición enero 2027

Martes y miércoles, de 8:30 a 9:45 p. m. (Lima), por Zoom. Brochure y flyer en `difusion/salida/`.

| Fecha | Sesión |
|---|---|
| Mar 5 ene | B1 · Del formulario al cliente registrado |
| Mié 6 ene | B2 · Respondedor del catálogo |
| Mar 12 ene | B3 · Reporte diario de ventas |
| Mié 13 ene | M1 · La IA entiende el pedido |
| Mar 19 ene | M2 + M3 · La IA lee el Yape, tú apruebas lo dudoso y sale la boleta |
| Mié 20 ene | A1 · Agente vendedor con herramientas y memoria |
| Mar 26 ene | A2 · Postventa, contenido y evaluación |
| Mié 27 ene | A3 · A producción + presentación del proyecto |
Horario validado el 10-12-2026: sin sábado bíblico ni jueves.
se cruza con esta ruta.

Con 75 minutos, cada sesión queda: 10 min de idea · 45 min construyendo · 15 min de trampa · 5 min de reto. En la
sesión del 19 de enero, M3 se arma a partir del flujo importado: solo se construye en vivo la salida de error y el
flujo de errores.

## Para quién

Según los 139 alumnos actuales de JMD Learning, contando a cada persona en su rama principal: 73 % programación,
15 % diseño, y el resto video, ofimática y automatizaciones. Por eso:

- **El Básico no exige programar.** Formularios, decisiones y reportes con nodos visuales. Solo hay tres líneas de
  código y se explican una por una.
- **El Medio y el Avanzado** son para quien ya automatiza o programa con IA. Entran en salida estructurada, visión,
  agentes con herramientas, evaluación, seguridad y producción.

## Formato

| | |
|---|---|
| Sesiones | 8 en vivo por Zoom, de 75 minutos (Básico 3 · Medio 2 · Avanzado 3) |
| Ritmo de cada sesión | 10 min de idea · 45 min construyendo en vivo · 15 min «la trampa» · 5 min de reto |
| Laboratorio | `docker compose up -d`: n8n 3.5.6 y el Mostrador simulado. Funciona en Windows, Mac y Linux |
| Costo de IA en clase | Cero: el simulador trae un modelo con la misma API que OpenAI. Con DeepSeek o Gemini reales, céntimos |
| Material | Un flujo importable por sesión (`flujos/`), probado de punta a punta (`herramientas/probar_ruta.py`: 33/33) |

**Horario:** antes de publicar fechas, pásalas por el validador de horarios (skill `horario-jmd`): sin sábado
bíblico ni jueves, y sin chocar con otros cursos.

## El hilo: el Mostrador simulado

Es un negocio de práctica que vive en `http://localhost:5690`, con cuatro giros a elegir: **botica, tienda de ropa,
repuestos diésel y academia**. Tiene:

- **Celular del cliente:** un chat como WhatsApp que manda cada mensaje a un webhook de n8n. Además genera
  **capturas de Yape** (correctas, borrosas, con otro monto o con una operación repetida) y encuestas.
- **Panel del dueño:** alertas con botones *Aprobar* y *Rechazar*, pedidos, pagos, boletas en PDF, clientes,
  encuestas y publicaciones.
- **API del negocio:** catálogo, clientes, pedidos, pagos con número de operación único, **SUNAT beta simulada**
  (idempotente por pedido) y salud del negocio.
- **Modelo de IA simulado** en `/v1`, compatible con OpenAI. Clasifica, extrae, analiza sentimiento, escribe guiones,
  lee las capturas y llama herramientas como un agente. Para pasar a DeepSeek o Gemini solo se cambia la credencial.

### Las trampas

Cada sesión tiene una trampa que se activa desde el simulador. El flujo de cada alumno tiene que sobrevivirla. Son
fallas reales de negocios reales, no ejercicios inventados:

| Trampa | Qué pasa | Qué se aprende |
|---|---|---|
| Celular mal escrito | Datos sucios llegan a la base | Validar antes de escribir |
| Lista vacía | El webhook se queda colgado y el cliente esperando | *Always Output Data* y manejar el «nada» |
| Pedido ajeno | Un cliente consulta el pedido de otro | El teléfono lo fija el sistema, no el mensaje ni la IA |
| Captura dudosa | Borrosa, otro monto, operación ya usada, foto cualquiera | Visión + humano en el bucle + la base como última defensa |
| SUNAT caída | 503 al emitir la boleta | Reintentar solo lo idempotente; nunca un cobro |
| Modelo travieso | El agente inventa un precio | Validador antes de responder |
| 8/8 falso | La evaluación aprueba sin haber probado nada | Calificar en estricto: un error cuenta como fallo |

---

## Curso 1 · n8n Básico — «Flujos que trabajan por ti»

**Promesa:** en tres sesiones, tu negocio registra clientes, responde preguntas con datos reales y te manda el
reporte del día. Sin programar.
**Entregable:** *Mostrador sin IA*, con B1 + B2 + B3 funcionando en tu giro.

### B1 · Tu primer flujo útil: del formulario al cliente registrado
- **Construimos:** formulario público → limpiar datos → validar el celular → guardar cliente → mensaje de bienvenida
  → página final. *(flujos/b1-registro-clientes.json)*
- **n8n que se aprende:** instalar con Docker, el lienzo, *items* y expresiones `{{ }}`, Form Trigger, Edit Fields,
  If, HTTP Request, URL de prueba y de producción, publicar.
- **La trampa:** «12345» como celular. El If lo frena y el formulario explica qué corregir. Al registrarse dos veces,
  la API no duplica y el mensaje cambia a «qué gusto verte de nuevo».
- **Lección de oficio:** valida antes de tocar la base. Una base sucia cuesta más que un formulario estricto.
- **Reto:** agrega «Distrito» y usa el dato en el mensaje de bienvenida.

### B2 · Datos y decisiones: un respondedor del catálogo
- **Construimos:** webhook del chat → Switch (estado de pedido, horario, precios, saludo, menú) → respuestas con
  datos de la API. *(flujos/b2-respondedor-catalogo.json)*
- **n8n que se aprende:** Webhook en modo *Respond to Webhook*, Switch con salidas con nombre, HTTP con query,
  primer nodo Code de cinco líneas, solo un flujo por ruta de webhook.
- **La trampa:** buscar «iphone». La API devuelve una lista vacía y, sin *Always Output Data*, el cliente se queda sin
  respuesta. Otra: preguntar por el pedido P-0001 desde otro celular. La consulta lleva el teléfono del webhook y
  no lo muestra.
- **Lección de oficio:** un 200 no significa que salió bien; mira lo que vino adentro.
- **Reto:** una rama nueva, «¿llegan a mi distrito?», con la tarifa de delivery del negocio.

### B3 · El reloj trabaja por ti: reporte diario de ventas
- **Construimos:** todos los días a las 9:00 p. m. (hora de Lima) → pedidos del día → solo vendidos → totales → tabla
  HTML → alerta al dueño. *(flujos/b3-reporte-diario.json)*
- **n8n que se aprende:** Schedule Trigger con cron y zona horaria, disparador manual para probar, Filter,
  Summarize, un Code que arma HTML.
- **La trampa:** un día sin ventas. Filter y Summarize reciben cero items y el reporte igual tiene que salir con «0».
- **Reto:** mándalo también por correo (Gmail o Send Email) o a una hoja de Google Sheets.

---

## Curso 2 · n8n Medio — «IA dentro del flujo»

**Promesa:** la IA entiende lo que el cliente escribe y lee la captura del Yape, y la boleta sale sola. Tú apruebas
solo lo dudoso.
**Entregable:** *Mostrador que cobra*: del pedido por chat al pago verificado y a la boleta en PDF.

### M1 · La IA entiende el pedido
- **Construimos:** chat → catálogo como contexto → la IA clasifica la intención y extrae productos en JSON → crear el
  pedido en la API → confirmar con el total y el Yape. *(flujos/m1-pedidos-con-ia.json)*
- **n8n que se aprende:** Basic LLM Chain, modelo DeepSeek (o el simulado), Structured Output Parser, Aggregate,
  modo JSON, costo por llamada.
- **La trampa:** «quiero 500 termómetros». El modelo lo entiende perfecto; la API dice 422 (solo quedan 12) y el flujo
  se lo explica al cliente.
- **Lección de oficio:** el modelo interpreta y la API decide. Los precios y los totales salen de tu base, nunca del
  modelo.
- **Ojo técnico:** el parser necesita `schemaType: fromJson` explícito y espera la respuesta envuelta en `output`.
  Sin eso, devuelve `{}` y no avisa.

### M2 · La IA lee el Yape y tú apruebas lo dudoso
- **Construimos:** captura → acuse inmediato → pedido pendiente *de ese cliente* → visión lee monto y operación →
  ¿operación ya usada? → decidir → registrar o pedir aprobación → esperar al dueño → confirmar o explicar.
  *(flujos/m2-verificador-yape.json)*
- **n8n que se aprende:** responder temprano y seguir trabajando, HTTP a una API de visión compatible con OpenAI,
  leer JSON con desconfianza, Wait reanudado por webhook, plazo de 2 horas, llamar a un subflujo.
- **Las trampas:** captura borrosa, monto distinto, operación repetida, foto que no es un pago, cliente sin pedido.
  También un teléfono vacío: sin filtrar por cliente, el flujo tomaría el pedido de otra persona.
- **Lección de oficio:** la base es la última defensa. Aunque el dueño apruebe, la API rechaza una operación repetida
  (409).
- **Ojo técnico:** la URL de reanudación ya trae `?signature=`; la decisión se agrega con `&`.

### M3 · Del pago a la boleta
- **Construimos:** subflujo → leer pedido → ¿pagado? → emitir boleta en SUNAT beta con 3 reintentos → PDF al
  cliente → «en preparación». Si SUNAT no responde, la salida de error avisa al dueño y tranquiliza al cliente.
  *(flujos/m3-pago-a-boleta.json)*. Además, el flujo de errores global *(flujos/m3-errores-aviso.json)*.
- **n8n que se aprende:** Execute Workflow y su disparador, *Retry On Fail*, *On Error → continue (error output)*,
  Error Trigger y *Error workflow* en Settings.
- **La trampa:** «SUNAT caída = 1» en el simulador.
- **Lección de oficio:** reintenta solo lo idempotente. Emitir la boleta de un pedido sí lo es; cobrar, nunca.
- **Ojo técnico:** el subflujo y el flujo de errores se **publican primero**; si no, n8n no deja publicar al que los
  llama y los errores no avisan a nadie.

---

## Curso 3 · n8n Avanzado — «Agentes y sistemas en producción»

**Promesa:** un agente que vende con tus datos y no inventa, que se evalúa solo y corre seguro en un servidor.
**Entregable:** el proyecto integrador (ver [PROYECTO.md](PROYECTO.md)).

### A1 · Agente vendedor con herramientas y memoria
- **Construimos:** chat → ¿hay mensaje? → AI Agent con 4 herramientas (`buscar_productos`, `estado_pedido`,
  `crear_pedido`, `info_negocio`) y memoria por teléfono → validador de precios → responder o bloquear.
  *(flujos/a1-agente-vendedor.json)*
- **n8n que se aprende:** AI Agent, HTTP Request como herramienta con `$fromAI()`, Simple Memory con llave propia,
  un system prompt con reglas, un guardarraíl en Code.
- **Las trampas:** «modelo travieso» (inventa un precio) → el validador lo bloquea y alerta. Pedir el pedido de
  otro cliente → no existe «para este número». Mensaje vacío → pide la consulta en vez de romperse.
- **Lección de oficio:** lo sensible (el teléfono, a quién se le crea el pedido) no lo decide la IA. Va fijo
  desde el webhook.

### A2 · Postventa, contenido y evaluación
- **Construimos:** tres flujos.
  - Encuesta → sentimiento en JSON → alerta urgente y disculpa, o pedido de reseña. *(a2-postventa.json)*
  - Cada domingo a las 7:00 p. m.: producto estrella → guion de 30 s → **tu aprobación** → publicar.
    *(a2-contenido-aprobacion.json)*
  - Evaluación del agente con 8 casos y calificación estricta. *(a2-evaluacion-agente.json)*
- **n8n que se aprende:** salida estructurada para análisis, aprobación humana antes de publicar, Split Out,
  llamar a tu propio webhook, pruebas de regresión.
- **La trampa:** el 8/8 falso. Si el caso viene vacío, `new RegExp(undefined)` calza con todo y la evaluación
  aprueba sin haber probado nada. (Nos pasó armando este curso.)
- **Reto:** convierte el guion en voz con un TTS y en un video corto.

### A3 · A producción
- **Construimos:**
  - El vigía: cada 5 min lee la salud real del negocio y avisa solo cuando cambia el estado. *(a3-vigia.json)*
  - La puerta segura: firma HMAC SHA-256 con marca de tiempo, y el secreto guardado en una credencial.
    *(a3-puerta-segura.json)*
- **n8n que se aprende:**
  - Docker Compose y `N8N_ENCRYPTION_KEY`.
  - Respaldo de flujos a git con `n8n export:workflow --all --separate`.
  - Memoria estática del flujo.
  - Credencial Crypto.
  - Protección SSRF (`N8N_SSRF_PROTECTION_ENABLED` y su lista de hosts permitidos).
  - Task runners externos.
  - Cuándo pasar a modo cola con workers.
- **Las trampas:**
  - Un `curl` sin firma tiene que recibir 401, y una firma vieja también.
  - El vigía no puede inundar al dueño con la misma alerta cada 5 minutos.
- **Cierre:** demo day del proyecto integrador.

---

## Cómo se prepara cada clase

1. `docker compose up -d`
2. `python3 herramientas/probar_ruta.py` → **33/33** (importa, publica y prueba los 13 flujos con todas sus trampas).
3. En la clase, el alumno importa solo el flujo de esa sesión y lo arma o lo completa en vivo.
4. Antes de abrir el chat, se desactiva el flujo de la sesión anterior: solo uno escucha `mostrador-chat`.
