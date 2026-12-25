$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $fx="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
    & "$fx\csc.exe" /nologo /optimize+ /platform:x64 /codepage:65001 "/r:$fx\WPF\System.Speech.dll" /target:exe /out:SpeechBridge.exe SpeechBridge.cs
    if ($LASTEXITCODE) { throw "Speech helper build failed" }
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw "Tests failed" }
    python -m PyInstaller --noconfirm --onefile --windowed --name ClipDrop --icon app.ico --add-data "app.ico;." --add-data "web;web" --add-data "licenses;licenses" --add-binary "SpeechBridge.exe;." --exclude-module PIL --log-level WARN app.py
    if ($LASTEXITCODE) { throw "Packaging failed" }
} finally { Pop-Location }
