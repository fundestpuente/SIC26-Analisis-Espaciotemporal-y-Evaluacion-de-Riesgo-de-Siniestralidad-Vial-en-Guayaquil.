"""Ingesta de los microdatos INEC (SPSS .sav), catálogos oficiales y parque automotor."""

import json
import warnings
from pathlib import Path

import pandas as pd
import pyreadstat

from viasegura.configuracion import (
    rutaMetadatosJson,
    rutaParqueCantonalCsv,
    rutaSiniestrosSav,
)
from viasegura.limpieza import normalizarCodigo, normalizarEtiqueta, sinTildes

# Identificador del archivo de siniestros dentro del diccionario oficial del INEC
idArchivoSiniestrosJson = "F53"


def cargarCatalogosJson(rutaJson: Path = rutaMetadatosJson) -> dict[str, dict[str, str]]:
    """Lee el diccionario oficial JSON y devuelve {variable: {código: etiqueta limpia}}."""
    with open(rutaJson, encoding="utf-8") as archivo:
        metadatos = json.load(archivo)

    catalogos: dict[str, dict[str, str]] = {}
    for variable in metadatos["variables"]:
        if variable.get("file_id") != idArchivoSiniestrosJson:
            continue
        categorias = variable.get("var_catgry") or []
        if categorias:
            catalogos[variable["name"]] = {
                normalizarCodigo(categoria["value"]): normalizarEtiqueta(categoria["labl"])
                for categoria in categorias
            }
    return catalogos


def validarCatalogosContraJson(
    valueLabels: dict[str, dict[str, str]],
    catalogosJson: dict[str, dict[str, str]],
) -> list[str]:
    """Compara los catálogos del .sav con el JSON oficial y devuelve las diferencias.

    Los códigos deben coincidir exactamente; las etiquetas se comparan ya normalizadas.
    """
    jsonPorNombre = {sinTildes(nombre): etiquetas for nombre, etiquetas in catalogosJson.items()}
    diferencias: list[str] = []

    for variable, etiquetasSav in valueLabels.items():
        etiquetasJson = jsonPorNombre.get(sinTildes(variable))
        if etiquetasJson is None:
            diferencias.append(f"{variable}: no existe en el JSON oficial")
            continue

        codigosSav = set(etiquetasSav)
        codigosJson = set(etiquetasJson)
        if codigosSav != codigosJson:
            diferencias.append(
                f"{variable}: códigos distintos "
                f"(solo .sav: {sorted(codigosSav - codigosJson)}, "
                f"solo JSON: {sorted(codigosJson - codigosSav)})"
            )
        for codigo in codigosSav & codigosJson:
            if normalizarEtiqueta(etiquetasSav[codigo]) != etiquetasJson[codigo]:
                diferencias.append(
                    f"{variable}[{codigo}]: '{etiquetasSav[codigo]}' ≠ '{etiquetasJson[codigo]}'"
                )
    return diferencias


def cargarSiniestrosSav(
    rutaSav: Path = rutaSiniestrosSav,
    rutaJson: Path = rutaMetadatosJson,
) -> tuple[pd.DataFrame, dict]:
    """Lee el .sav de siniestros conservando los códigos y devuelve (DataFrame, catálogos).

    El DataFrame es el crudo (códigos como '0901', '1', '2'...). Los catálogos son los
    ``value_labels`` del .sav ({variable: {código: etiqueta}}), validados contra el JSON oficial.
    """
    df, metadatos = pyreadstat.read_sav(str(rutaSav), apply_value_formats=False)

    catalogos = {
        variable: {normalizarCodigo(codigo): etiqueta for codigo, etiqueta in etiquetas.items()}
        for variable, etiquetas in metadatos.variable_value_labels.items()
    }

    if Path(rutaJson).exists():
        diferencias = validarCatalogosContraJson(catalogos, cargarCatalogosJson(rutaJson))
        if diferencias:
            warnings.warn(
                "Diferencias entre el .sav y el JSON oficial del INEC:\n  " + "\n  ".join(diferencias),
                stacklevel=2,
            )
    else:
        warnings.warn(f"No se encontró el JSON oficial en {rutaJson}; se omite la validación.")

    return df, catalogos


def cargarParqueCantonal(rutaCsv: Path = rutaParqueCantonalCsv) -> pd.DataFrame:
    """Carga el parque automotor por cantón con ``codigoCanton`` como texto de 4 dígitos."""
    df = pd.read_csv(
        rutaCsv,
        dtype={"codigoCanton": str, "codigoProvincia": str},
        encoding="utf-8",
    )
    df["codigoCanton"] = df["codigoCanton"].str.strip().str.zfill(4)
    df["codigoProvincia"] = df["codigoProvincia"].str.strip().str.zfill(2)
    return df
