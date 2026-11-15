from django.test import TestCase

from .escenarios import ESCENARIOS, comparar_escenarios
from .models import Paciente, Simulacion
from .servicios import (atender_siguiente, cola_de_espera, finalizar_atencion,
                        guardar_simulacion, registrar_paciente, resumen_cola,
                        tiempo_promedio_espera)
from .simulacion import ejecutar_simulacion
from .sistema_experto import clasificar
from .templatetags.formato import cambio_vs_base, con_horas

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
            self.assertContains(r, "Proyecto Integrador · 8vo semestre")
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

    def test_triaje_conserva_lo_marcado(self):
        r = self.client.post("/triaje/", {"sintomas": ["resfrio"], "edad": "70"})
        self.assertRegex(r.content.decode(), r'value="resfrio"\s+id="s-resfrio"\s+checked')
        self.assertContains(r, "Amarillo · urgencia")
