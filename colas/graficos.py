"""Gráficos de Plotly a partir de los resultados de la simulación.

Solo lee el diccionario que devuelve ejecutar_simulacion (o comparar_escenarios)
y arma figuras; no calcula nada del modelo. Cada función devuelve un fragmento
HTML listo para insertar en una plantilla con |safe. La librería plotly.js se
carga una sola vez desde base.html (ver la vista plotly_js).
"""
import plotly.graph_objects as go

from .parametros import PARAMETROS

PRIMARIO = "#0a5c7a"
ACENTO = "#12a39a"
TEXTO = "#1d2a33"
REJILLA = "#e3ebef"
COLORES_PRIORIDAD = {"rojo": "#c62828", "amarillo": "#f2b705", "verde": "#2e7d32"}
NOMBRES_PRIORIDAD = {"rojo": "Rojo (emergencia)", "amarillo": "Amarillo (urgencia)",
                     "verde": "Verde (consulta externa)"}
ETAPAS = [("registro", "Registro"), ("admision", "Admisión"), ("consulta", "Consulta médica")]

CONFIG = {
    "displaylogo": False,
    "responsive": True,
    # Se deja el botón de descargar como imagen, útil para el informe.
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}


def _estilo(fig, alto=340, titulo_y="Minutos de espera"):
    fig.update_layout(
        template="plotly_white",
        height=alto,
        margin={"l": 60, "r": 20, "t": 20, "b": 50},
        font={"family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
              "size": 15, "color": TEXTO},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        separators=", ",          # coma decimal, como en Bolivia
        showlegend=False,
        hoverlabel={"font_size": 15},
    )
    fig.update_yaxes(title_text=titulo_y, gridcolor=REJILLA, zeroline=False, rangemode="tozero")
    fig.update_xaxes(showgrid=False)
    return fig


def _html(fig, id_div):
    return fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG, div_id=id_div)


def grafico_espera_por_etapa(resultado: dict) -> str:
    """Barras con la espera promedio en registro, admisión y consulta."""
    esperas = resultado.get("esperas_por_etapa", {})
    nombres = [nombre for clave, nombre in ETAPAS]
    valores = [esperas.get(clave, 0) for clave, _ in ETAPAS]
    fig = go.Figure(go.Bar(
        x=nombres, y=valores,
        marker_color=[ACENTO, ACENTO, PRIMARIO],
        text=valores, texttemplate="%{y:.1f} min", textposition="outside",
        hovertemplate="%{x}: %{y:.1f} min<extra></extra>",
        cliponaxis=False,
    ))
    return _html(_estilo(fig), "grafico-etapas")


def grafico_espera_por_prioridad(resultado: dict) -> str:
    """Barras con la espera para ver al médico según el color de triaje.
    Si en la simulación no llegó ningún paciente de un color, ese color no se muestra."""
    esperas = resultado.get("espera_consulta_por_prioridad", {})
    claves = [c for c in ("rojo", "amarillo", "verde") if c in esperas]
    fig = go.Figure(go.Bar(
        x=[c.capitalize() for c in claves],
        y=[esperas[c] for c in claves],
        marker_color=[COLORES_PRIORIDAD[c] for c in claves],
        customdata=[NOMBRES_PRIORIDAD[c] for c in claves],
        texttemplate="%{y:.1f} min", textposition="outside",
        hovertemplate="%{customdata}: %{y:.1f} min<extra></extra>",
        cliponaxis=False,
    ))
    return _html(_estilo(fig), "grafico-prioridad")


def grafico_evolucion_cola(resultado: dict, duracion: float | None = None) -> str:
    """Línea con cuántos pacientes esperan a un médico durante la jornada.
    La simulación mide la fila mientras llegan pacientes (de 0 a duracion)."""
    serie = resultado.get("evolucion_cola", [])
    minutos = [m for m, _ in serie]
    pacientes = [n for _, n in serie]
    duracion = duracion or PARAMETROS["duracion"]

    fig = go.Figure(go.Scatter(
        x=minutos, y=pacientes, mode="lines",
        line={"color": PRIMARIO, "width": 3, "shape": "hv"},
        fill="tozeroy", fillcolor="rgba(10, 92, 122, .12)",
        customdata=[[int(m) // 60, int(m) % 60] for m in minutos],
        hovertemplate="A las %{customdata[0]} h %{customdata[1]} min: %{y:.1f} pacientes esperando<extra></extra>",
    ))
    final = max(minutos + [duracion])
    marcas = list(range(0, int(final) + 1, 60))
    _estilo(fig, alto=360, titulo_y="Pacientes esperando")
    fig.update_xaxes(title_text="Tiempo desde la apertura", tickvals=marcas,
                     ticktext=[f"{m // 60} h" for m in marcas], range=[0, final])
    return _html(fig, "grafico-evolucion")
