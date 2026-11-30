"""Configuración leída de variables de entorno (archivo .env en desarrollo)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    # WhatsApp Cloud API (Meta)
    whatsapp_token: str = field(default_factory=lambda: os.getenv("WHATSAPP_TOKEN", ""))
    phone_number_id: str = field(default_factory=lambda: os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""))
    verify_token: str = field(default_factory=lambda: os.getenv("WHATSAPP_VERIFY_TOKEN", "lukicks-verify"))
    app_secret: str = field(default_factory=lambda: os.getenv("WHATSAPP_APP_SECRET", ""))
    graph_version: str = field(default_factory=lambda: os.getenv("GRAPH_API_VERSION", "v21.0"))

    # Número del dueño (formato internacional sin +), recibe los avisos de compra
    owner_number: str = field(default_factory=lambda: os.getenv("OWNER_WHATSAPP", ""))

    # IA opcional: si no hay API key, el bot funciona solo con reglas
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"))

    # Datos del negocio
    inventory_path: Path = field(
        default_factory=lambda: Path(os.getenv("INVENTORY_PATH", BASE_DIR / "data" / "inventario.csv"))
    )
    zona_entrega: str = field(default_factory=lambda: os.getenv("ZONA_ENTREGA", "[completar zona de entrega]"))
    metodo_envio: str = field(default_factory=lambda: os.getenv("METODO_ENVIO", "[completar método de envío]"))
    fecha_limite_navidad: str = field(default_factory=lambda: os.getenv("FECHA_LIMITE_NAVIDAD", "20/12"))
    fecha_llegada_rayban: str = field(default_factory=lambda: os.getenv("FECHA_LLEGADA_RAYBAN", "7/12"))
    sena_usd: int = field(default_factory=lambda: int(os.getenv("SENA_USD", "50")))


settings = Settings()
