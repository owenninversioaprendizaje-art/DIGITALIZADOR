import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import pymupdf

from .extraccion import CATEGORIAS, Datos, abrir_pdf
from .flujo import Flujo


ESTADOS = {
    "recibido": "Recibido", "revision": "Requiere revisión", "archivar": "Por archivar",
    "excel": "Excel pendiente", "completado": "Completado", "descartado": "Retirado",
}


def procesar(config, ordenes, eventos, detener):
    try:
        flujo = Flujo(config)
    except Exception as error:
        eventos.put(("inicio", str(error)))
        return
    try:
        while not detener.is_set():
            while not ordenes.empty():
                accion, id_pdf, datos = ordenes.get_nowait()
                try:
                    if accion == "guardar":
                        flujo.corregir(id_pdf, datos)
                        eventos.put(("guardado", id_pdf))
                    elif accion == "releer":
                        flujo.releer(id_pdf)
                        eventos.put(("pantalla", (flujo.registros(), flujo.aviso)))
                        eventos.put(("releido", None))
                    else:
                        flujo.descartar(id_pdf)
                except (OSError, ValueError) as error:
                    eventos.put(("error", str(error)))
            try:
                flujo.tick()
                eventos.put(("pantalla", (flujo.registros(), flujo.aviso)))
            except Exception as error:
                eventos.put(("estado", f"Procesamiento interrumpido. {error}"))
            detener.wait(1)
    finally:
        flujo.close()


class Ventana:
    def __init__(self, root, config):
        self.root, self.config = root, config
        self.detener = threading.Event()
        self.ordenes, self.eventos = queue.Queue(), queue.Queue()
        self.filas, self.notificados = {}, set()
        self.editor = self.alerta = None
        self.filtro = tk.StringVar(value="Todos")
        self.estado = tk.StringVar(value="Iniciando…")
        self.resumen = tk.StringVar()
        self.detalle = tk.StringVar()
        root.title("Digitalizador · Cooperativa Talanga")
        root.geometry("1030x630")
        root.minsize(800, 510)
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Digitalizador de expedientes", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        modo = "Piloto · confirmación manual" if config.aprobar_manualmente else "Clasificación automática"
        ttk.Label(panel, text=f"{modo}   |   Entradas vigiladas: {len(config.entradas)}").pack(anchor="w", pady=(5, 15))
        ttk.Label(panel, textvariable=self.resumen).pack(anchor="w")
        controles = ttk.Frame(panel)
        controles.pack(fill="x", pady=8)
        filtros = ("Todos", "Requiere revisión", "Excel pendiente", "Completado", "Retirado")
        filtro = ttk.Combobox(controles, state="readonly", values=filtros, textvariable=self.filtro)
        filtro.pack(side="left")
        filtro.bind("<<ComboboxSelected>>", lambda _: self.refrescar())
        ttk.Button(controles, text="Abrir bitácora", command=lambda: self.abrir(config.excel)).pack(side="right")
        cuadro = ttk.Frame(panel)
        cuadro.pack(fill="both", expand=True)
        columnas = ("archivo", "codigo", "tipo", "fecha", "estado")
        self.lista = ttk.Treeview(cuadro, columns=columnas, show="headings", selectmode="browse")
        for columna, titulo, ancho in zip(columnas, ("PDF recibido", "Código", "Tipo", "Fecha", "Estado"),
                                         (260, 95, 110, 95, 145)):
            self.lista.heading(columna, text=titulo)
            self.lista.column(columna, width=ancho, stretch=columna == "archivo")
        scroll = ttk.Scrollbar(cuadro, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=scroll.set)
        self.lista.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.lista.bind("<<TreeviewSelect>>", lambda _: self.actualizar_seleccion())
        self.lista.bind("<Double-1>", lambda _: self.revisar())
        acciones = ttk.Frame(panel)
        acciones.pack(fill="x", pady=(10, 5))
        self.revisar_boton = ttk.Button(acciones, text="Revisar datos", command=self.revisar, state="disabled")
        self.revisar_boton.pack(side="left")
        self.releer_boton = ttk.Button(acciones, text="Volver a leer", command=self.releer, state="disabled")
        self.releer_boton.pack(side="left", padx=(8, 0))
        self.pdf_boton = ttk.Button(acciones, text="Abrir PDF", command=self.abrir_seleccion, state="disabled")
        self.pdf_boton.pack(side="left", padx=8)
        self.retirar_boton = ttk.Button(acciones, text="Retirar de revisión", command=self.retirar, state="disabled")
        self.retirar_boton.pack(side="right")
        ttk.Label(panel, textvariable=self.detalle, wraplength=750).pack(anchor="w")
        ttk.Separator(panel).pack(fill="x", pady=7)
        ttk.Label(panel, textvariable=self.estado, wraplength=750).pack(anchor="w")
        self.trabajador = threading.Thread(target=procesar, args=(config, self.ordenes, self.eventos, self.detener))
        self.trabajador.start()
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        root.after(250, self.recibir_eventos)

    def seleccion(self):
        claves = self.lista.selection()
        return self.filas.get(claves[0]) if claves else None

    def refrescar(self):
        seleccion = self.lista.selection()
        visibles = {clave: fila for clave, fila in self.filas.items()
                    if self.filtro.get() in ("Todos", ESTADOS[fila["estado"]])}
        for clave in self.lista.get_children():
            if clave not in visibles:
                self.lista.delete(clave)
        for indice, (clave, fila) in enumerate(visibles.items()):
            valores = (fila["archivo"], fila["codigo"], CATEGORIAS.get(fila["tipo"], ""),
                       fila["fecha"], ESTADOS[fila["estado"]])
            if self.lista.exists(clave):
                self.lista.item(clave, values=valores)
                if self.lista.index(clave) != indice:
                    self.lista.move(clave, "", indice)
            else:
                self.lista.insert("", indice, iid=clave, values=valores)
        if seleccion and seleccion[0] in visibles and self.lista.selection() != seleccion:
            self.lista.selection_set(seleccion[0])
        self.actualizar_seleccion()

    def actualizar_seleccion(self):
        fila = self.seleccion()
        modo = "normal" if fila and fila["estado"] == "revision" else "disabled"
        self.revisar_boton.configure(state=modo)
        self.releer_boton.configure(state=modo)
        self.retirar_boton.configure(state=modo)
        self.pdf_boton.configure(state="normal" if fila else "disabled")
        self.detalle.set(fila["observacion"] if fila else "")

    def ruta(self, fila):
        return Path(fila["destino"]) if fila["destino"] else self.config.raiz / "revision" / (fila["id"] + ".pdf")

    def abrir(self, ruta):
        try:
            if not ruta.is_file():
                raise OSError("El archivo todavía no está disponible.")
            if sys.platform == "win32":
                os.startfile(ruta)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(ruta)])
        except OSError as error:
            messagebox.showerror("Abrir archivo", str(error), parent=self.root)

    def abrir_seleccion(self):
        fila = self.seleccion()
        if fila:
            self.abrir(self.ruta(fila))

    def releer(self):
        fila = self.seleccion()
        if fila and fila["estado"] == "revision":
            if self.editor and self.editor.winfo_exists():
                self.editor.lift()
                return
            self.releer_boton.configure(state="disabled")
            self.ordenes.put(("releer", fila["id"], None))

    def retirar(self):
        fila = self.seleccion()
        if fila and messagebox.askyesno("Retirar de revisión", "¿Retirar el registro? El PDF queda disponible en Retirado.",
                                       parent=self.root):
            self.ordenes.put(("retirar", fila["id"], None))

    def revisar(self):
        fila = self.seleccion()
        if not fila or fila["estado"] != "revision":
            return
        if self.editor and self.editor.winfo_exists():
            self.editor.lift()
            return
        self.editor = tk.Toplevel(self.root)
        self.editor.title("Revisar expediente")
        self.editor.transient(self.root)
        panel = ttk.Frame(self.editor, padding=18)
        panel.pack(fill="both", expand=True)
        form = ttk.Frame(panel)
        form.pack(side="left", fill="both", expand=True)
        ttk.Label(form, text=fila["archivo"], font=("Segoe UI", 12, "bold"), wraplength=320).pack(anchor="w")
        ttk.Label(form, text=fila["observacion"], wraplength=320).pack(anchor="w", pady=(5, 10))
        variables = {}
        for campo, titulo in (("codigo", "Código de afiliado"), ("nombre", "Nombre y apellidos"),
                              ("tipo", "Tipo de registro"), ("fecha", "Fecha · DD/MM/AAAA")):
            valor = CATEGORIAS.get(fila[campo], "") if campo == "tipo" else fila[campo]
            variable = variables[campo] = tk.StringVar(value=valor)
            ttk.Label(form, text=titulo).pack(anchor="w")
            if campo == "tipo":
                ttk.Combobox(form, textvariable=variable, values=list(CATEGORIAS.values()), state="readonly").pack(fill="x", pady=(0, 5))
            else:
                ttk.Entry(form, textvariable=variable, width=38).pack(fill="x", pady=(0, 5))
        ttk.Button(form, text="Abrir PDF completo", command=lambda: self.abrir(self.ruta(fila))).pack(anchor="w", pady=6)
        self.id_edicion = fila["id"]

        def guardar():
            self.guardar_boton.configure(state="disabled")
            datos = Datos(**{campo: variable.get() for campo, variable in variables.items()})
            self.ordenes.put(("guardar", fila["id"], datos))

        self.guardar_boton = ttk.Button(form, text="Confirmar y archivar", command=guardar)
        self.guardar_boton.pack(anchor="w")
        try:
            with abrir_pdf(self.ruta(fila)) as pdf:
                pagina = pdf[0]
                escala = min(360 / pagina.rect.width, 500 / pagina.rect.height)
                imagen = pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala))
                self.miniatura = tk.PhotoImage(data=imagen.tobytes("ppm"), format="PPM")
            ttk.Label(panel, image=self.miniatura).pack(side="right", padx=(18, 0))
        except (ValueError, RuntimeError, OSError, tk.TclError):
            pass

    def recibir_eventos(self):
        while not self.eventos.empty():
            evento, datos = self.eventos.get_nowait()
            if evento == "pantalla":
                filas, aviso = datos
                actual = {fila["id"]: fila for fila in filas}
                if actual != self.filas:
                    self.filas = actual
                    self.refrescar()
                revision = {fila["id"] for fila in filas if fila["estado"] == "revision"}
                excel = [fila for fila in filas if fila["estado"] == "excel"]
                terminados = sum(fila["estado"] == "completado" for fila in filas)
                self.resumen.set(f"En revisión: {len(revision)}     Excel pendiente: {len(excel)}     Completados: {terminados}")
                pendiente = next((fila["observacion"] for fila in excel if fila["observacion"]), "")
                self.estado.set(aviso or pendiente or "Vigilando las carpetas de entrada.")
                nuevas = revision - self.notificados
                self.notificados = revision
                if nuevas:
                    self.alertar(len(nuevas))
            elif evento == "guardado":
                if self.editor and self.editor.winfo_exists() and datos == self.id_edicion:
                    self.editor.destroy()
            elif evento == "releido":
                self.actualizar_seleccion()
                messagebox.showinfo("Volver a leer", "Lectura terminada. Abra Revisar datos para comprobar los campos.",
                                    parent=self.root)
            elif evento == "error":
                self.actualizar_seleccion()
                padre = self.editor if self.editor and self.editor.winfo_exists() else self.root
                if padre == self.editor:
                    self.guardar_boton.configure(state="normal")
                messagebox.showerror("Revisar expediente", datos, parent=padre)
            else:
                self.estado.set(datos)
                if evento == "inicio":
                    messagebox.showerror("Iniciar Digitalizador", datos, parent=self.root)
        if not self.detener.is_set():
            self.root.after(250, self.recibir_eventos)

    def alertar(self, cantidad):
        if self.alerta and self.alerta.winfo_exists():
            self.cantidad += cantidad
            self.alerta.lift()
        else:
            self.alerta = tk.Toplevel(self.root)
            self.alerta.title("Expedientes para revisión")
            self.alerta.transient(self.root)
            panel = ttk.Frame(self.alerta, padding=18)
            panel.pack()
            self.cantidad = cantidad
            self.mensaje = tk.StringVar()
            ttk.Label(panel, textvariable=self.mensaje).pack(pady=(0, 8))

            def ver_revision():
                self.filtro.set("Requiere revisión")
                self.refrescar()
                self.alerta.destroy()

            ttk.Button(panel, text="Ver bandeja de revisión", command=ver_revision).pack()
        self.mensaje.set(f"PDF nuevos en la bandeja de revisión: {self.cantidad}.")

    def cerrar(self):
        self.detener.set()
        self.root.withdraw()
        self.esperar_cierre()

    def esperar_cierre(self):
        if self.trabajador.is_alive():
            self.root.after(150, self.esperar_cierre)
        else:
            self.root.destroy()


def ejecutar(config, diagnostico=None):
    entradas = (
        {ruta.name for entrada in config.entradas for ruta in entrada.glob("*.pdf")}
        if diagnostico else set()
    )
    root = tk.Tk()
    ventana = Ventana(root, config)
    if diagnostico:
        def comprobar():
            completados = {fila["archivo"] for fila in ventana.filas.values() if fila["estado"] == "completado"}
            if ventana.estado.get().startswith("Vigilando") and entradas <= completados:
                diagnostico.write_text("OK\n", encoding="utf-8")
                ventana.cerrar()
            else:
                root.after(200, comprobar)

        root.after(200, comprobar)
    root.mainloop()
