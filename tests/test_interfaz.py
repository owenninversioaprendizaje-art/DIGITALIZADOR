import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from digitalizador.flujo import Configuracion
from digitalizador.interfaz import Ventana
from tests.test_flujo import PORTADA, crear_pdf


@unittest.skipUnless(sys.platform == "win32", "Prueba gráfica en Windows")
class RevisionInterfazTests(unittest.TestCase):
    def test_boton_confirma_nombre_corto_y_sale_de_revision(self):
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal)
            entrada = raiz / "entrada"
            entrada.mkdir()
            original = entrada / "corto.pdf"
            crear_pdf(original, (PORTADA[0], "Nombre completo: Ana Molina", *PORTADA[2:]))
            respaldo = original.read_bytes()
            config = Configuracion(raiz, (entrada,), raiz / "expedientes", raiz / "bitacora.xlsx", espera=0.1)
            root = tk.Tk()
            errores = []
            with patch("digitalizador.interfaz.messagebox.showerror", side_effect=lambda t, m, **_: errores.append(m)):
                ventana = Ventana(root, config)

                def esperar(condicion):
                    limite = monotonic() + 14
                    while monotonic() < limite:
                        root.update()
                        if errores:
                            self.fail(errores[0])
                        if condicion():
                            return
                        sleep(0.05)
                    self.fail("La ventana no llegó al estado esperado.")

                try:
                    esperar(lambda: any(f["estado"] == "revision" for f in ventana.filas.values()))
                    id_pdf = next(iter(ventana.filas))
                    ventana.alerta.destroy()
                    ventana.filtrar("Requiere revisión")
                    ventana.lista.selection_set(id_pdf)
                    ventana.revisar()
                    self.assertTrue(ventana.editor.winfo_exists())
                    ventana.guardar_boton.invoke()
                    esperar(lambda: ventana.filas[id_pdf]["estado"] == "completado")
                    self.assertFalse(ventana.editor.winfo_exists())
                    self.assertEqual(ventana.lista.get_children(), ())
                    self.assertEqual(original.read_bytes(), respaldo)
                finally:
                    ventana.detener.set()
                    ventana.trabajador.join(timeout=5)
                    root.destroy()
