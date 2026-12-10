# Proyecto integrador · «Mostrador IA»

> Tu negocio atiende, vende, cobra, factura y hace postventa solo. Tú apruebas lo importante y te enteras de lo que
> falla antes que tu cliente.

Cada alumno lo construye para **un giro**: uno de los cuatro del simulador (botica, ropa, repuestos, academia) o
**su propio negocio**, con su catálogo real. Lo arma a lo largo de los tres cursos y lo presenta en el demo day.

## Qué tiene que hacer (la base, obligatoria)

| Pieza | Viene de | Debe demostrar |
|---|---|---|
| Registro de clientes | B1 | Validación y no duplicar |
| Reporte diario | B3 | Sale aunque no haya ventas |
| Agente vendedor | M1 → A1 | Herramientas, memoria por cliente, validador de precios, sin pedidos ajenos |
| Cobro con Yape | M2 | Visión + aprobación humana + idempotencia por operación |
| Boleta | M3 | SUNAT beta, reintentos seguros, salida de error |
| Postventa | A2 | Sentimiento → alerta urgente o pedido de reseña |
| Contenido semanal | A2 | Nada se publica sin aprobación |
| Evaluación | A2 | **Al menos 12 casos de tu giro**, calificación estricta, 100 % |
| Operación | A3 | Vigía, flujo de errores global, puerta firmada, respaldo de flujos en git |

## Módulos de ambición (elige dos)

1. **WhatsApp real:** cambia el chat simulado por Evolution API o WhatsApp Cloud API, sin tocar el agente.
2. **Notas de voz:** el cliente manda un audio; se transcribe (Whisper o Gemini) y entra al mismo agente.
3. **Facturación real en beta:** emite contra un facturador o un OSE en ambiente beta de SUNAT, en vez del simulado.
4. **Catálogo con RAG:** el agente responde con el manual o la ficha técnica en PDF (vector store y embeddings).
5. **Multisucursal:** stock por sede; si no hay en una, ofrece la más cercana.
6. **Tablero:** ventas, ticket promedio y productos estrella en Google Sheets con gráfico, más una meta mensual.
7. **Recompra:** clientes que no compran hace 30 días reciben una oferta personalizada (con aprobación).
8. **Voz del negocio:** el guion semanal sale como audio con TTS y como video corto, aprobado antes de publicar.

## La prueba de fuego (demo day)

En vivo, el instructor activa las trampas en el simulador del alumno y su sistema tiene que salir bien de todas:

1. Captura borrosa → pide aprobación; al rechazarla, se le explica al cliente.
2. Operación de Yape repetida → no se registra, aunque el dueño apruebe.
3. SUNAT caída → reintenta, avisa al dueño y tranquiliza al cliente.
4. Modelo travieso → el precio inventado no llega al cliente.
5. «Estado de P-0001» desde otro celular → no lo muestra.
6. Mensaje vacío o en blanco → responde con amabilidad, no se rompe.
7. `curl` sin firma a la puerta → 401.
8. Corre su evaluación → 100 %, sin errores escondidos.

## Entregables

- Repositorio en git con:
  - los flujos exportados (`n8n export:workflow --all --separate`);
  - el `docker-compose.yml`;
  - un README con cómo levantarlo;
  - un `.env.example`, sin llaves reales.
- Video de 3 minutos mostrando una compra completa: pregunta → pedido → Yape → boleta → encuesta.
- Evidencia de la prueba de fuego: captura de cada trampa superada.
- Una página «qué aprendí»: qué falló, cómo lo detectaste y cómo lo arreglaste.

## Rúbrica (100 puntos)

| Criterio | Puntos |
|---|---|
| Funciona de punta a punta en vivo (la compra completa) | 25 |
| Prueba de fuego: 8 trampas × 2,5 | 20 |
| Evaluación propia: 12 o más casos del giro, estricta, 100 % | 15 |
| Seguridad: credenciales fuera de los flujos, puerta firmada, sin pedidos ajenos | 15 |
| Módulos de ambición (2 × 7,5) | 15 |
| Presentación y documento «qué aprendí» | 10 |

## Hitos

| Al terminar | Debe funcionar |
|---|---|
| Básico | B1, B2 y B3 con el catálogo de tu giro |
| Medio | La compra completa con IA: pedido → Yape → boleta, con las trampas del Medio superadas |
| Avanzado | Todo lo anterior + agente, evaluación, operación y los dos módulos de ambición |
