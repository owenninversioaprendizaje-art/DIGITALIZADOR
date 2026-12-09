# Manual de usuario

## Preparar el puesto de escaneo

El Digitalizador recibe PDF de expedientes de afiliados de la Cooperativa de Ahorro y Crédito Talanga. Lee la primera página y guarda el expediente completo. El escáner genera **un PDF multipágina por expediente**.

1. Extraiga el paquete en una carpeta de trabajo de Windows donde tenga permiso de escritura.
2. Instale Epson Scan 2 y Document Capture Pro para el Epson DS-530 II. Configure un trabajo que guarde como PDF multipágina y asigne un nombre único por escaneo. Use 300 dpi como punto de partida y escaneo a doble cara si hay datos en ambos lados.
3. Instale Tesseract OCR con el idioma español. El personal de soporte puede comprobarlo ejecutando `tesseract --list-langs` y verificando que aparezca `spa`.
4. Abra el Digitalizador y confirme que se muestra «Vigilando las carpetas de entrada». En la configuración predeterminada, Epson debe guardar los PDF en `datos\entrada`.

Referencias: [Manual Epson del DS-530 II](https://files.support.epson.com/docid/cpd5/cpd59611.pdf) y [guía de instalación de Tesseract](https://github.com/tesseract-ocr/tessdoc/blob/main/Installation.md).

## Escanear y verificar

1. Coloque primero la hoja con el número de afiliado, el nombre completo, el tipo de trámite y la fecha. A continuación, coloque todas las páginas de ese expediente.
2. Escanee el expediente y espere a que el PDF aparezca en el Digitalizador.
3. Cuando el registro esté **Completado**, use **Abrir PDF** para revisar el resultado o **Abrir bitácora** para buscar al afiliado. Cierre el Excel una vez revisado para que el programa pueda actualizarlo.
4. Continúe con el siguiente expediente. Cada lote físico de un afiliado debe terminar en un PDF propio.

La carpeta del afiliado lleva el número y el nombre completo, por ejemplo `000042 - Ana María Molina`. Siempre contiene tres subcarpetas, incluso si están vacías. El programa deposita una copia íntegra del PDF en la que corresponda.

- Apertura → `apertura`
- Actualización → `actualizacion`
- Crédito → `creditos`

El archivo `bitacora.xlsx` se guarda aparte. Cada afiliado tiene una sola fila con el número y el nombre. Un trámite posterior agrega otro PDF al expediente y conserva la fila existente.

## Corregir un expediente

1. En la alerta, pulse **Ver bandeja de revisión**. También puede usar el filtro **Requiere revisión**.
2. Seleccione el registro y pulse **Revisar datos**. Compare el número, el nombre, el trámite y la fecha con la portada. Use **Abrir PDF completo** para consultar las demás páginas.
3. Corrija los campos y pulse **Confirmar y archivar**. Escriba la fecha como `DD/MM/AAAA`.
4. Si el PDF está dañado, escanéelo de nuevo. Use **Retirar de revisión** para sacar la copia dañada de la bandeja activa. Permanece disponible con el filtro **Retirado**.

## Si algo queda pendiente

- **Excel pendiente.** El PDF ya se archivó. Cierre el libro y deje que el Digitalizador reintente la escritura. Si persiste, comunique el mensaje que aparece bajo la lista.
- **El PDF sigue en la entrada.** Compruebe que esté en la carpeta configurada y que Document Capture Pro haya terminado de escribirlo.
- **OCR no disponible.** Solicite a soporte que confirme la instalación de Tesseract y del idioma español.
- **Conflicto con un expediente existente.** Compare el código y el nombre con los documentos físicos antes de confirmar cualquier corrección.

## Primera prueba en la cooperativa

Use el modo piloto con una portada ficticia y un PDF de dos páginas. Confirme la lectura, verifique que se crean las tres subcarpetas y abra el PDF para comprobar que contiene ambas páginas. Revise que Excel tiene dos columnas. Repita con una portada sin fecha y corrija el dato desde la bandeja. Antes de operar automáticamente, pruebe formatos antiguos y recientes representativos.
