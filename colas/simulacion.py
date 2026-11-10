def ejecutar_simulacion(config: dict) -> dict:
    """config: tasa_llegada, num_medicos, num_ventanillas, duracion, usar_triaje."""
    return {
        "espera_promedio": 0.0,
        "espera_maxima": 0.0,
        "atendidos": 0,
        "esperas_por_etapa": {"registro": 0.0, "admision": 0.0, "consulta": 0.0},
    }