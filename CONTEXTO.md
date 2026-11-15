# Contexto del proyecto

## Qué es

Este proyecto es un sistema de gestión y simulación de colas para un hospital genérico de segundo nivel que atiende pacientes asegurados en Bolivia. Se desarrolla en la carrera de Ingeniería de Sistemas de la Universidad Salesiana de Bolivia. El repositorio es https://github.com/Wilfredo1408/proyecto-de-simulacion-de-colas-en-hospital.

El proyecto tiene dos componentes que se complementan:

1. **Simulación de colas.** Reproduce una jornada del hospital para medir cuánto esperan los pacientes y comparar escenarios, por ejemplo con y sin triaje, o con dos y tres médicos. Es el objetivo central del documento académico.
2. **Gestión de la cola en vivo.** Es el sistema operativo del día a día: se expiden turnos, se clasifica a cada paciente, se llama al siguiente a un consultorio y se registran los tiempos reales de atención. Corresponde a la página del anexo "Primer modelo" del documento y a la interfaz que otro integrante del equipo diseñó (turnos tipo T-003, tarjetas con contadores, módulo del médico).

Ambos componentes comparten el mismo sistema experto de triaje y los mismos datos de pacientes. La inteligencia artificial del proyecto es ese sistema experto, basado en reglas. Se eligió así porque el curso trabaja búsqueda, grafos y razonamiento simbólico, no aprendizaje automático, y porque un sistema de reglas es explicable: cada decisión indica el motivo.

Tecnologías: Python, Django, SimPy y SQLite.

## Objetivos del documento académico

El objetivo general es desarrollar una simulación de colas que permita analizar los tiempos de espera de pacientes asegurados en un hospital de segundo nivel. Los objetivos específicos son identificar los factores que forman las filas, diseñar un modelo de llegada y atención de pacientes, y analizar y comparar escenarios.

La gestión del proyecto sigue la metodología Kanban en Trello, con seis columnas (Ideas, To Do, Doing, Code review, Testing y Done), y el código se organiza con ramas de Git por tarea.

## Decisiones técnicas

- **Python y SimPy:** el documento los exige en el Hito 3.
- **Django en lugar de Streamlit:** se quiso una aplicación web con rutas, plantillas y base de datos. El cronograma del documento todavía menciona Streamlit y debe actualizarse.
- **Sistema experto en lugar de aprendizaje automático:** va acorde al nivel del curso y no necesita datos de entrenamiento.
- **Hospital genérico con supuestos:** no se dispone de datos reales. Todos los valores están en `parametros.py` y pueden reemplazarse sin tocar la lógica.
- **Misma semilla en todos los escenarios:** los pacientes que llegan son los mismos en cada escenario, así la comparación es justa.
- **Núcleo separado de la web:** la lógica de IA y simulación es Python puro y no depende de Django. La capa web solo la consume.

## Qué está hecho (primera mitad: todo el backend)

Todo lo necesario para que el sistema funcione ya existe. La interfaz final y su conexión se hicieron en la segunda mitad (ver "Qué se hizo en la segunda mitad").

**Parámetros (`parametros.py`).** Concentra los supuestos. Valores por defecto: 7 pacientes por hora, 2 médicos, 2 ventanillas, jornada de 8 horas, y tiempos medios de servicio de 3 minutos en registro, 5 en admisión y 15 en consulta. Se asume que el 10 % de los pacientes es rojo, el 30 % amarillo y el 60 % verde. Los valores se eligieron para que los médicos trabajen con una ocupación cercana al 85 %: así el triaje y los recursos adicionales producen efectos visibles. Con una sola ventanilla el cuello de botella pasaba al registro, por eso se usan dos. `LIMITES` define los rangos válidos y la simulación lanza `ValueError` si se exceden.

**Sistema experto (`sistema_experto.py`).** Contiene 25 reglas. Cada una tiene un identificador, los síntomas que exige, la prioridad (rojo, amarillo o verde), la especialidad y el motivo que se usa en la explicación. El motor usa encadenamiento hacia adelante: activa todas las reglas cuyos síntomas están presentes y elige la de mayor prioridad; si empatan, la más específica. Aplica además dos ajustes: los pacientes de 12 años o menos sin emergencia pasan a Pediatría, y los de 65 años o más, o con atención preferente (embarazo o discapacidad), suben de verde a amarillo. Si ninguna regla aplica, devuelve verde y Medicina General, e informa los síntomas no reconocidos. Las especialidades que puede asignar son Emergencias, Cardiología, Medicina General, Traumatología, Ginecología y Pediatría. `SINTOMAS_ETIQUETAS` entrega los síntomas con su texto legible para construir formularios.

**Simulación (`simulacion.py`).** Modela el recorrido de cada paciente: llegada, registro, admisión, consulta y salida. Las ventanillas atienden registro y admisión; los médicos atienden la consulta con una cola de prioridad. Cuando el triaje está activado, cada paciente entra a esa cola con la prioridad que le asignó el sistema experto, y los casos rojos pasan primero; si está desactivado, se atiende por orden de llegada. Las llegadas siguen un proceso de Poisson y los tiempos de servicio una distribución exponencial. Se pueden correr varias repeticiones independientes, que se promedian e incluyen un intervalo de confianza del 95 % para la espera promedio. La "espera" es el tiempo en cola y no incluye la duración de la atención.

Entre las métricas que entrega están la espera promedio, la máxima y el percentil 90, la espera por etapa y por prioridad, la ocupación de médicos y ventanillas, la cola máxima y `evolucion_cola`, una lista `[[minuto, pacientes_en_cola], ...]` lista para graficar.

**Escenarios (`escenarios.py`).** Hay seis, todos con la misma semilla: `base` (sin triaje, 2 médicos), `con_triaje`, `mas_medicos` (3 médicos sin triaje), `triaje_y_medicos`, `demanda_alta` (10 pacientes por hora, 3 médicos, sin triaje) y `demanda_alta_triaje`. `comparar_escenarios()` devuelve los resultados con el nombre de cada escenario y `mejora_vs_base_pct`, que queda en `None` en los de demanda alta porque ya no comparten pacientes con el base.

**Base de datos y gestión (`models.py`, `servicios.py`).** El modelo `Simulacion` guarda cada simulación ejecutada con su configuración y su resultado completo. El modelo `Paciente` guarda el turno (T-001, consecutivo por día), cédula, nombre, edad, síntomas, atención preferente, prioridad y especialidad asignadas por el sistema experto, explicación, estado (`espera`, `atencion`, `atendido`), consultorio y las horas de llegada, inicio y fin de atención. Las funciones de `servicios.py` son el punto de conexión entre la web y el resto del sistema.

**Páginas de prueba (primera versión).** En la primera mitad existían cuatro páginas sin diseño (`/`, `/comparar/`, `/triaje/` y `/historial/`) para comprobar el backend de punta a punta. En la segunda mitad se reemplazaron por la interfaz definitiva (ver la sección siguiente). Se conservaron sus ideas para lectores no técnicos: nombres descriptivos (por ejemplo "El 90 % esperó menos de" en vez de "percentil 90"), el glosario, frases de resumen y el filtro `con_horas`.

**Pruebas (`tests.py`).** Son 78 pruebas automáticas del sistema experto, la simulación, los escenarios, los servicios, el formato, los gráficos y las páginas. Se ejecutan con `python manage.py test`. No forman parte del sistema en ejecución; sirven para detectar errores al modificar el código.

## Qué se hizo en la segunda mitad: interfaz y gestión (rama `feature/interfaz`)

No se modificó ningún archivo del núcleo (`simulacion.py`, `sistema_experto.py`, `escenarios.py`, `models.py`, `servicios.py`, `parametros.py`). Todo el trabajo está en vistas, rutas, plantillas, archivos estáticos, el nuevo módulo `graficos.py`, los filtros de `templatetags/formato.py` y las pruebas.

**Plantilla base (`base.html`, `static/colas/estilos.css`).** Bootstrap 5.3 con menú de todas las secciones (la actual queda resaltada), colores de hospital (azul petróleo y verde azulado) definidos como variables CSS, colores de triaje para etiquetas, letra de 18 px para el proyector y pie de página del proyecto. Se revisó que todo entre sin desplazamiento horizontal en pantallas de 1366 px.

**Funciona sin internet.** Bootstrap y Bootstrap Icons están copiados en `static/vendor/`. Plotly.js no se copió al repositorio (pesa 4,8 MB): la vista `plotly_js` lo entrega desde el paquete `plotly` instalado, en `/vendor/plotly.min.js`.

**Gestión en vivo (`/gestion/`).** Conectada a `servicios.py` según la tabla de la sección siguiente. Detalles de la implementación:

- La vista solo valida el formulario (nombre obligatorio, edad de 0 a 120, al menos un síntoma) y muestra avisos; el orden de la cola, los turnos y los estados los resuelve `servicios.py`.
- Control de consultorio ocupado: antes de llamar a `atender_siguiente`, la vista revisa `pacientes_en_atencion()`. Si el consultorio ya atiende a alguien, muestra un aviso y no llama a nadie. El selector marca cada consultorio como libre u ocupado. El número de consultorios es `NUM_CONSULTORIOS = 6` en `views.py`.
- Las acciones usan POST y luego redirigen, así recargar la página no repite un registro. Además, `static/colas/formularios.js` desactiva el botón y muestra "Procesando..." en los formularios con la clase `una-vez`. Como un botón desactivado no envía su valor, los datos de cada formulario van en campos ocultos.
- La tarjeta "Último paciente registrado" se guarda en la sesión de cada navegador; la cola y los indicadores son los mismos para todos.
- La página se recarga cada 30 segundos si no se está escribiendo en un formulario; se puede apagar con el interruptor de la parte superior.

**Triaje (`/triaje/`).** Los síntomas se muestran en tres columnas de colores (signos de alarma, urgencias y consulta externa). La función `sintomas_agrupados()` de `views.py` solo lee `REGLAS` para ubicar cada síntoma; la clasificación la hace siempre `clasificar()`. Las plantillas parciales `_sintomas.html` y `_resultado_triaje.html` se comparten con la gestión.

**Simulación (`/`).** Parámetros a la izquierda; resumen, indicadores, ocupación de recursos y tres gráficos (espera por etapa, por prioridad y evolución de la fila) a la derecha. Los valores numéricos de los campos se escriben con `unlocalize`: con el idioma en español Django escribía `7,0` y el navegador dejaba el campo vacío.

**Comparación (`/comparar/`).** Destaca el resultado principal para la exposición: el triaje reduce la espera de los pacientes rojos (con 2 médicos, de unos 42 a unos 7 minutos, un 84 % menos). Las cifras se calculan con `efecto_triaje_en_rojos()` a partir de los resultados, no están escritas a mano. Incluye además la espera promedio por escenario, la espera por color y la tabla completa.

**Historial (`/historial/`).** Resumen en tarjetas (simulaciones guardadas, menor espera promedio y última simulación) y tabla con barra de ocupación de médicos.

**Filtros nuevos (`templatetags/formato.py`).** `espera_corta` (45 min, 2 h 3 min) y `cambio_corto` (−78 %) para tablas e indicadores; el valor exacto queda en el texto que aparece al pasar el mouse.

## Resultados observados

Con semilla 42 y 10 repeticiones, los valores aproximados (los exactos están en `/comparar/`) son:

- **Base (2 médicos, sin triaje):** espera promedio de unos 46 minutos, con médicos ocupados cerca del 84 % del tiempo.
- **Con triaje (2 médicos):** el promedio casi no cambia, pero la espera en consulta de los casos rojos baja de unos 42 a unos 7 minutos, y la de los verdes sube de unos 42 a unos 78. La espera máxima supera las dos horas. El triaje reparte la espera según la urgencia; no la reduce en promedio.
- **3 médicos:** la espera promedio baja cerca de un 78 % (a unos 10 minutos). Con esa capacidad el triaje aporta poco.
- **Demanda alta (10 pacientes por hora, 3 médicos):** la ocupación vuelve a rondar el 80 % y el triaje vuelve a proteger a los casos rojos.

La conclusión es que el triaje resulta más útil cuando el hospital está saturado, y que cuando hay capacidad de sobra lo que reduce la espera es agregar recursos.

## Funciones del núcleo que consume la interfaz

La interfaz obtiene los datos de estas funciones, de modo que la lógica de IA, simulación y gestión viva en un solo lugar. Sus firmas se mantienen estables; si hiciera falta cambiarlas, conviene avisar al equipo:

- `clasificar(sintomas, edad=None, preferente=False)` devuelve `prioridad`, `especialidad`, `explicacion`, `reglas` y `sintomas_desconocidos`.
- `ejecutar_simulacion(config)` devuelve las métricas descritas arriba. Lo no indicado en `config` se toma de `parametros.py`.
- `comparar_escenarios()` devuelve `{clave: resultado}` con `nombre` y `mejora_vs_base_pct`.
- Las funciones de `servicios.py`, detalladas en la sección siguiente.
- Los modelos `Paciente` y `Simulacion`. Si se modifican, se debe generar la migración con `python manage.py makemigrations` y subirla al repositorio.

Esto aplica al núcleo (archivos `.py` de lógica y datos). Las vistas, las rutas y las plantillas pueden modificarse o reemplazarse libremente.

## Cómo está conectada la página de gestión

La página `/gestion/` está conectada al backend mediante `servicios.py`:

| Elemento de la página | Función |
|---|---|
| Expedir nuevo turno | `registrar_paciente(nombre, edad, sintomas, cedula, preferente)` |
| Cola de espera actual | `cola_de_espera(especialidad=None)` |
| Pacientes en consultorio | `pacientes_en_atencion()` |
| Llamar siguiente paciente | `atender_siguiente(consultorio, especialidad=None)` |
| Finalizar | `finalizar_atencion(paciente_id)` |
| Tarjetas de en espera, atendidos y tiempo promedio | `resumen_cola()` |

El orden de la cola es: rojos primero, luego amarillos y verdes; dentro de cada color, los preferentes primero y después por orden de llegada. Un paciente pasa por tres estados: en espera, en atención y atendido. `tiempo_promedio_espera()` calcula el promedio real, en minutos, entre la llegada y el momento en que lo llaman.

Había tres diferencias entre el diseño original de la página y el sistema:

- **Especialidad (resuelta).** El formulario no tiene selector de especialidad: muestra los síntomas como casillas (`SINTOMAS_ETIQUETAS`) y la especialidad la decide el sistema experto.
- **Atención preferente (resuelta).** Es una casilla que se envía como `preferente=True` a `registrar_paciente`; en la cola aparece la etiqueta "Preferente".
- **Odontología (pendiente).** Ver "Qué falta".

Todos los datos se guardan en el servidor mediante las funciones de `servicios.py`, no solo en el navegador.

## Qué falta

La interfaz (plantilla base, gestión en vivo, simulación con gráficos, comparación de escenarios e historial) quedó terminada en la rama `feature/interfaz`. Queda pendiente:

1. **Odontología.** El diseño original de la gestión la incluía, pero el sistema experto no tiene esa especialidad. No se puede agregar desde la interfaz sin reimplementar la lógica del sistema experto, así que se dejó fuera: los selectores muestran solo las seis especialidades existentes. Si el equipo la necesita, el cambio propuesto es solo en `sistema_experto.py`:
   ```python
   # en REGLAS, después de R25:
   {"id": "R26", "si": {"dolor_dental"}, "prioridad": "verde",
    "especialidad": "Odontología", "porque": "presenta dolor dental"},
   {"id": "R27", "si": {"infeccion_dental"}, "prioridad": "amarillo",
    "especialidad": "Odontología", "porque": "presenta una infección dental con inflamación"},
   # en _ETIQUETAS:
   "dolor_dental": "Dolor dental",
   "infeccion_dental": "Infección dental (hinchazón o absceso)",
   ```
   No requiere migración (`especialidad` es texto libre) ni cambios en las vistas: los síntomas y la especialidad aparecen solos en la interfaz. Hay que decidir si un niño de 12 años o menos con dolor dental va a Odontología, porque el ajuste pediátrico actual lo enviaría a Pediatría. También hay que cambiar "25 reglas" por "27" en README y CONTEXTO.
2. **Pruebas con distintos parámetros,** registrando los resultados (`feature/pruebas-parametros`). El historial y la comparación sirven de apoyo; los gráficos se pueden descargar como imagen desde el botón de cada uno.
3. **Informe final, capturas y presentación** (`feature/informe`).

Como ideas opcionales quedan: calibrar `parametros.py` con los datos reales que genere la gestión en vivo (llegadas y tiempos de atención), un login, la exportación a PDF y un recomendador automático de configuración de recursos.

## Flujo de trabajo

**Git**
- Nadie trabaja directamente en `main`. Cada tarea sale de `develop`: `git checkout develop`, `git pull`, `git checkout -b feature/nombre`.
- Al terminar una tarea: commit, push, merge a `develop` y push. `develop` pasa a `main` solo cuando todo está probado.
- Los archivos del núcleo (`simulacion.py`, `sistema_experto.py`, `escenarios.py`, `models.py`, `servicios.py`) se modifican avisando antes. `views.py`, `urls.py` y `templates/` pueden modificarse libremente.
- Antes de cada merge se ejecuta `python manage.py test`.
- `db.sqlite3` no se sube al repositorio. Cada persona crea la suya con `python manage.py migrate`.
- Los mensajes de commit llevan prefijo: `feat:`, `fix:`, `docs:`, `test:` o `chore:`.

**Trello.** Las tarjetas se mueven de To Do a Doing, Code review, Testing y Done. Cada una indica responsable, rama y fecha.

## Limitaciones conocidas

- Los parámetros son supuestos, no datos de un hospital real.
- Los tiempos de servicio usan distribución exponencial, una simplificación habitual en teoría de colas.
- Las reglas del sistema experto son un modelo didáctico y no sustituyen un protocolo médico.
- Una sola réplica varía bastante según la semilla; por eso `/comparar/` usa 10 repeticiones.

## Actualizaciones pendientes en el documento del proyecto

- Cambiar Streamlit por Django en el cronograma (Hito 4).
- Reemplazar el tablero Kanban de cuatro estados por el de seis columnas.
- Corregir la lista de preguntas específicas: el texto dice tres y contiene cuatro, con la tercera y la cuarta casi iguales.
- Describir el sistema experto de triaje como el componente de IA.