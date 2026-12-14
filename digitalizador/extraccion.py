import csv
import io
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf


ACCIONES = {"apertura": "Apertura", "actualizacion": "Actualización"}
CUENTAS = {"APORTACIONES": "Aportaciones", "AHORROS": "Ahorros", "CREDITOS": "Créditos"}
NOMBRE_INVALIDO = "Nombre y apellidos ausentes o inválidos."
NOMBRE_CORTO = "Confirme que el cliente tiene un solo nombre y un apellido."
ETIQUETAS = {
    "codigo": r"(?:(?:codigo|numero|n[.°ºo]+|id)\s+(?:de(?:l)?\s+)?(?:afiliad[oa]|cliente)|afiliad[oa]\s+(?:n[.°ºo]+|codigo|numero))",
    "nombre": r"(?:nombre\s+(?:complet[oe]|y\s+apellidos)|nombres?\s+y\s+apellidos)",
    "tipo": r"(?:tipo\s+(?:de\s+)?(?:accion|registro|tramite|operacion)|tramite\s+solicitado|accion|tramite)",
    "cuenta": r"(?:tipo\s+de\s+cuenta|producto(?:\s+de\s+cooperativa)?)",
    "fecha": r"fecha(?:\s+(?:del|de(?:\s+la)?)\s+(?:accion|registro|tramite|operacion|apertura|actualizacion|credito))?",
}
CAMPOS_FIJOS = {
    "codigo": "Código de afiliado",
    "nombre": "Nombre completo",
    "tipo": "Acción",
    "cuenta": "Tipo de cuenta",
    "fecha": "Fecha del trámite",
}
PALABRAS_INICIALES = {
    "codigo": ["Código de afiliado", "Número de afiliado"],
    "nombre": ["Nombre", "Nombre completo", "Nombres y apellidos"],
    "tipo": ["Tipo de trámite", "Trámite solicitado"],
    "fecha": ["Fecha del trámite", "Fecha de registro"],
    "cuenta": ["Tipo de cuenta", "Producto de cooperativa", "Producto"],
}


def palabras_compatibles(palabras):
    actuales = dict(palabras)
    anteriores = actuales.pop("Tipo de cuenta", [])
    actuales["cuenta"] = list(dict.fromkeys([*actuales.get("cuenta", []), *anteriores]))
    return actuales


def encabezados(palabras):
    patrones = {campo: [patron] for campo, patron in ETIQUETAS.items()}
    vistos = {}
    for campo, aliases in palabras_compatibles(palabras).items():
        for alias in aliases:
            etiqueta = normalizar(" ".join(alias.split()))
            if not etiqueta or not any(c.isalnum() for c in etiqueta) or ":" in etiqueta or "#" in etiqueta:
                raise ValueError(f"Escriba una etiqueta válida para «{campo}».")
            if etiqueta in vistos and vistos[etiqueta] != campo:
                raise ValueError(f"«{alias}» aparece en más de un campo.")
            if any(otro != campo and re.fullmatch(patron, etiqueta) for otro, patron in ETIQUETAS.items()):
                raise ValueError(f"«{alias}» pertenece a otro campo del expediente.")
            vistos[etiqueta] = campo
            patron = r"\s+".join(re.escape(parte) for parte in etiqueta.split())
            patrones.setdefault(campo, []).append(patron)
    return [
        (campo, re.compile(r"^\s*(?P<etiqueta>" + patron + r")(?=\s|[:#]|$)\s*[:#]?\s*(?P<valor>.*)$"))
        for campo, opciones in patrones.items() for patron in opciones
    ]


def detectar(texto, patrones):
    coincidencias = ((campo, patron.match(texto)) for campo, patron in patrones)
    return max(((campo, match) for campo, match in coincidencias if match),
               key=lambda par: par[1].end("etiqueta"), default=None)


OTRO_CAMPO = re.compile(r"^(?:identidad|fecha|direccion|telefono|firma|dni|correo|rtn|cedula|apellido|nombre)\b")
TIPOS = {
    "apertura": r"apertura(?:\s+de\s+(?:creditos?|(?:una\s+)?cuenta(?:\s+de\s+(?:ahorros?|aportaciones|creditos?))?))?",
    "actualizacion": r"actualizacion(?:\s+de\s+(?:creditos?|(?:una\s+)?cuenta(?:\s+de\s+(?:ahorros?|aportaciones|creditos?))?))?",

}


def normalizar(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", valor.casefold()) if not unicodedata.combining(c))


@dataclass(frozen=True)
class Datos:
    codigo: str = ""
    nombre: str = ""
    tipo: str = ""
    fecha: str = ""
    cuenta: str = ""


@dataclass(frozen=True)
class Lectura:
    datos: Datos
    observaciones: tuple[str, ...] = ()
    fuente: str = ""
    adicionales: dict[str, str] = field(default_factory=dict)


def clasificar_cuenta(valor):
    opcion = normalizar(" ".join(valor.split()))
    return {
        "aportacion": "APORTACIONES", "aportaciones": "APORTACIONES",
        "ahorro": "AHORROS", "ahorros": "AHORROS",
        "credito": "CREDITOS", "creditos": "CREDITOS",
    }.get(opcion, "")


def limpiar_nombre(valor):
    nombre = unicodedata.normalize("NFC", " ".join(valor.split()))
    # Las versiones anteriores podían dejar parte de la etiqueta en el campo.
    return re.sub(r"^(?:nombre\s+)?complet[oe]\s*:\s*", "", nombre, flags=re.IGNORECASE)


def validar(datos: Datos, confirmado=False) -> Lectura:
    codigo = datos.codigo.strip().upper()
    nombre = limpiar_nombre(datos.nombre)
    tipo = normalizar(" ".join(datos.tipo.split()))
    tipo = next((clave for clave, patron in TIPOS.items() if re.fullmatch(patron, tipo)), tipo)
    cuenta = clasificar_cuenta(datos.cuenta) or " ".join(datos.cuenta.split())
    fecha = datos.fecha.strip()
    avisos = []
    if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", codigo) or len(codigo) > 24 or not any(c.isdigit() for c in codigo):
        avisos.append("Código de afiliado ausente o inválido.")
    if (len(nombre.split()) < 2 or len(nombre) > 120
        or not all(c.isalpha() or c in " .'-’" for c in nombre)
        or any(not any(c.isalpha() for c in palabra) for palabra in nombre.split())):
        avisos.append(NOMBRE_INVALIDO)
    elif len(nombre.split()) == 2 and not confirmado:
        avisos.append(NOMBRE_CORTO)
    if tipo not in ACCIONES:
        avisos.append("Seleccione Apertura o Actualización como acción.")
    if cuenta not in CUENTAS:
        avisos.append("Seleccione Aportaciones, Ahorros o Créditos como tipo de cuenta.")
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
            fecha = date.fromisoformat(fecha).isoformat()
        else:
            coincidencia = re.fullmatch(r"(\d{1,2})([/.-])(\d{1,2})\2(\d{4})", fecha)
            if not coincidencia:
                raise ValueError
            dia, _, mes, anio = coincidencia.groups()
            fecha = date(int(anio), int(mes), int(dia)).isoformat()
    except ValueError:
        avisos.append("Fecha ausente o inválida. Use DD/MM/AAAA.")
    return Lectura(Datos(codigo, nombre, tipo, fecha, cuenta), tuple(avisos))


@dataclass(frozen=True)
class Linea:
    texto: str
    confianza: float
    caja: pymupdf.Rect


def agrupar_lineas(grupos):
    for palabras in grupos.values():
        grupo = []
        for palabra in sorted(palabras, key=lambda elemento: elemento.caja.x0):
            if grupo and palabra.caja.x0 - grupo[-1].caja.x1 > 2.3 * max(palabra.caja.height, grupo[-1].caja.height):
                yield unir_palabras(grupo)
                grupo = []
            grupo.append(palabra)
        if grupo:
            yield unir_palabras(grupo)


def unir_palabras(palabras):
    caja = pymupdf.Rect(palabras[0].caja)
    for palabra in palabras[1:]:
        caja |= palabra.caja
    confianza = min((p.confianza for p in palabras if any(c.isalnum() for c in p.texto)), default=100)
    return Linea(" ".join(p.texto for p in palabras), confianza, caja)


def lineas_pdf(pagina):
    grupos = {}
    for x0, y0, x1, y1, texto, bloque, linea, _ in pagina.get_text("words"):
        palabra = Linea(texto, 100, pymupdf.Rect(x0, y0, x1, y1))
        grupos.setdefault((bloque, linea), []).append(palabra)
    return list(agrupar_lineas(grupos))


def debajo_de(etiqueta, lineas, patrones):
    caja = etiqueta.caja
    vecinas = [
        linea for linea in lineas
        if abs(caja.x0 - linea.caja.x0) <= caja.height
        and 0.65 * caja.height <= linea.caja.y0 - caja.y0 <= 3.5 * caja.height
    ]
    if not vecinas:
        return "", etiqueta.confianza
    siguiente = min(vecinas, key=lambda linea: (linea.caja.y0, abs(caja.x0 - linea.caja.x0)))
    texto = normalizar(siguiente.texto)
    if detectar(texto, patrones) or OTRO_CAMPO.match(texto):
        return "", etiqueta.confianza
    return siguiente.texto, min(etiqueta.confianza, siguiente.confianza)


def interpretar(lineas, fuente, umbral, palabras=None):
    patrones = encabezados(PALABRAS_INICIALES if palabras is None else palabras)
    encontrados = {}
    for indice, linea in enumerate(lineas):
        texto, confianza = (linea.texto, linea.confianza) if isinstance(linea, Linea) else linea
        coincidencia = detectar(normalizar(texto), patrones)
        if not coincidencia:
            continue
        clave, etiqueta = coincidencia
        prefijo = etiqueta.start("valor")
        original = next((texto[pos:].strip() for pos in range(len(texto) + 1)
                         if len(normalizar(texto[:pos])) == prefijo), "")
        if not original and isinstance(linea, Linea):
            original, confianza = debajo_de(linea, lineas, patrones)
        elif not original and indice + 1 < len(lineas):
            siguiente, otra_confianza = lineas[indice + 1]
            normal = normalizar(siguiente)
            if not detectar(normal, patrones) and not OTRO_CAMPO.match(normal):
                original, confianza = siguiente, min(confianza, otra_confianza)
        if original:
            encontrados.setdefault(clave, []).append((original, confianza))
    valores, adicionales, avisos = {}, {}, []
    for clave, candidatos in encontrados.items():
        distintos = {normalizar(" ".join(valor.split())) for valor, _ in candidatos}
        if clave not in CAMPOS_FIJOS:
            if len(distintos) == 1 and min(conf for _, conf in candidatos) >= umbral:
                adicionales[clave] = candidatos[0][0]
            continue
        if clave == "cuenta":
            distintos = {clasificar_cuenta(valor) or normalizar(valor) for valor, _ in candidatos}
        if len(distintos) > 1:
            avisos.append(f"Se detectaron valores distintos para {clave}.")
            continue
        valores[clave] = candidatos[0][0]
        if min(confianza for _, confianza in candidatos) < umbral:
            avisos.append(f"Lectura OCR de baja confianza en {clave}.")
    resultado = validar(Datos(**valores))
    return Lectura(resultado.datos, (*resultado.observaciones, *avisos), fuente, adicionales)


def abrir_pdf(ruta: Path):
    documento = pymupdf.open(ruta)
    if not documento.is_pdf or documento.needs_pass or not documento.page_count or documento.is_repaired:
        documento.close()
        raise ValueError("PDF incompleto, dañado o protegido. Vuelva a escanear.")
    return documento


def lineas_ocr(pagina, tesseract, idioma):
    escala = min(300 / 72, 4000 / max(pagina.rect.width, pagina.rect.height))
    imagen = pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala), colorspace=pymupdf.csGRAY)
    argumentos = [tesseract, "stdin", "stdout", "-l", idioma, "--psm", "11"]
    ejecutable = Path(tesseract)
    if ejecutable.is_absolute():
        tessdata = ejecutable.parent / "tessdata"
        if tessdata.is_dir():
            argumentos.extend(("--tessdata-dir", str(tessdata)))
    argumentos.extend(("-c", "tessedit_create_tsv=1"))
    proceso = subprocess.run(
        argumentos,
        input=imagen.tobytes("png"), capture_output=True, check=True, timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lineas = {}
    lector = csv.DictReader(io.StringIO(proceso.stdout.decode("utf-8-sig")), delimiter="\t")
    campos_linea = ("block_num", "par_num", "line_num")
    if not {*campos_linea, "text", "conf", "left", "top", "width", "height"}.issubset(lector.fieldnames or ()):
        raise subprocess.SubprocessError("Tesseract no devolvió datos OCR en formato TSV.")
    for fila in lector:
        palabra = (fila["text"] or "").strip()
        if palabra:
            clave = tuple(fila[campo] for campo in campos_linea)
            x, y, ancho, alto = (int(fila[campo]) for campo in ("left", "top", "width", "height"))
            caja = pymupdf.Rect(x, y, x + ancho, y + alto)
            lineas.setdefault(clave, []).append(Linea(palabra, float(fila["conf"]), caja))
    return list(agrupar_lineas(lineas))


def extraer(ruta, tesseract, idioma, umbral, palabras=None):
    try:
        with abrir_pdf(ruta) as documento:
            pagina = documento[0]
            incorporado = interpretar(lineas_pdf(pagina), "Texto PDF", umbral, palabras)
            if not incorporado.observaciones or incorporado.observaciones == (NOMBRE_CORTO,):
                return incorporado
            try:
                ocr = interpretar(lineas_ocr(pagina, tesseract, idioma), "OCR", umbral, palabras)
            except (OSError, subprocess.SubprocessError):
                return Lectura(incorporado.datos, (*incorporado.observaciones,
                    "OCR no disponible. Revise Tesseract y el idioma configurado."), incorporado.fuente, incorporado.adicionales)
            campos = ("codigo", "nombre", "tipo", "fecha", "cuenta")
            diferencias = tuple(
                f"El texto del PDF y el OCR discrepan en {campo}."
                for campo in campos
                if getattr(incorporado.datos, campo) and getattr(ocr.datos, campo)
                and normalizar(getattr(incorporado.datos, campo)) != normalizar(getattr(ocr.datos, campo))
            )
            conflictos = tuple(aviso for aviso in incorporado.observaciones if "valores distintos" in aviso)
            if diferencias or conflictos:
                return Lectura(ocr.datos, (*ocr.observaciones, *diferencias, *conflictos), ocr.fuente, ocr.adicionales)
            return ocr if any(getattr(ocr.datos, campo) for campo in campos) else incorporado
    except (ValueError, RuntimeError, OSError):
        return Lectura(Datos(), ("PDF incompleto, dañado o protegido. Vuelva a escanear.",))
