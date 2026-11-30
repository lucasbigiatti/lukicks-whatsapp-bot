"""Servidor del bot: webhook de WhatsApp + endpoint de prueba.

Ejecutar:  uvicorn app.main:app --reload
"""
import logging
from collections import deque

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from . import whatsapp
from .bot import responder
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("lukicks")

app = FastAPI(title="Lukicks WhatsApp Bot")

# Meta reintenta webhooks si no respondemos rápido: guardamos los últimos IDs
# para no contestar dos veces el mismo mensaje.
_procesados: deque[str] = deque(maxlen=1000)
# Contexto por cliente (últimos productos consultados). En memoria: se pierde
# al reiniciar, lo cual está bien para una tienda chica.
_contextos: dict[str, dict] = {}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/webhook", response_class=PlainTextResponse)
def verificar_webhook(
    mode: str = Query(alias="hub.mode", default=""),
    token: str = Query(alias="hub.verify_token", default=""),
    challenge: str = Query(alias="hub.challenge", default=""),
):
    """Meta llama a este endpoint una vez al configurar el webhook."""
    if mode == "subscribe" and token == settings.verify_token:
        return challenge
    raise HTTPException(status_code=403, detail="Token de verificación inválido")


def _atender(mensaje: dict) -> None:
    texto = mensaje["texto"] or "hola"
    r = responder(texto, settings, _contextos.setdefault(mensaje["de"], {}))
    whatsapp.enviar_texto(mensaje["de"], r.texto, settings)
    if r.derivar and settings.owner_number:
        aviso = f"🔔 Cliente +{mensaje['de']}\n{r.resumen_derivacion}\nÚltimo mensaje: \"{texto}\""
        whatsapp.enviar_texto(settings.owner_number, aviso, settings)
    log.info("de=%s derivar=%s", mensaje["de"], r.derivar)


@app.post("/webhook")
async def recibir_webhook(request: Request, tareas: BackgroundTasks):
    cuerpo = await request.body()
    if not whatsapp.firma_valida(cuerpo, request.headers.get("X-Hub-Signature-256"), settings.app_secret):
        raise HTTPException(status_code=401, detail="Firma inválida")
    for m in whatsapp.extraer_mensajes(await request.json()):
        if m["id"] in _procesados:
            continue
        _procesados.append(m["id"])
        tareas.add_task(_atender, m)  # respondemos 200 ya; el envío va en segundo plano
    return {"ok": True}


class Prueba(BaseModel):
    texto: str
    cliente: str = "prueba"


@app.post("/simular")
def simular(p: Prueba):
    """Para probar el bot sin WhatsApp: POST {"texto": "...", "cliente": "ana"}."""
    r = responder(p.texto, settings, _contextos.setdefault(f"sim-{p.cliente}", {}))
    return {"respuesta": r.texto, "derivar": r.derivar, "resumen": r.resumen_derivacion}
