import json

REVIEW_KEYS = {"status", "defects", "fix_instructions", "summary_vi"}
TASK_MODES = {"2d", "3d", "sheet_metal", "assembly"}
WORKERS = {"codex", "antigravity", "copilot"}

def validate_ticket(obj):
    required = {"task_id", "title", "owner", "mode", "original_user_request", "specs", "acceptance_criteria", "design_dir", "max_retries", "attempt"}
    missing = required - set(obj)
    if missing: raise ValueError("ticket missing: " + ", ".join(sorted(missing)))
    if obj["owner"] not in {"codex", "antigravity", "copilot"}: raise ValueError("invalid owner")
    if obj["mode"] not in {"2d", "3d", "sheet_metal", "assembly"}: raise ValueError("invalid mode")
    if not isinstance(obj["specs"], dict): raise ValueError("specs must be object")
    specs=obj["specs"]
    if "target_bbox_mm" in specs:
        b=specs["target_bbox_mm"]
        if not isinstance(b,dict) or any(k not in b for k in ("min","max")) or len(b["min"])!=3 or len(b["max"])!=3: raise ValueError("target_bbox_mm must contain 3D min/max")
    if specs.get("expected_volume_mm3") is not None and float(specs["expected_volume_mm3"])<=0: raise ValueError("expected_volume_mm3 must be positive")
    if int(obj["max_retries"]) != 3: raise ValueError("max_retries is fixed at 3")
    if not isinstance(obj["acceptance_criteria"],list): raise ValueError("acceptance_criteria must be an array")
    if not 1 <= int(obj["attempt"]) <= 3: raise ValueError("attempt must be 1..3")
    return obj

def validate_review(obj):
    if set(obj) != REVIEW_KEYS: raise ValueError("review keys must be exactly " + ", ".join(sorted(REVIEW_KEYS)))
    if obj["status"] not in {"PASS", "REVISE", "ESCALATE"}: raise ValueError("invalid status")
    if not isinstance(obj["defects"], list) or not all(isinstance(x, str) for x in obj["defects"]): raise ValueError("defects must be strings")
    if not isinstance(obj["fix_instructions"], str) or not isinstance(obj["summary_vi"], str): raise ValueError("review text fields must be strings")
    return obj

def validate_verify(obj):
    required={"pass","issues","metrics","fix_instructions"}
    if set(obj)!=required: raise ValueError("verify report requires pass, issues, metrics, fix_instructions")
    if not isinstance(obj["pass"],bool) or not isinstance(obj["issues"],list) or not isinstance(obj["metrics"],dict) or not isinstance(obj["fix_instructions"],str): raise ValueError("invalid verify report field type")
    return obj

def read_json(path):
    with open(path, encoding="utf-8") as f: return json.load(f)

# Strict, shared ticket/L1/Boss contracts. Kept last so every importer uses this version.
def validate_ticket(obj):
    required={"task_id","title","owner","mode","original_user_request","specs","acceptance_criteria","design_dir","max_retries","attempt"}
    if not isinstance(obj,dict): raise ValueError("ticket must be a JSON object")
    missing=required-set(obj)
    if missing: raise ValueError("ticket missing: "+", ".join(sorted(missing)))
    if obj["owner"] not in WORKERS or obj["mode"] not in TASK_MODES: raise ValueError("invalid owner or mode")
    s=obj["specs"]
    if not isinstance(s,dict): raise ValueError("specs must be an object")
    if "target_bbox_mm" in s:
        b=s["target_bbox_mm"]
        if isinstance(b,(list,tuple)):
            if len(b)!=3: raise ValueError("target_bbox_mm vector must have 3 extents")
            try: vals=[float(x) for x in b]
            except (TypeError,ValueError): raise ValueError("target_bbox_mm vector must contain numbers")
            if any(x<=0 for x in vals): raise ValueError("target_bbox_mm extents must be positive")
        elif isinstance(b,dict):
            if all(k in b for k in ("x","y","z")):
                try:
                    if any(float(b[k])<=0 for k in ("x","y","z")): raise ValueError("target_bbox_mm extents must be positive")
                except (TypeError,ValueError): raise ValueError("target_bbox_mm x/y/z must be positive numbers")
            elif any(k not in b for k in ("min","max")) or any(len(b[k])!=3 for k in ("min","max")): raise ValueError("target_bbox_mm object needs 3D min/max or x/y/z extents")
        else: raise ValueError("target_bbox_mm must be a 3-number vector or min/max object")
    for keys,label in (("expected_volume_mm3","expected_volume_mm3"),("expected_body_count","expected_body_count")):
        if label in s:
            try: x=float(s[label])
            except (TypeError,ValueError): raise ValueError(label+" must be numeric")
            if x<=0 or (label=="expected_body_count" and not x.is_integer()): raise ValueError(label+" must be positive"+(" integer" if label=="expected_body_count" else ""))
    for aliases in (("bbox_tolerance_mm","tolerance_mm"),("volume_tolerance_pct","tolerance_pct")):
        vals=[s[k] for k in aliases if k in s]
        for v in vals:
            try: x=float(v)
            except (TypeError,ValueError): raise ValueError(aliases[0]+" must be numeric")
            if x<0: raise ValueError(aliases[0]+" cannot be negative")
    if not isinstance(obj["acceptance_criteria"],list): raise ValueError("acceptance_criteria must be an array")
    if obj["max_retries"]!=3: raise ValueError("max_retries must equal 3")
    if int(obj["attempt"]) not in (1,2,3): raise ValueError("attempt must be 1..3")
    return obj

def validate_verify(obj):
    if not isinstance(obj,dict): raise ValueError("L1 report must be an object")
    if obj.get("status") not in {"PASS","FAIL"}: raise ValueError("L1 status must be PASS or FAIL")
    if not isinstance(obj.get("errors"),list) or not isinstance(obj.get("warnings"),list): raise ValueError("L1 errors/warnings must be arrays")
    if not isinstance(obj.get("eval"),dict): raise ValueError("L1 eval must be object")
    if obj["status"]=="FAIL" and not obj["errors"]: raise ValueError("L1 FAIL must include errors")
    return obj

def validate_review(obj):
    if not isinstance(obj,dict) or set(obj)!=REVIEW_KEYS: raise ValueError("Boss review requires exactly status, defects, fix_instructions, summary_vi")
    if obj["status"] not in {"PASS","REVISE","ESCALATE"}: raise ValueError("invalid Boss review status")
    if not isinstance(obj["defects"],list) or not all(isinstance(x,str) for x in obj["defects"]): raise ValueError("defects must be an array of strings")
    if not isinstance(obj["fix_instructions"],str) or not isinstance(obj["summary_vi"],str): raise ValueError("Boss review text fields must be strings")
    return obj
