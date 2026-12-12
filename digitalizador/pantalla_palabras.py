import tkinter as tk
from tkinter import ttk

from .extraccion import CAMPOS_FIJOS, normalizar


def partir(texto):
    return [valor.strip() for valor in texto.split(",") if valor.strip()]


class PantallaPalabras(tk.Toplevel):
    def __init__(self, padre, palabras, guardar):
        super().__init__(padre)
        self.title("Palabras clave")
        self.transient(padre)
        self.minsize(650, 545)
        self.guardar = guardar
        self.extras = {campo: aliases for campo, aliases in palabras.items() if campo not in CAMPOS_FIJOS}
        panel = ttk.Frame(self, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Palabras clave", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(panel, text="Escriba las etiquetas tal como aparecen en la portada. Separe las variantes con comas.",
                  wraplength=620).pack(anchor="w", pady=(3, 14))
        fijos = ttk.LabelFrame(panel, text="Campos del expediente", padding=12)
        fijos.pack(fill="x")
        fijos.columnconfigure(1, weight=1)
        self.variables = {}
        for fila, (campo, titulo) in enumerate(CAMPOS_FIJOS.items()):
            var = tk.StringVar(value=", ".join(palabras.get(campo, [])))
            self.variables[campo] = var
            ttk.Label(fijos, text=titulo).grid(row=fila, column=0, sticky="w", padx=(0, 10), pady=3)
            ttk.Entry(fijos, textvariable=var).grid(row=fila, column=1, sticky="ew", pady=3)

        extras = ttk.LabelFrame(panel, text="Campos adicionales", padding=12)
        extras.pack(fill="both", expand=True, pady=10)
        ttk.Label(extras, text="Ejemplo: Tipo de cuenta → Producto de cooperativa, Producto").pack(anchor="w")
        self.tabla = ttk.Treeview(extras, columns=("campo", "palabras"), show="headings", height=3, selectmode="browse")
        self.tabla.heading("campo", text="Campo")
        self.tabla.heading("palabras", text="Etiquetas que buscará")
        self.tabla.column("campo", width=150)
        self.tabla.column("palabras", width=375)
        self.tabla.pack(fill="both", expand=True, pady=5)
        self.tabla.bind("<<TreeviewSelect>>", self.cargar)
        editor = ttk.Frame(extras)
        editor.pack(fill="x")
        editor.columnconfigure(1, weight=1)
        editor.columnconfigure(3, weight=2)
        self.campo, self.etiquetas = tk.StringVar(), tk.StringVar()
        ttk.Label(editor, text="Campo").grid(row=0, column=0, padx=(0, 4))
        ttk.Entry(editor, textvariable=self.campo, width=15).grid(row=0, column=1, sticky="ew")
        ttk.Label(editor, text="Etiquetas").grid(row=0, column=2, padx=5)
        ttk.Entry(editor, textvariable=self.etiquetas, width=22).grid(row=0, column=3, sticky="ew")
        ttk.Button(editor, text="Agregar o editar", command=self.actualizar).grid(row=0, column=4, padx=(5, 0))
        ttk.Button(extras, text="Quitar campo seleccionado", command=self.quitar).pack(anchor="e", pady=(5, 0))
        self.mensaje = tk.StringVar()
        ttk.Label(panel, textvariable=self.mensaje, wraplength=620).pack(anchor="w")
        acciones = ttk.Frame(panel)
        acciones.pack(fill="x")
        ttk.Button(acciones, text="Cancelar", command=self.destroy).pack(side="right")
        self.boton_guardar = ttk.Button(acciones, text="Guardar palabras clave", command=self.confirmar, style="Accion.TButton")
        self.boton_guardar.pack(side="right", padx=8)
        self.refrescar()

    def refrescar(self):
        self.tabla.delete(*self.tabla.get_children())
        for campo, aliases in self.extras.items():
            self.tabla.insert("", "end", iid=campo, values=(campo, ", ".join(aliases)))

    def cargar(self, _evento):
        seleccion = self.tabla.selection()
        if seleccion:
            campo = seleccion[0]
            self.campo.set(campo)
            self.etiquetas.set(", ".join(self.extras[campo]))

    def actualizar(self):
        campo, aliases = self.campo.get().strip(), partir(self.etiquetas.get())
        if not campo or not aliases:
            self.mensaje.set("Escriba el nombre del campo y al menos una etiqueta.")
            return False
        if normalizar(campo) in {normalizar(x) for x in (*CAMPOS_FIJOS, *CAMPOS_FIJOS.values())}:
            self.mensaje.set("Este campo ya está disponible en Campos del expediente.")
            return False
        previo = next((x for x in self.extras if normalizar(x) == normalizar(campo)), campo)
        self.extras[previo] = aliases
        self.refrescar()
        self.campo.set("")
        self.etiquetas.set("")
        self.mensaje.set("")
        return True

    def quitar(self):
        seleccion = self.tabla.selection()
        if seleccion:
            del self.extras[seleccion[0]]
            self.campo.set("")
            self.etiquetas.set("")
            self.refrescar()

    def confirmar(self):
        if (self.campo.get().strip() or self.etiquetas.get().strip()) and not self.actualizar():
            return
        self.boton_guardar.configure(state="disabled")
        self.guardar({**{campo: partir(var.get()) for campo, var in self.variables.items()}, **self.extras})

    def mostrar_error(self, mensaje):
        self.mensaje.set(mensaje)
        self.boton_guardar.configure(state="normal")
