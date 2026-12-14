import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk


class PantallaRutas(tk.Toplevel):
    def __init__(self, padre, config, guardar):
        super().__init__(padre)
        self.title("Configurar rutas")
        self.transient(padre)
        self.minsize(650, 410)
        self.guardar = guardar
        panel = ttk.Frame(self, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Configurar rutas", style="Titulo.TLabel").pack(anchor="w")

        entrada = ttk.LabelFrame(panel, text="Carpetas de entrada", padding=10)
        entrada.pack(fill="both", expand=True, pady=(12, 10))
        ttk.Label(entrada, text="Elige dónde dejarás los PDF de prueba o dónde los guardará el escáner.",
                  wraplength=570).pack(anchor="w", pady=(0, 5))
        self.entradas = tk.Listbox(entrada, height=3, exportselection=False)
        self.entradas.pack(fill="both", expand=True)
        for ruta in config.entradas:
            self.entradas.insert(tk.END, str(ruta))
        botones = ttk.Frame(entrada)
        botones.pack(fill="x", pady=(5, 0))
        ttk.Button(botones, text="Agregar carpeta", command=self.agregar).pack(side="left")
        ttk.Button(botones, text="Quitar selección", command=self.quitar).pack(side="left", padx=5)

        salida = ttk.LabelFrame(panel, text="Carpeta de destino", padding=10)
        salida.pack(fill="x")
        fila = ttk.Frame(salida)
        fila.pack(fill="x")
        self.destino = tk.StringVar(value=str(config.expedientes))
        ttk.Entry(fila, textvariable=self.destino).pack(side="left", fill="x", expand=True)
        ttk.Button(fila, text="Examinar", command=self.examinar).pack(side="right", padx=(5, 0))
        ttk.Label(salida, text="Aquí se guardarán las carpetas de los afiliados y bitacora.xlsx.",
                  wraplength=570).pack(anchor="w", pady=(5, 0))
        self.mensaje = tk.StringVar()
        ttk.Label(panel, textvariable=self.mensaje, wraplength=600).pack(anchor="w", pady=5)
        acciones = ttk.Frame(panel)
        acciones.pack(fill="x")
        ttk.Button(acciones, text="Cancelar", command=self.destroy).pack(side="right")
        self.boton = ttk.Button(acciones, text="Guardar rutas", command=self.confirmar, style="Accion.TButton")
        self.boton.pack(side="right", padx=6)

    def agregar(self):
        ruta = filedialog.askdirectory(parent=self, title="Seleccionar carpeta de entrada", mustexist=True)
        if ruta and Path(ruta) not in {Path(x) for x in self.entradas.get(0, tk.END)}:
            self.entradas.insert(tk.END, ruta)

    def quitar(self):
        seleccion = self.entradas.curselection()
        if seleccion:
            self.entradas.delete(seleccion[0])

    def examinar(self):
        ruta = filedialog.askdirectory(parent=self, title="Seleccionar carpeta de destino", mustexist=True)
        if ruta:
            self.destino.set(ruta)

    def confirmar(self):
        entradas, destino = self.entradas.get(0, tk.END), self.destino.get().strip()
        if not entradas or not destino:
            self.mostrar_error("Selecciona al menos una carpeta de entrada y una carpeta de destino.")
            return
        self.boton.configure(state="disabled")
        self.guardar((entradas, destino))

    def mostrar_error(self, mensaje):
        self.mensaje.set(mensaje)
        self.boton.configure(state="normal")
