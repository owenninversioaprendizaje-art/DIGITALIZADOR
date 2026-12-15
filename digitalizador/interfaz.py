import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import pymupdf

from .extraccion import ACCIONES, CUENTAS, NOMBRE_CORTO, NOMBRE_INVALIDO, Datos, abrir_pdf, validar
from .flujo import Flujo, adicionales_sin_cuenta, datos_expediente
from .pantalla_palabras import PantallaPalabras
from .pantalla_rutas import PantallaRutas


ESTADOS = {
    "recibido": "Recibido", "revision": "Requiere revisión", "archivar": "Por archivar",
    "excel": "Excel pendiente", "completado": "Completado", "descartado": "Retirado",
}


def procesar(config, ordenes, eventos, detener, diagnostico):
    try:
        flujo = Flujo(config, notificar=lambda id_pdf: eventos.put(("revision_nueva", dict(
            flujo.db.execute("SELECT * FROM registros WHERE id=?", (id_pdf,)).fetchone()
        ))))
    except Exception as error:
        eventos.put(("inicio", str(error)))
        return
    eventos.put(("palabras", flujo.palabras))
    eventos.put(("rutas", flujo.config))
    if diagnostico:
        entradas = {archivo.name for carpeta in flujo.config.entradas for archivo in carpeta.glob("*.pdf")}
        eventos.put(("diagnostico_entradas", entradas))
    try:
        while not detener.is_set():
            while not ordenes.empty():
                accion, id_pdf, datos = ordenes.get_nowait()
                try:
                    if accion == "guardar":
                        flujo.corregir(id_pdf, *datos)
                        eventos.put(("guardado", id_pdf))
                    elif accion == "palabras":
                        flujo.configurar_palabras(datos)
                        eventos.put(("palabras", flujo.palabras))
                    elif accion == "rutas":
                        flujo.configurar_rutas(*datos)
                        eventos.put(("rutas", flujo.config))
                    elif accion == "releer":
                        flujo.releer(id_pdf)
                        eventos.put(("pantalla", (flujo.registros(), flujo.aviso)))
                        eventos.put(("releido", None))
                    elif accion == "retirar":
                        flujo.descartar(id_pdf)
                except (OSError, ValueError) as error:
                    evento = f"error_{accion}" if accion in ("palabras", "rutas") else "error"
                    eventos.put((evento, str(error)))
            try:
                flujo.tick(interrumpir=lambda: not ordenes.empty() or detener.is_set())
                eventos.put(("pantalla", (flujo.registros(), flujo.aviso)))
            except Exception as error:
                eventos.put(("estado", f"Procesamiento interrumpido. {error}"))
            detener.wait(1)
    finally:
        flujo.close()


class Ventana:
    def __init__(self, root, config, diagnostico=None):
        self.root, self.config = root, config
        self.detener = threading.Event()
        self.ordenes, self.eventos = queue.Queue(), queue.Queue()
        self.filas, self.notificados = {}, set()
        self.editor = self.alerta = self.config_palabras = self.config_rutas = None
        self.palabras = None
        self.entradas_diagnostico = None
        self.filtro = tk.StringVar(value="Todos")
        self.estado = tk.StringVar(value="Iniciando…")
        self.detalle = tk.StringVar()
        root.title("Digitalizador · Cooperativa Talanga")
        root.geometry("1030x630")
        root.minsize(800, 510)
        estilo = ttk.Style(root)
        estilo.theme_use("clam")
        root.configure(background="#f1f5f9")
        estilo.configure("TFrame", background="#f1f5f9")
        estilo.configure("TLabel", background="#f1f5f9", foreground="#19344a", font=("Segoe UI", 10))
        estilo.configure("Titulo.TLabel", foreground="#102c3c", font=("Segoe UI", 22, "bold"))
        estilo.configure("TButton", padding=(9, 6))
        estilo.configure("Accion.TButton", foreground="white", background="#08675f", padding=(10, 7))
        estilo.map("Accion.TButton", background=[("disabled", "#829898"), ("active", "#0a504c")],
                   foreground=[("disabled", "white")])
        estilo.configure("Treeview", font=("Segoe UI", 10), rowheight=29, background="white",
                         fieldbackground="white", foreground="#162e41")
        estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=(6, 6))
        estilo.map("Treeview", background=[("selected", "#16675f")], foreground=[("selected", "white")])
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        encabezado = ttk.Frame(panel)
        encabezado.pack(fill="x")
        ttk.Label(encabezado, text="Digitalizador de expedientes", style="Titulo.TLabel").pack(side="left")
        self.boton_config = ttk.Button(encabezado, text="Palabras clave", command=self.editar_palabras, state="disabled")
        self.boton_config.pack(side="right")
        self.boton_rutas = ttk.Button(encabezado, text="Configurar rutas", command=self.editar_rutas, state="disabled")
        self.boton_rutas.pack(side="right", padx=(0, 6))
        self.texto_entradas = tk.StringVar()
        ttk.Label(panel, textvariable=self.texto_entradas).pack(anchor="w", pady=(5, 12))
        controles = ttk.Frame(panel)
        controles.pack(fill="x", pady=(0, 10))
        self.metricas = {}
        for estado, titulo, filtro in (("revision", "Por revisar", "Requiere revisión"),
                                       ("excel", "Excel pendiente", "Excel pendiente"),
                                       ("completado", "Completados", "Completado")):
            variable = self.metricas[estado] = tk.StringVar(value=f"0 · {titulo}")
            ttk.Button(controles, textvariable=variable, command=lambda f=filtro: self.filtrar(f)).pack(side="left", padx=(0, 6))
        ttk.Button(controles, text="Abrir bitácora", command=self.abrir_bitacora).pack(side="right")
        entrada = ttk.Menubutton(controles, text="Carpetas de entrada")
        entrada.pack(side="right", padx=(0, 6))
        self.menu_rutas = tk.Menu(entrada, tearoff=False)
        entrada.configure(menu=self.menu_rutas)
        self.mostrar_rutas(config)
        barra = ttk.Frame(panel)
        barra.pack(fill="x", pady=(0, 5))
        ttk.Label(barra, text="Mostrar").pack(side="left", padx=(0, 6))
        filtros = ("Todos", "Requiere revisión", "Excel pendiente", "Completado", "Retirado")
        filtro = ttk.Combobox(barra, state="readonly", values=filtros, textvariable=self.filtro, width=20)
        filtro.pack(side="left")
        filtro.bind("<<ComboboxSelected>>", lambda _: self.refrescar())
        cuadro = ttk.Frame(panel)
        cuadro.pack(fill="both", expand=True)
        columnas = ("archivo", "codigo", "nombre", "tipo", "fecha", "estado")
        self.lista = ttk.Treeview(cuadro, columns=columnas, show="headings", selectmode="browse")
        for columna, titulo, ancho in zip(columnas, ("PDF recibido", "Código", "Nombre", "Trámite", "Fecha", "Estado"),
                                         (190, 85, 155, 105, 95, 145)):
            self.lista.heading(columna, text=titulo)
            self.lista.column(columna, width=ancho, stretch=columna in ("archivo", "nombre"))
        scroll = ttk.Scrollbar(cuadro, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=scroll.set)
        self.lista.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.lista.tag_configure("revision", background="#fff2d9")
        self.lista.tag_configure("excel", background="#e8f1ff")
        self.lista.tag_configure("completado", background="#eaf7ef")
        self.lista.bind("<<TreeviewSelect>>", lambda _: self.actualizar_seleccion())
        self.lista.bind("<Double-1>", lambda _: self.revisar())
        acciones = ttk.Frame(panel)
        acciones.pack(fill="x", pady=(10, 5))
        self.revisar_boton = ttk.Button(acciones, text="Revisar datos", command=self.revisar, state="disabled", style="Accion.TButton")
        self.revisar_boton.pack(side="left")
        self.releer_boton = ttk.Button(acciones, text="Volver a leer", command=self.releer, state="disabled")
        self.releer_boton.pack(side="left", padx=(8, 0))
        self.pdf_boton = ttk.Button(acciones, text="Abrir PDF", command=self.abrir_seleccion, state="disabled")
        self.pdf_boton.pack(side="left", padx=8)
        self.retirar_boton = ttk.Button(acciones, text="Eliminar de revisión", command=self.retirar, state="disabled")
        self.retirar_boton.pack(side="right")
        ttk.Label(panel, textvariable=self.detalle, wraplength=750).pack(anchor="w")
        ttk.Separator(panel).pack(fill="x", pady=7)
        ttk.Label(panel, textvariable=self.estado, wraplength=750).pack(anchor="w")
        self.trabajador = threading.Thread(target=procesar, args=(config, self.ordenes, self.eventos, self.detener, diagnostico))
        self.trabajador.start()
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        root.after(250, self.recibir_eventos)

    def filtrar(self, filtro):
        self.filtro.set(filtro)
        self.refrescar()

    def mostrar_rutas(self, config):
        self.config = config
        modo = "Piloto · confirmación manual" if config.aprobar_manualmente else "Clasificación automática"
        self.texto_entradas.set(f"{modo}   |   Entradas vigiladas: {len(config.entradas)}")
        self.menu_rutas.delete(0, "end")
        for carpeta in config.entradas:
            self.menu_rutas.add_command(label=str(carpeta), command=lambda ruta=carpeta: self.abrir(ruta))
        self.menu_rutas.add_separator()
        self.menu_rutas.add_command(label="Abrir carpeta de destino", command=lambda: self.abrir(self.config.expedientes))

    def editar_rutas(self):
        if self.config_rutas and self.config_rutas.winfo_exists():
            self.config_rutas.lift()
            return
        self.config_rutas = PantallaRutas(
            self.root, self.config, lambda datos: self.ordenes.put(("rutas", None, datos)),
        )

    def editar_palabras(self):
        if self.config_palabras and self.config_palabras.winfo_exists():
            self.config_palabras.lift()
            return
        self.config_palabras = PantallaPalabras(
            self.root, self.palabras, lambda datos: self.ordenes.put(("palabras", None, datos)),
        )

    def abrir_bitacora(self):
        if not self.config.excel.is_file():
            messagebox.showinfo("Bitácora", "La bitácora se crea al completar el primer expediente.", parent=self.root)
            return
        self.abrir(self.config.excel)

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
            valores = (fila["archivo"], fila["codigo"], fila["nombre"], ACCIONES.get(fila["tipo"], fila["tipo"]),
                       fila["fecha"], ESTADOS[fila["estado"]])
            if self.lista.exists(clave):
                self.lista.item(clave, values=valores, tags=(fila["estado"],))
                if self.lista.index(clave) != indice:
                    self.lista.move(clave, "", indice)
            else:
                self.lista.insert("", indice, iid=clave, values=valores, tags=(fila["estado"],))
        if seleccion and seleccion[0] in visibles and self.lista.selection() != seleccion:
            self.lista.selection_set(seleccion[0])
        self.actualizar_seleccion()

    def actualizar_seleccion(self):
        fila = self.seleccion()
        modo = "normal" if fila and fila["estado"] == "revision" else "disabled"
        self.revisar_boton.configure(state=modo)
        self.releer_boton.configure(state=modo)
        self.retirar_boton.configure(state=modo)
        self.pdf_boton.configure(state="normal" if fila and fila["estado"] != "descartado" else "disabled")
        adicionales = adicionales_sin_cuenta(fila) if fila else {}
        if fila and (cuenta := datos_expediente(fila).cuenta):
            adicionales = {"Tipo de cuenta": CUENTAS.get(cuenta, cuenta), **adicionales}
        datos = "  ·  ".join(f"{campo}: {valor}" for campo, valor in adicionales.items())
        aviso = fila["observacion"] if fila else "Seleccione un expediente para ver sus datos."
        nota = f"Observaciones del operador: {fila['nota']}" if fila and fila.get("nota") else ""
        self.detalle.set("\n".join(filter(None, (aviso, nota, datos))))

    def ruta(self, fila):
        return Path(fila["destino"]) if fila["destino"] else self.config.raiz / "revision" / (fila["id"] + ".pdf")

    def abrir(self, ruta):
        try:
            if not ruta.exists():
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
        if fila and messagebox.askyesno("Eliminar de revisión", "¿Eliminar la copia de revisión? El PDF original se conservará en la entrada.",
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
        datos_actuales = datos_expediente(fila)
        observacion = fila["observacion"]
        if datos_actuales.nombre != fila["nombre"] and NOMBRE_CORTO in validar(datos_actuales).observaciones:
            observacion = observacion.replace(NOMBRE_INVALIDO, NOMBRE_CORTO)
        ttk.Label(form, text=observacion, wraplength=320).pack(anchor="w", pady=(5, 10))
        variables = {}
        for campo, titulo in (("codigo", "Código de afiliado"), ("nombre", "Nombre y apellidos"),
                              ("tipo", "Acción"), ("cuenta", "Tipo de cuenta"), ("fecha", "Fecha · DD/MM/AAAA")):
            opciones = {"tipo": ACCIONES, "cuenta": CUENTAS}.get(campo)
            valor = getattr(datos_actuales, campo)
            if opciones:
                valor = opciones.get(valor, "")
            variable = variables[campo] = tk.StringVar(value=valor)
            ttk.Label(form, text=titulo).pack(anchor="w")
            if opciones:
                ttk.Combobox(form, textvariable=variable, values=list(opciones.values()), state="readonly").pack(fill="x", pady=(0, 5))
            else:
                ttk.Entry(form, textvariable=variable, width=38).pack(fill="x", pady=(0, 5))
        ttk.Label(form, text="Observaciones del operador").pack(anchor="w")
        nota = self.nota = tk.StringVar(value=fila.get("nota", ""))
        ttk.Entry(form, textvariable=nota, width=38).pack(fill="x", pady=(0, 5))
        ttk.Label(form, text="Describa el documento si coincide con otro registro.", wraplength=310).pack(anchor="w")
        ttk.Button(form, text="Abrir PDF completo", command=lambda: self.abrir(self.ruta(fila))).pack(anchor="w", pady=6)
        self.id_edicion = fila["id"]

        def guardar():
            self.guardar_boton.configure(state="disabled")
            datos = Datos(**{campo: variable.get() for campo, variable in variables.items()})
            self.ordenes.put(("guardar", fila["id"], (datos, nota.get())))

        adicionales = adicionales_sin_cuenta(fila)
        if adicionales:
            texto = "\n".join(f"{campo}: {valor}" for campo, valor in adicionales.items())
            ttk.Label(form, text=texto, wraplength=310).pack(anchor="w", pady=(2, 6))
        self.guardar_boton = ttk.Button(form, text="Confirmar y archivar", command=guardar, style="Accion.TButton")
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
                self.metricas["revision"].set(f"{len(revision)} · Por revisar")
                self.metricas["excel"].set(f"{len(excel)} · Excel pendiente")
                self.metricas["completado"].set(f"{terminados} · Completados")
                pendiente = next((fila["observacion"] for fila in excel if fila["observacion"]), "")
                self.estado.set(aviso or pendiente or "Vigilando las carpetas de entrada.")
                nuevas = revision - self.notificados
                self.notificados = revision
                if nuevas:
                    self.alertar(len(nuevas))
            elif evento == "palabras":
                self.palabras = datos
                self.boton_config.configure(state="normal")
                if self.config_palabras and self.config_palabras.winfo_exists():
                    self.config_palabras.destroy()
                    messagebox.showinfo("Palabras clave", "Cambios guardados. Use Volver a leer para un PDF en revisión.",
                                        parent=self.root)
            elif evento == "revision_nueva":
                id_pdf = datos["id"]
                self.filas[id_pdf] = datos
                self.refrescar()
                if id_pdf not in self.notificados:
                    self.notificados.add(id_pdf)
                    self.alertar(1)
            elif evento == "diagnostico_entradas":
                self.entradas_diagnostico = datos
            elif evento == "rutas":
                self.mostrar_rutas(datos)
                self.boton_rutas.configure(state="normal")
                if self.config_rutas and self.config_rutas.winfo_exists():
                    self.config_rutas.destroy()
            elif evento == "error_rutas":
                if self.config_rutas and self.config_rutas.winfo_exists():
                    self.config_rutas.mostrar_error(datos)
            elif evento == "error_palabras":
                if self.config_palabras and self.config_palabras.winfo_exists():
                    self.config_palabras.mostrar_error(datos)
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
                self.filtrar("Requiere revisión")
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
    root = tk.Tk()
    ventana = Ventana(root, config, diagnostico)
    if diagnostico:
        def comprobar():
            completados = {fila["archivo"] for fila in ventana.filas.values() if fila["estado"] == "completado"}
            entradas = ventana.entradas_diagnostico
            if entradas is not None and entradas <= completados and ventana.estado.get().startswith("Vigilando"):
                diagnostico.write_text("OK\n", encoding="utf-8")
                ventana.cerrar()
            else:
                root.after(200, comprobar)

        root.after(200, comprobar)
    root.mainloop()
