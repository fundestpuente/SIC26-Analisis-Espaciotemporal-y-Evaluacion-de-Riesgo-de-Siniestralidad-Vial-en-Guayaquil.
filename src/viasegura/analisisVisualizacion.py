"""Análisis descriptivo y figuras de alta resolución de VíaSegura GYE."""

import textwrap
import unicodedata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Backend sin ventana: solo guarda archivos PNG

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.patches import Patch

from viasegura.configuracion import (
    asegurarCarpetasSalida,
    codigoCantonGuayaquil,
    codigoCantonQuito,
    codigosGranGuayaquil,
    coloresSemaforo,
    franjasHorarias,
    presupuestoAgentesDefecto,
    rutaFiguras,
    soporteMinimoDefecto,
)
from viasegura.busquedaOrdenamiento import (
    TablaHashEscenarios,
    busquedaBinariaGenerica,
    busquedaSecuencial,
    ordenarEscenariosQuickSort,
)
from viasegura.ingesta import cargarParqueCantonal, cargarSiniestrosSav
from viasegura.limpieza import prepararSiniestros
from viasegura.modelos import EvaluadorRiesgo
from viasegura.motorIgv import (
    aplicarMotorIgv,
    calcularTasaNacional,
    calcularTasasCantonales,
    convertirASiniestros,
)
from viasegura.optimizadorOperativos import (
    asignarOperativosProgramacionDinamica,
    asignarOperativosVoraz,
)

# Resolución oficial de las figuras (para las diapositivas)
resolucionDpi = 300

# Orden natural de los días de la semana
diasOrden = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

# Cantones que se destacan en la comparativa: Guayaquil, Quito, Durán y Daule
codigosDestacados = {codigoCantonQuito, *codigosGranGuayaquil}

# Colores para destacar cantones clave frente al resto
colorDestacado = "#1565C0"
colorNormal = "#B0BEC5"

sns.set_theme(style="whitegrid", font_scale=1.0)


def quitarTildes(texto: str) -> str:
    """Convierte un texto a mayúsculas y sin tildes, para comparar etiquetas."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn").upper()


def prepararDatosAnalisis() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ejecuta el flujo de datos y devuelve (siniestros con IGV, parque, tasas).

    El IGV se calcula sobre el DataFrame NACIONAL completo y solo después se
    filtra Guayaquil, para que la escala 0 a 100 sea comparable entre cantones.
    """
    dfCrudo, catalogos = cargarSiniestrosSav()
    dfLimpio, _ = prepararSiniestros(dfCrudo, catalogos)
    dfIgv = aplicarMotorIgv(dfLimpio)
    dfParque = cargarParqueCantonal()
    dfTasas = calcularTasasCantonales(dfIgv, dfParque)
    return dfIgv, dfParque, dfTasas


def filtrarGuayaquil(dfIgv: pd.DataFrame) -> pd.DataFrame:
    """Devuelve solo los siniestros del cantón Guayaquil."""
    return dfIgv[dfIgv["cantonCodigo"] == codigoCantonGuayaquil]


def construirEscenariosGuayaquil(dfIgv: pd.DataFrame, soporteMinimo: int) -> list:
    """Agrupa los siniestros de Guayaquil en escenarios críticos.

    El IGV ya viene calculado con la escala nacional, por eso se puede filtrar
    Guayaquil antes de convertir los registros a objetos Siniestro.
    """
    siniestros = convertirASiniestros(filtrarGuayaquil(dfIgv))
    return EvaluadorRiesgo(siniestros).construirEscenarios(
        soporteMinimo=soporteMinimo, cantonCodigo=codigoCantonGuayaquil
    )


def guardarFigura(figura: plt.Figure, nombreArchivo: str) -> Path:
    """Guarda la figura en outputs/figures/ a 300 DPI y la cierra."""
    ruta = rutaFiguras / nombreArchivo
    figura.savefig(ruta, dpi=resolucionDpi, bbox_inches="tight", facecolor="white")
    plt.close(figura)
    return ruta


def seleccionarCantonesComparativa(
    dfTasas: pd.DataFrame, cantidad: int = 10
) -> pd.DataFrame:
    """Toma el Top por siniestros y agrega los cantones destacados si faltan."""
    ordenado = dfTasas.sort_values("siniestros", ascending=False)
    principales = ordenado.head(cantidad)
    faltantes = ordenado[
        ordenado["cantonCodigo"].isin(codigosDestacados)
        & ~ordenado["cantonCodigo"].isin(principales["cantonCodigo"])
    ]
    seleccion = pd.concat([principales, faltantes]).reset_index(drop=True)
    seleccion["tasaPorDiezMil"] = pd.to_numeric(
        seleccion["tasaPorDiezMil"], errors="coerce"
    ).fillna(0.0)
    return seleccion


def graficarComparativaCantonal(
    dfIgv: pd.DataFrame, dfParque: pd.DataFrame, dfTasas: pd.DataFrame
) -> Path:
    """Figura 1: Top cantones por siniestros y su tasa por cada 10,000 vehículos."""
    ranking = seleccionarCantonesComparativa(dfTasas)
    tasaNacional = calcularTasaNacional(dfIgv, dfParque)
    nombres = ranking["canton"].str.title()
    colores = [
        colorDestacado if codigo in codigosDestacados else colorNormal
        for codigo in ranking["cantonCodigo"]
    ]

    figura, (ejeSiniestros, ejeTasa) = plt.subplots(
        1, 2, figsize=(15, 7.5), sharey=True
    )

    ejeSiniestros.barh(nombres, ranking["siniestros"], color=colores)
    ejeSiniestros.set_title("Siniestros totales (2024)", fontweight="bold")
    ejeSiniestros.set_xlabel("Número de siniestros")
    ejeSiniestros.invert_yaxis()
    for posicion, valor in enumerate(ranking["siniestros"]):
        ejeSiniestros.text(valor, posicion, f" {valor:,}", va="center", fontsize=9)

    ejeTasa.barh(nombres, ranking["tasaPorDiezMil"], color=colores)
    ejeTasa.axvline(
        tasaNacional,
        color="#C62828",
        linestyle="--",
        linewidth=2,
        label=f"Promedio nacional: {tasaNacional:.2f}",
    )
    ejeTasa.set_title("Tasa por cada 10,000 vehículos", fontweight="bold")
    ejeTasa.set_xlabel("Siniestros por 10,000 vehículos")
    for posicion, valor in enumerate(ranking["tasaPorDiezMil"]):
        ejeTasa.text(valor, posicion, f" {valor:.2f}", va="center", fontsize=9)
    ejeTasa.legend(loc="lower right")

    figura.suptitle(
        "VíaSegura GYE: cantones con más siniestros vs. tasa por parque automotor",
        fontsize=14,
        fontweight="bold",
    )
    figura.tight_layout()
    return guardarFigura(figura, "01_comparativa_cantonal_tasa.png")


def graficarHeatmapEspaciotemporal(dfIgv: pd.DataFrame) -> Path:
    """Figura 2: mapa de calor Día de la semana x Franja horaria en Guayaquil."""
    guayaquil = filtrarGuayaquil(dfIgv)
    # Se comparan los días sin tildes para no depender de cómo vengan escritos
    diaClave = guayaquil["dia"].map(quitarTildes)
    matriz = pd.crosstab(diaClave, guayaquil["franja"]).reindex(
        index=[quitarTildes(dia) for dia in diasOrden],
        columns=list(franjasHorarias),
        fill_value=0,
    )
    matriz.index = diasOrden

    figura, eje = plt.subplots(figsize=(11, 7))
    sns.heatmap(
        matriz,
        annot=True,
        fmt="d",
        cmap="YlOrRd",
        linewidths=0.5,
        cbar_kws={"label": "Número de siniestros"},
        ax=eje,
    )
    eje.set_title(
        "Guayaquil: siniestros por día de la semana y franja horaria",
        fontsize=14,
        fontweight="bold",
    )
    eje.set_xlabel("Franja horaria")
    eje.set_ylabel("Día de la semana")
    figura.tight_layout()
    return guardarFigura(figura, "02_heatmap_espaciotemporal_gye.png")


def graficarParetoCausasClases(dfIgv: pd.DataFrame) -> Path:
    """Figura 3: Pareto de causas probables y barras por clase de siniestro."""
    guayaquil = filtrarGuayaquil(dfIgv)
    causas = guayaquil["causa"].value_counts()
    porcentajeAcumulado = causas.cumsum() / causas.sum() * 100
    clases = guayaquil["clase"].value_counts()

    figura, (ejePareto, ejeClases) = plt.subplots(
        1, 2, figsize=(17, 7.5), gridspec_kw={"width_ratios": [1.4, 1]}
    )

    # Pareto: barras de frecuencia + línea de porcentaje acumulado
    posiciones = np.arange(len(causas))
    ejePareto.bar(posiciones, causas.values, color=colorDestacado)
    ejePareto.set_xticks(posiciones)
    ejePareto.set_xticklabels(
        [textwrap.fill(causa.title(), 14) for causa in causas.index],
        rotation=45,
        ha="right",
        fontsize=8,
    )
    ejePareto.set_ylabel("Número de siniestros")
    ejePareto.set_title("Pareto de causas probables", fontweight="bold")

    ejeAcumulado = ejePareto.twinx()
    ejeAcumulado.plot(
        posiciones, porcentajeAcumulado.values, color="#C62828", marker="o"
    )
    ejeAcumulado.axhline(80, color="gray", linestyle="--", linewidth=1)
    ejeAcumulado.set_ylim(0, 105)
    ejeAcumulado.set_ylabel("Porcentaje acumulado (%)")
    ejeAcumulado.grid(False)

    # Barras horizontales por clase de siniestro
    ejeClases.barh(clases.index.str.title(), clases.values, color="#EF6C00")
    ejeClases.invert_yaxis()
    ejeClases.set_xlabel("Número de siniestros")
    ejeClases.set_title("Siniestros por clase", fontweight="bold")
    for posicion, valor in enumerate(clases.values):
        ejeClases.text(valor, posicion, f" {valor:,}", va="center", fontsize=9)

    figura.suptitle(
        "Guayaquil: causas probables y clases de siniestro",
        fontsize=14,
        fontweight="bold",
    )
    figura.tight_layout()
    return guardarFigura(figura, "03_pareto_causas_clases_gye.png")


def graficarTop15Escenarios(dfIgv: pd.DataFrame) -> Path:
    """Figura 4: Top 15 escenarios críticos de Guayaquil coloreados por semáforo."""
    escenarios = construirEscenariosGuayaquil(dfIgv, soporteMinimoDefecto)
    top15 = sorted(escenarios, key=lambda e: e.igvAcumulado, reverse=True)[:15]

    etiquetas = [
        f"{e.dia.title()} · {e.franja}\n{textwrap.shorten(e.clase.title(), 22)} / "
        f"{textwrap.shorten(e.causa.title(), 30)}"
        for e in top15
    ]
    colores = [coloresSemaforo[e.nivelAlerta] for e in top15]
    valores = [e.igvAcumulado for e in top15]

    figura, eje = plt.subplots(figsize=(13, 9))
    eje.barh(etiquetas, valores, color=colores)
    eje.invert_yaxis()
    eje.set_xlabel("IGV acumulado del escenario")
    eje.set_title(
        "Guayaquil: Top 15 escenarios críticos por Índice de Gravedad Vial (IGV)",
        fontsize=14,
        fontweight="bold",
    )
    for posicion, valor in enumerate(valores):
        eje.text(valor, posicion, f" {valor:,.1f}", va="center", fontsize=9)

    leyenda = [
        Patch(color=color, label=nivel) for nivel, color in coloresSemaforo.items()
    ]
    eje.legend(handles=leyenda, title="Nivel de alerta", loc="lower right")
    figura.tight_layout()
    return guardarFigura(figura, "04_top15_escenarios_criticos_igv.png")


def medirComparacionesBusqueda(
    escenarios: list, cantidadClaves: int = 150
) -> dict[str, float]:
    """Mide el promedio de comparaciones de las tres búsquedas sobre los mismos datos."""
    claves = [escenario.claveHash for escenario in escenarios]
    paso = max(1, len(claves) // cantidadClaves)
    muestra = claves[::paso]

    # La búsqueda binaria necesita la lista ordenada; la tabla hash se llena una vez
    ordenados = ordenarEscenariosQuickSort(
        escenarios, clave="claveHash", descendente=False
    )
    tabla = TablaHashEscenarios()
    tabla.insertarEscenarios(escenarios)

    return {
        "Secuencial O(N)": float(
            np.mean([busquedaSecuencial(escenarios, "claveHash", c)[1] for c in muestra])
        ),
        "Binaria O(log N)": float(
            np.mean(
                [busquedaBinariaGenerica(ordenados, "claveHash", c)[1] for c in muestra]
            )
        ),
        "Tabla Hash O(1)": float(np.mean([tabla.buscar(c)[1] for c in muestra])),
    }


def graficarBenchmarkAlgoritmos(dfIgv: pd.DataFrame) -> Path:
    """Figura 5: comparaciones de búsqueda y cobertura de IGV (Voraz vs. DP)."""
    # Para ver el crecimiento se usan todos los escenarios (soporte mínimo 1)
    escenariosBusqueda = construirEscenariosGuayaquil(dfIgv, soporteMinimo=1)
    total = len(escenariosBusqueda)
    tamanos = sorted(set(np.linspace(min(20, total), total, 8).astype(int).tolist()))

    coloresMetodos = {
        "Secuencial O(N)": coloresSemaforo["Crítico"],
        "Binaria O(log N)": coloresSemaforo["Moderado"],
        "Tabla Hash O(1)": coloresSemaforo["Bajo"],
    }
    comparaciones: dict[str, list[float]] = {nombre: [] for nombre in coloresMetodos}
    for tamano in tamanos:
        medicion = medirComparacionesBusqueda(escenariosBusqueda[:tamano])
        for nombre, valor in medicion.items():
            comparaciones[nombre].append(valor)

    # Optimización: se usan los escenarios críticos con el soporte mínimo oficial
    escenariosOptimizacion = construirEscenariosGuayaquil(dfIgv, soporteMinimoDefecto)
    presupuestos = list(range(5, 51))
    coberturaVoraz = [
        asignarOperativosVoraz(escenariosOptimizacion, k).porcentajeCobertura
        for k in presupuestos
    ]
    coberturaDinamica = [
        asignarOperativosProgramacionDinamica(
            escenariosOptimizacion, k
        ).porcentajeCobertura
        for k in presupuestos
    ]

    figura, (ejeBusqueda, ejeCobertura) = plt.subplots(1, 2, figsize=(16, 7))

    for nombre, valores in comparaciones.items():
        ejeBusqueda.plot(
            tamanos, valores, marker="o", linewidth=2, label=nombre,
            color=coloresMetodos[nombre],
        )
    ejeBusqueda.set_yscale("log")
    ejeBusqueda.set_xlabel("Cantidad de escenarios (N)")
    ejeBusqueda.set_ylabel("Comparaciones promedio por búsqueda (escala log)")
    ejeBusqueda.set_title("Costo de búsqueda según el tamaño de los datos", fontweight="bold")
    ejeBusqueda.legend()

    ejeCobertura.plot(
        presupuestos, coberturaVoraz, linewidth=2, color="#EF6C00", label="Voraz"
    )
    ejeCobertura.plot(
        presupuestos, coberturaDinamica, linewidth=2, color="#1565C0",
        label="Programación Dinámica",
    )
    ejeCobertura.fill_between(
        presupuestos, coberturaVoraz, coberturaDinamica,
        where=np.array(coberturaDinamica) > np.array(coberturaVoraz),
        color="#1565C0", alpha=0.15, label="Ganancia de la PD",
    )
    ejeCobertura.axvline(
        presupuestoAgentesDefecto, color="gray", linestyle="--", linewidth=1,
        label=f"Presupuesto por defecto (K={presupuestoAgentesDefecto})",
    )
    ejeCobertura.set_xlabel("Agentes disponibles (K)")
    ejeCobertura.set_ylabel("Cobertura del IGV (%)")
    ejeCobertura.set_title("Cobertura de IGV: Voraz vs. Programación Dinámica", fontweight="bold")
    ejeCobertura.legend(loc="lower right")

    figura.suptitle(
        "VíaSegura GYE: eficiencia de búsqueda y optimización de operativos",
        fontsize=14,
        fontweight="bold",
    )
    figura.tight_layout()
    return guardarFigura(figura, "05_benchmark_algoritmos_y_optimizacion.png")


def generarTodasLasFiguras(
    dfIgv: pd.DataFrame, dfParque: pd.DataFrame, dfTasas: pd.DataFrame
) -> list[Path]:
    """Genera las 5 figuras y devuelve las rutas de los PNG creados."""
    asegurarCarpetasSalida()
    return [
        graficarComparativaCantonal(dfIgv, dfParque, dfTasas),
        graficarHeatmapEspaciotemporal(dfIgv),
        graficarParetoCausasClases(dfIgv),
        graficarTop15Escenarios(dfIgv),
        graficarBenchmarkAlgoritmos(dfIgv),
    ]


if __name__ == "__main__":
    # Prueba rápida: corre el flujo de datos y genera las figuras
    siniestros, parque, tasas = prepararDatosAnalisis()
    for rutaFigura in generarTodasLasFiguras(siniestros, parque, tasas):
        print(f"Figura guardada: {rutaFigura}")
