"""Carga y búsqueda del inventario. Se relee el CSV en cada consulta para que
los cambios de stock o precio se reflejen sin reiniciar el bot."""
import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Item:
    id: int
    marca: str
    producto: str
    talle: str
    precio_usd: int
    estado: str  # disponible | preventa | vendido

    @property
    def nombre(self) -> str:
        return f"{self.marca} {self.producto}"

    def linea(self) -> str:
        talle = "" if self.talle == "OS" else f" · talle {self.talle}"
        extra = " (preventa)" if self.estado == "preventa" else ""
        return f"• {self.nombre}{talle} · USD {self.precio_usd}{extra}"


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con guiones como espacios."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9 ]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


# Palabras que el cliente puede usar para cada marca
ALIAS_MARCAS = {
    "Corteiz": ["corteiz", "crtz", "cortez"],
    "Essentials": ["essentials", "essential", "fear of god", "fog"],
    "Off-White": ["off white", "offwhite", "out of office", "ooo"],
    "Supreme": ["supreme"],
    "BAPE": ["bape", "a bathing ape"],
    "Mixed Emotions": ["mixed emotions"],
    "Ray-Ban": ["ray ban", "rayban", "meta", "lentes", "anteojos", "gafas"],
}

# Palabras que identifican tipos de prenda
ALIAS_TIPOS = {
    "tee": ["remera", "remeras", "tee", "tees", "camiseta", "t shirt"],
    "hoodie": ["buzo", "buzos", "hoodie", "canguro"],
    "short": ["short", "shorts", "bermuda"],
    "pants": ["jogging", "pantalon", "sweatpants"],
    "zapatilla": ["zapatilla", "zapatillas", "sneaker", "sneakers", "out of office"],
    "accesorio": ["gorro", "beanie", "bolso", "tote", "bag"],
}

PALABRAS_TIPO_EN_PRODUCTO = {
    "tee": ["tee"],
    "hoodie": ["hoodie"],
    "short": ["short"],
    "pants": ["sweatpants"],
    "zapatilla": ["out of office"],
    "accesorio": ["beanie", "tote"],
}

TALLES = ["xxl", "xl", "l", "m", "s", "44", "11"]


def cargar(path: Path) -> list[Item]:
    with open(path, newline="", encoding="utf-8") as f:
        return [
            Item(
                id=int(r["id"]),
                marca=r["marca"],
                producto=r["producto"],
                talle=r["talle"],
                precio_usd=int(r["precio_usd"]),
                estado=r["estado"].strip().lower(),
            )
            for r in csv.DictReader(f)
        ]


def detectar_marcas(texto: str) -> set[str]:
    t = f" {normalizar(texto)} "
    return {marca for marca, alias in ALIAS_MARCAS.items() if any(f" {a} " in t for a in alias)}


def detectar_tipos(texto: str) -> set[str]:
    t = f" {normalizar(texto)} "
    return {tipo for tipo, alias in ALIAS_TIPOS.items() if any(f" {a} " in t for a in alias)}


def detectar_talle(texto: str) -> str | None:
    t = normalizar(texto)
    palabras = t.replace(",", " ").replace(".", " ").replace("?", " ").split()
    for i, p in enumerate(palabras):
        # "talle L", "en L", "un M", "talla XL"
        if p in ("talle", "talla", "en", "un", "una") and i + 1 < len(palabras) and palabras[i + 1] in TALLES:
            return palabras[i + 1]
    # talle suelto ("tenes en XL?"): solo los inequívocos
    for p in palabras:
        if p in ("xl", "xxl", "44"):
            return p
    return None


def coincide_talle(item: Item, talle: str) -> bool:
    t = normalizar(item.talle)
    if talle in ("44", "11"):
        return "44" in t
    return t == talle


def buscar(items: list[Item], texto: str) -> list[Item]:
    """Filtra por marca, tipo de prenda y talle mencionados. Solo devuelve
    productos no vendidos. Si no se menciona nada, devuelve lista vacía."""
    marcas = detectar_marcas(texto)
    tipos = detectar_tipos(texto)
    talle = detectar_talle(texto)
    if not (marcas or tipos or talle):
        return []
    resultado = []
    for it in items:
        if it.estado == "vendido":
            continue
        if marcas and it.marca not in marcas:
            continue
        if tipos:
            prod = normalizar(it.producto)
            if not any(any(p in prod for p in PALABRAS_TIPO_EN_PRODUCTO[tp]) for tp in tipos):
                continue
        if talle and not coincide_talle(it, talle):
            continue
        resultado.append(it)
    return resultado
