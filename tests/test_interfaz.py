import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from digitalizador.extraccion import NOMBRE_INVALIDO
from digitalizador.flujo import Configuracion, Flujo, firma
from digitalizador.interfaz import Ventana
from tests.test_flujo import PORTADA, crear_pdf


@unittest.skipUnless(sys.platform == "win32", "Prueba gráfica en Windows")
class RevisionInterfazTests(unittest.TestCase):
    def test_observacion_y_eliminar_desde_bandeja(self):
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal)
            entrada = raiz / "entrada"
            entrada.mkdir()
            for nombre in ("a.pdf", "b.pdf", "c.pdf"):
                crear_pdf(entrada / nombre)
            config = Configuracion(raiz, (entrada,), raiz / "expedientes", raiz / "bitacora.xlsx", espera=0)
            root = tk.Tk()
            errores = []
            with patch("digitalizador.interfaz.messagebox.showerror", side_effect=lambda t, m, **_: errores.append(m)), \
                 patch("digitalizador.interfaz.messagebox.askyesno", return_value=True):
                ventana = Ventana(root, config)

                def esperar(condicion):
                    limite = monotonic() + 20
                    while monotonic() < limite:
                        root.update()
                        if errores:
                            self.fail(errores[0])
                        if condicion():
                            return
                        sleep(0.05)
                    self.fail("La ventana no llegó al estado esperado.")

                try:
                    esperar(lambda: sum(f["estado"] == "revision" for f in ventana.filas.values()) == 2)
                    if ventana.alerta and ventana.alerta.winfo_exists():
                        ventana.alerta.destroy()
                    pendientes = [f["id"] for f in ventana.filas.values() if f["estado"] == "revision"]
                    ventana.filtrar("Requiere revisión")
                    ventana.lista.selection_set(pendientes[0])
                    ventana.revisar()
                    ventana.nota.set("Contrato firmado")
                    ventana.guardar_boton.invoke()
                    esperar(lambda: ventana.filas[pendientes[0]]["estado"] == "completado")
                    self.assertEqual(ventana.filas[pendientes[0]]["nota"], "Contrato firmado")
                    ventana.lista.selection_set(pendientes[1])
                    root.update()
                    ventana.retirar_boton.invoke()
                    esperar(lambda: ventana.filas[pendientes[1]]["estado"] == "descartado")
                    self.assertEqual(len(list(entrada.glob("*.pdf"))), 3)
                finally:
                    ventana.detener.set()
                    ventana.trabajador.join(timeout=5)
                    root.destroy()

    def test_boton_confirma_nombre_corto_y_sale_de_revision(self):
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal)
            entrada = raiz / "entrada"
            entrada.mkdir()
            original = entrada / "corto.pdf"
            crear_pdf(original, (PORTADA[0], "Nombre complete: Ana Molina", *PORTADA[2:]))
            respaldo = original.read_bytes()
            config = Configuracion(raiz, (entrada,), raiz / "expedientes", raiz / "bitacora.xlsx", espera=0.1)
            flujo = Flujo(config)
            try:
                flujo.recibir(original, firma(original))
                # Reproducir una fila pendiente guardada por la versión anterior.
                with flujo.db:
                    flujo.db.execute(
                        """UPDATE registros SET estado='revision', codigo='000042', nombre='complete: Ana Molina',
                           tipo='apertura', fecha='2026-12-05', cuenta='AHORROS', observacion=?""",
                        (NOMBRE_INVALIDO,),
                    )
            finally:
                flujo.close()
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
                    self.assertEqual(ventana.filas[id_pdf]["nombre"], "Ana Molina")
                    self.assertEqual(ventana.lista.get_children(), ())
                    self.assertEqual(original.read_bytes(), respaldo)
                finally:
                    ventana.detener.set()
                    ventana.trabajador.join(timeout=5)
                    root.destroy()
