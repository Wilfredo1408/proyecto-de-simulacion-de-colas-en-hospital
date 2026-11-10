# Simulación de colas para mejorar la atención hospitalaria en Bolivia

Proyecto de la Universidad Salesiana de Bolivia, Ingeniería de Sistemas.
Tecnologías: Python, Django, SimPy.

## Instalación
1. python -m venv venv
2. venv\Scripts\activate
3. pip install -r requirements.txt
4. python manage.py runserver

## Estructura
- colas/sistema_experto.py: reglas de triaje (IA)
- colas/simulacion.py: modelo SimPy
- colas/escenarios.py: escenarios a comparar

## Parámetros y supuestos
Los valores de la simulación están en `colas/parametros.py`.
Se asume un hospital genérico de segundo nivel. Todos los datos son
supuestos iniciales y pueden reemplazarse por datos reales sin cambiar el código.