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

La carpeta del afiliado se llama `Número - Nombre completo`. Siempre contiene `APORTACIONES`, `AHORROS` y `CREDITOS`. El tipo de cuenta elige la subcarpeta. La acción (Apertura o Actualización) figura en el nombre de la copia junto al código, el nombre y la fecha. La bitácora .xlsx se ubica fuera de los expedientes y se actualiza con dos datos por afiliado: número y nombre.

- [Manual de usuario](manuales/Manual-de-usuario.md)
- [Manual técnico](manuales/Manual-tecnico.md)

## Descargar para Windows

- [Instalar-Digitalizador.exe](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases/latest/download/Instalar-Digitalizador.exe)
- [PDF de prueba](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases/latest/download/Ejemplos-Digitalizador.zip)

Cada cambio publicado en `main` genera una descarga permanente en [Releases](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases) si el instalador pasa la prueba de Windows.

## Instalar y configurar

Ejecute `Instalar-Digitalizador.exe` para instalar la aplicación con el OCR en español. Abra **Palabras clave** para agregar etiquetas a los campos del expediente o incorporar campos adicionales. Consulte estos últimos al seleccionar un PDF. La bitácora registra el número y el nombre.

En **Configurar rutas**, agrega las carpetas de entrada y selecciona el destino. En el destino se crean las carpetas de los afiliados y `bitacora.xlsx` cuando se registra el primer expediente. El programa recuerda estas rutas al reiniciar.

Copia los PDF de `ejemplos/` a la carpeta de entrada para probar. La aplicación conserva los PDF en la entrada. Un nombre de dos palabras, una acción ausente o una cuenta sin clasificar requieren confirmación. Los registros con datos coincidentes pasan a revisión. Escribe una observación que identifique el documento para archivarlo. Puedes eliminar de revisión la copia de trabajo de un PDF incorrecto.

## Ejecutar desde el código

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m digitalizador --piloto
```

## Compilar en Windows x64

Con Python 3.12 x64 y 7-Zip e Inno Setup 6 instalados, ejecute `powershell -File scripts/Compilar-Windows.ps1`. El instalador se genera en `dist/instalador/Instalar-Digitalizador.exe`. El flujo **Ejecutable de Windows** compila y verifica ese paquete en GitHub Actions. Para usarlo, extraiga el ZIP completo y abra el ejecutable. El OCR en español viene incluido. El escáner o la impresora multifunción debe poder generar un PDF por expediente.

Las pruebas se ejecutan con `python -m unittest discover -s tests -v`.
