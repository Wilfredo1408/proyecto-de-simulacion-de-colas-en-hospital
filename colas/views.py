from pathlib import Path

import plotly
from django.contrib import messages
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from .escenarios import ESCENARIOS, comparar_escenarios
from .graficos import (NOMBRES_CORTOS, efecto_triaje_en_rojos, grafico_espera_por_escenario,
                       grafico_espera_por_etapa, grafico_espera_por_prioridad,
                       grafico_evolucion_cola, grafico_prioridad_por_escenario,
                       grafico_triaje_rojos)
from .models import Paciente, Simulacion
from .parametros import LIMITES, PARAMETROS
from .servicios import (atender_siguiente, cola_de_espera, finalizar_atencion,
                        guardar_simulacion, pacientes_en_atencion, registrar_paciente,
                        resumen_cola)
from .simulacion import ejecutar_simulacion
from .sistema_experto import (ANTECEDENTES_ETIQUETAS, DIAS_EVOLUCION_PROLONGADA, ORDEN_PRIORIDAD,
                              REGLAS, SINTOMAS_ETIQUETAS, clasificar, entrevistar,
                              texto_pregunta)

GRUPOS_SINTOMAS = [
    ("rojo", "Signos de alarma"),
    ("amarillo", "Urgencias"),
    ("verde", "Consulta externa"),
]


def sintomas_agrupados(marcados=()):
    """Agrupa los síntomas del sistema experto según su urgencia, para mostrarlos
    como casillas. Solo lee las reglas: la clasificación la hace siempre clasificar().

    Un síntoma va al grupo de la regla que lo exige por sí solo; si solo aparece
    en combinaciones (por ejemplo, rigidez de cuello), al de la más urgente.

    Se ignoran las reglas con contexto (clave "ctx"): repiten síntomas que ya
    existen y su prioridad depende de los antecedentes, no del síntoma.
    """
    reglas = [r for r in REGLAS if not r.get("ctx")]

    def nivel(sintoma):
        solas = [r["prioridad"] for r in reglas if r["si"] == {sintoma}]
        todas = solas or [r["prioridad"] for r in reglas if sintoma in r["si"]]
        return max(todas, key=ORDEN_PRIORIDAD.get)

    marcados = set(marcados)
    grupos = []
    for prioridad, titulo in GRUPOS_SINTOMAS:
        items = [(clave, etiqueta, clave in marcados)
                 for clave, etiqueta in SINTOMAS_ETIQUETAS.items() if nivel(clave) == prioridad]
        items.sort(key=lambda item: item[1])
        grupos.append({"prioridad": prioridad, "titulo": titulo, "sintomas": items})
    return grupos


# ---------------------------------------------------------------------------
# Contexto del paciente (antecedentes y días de evolución)
# ---------------------------------------------------------------------------
# Lo usan /triaje/ y /gestion/ con la plantilla parcial _contexto.html.

DIAS_EVOLUCION_MAXIMO = 365


def leer_contexto(post):
    """Lee los antecedentes y los días de evolución de un formulario.

    Devuelve (contexto, datos, errores): contexto es el diccionario que esperan
    clasificar() y registrar_paciente() (o None si no se indicó nada), y datos
    sirve para volver a llenar el formulario.
    """
    antecedentes = [a for a in post.getlist("antecedentes") if a in ANTECEDENTES_ETIQUETAS]
    dias_txt = post.get("dias_evolucion", "").strip()
    errores, dias = [], None
    if dias_txt:
        if dias_txt.isdigit() and int(dias_txt) <= DIAS_EVOLUCION_MAXIMO:
            dias = int(dias_txt)
        else:
            errores.append("Los días con síntomas deben ser un número entero "
                           f"entre 0 y {DIAS_EVOLUCION_MAXIMO}.")
    datos = {"antecedentes": antecedentes, "dias_evolucion": dias_txt}
    contexto = None
    if antecedentes or dias is not None:
        contexto = {"antecedentes": antecedentes, "dias_evolucion": dias}
    return contexto, datos, errores


def contexto_formulario(datos=None):
    """Valores para la plantilla _contexto.html."""
    datos = datos or {}
    marcados = set(datos.get("antecedentes", []))
    return {
        "antecedentes": [(clave, etiqueta, clave in marcados)
                         for clave, etiqueta in ANTECEDENTES_ETIQUETAS.items()],
        "dias_evolucion": datos.get("dias_evolucion", ""),
        "dias_prolongada": DIAS_EVOLUCION_PROLONGADA,
        "dias_maximo": DIAS_EVOLUCION_MAXIMO,
    }


def contexto_texto(contexto):
    """Contexto en texto legible para la tarjeta de resultado."""
    if not contexto:
        return []
    textos = [ANTECEDENTES_ETIQUETAS[a] for a in contexto.get("antecedentes", [])]
    dias = contexto.get("dias_evolucion")
    if dias is not None:
        textos.append(f"{dias} día{'' if dias == 1 else 's'} con síntomas")
    return textos


def simular(request):
    """Formulario de parámetros y resultados de una simulación (se guarda en el historial)."""
    valores = {
        "tasa_llegada": PARAMETROS["tasa_llegada"],
        "num_medicos": PARAMETROS["num_medicos"],
        "num_ventanillas": PARAMETROS["num_ventanillas"],
        "usar_triaje": PARAMETROS["usar_triaje"],
        "replicas": PARAMETROS["replicas"],
    }
    resultado = None
    error = None

    if request.method == "POST":
        try:
            config = {
                "tasa_llegada": float(request.POST["tasa_llegada"]),
                "num_medicos": int(request.POST["num_medicos"]),
                "num_ventanillas": int(request.POST["num_ventanillas"]),
                "usar_triaje": request.POST.get("usar_triaje") == "on",
                "replicas": int(request.POST.get("replicas", 1)),
            }
        except (ValueError, KeyError):
            error = "Revisa los valores: deben ser números."
        else:
            valores = dict(config)
            if valores["tasa_llegada"].is_integer():  # mostrar 7 y no 7,0
                valores["tasa_llegada"] = int(valores["tasa_llegada"])
            try:
                resultado = ejecutar_simulacion(config)
            except ValueError as e:
                error = f"Revisa los valores: {e}."
            else:
                guardar_simulacion(config, resultado)

    graficos = None
    if resultado:
        graficos = {
            "etapas": grafico_espera_por_etapa(resultado),
            "prioridad": grafico_espera_por_prioridad(resultado),
            "evolucion": grafico_evolucion_cola(resultado),
        }
    return render(request, "colas/simular.html", {
        "valores": valores, "resultado": resultado, "error": error,
        "graficos": graficos, "limites": LIMITES,
    })


def plotly_js(request):
    """Entrega plotly.min.js desde el paquete plotly instalado, para que los
    gráficos funcionen sin internet sin guardar una copia en el repositorio."""
    ruta = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    respuesta = FileResponse(open(ruta, "rb"), content_type="application/javascript")
    respuesta["Cache-Control"] = "max-age=86400"
    return respuesta


REPLICAS_COMPARACION = 10


def comparar(request):
    """Ejecuta los seis escenarios (10 réplicas cada uno, con la misma semilla)
    y los muestra en gráficos y en una tabla."""
    comparacion = comparar_escenarios(config_extra={"replicas": REPLICAS_COMPARACION})
    efectos = efecto_triaje_en_rojos(comparacion)
    filas = [{"clave": clave, "corto": NOMBRES_CORTOS.get(clave, r["nombre"]),
              "triaje": ESCENARIOS[clave]["usar_triaje"], "r": r}
             for clave, r in comparacion.items()]
    return render(request, "colas/comparar.html", {
        "filas": filas,
        "efectos": efectos,
        "principal": efectos[0] if efectos else None,
        "replicas": REPLICAS_COMPARACION,
        "graficos": {
            "triaje_rojos": grafico_triaje_rojos(comparacion),
            "escenarios": grafico_espera_por_escenario(comparacion),
            "prioridad": grafico_prioridad_por_escenario(comparacion),
        },
    })


def triaje(request):
    """Prueba del sistema experto: marca síntomas y muestra la decisión explicada."""
    resultado = None
    sintomas, edad_txt, preferente = [], "", False
    datos_contexto, errores = {}, []
    if request.method == "POST":
        sintomas = request.POST.getlist("sintomas")
        edad_txt = request.POST.get("edad", "").strip()
        edad = int(edad_txt) if edad_txt.isdigit() else None
        preferente = request.POST.get("preferente") == "on"
        contexto, datos_contexto, errores = leer_contexto(request.POST)
        if not errores:
            resultado = clasificar(sintomas, edad, preferente, contexto)
            resultado["sintomas_texto"] = [SINTOMAS_ETIQUETAS.get(s, s) for s in sintomas]
            resultado["contexto_texto"] = contexto_texto(contexto)
    return render(request, "colas/triaje.html", {
        "grupos": sintomas_agrupados(sintomas), "resultado": resultado,
        "edad": edad_txt, "preferente": preferente, "errores": errores,
        "ctx_form": contexto_formulario(datos_contexto),
    })


HISTORIAL_MAXIMO = 50


def historial(request):
    """Últimas simulaciones guardadas, con un resumen arriba."""
    total = Simulacion.objects.count()
    con_triaje = Simulacion.objects.filter(usar_triaje=True).count()
    return render(request, "colas/historial.html", {
        "simulaciones": Simulacion.objects.all()[:HISTORIAL_MAXIMO],
        "total": total,
        "maximo": HISTORIAL_MAXIMO,
        "menor_espera": Simulacion.objects.order_by("espera_promedio").first(),
        "con_triaje": con_triaje,
        "sin_triaje": total - con_triaje,
    })

# ---------------------------------------------------------------------------
# Gestión de la cola en vivo
# ---------------------------------------------------------------------------
# La lógica de la cola (orden, turnos, estados) vive en servicios.py.
# Aquí solo se validan los datos del formulario y se controla que un
# consultorio no atienda a dos pacientes a la vez.

NUM_CONSULTORIOS = 6

# Especialidades que puede asignar el sistema experto, tomadas de sus reglas
# (incluye Odontología). Medicina General es la opción por defecto y Pediatría
# la asigna el ajuste por edad, por eso se agregan aparte.
ESPECIALIDADES = sorted({r["especialidad"] for r in REGLAS} | {"Medicina General", "Pediatría"})

_SESION_ULTIMO = "gestion_ultimo_registrado"
# El contexto no se guarda en la base de datos; se recuerda en la sesión solo
# para mostrarlo en la tarjeta del último paciente registrado.
_SESION_ULTIMO_CONTEXTO = "gestion_ultimo_contexto"


def _minutos_desde(momento):
    return (timezone.now() - momento).total_seconds() / 60


def _resultado_de_paciente(p):
    """Datos del paciente en el formato de la tarjeta de resultado del triaje."""
    return {
        "prioridad": p.prioridad,
        "especialidad": p.especialidad,
        "explicacion": p.explicacion,
        "sintomas_texto": [SINTOMAS_ETIQUETAS.get(s, s) for s in p.sintomas],
        "turno": p.turno,
        "nombre": p.nombre,
        "cedula": p.cedula,
        "edad": p.edad,
        "preferente": p.preferente,
        "llegada": p.llegada,
    }


def estado_consultorios():
    """Lista de consultorios con el paciente que atiende cada uno (o None si está libre)."""
    ocupados = {}
    for p in pacientes_en_atencion():
        p.minutos_atencion = _minutos_desde(p.atencion)
        ocupados[p.consultorio] = p
    return [{"numero": n, "paciente": ocupados.get(n)} for n in range(1, NUM_CONSULTORIOS + 1)]


def _registrar(request):
    """Valida el formulario de registro. Devuelve (paciente, errores, datos, contexto)."""
    datos = {
        "nombre": request.POST.get("nombre", "").strip(),
        "cedula": request.POST.get("cedula", "").strip(),
        "edad": request.POST.get("edad", "").strip(),
        "preferente": request.POST.get("preferente") == "on",
        "sintomas": [s for s in request.POST.getlist("sintomas") if s in SINTOMAS_ETIQUETAS],
    }
    errores = []
    if not datos["nombre"]:
        errores.append("Escribe el nombre del paciente.")
    elif len(datos["nombre"]) > 120:
        errores.append("El nombre puede tener como máximo 120 caracteres.")
    if len(datos["cedula"]) > 20:
        errores.append("La cédula puede tener como máximo 20 caracteres.")
    edad = None
    if datos["edad"]:
        if datos["edad"].isdigit() and int(datos["edad"]) <= 120:
            edad = int(datos["edad"])
        else:
            errores.append("La edad debe ser un número entero entre 0 y 120.")
    if not datos["sintomas"]:
        errores.append("Marca al menos un síntoma o motivo de consulta.")
    contexto, datos["contexto"], errores_contexto = leer_contexto(request.POST)
    errores += errores_contexto
    if errores:
        return None, errores, datos, None

    paciente = registrar_paciente(datos["nombre"], edad, datos["sintomas"],
                                  cedula=datos["cedula"], preferente=datos["preferente"],
                                  contexto=contexto)
    return paciente, [], datos, contexto


def _llamar(request):
    """Llama al siguiente paciente a un consultorio libre."""
    try:
        consultorio = int(request.POST.get("consultorio", ""))
    except ValueError:
        consultorio = 0
    if not 1 <= consultorio <= NUM_CONSULTORIOS:
        messages.error(request, "Elige un consultorio válido.")
        return
    especialidad = request.POST.get("especialidad") or None
    if especialidad and especialidad not in ESPECIALIDADES:
        messages.error(request, "La especialidad elegida no existe.")
        return

    ocupante = next((p for p in pacientes_en_atencion() if p.consultorio == consultorio), None)
    if ocupante:
        messages.warning(request, (
            f"El consultorio {consultorio} está ocupado atendiendo a {ocupante.turno} "
            f"({ocupante.nombre}). Finaliza esa atención o elige un consultorio libre."))
        return

    paciente = atender_siguiente(consultorio, especialidad)
    if paciente is None:
        donde = f" de {especialidad}" if especialidad else ""
        messages.info(request, f"No hay pacientes{donde} en espera.")
    else:
        messages.success(request, (
            f"{paciente.turno} · {paciente.nombre}, pase al consultorio {consultorio} "
            f"({paciente.especialidad})."))


def _finalizar(request):
    try:
        paciente_id = int(request.POST.get("paciente_id", ""))
    except ValueError:
        paciente_id = 0
    paciente = finalizar_atencion(paciente_id)
    if paciente is None:
        messages.warning(request, "Esa atención ya había terminado o el paciente no existe.")
    else:
        messages.success(request, (
            f"Atención de {paciente.turno} ({paciente.nombre}) finalizada. "
            f"El consultorio {paciente.consultorio} quedó libre."))


def gestion(request):
    """Panel de la cola en vivo: registrar, ver la cola, llamar y finalizar."""
    form_datos = {"sintomas": [], "preferente": False, "contexto": {}}
    errores = []

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "registrar":
            paciente, errores, form_datos, contexto = _registrar(request)
            if paciente:
                request.session[_SESION_ULTIMO] = paciente.pk
                request.session[_SESION_ULTIMO_CONTEXTO] = contexto_texto(contexto)
                messages.success(request, f"Turno {paciente.turno} asignado a {paciente.nombre}.")
                return redirect("gestion")
        elif accion == "llamar":
            _llamar(request)
            return redirect(request.get_full_path())
        elif accion == "finalizar":
            _finalizar(request)
            return redirect(request.get_full_path())
        else:
            messages.error(request, "Acción no reconocida.")
            return redirect("gestion")

    filtro = request.GET.get("especialidad", "")
    if filtro not in ESPECIALIDADES:
        filtro = ""
    cola = list(cola_de_espera(filtro or None))
    for p in cola:
        p.minutos_espera = _minutos_desde(p.llegada)

    ultimo = Paciente.objects.filter(pk=request.session.get(_SESION_ULTIMO)).first()
    if ultimo:
        ultimo = _resultado_de_paciente(ultimo)
        ultimo["contexto_texto"] = request.session.get(_SESION_ULTIMO_CONTEXTO, [])
    consultorios = estado_consultorios()
    libres = [c["numero"] for c in consultorios if c["paciente"] is None]

    return render(request, "colas/gestion.html", {
        "resumen": resumen_cola(),
        "grupos": sintomas_agrupados(form_datos["sintomas"]),
        "ctx_form": contexto_formulario(form_datos["contexto"]),
        "form": form_datos,
        "errores": errores,
        "ultimo": ultimo,
        "cola": cola,
        "filtro": filtro,
        "especialidades": ESPECIALIDADES,
        "consultorios": consultorios,
        "primer_libre": libres[0] if libres else None,
        # Una página que es respuesta a un POST no se recarga sola (reenviaría el formulario).
        "auto_actualizar": request.method == "GET",
    })


# ---------------------------------------------------------------------------
# Entrevista guiada (encadenamiento hacia atrás)
# ---------------------------------------------------------------------------
# entrevistar() no guarda estado: la sesión guarda las respuestas y en cada
# paso se le entregan todas para obtener la siguiente pregunta o el resultado.

_SESION_ENTREVISTA = "entrevista"
# Preguntas aproximadas que hace la entrevista, para la barra de avance.
PREGUNTAS_ESTIMADAS_CON_MOTIVO = 12
PREGUNTAS_ESTIMADAS_SIN_MOTIVO = 30


def _avance(respondidas, con_motivo, terminada):
    if terminada:
        return 100
    total = PREGUNTAS_ESTIMADAS_CON_MOTIVO if con_motivo else PREGUNTAS_ESTIMADAS_SIN_MOTIVO
    return min(95, round(100 * respondidas / total))


def _resultado_entrevista(resultado, respuestas):
    """Agrega a la decisión los textos que muestra la tarjeta del triaje."""
    confirmados = [h for h, v in respuestas.items() if v]
    resultado["sintomas_texto"] = [SINTOMAS_ETIQUETAS[h] for h in confirmados
                                   if h in SINTOMAS_ETIQUETAS]
    contexto = [ANTECEDENTES_ETIQUETAS[h] for h in confirmados if h in ANTECEDENTES_ETIQUETAS]
    if respuestas.get("evolucion_mas_3_dias"):
        contexto.append("Síntomas de varios días")
    resultado["contexto_texto"] = contexto
    return resultado


def entrevista(request):
    """Entrevista guiada: una pregunta de sí o no a la vez hasta decidir la urgencia."""
    estado = request.session.get(_SESION_ENTREVISTA)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "iniciar":
            motivo = request.POST.get("motivo", "")
            edad_txt = request.POST.get("edad", "").strip()
            if edad_txt and not (edad_txt.isdigit() and int(edad_txt) <= 120):
                messages.error(request, "La edad debe ser un número entero entre 0 y 120.")
                return redirect("entrevista")
            request.session[_SESION_ENTREVISTA] = {
                "motivo": motivo if motivo in SINTOMAS_ETIQUETAS else "",
                "edad": int(edad_txt) if edad_txt else None,
                "preferente": request.POST.get("preferente") == "on",
                "respuestas": [],  # [[hecho, True/False], ...] en el orden en que se respondió
            }
        elif accion == "responder" and estado:
            respuestas = {estado["motivo"]: True} if estado["motivo"] else {}
            respuestas.update(dict(estado["respuestas"]))
            paso = entrevistar(respuestas, estado["edad"], estado["preferente"])
            hecho = request.POST.get("hecho")
            # Solo se acepta la respuesta a la pregunta actual (evita dobles envíos).
            if not paso["terminada"] and hecho == paso["pregunta"]["hecho"]:
                estado["respuestas"].append([hecho, request.POST.get("valor") == "si"])
                request.session[_SESION_ENTREVISTA] = estado
        elif accion == "reiniciar":
            request.session.pop(_SESION_ENTREVISTA, None)
        return redirect("entrevista")

    contexto = {"grupos": sintomas_agrupados(), "estado": estado}
    if estado:
        respuestas = {estado["motivo"]: True} if estado["motivo"] else {}
        respuestas.update(dict(estado["respuestas"]))
        paso = entrevistar(respuestas, estado["edad"], estado["preferente"])
        contexto.update({
            "paso": paso,
            "numero": len(estado["respuestas"]) + 1,
            "avance": _avance(len(estado["respuestas"]), bool(estado["motivo"]), paso["terminada"]),
            "motivo_texto": SINTOMAS_ETIQUETAS.get(estado["motivo"], ""),
            "historial": [{"texto": texto_pregunta(h), "valor": v} for h, v in estado["respuestas"]],
        })
        if paso["terminada"]:
            contexto["resultado"] = _resultado_entrevista(paso["resultado"], respuestas)
    return render(request, "colas/entrevista.html", contexto)
