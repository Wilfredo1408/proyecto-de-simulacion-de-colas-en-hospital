from django.test import TestCase

from .escenarios import ESCENARIOS, comparar_escenarios
from .models import Paciente, Simulacion
from .servicios import (atender_siguiente, cola_de_espera, finalizar_atencion,
                        guardar_simulacion, registrar_paciente, resumen_cola,
                        tiempo_promedio_espera)
from .simulacion import ejecutar_simulacion
from .sistema_experto import clasificar
from .templatetags.formato import cambio_vs_base, con_horas
from .parametros import DISTRIBUCION_PRIORIDAD, FACTOR_CONSULTA
from .sistema_experto import entrevistar

class SistemaExpertoTests(TestCase):
    def test_emergencia_respiratoria(self):
        r = clasificar(["dificultad_respiratoria"])
        self.assertEqual(r["prioridad"], "rojo")
        self.assertEqual(r["especialidad"], "Emergencias")

    def test_regla_combinada_gana_a_la_simple(self):
        r = clasificar(["fiebre_alta", "rigidez_cuello"])
        self.assertEqual(r["prioridad"], "rojo")
        self.assertIn("R6", r["reglas"])
        self.assertIn("R7", r["reglas"])

    def test_nino_va_a_pediatria(self):
        r = clasificar(["resfrio"], edad=6)
        self.assertEqual(r["especialidad"], "Pediatría")

    def test_emergencia_en_nino_no_cambia_de_especialidad(self):
        r = clasificar(["dificultad_respiratoria"], edad=6)
        self.assertEqual(r["especialidad"], "Emergencias")

    def test_sintoma_desconocido_es_verde(self):
        r = clasificar(["dolor_raro"])
        self.assertEqual(r["prioridad"], "verde")
        self.assertEqual(r["reglas"], [])

    def test_ignora_mayusculas_y_espacios(self):
        r = clasificar([" DOLOR_PECHO "])
        self.assertEqual(r["prioridad"], "rojo")

    def test_siempre_hay_explicacion(self):
        self.assertTrue(clasificar(["fractura_sospechada"])["explicacion"])


class SimulacionTests(TestCase):
    def test_devuelve_las_claves_del_contrato(self):
        r = ejecutar_simulacion()
        for clave in ("espera_promedio", "espera_maxima", "atendidos",
                      "esperas_por_etapa", "espera_consulta_por_prioridad"):
            self.assertIn(clave, r)

    def test_misma_semilla_mismos_resultados(self):
        self.assertEqual(ejecutar_simulacion({"semilla": 7}),
                         ejecutar_simulacion({"semilla": 7}))

    def test_triaje_reduce_espera_de_rojos(self):
        sin = ejecutar_simulacion({"usar_triaje": False})
        con = ejecutar_simulacion({"usar_triaje": True})
        self.assertLess(con["espera_consulta_por_prioridad"]["rojo"],
                        sin["espera_consulta_por_prioridad"]["rojo"])

    def test_mas_medicos_reduce_espera_promedio(self):
        dos = ejecutar_simulacion({"num_medicos": 2})
        tres = ejecutar_simulacion({"num_medicos": 3})
        self.assertLess(tres["espera_promedio"], dos["espera_promedio"])

    def test_mismos_pacientes_en_ambos_casos(self):
        sin = ejecutar_simulacion({"usar_triaje": False})
        con = ejecutar_simulacion({"usar_triaje": True})
        self.assertEqual(sin["atendidos"], con["atendidos"])


class EscenariosTests(TestCase):
    def test_ejecuta_todos_los_escenarios(self):
        r = comparar_escenarios()
        self.assertEqual(set(r), set(ESCENARIOS))
        for datos in r.values():
            self.assertIn("nombre", datos)


class VistasTests(TestCase):
    def test_pagina_simular_carga(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_simular_con_datos_validos(self):
        r = self.client.post("/", {"tasa_llegada": "7", "num_medicos": "2",
                                   "num_ventanillas": "2", "usar_triaje": "on"})
        self.assertContains(r, "Resultados")

    def test_simular_con_datos_invalidos(self):
        r = self.client.post("/", {"tasa_llegada": "0", "num_medicos": "2",
                                   "num_ventanillas": "2"})
        self.assertContains(r, "Revisa los valores")

    def test_pagina_comparar_carga(self):
        self.assertEqual(self.client.get("/comparar/").status_code, 200)


class SistemaExpertoAvanzadoTests(TestCase):
    def test_adulto_mayor_sube_a_amarillo(self):
        self.assertEqual(clasificar(["resfrio"], edad=70)["prioridad"], "amarillo")

    def test_reporta_sintomas_desconocidos(self):
        r = clasificar(["dolor_raro", "resfrio"])
        self.assertEqual(r["sintomas_desconocidos"], ["dolor_raro"])

    def test_golpe_en_cabeza_con_vomitos_es_rojo(self):
        self.assertEqual(clasificar(["trauma_craneal", "vomitos_persistentes"])["prioridad"], "rojo")


class SimulacionAvanzadaTests(TestCase):
    def test_replicas_entregan_intervalo_de_confianza(self):
        r = ejecutar_simulacion({"replicas": 5})
        bajo, alto = r["intervalo_confianza"]["espera_promedio"]
        self.assertLessEqual(bajo, r["espera_promedio"])
        self.assertGreaterEqual(alto, r["espera_promedio"])
        self.assertEqual(r["replicas"], 5)

    def test_utilizacion_es_un_porcentaje(self):
        r = ejecutar_simulacion()
        self.assertTrue(0 <= r["utilizacion_medicos"] <= 100)

    def test_rechaza_valores_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            ejecutar_simulacion({"num_medicos": 0})


class ServiciosTests(TestCase):
    def test_guardar_simulacion(self):
        config = {"tasa_llegada": 7, "num_medicos": 2, "num_ventanillas": 2, "usar_triaje": True}
        sim = guardar_simulacion(config, ejecutar_simulacion(config))
        self.assertEqual(Simulacion.objects.count(), 1)
        self.assertEqual(sim.atendidos, sim.resultado["atendidos"])

    def test_cola_pone_primero_a_los_rojos(self):
        registrar_paciente("Ana", 30, ["resfrio"])
        registrar_paciente("Luis", 50, ["dolor_pecho"])
        self.assertEqual(cola_de_espera().first().nombre, "Luis")

    def test_atender_siguiente_pasa_a_en_atencion(self):
        registrar_paciente("Ana", 30, ["resfrio"])
        p = atender_siguiente(consultorio=2)
        self.assertEqual(p.estado, Paciente.Estado.EN_ATENCION)
        self.assertEqual(p.consultorio, 2)
        self.assertIsNone(atender_siguiente())


class VistasAvanzadasTests(TestCase):
    def test_simular_guarda_en_el_historial(self):
        self.client.post("/", {"tasa_llegada": "7", "num_medicos": "2",
                               "num_ventanillas": "2", "usar_triaje": "on", "replicas": "1"})
        self.assertEqual(Simulacion.objects.count(), 1)

    def test_historial_carga(self):
        self.assertEqual(self.client.get("/historial/").status_code, 200)

    def test_pagina_triaje_carga(self):
        self.assertEqual(self.client.get("/triaje/").status_code, 200)

    def test_triaje_clasifica(self):
        r = self.client.post("/triaje/", {"sintomas": ["dolor_pecho"], "edad": "40"})
        self.assertContains(r, "rojo")

class AtencionPreferenteTests(TestCase):
    def test_preferente_sube_a_amarillo(self):
        r = clasificar(["resfrio"], edad=30, preferente=True)
        self.assertEqual(r["prioridad"], "amarillo")
        self.assertIn("preferente", r["explicacion"])


class GestionPacientesTests(TestCase):
    def test_turnos_consecutivos(self):
        a = registrar_paciente("Ana", 30, ["resfrio"])
        b = registrar_paciente("Luis", 40, ["resfrio"])
        self.assertEqual((a.turno, b.turno), ("T-001", "T-002"))

    def test_guarda_cedula(self):
        p = registrar_paciente("Ana", 30, ["resfrio"], cedula="8492041")
        self.assertEqual(p.cedula, "8492041")

    def test_paciente_preferente_queda_en_amarillo(self):
        p = registrar_paciente("Ana", 30, ["resfrio"], preferente=True)
        self.assertEqual(p.prioridad, "amarillo")
        self.assertTrue(p.preferente)

    def test_finalizar_atencion(self):
        registrar_paciente("Ana", 30, ["resfrio"])
        p = atender_siguiente(consultorio=1)
        fin = finalizar_atencion(p.pk)
        self.assertEqual(fin.estado, Paciente.Estado.ATENDIDO)
        self.assertIsNotNone(fin.fin_atencion)

    def test_no_finaliza_a_quien_no_esta_en_atencion(self):
        p = registrar_paciente("Ana", 30, ["resfrio"])
        self.assertIsNone(finalizar_atencion(p.pk))

    def test_tiempo_promedio_sin_datos_es_cero(self):
        self.assertEqual(tiempo_promedio_espera(), 0.0)

    def test_resumen_de_la_cola(self):
        registrar_paciente("Ana", 30, ["resfrio"])
        registrar_paciente("Luis", 50, ["dolor_pecho"])
        atender_siguiente()
        r = resumen_cola()
        self.assertEqual((r["en_espera"], r["en_atencion"], r["atendidos"]), (1, 1, 0))


class FormatoTests(TestCase):
    def test_duracion_en_minutos_y_horas(self):
        self.assertEqual(con_horas(45.82), "45,8 min")
        self.assertEqual(con_horas(123.31), "123,3 min (2 h 3 min)")
        self.assertEqual(con_horas(""), "-")

    def test_cambio_vs_base(self):
        self.assertEqual(cambio_vs_base(78.3), "78,3 % menos espera")
        self.assertEqual(cambio_vs_base(-12), "12,0 % más espera")    

class PlantillaBaseTests(TestCase):
    def test_menu_y_pie_en_todas_las_paginas(self):
        for url in ["/", "/triaje/", "/historial/"]:
            r = self.client.get(url)
            self.assertContains(r, "bootstrap.min.css")
            self.assertContains(r, "Proyecto Integrador · 8vo semestre · Universidad Salesiana de Bolivia")
            self.assertContains(r, "Comparar escenarios")

    def test_menu_marca_la_seccion_actual(self):
        r = self.client.get("/triaje/")
        self.assertContains(r, 'aria-current="page"', count=1)


class TriajeInterfazTests(TestCase):
    def test_grupos_incluyen_todos_los_sintomas_una_vez(self):
        from .sistema_experto import SINTOMAS_CONOCIDOS
        from .views import sintomas_agrupados
        claves = [c for g in sintomas_agrupados() for c, _, _ in g["sintomas"]]
        self.assertCountEqual(claves, SINTOMAS_CONOCIDOS)

    def test_sintoma_de_combinacion_va_al_grupo_mas_urgente(self):
        from .views import sintomas_agrupados
        rojo = next(g for g in sintomas_agrupados() if g["prioridad"] == "rojo")
        self.assertIn("rigidez_cuello", [c for c, _, _ in rojo["sintomas"]])

    def test_reglas_con_contexto_no_cambian_la_columna(self):
        from .views import sintomas_agrupados
        grupo = {c: g["prioridad"] for g in sintomas_agrupados() for c, _, _ in g["sintomas"]}
        for sintoma in ["dolor_abdominal_intenso", "dolor_cabeza_intenso",
                        "fiebre_alta", "vomitos_persistentes"]:
            self.assertEqual(grupo[sintoma], "amarillo", sintoma)
        for sintoma in ["resfrio", "dolor_garganta", "dolor_leve"]:
            self.assertEqual(grupo[sintoma], "verde", sintoma)

    def test_triaje_conserva_lo_marcado(self):
        r = self.client.post("/triaje/", {"sintomas": ["resfrio"], "edad": "70"})
        self.assertRegex(r.content.decode(), r'value="resfrio"\s+id="s-resfrio"\s+checked')
        self.assertContains(r, "Amarillo · urgencia")


class GestionEnVivoTests(TestCase):
    URL = "/gestion/"

    def registrar(self, nombre="Ana Pérez", sintomas=("resfrio",), **extra):
        datos = {"accion": "registrar", "nombre": nombre, "sintomas": list(sintomas), **extra}
        return self.client.post(self.URL, datos)

    def llamar(self, consultorio=1, especialidad=""):
        return self.client.post(self.URL, {"accion": "llamar", "consultorio": str(consultorio),
                                           "especialidad": especialidad}, follow=True)

    def test_filtro_de_especialidad_incluye_odontologia(self):
        from .views import ESPECIALIDADES
        self.assertIn("Odontología", ESPECIALIDADES)
        self.registrar("Ana Pérez", sintomas=["dolor_dental"])
        self.registrar("Luis Rojas", sintomas=["resfrio"])
        r = self.client.get(self.URL, {"especialidad": "Odontología"})
        self.assertContains(r, '<option value="Odontología" selected>')
        cola = [p.nombre for p in r.context["cola"]]
        self.assertEqual(cola, ["Ana Pérez"])

    def test_pagina_carga_con_indicadores(self):
        r = self.client.get(self.URL)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "En espera")
        self.assertContains(r, "No hay pacientes en espera")

    def test_registrar_asigna_turno_y_muestra_decision(self):
        r = self.registrar(sintomas=["dolor_pecho"], edad="50", cedula="123456")
        self.assertRedirects(r, self.URL, fetch_redirect_response=False)
        p = Paciente.objects.get()
        self.assertEqual((p.turno, p.prioridad, p.especialidad), ("T-001", "rojo", "Cardiología"))
        r = self.client.get(self.URL)
        self.assertContains(r, "Último paciente registrado")
        self.assertContains(r, "Turno T-001 asignado a Ana Pérez")
        self.assertContains(r, p.explicacion)

    def test_registrar_preferente(self):
        self.registrar(preferente="on")
        p = Paciente.objects.get()
        self.assertTrue(p.preferente)
        self.assertEqual(p.prioridad, "amarillo")

    def test_registrar_sin_nombre_ni_sintomas_no_guarda(self):
        r = self.registrar(nombre="  ", sintomas=[])
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Escribe el nombre del paciente")
        self.assertContains(r, "Marca al menos un síntoma")
        self.assertEqual(Paciente.objects.count(), 0)

    def test_registrar_con_edad_invalida_conserva_lo_escrito(self):
        r = self.registrar(edad="abc", sintomas=["resfrio"])
        self.assertContains(r, "La edad debe ser un número entero")
        self.assertContains(r, 'value="Ana Pérez"')
        self.assertRegex(r.content.decode(), r'value="resfrio"\s+id="s-resfrio"\s+checked')
        self.assertEqual(Paciente.objects.count(), 0)

    def test_llamar_asigna_consultorio(self):
        self.registrar()
        r = self.llamar(consultorio=2)
        p = Paciente.objects.get()
        self.assertEqual((p.estado, p.consultorio), (Paciente.Estado.EN_ATENCION, 2))
        self.assertContains(r, "pase al consultorio 2")

    def test_no_llama_a_consultorio_ocupado(self):
        self.registrar(nombre="Ana")
        self.registrar(nombre="Luis")
        self.llamar(consultorio=1)
        r = self.llamar(consultorio=1)
        self.assertContains(r, "El consultorio 1 está ocupado atendiendo a T-001 (Ana)")
        luis = Paciente.objects.get(nombre="Luis")
        self.assertEqual(luis.estado, Paciente.Estado.EN_ESPERA)
        self.assertEqual(Paciente.objects.filter(estado=Paciente.Estado.EN_ATENCION).count(), 1)

    def test_selector_marca_consultorios_ocupados_y_libres(self):
        self.registrar()
        self.llamar(consultorio=1)
        html = self.client.get(self.URL).content.decode()
        self.assertRegex(html, r'value="1"\s+disabled>\s+Consultorio 1 · ocupado \(T-001\)')
        self.assertRegex(html, r'value="2"\s+selected>\s+Consultorio 2 · libre')

    def test_llamar_sin_pacientes_avisa(self):
        r = self.llamar()
        self.assertContains(r, "No hay pacientes en espera.")

    def test_llamar_por_especialidad(self):
        self.registrar(nombre="Ana", sintomas=["resfrio"])
        self.registrar(nombre="Luis", sintomas=["fractura_sospechada"])
        self.llamar(consultorio=1, especialidad="Traumatología")
        self.assertEqual(Paciente.objects.get(nombre="Luis").estado, Paciente.Estado.EN_ATENCION)
        self.assertEqual(Paciente.objects.get(nombre="Ana").estado, Paciente.Estado.EN_ESPERA)

    def test_llamar_consultorio_invalido(self):
        self.registrar()
        r = self.llamar(consultorio=99)
        self.assertContains(r, "Elige un consultorio válido")
        self.assertEqual(Paciente.objects.get().estado, Paciente.Estado.EN_ESPERA)

    def test_finalizar_libera_el_consultorio(self):
        self.registrar()
        self.llamar(consultorio=1)
        p = Paciente.objects.get()
        r = self.client.post(self.URL, {"accion": "finalizar", "paciente_id": str(p.pk)}, follow=True)
        p.refresh_from_db()
        self.assertEqual(p.estado, Paciente.Estado.ATENDIDO)
        self.assertContains(r, "El consultorio 1 quedó libre")
        r = self.client.post(self.URL, {"accion": "finalizar", "paciente_id": str(p.pk)}, follow=True)
        self.assertContains(r, "ya había terminado")

    def test_cola_en_orden_del_motor_y_filtro(self):
        self.registrar(nombre="Verde", sintomas=["resfrio"])
        self.registrar(nombre="Rojo", sintomas=["dolor_pecho"])
        html = self.client.get(self.URL).content.decode()
        self.assertLess(html.index(">Rojo"), html.index(">Verde"))
        r = self.client.get(self.URL, {"especialidad": "Cardiología"})
        self.assertEqual([p.nombre for p in r.context["cola"]], ["Rojo"])

    def test_formularios_evitan_doble_envio(self):
        r = self.client.get(self.URL)
        self.assertContains(r, "formularios.js")
        self.assertContains(r, 'class="card una-vez" id="form-registrar"')
        self.assertContains(r, 'class="una-vez" id="form-llamar"')


class PlantillasTests(TestCase):
    def test_no_hay_comentarios_de_varias_lineas(self):
        """{# #} solo sirve en una línea; si ocupa varias, el texto se ve en la página."""
        import re
        from pathlib import Path
        carpeta = Path(__file__).parent / "templates"
        for archivo in carpeta.rglob("*.html"):
            for numero, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
                for inicio in re.finditer(r"\{#", linea):
                    self.assertIn("#}", linea[inicio.start():],
                                  f"{archivo.name}:{numero} usa {{# #}} en varias líneas")

    def test_paginas_con_resultado_no_muestran_comentarios(self):
        r = self.client.post("/triaje/", {"sintomas": ["resfrio"]})
        self.assertNotContains(r, "Recibe:")
        self.client.post("/gestion/", {"accion": "registrar", "nombre": "Ana", "sintomas": ["resfrio"]})
        r = self.client.get("/gestion/")
        self.assertContains(r, "Último paciente registrado")
        self.assertNotContains(r, "Recibe:")
        self.assertNotContains(r, "{#")


class EsperaCortaTests(TestCase):
    def test_formatos(self):
        from .templatetags.formato import espera_corta
        self.assertEqual(espera_corta(4.6), "5 min")
        self.assertEqual(espera_corta(60), "1 h")
        self.assertEqual(espera_corta(123.3), "2 h 3 min")
        self.assertEqual(espera_corta(None), "-")


class GraficosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.resultado = ejecutar_simulacion({"replicas": 2})

    def test_graficos_generan_html_de_plotly(self):
        from .graficos import (grafico_espera_por_etapa, grafico_espera_por_prioridad,
                               grafico_evolucion_cola)
        for funcion, id_div in [(grafico_espera_por_etapa, "grafico-etapas"),
                                (grafico_espera_por_prioridad, "grafico-prioridad"),
                                (grafico_evolucion_cola, "grafico-evolucion")]:
            html = funcion(self.resultado)
            self.assertIn(f'id="{id_div}"', html)
            self.assertIn("Plotly.newPlot", html)
            self.assertNotIn("<html", html)  # fragmento, sin plotly.js incluido

    def test_prioridad_sin_pacientes_de_un_color(self):
        from .graficos import grafico_espera_por_prioridad
        html = grafico_espera_por_prioridad({"espera_consulta_por_prioridad": {"verde": 10.0}})
        self.assertIn("Verde (consulta externa)", html)
        self.assertNotIn("Rojo (emergencia)", html)

    def test_evolucion_marca_las_horas_de_la_jornada(self):
        from .graficos import grafico_evolucion_cola
        html = grafico_evolucion_cola(self.resultado)
        self.assertIn('"0 h"', html)
        self.assertIn('"8 h"', html)


class SimularInterfazTests(TestCase):
    DATOS = {"tasa_llegada": "7", "num_medicos": "2", "num_ventanillas": "2",
             "usar_triaje": "on", "replicas": "2"}

    def test_resultados_con_tres_graficos(self):
        r = self.client.post("/", self.DATOS)
        for id_div in ("grafico-etapas", "grafico-prioridad", "grafico-evolucion"):
            self.assertContains(r, f'id="{id_div}"')
        self.assertContains(r, "/vendor/plotly.min.js")
        self.assertContains(r, "Rango probable")

    def test_sin_resultados_no_carga_plotly(self):
        r = self.client.get("/")
        self.assertNotContains(r, "plotly.min.js")
        self.assertContains(r, "presiona <strong>Simular</strong>")

    def test_error_conserva_el_formulario(self):
        r = self.client.post("/", {**self.DATOS, "num_medicos": "99"})
        self.assertContains(r, "Revisa los valores")
        self.assertNotContains(r, "grafico-etapas")

    def test_plotly_js_se_sirve_sin_internet(self):
        r = self.client.get("/vendor/plotly.min.js")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/javascript")
        self.assertIn(b"plotly", b"".join(r.streaming_content)[:2000].lower())

    def test_valores_decimales_con_punto_en_los_campos(self):
        """En español Django escribe 7,0, que los campos numéricos no aceptan."""
        r = self.client.post("/", {**self.DATOS, "tasa_llegada": "7.5"})
        self.assertContains(r, 'value="7.5"')
        self.assertContains(r, 'min="0.1"')


class CompararInterfazTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.comparacion = comparar_escenarios(config_extra={"replicas": 2})

    def test_efecto_del_triaje_en_rojos(self):
        from .graficos import efecto_triaje_en_rojos
        efectos = efecto_triaje_en_rojos(self.comparacion)
        self.assertEqual([e["titulo"] for e in efectos][:2], ["2 médicos", "3 médicos"])
        for e in efectos:
            self.assertLess(e["con"], e["sin"])  # el triaje baja la espera de los rojos
            esperado = round((e["sin"] - e["con"]) / e["sin"] * 100)
            self.assertEqual(e["baja_pct"], esperado)

    def test_efecto_ignora_parejas_incompletas(self):
        from .graficos import efecto_triaje_en_rojos
        solo_base = {"base": self.comparacion["base"]}
        self.assertEqual(efecto_triaje_en_rojos(solo_base), [])

    def test_graficos_de_comparacion(self):
        from .graficos import (grafico_espera_por_escenario, grafico_prioridad_por_escenario,
                               grafico_triaje_rojos)
        html = grafico_triaje_rojos(self.comparacion)
        self.assertIn('id="grafico-triaje-rojos"', html)
        self.assertIn("Sin triaje", html)
        self.assertIn(r"\u2212", html)  # anotación "−79 %" (Plotly escapa el signo menos)
        self.assertIn('id="grafico-escenarios"', grafico_espera_por_escenario(self.comparacion))
        self.assertIn('id="grafico-prioridad-escenarios"',
                      grafico_prioridad_por_escenario(self.comparacion))

    def test_pagina_muestra_mensaje_graficos_y_tabla(self):
        r = self.client.get("/comparar/")
        self.assertContains(r, "El triaje reduce la espera de los pacientes rojos")
        for id_div in ("grafico-triaje-rojos", "grafico-escenarios", "grafico-prioridad-escenarios"):
            self.assertContains(r, f'id="{id_div}"')
        self.assertContains(r, "/vendor/plotly.min.js")
        self.assertContains(r, "Referencia")
        self.assertContains(r, "No aplica*", count=2)  # los dos de demanda alta
        self.assertEqual(len(r.context["filas"]), len(ESCENARIOS))


class CambioCortoTests(TestCase):
    def test_formatos(self):
        from .templatetags.formato import cambio_corto
        self.assertEqual(cambio_corto(78.3), "−78 %")
        self.assertEqual(cambio_corto(-12), "+12 %")
        self.assertEqual(cambio_corto(0.3), "≈ igual")
        self.assertEqual(cambio_corto(None), "-")


class HistorialInterfazTests(TestCase):
    DATOS = {"tasa_llegada": "7", "num_medicos": "2", "num_ventanillas": "2", "replicas": "1"}

    def test_historial_vacio_invita_a_simular(self):
        r = self.client.get("/historial/")
        self.assertContains(r, "Todavía no hay simulaciones guardadas")
        self.assertContains(r, 'href="/"')

    def test_historial_con_resumen_y_tabla(self):
        self.client.post("/", {**self.DATOS, "usar_triaje": "on"})
        self.client.post("/", {**self.DATOS, "num_medicos": "3"})
        r = self.client.get("/historial/")
        self.assertEqual(r.context["total"], 2)
        self.assertEqual((r.context["con_triaje"], r.context["sin_triaje"]), (1, 1))
        mejor = Simulacion.objects.order_by("espera_promedio").first()
        self.assertEqual(r.context["menor_espera"], mejor)
        self.assertEqual(mejor.num_medicos, 3)  # con 3 médicos se espera menos
        self.assertContains(r, "Con triaje")
        self.assertContains(r, "Sin triaje")
        self.assertContains(r, "1 con triaje y 1 sin triaje")

    def test_historial_muestra_solo_los_ultimos(self):
        from .views import HISTORIAL_MAXIMO
        resultado = ejecutar_simulacion({"replicas": 1})
        for _ in range(HISTORIAL_MAXIMO + 2):
            guardar_simulacion({}, resultado)
        r = self.client.get("/historial/")
        self.assertEqual(len(r.context["simulaciones"]), HISTORIAL_MAXIMO)
        self.assertContains(r, f"Se muestran las últimas {HISTORIAL_MAXIMO} de {HISTORIAL_MAXIMO + 2}")


class ReglasConContextoTests(TestCase):
    def test_hipertension_sube_dolor_de_cabeza_a_rojo(self):
        self.assertEqual(clasificar(["dolor_cabeza_intenso"])["prioridad"], "amarillo")
        r = clasificar(["dolor_cabeza_intenso"], contexto={"antecedentes": ["hipertension"]})
        self.assertEqual(r["prioridad"], "rojo")
        self.assertIn("R30", r["reglas"])

    def test_evolucion_prolongada_sube_el_resfrio(self):
        self.assertEqual(clasificar(["resfrio"], contexto={"dias_evolucion": 4})["prioridad"], "amarillo")
        self.assertEqual(clasificar(["resfrio"], contexto={"dias_evolucion": 2})["prioridad"], "verde")

    def test_antecedente_sin_sintoma_no_cambia_nada(self):
        r = clasificar(["resfrio"], contexto={"antecedentes": ["diabetes"]})
        self.assertEqual(r["prioridad"], "verde")

    def test_sin_contexto_todo_sigue_igual(self):
        self.assertEqual(clasificar(["fiebre_alta"])["prioridad"], "amarillo")

    def test_odontologia(self):
        r = clasificar(["inflamacion_facial"])
        self.assertEqual((r["prioridad"], r["especialidad"]), ("amarillo", "Odontología"))


def _entrevista_completa(real, motivo=(), edad=None):
    """Simula a un paciente que responde según los hechos reales."""
    respuestas = {h: True for h in motivo}
    for _ in range(100):
        paso = entrevistar(respuestas, edad)
        if paso["terminada"]:
            return paso, respuestas
        hecho = paso["pregunta"]["hecho"]
        respuestas[hecho] = hecho in real
    raise AssertionError("la entrevista no terminó")


class EntrevistaGuiadaTests(TestCase):
    def test_empieza_descartando_senales_de_alarma(self):
        paso = entrevistar({})
        self.assertFalse(paso["terminada"])
        self.assertEqual(paso["pregunta"]["hecho"], "dificultad_respiratoria")

    def test_detecta_una_emergencia(self):
        paso, _ = _entrevista_completa({"dolor_pecho"})
        self.assertEqual(paso["resultado"]["prioridad"], "rojo")
        self.assertEqual(paso["resultado"]["especialidad"], "Cardiología")

    def test_coincide_con_clasificar(self):
        for real in ({"dolor_pecho"}, {"resfrio"}, {"fiebre_alta", "vomitos_persistentes"}):
            paso, _ = _entrevista_completa(real, motivo=real)
            self.assertEqual(paso["resultado"]["prioridad"],
                             clasificar(list(real))["prioridad"])

    def test_usa_el_contexto(self):
        paso, _ = _entrevista_completa({"resfrio", "evolucion_mas_3_dias"}, motivo=["resfrio"])
        self.assertEqual(paso["resultado"]["prioridad"], "amarillo")
        self.assertIn("R33", paso["resultado"]["reglas"])

    def test_el_motivo_de_consulta_reduce_las_preguntas(self):
        _, sin = _entrevista_completa({"resfrio"})
        _, con = _entrevista_completa({"resfrio"}, motivo=["resfrio"])
        self.assertLess(len(con), len(sin))


class TiempoConsultaPorCasoTests(TestCase):
    def test_el_promedio_general_se_mantiene(self):
        promedio = sum(DISTRIBUCION_PRIORIDAD[c] * FACTOR_CONSULTA[c] for c in DISTRIBUCION_PRIORIDAD)
        self.assertAlmostEqual(promedio, 1.0, places=6)

    def test_se_puede_desactivar(self):
        r = ejecutar_simulacion({"tiempo_consulta_por_caso": False})
        self.assertGreater(r["atendidos"], 0)

    def test_registrar_paciente_con_contexto(self):
        p = registrar_paciente("Ana", 50, ["dolor_cabeza_intenso"],
                               contexto={"antecedentes": ["hipertension"]})
        self.assertEqual(p.prioridad, "rojo")

class TextosTiempoConsultaTests(TestCase):
    def test_tiempos_consulta_salen_de_los_parametros(self):
        from .parametros import PARAMETROS
        from .templatetags.formato import tiempos_consulta
        tc = tiempos_consulta()
        for color, factor in FACTOR_CONSULTA.items():
            self.assertEqual(tc[color], round(PARAMETROS["tiempo_consulta"] * factor))

    def test_glosario_explica_el_tiempo_de_consulta(self):
        from .templatetags.formato import tiempos_consulta
        tc = tiempos_consulta()
        r = self.client.get("/historial/")
        self.assertContains(r, "Tiempo de consulta")
        self.assertContains(r, f"unos {tc['rojo']} minutos para un caso rojo")

    def test_simulacion_menciona_la_duracion_por_urgencia(self):
        r = self.client.post("/", {"tasa_llegada": "7", "num_medicos": "2",
                                   "num_ventanillas": "2", "replicas": "1"})
        self.assertContains(r, "La consulta dura según la urgencia")


class TriajeContextoTests(TestCase):
    URL = "/triaje/"

    def test_formulario_muestra_antecedentes_y_dias(self):
        from .sistema_experto import ANTECEDENTES_ETIQUETAS
        r = self.client.get(self.URL)
        for clave in ANTECEDENTES_ETIQUETAS:
            self.assertContains(r, f'id="a-{clave}"')
        self.assertContains(r, 'name="dias_evolucion"')

    def test_antecedente_cambia_la_prioridad(self):
        r = self.client.post(self.URL, {"sintomas": ["dolor_cabeza_intenso"], "edad": "55",
                                        "antecedentes": ["hipertension"]})
        self.assertEqual(r.context["resultado"]["prioridad"], "rojo")
        self.assertIn("R30", r.context["resultado"]["reglas"])
        self.assertContains(r, "Antecedentes y evolución")
        self.assertRegex(r.content.decode(), r'value="hipertension"\s+id="a-hipertension"\s+checked')

    def test_dias_de_evolucion_cambian_la_prioridad(self):
        r = self.client.post(self.URL, {"sintomas": ["resfrio"], "edad": "30", "dias_evolucion": "4"})
        self.assertEqual(r.context["resultado"]["prioridad"], "amarillo")
        self.assertContains(r, "4 días con síntomas")

    def test_sin_contexto_clasifica_igual_que_antes(self):
        r = self.client.post(self.URL, {"sintomas": ["dolor_cabeza_intenso"], "edad": "55"})
        self.assertEqual(r.context["resultado"]["prioridad"], "amarillo")
        self.assertEqual(r.context["resultado"]["contexto_texto"], [])

    def test_dias_invalidos_muestran_error(self):
        r = self.client.post(self.URL, {"sintomas": ["resfrio"], "dias_evolucion": "-2"})
        self.assertIsNone(r.context["resultado"])
        self.assertContains(r, "Los días con síntomas deben ser")

    def test_antecedente_desconocido_se_ignora(self):
        from django.http import QueryDict
        from .views import leer_contexto
        contexto, _, errores = leer_contexto(QueryDict("antecedentes=fumador&antecedentes=asma"))
        self.assertEqual(contexto, {"antecedentes": ["asma"], "dias_evolucion": None})
        self.assertEqual(errores, [])


class GestionContextoTests(TestCase):
    URL = "/gestion/"

    def registrar(self, **extra):
        datos = {"accion": "registrar", "nombre": "Ana Pérez", "edad": "55",
                 "sintomas": ["dolor_cabeza_intenso"], **extra}
        return self.client.post(self.URL, datos)

    def test_formulario_muestra_antecedentes(self):
        r = self.client.get(self.URL)
        self.assertContains(r, 'id="a-hipertension"')
        self.assertContains(r, 'name="dias_evolucion"')

    def test_registro_con_antecedente_sube_la_prioridad(self):
        self.registrar(antecedentes=["hipertension"])
        paciente = Paciente.objects.get()
        self.assertEqual(paciente.prioridad, "rojo")
        self.assertIn("hipertensión", paciente.explicacion)

    def test_registro_sin_contexto_no_cambia(self):
        self.registrar()
        self.assertEqual(Paciente.objects.get().prioridad, "amarillo")

    def test_tarjeta_del_ultimo_muestra_el_contexto(self):
        self.registrar(antecedentes=["hipertension"], dias_evolucion="2")
        r = self.client.get(self.URL)
        self.assertContains(r, "Antecedentes y evolución")
        self.assertContains(r, "Hipertensión, 2 días con síntomas")

    def test_dias_invalidos_no_registran_y_conservan_lo_marcado(self):
        r = self.registrar(antecedentes=["hipertension"], dias_evolucion="abc")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Paciente.objects.count(), 0)
        self.assertContains(r, "Los días con síntomas deben ser")
        self.assertRegex(r.content.decode(), r'value="hipertension"\s+id="a-hipertension"\s+checked')


class EntrevistaPaginaTests(TestCase):
    URL = "/entrevista/"

    def iniciar(self, motivo="resfrio", edad="30", **extra):
        return self.client.post(self.URL, {"accion": "iniciar", "motivo": motivo,
                                           "edad": edad, **extra}, follow=True)

    def responder(self, r, valor="no"):
        hecho = r.context["paso"]["pregunta"]["hecho"]
        return self.client.post(self.URL, {"accion": "responder", "hecho": hecho,
                                           "valor": valor}, follow=True)

    def test_pagina_inicial(self):
        r = self.client.get(self.URL)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Empezar entrevista")
        self.assertContains(r, '<option value="resfrio">')

    def test_iniciar_muestra_la_primera_pregunta(self):
        r = self.iniciar()
        self.assertFalse(r.context["paso"]["terminada"])
        self.assertContains(r, r.context["paso"]["pregunta"]["texto"])
        self.assertContains(r, "Pregunta 1")

    def test_responder_avanza(self):
        r = self.iniciar()
        primera = r.context["paso"]["pregunta"]["hecho"]
        r = self.responder(r)
        self.assertEqual(r.context["numero"], 2)
        self.assertNotEqual(r.context["paso"]["pregunta"]["hecho"], primera)
        self.assertGreater(r.context["avance"], 0)

    def test_respuesta_a_pregunta_vieja_se_ignora(self):
        self.iniciar()
        r = self.client.post(self.URL, {"accion": "responder", "hecho": "no_existe",
                                        "valor": "si"}, follow=True)
        self.assertEqual(r.context["numero"], 1)

    def test_reiniciar_vuelve_al_inicio(self):
        self.iniciar()
        r = self.client.post(self.URL, {"accion": "reiniciar"}, follow=True)
        self.assertIsNone(r.context["estado"])
        self.assertContains(r, "Empezar entrevista")

    def test_edad_invalida_no_inicia(self):
        r = self.iniciar(edad="200")
        self.assertIsNone(r.context["estado"])
        self.assertContains(r, "La edad debe ser")


class EntrevistaRecorridoTests(TestCase):
    URL = "/entrevista/"

    def recorrer(self, motivo, edad, valor="no"):
        r = self.client.post(self.URL, {"accion": "iniciar", "motivo": motivo, "edad": edad},
                             follow=True)
        for _ in range(60):
            if r.context["paso"]["terminada"]:
                return r
            hecho = r.context["paso"]["pregunta"]["hecho"]
            r = self.client.post(self.URL, {"accion": "responder", "hecho": hecho,
                                            "valor": valor}, follow=True)
        self.fail("La entrevista no terminó")

    def test_menu_tiene_enlace_a_la_entrevista(self):
        r = self.client.get(self.URL)
        self.assertContains(r, 'href="/entrevista/"')
        self.assertRegex(r.content.decode(), r'nav-link active" href="/entrevista/"')

    def test_resfrio_con_no_a_todo_termina_en_verde(self):
        r = self.recorrer("resfrio", "30")
        resultado = r.context["resultado"]
        self.assertEqual(resultado["prioridad"], "verde")
        self.assertEqual(resultado["especialidad"], "Medicina General")
        self.assertEqual(r.context["avance"], 100)
        self.assertContains(r, "Decisión del sistema experto")
        self.assertContains(r, "Verde · consulta externa")
        self.assertLessEqual(len(r.context["historial"]), 12)

    def test_coincide_con_clasificar(self):
        r = self.recorrer("resfrio", "30")
        esperado = clasificar(["resfrio"], 30)
        self.assertEqual(r.context["resultado"]["prioridad"], esperado["prioridad"])
        self.assertEqual(r.context["resultado"]["reglas"], esperado["reglas"])

    def test_si_a_todo_termina_en_rojo(self):
        r = self.recorrer("resfrio", "30", valor="si")
        self.assertEqual(r.context["resultado"]["prioridad"], "rojo")


class ProduccionTests(TestCase):
    """Con DEBUG apagado, como en el servidor."""

    def test_paginas_y_plotly_funcionan_sin_debug(self):
        from django.test import override_settings
        with override_settings(DEBUG=False):
            for url in ["/gestion/", "/triaje/", "/entrevista/", "/historial/"]:
                self.assertEqual(self.client.get(url).status_code, 200, url)
            r = self.client.get("/vendor/plotly.min.js")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r["Content-Type"], "application/javascript")

    def test_dominio_de_pythonanywhere_permitido(self):
        from django.conf import settings
        self.assertIn(".pythonanywhere.com", settings.ALLOWED_HOSTS)
        self.assertTrue(str(settings.STATIC_ROOT).endswith("staticfiles"))
