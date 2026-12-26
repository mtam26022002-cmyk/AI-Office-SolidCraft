"""One-shot Claude Desktop MCP config merge. Invoked only by the user's opt-in PS script."""
import json,os,shutil,time
from pathlib import Path
ROOT=Path(r"D:\AI-Office-SolidCraft")
def main():
    target=Path(os.environ["APPDATA"])/"Claude"/"claude_desktop_config.json"; target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        try: data=json.loads(target.read_text(encoding="utf-8-sig"))
        except Exception as exc: raise SystemExit("Existing Claude Desktop JSON is invalid; left unchanged: "+str(exc))
        backup=ROOT/"_runtime"/"backups"/("claude_desktop_config_"+time.strftime("%Y%m%d-%H%M%S")+".json"); backup.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(target,backup)
    else: data={}
    servers=data.setdefault("mcpServers",{})
    if not isinstance(servers,dict): raise SystemExit("Existing mcpServers is not an object; left unchanged")
    servers["ai-office-solidcraft"]={"command":r"C:\Users\h2pc\AppData\Local\Python\bin\python.exe","args":["-m","office.mcp_office_server"],"env":{"PYTHONPATH":str(ROOT),"WGPU_BACKEND":"dx12","TEMP":str(ROOT/"_runtime"/"tmp"),"TMP":str(ROOT/"_runtime"/"tmp"),"PYTHONPYCACHEPREFIX":str(ROOT/"_runtime"/"pycache")}}
    tmp=ROOT/"_runtime"/"tmp"/"claude_desktop_config.new.json"; tmp.parent.mkdir(parents=True,exist_ok=True); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); shutil.copyfile(tmp,target)
    print("Claude Desktop MCP registered; backup (if any) is inside project runtime.")
if __name__=="__main__": main()
