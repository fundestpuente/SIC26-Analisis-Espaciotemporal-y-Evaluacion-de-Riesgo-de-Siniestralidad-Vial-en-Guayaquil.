"""Pruebas de la fórmula IGV y las estadísticas del cantón."""

import pandas as pd
import pytest

from viasegura.modelos import EvaluadorRiesgo, Siniestro, clasificarNivelRiesgo
from viasegura.motorIgv import aplicarMotorIgv, calcularIgvSinNormalizar


@pytest.mark.parametrize(("fallecidos", "esperado"), [(0, 7.0), (1, 17.0)])
def probarIgvCrudo(fallecidos, esperado):
    assert calcularIgvSinNormalizar(fallecidos, 1, "CHOQUES", "EXCESO VELOCIDAD") == esperado


def probarNormalizacionMinMax():
    registros = pd.DataFrame({
        "numeroFallecidos": [0, 1, 2],
        "numeroLesionados": [1, 1, 1],
        "clase": ["CHOQUES"] * 3,
        "causa": ["EXCESO VELOCIDAD"] * 3,
    })
    resultado = aplicarMotorIgv(registros)
    assert resultado["puntuacionIgv"].tolist() == [0.0, 50.0, 100.0]


@pytest.mark.parametrize(("igv", "nivel"), [
    (0, "Bajo"), (25, "Bajo"), (25.01, "Moderado"),
    (50, "Moderado"), (50.01, "Alto"), (75, "Alto"),
    (75.01, "Crítico"), (100, "Crítico"),
])
def probarLimitesSemaforo(igv, nivel):
    assert clasificarNivelRiesgo(igv) == nivel


def probarTasaPorDiezMil():
    siniestro = Siniestro(
        1, "0901", "GUAYAQUIL", "URBANA", 1, "SÁBADO", 8,
        "Pico Mañana", "CHOQUES", "EXCESO VELOCIDAD", 0, 2,
    )
    evaluador = EvaluadorRiesgo([siniestro], {"0901": 400, "0902": 1000})
    ranking = evaluador.generarRankingCantonal()
    assert [canton.tasaPorDiezMil for canton in ranking] == [25.0, 0.0]
