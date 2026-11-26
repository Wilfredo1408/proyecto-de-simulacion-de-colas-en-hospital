"""Gráficos de Plotly a partir de los resultados de la simulación.

Solo lee el diccionario que devuelve ejecutar_simulacion (o comparar_escenarios)
y arma figuras; no calcula nada del modelo. Cada función devuelve un fragmento
HTML listo para insertar en una plantilla con |safe. La librería plotly.js se
carga una sola vez desde base.html (ver la vista plotly_js).
"""
import plotly.graph_objects as go

from .escenarios import ESCENARIOS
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


# ---------------------------------------------------------------------------
# Comparación de escenarios
# ---------------------------------------------------------------------------
GRIS = "#9aa9b2"

# Parejas de escenarios iguales salvo por el triaje: (sin triaje, con triaje, título).
PARES_TRIAJE = [
    ("base", "con_triaje", "2 médicos"),
    ("mas_medicos", "triaje_y_medicos", "3 médicos"),
    ("demanda_alta", "demanda_alta_triaje", "Demanda alta (10 pac/h, 3 médicos)"),
]

# Para el eje de los gráficos agrupados: dos líneas cortas, sin girar el texto.
NOMBRES_EJE = {
    "base": "2 médicos<br>sin triaje",
    "con_triaje": "2 médicos<br>con triaje",
    "mas_medicos": "3 médicos<br>sin triaje",
    "triaje_y_medicos": "3 médicos<br>con triaje",
    "demanda_alta": "Dem. alta<br>sin triaje",
    "demanda_alta_triaje": "Dem. alta<br>con triaje",
}

NOMBRES_CORTOS = {
    "base": "Base: 2 médicos, sin triaje",
    "con_triaje": "2 médicos, con triaje",
    "mas_medicos": "3 médicos, sin triaje",
    "triaje_y_medicos": "3 médicos, con triaje",
    "demanda_alta": "Demanda alta, sin triaje",
    "demanda_alta_triaje": "Demanda alta, con triaje",
}


def efecto_triaje_en_rojos(comparacion: dict) -> list[dict]:
    """Para cada pareja sin/con triaje, la espera en consulta de los pacientes
    rojos y cuánto baja en porcentaje. Solo resta valores ya calculados."""
    efectos = []
    for sin, con, titulo in PARES_TRIAJE:
        if sin not in comparacion or con not in comparacion:
            continue
        antes = comparacion[sin]["espera_consulta_por_prioridad"].get("rojo")
        despues = comparacion[con]["espera_consulta_por_prioridad"].get("rojo")
        if antes is None or despues is None:
            continue
        baja = round((antes - despues) / antes * 100) if antes > 0 else 0
        efectos.append({"titulo": titulo, "sin": antes, "con": despues, "baja_pct": baja})
    return efectos


def grafico_triaje_rojos(comparacion: dict) -> str:
    """Gráfico principal de la exposición: espera de los pacientes rojos
    sin triaje (gris) y con triaje (rojo), con el porcentaje que baja."""
    efectos = efecto_triaje_en_rojos(comparacion)
    grupos = [e["titulo"] for e in efectos]
    fig = go.Figure([
        go.Bar(name="Sin triaje", x=grupos, y=[e["sin"] for e in efectos], marker_color=GRIS,
               texttemplate="%{y:.0f} min", textposition="outside", cliponaxis=False,
               hovertemplate="Sin triaje (%{x}): %{y:.1f} min<extra></extra>"),
        go.Bar(name="Con triaje", x=grupos, y=[e["con"] for e in efectos],
               marker_color=COLORES_PRIORIDAD["rojo"],
               texttemplate="%{y:.0f} min", textposition="outside", cliponaxis=False,
               hovertemplate="Con triaje (%{x}): %{y:.1f} min<extra></extra>"),
    ])
    tope = max([e["sin"] for e in efectos] + [1])
    for e in efectos:
        fig.add_annotation(
            x=e["titulo"], y=max(e["sin"], e["con"]) + tope * 0.16,
            text=f"<b>−{e['baja_pct']} %</b>" if e["baja_pct"] > 0 else "sin cambio",
            showarrow=False, font={"size": 22, "color": COLORES_PRIORIDAD["rojo"]},
        )
    _estilo(fig, alto=420, titulo_y="Minutos esperando al médico")
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, showlegend=True,
                      legend={"orientation": "h", "y": 1.1, "x": 0, "font_size": 16},
                      margin={"t": 50})
    fig.update_yaxes(range=[0, tope * 1.32])
    return _html(fig, "grafico-triaje-rojos")


def grafico_espera_por_escenario(comparacion: dict) -> str:
    """Barras horizontales con la espera promedio de cada escenario."""
    claves = list(comparacion)[::-1]  # el primero queda arriba
    con_triaje = [ESCENARIOS.get(c, {}).get("usar_triaje", False) for c in claves]
    fig = go.Figure(go.Bar(
        orientation="h",
        y=[NOMBRES_CORTOS.get(c, comparacion[c]["nombre"]) for c in claves],
        x=[comparacion[c]["espera_promedio"] for c in claves],
        marker_color=[ACENTO if t else PRIMARIO for t in con_triaje],
        texttemplate="%{x:.1f} min", textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:.1f} min<extra></extra>",
    ))
    _estilo(fig, alto=380, titulo_y="")
    fig.update_xaxes(title_text="Espera promedio (minutos)", showgrid=True, gridcolor=REJILLA,
                     rangemode="tozero")
    fig.update_yaxes(title_text="", showgrid=False)
    fig.update_layout(margin={"l": 10, "r": 60, "t": 10, "b": 50})
    return _html(fig, "grafico-escenarios")


def grafico_prioridad_por_escenario(comparacion: dict) -> str:
    """Barras agrupadas: espera en consulta de rojos, amarillos y verdes en cada escenario.
    Muestra que el triaje reparte la espera: los rojos esperan menos y los verdes más."""
    claves = list(comparacion)
    nombres = [NOMBRES_EJE.get(c, comparacion[c]["nombre"]) for c in claves]
    barras = []
    for prioridad in ("rojo", "amarillo", "verde"):
        barras.append(go.Bar(
            name=prioridad.capitalize(), x=nombres,
            y=[comparacion[c]["espera_consulta_por_prioridad"].get(prioridad) for c in claves],
            marker_color=COLORES_PRIORIDAD[prioridad],
            hovertemplate=f"{NOMBRES_PRIORIDAD[prioridad]}: " + "%{y:.1f} min<extra></extra>",
        ))
    fig = go.Figure(barras)
    _estilo(fig, alto=400, titulo_y="Minutos esperando al médico")
    fig.update_layout(barmode="group", showlegend=True,
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
                      margin={"t": 40, "b": 60})
    fig.update_xaxes(tickangle=0, tickfont={"size": 13})
    return _html(fig, "grafico-prioridad-escenarios")
