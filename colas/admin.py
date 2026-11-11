from django.contrib import admin

from .models import Paciente, Simulacion


@admin.register(Simulacion)
class SimulacionAdmin(admin.ModelAdmin):
    list_display = ("creada", "num_medicos", "usar_triaje", "atendidos",
                    "espera_promedio", "utilizacion_medicos")
    list_filter = ("usar_triaje", "num_medicos")


@admin.register(Paciente)
class PacienteAdmin(admin.ModelAdmin):
    list_display = ("nombre", "edad", "prioridad", "especialidad", "estado", "llegada")
    list_filter = ("prioridad", "estado")