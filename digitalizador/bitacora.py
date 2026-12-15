import os
import tempfile
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .extraccion import Datos, normalizar


def firma(ruta: Path) -> tuple[int, ...] | None:
    try:
        stat = ruta.stat()
    except FileNotFoundError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def registrar(ruta: Path, hoja: str | None, datos: Datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    bloqueo = ruta.with_name("." + ruta.name + ".digitalizador-lock")
    try:
        bloqueo.mkdir()
    except FileExistsError:
        raise PermissionError("Otra estación está actualizando la bitácora.") from None
    try:
        escribir_registro(ruta, hoja, datos)
    finally:
        bloqueo.rmdir()


def escribir_registro(ruta: Path, hoja: str | None, datos: Datos) -> None:
    bloqueo = ruta.with_name("~$" + ruta.name)
    if bloqueo.exists():
        raise PermissionError("La bitácora está abierta en Excel.")
    original = firma(ruta)
    libro = load_workbook(ruta) if original else Workbook()
    temporal = None
    try:
        if original:
            if hoja and hoja in libro:
                tabla = libro[hoja]
            elif not hoja and len(libro.worksheets) == 1:
                tabla = libro.worksheets[0]
            else:
                raise ValueError("Indique el nombre de la hoja de la bitácora existente.")
        else:
            tabla = libro.active
            tabla.title = hoja or "Bitácora"
            tabla.append(["Código de afiliado", "Nombre y apellidos"])
            tabla.freeze_panes = "A2"
            tabla.column_dimensions["A"].width = 24
            tabla.column_dimensions["B"].width = 45
        codigos = {"codigo de afiliado", "numero de afiliado", "codigo", "id de afiliado"}
        nombres = {"nombre y apellidos", "nombre completo", "nombres y apellidos", "nombre"}
        encabezados = [(normalizar(str(celda.value or "").strip()), celda.column) for celda in tabla[1]]
        columnas_codigo = [col for texto, col in encabezados if texto in codigos]
        columnas_nombre = [col for texto, col in encabezados if texto in nombres]
        if len(columnas_codigo) != 1 or len(columnas_nombre) != 1:
            raise ValueError("La primera fila debe identificar una columna de código y otra de nombre.")
        codigo, nombre = columnas_codigo[0], columnas_nombre[0]
        for (celda,) in tabla.iter_rows(min_row=2, min_col=codigo, max_col=codigo):
            valor = str(celda.value if celda.value is not None else "").strip()
            if isinstance(celda.value, int) and set(celda.number_format) == {"0"}:
                valor = valor.zfill(len(celda.number_format))
            if valor.upper() == datos.codigo:
                return
            if valor.isascii() and valor.isdigit() and datos.codigo.isdigit() and int(valor) == int(datos.codigo):
                raise ValueError("Hay un código equivalente con otros ceros iniciales. Revise la bitácora.")
        fila = tabla.max_row + 1
        for columna, valor in ((codigo, datos.codigo), (nombre, datos.nombre)):
            celda = tabla.cell(fila, columna, valor)
            celda.data_type = "s"
            celda.number_format = "@"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=ruta.parent, suffix=".xlsx", prefix=".digitalizador-", delete=False) as archivo:
            temporal = Path(archivo.name)
        libro.save(temporal)
        with temporal.open("rb+") as archivo:
            os.fsync(archivo.fileno())
        if bloqueo.exists():
            raise PermissionError("La bitácora está abierta en Excel.")
        if firma(ruta) != original:
            raise OSError("La bitácora cambió durante la escritura. Se volverá a intentar.")
        os.replace(temporal, ruta)
    finally:
        libro.close()
        if temporal:
            temporal.unlink(missing_ok=True)
