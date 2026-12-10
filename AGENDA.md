# Ruta n8n · Agenda y habilidades

8 clases en vivo por Zoom, **martes y miércoles del 5 al 27 de enero de 2027, de 8:30 a 9:45 p. m.** (hora de Lima).
En todas construyes el mismo sistema, **el Mostrador**: un negocio que atiende por chat, vende, cobra con Yape, emite la
boleta y hace postventa solo, y que te pide permiso para lo importante. Cada clase suma una pieza y trae una
**trampa**, una falla real que tu flujo tiene que resistir.

| Curso | Clases | Fechas |
|---|---|---|
| Básico · Flujos que trabajan por ti | 3 | mar 5, mié 6 y mar 12 |
| Medio · IA dentro del flujo | 2 | mié 13 y mar 19 |
| Avanzado · Agentes y sistemas en producción | 3 | mié 20, mar 26 y mié 27 |

Puedes tomar la ruta completa o solo un curso.

## Lo que vas a saber hacer

**Al terminar el Básico**

- Crear flujos que arrancan solos: con un formulario, un mensaje (webhook) o una hora del día.
- Mover y transformar datos entre nodos con expresiones.
- Tomar decisiones dentro del flujo (If, Switch, Filter) y validar antes de guardar.
- Conectar cualquier API con HTTP Request y armar reportes automáticos.

**Al terminar el Medio**

- Usar un modelo de IA (DeepSeek o Gemini) dentro de un flujo con respuestas en JSON que el flujo entiende.
- Leer imágenes con IA (capturas de pago) y desconfiar de lo que el modelo responde.
- Poner a una persona en el bucle: el flujo espera tu aprobación antes de seguir.
- Dividir en subflujos, reintentar sin cobrar dos veces y avisar cuando algo falla.

**Al terminar el Avanzado**

- Construir un agente de IA con herramientas y memoria que trabaja con tus datos reales.
- Ponerle barandas: validar lo que dice antes de que llegue al cliente.
- Evaluar al agente con casos de prueba automáticos.
- Proteger tus webhooks con firma, vigilar la salud del sistema y dejarlo corriendo en un servidor con Docker y respaldos.

**En toda la ruta:** diseñar pensando en lo que puede fallar, cuidar los datos de cada cliente y controlar cuánto
cuesta la IA.

## Agenda por horas

### Clase 1 · Mar 5 ene · Tu primer flujo útil

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:45 | Levantamos el laboratorio (`docker compose up -d`) y recorremos n8n y el Mostrador |
| 8:45 – 9:20 | Construimos: formulario → limpiar datos → validar celular → guardar cliente → bienvenida |
| 9:20 – 9:35 | Trampa: el celular mal escrito y el cliente que se registra dos veces |
| 9:35 – 9:45 | Publicar el flujo · reto: agregar «Distrito» al registro |

### Clase 2 · Mié 6 ene · Datos y decisiones

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:40 | Webhooks y Switch: cómo el flujo «escucha» el chat |
| 8:40 – 9:25 | Construimos el respondedor: horario, precios y estado del pedido con datos reales |
| 9:25 – 9:40 | Trampa: la búsqueda sin resultados y el pedido de otro cliente |
| 9:40 – 9:45 | Reto: «¿llegan a mi distrito?» con la tarifa de delivery |

### Clase 3 · Mar 12 ene · El reloj trabaja por ti

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:40 | Tareas programadas y zona horaria |
| 8:40 – 9:25 | Construimos el reporte diario: pedidos → filtrar → totales → tabla HTML → aviso al dueño |
| 9:25 – 9:40 | Trampa: el día sin ventas |
| 9:40 – 9:45 | Reto: enviarlo también por correo o a Google Sheets |

### Clase 4 · Mié 13 ene · La IA entiende el pedido

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:40 | IA dentro del flujo: modelo, prompt y salida en JSON |
| 8:40 – 9:25 | Construimos: chat → la IA extrae productos y cantidades → crear el pedido → confirmar con el total |
| 9:25 – 9:40 | Trampa: pedir más de lo que hay en stock |
| 9:40 – 9:45 | Reto: que entienda «lo mismo de la vez pasada» |

### Clase 5 · Mar 19 ene · La IA lee el Yape y sale la boleta

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:35 | Visión con IA y aprobación humana |
| 8:35 – 9:05 | Construimos: captura → la IA lee monto y operación → aprobar lo dudoso con un botón |
| 9:05 – 9:25 | Subflujo de boleta: SUNAT de práctica, reintentos seguros y aviso de errores |
| 9:25 – 9:40 | Trampas: captura borrosa, operación repetida y SUNAT caída |
| 9:40 – 9:45 | Reto: avisar al cliente cuando su pedido salga a reparto |

### Clase 6 · Mié 20 ene · Agente vendedor

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:40 | Qué es un agente: modelo, herramientas y memoria |
| 8:40 – 9:25 | Construimos: agente con 4 herramientas (buscar, consultar, crear pedido, info del negocio) y memoria por cliente |
| 9:25 – 9:40 | Trampa: el modelo que inventa un precio, y el validador que lo detiene |
| 9:40 – 9:45 | Reto: una herramienta nueva para tu giro |

### Clase 7 · Mar 26 ene · Postventa, contenido y evaluación

| Hora | Qué hacemos |
|---|---|
| 8:30 – 8:35 | Lo que pasa después de vender |
| 8:35 – 9:00 | Encuesta → la IA lee el sentimiento → alerta urgente o pedido de reseña |
| 9:00 – 9:25 | Guion semanal con tu aprobación y evaluación automática del agente |
| 9:25 – 9:40 | Trampa: la evaluación que aprueba todo sin probar nada |
| 9:40 – 9:45 | Reto: 12 casos de prueba de tu propio negocio |

### Clase 8 · Mié 27 ene · A producción y presentación

| Hora | Qué hacemos |
|---|---|
| 8:30 – 9:00 | Vigía de salud, webhook con firma, llave de cifrado y respaldos en git |
| 9:00 – 9:40 | Presentación de proyectos con la prueba de fuego en vivo |
| 9:40 – 9:45 | Cierre y siguientes pasos |

## Proyecto final · «Mostrador IA»

Tu sistema completo, para tu negocio o para uno de práctica (botica, tienda de ropa, repuestos o academia), más dos
módulos a elección: WhatsApp real, notas de voz, catálogo desde PDF, multisucursal o un tablero de ventas. En la
última clase lo pruebas en vivo contra 8 trampas.

## Qué necesitas

Una computadora con Windows, Mac o Linux y Docker Desktop. El laboratorio usa unos 650 MB de RAM y trae una IA
simulada, así que practicar no cuesta nada. Para usar DeepSeek o Gemini reales solo cambias la llave.

Material: [github.com/davrv93/ruta-n8n](https://github.com/davrv93/ruta-n8n) · Inscripciones: WhatsApp 986 149 476
