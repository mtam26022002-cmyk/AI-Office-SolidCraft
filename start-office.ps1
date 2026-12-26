$ErrorActionPreference='Stop'; $Root='D:\AI-Office-SolidCraft'; Set-Location -LiteralPath $Root
foreach($x in @('tmp','cache\pip','cache\uv','pycache')){New-Item -ItemType Directory -Force -Path (Join-Path "$Root\_runtime" $x)|Out-Null}
$env:TEMP="$Root\_runtime\tmp"; $env:TMP=$env:TEMP; $env:PIP_CACHE_DIR="$Root\_runtime\cache\pip"; $env:UV_CACHE_DIR="$Root\_runtime\cache\uv"; $env:PYTHONPYCACHEPREFIX="$Root\_runtime\pycache"
$env:GIT_CONFIG_COUNT='1'; $env:GIT_CONFIG_KEY_0='safe.directory'; $env:GIT_CONFIG_VALUE_0='D:/AI-Office-SolidCraft'
$Python='C:\Users\h2pc\AppData\Local\Python\bin\python.exe'; if(-not(Test-Path -LiteralPath $Python)){throw "Python 3.15 not found at $Python"}
& $Python -m office.orchestrator @args; exit $LASTEXITCODE
