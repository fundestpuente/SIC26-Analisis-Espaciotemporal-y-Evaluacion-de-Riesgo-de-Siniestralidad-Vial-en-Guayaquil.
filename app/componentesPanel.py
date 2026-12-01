"""Componentes reutilizables del panel Streamlit de VíaSegura GYE."""

import pandas as pd
import streamlit as st

from viasegura.configuracion import coloresSemaforo
from viasegura.modelos import EscenarioCritico, EstadisticasCanton

# Nombres de los meses para mostrar en los filtros (el dato viene como 1 a 12)
nombresMeses = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

# El amarillo del semáforo necesita texto oscuro para leerse bien
colorTextoPorNivel = {
    "Bajo": "#FFFFFF",
    "Moderado": "#212121",
    "Alto": "#FFFFFF",
    "Crítico": "#FFFFFF",
}


def tarjetaKpi(
    titulo: str, valor: str, descripcion: str = "", color: str = "#1565C0"
) -> None:
    """Muestra una tarjeta KPI con un valor grande y una franja de color."""
    st.markdown(
        f"""
        <div style="border-left: 6px solid {color}; padding: 12px 16px;
                    border-radius: 6px; background-color: rgba(128,128,128,0.10);">
            <div style="font-size: 0.85rem; opacity: 0.75;">{titulo}</div>
            <div style="font-size: 1.9rem; font-weight: 700;">{valor}</div>
            <div style="font-size: 0.8rem; opacity: 0.65;">{descripcion}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def etiquetaSemaforo(nivel: str) -> str:
    """Devuelve el HTML de una etiqueta de color según el nivel del semáforo."""
    color = coloresSemaforo.get(nivel, "#757575")
    colorTexto = colorTextoPorNivel.get(nivel, "#FFFFFF")
    return (
        f'<span style="background-color:{color}; color:{colorTexto}; '
        f'padding: 3px 12px; border-radius: 12px; font-weight: 600;">{nivel}</span>'
    )


def mostrarEtiquetaSemaforo(nivel: str) -> None:
    """Muestra en pantalla la etiqueta de color de un nivel de riesgo."""
    st.markdown(etiquetaSemaforo(nivel), unsafe_allow_html=True)


def estiloNivel(nivel: str) -> str:
    """Devuelve el estilo CSS de una celda según el nivel del semáforo."""
    color = coloresSemaforo.get(nivel)
    if color is None:
        return ""
    colorTexto = colorTextoPorNivel.get(nivel, "#FFFFFF")
    return f"background-color: {color}; color: {colorTexto}; font-weight: 600;"


def barraLateralFiltros(df: pd.DataFrame) -> dict:
    """Dibuja los filtros de la barra lateral y devuelve las opciones elegidas.

    Si no se elige nada en un filtro, se consideran todas las opciones.
    """
    st.sidebar.header("Filtros")
    zonas = st.sidebar.multiselect("Zona", sorted(df["zona"].dropna().unique()))
    meses = st.sidebar.multiselect(
        "Mes",
        sorted(df["mes"].dropna().unique()),
        format_func=lambda mes: nombresMeses.get(int(mes), str(mes)),
    )
    clases = st.sidebar.multiselect("Clase", sorted(df["clase"].dropna().unique()))
    causas = st.sidebar.multiselect("Causa", sorted(df["causa"].dropna().unique()))
    return {"zona": zonas, "mes": meses, "clase": clases, "causa": causas}


def aplicarFiltros(df: pd.DataFrame, filtros: dict) -> pd.DataFrame:
    """Filtra el DataFrame con las opciones de la barra lateral."""
    resultado = df
    for columna, opciones in filtros.items():
        if opciones:
            resultado = resultado[resultado[columna].isin(opciones)]
    return resultado


def formatearTablaEscenarios(escenarios: list[EscenarioCritico]) -> pd.DataFrame:
    """Convierte escenarios críticos en una tabla con encabezados legibles."""
    tabla = pd.DataFrame([escenario.aDiccionario() for escenario in escenarios])
    if tabla.empty:
        return tabla
    tabla = tabla.drop(columns=["claveHash"])
    return tabla.rename(
        columns={
            "zona": "Zona",
            "dia": "Día",
            "franja": "Franja",
            "clase": "Clase",
            "causa": "Causa",
            "totalSiniestros": "Siniestros",
            "totalFallecidos": "Fallecidos",
            "totalLesionados": "Lesionados",
            "igvPromedio": "IGV promedio",
            "igvAcumulado": "IGV acumulado",
            "nivelAlerta": "Nivel de alerta",
            "costoAgentes": "Agentes requeridos",
        }
    )


def formatearTablaCantones(estadisticas: list[EstadisticasCanton]) -> pd.DataFrame:
    """Convierte estadísticas cantonales en una tabla con encabezados legibles."""
    tabla = pd.DataFrame([item.aDiccionario() for item in estadisticas])
    if tabla.empty:
        return tabla
    return tabla.rename(
        columns={
            "cantonCodigo": "Código",
            "canton": "Cantón",
            "provincia": "Provincia",
            "siniestros": "Siniestros",
            "vehiculos": "Vehículos",
            "tasaPorDiezMil": "Tasa por 10,000 vehículos",
            "fallecidos": "Fallecidos",
            "lesionados": "Lesionados",
            "igvPromedio": "IGV promedio",
        }
    )


def mostrarTablaEscenarios(tabla: pd.DataFrame) -> None:
    """Muestra la tabla de escenarios con la columna de alerta coloreada."""
    if tabla.empty:
        st.info("No hay escenarios con los filtros seleccionados.")
        return
    estilo = tabla.style
    # Styler.map reemplaza a applymap en versiones nuevas de pandas
    aplicarEstilo = getattr(estilo, "map", None) or estilo.applymap
    estilo = aplicarEstilo(estiloNivel, subset=["Nivel de alerta"])
    st.dataframe(estilo, use_container_width=True, hide_index=True)
