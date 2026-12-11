param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$step = 'Check Windows tools'

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE."
    }
}

function Update-InstallPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user;$env:Path"
}

function Install-WindowsPackage {
    param([string]$Id)
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw 'Install App Installer (WinGet) from Microsoft Store and run this script again.'
    }
    Invoke-Checked 'winget.exe' @('install', '--id', $Id, '--exact', '--source', 'winget')
    Update-InstallPath
}

function Find-Python312 {
    foreach ($launcher in @('py.exe', 'python.exe')) {
        if (-not (Get-Command $launcher -ErrorAction SilentlyContinue)) { continue }
        $selection = @()
        if ($launcher -eq 'py.exe') { $selection = @('-3.12') }
        $probe = & {
            $ErrorActionPreference = 'Continue'
            & $launcher @selection -c 'import sys; print(sys.executable) if sys.version_info[:2] == (3, 12) else None' 2>$null
        }
        if ($LASTEXITCODE -eq 0 -and $probe -and (Test-Path -LiteralPath $probe -PathType Leaf)) {
            return $probe
        }
    }
}

try {
    Update-InstallPath
    $python = Find-Python312
    if ($CheckOnly) {
        [pscustomobject]@{
            Python312 = [bool]$python
            Node = [bool](Get-Command node.exe -ErrorAction SilentlyContinue)
            Npm = [bool](Get-Command npm.cmd -ErrorAction SilentlyContinue)
            FFmpeg = [bool](Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)
            FFprobe = [bool](Get-Command ffprobe.exe -ErrorAction SilentlyContinue)
            WinGet = [bool](Get-Command winget.exe -ErrorAction SilentlyContinue)
        }
        return
    }

    $step = 'Python 3.12'
    $venv = Join-Path $root '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venv -PathType Leaf)) {
        if (-not $python) {
            Install-WindowsPackage 'Python.Python.3.12'
            $python = Find-Python312
        }
        if (-not $python) { throw 'Python 3.12 is unavailable. Open a new PowerShell window and retry.' }
        Invoke-Checked $python @('-m', 'venv', (Join-Path $root '.venv'))
    }
    Invoke-Checked $venv @('-c', 'import sys; sys.exit(sys.version_info[:2] != (3, 12))')

    $step = 'Node.js and npm'
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if (-not $node -or -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        Install-WindowsPackage 'OpenJS.NodeJS.LTS'
    }
    Invoke-Checked 'node.exe' @('-e', 'process.exit(Number(process.versions.node.split(String.fromCharCode(46))[0]) < 20 ? 1 : 0)')
    $npm = (Get-Command npm.cmd).Source

    $step = 'FFmpeg and FFprobe'
    $bin = Join-Path $root 'bin'
    foreach ($tool in @('ffmpeg.exe', 'ffprobe.exe')) {
        if (-not (Test-Path -LiteralPath (Join-Path $bin $tool)) -and
            -not (Get-Command $tool -ErrorAction SilentlyContinue)) {
            Install-WindowsPackage 'Gyan.FFmpeg.Essentials'
            break
        }
    }
    foreach ($tool in @('ffmpeg.exe', 'ffprobe.exe')) {
        if (-not (Test-Path -LiteralPath (Join-Path $bin $tool))) { Get-Command $tool | Out-Null }
    }

    $step = 'Python libraries'
    Invoke-Checked $venv @('-m', 'pip', 'install', '--cache-dir', (Join-Path $root 'app/data/cache/pip'), '-r', (Join-Path $root 'requirements.txt'))
    $step = 'Remotion libraries'
    $engine = Join-Path $root 'engines/ricks-remotion-3d'
    Invoke-Checked $npm @('--prefix', $engine, '--cache', (Join-Path $root 'app/data/cache/npm'), 'ci')
    Write-Host 'Setup complete. Run .\.venv\Scripts\python.exe main.py from the project folder.'
} catch {
    $status = "Studio setup failed at $step."
    try {
        $logs = Join-Path $root 'app/data/logs'
        New-Item -ItemType Directory -Path $logs -Force | Out-Null
        Add-Content -LiteralPath (Join-Path $logs 'studio.log') -Encoding UTF8 -Value ("{0:yyyy-MM-dd HH:mm:ss} [ERROR] [setup] {1}" -f (Get-Date), $status)
    } catch {
        Write-Warning 'Could not write the setup failure to studio.log.'
    }
    Write-Error $status -ErrorAction Continue
    exit 1
}
