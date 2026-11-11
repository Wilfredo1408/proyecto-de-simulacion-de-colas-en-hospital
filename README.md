# Simulación de colas para mejorar la atención hospitalaria en Bolivia

Proyecto de la Universidad Salesiana de Bolivia, Ingeniería de Sistemas.
Tecnologías: Python, Django, SimPy, SQLite.

## Instalación
1. git clone https://github.com/Wilfredo1408/proyecto-de-simulacion-de-colas-en-hospital.git
2. git checkout develop
3. python -m venv venv
4. venv\Scripts\activate
5. pip install -r requirements.txt
6. python manage.py migrate
7. python manage.py runserver

Pruebas: `python manage.py test`

## Estructura
- `colas/parametros.py`: parámetros, supuestos y límites de validación (hospital genérico).
- `colas/sistema_experto.py`: triaje con 25 reglas (IA).
- `colas/simulacion.py`: modelo SimPy.
- `colas/escenarios.py`: escenarios a comparar.
- `colas/models.py`, `colas/servicios.py`, `colas/admin.py`: base de datos.
- `colas/views.py`, `colas/urls.py`, `colas/templates/`: páginas web.
- `TRASPASO.md`: qué está hecho y qué falta.

## Parámetros y supuestos
Los valores están en `colas/parametros.py`. Se asume un hospital genérico de
segundo nivel. Son supuestos iniciales y pueden reemplazarse por datos reales
sin cambiar el código. Los rangos válidos están en `LIMITES`.

## Sistema experto (IA)
Sistema basado en reglas con encadenamiento hacia adelante y explicación de
cada decisión. Además de las reglas por síntomas, ajusta por edad: los menores
de 13 años van a Pediatría (salvo emergencias) y los mayores de 64 con
prioridad verde pasan a amarillo.
`clasificar(["dolor_pecho"], edad=40)` devuelve `prioridad`, `especialidad`,
`explicacion`, `reglas` y `sintomas_desconocidos`.
`SINTOMAS_ETIQUETAS` da los síntomas válidos con su texto para formularios.

## Simulación
`ejecutar_simulacion({"num_medicos": 3, "usar_triaje": True, "replicas": 10})`
modela llegadas (Poisson), registro, admisión y consulta con prioridad.
Devuelve `espera_promedio`, `espera_maxima`, `percentil_90`, `atendidos`,
`esperas_por_etapa`, `espera_consulta_por_prioridad`, `utilizacion_medicos`,
`utilizacion_ventanillas`, `cola_maxima_consulta`, `evolucion_cola`
(para gráficos), `replicas` e `intervalo_confianza` (95 %, solo con más de una
réplica). Lo no indicado se toma de `parametros.py` y lanza `ValueError` si un
valor está fuera de `LIMITES`.

## Escenarios
`comparar_escenarios()` ejecuta 6 escenarios con la misma semilla e incluye
`mejora_vs_base_pct`.

## Base de datos
- `Simulacion`: cada simulación ejecutada, con configuración y resultado completo.
- `Paciente`: pacientes clasificados por el sistema experto (cola de espera).
- `servicios.py`: `guardar_simulacion`, `registrar_paciente`, `cola_de_espera`,
  `atender_siguiente`. Los datos se ven también en `/admin/`.