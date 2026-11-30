"""Construcción y envío del email."""
from __future__ import annotations

import html
import re
import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import quote

from .diff import Cambios
from .scraper import DISPONIBLE

STYLE = """
body{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#1f2937;max-width:720px}
h2{margin:24px 0 8px;font-size:17px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border:1px solid #e5e7eb;padding:6px 8px;text-align:left}
th{background:#f3f4f6}
.bad{background:#fef2f2;border-left:4px solid #dc2626;padding:8px 12px}
.good{background:#f0fdf4;border-left:4px solid #16a34a;padding:8px 12px}
.info{background:#eff6ff;border-left:4px solid #2563eb;padding:8px 12px}
.muted{color:#6b7280;font-size:12px}
"""


def _e(s) -> str:
    return html.escape(str(s or ""))


def _url(u: str | None) -> str | None:
    return quote(u, safe=":/?=&%") if u else None


def _m2(p: dict) -> float:
    """"66.41m2" -> 66.41 (0 si no se puede leer)."""
    m = re.search(r"\d+(?:[.,]\d+)?", p.get("superficie") or "")
    return float(m.group().replace(",", ".")) if m else 0.0


def por_superficie(pisos: list[dict]) -> list[dict]:
    """Orden descendente por superficie; a igual m², por número de Ordre."""
    return sorted(pisos, key=lambda p: (-_m2(p), p["ordre"]))


def _tabla(pisos: list[dict]) -> str:
    filas = []
    for p in por_superficie(pisos):
        plano = f'<a href="{_e(_url(p.get("plano_url")))}">PDF</a>' if p.get("plano_url") else "—"
        filas.append(
            f"<tr><td>{_e(p['ordre'])}</td><td>{_e(p['escala'])}</td><td>{_e(p['planta'])}</td>"
            f"<td>{_e(p['porta'])}</td><td>{_e(p['dormitoris'])}</td>"
            f"<td>{_e(p['superficie'])}</td><td>{plano}</td></tr>"
        )
    return (
        "<table><tr><th>Ordre</th><th>Escala</th><th>Planta</th><th>Porta</th>"
        "<th>Dorm.</th><th>Superfície</th><th>Plànol</th></tr>" + "".join(filas) + "</table>"
    )


def _lista(pisos: list[dict]) -> str:
    return "<ul>" + "".join(
        f"<li><b>#{_e(p['ordre'])}</b> — Esc. {_e(p['escala'])} · {_e(p['planta'])} {_e(p['porta'])}"
        f" · {_e(p['dormitoris'])} dorm. · {_e(p['superficie'])}</li>"
        for p in por_superficie(pisos)
    ) + "</ul>"


def construir_asunto(c: Cambios, n_disp: int) -> str:
    base = "FemCiutat Prat"
    if c.primera_ejecucion:
        return f"🏠 {base} · Estado inicial · {n_disp} disponibles"
    partes = []
    n_adj = len(c.adjudicados_hoy) + len(c.desaparecidos)
    if n_adj:
        partes.append(f"🔴 {n_adj} adjudicado{'s' if n_adj > 1 else ''}")
    if c.liberados:
        partes.append(f"🟢 {len(c.liberados)} liberado{'s' if len(c.liberados) > 1 else ''}")
    if c.nuevos or c.otros_cambios or c.docs_nuevos or c.docs_eliminados:
        partes.append("ℹ️ otros cambios")
    if not partes:
        partes.append("Sin cambios")
    return f"🏠 {base} · {' · '.join(partes)} · {n_disp} disponibles"


def construir_html(c: Cambios, pisos_hoy: list[dict], url: str, fecha: str) -> str:
    disp = [p for p in pisos_hoy if p["estado"] == DISPONIBLE]
    total = len(pisos_hoy)
    out = [f"<html><head><style>{STYLE}</style></head><body>"]
    out.append(f"<p class='muted'>Comprobación del {_e(fecha)} · <a href='{_e(url)}'>ver página</a></p>")

    if c.primera_ejecucion:
        out.append("<div class='info'>Primera ejecución: se guarda el estado base. "
                   "A partir de mañana verás los cambios.</div>")
    elif not c.hay_cambios:
        out.append("<div class='info'>Sin cambios respecto a ayer.</div>")

    if c.adjudicados_hoy or c.desaparecidos:
        out.append("<h2>🔴 Adjudicados desde ayer</h2><div class='bad'>")
        out.append(_lista(c.adjudicados_hoy + c.desaparecidos))
        if c.desaparecidos:
            out.append("<p class='muted'>Algunos ya no aparecen en la tabla; se tratan como adjudicados.</p>")
        out.append("</div>")

    if c.liberados:
        out.append("<h2>🟢 Vuelven a estar disponibles</h2><div class='good'>")
        out.append(_lista(c.liberados) + "</div>")

    if c.nuevos:
        out.append("<h2>ℹ️ Pisos nuevos en el listado</h2>" + _lista(c.nuevos))

    if c.otros_cambios:
        out.append("<h2>ℹ️ Otros cambios de estado</h2><ul>")
        for a, b in c.otros_cambios:
            out.append(f"<li>#{_e(b['ordre'])}: {_e(a['estado_raw'])} → {_e(b['estado_raw'])}</li>")
        out.append("</ul>")

    if c.docs_nuevos or c.docs_eliminados:
        out.append("<h2>📄 Cambios en la documentación</h2><ul>")
        for d in c.docs_nuevos:
            out.append(f"<li>Nuevo: <a href='{_e(_url(d['url']))}'>{_e(d['titulo'])}</a></li>")
        for d in c.docs_eliminados:
            out.append(f"<li>Retirado: {_e(d['titulo'])}</li>")
        out.append("</ul>")

    out.append(f"<h2>Disponibles hoy ({len(disp)} de {total})</h2>")
    out.append(_tabla(disp) if disp else "<p>No queda ningún piso disponible.</p>")
    out.append("</body></html>")
    return "".join(out)


def construir_texto(c: Cambios, pisos_hoy: list[dict]) -> str:
    disp = [p for p in pisos_hoy if p["estado"] == DISPONIBLE]
    lineas = []
    for titulo, lst in (("ADJUDICADOS DESDE AYER", c.adjudicados_hoy + c.desaparecidos),
                        ("VUELVEN A ESTAR DISPONIBLES", c.liberados)):
        if lst:
            lineas.append(titulo + ":")
            lineas += [f"  #{p['ordre']} Esc.{p['escala']} {p['planta']} {p['porta']} "
                       f"{p['dormitoris']}d {p['superficie']}" for p in por_superficie(lst)]
    lineas.append(f"DISPONIBLES HOY ({len(disp)}):")
    lineas += [f"  #{p['ordre']} Esc.{p['escala']} {p['planta']} {p['porta']} "
               f"{p['dormitoris']}d {p['superficie']}" for p in por_superficie(disp)]
    return "\n".join(lineas)


def enviar_email(asunto: str, html_body: str, texto: str) -> None:
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    destinatarios = [d.strip() for d in os.environ["MAIL_TO"].split(",") if d.strip()]

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = os.environ.get("MAIL_FROM", user)
    msg["To"] = ", ".join(destinatarios)
    msg.set_content(texto)
    msg.add_alternative(html_body, subtype="html")

    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) as s:
            s.login(user, password)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(user, password)
            s.send_message(msg)
