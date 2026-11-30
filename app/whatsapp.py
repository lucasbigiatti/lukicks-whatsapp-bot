"""Cliente mínimo de la WhatsApp Cloud API de Meta."""
import hashlib
import hmac
import logging

import httpx

from .config import Settings

log = logging.getLogger(__name__)


def firma_valida(cuerpo: bytes, firma_header: str | None, app_secret: str) -> bool:
    """Valida el header X-Hub-Signature-256 que Meta agrega a cada webhook.
    Sin app_secret configurado (modo desarrollo) se acepta todo."""
    if not app_secret:
        return True
    if not firma_header or not firma_header.startswith("sha256="):
        return False
    esperada = hmac.new(app_secret.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, firma_header.removeprefix("sha256="))


def extraer_mensajes(payload: dict) -> list[dict]:
    """Devuelve [{id, de, texto}] de los mensajes de texto entrantes.
    Ignora estados de entrega (sent, read) y mensajes que no son texto."""
    salida = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []) or []:
                if m.get("type") == "text":
                    salida.append({"id": m["id"], "de": m["from"], "texto": m["text"]["body"]})
                elif m.get("type") == "interactive":
                    rep = m["interactive"].get("button_reply") or m["interactive"].get("list_reply") or {}
                    salida.append({"id": m["id"], "de": m["from"], "texto": rep.get("title", "")})
                else:
                    salida.append({"id": m["id"], "de": m["from"], "texto": ""})
    return salida


def enviar_texto(destino: str, texto: str, s: Settings) -> bool:
    if not (s.whatsapp_token and s.phone_number_id):
        log.info("[simulado] a %s: %s", destino, texto)
        return True
    url = f"https://graph.facebook.com/{s.graph_version}/{s.phone_number_id}/messages"
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {s.whatsapp_token}"},
            json={
                "messaging_product": "whatsapp",
                "to": destino,
                "type": "text",
                "text": {"body": texto[:4096]},
            },
            timeout=15,
        )
        r.raise_for_status()
        return True
    except httpx.HTTPError:
        log.exception("No se pudo enviar el mensaje a %s", destino)
        return False
