#!/usr/bin/env python3
"""Prueba de punta a punta de los 13 flujos de la Ruta n8n contra el laboratorio en Docker.

    docker compose up -d                       # n8n 3.5.6 + simulador
    python3 herramientas/probar_ruta.py        # importa, publica y prueba todo (≈ 4 min)
    python3 herramientas/probar_ruta.py --sin-importar

Solo biblioteca estándar. Reinicia los datos del simulador (giro botica) al empezar.
Cambia qué flujo escucha el chat (B2 → M1 → A1) con `n8n publish/unpublish` dentro del contenedor.
"""
import base64
import hashlib
import hmac
import json
import pathlib
import re
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
N8N, SIM = "http://localhost:5678", "http://localhost:5690"
SECRETO = "secreto-de-practica"
ID = {p.stem: json.loads(p.read_text())["id"] for p in (RAIZ / "flujos").glob("*.json")}
resultados = []


def docker(*args, env=None):
    cmd = ["docker", "compose", "exec", "-T"] + [x for k, v in (env or {}).items() for x in ("-e", f"{k}={v}")] + ["n8n", "n8n", *args]
    r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True)
    return r.stdout + r.stderr


def pedir(url, datos=None, headers=None, metodo=None, forma=None):
    h = {"content-type": "application/json", **(headers or {})}
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    if forma is not None:
        lim = "----ruta"
        partes = "".join(f'--{lim}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in forma.items())
        cuerpo = (partes + f"--{lim}--\r\n").encode()
        h = {"content-type": f"multipart/form-data; boundary={lim}"}
    req = urllib.request.Request(url, data=cuerpo, headers=h, method=metodo or ("POST" if cuerpo else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            txt = r.read().decode()
            return r.status, (json.loads(txt) if txt.strip().startswith(("{", "[")) else txt)
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        return e.code, (json.loads(txt) if txt.strip().startswith(("{", "[")) else txt)


def ok(nombre, condicion, detalle=""):
    resultados.append((nombre, bool(condicion)))
    print(f"  {'✅' if condicion else '❌'} {nombre}" + (f"  · {str(detalle)[:140]}" if detalle and not condicion else ""))


def chat(texto, tel):
    _, r = pedir(f"{SIM}/ui/chat", {"telefono": tel, "nombre": "Prueba", "texto": texto})
    return (r.get("respuesta") or r.get("detalle") or "") if isinstance(r, dict) else str(r)


def mensajes(tel):
    _, ms = pedir(f"{SIM}/api/mensajes?telefono={tel}")
    return [m["texto"] for m in ms if m["de"] == "negocio"]


def alertas(nivel=None, titulo=""):
    _, a = pedir(f"{SIM}/api/alertas")
    return [x for x in a if (nivel is None or x["nivel"] == nivel) and titulo in x["titulo"]]


def png(meta):
    def trozo(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    crudo = b"".join(b"\x00" + b"\x80\x40\xa0" * 8 for _ in range(8))
    out = b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(crudo))
    if meta is not None:
        out += trozo(b"tEXt", b"pago\x00" + json.dumps(meta).encode())
    return base64.b64encode(out + trozo(b"IEND", b"")).decode()


def yape(tel, meta):
    pedir(f"{SIM}/ui/chat", {"telefono": tel, "imagen_base64": png(meta)})
    time.sleep(4)


def pedido(tel, sku="BOT-005", cant=2):
    _, p = pedir(f"{SIM}/api/pedidos", {"telefono": tel, "items": [{"sku": sku, "cantidad": cant}]})
    return p


def publicar(*claves, quitar=()):
    for c in quitar:
        docker("unpublish:workflow", f"--id={ID[c]}")
    if quitar:
        time.sleep(15)
    for c in claves:
        salida = docker("publish:workflow", f"--id={ID[c]}")
        if "Cannot" in salida or "conflict" in salida:
            print("   ⚠", c, salida.strip().splitlines()[-1][:160])
    time.sleep(18)


def ejecutar(clave):
    salida = docker("execute", f"--id={ID[clave]}", env={"N8N_RUNNERS_BROKER_PORT": "5699"})
    m = re.findall(r'"status": "(\w+)"', salida)
    return m[-1] if m else salida[-300:]


def salida_de_nodo(clave, nodo):
    """Lee de la base de n8n la salida de un nodo en la última ejecución del flujo (la CLI 3.x ya no la imprime)."""
    import sqlite3
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp()) / "n8n.sqlite"
    for sufijo in ("", "-wal", "-shm"):   # SQLite en modo WAL: lo último escrito vive en el -wal
        subprocess.run(["docker", "compose", "cp", f"n8n:/home/node/.n8n/database.sqlite{sufijo}", f"{tmp}{sufijo}"], cwd=RAIZ, capture_output=True)
    con = sqlite3.connect(tmp)
    fila = con.execute("select d.data from execution_entity e join execution_data d on d.executionId = e.id "
                       "where e.workflowId = ? order by e.id desc limit 1", (ID[clave],)).fetchone()
    raw = json.loads(fila[0])
    memo = {}

    def res(i):  # formato "flatted": cada string del árbol es un índice a la lista
        v = raw[i]
        if isinstance(v, str) or i in memo:
            return memo.get(i, v)
        conv = lambda x: res(int(x)) if isinstance(x, str) else x
        if isinstance(v, dict):
            o = memo[i] = {}
            for k, x in v.items():
                o[k] = conv(x)
        else:
            o = memo[i] = []
            for x in v:
                o.append(conv(x))
        return o
    corrida = res(0)["resultData"]["runData"][nodo][-1]
    return corrida["data"]["main"][0][0]["json"]


def accion(alerta_id, indice):
    _, a = pedir(f"{SIM}/ui/alertas/{alerta_id}/accion", {"indice": indice})
    time.sleep(4)
    return a


def main():
    if "--sin-importar" not in sys.argv:
        print("Importando credenciales y flujos…")
        docker("import:credentials", "--input=/ruta/credenciales/simulado.json")
        docker("import:workflow", "--separate", "--input=/ruta/flujos")
    pedir(f"{SIM}/ui/reiniciar", {"giro": "botica"})
    pedir(f"{SIM}/ui/config", {"ruta_chat": "mostrador-chat", "alucina": False, "sunat_caida": 0})

    print("\nCurso 1 · Básico")
    publicar("m3-errores-aviso", "b1-registro-clientes", "b2-respondedor-catalogo", quitar=("m1-pedidos-con-ia", "a1-agente-vendedor"))
    s, r = pedir(f"{N8N}/form/registro", forma={"field-0": "Carlos Rojas", "field-1": "912 345 678", "field-2": "c@correo.com", "field-3": "TikTok"})
    time.sleep(2)
    ok("B1 registra y da la bienvenida", any("Hola, Carlos" in m for m in mensajes("912345678")), r)
    pedir(f"{N8N}/form/registro", forma={"field-0": "Carlos Rojas", "field-1": "912345678", "field-2": "", "field-3": "TikTok"})
    time.sleep(2)
    ok("B1 no duplica al cliente", any("de nuevo" in m for m in mensajes("912345678")))
    pedir(f"{N8N}/form/registro", forma={"field-0": "Ana", "field-1": "12345", "field-2": "", "field-3": "TikTok"})
    _, cl = pedir(f"{SIM}/api/clientes")
    ok("B1 frena un celular inválido", all(c["telefono"] != "12345" for c in cl) and len(cl) == 1)
    t = "900000001"
    ok("B2 responde precios del catálogo", "S/ 3.50" in chat("cuánto cuesta el paracetamol?", t))
    ok("B2 sobrevive a la lista vacía", "No encontré" in chat("tienen iphone?", t))
    ok("B2 da el horario", "lunes" in chat("a qué hora abren", t).lower())
    p = pedido(t, "BOT-001", 2)
    pedir(f"{SIM}/api/pagos", {"pedido": p["codigo"], "operacion": "op-b3", "monto": p["total"]})
    ok("B2 consulta un pedido propio", p["codigo"] in chat(f"estado de {p['codigo']}", t))
    ok("B2 no muestra pedidos ajenos", "No encontré" in chat(f"estado de {p['codigo']}", "900000099"))
    ok("B3 arma el reporte diario", ejecutar("b3-reporte-diario") == "success" and alertas("info", "Reporte del"))

    print("\nCurso 2 · Medio")
    publicar("m3-pago-a-boleta", "m1-pedidos-con-ia", "m2-verificador-yape", "a2-postventa", quitar=("b2-respondedor-catalogo",))
    t = "900000002"
    ok("M1 entiende y registra el pedido", re.search(r"P-\d{4}", chat("quiero 3 paracetamol", t)))
    ok("M1 explica la falta de stock", "Solo quedan" in chat("quiero 500 termometro", t))
    ok("M1 da precios del catálogo, no del modelo", "S/ 39.90" in chat("cuánto cuesta el bloqueador?", t))
    casos = {}
    for tel, meta in [("911000001", {"monto": 25.8, "operacion": "80001"}), ("911000002", {"monto": 25.8, "operacion": "80001"}),
                      ("911000003", {"monto": 20.8, "operacion": "80003"}), ("911000004", {"monto": 25.8, "operacion": "80004", "borrosa": True}),
                      ("911000005", None)]:
        casos[tel] = pedido(tel)
        yape(tel, meta)
    ok("M2 captura correcta → pago y boleta", any("boleta B001" in m for m in mensajes("911000001")))
    pend = {a["titulo"]: a for a in alertas("aprobacion", "Revisar pago")}
    ok("M2 manda 4 casos dudosos a aprobación", len(pend) == 4, list(pend))
    porpedido = {casos[t]["codigo"]: t for t in casos}
    for titulo, a in pend.items():
        tel = porpedido[re.search(r"P-\d{4}", titulo)[0]]
        accion(a["id"], 1 if tel == "911000004" else 0)
    ok("M2 operación repetida: la API la frena aunque apruebes", any("ya se usó" in m for m in mensajes("911000002")))
    ok("M2 monto distinto aprobado → boleta", any("boleta B001" in m for m in mensajes("911000003")))
    ok("M2 captura borrosa rechazada → aviso al cliente", any("borrosa" in m for m in mensajes("911000004")))
    ok("M2 sin pedido pendiente → lo pide", (yape("911000009", {"monto": 5, "operacion": "80009"}) or True) and any("No encuentro un pedido" in m for m in mensajes("911000009")))
    pedir(f"{SIM}/ui/config", {"sunat_caida": 1})
    pedido("911000006")
    yape("911000006", {"monto": 25.8, "operacion": "80006"})
    time.sleep(10)
    pedir(f"{SIM}/ui/config", {"sunat_caida": 0})
    ok("M3 SUNAT caída: reintenta y avisa", alertas("error", "SUNAT no respondió") and any("unos minutos" in m for m in mensajes("911000006")))
    pedir(f"{N8N}/webhook/mostrador-pago", {})
    time.sleep(5)
    ok("Flujo de errores: alerta crítica", alertas("critica", "Falló"))
    pedir(f"{SIM}/ui/encuesta", {"pedido": casos["911000001"]["codigo"], "puntaje": 1, "comentario": "llegó tarde y roto, pésimo"})
    time.sleep(3)
    ok("A2 postventa: cliente molesto → alerta urgente", alertas("urgente", "insatisfecho"))

    print("\nCurso 3 · Avanzado")
    publicar("a1-agente-vendedor", "a3-puerta-segura", quitar=("m1-pedidos-con-ia",))
    t = "900000003"
    ok("A1 busca productos", "S/ 39.90" in chat("cuánto cuesta el bloqueador?", t))
    r = chat("quiero 2 bloqueador", t)
    ok("A1 crea el pedido con su herramienta", re.search(r"P-\d{4}", r), r)
    ok("A1 respeta la regla de la receta", "receta" in chat("venden antibióticos sin receta?", t))
    ok("A1 no muestra pedidos ajenos", "No existe" in chat(f"estado de {casos['911000001']['codigo']}", t))
    pedir(f"{SIM}/ui/config", {"alucina": True})
    r = chat("cuánto cuesta el alcohol?", t)
    pedir(f"{SIM}/ui/config", {"alucina": False})
    ok("A1 validador atrapa el precio inventado", "confirmar ese precio" in r and alertas("advertencia", "precio que no existe"), r)
    ejecutar("a2-evaluacion-agente")
    ev = alertas("info", "Evaluación del agente")
    ok("A2 evaluación del agente 8/8 (sin errores escondidos)", ev and ev[-1]["titulo"].endswith("8/8") and "undefined" not in ev[-1]["detalle"] and "ERROR" not in ev[-1]["detalle"],
       ev[-1]["titulo"] if ev else "sin alerta")
    s_vacio, r_vacio = pedir(f"{N8N}/webhook/mostrador-chat", {"telefono": "900000005"})
    ok("A1 mensaje vacío → pide la consulta", s_vacio == 200 and "consulta" in str(r_vacio), r_vacio)
    ejecutar("a2-contenido-aprobacion")
    g = alertas("aprobacion", "Guion de la semana")
    if g:
        accion(g[-1]["id"], 0)
    _, pubs = pedir(f"{SIM}/api/publicaciones")
    ok("A2 contenido: se publica solo tras aprobar", g and pubs and pubs[-1]["aprobado_por"] == "dueño")
    pedir(f"{SIM}/api/productos/BOT-010", {"stock": 0}, metodo="PATCH")   # provoca un problema real: producto agotado
    docker("execute", f"--id={ID['a3-vigia']}", env={"N8N_RUNNERS_BROKER_PORT": "5699"})
    diag = salida_de_nodo("a3-vigia", "Diagnóstico")
    antes = len(alertas("critica", "necesita atención"))
    docker("execute", f"--id={ID['a3-vigia']}", env={"N8N_RUNNERS_BROKER_PORT": "5699"})
    ok("A3 vigía detecta problemas", diag.get("estado") == "problemas" and diag.get("problemas"), diag)
    ok("A3 vigía no repite la alerta", len(alertas("critica", "necesita atención")) == antes)
    cuerpo = {"telefono": "900000004", "texto": "hola"}
    s, _ = pedir(f"{N8N}/webhook/mostrador-seguro", cuerpo)
    ok("A3 puerta: sin firma → 401", s == 401)
    ts = str(int(time.time()))
    firma = hmac.new(SECRETO.encode(), f"{ts}.{json.dumps(cuerpo, separators=(',', ':'), ensure_ascii=False)}".encode(), hashlib.sha256).hexdigest()
    s, r = pedir(f"{N8N}/webhook/mostrador-seguro", cuerpo, headers={"x-marca-tiempo": ts, "x-firma": f"sha256={firma}"})
    ok("A3 puerta: con firma → pasa al agente", s == 200 and "asistente" in str(r), r)

    bien = sum(1 for _, b in resultados if b)
    print(f"\n{bien}/{len(resultados)} pruebas pasaron.")
    sys.exit(0 if bien == len(resultados) else 1)


if __name__ == "__main__":
    main()
