# Traspaso del proyecto

## Qué es
Simulación de colas de un hospital genérico de segundo nivel (pacientes
asegurados). Mide tiempos de espera y compara escenarios. La IA es un sistema
experto de triaje basado en reglas. Stack: Python, Django, SimPy, SQLite.

## Qué está hecho (primera mitad)
- Proyecto Django base, ramas `main` y `develop`.
- `parametros.py`: supuestos, réplicas y límites de validación.
- `sistema_experto.py`: 25 reglas, ajuste por edad y explicación de cada decisión.
- `simulacion.py`: registro -> admisión -> consulta, con PriorityResource,
  réplicas, intervalo de confianza, utilización, cola máxima y evolución de la cola.
- `escenarios.py`: 6 escenarios, con porcentaje de mejora respecto a la base.
- Base de datos: modelos `Simulacion` y `Paciente`, admin y `servicios.py`.
- Páginas sin diseño, que extienden `base.html`: `/` (simular, se guarda en el
  historial), `/comparar/`, `/triaje/` y `/historial/`.
- 30 pruebas automáticas (`python manage.py test`).

## Resultados clave
- Con 2 médicos, el triaje baja mucho la espera de los casos rojos y sube la de
  los verdes; el promedio casi no cambia: el triaje reparte la espera según la urgencia.
- Pasar de 2 a 3 médicos baja la espera promedio de forma fuerte.
- Con 3 médicos el triaje aporta poco: ya hay capacidad de sobra.
(Los números exactos salen de `/comparar/` o de `python colas/escenarios.py`.)

## Contrato del núcleo (no cambiarlo sin avisar)
- `clasificar(sintomas, edad=None)` -> prioridad, especialidad, explicacion,
  reglas, sintomas_desconocidos
- `ejecutar_simulacion(config)` -> ver README (incluye `evolucion_cola`:
  `[[minuto, pacientes_en_cola], ...]`, lista para graficar)
- `comparar_escenarios()` -> {clave: resultado + "nombre" + "mejora_vs_base_pct"}
- `servicios.py`: `guardar_simulacion`, `registrar_paciente`, `cola_de_espera`,
  `atender_siguiente`

## Qué falta (segunda mitad), en orden
1. Diseño con Bootstrap sobre `base.html` (`feature/plantilla-base`).
2. Mejorar las páginas de parámetros y resultados (`feature/paginas-simulacion`).
3. Gráficos: espera por etapa, por prioridad y `evolucion_cola` (`feature/graficos`).
4. Cola en vivo, como el prototipo del anexo (`feature/cola-en-vivo`): usar
   `registrar_paciente`, `cola_de_espera` y `atender_siguiente`.
5. Comparación de escenarios con gráfico (`feature/comparar-escenarios`).
6. Pruebas con distintos parámetros (`feature/pruebas-parametros`).
7. Informe final, capturas y presentación (`feature/informe`).

## Reglas de Git
- Nadie trabaja en `main`. Cada tarea sale de `develop`:
  `git checkout develop`, `git pull`, `git checkout -b feature/nombre`.
- Al terminar: commit, push, merge a `develop`, push.
- `develop` pasa a `main` solo con todo probado.
- No tocar `simulacion.py`, `sistema_experto.py`, `escenarios.py`, `models.py` ni
  `servicios.py` sin avisar. Si cambias modelos: `python manage.py makemigrations`
  y sube la migración.
- Ejecutar `python manage.py test` antes de cada merge.

## Trello
Mover las tarjetas: To Do -> Doing -> Code review -> Testing -> Done.

## Pendiente en el documento del proyecto
Cambiar Streamlit por Django en el cronograma (Hito 4), y el tablero Kanban
de 4 estados por el de 6 columnas.