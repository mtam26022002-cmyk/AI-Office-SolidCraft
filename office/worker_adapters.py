"""Isolated asynchronous AI worker adapters with a deterministic file-queue fallback."""
import json, os, subprocess, time, shlex
from pathlib import Path
from .cad_bridge import ROOT, environment

def config(): return json.loads((ROOT/"config"/"office_config.json").read_text(encoding="utf-8-sig"))

def prepare_queue(ticket, worker):
    folder=ROOT/"tasks"/"assigned"/worker; folder.mkdir(parents=True,exist_ok=True)
    path=folder/(ticket["task_id"]+".json"); path.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    guide=folder/(ticket["task_id"]+"_INSTRUCTIONS.md")
    guide.write_text("Đọc ticket JSON cạnh file này. Chỉ ghi trong design_dir của ticket. Tạo model SolidCraft, export theo yêu cầu và nộp manifest bằng submit-task.ps1. Không dùng file của task khác.\n",encoding="utf-8")
    return path

def dispatch(ticket, prompt):
    worker=ticket["owner"]; item=config()["workers"].get(worker,{"mode":"file_queue"})
    if item.get("mode")!="auto_cli": return {"mode":"file_queue","ticket":str(prepare_queue(ticket,worker))}
    exe=config().get("confirmed_tool_paths",{}).get(worker,item["path"])
    # Only use flags that are known from the CLI's captured help. Remaining tools use file_queue.
    if worker!="copilot" or item.get("mode")!="auto_cli" or not item.get("help_verified",False): return {"mode":"file_queue","reason":item.get("reason","CLI --help was not executable/verified in this sandbox"),"ticket":str(prepare_queue(ticket,worker))}
    exe=item["path"]
    try:
        proc=subprocess.Popen([exe,"-p",prompt],cwd=ticket["design_dir"],env=environment(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
        return {"mode":"auto_cli","process":proc}
    except OSError as e: return {"mode":"file_queue","reason":str(e),"ticket":str(prepare_queue(ticket,worker))}

def run_boss(ticket,verify_report,script_file,images=()):
    cfg=config(); boss=cfg.get("workers",{}).get("claude",{}); prompt=("Review this SolidCraft task as Boss. Read the original request, ticket, L1 verification report, CAD script and supplied PNGs. Return exactly JSON: {\"status\":\"PASS|REVISE|ESCALATE\",\"defects\":[string],\"fix_instructions\":string,\"summary_vi\":string}. Do not claim visual review if images cannot be opened.\nORIGINAL_REQUEST:\n"+ticket["original_user_request"]+"\nTICKET:\n"+json.dumps(ticket,ensure_ascii=False)+"\nL1_REPORT:\n"+json.dumps(verify_report,ensure_ascii=False)+"\nCAD_SCRIPT:\n"+Path(script_file).read_text(encoding="utf-8-sig")+"\nPNG_PATHS:\n"+"\n".join(map(str,images)))
    # Claude flags must be checked against this machine's --help before switching auto_cli on.
    if boss.get("mode")=="auto_cli" and boss.get("help_verified",False):
        exe=cfg.get("confirmed_tool_paths",{}).get("claude",boss["path"])
        try:
            p=subprocess.run([exe,"-p",prompt,"--output-format","json"],cwd=ROOT,env=environment(),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=cfg.get("worker_timeout_seconds",900))
            if p.returncode==0:
                text=p.stdout.strip(); first=text.find("{"); last=text.rfind("}")
                if first>=0 and last>first: return json.loads(text[first:last+1])
            return pending_boss(ticket,verify_report,"Claude CLI failed: "+p.stderr[-1000:],script_file,images)
        except (OSError,subprocess.TimeoutExpired,ValueError) as e: return pending_boss(ticket,verify_report,str(e),script_file,images)
    return pending_boss(ticket,verify_report,boss.get("reason","Claude auto CLI not enabled"),script_file,images)

def pending_boss(ticket,report,reason,script_file=None,images=()):
    folder=ROOT/"tasks"/"reviews"/"pending_boss"; folder.mkdir(parents=True,exist_ok=True)
    p=folder/(ticket["task_id"]+".json")
    p.write_text(json.dumps({"ticket":ticket,"verify_report":report,"script_file":str(script_file) if script_file else None,"png_paths":list(map(str,images)),"reason":reason,"required_review_schema":{"status":["PASS","REVISE","ESCALATE"],"defects":"array[string]","fix_instructions":"string","summary_vi":"string"}},ensure_ascii=False,indent=2),encoding="utf-8")
    p.with_suffix(".md").write_text("# Boss review needed\n\nRead only the request, ticket, L1 report, `script_file` and listed PNG paths in the JSON. Save a JSON review with status PASS, REVISE or ESCALATE as `"+ticket["task_id"]+".review.json`. Required fields: status, defects (string array), fix_instructions, summary_vi.\n",encoding="utf-8")
    return {"status":"WAIT_BOSS","reason":reason,"path":str(p)}

def wait_submission(worker, task_id, timeout):
    path=ROOT/"tasks"/"submissions"/worker/(task_id+".json"); end=time.monotonic()+timeout
    while time.monotonic()<end:
        if path.exists(): return path
        time.sleep(2)
    return None

# Config-driven implementations below deliberately supersede the historical adapters above.
def dispatch(ticket,prompt):
    worker=ticket["owner"]; cfg=config(); item=cfg["workers"].get(worker,{"mode":"file_queue"})
    if item.get("mode")!="auto_cli" or item.get("help_verified") is not True or not item.get("args_template"):
        return {"mode":"file_queue","reason":item.get("reason","exact CLI help flags not verified"),"ticket":str(prepare_queue(ticket,worker))}
    exe=cfg.get("confirmed_tool_paths",{}).get(worker,item.get("path"))
    args=[str(a).replace("{prompt}",prompt).replace("{design_dir}",ticket["design_dir"]).replace("{ticket}",str(ROOT/"tasks"/"assigned"/worker/(ticket["task_id"]+".json"))) for a in item["args_template"]]
    try:
        proc=subprocess.Popen([exe,*args],cwd=ticket["design_dir"],env=environment(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
        return {"mode":"auto_cli","process":proc}
    except OSError as e: return {"mode":"file_queue","reason":str(e),"ticket":str(prepare_queue(ticket,worker))}

_run_boss_unconfigured=run_boss
def run_boss(ticket,verify_report,script_file,images=()):
    cfg=config(); boss=cfg["workers"].get("claude",{}); reason=boss.get("reason","CLI flags not verified")
    prompt=("Stateless Boss review. Read the supplied ticket, original request, L1 report, CAD script and PNGs. Return only JSON with keys status (PASS|REVISE|ESCALATE), defects array of strings, fix_instructions string, summary_vi string.\n"+json.dumps({"ticket":ticket,"l1":verify_report,"script_file":str(script_file),"png_paths":list(map(str,images))},ensure_ascii=False))
    if boss.get("mode")=="auto_cli" and boss.get("help_verified") is True and boss.get("args_template"):
        exe=cfg.get("confirmed_tool_paths",{}).get("claude",boss.get("path")); args=[str(x).replace("{prompt}",prompt) for x in boss["args_template"]]
        try:
            p=subprocess.run([exe,*args],cwd=ROOT,env=environment(),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=cfg.get("worker_timeout_seconds",900))
            if p.returncode==0:
                a=p.stdout.find("{"); b=p.stdout.rfind("}")
                if a>=0 and b>a:
                    obj=json.loads(p.stdout[a:b+1]); from .schemas import validate_review; return validate_review(obj)
            reason=f"Claude exit {p.returncode}: {p.stderr[-1200:]}"
        except (OSError,subprocess.TimeoutExpired,ValueError) as e: reason=str(e)
    return pending_boss(ticket,verify_report,reason,script_file,images)

_configured_boss=run_boss
def run_boss(ticket,verify_report,script_file,images=()):
    import os
    if os.environ.get("OFFICE_REAL_BOSS")!="1": return _configured_boss(ticket,verify_report,script_file,images)
    cfg=config(); exe=cfg.get("confirmed_tool_paths",{}).get("claude","claude.cmd")
    prompt=("You are the stateless CAD Boss. Review the original user request, ticket, L1 report, CAD command script and the two PNG views at the paths below. Read the script and inspect the PNGs using available Claude Code tools. Return only a JSON object exactly matching this schema: {\"status\":\"PASS|REVISE|ESCALATE\",\"defects\":[\"...\"],\"fix_instructions\":\"...\",\"summary_vi\":\"...\"}. Never approve a stated dimension contradicted by L1 measurements.\nORIGINAL REQUEST:\n"+str(ticket.get("original_user_request",""))+"\nTICKET:\n"+json.dumps(ticket,ensure_ascii=False)+"\nL1 REPORT:\n"+json.dumps(verify_report,ensure_ascii=False)+"\nCAD SCRIPT PATH:\n"+str(script_file)+"\nPNG ISO/TOP PATHS:\n"+"\n".join(map(str,images)))
    claude_state=ROOT/"_runtime"/"claude_config"; claude_state.mkdir(parents=True,exist_ok=True)
    env=environment(); env["CLAUDE_CONFIG_DIR"]=str(claude_state); env["OFFICE_CLAUDE_EXE"]=exe; env["OFFICE_CLAUDE_PROMPT"]=prompt; env["PYTHONUTF8"]="1"; env["PYTHONIOENCODING"]="utf-8"
    ps="$ErrorActionPreference='Stop'; & $env:OFFICE_CLAUDE_EXE -p $env:OFFICE_CLAUDE_PROMPT --output-format json; exit $LASTEXITCODE"
    try:
        p=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],cwd=ROOT,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=cfg.get("worker_timeout_seconds",900))
        if p.returncode:
            return pending_boss(ticket,verify_report,f"Claude Code exit {p.returncode}: {p.stderr[-1200:]}",script_file,images)
        raw=json.loads(p.stdout)
        if isinstance(raw,dict) and isinstance(raw.get("result"),str):
            inner=raw["result"].strip(); a=inner.find("{"); b=inner.rfind("}"); raw=json.loads(inner[a:b+1]) if a>=0 and b>a else {}
        from .schemas import validate_review
        return validate_review(raw)
    except (OSError,subprocess.TimeoutExpired,json.JSONDecodeError,ValueError) as e:
        return pending_boss(ticket,verify_report,"Claude Code review unavailable: "+str(e),script_file,images)

# Windows-safe final adapter. The review prompt goes on stdin, never through .cmd arguments.
def _review_object(stdout):
    import json,re
    text=(stdout or "").strip()
    if not text: raise ValueError("Claude stdout was empty")
    fenced=re.search(r"```(?:json)?\s*(.*?)\s*```",text,re.I|re.S)
    if fenced: text=fenced.group(1).strip()
    try: obj=json.loads(text)
    except json.JSONDecodeError: obj=None
    for _ in range(3):
        if isinstance(obj,dict) and "status" in obj: return obj
        if isinstance(obj,dict):
            inner=obj.get("structured_output",obj.get("result"))
            if isinstance(inner,dict): obj=inner; continue
            if isinstance(inner,str):
                s=inner.strip(); f=re.search(r"```(?:json)?\s*(.*?)\s*```",s,re.I|re.S); s=f.group(1).strip() if f else s
                try: obj=json.loads(s); continue
                except json.JSONDecodeError: text=s
        break
    decoder=json.JSONDecoder()
    for match in re.finditer(r"\{",text):
        try:
            item,_=decoder.raw_decode(text[match.start():])
            if isinstance(item,dict) and "status" in item: return item
        except json.JSONDecodeError: pass
    raise ValueError("Claude stdout did not contain a review JSON object")

def run_boss(ticket,verify_report,script_file,images=()):
    import os,subprocess
    if os.environ.get("OFFICE_REAL_BOSS")!="1": return _configured_boss(ticket,verify_report,script_file,images)
    cfg=config(); exe=cfg.get("confirmed_tool_paths",{}).get("claude","claude.cmd")
    prompt=("You are the stateless Boss reviewer for SolidCraft. Review the original request, ticket, L1 report, CAD script path and both PNG images. You may read the script and inspect images. Return only JSON matching exactly: {\"status\":\"PASS|REVISE|ESCALATE\",\"defects\":[string],\"fix_instructions\":string,\"summary_vi\":string}. Treat L1 dimensions as measurements and reject contradictory geometry.\nORIGINAL REQUEST:\n"+str(ticket.get("original_user_request",""))+"\nTICKET:\n"+json.dumps(ticket,ensure_ascii=False)+"\nL1 REPORT:\n"+json.dumps(verify_report,ensure_ascii=False)+"\nCAD SCRIPT PATH:\n"+str(script_file)+"\nPNG ISO/TOP PATHS:\n"+"\n".join(map(str,images)))
    env=os.environ.copy(); runtime=ROOT/"_runtime"; tmp=runtime/"tmp"; pycache=runtime/"pycache"
    for d in (tmp,pycache): d.mkdir(parents=True,exist_ok=True)
    env["TEMP"]=str(tmp); env["TMP"]=str(tmp); env["PYTHONPYCACHEPREFIX"]=str(pycache)
    flags=["-p","--output-format","json","--no-session-persistence","--allowedTools","Read"]
    command='"'+exe+'" '+subprocess.list2cmdline(flags)
    try:
        p=subprocess.run(["cmd.exe","/d","/s","/c",command],cwd=ROOT,env=env,input=prompt,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
        try: review=_review_object(p.stdout)
        except ValueError as parse_error:
            reason=f"Boss CLI returncode={p.returncode}; parse={parse_error}; stderr={p.stderr[-500:]}; stdout={p.stdout[-4000:]}"
            log=ROOT/"logs"/"boss_claude.log"; log.parent.mkdir(parents=True,exist_ok=True)
            with log.open("a",encoding="utf-8") as f: f.write(reason+"\n---\n")
            return pending_boss(ticket,verify_report,reason,script_file,images)
        from .schemas import validate_review
        review=validate_review(review)
        if p.returncode!=0:
            reason=f"Boss CLI returncode={p.returncode}; stderr={p.stderr[-500:]}; stdout={p.stdout[-4000:]}"
            log=ROOT/"logs"/"boss_claude.log"; log.parent.mkdir(parents=True,exist_ok=True)
            with log.open("a",encoding="utf-8") as f: f.write(reason+"\n---\n")
            return pending_boss(ticket,verify_report,reason,script_file,images)
        print(json.dumps({"boss_mode":"claude_cli","status":review["status"],"summary_vi":review["summary_vi"]},ensure_ascii=False),flush=True)
        return review
    except (OSError,subprocess.TimeoutExpired) as e:
        reason=f"Boss CLI launch/timeout error: {type(e).__name__}: {e}"
        log=ROOT/"logs"/"boss_claude.log"; log.parent.mkdir(parents=True,exist_ok=True)
        with log.open("a",encoding="utf-8") as f: f.write(reason+"\n---\n")
        return pending_boss(ticket,verify_report,reason,script_file,images)

def plan_job(request,preferred_owner="auto",requested_mode="auto",task_id="job"):
    """Ask stateless Claude for a strict task plan; returns dict or None on CLI failure."""
    import os,subprocess
    cfg=config(); exe=cfg.get("confirmed_tool_paths",{}).get("claude",r"C:\Users\Admin\AppData\Roaming\npm\claude.cmd")
    workers=["codex","copilot","antigravity"]
    prompt=("Create one SolidCraft worker ticket from this Vietnamese request. Return only JSON with exactly keys title, owner, mode, specs, acceptance_criteria. owner must be one of codex/copilot/antigravity; honor preferred_owner if it is not auto. mode must be 2d/3d/sheet_metal/assembly; honor requested_mode if it is not auto. Fill expected_volume_mm3 only when the geometry can be calculated exactly from explicit dimensions; do not invent dimensions. Required exports default to .sc,.step,.stl and .svg for 2D outputs, plus .png. Keep units mm.\n"+json.dumps({"task_id":task_id,"request_vi":request,"preferred_owner":preferred_owner,"requested_mode":requested_mode,"available_workers":workers},ensure_ascii=False))
    env=os.environ.copy(); rt=ROOT/"_runtime"; tmp=rt/"tmp"; pc=rt/"pycache"
    for d in (tmp,pc): d.mkdir(parents=True,exist_ok=True)
    env["TEMP"]=str(tmp); env["TMP"]=str(tmp); env["PYTHONPYCACHEPREFIX"]=str(pc)
    command='"'+exe+'" '+subprocess.list2cmdline(["-p","--output-format","json","--no-session-persistence","--allowedTools","Read"])
    try:
        p=subprocess.run(["cmd.exe","/d","/s","/c",command],cwd=ROOT,env=env,input=prompt,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
        if p.returncode: return None
        return _plan_json(p.stdout)
    except (OSError,subprocess.TimeoutExpired,ValueError): return None

def _plan_json(text):
    import json,re
    s=(text or "").strip(); m=re.search(r"```(?:json)?\s*(.*?)\s*```",s,re.I|re.S); s=m.group(1).strip() if m else s
    try: obj=json.loads(s)
    except json.JSONDecodeError:
        obj=None
        d=json.JSONDecoder()
        for x in re.finditer(r"\{",s):
            try: obj,_=d.raw_decode(s[x.start():]); break
            except json.JSONDecodeError: continue
    if isinstance(obj,dict) and isinstance(obj.get("result"),str): return _plan_json(obj["result"])
    return obj if isinstance(obj,dict) else None

_dispatch_before_cookbook=dispatch
def dispatch(ticket,prompt):
    import subprocess
    design=Path(ticket["design_dir"]); design.mkdir(parents=True,exist_ok=True)
    model=design/"model.json"; cookbook=ROOT/"docs"/"solidcraft_cad_cookbook.md"; example=ROOT/"designs"/"smoke-test"/"plate.json"
    previous=model.read_text(encoding="utf-8-sig") if model.exists() else "(no previous model.json)"
    cookbook_text=cookbook.read_text(encoding="utf-8-sig") if cookbook.is_file() else "Cookbook unavailable; use only commands in solidcraft_commands_index.json."
    sample=example.read_text(encoding="utf-8-sig") if example.is_file() else ""
    task_prompt=(prompt+"\n\nSOLIDCRAFT 0.68.0 REFERENCE:\n"+cookbook_text+"\n\nPASSING JSON EXAMPLE:\n"+sample+"\n\nMODEL OUTPUT CONTRACT:\nCreate or edit exactly "+str(model)+" as UTF-8 JSON for solidcraft-cli run. It must be an object with a nonempty commands array. Use only verified SolidCraft command ids and exact params from the cookbook/commands index. For every l2/attempt > 1, read previous_feedback and previous model below; do not repeat the failed syntax. In particular, Wire has no closed loop means your sketch boundary is open: close the loop or use the verified solid.cylinder operation=cut pattern for round holes.\nATTEMPT="+str(ticket.get("attempt",1))+"\nPREVIOUS_FEEDBACK:\n"+str(ticket.get("previous_feedback",""))+"\nPREVIOUS MODEL.JSON:\n"+previous)
    prompt_file=design/"worker_prompt.md"; prompt_file.write_text(task_prompt,encoding="utf-8")
    short_prompt="Read and follow worker_prompt.md in the current task directory; create model.json exactly as specified, then stop."
    result=_dispatch_before_cookbook(ticket,short_prompt)
    proc=result.get("process") if isinstance(result,dict) else None
    if proc is not None:
        try:
            stdout,stderr=proc.communicate(timeout=900); result={k:v for k,v in result.items() if k!="process"}; result.update({"exit_code":proc.returncode,"stdout":stdout[-4000:],"stderr":stderr[-2000:]})
        except subprocess.TimeoutExpired:
            proc.kill(); stdout,stderr=proc.communicate(); result={"mode":"auto_cli","exit_code":-1,"stdout":stdout[-4000:],"stderr":stderr[-2000:],"error":"worker timed out after 180 seconds"}
    if result.get("mode")=="auto_cli":
        try:
            data=json.loads(model.read_text(encoding="utf-8-sig"))
            if not isinstance(data,dict) or not isinstance(data.get("commands"),list) or not data["commands"]: raise ValueError("model.json must be object with nonempty commands array")
            result.update({"model_file":str(model),"model_valid":True})
        except (OSError,json.JSONDecodeError,ValueError) as e: result.update({"model_file":str(model),"model_valid":False,"error":str(e)})
    return result

# In the Claude Desktop architecture, Claude is the MCP host and no Claude Code CLI is called.
def plan_job(request,preferred_owner="auto",requested_mode="auto",task_id="job"):
    return None

def run_boss(ticket,verify_report,script_file,images=()):
    from .gemini_client import has_api_key,review_cad_images
    if not has_api_key(): return {"status":"SKIPPED","reason":"skipped_no_gemini_key","summary_vi":"Không có Gemini API key; Claude Desktop Boss có thể xem report và ảnh."}
    result=review_cad_images(ticket,verify_report,Path(script_file).read_text(encoding="utf-8-sig"),images)
    return result.get("review") if result.get("ok") else {"status":"SKIPPED","reason":result.get("error","Gemini review failed")}

def config():
    """Use only documented flags from the saved per-tool help sections; persist resolved modes locally."""
    import re
    p=ROOT/"config"/"office_config.json"; cfg=json.loads(p.read_text(encoding="utf-8-sig")); help_path=ROOT/"docs"/"cli_help_dump.txt"
    if not help_path.is_file(): return cfg
    text=help_path.read_text(encoding="utf-8-sig",errors="replace")
    def section(names):
        lines=text.splitlines(); start=None; out=[]
        active=False
        for i,line in enumerate(lines):
            low=line.lower()
            heading=line.strip().startswith("=")
            if heading and "help" in low and any(n in low for n in names): start=i+1; active=True; continue
            if heading and active: active=False
            elif active: out.append(line)
        return "\n".join(out)
    caps={"claude":section(["claude"]),"codex":section(["codex"]),"copilot":section(["copilot"]),"antigravity":section(["antigravity"])}
    workers=cfg.setdefault("workers",{})
    paths=cfg.setdefault("confirmed_tool_paths",{})
    for key,path_key in (("codex","codex"),("copilot","copilot"),("antigravity","antigravity_gui")):
        if paths.get(path_key): workers.setdefault(key,{})["path"]=paths[path_key]
    workers.setdefault("gemini",{}).update({"mode":"auto_api","reason":"stdlib Gemini REST; key detected at call time"})
    workers.setdefault("claude",{}).update({"mode":"claude_desktop_mcp","path":""})
    for key in ("codex","copilot","antigravity"):
        w=workers.setdefault(key,{})
        w["help_verified"]=False
        w["mode"]="file_queue"
        w.pop("args_template",None)
    # CLI help parser is conservative: it enables only complete, visible flag sets.
    c=caps["claude"].lower(); claude=workers.setdefault("claude",{})
    if cfg.get("boss_mode")!="claude_desktop_mcp" and ("--output-format" in c and ("-p" in c or "--print" in c)):
        claude.update({"mode":"auto_cli","help_verified":True,"args_template":["-p","--output-format","json"]+(["--no-session-persistence"] if "--no-session-persistence" in c else [])+(["--allowedTools","Read"] if "--allowedtools" in c else []),"timeout_seconds":120})
    co=caps["codex"].lower(); codex=workers.setdefault("codex",{})
    if "exec" in co and "--sandbox" in co and "workspace-write" in co and "--ask-for-approval" in co and "never" in co:
        cd="--cd" if "--cd" in co else ("-C" if re.search(r"(?m)^\s*-C(?:,|\s)",caps["codex"]) else None)
        if cd:
            codex.update({"mode":"auto_cli","help_verified":True,"args_template":["exec",cd,"{design_dir}","--sandbox","workspace-write","{prompt}"],"timeout_seconds":900})
    cp=caps["copilot"].lower(); copilot=workers.setdefault("copilot",{})
    prompt_flag="--prompt" if "--prompt" in cp else ("-p" if re.search(r"(?m)^\s*-p(?:,|\s)",caps["copilot"]) else None)
    auto_flag=next((x for x in ("--allow-all-tools","--yolo","--allow-all") if x in cp),None)
    if prompt_flag and auto_flag: copilot.update({"mode":"auto_cli","help_verified":True,"args_template":[prompt_flag,"{prompt}",auto_flag],"timeout_seconds":900})
    ag=caps["antigravity"].lower(); anti=workers.setdefault("antigravity",{})
    ag_prompt="--prompt" if "--prompt" in ag else ("-p" if re.search(r"(?m)^\s*-p(?:,|\s)",caps["antigravity"]) else None)
    if ag_prompt and ("--non-interactive" in ag or "--print" in ag): anti.update({"mode":"auto_cli","help_verified":True,"args_template":[ag_prompt,"{prompt}"],"timeout_seconds":900})
    # Resolve paths from the explicit h2pc section; PATH command names remain the fallback.
    m=re.search(r"(?ims)^=+\s*REAL PATHS\s*\(h2pc\)\s*=+\s*$(.*?)(?=^=+|\Z)",text)
    if m:
        paths=m.group(1)
        for key in ("claude","antigravity","copilot","codex"):
            hit=re.search(r"(?im)^\s*"+key+r"(?:_cli)?\s*[:=]\s*(\S+)\s*$",paths)
            if hit: cfg.setdefault("confirmed_tool_paths",{})[key]=hit.group(1)
    # Verified test results authorize the real Claude path even when help dump headings differ.
    if claude.get("mode")=="auto_cli": cfg.setdefault("confirmed_tool_paths",{}).setdefault("claude","claude.cmd")
    p.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return cfg

def dispatch(ticket,prompt):
    import subprocess
    cfg=config(); worker=ticket["owner"]; item=cfg.get("workers",{}).get(worker,{"mode":"file_queue"})
    if item.get("mode")!="auto_cli" or item.get("help_verified") is not True or not item.get("args_template"):
        return {"mode":"file_queue","reason":item.get("reason","No verified noninteractive CLI flags in docs/cli_help_dump.txt"),"ticket":str(prepare_queue(ticket,worker))}
    design=Path(ticket["design_dir"]); design.mkdir(parents=True,exist_ok=True); model=design/"model.json"
    cookbook=ROOT/"docs"/"solidcraft_cad_cookbook.md"; command_index=ROOT/"docs"/"solidcraft_commands_index.json"; example=ROOT/"designs"/"smoke-test"/"plate.json"
    old=model.read_text(encoding="utf-8-sig") if model.exists() else "(none)"
    context=("TASK JSON:\n"+json.dumps(ticket,ensure_ascii=False,indent=2)+"\nPREVIOUS_FEEDBACK:\n"+ticket.get("previous_feedback","")+"\nOUTPUT: Create valid SolidCraft CLI JSON at model.json in this directory. Do not use unverified command ids. Also create each requested non-native export (for example a valid SVG drawing) in this directory.\nTASK PROMPT:\n"+prompt+"\nSOLIDCRAFT COOKBOOK:\n"+(cookbook.read_text(encoding="utf-8-sig") if cookbook.exists() else "")+"\nCOMMAND INDEX:\n"+(command_index.read_text(encoding="utf-8-sig") if command_index.exists() else "")+"\nPASSING PLATE EXAMPLE:\n"+(example.read_text(encoding="utf-8-sig") if example.exists() else "")+"\nPREVIOUS model.json (do not repeat rejected syntax):\n"+old)
    (design/"worker_prompt.md").write_text(context,encoding="utf-8")
    short="Read worker_prompt.md in the current task directory and create/update model.json exactly as instructed."
    exe=cfg.get("confirmed_tool_paths",{}).get(worker,item.get("path")); args=[str(v).replace("{prompt}",short).replace("{design_dir}",str(design)).replace("{prompt_file}",str(design/"worker_prompt.md")) for v in item["args_template"]]
    env=os.environ.copy(); rt=ROOT/"_runtime"; temp=rt/"tmp"; pycache=rt/"pycache"
    for d in (temp,pycache): d.mkdir(parents=True,exist_ok=True)
    env["TEMP"]=str(temp); env["TMP"]=str(temp); env["PYTHONPYCACHEPREFIX"]=str(pycache)
    timeout=item.get("timeout_seconds",900)
    try:
        if str(exe).lower().endswith(".cmd"):
            command='"'+str(exe)+'" '+subprocess.list2cmdline(args)
            run=["cmd.exe","/d","/s","/c",command]
        else: run=[str(exe),*args]
        p=subprocess.run(run,cwd=design,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
        result={"mode":"auto_cli","exit_code":p.returncode,"stdout":p.stdout[-4000:],"stderr":p.stderr[-2000:]}
    except subprocess.TimeoutExpired as e: return {"mode":"auto_cli","exit_code":-1,"stdout":str(e.stdout or "")[-4000:],"stderr":str(e.stderr or "")[-1000:],"error":f"worker timeout after {timeout}s"}
    except OSError as e: return {"mode":"file_queue","reason":str(e),"ticket":str(prepare_queue(ticket,worker))}
    try:
        data=json.loads(model.read_text(encoding="utf-8-sig"))
        if not isinstance(data,dict) or not isinstance(data.get("commands"),list) or not data["commands"]: raise ValueError("model.json must contain a nonempty commands array")
        result.update({"model_file":str(model),"model_valid":True})
    except (OSError,json.JSONDecodeError,ValueError) as e: result.update({"model_file":str(model),"model_valid":False,"error":"invalid model.json: "+str(e)})
    return result
