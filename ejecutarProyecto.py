"""Orquestador principal del flujo completo de VíaSegura GYE.

Conecta de extremo a extremo los módulos del proyecto:
ingesta -> limpieza -> motorIgv -> EvaluadorRiesgo -> busquedaOrdenamiento
-> optimizadorOperativos -> analisisVisualizacion -> exportadorReportes.

Ejecución:
    python ejecutarProyecto.py
"""

import sys
import time
from pathlib import Path

# Permite ejecutar "python ejecutarProyecto.py" sin configurar PYTHONPATH manualmente
rutaRaizProyecto = Path(__file__).resolve().parent
sys.path.insert(0, str(rutaRaizProyecto / "src"))

from viasegura.analisisVisualizacion import generarTodasLasFiguras
from viasegura.busquedaOrdenamiento import (
    TablaHashEscenarios,
    buscarCantonBinaria,
    ejecutarComparativaBusquedas,
    obtenerTopN,
    ordenarEscenariosQuickSort, 
)
from viasegura.configuracion import (
    asegurarCarpetasSalida,
    codigoCantonGuayaquil,
    codigoCantonQuito,
    presupuestoAgentesDefecto,
    rutaSiniestrosLimpiosCsv,
    soporteMinimoDefecto,
)
from viasegura.exportadorReportes import exportarReportes
from viasegura.ingesta import cargarParqueCantonal, cargarSiniestrosSav
from viasegura.limpieza import prepararSiniestros
from viasegura.modelos import EvaluadorRiesgo
from viasegura.motorIgv import (
    aplicarMotorIgv,
    calcularTasaNacional,
    calcularTasasCantonales,
    convertirAEstadisticasCanton,
    convertirASiniestros,
    validarEtiquetasPesos,
)
from viasegura.optimizadorOperativos import (
    asignarOperativosProgramacionDinamica,
    asignarOperativosVoraz,
    compararOptimizadores,
)


def imprimirSeparador(titulo: str) -> None:
    """Imprime un encabezado legible para separar cada etapa en consola."""
    print(f"\n{'=' * 72}")
    print(f"  {titulo}")
    print(f"{'=' * 72}")


def ejecutarFlujoCompleto(
    soporteMinimo: int = soporteMinimoDefecto,
    presupuestoAgentes: int = presupuestoAgentesDefecto,
    cantidadTop: int = 15,
) -> dict:
    """Ejecuta todas las etapas del sistema y devuelve un resumen estructurado."""
    inicioGlobal = time.perf_counter()
    tiempos: dict[str, float] = {}
    asegurarCarpetasSalida()

    print("VíaSegura GYE: Decisiones preventivas para una movilidad más segura")
    print("Iniciando ejecución completa del sistema...")

    # 1. Ingesta de microdatos INEC (siniestros .sav + parque automotor cantonal)
    t0 = time.perf_counter()
    dfCrudo, catalogos = cargarSiniestrosSav()
    dfParque = cargarParqueCantonal()
    tiempos["ingesta"] = round(time.perf_counter() - t0, 3)
    print(
        f"[1/8] Ingesta completada ({tiempos['ingesta']:.2f}s): "
        f"{len(dfCrudo):,} siniestros crudos | {len(dfParque):,} cantones con parque vehicular."
    )

    # 2. Limpieza de mojibake, normalización, franjas y validación
    t0 = time.perf_counter()
    dfLimpio, auditoria = prepararSiniestros(dfCrudo, catalogos)
    dfLimpio.to_csv(rutaSiniestrosLimpiosCsv, index=False, encoding="utf-8-sig")
    tiempos["limpieza"] = round(time.perf_counter() - t0, 3)
    print(
        f"[2/8] Limpieza completada ({tiempos['limpieza']:.2f}s): "
        f"{auditoria['registrosValidos']:,} válidos, {auditoria['totalNulos']} nulos -> "
        f"guardado en {rutaSiniestrosLimpiosCsv.relative_to(rutaRaizProyecto)}"
    )

    # 3. Motor IGV y tasas cantonales por cada 10,000 vehículos
    t0 = time.perf_counter()
    validarEtiquetasPesos(dfLimpio)
    dfIgv = aplicarMotorIgv(dfLimpio)
    siniestros = convertirASiniestros(dfIgv)
    dfTasas = calcularTasasCantonales(dfIgv, dfParque)
    tasaNacional = calcularTasaNacional(dfIgv, dfParque)
    cantonesOrdenadosCodigo = convertirAEstadisticasCanton(dfTasas)
    tiempos["motorIgv"] = round(time.perf_counter() - t0, 3)
    print(
        f"[3/8] Motor IGV y tasas completado ({tiempos['motorIgv']:.2f}s): "
        f"{len(siniestros):,} objetos Siniestro | Tasa nacional = {tasaNacional:.2f} / 10k veh."
    )

    # 4. Modelado de Escenarios Críticos y Ranking Cantonal (EvaluadorRiesgo)
    t0 = time.perf_counter()
    parquePorCanton = dict(zip(dfParque["codigoCanton"], dfParque["totalVehiculos"]))
    infoCantones = {
        fila["codigoCanton"]: (fila["canton"], fila["provincia"])
        for fila in dfParque.to_dict("records")
    }
    evaluador = EvaluadorRiesgo(
        siniestros,
        parquePorCanton=parquePorCanton,
        infoCantones=infoCantones,
    )
    escenariosGuayaquil = evaluador.construirEscenarios(
        soporteMinimo=soporteMinimo,
        cantonCodigo=codigoCantonGuayaquil,
    )
    rankingCantonal = evaluador.generarRankingCantonal()
    tiempos["evaluadorRiesgo"] = round(time.perf_counter() - t0, 3)
    print(
        f"[4/8] EvaluadorRiesgo completado ({tiempos['evaluadorRiesgo']:.2f}s): "
        f"{len(escenariosGuayaquil):,} escenarios críticos en Guayaquil (soporte >= {soporteMinimo}) | "
        f"{len(rankingCantonal):,} cantones consolidados."
    )

    # 5. Estructuras de datos, búsqueda y ordenamiento (QuickSort, Hash O(1), Binaria O(log N))
    t0 = time.perf_counter()
    escenariosOrdenados = ordenarEscenariosQuickSort(
        escenariosGuayaquil, clave="igvAcumulado", descendente=True
    )
    topEscenarios = obtenerTopN(
        escenariosGuayaquil, n=cantidadTop, clave="igvAcumulado", descendente=True
    )

    tablaHash = TablaHashEscenarios()
    tablaHash.insertarEscenarios(escenariosGuayaquil)
    escenarioTop1, comparacionesHashTop1 = (
        tablaHash.buscar(topEscenarios[0].claveHash) if topEscenarios else (None, 0)
    )

    cantonGuayaquil, comparacionesBinariaGye = buscarCantonBinaria(
        cantonesOrdenadosCodigo, codigoCantonGuayaquil
    )
    cantonQuito, _ = buscarCantonBinaria(cantonesOrdenadosCodigo, codigoCantonQuito)
    comparativaBusquedas = ejecutarComparativaBusquedas(escenariosGuayaquil)
    tiempos["busquedaOrdenamiento"] = round(time.perf_counter() - t0, 3)
    print(
        f"[5/8] Búsqueda y ordenamiento completado ({tiempos['busquedaOrdenamiento']:.2f}s): "
        f"Hash Top 1 en {comparacionesHashTop1} comp. | Binaria Guayaquil en {comparacionesBinariaGye} comp."
    )

    # 6. Optimización de operativos preventivos (Voraz vs. Programación Dinámica)
    t0 = time.perf_counter()
    planVoraz = asignarOperativosVoraz(escenariosGuayaquil, presupuestoAgentes)
    planDinamico = asignarOperativosProgramacionDinamica(
        escenariosGuayaquil, presupuestoAgentes
    )
    comparacionOptimizadores = compararOptimizadores(
        escenariosGuayaquil, presupuestoAgentes
    )
    tiempos["optimizadorOperativos"] = round(time.perf_counter() - t0, 3)
    print(
        f"[6/8] Optimizador completado ({tiempos['optimizadorOperativos']:.2f}s): "
        f"K={presupuestoAgentes} agentes -> Voraz={planVoraz.igvMitigadoTotal:.2f} | "
        f"PD={planDinamico.igvMitigadoTotal:.2f} ({planDinamico.porcentajeCobertura:.2f}% cobertura)."
    )

    # 7. Generación de las 5 visualizaciones PNG (300 DPI)
    t0 = time.perf_counter()
    rutasFiguras = generarTodasLasFiguras(dfIgv, dfParque, dfTasas)
    tiempos["analisisVisualizacion"] = round(time.perf_counter() - t0, 3)
    print(
        f"[7/8] Visualizaciones generadas ({tiempos['analisisVisualizacion']:.2f}s): "
        f"{len(rutasFiguras)} figuras PNG (300 DPI) en outputs/figures/."
    )

    # 8. Exportación de reportes persistentes (CSV y JSON en outputs/reports/)
    t0 = time.perf_counter()
    kpisGuayaquil = {
        "cantonCodigo": codigoCantonGuayaquil,
        "canton": cantonGuayaquil.canton if cantonGuayaquil else "GUAYAQUIL",
        "siniestros": cantonGuayaquil.siniestros if cantonGuayaquil else 0,
        "vehiculos": cantonGuayaquil.vehiculos if cantonGuayaquil else 0,
        "tasaPorDiezMil": cantonGuayaquil.tasaPorDiezMil if cantonGuayaquil else 0.0,
        "fallecidos": cantonGuayaquil.fallecidos if cantonGuayaquil else 0,
        "lesionados": cantonGuayaquil.lesionados if cantonGuayaquil else 0,
        "igvPromedio": cantonGuayaquil.igvPromedio if cantonGuayaquil else 0.0,
        "escenariosCriticos": len(escenariosGuayaquil),
    }
    kpisEcuador = {
        "siniestros": len(dfLimpio),
        "vehiculos": int(dfParque["totalVehiculos"].sum()),
        "tasaPorDiezMil": tasaNacional,
        "fallecidos": int(auditoria["totalFallecidos"]),
        "lesionados": int(auditoria["totalLesionados"]),
        "cantonesConsolidados": len(rankingCantonal),
    }
    rutasReportes = exportarReportes(
        escenarios=topEscenarios,
        rankingCantonal=rankingCantonal,
        comparativaOperativos=comparacionOptimizadores,
        kpisGuayaquil=kpisGuayaquil,
        kpisEcuador=kpisEcuador,
        auditoriaLimpieza=auditoria,
        comparativaBusquedas=comparativaBusquedas,
    )
    tiempos["exportadorReportes"] = round(time.perf_counter() - t0, 3)
    print(
        f"[8/8] Exportación completada ({tiempos['exportadorReportes']:.2f}s): "
        f"{len(rutasReportes)} reportes generados en outputs/reports/."
    )

    tiempoTotal = round(time.perf_counter() - inicioGlobal, 2)

    # Resumen ejecutivo en consola
    imprimirSeparador("RESUMEN EJECUTIVO — VÍASEGURA GYE (ESTRA 2024)")
    if cantonGuayaquil is not None and cantonQuito is not None:
        print(
            f"  Guayaquil (0901): {cantonGuayaquil.siniestros:,} siniestros | "
            f"{cantonGuayaquil.fallecidos:,} fallecidos | {cantonGuayaquil.lesionados:,} lesionados | "
            f"Tasa: {cantonGuayaquil.tasaPorDiezMil:.2f} / 10,000 veh."
        )
        print(
            f"  Quito     (1701): {cantonQuito.siniestros:,} siniestros | "
            f"Vehículos: {cantonQuito.vehiculos:,} | Tasa: {cantonQuito.tasaPorDiezMil:.2f} / 10,000 veh."
        )
    print(
        f"  Ecuador  (Total): {len(dfLimpio):,} siniestros | "
        f"{int(dfParque['totalVehiculos'].sum()):,} vehículos | Tasa nacional: {tasaNacional:.2f} / 10,000 veh."
    )

    print("\n  Top 5 Escenarios Críticos en Guayaquil (ordenados por IGV acumulado):")
    for indice, escenario in enumerate(topEscenarios[:5], start=1):
        print(
            f"    {indice}. [{escenario.nivelAlerta:8s}] {escenario.dia} · {escenario.franja} | "
            f"{escenario.clase} / {escenario.causa} "
            f"(n={escenario.totalSiniestros}, IGV acum={escenario.igvAcumulado:.1f})"
        )

    metodos = comparativaBusquedas["metodos"]
    print("\n  Comparativa de búsquedas (sobre los escenarios de Guayaquil):")
    print(
        f"    - Secuencial O(N):   {metodos['secuencial']['comparacionesPromedio']:.2f} comp. prom."
    )
    print(
        f"    - Binaria O(log N):  {metodos['binaria']['comparacionesPromedio']:.2f} comp. prom."
    )
    print(
        f"    - Tabla Hash O(1):   {metodos['hash']['comparacionesPromedio']:.2f} comp. prom. "
        f"(factor de carga {metodos['hash']['factorDeCarga']:.2f})"
    )

    print(
        f"\n  Tiempo total de ejecución: {tiempoTotal:.2f} s"
        f"\n  Panel interactivo: streamlit run app/panelControl.py"
    )

    return {
        "auditoria": auditoria,
        "tasaNacional": tasaNacional,
        "escenariosOrdenados": escenariosOrdenados,
        "topEscenarios": topEscenarios,
        "escenarioTop1": escenarioTop1,
        "rankingCantonal": rankingCantonal,
        "comparativaBusquedas": comparativaBusquedas,
        "comparacionOptimizadores": comparacionOptimizadores,
        "rutasFiguras": rutasFiguras,
        "rutasReportes": rutasReportes,
        "tiempos": tiempos,
        "tiempoTotalSegundos": tiempoTotal,
    }


if __name__ == "__main__":
    ejecutarFlujoCompleto()
