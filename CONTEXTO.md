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
- **Dos tipos de inferencia sobre la misma base de reglas:** encadenamiento hacia adelante (`clasificar`) y hacia atrás (`entrevistar`). Así se muestran los dos razonamientos clásicos de los sistemas expertos sin duplicar el conocimiento.
- **Hospital genérico con supuestos:** no se dispone de datos reales. Todos los valores están en `parametros.py` y pueden reemplazarse sin tocar la lógica.
- **Misma semilla en todos los escenarios:** los pacientes que llegan son los mismos en cada escenario, así la comparación es justa.
- **Núcleo separado de la web:** la lógica de IA y simulación es Python puro y no depende de Django. La capa web solo la consume.

## Qué está hecho en el núcleo (backend)

Todo lo necesario para que el sistema funcione existe. La interfaz se describe en la sección siguiente.

**Parámetros (`parametros.py`).** Concentra los supuestos. Valores por defecto: 7 pacientes por hora, 2 médicos, 2 ventanillas, jornada de 8 horas, y tiempos medios de servicio de 3 minutos en registro, 5 en admisión y 15 en consulta. Se asume que el 10 % de los pacientes es rojo, el 30 % amarillo y el 60 % verde. Los valores se eligieron para que los médicos trabajen con una ocupación alta (cerca del 90 % con 2 médicos): así el triaje y los recursos adicionales producen efectos visibles.
Con una sola ventanilla el cuello de botella pasaba al registro, por eso se usan dos. `LIMITES` define los rangos válidos y la simulación lanza `ValueError` si se exceden. `FACTOR_CONSULTA` ajusta el tiempo de consulta según la urgencia del caso (rojo 1,6; amarillo 1,2; verde 0,8). Con la distribución de urgencias base el promedio general es de 15 minutos; en la práctica la carga sube un poco, en parte porque los ajustes por edad convierten algunos casos verdes en amarillos, que duran más.

**Sistema experto (`sistema_experto.py`).** Contiene 35 reglas, de R1 a R35. Cada una tiene un identificador, los síntomas que exige (`si`), opcionalmente un contexto (`ctx`), la prioridad (rojo, amarillo o verde), la especialidad y el motivo que se usa en la explicación. Las especialidades que asigna son Emergencias, Cardiología, Medicina General, Traumatología, Ginecología, Odontología y Pediatría.

- *Encadenamiento hacia adelante (`clasificar`).* Activa todas las reglas cuyos síntomas y contexto están presentes y elige la de mayor prioridad; si empatan, la más específica, es decir, la que exige más síntomas y contexto. Aplica además dos ajustes: los pacientes de 12 años o menos sin emergencia pasan a Pediatría, y los de 65 años o más, o con atención preferente (embarazo o discapacidad), suben de verde a amarillo. Si ninguna regla aplica, devuelve verde y Medicina General, e informa los síntomas no reconocidos.
- *Reglas con contexto (R28 a R35).* Además de síntomas, exigen un antecedente (embarazo, hipertensión, diabetes, asma, defensas bajas) o una evolución de más de 3 días. Por ejemplo: dolor abdominal intenso con embarazo es rojo, dolor de cabeza intenso con hipertensión es rojo, y un resfrío que lleva más de 3 días sube de verde a amarillo. El contexto se entrega a `clasificar` como `{"antecedentes": [...], "dias_evolucion": n}`.
- *Encadenamiento hacia atrás (`entrevistar`).* Parte de una hipótesis (rojo, amarillo o verde) y pregunta solo lo necesario para confirmarla o descartarla. No guarda estado: recibe un diccionario `{hecho: True/False}` con todo lo respondido y devuelve la siguiente pregunta de sí o no (`pregunta.texto`) o el resultado final (`terminada: True`). Primero descarta las señales de alarma (rojo); con el motivo de consulta ya marcado, en amarillo y verde solo completa las reglas relacionadas con él. Con motivo de consulta hace entre 10 y 12 preguntas; sin él, pregunta por todo (hasta unas 30). El resultado final lo calcula `clasificar` con los hechos confirmados, por lo que ambos métodos coinciden.
- *Constantes y utilidades para formularios.* `SINTOMAS_ETIQUETAS` (síntomas con su texto legible), `ANTECEDENTES_ETIQUETAS` (antecedentes válidos) y `texto_pregunta(hecho)`.

**Simulación (`simulacion.py`).** Modela el recorrido de cada paciente: llegada, registro, admisión, consulta y salida. Las ventanillas atienden registro y admisión; los médicos atienden la consulta con una cola de prioridad. Cuando el triaje está activado, cada paciente entra a esa cola con la prioridad que le asignó el sistema experto, y los casos rojos pasan primero; si está desactivado, se atiende por orden de llegada. Las llegadas siguen un proceso de Poisson y los tiempos de servicio una distribución exponencial. La duración de la consulta depende de la urgencia: `tiempo_consulta` es el promedio general y `FACTOR_CONSULTA` lo ajusta según el color del paciente; se puede desactivar con `tiempo_consulta_por_caso=False`. Los pacientes simulados se generan solo con reglas sin contexto, porque la simulación no genera antecedentes. Se pueden correr varias repeticiones independientes, que se promedian e incluyen un intervalo de confianza del 95 % para la espera promedio. La "espera" es el tiempo en cola y no incluye la duración de la atención.

Entre las métricas que entrega están la espera promedio, la máxima y el percentil 90, la espera por etapa y por prioridad, la ocupación de médicos y ventanillas, la cola máxima y `evolucion_cola`, una lista `[[minuto, pacientes_en_cola], ...]` lista para graficar.

**Escenarios (`escenarios.py`).** Hay seis, todos con la misma semilla: `base` (sin triaje, 2 médicos), `con_triaje`, `mas_medicos` (3 médicos sin triaje), `triaje_y_medicos`, `demanda_alta` (10 pacientes por hora, 3 médicos, sin triaje) y `demanda_alta_triaje`. `comparar_escenarios()` devuelve los resultados con el nombre de cada escenario y `mejora_vs_base_pct`, que queda en `None` en los de demanda alta porque ya no comparten pacientes con el base.

**Base de datos y gestión (`models.py`, `servicios.py`).** El modelo `Simulacion` guarda cada simulación ejecutada con su configuración y su resultado completo. El modelo `Paciente` guarda el turno (T-001, consecutivo por día), cédula, nombre, edad, síntomas, atención preferente, prioridad y especialidad asignadas por el sistema experto, explicación, estado (`espera`, `atencion`, `atendido`), consultorio y las horas de llegada, inicio y fin de atención. El contexto del paciente (antecedentes y evolución) influye en la clasificación pero no se guarda, por lo que no requiere migración. Las funciones de `servicios.py` son el punto de conexión entre la web y el resto del sistema.

**Pruebas (`tests.py`).** Son 91 pruebas automáticas del sistema experto (incluidas las reglas con contexto y la entrevista guiada), la simulación, los escenarios, los servicios, el formato, los gráficos y las páginas. Se ejecutan con `python manage.py test`. No forman parte del sistema en ejecución; sirven para detectar errores al modificar el código.

## Qué se hizo en la interfaz (rama `feature/interfaz`)

En esa rama no se modificó ningún archivo del núcleo (`simulacion.py`, `sistema_experto.py`, `escenarios.py`, `models.py`, `servicios.py`, `parametros.py`). Todo el trabajo está en vistas, rutas, plantillas, archivos estáticos, el módulo `graficos.py`, los filtros de `templatetags/formato.py` y las pruebas. Las páginas de prueba sin diseño de la primera versión se reemplazaron por la interfaz definitiva, conservando sus ideas para lectores no técnicos: nombres descriptivos (por ejemplo "El 90 % esperó menos de" en vez de "percentil 90"), frases de resumen y tiempos en minutos con su equivalente en horas.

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

**Comparación (`/comparar/`).** Destaca el resultado principal para la exposición: cuánto reduce el triaje la espera de los pacientes rojos. Las cifras se calculan con `efecto_triaje_en_rojos()` a partir de los resultados, no están escritas a mano. Incluye además la espera promedio por escenario, la espera por color y la tabla completa.

**Historial (`/historial/`).** Resumen en tarjetas (simulaciones guardadas, menor espera promedio y última simulación) y tabla con barra de ocupación de médicos.

**Filtros (`templatetags/formato.py`).** `con_horas` (minutos con su equivalente en horas), `espera_corta` (45 min, 2 h 3 min) y `cambio_corto` (−78 %) para tablas e indicadores; el valor exacto queda en el texto que aparece al pasar el mouse.

## Resultados observados

Con semilla 42 y 10 repeticiones (valores aproximados, en minutos; los exactos están en `/comparar/`). La espera promedio es el total de registro, admisión y consulta; las esperas por color son solo la espera para ver al médico.

| Escenario | Espera promedio | Espera máxima | Ocupación de médicos | Rojo | Amarillo | Verde |
|---|---|---|---|---|---|---|
| Base (2 médicos, sin triaje) | 44,1 | 98,4 | 90 % | 46,4 | 38,8 | 40,6 |
| Con triaje (2 médicos) | 57,7 | 205,8 | 90 % | 7,1 | 21,8 | 103,4 |
| 3 médicos, sin triaje | 7,8 | 36,1 | 67 % | 5,4 | 4,0 | 4,8 |
| 3 médicos, con triaje | 8,2 | 55,2 | 67 % | 2,3 | 3,0 | 7,7 |
| Demanda alta (10 pacientes por hora, 3 médicos), sin triaje | 35,8 | 82,9 | 88 % | 26,8 | 24,5 | 26,7 |
| Demanda alta, con triaje | 41,4 | 167,9 | 87 % | 5,1 | 13,4 | 61,4 |

- **El triaje protege a los casos graves.** Con 2 médicos, la espera de los casos rojos baja de unos 46 a unos 7 minutos (85 % menos), y con demanda alta de unos 27 a unos 5.
- **El triaje no reduce el promedio y puede aumentarlo.** Con 2 médicos la espera promedio sube un 31 %. Los casos rojos duran más (los tiempos de consulta dependen de la urgencia) y se atienden primero; atender antes los casos largos aumenta el promedio, y atender antes los cortos lo minimiza. El triaje ordena por urgencia, no por duración. Los casos verdes esperan más de una hora y media y la espera máxima supera las 3 horas.
- **Agregar recursos es lo que reduce la espera general.** Pasar de 2 a 3 médicos baja el promedio cerca de un 82 %. Con esa capacidad el triaje aporta poco, porque casi no hay cola que ordenar.

La conclusión es que el triaje reparte la espera según la urgencia y es más útil cuando el hospital está saturado; cuando hay capacidad de sobra, lo que reduce la espera es agregar recursos. Una política que combine la urgencia con la duración estimada de la consulta podría reducir el costo del triaje sobre el promedio.

## Funciones del núcleo que consume la interfaz

La interfaz obtiene los datos de estas funciones, de modo que la lógica de IA, simulación y gestión viva en un solo lugar. Sus firmas se mantienen estables; si hiciera falta cambiarlas, conviene avisar al equipo:

- `clasificar(sintomas, edad=None, preferente=False, contexto=None)` devuelve `prioridad`, `especialidad`, `explicacion`, `reglas` y `sintomas_desconocidos`. El contexto es `{"antecedentes": [...], "dias_evolucion": n}` y es opcional.
- `entrevistar(respuestas=None, edad=None, preferente=False)` devuelve la siguiente pregunta o el resultado final, según se describió arriba.
- `ejecutar_simulacion(config)` devuelve las métricas descritas arriba. Lo no indicado en `config` se toma de `parametros.py`.
- `comparar_escenarios()` devuelve `{clave: resultado}` con `nombre` y `mejora_vs_base_pct`.
- Las funciones de `servicios.py`, detalladas en la sección siguiente.
- Los modelos `Paciente` y `Simulacion`. Si se modifican, se debe generar la migración con `python manage.py makemigrations` y subirla al repositorio.

Esto aplica al núcleo (archivos `.py` de lógica y datos). Las vistas, las rutas y las plantillas pueden modificarse o reemplazarse libremente.

## Cómo está conectada la página de gestión

La página `/gestion/` está conectada al backend mediante `servicios.py`:

| Elemento de la página | Función |
|---|---|
| Expedir nuevo turno | `registrar_paciente(nombre, edad, sintomas, cedula, preferente, contexto)` |
| Cola de espera actual | `cola_de_espera(especialidad=None)` |
| Pacientes en consultorio | `pacientes_en_atencion()` |
| Llamar siguiente paciente | `atender_siguiente(consultorio, especialidad=None)` |
| Finalizar | `finalizar_atencion(paciente_id)` |
| Tarjetas de en espera, atendidos y tiempo promedio | `resumen_cola()` |

El orden de la cola es: rojos primero, luego amarillos y verdes; dentro de cada color, los preferentes primero y después por orden de llegada. Un paciente pasa por tres estados: en espera, en atención y atendido. `tiempo_promedio_espera()` calcula el promedio real, en minutos, entre la llegada y el momento en que lo llaman.

Las diferencias entre el diseño original de la página y el sistema quedaron resueltas así:

- **Especialidad.** El formulario no tiene selector de especialidad: muestra los síntomas como casillas (`SINTOMAS_ETIQUETAS`) y la especialidad la decide el sistema experto.
- **Atención preferente.** Es una casilla que se envía como `preferente=True` a `registrar_paciente`; en la cola aparece la etiqueta "Preferente".
- **Odontología.** El sistema experto la incluye (reglas R26 y R27, con los síntomas dolor dental e inflamación facial).

Todos los datos se guardan en el servidor mediante las funciones de `servicios.py`, no solo en el navegador.

## Qué falta

El núcleo está completo. El trabajo pendiente corresponde sobre todo al segundo integrante del equipo.

### 1. Adaptar la interfaz a los cambios del núcleo

Son ajustes necesarios para que lo ya hecho siga funcionando bien con las reglas nuevas:

- **Agrupación de síntomas en `/triaje/` y `/gestion/`.** `sintomas_agrupados()` ubica cada síntoma según las reglas de `REGLAS`. Las reglas R28 a R35 son de contexto (tienen la clave `ctx`) y repiten síntomas que ya existían. Esa función debe ignorarlas (por ejemplo, con `if r.get("ctx"): continue`); de lo contrario, síntomas como dolor abdominal intenso o dolor de cabeza intenso podrían pasar a la columna de signos de alarma.
- **Selectores de especialidad.** Si algún selector o filtro tiene la lista de especialidades escrita a mano, agregar Odontología. Lo ideal es obtenerla de los datos.
- **Pruebas.** Ejecutar `python manage.py test` y ajustar las pruebas de la interfaz que dependan del número de reglas o de resultados numéricos de la simulación.
- **Textos.** Actualizar el glosario y las explicaciones de la simulación para mencionar que el tiempo de consulta depende de la urgencia del caso.

### 2. Aprovechar las funciones nuevas (opcional)

- **Contexto del paciente.** En `/gestion/` y `/triaje/`, agregar casillas de antecedentes (con `ANTECEDENTES_ETIQUETAS`) y un campo de días de evolución, y enviarlos como `contexto={"antecedentes": [...], "dias_evolucion": n}` a `registrar_paciente` y a `clasificar`.
- **Entrevista guiada.** Una página que muestre una pregunta de sí o no cada vez. Se marca el motivo de consulta, las respuestas se guardan en la sesión y, en cada paso, se llama a `entrevistar(respuestas, edad, preferente)`: mientras `terminada` sea falso se muestra `pregunta.texto`, y cuando sea verdadero se muestra `resultado` con el mismo formato que el triaje. Conviene mostrar también el avance y el motivo de la decisión.

### 3. Pruebas con distintos parámetros

Probar la simulación con distintos valores y registrar los resultados (`feature/pruebas-parametros`). El historial y la comparación sirven de apoyo; los gráficos se pueden descargar como imagen desde el botón de cada uno.

### 4. Despliegue

Hasta ahora el sistema se ejecuta solo en `localhost`. Para publicarlo se necesitan estos cambios en `config/settings.py` y en el repositorio:

- Leer `SECRET_KEY` y `DEBUG` de variables de entorno, con `DEBUG = False` en el servidor.
- Definir `ALLOWED_HOSTS` con el dominio del servicio y, si el servicio lo exige, `CSRF_TRUSTED_ORIGINS`.
- Definir `STATIC_ROOT` y ejecutar `python manage.py collectstatic` en el servidor. En servicios que no sirven archivos estáticos por sí mismos se puede usar WhiteNoise.
- Mantener `requirements.txt` actualizado (el servidor instala desde ese archivo).

Opciones razonables para un proyecto universitario: **PythonAnywhere**, que tiene un plan gratuito, soporta Django y permite usar SQLite sin configuración adicional, y **Render** o **Railway**, que despliegan directamente desde el repositorio de GitHub, aunque sus planes gratuitos tienen límites (por ejemplo, el servicio se suspende por inactividad, y en general el disco no es permanente, por lo que SQLite perdería los datos y habría que usar PostgreSQL). Se recomienda decidir el servicio y documentar los pasos reales en el README al terminar.

Consideraciones: la aplicación no tiene inicio de sesión, por lo que cualquier persona con el enlace puede ver y modificar la cola de pacientes. En un despliegue público deben usarse solo datos ficticios, o agregar un login antes de publicar.

### 5. Informe final, capturas y presentación

Trabajo en `feature/informe`. Las capturas pueden tomarse de la aplicación en ejecución o del despliegue.

### Ideas opcionales

Calibrar `parametros.py` con los datos reales que genere la gestión en vivo (llegadas y tiempos de atención), llegadas variables según la hora del día, un login con roles, la exportación a PDF y un recomendador automático de configuración de recursos.

## Flujo de trabajo

**Git**
- Nadie trabaja directamente en `main`. Cada tarea sale de `develop`: `git checkout develop`, `git pull`, `git checkout -b feature/nombre`.
- Al terminar una tarea: commit, push, merge a `develop` y push. `develop` pasa a `main` solo cuando todo está probado.
- Los archivos del núcleo (`simulacion.py`, `sistema_experto.py`, `escenarios.py`, `models.py`, `servicios.py`, `parametros.py`) se modifican avisando antes. `views.py`, `urls.py` y `templates/` pueden modificarse libremente.
- Antes de cada merge se ejecuta `python manage.py test`.
- `db.sqlite3` no se sube al repositorio. Cada persona crea la suya con `python manage.py migrate`.
- Los mensajes de commit llevan prefijo: `feat:`, `fix:`, `docs:`, `test:` o `chore:`.

**Trello.** Las tarjetas se mueven de To Do a Doing, Code review, Testing y Done. Cada una indica responsable, rama y fecha.

## Limitaciones conocidas

- Los parámetros son supuestos, no datos de un hospital real.
- Los tiempos de servicio usan distribución exponencial, una simplificación habitual en teoría de colas.
- Las reglas del sistema experto son un modelo didáctico y no sustituyen un protocolo médico.
- El ajuste pediátrico envía a Pediatría a todo paciente de 12 años o menos que no sea una emergencia, incluso con síntomas de Odontología.
- La simulación genera pacientes solo con reglas sin contexto, por lo que las reglas con contexto se prueban con `clasificar`, `entrevistar` y la gestión en vivo, pero no influyen en la simulación.
- Una sola réplica varía bastante según la semilla; por eso `/comparar/` usa 10 repeticiones.
- La aplicación no tiene inicio de sesión.

## Actualizaciones pendientes en el documento del proyecto

- Cambiar Streamlit por Django en el cronograma (Hito 4).
- Reemplazar el tablero Kanban de cuatro estados por el de seis columnas.
- Corregir la lista de preguntas específicas: el texto dice tres y contiene cuatro, con la tercera y la cuarta casi iguales.
- Describir el sistema experto de triaje como el componente de IA, incluyendo el razonamiento hacia adelante y hacia atrás.