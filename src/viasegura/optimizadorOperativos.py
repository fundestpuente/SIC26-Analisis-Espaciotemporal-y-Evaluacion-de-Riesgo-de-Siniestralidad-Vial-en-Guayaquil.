"""Asignación de operativos preventivos: enfoque voraz vs. programación dinámica."""

import math

from viasegura.configuracion import presupuestoAgentesDefecto
from viasegura.modelos import EscenarioCritico, PlanPreventivo

nombreVoraz = "Voraz"
nombreProgramacionDinamica = "Programación Dinámica"


def _esEnteroValido(valor: object, minimo: int) -> bool:
    """Indica si el valor es un entero (no booleano) mayor o igual al mínimo."""
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= minimo


def _validarEntradas(
    escenarios: list[EscenarioCritico] | None, presupuestoAgentes: int
) -> list[EscenarioCritico]:
    """Valida el presupuesto y cada escenario; devuelve una copia de la lista."""
    if not _esEnteroValido(presupuestoAgentes, 0):
        raise ValueError(
            f"presupuestoAgentes debe ser un entero >= 0, se recibió {presupuestoAgentes!r}"
        )

    escenarios = list(escenarios) if escenarios is not None else []
    for escenario in escenarios:
        if not _esEnteroValido(escenario.costoAgentes, 1):
            raise ValueError(
                f"costoAgentes debe ser un entero >= 1 en '{escenario.claveHash}', "
                f"se recibió {escenario.costoAgentes!r}"
            )
        igv = escenario.igvAcumulado
        if (
            isinstance(igv, bool)
            or not isinstance(igv, (int, float))
            or not math.isfinite(igv)
            or igv < 0
        ):
            raise ValueError(
                f"igvAcumulado debe ser un número finito >= 0 en '{escenario.claveHash}', se recibió {igv!r}"
            )
    return escenarios


def _ordenPorEficiencia(escenario: EscenarioCritico) -> tuple[float, str]:
    """Clave de orden: mayor IGV por agente primero; empate por claveHash para ser determinista."""
    return (-escenario.igvAcumulado / escenario.costoAgentes, escenario.claveHash)


def _construirPlan(
    algoritmo: str,
    presupuestoAgentes: int,
    elegidos: list[EscenarioCritico],
    todos: list[EscenarioCritico],
) -> PlanPreventivo:
    """Arma el PlanPreventivo con las métricas comunes a ambos algoritmos."""
    igvMitigadoTotal = round(sum(e.igvAcumulado for e in elegidos), 2)
    igvTotal = sum(e.igvAcumulado for e in todos)
    # La cobertura se mide contra el IGV de TODOS los escenarios, quepan o no en el presupuesto
    porcentajeCobertura = (
        round(igvMitigadoTotal / igvTotal * 100, 2) if igvTotal > 0 else 0.0
    )
    return PlanPreventivo(
        algoritmoUsado=algoritmo,
        presupuestoAgentes=presupuestoAgentes,
        escenariosCubiertos=elegidos,
        igvMitigadoTotal=igvMitigadoTotal,
        porcentajeCobertura=porcentajeCobertura,
    )


def asignarOperativosVoraz(
    escenarios: list[EscenarioCritico],
    presupuestoAgentes: int = presupuestoAgentesDefecto,
) -> PlanPreventivo:
    """Elige escenarios por eficiencia igvAcumulado / costoAgentes mientras alcance el presupuesto.

    Si un escenario no cabe, sigue revisando los siguientes (alguno más barato puede caber).
    No modifica la lista ni los escenarios recibidos.
    """
    escenarios = _validarEntradas(escenarios, presupuestoAgentes)

    elegidos: list[EscenarioCritico] = []
    agentesRestantes = presupuestoAgentes
    for escenario in sorted(escenarios, key=_ordenPorEficiencia):
        if agentesRestantes == 0:
            break
        if escenario.costoAgentes <= agentesRestantes:
            elegidos.append(escenario)
            agentesRestantes -= escenario.costoAgentes

    return _construirPlan(nombreVoraz, presupuestoAgentes, elegidos, escenarios)


def asignarOperativosProgramacionDinamica(
    escenarios: list[EscenarioCritico],
    presupuestoAgentes: int = presupuestoAgentesDefecto,
) -> PlanPreventivo:
    """Resuelve la mochila 0/1 con la tabla dp[i][k] para maximizar el IGV mitigado.

    dp[i][k] = mayor IGV que se logra usando solo los primeros i escenarios y como máximo k agentes:
        dp[i][k] = max(dp[i-1][k], dp[i-1][k - costo_i] + igv_i)   (lo segundo solo si costo_i <= k)

    Luego se reconstruye hacia atrás qué escenarios se eligieron (cada uno como máximo una vez).
    Complejidad O(N·K) en tiempo y memoria. Siempre logra un IGV mitigado >= al del voraz.

    El IGV se maneja en centésimas enteras (igvAcumulado ya viene redondeado a 2 decimales),
    así las comparaciones de la tabla son exactas y no dependen de errores de punto flotante.
    """
    escenarios = _validarEntradas(escenarios, presupuestoAgentes)
    cantidad = len(escenarios)
    valores = [round(e.igvAcumulado * 100) for e in escenarios]
    costos = [e.costoAgentes for e in escenarios]

    dp = [[0] * (presupuestoAgentes + 1) for _ in range(cantidad + 1)]
    for i in range(1, cantidad + 1):
        costo = costos[i - 1]
        valor = valores[i - 1]
        filaAnterior = dp[i - 1]
        filaActual = dp[i]
        for k in range(presupuestoAgentes + 1):
            sinElegir = filaAnterior[k]
            if costo <= k and filaAnterior[k - costo] + valor > sinElegir:
                filaActual[k] = filaAnterior[k - costo] + valor
            else:
                filaActual[k] = sinElegir

    # Reconstrucción: si el valor cambió respecto a la fila anterior, el escenario i fue elegido
    indicesElegidos: list[int] = []
    k = presupuestoAgentes
    for i in range(cantidad, 0, -1):
        if dp[i][k] != dp[i - 1][k]:
            indicesElegidos.append(i - 1)
            k -= costos[i - 1]

    # Mismo orden de presentación que el voraz (más eficiente primero) para comparar fácil
    elegidos = sorted((escenarios[i] for i in indicesElegidos), key=_ordenPorEficiencia)
    return _construirPlan(
        nombreProgramacionDinamica, presupuestoAgentes, elegidos, escenarios
    )


def compararOptimizadores(
    escenarios: list[EscenarioCritico],
    presupuestoAgentes: int = presupuestoAgentesDefecto,
) -> dict:
    """Ejecuta ambos optimizadores con el mismo presupuesto y cuantifica la ganancia de la DP.

    Devuelve un dict serializable a JSON (exportador de Francisco, Vista 5 y Gráfica 5 de Mariana):
        gananciaIgv:         IGV extra que mitiga la DP frente al voraz.
        gananciaPorcentual:  ese extra como % del IGV mitigado por el voraz (0.0 si el voraz mitiga 0).
        gananciaCobertura:   diferencia en puntos porcentuales de cobertura (DP - voraz).
    """
    planVoraz = asignarOperativosVoraz(escenarios, presupuestoAgentes)
    planDinamico = asignarOperativosProgramacionDinamica(escenarios, presupuestoAgentes)

    gananciaIgv = round(planDinamico.igvMitigadoTotal - planVoraz.igvMitigadoTotal, 2)
    gananciaPorcentual = (
        round(gananciaIgv / planVoraz.igvMitigadoTotal * 100, 2)
        if planVoraz.igvMitigadoTotal > 0
        else 0.0
    )
    gananciaCobertura = round(
        planDinamico.porcentajeCobertura - planVoraz.porcentajeCobertura, 2
    )

    return {
        "presupuestoAgentes": presupuestoAgentes,
        "voraz": planVoraz.aDiccionario(),
        "programacionDinamica": planDinamico.aDiccionario(),
        "gananciaIgv": gananciaIgv,
        "gananciaPorcentual": gananciaPorcentual,
        "gananciaCobertura": gananciaCobertura,
    }
