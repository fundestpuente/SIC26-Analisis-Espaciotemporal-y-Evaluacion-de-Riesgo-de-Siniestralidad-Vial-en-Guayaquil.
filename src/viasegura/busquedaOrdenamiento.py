import math
import unicodedata

from viasegura.configuracion import tamanoTablaHashDefecto
from viasegura.modelos import EscenarioCritico, EstadisticasCanton

# Base del polinomio de la función hash
baseHash = 31


class TablaHashEscenarios:
    """Tabla hash propia para Escenarios Críticos con encadenamiento separado.

    Estructura interna (sin dict ni set nativos):
        * cubetas: lista de tamaño fijo (por defecto 1009, número primo).
        * Cada cubeta es una lista de pares (clave, escenario). Cuando dos claves
          caen en la misma cubeta (colisión), simplemente se encadenan en esa lista.

    La búsqueda devuelve el escenario y el número exacto de comparaciones de
    claves realizadas.
    """

    # __slots__ evita que el objeto use un diccionario interno (__dict__) para sus atributos
    __slots__ = ("tamano", "cubetas", "cantidadElementos")

    def __init__(self, tamano: int = tamanoTablaHashDefecto) -> None:
        if not isinstance(tamano, int) or isinstance(tamano, bool) or tamano < 1:
            raise ValueError(
                "El tamaño de la tabla hash debe ser un entero mayor o igual a 1"
            )

        self.tamano = tamano
        self.cubetas: list[list[tuple[str, EscenarioCritico]]] = [
            [] for _ in range(tamano)
        ]
        self.cantidadElementos = 0

    @staticmethod
    def _convertirAAscii(clave: str) -> str:
        """Quita tildes y caracteres no ASCII ('SÁBADO' -> 'SABADO') solo para calcular el hash."""
        textoDescompuesto = unicodedata.normalize("NFKD", clave)
        return textoDescompuesto.encode("ascii", "ignore").decode("ascii")

    @staticmethod
    def _validarClave(clave: str) -> None:
        """Las claves de escenario siempre son texto"""
        if not isinstance(clave, str):
            raise TypeError(
                f"La clave debe ser texto (str), se recibió {type(clave).__name__}"
            )

    def _calcularHash(self, clave: str) -> int:
        """Función hash polinomial: h = (h * 31 + código ASCII) mod tamano, carácter por carácter."""
        valorHash = 0
        for caracter in self._convertirAAscii(clave):
            valorHash = (valorHash * baseHash + ord(caracter)) % self.tamano
        return valorHash

    def insertar(self, clave: str, escenario: EscenarioCritico) -> None:
        """Inserta un escenario; si la clave ya existe, reemplaza el escenario guardado.

        Las claves se comparan completas (con tildes), por lo que dos claves que
        solo difieren en una tilde se guardan como escenarios distintos.
        """
        self._validarClave(clave)
        cubeta = self.cubetas[self._calcularHash(clave)]

        for posicion in range(len(cubeta)):
            claveGuardada, _ = cubeta[posicion]
            if claveGuardada == clave:
                cubeta[posicion] = (
                    clave,
                    escenario,
                )  # Clave repetida: se actualiza, no se duplica
                return

        cubeta.append(
            (clave, escenario)
        )  # Clave nueva (o colisión): se encadena en la cubeta
        self.cantidadElementos += 1

    def insertarEscenarios(self, escenarios: list[EscenarioCritico]) -> None:
        """Inserta varios escenarios usando su propia claveHash como clave."""
        for escenario in escenarios:
            self.insertar(escenario.claveHash, escenario)

    def buscar(self, clave: str) -> tuple[EscenarioCritico | None, int]:
        """Busca un escenario por clave.

        Retorna (escenario, comparaciones):
            * escenario: el EscenarioCritico encontrado o None si no existe.
            * comparaciones: número exacto de claves comparadas en la cubeta
              (0 si la cubeta está vacía).
        """
        self._validarClave(clave)
        cubeta = self.cubetas[self._calcularHash(clave)]

        comparaciones = 0
        for claveGuardada, escenario in cubeta:
            comparaciones += 1
            if claveGuardada == clave:
                return escenario, comparaciones

        return None, comparaciones

    def factorDeCarga(self) -> float:
        return self.cantidadElementos / self.tamano

    def __len__(self) -> int:
        return self.cantidadElementos


# Búsqueda binaria (Semana 3 del SIC) — O(log N)


def busquedaBinariaGenerica(
    listaOrdenada: list, atributo: str, valorObjetivo
) -> tuple[object | None, int]:
    """Búsqueda binaria clásica sobre una lista ordenada ascendentemente por `atributo`.

    Retorna (elemento, comparaciones):
        * elemento: el objeto cuyo atributo es igual a valorObjetivo, o None.
        * comparaciones: número de elementos examinados. Cada elemento examinado
          cuenta como 1 comparación (aunque se pregunte "igual" y "menor").

    Requisito: la lista debe estar ordenada de menor a mayor por `atributo`.
    """
    izquierda = 0
    derecha = len(listaOrdenada) - 1
    comparaciones = 0

    while izquierda <= derecha:
        medio = (izquierda + derecha) // 2
        elementoMedio = listaOrdenada[medio]
        valorMedio = getattr(elementoMedio, atributo)
        comparaciones += 1

        if valorMedio == valorObjetivo:
            return elementoMedio, comparaciones
        if valorMedio < valorObjetivo:
            izquierda = medio + 1
        else:
            derecha = medio - 1

    return None, comparaciones


def buscarCantonBinaria(
    cantonesOrdenados: list[EstadisticasCanton], codigoObjetivo: str
) -> tuple[EstadisticasCanton | None, int]:
    """Busca un cantón por su código INEC con búsqueda binaria.

    `cantonesOrdenados` debe estar ordenada ascendentemente por cantonCodigo
    (calcularTasasCantonales ya la entrega así; si no, usar
    ordenarEscenariosQuickSort(cantones, clave="cantonCodigo", descendente=False)).
    """
    if not isinstance(codigoObjetivo, str):
        raise TypeError(
            f"El código cantonal debe ser texto (str), se recibió {type(codigoObjetivo).__name__}"
        )

    codigoNormalizado = codigoObjetivo.strip().zfill(4)
    return busquedaBinariaGenerica(cantonesOrdenados, "cantonCodigo", codigoNormalizado)


# QuickSort (Semana 4 del SIC) — O(N log N) promedio


def _esValorFaltante(valor) -> bool:
    return valor is None or (isinstance(valor, float) and math.isnan(valor))


def _elegirPivoteMedianaDeTres(elementos: list, clave: str):
    """Devuelve la mediana entre el primer, el del medio y el último valor.

    Evita el peor caso O(N^2) cuando la lista ya viene ordenada o invertida.
    """
    primero = getattr(elementos[0], clave)
    centro = getattr(elementos[len(elementos) // 2], clave)
    ultimo = getattr(elementos[-1], clave)

    # Ordenar tres valores con intercambios simples y quedarse con el del medio
    if primero > centro:
        primero, centro = centro, primero
    if centro > ultimo:
        centro, ultimo = ultimo, centro
    if primero > centro:
        primero, centro = centro, primero
    return centro


def _quickSortRecursivo(elementos: list, clave: str, descendente: bool) -> list:
    """QuickSort con partición en tres grupos: menores, iguales y mayores al pivote."""
    if len(elementos) <= 1:
        return list(elementos)

    pivote = _elegirPivoteMedianaDeTres(elementos, clave)
    menores, iguales, mayores = [], [], []

    for elemento in elementos:
        valor = getattr(elemento, clave)
        if valor < pivote:
            menores.append(elemento)
        elif valor > pivote:
            mayores.append(elemento)
        else:
            iguales.append(elemento)  # Los repetidos conservan su orden original

    menoresOrdenados = _quickSortRecursivo(menores, clave, descendente)
    mayoresOrdenados = _quickSortRecursivo(mayores, clave, descendente)

    if descendente:
        return mayoresOrdenados + iguales + menoresOrdenados
    return menoresOrdenados + iguales + mayoresOrdenados


def ordenarEscenariosQuickSort(
    escenarios: list, clave: str = "igvAcumulado", descendente: bool = True
) -> list:
    """Ordena escenarios (o cantones) con un QuickSort propio.

    * Funciona con EscenarioCritico (por ejemplo clave="igvAcumulado") y con
      EstadisticasCanton (por ejemplo clave="tasaPorDiezMil" o "cantonCodigo").
    * Devuelve una lista NUEVA: la lista recibida no se modifica.
    * Los elementos con valor faltante (None o NaN) se colocan al final.
    * Con valores repetidos se conserva el orden original (resultado estable).
    """
    conValor, sinValor = [], []

    for elemento in escenarios:
        if not hasattr(elemento, clave):
            raise ValueError(
                f"Los elementos de tipo {type(elemento).__name__} no tienen el atributo '{clave}'"
            )
        if _esValorFaltante(getattr(elemento, clave)):
            sinValor.append(elemento)
        else:
            conValor.append(elemento)

    return _quickSortRecursivo(conValor, clave, descendente) + sinValor


def obtenerTopN(
    escenarios: list, n: int, clave: str = "igvAcumulado", descendente: bool = True
) -> list:
    """Devuelve los N primeros elementos según ordenarEscenariosQuickSort (Top N)."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("N debe ser un entero mayor o igual a 0")
    return ordenarEscenariosQuickSort(escenarios, clave, descendente)[:n]
