"""Motor de cálculo del Índice de Gravedad Vial (IGV) de VíaSegura GYE.

Flujo del módulo:
    1. Calcula el IGV crudo (igvSinNormalizar) de cada siniestro con los pesos
       oficiales de configuracion.py.
    2. Escala el IGV a una puntuación de 0 a 100 con MinMaxScaler (scikit-learn).
    3. Clasifica cada siniestro en el semáforo de riesgo (Bajo, Moderado, Alto, Crítico).
    4. Calcula las tasas de siniestralidad por cada 10,000 vehículos (cantonal y nacional).
    5. Convierte los resultados en objetos POO de modelos.py (Siniestro y EstadisticasCanton).
"""

import pandas as pd
from sklearn.preprocessing import MinMaxScaler

from viasegura.configuracion import pesoFallecido, pesoLesionado, pesosCausa, pesosClase
from viasegura.modelos import EstadisticasCanton, Siniestro, clasificarNivelRiesgo

# Las tasas se expresan por cada 10,000 vehículos matriculados
factorTasa = 10000

# Columnas que el motor agrega al DataFrame de siniestros
columnasIgv = ("igvSinNormalizar", "puntuacionIgv", "nivelRiesgo")

# Columnas mínimas que debe traer el DataFrame limpio (contrato de limpieza.py)
columnasRequeridasIgv = ("numeroFallecidos", "numeroLesionados", "clase", "causa")

# Columnas de salida de calcularTasasCantonales (mismos nombres que EstadisticasCanton)
columnasTasas = (
    "cantonCodigo",
    "canton",
    "provincia",
    "siniestros",
    "vehiculos",
    "tasaPorDiezMil",
    "fallecidos",
    "lesionados",
    "igvPromedio",
)


# Funciones auxiliares


def _verificarColumnas(
    df: pd.DataFrame, columnas: tuple[str, ...], origen: str
) -> None:
    """Lanza un error claro si al DataFrame le faltan columnas obligatorias."""
    faltantes = [columna for columna in columnas if columna not in df.columns]
    if faltantes:
        raise ValueError(f"A {origen} le faltan las columnas obligatorias: {faltantes}")


def _aEntero(valor) -> int:
    """Convierte códigos numéricos que pueden venir como texto o decimal ('2', 2.0) a entero."""
    return int(float(valor))


def _normalizarCodigoCanton(serie: pd.Series) -> pd.Series:
    """Asegura códigos cantonales de 4 dígitos en texto (901, '901' o 901.0 -> '0901')."""
    return serie.astype(str).str.split(".").str[0].str.zfill(4)


def _calcularTasa(siniestros: float, vehiculos: float) -> float | None:
    """Calcula la tasa por cada 10,000 vehículos; devuelve None si no hay vehículos."""
    if pd.isna(vehiculos) or vehiculos <= 0:
        return None
    return round((siniestros / vehiculos) * factorTasa, 2)


# Cálculo del IGV


def calcularIgvSinNormalizar(
    fallecidos: int, lesionados: int, clase: str, causa: str
) -> float:
    """Calcula el IGV crudo de un siniestro con la fórmula oficial de VíaSegura GYE.

    igvSinNormalizar = (pesoFallecido * fallecidos) + (pesoLesionado * lesionados)
                       + pesoClase + pesoCausa
    """
    if clase not in pesosClase:
        raise ValueError(f"La clase '{clase}' no tiene peso definido en pesosClase")
    if causa not in pesosCausa:
        raise ValueError(f"La causa '{causa}' no tiene peso definido en pesosCausa")

    return float(
        (pesoFallecido * fallecidos)
        + (pesoLesionado * lesionados)
        + pesosClase[clase]
        + pesosCausa[causa]
    )


def validarEtiquetasPesos(df: pd.DataFrame) -> None:
    """Verifica que todas las clases y causas del DataFrame tengan un peso configurado.

    Evita que una etiqueta mal escrita (por ejemplo, con doble espacio) reciba
    peso 0 sin que nadie lo note. Si hay etiquetas desconocidas, lanza ValueError
    indicando cuáles son.
    """
    _verificarColumnas(df, ("clase", "causa"), "el DataFrame de siniestros")

    if df["clase"].isna().any() or df["causa"].isna().any():
        raise ValueError("Hay siniestros sin clase o sin causa (valores nulos)")

    clasesDesconocidas = sorted(
        {str(clase) for clase in df["clase"].unique() if clase not in pesosClase}
    )
    causasDesconocidas = sorted(
        {str(causa) for causa in df["causa"].unique() if causa not in pesosCausa}
    )

    if clasesDesconocidas or causasDesconocidas:
        raise ValueError(
            "Etiquetas sin peso en configuracion.py -> "
            f"clases: {clasesDesconocidas} | causas: {causasDesconocidas}"
        )


def aplicarMotorIgv(dfSiniestros: pd.DataFrame) -> pd.DataFrame:
    """Agrega igvSinNormalizar, puntuacionIgv (0 a 100) y nivelRiesgo a cada siniestro.

    Importante: se debe aplicar sobre el DataFrame NACIONAL completo, antes de
    filtrar Guayaquil, para que la escala 0-100 sea comparable entre cantones.

    Casos especiales:
        * DataFrame vacío: devuelve las tres columnas nuevas vacías.
        * Todos los IGV iguales: MinMaxScaler asigna puntuacionIgv = 0.0 a todos.

    No modifica el DataFrame recibido; trabaja sobre una copia.
    """
    dfIgv = dfSiniestros.copy()

    if dfIgv.empty:
        dfIgv["igvSinNormalizar"] = pd.Series(dtype="float64")
        dfIgv["puntuacionIgv"] = pd.Series(dtype="float64")
        dfIgv["nivelRiesgo"] = pd.Series(dtype="object")
        return dfIgv

    _verificarColumnas(dfIgv, columnasRequeridasIgv, "el DataFrame de siniestros")
    validarEtiquetasPesos(dfIgv)

    # 1. IGV crudo: se reutiliza la fórmula oficial para cada registro
    dfIgv["igvSinNormalizar"] = [
        calcularIgvSinNormalizar(fallecidos, lesionados, clase, causa)
        for fallecidos, lesionados, clase, causa in zip(
            dfIgv["numeroFallecidos"],
            dfIgv["numeroLesionados"],
            dfIgv["clase"],
            dfIgv["causa"],
        )
    ]

    # 2. Escalamiento Min-Max a [0, 100]
    escalador = MinMaxScaler(feature_range=(0, 100))
    valoresEscalados = escalador.fit_transform(dfIgv[["igvSinNormalizar"]])
    dfIgv["puntuacionIgv"] = valoresEscalados[:, 0].clip(0.0, 100.0).round(2)

    # 3. Semáforo de riesgo con la función oficial de modelos.py
    dfIgv["nivelRiesgo"] = dfIgv["puntuacionIgv"].map(clasificarNivelRiesgo)

    return dfIgv


def convertirASiniestros(dfIgv: pd.DataFrame) -> list[Siniestro]:
    """Convierte el DataFrame procesado por aplicarMotorIgv en una lista de objetos Siniestro.

    El índice del DataFrame se usa como idRegistro, de modo que cada objeto
    conserva la referencia a su fila original aunque luego se filtre por cantón.
    """
    _verificarColumnas(
        dfIgv,
        (
            "cantonCodigo",
            "canton",
            "zona",
            "mes",
            "dia",
            "horaCodigo",
            "franja",
            "clase",
            "causa",
            "numeroFallecidos",
            "numeroLesionados",
        ),
        "el DataFrame de siniestros",
    )
    if "puntuacionIgv" not in dfIgv.columns:
        raise ValueError("Primero aplica aplicarMotorIgv() para calcular el IGV")

    siniestros: list[Siniestro] = []
    for idRegistro, fila in zip(dfIgv.index, dfIgv.to_dict("records")):
        siniestros.append(
            Siniestro(
                idRegistro=int(idRegistro),
                cantonCodigo=str(fila["cantonCodigo"]),
                canton=str(fila["canton"]),
                zona=str(fila["zona"]),
                mes=_aEntero(fila["mes"]),
                dia=str(fila["dia"]),
                hora=_aEntero(fila["horaCodigo"]),
                franja=str(fila["franja"]),
                clase=str(fila["clase"]),
                causa=str(fila["causa"]),
                fallecidos=_aEntero(fila["numeroFallecidos"]),
                lesionados=_aEntero(fila["numeroLesionados"]),
                igvSinNormalizar=float(fila["igvSinNormalizar"]),
                puntuacionIgv=float(fila["puntuacionIgv"]),
                nivelRiesgo=str(fila["nivelRiesgo"]),
                provincia=str(fila.get("provincia", "")),
            )
        )
    return siniestros


# Tasas por cada 10,000 vehículos


def calcularTasasCantonales(
    dfSiniestros: pd.DataFrame, dfParque: pd.DataFrame
) -> pd.DataFrame:
    """Cruza siniestros con el parque automotor y calcula la tasa por cada 10,000 vehículos.

    Entradas (contrato de ingesta.py / limpieza.py):
        * dfSiniestros: cantonCodigo, numeroFallecidos, numeroLesionados
          (opcionales: canton, provincia, puntuacionIgv).
        * dfParque: codigoCanton, canton, provincia, totalVehiculos.

    Salida: una fila por cantón, ordenada por cantonCodigo (lista para búsqueda
    binaria), con las columnas de EstadisticasCanton. Se conservan los cantones
    sin siniestros (tasa 0.0). Si un cantón no tiene vehículos, su tasa es None:
    no se inventan tasas.
    """
    _verificarColumnas(
        dfSiniestros,
        ("cantonCodigo", "numeroFallecidos", "numeroLesionados"),
        "el DataFrame de siniestros",
    )
    _verificarColumnas(
        dfParque,
        ("codigoCanton", "canton", "provincia", "totalVehiculos"),
        "el DataFrame del parque automotor",
    )

    # 1. Agregar siniestros por cantón
    dfBase = dfSiniestros.copy()
    dfBase["cantonCodigo"] = _normalizarCodigoCanton(dfBase["cantonCodigo"])

    agregaciones = {
        "siniestros": ("cantonCodigo", "size"),
        "fallecidos": ("numeroFallecidos", "sum"),
        "lesionados": ("numeroLesionados", "sum"),
    }
    if "puntuacionIgv" in dfBase.columns:
        agregaciones["igvPromedio"] = ("puntuacionIgv", "mean")
    if "canton" in dfBase.columns:
        agregaciones["cantonSiniestros"] = ("canton", "first")
    if "provincia" in dfBase.columns:
        agregaciones["provinciaSiniestros"] = ("provincia", "first")

    dfConteos = dfBase.groupby("cantonCodigo", as_index=False).agg(**agregaciones)

    # 2. Preparar el parque automotor con los nombres de EstadisticasCanton
    dfVehiculos = dfParque.rename(
        columns={"codigoCanton": "cantonCodigo", "totalVehiculos": "vehiculos"}
    )[["cantonCodigo", "canton", "provincia", "vehiculos"]].copy()
    dfVehiculos["cantonCodigo"] = _normalizarCodigoCanton(dfVehiculos["cantonCodigo"])

    # 3. Unión externa: conserva cantones sin siniestros y cantones sin parque registrado
    dfTasas = dfVehiculos.merge(dfConteos, on="cantonCodigo", how="outer")

    # Si un cantón solo aparece en siniestros, se toma su nombre desde ahí
    if "cantonSiniestros" in dfTasas.columns:
        dfTasas["canton"] = dfTasas["canton"].fillna(dfTasas["cantonSiniestros"])
    if "provinciaSiniestros" in dfTasas.columns:
        dfTasas["provincia"] = dfTasas["provincia"].fillna(
            dfTasas["provinciaSiniestros"]
        )
    dfTasas["canton"] = dfTasas["canton"].fillna("")
    dfTasas["provincia"] = dfTasas["provincia"].fillna("")

    # 4. Cantones sin siniestros o sin vehículos registrados quedan en 0
    for columna in ("siniestros", "fallecidos", "lesionados", "vehiculos"):
        dfTasas[columna] = dfTasas[columna].fillna(0).astype(int)

    if "igvPromedio" in dfTasas.columns:
        dfTasas["igvPromedio"] = dfTasas["igvPromedio"].fillna(0.0).round(2)
    else:
        dfTasas["igvPromedio"] = 0.0

    # 5. Tasa por cada 10,000 vehículos
    dfTasas["tasaPorDiezMil"] = pd.Series(
        [
            _calcularTasa(siniestros, vehiculos)
            for siniestros, vehiculos in zip(
                dfTasas["siniestros"], dfTasas["vehiculos"]
            )
        ],
        index=dfTasas.index,
        dtype="object",
    )

    dfTasas = dfTasas.sort_values("cantonCodigo").reset_index(drop=True)
    return dfTasas[list(columnasTasas)]


def calcularTasaNacional(dfSiniestros: pd.DataFrame, dfParque: pd.DataFrame) -> float:
    """Calcula la tasa nacional de siniestros por cada 10,000 vehículos"""
    _verificarColumnas(
        dfParque, ("totalVehiculos",), "el DataFrame del parque automotor"
    )

    totalVehiculos = int(dfParque["totalVehiculos"].sum())
    if totalVehiculos <= 0:
        raise ValueError(
            "El parque automotor no tiene vehículos; no se puede calcular la tasa"
        )

    return round((len(dfSiniestros) / totalVehiculos) * factorTasa, 2)


def convertirAEstadisticasCanton(dfTasas: pd.DataFrame) -> list[EstadisticasCanton]:
    """Convierte la salida de calcularTasasCantonales en objetos EstadisticasCanton.

    La lista conserva el orden del DataFrame (por cantonCodigo), lista para
    buscarCantonBinaria. Las tasas faltantes se mantienen como None.
    """
    _verificarColumnas(dfTasas, columnasTasas, "el DataFrame de tasas cantonales")

    estadisticas: list[EstadisticasCanton] = []
    for fila in dfTasas.to_dict("records"):
        tasa = fila["tasaPorDiezMil"]
        estadisticas.append(
            EstadisticasCanton(
                cantonCodigo=str(fila["cantonCodigo"]),
                canton=str(fila["canton"]),
                provincia=str(fila["provincia"]),
                siniestros=int(fila["siniestros"]),
                vehiculos=int(fila["vehiculos"]),
                tasaPorDiezMil=None if pd.isna(tasa) else float(tasa),
                fallecidos=int(fila["fallecidos"]),
                lesionados=int(fila["lesionados"]),
                igvPromedio=float(fila["igvPromedio"]),
            )
        )
    return estadisticas
