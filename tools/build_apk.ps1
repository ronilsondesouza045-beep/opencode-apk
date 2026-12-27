param(
    [string]$BuildDir = 'C:\Users\ronis\AppData\Local\Temp\opencode\apk-build',
    [string[]]$DesktopTargets = @('C:\Users\ronis\OneDrive\Desktop\opencode.apk', 'C:\Users\ronis\Desktop\opencode.apk'),
    [switch]$SkipIcons
)
$ErrorActionPreference = 'Stop'
Set-Location $BuildDir
$java = Join-Path $BuildDir 'jdk21\jdk-21.0.13.1+2\bin\java.exe'
$python = 'python'

if (-not $SkipIcons) {
    & $python -X utf8 (Join-Path $BuildDir 'make_icons.py'); if ($LASTEXITCODE -ne 0) { throw 'make_icons failed' }
}
& $python -X utf8 (Join-Path $BuildDir 'make_bootstrap.py'); if ($LASTEXITCODE -ne 0) { throw 'make_bootstrap failed' }
& 'C:\Program Files\Git\usr\bin\bash.exe' -n (Join-Path $BuildDir 'opencode-update.sh'); if ($LASTEXITCODE -ne 0) { throw 'bash -n failed' }

$assetsDir = Join-Path $BuildDir 'dec\assets'
New-Item -ItemType Directory $assetsDir -Force | Out-Null
Copy-Item (Join-Path $BuildDir 'lunar-overlay.zip') (Join-Path $assetsDir 'lunar-overlay.zip') -Force

$raw = Join-Path $BuildDir 'raw.apk'
if (Test-Path $raw) { Remove-Item $raw -Force }
& $java -Xmx3g -jar (Join-Path $BuildDir 'apktool_2.11.1.jar') b (Join-Path $BuildDir 'dec') -o $raw 2>&1 | Select-Object -Last 4
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $raw)) { throw 'apktool build failed' }

& $python -X utf8 (Join-Path $BuildDir 'append_version.py') $raw; if ($LASTEXITCODE -ne 0) { throw 'append_version failed' }

$signedDir = Join-Path $BuildDir 'signed'
if (Test-Path $signedDir) { Remove-Item $signedDir -Recurse -Force }
& $java -jar (Join-Path $BuildDir 'uber-apk-signer-1.3.0.jar') --apks $raw --out $signedDir 2>&1 | Select-Object -Last 6
if ($LASTEXITCODE -ne 0) { throw 'signer failed' }
$signed = Get-ChildItem $signedDir -Filter '*Signed.apk' | Select-Object -First 1
if (-not $signed) { throw 'signed apk not found' }
$final = Join-Path $BuildDir 'opencode-signed.apk'
Copy-Item $signed.FullName $final -Force
foreach ($t in $DesktopTargets) {
    if (Test-Path (Split-Path $t -Parent)) { Copy-Item $signed.FullName $t -Force }
}
$hash = (Get-FileHash $signed.FullName -Algorithm SHA256).Hash
Write-Output "BUILT $($signed.FullName) size=$($signed.Length) sha256=$hash"
Write-Output "FINAL $final"
