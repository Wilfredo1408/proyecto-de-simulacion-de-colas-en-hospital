from django.test import TestCase

from .escenarios import ESCENARIOS, comparar_escenarios
from .simulacion import ejecutar_simulacion
from .sistema_experto import clasificar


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