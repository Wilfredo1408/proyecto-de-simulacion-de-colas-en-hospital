"""Funciones que conectan el núcleo (IA y simulación) con la base de datos."""
from django.db.models import Case, IntegerField, When
from django.utils import timezone

from .models import Paciente, Simulacion
from .parametros import PARAMETROS
from .sistema_experto import clasificar


def guardar_simulacion(config: dict, resultado: dict, escenario: str = "") -> Simulacion:
    """Guarda una simulación ejecutada (lo no indicado en config sale de parametros.py)."""
    cfg = {**PARAMETROS, **config}
    return Simulacion.objects.create(
        escenario=escenario,
        tasa_llegada=cfg["tasa_llegada"],
        num_medicos=cfg["num_medicos"],
        num_ventanillas=cfg["num_ventanillas"],
        usar_triaje=cfg["usar_triaje"],
        replicas=resultado["replicas"],
        atendidos=resultado["atendidos"],
        espera_promedio=resultado["espera_promedio"],
        espera_maxima=resultado["espera_maxima"],
        utilizacion_medicos=resultado["utilizacion_medicos"],
        resultado=resultado,
    )


def registrar_paciente(nombre: str, edad: int | None, sintomas: list) -> Paciente:
    """Clasifica al paciente con el sistema experto y lo agrega a la cola."""
    triaje = clasificar(sintomas, edad)
    return Paciente.objects.create(
        nombre=nombre,
        edad=edad,
        sintomas=sintomas,
        prioridad=triaje["prioridad"],
        especialidad=triaje["especialidad"],
        explicacion=triaje["explicacion"],
    )


_ORDEN = Case(
    When(prioridad="rojo", then=0),
    When(prioridad="amarillo", then=1),
    default=2,
    output_field=IntegerField(),
)


def cola_de_espera():
    """Pacientes en espera: primero los rojos, y dentro de cada color por llegada."""
    return (Paciente.objects.filter(estado=Paciente.Estado.EN_ESPERA)
            .annotate(orden=_ORDEN).order_by("orden", "llegada"))


def atender_siguiente() -> Paciente | None:
    """Marca como atendido al primero de la cola. Devuelve None si no hay nadie."""
    paciente = cola_de_espera().first()
    if paciente:
        paciente.estado = Paciente.Estado.ATENDIDO
        paciente.atencion = timezone.now()
        paciente.save()
    return paciente