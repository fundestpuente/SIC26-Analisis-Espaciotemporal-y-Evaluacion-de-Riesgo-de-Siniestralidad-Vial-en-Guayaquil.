"""Pre-agrega el parque automotor INEC 2024 por cantón (163 MB → ~15 KB).

Uso:
    python scripts/generarParqueCantonal.py

Lee únicamente las columnas de provincia y cantón del .sav de vehículos matriculados
(se debe colocar la copia local en ``data/raw/``) y guarda
``data/processed/parque_automotor_cantonal_2024.csv``, que sí se versiona en GitHub.
"""

import sys
from pathlib import Path

import pandas as pd
import pyreadstat

# Permite ejecutar el script directamente sin instalar el paquete
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from viasegura.configuracion import (  # noqa: E402
    asegurarCarpetasSalida,
    codigoCantonGuayaquil,
    codigoCantonQuito,
    rutaParqueCantonalCsv,
    rutaVehiculosSav,
)
from viasegura.limpieza import normalizarCodigo, normalizarEtiqueta, sinTildes  # noqa: E402

# Totales oficiales de control (README del proyecto)
totalNacionalEsperado = 3_138_562
controlesCantonales = {codigoCantonGuayaquil: 495_692, codigoCantonQuito: 599_067}


def resolverColumna(columnas: list[str], prefijo: str) -> str:
    """Busca la columna cuyo nombre empieza por ``prefijo`` ignorando mayúsculas y tildes.

    El .sav del INEC trae ``Provincia`` y ``Canton``; se acepta también ``PROVINCI``/``CANTON``.
    """
    for columna in columnas:
        if sinTildes(columna).startswith(sinTildes(prefijo)):
            return columna
    raise KeyError(f"No se encontró una columna que empiece por '{prefijo}' en {columnas}")


def construirParqueCantonal(rutaSav: Path = rutaVehiculosSav) -> pd.DataFrame:
    """Devuelve el parque automotor agrupado por cantón con etiquetas limpias."""
    _, metadatos = pyreadstat.read_sav(str(rutaSav), metadataonly=True)
    columnaProvincia = resolverColumna(metadatos.column_names, "PROVINCI")
    columnaCanton = resolverColumna(metadatos.column_names, "CANTON")

    # Solo 2 de las 12 columnas: tarda ~1 s y no agota la RAM
    vehiculos, metadatos = pyreadstat.read_sav(
        str(rutaSav),
        apply_value_formats=False,
        usecols=[columnaProvincia, columnaCanton],
    )

    etiquetasProvincia = {
        normalizarCodigo(codigo).zfill(2): normalizarEtiqueta(etiqueta)
        for codigo, etiqueta in metadatos.variable_value_labels[columnaProvincia].items()
    }
    etiquetasCanton = {
        normalizarCodigo(codigo).zfill(4): normalizarEtiqueta(etiqueta)
        for codigo, etiqueta in metadatos.variable_value_labels[columnaCanton].items()
    }

    vehiculos[columnaProvincia] = vehiculos[columnaProvincia].astype(str).str.strip().str.zfill(2)
    vehiculos[columnaCanton] = vehiculos[columnaCanton].astype(str).str.strip().str.zfill(4)

    parque = (
        vehiculos.groupby([columnaCanton, columnaProvincia])
        .size()
        .reset_index(name="totalVehiculos")
        .rename(columns={columnaCanton: "codigoCanton", columnaProvincia: "codigoProvincia"})
    )
    parque["canton"] = parque["codigoCanton"].map(etiquetasCanton)
    parque["provincia"] = parque["codigoProvincia"].map(etiquetasProvincia)

    sinEtiqueta = parque[parque["canton"].isna() | parque["provincia"].isna()]
    if not sinEtiqueta.empty:
        raise ValueError(f"Códigos sin etiqueta en el catálogo:\n{sinEtiqueta}")

    columnas = ["codigoCanton", "canton", "codigoProvincia", "provincia", "totalVehiculos"]
    return parque[columnas].sort_values("codigoCanton").reset_index(drop=True)


def verificarControles(parque: pd.DataFrame) -> None:
    """Comprueba los totales oficiales documentados (Guayaquil, Quito y nacional)."""
    total = int(parque["totalVehiculos"].sum())
    assert total == totalNacionalEsperado, f"Total nacional {total:,} ≠ {totalNacionalEsperado:,}"
    for codigo, esperado in controlesCantonales.items():
        obtenido = int(parque.loc[parque["codigoCanton"] == codigo, "totalVehiculos"].iloc[0])
        assert obtenido == esperado, f"Cantón {codigo}: {obtenido:,} ≠ {esperado:,}"


def main() -> None:
    if not rutaVehiculosSav.exists():
        sys.exit(
            f"No se encontró {rutaVehiculosSav.name}.\n"
            f"Colócalo en {rutaVehiculosSav.parent} (no se versiona por superar 100 MB)."
        )

    asegurarCarpetasSalida()
    parque = construirParqueCantonal()
    verificarControles(parque)
    parque.to_csv(rutaParqueCantonalCsv, index=False, encoding="utf-8")

    print(f"Cantones: {len(parque)} | Vehículos: {parque['totalVehiculos'].sum():,}")
    print(f"Guardado en: {rutaParqueCantonalCsv}")


if __name__ == "__main__":
    main()
