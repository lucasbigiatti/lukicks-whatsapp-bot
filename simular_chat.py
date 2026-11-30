"""Chat por consola para probar el bot sin WhatsApp.

Uso:  python simular_chat.py
"""
from app.bot import responder
from app.config import settings

print("Chat de prueba de Lukicks (escribí 'salir' para terminar)\n")
contexto: dict = {}
while True:
    try:
        texto = input("Cliente: ").strip()
    except (EOFError, KeyboardInterrupt):
        break
    if texto.lower() in ("salir", "exit"):
        break
    r = responder(texto, settings, contexto)
    print(f"\nBot: {r.texto}\n")
    if r.derivar:
        print(f"   >> Aviso a Lucas: {r.resumen_derivacion}\n")
