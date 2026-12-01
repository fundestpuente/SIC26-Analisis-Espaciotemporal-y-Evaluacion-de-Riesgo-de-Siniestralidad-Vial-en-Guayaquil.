import unicodedata

from viasegura.configuracion import tamanoTablaHashDefecto
from viasegura.modelos import EscenarioCritico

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
