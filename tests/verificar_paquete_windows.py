"""Crea una entrada rasterizada y verifica el resultado del ejecutable empaquetado."""
import argparse
import sqlite3
from pathlib import Path

from openpyxl import load_workbook

from tests.test_flujo import crear_pdf


PORTADA = (
    "Código de afiliado: 000042",
    "Nombre y apellidos: Ana María Molina",
    "Tipo de registro: Actualización",
    "Fecha de registro: 05/12/2026",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paso", choices=("preparar", "verificar"))
    parser.add_argument("raiz", type=Path)
    args = parser.parse_args()
    datos = args.raiz / "datos"
    entrada = datos / "entrada" / "portada.pdf"
    original = args.raiz / "original.pdf"
    if args.paso == "preparar":
        entrada.parent.mkdir(parents=True)
        crear_pdf(original, PORTADA, imagen=True)
        entrada.write_bytes(original.read_bytes())
        return
    afiliado = datos / "expedientes" / "000042 - Ana María Molina"
    assert {ruta.name for ruta in afiliado.iterdir()} == {"apertura", "actualizacion", "creditos"}
    pdf, = (afiliado / "actualizacion").glob("*.pdf")
    assert pdf.read_bytes() == original.read_bytes()
    assert not entrada.exists()
    with (datos / "bitacora.xlsx").open("rb") as archivo:
        libro = load_workbook(archivo)
        try:
            assert list(libro.active.values) == [
                ("Código de afiliado", "Nombre y apellidos"), ("000042", "Ana María Molina"),
            ]
        finally:
            libro.close()
    conexion = sqlite3.connect(datos / "control.sqlite3")
    try:
        assert conexion.execute("SELECT fuente, estado FROM registros").fetchall() == [("OCR", "completado")]
    finally:
        conexion.close()
    print("OCR integrado en español, archivo y bitácora verificados.")


if __name__ == "__main__":
    main()
