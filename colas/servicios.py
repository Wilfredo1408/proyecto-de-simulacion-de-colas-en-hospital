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


def registrar_paciente(nombre: str, edad: int | None, sintomas: list,
                       cedula: str = "", preferente: bool = False,
                       contexto: dict | None = None) -> Paciente:
    """Clasifica al paciente con el sistema experto, le asigna turno y lo agrega a la cola.

    El turno es consecutivo por día (T-001, T-002...).
    """
    triaje = clasificar(sintomas, edad, preferente, contexto)
    numero = Paciente.objects.filter(llegada__date=timezone.localdate()).count() + 1
    return Paciente.objects.create(
        turno=f"T-{numero:03d}",
        nombre=nombre,
        cedula=cedula,
        edad=edad,
        sintomas=sintomas,
        preferente=preferente,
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


def cola_de_espera(especialidad: str | None = None):
    """Pacientes en espera: primero los rojos; en cada color, primero los
    preferentes y luego por orden de llegada. Se puede filtrar por especialidad."""
    cola = Paciente.objects.filter(estado=Paciente.Estado.EN_ESPERA)
    if especialidad:
        cola = cola.filter(especialidad=especialidad)
    return cola.annotate(orden=_ORDEN).order_by("orden", "-preferente", "llegada")


def pacientes_en_atencion():
    """Pacientes que ya fueron llamados y todavía no terminan su consulta."""
    return Paciente.objects.filter(
        estado=Paciente.Estado.EN_ATENCION).order_by("consultorio", "atencion")


def atender_siguiente(consultorio: int = 1, especialidad: str | None = None) -> Paciente | None:
    """Llama al primero de la cola y lo asigna a un consultorio.
    Devuelve None si no hay nadie esperando."""
    paciente = cola_de_espera(especialidad).first()
    if paciente:
        paciente.estado = Paciente.Estado.EN_ATENCION
        paciente.consultorio = consultorio
        paciente.atencion = timezone.now()
        paciente.save()
    return paciente


def finalizar_atencion(paciente_id: int) -> Paciente | None:
    """Marca como atendido a un paciente que estaba en consulta.
    Devuelve None si el paciente no existe o no estaba en atención."""
    try:
        paciente = Paciente.objects.get(pk=paciente_id, estado=Paciente.Estado.EN_ATENCION)
    except Paciente.DoesNotExist:
        return None
    paciente.estado = Paciente.Estado.ATENDIDO
    paciente.fin_atencion = timezone.now()
    paciente.save()
    return paciente


def tiempo_promedio_espera() -> float:
    """Espera promedio real, en minutos, de los pacientes que ya fueron llamados."""
    esperas = [(p.atencion - p.llegada).total_seconds() / 60
               for p in Paciente.objects.exclude(atencion__isnull=True)]
    return round(sum(esperas) / len(esperas), 1) if esperas else 0.0


def resumen_cola() -> dict:
    """Contadores para el panel: en espera, en atención, atendidos y espera promedio."""
    contar = lambda estado: Paciente.objects.filter(estado=estado).count()
    return {
        "en_espera": contar(Paciente.Estado.EN_ESPERA),
        "en_atencion": contar(Paciente.Estado.EN_ATENCION),
        "atendidos": contar(Paciente.Estado.ATENDIDO),
        "espera_promedio_min": tiempo_promedio_espera(),
    }