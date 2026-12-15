# Manual de usuario

## Preparar el puesto de escaneo

El Digitalizador recibe PDF de expedientes de afiliados de la Cooperativa de Ahorro y Crédito Talanga. Lee la primera página y guarda el expediente completo. El escáner genera **un PDF multipágina por expediente**.

1. Extraiga el ZIP y ejecute `Instalar-Digitalizador.exe`. El asistente permite elegir la carpeta de instalación y crear un acceso directo. El OCR en español viene incluido.
2. Abra **Digitalizador** desde Inicio. Use **Carpetas de entrada** para localizar la carpeta que vigila el programa. Confirme que se muestra «Vigilando las carpetas de entrada».
3. Use el programa de su escáner o impresora para generar un PDF por expediente. Use 300 dpi como punto de partida y escanee a doble cara si hay datos en ambos lados. Guarde o copie el PDF en la carpeta de entrada.

Referencia: [Manual Epson del DS-530 II](https://files.support.epson.com/docid/cpd5/cpd59611.pdf).

## Elegir las carpetas de trabajo

1. Pulsa **Configurar rutas** y agrega la carpeta donde vas a depositar los PDF. Quita la entrada anterior si solo quieres vigilar la nueva. En producción, elige la carpeta donde el escáner guarda los documentos.
2. En **Carpeta de destino**, pulsa **Examinar** y selecciona otra carpeta. DIGITALIZADOR creará allí las carpetas de los afiliados y `bitacora.xlsx` al completar el primer expediente.
3. Pulsa **Guardar rutas**. Puedes cerrar y abrir la aplicación sin volver a configurarlas.
4. Para hacer una prueba, coloca copias de los PDF en la entrada. DIGITALIZADOR deja los PDF originales en esa carpeta y archiva una copia. Abre el destino desde **Carpetas de entrada > Abrir carpeta de destino** y revisa el archivo y la bitácora.

## Configurar palabras clave

1. Abra **Palabras clave**. En **Campos del expediente**, escriba las etiquetas que aparecen en sus portadas separadas por comas. Por ejemplo, para el nombre, agregue «Titular» o «Socio titular».
2. Para añadir un dato, ingrese el nombre del campo y sus etiquetas en **Campos adicionales** y pulse **Agregar o editar**. Por ejemplo, puede configurar «Agencia» para buscar «Sucursal» u «Oficina». El tipo de cuenta se configura en Campos del expediente.
3. Pulse **Guardar palabras clave**. Los nuevos PDF usan esos ajustes. Para aplicar los cambios a un PDF en revisión, selecciónelo y pulse **Volver a leer**.
4. Seleccione un PDF para ver los datos adicionales en la parte inferior de la lista. Si un campo adicional queda ambiguo o es ilegible, se deja sin valor. La bitácora Excel registra el código y nombre del afiliado.

## Escanear y verificar

1. Coloque primero la hoja con el número de afiliado, el nombre completo, la acción, el tipo de cuenta y la fecha. A continuación, coloque todas las páginas de ese expediente.
2. Escanee el expediente y espere a que el PDF aparezca en el Digitalizador.
3. Cuando el registro esté **Completado**, use **Abrir PDF** para revisar el resultado o **Abrir bitácora** para buscar al afiliado. Cierre el Excel una vez revisado para que el programa pueda actualizarlo.
4. Continúe con el siguiente expediente. Cada lote físico de un afiliado debe terminar en un PDF propio.

Si un PDF tiene datos incompletos, ilegibles o iguales a los de otro registro, aparecerá en **Requiere revisión**. Los demás PDF siguen procesándose. Puede atender la bandeja mientras el programa continúa con el lote.

La carpeta del afiliado lleva el número y el nombre completo, por ejemplo `000042 - Ana María Molina`. Siempre contiene tres subcarpetas, incluso si están vacías. El programa deposita una copia íntegra del PDF en la que corresponda.

- Aportaciones → `APORTACIONES`
- Ahorros → `AHORROS`
- Créditos → `CREDITOS`

La copia sigue el formato `Código - Nombre completo - ACCIÓN - AAAA-MM-DD.pdf`. La acción es Apertura o Actualización. Si dos PDF distintos coinciden en ese nombre, el segundo lleva un sufijo para identificarlo.

El archivo `bitacora.xlsx` se guarda aparte. Cada afiliado tiene una sola fila con el número y el nombre. Un trámite posterior agrega otro PDF al expediente y conserva la fila existente.

## Corregir un expediente

Si el PDF ya está en la bandeja, selecciónelo y pulse **Volver a leer** para actualizar los datos sugeridos. Después abra **Revisar datos** para comprobarlos y confirmar el archivo.

1. En la alerta, pulse **Ver bandeja de revisión**. También puede usar el filtro **Requiere revisión**.
2. Seleccione el registro y pulse **Revisar datos**. Compare el código, el nombre, la acción, el tipo de cuenta y la fecha con la portada. Use **Abrir PDF completo** para consultar las demás páginas.
3. Corrija los campos. Si el cliente tiene un solo nombre y un apellido, conserve el nombre correcto. Escriba la fecha como `DD/MM/AAAA` y pulse **Confirmar y archivar**.
4. Si otro registro tiene los mismos datos, describa en **Observaciones del operador** qué documento está archivando, por ejemplo `Contrato firmado` o `Comprobante de autorización`. Use una descripción distinta para cada documento que comparta esos datos. Si la descripción ya existe, el programa mantiene el PDF en revisión.
5. Si el documento no corresponde o está dañado, selecciónelo y pulse **Eliminar de revisión**. Confirme para borrar su copia de trabajo. El original permanece en la carpeta de entrada. El registro se conserva como **Retirado** para evitar que vuelva a entrar automáticamente.

Un afiliado puede tener varios PDF, incluso con la misma acción y fecha. El programa compara el código, nombre, acción, cuenta, fecha y los campos adicionales extraídos. Cuando coinciden con un registro archivado o en proceso de archivo, solicita revisión. La observación queda guardada con el registro y permite distinguir documentos legítimos. La bitácora Excel mantiene una fila por afiliado.

Para varias computadoras, configure una entrada por estación y el mismo destino compartido. Todas deben tener permisos de lectura y escritura en el destino. El programa guarda allí la carpeta `.digitalizador-indice` para comparar registros entre estaciones. Conserve esa carpeta junto con los expedientes y la bitácora. Los archivos que ya estaban en el historial local se incorporan al índice al abrir la versión nueva. Los PDF archivados fuera del historial no se incorporan automáticamente.

## Si algo queda pendiente

- **Excel pendiente.** El PDF ya se archivó. Cierre el libro y deje que el Digitalizador reintente la escritura. Si persiste, comunique el mensaje que aparece bajo la lista.
- **El PDF sigue en la entrada.** El original se conserva. Compruebe el estado del expediente en la lista.
- **OCR no disponible.** Compruebe que extrajo todo el ZIP y que la carpeta `ocr` sigue junto al ejecutable.
- **Conflicto con un expediente existente.** Compare el código y el nombre con los documentos físicos antes de confirmar cualquier corrección.

## Actualizar desde una versión anterior

Cierre ambas versiones. Para conservar la cola y ubicaciones de trabajo, elija en el instalador la carpeta donde ya se encuentran el ejecutable y `datos`. Compruebe desde **Carpetas de entrada** que la ruta es la esperada. Si instala en una carpeta nueva, puede iniciar el nuevo ejecutable con `--datos` apuntando a la carpeta antigua. Si utilizaba otras rutas personalizadas, mantenga también esos parámetros.

## Primera prueba en la cooperativa

Abra PowerShell en la carpeta de instalación y ejecute `.\Digitalizador.exe --piloto`. Use una portada ficticia y un PDF de dos páginas. Confirme la lectura, verifique que se crean las tres subcarpetas y abra el PDF para comprobar que contiene ambas páginas. Revise que Excel tiene dos columnas. Repita con una portada sin fecha y corrija el dato desde la bandeja. Antes de operar automáticamente, pruebe formatos antiguos y recientes representativos.
