# Manual de usuario

## Preparar el puesto de escaneo

El Digitalizador recibe PDF de expedientes de afiliados de la Cooperativa de Ahorro y Crédito Talanga. Lee la primera página y guarda el expediente completo. El escáner genera **un PDF multipágina por expediente**.

1. Extraiga el ZIP completo en una carpeta de trabajo de Windows con permiso de escritura. Mantenga la carpeta `ocr` junto a `Digitalizador.exe`. El motor y el idioma español vienen incluidos.
2. Use el programa de su escáner o impresora multifunción para generar un PDF multipágina por expediente. Use 300 dpi como punto de partida y escanee a doble cara si hay datos en ambos lados. Para Epson DS-530 II, puede usar Epson Scan 2 y Document Capture Pro.
3. Abra el Digitalizador y confirme que se muestra «Vigilando las carpetas de entrada». Guarde o copie el PDF a `datos\entrada`, junto al ejecutable.

Referencia: [Manual Epson del DS-530 II](https://files.support.epson.com/docid/cpd5/cpd59611.pdf).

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

Si el PDF ya está en la bandeja, selecciónelo y pulse **Volver a leer** para actualizar los datos sugeridos. Después abra **Revisar datos** para comprobarlos y confirmar el archivo.

1. En la alerta, pulse **Ver bandeja de revisión**. También puede usar el filtro **Requiere revisión**.
2. Seleccione el registro y pulse **Revisar datos**. Compare el número, el nombre, el trámite y la fecha con la portada. Use **Abrir PDF completo** para consultar las demás páginas.
3. Corrija los campos y pulse **Confirmar y archivar**. Escriba la fecha como `DD/MM/AAAA`.
4. Si el PDF está dañado, escanéelo de nuevo. Use **Retirar de revisión** para sacar la copia dañada de la bandeja activa. Permanece disponible con el filtro **Retirado**.

## Si algo queda pendiente

- **Excel pendiente.** El PDF ya se archivó. Cierre el libro y deje que el Digitalizador reintente la escritura. Si persiste, comunique el mensaje que aparece bajo la lista.
- **El PDF sigue en la entrada.** Compruebe que esté en la carpeta configurada y que Document Capture Pro haya terminado de escribirlo.
- **OCR no disponible.** Compruebe que extrajo todo el ZIP y que la carpeta `ocr` sigue junto al ejecutable.
- **Conflicto con un expediente existente.** Compare el código y el nombre con los documentos físicos antes de confirmar cualquier corrección.

## Primera prueba en la cooperativa

Abra PowerShell en la carpeta extraída y ejecute `.\Digitalizador.exe --piloto`. Use una portada ficticia y un PDF de dos páginas. Confirme la lectura, verifique que se crean las tres subcarpetas y abra el PDF para comprobar que contiene ambas páginas. Revise que Excel tiene dos columnas. Repita con una portada sin fecha y corrija el dato desde la bandeja. Antes de operar automáticamente, pruebe formatos antiguos y recientes representativos.
