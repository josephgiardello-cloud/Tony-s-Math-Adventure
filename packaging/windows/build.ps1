param(
    [Parameter(Mandatory=$true)]
    [string]$ISCCPath,
    [string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$compiler = (Resolve-Path $ISCCPath).Path
Push-Location $root
try {
    & py -3.13 -c "import struct,sys; assert sys.platform=='win32' and struct.calcsize('P')==8, 'Use 64-bit Windows Python'"
    if ($LASTEXITCODE -ne 0) { throw 'A 64-bit Windows Python 3.13 is required' }
    $version = & py -3.13 -c "from desktop_launcher import ALPHA_VERSION; print(ALPHA_VERSION)"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot read alpha version' }
    if (-not $OutputRoot) { $OutputRoot = Join-Path $root 'dist' }
    $release = Join-Path $OutputRoot $version
    $work = Join-Path $root 'build\windows-alpha'
    $bundle = Join-Path $release 'TonysMathAdventureAlpha'
    New-Item -ItemType Directory -Force -Path $release | Out-Null
    & py -3.13 -m PyInstaller --noconfirm --distpath $release --workpath $work 'packaging\windows\desktop.spec'
    if ($LASTEXITCODE -ne 0) { throw 'Desktop bundle build failed' }
    $report = Join-Path $release 'smoke-test.json'
    if (Test-Path $report) { Remove-Item -LiteralPath $report }
    $process = Start-Process -FilePath (Join-Path $bundle 'TonysMathAdventureAlpha.exe') `
        -ArgumentList @('--smoke-test', ('"'+$report+'"')) -WorkingDirectory $env:SystemRoot -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path $report)) { throw 'Frozen game smoke check failed' }
    $result = Get-Content -Raw $report | ConvertFrom-Json
    if ($result.status -ne 'passed' -or $result.version -ne $version -or
        $result.story_worlds_opened -ne 9 -or $result.narration_grades_checked -ne 9) {
        throw 'Invalid frozen smoke report'
    }
    & $compiler "/DAppVersion=$version" "/DBundleDir=$bundle" "/DReleaseDir=$release" 'packaging\windows\alpha.iss'
    if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed' }
    $installer = Join-Path $release "TonysMathAdventure-$version-windows-x64-setup.exe"
    $hash = (Get-FileHash -Algorithm SHA256 $installer).Hash.ToLowerInvariant()
    "$hash  $([IO.Path]::GetFileName($installer))" | Set-Content -Encoding ASCII (Join-Path $release 'SHA256SUMS.txt')
    $commit = & git rev-parse HEAD
    $dirty = [bool](& git status --porcelain --untracked-files=normal)
    @{
        version=$version; built_utc=[DateTime]::UtcNow.ToString('o')
        source_commit=$commit; includes_uncommitted_changes=$dirty
        target='Windows 10/11 x64 desktop'; installer_scope='all users, administrator required'
        installer=[IO.Path]::GetFileName($installer); sha256=$hash
        signed=$false; smoke_test=$result
    } | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $release 'build-info.json')
    Write-Output "Installer ready: $installer"
} finally {
    Pop-Location
}
