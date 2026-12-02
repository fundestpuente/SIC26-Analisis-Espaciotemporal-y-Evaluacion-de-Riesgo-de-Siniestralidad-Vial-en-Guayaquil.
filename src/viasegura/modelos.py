"""Modelos orientados a objetos (POO) del dominio de VíaSegura GYE."""

from dataclasses import asdict, dataclass, field

from viasegura.configuracion import (
    costoAgentesPorFranja,
    limitesSemaforo,
    soporteMinimoDefecto,
)


def clasificarNivelRiesgo(puntuacionIgv: float) -> str:
    """Clasifica una puntuación IGV (0 a 100) según el semáforo de riesgo."""
    for nivel, (limiteInferior, limiteSuperior) in limitesSemaforo.items():
        if limiteInferior <= puntuacionIgv <= limiteSuperior:
            return nivel
    return "Crítico" if puntuacionIgv > 100.0 else "Bajo"


@dataclass
class Siniestro:
    """Representa un registro validado de siniestro vial del INEC."""

    idRegistro: int
    cantonCodigo: str
    canton: str
    zona: str
    mes: int
    dia: str
    hora: int
    franja: str
    clase: str
    causa: str
    fallecidos: int
    lesionados: int
    igvSinNormalizar: float = 0.0
    puntuacionIgv: float = 0.0
    nivelRiesgo: str = "Bajo"
    provincia: str = ""

    def totalVictimas(self) -> int:
        """Devuelve la suma de personas fallecidas y lesionadas."""
        return self.fallecidos + self.lesionados

    def claveEscenario(self) -> str:
        """Genera la clave única del escenario espaciotemporal."""
        return f"{self.zona}|{self.dia}|{self.franja}|{self.clase}|{self.causa}"

    def aDiccionario(self) -> dict:
        """Convierte el siniestro en un diccionario estándar."""
        return asdict(self)


@dataclass
class EscenarioCritico:
    """Representa un escenario espaciotemporal agregado de riesgo vial."""

    zona: str
    dia: str
    franja: str
    clase: str
    causa: str
    claveHash: str
    totalSiniestros: int
    totalFallecidos: int
    totalLesionados: int
    igvPromedio: float
    igvAcumulado: float
    nivelAlerta: str
    costoAgentes: int = 2

    def aDiccionario(self) -> dict:
        """Convierte el escenario crítico en un diccionario para exportación."""
        return asdict(self)


@dataclass
class EstadisticasCanton:
    """Agrupa los indicadores de siniestralidad y parque automotor por cantón."""

    cantonCodigo: str
    canton: str
    provincia: str
    siniestros: int
    vehiculos: int
    tasaPorDiezMil: float | None
    fallecidos: int
    lesionados: int
    igvPromedio: float

    def aDiccionario(self) -> dict:
        """Convierte las estadísticas cantonales en un diccionario."""
        return asdict(self)


@dataclass
class PlanPreventivo:
    """Almacena el resultado de asignación óptima de operativos preventivos."""

    algoritmoUsado: str
    presupuestoAgentes: int
    escenariosCubiertos: list[EscenarioCritico] = field(default_factory=list)
    igvMitigadoTotal: float = 0.0
    porcentajeCobertura: float = 0.0

    def agentesUtilizados(self) -> int:
        """Calcula el total de agentes asignados en los escenarios cubiertos."""
        return sum(escenario.costoAgentes for escenario in self.escenariosCubiertos)

    def aDiccionario(self) -> dict:
        """Convierte el plan preventivo en un diccionario serializable a JSON."""
        datos = asdict(self)
        datos["agentesUtilizados"] = self.agentesUtilizados()
        return datos


class EvaluadorRiesgo:
    """Construye escenarios críticos y rankings cantonales a partir de siniestros."""

    def __init__(
        self,
        siniestros: list[Siniestro],
        parquePorCanton: dict[str, int] | None = None,
        infoCantones: dict[str, tuple[str, str]] | None = None,
    ) -> None:
        self.siniestros = list(siniestros)
        self.parquePorCanton = parquePorCanton if parquePorCanton is not None else {}
        self.infoCantones = infoCantones if infoCantones is not None else {}

    def construirEscenarios(
        self,
        soporteMinimo: int = soporteMinimoDefecto,
        cantonCodigo: str | None = None,
    ) -> list[EscenarioCritico]:
        """Agrupa siniestros en escenarios críticos con soporte mínimo configurable."""
        grupos: dict[tuple[str, str, str, str, str], list[Siniestro]] = {}

        for siniestro in self.siniestros:
            if cantonCodigo is not None and siniestro.cantonCodigo != cantonCodigo:
                continue

            claveTupla = (
                siniestro.zona,
                siniestro.dia,
                siniestro.franja,
                siniestro.clase,
                siniestro.causa,
            )
            if claveTupla not in grupos:
                grupos[claveTupla] = []
            grupos[claveTupla].append(siniestro)

        escenarios: list[EscenarioCritico] = []
        for (zona, dia, franja, clase, causa), registros in grupos.items():
            totalSiniestros = len(registros)
            if totalSiniestros < soporteMinimo:
                continue

            totalFallecidos = sum(r.fallecidos for r in registros)
            totalLesionados = sum(r.lesionados for r in registros)
            igvAcumulado = round(sum(r.puntuacionIgv for r in registros), 2)
            igvPromedio = round(igvAcumulado / totalSiniestros, 2)
            nivelAlerta = clasificarNivelRiesgo(igvPromedio)
            claveHash = f"{zona}|{dia}|{franja}|{clase}|{causa}"
            costoAgentes = costoAgentesPorFranja.get(franja, 2)

            escenarios.append(
                EscenarioCritico(
                    zona=zona,
                    dia=dia,
                    franja=franja,
                    clase=clase,
                    causa=causa,
                    claveHash=claveHash,
                    totalSiniestros=totalSiniestros,
                    totalFallecidos=totalFallecidos,
                    totalLesionados=totalLesionados,
                    igvPromedio=igvPromedio,
                    igvAcumulado=igvAcumulado,
                    nivelAlerta=nivelAlerta,
                    costoAgentes=costoAgentes,
                )
            )

        # Clasificar el nivel de alerta de cada escenario según su IGV acumulado relativo (0 a 100)
        if len(escenarios) > 1:
            igvMinimo = min(escenario.igvAcumulado for escenario in escenarios)
            igvMaximo = max(escenario.igvAcumulado for escenario in escenarios)
            rangoIgv = igvMaximo - igvMinimo
            if rangoIgv > 0:
                for escenario in escenarios:
                    indiceRelativo = ((escenario.igvAcumulado - igvMinimo) / rangoIgv) * 100.0
                    escenario.nivelAlerta = clasificarNivelRiesgo(indiceRelativo)

        return escenarios

    def generarRankingCantonal(self) -> list[EstadisticasCanton]:
        """Genera estadísticas agregadas por cantón ordenadas por total de siniestros.

        Incluye todos los cantones presentes en siniestros y en el parque automotor
        (unión externa) para mantener consistencia con motorIgv.calcularTasasCantonales.
        """
        gruposCanton: dict[str, list[Siniestro]] = {}

        for siniestro in self.siniestros:
            codigo = siniestro.cantonCodigo
            if codigo not in gruposCanton:
                gruposCanton[codigo] = []
            gruposCanton[codigo].append(siniestro)

        todosLosCodigos = set(gruposCanton.keys()) | set(self.parquePorCanton.keys())
        ranking: list[EstadisticasCanton] = []
        for codigo in todosLosCodigos:
            registros = gruposCanton.get(codigo, [])
            totalSiniestros = len(registros)
            totalFallecidos = sum(r.fallecidos for r in registros)
            totalLesionados = sum(r.lesionados for r in registros)
            igvPromedio = (
                round(sum(r.puntuacionIgv for r in registros) / totalSiniestros, 2)
                if totalSiniestros > 0
                else 0.0
            )
            vehiculos = self.parquePorCanton.get(codigo, 0)
            tasaPorDiezMil = (
                round((totalSiniestros / vehiculos) * 10000, 2)
                if vehiculos > 0
                else None
            )

            if registros:
                nombreCanton = registros[0].canton
                nombreProvincia = registros[0].provincia
            else:
                nombreCanton, nombreProvincia = self.infoCantones.get(codigo, ("", ""))

            ranking.append(
                EstadisticasCanton(
                    cantonCodigo=codigo,
                    canton=nombreCanton,
                    provincia=nombreProvincia,
                    siniestros=totalSiniestros,
                    vehiculos=vehiculos,
                    tasaPorDiezMil=tasaPorDiezMil,
                    fallecidos=totalFallecidos,
                    lesionados=totalLesionados,
                    igvPromedio=igvPromedio,
                )
            )

        ranking.sort(key=lambda item: (-item.siniestros, item.cantonCodigo))
        return ranking
