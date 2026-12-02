param(
    [switch]$SkipAppBuild
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$InstallerScript = Join-Path $ProjectRoot 'installer\Prentice.iss'
$ReleaseDir = Join-Path $ProjectRoot 'release'

$ISCC = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
if (-not $ISCC) {
    $Candidates = @(
        (Join-Path $ProjectRoot '.tools\InnoSetup\ISCC.exe'),
        (Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6\ISCC.exe'),
        (Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'Inno Setup 6\ISCC.exe')
    )
    $ISCC = $Candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $ISCC) {
    throw 'Inno Setup 6 is required. Install it with: winget install --id JRSoftware.InnoSetup -e'
}

if (-not $SkipAppBuild) {
    & (Join-Path $PSScriptRoot 'build_windows.ps1')
}

$VersionSource = Get-Content (Join-Path $ProjectRoot 'src\prentice\__init__.py') -Raw
$VersionMatch = [regex]::Match($VersionSource, '__version__\s*=\s*"([^"]+)"')
if (-not $VersionMatch.Success) { throw 'Could not read the Prentice version.' }
$Version = $VersionMatch.Groups[1].Value
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

& $ISCC "/DAppVersion=$Version" "/O$ReleaseDir" "/FPrentice-$Version-windows-x64-setup" $InstallerScript
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed with exit code $LASTEXITCODE" }

Write-Host "Installer created: $(Join-Path $ReleaseDir "Prentice-$Version-windows-x64-setup.exe")"
