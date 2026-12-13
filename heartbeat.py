"""Copia este archivo dentro del proyecto que quieras vigilar (sin dependencia
nueva, sin paquete pip) y llama a beat() tras cada ciclo real de trabajo —
no en un bucle "estoy vivo" aparte. Lo que importa no es que el proceso esté
arriba, sino que la última vez que intentó hacer su trabajo, lo consiguió.

Nacido del cierre de ai-trading-lab (dic/2026): ibgateway lleva caído casi
3 meses, el health check lo reportaba cada 30 min, pero esa señal nunca se
tradujo en una alerta real a nadie. Esto existe para que esa historia no se
repita en otro servicio.
"""
import json
import time
from pathlib import Path

STATE_DIR = Path.home() / ".local/state/svc-watchdog"


def beat(service: str, ok: bool, detail: str = "", state_dir: Path = STATE_DIR) -> None:
    """Registra el resultado real del último ciclo de `service`.

    ok=True  -> el ciclo hizo lo que tenía que hacer (p. ej. "conectó al IMAP
                y procesó N correos", no solo "el proceso no ha crasheado").
    ok=False -> el ciclo falló de una forma que alguien debería saber.
    """
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / f"{service}.json"

    fails = 0
    if path.exists():
        try:
            prev = json.loads(path.read_text())
            fails = prev.get("consecutive_fails", 0)
        except (json.JSONDecodeError, OSError):
            pass

    fails = 0 if ok else fails + 1
    path.write_text(json.dumps({
        "service": service,
        "ts": time.time(),
        "ok": ok,
        "detail": detail,
        "consecutive_fails": fails,
    }))
