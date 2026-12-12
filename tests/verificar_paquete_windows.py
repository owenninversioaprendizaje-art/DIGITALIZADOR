"""Crea una entrada rasterizada y verifica el resultado del ejecutable empaquetado."""
import argparse
import json
import sqlite3
from pathlib import Path

from openpyxl import load_workbook

from digitalizador.flujo import Configuracion, Flujo
from tests.test_flujo import crear_pdf


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paso", choices=("preparar", "verificar"))
    parser.add_argument("raiz", type=Path)
    args = parser.parse_args()
    datos = args.raiz / "datos"
    entrada = datos / "entrada" / "portada.pdf"
    original = args.raiz / "original.pdf"
    if args.paso == "preparar":
        flujo = Flujo(Configuracion(datos, (entrada.parent,), datos / "expedientes", datos / "bitacora.xlsx"))
        try:
            flujo.configurar_palabras({"nombre": ["Socio titular"], "Tipo de cuenta": ["Producto"]})
        finally:
            flujo.close()
        crear_pdf(original, imagen=True, columnas=True, etiqueta_nombre="SOCIO TITULAR")
        entrada.write_bytes(original.read_bytes())
        return
    afiliado = datos / "expedientes" / "000042 - Ana María Molina"
    assert {ruta.name for ruta in afiliado.iterdir()} == {"apertura", "actualizacion", "creditos"}
    pdf, = (afiliado / "apertura").glob("*.pdf")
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
        fuente, estado, adicionales = conexion.execute("SELECT fuente, estado, adicionales FROM registros").fetchone()
        assert (fuente, estado) == ("OCR", "completado")
        assert json.loads(adicionales) == {"Tipo de cuenta": "AHORRO"}
    finally:
        conexion.close()
    print("Instalación, OCR en español, palabras clave, campos adicionales y bitácora verificados.")


if __name__ == "__main__":
    main()
