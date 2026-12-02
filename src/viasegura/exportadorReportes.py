francisco. pytest.ini y las tres pruebas ya están en el repositorio.
Para completar la entrega, ejecuta python ejecutarProyecto.py desde la carpeta del proyecto con esa rama. Comprueba que salgan cuatro archivos en outputs/reports/, registra los resultados en README.md y retira tests/.gitkeep en la misma rama. La ejecución completa con los datos del proyecto queda por verificar.
Abre Pull requests → New pull request. Elige base main y compare fix/qa-reportes-francisco, y pulsa Create pull request para que el líder revise los cambios.

exportadorReportes.py
Código




"""Exporta los reportes ejecutivos de VíaSegura GYE."""

import csv
import json
from dataclasses import fields
from pathlib import Path

from viasegura.configuracion import asegurarCarpetasSalida, codigoCantonGuayaquil, rutaReportes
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
    topEscenarios: list[EscenarioCritico],
    rankingCantonal: list[EstadisticasCanton],
    comparacionOptimizadores: dict,
    auditoria: dict,
    comparativaBusquedas: dict,
    tasaNacional: float,
) -> list[Path]:
    """Guarda los cuatro reportes y devuelve sus rutas."""
    asegurarCarpetasSalida()
    rutas = {
        "escenarios": rutaReportes / "top_escenarios_guayaquil.csv",
        "ranking": rutaReportes / "ranking_cantonal_tasa_2024.csv",
        "operativos": rutaReportes / "plan_operativos_optimo_gye.json",
        "resumen": rutaReportes / "resumen_ejecutivo_viasegura.json",
    }
    rankingPorTasa = sorted(
        rankingCantonal,
        key=lambda canton: (
            canton.tasaPorDiezMil is None,
            -(canton.tasaPorDiezMil or 0),
            canton.cantonCodigo,
        ),
    )
    guayaquil = next(
        (canton.aDiccionario() for canton in rankingCantonal
         if canton.cantonCodigo == codigoCantonGuayaquil),
        None,
    )
    escribirCsv(rutas["escenarios"], topEscenarios, EscenarioCritico)
    escribirCsv(rutas["ranking"], rankingPorTasa, EstadisticasCanton)
    escribirJson(rutas["operativos"], comparacionOptimizadores)
    escribirJson(rutas["resumen"], {
        "guayaquil": guayaquil,
        "ecuador": {
            "siniestros": auditoria["registrosValidos"],
            "vehiculos": sum(canton.vehiculos for canton in rankingCantonal),
            "fallecidos": auditoria["totalFallecidos"],
            "lesionados": auditoria["totalLesionados"],
            "tasaPorDiezMil": tasaNacional,
        },
        "auditoriaLimpieza": auditoria,
        "comparativaBusquedas": comparativaBusquedas,
    })
    return list(rutas.values())
