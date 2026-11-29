"""Configuración centralizada y parámetros de VíaSegura GYE."""

from pathlib import Path

# Rutas base del proyecto (calculadas desde la ubicación de este archivo)
rutaRaiz = Path(__file__).resolve().parents[2]
rutaDatosCrudos = rutaRaiz / "data" / "raw"
rutaDatosProcesados = rutaRaiz / "data" / "processed"
rutaFiguras = rutaRaiz / "outputs" / "figures"
rutaReportes = rutaRaiz / "outputs" / "reports"

# Archivos de datos principales (INEC - ESTRA 2024)
rutaSiniestrosSav = rutaDatosCrudos / "2024_BDD_SINIESTROS_TRÁNSITO.sav"
rutaVehiculosSav = rutaDatosCrudos / "2024_BDD_VEHÍCULOS_MATRICULADOS.sav"
rutaMetadatosJson = rutaDatosCrudos / "ECU-INEC-CGTPE-DECON-GESE-ESTRA-2024-v1.3.json"
rutaParqueCantonalCsv = rutaDatosProcesados / "parque_automotor_cantonal_2024.csv"
rutaSiniestrosLimpiosCsv = rutaDatosProcesados / "siniestros_limpios_2024.csv"

# Códigos geográficos de referencia (INEC)
codigoProvinciaGuayas = "09"
codigoCantonGuayaquil = "0901"
codigoCantonQuito = "1701"
codigosGranGuayaquil = ("0901", "0907", "0906")  # Guayaquil, Durán y Daule

# Agrupación de las 24 horas en 5 franjas operativas (turnos ATM / CTE)
franjasHorarias = {
    "Madrugada": (0, 5),
    "Pico Mañana": (6, 9),
    "Valle Día": (10, 14),
    "Pico Tarde": (15, 18),
    "Noche Crítica": (19, 23),
}

diasFinDeSemana = ("SÁBADO", "DOMINGO")

# Parámetros del Índice de Gravedad Vial (IGV) y análisis de escenarios
soporteMinimoDefecto = 5
pesoFallecido = 10.0
pesoLesionado = 3.0

pesosClase = {
    "ATROPELLOS": 3.0,
    "VOLCAMIENTOS": 3.0,
    "CHOQUES": 2.0,
    "ESTRELLAMIENTOS": 2.0,
    "PÉRDIDA DE PISTA": 2.0,
    "CAÍDA DE PASAJEROS": 1.5,
    "ROZAMIENTOS": 1.0,
    "OTROS": 1.0,
}

pesosCausa = {
    "EMBRIAGUEZ O DROGA": 2.5,
    "EXCESO VELOCIDAD": 2.0,
    "NO RESPETA LAS SEÑALES DE TRÁNSITO": 1.5,
    "MAL REBASAMIENTO INVADIR CARRIL": 1.5,
    "IMPERICIA E IMPRUDENCIA DEL CONDUCTOR": 1.0,
    "IMPRUDENCIA DEL PEATÓN": 1.0,
    "FACTORES CLIMÁTICOS": 0.5,
    "MAL ESTADO DE LA VÍA": 0.5,
    "DAÑOS MECÁNICOS": 0.5,
    "OTRAS CAUSAS": 0.5,
}

pesosIgv = {
    "fallecido": pesoFallecido,
    "lesionado": pesoLesionado,
    "clase": pesosClase,
    "causa": pesosCausa,
}

# Semáforo de riesgo para puntuación IGV normalizada (0 a 100)
limitesSemaforo = {
    "Bajo": (0.0, 25.0),
    "Moderado": (25.0, 50.0),
    "Alto": (50.0, 75.0),
    "Crítico": (75.0, 100.0),
}

coloresSemaforo = {
    "Bajo": "#2E7D32",
    "Moderado": "#F9A825",
    "Alto": "#EF6C00",
    "Crítico": "#C62828",
}

# Parámetros para estructuras de datos y optimizador de operativos
tamanoTablaHashDefecto = 1009
presupuestoAgentesDefecto = 20

costoAgentesPorFranja = {
    "Madrugada": 3,
    "Pico Mañana": 2,
    "Valle Día": 2,
    "Pico Tarde": 3,
    "Noche Crítica": 4,
}


def asegurarCarpetasSalida() -> None:
    """Crea las carpetas de datos procesados y salidas si aún no existen."""
    for carpeta in (rutaDatosProcesados, rutaFiguras, rutaReportes):
        carpeta.mkdir(parents=True, exist_ok=True)
