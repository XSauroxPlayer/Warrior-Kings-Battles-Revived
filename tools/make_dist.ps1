# Builds dist\Warrior-Kings-Battles-Revived.zip from game\ (run tools\build.py first).
#
# The zip is a patch for the player's own copy (Steam or GOG): it never contains the game's data.bcp, video,
# manual or icon. It holds the official 1.23 exe (with the Large Address Aware flag), our d3d8.dll and
# launcher, the default ini, the map packs, the mods and the Revived archives (texts, fixes, Italian voices).
# The build fails if any of them is missing.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$game = Join-Path $root 'game'
$dist = Join-Path $root 'dist'
$zip = Join-Path $dist 'Warrior-Kings-Battles-Revived.zip'
$sevenZip = Join-Path $env:ProgramFiles '7-Zip\7z.exe'

$mods = 'WKB Plus', 'WKB Plus Addon', 'Grand Saljukis', 'B-MOD'
$required = @(
    'Warrior Kings - Battles.exe', 'd3d8.dll', 'WKB Revived.exe',
    'Revived\UUP-LICENSE.txt', 'Revived\Voices_it.bcp', 'Revived\VoicesTTS_it.bcp',
    'Maps\Add92MapPackV0.17.bcp', 'Maps\MapPack.bcp', 'Maps\Indonisgard(6).bcp'
)
foreach ($tag in @('Base') + $mods) {
    foreach ($lang in 'en', 'it') { $required += "Revived\${tag}_$lang.bcp" }
    $required += "Revived\${tag}_generals.txt"
}
$missing = $required | Where-Object { -not (Test-Path -LiteralPath (Join-Path $game $_)) }
foreach ($mod in $mods) {
    if (-not (Get-ChildItem -LiteralPath (Join-Path $game "Mods\$mod") -Filter *.bcp -ErrorAction SilentlyContinue)) {
        $missing += "Mods\$mod\*.bcp"
    }
}
if ($missing) { throw "missing in game\: $($missing -join ', ')" }
if (-not (Test-Path $sevenZip)) { throw "7-Zip not found: $sevenZip" }

# Staging folder with exactly what ships; the ini is the default one, never the tester's own.
$stage = Join-Path $dist 'stage'
if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null
foreach ($f in $required) {
    $to = Join-Path $stage $f
    New-Item -ItemType Directory -Force (Split-Path $to -Parent) | Out-Null
    Copy-Item -LiteralPath (Join-Path $game $f) $to
}
foreach ($mod in $mods) {
    $to = Join-Path $stage "Mods\$mod"
    New-Item -ItemType Directory -Force $to | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $game "Mods\$mod") -File | Copy-Item -Destination $to
}
Copy-Item -LiteralPath (Join-Path $root 'wrapper\WKBRevived.ini') (Join-Path $stage 'WKBRevived.ini')
Copy-Item -LiteralPath (Join-Path $root 'docs\README-Revived.txt') (Join-Path $stage 'README-Revived.txt')
Copy-Item -LiteralPath (Join-Path $root 'LICENSE') (Join-Path $stage 'Revived\LICENSE.txt')

if (Test-Path $zip) { Remove-Item -LiteralPath $zip -Force }
Push-Location $stage
try {
    & $sevenZip a -tzip -mx=7 $zip '*' | Out-Null
    if ($LASTEXITCODE) { throw "7-Zip failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Remove-Item -LiteralPath $stage -Recurse -Force

$item = Get-Item $zip
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash
"{0}  {1:N0} bytes  SHA-256 {2}" -f $item.Name, $item.Length, $hash
