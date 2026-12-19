param(
    [ValidateSet('release', 'debug')]
    [string]$Variant = 'release',
    [switch]$Install
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$tools = Join-Path $root '.tools'
$jdk = Join-Path $tools 'jdk17\jdk-17.0.2'
$sdk = Join-Path $tools 'android-sdk'
$gradle = Join-Path $tools 'gradle\gradle-8.9\bin\gradle.bat'
$tmp = Join-Path $tools 'tmp'

if (-not (Test-Path $gradle) -or -not (Test-Path (Join-Path $jdk 'bin\java.exe')) -or -not (Test-Path (Join-Path $sdk 'platforms\android-35\android.jar'))) {
    throw 'Portable Android toolchain not found under .tools. See docs/Android安装与构建.md.'
}

New-Item -ItemType Directory -Force -Path $tmp, (Join-Path $root 'dist') | Out-Null
$env:JAVA_HOME = $jdk
$env:ANDROID_HOME = $sdk
$env:ANDROID_SDK_ROOT = $sdk
$env:ANDROID_USER_HOME = Join-Path $tools 'android-home'
$env:GRADLE_USER_HOME = Join-Path $tools 'gradle-home'
$env:TEMP = $tmp
$env:TMP = $tmp
$env:GRADLE_OPTS = "-Djava.io.tmpdir=$tmp"

$task = if ($Variant -eq 'release') { 'assembleRelease' } else { 'assembleDebug' }
& $gradle -p (Join-Path $root 'android') --no-daemon --console=plain $task
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Variant -eq 'release') {
    $built = Join-Path $root 'android\app\build\outputs\apk\release\app-release.apk'
    $target = Join-Path $root 'dist\Photo-v0.11.1-android.apk'
} else {
    $built = Join-Path $root 'android\app\build\outputs\apk\debug\app-debug.apk'
    $target = Join-Path $root 'dist\Photo-v0.11.1-android-debug.apk'
}
Copy-Item -LiteralPath $built -Destination $target -Force
$hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
Write-Host "APK: $target"
Write-Host "SHA256: $hash"

if ($Install) {
    $adb = Join-Path $sdk 'platform-tools\adb.exe'
    $state = & $adb get-state 2>$null
    if ($LASTEXITCODE -ne 0 -or $state.Trim() -ne 'device') { throw 'No authorized Android device connected. Enable USB debugging and confirm the prompt on the phone.' }
    & $adb install -r $target
    exit $LASTEXITCODE
}
