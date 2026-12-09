param(
    [Parameter(Mandatory = $true)][string]$Destino,
    [Parameter(Mandatory = $true)][string]$Temporal
)
$ErrorActionPreference = "Stop"

function Obtener-ArchivoVerificado {
    param([string]$Url, [string]$Archivo, [string]$Sha256)
    Invoke-WebRequest -Uri $Url -OutFile $Archivo
    if ((Get-FileHash -LiteralPath $Archivo -Algorithm SHA256).Hash -ne $Sha256) {
        throw "La descarga no coincide con el SHA-256 esperado: $Archivo"
    }
}

$instalador = Join-Path $Temporal "tesseract-setup.exe"
$extraido = Join-Path $Temporal "tesseract-extraido"
$origen = "https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe"
$modelos = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/923915d4ced2a7235221788285785a29c4a42d4a"
Obtener-ArchivoVerificado $origen $instalador "bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4"

$compresor = Get-Command 7z.exe -ErrorAction SilentlyContinue
$ruta7z = if ($compresor) { $compresor.Source } else { Join-Path $env:ProgramFiles "7-Zip\7z.exe" }
if (-not (Test-Path -LiteralPath $ruta7z)) {
    throw "La compilación requiere 7-Zip para extraer el instalador de Tesseract."
}
& $ruta7z x $instalador "-o$extraido" -y | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo extraer el instalador de Tesseract."
}
$modelosDestino = Join-Path $Destino "tessdata"
New-Item -ItemType Directory -Force -Path $modelosDestino | Out-Null
Copy-Item -LiteralPath (Join-Path $extraido "tesseract.exe") -Destination $Destino
Get-ChildItem -LiteralPath $extraido -File -Filter "*.dll" | Copy-Item -Destination $Destino
$avisos = Join-Path $Destino "licencias"
New-Item -ItemType Directory -Force -Path $avisos | Out-Null
Get-ChildItem -LiteralPath $extraido -File | Where-Object {
    $_.Name -match 'license|licence|copying|notice|copyright|authors'
} | Copy-Item -Destination $avisos
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/tesseract-ocr/tesseract/5.5.3/LICENSE" -OutFile (Join-Path $avisos "Tesseract-LICENSE.txt")
Invoke-WebRequest -Uri "$modelos/README.md" -OutFile (Join-Path $avisos "Tessdata-README.md")
Obtener-ArchivoVerificado "$modelos/spa.traineddata" (Join-Path $modelosDestino "spa.traineddata") "6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464"
@"
Tesseract OCR 5.5.3, compilación de UB Mannheim. Motor y DLL de la distribución original.
Instalador: $origen
Código fuente: https://github.com/tesseract-ocr/tesseract/tree/5.5.3
Guía de UB Mannheim: https://github.com/UB-Mannheim/tesseract/wiki
Modelos: https://github.com/tesseract-ocr/tessdata_fast/tree/923915d4ced2a7235221788285785a29c4a42d4a
"@ | Set-Content -LiteralPath (Join-Path $avisos "Origen.txt") -Encoding utf8

$idiomas = & (Join-Path $Destino "tesseract.exe") --list-langs --tessdata-dir $modelosDestino
if ($LASTEXITCODE -ne 0 -or $idiomas -notcontains "spa") {
    throw "El paquete OCR no puede cargar el modelo en español."
}
