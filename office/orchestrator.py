import argparse,json,shutil,time,threading
from pathlib import Path
from .cad_verify import verify
from .schemas import read_json,validate_ticket,validate_review
from .notifier import notify
from .cad_bridge import ROOT,config
from .worker_adapters import dispatch,run_boss

LOCK=threading.Lock()
def log(event,**fields):
    p=ROOT/"logs"/"office.jsonl"; p.parent.mkdir(parents=True,exist_ok=True)
    with LOCK,p.open("a",encoding="utf-8") as f: f.write(json.dumps({"time":time.time(),"event":event,**fields},ensure_ascii=False)+"\n")
def assign(path):
    ticket=validate_ticket(read_json(path)); task=ticket["task_id"]
    design=Path(ticket["design_dir"]); design.mkdir(parents=True,exist_ok=True)
    target=ROOT/"tasks"/"assigned"/ticket["owner"]/(task+".json"); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    path.unlink(missing_ok=True)
    prompt="SolidCraft task ticket at "+str(target)+". Read AGENTS.md. Work only in "+str(design)+". Create the requested CAD files and submit a manifest using submit-task.ps1.\n"+json.dumps(ticket,ensure_ascii=False)
    result=dispatch(ticket,prompt); log("assigned",task=task,worker=ticket["owner"],mode=result["mode"]); return result
def finalize(ticket,manifest,report,review,attempt):
    task=ticket["task_id"]; dest=ROOT/"tasks"/"done"/task; dest.mkdir(parents=True,exist_ok=True)
    files=[Path(manifest["sc_file"]),*map(Path,manifest.get("exports",[]))]
    for f in files:
        if f.is_file(): shutil.copy2(f,dest/f.name)
    body=report.get("metrics",{})
    text=(f"# {ticket['title']}\n\n- Trạng thái: PASS\n- Lượt sửa: {attempt}\n- Số body: {body.get('body_count','N/A')}\n- Thể tích: {body.get('volume_mm3','N/A')} mm³\n- Bbox: {body.get('bbox','N/A')}\n\n## Tệp bàn giao\n"+"\n".join("- `"+f.name+"`" for f in files if (dest/f.name).exists())+"\n\n## Boss review\n"+review["summary_vi"]+"\n")
    (dest/"BAO_CAO.md").write_text(text,encoding="utf-8"); notify("SolidCraft: hoàn tất",task,"PASS"); log("done",task=task)
def revise_or_escalate(ticket,manifest,report,review,attempt):
    task=ticket["task_id"]; rdir=ROOT/"tasks"/"reviews"; rdir.mkdir(exist_ok=True)
    (rdir/f"{task}_attempt{attempt}.json").write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding="utf-8")
    if attempt>=3 or review["status"]=="ESCALATE":
        dest=ROOT/"tasks"/"escalated"/task; dest.mkdir(parents=True,exist_ok=True)
        (dest/"BAO_CAO.md").write_text(f"# Cần quyết định: {ticket['title']}\n\n{review['summary_vi']}\n\n"+"\n".join("- "+x for x in (review["defects"] or report["issues"]))+"\n",encoding="utf-8")
        notify("SolidCraft: cần xử lý",task,"ESCALATE"); log("escalated",task=task); return "escalated"
    ticket["attempt"]=attempt+1; ticket["previous_feedback"]=review["fix_instructions"] or report["fix_instructions"]
    out=ROOT/"tasks"/"assigned"/ticket["owner"]/(task+".json"); out.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
    Path(manifest["submission_path"]).unlink(missing_ok=True)
    prompt="Revision required. Correct the CAD task using previous_feedback, regenerate required exports, and resubmit a manifest.\n"+json.dumps(ticket,ensure_ascii=False)
    dispatch(ticket,prompt)
    log("revise",task=task,attempt=ticket["attempt"]); return "revise"
def review_submission(ticket,submission_path):
    manifest=read_json(submission_path); design=Path(manifest["sc_file"]); exports=manifest.get("exports",[])
    # Enforce required extension list from ticket; submission cannot silently omit a required export.
    files=list(exports); existing={Path(x).suffix.lower() for x in files}
    for ext in ticket["specs"].get("required_exports",[]):
        if ext not in existing: files.append(str(design.with_suffix(ext)))
    report=verify(design,ticket["specs"],files); attempt=int(ticket.get("attempt",1))
    if not report["pass"]:
        review={"status":"REVISE","defects":report["issues"],"fix_instructions":report["fix_instructions"],"summary_vi":"Lớp 1 chưa đạt; cần sửa lỗi kỹ thuật."}
    else:
        review=run_boss(ticket,report,manifest.get("script_file",design),[x for x in files if str(x).lower().endswith(".png")])
        if review.get("status")=="WAIT_BOSS":
            q=Path(review["path"]); item=read_json(q); item["manifest"]={**manifest,"submission_path":str(submission_path)}; q.write_text(json.dumps(item,ensure_ascii=False,indent=2),encoding="utf-8"); return "waiting Boss review queue"
        validate_review(review)
    if review["status"]=="PASS": finalize(ticket,manifest,report,review,attempt); return "done"
    return revise_or_escalate(ticket,{**manifest,"submission_path":str(submission_path)},report,review,attempt)
def process_once():
    statuses=[]
    for p in list((ROOT/"tasks"/"backlog").glob("*.json")):
        try: statuses.append((p.name,assign(p)))
        except Exception as e: log("assign_error",path=str(p),error=str(e)); statuses.append((p.name,"ERROR "+str(e)))
    for workerdir in (ROOT/"tasks"/"submissions").iterdir():
        if not workerdir.is_dir(): continue
        for p in list(workerdir.glob("*.json")):
            try:
                ticket_path=ROOT/"tasks"/"assigned"/workerdir.name/(p.stem+".json")
                if ticket_path.exists(): statuses.append((p.name,review_submission(validate_ticket(read_json(ticket_path)),p)))
            except Exception as e: log("review_error",path=str(p),error=str(e)); statuses.append((p.name,"ERROR "+str(e)))
    pending=ROOT/"tasks"/"reviews"/"pending_boss"
    if pending.exists():
        for p in pending.glob("*.json"):
            response=p.with_name(p.stem+".review.json")
            if not response.exists(): continue
            try:
                item=read_json(p); review=validate_review(read_json(response)); ticket=item["ticket"]; report=item["verify_report"]; manifest=item["manifest"]
                if review["status"]=="PASS": finalize(ticket,manifest,report,review,int(ticket.get("attempt",1))); status="done"
                else: status=revise_or_escalate(ticket,manifest,report,review,int(ticket.get("attempt",1)))
                p.unlink(missing_ok=True); response.unlink(missing_ok=True); statuses.append((p.stem,"Boss "+status))
            except Exception as e: log("boss_review_error",path=str(response),error=str(e)); statuses.append((response.name,"ERROR "+str(e)))
    return statuses
def main():
    ap=argparse.ArgumentParser(); mode=ap.add_mutually_exclusive_group(); mode.add_argument("--once",action="store_true",help="process all current backlog/submissions once and exit"); mode.add_argument("--watch",action="store_true",help="poll the office continuously"); a=ap.parse_args(); interval=config().get("poll_seconds",2)
    while True:
        for row in process_once(): print(*row,flush=True)
        if a.once: break
        time.sleep(interval)
def _auto_assign(path):
    from .worker_adapters import plan_job,dispatch,config as worker_config,run_boss
    from .cad_bridge import run_script,snapshot
    ticket=validate_ticket(read_json(path)); task=ticket["task_id"]
    if ticket.get("plan_pending"):
        plan=plan_job(ticket["original_user_request"],ticket.get("preferred_owner","auto"),ticket.get("requested_mode","auto"),task)
        if not isinstance(plan,dict) or not all(k in plan for k in ("title","owner","mode","specs","acceptance_criteria")):
            q=ROOT/"tasks"/"reviews"/"pending_boss"; q.mkdir(parents=True,exist_ok=True); (q/(task+".plan.json")).write_text(json.dumps({"ticket":ticket,"error":"Claude planning did not return the strict plan JSON"},ensure_ascii=False,indent=2),encoding="utf-8"); return "waiting Boss plan"
        cfg=worker_config(); available=[w for w in ("codex","copilot","antigravity") if cfg.get("workers",{}).get(w,{}).get("mode")=="auto_cli" and cfg.get("workers",{}).get(w,{}).get("help_verified")]
        preferred=ticket.get("preferred_owner","auto")
        owner=preferred if preferred!="auto" else plan["owner"]
        if preferred=="auto" and cfg.get("auto_office_only",True) and owner not in available:
            owner=next((w for w in ("codex","copilot") if w in available),None)
        if preferred=="auto" and not owner:
            q=ROOT/"tasks"/"reviews"/"pending_boss"; q.mkdir(parents=True,exist_ok=True); (q/(task+".plan.json")).write_text(json.dumps({"ticket":ticket,"plan":plan,"error":"No help-verified auto_cli worker is available; auto_office_only prevents IDE queue stalls"},ensure_ascii=False,indent=2),encoding="utf-8"); return "no auto_cli worker available"
        merged_specs={**plan["specs"],**ticket.get("specs",{})}
        ticket.update({"title":plan["title"],"owner":owner,"mode":ticket.get("requested_mode") if ticket.get("requested_mode")!="auto" else plan["mode"],"specs":merged_specs,"acceptance_criteria":plan["acceptance_criteria"],"plan_pending":False})
        validate_ticket(ticket)
    design=Path(ticket["design_dir"]); design.mkdir(parents=True,exist_ok=True)
    assigned=ROOT/"tasks"/"assigned"/ticket["owner"]/(task+".json"); assigned.parent.mkdir(parents=True,exist_ok=True)
    feedback=str(ticket.get("previous_feedback","")); cfg=worker_config(); max_tries=3
    for attempt in range(int(ticket.get("attempt",1)),max_tries+1):
        ticket["attempt"]=attempt; ticket["previous_feedback"]=feedback; assigned.write_text(json.dumps(ticket,ensure_ascii=False,indent=2),encoding="utf-8")
        prompt=("Implement this assigned SolidCraft job. Save a valid CLI command JSON as model.json in design_dir. Request: "+ticket["original_user_request"]+"\nTicket: "+json.dumps(ticket,ensure_ascii=False)+"\nprevious_feedback: "+feedback)
        worker=dispatch(ticket,prompt)
        if worker.get("mode")!="auto_cli": return "waiting IDE worker"
        model=design/"model.json"
        if worker.get("exit_code")!=0 or not worker.get("model_valid"):
            feedback="Worker model generation failed. exit="+str(worker.get("exit_code"))+" error="+str(worker.get("error",""))+" stdout="+str(worker.get("stdout",""))+" stderr="+str(worker.get("stderr",""))
            log("worker_model_fail",task=task,attempt=attempt,feedback=feedback[-2500:]); continue
        sc=design/"model.sc"; step=design/"model.step"; stl=design/"model.stl"; svg=design/"model.svg"; iso=design/"png_iso.png"; top=design/"png_top.png"
        build=run_script(model,sc,[step,stl],timeout=180)
        if build.returncode not in (0,-1073741819,3221225477,0xC0000005):
            feedback="SolidCraft build failed. stdout="+build.stdout[-2000:]+" stderr="+build.stderr[-2000:]
            log("cad_build_fail",task=task,attempt=attempt,feedback=feedback); continue
        if sc.exists():
            sr1=snapshot(sc,iso,"iso",timeout=120); sr2=snapshot(sc,top,"top",timeout=120)
            feedback_render="" if sr1.returncode==0 and sr2.returncode==0 else f"snapshot iso/top exit={sr1.returncode}/{sr2.returncode} stderr={sr1.stderr[-500:]} {sr2.stderr[-500:]}"
        else: feedback_render="SolidCraft did not save model.sc"
        required=[sc,step,stl,svg,iso,top]
        report=verify(sc,ticket["specs"],required)
        if not report["pass"]:
            feedback="Layer 1 FAIL: "+"; ".join(report["errors"])+". "+report["fix_instructions"]+" "+feedback_render
            log("l1_fail",task=task,attempt=attempt,feedback=feedback); continue
        import os
        os.environ["OFFICE_REAL_BOSS"]="1"
        review=run_boss(ticket,report,model,[iso,top])
        if review.get("status")=="WAIT_BOSS": return "waiting Boss review queue"
        if review["status"]=="PASS":
            submission=ROOT/"tasks"/"submissions"/ticket["owner"]/(task+".json"); submission.parent.mkdir(parents=True,exist_ok=True)
            manifest={"sc_file":str(sc),"script_file":str(model),"exports":[str(x) for x in required]}; submission.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
            finalize(ticket,manifest,report,review,attempt); path.unlink(missing_ok=True); return "done"
        if review["status"]=="ESCALATE":
            revise_or_escalate(ticket,{"sc_file":str(sc),"exports":list(map(str,required)),"submission_path":str(ROOT/"tasks"/"submissions"/ticket["owner"]/(task+".json"))},report,review,3); path.unlink(missing_ok=True); return "escalated"
        feedback=review["fix_instructions"] or "; ".join(review["defects"]); log("boss_revise",task=task,attempt=attempt,feedback=feedback)
    review={"status":"ESCALATE","defects":[feedback],"fix_instructions":"","summary_vi":"Không đạt sau 3 lượt: "+feedback}
    revise_or_escalate(ticket,{"sc_file":str(design/"model.sc"),"exports":[],"submission_path":str(ROOT/"tasks"/"submissions"/ticket["owner"]/(task+".json"))},{"issues":[feedback],"fix_instructions":feedback,"metrics":{}},review,3)
    path.unlink(missing_ok=True); return "escalated"

def assign(path): return _auto_assign(path)

if __name__=="__main__": main()
