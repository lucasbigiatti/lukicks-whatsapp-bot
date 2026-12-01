"""Lógica de conversación del bot de Lukicks.

Primero intenta responder con reglas (rápido, gratis y predecible). Si el
mensaje no encaja en ninguna regla y hay API key de Anthropic, le pregunta
a la IA con el inventario como contexto. Las intenciones de compra siempre
se derivan a una persona."""
from dataclasses import dataclass

from . import inventory
from .config import Settings
from .llm import responder_con_ia


@dataclass
class Respuesta:
    texto: str
    derivar: bool = False          # avisar al dueño por WhatsApp
    resumen_derivacion: str = ""   # qué quiere el cliente


def _contiene(texto: str, palabras: list[str]) -> bool:
    t = f" {inventory.normalizar(texto)} "
    # Siempre con palabras completas: "hola quiero" no debe coincidir con "la quiero"
    return any(f" {p} " in t for p in palabras)


SALUDOS = ["hola", "buenas", "buen dia", "buenas tardes", "buenas noches", "hey", "holaa"]
COMPRA = ["comprar", "compro", "lo quiero", "la quiero", "los quiero", "las quiero", "reservar",
          "reservo", "reserva", "me lo llevo", "me la llevo", "senar", "seña", "sena"]
HUMANO = ["humano", "persona", "asesor", "hablar con alguien", "lucas"]
PAGO = ["pago", "pagar", "transferencia", "efectivo", "cripto", "usdt", "pesos", "dolares", "cuotas", "mercado pago"]
ENVIO = ["envio", "envios", "enviar", "entrega", "entregan", "retiro", "retirar", "domicilio", "llega", "llegan"]
ORIGINAL = ["original", "originales", "autentico", "autenticos", "replica", "trucho", "factura"]
PROMO = ["pack", "promo", "promocion", "descuento", "navidad", "regalo", "regalar"]
CATALOGO = ["catalogo", "stock", "que tenes", "que tienen", "que hay", "lista", "productos", "precios"]
GRACIAS = ["gracias", "genial", "perfecto", "dale", "buenisimo"]


def menu() -> str:
    return (
        "¡Hola! Soy el asistente de *Lukicks* 👟 Ropa y accesorios importados, 100% originales.\n\n"
        "Podés preguntarme, por ejemplo:\n"
        "• \"¿Qué remeras Corteiz tenés en L?\"\n"
        "• \"Precio de las Ray-Ban Meta\"\n"
        "• \"¿Cómo son los pagos y envíos?\"\n"
        "• \"Ver catálogo\"\n\n"
        "Si querés comprar o reservar algo, decime cuál y te contacto enseguida."
    )


def catalogo(items: list[inventory.Item]) -> str:
    por_marca: dict[str, list[inventory.Item]] = {}
    for it in items:
        if it.estado != "vendido":
            por_marca.setdefault(it.marca, []).append(it)
    partes = ["*Catálogo Lukicks* (precios en USD, también aceptamos pesos y cripto)\n"]
    for marca, lista in por_marca.items():
        precios = sorted(i.precio_usd for i in lista)
        rango = f"USD {precios[0]}" if precios[0] == precios[-1] else f"USD {precios[0]}–{precios[-1]}"
        cant = "1 producto" if len(lista) == 1 else f"{len(lista)} productos"
        partes.append(f"• *{marca}*: {cant}, {rango}")
    partes.append("\nDecime la marca o el talle que buscás y te paso el detalle.")
    return "\n".join(partes)


def listado(encontrados: list[inventory.Item], s: Settings) -> str:
    lineas = [it.linea() for it in encontrados[:12]]
    texto = "Esto es lo que tengo:\n" + "\n".join(lineas)
    if len(encontrados) > 12:
        texto += f"\n…y {len(encontrados) - 12} más. Decime talle o tipo de prenda para filtrar."
    if any(i.estado == "preventa" for i in encontrados):
        texto += (
            f"\n\nLas Ray-Ban Meta son selladas, originales y con factura de compra de EE.UU. "
            f"Llegan alrededor del {s.fecha_llegada_rayban}; podés reservarlas con una seña de USD {s.sena_usd}, "
            "que se devuelve si se demoran."
        )
    texto += "\n\n¿Te interesa alguno? Decime cuál y te lo reservo."
    return texto


def responder(mensaje: str, s: Settings, contexto: dict | None = None) -> Respuesta:
    """`contexto` es un dict por cliente que el servidor conserva entre mensajes
    (guarda los últimos productos mostrados para entender "lo quiero")."""
    contexto = contexto if contexto is not None else {}
    items = inventory.cargar(s.inventory_path)
    encontrados = inventory.buscar(items, mensaje)

    # 1. Intención de compra o pedido de humano: siempre se deriva
    if _contiene(mensaje, COMPRA) or _contiene(mensaje, HUMANO):
        if not encontrados and contexto.get("ultimos"):
            ids = contexto["ultimos"]
            encontrados = [i for i in items if i.id in ids]
        detalle = ", ".join(
            f"{i.nombre}{f' talle {i.talle}' if i.talle != 'OS' else ''} (USD {i.precio_usd})"
            for i in encontrados[:4]
        )
        if _contiene(mensaje, COMPRA):
            resumen = f"Quiere comprar/reservar: {detalle}" if detalle else "Quiere comprar (no dijo qué producto)"
        else:
            resumen = "Pide hablar con una persona" + (f". Venía consultando: {detalle}" if detalle else "")
        return Respuesta(
            texto="¡Genial! Ya le aviso a Lucas para que te escriba en unos minutos y coordinen pago y entrega. 🙌",
            derivar=True,
            resumen_derivacion=resumen,
        )

    # 2. Consultas de producto
    if encontrados:
        contexto["ultimos"] = [i.id for i in encontrados[:4]]
        return Respuesta(listado(encontrados, s))
    if inventory.detectar_marcas(mensaje) or inventory.detectar_talle(mensaje) or inventory.detectar_tipos(mensaje):
        return Respuesta(
            "No tengo stock de eso en este momento. 😕 ¿Querés que te pase el catálogo completo? "
            "Escribí \"catálogo\"."
        )

    # 3. Preguntas frecuentes
    if _contiene(mensaje, PAGO):
        return Respuesta(
            f"Aceptamos dólares en efectivo, transferencia en pesos al dólar del día o cripto (USDT). "
            f"Para reservar pedimos una seña de USD {s.sena_usd}."
        )
    if _contiene(mensaje, ENVIO):
        return Respuesta(
            f"Entregamos en {s.zona_entrega} y enviamos por {s.metodo_envio}. "
            f"Para recibir antes de Navidad, confirmá tu compra antes del {s.fecha_limite_navidad}."
        )
    if _contiene(mensaje, ORIGINAL):
        return Respuesta(
            "Todo es 100% original. Antes de que pagues te mostramos la factura de compra "
            "y fotos o video del producto real."
        )
    if _contiene(mensaje, PROMO):
        return Respuesta(
            "🎄 *Pack Navidad*: llevando 2 prendas tenés USD 15 de descuento. "
            "Con compras de más de USD 150 te regalamos una Tote Bag de Corteiz."
        )
    if _contiene(mensaje, CATALOGO):
        return Respuesta(catalogo(items))
    if _contiene(mensaje, GRACIAS):
        return Respuesta("¡De nada! Cualquier cosa, escribime. 🙌")
    if _contiene(mensaje, SALUDOS) and len(mensaje.split()) <= 4:
        return Respuesta(menu())

    # 4. Sin regla: IA (si está configurada) o menú
    texto_ia = responder_con_ia(mensaje, items, s)
    if texto_ia:
        return Respuesta(texto_ia)
    return Respuesta("No estoy seguro de haberte entendido. 🤔\n\n" + menu())
