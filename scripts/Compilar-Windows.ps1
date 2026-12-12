param([string]$Python = "python")
$ErrorActionPreference = "Stop"
if ([Environment]::OSVersion.Platform -ne "Win32NT") {
    throw "Ejecute este script en Windows de 64 bits."
}
Set-Location (Split-Path $PSScriptRoot)
function Ejecutar-Python {
    param([string[]]$Argumentos)
    & $Python @Argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "Python terminó con código $LASTEXITCODE"
    }
}
Ejecutar-Python @("-c", "import sys, struct; assert sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8")
Ejecutar-Python @("-m", "pip", "install", "-r", "requirements-build.txt")
Ejecutar-Python @("-m", "unittest", "discover", "-s", "tests", "-v")
Ejecutar-Python @("-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--name", "Digitalizador", "--paths", ".", "digitalizador/__main__.py")
$prueba = New-Item -ItemType Directory -Path (Join-Path ([System.IO.Path]::GetTempPath()) ("Digitalizador-" + [guid]::NewGuid()))
$paquete = Join-Path (Get-Location) "dist\paquete"
$ocr = Join-Path $paquete "ocr"
$resultado = Join-Path $prueba.FullName "resultado.txt"
$datos = Join-Path $prueba.FullName "datos"
$argumentos = '--datos "' + $datos + '" --espera 1 --diagnostico "' + $resultado + '"'
if (Test-Path -LiteralPath $paquete) {
    Remove-Item -LiteralPath $paquete -Recurse -Force
}
try {
    & (Join-Path $PSScriptRoot "Preparar-OCR-Windows.ps1") -Destino $ocr -Temporal $prueba.FullName
    Copy-Item -LiteralPath ".\dist\Digitalizador.exe" -Destination $paquete
    $inno = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    $compilador = if ($inno) { $inno.Source } else { Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe" }
    if (-not (Test-Path -LiteralPath $compilador)) {
        throw "Falta el compilador de Inno Setup 6."
    }
    & $compilador (Join-Path $PSScriptRoot "Digitalizador.iss")
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo generar el instalador."
    }
    $instalador = Join-Path (Get-Location) "dist\instalador\Instalar-Digitalizador.exe"
    $instalado = Join-Path $prueba.FullName "App instalada"
    $opciones = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR="' + $instalado + '"'
    $setup = Start-Process -FilePath $instalador -ArgumentList $opciones -Wait -PassThru
    $ejecutable = Join-Path $instalado "Digitalizador.exe"
    if ($setup.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $ejecutable)) {
        throw "La prueba de instalación falló."
    }
    Ejecutar-Python @("-m", "tests.verificar_paquete_windows", "preparar", $prueba.FullName)
    $proceso = Start-Process -FilePath $ejecutable -ArgumentList $argumentos -PassThru
    if (-not $proceso.WaitForExit(90000)) {
        & taskkill.exe /PID $proceso.Id /T /F
        throw "El ejecutable no completó la prueba de OCR."
    }
    if ($proceso.ExitCode -ne 0 -or -not (Test-Path $resultado) -or (Get-Content $resultado -Raw).Trim() -ne "OK") {
        throw "El ejecutable no completó el flujo de prueba."
    }
    Ejecutar-Python @("-m", "tests.verificar_paquete_windows", "verificar", $prueba.FullName)
    Get-FileHash $instalador -Algorithm SHA256
    $desinstalador = Get-ChildItem -LiteralPath $instalado -File -Filter "unins*.exe" | Select-Object -First 1
    if ($desinstalador) {
        $desinstalacion = Start-Process -FilePath $desinstalador.FullName -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Wait -PassThru
        if ($desinstalacion.ExitCode -ne 0) {
            throw "La prueba de desinstalación falló."
        }
    }
} finally {
    Remove-Item -LiteralPath $prueba.FullName -Recurse -Force
}
