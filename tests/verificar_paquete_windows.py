"""Crea una entrada rasterizada y verifica el resultado del ejecutable empaquetado."""
import argparse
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
    entrada = args.raiz / "PDF de prueba" / "portada.pdf"
    destino = args.raiz / "Archivo de prueba"
    original = args.raiz / "original.pdf"
    if args.paso == "preparar":
        entrada.parent.mkdir()
        flujo = Flujo(Configuracion(datos, (datos / "entrada",), datos / "expedientes", datos / "bitacora.xlsx"))
        try:
            flujo.configurar_rutas([entrada.parent], destino)
            flujo.configurar_palabras({"nombre": ["Socio titular"], "Tipo de cuenta": ["Producto"]})
        finally:
            flujo.close()
        crear_pdf(original, imagen=True, columnas=True, etiqueta_nombre="SOCIO TITULAR")
        entrada.write_bytes(original.read_bytes())
        return
    afiliado = destino / "000042 - Ana María Molina"
    assert {ruta.name for ruta in afiliado.iterdir()} == {"AHORROS", "APORTACIONES", "CREDITOS"}
    pdf = afiliado / "AHORROS" / "000042 - Ana María Molina - APERTURA - 2026-12-09.pdf"
    assert pdf.read_bytes() == original.read_bytes()
    assert entrada.read_bytes() == original.read_bytes()
    assert not (datos / "bitacora.xlsx").exists()
    with (destino / "bitacora.xlsx").open("rb") as archivo:
        libro = load_workbook(archivo)
        try:
            assert list(libro.active.values) == [
                ("Código de afiliado", "Nombre y apellidos"), ("000042", "Ana María Molina"),
            ]
        finally:
            libro.close()
    conexion = sqlite3.connect(datos / "control.sqlite3")
    try:
        fuente, estado, cuenta = conexion.execute("SELECT fuente, estado, cuenta FROM registros").fetchone()
        assert (fuente, estado) == ("OCR", "completado")
        assert cuenta == "AHORROS"
    finally:
        conexion.close()
    print("Instalación, rutas guardadas, OCR en español, clasificación, copia intacta y bitácora verificados.")


if __name__ == "__main__":
    main()
