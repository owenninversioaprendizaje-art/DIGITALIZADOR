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

## Descargar para Windows

- [Instalar-Digitalizador.exe](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases/latest/download/Instalar-Digitalizador.exe)
- [Cinco PDF de prueba](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases/latest/download/Ejemplos-Digitalizador.zip)

Cada cambio publicado en `main` genera una descarga permanente en [Releases](https://github.com/owenninversioaprendizaje-art/DIGITALIZADOR/releases) si el instalador pasa la prueba de Windows.

## Instalar y configurar

Ejecute `Instalar-Digitalizador.exe` para instalar la aplicación con el OCR en español. Abra **Palabras clave** para agregar etiquetas a los cuatro campos del expediente o incorporar campos adicionales. Consulte estos últimos al seleccionar un PDF. La bitácora registra el número y el nombre.

En **Configurar rutas**, agrega las carpetas de entrada y selecciona el destino. En el destino se crean las carpetas de los afiliados y `bitacora.xlsx` cuando se registra el primer expediente. El programa recuerda estas rutas al reiniciar.

Copia los cinco PDF de `ejemplos/` a la carpeta de entrada para probar. La aplicación retira las copias de esa carpeta al incorporarlas. Con un destino nuevo, el resultado esperado son cinco carpetas de afiliados y cinco filas en `bitacora.xlsx`, además de los encabezados.

## Ejecutar desde el código

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m digitalizador --piloto
```

## Compilar en Windows x64

Con Python 3.12 x64 y 7-Zip e Inno Setup 6 instalados, ejecute `powershell -File scripts/Compilar-Windows.ps1`. El instalador se genera en `dist/instalador/Instalar-Digitalizador.exe`. El flujo **Ejecutable de Windows** compila y verifica ese paquete en GitHub Actions. Para usarlo, extraiga el ZIP completo y abra el ejecutable. El OCR en español viene incluido. El escáner o la impresora multifunción debe poder generar un PDF por expediente.

Las pruebas se ejecutan con `python -m unittest discover -s tests -v`.
