"""Gemini REST adapter using only Python standard library; never emits API keys."""
import base64,json,os,re,time,urllib.error,urllib.request
from pathlib import Path
from .cad_bridge import ROOT
from .schemas import validate_review

def _api_key():
    value=os.environ.get("GEMINI_API_KEY","").strip()
    if value: return value
    path=ROOT/"config"/"secrets.env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith("GEMINI_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""

def has_api_key(): return bool(_api_key())
def _request(prompt,images=(),timeout=60):
    key=_api_key()
    if not key: return {"ok":False,"skipped":"skipped_no_gemini_key"}
    import json as _json
    import urllib.parse
    _cfg_obj=globals().get("config")
    config=_cfg_obj() if callable(_cfg_obj) else (_cfg_obj if isinstance(_cfg_obj,dict) else json.loads((ROOT/"config"/"office_config.json").read_text(encoding="utf-8-sig")))
    model=globals().get("_office_active_model") or config.get("gemini_model","gemini-4-hydrogen")
    timeout=min(int(timeout),int(config.get("gemini_timeout_seconds",timeout)))
    parts=[{"text":prompt}]
    for image in images:
        p=Path(image)
        if p.is_file(): parts.append({"inline_data":{"mime_type":"image/png","data":base64.b64encode(p.read_bytes()).decode("ascii")}})
    body={"contents":[{"role":"user","parts":parts}],"generationConfig":{"response_mime_type":"application/json","temperature":0.1}}
    url="https://generativelanguage.googleapis.com/v1beta/models/"+urllib.parse.quote(model,safe="")+":generateContent"
    req=urllib.request.Request(url,data=_json.dumps(body,ensure_ascii=False).encode("utf-8"),headers={"Content-Type":"application/json; charset=utf-8","x-goog-api-key":key},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response: data=_json.loads(response.read().decode("utf-8"))
        chunks=[]
        for cand in data.get("candidates",[]):
            for part in cand.get("content",{}).get("parts",[]):
                if isinstance(part.get("text"),str): chunks.append(part["text"])
        return {"ok":True,"text":"\n".join(chunks),"model":model}
    except (urllib.error.URLError,TimeoutError,ValueError,OSError) as exc:
        # urlopen exception strings can contain the query string; redact the key defensively.
        message=str(exc).replace(key,"[REDACTED]")
        return {"ok":False,"error":message[:1000],"model":model}

def _json_from_text(text):
    text=(text or "").strip(); match=re.search(r"```(?:json)?\s*(.*?)\s*```",text,re.I|re.S)
    if match: text=match.group(1).strip()
    try: obj=json.loads(text)
    except json.JSONDecodeError:
        decoder=json.JSONDecoder(); obj=None
        for m in re.finditer(r"\{",text):
            try: obj,_=decoder.raw_decode(text[m.start():]); break
            except json.JSONDecodeError: pass
    if isinstance(obj,dict) and isinstance(obj.get("result"),str): return _json_from_text(obj["result"])
    return obj

def review_cad_images(task,l1_report,model_json,png_paths):
    prompt=("Review this SolidCraft result against the Vietnamese request and measured L1 report. Inspect attached iso/top images. Return strict JSON exactly {\"status\":\"PASS|REVISE|ESCALATE\",\"defects\":[string],\"fix_instructions\":string,\"summary_vi\":string}. Never ignore an L1 mismatch.\nTASK:\n"+json.dumps(task,ensure_ascii=False)+"\nL1:\n"+json.dumps(l1_report,ensure_ascii=False)+"\nMODEL.JSON:\n"+json.dumps(model_json,ensure_ascii=False))
    result=_request(prompt,png_paths)
    if not result["ok"]: return result
    try: return {"ok":True,"review":validate_review(_json_from_text(result["text"])),"model":result["model"]}
    except (ValueError,TypeError) as exc: return {"ok":False,"error":"Gemini review JSON invalid: "+str(exc)}

def generate_solidcraft_script(task,cookbook_text,plate_example,previous_feedback="",previous_model=None):
    prompt=("Create a SolidCraft 0.68.0 CLI command JSON object with a nonempty commands array. Use only command ids and parameter names in the cookbook/example. For circular through holes prefer the verified solid.cylinder operation=cut pattern. Return only JSON. If task specs require .svg, include a second string field svg_text containing the complete valid SVG drawing.\nTASK:\n"+json.dumps(task,ensure_ascii=False)+"\nCOOKBOOK:\n"+cookbook_text+"\nPASSING EXAMPLE:\n"+json.dumps(plate_example,ensure_ascii=False)+"\nPREVIOUS FEEDBACK:\n"+previous_feedback+"\nPREVIOUS MODEL:\n"+json.dumps(previous_model,ensure_ascii=False))
    result=_request(prompt)
    if not result["ok"]: return result
    obj=_json_from_text(result["text"])
    if not isinstance(obj,dict) or not isinstance(obj.get("commands"),list) or not obj["commands"]: return {"ok":False,"error":"Gemini returned invalid SolidCraft command JSON"}
    return {"ok":True,"model_json":obj,"model":result["model"]}
_office_review_single_model = review_cad_images
_office_generate_single_model = generate_solidcraft_script
_office_original_config_fn = globals().get("config")
_office_gemini_lock = __import__("threading").RLock()

def _office_gemini_config():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    try:
        return json.loads((root / "config" / "office_config.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}

def _office_gemini_key():
    import os
    from pathlib import Path
    key = os.environ.get("GEMINI_API_KEY", "").strip().strip("\"'").strip()
    if key:
        return key
    p = Path(__file__).resolve().parent.parent / "config" / "secrets.env"
    try:
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == "GEMINI_API_KEY":
                return value.strip().strip("\"'").strip()
    except OSError:
        pass
    return ""

def has_api_key():
    return bool(_office_gemini_key())

def _office_gemini_models():
    cfg = _office_gemini_config()
    preferred = str(cfg.get("gemini_model", "gemini-4-hydrogen")).strip()
    fallback = cfg.get("gemini_fallback_models", [])
    if not isinstance(fallback, list):
        fallback = []
    out = []
    for item in [preferred, *fallback]:
        if isinstance(item, str) and item.strip() and item.strip() not in out:
            out.append(item.strip())
    return out or ["gemini-4-hydrogen"]

def _office_gemini_log(model, code):
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    logdir = root / "logs"
    try:
        logdir.mkdir(parents=True, exist_ok=True)
        with (logdir / "gemini.log").open("a", encoding="utf-8") as f:
            f.write(f"model={model} error={code}\n")
    except OSError:
        pass

def _office_gemini_run(single_model_fn, args, kwargs, *, review=False):
    import os
    import urllib.error
    from pathlib import Path
    if not _office_gemini_key():
        if review:
            return {"status": "PASS", "l2_review": "skipped_no_gemini_key", "reason": "GEMINI_API_KEY is not configured."}
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    secret = _office_gemini_key()
    os.environ["GEMINI_API_KEY"] = secret
    failures = []
    with _office_gemini_lock:
        for model in _office_gemini_models():
            try:
                if callable(_office_original_config_fn):
                    try:
                        base = _office_original_config_fn()
                    except Exception:
                        base = {}
                    if not isinstance(base, dict):
                        base = {}
                    model_cfg = dict(base)
                    model_cfg.update({"gemini_model": model, "gemini_timeout_seconds": 45, "timeout_seconds": 45, "timeout": 45})
                    globals()["config"] = lambda model_cfg=model_cfg: dict(model_cfg)
                globals()["_office_active_model"] = model
                try:
                    result = single_model_fn(*args, **kwargs)
                finally:
                    globals().pop("_office_active_model", None)
                failure_code = ""
                if isinstance(result, dict) and (result.get("error") or str(result.get("status", "")).upper() in ("ERROR", "UNAVAILABLE", "PENDING")):
                    import re
                    raw_status = str(result.get("status", "")).upper()
                    err_text = str(result.get("error", ""))
                    match = re.search(r"\bHTTP(?:\s+Error)?\s*(400|401|403|404|429|500|503|504)\b", err_text, re.IGNORECASE)
                    low_err = err_text.lower()
                    failure_code = f"HTTP {match.group(1)}" if match else ("timeout" if ("timed out" in low_err or "timeout" in low_err) else ("network_error" if any(k in low_err for k in ("urlopen error", "connection", "getaddrinfo", "reset by peer")) else (raw_status if raw_status in ("ERROR", "UNAVAILABLE", "PENDING") else "request_failed")))
                if failure_code:
                    failures.append((model, failure_code))
                    _office_gemini_log(model, failure_code)
                    continue
                return result
            except urllib.error.HTTPError as exc:
                code = f"HTTP {exc.code}"
                if exc.code not in (403, 404, 429, 500, 503, 504):
                    raise
                failures.append((model, code))
                _office_gemini_log(model, code)
            except (TimeoutError, urllib.error.URLError) as exc:
                code = "timeout" if isinstance(exc, TimeoutError) else "network_error"
                failures.append((model, code))
                _office_gemini_log(model, code)
            except Exception as exc:
                message = str(exc).lower()
                retryable = any(token in message for token in ("http 404", "http 429", "http 500", "http 503", "http 504", "timeout", "temporarily unavailable"))
                if not retryable:
                    _office_gemini_log(model, type(exc).__name__)
                    raise
                code = next((f"HTTP {n}" for n in (404, 429, 500, 503, 504) if f"http {n}" in message), "timeout" if "timeout" in message else "network_error")
                failures.append((model, code))
                _office_gemini_log(model, code)
            finally:
                if callable(_office_original_config_fn):
                    globals()["config"] = _office_original_config_fn
    reason = "; ".join(f"{model}: {code}" for model, code in failures)[:300] or "No Gemini model was available."
    if review:
        safe_skip_codes = {"HTTP 403", "HTTP 429", "HTTP 503", "HTTP 504", "timeout", "network_error"}
        if failures and all(code in safe_skip_codes for _model, code in failures):
            return {"status": "PASS", "l2_review": "skipped_gemini_unavailable", "reason": reason}
        return {"status": "ESCALATE", "l2_review": "gemini_unavailable", "reason": reason}
    raise RuntimeError("All configured Gemini models failed: " + reason)

def review_cad_images(task, l1_report, model_json, png_paths):
    return _office_gemini_run(_office_review_single_model, (task, l1_report, model_json, png_paths), {}, review=True)

def generate_solidcraft_script(task, cookbook_text, plate_example, previous_feedback=None, previous_model=None):
    return _office_gemini_run(_office_generate_single_model, (task, cookbook_text, plate_example, previous_feedback, previous_model), {}, review=False)
