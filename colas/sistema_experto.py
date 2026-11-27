"""
Sistema experto de triaje (IA basada en reglas).

Dos formas de razonar sobre la misma base de reglas:
- Encadenamiento hacia adelante (clasificar): parte de los datos del paciente
  (síntomas y contexto), dispara todas las reglas que se cumplen y elige la de
  mayor prioridad. Si empatan, gana la más específica.
- Encadenamiento hacia atrás (entrevistar): parte de una hipótesis (¿es rojo?,
  ¿amarillo?, ¿verde?) y pregunta solo lo necesario para confirmarla o descartarla.

Contexto: además de síntomas, algunas reglas exigen antecedentes (embarazo,
hipertensión, diabetes, asma, defensas bajas) o una evolución de más de 3 días.

Ajustes posteriores a la regla elegida:
- 12 años o menos y no es emergencia -> Pediatría.
- 65 años o más, o atención preferente (embarazo/discapacidad), con prioridad
  verde -> se eleva a amarillo.

Niveles: rojo = emergencia, amarillo = urgencia, verde = consulta externa.
"""

ORDEN_PRIORIDAD = {"rojo": 3, "amarillo": 2, "verde": 1}
NIVELES = ("rojo", "amarillo", "verde")
EDAD_PEDIATRICA = 12
EDAD_ADULTO_MAYOR = 65
DIAS_EVOLUCION_PROLONGADA = 3

# "si": síntomas requeridos. "ctx" (opcional): antecedentes o evolución requeridos.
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

    # --- Odontología ---
    {"id": "R26", "si": {"dolor_dental"}, "prioridad": "verde",
     "especialidad": "Odontología", "porque": "presenta dolor dental"},
    {"id": "R27", "si": {"inflamacion_facial"}, "prioridad": "amarillo",
     "especialidad": "Odontología",
     "porque": "presenta inflamación facial, que puede indicar una infección dental"},

    # --- Reglas con contexto (antecedentes o evolución) ---
    {"id": "R28", "si": {"dolor_abdominal_intenso"}, "ctx": {"embarazo"}, "prioridad": "rojo",
     "especialidad": "Ginecología",
     "porque": "presenta dolor abdominal intenso estando embarazada, lo que puede indicar una complicación obstétrica"},
    {"id": "R29", "si": {"fiebre_alta"}, "ctx": {"inmunosupresion"}, "prioridad": "rojo",
     "especialidad": "Emergencias",
     "porque": "presenta fiebre alta con las defensas bajas, lo que aumenta el riesgo de una infección grave"},
    {"id": "R30", "si": {"dolor_cabeza_intenso"}, "ctx": {"hipertension"}, "prioridad": "rojo",
     "especialidad": "Emergencias",
     "porque": "presenta dolor de cabeza intenso con hipertensión, una posible crisis hipertensiva"},
    {"id": "R31", "si": {"vomitos_persistentes"}, "ctx": {"diabetes"}, "prioridad": "rojo",
     "especialidad": "Emergencias",
     "porque": "presenta vómitos persistentes siendo diabético, con riesgo de descompensación"},
    {"id": "R32", "si": {"resfrio"}, "ctx": {"asma"}, "prioridad": "amarillo",
     "especialidad": "Medicina General",
     "porque": "presenta resfrío con antecedente de asma, que puede descompensarse"},
    {"id": "R33", "si": {"resfrio"}, "ctx": {"evolucion_mas_3_dias"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta un resfrío que lleva más de 3 días sin mejorar"},
    {"id": "R34", "si": {"dolor_garganta"}, "ctx": {"evolucion_mas_3_dias"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta dolor de garganta que persiste más de 3 días"},
    {"id": "R35", "si": {"dolor_leve"}, "ctx": {"evolucion_mas_3_dias"}, "prioridad": "amarillo",
     "especialidad": "Medicina General", "porque": "presenta un dolor leve que persiste más de 3 días"},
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
    "dolor_dental": "Dolor dental",
    "inflamacion_facial": "Inflamación facial",
}

# Antecedentes que las reglas con contexto pueden exigir.
ANTECEDENTES_ETIQUETAS = {
    "embarazo": "Embarazo",
    "hipertension": "Hipertensión",
    "diabetes": "Diabetes",
    "asma": "Asma",
    "inmunosupresion": "Defensas bajas (inmunosupresión)",
}
ANTECEDENTES = set(ANTECEDENTES_ETIQUETAS)
_CONTEXTO_ETIQUETAS = {**ANTECEDENTES_ETIQUETAS,
                       "evolucion_mas_3_dias": "Más de 3 días de evolución"}

# Todos los síntomas que el sistema reconoce.
SINTOMAS_CONOCIDOS = sorted({s for regla in REGLAS for s in regla["si"]})
# {clave: texto legible}, para formularios.
SINTOMAS_ETIQUETAS = {s: _ETIQUETAS.get(s, s.replace("_", " ")) for s in SINTOMAS_CONOCIDOS}


# ---------------------------------------------------------------------------
# Encadenamiento hacia adelante
# ---------------------------------------------------------------------------

def _hechos_contexto(contexto):
    """Convierte el contexto en un conjunto de hechos que las reglas pueden exigir."""
    contexto = contexto or {}
    hechos = {a.strip().lower() for a in (contexto.get("antecedentes") or [])}
    dias = contexto.get("dias_evolucion")
    if dias is not None and dias >= DIAS_EVOLUCION_PROLONGADA:
        hechos.add("evolucion_mas_3_dias")
    return hechos


def clasificar(sintomas: list, edad: int | None = None, preferente: bool = False,
               contexto: dict | None = None) -> dict:
    """
    Recibe síntomas, edad (opcional), si tiene atención preferente (embarazo o
    discapacidad) y un contexto opcional:
      contexto = {"antecedentes": ["diabetes", ...], "dias_evolucion": 4}
    Antecedentes válidos: ver ANTECEDENTES_ETIQUETAS.

    Devuelve:
      prioridad:             "rojo" | "amarillo" | "verde"
      especialidad:          str
      explicacion:           str
      reglas:                ids de las reglas que se dispararon
      sintomas_desconocidos: síntomas que el sistema no reconoce
    """
    presentes = {s.strip().lower() for s in sintomas}
    desconocidos = sorted(presentes - set(SINTOMAS_CONOCIDOS))
    ctx = _hechos_contexto(contexto)

    # Motor de inferencia: reglas cuyas condiciones se cumplen.
    activadas = [r for r in REGLAS
                 if r["si"] <= presentes and r.get("ctx", set()) <= ctx]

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

    # Resolución de conflictos: mayor prioridad y, si empatan, más específica
    # (la que exige más síntomas y contexto).
    mejor = max(activadas, key=lambda r: (ORDEN_PRIORIDAD[r["prioridad"]],
                                          len(r["si"]) + len(r.get("ctx", ()))))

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


# ---------------------------------------------------------------------------
# Encadenamiento hacia atrás: entrevista guiada
# ---------------------------------------------------------------------------

_PREGUNTAS = {
    "inconsciencia": "¿Está inconsciente o se desmayó?",
    "fiebre_alta": "¿Tiene fiebre alta (más de 39 °C)?",
    "trauma_craneal": "¿Se golpeó la cabeza?",
    "fractura_sospechada": "¿Se sospecha una fractura?",
    "embarazo_con_dolor": "¿Está embarazada y tiene dolor?",
    "control_rutina": "¿Viene a un control de rutina?",
    "renovacion_receta": "¿Viene a renovar una receta?",
    "certificado_medico": "¿Viene a pedir un certificado médico?",
    "embarazo": "¿Está embarazada?",
    "hipertension": "¿Tiene hipertensión (presión alta)?",
    "diabetes": "¿Tiene diabetes?",
    "asma": "¿Tiene asma?",
    "inmunosupresion": "¿Tiene las defensas bajas (por ejemplo, por quimioterapia o corticoides)?",
    "evolucion_mas_3_dias": "¿Los síntomas llevan más de 3 días?",
}


def texto_pregunta(hecho: str) -> str:
    """Pregunta de sí/no para un síntoma o antecedente."""
    if hecho in _PREGUNTAS:
        return _PREGUNTAS[hecho]
    etiqueta = (_ETIQUETAS.get(hecho) or _CONTEXTO_ETIQUETAS.get(hecho)
                or hecho.replace("_", " "))
    return f"¿Presenta {etiqueta[0].lower() + etiqueta[1:]}?"


def _requeridos(regla):
    """Hechos que exige una regla, primero los síntomas y luego el contexto."""
    return sorted(regla["si"]) + sorted(regla.get("ctx", ()))


def _estado(regla, hechos):
    """'probada' (todo confirmado), 'descartada' (algo negado) o 'abierta'."""
    valores = [hechos.get(h) for h in _requeridos(regla)]
    if any(v is False for v in valores):
        return "descartada"
    if all(v is True for v in valores):
        return "probada"
    return "abierta"


def _hecho_a_preguntar(candidatas, hechos):
    """Primer hecho todavía desconocido de la primera regla candidata."""
    for regla in candidatas:
        for hecho in _requeridos(regla):
            if hecho not in hechos:
                return hecho
    return None


def _concluir(hechos, edad, preferente):
    positivos = [h for h, v in hechos.items() if v]
    contexto = {
        "antecedentes": [h for h in positivos if h in ANTECEDENTES],
        "dias_evolucion": DIAS_EVOLUCION_PROLONGADA if hechos.get("evolucion_mas_3_dias") else None,
    }
    return {
        "terminada": True,
        "resultado": clasificar([h for h in positivos if h in SINTOMAS_CONOCIDOS],
                                edad, preferente, contexto),
        "hechos_conocidos": len(hechos),
    }


def entrevistar(respuestas: dict | None = None, edad: int | None = None,
                preferente: bool = False) -> dict:
    """
    Entrevista guiada (encadenamiento hacia atrás). Sin estado: recibe todo lo
    respondido hasta ahora y devuelve la siguiente pregunta o el resultado.

    respuestas: {hecho: True/False}. Se puede empezar con el motivo de consulta
                ya marcado, por ejemplo {"resfrio": True}.

    Devuelve una de dos formas:
      {"terminada": False, "pregunta": {"hecho": str, "texto": str}}
      {"terminada": True, "resultado": <igual que clasificar>, "hechos_conocidos": int}

    Se prueba cada hipótesis en orden (rojo, amarillo, verde). Primero se
    descartan las señales de alarma (rojo). Con motivo de consulta, en amarillo
    y verde solo se completan las reglas relacionadas con él; sin motivo de
    consulta se pregunta por todo (hasta unas 30 preguntas).
    """
    hechos = {h.strip().lower(): bool(v) for h, v in (respuestas or {}).items()}
    hay_evidencia = any(hechos.values())

    for nivel in NIVELES:
        abiertas = []
        for regla in (r for r in REGLAS if r["prioridad"] == nivel):
            estado = _estado(regla, hechos)
            if estado == "probada":
                return _concluir(hechos, edad, preferente)
            if estado == "abierta":
                abiertas.append(regla)

        con_evidencia = [r for r in abiertas
                         if any(hechos.get(h) for h in _requeridos(r))]
        ids_evidencia = {r["id"] for r in con_evidencia}
        sin_evidencia = [r for r in abiertas
                         if r["id"] not in ids_evidencia and not r.get("ctx")]

        if nivel == "rojo" or not hay_evidencia:
            candidatas = con_evidencia + sin_evidencia
        else:
            candidatas = con_evidencia

        hecho = _hecho_a_preguntar(candidatas, hechos)
        if hecho:
            return {"terminada": False,
                    "pregunta": {"hecho": hecho, "texto": texto_pregunta(hecho)}}

    return _concluir(hechos, edad, preferente)


if __name__ == "__main__":
    # Casos de prueba rápidos: python colas/sistema_experto.py
    casos = [
        (["dificultad_respiratoria"], None, None),
        (["fiebre_alta", "rigidez_cuello"], None, None),
        (["fiebre_alta", "vomitos_persistentes"], 8, None),
        (["resfrio"], 70, None),
        (["dolor_cabeza_intenso"], 55, {"antecedentes": ["hipertension"]}),
        (["resfrio"], 30, {"dias_evolucion": 4}),
        (["inflamacion_facial"], 25, None),
    ]
    for sintomas, edad, contexto in casos:
        print(sintomas, "edad:", edad, "contexto:", contexto)
        print("  ->", clasificar(sintomas, edad, contexto=contexto))

    print("\nEntrevista guiada (motivo de consulta: resfrío, con más de 3 días):")
    real = {"resfrio", "evolucion_mas_3_dias"}
    respuestas = {"resfrio": True}
    while True:
        paso = entrevistar(respuestas, edad=30)
        if paso["terminada"]:
            print("  ->", paso["resultado"])
            break
        hecho = paso["pregunta"]["hecho"]
        respuestas[hecho] = hecho in real
        print("  ", paso["pregunta"]["texto"], "Sí" if respuestas[hecho] else "No")