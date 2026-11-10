"""
Sistema experto de triaje (IA basada en reglas).

Encadenamiento hacia adelante: se disparan todas las reglas cuyas
condiciones se cumplen y se elige la de mayor prioridad.
Si hay empate, gana la regla más específica (la que exige más síntomas).

Los niveles de prioridad siguen el triaje por colores:
rojo = emergencia, amarillo = urgencia, verde = consulta externa.
"""

ORDEN_PRIORIDAD = {"rojo": 3, "amarillo": 2, "verde": 1}

# Cada regla: id, síntomas requeridos, prioridad, especialidad y motivo.
REGLAS = [
    # --- ROJO: emergencias ---
    {"id": "R1", "si": {"dificultad_respiratoria"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "presenta dificultad respiratoria"},
    {"id": "R2", "si": {"dolor_pecho"}, "prioridad": "rojo",
     "especialidad": "Cardiología", "porque": "presenta dolor de pecho"},
    {"id": "R3", "si": {"inconsciencia"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "está inconsciente"},
    {"id": "R4", "si": {"hemorragia_abundante"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "presenta hemorragia abundante"},
    {"id": "R5", "si": {"convulsiones"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "presenta convulsiones"},
    {"id": "R6", "si": {"fiebre_alta", "rigidez_cuello"}, "prioridad": "rojo",
     "especialidad": "Emergencias",
     "porque": "presenta fiebre alta junto con rigidez de cuello, una combinación de riesgo"},

    # --- AMARILLO: urgencias ---
    {"id": "R7", "si": {"fiebre_alta"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta fiebre alta"},
    {"id": "R8", "si": {"dolor_abdominal_intenso"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta dolor abdominal intenso"},
    {"id": "R9", "si": {"vomitos_persistentes"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta vómitos persistentes"},
    {"id": "R10", "si": {"fractura_sospechada"}, "prioridad": "amarillo",
     "especialidad": "Traumatología", "porque": "tiene sospecha de fractura"},
    {"id": "R11", "si": {"embarazo_con_dolor"}, "prioridad": "amarillo",
     "especialidad": "Ginecología", "porque": "está embarazada y presenta dolor"},

    # --- VERDE: consulta externa ---
    {"id": "R12", "si": {"control_rutina"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "acude a un control de rutina"},
    {"id": "R13", "si": {"resfrio"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "presenta un cuadro de resfrío"},
    {"id": "R14", "si": {"dolor_leve"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "presenta dolor leve"},
    {"id": "R15", "si": {"renovacion_receta"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "solicita renovar su receta"},
    {"id": "R16", "si": {"certificado_medico"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "solicita un certificado médico"},
]

# Lista de todos los síntomas que el sistema reconoce (útil para formularios).
SINTOMAS_CONOCIDOS = sorted({s for regla in REGLAS for s in regla["si"]})

EDAD_PEDIATRICA = 12


def clasificar(sintomas: list, edad: int | None = None) -> dict:
    """
    Recibe una lista de síntomas (y opcionalmente la edad) y devuelve:
      prioridad:    "rojo" | "amarillo" | "verde"
      especialidad: str
      explicacion:  str
      reglas:       lista de ids de las reglas que se dispararon
    """
    presentes = {s.strip().lower() for s in sintomas}

    # Motor de inferencia: reglas cuyas condiciones se cumplen.
    activadas = [r for r in REGLAS if r["si"] <= presentes]

    # Sin ninguna regla aplicable: se deriva a consulta general.
    if not activadas:
        return {
            "prioridad": "verde",
            "especialidad": "Pediatría" if edad is not None and edad <= EDAD_PEDIATRICA
            else "Medicina General",
            "explicacion": "Ningún síntoma coincide con una regla de urgencia; "
                           "se deriva a consulta general con prioridad verde.",
            "reglas": [],
        }

    # Resolución de conflictos: mayor prioridad y, si empatan, más específica.
    mejor = max(activadas, key=lambda r: (ORDEN_PRIORIDAD[r["prioridad"]], len(r["si"])))

    especialidad = mejor["especialidad"]
    nota_edad = ""
    if (edad is not None and edad <= EDAD_PEDIATRICA
            and mejor["prioridad"] != "rojo"):
        especialidad = "Pediatría"
        nota_edad = f" Por tener {edad} años, se deriva a Pediatría."

    explicacion = (f"Prioridad {mejor['prioridad']} ({mejor['id']}): "
                   f"el paciente {mejor['porque']}.{nota_edad}")

    otras = [r for r in activadas if r is not mejor]
    if otras:
        detalle = ", ".join(r["porque"] for r in otras)
        explicacion += f" También se detectó: {detalle}."

    return {
        "prioridad": mejor["prioridad"],
        "especialidad": especialidad,
        "explicacion": explicacion,
        "reglas": [r["id"] for r in activadas],
    }


if __name__ == "__main__":
    # Casos de prueba rápidos: python colas/sistema_experto.py
    casos = [
        (["dificultad_respiratoria"], None),
        (["fiebre_alta", "rigidez_cuello"], None),
        (["fiebre_alta", "vomitos_persistentes"], 8),
        (["fractura_sospechada"], 30),
        (["resfrio"], 6),
        (["control_rutina", "dolor_leve"], 45),
        (["dolor_raro"], None),
    ]
    for sintomas, edad in casos:
        print(sintomas, "edad:", edad)
        print("  ->", clasificar(sintomas, edad))