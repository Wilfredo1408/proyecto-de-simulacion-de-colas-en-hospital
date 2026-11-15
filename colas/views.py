from django.shortcuts import render

from .escenarios import comparar_escenarios
from .models import Simulacion
from .parametros import PARAMETROS
from .servicios import guardar_simulacion
from .simulacion import ejecutar_simulacion
from .sistema_experto import ORDEN_PRIORIDAD, REGLAS, SINTOMAS_ETIQUETAS, clasificar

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
    """
    def nivel(sintoma):
        solas = [r["prioridad"] for r in REGLAS if r["si"] == {sintoma}]
        todas = solas or [r["prioridad"] for r in REGLAS if sintoma in r["si"]]
        return max(todas, key=ORDEN_PRIORIDAD.get)

    marcados = set(marcados)
    grupos = []
    for prioridad, titulo in GRUPOS_SINTOMAS:
        items = [(clave, etiqueta, clave in marcados)
                 for clave, etiqueta in SINTOMAS_ETIQUETAS.items() if nivel(clave) == prioridad]
        items.sort(key=lambda item: item[1])
        grupos.append({"prioridad": prioridad, "titulo": titulo, "sintomas": items})
    return grupos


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
            valores = config
            try:
                resultado = ejecutar_simulacion(config)
            except ValueError as e:
                error = f"Revisa los valores: {e}."
            else:
                guardar_simulacion(config, resultado)

    return render(request, "colas/simular.html", {
        "valores": valores, "resultado": resultado, "error": error,
    })


def comparar(request):
    """Ejecuta todos los escenarios (10 réplicas cada uno) y los muestra en una tabla."""
    return render(request, "colas/comparar.html", {
        "comparacion": comparar_escenarios(config_extra={"replicas": 10}),
    })


def triaje(request):
    """Prueba del sistema experto: marca síntomas y muestra la decisión explicada."""
    resultado = None
    sintomas, edad_txt, preferente = [], "", False
    if request.method == "POST":
        sintomas = request.POST.getlist("sintomas")
        edad_txt = request.POST.get("edad", "").strip()
        edad = int(edad_txt) if edad_txt.isdigit() else None
        preferente = request.POST.get("preferente") == "on"
        resultado = clasificar(sintomas, edad, preferente)
        resultado["sintomas_texto"] = [SINTOMAS_ETIQUETAS.get(s, s) for s in sintomas]
    return render(request, "colas/triaje.html", {
        "grupos": sintomas_agrupados(sintomas), "resultado": resultado,
        "edad": edad_txt, "preferente": preferente,
    })


def historial(request):
    """Últimas 50 simulaciones guardadas."""
    return render(request, "colas/historial.html", {
        "simulaciones": Simulacion.objects.all()[:50],
    })