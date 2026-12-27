param([Parameter(Mandatory=$true)][ValidatePattern('^emulator-\d+$')][string]$Serial)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$sdk=if($env:ANDROID_HOME){$env:ANDROID_HOME}else{"$HOME\AppData\Local\Android\Sdk"}
$adb="$sdk\platform-tools\adb.exe"
$ready=$false
foreach($n in 1..60){
 if((& $adb -s $Serial shell getprop sys.boot_completed 2>$null) -eq '1'){$ready=$true;break}
 Start-Sleep -Seconds 4
}
if(!$ready){throw 'Emulator boot timeout'}
$api=& $adb -s $Serial shell getprop ro.build.version.sdk
foreach($path in 'build/outputs/apk/debug/android-debug.apk','build/outputs/apk/androidTest/debug/android-debug-androidTest.apk'){
 & $adb -s $Serial install -r $path
 if($LASTEXITCODE){throw "Install failed $path"}
}
$lines=& $adb -s $Serial shell am instrument -w -r ai.datasurvive.mood.test/androidx.test.runner.AndroidJUnitRunner
$lines | Set-Content instrumentation.log
$passed=@($lines -match '^INSTRUMENTATION_STATUS_CODE: 0$').Count
$ok=$passed -eq 5 -and ($lines -match '^INSTRUMENTATION_CODE: -1$') -and !($lines -match '^INSTRUMENTATION_STATUS_CODE: -')
@{api=$api;passed=$passed;success=[bool]$ok;tests=@($lines -match '^INSTRUMENTATION_STATUS: test=' | Sort-Object -Unique)} | ConvertTo-Json | Tee-Object -FilePath result.json
if(!$ok){throw 'Inspect instrumentation.log'}
