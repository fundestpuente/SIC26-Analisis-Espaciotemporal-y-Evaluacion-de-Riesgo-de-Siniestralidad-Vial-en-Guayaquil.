"""Pruebas de las reglas de limpieza de los registros del INEC."""

import pandas as pd
import pytest

from viasegura.limpieza import asignarFranjaHoraria, repararMojibake, validarRegistros


@pytest.mark.parametrize(("original", "esperado"), [
    ("CANTÃ“N", "CANTÓN"),
    ("LOS RÍ OS", "LOS RÍOS"),
    ("SÁ BADO", "SÁBADO"),
    ("TSÃ CHILAS", "TSÁCHILAS"),
])
def probarReparacionMojibake(original, esperado):
    assert repararMojibake(original) == esperado


@pytest.mark.parametrize(("hora", "franja"), list(enumerate(
    ["Madrugada"] * 6 + ["Pico Mañana"] * 4 + ["Valle Día"] * 5
    + ["Pico Tarde"] * 4 + ["Noche Crítica"] * 5
)))
def probarCoberturaHoraria(hora, franja):
    assert asignarFranjaHoraria(hora) == franja


def probarConsistenciaVictimas():
    registros = pd.DataFrame({
        "numeroFallecidos": [1, 1, -1, 0],
        "numeroLesionados": [2, 2, 1, None],
        "totalVictimas": [3, 4, 0, 0],
    })
    validos, auditoria = validarRegistros(registros)
    assert validos["totalVictimas"].tolist() == [3]
    assert auditoria["registrosDescartados"] == 3
    assert auditoria["filasConVictimasNegativas"] == 1
    assert auditoria["totalFallecidos"] == 1
    assert auditoria["totalLesionados"] == 2
