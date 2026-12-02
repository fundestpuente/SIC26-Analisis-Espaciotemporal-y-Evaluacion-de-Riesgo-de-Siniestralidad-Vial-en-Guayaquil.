"""Limpieza, normalización y validación de los microdatos INEC de VíaSegura GYE."""

import re
import unicodedata

import pandas as pd

from viasegura.configuracion import diasFinDeSemana, franjasHorarias

# Correcciones explícitas de palabras que el INEC entrega partidas o mal escritas.
# Se aplican sobre texto en mayúsculas, como respaldo del reparador automático.
correccionesPalabras = {
    "RÍ OS": "RÍOS",
    "SÁ BADO": "SÁBADO",
    "GALÁ PAGOS": "GALÁPAGOS",
    "TSÁ CHILAS": "TSÁCHILAS",
    "MECÁ NICOS": "MECÁNICOS",
    "CLIMÁ TICOS": "CLIMÁTICOS",
    "GIRÖN": "GIRÓN",
    "LOSSACHAS": "LOS SACHAS",
    "LOSBANCOS": "LOS BANCOS",
}

# Marcadores típicos del doble codificado UTF-8 interpretado como Latin-1/cp1252
marcadoresMojibake = ("Ã", "Â", "â€")

# Una secuencia de 2 bytes UTF-8 mal leída: carácter líder (Ã/Â) + carácter de continuación.
# El espacio se admite como continuación porque Á (C3 81) pierde el byte 0x81 en muchos lectores.
patronSecuenciaCorrupta = re.compile(r"([ÃÂ])([\x80-\xbf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013\u2014\u2018-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122 ])")

columnasOriginales = {
    "PROVINCIA": "provinciaCodigo",
    "CANTÓN": "cantonCodigo",
    "CANTON": "cantonCodigo",
    "MES": "mes",
    "DIA": "diaCodigo",
    "HORA": "horaCodigo",
    "ZONA": "zonaCodigo",
    "NUM_FALLECIDO": "numeroFallecidos",
    "NUM_LESIONADO": "numeroLesionados",
    "TOTAL_VICTIMAS": "totalVictimas",
    "CLASE": "claseCodigo",
    "CAUSA": "causaCodigo",
}

# Variable del catálogo (nombre en el .sav) → columna de etiqueta limpia
etiquetasPorColumna = {
    "provinciaCodigo": "provincia",
    "cantonCodigo": "canton",
    "diaCodigo": "dia",
    "zonaCodigo": "zona",
    "claseCodigo": "clase",
    "causaCodigo": "causa",
}


def _decodificarSecuencia(coincidencia: re.Match) -> str:
    """Convierte una secuencia corrupta de 2 caracteres en el carácter original."""
    lider, continuacion = coincidencia.group(1), coincidencia.group(2)
    if continuacion == " ":
        # Ã + espacio proviene de Á (C3 81) cuyo byte 0x81 se perdió
        return "Á" if lider == "Ã" else coincidencia.group(0)
    try:
        # cp1252 cubre “ ‰ š ‘ etc.; los bytes sin mapeo (0x81, 0x8D...) se leen como Latin-1
        try:
            byteContinuacion = continuacion.encode("cp1252")
        except UnicodeEncodeError:
            byteContinuacion = continuacion.encode("latin-1")
        return (lider.encode("latin-1") + byteContinuacion).decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return coincidencia.group(0)


def repararMojibake(texto: str) -> str:
    """Repara errores de codificación del INEC y espacios partidos dentro de las palabras.

    Ejemplos: ``CANTÃ“N`` → ``CANTÓN``, ``DÃ­a`` → ``Día``, ``LOS RÍ OS`` → ``LOS RÍOS``,
    ``SÁ BADO`` → ``SÁBADO``, ``TSÃ CHILAS`` → ``TSÁCHILAS``.
    """
    if not isinstance(texto, str):
        return texto

    resultado = texto
    if any(marcador in resultado for marcador in marcadoresMojibake):
        resultado = patronSecuenciaCorrupta.sub(_decodificarSecuencia, resultado)

    # Los catálogos del INEC traen controles C1 invisibles tras las tildes (RÍ\x8dOS, SÁ\x81BADO)
    resultado = re.sub(r"[\x80-\x9f]", "", resultado)

    # Colapsa espacios repetidos y quita extremos (ej. "IMPRUDENCIA  DEL PEATÓN")
    resultado = re.sub(r"\s+", " ", resultado).strip()

    # Respaldo por diccionario para palabras partidas por tildes
    for incorrecta, correcta in correccionesPalabras.items():
        resultado = re.sub(re.escape(incorrecta), correcta, resultado, flags=re.IGNORECASE)
    return resultado


def normalizarEtiqueta(texto: str) -> str:
    """Repara, pasa a mayúsculas y deja una etiqueta lista para usarse como clave."""
    return repararMojibake(str(texto)).upper()


def sinTildes(texto: str) -> str:
    """Devuelve el texto en mayúsculas y sin tildes, para comparar nombres de variables."""
    descompuesto = unicodedata.normalize("NFD", repararMojibake(texto).upper())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _construirDiccionarioEtiquetas(catalogos: dict, nombreVariable: str) -> dict:
    """Obtiene {código: etiqueta limpia} de una variable, tolerando CANTÓN/CANTON."""
    for variable, etiquetas in catalogos.items():
        if sinTildes(variable) == sinTildes(nombreVariable):
            return {
                normalizarCodigo(codigo): normalizarEtiqueta(etiqueta)
                for codigo, etiqueta in etiquetas.items()
            }
    raise KeyError(f"La variable '{nombreVariable}' no está en los catálogos del .sav")


def normalizarCodigo(codigo) -> str:
    """Convierte un código del catálogo a texto comparable ('9.0' → '9')."""
    if isinstance(codigo, float) and codigo.is_integer():
        return str(int(codigo))
    return str(codigo).strip()


def normalizarColumnas(df: pd.DataFrame, catalogos: dict) -> pd.DataFrame:
    """Renombra a camelCase, tipa las columnas y agrega las etiquetas limpias en mayúsculas.

    ``catalogos`` es el diccionario ``{variable: {código: etiqueta}}`` que entrega la ingesta.
    """
    # Los nombres de columna también pueden venir con mojibake
    renombres = {}
    for columna in df.columns:
        columnaLimpia = repararMojibake(columna).upper()
        if columnaLimpia in columnasOriginales:
            renombres[columna] = columnasOriginales[columnaLimpia]
    resultado = df.rename(columns=renombres).copy()

    faltantes = set(columnasOriginales.values()) - set(resultado.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas esperadas del INEC: {sorted(faltantes)}")

    # Tipado: códigos como texto, conteos como enteros
    resultado["provinciaCodigo"] = resultado["provinciaCodigo"].astype(str).str.strip().str.zfill(2)
    resultado["cantonCodigo"] = resultado["cantonCodigo"].astype(str).str.strip().str.zfill(4)
    for columna in ("diaCodigo", "zonaCodigo", "claseCodigo", "causaCodigo"):
        resultado[columna] = resultado[columna].map(normalizarCodigo)
    for columna in ("mes", "numeroFallecidos", "numeroLesionados", "totalVictimas"):
        resultado[columna] = pd.to_numeric(resultado[columna], errors="coerce").astype("Int64")
    resultado["horaCodigo"] = pd.to_numeric(resultado["horaCodigo"], errors="coerce").astype("Int64")

    # Etiquetas limpias. Los catálogos de provincia usan código sin ceros ('9'), se compara sin ceros
    variablesCatalogo = {
        "provinciaCodigo": "PROVINCIA",
        "cantonCodigo": "CANTÓN",
        "diaCodigo": "DIA",
        "zonaCodigo": "ZONA",
        "claseCodigo": "CLASE",
        "causaCodigo": "CAUSA",
    }
    for columnaCodigo, variable in variablesCatalogo.items():
        diccionario = _construirDiccionarioEtiquetas(catalogos, variable)
        codigos = resultado[columnaCodigo]
        if columnaCodigo == "provinciaCodigo":
            diccionario = {codigo.zfill(2): etiqueta for codigo, etiqueta in diccionario.items()}
        elif columnaCodigo == "cantonCodigo":
            diccionario = {codigo.zfill(4): etiqueta for codigo, etiqueta in diccionario.items()}
        resultado[etiquetasPorColumna[columnaCodigo]] = codigos.map(diccionario)

    return resultado


def asignarFranjaHoraria(hora: int) -> str:
    """Mapea una hora (0–23) a una de las 5 franjas operativas de ``franjasHorarias``."""
    if isinstance(hora, bool) or pd.isna(hora):
        raise ValueError("La hora no puede ser nula")
    horaEntera = int(hora)
    if horaEntera != hora or not 0 <= horaEntera <= 23:
        raise ValueError(f"Hora fuera de rango (0–23): {hora}")
    for franja, (horaInicio, horaFin) in franjasHorarias.items():
        if horaInicio <= horaEntera <= horaFin:
            return franja
    raise ValueError(f"La hora {hora} no pertenece a ninguna franja configurada")


def agregarFranjaYTipoDia(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega las columnas ``franja`` y ``tipoDia`` (Entre Semana / Fin de Semana)."""
    resultado = df.copy()
    # Los nulos se dejan como None para que validarRegistros los reporte en la auditoría
    resultado["franja"] = resultado["horaCodigo"].map(
        lambda hora: None if pd.isna(hora) else asignarFranjaHoraria(hora)
    )
    resultado["tipoDia"] = resultado["dia"].map(
        lambda dia: None
        if pd.isna(dia)
        else ("Fin de Semana" if dia in diasFinDeSemana else "Entre Semana")
    )
    return resultado


def validarRegistros(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Valida nulos, víctimas no negativas y consistencia de totales.

    Devuelve el DataFrame limpio (sin filas inválidas) y un reporte de auditoría.
    """
    columnasVictimas = ["numeroFallecidos", "numeroLesionados", "totalVictimas"]
    total = len(df)

    nulosPorColumna = {columna: int(df[columna].isna().sum()) for columna in df.columns}
    filasConNulos = df.isna().any(axis=1)

    filasNegativas = (df[columnasVictimas] < 0).any(axis=1).fillna(False)

    sumaVictimas = df["numeroFallecidos"] + df["numeroLesionados"]
    filasInconsistentes = (df["totalVictimas"] != sumaVictimas).fillna(False)

    filasInvalidas = filasConNulos | filasNegativas | filasInconsistentes
    dfLimpio = df.loc[~filasInvalidas].reset_index(drop=True)

    reporte = {
        "registrosEntrada": total,
        "registrosValidos": len(dfLimpio),
        "registrosDescartados": int(filasInvalidas.sum()),
        "nulosPorColumna": nulosPorColumna,
        "totalNulos": int(sum(nulosPorColumna.values())),
        "filasConVictimasNegativas": int(filasNegativas.sum()),
        "filasConTotalInconsistente": int(filasInconsistentes.sum()),
        "totalFallecidos": int(dfLimpio["numeroFallecidos"].sum()),
        "totalLesionados": int(dfLimpio["numeroLesionados"].sum()),
        "esValido": bool(len(dfLimpio) == total),
    }
    return dfLimpio, reporte


def prepararSiniestros(df: pd.DataFrame, catalogos: dict) -> tuple[pd.DataFrame, dict]:
    """Ejecuta la limpieza completa: normalizar columnas, franjas/tipo de día y validar.

    Es el punto de entrada que usa ``ejecutarProyecto.py`` como primer paso del flujo.
    """
    dfNormalizado = normalizarColumnas(df, catalogos)
    dfConFranjas = agregarFranjaYTipoDia(dfNormalizado)
    return validarRegistros(dfConFranjas)
