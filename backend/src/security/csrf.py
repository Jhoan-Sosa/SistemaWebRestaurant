"""Protección CSRF basada en un token guardado en la sesión.

Trasladado desde auth_seguridad.get_csrf_token y app.verificar_csrf (sin cambios).
Flujo: GET /api/estado devuelve csrf_token → Angular lo guarda y lo envía en
X-CSRF-Token en cada POST/PUT/DELETE/PATCH. main.py registra verificar_csrf
como before_request global.
"""
import secrets

from flask import jsonify, request, session


def get_csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def verificar_csrf():
    if request.method not in ("POST", "PUT", "DELETE", "PATCH"):
        return
    expected = session.get("_csrf", "")
    if not expected:
        return jsonify({"error": "Sin sesión CSRF. Llama primero a GET /api/estado."}), 400
    token = request.headers.get("X-CSRF-Token", "")
    if not token and request.is_json:
        token = (request.get_json(silent=True) or {}).get("_csrf", "")
    if not token or not secrets.compare_digest(token, expected):
        return jsonify({"error": "Token de seguridad inválido."}), 400
