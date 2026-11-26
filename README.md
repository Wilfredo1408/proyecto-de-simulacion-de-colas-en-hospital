# Sistema de gestión y simulación de colas para la atención hospitalaria en Bolivia

Proyecto de la carrera de Ingeniería de Sistemas, Universidad Salesiana de Bolivia 

## Descripción

Aplicación web que modela la atención de pacientes asegurados en un hospital genérico de segundo nivel. Reúne dos componentes:

- **Simulación de colas:** modelo de eventos discretos que reproduce una jornada del hospital, mide los tiempos de espera y compara escenarios (con y sin triaje, distinto número de médicos, distinta demanda).
- **Gestión de la cola de pacientes:** expedición de turnos, clasificación por urgencia, asignación a consultorios y registro de los tiempos de atención.

La inteligencia artificial es un **sistema experto basado en reglas** que realiza el triaje: asigna a cada paciente una prioridad (rojo, amarillo o verde) y una especialidad, y explica el motivo de su decisión.

## Tecnologías

| Componente | Tecnología |
|---|---|
| Lenguaje | Python 3.11 o superior |
| Framework web | Django |
| Simulación | SimPy |
| Base de datos | SQLite |
| Interfaz | Bootstrap 5.3 y Bootstrap Icons (incluidos en el proyecto) |
| Gráficos | Plotly |

La interfaz funciona sin conexión a internet: Bootstrap está en `colas/static/vendor/` y Plotly.js se sirve desde el paquete `plotly` instalado.

## Instalación

```powershell
git clone https://github.com/Wilfredo1408/proyecto-de-simulacion-de-colas-en-hospital.git
cd proyecto-de-simulacion-de-colas-en-hospital
git checkout develop
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

La aplicación queda disponible en `http://127.0.0.1:8000/`.

### Pruebas

```powershell
python manage.py test
```

### Panel de administración (opcional)

```powershell
python manage.py createsuperuser
```

El panel está disponible en `http://127.0.0.1:8000/admin/`.

## Estructura del proyecto

```
├── config/                  Configuración de Django
├── colas/
│   ├── parametros.py        Parámetros, supuestos y límites de validación
│   ├── sistema_experto.py   Sistema experto de triaje
│   ├── simulacion.py        Modelo de simulación con SimPy
│   ├── escenarios.py        Escenarios predefinidos y comparación
│   ├── models.py            Modelos Simulacion y Paciente
│   ├── servicios.py         Gestión de la cola y persistencia
│   ├── graficos.py          Gráficos de Plotly a partir de los resultados
│   ├── views.py, urls.py    Vistas y rutas
│   ├── templates/colas/     Plantillas HTML (base.html y una por página)
│   ├── static/colas/        Estilos (estilos.css) y JavaScript (formularios.js)
│   ├── static/vendor/       Bootstrap y Bootstrap Icons
│   ├── templatetags/        Filtros de formato (minutos, horas y porcentajes)
│   ├── admin.py             Modelos en el panel de administración
│   └── tests.py             Pruebas automáticas
├── manage.py
├── requirements.txt
├── README.md
└── CONTEXTO.md              Contexto, decisiones y trabajo pendiente
```

## Módulos

### Sistema experto (`sistema_experto.py`)

Base de 25 reglas con encadenamiento hacia adelante. Se activan todas las reglas cuyas condiciones se cumplen y se elige la de mayor prioridad; en caso de empate, la más específica. Ajustes adicionales:

- Los pacientes de 12 años o menos, sin emergencia, se derivan a Pediatría.
- Los pacientes de 65 años o más, o con atención preferente (embarazo o discapacidad), pasan de prioridad verde a amarilla.
- Los síntomas no reconocidos se informan en el resultado.

```python
clasificar(["dolor_pecho"], edad=40, preferente=False)
# {"prioridad", "especialidad", "explicacion", "reglas", "sintomas_desconocidos"}
```

`SINTOMAS_ETIQUETAS` contiene los síntomas válidos con su texto legible.

### Simulación (`simulacion.py`)

Modelo de eventos discretos con las etapas de llegada, registro, admisión y consulta médica. Las llegadas siguen un proceso de Poisson y los tiempos de servicio una distribución exponencial. Las ventanillas atienden el registro y la admisión; los médicos atienden la consulta mediante una cola de prioridad que utiliza el resultado del triaje cuando está activado.

```python
ejecutar_simulacion({"num_medicos": 3, "usar_triaje": True, "replicas": 10})
```

Resultado: `espera_promedio`, `espera_maxima`, `percentil_90`, `atendidos`, `esperas_por_etapa`, `espera_consulta_por_prioridad`, `utilizacion_medicos`, `utilizacion_ventanillas`, `cola_maxima_consulta`, `evolucion_cola`, `replicas` e `intervalo_confianza` (95 %, con más de una réplica). Los valores no indicados se toman de `parametros.py`. Se lanza `ValueError` si algún valor está fuera de `LIMITES`.

### Escenarios (`escenarios.py`)

`comparar_escenarios()` ejecuta seis escenarios con la misma semilla, de modo que todos reciben los mismos pacientes, e incluye `mejora_vs_base_pct` respecto al escenario base.

### Gestión de la cola (`models.py`, `servicios.py`)

| Función | Descripción |
|---|---|
| `registrar_paciente(nombre, edad, sintomas, cedula, preferente)` | Clasifica al paciente, le asigna turno (T-001, T-002...) y lo agrega a la cola |
| `cola_de_espera(especialidad=None)` | Pacientes en espera: rojos primero, luego preferentes y luego por llegada |
| `pacientes_en_atencion()` | Pacientes atendidos actualmente en un consultorio |
| `atender_siguiente(consultorio, especialidad=None)` | Llama al primero de la cola y lo asigna a un consultorio |
| `finalizar_atencion(paciente_id)` | Registra el fin de la atención |
| `tiempo_promedio_espera()` | Espera real promedio, en minutos |
| `resumen_cola()` | Pacientes en espera, en atención, atendidos y espera promedio |
| `guardar_simulacion(config, resultado)` | Guarda una simulación en el historial |

Estados de un paciente: en espera, en atención y atendido.

### Gráficos (`graficos.py`)

Arma figuras de Plotly a partir de los resultados, sin calcular nada del modelo: espera por etapa, espera por prioridad y evolución de la fila (simulación), y para la comparación, la espera de los pacientes rojos sin y con triaje, la espera promedio por escenario y la espera por color en cada escenario. `efecto_triaje_en_rojos(comparacion)` devuelve cuánto baja la espera de los rojos en cada pareja de escenarios.

## Páginas

Todas comparten la plantilla `base.html`: menú con todas las secciones, colores de hospital y letra grande pensada para el proyector.

| Ruta | Función |
|---|---|
| `/gestion/` | Gestión de la cola en vivo: registrar pacientes y expedir turnos, cola de espera, llamar al siguiente a un consultorio libre, finalizar la atención e indicadores |
| `/triaje/` | Clasificación de un paciente a partir de sus síntomas |
| `/` | Simulación de una jornada con parámetros configurables, indicadores y gráficos |
| `/comparar/` | Comparación de los seis escenarios, con el efecto del triaje en los pacientes rojos destacado |
| `/historial/` | Simulaciones guardadas, con resumen |
| `/admin/` | Panel de administración de Django |

En la gestión en vivo, la especialidad no se elige: la decide el sistema experto según los síntomas. Un consultorio que ya atiende a un paciente no puede recibir a otro hasta que se finalice esa atención. Los botones de los formularios se desactivan y muestran "Procesando..." al enviarse, para evitar registros duplicados.

## Parámetros y supuestos

Los valores de la simulación se definen en `colas/parametros.py`. Se asume un hospital genérico de segundo nivel. Todos los datos son supuestos iniciales y pueden sustituirse por datos reales sin modificar la lógica.

## Estado del proyecto

| Componente | Estado |
|---|---|
| Sistema experto de triaje | Completado |
| Simulación y escenarios | Completado |
| Base de datos y funciones de gestión de la cola | Completado |
| Pruebas automáticas (78) | Completado |
| Interfaz de usuario | Completado |
| Página de gestión en vivo | Completado |
| Gráficos | Completado |
| Odontología en el sistema experto | Pendiente |
| Pruebas con distintos parámetros, informe y presentación | Pendiente |

El detalle de las tareas pendientes se encuentra en [CONTEXTO.md](CONTEXTO.md).

## Flujo de trabajo con Git

- `main`: versión estable.
- `develop`: integración del trabajo.
- `feature/<nombre>`: una rama por tarea, creada a partir de `develop`.

Los mensajes de commit usan prefijos: `feat:`, `fix:`, `docs:`, `test:`, `chore:`.