# VíaSegura GYE
**Decisiones preventivas para una movilidad más segura**  
**Subtítulo:** Análisis Espaciotemporal y Evaluación de Riesgo de Siniestralidad Vial en Guayaquil

**Curso:** Samsung Innovation Campus – Módulo de Python (Ecuador 2026)  
**Sección:** EC A  
**Equipo:** **Albacora Code**

---

## 👥 Integrantes del Grupo y Roles

| Integrante | Rol en Desarrollo | Rol en Presentación / Pitch |
| :--- | :--- | :--- |
| **Ronald David Parraga Mendoza** | Líder de Proyecto y Arquitectura (`configuracion.py`, `modelos.py`, `ejecutarProyecto.py`) | Creación de guion (Pitch y video de 1 min) |
| **Ismael Lima** | Datos, Ingesta y Limpieza (`ingesta.py`, `limpieza.py`, `generarParqueCantonal.py`) | Creación de guion (Pitch y video de 1 min) |
| **Emanuel Tito** | Motor IGV y Algoritmos SIC (`motorIgv.py`, `busquedaOrdenamiento.py`, `optimizadorOperativos.py`) | Diseño y creación de diapositivas (PPT oficial) |
| **Mariana Camba** | Análisis, Visualización y Panel (`analisisVisualizacion.py`, `componentesPanel.py`, `panelControl.py`) | **Vocera principal** en el Pitch de Ventas y demo en vivo |
| **Francisco Albuja** | QA Exclusivo, Exportación y Documentación (`exportadorReportes.py`, `tests/`, `README.md`) | Diseño y creación de diapositivas (PPT oficial) |

---

## 📝 Planteamiento del Problema y Descripción del Proyecto

La siniestralidad vial en Ecuador representa un desafío crítico de seguridad pública y planificación urbana. De acuerdo con los microdatos oficiales de **Estadísticas de Transportes (ESTRA 2024 v1.3)** del Instituto Nacional de Estadística y Censos (INEC):

* **Ecuador (2024):** Se registraron **21,220 siniestros de tránsito**, con aproximadamente **2,300 fallecidos** y **18,310 lesionados** en el sitio, sobre **3,138,562 vehículos matriculados** (tasa nacional de **67.61** siniestros por cada 10,000 vehículos).
* **Guayas (#1 Provincia):** Concentra **7,253 siniestros (34.18% del país)** sobre `751,906` vehículos (**96.46** por cada 10k vehículos).
* **Guayaquil (`0901`, #1 Cantón):** Lidera el país con **4,653 siniestros** (**21.93% del total nacional** y **64.15% del Guayas**) sobre **495,692 vehículos matriculados**, alcanzando una tasa de **93.87 siniestros por cada 10,000 vehículos**. Aunque Guayaquil tiene **17.26% menos vehículos** que el DM de Quito (`599,067` vehículos y `3,889` siniestros), registra **19.65% más siniestros** y una **tasa 44.60% mayor** (frente a `64.92` en Quito).
* **Gran Guayaquil:** Sumando **Durán** (`416` siniestros; tasa `139.61`) y **Daule** (`387` siniestros; tasa `117.78`), el entorno metropolitano concentra **5,456 siniestros (25.71% del país)**.
* **Factores críticos:** El **66.20%** ocurre en zona urbana; sábado y domingo concentran el **37.39%** (viernes a domingo el **52.09%**); el pico horario se ubica entre las **18:00 y 20:59**; y tres causas humanas prevenibles explican el **78.79%** de los hechos (*impericia/imprudencia*, *exceso de velocidad* e *irrespeto a señales*, más *embriaguez o droga* con alta letalidad).

**VíaSegura GYE** es un sistema modular 100% en Python orientado a autoridades de tránsito y gestión pública (**ATM Guayaquil, CTE y Municipio de Guayaquil**) para transformar estos registros administrativos en decisiones preventivas de patrullaje y control.

---

## 🎯 Objetivos del Proyecto

### Objetivo General
Desarrollar una aplicación modular 100% en Python que ingeste, limpie y cruce los microdatos oficiales de siniestros de tránsito y vehículos matriculados (**ESTRA 2024 — INEC**) para calcular un **Índice de Gravedad Vial (IGV)**, identificar los **Escenarios Críticos Espaciotemporales** más peligrosos de Guayaquil, optimizar la asignación preventiva de agentes/patrullas y presentar los resultados en un panel interactivo y reportes ejecutivos.

### Objetivos Específicos
1. **Ingesta SPSS y Limpieza:** Leer microdatos `.sav` mediante `pyreadstat`, corregir errores reales de codificación (*mojibake* UTF-8/Latin-1 como `CANTÃ“N`, `LOS RÍ OS`, `SÁ BADO`), validar consistencia y agrupar las 24 horas en **5 franjas operativas** (*Madrugada*, *Pico Mañana*, *Valle Día*, *Pico Tarde*, *Noche Crítica*).
2. **Cruce con Parque Automotor:** Pre-agregar los `3,138,562` vehículos matriculados por cantón para calcular tasas comparables por cada **10,000 vehículos**.
3. **Motor POO del IGV (`0–100`):** Ponderar fallecidos, lesionados, clase de siniestro y causa probable, normalizar con `MinMaxScaler` (`scikit-learn`) y clasificar en semáforo (*Bajo*, *Moderado*, *Alto*, *Crítico*).
4. **Estructuras y Algoritmos SIC 2026:** Modelar **Escenarios Críticos** (`Zona × Día × Franja × Clase × Causa`) e implementar **Tabla Hash propia** ($O(1)$), **Búsqueda Binaria** ($O(\log N)$), **QuickSort** (Top $N$) y optimización **Voraz vs. Programación Dinámica** (Mochila 0/1) para asignar $K$ operativos preventivos.
5. **Visualización, Panel Interactivo y Reportes:** Generar 5 figuras `Matplotlib`/`Seaborn` a 300 DPI, un **Panel Interactivo en `Streamlit`** (5 vistas) y exportables persistentes (`PNG`, `CSV` y `JSON`).

---

## 📂 Estructura del Repositorio (`ViaSegura-GYE/`)

```text
ViaSegura-GYE/
├── README.md                                  # Documentación ejecutiva y guía de ejecución
├── requirements.txt                           # Dependencias 100% Python
├── .gitignore                                 # Excluye entornos, caché y .sav > 100 MB
├── pytest.ini                                 # Configuración de pruebas en español
├── ejecutarProyecto.py                        # Orquestador CLI de extremo a extremo
├── app/
│   ├── componentesPanel.py                    # Tarjetas KPI, filtros y formateadores Streamlit
│   └── panelControl.py                        # Aplicación interactiva Streamlit (5 vistas)
├── data/
│   ├── raw/
│   │   ├── 2024_BDD_SINIESTROS_TRÁNSITO.sav   # Base principal INEC (1.36 MB, versionado)
│   │   └── ECU-INEC-CGTPE-DECON-GESE-ESTRA-2024-v1.3.json  # Diccionario oficial INEC
│   └── processed/
│       ├── parque_automotor_cantonal_2024.csv # Pre-agregado cantonal (~15 KB, versionado)
│       └── siniestros_limpios_2024.csv        # Generado por el flujo de limpieza
├── scripts/
│   └── generarParqueCantonal.py               # ETL reproducible para el .sav vehicular (163 MB)
├── src/
│   └── viasegura/
│       ├── __init__.py
│       ├── configuracion.py                   # Rutas, 5 franjas operativas y pesos IGV
│       ├── modelos.py                         # Clases POO del dominio
│       ├── ingesta.py                         # Lectura SPSS (.sav) y catálogos INEC
│       ├── limpieza.py                        # Reparación de mojibake, columnas y franjas
│       ├── motorIgv.py                        # Cálculo IGV, MinMaxScaler y tasas cantonales
│       ├── busquedaOrdenamiento.py            # Tabla Hash O(1), Binaria O(log N) y QuickSort
│       ├── optimizadorOperativos.py           # Asignación Voraz vs. Programación Dinámica
│       ├── analisisVisualizacion.py           # Análisis descriptivo y 5 figuras 300 DPI
│       └── exportadorReportes.py              # Exportación a CSV y JSON
├── tests/
│   ├── pruebasLimpieza.py
│   ├── pruebasMotorIgv.py
│   └── pruebasAlgoritmos.py
└── outputs/
    ├── figures/                               # Gráficas PNG a 300 DPI
    └── reports/                               # Tablas CSV y resúmenes JSON
```

> **Nota sobre GitHub y archivos grandes:** `2024_BDD_VEHÍCULOS_MATRICULADOS.sav` (`163.46 MB`) supera el límite de `100 MB` de GitHub, por lo que se mantiene ignorado en `.gitignore` y se pre-agrega localmente mediante `scripts/generarParqueCantonal.py` en `data/processed/parque_automotor_cantonal_2024.csv` (`~15 KB`).

---

## ⚙️ Instrucciones de Instalación y Ejecución

### Requisitos
* **Python 3.11+** (probado en `3.13+` / `3.14`)
* Dependencias declaradas en `requirements.txt`

### Pasos de Ejecución
1. **Clonar el repositorio y entrar en la carpeta:**
   ```bash
   git clone https://github.com/fundestpuente/SIC26-Analisis-Espaciotemporal-y-Evaluacion-de-Riesgo-de-Siniestralidad-Vial-en-Guayaquil..git ViaSegura-GYE
   cd ViaSegura-GYE
   ```
   > **Nota:** Se indica explícitamente `ViaSegura-GYE` como nombre de la carpeta destino porque el nombre del repositorio en GitHub termina en un punto (`.`), lo que provoca error al clonar directamente en Windows si no se renombra la carpeta.
2. **Crear entorno virtual e instalar dependencias:**
   ```bash
   python -m venv .venv
   pip install -r requirements.txt
   ```
3. *(Opcional, si deseas regenerar el resumen vehicular desde el `.sav` local de 163 MB)*:
   ```bash
   python scripts/generarParqueCantonal.py
   ```
4. **Ejecutar el flujo completo (limpieza, IGV, algoritmos, gráficas y reportes):**
   ```bash
   python ejecutarProyecto.py
   ```
5. **Iniciar el panel interactivo en Streamlit:**
   ```bash
   streamlit run app/panelControl.py
   ```
6. **Ejecutar la suite de pruebas automatizadas:**
   ```bash
   pytest
   ```

---

## ✅ Herramientas Implementadas (100% Python)

### Conceptos y herramientas del módulo SIC 2026
* **Estructuras nativas y archivos:** Listas, tuplas, diccionarios de homologación INEC, `CSV` y `JSON`.
* **Programación Orientada a Objetos (POO):** Clases `Siniestro`, `EscenarioCritico`, `EstadisticasCanton`, `EvaluadorRiesgo` y `PlanPreventivo`.
* **Estructuras y algoritmos propios:** `TablaHashEscenarios` con encadenamiento ($O(1)$), `buscarCantonBinaria` ($O(\log N)$), `ordenarEscenariosQuickSort` (Top $N$), y comparativa **Voraz (Greedy) vs. Programación Dinámica** (Mochila 0/1) para optimizar operativos.
* **Ciencia y visualización de datos:** `Pandas`, `NumPy`, `scikit-learn` (`MinMaxScaler`), `Matplotlib` y `Seaborn`.

### Herramientas complementarias (investigación propia)
* **`pyreadstat`:** Lectura directa y eficiente de los archivos binarios SPSS (`.sav`) del INEC.
* **`Streamlit`:** Panel web interactivo de 5 vistas demostrable en vivo sin salir de Python.
* **`pytest`:** Pruebas unitarias automatizadas para asegurar calidad y sostenibilidad.
* **Control de versiones:** `Git` + `GitHub`.

---

## 📊 Resultados Esperados e Impacto del Proyecto

* **Salidas del sistema:**
  * **5 visualizaciones ejecutivas (300 DPI)** en `outputs/figures/`: comparativa cantonal por tasa, mapa de calor `Día × Franja` en Guayaquil, diagrama de Pareto de causas/clases, Top 15 Escenarios Críticos por IGV y comparativa de complejidad/optimización.
  * **Reportes exportables** en `outputs/reports/`: `top_escenarios_guayaquil.csv`, `ranking_cantonal_tasa_2024.csv`, `plan_operativos_optimo_gye.json` y `resumen_ejecutivo_viasegura.json`.
  * **Panel interactivo (`Streamlit`)** con 5 vistas, incluida la simulación en vivo del presupuesto de agentes $K$ (*Voraz vs. Programación Dinámica*).
* **Impacto social e institucional:** Permite a **ATM Guayaquil, CTE y Municipio** pasar de operativos reactivos a prevención basada en evidencia, priorizando las franjas, días y conductas infractoras de mayor letalidad para reducir víctimas fatales y optimizar el recurso humano, trabajando exclusivamente con microdatos públicos anonimizados (Art. 21 de la Ley de Estadística del Ecuador).
