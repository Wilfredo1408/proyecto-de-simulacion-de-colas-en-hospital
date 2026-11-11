from django.db import models


class Simulacion(models.Model):
    """Una simulación ejecutada, con su configuración y todos sus resultados."""
    creada = models.DateTimeField(auto_now_add=True)
    escenario = models.CharField(max_length=100, blank=True)
    tasa_llegada = models.FloatField()
    num_medicos = models.PositiveSmallIntegerField()
    num_ventanillas = models.PositiveSmallIntegerField()
    usar_triaje = models.BooleanField()
    replicas = models.PositiveSmallIntegerField(default=1)
    atendidos = models.PositiveIntegerField()
    espera_promedio = models.FloatField()
    espera_maxima = models.FloatField()
    utilizacion_medicos = models.FloatField()
    resultado = models.JSONField()  # resultado completo de ejecutar_simulacion

    class Meta:
        ordering = ["-creada"]
        verbose_name = "simulación"
        verbose_name_plural = "simulaciones"

    def __str__(self):
        triaje = "con triaje" if self.usar_triaje else "sin triaje"
        return f"{self.num_medicos} médicos, {triaje} ({self.creada:%d/%m/%Y %H:%M})"


class Paciente(models.Model):
    """Paciente registrado en la cola de espera (clasificado por el sistema experto)."""

    class Estado(models.TextChoices):
        EN_ESPERA = "espera", "En espera"
        EN_ATENCION = "atencion", "En atención"
        ATENDIDO = "atendido", "Atendido"

    class Prioridad(models.TextChoices):
        ROJO = "rojo", "Rojo (emergencia)"
        AMARILLO = "amarillo", "Amarillo (urgencia)"
        VERDE = "verde", "Verde (consulta externa)"

    turno = models.CharField(max_length=10, blank=True, default="")  # T-001, T-002...
    cedula = models.CharField(max_length=20, blank=True, default="")
    nombre = models.CharField(max_length=120)
    edad = models.PositiveSmallIntegerField(null=True, blank=True)
    sintomas = models.JSONField(default=list)
    preferente = models.BooleanField(default=False)  # embarazo o discapacidad
    prioridad = models.CharField(max_length=10, choices=Prioridad.choices)
    especialidad = models.CharField(max_length=60)
    explicacion = models.TextField(blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.EN_ESPERA)
    consultorio = models.PositiveSmallIntegerField(null=True, blank=True)
    llegada = models.DateTimeField(auto_now_add=True)
    atencion = models.DateTimeField(null=True, blank=True)      # cuando lo llaman
    fin_atencion = models.DateTimeField(null=True, blank=True)  # cuando termina

    class Meta:
        ordering = ["llegada"]

    def __str__(self):
        return f"{self.turno} {self.nombre} ({self.prioridad})"