$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VersionSource = Get-Content (Join-Path $ProjectRoot 'src\prentice\__init__.py') -Raw
$VersionMatch = [regex]::Match($VersionSource, '__version__\s*=\s*"([^"]+)"')
if (-not $VersionMatch.Success) { throw 'Could not read the Prentice version.' }
$Version = $VersionMatch.Groups[1].Value

& (Join-Path $PSScriptRoot 'build_windows.ps1')
if ($LASTEXITCODE -ne 0) { throw "Windows build failed with exit code $LASTEXITCODE" }

$ReleaseDir = Join-Path $ProjectRoot 'release'
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
$Executable = Join-Path $ProjectRoot 'dist\Prentice.exe'
$VersionedExecutable = Join-Path $ReleaseDir "Prentice-$Version-windows-x64.exe"
$Archive = Join-Path $ReleaseDir "Prentice-$Version-windows-x64.zip"
Copy-Item -LiteralPath $Executable -Destination $VersionedExecutable -Force
Compress-Archive -Path @(
    $VersionedExecutable,
    (Join-Path $ProjectRoot 'README.md'),
    (Join-Path $ProjectRoot 'RELEASE_NOTES.md')
) -DestinationPath $Archive -Force

$ISCC = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
if (-not $ISCC) {
    $Candidates = @(
        (Join-Path $ProjectRoot '.tools\InnoSetup\ISCC.exe'),
        (Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6\ISCC.exe'),
        (Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'Inno Setup 6\ISCC.exe')
    )
    $ISCC = $Candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if ($ISCC) {
    & (Join-Path $PSScriptRoot 'build_windows_installer.ps1') -SkipAppBuild
} else {
    Write-Host 'Inno Setup was not found; portable Windows files are ready. Install it with winget and rerun build_windows_installer.ps1 to create the wizard installer.'
}
Write-Host "Release artifacts created in $ReleaseDir"
