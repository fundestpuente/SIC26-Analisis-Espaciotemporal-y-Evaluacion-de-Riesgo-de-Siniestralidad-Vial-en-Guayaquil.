"""Pruebas de búsqueda, ordenamiento y asignación preventiva."""

import pytest

from viasegura.busquedaOrdenamiento import (
    TablaHashEscenarios,
    buscarCantonBinaria,
    busquedaSecuencial,
    ordenarEscenariosQuickSort,
)
from viasegura.modelos import EscenarioCritico, EstadisticasCanton
from viasegura.optimizadorOperativos import (
    asignarOperativosProgramacionDinamica,
    asignarOperativosVoraz,
)


@pytest.fixture
def escenarios():
    return [
        EscenarioCritico(
            zona="URBANA", dia="SÁBADO", franja="Pico Tarde", clase="CHOQUES",
            causa="EXCESO VELOCIDAD", claveHash=clave, totalSiniestros=5,
            totalFallecidos=0, totalLesionados=2, igvPromedio=igv / 5,
            igvAcumulado=igv, nivelAlerta="Bajo", costoAgentes=costo,
        )
        for clave, igv, costo in [("A", 12, 2), ("B", 16, 3), ("C", 19, 4)]
    ]


def probarColisionesHash(escenarios):
    tabla = TablaHashEscenarios(tamano=1)
    tabla.insertarEscenarios(escenarios)
    assert tabla.buscar("A") == (escenarios[0], 1)
    assert tabla.buscar("C") == (escenarios[2], 3)
    assert tabla.buscar("D") == (None, 3)


@pytest.mark.parametrize("codigo", ["0901", "0907", "1701", "9999"])
def probarBinariaContraSecuencial(codigo):
    cantones = [
        EstadisticasCanton(codigoCanton, nombre, "", 1, 100, 100.0, 0, 1, 5.0)
        for codigoCanton, nombre in [("0901", "Guayaquil"), ("0907", "Durán"), ("1701", "Quito")]
    ]
    esperado, _ = busquedaSecuencial(cantones, "cantonCodigo", codigo)
    encontrado, _ = buscarCantonBinaria(cantones, codigo)
    assert encontrado == esperado


def probarOrdenQuickSort(escenarios):
    ordenados = ordenarEscenariosQuickSort(escenarios, clave="igvAcumulado", descendente=True)
    assert [escenario.igvAcumulado for escenario in ordenados] == [19, 16, 12]


@pytest.mark.parametrize("presupuesto", range(10))
def probarOptimizacionRespetaPresupuesto(escenarios, presupuesto):
    voraz = asignarOperativosVoraz(escenarios, presupuesto)
    dinamico = asignarOperativosProgramacionDinamica(escenarios, presupuesto)
    assert dinamico.igvMitigadoTotal >= voraz.igvMitigadoTotal
    assert dinamico.agentesUtilizados() <= presupuesto
    assert voraz.agentesUtilizados() <= presupuesto
    if presupuesto == 4:
        assert dinamico.igvMitigadoTotal == 19
        assert voraz.igvMitigadoTotal == 12
