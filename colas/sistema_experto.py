"""
Sistema experto de triaje (IA basada en reglas).

Encadenamiento hacia adelante: se disparan todas las reglas cuyas
condiciones se cumplen y se elige la de mayor prioridad.
Si hay empate, gana la regla más específica (la que exige más síntomas).

Ajustes:
- 12 años o menos y no es emergencia -> Pediatría.
- 65 años o más, o atención preferente (embarazo/discapacidad), con prioridad verde -> se eleva a amarillo.

Niveles: rojo = emergencia, amarillo = urgencia, verde = consulta externa.
"""

ORDEN_PRIORIDAD = {"rojo": 3, "amarillo": 2, "verde": 1}
EDAD_PEDIATRICA = 12
EDAD_ADULTO_MAYOR = 65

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

    # --- Reglas adicionales ---
    {"id": "R17", "si": {"saturacion_baja"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "presenta saturación de oxígeno baja"},
    {"id": "R18", "si": {"trauma_craneal", "vomitos_persistentes"}, "prioridad": "rojo",
     "especialidad": "Emergencias",
     "porque": "tuvo un golpe en la cabeza y presenta vómitos persistentes, un signo de alarma"},
    {"id": "R19", "si": {"reaccion_alergica_grave"}, "prioridad": "rojo",
     "especialidad": "Emergencias", "porque": "presenta una reacción alérgica grave"},
    {"id": "R20", "si": {"dolor_cabeza_intenso"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta dolor de cabeza intenso"},
    {"id": "R21", "si": {"deshidratacion"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta signos de deshidratación"},
    {"id": "R22", "si": {"herida_cortante"}, "prioridad": "amarillo",
     "especialidad": "Traumatología", "porque": "tiene una herida cortante que puede requerir sutura"},
    {"id": "R23", "si": {"infeccion_urinaria"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta síntomas de infección urinaria"},
    {"id": "R24", "si": {"trauma_craneal"}, "prioridad": "amarillo",
     "especialidad": "Traumatología", "porque": "sufrió un golpe en la cabeza"},
    {"id": "R25", "si": {"dolor_garganta"}, "prioridad": "verde",
     "especialidad": "Medicina General", "porque": "presenta dolor de garganta"},
]

_ETIQUETAS = {
    "dificultad_respiratoria": "Dificultad respiratoria",
    "dolor_pecho": "Dolor de pecho",
    "inconsciencia": "Inconsciencia",
    "hemorragia_abundante": "Hemorragia abundante",
    "convulsiones": "Convulsiones",
    "fiebre_alta": "Fiebre alta (más de 39 °C)",
    "rigidez_cuello": "Rigidez de cuello",
    "saturacion_baja": "Saturación de oxígeno baja",
    "trauma_craneal": "Golpe en la cabeza",
    "vomitos_persistentes": "Vómitos persistentes",
    "reaccion_alergica_grave": "Reacción alérgica grave",
    "dolor_abdominal_intenso": "Dolor abdominal intenso",
    "fractura_sospechada": "Sospecha de fractura",
    "embarazo_con_dolor": "Embarazo con dolor",
    "dolor_cabeza_intenso": "Dolor de cabeza intenso",
    "deshidratacion": "Deshidratación",
    "herida_cortante": "Herida cortante",
    "infeccion_urinaria": "Infección urinaria",
    "control_rutina": "Control de rutina",
    "resfrio": "Resfrío",
    "dolor_leve": "Dolor leve",
    "renovacion_receta": "Renovación de receta",
    "certificado_medico": "Certificado médico",
    "dolor_garganta": "Dolor de garganta",
}

# Todos los síntomas que el sistema reconoce.
SINTOMAS_CONOCIDOS = sorted({s for regla in REGLAS for s in regla["si"]})
# {clave: texto legible}, para formularios.
SINTOMAS_ETIQUETAS = {s: _ETIQUETAS.get(s, s.replace("_", " ")) for s in SINTOMAS_CONOCIDOS}


def clasificar(sintomas: list, edad: int | None = None, preferente: bool = False) -> dict:
    """
    Recibe síntomas, edad (opcional) y si tiene atención preferente
    (embarazo o discapacidad). Devuelve:
      prioridad:             "rojo" | "amarillo" | "verde"
      especialidad:          str
      explicacion:           str
      reglas:                ids de las reglas que se dispararon
      sintomas_desconocidos: síntomas que el sistema no reconoce
    """
    presentes = {s.strip().lower() for s in sintomas}
    desconocidos = sorted(presentes - set(SINTOMAS_CONOCIDOS))

    # Motor de inferencia: reglas cuyas condiciones se cumplen.
    activadas = [r for r in REGLAS if r["si"] <= presentes]

    if not activadas:
        nino = edad is not None and edad <= EDAD_PEDIATRICA
        prioridad = "verde"
        notas = []
        motivos = _motivos_de_ascenso(edad, preferente)
        if motivos:
            prioridad = "amarillo"
            notas.append(f"Por {' y '.join(motivos)}, se eleva a prioridad amarillo.")
        explicacion = ("Ningún síntoma coincide con una regla de urgencia; "
                       f"se deriva a consulta general con prioridad {prioridad}.")
        if notas:
            explicacion += " " + " ".join(notas)
        if desconocidos:
            explicacion += f" Síntomas no reconocidos: {', '.join(desconocidos)}."
        return {
            "prioridad": prioridad,
            "especialidad": "Pediatría" if nino else "Medicina General",
            "explicacion": explicacion,
            "reglas": [],
            "sintomas_desconocidos": desconocidos,
        }

    # Resolución de conflictos: mayor prioridad y, si empatan, más específica.
    mejor = max(activadas, key=lambda r: (ORDEN_PRIORIDAD[r["prioridad"]], len(r["si"])))

    prioridad = mejor["prioridad"]
    especialidad = mejor["especialidad"]
    notas = []

    motivos = _motivos_de_ascenso(edad, preferente)
    if prioridad == "verde" and motivos:
        prioridad = "amarillo"
        notas.append(f"Por {' y '.join(motivos)}, se eleva a prioridad amarillo.")

    if edad is not None and edad <= EDAD_PEDIATRICA and prioridad != "rojo":
        especialidad = "Pediatría"
        notas.append(f"Por tener {edad} años, se deriva a Pediatría.")

    explicacion = f"Prioridad {prioridad} ({mejor['id']}): el paciente {mejor['porque']}."
    if notas:
        explicacion += " " + " ".join(notas)

    otras = [r for r in activadas if r is not mejor]
    if otras:
        explicacion += " También se detectó: " + ", ".join(r["porque"] for r in otras) + "."
    if desconocidos:
        explicacion += f" Síntomas no reconocidos: {', '.join(desconocidos)}."

    return {
        "prioridad": prioridad,
        "especialidad": especialidad,
        "explicacion": explicacion,
        "reglas": [r["id"] for r in activadas],
        "sintomas_desconocidos": desconocidos,
    }


def _motivos_de_ascenso(edad, preferente):
    """Motivos por los que un caso verde sube a amarillo."""
    motivos = []
    if edad is not None and edad >= EDAD_ADULTO_MAYOR:
        motivos.append(f"tener {edad} años (adulto mayor)")
    if preferente:
        motivos.append("atención preferente (embarazo o discapacidad)")
    return motivos


if __name__ == "__main__":
    # Casos de prueba rápidos: python colas/sistema_experto.py
    casos = [
        (["dificultad_respiratoria"], None),
        (["fiebre_alta", "rigidez_cuello"], None),
        (["fiebre_alta", "vomitos_persistentes"], 8),
        (["resfrio"], 70),
        (["trauma_craneal", "vomitos_persistentes"], 30),
        (["dolor_raro", "resfrio"], 25),
    ]
    for sintomas, edad in casos:
        print(sintomas, "edad:", edad)
        print("  ->", clasificar(sintomas, edad))