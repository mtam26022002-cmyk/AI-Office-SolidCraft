"""Background runner used only by the Claude Desktop MCP server."""
import json,os,shutil,sys,time,traceback
from pathlib import Path
if __package__ in (None,""):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import sys as _office_sys
from pathlib import Path as _office_Path
if __package__ in (None, ""):
    _office_sys.path.insert(0, str(_office_Path(__file__).resolve().parent.parent))
from office.cad_bridge import ROOT,config,run_script,snapshot,invoke
from office.cad_verify import verify
from office.gemini_client import has_api_key,generate_solidcraft_script,review_cad_images
from office.notifier import notify
from office.worker_adapters import dispatch

STATE=ROOT/"tasks"/"state"
def _write_state(task_id,**data):
    STATE.mkdir(parents=True,exist_ok=True); path=STATE/(task_id+".json"); tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"task_id":task_id,"updated_at":time.time(),**data},ensure_ascii=False,indent=2),encoding="utf-8"); tmp.replace(path)
def _ticket_path(task_id):
    p=ROOT/"tasks"/"backlog"/(task_id+".json")
    if p.is_file(): return p
    for worker in ("codex","copilot","gemini","antigravity"):
        p=ROOT/"tasks"/"assigned"/worker/(task_id+".json")
        if p.is_file(): return p
    return None
def _finish(ticket,design,report,review,l2_status):
    task=ticket["task_id"]; dest=ROOT/"tasks"/"done"/task; dest.mkdir(parents=True,exist_ok=True)
    artifacts=[p for p in design.iterdir() if p.is_file() and p.suffix.lower() in (".sc",".step",".stp",".stl",".svg",".dxf",".pdf",".png",".json")]
    for p in artifacts: shutil.copy2(p,dest/p.name)
    m=report.get("eval",{}); summary=(review or {}).get("summary_vi","")
    text=(f"# Báo cáo bàn giao: {ticket['title']}\n\n- Kết quả: PASS\n- Lượt: {ticket['attempt']}\n- Body count: {m.get('body_count')}\n- Bbox mm: {m.get('bbox_mm')}\n- Volume mm³: {m.get('volume_mm3')}\n- L2: {l2_status}\n- Nhận xét: {summary or 'Không có nhận xét Gemini; Claude Desktop có thể xem file và ảnh.'}\n\n## Tệp\n"+"\n".join(f"- `{dest/p.name}`" for p in artifacts)+"\n")
    (dest/"BAO_CAO.md").write_text(text,encoding="utf-8")
    (dest/(ticket["task_id"]+".ticket.json")).write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    notify("SolidCraft: hoàn tất",task,"PASS")
    return {"status":"done","attempt":ticket["attempt"],"eval":m,"l2_review":l2_status,"summary_vi":summary,"artifacts":[str(dest/p.name) for p in artifacts]+[str(dest/"BAO_CAO.md")]}
def run(task_id):
    path=_ticket_path(task_id)
    if not path: _write_state(task_id,status="failed",error="ticket not found"); return
    ticket=json.loads(path.read_text(encoding="utf-8-sig")); ticket.setdefault("attempt",1); ticket.setdefault("max_retries",3)
    design=Path(ticket["design_dir"]); design.mkdir(parents=True,exist_ok=True); ticket["design_dir"]=str(design)
    owner=ticket.get("owner","codex"); mode=ticket.get("mode","3d"); _write_state(task_id,status="running",attempt=ticket["attempt"],worker=owner)
    cookbook=(ROOT/"docs"/"solidcraft_cad_cookbook.md").read_text(encoding="utf-8-sig")
    example=json.loads((ROOT/"designs"/"smoke-test"/"plate.json").read_text(encoding="utf-8-sig"))
    for attempt in range(int(ticket["attempt"]),4):
        ticket["attempt"]=attempt; ticket_path=ROOT/"tasks"/"assigned"/owner/(task_id+".json"); ticket_path.parent.mkdir(parents=True,exist_ok=True); ticket_path.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
        model=design/"model.json"; previous=json.loads(model.read_text(encoding="utf-8-sig")) if model.is_file() else None
        if owner=="gemini":
            result=generate_solidcraft_script(ticket,cookbook,example,ticket.get("previous_feedback",""),previous)
            if not result.get("ok"): feedback=result.get("error","Gemini generation failed"); _retry(ticket,task_id,feedback,attempt); continue
            model_object=dict(result["model_json"]); svg_text=model_object.pop("svg_text",None)
            model.write_text(json.dumps(model_object,ensure_ascii=False,indent=2),encoding="utf-8")
            if isinstance(svg_text,str): (design/"model.svg").write_text(svg_text,encoding="utf-8")
        else:
            result=dispatch(ticket,"Create a valid model.json and requested exports for this ticket.")
            if result.get("mode")=="file_queue":
                state="awaiting_antigravity" if owner=="antigravity" else "queued"
                _write_state(task_id,status=state,attempt=attempt,worker=owner,hint=result.get("reason")); return
            if result.get("exit_code")!=0 or not result.get("model_valid"):
                feedback="Worker("+str(owner)+") rc="+str(result.get("exit_code"))+" model_valid="+str(result.get("model_valid"))+" err="+str(result.get("error",""))+" stderr="+str(result.get("stderr",""))[-600:]+" stdout="+str(result.get("stdout",""))[-300:]
                _cfg_p=ROOT/"config"/"office_config.json"
                _allow_fb=bool(json.loads(_cfg_p.read_text(encoding="utf-8-sig")).get("allow_gemini_fallback_for_workers",False)) if _cfg_p.is_file() else False
                if _allow_fb and has_api_key():
                    try:
                        fallback=generate_solidcraft_script(ticket,cookbook,example,feedback,previous)
                    except Exception as _fb_exc:
                        fallback={"ok":False,"error":type(_fb_exc).__name__+": "+str(_fb_exc)}
                else:
                    fallback={"ok":False,"error":"disabled_for_worker" if not _allow_fb else "no Gemini API key"}
                if fallback.get("ok"):
                    model.write_text(json.dumps(fallback["model_json"],ensure_ascii=False,indent=2),encoding="utf-8")
                else:
                    _retry(ticket,task_id,feedback+" | fallback: "+str(fallback.get("error","unavailable")),attempt); continue
        try:
            data=json.loads(model.read_text(encoding="utf-8-sig"))
            if not isinstance(data.get("commands"),list) or not data["commands"]: raise ValueError("model.json commands must be nonempty array")
        except (OSError,json.JSONDecodeError,ValueError,AttributeError) as exc: _retry(ticket,task_id,"Invalid model.json: "+str(exc),attempt); continue
        sc=design/"model.sc"; step=design/"model.step"; stl=design/"model.stl"; svg=design/"model.svg"; iso=design/"png_iso.png"; top=design/"png_top.png"
        if model.is_file() and model.read_bytes().startswith(b"\xef\xbb\xbf"): model.write_bytes(model.read_bytes()[3:])
        built=run_script(model,sc,[step,stl],timeout=300)
        if built.returncode not in (0,-1073741819,3221225477,0xC0000005): _retry(ticket,task_id,"SolidCraft run failed stdout="+built.stdout[-1500:]+" stderr="+built.stderr[-1500:],attempt); continue
        if sc.is_file(): snapshot(sc,iso,"iso",timeout=120); snapshot(sc,top,"top",timeout=120)
        specs=ticket.get("specs",{}); required=[sc,step,stl,iso,top]
        for ext in specs.get("required_exports",[]):
            if ext==".svg": required.append(svg)
            elif ext==".dxf": required.append(design/"model.dxf")
            elif ext==".pdf": required.append(design/"model.pdf")
        report=verify(sc,specs,required)
        if not report["pass"]: _retry(ticket,task_id,"L1 FAIL: "+"; ".join(report["errors"])+" "+report["fix_instructions"],attempt); continue
        if has_api_key():
            try:
                reviewed=review_cad_images(ticket,report, data,[iso,top])
            except Exception as _l2_exc:
                reviewed={"ok":False,"error":type(_l2_exc).__name__+": "+str(_l2_exc)}
            if not reviewed.get("ok"): l2="gemini_error"; review=None
            else:
                review=reviewed["review"]; l2="gemini_"+review["status"].lower()
                if review["status"]=="REVISE": _retry(ticket,task_id,review["fix_instructions"] or "; ".join(review["defects"]),attempt); continue
                if review["status"]=="ESCALATE": _escalate(ticket,task_id,review["summary_vi"],attempt); return
        else: l2="skipped_no_gemini_key"; review=None
        final=_finish(ticket,design,report,review,l2); _write_state(task_id,**final); path.unlink(missing_ok=True); return
    _escalate(ticket,task_id,ticket.get("previous_feedback","max retries reached"),3)
def _retry(ticket,task_id,feedback,attempt):
    if attempt>=3: _escalate(ticket,task_id,feedback,attempt); return
    ticket["attempt"]=attempt+1; ticket["previous_feedback"]=feedback; _write_state(task_id,status="running",attempt=attempt+1,worker=ticket.get("owner"),previous_feedback=feedback)
def _escalate(ticket,task_id,reason,attempt):
    dest=ROOT/"tasks"/"escalated"/task_id; dest.mkdir(parents=True,exist_ok=True)
    (dest/"BAO_CAO.md").write_text(f"# Cần quyết định: {ticket['title']}\n\nLý do: {reason}\nLượt cuối: {attempt}\n",encoding="utf-8")
    notify("SolidCraft: cần hỗ trợ",task_id,"ESCALATE"); _write_state(task_id,status="escalated",attempt=attempt,reason=reason,artifacts=[str(dest/"BAO_CAO.md")])
def main():
    if len(sys.argv)!=2: raise SystemExit("usage: python -m office.mcp_job_runner TASK_ID")
    try: run(sys.argv[1])
    except Exception as exc:
        detail="".join(traceback.format_exception_only(type(exc),exc)).strip(); _write_state(sys.argv[1],status="failed",error=detail)
        with (ROOT/"logs"/(sys.argv[1]+".log")).open("a",encoding="utf-8") as f: f.write(traceback.format_exc())
if __name__=="__main__": main()
