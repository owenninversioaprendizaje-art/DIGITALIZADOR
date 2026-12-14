# Manual técnico

## Arquitectura

Aplicación de escritorio en Python 3.12 con Tkinter. Un trabajador vigila las entradas y administra la cola persistente en SQLite. PyMuPDF lee y rasteriza la primera página. Tesseract hace OCR local en español (`spa`) cuando falta texto suficiente. openpyxl actualiza la bitácora .xlsx mediante reemplazo del archivo.

- `digitalizador/__main__.py` resuelve parámetros y comprueba que las carpetas de PDF y la ruta de la bitácora estén separadas.
- `digitalizador/flujo.py` recibe PDF, calcula SHA-256 para detectar copias idénticas y administra archivo, revisión y reintentos.
- `digitalizador/extraccion.py` valida código, nombre, clase y fecha. Las lecturas incompletas, discordantes o de baja confianza pasan a revisión.
- `digitalizador/bitacora.py` escribe número y nombre con una fila por código, conservando los ceros iniciales.
- `digitalizador/interfaz.py` contiene la bandeja, el editor y la comunicación con el trabajador.

El flujo persiste estados de recibido, revisión, archivado pendiente, Excel pendiente, completado y retirado. El original permanece en la entrada. Al archivar se conserva una copia íntegra del PDF. La huella SHA-256 evita que un original existente se archive dos veces. La bitácora permanece fuera del árbol de expedientes y se actualiza después de guardar el PDF.

## Rutas y parámetros

La pantalla **Configurar rutas** conserva las entradas y el destino en los ajustes locales de SQLite. El destino reúne las carpetas de afiliados y `bitacora.xlsx`. Los argumentos de ruta en PowerShell prevalecen para esa ejecución. Un cambio de destino desde la pantalla requiere resolver primero los registros en proceso y las escrituras pendientes de Excel.

Al abrir el ejecutable, `datos` se crea junto a `Digitalizador.exe`. En modo código se usa `datos` dentro del directorio de trabajo. Con los valores predeterminados se vigila `datos\entrada`, se guarda en `datos\expedientes` y se escribe en `datos\bitacora.xlsx`. La cola y las copias de revisión se mantienen bajo `datos`.

- `--datos` selecciona el almacenamiento local de control.
- `--entrada` se repite para cada escáner. Cada equipo escribe en su propia carpeta.
- `--expedientes` indica la raíz del archivo. `--excel` indica el libro aparte. `--hoja` selecciona la hoja si el libro existente tiene varias.
- `--piloto` pide confirmar cada portada. `--tesseract` permite indicar una instalación personalizada. `--idioma` cambia el idioma.
- `--umbral` usa 75 como valor inicial de confianza y `--espera` usa 5 segundos de estabilidad antes de revisar el PDF.

```powershell
.\Digitalizador.exe --piloto `
  --datos "C:\Digitalizador\datos" `
  --entrada "C:\Escaneos\Epson1" `
  --entrada "C:\Escaneos\Epson2" `
  --expedientes "D:\Archivo\Expedientes" `
  --excel "D:\Control\Bitacora.xlsx"
```

Use una sola instancia escritora para el archivo y la bitácora. Mantenga la carpeta de control en almacenamiento local. Para usar un Excel existente, pruebe con una copia y confirme los encabezados en la primera fila. Se aceptan, por ejemplo, «Código de afiliado» y «Nombre y apellidos».

## Generar el ejecutable de Windows

En Windows x64, instale Python 3.12 x64, 7-Zip e Inno Setup 6, y abra PowerShell en la carpeta del proyecto. Se puede compilar desde un entorno virtual.

```powershell
py -3.12 -m venv .venv
powershell -File .\scripts\Compilar-Windows.ps1 `
  -Python .\.venv\Scripts\python.exe
```

El script genera `dist\instalador\Instalar-Digitalizador.exe`. Incluye Tesseract de Windows x64, sus DLL y el modelo `spa.traineddata`. Verifica las descargas por SHA-256. El ejecutable busca primero el motor en `ocr`. Con `--tesseract` se puede indicar otro motor. Para distribuirlo, conserve toda la carpeta. El equipo del operario requiere el software de su escáner para generar los PDF.

El flujo **Ejecutable de Windows** realiza la misma compilación en GitHub Actions. La prueba procesa un PDF rasterizado en español, comprueba el expediente y la bitácora, y publica **DIGITALIZADOR-Instalador-x64**.

## Ajustes de lectura

SQLite guarda las etiquetas en la tabla `ajustes` y los datos adicionales en la columna `adicionales` del expediente digital. La versión agrega esa columna al abrir una base anterior. El tipo de cuenta controla la subcarpeta. La acción determina el texto que acompaña el código, nombre y fecha en el nombre del PDF. Los expedientes archivados en versiones anteriores conservan su ubicación.

## Verificar y mantener

Ejecute `python -m unittest discover -s tests -v`. Las pruebas usan PDF y libros temporales. Cubren el flujo de las dos entradas, OCR si Tesseract está disponible, revisión, preservación del PDF, control de duplicados y recuperación de registros pendientes en Excel.

Antes de usar datos de producción, valide en Windows con el Epson DS-530 II, los formatos de portada de la cooperativa y una copia del Excel vigente. Durante el piloto compare los resultados con los originales, incluidos ceros iniciales, nombres con tildes, clasificación y documentos con anexos. La automatización procesa un expediente por PDF. La separación de varios afiliados en un mismo PDF queda fuera de esta versión.

Para respaldar, cierre la aplicación y Excel. Copie la carpeta local de control completa, los expedientes y la bitácora. Mantenga originales, copias y SQLite dentro del almacenamiento de la cooperativa. Cuando Excel esté bloqueado, cierre el libro y compruebe que el estado cambie de **Excel pendiente** a **Completado**.
