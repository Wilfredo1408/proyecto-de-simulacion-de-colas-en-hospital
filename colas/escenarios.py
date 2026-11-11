"""
Escenarios a comparar. Todos usan la misma semilla (de parametros.py),
así los pacientes que llegan son los mismos y la comparación es justa.
"""
try:
    from .simulacion import ejecutar_simulacion
except ImportError:
    from simulacion import ejecutar_simulacion

ESCENARIOS = {
    "base": {
        "nombre": "Base (sin triaje, 2 médicos)",
        "num_medicos": 2, "num_ventanillas": 2, "usar_triaje": False,
    },
    "con_triaje": {
        "nombre": "Con triaje (2 médicos)",
        "num_medicos": 2, "num_ventanillas": 2, "usar_triaje": True,
    },
    "mas_medicos": {
        "nombre": "Sin triaje, 3 médicos",
        "num_medicos": 3, "num_ventanillas": 2, "usar_triaje": False,
    },
    "triaje_y_medicos": {
        "nombre": "Con triaje y 3 médicos",
        "num_medicos": 3, "num_ventanillas": 2, "usar_triaje": True,
    },
    "demanda_alta": {
        "nombre": "Demanda alta (10 pac/h, 3 médicos, sin triaje)",
        "tasa_llegada": 10, "num_medicos": 3, "num_ventanillas": 2, "usar_triaje": False,
    },
    "demanda_alta_triaje": {
        "nombre": "Demanda alta (10 pac/h, 3 médicos, con triaje)",
        "tasa_llegada": 10, "num_medicos": 3, "num_ventanillas": 2, "usar_triaje": True,
    },
}


def ejecutar_escenario(clave: str, config_extra: dict | None = None) -> dict:
    """Ejecuta un escenario y devuelve sus resultados con su nombre."""
    esc = ESCENARIOS[clave]
    config = {k: v for k, v in esc.items() if k != "nombre"}
    config.update(config_extra or {})
    resultado = ejecutar_simulacion(config)
    resultado["nombre"] = esc["nombre"]
    return resultado


def comparar_escenarios(claves: list | None = None, config_extra: dict | None = None) -> dict:
    """
    Ejecuta varios escenarios (todos si no se indica) y devuelve {clave: resultados}.

    Cada resultado incluye 'mejora_vs_base_pct': cuánto baja la espera promedio
    respecto al escenario base (None si el escenario cambia la demanda, porque
    ya no se compara con los mismos pacientes).
    """
    claves = claves or list(ESCENARIOS)
    resultados = {c: ejecutar_escenario(c, config_extra) for c in claves}

    base = resultados.get("base")
    for clave, r in resultados.items():
        misma_demanda = "tasa_llegada" not in ESCENARIOS[clave]
        if base and misma_demanda and base["espera_promedio"] > 0:
            r["mejora_vs_base_pct"] = round(
                (base["espera_promedio"] - r["espera_promedio"])
                / base["espera_promedio"] * 100, 1)
        else:
            r["mejora_vs_base_pct"] = None
    return resultados


if __name__ == "__main__":
    for clave, r in comparar_escenarios(config_extra={"replicas": 5}).items():
        print(f"\n{r['nombre']}")
        print(f"  espera promedio: {r['espera_promedio']}  p90: {r['percentil_90']}  "
              f"máxima: {r['espera_maxima']}  atendidos: {r['atendidos']}")
        print(f"  utilización médicos: {r['utilizacion_medicos']} %  "
              f"mejora vs base: {r['mejora_vs_base_pct']} %")
        print(f"  espera consulta por prioridad: {r['espera_consulta_por_prioridad']}")