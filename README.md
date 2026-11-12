# Sistema de gestión y simulación de colas para la atención hospitalaria en Bolivia

Proyecto de la carrera de Ingeniería de Sistemas, Universidad Salesiana de Bolivia (La Paz, 2026).
Materia: Inteligencia Artificial 1. Docente: Ing. Danilo Ariel Chambi Camacho.

## Descripción

Aplicación web que modela la atención de pacientes asegurados en un hospital genérico de segundo nivel. Combina dos componentes:

1. **Gestión de la cola de pacientes:** expedición de turnos, clasificación por urgencia, asignación a consultorios y control de la atención.
2. **Simulación de colas:** modelo de eventos discretos que reproduce una jornada del hospital, mide los tiempos de espera y compara escenarios (con y sin triaje, distinto número de médicos, distinta demanda).

La inteligencia artificial es un **sistema experto basado en reglas** que realiza el triaje: asigna prioridad (rojo, amarillo, verde) y especialidad a cada paciente, y explica su decisión.

## Tecnologías

| Componente | Tecnología |
|---|---|
| Lenguaje | Python 3.11 o superior |
| Framework web | Django |
| Simulación | SimPy |
| Base de datos | SQLite |
| Interfaz | HTML con plantillas de Django (diseño con Bootstrap en desarrollo) |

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

Para ejecutar las pruebas automáticas:

```powershell
python manage.py test
```

Para acceder al panel de administración (opcional):

```powershell
python manage.py createsuperuser
```

y entrar a `http://127.0.0.1:8000/admin/`.

## Estructura del proyecto

```
├── config/                  Configuración de Django
├── colas/
│   ├── parametros.py        Parámetros, supuestos y límites de validación
│   ├── sistema_experto.py   Sistema experto de triaje (IA)
│   ├── simulacion.py        Modelo de simulación con SimPy
│   ├── escenarios.py        Escenarios predefinidos y comparación
│   ├── models.py            Modelos: Simulacion y Paciente
│   ├── servicios.py         Funciones de gestión de la cola y persistencia
│   ├── views.py, urls.py    Vistas y rutas
│   ├── templates/colas/     Plantillas HTML
│   ├── templatetags/        Filtros de formato (minutos y horas)
│   ├── admin.py             Registro de modelos en el panel de administración
│   └── tests.py             Pruebas automáticas
├── manage.py
├── requirements.txt
├── README.md
└── CONTEXTO.md              Contexto completo del proyecto y trabajo pendiente
```

## Páginas disponibles

| Ruta | Función |
|---|---|
| `/` | Simular una jornada con parámetros configurables |
| `/comparar/` | Comparar seis escenarios predefinidos |
| `/triaje/` | Clasificar un paciente a partir de sus síntomas |
| `/historial/` | Consultar las simulaciones guardadas |
| `/admin/` | Panel de administración de Django |

Los tiempos se muestran en minutos y, cuando superan una hora, con su equivalente en horas.

## Módulos principales

### Sistema experto (`sistema_experto.py`)

Base de 25 reglas con encadenamiento hacia adelante. Se disparan todas las reglas cuyas condiciones se cumplen y se elige la de mayor prioridad; en caso de empate, la más específica. Ajustes adicionales:

- Pacientes de 12 años o menos (sin emergencia) se derivan a Pediatría.
- Pacientes de 65 años o más, o con atención preferente (embarazo o discapacidad), pasan de verde a amarillo.
- Los síntomas no reconocidos se informan en el resultado.

```python
clasificar(["dolor_pecho"], edad=40, preferente=False)
# -> {"prioridad", "especialidad", "explicacion", "reglas", "sintomas_desconocidos"}
```

`SINTOMAS_ETIQUETAS` contiene los síntomas válidos con su texto legible, para construir formularios.

### Simulación (`simulacion.py`)

Modelo de eventos discretos: llegada, registro, admisión y consulta médica. Las llegadas siguen un proceso de Poisson y los tiempos de servicio una distribución exponencial. Las ventanillas atienden registro y admisión; los médicos atienden la consulta con una cola de prioridad que usa el resultado del triaje cuando está activado.

```python
ejecutar_simulacion({"num_medicos": 3, "usar_triaje": True, "replicas": 10})
```

Devuelve: `espera_promedio`, `espera_maxima`, `percentil_90`, `atendidos`, `esperas_por_etapa`, `espera_consulta_por_prioridad`, `utilizacion_medicos`, `utilizacion_ventanillas`, `cola_maxima_consulta`, `evolucion_cola`, `replicas` e `intervalo_confianza` (95 %, solo con más de una réplica). Los valores no indicados se toman de `parametros.py`. Lanza `ValueError` si algún valor está fuera de `LIMITES`.

### Escenarios (`escenarios.py`)

`comparar_escenarios()` ejecuta seis escenarios con la misma semilla, de modo que todos reciben los mismos pacientes, e incluye `mejora_vs_base_pct` respecto al escenario base.

### Gestión de la cola (`models.py`, `servicios.py`)

| Función | Descripción |
|---|---|
| `registrar_paciente(nombre, edad, sintomas, cedula, preferente)` | Clasifica al paciente, asigna turno (T-001, T-002...) y lo agrega a la cola |
| `cola_de_espera(especialidad=None)` | Pacientes en espera: primero rojos, luego preferentes, luego por llegada |
| `pacientes_en_atencion()` | Pacientes que están siendo atendidos en un consultorio |
| `atender_siguiente(consultorio, especialidad=None)` | Llama al primero de la cola y lo asigna a un consultorio |
| `finalizar_atencion(paciente_id)` | Marca la atención como terminada |
| `tiempo_promedio_espera()` | Espera real promedio, en minutos |
| `resumen_cola()` | Contadores: en espera, en atención, atendidos y espera promedio |
| `guardar_simulacion(config, resultado)` | Guarda una simulación en el historial |

Estados de un paciente: en espera, en atención, atendido.

## Parámetros y supuestos

Los valores de la simulación están en `colas/parametros.py`. Se asume un hospital genérico de segundo nivel; todos los datos son supuestos iniciales y pueden reemplazarse por datos reales sin modificar el código.

## Estado del proyecto

- **Completado:** lógica del sistema experto, simulación, escenarios, base de datos, funciones de gestión de la cola, páginas funcionales sin diseño y pruebas automáticas.
- **Pendiente:** diseño visual con Bootstrap, gráficos, y la página de gestión en vivo conectada a `servicios.py`.

El detalle del trabajo pendiente está en [CONTEXTO.md](CONTEXTO.md).

## Flujo de trabajo con Git

- `main`: versión estable.
- `develop`: integración del trabajo.
- `feature/<nombre>`: una rama por tarea, creada desde `develop`.

Mensajes de commit con prefijo: `feat:`, `fix:`, `docs:`, `test:`, `chore:`.