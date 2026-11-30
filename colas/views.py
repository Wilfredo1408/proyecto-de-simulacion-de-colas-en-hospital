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
from .sistema_experto import (ANTECEDENTES_ETIQUETAS, ORDEN_PRIORIDAD, REGLAS,
                              SINTOMAS_ETIQUETAS, clasificar, entrevistar, texto_pregunta)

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
    Las reglas con contexto (clave "ctx") se ignoran: repiten síntomas que ya
    tienen su propia regla y moverían el síntoma de grupo.
    """
    base = [r for r in REGLAS if not r.get("ctx")]

    def nivel(sintoma):
        solas = [r["prioridad"] for r in base if r["si"] == {sintoma}]
        todas = solas or [r["prioridad"] for r in base if sintoma in r["si"]]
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
# Contexto del paciente (antecedentes y días con los síntomas)
# ---------------------------------------------------------------------------

def antecedentes_lista(marcados=()):
    """Antecedentes como casillas: (clave, etiqueta, marcado)."""
    marcados = set(marcados)
    return [(clave, etiqueta, clave in marcados)
            for clave, etiqueta in ANTECEDENTES_ETIQUETAS.items()]


def _leer_contexto(post):
    """Lee antecedentes y días de evolución del formulario.
    Devuelve (contexto para clasificar, errores, datos para volver a mostrar)."""
    antecedentes = [a for a in post.getlist("antecedentes") if a in ANTECEDENTES_ETIQUETAS]
    dias_txt = post.get("dias_evolucion", "").strip()
    dias, errores = None, []
    if dias_txt:
        if dias_txt.isdigit() and int(dias_txt) <= 365:
            dias = int(dias_txt)
        else:
            errores.append("Los días con los síntomas deben ser un número entero entre 0 y 365.")
    contexto = {"antecedentes": antecedentes, "dias_evolucion": dias}
    return contexto, errores, {"antecedentes": antecedentes, "dias_evolucion": dias_txt}


def _datos_contexto(datos):
    """Variables de plantilla para el bloque de antecedentes (_contexto.html)."""
    return {
        "antecedentes": antecedentes_lista(datos.get("antecedentes", ())),
        "dias": datos.get("dias_evolucion", ""),
        "contexto_abierto": bool(datos.get("antecedentes") or datos.get("dias_evolucion")),
    }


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
    datos_ctx = {"antecedentes": [], "dias_evolucion": ""}
    if request.method == "POST":
        sintomas = request.POST.getlist("sintomas")
        edad_txt = request.POST.get("edad", "").strip()
        edad = int(edad_txt) if edad_txt.isdigit() else None
        preferente = request.POST.get("preferente") == "on"
        contexto, errores, datos_ctx = _leer_contexto(request.POST)
        if errores:
            for e in errores:
                messages.error(request, e)
        else:
            resultado = clasificar(sintomas, edad, preferente, contexto)
            resultado["sintomas_texto"] = [SINTOMAS_ETIQUETAS.get(s, s) for s in sintomas]
    return render(request, "colas/triaje.html", {
        "grupos": sintomas_agrupados(sintomas), "resultado": resultado,
        "edad": edad_txt, "preferente": preferente, **_datos_contexto(datos_ctx),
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
# Entrevista guiada (el sistema experto razona hacia atrás)
# ---------------------------------------------------------------------------
# El estado (respuestas, preguntas hechas, edad y preferente) vive en la sesión
# de cada navegador. La lógica de qué preguntar la decide entrevistar().

_SESION_ENTREVISTA = "entrevista_guiada"


def entrevista(request):
    """Entrevista guiada: una pregunta de sí o no a la vez, hasta clasificar al paciente."""
    errores = []
    datos = {"sintomas": [], "edad": "", "preferente": False}
    estado = request.session.get(_SESION_ENTREVISTA)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "iniciar":
            sintomas = [s for s in request.POST.getlist("sintomas") if s in SINTOMAS_ETIQUETAS]
            edad_txt = request.POST.get("edad", "").strip()
            datos = {"sintomas": sintomas, "edad": edad_txt,
                     "preferente": request.POST.get("preferente") == "on"}
            if edad_txt and not (edad_txt.isdigit() and int(edad_txt) <= 120):
                errores.append("La edad debe ser un número entero entre 0 y 120.")
            if not sintomas:
                errores.append("Marca al menos un motivo de consulta.")
            if not errores:
                request.session[_SESION_ENTREVISTA] = {
                    "respuestas": {s: True for s in sintomas},
                    "preguntadas": [],
                    "motivo": sintomas,
                    "edad": int(edad_txt) if edad_txt else None,
                    "preferente": datos["preferente"],
                }
                return redirect("entrevista")
        else:
            if accion == "responder" and estado:
                paso = entrevistar(estado["respuestas"], estado["edad"], estado["preferente"])
                hecho = request.POST.get("hecho")
                respuesta = request.POST.get("respuesta")
                # Solo se acepta la respuesta a la pregunta que está pendiente.
                if (not paso["terminada"] and paso["pregunta"]["hecho"] == hecho
                        and respuesta in ("si", "no")):
                    estado["respuestas"][hecho] = respuesta == "si"
                    estado["preguntadas"].append(hecho)
                    request.session[_SESION_ENTREVISTA] = estado
            elif accion == "atras" and estado and estado["preguntadas"]:
                ultimo = estado["preguntadas"].pop()
                estado["respuestas"].pop(ultimo, None)
                request.session[_SESION_ENTREVISTA] = estado
            elif accion == "reiniciar":
                request.session.pop(_SESION_ENTREVISTA, None)
            return redirect("entrevista")

    contexto = {"fase": "inicio", "errores": errores, "datos": datos,
                "grupos": sintomas_agrupados(datos["sintomas"])}
    if estado and not errores:
        paso = entrevistar(estado["respuestas"], estado["edad"], estado["preferente"])
        contexto["respondidas"] = [
            {"texto": texto_pregunta(h), "si": estado["respuestas"][h]}
            for h in estado["preguntadas"]]
        contexto["motivo"] = [SINTOMAS_ETIQUETAS.get(s, s) for s in estado["motivo"]]
        if paso["terminada"]:
            resultado = paso["resultado"]
            resultado["sintomas_texto"] = [SINTOMAS_ETIQUETAS[h]
                                           for h, v in estado["respuestas"].items()
                                           if v and h in SINTOMAS_ETIQUETAS]
            contexto.update(fase="resultado", resultado=resultado)
        else:
            contexto.update(fase="pregunta", pregunta=paso["pregunta"],
                            numero=len(estado["preguntadas"]) + 1)
    return render(request, "colas/entrevista.html", contexto)

# ---------------------------------------------------------------------------
# Gestión de la cola en vivo
# ---------------------------------------------------------------------------
# La lógica de la cola (orden, turnos, estados) vive en servicios.py.
# Aquí solo se validan los datos del formulario y se controla que un
# consultorio no atienda a dos pacientes a la vez.

NUM_CONSULTORIOS = 6

# Especialidades que puede asignar el sistema experto, tomadas de las reglas
# (incluye Odontología). Pediatría la asigna el ajuste por edad, no una regla.
ESPECIALIDADES = sorted({r["especialidad"] for r in REGLAS} | {"Medicina General", "Pediatría"})

_SESION_ULTIMO = "gestion_ultimo_registrado"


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
    """Valida el formulario de registro. Devuelve (paciente, errores, datos)."""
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

    contexto, errores_ctx, datos_ctx = _leer_contexto(request.POST)
    datos.update(datos_ctx)
    errores += errores_ctx
    if errores:
        return None, errores, datos

    paciente = registrar_paciente(datos["nombre"], edad, datos["sintomas"],
                                  cedula=datos["cedula"], preferente=datos["preferente"],
                                  contexto=contexto)
    return paciente, [], datos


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
    form_datos = {"sintomas": [], "preferente": False, "antecedentes": [], "dias_evolucion": ""}
    errores = []

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "registrar":
            paciente, errores, form_datos = _registrar(request)
            if paciente:
                request.session[_SESION_ULTIMO] = paciente.pk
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
    consultorios = estado_consultorios()
    libres = [c["numero"] for c in consultorios if c["paciente"] is None]

    return render(request, "colas/gestion.html", {
        "resumen": resumen_cola(),
        "grupos": sintomas_agrupados(form_datos["sintomas"]),
        "form": form_datos,
        "errores": errores,
        **_datos_contexto(form_datos),
        "ultimo": _resultado_de_paciente(ultimo) if ultimo else None,
        "cola": cola,
        "filtro": filtro,
        "especialidades": ESPECIALIDADES,
        "consultorios": consultorios,
        "primer_libre": libres[0] if libres else None,
        # Una página que es respuesta a un POST no se recarga sola (reenviaría el formulario).
        "auto_actualizar": request.method == "GET",
    })
