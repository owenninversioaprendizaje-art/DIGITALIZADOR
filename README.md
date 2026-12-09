# DIGITALIZADOR

Aplicación de escritorio para la Cooperativa de Ahorro y Crédito Talanga. Recibe un PDF por expediente, lee sus datos de portada y conserva todas sus páginas.

```mermaid
flowchart TD
    A["PDF escaneado"] --> B["Leer datos de la primera página"]
    B --> C{"¿Datos válidos?"}
    C -->|Revisión| E["Avisar y corregir datos"]
    E -->|Confirmar| C
    C -->|Sí| D["Crear o reutilizar carpeta del afiliado"]
    D --> F["Crear las tres subcarpetas"]
    F --> G["Guardar PDF completo según el tipo"]
    G --> H["Registrar código y nombre en el Excel aparte"]
```

La carpeta del afiliado se llama `Número - Nombre completo`. Siempre contiene `apertura`, `actualizacion` y `creditos`. La bitácora .xlsx se ubica fuera de los expedientes y se actualiza con dos datos por afiliado: número y nombre.

- [Manual de usuario](manuales/Manual-de-usuario.md)
- [Manual técnico](manuales/Manual-tecnico.md)

## Ejecutar desde el código

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m digitalizador --piloto
```

## Compilar en Windows x64

Con Python 3.12 x64 instalado, ejecute `powershell -File scripts/Compilar-Windows.ps1`. El binario se genera en `dist/Digitalizador.exe`. El flujo **Ejecutable de Windows** también puede compilarlo en GitHub Actions. La aplicación utiliza una instalación de Tesseract con el idioma español para el OCR.

Las pruebas se ejecutan con `python -m unittest discover -s tests -v`.
