"""
Parámetros y supuestos de la simulación.

Hospital genérico de segundo nivel (pacientes asegurados).
Todos los valores son SUPUESTOS INICIALES, no datos reales.
Si se consiguen datos del hospital, se cambian solo aquí.
Todos los tiempos están en minutos.
"""

PARAMETROS = {
    # --- Llegadas ---
    # Supuesto: 7 pacientes por hora (uno cada 8.5 min en promedio).
    # Las llegadas siguen un proceso de Poisson (tiempos entre llegadas
    # con distribución exponencial), el modelo estándar en teoría de colas.
    "tasa_llegada": 7,  # pacientes por hora

    # --- Tiempos promedio de servicio por etapa (distribución exponencial) ---
    "tiempo_registro": 3,    # ventanilla de registro
    "tiempo_admision": 5,    # admisión y verificación del seguro
    "tiempo_consulta": 15,   # consulta médica

    # --- Recursos disponibles ---
    "num_ventanillas": 2,    # sirve para registro y admisión
    "num_medicos": 2,

    # --- Simulación ---
    "duracion": 480,         # 8 horas de atención = 480 min
    "semilla": 42,           # semilla aleatoria para repetir resultados
    "usar_triaje": True,
}

# Distribución supuesta de la urgencia de los pacientes (suma 100 %).
# Se usará cuando no se use el sistema experto para generar síntomas.
DISTRIBUCION_PRIORIDAD = {
    "rojo": 0.10,       # emergencia
    "amarillo": 0.30,   # urgencia
    "verde": 0.60,      # consulta externa
}