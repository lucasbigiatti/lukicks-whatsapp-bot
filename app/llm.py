"""Respuesta con IA (Claude) para mensajes que las reglas no cubren.

Es opcional: sin ANTHROPIC_API_KEY devuelve None y el bot usa el menú.
La IA recibe solo el inventario público (sin costos) y reglas estrictas
para que no invente productos, precios ni promesas."""
import logging

import httpx

from .config import Settings
from .inventory import Item

log = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"


def _prompt_sistema(items: list[Item], s: Settings) -> str:
    stock = "\n".join(it.linea() for it in items if it.estado != "vendido")
    return f"""Sos el asistente de WhatsApp de Lukicks, una tienda de Buenos Aires que vende ropa,
zapatillas y accesorios importados 100% originales. Respondé en español rioplatense, breve
(máximo 4 líneas), amable y sin inventar nada.

Inventario actual (precios en USD):
{stock}

Reglas:
- Solo mencioná productos, talles y precios del inventario. Si no está, decí que no hay stock.
- Pagos: USD efectivo, transferencia en pesos al dólar del día o cripto (USDT). Seña de USD {s.sena_usd}.
- Envíos: {s.zona_entrega}, por {s.metodo_envio}. Para Navidad, confirmar antes del {s.fecha_limite_navidad}.
- Ray-Ban Meta: preventa, llegan alrededor del {s.fecha_llegada_rayban}, selladas y con factura.
- Pack Navidad: 2 prendas con USD 15 de descuento; Tote Bag de regalo en compras de más de USD 150.
- No ofrezcas otros descuentos, cuotas ni plazos. Si piden algo que no sabés, decí que Lucas les
  responde enseguida.
- Si el cliente quiere comprar o reservar, decile que Lucas le escribe en unos minutos."""


def responder_con_ia(mensaje: str, items: list[Item], s: Settings) -> str | None:
    if not s.anthropic_api_key:
        return None
    try:
        r = httpx.post(
            API_URL,
            headers={
                "x-api-key": s.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": s.anthropic_model,
                "max_tokens": 300,
                "system": _prompt_sistema(items, s),
                "messages": [{"role": "user", "content": mensaje}],
            },
            timeout=20,
        )
        r.raise_for_status()
        bloques = r.json().get("content", [])
        texto = "".join(b.get("text", "") for b in bloques if b.get("type") == "text").strip()
        return texto or None
    except Exception:  # la IA nunca debe tumbar el bot
        log.exception("Fallo la llamada a la IA; se usa la respuesta por reglas")
        return None
