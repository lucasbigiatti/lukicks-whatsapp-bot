# Bot de WhatsApp para Lukicks

Asistente de WhatsApp para una tienda de ropa y accesorios importados. Responde stock, talles y precios
a partir de una planilla, contesta preguntas frecuentes (pagos, envíos, autenticidad, promos) y, cuando
un cliente quiere comprar, **le avisa al dueño por WhatsApp con el producto que estaba consultando**.

Construido con Python + FastAPI sobre la **API oficial de WhatsApp Cloud (Meta)**.

## Ejemplo de conversación

```
Cliente: que remeras tenes en L?
Bot:     Esto es lo que tengo:
         • Corteiz Tee · talle L · USD 95
         • Corteiz OG Artillery White Tee · talle L · USD 115
         • Essentials Dark Oatmeal Tee · talle L · USD 90
         ...
Cliente: cuanto salen las rayban?
Bot:     • Ray-Ban Meta Gen 2 Wayfarer Clear · USD 490 (preventa)
         Llegan alrededor del 7/12; podés reservarlas con una seña de USD 50...
Cliente: las quiero reservar
Bot:     ¡Genial! Ya le aviso a Lucas para que te escriba en unos minutos...
Dueño:   🔔 Cliente +54911... Quiere comprar/reservar: Ray-Ban Meta Gen 2 (USD 490)
```

## Cómo funciona

```
WhatsApp ──► Meta ──► POST /webhook ──► valida firma HMAC ──► descarta duplicados
                                                    │
                                                    ▼
                               bot.responder(mensaje, contexto del cliente)
                                 1. ¿Quiere comprar o hablar con alguien? → deriva al dueño
                                 2. ¿Menciona marca / prenda / talle?     → busca en inventario.csv
                                 3. ¿Pregunta frecuente?                  → respuesta fija
                                 4. Nada de lo anterior                   → IA (opcional) o menú
                                                    │
                                                    ▼
                                   Graph API: envía la respuesta
```

Decisiones de diseño:

- **Reglas primero, IA después.** Las consultas de stock y precio se responden con reglas: son instantáneas,
  gratis y nunca inventan un precio. La IA (Claude) solo entra para mensajes que no encajan, y recibe el
  inventario con instrucciones estrictas de no inventar productos ni descuentos. Sin API key, el bot igual funciona.
- **El inventario es un CSV** (`data/inventario.csv`) que se relee en cada mensaje: cambiás un precio o
  marcás algo como `vendido` y el bot lo toma al instante, sin reiniciar. No incluye costos.
- **Webhook robusto:** valida la firma `X-Hub-Signature-256` con el App Secret, responde 200 de inmediato y
  procesa en segundo plano, e ignora reintentos de Meta con el mismo ID de mensaje.
- **Contexto por cliente:** recuerda los últimos productos que consultó cada cliente, así "lo quiero"
  llega al dueño con el producto correcto.

## Probarlo en tu compu (sin WhatsApp)

```bash
pip install -r requirements.txt
python simular_chat.py          # chat por consola
pytest -q                       # 18 tests
uvicorn app.main:app --reload   # servidor; probá POST /simular {"texto": "hola"}
```

## Conectarlo a WhatsApp

1. **Crear la app en Meta:** en [developers.facebook.com](https://developers.facebook.com) creá una app de tipo
   *Business* y agregale el producto **WhatsApp**. Meta te da un número de prueba y un token temporal.
2. **Configurar `.env`:** copiá `.env.example` como `.env` y completá `WHATSAPP_TOKEN`,
   `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET` y `OWNER_WHATSAPP`.
3. **Exponer el servidor con HTTPS:** Meta necesita una URL pública. Para probar, usá
   [ngrok](https://ngrok.com) (`ngrok http 8000`); para producción, un VPS o un servicio como Render o Railway.
4. **Registrar el webhook:** en *WhatsApp > Configuration*, poné `https://TU-URL/webhook` como Callback URL y
   el mismo `WHATSAPP_VERIFY_TOKEN` de tu `.env`. Suscribite al campo **messages**.
5. **Probar:** agregá tu celular como número de prueba en Meta y mandale un mensaje al número de la app.
6. **Pasar a producción:** registrá tu número real en WhatsApp Business y generá un token permanente con un
   *System User* (el token temporal vence en unas horas).

## Estructura

```
app/
  main.py        servidor FastAPI: webhook, verificación, /simular
  bot.py         lógica de conversación
  inventory.py   carga y búsqueda en el inventario
  llm.py         respuestas con IA (opcional)
  whatsapp.py    firma HMAC, parseo de mensajes y envío por Graph API
  config.py      variables de entorno
data/inventario.csv
tests/test_bot.py
simular_chat.py
```

## Adaptarlo a otro negocio

Cambiá `data/inventario.csv`, las listas de palabras clave de `app/bot.py` y los textos de pagos y envíos en
`.env`. La misma base sirve para una hamburguesería, una tienda online o un consultorio.
