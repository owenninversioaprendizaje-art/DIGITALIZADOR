import argparse
import os
import sys
from pathlib import Path

from digitalizador.flujo import Configuracion


def configurar():
    carpeta_base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path.cwd()
    tesseract_local = carpeta_base / "ocr" / "tesseract.exe"
    tesseract = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe"
    if tesseract_local.is_file():
        tesseract = tesseract_local
    tesseract_predeterminado = str(tesseract) if tesseract.is_file() else "tesseract"
    parser = argparse.ArgumentParser(description="Digitalizador de expedientes de afiliados")
    parser.add_argument("--datos", type=Path, default=carpeta_base / "datos")
    parser.add_argument("--entrada", type=Path, action="append")
    parser.add_argument("--expedientes", type=Path)
    parser.add_argument("--excel", type=Path)
    parser.add_argument("--hoja")
    parser.add_argument("--tesseract", default=tesseract_predeterminado)
    parser.add_argument("--idioma", default="spa")
    parser.add_argument("--umbral", type=float, default=75)
    parser.add_argument("--espera", type=float, default=5)
    parser.add_argument("--piloto", action="store_true")
    parser.add_argument("--diagnostico", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    raiz = args.datos.resolve()
    entradas = tuple(ruta.resolve() for ruta in (args.entrada or [raiz / "entrada"]))
    expedientes = (args.expedientes or raiz / "expedientes").resolve()
    excel = (args.excel or raiz / "bitacora.xlsx").resolve()
    if excel.suffix.lower() != ".xlsx":
        parser.error("La bitácora debe ser un archivo .xlsx.")
    if not 0 <= args.umbral <= 100 or not 1 <= args.espera <= 600:
        parser.error("Use un umbral entre 0 y 100 y una espera entre 1 y 600 segundos.")
    carpetas = (*entradas, expedientes, raiz / "revision")
    for indice, ruta in enumerate(carpetas):
        if raiz.is_relative_to(ruta) or any(ruta.is_relative_to(otra) or otra.is_relative_to(ruta)
                                             for otra in carpetas[indice + 1:]):
            parser.error("Entrada, expedientes y revisión deben usar carpetas independientes.")
    if any(excel.is_relative_to(ruta) for ruta in carpetas):
        parser.error("La bitácora debe estar fuera de las carpetas de PDF.")
    return Configuracion(raiz, entradas, expedientes, excel, args.hoja, args.tesseract, args.idioma,
                         args.umbral, args.espera, args.piloto), args.diagnostico


def main():
    config, diagnostico = configurar()
    from digitalizador.interfaz import ejecutar

    ejecutar(config, diagnostico)


if __name__ == "__main__":
    main()
