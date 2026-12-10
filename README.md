# Ruta n8n · laboratorio

Material de la ruta **n8n Básico → Medio → Avanzado** (8 sesiones: 3 + 2 + 3). La versión corta para alumnos (agenda por horas y habilidades) está en [AGENDA.md](AGENDA.md); el plan completo de clases está en
[CURRICULO.md](CURRICULO.md) y el proyecto final en [PROYECTO.md](PROYECTO.md).

```
flujos/          13 flujos importables, uno o más por sesión (b1…a3)
simulador/       el Mostrador: negocio de práctica + celular del cliente + panel del dueño + IA simulada
credenciales/    credenciales de práctica (sin secretos reales)
herramientas/    construir_flujos.py (genera flujos/) · probar_ruta.py (prueba de punta a punta)
```

## Levantar el laboratorio

Solo hace falta **Docker Desktop** (Windows, Mac) o Docker Engine (Linux).

```bash
docker compose up -d
```

| | |
|---|---|
| n8n | http://localhost:5678 (la primera vez pide crear el usuario dueño) |
| Mostrador simulado | http://localhost:5690 |

Para usar otro giro: `GIRO=ropa docker compose up -d` (`botica`, `ropa`, `repuestos`, `academia`). También se puede
cambiar desde la pestaña **Ajustes** del simulador.

### Importar credenciales y flujos

```bash
docker compose exec n8n n8n import:credentials --input=/ruta/credenciales/simulado.json
docker compose exec n8n n8n import:workflow --separate --input=/ruta/flujos
```

Al importar, los flujos quedan **sin publicar**. Se publican desde el editor (botón *Publish*) o por consola:

```bash
docker compose exec n8n n8n publish:workflow --id=<id>     # el id está en cada JSON de flujos/
```

**Orden obligatorio:**

1. `m3-errores-aviso` y `m3-pago-a-boleta` primero. Son el flujo de errores y el subflujo, y n8n no deja publicar
   a quien los llama si ellos no están publicados.
2. Después el resto.
3. **Solo un flujo a la vez puede escuchar `mostrador-chat`**: B2 en el Básico, M1 en el Medio, A1 en el
   Avanzado. Despublica el anterior antes de publicar el siguiente.

M2 escucha `mostrador-pago`, A2 postventa `mostrador-encuesta` y A3 (puerta segura) `mostrador-seguro`. Las rutas que usa el celular se
cambian en **Ajustes** del simulador.

## Pasar a una IA real

Los flujos traen tres credenciales que apuntan al simulador. Para usar una IA de verdad, se editan **en n8n**
(*Credentials*), sin tocar los flujos:

| Credencial | Simulado | Real |
|---|---|---|
| IA · DeepSeek (o simulado) | URL `http://localhost:5690/v1`, llave cualquiera | URL `https://api.deepseek.com`, tu llave de DeepSeek |
| IA · Visión (Authorization) | `Bearer simulado` | `Bearer <tu llave de Gemini>` |
| Puerta · secreto HMAC | `secreto-de-practica` | un secreto largo y aleatorio, el mismo que use quien te envía |

Para la visión con Gemini, edita el nodo **Config** de M2:

- `vision_url` = `https://generativelanguage.googleapis.com/v1beta/openai`
- `vision_modelo` = `gemini-flash-latest`

DeepSeek no lee imágenes, por eso la visión va aparte.

Con IA real, las trampas del simulador «modelo travieso» y «captura dudosa» dejan de controlarse con un botón.
Las respuestas varían, y de eso trata la sesión A2 (evaluación).

## Probar que todo funciona

```bash
python3 herramientas/probar_ruta.py              # importa, publica y prueba los 13 flujos (≈ 4 min)
python3 herramientas/probar_ruta.py --sin-importar
```

Usa solo la biblioteca estándar de Python 3. En Windows, ejecútalo con `py -3`. Reinicia los datos del simulador,
va publicando B2 → M1 → A1 y activa cada trampa. Resultado esperado: **33/33**.

Si se cambia `herramientas/construir_flujos.py`, hay que regenerar los flujos con
`python3 herramientas/construir_flujos.py` y volver a importarlos.

## Sin Docker (alternativa)

```bash
npx n8n@2.50.9            # última versión publicada en npm; desde la 3 n8n se distribuye solo en Docker
node simulador/servidor.mjs
```

Los 13 flujos se probaron también en 2.50.9. Necesita Node 20 o superior.

## Para un servidor (sesión A3)

- `N8N_ENCRYPTION_KEY` propia y guardada aparte (sin ella no se pueden abrir las credenciales de un respaldo).
- Quitar `N8N_SECURE_COOKIE=false` y servir con HTTPS.
- `WEBHOOK_URL` con el dominio real.
- `N8N_SSRF_PROTECTION_ENABLED=true` y permitir solo los hosts que los flujos necesitan.
- Respaldo diario de flujos: `n8n export:workflow --all --separate --output=/respaldo/` a un repo de git.
- `SIM_SECRETO` en el simulador (o el secreto del remitente real) para que la puerta segura exija la firma.
