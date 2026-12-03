import json
import os
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential, InteractiveBrowserCredential
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from init_db import DB_PATH, ensure_db

load_dotenv()

FOUNDRY_PROJECT_ENDPOINT = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
OPENAI_API_VERSION = os.environ["OPENAI_API_VERSION"]
MODEL_DEPLOYMENT_NAME = os.environ["MODEL_DEPLOYMENT_NAME"]

AGENTS = {
    "agente1": os.environ["AGENT_1_NAME"],
    "agente2": os.environ["AGENT_2_NAME"],
}

ensure_db(DB_PATH)

app = Flask(__name__, static_folder="static")

if all(os.environ.get(var) for var in ("AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_CLIENT_SECRET")):
    credential = DefaultAzureCredential()
else:
    credential = InteractiveBrowserCredential()

project = AIProjectClient(
    endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
    credential=credential,
    allow_preview=True,
)

TOOLS_AGENTE1 = [
    {
        "type": "function",
        "name": "consultar_proyecto_en_vivo",
        "description": (
            "Consulta en tiempo real la base de datos SQLite externa codaini_operaciones.db "
            "(tabla proyectos_activos) para obtener estado_actual, horas_consumidas, "
            "horas_presupuestadas, lider_asignado, sector, cliente y fecha_entrega."
        ),
        "strict": False,
        "parameters": {
            "type": "object",
            "properties": {
                "codigo_o_cliente": {
                    "type": "string",
                    "description": (
                        "Código del proyecto (por ejemplo PRJ-205), nombre del cliente, "
                        "sector o 'todos' para listar los proyectos activos."
                    ),
                }
            },
            "required": ["codigo_o_cliente"],
        },
    }
]

PRJ_CODE_RE = re.compile(r"\bPRJ-\d+\b", re.IGNORECASE)
DB_HINT_RE = re.compile(
    r"\b(base de datos|bd|sqlite|codaini_operaciones|proyectos_activos|en vivo|"
    r"horas consumidas|horas presupuestadas|estado actual|l[ií]der asignado|"
    r"fecha de entrega|proyecto|proyectos|cliente)\b",
    re.IGNORECASE,
)


class DatabaseUnavailableError(Exception):
    """Error lanzado cuando la base de datos externa SQLite no está accesible."""


def _open_readonly_db() -> sqlite3.Connection:
    """Abre codaini_operaciones.db en modo estrictamente solo lectura (?mode=ro)."""
    if not os.path.exists(DB_PATH):
        raise DatabaseUnavailableError("Base de datos externa no disponible")
    try:
        uri = Path(DB_PATH).resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("SELECT 1 FROM proyectos_activos LIMIT 1").fetchone()
        return conn
    except sqlite3.Error as exc:
        raise DatabaseUnavailableError("Base de datos externa no disponible") from exc


def _open_rw_db() -> sqlite3.Connection:
    """Abre codaini_operaciones.db en modo lectura/escritura para historial de chat."""
    ensure_db(DB_PATH)
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    conn.row_factory = sqlite3.Row
    return conn


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]


def consultar_proyecto_en_vivo(codigo_o_cliente: str) -> dict:
    """Ejecuta consultas SELECT parametrizadas en modo solo lectura sobre proyectos_activos."""
    term = (codigo_o_cliente or "").strip()
    conn = _open_readonly_db()
    try:
        cursor = conn.cursor()
        base_select = (
            "SELECT codigo, cliente, sector, estado_actual, horas_consumidas, "
            "horas_presupuestadas, lider_asignado, fecha_entrega "
            "FROM proyectos_activos"
        )

        if not term or term.lower() in {"*", "todos", "all", "lista", "proyectos"}:
            rows = cursor.execute(f"{base_select} ORDER BY codigo ASC LIMIT 25").fetchall()
            return {
                "fuente": "codaini_operaciones.db (solo lectura)",
                "criterio": term or "todos",
                "total_encontrados": len(rows),
                "proyectos": _rows_to_dicts(rows),
            }

        code_match = PRJ_CODE_RE.search(term)
        if code_match:
            code = code_match.group(0).upper()
            rows = cursor.execute(
                f"{base_select} WHERE UPPER(codigo) = ?",
                (code,),
            ).fetchall()
            if rows:
                return {
                    "fuente": "codaini_operaciones.db (solo lectura)",
                    "criterio": code,
                    "total_encontrados": len(rows),
                    "proyectos": _rows_to_dicts(rows),
                }

        like_term = f"%{term}%"
        rows = cursor.execute(
            f"{base_select} "
            "WHERE UPPER(codigo) LIKE UPPER(?) "
            "OR LOWER(cliente) LIKE LOWER(?) "
            "OR LOWER(sector) LIKE LOWER(?) "
            "OR LOWER(lider_asignado) LIKE LOWER(?) "
            "OR LOWER(estado_actual) LIKE LOWER(?) "
            "ORDER BY codigo ASC LIMIT 25",
            (like_term, like_term, like_term, like_term, like_term),
        ).fetchall()

        return {
            "fuente": "codaini_operaciones.db (solo lectura)",
            "criterio": term,
            "total_encontrados": len(rows),
            "proyectos": _rows_to_dicts(rows),
        }
    except sqlite3.Error as exc:
        raise DatabaseUnavailableError("Base de datos externa no disponible") from exc
    finally:
        conn.close()


def _consultar_registros_bd_para_mensaje(message: str) -> list[dict] | None:
    """
    Si el mensaje consulta por proyectos activos (PRJ-..., cliente o BD operativa),
    consulta codaini_operaciones.db en modo solo lectura (?mode=ro) y devuelve la lista
    de registros encontrados; si no aplica, devuelve None.
    """
    codes = [m.group(0).upper() for m in PRJ_CODE_RE.finditer(message)]
    mentions_db = bool(DB_HINT_RE.search(message))

    if codes or mentions_db:
        conn = _open_readonly_db()
    else:
        try:
            conn = _open_readonly_db()
        except DatabaseUnavailableError:
            return None

    try:
        cursor = conn.cursor()
        base_select = (
            "SELECT codigo, cliente, sector, estado_actual, horas_consumidas, "
            "horas_presupuestadas, lider_asignado, fecha_entrega "
            "FROM proyectos_activos"
        )
        matched_rows: list[sqlite3.Row] = []

        if codes:
            placeholders = ",".join("?" for _ in codes)
            matched_rows = cursor.execute(
                f"{base_select} WHERE UPPER(codigo) IN ({placeholders}) ORDER BY codigo",
                tuple(codes),
            ).fetchall()

        if not matched_rows:
            all_rows = cursor.execute(f"{base_select} ORDER BY codigo ASC").fetchall()
            msg_lower = message.lower()
            for row in all_rows:
                cliente_lower = (row["cliente"] or "").lower()
                tokens = [
                    tok for tok in re.split(r"[\s.,&]+", cliente_lower)
                    if len(tok) >= 4 and tok not in {"s.a.c", "s.r.l", "para", "grupo", "peru", "perú"}
                ]
                if cliente_lower in msg_lower or any(tok in msg_lower for tok in tokens):
                    matched_rows.append(row)

            if not matched_rows and mentions_db:
                matched_rows = all_rows

        if not matched_rows and not codes and not mentions_db:
            return None

        return _rows_to_dicts(matched_rows)
    except sqlite3.Error as exc:
        raise DatabaseUnavailableError("Base de datos externa no disponible") from exc
    finally:
        conn.close()


def _guardar_turno_sqlite(
    conversation_id: str,
    agent_key: str,
    user_message: str,
    assistant_reply: str,
    latencia: str,
) -> None:
    """Persiste o actualiza la conversación y ambos mensajes en SQLite (Reto 01)."""
    ahora = datetime.now().isoformat(timespec="seconds")
    titulo = user_message[:45]

    conn = _open_rw_db()
    try:
        cursor = conn.cursor()
        existente = cursor.execute(
            "SELECT conversation_id FROM conversaciones WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()

        if existente:
            cursor.execute(
                "UPDATE conversaciones SET agent_key = ?, actualizado_en = ? WHERE conversation_id = ?",
                (agent_key, ahora, conversation_id),
            )
        else:
            cursor.execute(
                "INSERT INTO conversaciones (conversation_id, agent_key, titulo, actualizado_en) "
                "VALUES (?, ?, ?, ?)",
                (conversation_id, agent_key, titulo, ahora),
            )

        cursor.execute(
            "INSERT INTO mensajes (conversation_id, rol, contenido, latencia, creado_en) "
            "VALUES (?, ?, ?, ?, ?)",
            (conversation_id, "user", user_message, "", ahora),
        )
        cursor.execute(
            "INSERT INTO mensajes (conversation_id, rol, contenido, latencia, creado_en) "
            "VALUES (?, ?, ?, ?, ?)",
            (conversation_id, "assistant", assistant_reply, latencia, ahora),
        )
        conn.commit()
    finally:
        conn.close()


@app.errorhandler(Exception)
def handle_global_exception(error: Exception):
    """Garantiza que cualquier error en /api/* devuelva siempre JSON válido y nunca HTML."""
    status_code = error.code if isinstance(error, HTTPException) and error.code else 500
    if request.path.startswith("/api/"):
        message = error.description if isinstance(error, HTTPException) else str(error)
        return jsonify({"error": message or "Error interno del servidor"}), status_code

    if isinstance(error, HTTPException):
        return error.get_response()

    app.logger.exception("Error no controlado en vista web")
    return jsonify({"error": str(error) or "Error interno del servidor"}), status_code


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.get("/chat")
def chat_view():
    return app.send_static_file("chat.html")


@app.get("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "endpoint": FOUNDRY_PROJECT_ENDPOINT,
            "api_version": OPENAI_API_VERSION,
            "model_deployment": MODEL_DEPLOYMENT_NAME,
            "agents": AGENTS,
        }
    )


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    message = data.get("message")
    conversation_id = data.get("conversation_id")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Mensaje no válido"}), 400

    clean_message = message.strip()
    session_conv_id = conversation_id or None
    inicio_tiempo = time.perf_counter()

    try:
        if agent_key == "agente1":
            try:
                registros = _consultar_registros_bd_para_mensaje(clean_message)
            except DatabaseUnavailableError:
                return jsonify({"error": "Base de datos externa no disponible"}), 503

            if registros is not None:
                base_client = project.get_openai_client()
                if not session_conv_id:
                    session_conv_id = base_client.conversations.create().id

                foundry_conv_id = session_conv_id
                prompt_bd = (
                    "Eres el Asistente Comercial y de Operaciones de CODAINI. "
                    "Responde de forma clara, ejecutiva y exacta usando únicamente estos datos reales "
                    "obtenidos en tiempo real desde la base de datos SQLite codaini_operaciones.db "
                    f"(sin inventar datos): {json.dumps(registros, ensure_ascii=False)}\n\n"
                    f"Consulta del usuario: {clean_message}"
                )
                try:
                    response = base_client.responses.create(
                        model=os.environ["MODEL_DEPLOYMENT_NAME"],
                        conversation=foundry_conv_id,
                        input=prompt_bd,
                    )
                except Exception as exc:
                    if "not found" not in str(exc).lower():
                        raise
                    app.logger.warning(
                        "Conversación %s no encontrada en base_client; usando foundry_conv_id interno.",
                        foundry_conv_id,
                    )
                    foundry_conv_id = base_client.conversations.create().id
                    response = base_client.responses.create(
                        model=os.environ["MODEL_DEPLOYMENT_NAME"],
                        conversation=foundry_conv_id,
                        input=prompt_bd,
                    )
            else:
                openai_client = project.get_openai_client(agent_name=AGENTS[agent_key])
                if not session_conv_id:
                    session_conv_id = openai_client.conversations.create().id

                foundry_conv_id = session_conv_id
                try:
                    response = openai_client.responses.create(
                        conversation=foundry_conv_id,
                        input=[{"role": "user", "content": clean_message}],
                    )
                except Exception as exc:
                    if "not found" not in str(exc).lower():
                        raise
                    app.logger.warning(
                        "Conversación %s no encontrada en agente; usando foundry_conv_id interno.",
                        foundry_conv_id,
                    )
                    foundry_conv_id = openai_client.conversations.create().id
                    response = openai_client.responses.create(
                        conversation=foundry_conv_id,
                        input=[{"role": "user", "content": clean_message}],
                    )
        else:
            openai_client = project.get_openai_client(agent_name=AGENTS[agent_key])
            if not session_conv_id:
                session_conv_id = openai_client.conversations.create().id

            foundry_conv_id = session_conv_id
            try:
                response = openai_client.responses.create(
                    conversation=foundry_conv_id,
                    input=[{"role": "user", "content": clean_message}],
                )
            except Exception as exc:
                if "not found" not in str(exc).lower():
                    raise
                app.logger.warning(
                    "Conversación %s no encontrada en agente2; usando foundry_conv_id interno.",
                    foundry_conv_id,
                )
                foundry_conv_id = openai_client.conversations.create().id
                response = openai_client.responses.create(
                    conversation=foundry_conv_id,
                    input=[{"role": "user", "content": clean_message}],
                )

        reply_text = (getattr(response, "output_text", None) or "").strip() or "Sin respuesta"
        latencia = f"{time.perf_counter() - inicio_tiempo:.2f} s"

        _guardar_turno_sqlite(
            conversation_id=session_conv_id,
            agent_key=agent_key,
            user_message=clean_message,
            assistant_reply=reply_text,
            latencia=latencia,
        )

        return jsonify(
            {
                "reply": reply_text,
                "conversation_id": session_conv_id,
                "latencia": latencia,
            }
        )
    except DatabaseUnavailableError:
        return jsonify({"error": "Base de datos externa no disponible"}), 503
    except Exception as exc:
        app.logger.exception("Error al consultar Foundry")
        return jsonify({"error": f"No se pudo consultar el agente: {str(exc)}"}), 502


@app.get("/api/conversaciones")
def listar_conversaciones():
    agent_filter = request.args.get("agent")
    conn = _open_rw_db()
    try:
        cursor = conn.cursor()
        if agent_filter:
            rows = cursor.execute(
                """
                SELECT c.conversation_id, c.agent_key, c.titulo, c.actualizado_en,
                       COUNT(m.id) AS total_mensajes
                FROM conversaciones c
                LEFT JOIN mensajes m ON m.conversation_id = c.conversation_id
                WHERE c.agent_key = ?
                GROUP BY c.conversation_id
                ORDER BY c.actualizado_en DESC, c.rowid DESC
                """,
                (agent_filter,),
            ).fetchall()
        else:
            rows = cursor.execute(
                """
                SELECT c.conversation_id, c.agent_key, c.titulo, c.actualizado_en,
                       COUNT(m.id) AS total_mensajes
                FROM conversaciones c
                LEFT JOIN mensajes m ON m.conversation_id = c.conversation_id
                GROUP BY c.conversation_id
                ORDER BY c.actualizado_en DESC, c.rowid DESC
                """
            ).fetchall()
        return jsonify({"conversaciones": _rows_to_dicts(rows)})
    finally:
        conn.close()


@app.get("/api/conversaciones/<conversation_id>")
def obtener_conversacion(conversation_id: str):
    conn = _open_rw_db()
    try:
        cursor = conn.cursor()
        conv = cursor.execute(
            "SELECT conversation_id, agent_key, titulo, actualizado_en "
            "FROM conversaciones WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()
        if not conv:
            return jsonify({"error": "Conversación no encontrada"}), 404

        mensajes = cursor.execute(
            "SELECT id, conversation_id, rol, contenido, latencia, creado_en "
            "FROM mensajes WHERE conversation_id = ? ORDER BY id ASC",
            (conversation_id,),
        ).fetchall()
        return jsonify(
            {
                "conversacion": dict(conv),
                "mensajes": _rows_to_dicts(mensajes),
            }
        )
    finally:
        conn.close()


@app.delete("/api/conversaciones/<conversation_id>")
def eliminar_conversacion(conversation_id: str):
    conn = _open_rw_db()
    try:
        cursor = conn.cursor()
        existente = cursor.execute(
            "SELECT conversation_id FROM conversaciones WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()
        if not existente:
            return jsonify({"error": "Conversación no encontrada"}), 404

        cursor.execute("DELETE FROM mensajes WHERE conversation_id = ?", (conversation_id,))
        cursor.execute("DELETE FROM conversaciones WHERE conversation_id = ?", (conversation_id,))
        conn.commit()
        return jsonify({"deleted": True, "conversation_id": conversation_id})
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
