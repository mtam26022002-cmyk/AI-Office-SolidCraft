"""Tiny line-delimited JSON-RPC MCP server for Claude Desktop; stdout is protocol-only."""
import json,logging,os,subprocess,sys,time,uuid
from pathlib import Path
if __package__ in (None,""):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import sys as _office_sys
from pathlib import Path as _office_Path
if __package__ in (None, ""):
    _office_sys.path.insert(0, str(_office_Path(__file__).resolve().parent.parent))
from office.cad_bridge import ROOT,environment
from office.gemini_client import has_api_key

LOG=ROOT/"logs"/"mcp_server.log"; LOG.parent.mkdir(parents=True,exist_ok=True)
logging.basicConfig(filename=LOG,level=logging.INFO,encoding="utf-8",format="%(asctime)s %(levelname)s %(message)s")
STATE=ROOT/"tasks"/"state"
def _config(): return json.loads((ROOT/"config"/"office_config.json").read_text(encoding="utf-8-sig"))
def _json_result(value,is_error=False): return {"content":[{"type":"text","text":json.dumps(value,ensure_ascii=False,separators=(",",":"))}],"structuredContent":value,"isError":is_error}
def _tool_specs():
    return [
      {"name":"office_dispatch_job","description":"Claude Desktop Boss submits one Vietnamese SolidCraft job with its compact plan and waits briefly for status.","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"worker":{"type":"string","enum":["auto","codex","copilot","gemini","antigravity"]},"mode":{"type":"string","enum":["auto","3d","2d","sheet_metal","assembly"]},"wait_seconds":{"type":"integer","minimum":0,"maximum":45},"plan":{"type":"object","properties":{"owner":{"type":"string","enum":["codex","copilot","gemini","antigravity"]},"mode":{"type":"string","enum":["2d","3d","sheet_metal","assembly"]},"specs":{"type":"object"},"acceptance_criteria":{"type":"array","items":{"type":"string"}}}}},"required":["prompt"]}},
      {"name":"office_check_job","description":"Get compact status, measurements, QA summary and artifact paths.","inputSchema":{"type":"object","properties":{"task_id":{"type":"string"}},"required":["task_id"]}},
      {"name":"office_list_workers","description":"List worker availability and Gemini key presence without revealing secrets.","inputSchema":{"type":"object","properties":{}}},
      {"name":"office_revise_job","description":"Queue a bounded revision for an existing task.","inputSchema":{"type":"object","properties":{"task_id":{"type":"string"},"feedback":{"type":"string"},"worker":{"type":"string","enum":["same","codex","copilot","gemini","antigravity"]}},"required":["task_id","feedback"]}},
      {"name":"office_open_in_solidcraft","description":"Open a completed task artifact or its folder on this PC.","inputSchema":{"type":"object","properties":{"task_id":{"type":"string"},"target":{"type":"string","enum":["sc","step","stl","svg","png","folder"]}},"required":["task_id"]}}
    ]
def _state(task_id):
    p=STATE/(task_id+".json")
    if p.is_file(): return json.loads(p.read_text(encoding="utf-8-sig"))
    for status in ("done","escalated"):
        d=ROOT/"tasks"/status/task_id
        if d.is_dir(): return {"task_id":task_id,"status":status,"artifacts":[str(x) for x in d.iterdir() if x.is_file()]}
    for status,folder in (("queued","backlog"),("running","assigned")):
        if status=="queued" and any((ROOT/"tasks"/folder).glob(task_id+"*.json")): return {"task_id":task_id,"status":status}
        if status=="running" and any((ROOT/"tasks"/folder).glob("*/"+task_id+".json")): return {"task_id":task_id,"status":status}
    return {"task_id":task_id,"status":"unknown"}
def _spawn(task_id):
    STATE.mkdir(parents=True,exist_ok=True); env=environment(); env["WGPU_BACKEND"]="dx12"
    log_path=ROOT/"logs"/(task_id+".log"); py=_config().get("python",sys.executable)
    flags=0
    if os.name=="nt": flags=getattr(subprocess,"DETACHED_PROCESS",0x00000008)|getattr(subprocess,"CREATE_NEW_PROCESS_GROUP",0x00000200)
    f=log_path.open("ab")
    try: p=subprocess.Popen([py,"-m","office.mcp_job_runner",task_id],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=f,creationflags=flags,close_fds=True)
    finally: f.close()
    return p.pid
def _dispatch(a):
    prompt=str(a.get("prompt","")).strip()
    if not prompt or len(prompt)>12000: return {"error":"prompt must be 1..12000 characters"},True
    worker=a.get("worker","auto"); mode=a.get("mode","auto"); wait=max(0,min(45,int(a.get("wait_seconds",25))))
    task_id="JOB-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6].upper()
    plan=a.get("plan") if isinstance(a.get("plan"),dict) else {}
    owner=worker if worker!="auto" else plan.get("owner","codex"); actual_mode=mode if mode!="auto" else plan.get("mode","3d")
    specs={"units":"mm","expected_body_count":1,"required_exports":[".sc",".step",".stl",".png"]}; specs.update(plan.get("specs",{}))
    _ps=plan.get("specs",{}) if isinstance(plan.get("specs"),dict) else {}
    if "expected_body_count" not in _ps and type(_ps.get("body_count")) is int and _ps["body_count"]>0: specs["expected_body_count"]=_ps["body_count"]
    ticket={"task_id":task_id,"title":str(plan.get("title",prompt[:80])),"owner":owner,"preferred_owner":worker,"mode":actual_mode,"requested_mode":mode,"original_user_request":prompt,"plan_pending":False,"specs":specs,"acceptance_criteria":plan.get("acceptance_criteria",["SolidCraft model builds and eval passes","Required artifacts exist and parse","Gemini L2 review or explicit skipped state"]),"design_dir":str(ROOT/"designs"/task_id),"max_retries":3,"attempt":1,"previous_feedback":""}
    backlog=ROOT/"tasks"/"backlog"; backlog.mkdir(parents=True,exist_ok=True); (backlog/(task_id+".json")).write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    try: pid=_spawn(task_id)
    except OSError as e: return {"status":"queued","task_id":task_id,"error":str(e)},True
    end=time.monotonic()+wait
    while time.monotonic()<end:
        result=_state(task_id)
        if result.get("status") in ("done","escalated","awaiting_antigravity"): return result,False
        time.sleep(.5)
    return {"status":"running","task_id":task_id,"pid":pid,"hint":"Call office_check_job"},False
def _workers():
    c=_config(); paths=c.get("confirmed_tool_paths",{}); out={}
    for name in ("codex","copilot"):
        path=paths.get(name,""); out[name]={"available":bool(path and Path(path).is_file()),"mode":c.get("workers",{}).get(name,{}).get("mode","file_queue")}
    anti=paths.get("antigravity_gui",""); out["antigravity"]={"available":bool(anti and Path(anti).is_file()),"mode":"file_queue"}
    out["gemini"]={"available":has_api_key(),"mode":"auto_api"}
    return {"workers":out,"gemini_api_key_present":has_api_key()}
def _revise(a):
    task_id=str(a["task_id"]); feedback=str(a["feedback"]).strip(); current=_state(task_id)
    if current.get("status") not in ("done","escalated","running","queued"): return {"error":"unknown task_id"},True
    candidates=list((ROOT/"tasks"/"assigned").glob("*/"+task_id+".json"))
    if not candidates: candidates=list((ROOT/"tasks"/"done"/task_id).glob("*.ticket.json"))
    if not candidates: return {"error":"ticket file unavailable for revision"},True
    ticket=json.loads(candidates[0].read_text(encoding="utf-8-sig")); ticket["previous_feedback"]=feedback; ticket["attempt"]=min(3,int(ticket.get("attempt",1))+1)
    if a.get("worker","same")!="same": ticket["owner"]=a["worker"]
    out=ROOT/"tasks"/"backlog"/(task_id+"-REV.json"); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    pid=_spawn(task_id+"-REV"); return {"status":"running","task_id":task_id,"revision_id":task_id+"-REV","pid":pid},False
def _open(a):
    task_id=str(a["task_id"]); folder=ROOT/"tasks"/"done"/task_id; target=a.get("target","sc")
    if target=="folder": path=folder
    else:
        ext={"sc":".sc","step":".step","stl":".stl","svg":".svg","png":".png"}[target]
        files=list(folder.glob("*"+ext)); path=files[0] if files else None
    if path is None or not path.exists(): return {"error":"requested task artifact not found"},True
    if ROOT.resolve() not in path.resolve().parents and path.resolve()!=ROOT.resolve(): return {"error":"path outside project root refused"},True
    env=environment(); env["WGPU_BACKEND"]="dx12"
    if target=="folder": subprocess.Popen(["explorer.exe",str(path)],env=env)
    else: subprocess.Popen([_config().get("solidcraft_gui",r"D:\veAI\solidcraft.exe"),str(path)],cwd=ROOT,env=env)
    return {"status":"opened","path":str(path)},False
def _call(name,a):
    if name=="office_dispatch_job": return _dispatch(a)
    if name=="office_check_job": return _state(str(a["task_id"])),False
    if name=="office_list_workers": return _workers(),False
    if name=="office_revise_job": return _revise(a)
    if name=="office_open_in_solidcraft": return _open(a)
    return {"error":"unknown tool"},True
def handle(msg):
    method=msg.get("method"); ident=msg.get("id")
    if method=="notifications/initialized": return None
    if method=="initialize":
        params=msg.get("params",{}); version=params.get("protocolVersion","2025-11-25")
        return {"jsonrpc":"2.0","id":ident,"result":{"protocolVersion":version,"capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"ai-office-solidcraft","version":"1.0.0"}}}
    if method=="ping": result={}
    elif method=="tools/list": result={"tools":_tool_specs()}
    elif method=="tools/call":
        params=msg.get("params",{}); value,error=_call(params.get("name",""),params.get("arguments",{})); result=_json_result(value,error)
    else:
        if ident is None: return None
        return {"jsonrpc":"2.0","id":ident,"error":{"code":-32601,"message":"Method not found"}}
    return {"jsonrpc":"2.0","id":ident,"result":result} if ident is not None else None
def main():
    try:
        from .worker_adapters import config as load_verified_worker_modes
        load_verified_worker_modes()
    except Exception:
        logging.exception("Could not load help-backed worker modes; workers remain conservative")
    for line in sys.stdin:
        try:
            msg=json.loads(line); reply=handle(msg)
            if reply is not None: sys.stdout.write(json.dumps(reply,ensure_ascii=False,separators=(",",":"))+"\n"); sys.stdout.flush()
        except Exception as exc:
            logging.exception("MCP request failed")
            ident=locals().get("msg",{}).get("id") if isinstance(locals().get("msg"),dict) else None
            if ident is not None: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":ident,"error":{"code":-32603,"message":str(exc)[:300]}},ensure_ascii=False)+"\n"); sys.stdout.flush()
if __name__=="__main__": main()
