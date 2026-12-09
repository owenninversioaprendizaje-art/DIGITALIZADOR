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
$resultado = Join-Path $prueba.FullName "resultado.txt"
$datos = Join-Path $prueba.FullName "datos"
$argumentos = '--datos "' + $datos + '" --diagnostico "' + $resultado + '"'
$proceso = Start-Process -FilePath ".\dist\Digitalizador.exe" -ArgumentList $argumentos -PassThru
if (-not $proceso.WaitForExit(60000)) {
    & taskkill.exe /PID $proceso.Id /T /F
    throw "El ejecutable no completó la prueba de inicio."
}
if ($proceso.ExitCode -ne 0 -or -not (Test-Path $resultado) -or (Get-Content $resultado -Raw).Trim() -ne "OK") {
    throw "El ejecutable no inició correctamente."
}
Remove-Item -LiteralPath $prueba.FullName -Recurse
Get-FileHash ".\dist\Digitalizador.exe" -Algorithm SHA256
