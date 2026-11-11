# Simulación de colas para mejorar la atención hospitalaria en Bolivia

Proyecto de la Universidad Salesiana de Bolivia, Ingeniería de Sistemas.
Tecnologías: Python, Django, SimPy.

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
- `colas/parametros.py`: parámetros y supuestos (hospital genérico).
- `colas/sistema_experto.py`: triaje con 16 reglas (IA).
- `colas/simulacion.py`: modelo SimPy.
- `colas/escenarios.py`: escenarios a comparar.
- `colas/views.py`, `colas/urls.py`, `colas/templates/`: web mínima sin diseño.
- `TRASPASO.md`: qué está hecho y qué falta.

## Parámetros y supuestos
Los valores están en `colas/parametros.py`. Se asume un hospital genérico de
segundo nivel. Son supuestos iniciales y pueden reemplazarse por datos reales
sin cambiar el código.

## Sistema experto (IA)
`clasificar(["dolor_pecho"], edad=40)` devuelve `prioridad`, `especialidad`,
`explicacion` y `reglas`. Los síntomas válidos están en `SINTOMAS_CONOCIDOS`.

## Simulación
`ejecutar_simulacion({"num_medicos": 3, "usar_triaje": True})` devuelve
`espera_promedio`, `espera_maxima`, `atendidos`, `esperas_por_etapa` y
`espera_consulta_por_prioridad`. Lo no indicado se toma de `parametros.py`.

## Escenarios
`comparar_escenarios()` ejecuta los 4 escenarios con la misma semilla.