import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path

from .bitacora import firma, registrar
from .extraccion import (
    ACCIONES, CUENTAS, PALABRAS_INICIALES, Datos, Lectura, abrir_pdf, clasificar_cuenta, encabezados,
    extraer, limpiar_nombre, normalizar, palabras_compatibles, validar,
)


@dataclass(frozen=True)
class Configuracion:
    raiz: Path
    entradas: tuple[Path, ...]
    expedientes: Path
    excel: Path
    hoja: str | None = None
    tesseract: str = "tesseract"
    idioma: str = "spa"
    umbral: float = 75
    espera: float = 5
    aprobar_manualmente: bool = False

    usar_rutas_guardadas: bool = True


def validar_rutas(config: Configuracion):
    if config.excel.suffix.lower() != ".xlsx":
        raise ValueError("La bitácora debe ser un archivo .xlsx.")
    if not config.entradas:
        raise ValueError("Selecciona al menos una carpeta de entrada.")
    revision = config.raiz / "revision"
    carpetas = (*config.entradas, config.expedientes, revision)
    for indice, ruta in enumerate(carpetas):
        if config.raiz.is_relative_to(ruta) or any(
            ruta.is_relative_to(otra) or otra.is_relative_to(ruta) for otra in carpetas[indice + 1:]
        ):
            raise ValueError("La entrada, el destino y la carpeta interna de revisión deben ser independientes.")
    if any(config.excel.is_relative_to(ruta) for ruta in (*config.entradas, revision)):
        raise ValueError("La bitácora debe estar fuera de las carpetas de entrada y revisión.")


def rutas_con_destino(config, entradas, destino):
    destino = Path(destino).resolve()
    return replace(config, entradas=tuple(Path(ruta).resolve() for ruta in entradas),
                   expedientes=destino, excel=destino / "bitacora.xlsx", hoja=None)


def huella(ruta: Path) -> str:
    with ruta.open("rb") as documento:
        return hashlib.file_digest(documento, "sha256").hexdigest()


def datos_expediente(fila):
    cuenta = fila["cuenta"] or json.loads(fila["adicionales"]).get("Tipo de cuenta", "")
    return Datos(fila["codigo"], limpiar_nombre(fila["nombre"]), fila["tipo"], fila["fecha"],
                 clasificar_cuenta(cuenta) or cuenta)


def adicionales_sin_cuenta(fila):
    adicionales = json.loads(fila["adicionales"])
    adicionales.pop("Tipo de cuenta", None)
    return adicionales


def publicar(temporal: Path, destino: Path):
    os.replace(temporal, destino)
    if os.name != "nt":
        descriptor = os.open(destino.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def copiar(origen: Path, carpeta: Path) -> Path:
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(dir=carpeta, suffix=".part", delete=False) as salida:
            temporal = Path(salida.name)
            with origen.open("rb") as entrada:
                shutil.copyfileobj(entrada, salida)
            salida.flush()
            os.fsync(salida.fileno())
        return temporal
    except BaseException:
        if temporal:
            temporal.unlink(missing_ok=True)
        raise


class Flujo:
    def __init__(self, config: Configuracion):
        self.config = config
        self.revision = config.raiz / "revision"
        self.observados = {}
        self.incorporados = {}
        self.aviso = ""
        self.proximo_excel = 0
        config.raiz.mkdir(parents=True, exist_ok=True)
        self.bloqueo = sqlite3.connect(config.raiz / "instancia.sqlite3", timeout=0)
        try:
            self.bloqueo.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            self.bloqueo.close()
            raise ValueError("Ya hay una instancia usando esta carpeta de trabajo.") from None
        try:
            self.revision.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(config.raiz / "control.sqlite3")
            self.db.row_factory = sqlite3.Row
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS registros (
                    id TEXT PRIMARY KEY, archivo TEXT NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'recibido', codigo TEXT NOT NULL DEFAULT '',
                    nombre TEXT NOT NULL DEFAULT '', tipo TEXT NOT NULL DEFAULT '',
                    fecha TEXT NOT NULL DEFAULT '', fuente TEXT NOT NULL DEFAULT '',
                    observacion TEXT NOT NULL DEFAULT '', destino TEXT NOT NULL DEFAULT ''
                )
            """)
            with self.db:
                columnas = {fila["name"] for fila in self.db.execute("PRAGMA table_info(registros)")}
                if "adicionales" not in columnas:
                    self.db.execute("ALTER TABLE registros ADD COLUMN adicionales TEXT NOT NULL DEFAULT '{}'")
                if "cuenta" not in columnas:
                    self.db.execute("ALTER TABLE registros ADD COLUMN cuenta TEXT NOT NULL DEFAULT ''")
                self.db.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
            guardado = self.db.execute("SELECT valor FROM ajustes WHERE clave='palabras'").fetchone()
            self.palabras = palabras_compatibles(json.loads(guardado["valor"])) if guardado else PALABRAS_INICIALES
            guardado = self.db.execute("SELECT valor FROM ajustes WHERE clave='rutas'").fetchone()
            if guardado and config.usar_rutas_guardadas:
                rutas = json.loads(guardado["valor"])
                self.config = rutas_con_destino(config, rutas["entradas"], rutas["destino"])
            validar_rutas(self.config)
            # Una carpeta elegida puede quedar desconectada mientras la app está cerrada.
            # Mostrar el aviso en la bandeja permite cambiar de ruta sin perder el historial.
            for carpeta in (*self.config.entradas, self.config.expedientes):
                try:
                    carpeta.mkdir(parents=True, exist_ok=True)
                except OSError as error:
                    self.aviso = str(error)
        except BaseException:
            self.bloqueo.close()
            raise

    def close(self):
        self.db.close()
        self.bloqueo.close()

    def configurar_rutas(self, entradas, destino):
        candidata = rutas_con_destino(self.config, entradas, destino)
        validar_rutas(candidata)
        cambio_destino = (candidata.expedientes, candidata.excel, candidata.hoja) != (
            self.config.expedientes, self.config.excel, self.config.hoja
        )
        if cambio_destino and self.db.execute(
            "SELECT 1 FROM registros WHERE estado IN ('recibido', 'archivar', 'excel') LIMIT 1"
        ).fetchone():
            raise ValueError("Hay expedientes en proceso. Resuelve los pendientes antes de cambiar el destino.")
        for ruta in candidata.entradas:
            if not ruta.is_dir():
                raise ValueError(f"La carpeta de entrada no está disponible: {ruta}")
            # Comprobar el acceso sin consumir archivos.
            next(ruta.iterdir(), None)
        candidata.expedientes.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=candidata.expedientes, prefix=".digitalizador-", suffix=".part"):
            pass
        if candidata.excel.exists() and not candidata.excel.is_file():
            raise ValueError("bitacora.xlsx debe ser un archivo en la carpeta de destino.")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ajustes (clave, valor) VALUES ('rutas', ?)",
                            (json.dumps({"entradas": [str(r) for r in candidata.entradas],
                                         "destino": str(candidata.expedientes)}, ensure_ascii=False),))
        self.config = candidata
        self.observados.clear()
        self.incorporados.clear()

    def configurar_palabras(self, palabras):
        palabras = palabras_compatibles(palabras)
        encabezados(palabras)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ajustes (clave, valor) VALUES ('palabras', ?)",
                            (json.dumps(palabras, ensure_ascii=False),))
        self.palabras = palabras

    def leer(self, id_pdf):
        return extraer(self.ruta_revision(id_pdf), self.config.tesseract, self.config.idioma,
                       self.config.umbral, self.palabras)

    def registros(self):
        return [dict(fila) for fila in self.db.execute("SELECT * FROM registros ORDER BY rowid DESC")]

    def ruta_revision(self, id_pdf):
        return self.revision / f"{id_pdf}.pdf"

    def pendientes(self, estado):
        return self.db.execute("SELECT * FROM registros WHERE estado=? ORDER BY rowid", (estado,)).fetchall()

    def tick(self):
        self.aviso = ""
        ahora = time.monotonic()
        visibles = set()
        if not self.config.expedientes.is_dir():
            self.aviso = f"Destino no disponible: {self.config.expedientes}"
            return
        for carpeta in self.config.entradas:
            try:
                archivos = sorted(carpeta.iterdir())
            except OSError as error:
                self.aviso = f"No se puede leer {carpeta.name}. {error}"
                continue
            for ruta in archivos:
                if ruta.suffix.lower() != ".pdf" or ruta.is_symlink() or not ruta.is_file():
                    continue
                try:
                    actual = firma(ruta)
                    if not actual:
                        continue
                    visibles.add(ruta)
                    if self.incorporados.get(ruta) == actual:
                        continue
                    anterior, desde = self.observados.get(ruta, (None, ahora))
                    if anterior != actual:
                        self.observados[ruta] = actual, ahora
                    elif ahora - desde >= self.config.espera:
                        with ruta.open("rb") as archivo:
                            archivo.seek(max(0, actual[2] - 2048))
                            terminado = b"%%EOF" in archivo.read()
                        if terminado or ahora - desde >= max(30, self.config.espera):
                            if self.recibir(ruta, actual):
                                self.incorporados[ruta] = actual
                except OSError as error:
                    self.aviso = f"No se puede incorporar {ruta.name}. {error}"
        self.observados = {ruta: estado for ruta, estado in self.observados.items() if ruta in visibles}
        self.incorporados = {ruta: estado for ruta, estado in self.incorporados.items() if ruta in visibles}

        for fila in self.pendientes("recibido"):
            id_pdf = fila["id"]
            lectura = self.leer(id_pdf)
            if lectura.observaciones or self.config.aprobar_manualmente:
                self.guardar_lectura(id_pdf, lectura, "revision",
                                     "\n".join(lectura.observaciones) or "Confirme los datos del piloto.")
            else:
                self.guardar_lectura(id_pdf, lectura, "archivar")
        for fila in self.pendientes("archivar"):
            self.archivar(fila)
        if ahora >= self.proximo_excel:
            self.exportar()
            self.proximo_excel = ahora + 5

    def recibir(self, origen, anterior):
        temporal = copiar(origen, self.revision)
        try:
            if firma(origen) != anterior:
                return
            id_pdf = huella(temporal)
            previo = self.db.execute("SELECT estado, destino FROM registros WHERE id=?", (id_pdf,)).fetchone()
            if previo and previo["estado"] == "completado":
                destino = Path(previo["destino"])
                if not destino.is_file() or huella(destino) != id_pdf:
                    self.aviso = f"Falta o cambió el destino de {origen.name}. Se conserva en la entrada."
                    return
            else:
                copia = self.ruta_revision(id_pdf)
                if not copia.exists() or huella(copia) != id_pdf:
                    publicar(temporal, copia)
                with self.db:
                    self.db.execute("INSERT OR IGNORE INTO registros (id, archivo) VALUES (?, ?)", (id_pdf, origen.name))
            return True
        finally:
            temporal.unlink(missing_ok=True)

    def guardar_lectura(self, id_pdf, lectura, estado, razon=""):
        datos = lectura.datos
        with self.db:
            self.db.execute(
                """UPDATE registros SET codigo=?, nombre=?, tipo=?, fecha=?, fuente=?,
                   estado=?, observacion=?, destino='', adicionales=?, cuenta=? WHERE id=?""",
                (datos.codigo, datos.nombre, datos.tipo, datos.fecha, lectura.fuente, estado, razon, json.dumps(lectura.adicionales, ensure_ascii=False), datos.cuenta, id_pdf),
            )

    def resolver_destino(self, id_pdf, datos):
        candidatas = []
        for carpeta in self.config.expedientes.iterdir():
            if not carpeta.is_dir() and not carpeta.is_symlink():
                continue
            partes = re.split(r"\s+[-–—]\s+", carpeta.name, maxsplit=1)
            if len(partes) != 2:
                continue
            codigo, nombre = partes
            if codigo.upper() == datos.codigo:
                candidatas.append((carpeta, nombre))
            elif codigo.isascii() and codigo.isdigit() and datos.codigo.isdigit() and int(codigo) == int(datos.codigo):
                raise ValueError("Existe una carpeta con el código equivalente y otros ceros iniciales.")
        if len(candidatas) > 1:
            raise ValueError("Hay varias carpetas con ese código de afiliado.")
        if candidatas:
            afiliado, nombre = candidatas[0]
            if normalizar(nombre) != normalizar(datos.nombre):
                raise ValueError("El nombre difiere del expediente que ya usa ese código.")
        else:
            afiliado = self.config.expedientes / f"{datos.codigo} - {datos.nombre}"
        carpeta = afiliado / datos.cuenta
        base = f"{datos.codigo} - {datos.nombre} - {ACCIONES[datos.tipo].upper()} - {datos.fecha}"
        destino = carpeta / f"{base}.pdf"
        if destino.is_symlink():
            raise ValueError("El destino del PDF es un enlace.")
        if destino.is_file() and huella(destino) != id_pdf:
            destino = carpeta / f"{base} - {id_pdf[:16]}.pdf"
        return destino

    def releer(self, id_pdf):
        fila = self.db.execute("SELECT id FROM registros WHERE id=? AND estado='revision'", (id_pdf,)).fetchone()
        if not fila:
            raise ValueError("Este PDF ya no está pendiente de revisión.")
        lectura = self.leer(id_pdf)
        self.guardar_lectura(id_pdf, lectura, "revision",
                             "\n".join(lectura.observaciones) or "Lectura actualizada. Confirme los datos.")

    def corregir(self, id_pdf, datos):
        fila = self.db.execute("SELECT adicionales FROM registros WHERE id=? AND estado='revision'", (id_pdf,)).fetchone()
        if not fila:
            raise ValueError("Este PDF ya no está pendiente de revisión.")
        lectura = validar(datos, confirmado=True)
        if lectura.observaciones:
            raise ValueError("\n".join(lectura.observaciones))
        try:
            with abrir_pdf(self.ruta_revision(id_pdf)):
                pass
        except (RuntimeError, ValueError, OSError):
            raise ValueError("El PDF no se puede abrir. Vuelva a escanear el expediente.") from None
        self.resolver_destino(id_pdf, lectura.datos)
        self.guardar_lectura(id_pdf, Lectura(lectura.datos, fuente="Revisión manual", adicionales=adicionales_sin_cuenta(fila)), "archivar")

        archivado = self.db.execute("SELECT * FROM registros WHERE id=?", (id_pdf,)).fetchone()
        self.archivar(archivado)
        estado = self.db.execute("SELECT estado, observacion FROM registros WHERE id=?", (id_pdf,)).fetchone()
        if estado["estado"] == "revision":
            raise ValueError(estado["observacion"])

    def descartar(self, id_pdf):
        with self.db:
            self.db.execute("UPDATE registros SET estado='descartado' WHERE id=? AND estado='revision'", (id_pdf,))

    def archivar(self, fila):
        id_pdf = fila["id"]
        lectura = validar(datos_expediente(fila), confirmado=True)
        datos = lectura.datos
        temporal = None
        try:
            if lectura.observaciones:
                raise ValueError("\n".join(lectura.observaciones))
            destino = self.resolver_destino(id_pdf, datos)
            afiliado = destino.parent.parent
            for carpeta in (afiliado, *(afiliado / categoria for categoria in CUENTAS)):
                if carpeta.is_symlink():
                    raise ValueError("El expediente contiene un enlace.")
                carpeta.mkdir(exist_ok=True)
            if destino.is_symlink():
                raise ValueError("El destino del PDF es un enlace.")
            if destino.exists():
                if huella(destino) != id_pdf:
                    raise ValueError("Ya existe un PDF distinto en el destino.")
            else:
                temporal = copiar(self.ruta_revision(id_pdf), destino.parent)
                if huella(temporal) != id_pdf:
                    raise ValueError("La copia de trabajo cambió. Vuelva a escanear.")
                publicar(temporal, destino)
            with self.db:
                self.db.execute("UPDATE registros SET estado='excel', destino=? WHERE id=?", (str(destino), id_pdf))
        except (OSError, ValueError) as error:
            self.guardar_lectura(id_pdf, Lectura(datos, fuente=fila["fuente"], adicionales=adicionales_sin_cuenta(fila)), "revision", str(error))
        finally:
            if temporal:
                temporal.unlink(missing_ok=True)

    def exportar(self):
        for fila in self.pendientes("excel"):
            id_pdf = fila["id"]
            try:
                destino = Path(fila["destino"])
                if not destino.is_file() or huella(destino) != id_pdf:
                    raise ValueError("Verifique el PDF archivado antes de registrar en Excel.")
                registrar(self.config.excel, self.config.hoja, Datos(fila["codigo"], fila["nombre"]))
            except Exception as error:
                mensaje = (
                    "Cierre la bitácora en Excel y compruebe los permisos de escritura."
                    if isinstance(error, PermissionError) else f"Bitácora pendiente. {error}"
                )
                with self.db:
                    self.db.execute("UPDATE registros SET observacion=? WHERE id=?", (mensaje, id_pdf))
                continue
            with self.db:
                self.db.execute("UPDATE registros SET estado='completado', observacion='' WHERE id=?", (id_pdf,))
            try:
                self.ruta_revision(id_pdf).unlink(missing_ok=True)
            except OSError:
                self.aviso = "Quedó una copia de trabajo en la carpeta de revisión."
