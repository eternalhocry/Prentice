$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$IconPath = Join-Path $ProjectRoot 'Medias\Prentice.ico'
$LogoPath = Join-Path $ProjectRoot 'Medias\PrenticeLogoGFULL.png'
$FontsPath = Join-Path $ProjectRoot 'Medias\Fonts'
$RustManifestPath = Join-Path $ProjectRoot 'rust\Cargo.toml'
$RustSrcPath = Join-Path $ProjectRoot 'rust\src'
if (-not (Test-Path $Python)) { throw "Project venv not found: $Python" }
if (-not (Test-Path $IconPath)) { throw "Icon not found: $IconPath" }
if (-not (Test-Path $LogoPath)) { throw "Logo not found: $LogoPath" }
if (-not (Test-Path $FontsPath)) { throw "Fonts not found: $FontsPath" }
if (-not (Test-Path $RustManifestPath)) { throw "Rust manifest not found: $RustManifestPath" }
if (-not (Test-Path $RustSrcPath)) { throw "Rust source directory not found: $RustSrcPath" }
$RustBinary = $null
$Cargo = Get-Command cargo -ErrorAction SilentlyContinue
if ($Cargo) {
    Push-Location (Join-Path $ProjectRoot 'rust')
    try {
        & $Cargo.Source build --offline --release
        if ($LASTEXITCODE -ne 0) { throw "Rust helper build failed with exit code $LASTEXITCODE" }
    } finally {
        Pop-Location
    }
    $RustBinary = Join-Path $ProjectRoot 'rust\target\release\prentice-rust-core.exe'
    if (-not (Test-Path $RustBinary)) { $RustBinary = $null }
} else {
    Write-Host 'Cargo was not found; packaging the Python scanner fallback.'
}
$BuildArgs = @(
    '--clean', '--noconfirm', '--onefile', '--windowed',
    '--name', 'Prentice',
    '--icon', $IconPath,
    '--collect-data', 'customtkinter',
    '--hidden-import', 'PIL._tkinter_finder',
    '--add-data', ($LogoPath + ';Medias'),
    '--add-data', ((Join-Path $ProjectRoot 'Medias\PrenticeLogoG.png') + ';Medias'),
    '--add-data', ($IconPath + ';Medias'),
    '--add-data', ($FontsPath + ';Medias/Fonts'),
    '--add-data', ($RustManifestPath + ';rust'),
    '--add-data', ($RustSrcPath + ';rust/src'),
    '--paths', (Join-Path $ProjectRoot 'src'),
    '--distpath', (Join-Path $ProjectRoot 'dist'),
    '--workpath', (Join-Path $ProjectRoot 'build'),
    '--specpath', (Join-Path $ProjectRoot 'build\spec'),
    (Join-Path $ProjectRoot 'run_prentice.py')
)
if ($RustBinary) {
    $BuildArgs += @('--add-binary', ($RustBinary + ';rust/bin'))
}
Push-Location $ProjectRoot
try {
    & $Python -m PyInstaller @BuildArgs
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}
