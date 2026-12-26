param([switch]$RealBoss,[switch]$RealAuto,[ValidateSet('auto','codex','copilot','gemini')][string]$AutoWorker='auto',[switch]$CheckCopilotHelp)
$ErrorActionPreference='Continue'; $Root='D:\AI-Office-SolidCraft'; Set-Location -LiteralPath $Root
foreach($x in @('tmp','cache\pip','cache\uv','pycache')){New-Item -ItemType Directory -Force -Path (Join-Path "$Root\_runtime" $x)|Out-Null}
$env:TEMP="$Root\_runtime\tmp"; $env:TMP=$env:TEMP; $env:PIP_CACHE_DIR="$Root\_runtime\cache\pip"; $env:UV_CACHE_DIR="$Root\_runtime\cache\uv"; $env:PYTHONPYCACHEPREFIX="$Root\_runtime\pycache"; $env:GIT_CONFIG_COUNT='1'; $env:GIT_CONFIG_KEY_0='safe.directory'; $env:GIT_CONFIG_VALUE_0='D:/AI-Office-SolidCraft'
$Python='C:\Users\h2pc\AppData\Local\Python\bin\python.exe'; if(-not(Test-Path -LiteralPath $Python)){throw "Python 3.15 not found at $Python"}
Write-Host '== Tool versions =='
foreach($tool in @(@('SolidCraft','D:\veAI\solidcraft-cli.exe','--version'),@('Copilot','C:\Users\h2pc\AppData\Local\GitHubCopilotCLI\copilot.exe','--version'),@('Codex','C:\Users\h2pc\AppData\Local\OpenAI\Codex\bin\d4f3af0af09861c7\codex.exe','--version'))){
  Write-Host "-- $($tool[0]) --"; if(Test-Path -LiteralPath $tool[1]){try{& $tool[1] $tool[2] 2>&1 | Select-Object -First 8}catch{Write-Warning $_}}else{Write-Warning "Not found: $($tool[1])"}
}
if($CheckCopilotHelp){$Copilot='C:\Users\h2pc\AppData\Local\GitHubCopilotCLI\copilot.exe'; Write-Host '== Copilot --help (short) =='; if(Test-Path -LiteralPath $Copilot){& $Copilot --help 2>&1 | Select-Object -First 35}else{Write-Warning "Not found: $Copilot"}}
Write-Host '== Python compile =='; & $Python -m py_compile (Get-ChildItem "$Root\office" -Filter *.py | ForEach-Object FullName) "$Root\tests\smoke_test.py"; if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
if($RealAuto){Write-Host "== Real automatic office smoke test; worker=$AutoWorker =="; & $Python "$Root\tests\smoke_test.py" --real-auto --auto-worker $AutoWorker}elseif($RealBoss){Write-Host '== MCP handshake + mock QA (Claude Desktop is the interactive Boss) =='; & $Python "$Root\tests\smoke_test.py" --mock-boss}else{Write-Host '== MCP handshake + mock QA (no LLM tokens) =='; & $Python "$Root\tests\smoke_test.py" --mock-boss}; exit $LASTEXITCODE
Write-Host 'Boss: Claude Desktop Free (MCP)'
$antigravityGui = 'C:\Users\h2pc\AppData\Local\Programs\antigravity\Antigravity.exe'
if (Test-Path -LiteralPath $antigravityGui) { Write-Host "Antigravity GUI: found - $antigravityGui" } else { Write-Host "Antigravity GUI: not found - $antigravityGui" }
