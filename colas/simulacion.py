"""
Simulación de colas de un hospital de segundo nivel con SimPy.

Flujo de cada paciente:
  llegada -> registro -> admisión -> consulta médica -> salida

- Registro y admisión comparten las ventanillas (Resource).
- La consulta usa los médicos (PriorityResource): si usar_triaje es True,
  el sistema experto decide la prioridad y los casos rojos pasan primero.
  Si es False, todos tienen la misma prioridad y se atiende por orden de llegada.

Todos los tiempos están en minutos.
"""
import random
from statistics import mean

import simpy

try:  # cuando se usa desde Django
    from .parametros import PARAMETROS, DISTRIBUCION_PRIORIDAD
    from .sistema_experto import clasificar, REGLAS
except ImportError:  # cuando se ejecuta directo: python colas/simulacion.py
    from parametros import PARAMETROS, DISTRIBUCION_PRIORIDAD
    from sistema_experto import clasificar, REGLAS

# En SimPy un número menor significa mayor prioridad.
PRIORIDAD_NUM = {"rojo": 0, "amarillo": 1, "verde": 2}


def _generar_paciente(rng, cfg):
    """Crea un paciente con síntomas, edad y todos sus tiempos de servicio.

    Los tiempos se sortean al llegar para que, con la misma semilla, los
    escenarios se comparen con los mismos pacientes (comparación justa).
    """
    colores = list(DISTRIBUCION_PRIORIDAD.keys())
    pesos = list(DISTRIBUCION_PRIORIDAD.values())
    color = rng.choices(colores, weights=pesos)[0]

    regla = rng.choice([r for r in REGLAS if r["prioridad"] == color])
    sintomas = list(regla["si"])
    edad = rng.randint(1, 12) if rng.random() < 0.25 else rng.randint(13, 85)

    triaje = clasificar(sintomas, edad)
    return {
        "sintomas": sintomas,
        "edad": edad,
        "prioridad": triaje["prioridad"],
        "especialidad": triaje["especialidad"],
        "t_registro": rng.expovariate(1 / cfg["tiempo_registro"]),
        "t_admision": rng.expovariate(1 / cfg["tiempo_admision"]),
        "t_consulta": rng.expovariate(1 / cfg["tiempo_consulta"]),
    }


def _paciente(env, datos, ventanillas, medicos, cfg, resultados):
    """Recorre las tres etapas y registra cuánto esperó en cada una."""
    # Etapa 1: registro
    t = env.now
    with ventanillas.request() as req:
        yield req
        espera_registro = env.now - t
        yield env.timeout(datos["t_registro"])

    # Etapa 2: admisión
    t = env.now
    with ventanillas.request() as req:
        yield req
        espera_admision = env.now - t
        yield env.timeout(datos["t_admision"])

    # Etapa 3: consulta (aquí actúa el triaje)
    prioridad = PRIORIDAD_NUM[datos["prioridad"]] if cfg["usar_triaje"] else 0
    t = env.now
    with medicos.request(priority=prioridad) as req:
        yield req
        espera_consulta = env.now - t
        yield env.timeout(datos["t_consulta"])

    resultados.append({
        "prioridad": datos["prioridad"],
        "registro": espera_registro,
        "admision": espera_admision,
        "consulta": espera_consulta,
        "total": espera_registro + espera_admision + espera_consulta,
    })


def _llegadas(env, rng, ventanillas, medicos, cfg, resultados):
    """Genera pacientes con tiempos entre llegadas exponenciales (Poisson)."""
    tasa_por_minuto = cfg["tasa_llegada"] / 60
    while True:
        yield env.timeout(rng.expovariate(tasa_por_minuto))
        if env.now > cfg["duracion"]:
            break
        datos = _generar_paciente(rng, cfg)
        env.process(_paciente(env, datos, ventanillas, medicos, cfg, resultados))


def ejecutar_simulacion(config: dict | None = None) -> dict:
    """
    config (todas las claves son opcionales; lo que falte se toma de parametros.py):
      tasa_llegada, tiempo_registro, tiempo_admision, tiempo_consulta,
      num_ventanillas, num_medicos, duracion, semilla, usar_triaje.

    Devuelve:
      espera_promedio, espera_maxima, atendidos, esperas_por_etapa,
      espera_consulta_por_prioridad (clave adicional)
    """
    cfg = {**PARAMETROS, **(config or {})}
    rng = random.Random(cfg["semilla"])

    env = simpy.Environment()
    ventanillas = simpy.Resource(env, capacity=cfg["num_ventanillas"])
    medicos = simpy.PriorityResource(env, capacity=cfg["num_medicos"])
    resultados = []

    env.process(_llegadas(env, rng, ventanillas, medicos, cfg, resultados))
    env.run()  # termina cuando se atendió a todos los que llegaron

    if not resultados:
        return {
            "espera_promedio": 0.0, "espera_maxima": 0.0, "atendidos": 0,
            "esperas_por_etapa": {"registro": 0.0, "admision": 0.0, "consulta": 0.0},
            "espera_consulta_por_prioridad": {},
        }

    por_prioridad = {}
    for color in PRIORIDAD_NUM:
        esperas = [r["consulta"] for r in resultados if r["prioridad"] == color]
        if esperas:
            por_prioridad[color] = round(mean(esperas), 2)

    return {
        "espera_promedio": round(mean(r["total"] for r in resultados), 2),
        "espera_maxima": round(max(r["total"] for r in resultados), 2),
        "atendidos": len(resultados),
        "esperas_por_etapa": {
            "registro": round(mean(r["registro"] for r in resultados), 2),
            "admision": round(mean(r["admision"] for r in resultados), 2),
            "consulta": round(mean(r["consulta"] for r in resultados), 2),
        },
        "espera_consulta_por_prioridad": por_prioridad,
    }


if __name__ == "__main__":
    # Prueba rápida: python colas/simulacion.py
    for triaje in (False, True):
        print(f"\n--- usar_triaje = {triaje} ---")
        for clave, valor in ejecutar_simulacion({"usar_triaje": triaje}).items():
            print(f"{clave}: {valor}")