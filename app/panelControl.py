"""Panel interactivo de VíaSegura GYE (Streamlit, 5 vistas)."""

import json
import sys
import textwrap
from pathlib import Path

# Permite ejecutar "streamlit run app/panelControl.py" sin configurar PYTHONPATH
rutaRaizProyecto = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(rutaRaizProyecto / "src"))

import altair as alt
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from componentesPanel import (
    aplicarFiltros,
    barraLateralFiltros,
    etiquetaSemaforo,
    formatearTablaEscenarios,
    mostrarTablaEscenarios,
    tarjetaKpi,
)
from viasegura.analisisVisualizacion import (
    construirEscenariosGuayaquil,
    diasOrden,
    filtrarGuayaquil,
    prepararDatosAnalisis,
    quitarTildes,
)
from viasegura.busquedaOrdenamiento import (
    TablaHashEscenarios,
    buscarCantonBinaria,
    busquedaSecuencial,
    obtenerTopN,
)
from viasegura.configuracion import (
    codigoCantonGuayaquil,
    codigoCantonQuito,
    coloresSemaforo,
    franjasHorarias,
    presupuestoAgentesDefecto,
    rutaFiguras,
    soporteMinimoDefecto,
)
from viasegura.modelos import clasificarNivelRiesgo
from viasegura.motorIgv import calcularTasaNacional, convertirAEstadisticasCanton
from viasegura.optimizadorOperativos import (
    asignarOperativosProgramacionDinamica,
    asignarOperativosVoraz,
    compararOptimizadores,
)


@st.cache_data(show_spinner="Cargando y procesando los datos del INEC...")
def cargarDatos() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ejecuta el flujo de datos una sola vez y guarda el resultado en caché."""
    return prepararDatosAnalisis()


@st.cache_data(show_spinner=False)
def obtenerEscenariosOficiales(_dfIgv: pd.DataFrame) -> list:
    """Escenarios críticos de Guayaquil con el soporte mínimo oficial."""
    return construirEscenariosGuayaquil(_dfIgv, soporteMinimoDefecto)


def obtenerFilaCanton(dfTasas: pd.DataFrame, codigo: str) -> pd.Series | None:
    """Devuelve la fila de un cantón en la tabla de tasas, o None si no existe."""
    fila = dfTasas[dfTasas["cantonCodigo"] == codigo]
    return fila.iloc[0] if not fila.empty else None


def formatearTasa(valor) -> str:
    """Da formato a una tasa; si falta el dato muestra 'Sin dato'."""
    return "Sin dato" if pd.isna(valor) else f"{float(valor):.2f}"


def dibujarPareto(dfFiltrado: pd.DataFrame) -> None:
    """Dibuja el diagrama de Pareto de causas probables."""
    causas = dfFiltrado["causa"].value_counts()
    if causas.empty:
        st.info("No hay datos para el Pareto con los filtros seleccionados.")
        return

    porcentajeAcumulado = causas.cumsum() / causas.sum() * 100
    posiciones = np.arange(len(causas))

    figura, eje = plt.subplots(figsize=(10, 4.5))
    eje.bar(posiciones, causas.values, color="#1565C0")
    eje.set_xticks(posiciones)
    eje.set_xticklabels(
        [textwrap.fill(causa.title(), 12) for causa in causas.index],
        rotation=45,
        ha="right",
        fontsize=8,
    )
    eje.set_ylabel("Siniestros")

    ejeAcumulado = eje.twinx()
    ejeAcumulado.plot(posiciones, porcentajeAcumulado.values, color="#C62828", marker="o")
    ejeAcumulado.axhline(80, color="gray", linestyle="--", linewidth=1)
    ejeAcumulado.set_ylim(0, 105)
    ejeAcumulado.set_ylabel("Porcentaje acumulado (%)")
    ejeAcumulado.grid(False)

    figura.tight_layout()
    st.pyplot(figura)
    plt.close(figura)


# Vista 1


def mostrarResumenEjecutivo(
    dfFiltrado: pd.DataFrame,
    dfIgv: pd.DataFrame,
    dfParque: pd.DataFrame,
    dfTasas: pd.DataFrame,
) -> None:
    """Vista 1: KPIs de Guayaquil, comparación con Quito/Ecuador y semáforo IGV."""
    st.subheader("Resumen ejecutivo: Guayaquil")

    totalSiniestros = len(dfFiltrado)
    fallecidos = int(dfFiltrado["numeroFallecidos"].sum())
    lesionados = int(dfFiltrado["numeroLesionados"].sum())
    igvPromedio = (
        round(float(dfFiltrado["puntuacionIgv"].mean()), 2) if totalSiniestros else 0.0
    )
    nivelGeneral = clasificarNivelRiesgo(igvPromedio)

    columnas = st.columns(4)
    with columnas[0]:
        tarjetaKpi("Siniestros", f"{totalSiniestros:,}", "Según los filtros aplicados")
    with columnas[1]:
        tarjetaKpi("Fallecidos", f"{fallecidos:,}", "En el sitio", color="#C62828")
    with columnas[2]:
        tarjetaKpi("Lesionados", f"{lesionados:,}", "En el sitio", color="#EF6C00")
    with columnas[3]:
        tarjetaKpi(
            "IGV promedio (0 a 100)",
            f"{igvPromedio:.2f}",
            f"Nivel general: {nivelGeneral}",
            color=coloresSemaforo[nivelGeneral],
        )

    st.markdown("#### Semáforo IGV: siniestros por nivel de riesgo")
    conteos = dfFiltrado["nivelRiesgo"].value_counts()
    columnasSemaforo = st.columns(len(coloresSemaforo))
    for columna, nivel in zip(columnasSemaforo, coloresSemaforo):
        with columna:
            st.markdown(etiquetaSemaforo(nivel), unsafe_allow_html=True)
            st.markdown(f"### {int(conteos.get(nivel, 0)):,}")

    st.markdown("#### Guayaquil vs. Quito vs. Ecuador (tasa por cada 10,000 vehículos)")
    filaGuayaquil = obtenerFilaCanton(dfTasas, codigoCantonGuayaquil)
    filaQuito = obtenerFilaCanton(dfTasas, codigoCantonQuito)
    tasaNacional = calcularTasaNacional(dfIgv, dfParque)
    tasaGuayaquil = float(filaGuayaquil["tasaPorDiezMil"])
    tasaQuito = float(filaQuito["tasaPorDiezMil"])

    columnasTasas = st.columns(3)
    columnasTasas[0].metric(
        "Guayaquil",
        f"{tasaGuayaquil:.2f}",
        f"{tasaGuayaquil - tasaNacional:+.2f} vs. Ecuador",
        delta_color="inverse",
    )
    columnasTasas[1].metric(
        "Quito",
        f"{tasaQuito:.2f}",
        f"{tasaQuito - tasaNacional:+.2f} vs. Ecuador",
        delta_color="inverse",
    )
    columnasTasas[2].metric("Ecuador", f"{tasaNacional:.2f}")

    comparativa = pd.DataFrame(
        {
            "Territorio": ["Guayaquil", "Quito", "Ecuador"],
            "Siniestros por 10,000 vehículos": [tasaGuayaquil, tasaQuito, tasaNacional],
        }
    )
    st.bar_chart(comparativa, x="Territorio", y="Siniestros por 10,000 vehículos")
    st.caption("Las tasas usan todos los registros de cada territorio, sin filtros.")


# Vista 2


def mostrarMapaCalor(dfFiltrado: pd.DataFrame) -> None:
    """Vista 2: matriz Día x Franja horaria y tendencia mensual."""
    st.subheader("Mapa de calor espaciotemporal: Guayaquil")
    if dfFiltrado.empty:
        st.info("No hay siniestros con los filtros seleccionados.")
        return

    diaClave = dfFiltrado["dia"].map(quitarTildes)
    matriz = pd.crosstab(diaClave, dfFiltrado["franja"]).reindex(
        index=[quitarTildes(dia) for dia in diasOrden],
        columns=list(franjasHorarias),
        fill_value=0,
    )
    matriz.index = diasOrden

    st.dataframe(matriz.style.background_gradient(cmap="YlOrRd", axis=None))
    fila, columna = np.unravel_index(matriz.to_numpy().argmax(), matriz.shape)
    st.caption(
        f"Mayor concentración: {matriz.index[fila]} en «{matriz.columns[columna]}» "
        f"({int(matriz.iat[fila, columna])} siniestros)."
    )

    st.markdown("#### Tendencia mensual (1 = enero, 12 = diciembre)")
    tendencia = dfFiltrado.groupby("mes").size().reindex(range(1, 13), fill_value=0)
    st.line_chart(tendencia.rename("Siniestros"))


# Vista 3


def mostrarExplorador(dfFiltrado: pd.DataFrame) -> None:
    """Vista 3: Top N de escenarios críticos, buscador hash y Pareto."""
    st.subheader("Explorador de escenarios críticos: Guayaquil")
    columnas = st.columns(2)
    cantidadTop = columnas[0].slider("Top N", 5, 50, 15)
    soporteMinimo = columnas[1].slider(
        "Soporte mínimo (siniestros por escenario)", 1, 20, soporteMinimoDefecto
    )

    escenarios = construirEscenariosGuayaquil(dfFiltrado, soporteMinimo)
    if not escenarios:
        st.info("No hay escenarios con esos filtros y ese soporte mínimo.")
        return

    top = obtenerTopN(escenarios, cantidadTop)
    st.caption(
        f"{len(escenarios):,} escenarios con al menos {soporteMinimo} siniestros, "
        "ordenados por IGV acumulado con QuickSort propio."
    )
    mostrarTablaEscenarios(formatearTablaEscenarios(top))

    st.markdown("#### Buscador instantáneo (Tabla Hash)")
    tabla = TablaHashEscenarios()
    tabla.insertarEscenarios(escenarios)
    claves = sorted(escenario.claveHash for escenario in escenarios)
    clave = st.selectbox("Escenario (zona | día | franja | clase | causa)", claves)

    encontrado, comparacionesHash = tabla.buscar(clave)
    _, comparacionesLineal = busquedaSecuencial(escenarios, "claveHash", clave)
    columnasBusqueda = st.columns(3)
    columnasBusqueda[0].metric("Comparaciones con Tabla Hash O(1)", comparacionesHash)
    columnasBusqueda[1].metric("Comparaciones con búsqueda secuencial O(N)", comparacionesLineal)
    columnasBusqueda[2].metric("Factor de carga de la tabla", f"{tabla.factorDeCarga():.2f}")
    if encontrado is not None:
        mostrarTablaEscenarios(formatearTablaEscenarios([encontrado]))

    st.markdown("#### Pareto de causas probables")
    dibujarPareto(dfFiltrado)


# Vista 4


def mostrarComparativaNacional(dfTasas: pd.DataFrame, tasaNacional: float) -> None:
    """Vista 4: búsqueda binaria por cantón y volumen vs. tasa de los cantones."""
    st.subheader("Comparativa nacional y parque automotor")
    estadisticas = convertirAEstadisticasCanton(dfTasas)

    codigo = st.text_input(
        "Código cantonal INEC (por ejemplo 0901 = Guayaquil, 1701 = Quito)",
        value=codigoCantonGuayaquil,
        max_chars=4,
    )
    codigoNormalizado = codigo.strip().zfill(4)
    encontrado, comparacionesBinaria = buscarCantonBinaria(estadisticas, codigoNormalizado)
    _, comparacionesLineal = busquedaSecuencial(
        estadisticas, "cantonCodigo", codigoNormalizado
    )

    if encontrado is None:
        st.warning(f"No existe el cantón con código {codigoNormalizado}.")
    else:
        columnas = st.columns(4)
        with columnas[0]:
            tarjetaKpi("Cantón", encontrado.canton.title(), encontrado.provincia.title())
        with columnas[1]:
            tarjetaKpi("Siniestros", f"{encontrado.siniestros:,}", "Total 2024")
        with columnas[2]:
            tarjetaKpi("Vehículos", f"{encontrado.vehiculos:,}", "Parque automotor")
        with columnas[3]:
            tarjetaKpi(
                "Tasa por 10,000 vehículos",
                formatearTasa(encontrado.tasaPorDiezMil),
                f"Promedio nacional: {tasaNacional:.2f}",
                color="#C62828",
            )

    columnasBusqueda = st.columns(3)
    columnasBusqueda[0].metric("Cantones en la lista (N)", len(estadisticas))
    columnasBusqueda[1].metric("Comparaciones con búsqueda binaria O(log N)", comparacionesBinaria)
    columnasBusqueda[2].metric("Comparaciones con búsqueda secuencial O(N)", comparacionesLineal)

    st.markdown("#### Volumen de vehículos vs. tasa de siniestros por cantón")
    datos = dfTasas.copy()
    datos["vehiculos"] = pd.to_numeric(datos["vehiculos"], errors="coerce")
    datos["tasaPorDiezMil"] = pd.to_numeric(datos["tasaPorDiezMil"], errors="coerce")
    datos = datos.dropna(subset=["vehiculos", "tasaPorDiezMil"])
    datos = datos[datos["vehiculos"] > 0].copy()
    datos["Selección"] = np.where(
        datos["cantonCodigo"] == codigoNormalizado, "Cantón buscado", "Otros cantones"
    )

    puntos = (
        alt.Chart(datos)
        .mark_circle(size=70, opacity=0.75)
        .encode(
            x=alt.X(
                "vehiculos:Q",
                scale=alt.Scale(type="log"),
                title="Vehículos matriculados (escala log)",
            ),
            y=alt.Y("tasaPorDiezMil:Q", title="Siniestros por 10,000 vehículos"),
            color=alt.Color(
                "Selección:N",
                scale=alt.Scale(
                    domain=["Cantón buscado", "Otros cantones"],
                    range=["#C62828", "#90A4AE"],
                ),
            ),
            tooltip=["canton", "provincia", "siniestros", "vehiculos", "tasaPorDiezMil"],
        )
    )
    lineaNacional = (
        alt.Chart(pd.DataFrame({"tasa": [tasaNacional]}))
        .mark_rule(strokeDash=[6, 4], color="#1565C0")
        .encode(y="tasa:Q")
    )
    st.altair_chart(puntos + lineaNacional)
    st.caption(
        f"{len(datos)} cantones con datos. La línea azul es el promedio nacional "
        f"({tasaNacional:.2f})."
    )


# Vista 5


def mostrarSimulador(escenarios: list) -> None:
    """Vista 5: simulador de operativos preventivos (Voraz vs. Programación Dinámica)."""
    st.subheader("Simulador de operativos preventivos (ATM / CTE)")
    agentes = st.slider("Agentes disponibles (K)", 5, 50, presupuestoAgentesDefecto)

    planVoraz = asignarOperativosVoraz(escenarios, agentes)
    planDinamico = asignarOperativosProgramacionDinamica(escenarios, agentes)
    comparacion = compararOptimizadores(escenarios, agentes)

    columnaVoraz, columnaDinamica = st.columns(2)
    for columna, titulo, plan, color in (
        (columnaVoraz, "Algoritmo Voraz", planVoraz, "#EF6C00"),
        (columnaDinamica, "Programación Dinámica", planDinamico, "#1565C0"),
    ):
        with columna:
            st.markdown(f"#### {titulo}")
            tarjetaKpi(
                "IGV mitigado",
                f"{plan.igvMitigadoTotal:,.2f}",
                f"Cobertura: {plan.porcentajeCobertura:.2f} % del IGV total",
                color=color,
            )
            st.write(
                f"Agentes usados: **{plan.agentesUtilizados()} de {agentes}** · "
                f"Escenarios cubiertos: **{len(plan.escenariosCubiertos)}**"
            )

    columnasGanancia = st.columns(3)
    columnasGanancia[0].metric("Ganancia de IGV (PD vs. Voraz)", f"{comparacion.get('gananciaIgv', 0):+.2f}")
    columnasGanancia[1].metric("Ganancia porcentual", f"{comparacion.get('gananciaPorcentual', 0):+.2f} %")
    columnasGanancia[2].metric("Ganancia de cobertura", f"{comparacion.get('gananciaCobertura', 0):+.2f} pp")

    st.markdown("#### Cobertura del IGV según el número de agentes")
    presupuestos = list(range(5, 51))
    curvas = pd.DataFrame(
        {
            "Voraz": [asignarOperativosVoraz(escenarios, k).porcentajeCobertura for k in presupuestos],
            "Programación Dinámica": [
                asignarOperativosProgramacionDinamica(escenarios, k).porcentajeCobertura
                for k in presupuestos
            ],
        },
        index=pd.Index(presupuestos, name="Agentes (K)"),
    )
    st.line_chart(curvas)

    with st.expander("Escenarios cubiertos por la Programación Dinámica"):
        mostrarTablaEscenarios(formatearTablaEscenarios(planDinamico.escenariosCubiertos))
    with st.expander("Escenarios cubiertos por el algoritmo Voraz"):
        mostrarTablaEscenarios(formatearTablaEscenarios(planVoraz.escenariosCubiertos))

    st.markdown("#### Descargas")
    tablaDinamico = formatearTablaEscenarios(planDinamico.escenariosCubiertos)
    reporteJson = json.dumps(
        {
            "voraz": planVoraz.aDiccionario(),
            "programacionDinamica": planDinamico.aDiccionario(),
            "comparacion": comparacion,
        },
        ensure_ascii=False,
        indent=2,
        default=str,
    )
    columnasDescarga = st.columns(3)
    columnasDescarga[0].download_button(
        "Descargar CSV (plan PD)",
        data=tablaDinamico.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"plan_operativos_pd_k{agentes}.csv",
        mime="text/csv",
    )
    columnasDescarga[1].download_button(
        "Descargar JSON (comparación)",
        data=reporteJson,
        file_name=f"plan_operativos_k{agentes}.json",
        mime="application/json",
    )
    rutaPng = rutaFiguras / "05_benchmark_algoritmos_y_optimizacion.png"
    if rutaPng.exists():
        columnasDescarga[2].download_button(
            "Descargar figura PNG (300 DPI)",
            data=rutaPng.read_bytes(),
            file_name=rutaPng.name,
            mime="image/png",
        )
    else:
        columnasDescarga[2].info("Genera las figuras con analisisVisualizacion.py")


def main() -> None:
    """Arma la página, los filtros y las 5 pestañas del panel."""
    st.set_page_config(page_title="VíaSegura GYE", page_icon="🚦", layout="wide")
    st.title("VíaSegura GYE")
    st.caption("Decisiones preventivas para una movilidad más segura")

    dfIgv, dfParque, dfTasas = cargarDatos()
    dfGuayaquil = filtrarGuayaquil(dfIgv)

    filtros = barraLateralFiltros(dfGuayaquil)
    st.sidebar.caption("Los filtros aplican a las pestañas 1, 2 y 3.")
    dfFiltrado = aplicarFiltros(dfGuayaquil, filtros)
    tasaNacional = calcularTasaNacional(dfIgv, dfParque)

    pestanas = st.tabs(
        [
            "1. Resumen ejecutivo",
            "2. Mapa de calor",
            "3. Escenarios críticos",
            "4. Comparativa nacional",
            "5. Simulador de operativos",
        ]
    )
    with pestanas[0]:
        mostrarResumenEjecutivo(dfFiltrado, dfIgv, dfParque, dfTasas)
    with pestanas[1]:
        mostrarMapaCalor(dfFiltrado)
    with pestanas[2]:
        mostrarExplorador(dfFiltrado)
    with pestanas[3]:
        mostrarComparativaNacional(dfTasas, tasaNacional)
    with pestanas[4]:
        mostrarSimulador(obtenerEscenariosOficiales(dfIgv))


main()
