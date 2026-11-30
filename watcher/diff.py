"""Comparación entre el snapshot de ayer y el de hoy."""
from __future__ import annotations

from dataclasses import dataclass, field

from .scraper import ADJUDICADO, DISPONIBLE


@dataclass
class Cambios:
    primera_ejecucion: bool = False
    adjudicados_hoy: list[dict] = field(default_factory=list)   # disponible -> adjudicado
    desaparecidos: list[dict] = field(default_factory=list)     # disponible -> ya no sale
    liberados: list[dict] = field(default_factory=list)         # adjudicado -> disponible (renuncias)
    otros_cambios: list[tuple[dict, dict]] = field(default_factory=list)
    nuevos: list[dict] = field(default_factory=list)
    docs_nuevos: list[dict] = field(default_factory=list)
    docs_eliminados: list[dict] = field(default_factory=list)

    @property
    def hay_cambios(self) -> bool:
        return any([
            self.adjudicados_hoy, self.desaparecidos, self.liberados,
            self.otros_cambios, self.nuevos, self.docs_nuevos, self.docs_eliminados,
        ])


def comparar(prev: dict | None, hoy: dict) -> Cambios:
    """prev/hoy: {"pisos": [dict], "documentos": [dict]}"""
    if prev is None:
        return Cambios(primera_ejecucion=True)

    c = Cambios()
    antes = {p["ordre"]: p for p in prev.get("pisos", [])}
    ahora = {p["ordre"]: p for p in hoy.get("pisos", [])}

    for ordre, p_antes in antes.items():
        p_ahora = ahora.get(ordre)
        if p_ahora is None:
            if p_antes["estado"] == DISPONIBLE:
                c.desaparecidos.append(p_antes)
            continue
        if p_antes["estado"] == p_ahora["estado"]:
            continue
        if p_antes["estado"] == DISPONIBLE and p_ahora["estado"] == ADJUDICADO:
            c.adjudicados_hoy.append(p_ahora)
        elif p_antes["estado"] == ADJUDICADO and p_ahora["estado"] == DISPONIBLE:
            c.liberados.append(p_ahora)
        else:
            c.otros_cambios.append((p_antes, p_ahora))

    c.nuevos = [p for o, p in ahora.items() if o not in antes]

    docs_antes = {d["url"]: d for d in prev.get("documentos", [])}
    docs_ahora = {d["url"]: d for d in hoy.get("documentos", [])}
    c.docs_nuevos = [d for u, d in docs_ahora.items() if u not in docs_antes]
    c.docs_eliminados = [d for u, d in docs_antes.items() if u not in docs_ahora]
    return c
