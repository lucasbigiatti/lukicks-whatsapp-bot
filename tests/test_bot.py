import hashlib
import hmac
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import main, whatsapp
from app.bot import responder
from app.config import settings

S = replace(settings, anthropic_api_key="", app_secret="", owner_number="5491100000000")


# ---------- lógica del bot ----------

def test_saludo_muestra_menu():
    r = responder("Hola!", S)
    assert "Lukicks" in r.texto and not r.derivar


def test_busqueda_por_marca_y_talle():
    r = responder("Tenés remeras Corteiz talle XL?", S)
    assert "Island Black Tee" in r.texto
    assert "Kingdom Black Tee" in r.texto
    assert "talle L " not in r.texto  # no mezcla talles


def test_talle_con_en():
    r = responder("que remeras tenes en L?", S)
    assert "Dark Oatmeal Tee" in r.texto
    assert "XL" not in r.texto


def test_consulta_con_hola_quiero_no_es_compra():
    # "hola quiero" contiene el texto "la quiero": no debe tomarse como compra
    r = responder("hola quiero ver el stock de remeras que tienen en talle L", S)
    assert not r.derivar
    assert "Dark Oatmeal Tee" in r.texto


def test_compra_usa_contexto_de_la_consulta_anterior():
    ctx: dict = {}
    responder("cuanto salen las rayban?", S, ctx)
    r = responder("las quiero reservar", S, ctx)
    assert r.derivar and "Ray-Ban" in r.resumen_derivacion and "USD 490" in r.resumen_derivacion


def test_catalogo_singular():
    assert "1 producto," in responder("ver catalogo", S).texto


def test_rayban_preventa_y_precio():
    r = responder("precio de las ray-ban meta", S)
    assert "USD 490" in r.texto and "preventa" in r.texto.lower()
    assert "seña" in r.texto


def test_zapatillas_talle_44():
    r = responder("las out of office en 44?", S)
    assert r.texto.count("Out of Office") == 2


def test_sin_stock():
    r = responder("tenés Supreme talle XL?", S)
    assert "No tengo stock" in r.texto


def test_intencion_de_compra_deriva():
    r = responder("quiero reservar las rayban", S)
    assert r.derivar and "Ray-Ban" in r.resumen_derivacion


def test_pedir_humano_deriva():
    assert responder("puedo hablar con una persona?", S).derivar


def test_faq_pago_envio_original_pack():
    assert "USDT" in responder("cómo es el pago?", S).texto
    assert "20/12" in responder("hacen envíos?", S).texto
    assert "factura" in responder("son originales?", S).texto
    assert "USD 15" in responder("tienen alguna promo de navidad?", S).texto


def test_catalogo_no_muestra_costos():
    r = responder("ver catálogo", S)
    assert "Corteiz" in r.texto and "Ray-Ban" in r.texto
    assert "43.9" not in r.texto  # el costo nunca aparece


def test_mensaje_desconocido_sin_ia_devuelve_menu():
    r = responder("asdfgh qwerty", S)
    assert "No estoy seguro" in r.texto


# ---------- webhook ----------

@pytest.fixture
def client(monkeypatch):
    enviados = []
    monkeypatch.setattr(whatsapp, "enviar_texto", lambda d, t, s: enviados.append((d, t)) or True)
    monkeypatch.setattr(main, "settings", S)
    main._procesados.clear()
    main._contextos.clear()
    c = TestClient(main.app)
    c.enviados = enviados
    return c


def _payload(texto, msg_id="wamid.1", de="5491122223333"):
    return {"entry": [{"changes": [{"value": {"messages": [
        {"id": msg_id, "from": de, "type": "text", "text": {"body": texto}}
    ]}}]}]}


def test_verificacion_webhook(client):
    ok = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": S.verify_token,
                                        "hub.challenge": "123"})
    assert ok.status_code == 200 and ok.text == "123"
    mal = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"})
    assert mal.status_code == 403


def test_webhook_responde_y_avisa_al_duenio(client):
    r = client.post("/webhook", json=_payload("quiero comprar la BAPE tee"))
    assert r.status_code == 200
    destinos = [d for d, _ in client.enviados]
    assert destinos == ["5491122223333", S.owner_number]
    assert "BAPE" in client.enviados[1][1]


def test_webhook_no_responde_dos_veces_el_mismo_mensaje(client):
    client.post("/webhook", json=_payload("hola", msg_id="wamid.X"))
    client.post("/webhook", json=_payload("hola", msg_id="wamid.X"))
    assert len(client.enviados) == 1


def test_firma_hmac():
    cuerpo = json.dumps(_payload("hola")).encode()
    firma = "sha256=" + hmac.new(b"secreto", cuerpo, hashlib.sha256).hexdigest()
    assert whatsapp.firma_valida(cuerpo, firma, "secreto")
    assert not whatsapp.firma_valida(cuerpo, "sha256=falsa", "secreto")
    assert not whatsapp.firma_valida(cuerpo, None, "secreto")


def test_simular(client):
    r = client.post("/simular", json={"texto": "essentials en M"}).json()
    assert "Jet Black" in r["respuesta"]
