"""
Parámetros y supuestos de la simulación.

Hospital de segundo nivel.
Todos los valores son SUPUESTOS INICIALES, no datos reales.
Si se consiguen datos del hospital, se cambian solo aquí.
Todos los tiempos están en minutos.
"""

PARAMETROS = {
    # --- Llegadas (proceso de Poisson: tiempos entre llegadas exponenciales) ---
    "tasa_llegada": 7,            # pacientes por hora
    "proporcion_pediatrica": 0.25,  # fracción de pacientes de 12 años o menos

    # --- Tiempo promedio de servicio por etapa (distribución exponencial) ---
    "tiempo_registro": 3,
    "tiempo_admision": 5,
    "tiempo_consulta": 15,            # promedio general de la consulta
    "tiempo_consulta_por_caso": True, # ajusta el tiempo según la urgencia del caso

    # --- Recursos ---
    "num_ventanillas": 2,         # sirven para registro y admisión
    "num_medicos": 2,

    # --- Simulación ---
    "duracion": 480,              # 8 horas de llegadas = 480 min
    "semilla": 42,                # repite los mismos resultados
    "replicas": 1,                # corridas independientes (semilla, semilla+1, ...)
    "intervalo_muestreo": 10,     # cada cuántos minutos se mide el largo de la cola
    "usar_triaje": True,
}

# Distribución supuesta de la urgencia de los pacientes que llegan (suma 1).
DISTRIBUCION_PRIORIDAD = {
    "rojo": 0.10,       # emergencia
    "amarillo": 0.30,   # urgencia
    "verde": 0.60,      # consulta externa
}
# Ajuste del tiempo de consulta según la urgencia. Multiplica a "tiempo_consulta".
# Con la distribución de urgencia de arriba el promedio general se mantiene en
# 15 min (0,1 x 1,6 + 0,3 x 1,2 + 0,6 x 0,8 = 1,0), así que la carga de los medicos casi no cambia; lo que cambia es que cada caso dura lo que corresponde.
FACTOR_CONSULTA = {"rojo": 1.6, "amarillo": 1.2, "verde": 0.8}

# Rangos válidos (mínimo, máximo) para validar la configuración.
LIMITES = {
    "tasa_llegada": (0.1, 60),
    "num_medicos": (1, 20),
    "num_ventanillas": (1, 10),
    "duracion": (60, 1440),
    "replicas": (1, 50),
}