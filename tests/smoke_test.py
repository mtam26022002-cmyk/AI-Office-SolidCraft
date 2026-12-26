"""Real SolidCraft FAIL/PASS integration; --mock-boss exercises orchestration without AI tokens."""
import argparse,json,math,os,subprocess,shutil
from pathlib import Path
from office.cad_bridge import ROOT,environment,invoke
from office.cad_verify import verify
from office.schemas import validate_ticket
from office import orchestrator
OUT=ROOT/"designs"/"smoke-test"; OUT.mkdir(parents=True,exist_ok=True)
os.environ.update({"TEMP":str(ROOT/"_runtime"/"tmp"),"TMP":str(ROOT/"_runtime"/"tmp"),"PYTHONPYCACHEPREFIX":str(ROOT/"_runtime"/"pycache")})
for x in ("tmp","cache/pip","cache/uv","pycache"): (ROOT/"_runtime"/x).mkdir(parents=True,exist_ok=True)
EXPECTED10=100*60*10-4*math.pi*3**2*10; EXPECTED12=100*60*12-4*math.pi*3**2*12
def make_script(height):
    commands=[{"command":"solid.box","params":{"length":100,"width":60,"height":height,"name":"Mounting plate"}}]
    for i,(x,y) in enumerate(((10,10),(90,10),(10,50),(90,50)),1): commands.append({"command":"solid.cylinder","params":{"diameter":6,"height":height,"base":[x,y,0],"operation":"cut","name":f"Through hole {i}"}})
    p=OUT/("plate.json" if height==10 else "fail_12mm.json"); p.write_text(json.dumps({"commands":commands},indent=2),encoding="utf-8"); return p
def measured(path):
    r=invoke("eval",path)
    if not r.ok: raise RuntimeError("eval failed: "+r.stderr[-1200:])
    return json.loads(r.stdout)
def write_svg(path):
    circles="".join(f'<circle cx="{x}" cy="{y}" r="3"/>' for x,y in ((10,10),(90,10),(10,50),(90,50)))
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="60mm" viewBox="0 0 100 60"><g fill="none" stroke="black" stroke-width="0.25"><rect width="100" height="60"/>'+circles+'</g></svg>',encoding="utf-8")
def _clean_real_auto(task_id):
    import shutil
    fixed=[ROOT/"designs"/task_id,ROOT/"tasks"/"done"/task_id,ROOT/"tasks"/"escalated"/task_id]
    for target in fixed:
        resolved=target.resolve(); base=ROOT.resolve()
        if base not in resolved.parents: raise RuntimeError("Refusing cleanup outside project root: "+str(target))
        if target.exists(): shutil.rmtree(target)
    for d in ("backlog","submissions/codex","submissions/copilot","submissions/antigravity","assigned/codex","assigned/copilot","assigned/antigravity","reviews","reviews/pending_boss"):
        folder=ROOT/"tasks"/d
        if not folder.exists(): continue
        for p in folder.glob(task_id+"*"):
            if p.is_file(): p.unlink()
            elif p.is_dir() and p.parent.resolve().is_relative_to(ROOT.resolve()): shutil.rmtree(p)

def run_real_auto(auto_worker="auto"):
    import subprocess,sys
    task_id="JOB-AUTO-SMOKE-001"; _clean_real_auto(task_id)
    selected=auto_worker
    if selected=="auto":
        from office.worker_adapters import config as worker_config
        cfg=worker_config(); selected=next((w for w in ("codex","copilot") if cfg.get("workers",{}).get(w,{}).get("mode")=="auto_cli" and cfg.get("workers",{}).get(w,{}).get("help_verified")),"")
        if not selected: raise AssertionError("No help-verified auto_cli worker available; see docs/cli_help_dump.txt")
    task={"task_id":task_id,"parent_job_id":task_id,"title":"RealAuto: khối đế 80x50x12, lỗ xuyên Ø10","owner":selected,"preferred_owner":auto_worker,"requested_mode":"3d","mode":"3d","original_user_request":"Dựng khối đế chữ nhật 80 x 50 x 12 mm có 1 lỗ tròn xuyên suốt đường kính 10 mm ở chính giữa tâm, xuất .sc, .step, .stl, .svg và ảnh PNG góc iso, top","plan_pending":False,"specs":{"units":"mm","target_bbox_mm":[80,50,12],"bbox_tolerance_mm":0.05,"expected_volume_mm3":80*50*12-math.pi*5**2*12,"volume_tolerance_pct":0.2,"expected_body_count":1,"required_exports":[".sc",".step",".stl",".svg",".png"]},"acceptance_criteria":["bbox 80x50x12 mm","1 closed body","volume within 0.2 percent","required exports parse"],"design_dir":str(ROOT/"designs"/task_id),"max_retries":3,"attempt":1,"previous_feedback":""}
    bp=ROOT/"tasks"/"backlog"/(task_id+".json"); bp.parent.mkdir(parents=True,exist_ok=True); bp.write_text(json.dumps(task,ensure_ascii=False,indent=2),encoding="utf-8")
    env=os.environ.copy(); rt=ROOT/"_runtime"; env["TEMP"]=str(rt/"tmp"); env["TMP"]=env["TEMP"]; env["PYTHONPYCACHEPREFIX"]=str(rt/"pycache"); env["OFFICE_REAL_BOSS"]="1"
    for d in ("tmp","pycache"): (rt/d).mkdir(parents=True,exist_ok=True)
    p=subprocess.run([sys.executable,"-m","office.mcp_job_runner",task_id],cwd=ROOT,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=900)
    done=ROOT/"tasks"/"done"/task_id; report=done/"BAO_CAO.md"
    expected=80*50*12-math.pi*25*12
    if p.returncode or not report.is_file(): raise AssertionError("RealAuto did not reach done. exit="+str(p.returncode)+" stdout="+p.stdout[-3000:]+" stderr="+p.stderr[-1000:])
    contents=report.read_text(encoding="utf-8")
    required_suffixes={".sc",".step",".stl",".svg",".png"}; present={f.suffix.lower() for f in done.iterdir() if f.is_file() and f.stat().st_size}
    if "PASS" not in contents or not required_suffixes.issubset(present): raise AssertionError("RealAuto final report/artifacts incomplete; missing="+str(required_suffixes-present))
    notes=ROOT/"logs"/"notifications.jsonl"
    if not notes.is_file() or task_id not in notes.read_text(encoding="utf-8"): raise AssertionError("RealAuto completion notification not logged")
    result={"status":"PASS","task_id":task_id,"boss_mode":"claude_desktop_mcp_or_gemini_l2","auto_worker":selected,"expected_volume_mm3":expected,"summary_vi":contents,"done_dir":str(done),"notifications_log":str(notes),"runner_stdout":p.stdout[-4000:]}
    print(json.dumps(result,ensure_ascii=False,indent=2)); return result

def _test_mcp_direct_entrypoint():
    import json as _json, os as _os, subprocess as _subprocess, sys as _sys
    runtime = ROOT / "_runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "tmp").mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in _os.environ.items() if k.upper() != "PYTHONPATH"}
    env.update({"PYTHONIOENCODING": "utf-8", "TEMP": str(runtime / "tmp"), "TMP": str(runtime / "tmp"), "PYTHONPYCACHEPREFIX": str(runtime / "pycache")})
    req = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"smoke-test","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized","params":{}},
        {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},
        {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"office_list_workers","arguments":{}}},
    ]
    p = _subprocess.run([_sys.executable, str(ROOT / "office" / "mcp_office_server.py")], cwd=str(runtime), env=env, input="\n".join(_json.dumps(x, ensure_ascii=False) for x in req)+"\n", text=True, encoding="utf-8", capture_output=True, timeout=20)
    assert p.returncode == 0, f"direct MCP launch failed: {p.stderr[-1000:]}"
    replies = [_json.loads(x) for x in p.stdout.splitlines() if x.strip()]
    assert len(replies) == 3, f"direct MCP returned {len(replies)} replies: {p.stderr[-500:]}"
    tools = replies[1].get("result", {}).get("tools", [])
    assert len(tools) == 5 and any(x.get("name") == "office_list_workers" for x in tools), "MCP tool list is incomplete"
    result = replies[2].get("result", {})
    payload = result.get("structuredContent", {})
    if not isinstance(payload, dict):
        for item in result.get("content", []):
            if item.get("type") == "text":
                try: payload = _json.loads(item.get("text", ""))
                except (TypeError, ValueError): payload = {}
                break
    if not isinstance(payload, dict): payload = {}
    raw_workers = payload.get("workers", {})
    safe_workers = {}
    if isinstance(raw_workers, dict):
        for name, info in raw_workers.items():
            if isinstance(info, dict):
                safe_workers[name] = {k: info[k] for k in ("mode", "available", "ready", "help_verified", "flags", "command_flags") if k in info}
            else:
                safe_workers[name] = bool(info)
    safe = {"status": payload.get("status", "ok"), "workers": safe_workers, "gemini_api_key_present": bool(payload.get("gemini_api_key_present", False))}
    print("MCP direct launch:", _json.dumps(safe, ensure_ascii=False, separators=(",", ":")))

def test_mcp_stdio():
    _test_mcp_direct_entrypoint()
    import subprocess,sys
    proc=subprocess.Popen([sys.executable,"-m","office.mcp_office_server"],cwd=ROOT,env={**os.environ,"TEMP":str(ROOT/"_runtime"/"tmp"),"TMP":str(ROOT/"_runtime"/"tmp"),"PYTHONPYCACHEPREFIX":str(ROOT/"_runtime"/"pycache"),"PYTHONPATH":str(ROOT)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8")
    requests=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"smoke","version":"1"}}},{"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"office_list_workers","arguments":{}}}]
    try:
        for req in requests: proc.stdin.write(json.dumps(req,ensure_ascii=False)+"\n")
        proc.stdin.flush(); replies=[]
        for _ in range(3): replies.append(json.loads(proc.stdout.readline()))
        assert replies[0]["result"]["protocolVersion"]=="2025-11-25"
        tools=replies[1]["result"]["tools"]; assert len(tools)==5
        assert {x["name"] for x in tools}=={"office_dispatch_job","office_check_job","office_list_workers","office_revise_job","office_open_in_solidcraft"}
        assert replies[2]["result"]["structuredContent"].get("workers")
    finally:
        proc.kill(); proc.communicate()

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--mock-boss",action="store_true"); ap.add_argument("--real-boss",action="store_true"); ap.add_argument("--real-auto",action="store_true"); ap.add_argument("--auto-worker",choices=["auto","codex","copilot","gemini"],default="auto"); args=ap.parse_args()
    test_mcp_stdio()
    if args.real_auto: run_real_auto(args.auto_worker); return
    if args.mock_boss and args.real_boss: raise SystemExit("choose either mock Boss or real Boss")
    if args.real_boss: os.environ["OFFICE_REAL_BOSS"]="1"
    badfile=make_script(12); bad=measured(badfile); assert abs(bad["total"]["volume_mm3"]-EXPECTED12)<.01 and bad["bodies"][0]["bbox"]["max"][2]==12
    # Verify FAIL against target 10 mm and inspect concrete revision feedback.
    badsc=OUT/"fail_12mm.sc"; badrun=invoke("run",badfile,"--save",badsc,"--param-check","strict")
    badreport=verify(badsc,{"expected_body_count":1,"target_bbox_mm":{"min":[0,0,0],"max":[100,60,10]},"expected_volume_mm3":EXPECTED10},[])
    assert not badreport["pass"] and badreport["fix_instructions"]
    revise={"status":"REVISE","defects":badreport["issues"],"fix_instructions":badreport["fix_instructions"],"summary_vi":"Sai chiều dày 12 mm; cần sửa về 10 mm."}
    assert revise["status"]=="REVISE" and "12" in revise["fix_instructions"]
    goodfile=make_script(10); good=measured(goodfile); assert good["body_count"]==1 and abs(good["total"]["volume_mm3"]-EXPECTED10)<.01
    assert good["bodies"][0]["bbox"]=={"min":[0,0,0],"max":[100,60,10]}
    sc=OUT/"plate.sc"; exports=[OUT/"plate.step",OUT/"plate.stl",OUT/"plate.svg",OUT/"iso.png",OUT/"top.png"]
    built=invoke("run",goodfile,"--save",sc,"--out",exports[0],"--out",exports[1],"--param-check","strict")
    write_svg(exports[2]); snapshots=[invoke("snapshot","--in",sc,"--out",exports[i],"--view",v,"--no-grid","--no-axes") for i,v in ((3,"iso"),(4,"top"))] if sc.exists() else []
    # CLI crashes caused by the sandbox are surfaced, but never mistaken for successful deliverables.
    report=verify(sc,{"expected_body_count":1,"target_bbox_mm":{"min":[0,0,0],"max":[100,60,10]},"expected_volume_mm3":EXPECTED10},exports)
    if not report["pass"]: raise RuntimeError("E2E artifact verification failed: "+"; ".join(report["issues"])+"; run-rc="+str(built.returncode)+" "+built.crash_message)
    ticket=validate_ticket({"task_id":"smoke-test","title":"Tấm gá 100 x 60 x 10 mm","owner":"codex","mode":"3d","original_user_request":"Tấm gá 100x60x10 mm, 4 lỗ xuyên Ø6 đối xứng cách mép 10 mm","specs":{"units":"mm","target_bbox_mm":{"min":[0,0,0],"max":[100,60,10]},"expected_volume_mm3":EXPECTED10,"expected_body_count":1,"required_exports":[".sc",".step",".stl",".svg",".png"]},"acceptance_criteria":["Đúng bbox và volume"],"design_dir":str(OUT),"max_retries":3,"attempt":1,"previous_feedback":""})
    manifest={"sc_file":str(sc),"script_file":str(goodfile),"exports":[str(x) for x in exports]}
    if args.mock_boss: orchestrator.run_boss=lambda *a:{"status":"PASS","defects":[],"fix_instructions":"","summary_vi":"Đúng thông số và bốn lỗ xuyên."}
    review=orchestrator.run_boss(ticket,report,goodfile,[exports[3],exports[4]])
    if review.get("status")=="WAIT_BOSS" and args.real_boss: raise RuntimeError("Claude Boss was queued; inspect the pending_boss JSON and response file.")
    if review["status"]=="PASS":
        orchestrator.finalize(ticket,manifest,report,review,1)
        if not (ROOT/"tasks"/"done"/ticket["task_id"]/"BAO_CAO.md").is_file(): raise AssertionError("PASS branch did not create Vietnamese BAO_CAO.md")
        notif=ROOT/"logs"/"notifications.jsonl"
        if not notif.is_file() or "smoke-test" not in notif.read_text(encoding="utf-8"): raise AssertionError("PASS branch did not log notification")
    result={"pass":True,"expected_volume_mm3":EXPECTED10,"expected_fail_volume_12mm_mm3":EXPECTED12,"measured_volume_mm3":good["total"]["volume_mm3"],"fail_detected":True,"fail_fix_instructions":badreport["fix_instructions"],"run_exit":built.returncode,"run_crash":built.crash_message,"artifacts":{str(p):p.stat().st_size if p.exists() else 0 for p in [sc,*exports]},"boss_mode":"mock" if args.mock_boss else "file_queue"}
    (OUT/"smoke_results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8"); print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
def test_mcp_stdio_direct_entrypoint():
    """Mirror Claude Desktop: direct script launch, foreign cwd, no PYTHONPATH."""
    import json as _json
    import os as _os
    import subprocess as _subprocess
    import sys as _sys
    runtime = ROOT / "_runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in _os.environ.items() if k.upper() != "PYTHONPATH"}
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "TEMP": str(runtime / "tmp"),
        "TMP": str(runtime / "tmp"),
        "PYTHONPYCACHEPREFIX": str(runtime / "pycache"),
    })
    (runtime / "tmp").mkdir(parents=True, exist_ok=True)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "smoke-test", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "office_list_workers", "arguments": {}}},
    ]
    proc = _subprocess.run(
        [_sys.executable, str(ROOT / "office" / "mcp_office_server.py")],
        cwd=str(runtime), env=env,
        input="\n".join(_json.dumps(item, ensure_ascii=False) for item in requests) + "\n",
        text=True, encoding="utf-8", capture_output=True, timeout=20,
    )
    assert proc.returncode == 0, f"direct MCP launch failed ({proc.returncode}): {proc.stderr[-1000:]}"
    replies = [_json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(replies) == 3, f"expected 3 JSON-RPC replies, got {len(replies)}; stderr={proc.stderr[-500:]}"
    listed = replies[1].get("result", {}).get("tools", [])
    names = [item.get("name") for item in listed]
    assert len(names) == 5 and "office_list_workers" in names, f"unexpected MCP tools: {names}"
    call_result = replies[2].get("result", {})
    payload = call_result.get("structuredContent")
    if not isinstance(payload, dict):
        for item in call_result.get("content", []):
            if item.get("type") == "text":
                try:
                    payload = _json.loads(item.get("text", ""))
                except (TypeError, ValueError):
                    payload = {"status": "unparsed"}
                break
    payload = payload if isinstance(payload, dict) else {}
    safe = {
        "status": payload.get("status", "ok"),
        "workers": payload.get("workers", {}),
        "gemini_api_key_present": bool(payload.get("gemini_api_key_present", False)),
    }
    print("MCP direct launch:", _json.dumps(safe, ensure_ascii=False, separators=(",", ":")))

