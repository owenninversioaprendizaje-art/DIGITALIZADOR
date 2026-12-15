import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pymupdf
from openpyxl import Workbook, load_workbook

from digitalizador.bitacora import firma
from digitalizador.extraccion import Datos, extraer, interpretar
from digitalizador.flujo import Configuracion, Flujo


PORTADA = (
    "Codigo de afiliado: 000042",
    "Nombre y apellidos: Ana Maria Molina",
    "Tipo de registro: Apertura",
    "Fecha de registro: 05/12/2026",
    "Tipo de cuenta: Ahorro",
)


def crear_pdf(ruta, textos=PORTADA, imagen=False, columnas=False, segundo_codigo="000042", etiqueta_nombre="NOMBRE COMPLETO"):
    with pymupdf.open() as documento:
        portada = documento.new_page()
        if columnas:
            celdas = [
                (48, 90, "TIPO DE TRÁMITE", "APERTURA"),
                (220, 90, "FECHA DEL TRÁMITE", "09/12/2026"),
                (398, 90, "CÓDIGO DE AFILIADO", "000042"),
                (48, 170, etiqueta_nombre, "Ana María Molina"),
                (305, 170, "IDENTIDAD SIMULADA", "DEMO-ID-000042"),
                (48, 226, "NÚMERO DE AFILIADO", segundo_codigo),
                (220, 226, "TIPO DE PERSONA", "Natural"),
                (398, 226, "PAÍS", "Honduras"),
                (48, 287, "TRÁMITE SOLICITADO", "APERTURA"),
                (220, 287, "PRODUCTO", "AHORRO"),
            ]
            for x, y, etiqueta, valor in celdas:
                portada.insert_text((x, y), etiqueta, fontsize=10, fontname="hebo")
                portada.insert_text((x, y + 18), valor, fontsize=13)
        else:
            for fila, texto in enumerate(textos):
                portada.insert_text((55, 80 + fila * 32), texto, fontsize=18)
        documento.new_page().insert_text((55, 80), "Anexo del expediente")
        if imagen:
            pixmap = documento[0].get_pixmap(matrix=pymupdf.Matrix(2, 2))
            with pymupdf.open() as escaneo:
                pagina = escaneo.new_page()
                pagina.insert_image(pagina.rect, pixmap=pixmap)
                escaneo.insert_pdf(documento, from_page=1)
                escaneo.save(ruta)
        else:
            documento.save(ruta)


class FlujoTests(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        raiz = Path(temporal.name)
        self.config = Configuracion(raiz, (raiz / "escáner-a", raiz / "escáner-b"),
                                    raiz / "expedientes", raiz / "control" / "bitacora.xlsx", espera=0)
        self.flujo = Flujo(self.config)
        self.addCleanup(lambda: self.flujo.close())

    def escanear(self, nombre, textos=PORTADA, entrada=0):
        ruta = self.config.entradas[entrada] / nombre
        crear_pdf(ruta, textos)
        return ruta

    def procesar(self):
        for _ in range(2):
            self.flujo.proximo_excel = 0
            self.flujo.tick()

    def bitacora(self):
        with self.config.excel.open("rb") as archivo:
            libro = load_workbook(archivo)
            try:
                return list(libro.active.values)
            finally:
                libro.close()

    def test_cinco_pdf_con_rutas_personalizadas_guardadas(self):
        entrada = self.config.raiz / "PDF de prueba"
        entrada.mkdir()
        destino = self.config.raiz / "Archivo y Excel"
        self.flujo.configurar_rutas([entrada], destino)
        self.flujo.close()
        self.flujo = Flujo(self.config)
        self.assertEqual(self.flujo.config.entradas, (entrada.resolve(),))
        self.assertEqual(self.flujo.config.expedientes, destino.resolve())
        for codigo in range(51, 56):
            crear_pdf(entrada / f"{codigo}.pdf", (f"Código de afiliado: {codigo:06}", *PORTADA[1:]))
        self.procesar()
        filas = self.flujo.registros()
        self.assertEqual(len(filas), 5)
        self.assertTrue(all(fila["estado"] == "completado" for fila in filas))
        self.assertEqual(len(list(destino.glob("*/*/*.pdf"))), 5)
        self.assertFalse(self.config.excel.exists())
        with (destino / "bitacora.xlsx").open("rb") as archivo:
            libro = load_workbook(archivo, read_only=True)
            try:
                self.assertEqual([fila[0] for fila in list(libro.active.values)[1:]],
                                 [f"{x:06}" for x in range(51, 56)])
            finally:
                libro.close()

    def test_rechaza_destino_dentro_de_entrada(self):
        entrada = self.config.entradas[0]
        with self.assertRaisesRegex(ValueError, "independientes"):
            self.flujo.configurar_rutas([entrada], entrada / "Archivo")
        self.assertEqual(self.flujo.config, self.config)

    def test_impide_cambiar_destino_con_excel_pendiente(self):
        self.escanear("pendiente.pdf")
        with patch("digitalizador.flujo.registrar", side_effect=PermissionError):
            self.procesar()
        with self.assertRaisesRegex(ValueError, "pendientes"):
            self.flujo.configurar_rutas([self.config.entradas[0]], self.config.raiz / "Salida")
        self.assertEqual(self.flujo.config, self.config)

    def test_portada_en_columnas_con_dos_codigos_iguales(self):
        ruta = self.config.raiz / "columnas.pdf"
        crear_pdf(ruta, columnas=True)
        lectura = extraer(ruta, "tesseract", "eng", 75)
        self.assertEqual(lectura.fuente, "Texto PDF")
        self.assertEqual(lectura.observaciones, ())
        self.assertEqual(lectura.datos, Datos("000042", "Ana María Molina", "apertura", "2026-12-09", "AHORROS"))

    def test_codigos_distintos_en_columnas_requieren_revision(self):
        ruta = self.config.entradas[0] / "conflicto.pdf"
        crear_pdf(ruta, columnas=True, segundo_codigo="000142")
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        self.assertIn("valores distintos para codigo", fila["observacion"])
        self.assertFalse(self.config.excel.exists())

    def test_releer_expediente_actualiza_campos_y_conserva_revision(self):
        ruta = self.config.entradas[0] / "columnas.pdf"
        crear_pdf(ruta, columnas=True)
        self.flujo.config = replace(self.config, aprobar_manualmente=True)
        self.procesar()
        anterior, = self.flujo.registros()
        self.flujo.db.execute("UPDATE registros SET codigo = '' WHERE id = ?", (anterior["id"],))
        self.flujo.releer(anterior["id"])
        fila, = self.flujo.registros()
        self.assertEqual(fila["codigo"], "000042")
        self.assertEqual(fila["estado"], "revision")
        self.assertFalse(self.config.excel.exists())

    def test_palabras_y_campos_extra_persisten(self):
        palabras = {"nombre": ["Socio titular"], "Tipo de cuenta": ["Producto"]}
        self.flujo.configurar_palabras(palabras)
        self.flujo.close()
        self.flujo = Flujo(self.config)
        self.assertEqual(self.flujo.palabras, {"nombre": ["Socio titular"], "cuenta": ["Producto"]})
        ruta = self.config.entradas[0] / "personalizada.pdf"
        crear_pdf(ruta, columnas=True, etiqueta_nombre="SOCIO TITULAR")
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "completado")
        self.assertEqual(fila["nombre"], "Ana María Molina")
        self.assertEqual(fila["cuenta"], "AHORROS")
        self.assertEqual(self.bitacora()[1:], [("000042", "Ana María Molina")])

    def test_etiquetas_duplicadas_dejan_configuracion_anterior(self):
        anterior = self.flujo.palabras
        with self.assertRaisesRegex(ValueError, "más de un campo"):
            self.flujo.configurar_palabras({"nombre": ["Titular"], "Extra": ["TITULAR"]})
        self.assertEqual(self.flujo.palabras, anterior)

    def test_ambas_entradas_un_expediente_y_una_fila(self):
        respaldo = self.escanear("apertura.pdf").read_bytes()
        self.escanear("credito.pdf", (*PORTADA[:2], "Tipo de registro: Apertura", PORTADA[3], "Tipo de cuenta: Crédito"), entrada=1)
        self.procesar()
        self.assertEqual({fila["estado"] for fila in self.flujo.registros()}, {"completado"})
        afiliado = self.config.expedientes / "000042 - Ana Maria Molina"
        self.assertEqual({ruta.name for ruta in afiliado.iterdir()}, {"AHORROS", "APORTACIONES", "CREDITOS"})
        self.assertEqual(next((afiliado / "AHORROS").iterdir()).read_bytes(), respaldo)
        self.assertTrue(list((afiliado / "CREDITOS").glob("*.pdf")))
        self.assertEqual(self.bitacora(), [
            ("Código de afiliado", "Nombre y apellidos"), ("000042", "Ana Maria Molina"),
        ])
        repetido = self.config.entradas[1] / "repetido.pdf"
        repetido.write_bytes(respaldo)
        self.procesar()
        self.assertEqual(repetido.read_bytes(), respaldo)
        self.assertEqual(len(self.flujo.registros()), 3)
        self.assertEqual(self.flujo.registros()[0]["estado"], "revision")

    def test_revision_y_correccion(self):
        self.escanear("incompleto.pdf", (*PORTADA[:2], "Fecha: 31/02/2026"))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        self.assertTrue(self.flujo.ruta_revision(fila["id"]).exists())
        self.assertFalse(self.config.excel.exists())
        with self.assertRaises(ValueError):
            self.flujo.corregir(fila["id"], Datos("000042", "Ana Maria Molina", "actualizacion", "31/02/2026", "APORTACIONES"))
        self.flujo.corregir(fila["id"], Datos("000042", "Ana Maria Molina", "actualizacion", "06/12/2026", "APORTACIONES"))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "completado")
        self.assertEqual(Path(fila["destino"]).parent.name, "APORTACIONES")

    def test_pendiente_excel_se_recupera_al_reiniciar(self):
        self.escanear("apertura.pdf")
        self.config.excel.parent.mkdir()
        bloqueo = self.config.excel.with_name("~$" + self.config.excel.name)
        bloqueo.touch()
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "excel")
        self.assertTrue(Path(fila["destino"]).is_file())
        self.flujo.close()
        self.flujo = Flujo(self.config)
        bloqueo.unlink()
        self.procesar()
        self.assertEqual(self.flujo.registros()[0]["estado"], "completado")

    def test_conflicto_de_nombre_en_mismo_ciclo(self):
        self.escanear("ana.pdf")
        self.escanear("otra.pdf", (PORTADA[0], "Nombre y apellidos: Otra Persona", *PORTADA[2:]), entrada=1)
        self.procesar()
        self.assertEqual({fila["estado"] for fila in self.flujo.registros()}, {"revision", "completado"})
        self.assertEqual(len([p for p in self.config.expedientes.iterdir() if not p.name.startswith(".")]), 1)

    def test_etiqueta_nombre_complete_no_se_incorpora_al_nombre(self):
        ruta = self.config.entradas[0] / "etiqueta.pdf"
        crear_pdf(ruta, (PORTADA[0], "Nombre complete: ANA MOLINA", *PORTADA[2:]))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        self.assertEqual(fila["nombre"], "ANA MOLINA")
        self.assertIn("un solo nombre y un apellido", fila["observacion"])
        self.flujo.corregir(fila["id"], Datos("000042", "complete: ANA MOLINA", "Apertura", "05/12/2026", "Ahorros"))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "completado")
        self.assertEqual(fila["nombre"], "ANA MOLINA")
        self.assertEqual(Path(fila["destino"]).name, "000042 - ANA MOLINA - APERTURA - 2026-12-05.pdf")
        self.assertEqual(self.bitacora()[1:], [("000042", "ANA MOLINA")])

    def test_nombre_corto_se_archiva_al_confirmar_y_preserva_original(self):
        original = self.escanear("corto.pdf", ("Código de cliente: 000042", "Nombre completo: Ana Molina", *PORTADA[2:]))
        respaldo = original.read_bytes()
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        self.assertIn("un solo nombre y un apellido", fila["observacion"])
        self.flujo.corregir(fila["id"], Datos("000042", "Ana Molina", "Apertura", "05/12/2026", "Ahorros"))
        self.procesar()
        fila, = self.flujo.registros()
        destino = Path(fila["destino"])
        self.assertEqual(fila["estado"], "completado")
        self.assertEqual(destino.parent.name, "AHORROS")
        self.assertEqual(destino.name, "000042 - Ana Molina - APERTURA - 2026-12-05.pdf")
        self.assertEqual(original.read_bytes(), respaldo)
        self.assertEqual(destino.read_bytes(), respaldo)
        self.assertEqual(self.bitacora()[1:], [("000042", "Ana Molina")])
        self.flujo.close()
        self.flujo = Flujo(self.config)
        self.procesar()
        self.assertEqual(len(self.flujo.registros()), 1)

    def test_dos_pdf_mismo_nombre_final_no_se_sobrescriben(self):
        primero = self.escanear("primero.pdf")
        with pymupdf.open(primero) as original:
            original.new_page().insert_text((55, 80), "Anexo distinto")
            segundo = primero.with_name("segundo.pdf")
            original.save(segundo)
        originales = {primero.read_bytes(), segundo.read_bytes()}
        self.procesar()
        revision = next(f for f in self.flujo.registros() if f["estado"] == "revision")
        datos = Datos("000042", "Ana Maria Molina", "apertura", "05/12/2026", "AHORROS")
        with self.assertRaisesRegex(ValueError, "observación"):
            self.flujo.corregir(revision["id"], datos)
        self.flujo.corregir(revision["id"], datos, "Anexo de autorización")
        self.procesar()
        archivos = list((self.config.expedientes / "000042 - Ana Maria Molina" / "AHORROS").glob("*.pdf"))
        self.assertEqual({archivo.read_bytes() for archivo in archivos}, originales)
        self.assertEqual(len(archivos), 2)
        self.assertIn("000042 - Ana Maria Molina - APERTURA - 2026-12-05.pdf", {a.name for a in archivos})
        self.assertEqual([f["estado"] for f in self.flujo.registros()], ["completado", "completado"])
        self.assertTrue(primero.exists() and segundo.exists())

    def test_credito_sin_accion_requiere_revision(self):
        self.escanear("credito.pdf", (*PORTADA[:2], "Tipo de trámite: Crédito", PORTADA[3], "Tipo de cuenta: Crédito"))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        self.assertEqual(fila["cuenta"], "CREDITOS")
        self.assertIn("Seleccione Apertura o Actualización", fila["observacion"])

    def test_preserva_libro_existente(self):
        libro = Workbook()
        libro.active.append(["Nombre completo", "Otra columna", "Código"])
        libro.active.append(["Persona Anterior", "=1+1", "000017"])
        self.config.excel.parent.mkdir()
        libro.save(self.config.excel)
        libro.close()
        self.escanear("apertura.pdf")
        self.procesar()
        self.assertEqual(self.bitacora()[1:], [
            ("Persona Anterior", "=1+1", "000017"), ("Ana Maria Molina", None, "000042"),
        ])

    def test_pdf_invalido_eliminado_de_revision_con_original_intacto(self):
        ruta = self.config.entradas[0] / "danado.pdf"
        ruta.write_bytes(b"%PDF-1.7\n%%EOF\n")
        self.flujo.recibir(ruta, firma(ruta))
        self.procesar()
        fila, = self.flujo.registros()
        self.assertEqual(fila["estado"], "revision")
        with self.assertRaisesRegex(ValueError, "Vuelva a escanear"):
            self.flujo.corregir(fila["id"], Datos("000042", "Ana Maria Molina", "apertura", "06/12/2026", "AHORROS"))
        self.flujo.descartar(fila["id"])
        self.assertEqual(self.flujo.registros()[0]["estado"], "descartado")
        self.assertFalse(self.flujo.ruta_revision(fila["id"]).exists())
        self.assertTrue(ruta.exists())
        self.procesar()
        self.assertEqual(len(self.flujo.registros()), 1)

    def test_lote_duplicados_iguales_y_observaciones(self):
        primero = self.escanear("primero.pdf")
        for nombre in ("copia.pdf", "otra.pdf"):
            (self.config.entradas[0] / nombre).write_bytes(primero.read_bytes())
        self.escanear("distinto.pdf", ("Código de afiliado: 000043", *PORTADA[1:]))
        self.procesar()
        filas = self.flujo.registros()
        self.assertEqual(sum(f["estado"] == "completado" for f in filas), 2)
        pendientes = [f for f in filas if f["estado"] == "revision"]
        self.assertEqual(len(pendientes), 2)
        datos = Datos("000042", "Ana Maria Molina", "apertura", "05/12/2026", "AHORROS")
        self.flujo.corregir(pendientes[0]["id"], datos, "Contrato firmado")
        with self.assertRaisesRegex(ValueError, "observación"):
            self.flujo.corregir(pendientes[1]["id"], datos, " contrato   FIRMADO ")
        self.flujo.corregir(pendientes[1]["id"], datos, "Documento de identidad")
        self.procesar()
        self.assertTrue(all(f["estado"] == "completado" for f in self.flujo.registros()))
        self.assertEqual(len(list((self.config.expedientes / "000042 - Ana Maria Molina" / "AHORROS").glob("*.pdf"))), 3)
        self.assertEqual(len(self.bitacora()), 3)
        self.assertTrue(all(p.exists() for p in (primero, self.config.entradas[0] / "copia.pdf")))

    def test_error_inesperado_de_lectura_no_detiene_lote(self):
        self.escanear("malo.pdf")
        self.escanear("bueno.pdf", ("Código de afiliado: 000043", *PORTADA[1:]))
        leer = self.flujo.leer

        def fallar_uno(id_pdf):
            fila = self.flujo.db.execute("SELECT archivo FROM registros WHERE id=?", (id_pdf,)).fetchone()
            if fila["archivo"] == "malo.pdf":
                raise RuntimeError("fallo simulado")
            return leer(id_pdf)

        avisos = []
        self.flujo.notificar = avisos.append
        with patch.object(self.flujo, "leer", side_effect=fallar_uno):
            self.procesar()
        self.assertEqual({f["archivo"]: f["estado"] for f in self.flujo.registros()},
                         {"malo.pdf": "revision", "bueno.pdf": "completado"})
        self.assertEqual(len(avisos), 1)

    def test_dos_estaciones_comparten_deteccion_de_duplicados(self):
        self.escanear("primero.pdf")
        self.procesar()
        raiz = self.config.raiz / "segunda-pc"
        config = Configuracion(raiz, (raiz / "entrada",), self.config.expedientes, self.config.excel, espera=0)
        segundo = Flujo(config)
        try:
            crear_pdf(config.entradas[0] / "segundo.pdf")
            segundo.tick()
            segundo.tick()
            fila, = segundo.registros()
            self.assertEqual(fila["estado"], "revision")
            datos = Datos("000042", "Ana Maria Molina", "apertura", "05/12/2026", "AHORROS")
            with self.assertRaisesRegex(ValueError, "observación"):
                segundo.corregir(fila["id"], datos)
            segundo.corregir(fila["id"], datos, "Contrato adicional")
            segundo.proximo_excel = 0
            segundo.tick()
            self.assertEqual(segundo.registros()[0]["estado"], "completado")
            self.assertEqual(segundo.registros()[0]["nota"], "Contrato adicional")
            self.assertEqual(len(list((config.expedientes / "000042 - Ana Maria Molina" / "AHORROS").glob("*.pdf"))), 2)
        finally:
            segundo.close()

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract no está instalado")
    def test_ocr_real_solo_portada(self):
        ruta = self.config.raiz / "imagen.pdf"
        crear_pdf(ruta, imagen=True)
        lectura = extraer(ruta, "tesseract", "eng", 75)
        self.assertEqual(lectura.fuente, "OCR")
        self.assertEqual(lectura.observaciones, ())
        self.assertEqual(lectura.datos, Datos("000042", "Ana Maria Molina", "apertura", "2026-12-05", "AHORROS"))

    def test_confianza_baja_y_fecha_ambigua(self):
        portada = [(texto, 100) for texto in PORTADA]
        portada[0] = (PORTADA[0], 60)
        lectura = interpretar([*portada, ("Fecha de trámite: 14/12/2026", 95)], "OCR", 75)
        self.assertIn("Lectura OCR de baja confianza en codigo.", lectura.observaciones)
        self.assertIn("Se detectaron valores distintos para fecha.", lectura.observaciones)

    def test_segunda_instancia_local(self):
        with self.assertRaisesRegex(ValueError, "Ya hay una instancia"):
            Flujo(self.config)

    def test_piloto_pide_confirmar_portada_completa(self):
        self.flujo.close()
        self.flujo = Flujo(replace(self.config, aprobar_manualmente=True))
        self.escanear("apertura.pdf")
        self.procesar()
        self.assertEqual(self.flujo.registros()[0]["estado"], "revision")
        self.assertFalse(self.config.excel.exists())

    def test_reintento_al_fallar_escritura(self):
        self.escanear("apertura.pdf")
        with patch("digitalizador.flujo.registrar", side_effect=PermissionError):
            self.procesar()
        self.assertEqual(self.flujo.registros()[0]["estado"], "excel")
        self.procesar()
        self.assertEqual(len(self.bitacora()), 2)


if __name__ == "__main__":
    unittest.main()
