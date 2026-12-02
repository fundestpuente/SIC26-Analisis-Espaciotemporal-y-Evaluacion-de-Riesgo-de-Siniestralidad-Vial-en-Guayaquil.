"""Exporta los reportes ejecutivos de VíaSegura GYE."""

import csv
import json
from dataclasses import fields
from pathlib import Path

from viasegura.configuracion import asegurarCarpetasSalida, rutaReportes
from viasegura.modelos import EscenarioCritico, EstadisticasCanton


def escribirCsv(ruta: Path, registros: list, modelo: type) -> None:
    """Escribe encabezados incluso cuando el reporte no tiene filas."""
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=[campo.name for campo in fields(modelo)])
        escritor.writeheader()
        escritor.writerows(registro.aDiccionario() for registro in registros)


def escribirJson(ruta: Path, contenido: dict) -> None:
    """Conserva los caracteres en español y exige JSON válido."""
    with ruta.open("w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, ensure_ascii=False, indent=2, allow_nan=False)
        archivo.write("\n")


def exportarReportes(
    escenarios: list[EscenarioCritico],
    rankingCantonal: list[EstadisticasCanton],
    comparativaOperativos: dict,
    kpisGuayaquil: dict,
    kpisEcuador: dict,
    auditoriaLimpieza: dict,
    comparativaBusquedas: dict,
) -> dict[str, Path]:
    """Guarda los resultados calculados y devuelve sus rutas para el CLI y el panel."""
    asegurarCarpetasSalida()
    rutas = {
        "escenarios": rutaReportes / "top_escenarios_guayaquil.csv",
        "ranking": rutaReportes / "ranking_cantonal_tasa_2024.csv",
        "operativos": rutaReportes / "plan_operativos_optimo_gye.json",
        "resumen": rutaReportes / "resumen_ejecutivo_viasegura.json",
    }
    escribirCsv(rutas["escenarios"], escenarios, EscenarioCritico)
    escribirCsv(rutas["ranking"], rankingCantonal, EstadisticasCanton)
    escribirJson(rutas["operativos"], comparativaOperativos)
    escribirJson(rutas["resumen"], {
        "guayaquil": kpisGuayaquil,
        "ecuador": kpisEcuador,
        "auditoriaLimpieza": auditoriaLimpieza,
        "comparativaBusquedas": comparativaBusquedas,
    })
    return rutas
