from django import template

from ..parametros import FACTOR_CONSULTA, PARAMETROS

register = template.Library()


def _num(valor):
    return f"{valor:.1f}".replace(".", ",")


@register.filter
def con_horas(valor):
    """45.8 -> '45,8 min'; 123.3 -> '123,3 min (2 h 3 min)'."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "-"
    if valor < 60:
        return f"{_num(valor)} min"
    horas, minutos = divmod(round(valor), 60)
    detalle = f"{horas} h" + (f" {minutos} min" if minutos else "")
    return f"{_num(valor)} min ({detalle})"


@register.filter
def espera_corta(valor):
    """Versión compacta para tablas: 4.6 -> '5 min'; 123.3 -> '2 h 3 min'."""
    try:
        minutos_totales = round(float(valor))
    except (TypeError, ValueError):
        return "-"
    if minutos_totales < 60:
        return f"{minutos_totales} min"
    horas, minutos = divmod(minutos_totales, 60)
    return f"{horas} h" + (f" {minutos} min" if minutos else "")


@register.filter
def cambio_corto(valor):
    """Versión compacta para tablas: 78.3 -> '−78 %'; -12 -> '+12 %'; 0.3 -> '≈ igual'."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "-"
    if abs(valor) < 1:
        return "≈ igual"
    return f"−{round(valor)} %" if valor > 0 else f"+{round(abs(valor))} %"


@register.filter
def cambio_vs_base(valor):
    """78.3 -> '78,3 % menos espera'; -12 -> '12,0 % más espera'."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "-"
    if valor > 0:
        return f"{_num(valor)} % menos espera"
    if valor < 0:
        return f"{_num(abs(valor))} % más espera"
    return "sin cambio"

@register.simple_tag
def tiempos_consulta():
    """Duración promedio de la consulta según la urgencia, en minutos enteros,
    calculada con parametros.py: {"rojo": 24, "amarillo": 18, "verde": 12}."""
    return {color: round(PARAMETROS["tiempo_consulta"] * factor)
            for color, factor in FACTOR_CONSULTA.items()}
