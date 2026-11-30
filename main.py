"""Orquestador: descarga → parseo → validación → diff → email → guardar estado.

Variables de entorno:
  TARGET_URL         URL de la promoción (por defecto, la del Prat)
  SMTP_USER/SMTP_PASS/MAIL_TO  credenciales y destinatarios (MAIL_TO separado por comas)
  SMTP_HOST/SMTP_PORT          por defecto smtp.gmail.com:465
  ONLY_ON_CHANGES=1  solo envía correo si hay cambios (por defecto envía siempre)
  DRY_RUN=1          no envía correo; guarda el informe en out/report.html
  HTML_FILE=ruta     usa un HTML local en vez de descargar (para pruebas)
  MIN_PISOS          mínimo de filas esperadas (por defecto 40) para dar el scrape por bueno
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from watcher.diff import comparar
from watcher.notifier import (construir_asunto, construir_html, construir_texto,
                              enviar_email)
from watcher.scraper import (DEFAULT_URL, DISPONIBLE, OTRO, ScrapeError, fetch_html,
                             parse_documentos, parse_pisos)

ROOT = Path(__file__).parent
STATE = ROOT / "state" / "latest.json"
HISTORY = ROOT / "state" / "history"
OUT = ROOT / "out"


def _flag(name: str) -> bool:
    return os.environ.get(name, "").lower() in ("1", "true", "yes")


def entregar(asunto: str, html_body: str, texto: str) -> None:
    faltan = [v for v in ("SMTP_USER", "SMTP_PASS", "MAIL_TO") if not os.environ.get(v)]
    if not _flag("DRY_RUN") and faltan:
        if _flag("GITHUB_ACTIONS"):
            # En CI nunca degradar en silencio: sin credenciales, la ejecución debe salir en rojo
            raise RuntimeError(f"Faltan secrets en GitHub: {', '.join(faltan)}")
        print(f"Aviso: faltan {', '.join(faltan)}; se ejecuta en modo DRY_RUN.")
    if _flag("DRY_RUN") or faltan:
        OUT.mkdir(exist_ok=True)
        (OUT / "report.html").write_text(html_body, encoding="utf-8")
        print(f"[DRY_RUN] {asunto}\n{texto}\n→ out/report.html")
    else:
        enviar_email(asunto, html_body, texto)
        print(f"Email enviado: {asunto}")


def run() -> None:
    url = os.environ.get("TARGET_URL", DEFAULT_URL)
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    fecha = ahora.strftime("%d/%m/%Y %H:%M")

    html = (Path(os.environ["HTML_FILE"]).read_text(encoding="utf-8")
            if os.environ.get("HTML_FILE") else fetch_html(url))

    pisos = parse_pisos(html)
    docs = parse_documentos(html)

    # --- Validación: si algo huele raro, NO tocamos el estado ---
    min_pisos = int(os.environ.get("MIN_PISOS", "40"))
    if len(pisos) < min_pisos:
        raise ScrapeError(f"Solo se han leído {len(pisos)} pisos (mínimo esperado {min_pisos}).")
    raros = [p for p in pisos if p.estado == OTRO]
    if raros:
        raise ScrapeError("Estados no reconocidos: " +
                          ", ".join(f"#{p.ordre}='{p.estado_raw}'" for p in raros))

    hoy = {
        "fecha": ahora.isoformat(timespec="seconds"),
        "url": url,
        "pisos": [p.to_dict() for p in pisos],
        "documentos": [d.__dict__ for d in docs],
    }
    prev = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else None
    cambios = comparar(prev, hoy)

    n_disp = sum(1 for p in hoy["pisos"] if p["estado"] == DISPONIBLE)
    asunto = construir_asunto(cambios, n_disp)

    if cambios.primera_ejecucion or cambios.hay_cambios or not _flag("ONLY_ON_CHANGES"):
        entregar(asunto, construir_html(cambios, hoy["pisos"], url, fecha),
                 construir_texto(cambios, hoy["pisos"]))
    else:
        print(f"Sin cambios, no se envía correo ({n_disp} disponibles).")

    # Guardar estado solo tras enviar correctamente
    STATE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(hoy, ensure_ascii=False, indent=2)
    STATE.write_text(payload, encoding="utf-8")
    (HISTORY / f"{ahora:%Y-%m-%d}.json").write_text(payload, encoding="utf-8")


def main() -> int:
    try:
        run()
        return 0
    except Exception as exc:  # noqa: BLE001
        detalle = traceback.format_exc()
        print(detalle, file=sys.stderr)
        try:
            entregar("⚠️ FemCiutat watcher: fallo en la comprobación",
                     f"<p>La comprobación diaria ha fallado. El estado NO se ha modificado.</p>"
                     f"<pre>{detalle}</pre>",
                     f"La comprobación diaria ha fallado: {exc}")
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
