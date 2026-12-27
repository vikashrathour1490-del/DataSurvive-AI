param([switch]$Run,[string]$Serial)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$sdk=@("$HOME\AppData\Local\Android\Sdk",$env:ANDROID_HOME,$env:ANDROID_SDK_ROOT,"$env:LOCALAPPDATA\Android\Sdk","C:\Android\Sdk","D:\Android\Sdk") | Where-Object { $_ -and (Test-Path "$_\platforms\android-35\android.jar") } | Select-Object -First 1
$studio="$env:ProgramFiles\Android\Android Studio"
$adb=Get-Command adb -ErrorAction SilentlyContinue
if($sdk){$env:ANDROID_HOME=$sdk; $adb=Get-Command "$sdk\platform-tools\adb.exe" -ErrorAction SilentlyContinue}
$gradle=Get-Command gradle -ErrorAction SilentlyContinue
if(!$env:JAVA_HOME){$env:JAVA_HOME="$studio\jbr"}
if(!$gradle){$gradle=Get-ChildItem "$HOME\.gradle\wrapper\dists\gradle-9.4.1-bin" -Filter gradle.bat -Recurse | Select-Object -First 1 | ForEach-Object {Get-Command $_.FullName}}
$r=[ordered]@{studio=(Test-Path $studio);sdk35=$sdk;adb=$adb.Source;gradle=$gradle.Source;javaHome=$env:JAVA_HOME;avds=@();build='Not verified';instrumentation='Not verified'}
try {
 if($sdk -and (Test-Path "$sdk\emulator\emulator.exe")){$r.avds=@(& "$sdk\emulator\emulator.exe" -list-avds)}
 if($Run){
  if(!$sdk -or !$gradle -or !$env:JAVA_HOME){throw 'Need Android SDK 35, JAVA_HOME JDK 25 and Gradle 9.4.1 on PATH'}
  $r.build='Failed'
  foreach($i in 1..5){& $gradle.Source assembleDebug "-PdbVersion=$i"; if($LASTEXITCODE){throw "Build failed v$i"}}
  & $gradle.Source assembleDebugAndroidTest
  if($LASTEXITCODE){throw 'Test compilation failed'}
  $r.build='Passed'
  if($Serial){
   & "$PSScriptRoot/verify.ps1" -Serial $Serial
   $r.instrumentation='Passed'
  }
 }
} finally {$r | ConvertTo-Json | Tee-Object -FilePath diagnostic.json}
