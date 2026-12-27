param(
    [Parameter(Mandatory=$true)][string]$Tag,
    [string]$VersionCode = '',
    [string]$VersionName = '',
    [Parameter(Mandatory=$true)][string[]]$Changelog,
    [string]$BuildDir = 'C:\Users\ronis\AppData\Local\Temp\opencode\apk-build',
    [string]$RepoDir = 'C:\Users\ronis\Lunar\opencode-apk',
    [string]$Repo = 'ronilsondesouza045-beep/opencode-apk',
    [switch]$SkipBuild
)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)

# 1. versionCode/versionName
$apktoolYml = Join-Path $BuildDir 'dec\apktool.yml'
$yml = [IO.File]::ReadAllText($apktoolYml)
$curCode = [int]([regex]::Match($yml, 'versionCode:\s*(\d+)').Groups[1].Value)
$curName = [regex]::Match($yml, 'versionName:\s*([^\s]+)').Groups[1].Value
$newCode = if ($VersionCode) { [int]$VersionCode } else { $curCode + 1 }
$newName = if ($VersionName) { $VersionName } else { $curName }
if ($newCode -le $curCode) { throw "versionCode novo ($newCode) precisa ser maior que o atual ($curCode)" }
$yml = [regex]::Replace($yml, 'versionCode:\s*\d+', "versionCode: $newCode")
$yml = [regex]::Replace($yml, 'versionName:\s*[^\s]+', "versionName: $newName")
[IO.File]::WriteAllText($apktoolYml, $yml, $utf8)
Write-Output "versao: $curName ($curCode) -> $newName ($newCode)"

# 2. build
if (-not $SkipBuild) {
    & (Join-Path $BuildDir 'build_apk.ps1') -BuildDir $BuildDir
    if ($LASTEXITCODE -ne 0) { throw 'build falhou' }
}
$signed = Join-Path $BuildDir 'opencode-signed.apk'
if (-not (Test-Path $signed)) { throw "APK assinado nao encontrado: $signed" }

# 3. update.json (via python, UTF-8 sem BOM)
$clTmp = Join-Path $BuildDir 'changelog_items.txt'
[IO.File]::WriteAllLines($clTmp, [string[]]$Changelog, $utf8)
$updatePath = Join-Path $RepoDir 'update.json'
$pyCode = @'
import json, sys
out_path, cl_path, vc, vn, tag = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
items = [l.rstrip("\r\n") for l in open(cl_path, encoding="utf-8") if l.strip()]
data = {"versionCode": vc, "versionName": vn, "release": tag, "changelog": items}
open(out_path, "w", encoding="utf-8", newline="\n").write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
'@
& python -X utf8 -c $pyCode $updatePath $clTmp $newCode $newName $Tag
if ($LASTEXITCODE -ne 0) { throw 'update.json falhou' }

# 4. CHANGELOG.md
$chPath = Join-Path $RepoDir 'CHANGELOG.md'
$chOld = [IO.File]::ReadAllText($chPath)
$date = Get-Date -Format 'yyyy-MM-dd'
$entry = "## $Tag - $date`n`n" + (($Changelog | ForEach-Object { "- $_" }) -join "`n") + "`n`n"
$parts = $chOld -split "`n", 2
if ($parts.Length -gt 1) {
    $chNew = $parts[0] + "`n`n" + $entry + $parts[1].TrimStart("`r`n".ToCharArray())
} else {
    $chNew = "# Changelog - opencode APK`n`n" + $entry
}
[IO.File]::WriteAllText($chPath, $chNew, $utf8)

# 5. commit + push do repo
Push-Location $RepoDir
git add -A
git commit -m "Release $Tag - opencode $newName (versionCode $newCode)" | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Output 'git commit: nada para commitar ou falhou (seguindo)' }
git push origin HEAD 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) { Pop-Location; throw 'git push falhou' }
Pop-Location

# 6. release no GitHub com opencode.apk + update.json
$assets = Join-Path $BuildDir 'release-assets'
if (Test-Path $assets) { Remove-Item $assets -Recurse -Force }
New-Item -ItemType Directory $assets | Out-Null
Copy-Item $signed (Join-Path $assets 'opencode.apk') -Force
Copy-Item $updatePath (Join-Path $assets 'update.json') -Force

$notes = ($Changelog | ForEach-Object { "- $_" }) -join "`n"
gh release create $Tag --repo $Repo --title "opencode $Tag" --notes $notes `
    (Join-Path $assets 'opencode.apk') (Join-Path $assets 'update.json') 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) { throw 'gh release create falhou' }

# 7. confere URLs publicas
Start-Sleep -Seconds 2
$metaUrl = "https://github.com/$Repo/releases/latest/download/update.json"
$apkUrl = "https://github.com/$Repo/releases/latest/download/opencode.apk"
$meta = Invoke-WebRequest -Uri $metaUrl -UseBasicParsing -Headers @{ 'Cache-Control' = 'no-cache' }
$pub = $meta.Content | ConvertFrom-Json
$head = Invoke-WebRequest -Uri $apkUrl -Method Head -MaximumRedirection 5 -UseBasicParsing
Write-Output "publicado: $Tag | update.json versionCode=$($pub.versionCode) | apk $($head.Headers['Content-Length']) bytes | sha256=$((Get-FileHash $signed -Algorithm SHA256).Hash)"
