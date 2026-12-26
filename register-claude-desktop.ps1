$ErrorActionPreference='Stop'
$Root='D:\AI-Office-SolidCraft'; $Python='C:\Users\h2pc\AppData\Local\Python\bin\python.exe'
if(-not(Test-Path -LiteralPath $Python)){throw "Python 3.15 missing: $Python"}
foreach($name in @('tmp','pycache','cache\pip','cache\uv')){New-Item -ItemType Directory -Force -Path (Join-Path "$Root\_runtime" $name)|Out-Null}
$env:TEMP="$Root\_runtime\tmp"; $env:TMP=$env:TEMP; $env:PYTHONPYCACHEPREFIX="$Root\_runtime\pycache"; $env:PYTHONPATH=$Root
$ConfigPath=Join-Path $env:APPDATA 'Claude\claude_desktop_config.json'
& $Python "$Root\office\register_claude_desktop.py"
if($LASTEXITCODE -ne 0){throw "Registration failed with exit code $LASTEXITCODE"}
exit 0
$Setup=@'
import json,os,shutil,sys,time
from pathlib import Path
root=Path(r'D:\AI-Office-SolidCraft')
target=Path(os.environ['APPDATA'])/'Claude'/'claude_desktop_config.json'
target.parent.mkdir(parents=True,exist_ok=True)
if target.exists():
    try: data=json.loads(target.read_text(encoding='utf-8-sig'))
    except Exception as exc: raise SystemExit('Existing Claude Desktop JSON is invalid; left unchanged: '+str(exc))
    backup=root/'_runtime'/'backups'/('claude_desktop_config_'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    backup.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(target,backup)
else: data={}
servers=data.setdefault('mcpServers',{})
servers['ai-office-solidcraft']={
  'command':r'C:\Users\h2pc\AppData\Local\Python\bin\python.exe',
  'args':['-m','office.mcp_office_server'],
  'env':{'PYTHONPATH':str(root),'WGPU_BACKEND':'dx12','TEMP':str(root/'_runtime'/'tmp'),'TMP':str(root/'_runtime'/'tmp'),'PYTHONPYCACHEPREFIX':str(root/'_runtime'/'pycache')}
}
tmp=root/'_runtime'/'tmp'/'claude_desktop_config.new.json'
tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
shutil.copyfile(tmp,target)
print('Claude Desktop MCP registered. Backup (if any) is under D:\\AI-Office-SolidCraft\\_runtime\\backups.')
'@
& $Python -c $Setup
if($LASTEXITCODE -ne 0){throw "Registration failed with exit code $LASTEXITCODE"}
