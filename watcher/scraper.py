"""Descarga y parseo de la página de la promoción FemCiutat."""
from __future__ import annotations

import re
import time
import unicodedata
from dataclasses import asdict, dataclass

import requests
from bs4 import BeautifulSoup

DEFAULT_URL = "https://femciutat.cat/promocions-actuals/prat-del-llobregt"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

DISPONIBLE = "disponible"
ADJUDICADO = "adjudicado"
OTRO = "otro"


@dataclass
class Piso:
    ordre: str        # clave estable (01..45)
    escala: str
    planta: str
    porta: str
    dormitoris: str
    superficie: str
    estado: str       # disponible / adjudicado / otro
    estado_raw: str   # texto original de la web
    plano_url: str | None

    @property
    def nombre(self) -> str:
        return f"Esc. {self.escala} · {self.planta} {self.porta}"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Documento:
    titulo: str
    url: str


class ScrapeError(Exception):
    pass


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text).strip().lower()


def normalizar_estado(raw: str, row_classes: list[str]) -> str:
    n = _norm(raw)
    # OJO: "no adjudicat" contiene "adjudicat" -> comprobar primero la negación
    if n.startswith("no adjudicat"):
        return DISPONIBLE
    if n.startswith("adjudicat"):
        return ADJUDICADO
    # Texto desconocido: usar la clase CSS de la fila como pista secundaria
    if "available" in row_classes:
        return DISPONIBLE
    return OTRO


def fetch_html(url: str = DEFAULT_URL, retries: int = 3, timeout: int = 30) -> str:
    last_exc: Exception | None = None
    for intento in range(1, retries + 1):
        try:
            r = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept-Language": "ca,es;q=0.8"},
                timeout=timeout,
            )
            r.raise_for_status()
            return r.text
        except requests.RequestException as exc:
            last_exc = exc
            if intento < retries:
                time.sleep(10 * intento)
    raise ScrapeError(f"No se pudo descargar {url}: {last_exc}")


def _cell(row, label: str) -> str:
    td = row.find("td", attrs={"data-label": label})
    return td.get_text(" ", strip=True) if td else ""


def parse_pisos(html: str) -> list[Piso]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one(".promotion-detail__table table")
    if table is None:
        raise ScrapeError("No se encontró la tabla de habitatges (¿ha cambiado la web?)")

    pisos: list[Piso] = []
    for row in table.select("tbody tr"):
        ordre = _cell(row, "Ordre")
        if not ordre:
            continue
        estado_raw = _cell(row, "Adjudicació")
        link = row.select_one('td[data-label="Plànol"] a[href]')
        pisos.append(
            Piso(
                ordre=ordre.zfill(2),
                escala=_cell(row, "Escala"),
                planta=_cell(row, "Planta"),
                porta=_cell(row, "Porta"),
                dormitoris=_cell(row, "Dormitoris"),
                superficie=_cell(row, "Superfície").replace(" ", ""),
                estado=normalizar_estado(estado_raw, row.get("class") or []),
                estado_raw=estado_raw,
                plano_url=link["href"] if link else None,
            )
        )
    return pisos


def parse_documentos(html: str) -> list[Documento]:
    soup = BeautifulSoup(html, "html.parser")
    return [
        Documento(titulo=a.get_text(" ", strip=True), url=a["href"])
        for a in soup.select(".promotion-detail__docs a[href]")
    ]
