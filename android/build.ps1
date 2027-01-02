param(
    [string]$Sdk = $(if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { 'C:\Android Development' }),
    [string]$Jdk = 'C:\Program Files\Android\Android Studio\jbr'
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$env:JAVA_HOME = $Jdk
$bt = Join-Path $Sdk 'build-tools\35.0.0'
$platform = Join-Path $Sdk 'platforms\android-35\android.jar'
$out = '.build\android'
New-Item -ItemType Directory -Force $out | Out-Null
function Invoke-BuildTool($exe) {
    & $exe @args
    if ($LASTEXITCODE -ne 0) { throw "$exe failed" }
}
Invoke-BuildTool "$bt\aapt2.exe" compile --dir android/res -o "$out\res.zip"
Invoke-BuildTool "$bt\aapt2.exe" link -I $platform --manifest android/AndroidManifest.xml -A docs -o "$out\base.apk" "$out\res.zip"
Invoke-BuildTool "$Jdk\bin\javac.exe" --release 8 -classpath $platform -d $out android/MainActivity.java
Invoke-BuildTool "$Jdk\bin\jar.exe" cf "$out\app.jar" -C $out io
Invoke-BuildTool "$bt\d8.bat" --lib $platform --min-api 26 --output $out "$out\app.jar"
Invoke-BuildTool "$Jdk\bin\jar.exe" uf "$out\base.apk" -C $out classes.dex
Invoke-BuildTool "$bt\zipalign.exe" -f 4 "$out\base.apk" "$out\aligned.apk"
# Windows DPAPI protects the test signing password for the current account.
$store = "$out\pocket.p12"
$pass = "$out\password.xml"
if (!(Test-Path $store)) {
    $env:POCKET_PASS = [guid]::NewGuid().ToString('N')
    ConvertTo-SecureString $env:POCKET_PASS -AsPlainText -Force | Export-Clixml $pass
    Invoke-BuildTool "$Jdk\bin\keytool.exe" -genkeypair -keystore $store -alias pocket -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=NeuralOS Pocket' '-storepass:env' POCKET_PASS
}
try {
    $env:POCKET_PASS = [System.Net.NetworkCredential]::new('',(Import-Clixml $pass)).Password
    Invoke-BuildTool "$bt\apksigner.bat" sign --ks $store --ks-pass env:POCKET_PASS --out "$out\NeuralOS.apk" "$out\aligned.apk"
} finally { $env:POCKET_PASS = $null }
Invoke-BuildTool "$bt\apksigner.bat" verify --verbose "$out\NeuralOS.apk"
Invoke-BuildTool "$bt\zipalign.exe" -c 4 "$out\NeuralOS.apk"
Get-FileHash "$out\NeuralOS.apk"
