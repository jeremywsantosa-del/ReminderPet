$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$buildEnvironment = Join-Path $projectRoot ".build-venv"
$pythonExe = Join-Path $buildEnvironment "Scripts\python.exe"
$appScript = Join-Path $projectRoot "app.py"
$buildRoot = Join-Path $projectRoot "build"
$workPath = Join-Path $buildRoot "pyinstaller-work"
$specPath = Join-Path $buildRoot "spec"
$configPath = Join-Path $buildRoot "pyinstaller-config"
$buildLog = Join-Path $buildRoot "pyinstaller-output.log"
$distPath = Join-Path $projectRoot "dist"
$appName = "ReminderPet"
# The app was called WilsonDogSelfHelp before; its startup entry is replaced below.
$legacyAppName = "WilsonDogSelfHelp"
$outputFolder = Join-Path $distPath $appName
$outputExe = Join-Path $outputFolder "$appName.exe"

foreach ($processName in $appName, $legacyAppName) {
    if (Get-Process -Name $processName -ErrorAction SilentlyContinue) {
        throw "Close $processName.exe (right-click its tray icon and choose Quit) before rebuilding, then run this script again."
    }
}
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Build Python is missing. Create .build-venv in this folder and install requirements-build.txt."
}

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $pythonExe -c "import PyInstaller, PySide6, dicebear, dicebear_styles" 2>&1 | Out-Null
$dependencyCheckExitCode = $LASTEXITCODE
# The pet's design file. dicebear-styles holds all 69 DiceBear styles (6.6 MB);
# only Gaze 3D is bundled, into _internal\dicebear_styles (see reminderpet\avatar.py).
$petStyleFile = (& $pythonExe -c "import dicebear_styles, os; print(os.path.join(list(dicebear_styles.__path__)[0], 'gaze-3d.json'))" 2>$null | Select-Object -Last 1)
# DiceBear checks style files against JSON schemas it loads by package name at run time,
# which PyInstaller can't see, so that folder (two small JSON files) is bundled too.
$dicebearSchemaFolder = (& $pythonExe -c "import dicebear_schema; print(list(dicebear_schema.__path__)[0])" 2>$null | Select-Object -Last 1)
$ErrorActionPreference = $previousErrorActionPreference
if ($dependencyCheckExitCode -ne 0) {
    throw "The .build-venv environment is missing PyInstaller, PySide6 or DiceBear. Install requirements-build.txt there, then retry."
}
if (-not $petStyleFile -or -not (Test-Path -LiteralPath $petStyleFile)) {
    throw "Couldn't find DiceBear's gaze-3d.json in .build-venv. Reinstall requirements-build.txt there, then retry."
}
if (-not $dicebearSchemaFolder -or -not (Test-Path -LiteralPath (Join-Path $dicebearSchemaFolder "definition.json"))) {
    throw "Couldn't find DiceBear's schema files (dicebear_schema) in .build-venv. Reinstall requirements-build.txt there, then retry."
}

# The app's rounded fonts (Nunito, Varela Round) are read from disk at start-up.
$fontFolder = Join-Path $projectRoot "reminderpet\fonts"
if (-not (Test-Path -LiteralPath (Join-Path $fontFolder "VarelaRound-Regular.ttf"))) {
    throw "Couldn't find the bundled fonts in reminderpet\fonts. Restore that folder, then retry."
}
# The logo (the exe's icon) and the arrow images for the app's input boxes.
$assetFolder = Join-Path $projectRoot "reminderpet\assets"
$appIcon = Join-Path $assetFolder "ReminderPet.ico"
if (-not (Test-Path -LiteralPath $appIcon)) {
    throw "Couldn't find reminderpet\assets\ReminderPet.ico. Restore that folder (or run tools\make_icon.py), then retry."
}

New-Item -ItemType Directory -Path $buildRoot, $workPath, $specPath, $configPath, $distPath -Force | Out-Null

$previousConfigPath = $env:PYINSTALLER_CONFIG_DIR
$env:PYINSTALLER_CONFIG_DIR = $configPath
$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
    & $pythonExe -m PyInstaller --noconfirm --onedir --windowed `
        --name $appName --distpath $distPath `
        --workpath $workPath --specpath $specPath `
        --add-data "$petStyleFile;dicebear_styles" `
        --add-data "$dicebearSchemaFolder;dicebear_schema" `
        --add-data "$fontFolder;reminderpet\fonts" `
        --add-data "$assetFolder;reminderpet\assets" `
        --icon $appIcon `
        --exclude-module reminderpet.debug `
        $appScript 2>&1 | Tee-Object -FilePath $buildLog
    $pyinstallerExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousErrorActionPreference
    if ($null -eq $previousConfigPath) {
        Remove-Item Env:PYINSTALLER_CONFIG_DIR -ErrorAction SilentlyContinue
    } else {
        $env:PYINSTALLER_CONFIG_DIR = $previousConfigPath
    }
}

if ($pyinstallerExitCode -ne 0) {
    Write-Host "PyInstaller output is saved to $buildLog"
    Get-Content -LiteralPath $buildLog -Tail 80
    throw "PyInstaller failed with exit code $pyinstallerExitCode."
}

if (-not (Test-Path -LiteralPath $outputExe)) {
    throw "PyInstaller completed, but the expected executable wasn't created at $outputExe."
}

$oldSingleFileExe = Join-Path $distPath "$legacyAppName.exe"
if (Test-Path -LiteralPath $oldSingleFileExe) {
    Remove-Item -LiteralPath $oldSingleFileExe -Force
}

# If the app starts with Windows (under either name), point startup at the new build.
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$startupEntries = Get-ItemProperty -Path $runKey -ErrorAction SilentlyContinue
$hasStartup = $startupEntries -and (
    $startupEntries.PSObject.Properties.Name -contains $appName -or
    $startupEntries.PSObject.Properties.Name -contains $legacyAppName
)
if ($hasStartup) {
    try {
        Set-ItemProperty -Path $runKey -Name $appName -Value ('"' + $outputExe + '"')
        Remove-ItemProperty -Path $runKey -Name $legacyAppName -ErrorAction SilentlyContinue
    } catch {
        Write-Warning "The app was built, but Windows startup couldn't be updated. Run the new executable once to refresh it."
    }
}

Write-Host "Built: $outputExe"
Write-Host "Keep all files in dist\$appName together."
$legacyFolder = Join-Path $distPath $legacyAppName
if (Test-Path -LiteralPath $legacyFolder) {
    Write-Host "The old build in dist\$legacyAppName is no longer used; you can delete it."
}
Write-Host "All configured build paths are inside $projectRoot."
