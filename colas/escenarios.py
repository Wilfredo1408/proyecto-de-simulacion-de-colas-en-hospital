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
    """Ejecuta varios escenarios (todos si no se indica) y devuelve {clave: resultados}."""
    claves = claves or list(ESCENARIOS.keys())
    return {c: ejecutar_escenario(c, config_extra) for c in claves}


if __name__ == "__main__":
    for clave, r in comparar_escenarios().items():
        print(f"\n{r['nombre']}")
        print(f"  espera promedio: {r['espera_promedio']}  máxima: {r['espera_maxima']}  atendidos: {r['atendidos']}")
        print(f"  espera consulta por prioridad: {r['espera_consulta_por_prioridad']}")