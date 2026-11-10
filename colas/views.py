from django.shortcuts import render

from .escenarios import comparar_escenarios
from .parametros import PARAMETROS
from .simulacion import ejecutar_simulacion


def simular(request):
    """Formulario de parámetros y resultados de una simulación."""
    valores = {
        "tasa_llegada": PARAMETROS["tasa_llegada"],
        "num_medicos": PARAMETROS["num_medicos"],
        "num_ventanillas": PARAMETROS["num_ventanillas"],
        "usar_triaje": PARAMETROS["usar_triaje"],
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
            }
            if config["tasa_llegada"] <= 0 or config["num_medicos"] < 1 \
                    or config["num_ventanillas"] < 1:
                raise ValueError
            valores = config
            resultado = ejecutar_simulacion(config)
        except (ValueError, KeyError):
            error = "Revisa los valores: deben ser números mayores que cero."

    return render(request, "colas/simular.html", {
        "valores": valores, "resultado": resultado, "error": error,
    })


def comparar(request):
    """Ejecuta todos los escenarios y los muestra en una tabla."""
    return render(request, "colas/comparar.html", {
        "comparacion": comparar_escenarios(),
    })