"""
Simulación de colas de un hospital de segundo nivel con SimPy.

Flujo de cada paciente:
  llegada -> registro -> admisión -> consulta médica -> salida

- Registro y admisión comparten las ventanillas (Resource).
- La consulta usa los médicos (PriorityResource): si usar_triaje es True,
  el sistema experto decide la prioridad y los casos rojos pasan primero.
  Si es False, todos tienen la misma prioridad (orden de llegada).
- Con replicas > 1 se corren simulaciones independientes y se entregan
  promedios con un intervalo de confianza del 95 % para la espera promedio.

Todos los tiempos están en minutos.
"""
import random
from math import ceil, sqrt
from statistics import mean, stdev

import simpy

try:  # cuando se usa desde Django
    from .parametros import PARAMETROS, DISTRIBUCION_PRIORIDAD, LIMITES, FACTOR_CONSULTA
    from .sistema_experto import clasificar, REGLAS
except ImportError:  # cuando se ejecuta directo: python colas/simulacion.py
    from parametros import PARAMETROS, DISTRIBUCION_PRIORIDAD, LIMITES, FACTOR_CONSULTA
    from sistema_experto import clasificar, REGLAS

# En SimPy un número menor significa mayor prioridad.
PRIORIDAD_NUM = {"rojo": 0, "amarillo": 1, "verde": 2}

# Valor t de Student (95 %) según el número de réplicas.
T_CRITICO = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57,
             7: 2.45, 8: 2.36, 9: 2.31, 10: 2.26}


def _validar(cfg):
    for clave, (minimo, maximo) in LIMITES.items():
        valor = cfg.get(clave)
        if valor is None or not (minimo <= valor <= maximo):
            raise ValueError(f"{clave} debe estar entre {minimo} y {maximo}")


def _percentil(valores, p):
    ordenados = sorted(valores)
    return ordenados[max(0, ceil(p / 100 * len(ordenados)) - 1)]


def _generar_paciente(rng, cfg):
    """Crea un paciente con síntomas, edad y todos sus tiempos de servicio.

    Los tiempos se sortean al llegar para que, con la misma semilla, los
    escenarios se comparen con los mismos pacientes (comparación justa).
    El tiempo de consulta depende de la urgencia del caso: "tiempo_consulta"
    es el promedio general y FACTOR_CONSULTA lo ajusta por color.
    """
    color = rng.choices(list(DISTRIBUCION_PRIORIDAD),
                        weights=list(DISTRIBUCION_PRIORIDAD.values()))[0]
    # Solo reglas sin contexto: la simulación no genera antecedentes.
    regla = rng.choice([r for r in REGLAS
                        if r["prioridad"] == color and not r.get("ctx")])
    sintomas = list(regla["si"])
    es_nino = rng.random() < cfg["proporcion_pediatrica"]
    edad = rng.randint(1, 12) if es_nino else rng.randint(13, 85)

    triaje = clasificar(sintomas, edad)
    factor = FACTOR_CONSULTA[triaje["prioridad"]] if cfg["tiempo_consulta_por_caso"] else 1.0
    return {
        "prioridad": triaje["prioridad"],
        "t_registro": rng.expovariate(1 / cfg["tiempo_registro"]),
        "t_admision": rng.expovariate(1 / cfg["tiempo_admision"]),
        "t_consulta": rng.expovariate(1 / (cfg["tiempo_consulta"] * factor)),
    }


def _paciente(env, datos, ventanillas, medicos, cfg, resultados, uso):
    """Recorre las tres etapas y registra cuánto esperó en cada una."""
    t = env.now
    with ventanillas.request() as req:
        yield req
        espera_registro = env.now - t
        yield env.timeout(datos["t_registro"])
    uso["ventanillas"] += datos["t_registro"]

    t = env.now
    with ventanillas.request() as req:
        yield req
        espera_admision = env.now - t
        yield env.timeout(datos["t_admision"])
    uso["ventanillas"] += datos["t_admision"]

    # Consulta: aquí actúa el triaje.
    prioridad = PRIORIDAD_NUM[datos["prioridad"]] if cfg["usar_triaje"] else 0
    t = env.now
    with medicos.request(priority=prioridad) as req:
        uso["cola_max"] = max(uso["cola_max"], len(medicos.queue))
        yield req
        espera_consulta = env.now - t
        yield env.timeout(datos["t_consulta"])
    uso["medicos"] += datos["t_consulta"]

    resultados.append({
        "prioridad": datos["prioridad"],
        "registro": espera_registro,
        "admision": espera_admision,
        "consulta": espera_consulta,
        "total": espera_registro + espera_admision + espera_consulta,
    })


def _llegadas(env, rng, ventanillas, medicos, cfg, resultados, uso):
    """Genera pacientes con tiempos entre llegadas exponenciales (Poisson)."""
    tasa_por_minuto = cfg["tasa_llegada"] / 60
    while True:
        yield env.timeout(rng.expovariate(tasa_por_minuto))
        if env.now > cfg["duracion"]:
            break
        datos = _generar_paciente(rng, cfg)
        env.process(_paciente(env, datos, ventanillas, medicos, cfg, resultados, uso))


def _monitor(env, medicos, cfg, serie):
    """Mide cada cierto tiempo cuántos pacientes esperan por un médico."""
    while env.now <= cfg["duracion"]:
        serie.append([round(env.now), len(medicos.queue)])
        yield env.timeout(cfg["intervalo_muestreo"])


def _resumir(resultados, uso, serie, fin, cfg):
    """Convierte los registros de una corrida en las métricas finales."""
    util_med = uso["medicos"] / (cfg["num_medicos"] * fin) * 100 if fin else 0.0
    util_ven = uso["ventanillas"] / (cfg["num_ventanillas"] * fin) * 100 if fin else 0.0

    if not resultados:
        return {
            "espera_promedio": 0.0, "espera_maxima": 0.0, "percentil_90": 0.0,
            "atendidos": 0,
            "esperas_por_etapa": {"registro": 0.0, "admision": 0.0, "consulta": 0.0},
            "espera_consulta_por_prioridad": {},
            "utilizacion_medicos": 0.0, "utilizacion_ventanillas": 0.0,
            "cola_maxima_consulta": 0, "evolucion_cola": serie,
        }

    totales = [r["total"] for r in resultados]
    por_prioridad = {}
    for color in PRIORIDAD_NUM:
        esperas = [r["consulta"] for r in resultados if r["prioridad"] == color]
        if esperas:
            por_prioridad[color] = round(mean(esperas), 2)

    return {
        "espera_promedio": round(mean(totales), 2),
        "espera_maxima": round(max(totales), 2),
        "percentil_90": round(_percentil(totales, 90), 2),
        "atendidos": len(resultados),
        "esperas_por_etapa": {
            "registro": round(mean(r["registro"] for r in resultados), 2),
            "admision": round(mean(r["admision"] for r in resultados), 2),
            "consulta": round(mean(r["consulta"] for r in resultados), 2),
        },
        "espera_consulta_por_prioridad": por_prioridad,
        "utilizacion_medicos": round(util_med, 1),
        "utilizacion_ventanillas": round(util_ven, 1),
        "cola_maxima_consulta": uso["cola_max"],
        "evolucion_cola": serie,
    }


def _simular_una(cfg, semilla):
    rng = random.Random(semilla)
    env = simpy.Environment()
    ventanillas = simpy.Resource(env, capacity=cfg["num_ventanillas"])
    medicos = simpy.PriorityResource(env, capacity=cfg["num_medicos"])
    resultados, serie = [], []
    uso = {"medicos": 0.0, "ventanillas": 0.0, "cola_max": 0}

    env.process(_llegadas(env, rng, ventanillas, medicos, cfg, resultados, uso))
    env.process(_monitor(env, medicos, cfg, serie))
    env.run()  # termina cuando se atendió a todos los que llegaron
    return _resumir(resultados, uso, serie, env.now, cfg)


def _combinar(corridas):
    """Promedia varias corridas e incluye el intervalo de confianza (95 %)."""
    def media(clave):
        return round(mean(c[clave] for c in corridas), 2)

    def media_dict(clave):
        claves = list(dict.fromkeys(k for c in corridas for k in c[clave]))
        return {k: round(mean(c[clave][k] for c in corridas if k in c[clave]), 2)
                for k in claves}

    n = len(corridas)
    promedios = [c["espera_promedio"] for c in corridas]
    mitad = T_CRITICO.get(n, 2.0) * stdev(promedios) / sqrt(n)
    largo = min(len(c["evolucion_cola"]) for c in corridas)
    evolucion = [[corridas[0]["evolucion_cola"][i][0],
                  round(mean(c["evolucion_cola"][i][1] for c in corridas), 2)]
                 for i in range(largo)]

    return {
        "espera_promedio": media("espera_promedio"),
        "espera_maxima": media("espera_maxima"),
        "percentil_90": media("percentil_90"),
        "atendidos": round(mean(c["atendidos"] for c in corridas)),
        "esperas_por_etapa": media_dict("esperas_por_etapa"),
        "espera_consulta_por_prioridad": media_dict("espera_consulta_por_prioridad"),
        "utilizacion_medicos": media("utilizacion_medicos"),
        "utilizacion_ventanillas": media("utilizacion_ventanillas"),
        "cola_maxima_consulta": media("cola_maxima_consulta"),
        "evolucion_cola": evolucion,
        "intervalo_confianza": {
            "espera_promedio": [round(mean(promedios) - mitad, 2),
                                round(mean(promedios) + mitad, 2)],
            "nivel": 95,
        },
    }


def ejecutar_simulacion(config: dict | None = None) -> dict:
    """
    config (todas las claves son opcionales; lo que falte sale de parametros.py):
      tasa_llegada, tiempo_registro, tiempo_admision, tiempo_consulta,
      num_ventanillas, num_medicos, duracion, semilla, replicas, usar_triaje.

    Lanza ValueError si algún valor está fuera de LIMITES.

    Devuelve: espera_promedio, espera_maxima, percentil_90, atendidos,
      esperas_por_etapa, espera_consulta_por_prioridad, utilizacion_medicos,
      utilizacion_ventanillas (en %), cola_maxima_consulta,
      evolucion_cola ([[minuto, pacientes_en_cola], ...]), replicas,
      intervalo_confianza (None si replicas == 1).
    Con replicas > 1 los valores son promedios de las corridas.
    """
    cfg = {**PARAMETROS, **(config or {})}
    _validar(cfg)
    n = int(cfg["replicas"])

    corridas = [_simular_una(cfg, cfg["semilla"] + i) for i in range(n)]
    resultado = corridas[0] if n == 1 else _combinar(corridas)
    resultado.setdefault("intervalo_confianza", None)
    resultado["replicas"] = n
    return resultado


if __name__ == "__main__":
    # Prueba rápida: python colas/simulacion.py
    for triaje in (False, True):
        print(f"\n--- usar_triaje = {triaje} ---")
        r = ejecutar_simulacion({"usar_triaje": triaje})
        r.pop("evolucion_cola")
        for clave, valor in r.items():
            print(f"{clave}: {valor}")
    print("\n--- 10 réplicas con triaje ---")
    r = ejecutar_simulacion({"replicas": 10})
    print("espera_promedio:", r["espera_promedio"], "IC 95 %:", r["intervalo_confianza"])