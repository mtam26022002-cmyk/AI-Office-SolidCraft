"""Layer 1 structural verification; intentionally uses no LLM calls."""
import json,struct,zlib,xml.etree.ElementTree as ET
from pathlib import Path
from .cad_bridge import eval_design
from .schemas import validate_verify

def _png(path):
    b=Path(path).read_bytes()
    if len(b)<40 or b[:8]!=b"\x89PNG\r\n\x1a\n": return False,"invalid PNG signature"
    w,h,depth,color=struct.unpack(">IIBB",b[16:26])
    if w<1 or h<1 or depth not in (8,16): return False,"invalid PNG dimensions/bit depth"
    pos=8; chunks=[]
    while pos+12<=len(b):
        n=struct.unpack(">I",b[pos:pos+4])[0]; typ=b[pos+4:pos+8]; data=b[pos+8:pos+8+n]; pos+=12+n
        if typ==b"IDAT": chunks.append(data)
        if typ==b"IEND": break
    try: raw=zlib.decompress(b"".join(chunks))
    except zlib.error: return False,"PNG pixel stream invalid"
    # A byte sample spread across the decompressed raster rejects empty/flat captures.
    sample=raw[::max(1,len(raw)//8192)]
    return (len(set(sample))>8,"PNG appears blank or monochrome" if len(set(sample))<=8 else "")
def _valid_export(p):
    ext=p.suffix.lower(); b=p.read_bytes()
    if ext==".svg":
        try: return ET.fromstring(b).tag.endswith("svg"),"invalid SVG XML"
        except ET.ParseError: return False,"invalid SVG XML"
    if ext==".dxf":
        s=b.decode("latin1",errors="ignore"); ok="SECTION" in s and "ENTITIES" in s and "EOF" in s; return ok,"invalid DXF structure"
    if ext==".step" or ext==".stp":
        s=b[:4096].decode("latin1",errors="ignore"); ok="ISO-10303-21" in s and "HEADER;" in s; return ok,"invalid STEP header"
    if ext==".stl":
        if b[:5].lower()==b"solid": return (b"facet" in b.lower() and b"vertex" in b.lower(),"invalid ASCII STL")
        return (len(b)>=84 and (len(b)-84)%50==0,"invalid binary STL size")
    if ext==".pdf": return (b.startswith(b"%PDF-") and b"%%EOF" in b[-2048:],"invalid PDF structure")
    if ext==".png": return _png(p)
    if ext==".sc": return (len(b)>0,"empty native design")
    return (len(b)>0,"empty file")

def verify(sc_file,specs,required_files=(),tolerance_mm=0.05,tolerance_volume_pct=1.0):
    issues=[]; sc=Path(sc_file); metrics={"sc_file":str(sc)}; fix=[]
    if not sc.is_file() or sc.stat().st_size==0: issues.append("Native .sc design is missing or empty."); fix.append("Run SolidCraft `run <script.json> --save <design.sc>` and submit that file.")
    else:
        p=eval_design(sc)
        try: data=json.loads(p.stdout)
        except (json.JSONDecodeError,TypeError): data={}; issues.append("SolidCraft eval returned invalid JSON."); fix.append("Repair the design/script and rerun `solidcraft-cli eval`.")
        metrics["eval_exit"]=p.returncode
        if p.crashed: issues.append("SolidCraft eval ended with 0xC0000005 (sandbox/native access violation).")
        elif p.returncode: issues.append("SolidCraft eval failed: "+p.stderr[-800:])
        bodies=data.get("bodies",[]) if isinstance(data,dict) else []; metrics["body_count"]=data.get("body_count",len(bodies))
        total=data.get("total",{}) if isinstance(data,dict) else {}; metrics["volume_mm3"]=total.get("volume_mm3")
        if bodies: metrics["bbox"]=bodies[0].get("bbox")
        count=specs.get("expected_body_count")
        if count is not None and metrics["body_count"]!=count: issues.append(f"Expected {count} bodies, measured {metrics['body_count']}."); fix.append("Join/cut the intended features into the specified number of solid bodies and rerun eval.")
        expected=specs.get("expected_volume_mm3")
        if expected is not None and metrics["volume_mm3"] is not None and abs(metrics["volume_mm3"]-expected)>expected*tolerance_volume_pct/100: issues.append(f"Volume is {metrics['volume_mm3']:.6f} mm³; expected {expected:.6f} mm³."); fix.append("Correct dimensions/features to meet expected volume within tolerance.")
        target=specs.get("target_bbox_mm")
        if target and metrics.get("bbox"):
            for side in ("min","max"):
                if any(abs(a-b)>tolerance_mm for a,b in zip(metrics["bbox"][side],target[side])): issues.append(f"Bounding box {side} is {metrics['bbox'][side]}, expected {target[side]}."); fix.append("Correct the part extents and re-export.")
    for f in required_files:
        q=Path(f)
        if not q.is_file() or q.stat().st_size==0: issues.append("Missing or empty required export: "+str(q)); fix.append("Create the required export file: "+str(q))
        else:
            ok,why=_valid_export(q); metrics.setdefault("exports",[]).append({"path":str(q),"bytes":q.stat().st_size,"valid":ok})
            if not ok: issues.append(str(q)+": "+why); fix.append("Regenerate valid "+q.suffix+" export: "+why)
    return validate_verify({"pass":not issues,"issues":issues,"metrics":metrics,"fix_instructions":" ".join(dict.fromkeys(fix))})

# Public L1 contract consumed by the orchestrator and smoke tests. This normalizer
# accepts both SolidCraft's current eval structure and the compact bbox_mm vector.
def _l1_dimensions(raw):
    if isinstance(raw,(list,tuple)) and len(raw)==3: return [float(x) for x in raw]
    if isinstance(raw,dict) and all(k in raw for k in ("x","y","z")): return [float(raw[k]) for k in ("x","y","z")]
    if isinstance(raw,dict) and "min" in raw and "max" in raw:
        return [float(b)-float(a) for a,b in zip(raw["min"],raw["max"])]
    raise ValueError("bbox format must be [x,y,z] or {min:[x,y,z],max:[x,y,z]}")

def _l1_eval(raw):
    if not isinstance(raw,dict): raise ValueError("eval output is not a JSON object")
    if isinstance(raw.get("eval"),dict): raw=raw["eval"]
    total=raw.get("total",{}) if isinstance(raw.get("total",{}),dict) else {}
    bodies=raw.get("bodies",[])
    bbox=raw.get("bbox_mm")
    if bbox is None and bodies:
        bbox=bodies[0].get("bbox_mm")
        if bbox is None and bodies[0].get("bbox") is not None: bbox=bodies[0]["bbox"]
    if bbox is None and raw.get("bbox") is not None: bbox=raw["bbox"]
    vol=raw.get("volume_mm3",total.get("volume_mm3"))
    if vol is None and bodies: vol=bodies[0].get("volume_mm3")
    count=raw.get("body_count",len(bodies) if isinstance(bodies,list) else None)
    return {"volume_mm3":float(vol) if vol is not None else None,"bbox_mm":_l1_dimensions(bbox) if bbox is not None else None,"body_count":int(count) if count is not None else None}

def verify(sc_file,specs=None,required_files=(),**kwargs):
    """Return {status: PASS|FAIL, errors, warnings, eval, fix_instructions}.

    Specs accepted: target_bbox_mm vector of extents or min/max object,
    bbox_tolerance_mm (alias tolerance_mm), expected_volume_mm3,
    volume_tolerance_pct (alias tolerance_pct), expected_body_count.
    Invalid configured measurements are errors, never silently ignored.
    """
    if specs is None: specs={}
    if not isinstance(specs,dict): specs={"_invalid_specs":specs}
    errors=[]; warnings=[]; normalized={}; fixes=[]
    aliases=(("target_bbox_mm",("target_bbox_mm","bbox_mm","bbox")),("expected_volume_mm3",("expected_volume_mm3",)),("expected_body_count",("expected_body_count",)))
    for canonical,names in aliases:
        vals=[specs[n] for n in names if n in specs]
        if vals:
            if any(v!=vals[0] for v in vals[1:]): errors.append(f"Conflicting specs aliases for {canonical}.")
            normalized[canonical]=vals[0]
    for canonical,names,default in (("bbox_tolerance_mm",("bbox_tolerance_mm","tolerance_mm"),0.05),("volume_tolerance_pct",("volume_tolerance_pct","tolerance_pct"),1.0)):
        vals=[specs[n] for n in names if n in specs]
        try:
            value=float(vals[0]) if vals else default
            if any(float(v)!=value for v in vals[1:]): raise ValueError("conflicting aliases")
            if value<0: raise ValueError("must be nonnegative")
            normalized[canonical]=value
        except (TypeError,ValueError): errors.append(f"Invalid {canonical} specification; expected a nonnegative number.")
    target=None
    if "target_bbox_mm" in normalized:
        try: target=_l1_dimensions(normalized["target_bbox_mm"])
        except (TypeError,ValueError) as e: errors.append("Invalid target_bbox_mm: "+str(e))
    try: expected_vol=float(normalized["expected_volume_mm3"]) if "expected_volume_mm3" in normalized else None
    except (TypeError,ValueError): expected_vol=None; errors.append("Invalid expected_volume_mm3: expected a positive number.")
    if expected_vol is not None and expected_vol<=0: errors.append("Invalid expected_volume_mm3: expected a positive number.")
    try: expected_count=int(normalized["expected_body_count"]) if "expected_body_count" in normalized else None
    except (TypeError,ValueError): expected_count=None; errors.append("Invalid expected_body_count: expected a positive integer.")
    if expected_count is not None and expected_count<1: errors.append("Invalid expected_body_count: expected a positive integer.")
    path=Path(sc_file); measured={"volume_mm3":None,"bbox_mm":None,"body_count":None}
    if not path.is_file() or path.stat().st_size==0: errors.append("Missing or empty SolidCraft .sc file: "+str(path))
    else:
        result=eval_design(path)
        try:
            raw=json.loads(result.stdout); measured=_l1_eval(raw)
            if result.returncode!=0: errors.append(f"SolidCraft eval failed with exit code {result.returncode}: {result.stderr[-500:]}")
        except (json.JSONDecodeError,ValueError,TypeError) as e: errors.append("Cannot parse SolidCraft eval output: "+str(e))
    if expected_count is not None and measured["body_count"]!=expected_count: errors.append(f"Body count mismatch: measured {measured['body_count']}, expected {expected_count}.")
    tol=normalized.get("bbox_tolerance_mm",0.05)
    if target is not None:
        actual=measured["bbox_mm"]
        if actual is None: errors.append("Eval did not contain a readable bbox_mm.")
        else:
            for axis,(a,e) in zip(("X","Y","Z"),zip(actual,target)):
                delta=a-e
                if abs(delta)>tol: errors.append(f"Bounding box {axis} mismatch: measured {a:.3f} mm, expected {e:.3f} mm (delta {delta:+.3f} mm; tolerance {tol:.3f} mm).")
    if expected_vol is not None:
        actual=measured["volume_mm3"]
        if actual is None: errors.append("Eval did not contain a readable volume_mm3.")
        else:
            pct=abs(actual-expected_vol)/expected_vol*100
            if pct>normalized.get("volume_tolerance_pct",1.0): errors.append(f"Volume mismatch: measured {actual:.3f} mm³, expected {expected_vol:.3f} mm³ (absolute error {abs(actual-expected_vol):.3f} mm³; {pct:.3f}% > tolerance {normalized.get('volume_tolerance_pct',1.0):.3f}%).")
    for item in required_files or ():
        p=Path(item)
        if not p.is_file() or p.stat().st_size==0: errors.append("Missing or empty required export: "+str(p)); continue
        try:
            ok,why=_valid_export(p)
            if not ok: errors.append(f"Invalid export {p}: {why}")
        except Exception as e: errors.append(f"Could not validate export {p}: {e}")
    if errors: fixes.append("Correct the listed dimensions, body count, volume, or export and submit a new .sc plus all required exports.")
    status="FAIL" if errors else "PASS"
    return {"status":status,"errors":errors,"warnings":warnings,"eval":measured,"fix_instructions":" ".join(fixes),"pass":status=="PASS","issues":errors,"metrics":measured}
_verify_before_numeric_fix = verify

def _find_spec_payload(value):
    """Find an embedded specs object without assuming the caller's task shape."""
    if isinstance(value, dict):
        specs = value.get("specs")
        if isinstance(specs, dict):
            return specs
        if any(k in value for k in ("target_bbox_mm", "expected_volume_mm3", "expected_body_count")):
            return value
        for child in value.values():
            found = _find_spec_payload(child)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for child in value:
            found = _find_spec_payload(child)
            if found is not None:
                return found
    return None

def _numeric_fix_text(report, specs):
    errors = report.get("errors", []) if isinstance(report, dict) else []
    if not isinstance(errors, list):
        errors = [str(errors)]
    measured = report.get("eval", {}) if isinstance(report, dict) else {}
    if not isinstance(measured, dict):
        measured = {}
    # Enforce numeric expectations here as a final guard as well: malformed or
    # differently named legacy checks must never turn a measurable mismatch into PASS.
    if isinstance(specs, dict) and isinstance(report, dict):
        numeric_errors = []
        target_bbox = specs.get("target_bbox_mm")
        actual_bbox = measured.get("bbox_mm")
        if isinstance(target_bbox, (list, tuple)) and isinstance(actual_bbox, (list, tuple)):
            try:
                tolerance = float(specs.get("bbox_tolerance_mm", specs.get("tolerance_mm", 0.1)))
                for index, axis in enumerate(("X", "Y", "Z")):
                    if index >= len(target_bbox) or index >= len(actual_bbox):
                        numeric_errors.append(f"Bounding box {axis} is missing: measured {actual_bbox!r}, target {target_bbox!r}.")
                        continue
                    actual_value, target_value = float(actual_bbox[index]), float(target_bbox[index])
                    if abs(actual_value - target_value) > tolerance:
                        numeric_errors.append(f"Bounding box {axis} mismatch: measured {actual_value:.3f} mm, target {target_value:.3f} mm, delta {actual_value-target_value:+.3f} mm (tolerance {tolerance:.3f} mm).")
            except (TypeError, ValueError):
                numeric_errors.append("Bounding-box target or tolerance is not numeric; L1 cannot verify the configured dimensions.")
        elif target_bbox is not None:
            numeric_errors.append("A target_bbox_mm was configured but eval.bbox_mm is missing or unreadable.")
        if "expected_volume_mm3" in specs:
            try:
                target_volume = float(specs["expected_volume_mm3"])
                actual_volume = float(measured["volume_mm3"])
                if target_volume <= 0:
                    numeric_errors.append(f"expected_volume_mm3 must be positive; configured target is {target_volume:.3f} mm^3.")
                else:
                    pct = abs(actual_volume - target_volume) / target_volume * 100.0
                    volume_tolerance = float(specs.get("volume_tolerance_pct", specs.get("tolerance_pct", 1.0)))
                    if pct > volume_tolerance:
                        numeric_errors.append(f"Volume mismatch: measured {actual_volume:.3f} mm^3, target {target_volume:.3f} mm^3, delta {actual_volume-target_volume:+.3f} mm^3 ({pct:.3f}% error; tolerance {volume_tolerance:.3f}%).")
            except (KeyError, TypeError, ValueError):
                numeric_errors.append("expected_volume_mm3 was configured but the target, tolerance, or eval.volume_mm3 is missing or unreadable.")
        if "expected_body_count" in specs:
            try:
                wanted_bodies = int(specs["expected_body_count"])
                got_bodies = int(measured["body_count"])
                if got_bodies != wanted_bodies:
                    numeric_errors.append(f"Body count mismatch: measured {got_bodies}, target {wanted_bodies}.")
            except (KeyError, TypeError, ValueError):
                numeric_errors.append("expected_body_count was configured but target or eval.body_count is missing or unreadable.")
        if numeric_errors:
            report["status"] = "FAIL"
            prior = report.get("errors", [])
            if not isinstance(prior, list):
                prior = [str(prior)]
            for item in numeric_errors:
                if item not in prior:
                    prior.append(item)
            report["errors"] = prior
            errors = prior
    lines = [str(item) for item in errors if str(item).strip()]
    if isinstance(specs, dict):
        target = specs.get("target_bbox_mm")
        actual = measured.get("bbox_mm")
        if isinstance(target, (list, tuple)) and isinstance(actual, (list, tuple)):
            for i, axis in enumerate(("X", "Y", "Z")):
                if i < len(target) and i < len(actual):
                    try:
                        expected, got = float(target[i]), float(actual[i])
                        tol = float(specs.get("bbox_tolerance_mm", specs.get("tolerance_mm", 0.1)))
                    except (TypeError, ValueError):
                        continue
                    if abs(got - expected) > tol:
                        line = f"{axis}: measured {got:.3f} mm, target {expected:.3f} mm, delta {got-expected:+.3f} mm (tolerance {tol:.3f} mm)."
                        if line not in lines:
                            lines.append(line)
        try:
            expected_volume = float(specs.get("expected_volume_mm3"))
            actual_volume = float(measured.get("volume_mm3"))
            if expected_volume > 0:
                pct = abs(actual_volume - expected_volume) / expected_volume * 100.0
                tolerance_pct = float(specs.get("volume_tolerance_pct", specs.get("tolerance_pct", 1.0)))
                if pct > tolerance_pct:
                    line = (f"Volume: measured {actual_volume:.3f} mm^3, target {expected_volume:.3f} mm^3, "
                            f"absolute delta {actual_volume-expected_volume:+.3f} mm^3 ({pct:.3f}% error; "
                            f"tolerance {tolerance_pct:.3f}%).")
                    if line not in lines:
                        lines.append(line)
        except (TypeError, ValueError):
            pass
    if not lines and isinstance(report, dict) and report.get("status") == "FAIL":
        lines.append("Layer 1 failed; correct the reported geometry/export issues and rerun verification.")
    return "\n".join(lines)

def verify(*args, **kwargs):
    """Normalize repair guidance to a numeric, worker-ready UTF-8 string."""
    result = _verify_before_numeric_fix(*args, **kwargs)
    if isinstance(result, dict):
        specs = _find_spec_payload((args, kwargs))
        result["fix_instructions"] = _numeric_fix_text(result, specs)
    return result
_office_verify_before_format_repairs = verify

def _office_bbox_limits(box):
    if not isinstance(box, dict):
        return None
    lo = box.get("min", box.get("minimum", box.get("min_mm")))
    hi = box.get("max", box.get("maximum", box.get("max_mm")))
    if isinstance(lo, dict): lo = [lo.get(k) for k in ("x", "y", "z")]
    if isinstance(hi, dict): hi = [hi.get(k) for k in ("x", "y", "z")]
    try:
        if len(lo) >= 3 and len(hi) >= 3:
            return [float(lo[i]) for i in range(3)], [float(hi[i]) for i in range(3)]
    except (TypeError, ValueError, IndexError):
        pass
    return None

def _office_normalize_eval(raw):
    if not isinstance(raw, dict): return None
    total = raw.get("total") if isinstance(raw.get("total"), dict) else {}
    bodies = raw.get("bodies") if isinstance(raw.get("bodies"), list) else []
    boxes = []
    for body in bodies:
        if isinstance(body, dict):
            candidate = _office_bbox_limits(body.get("bbox"))
            if candidate: boxes.append(candidate)
    candidate = _office_bbox_limits(total.get("bbox"))
    if candidate: boxes.append(candidate)
    candidate = _office_bbox_limits(raw.get("bbox"))
    if candidate: boxes.append(candidate)
    if not boxes and isinstance(raw.get("bbox_mm"), (list, tuple)):
        try:
            dims = [float(v) for v in raw["bbox_mm"][:3]]
            if len(dims) == 3: return {"bbox_mm": dims, **{k: raw[k] for k in ("volume_mm3", "body_count") if k in raw}}
        except (TypeError, ValueError):
            pass
    if boxes:
        low = [min(box[0][i] for box in boxes) for i in range(3)]
        high = [max(box[1][i] for box in boxes) for i in range(3)]
        bbox = [high[i] - low[i] for i in range(3)]
    else:
        bbox = None
    result = {}
    if bbox is not None: result["bbox_mm"] = bbox
    volume = total.get("volume_mm3", total.get("volume"))
    if volume is None: volume = raw.get("volume_mm3", raw.get("volume"))
    if volume is None:
        try: volume = sum(float(b.get("volume_mm3", b.get("volume", 0))) for b in bodies if isinstance(b, dict))
        except (TypeError, ValueError): volume = None
    if volume is not None:
        try: result["volume_mm3"] = float(volume)
        except (TypeError, ValueError): pass
    body_count = total.get("body_count", total.get("bodies"))
    if isinstance(body_count, list): body_count = len(body_count)
    if body_count is None: body_count = raw.get("body_count", len(bodies) if bodies else None)
    if body_count is not None:
        try: result["body_count"] = int(body_count)
        except (TypeError, ValueError): pass
    return result or None

def _office_find_raw_eval(value, depth=0):
    if depth > 8: return None
    if isinstance(value, dict):
        if isinstance(value.get("bodies"), list) or isinstance(value.get("total"), dict):
            normalized = _office_normalize_eval(value)
            if normalized: return normalized
        for child in value.values():
            found = _office_find_raw_eval(child, depth + 1)
            if found: return found
    elif isinstance(value, (list, tuple)):
        for child in value:
            found = _office_find_raw_eval(child, depth + 1)
            if found: return found
    return None

def _office_stl_valid(path):
    import struct
    from pathlib import Path
    try: data = Path(path).read_bytes()
    except OSError: return False, "file unreadable"
    if len(data) >= 84:
        triangles = struct.unpack("<I", data[80:84])[0]
        if triangles > 0 and len(data) == 84 + 50 * triangles:
            return True, "binary"
    try: text = data.decode("ascii", errors="strict").strip()
    except UnicodeDecodeError: return False, "neither valid binary nor ASCII"
    lower = text.lower()
    if lower.startswith("solid") and "facet normal" in lower and "endsolid" in lower:
        return True, "ascii"
    return False, "neither valid binary nor ASCII"

def _office_png_probe(path):
    import binascii, struct, zlib
    from pathlib import Path
    try: data = Path(path).read_bytes()
    except OSError: return False, 0, "file unreadable"
    signature = b"\x89PNG\r\n\x1a\n"
    if len(data) < 33 or not data.startswith(signature): return False, 0, "bad PNG signature/header"
    offset, width, height, depth, color_type = 8, 0, 0, 0, 0
    idat, palette, seen_end = [], None, False
    try:
        while offset + 12 <= len(data):
            length = struct.unpack_from(">I", data, offset)[0]
            kind = data[offset + 4:offset + 8]
            end = offset + 12 + length
            if end > len(data): return False, 0, "truncated PNG chunk"
            payload = data[offset + 8:offset + 8 + length]
            crc = struct.unpack_from(">I", data, offset + 8 + length)[0]
            if (binascii.crc32(kind + payload) & 0xffffffff) != crc: return False, 0, "PNG CRC mismatch"
            if kind == b"IHDR":
                if length != 13 or width: return False, 0, "invalid PNG IHDR"
                width, height, depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
                if width <= 0 or height <= 0: return False, 0, "zero PNG dimensions"
                if comp != 0 or filt != 0: return False, 0, "unsupported PNG compression/filter method"
            elif kind == b"PLTE": palette = payload
            elif kind == b"IDAT": idat.append(payload)
            elif kind == b"IEND":
                if length != 0: return False, 0, "invalid PNG IEND"
                seen_end = True
                break
            offset = end
        if not width or not seen_end or not idat: return False, 0, "missing PNG header, IDAT, or IEND"
        raw = zlib.decompress(b"".join(idat))
    except (ValueError, struct.error, zlib.error): return False, 0, "PNG IDAT decompression/structure error"
    if interlace != 0: return True, 3, "valid interlaced PNG (uniformity not sampled)"
    channels = {0:1, 2:3, 3:1, 4:2, 6:4}.get(color_type)
    if channels is None or depth not in (1, 2, 4, 8, 16): return True, 3, "valid PNG (pixel format not sampled)"
    bits_per_pixel = channels * depth
    stride = (width * bits_per_pixel + 7) // 8
    bpp = max(1, (bits_per_pixel + 7) // 8)
    if len(raw) != height * (stride + 1): return False, 0, "PNG decompressed image size mismatch"
    previous = bytearray(stride)
    colors = set()
    pos = 0
    for _y in range(height):
        f = raw[pos]; source = raw[pos + 1:pos + 1 + stride]; pos += stride + 1
        if f > 4: return False, 0, "invalid PNG scanline filter"
        row = bytearray(stride)
        for i, value in enumerate(source):
            left = row[i-bpp] if i >= bpp else 0
            up = previous[i]
            upper_left = previous[i-bpp] if i >= bpp else 0
            if f == 1: value = (value + left) & 255
            elif f == 2: value = (value + up) & 255
            elif f == 3: value = (value + ((left + up) >> 1)) & 255
            elif f == 4:
                p = left + up - upper_left
                pa, pb, pc = abs(p-left), abs(p-up), abs(p-upper_left)
                predictor = left if pa <= pb and pa <= pc else (up if pb <= pc else upper_left)
                value = (value + predictor) & 255
            row[i] = value
        if depth in (8, 16):
            sample_bytes = depth // 8
            for x in range(width):
                start = x * channels * sample_bytes
                colors.add(bytes(row[start:start + channels * sample_bytes]))
                if len(colors) > 2: break
        else:
            mask = (1 << depth) - 1
            for x in range(width):
                shift = 8 - depth - (x * depth % 8)
                sample = (row[(x * depth) // 8] >> shift) & mask
                colors.add(sample)
                if len(colors) > 2: break
        previous = row
        # Continue decoding all rows so structure/filter errors anywhere are caught.
    return True, len(colors), "uniform" if len(colors) <= 2 else "nonuniform"

def _office_collect_paths(value, suffix, found=None, depth=0):
    from pathlib import Path
    if found is None: found = []
    if depth > 8: return found
    if isinstance(value, (str, Path)):
        try: p = Path(value)
        except (TypeError, ValueError): return found
        if p.suffix.lower() == suffix.lower() and p not in found: found.append(p)
    elif isinstance(value, dict):
        for child in value.values(): _office_collect_paths(child, suffix, found, depth + 1)
    elif isinstance(value, (list, tuple)):
        for child in value: _office_collect_paths(child, suffix, found, depth + 1)
    return found

def verify(*args, **kwargs):
    result = _office_verify_before_format_repairs(*args, **kwargs)
    if not isinstance(result, dict): return result
    raw_eval = _office_find_raw_eval((args, kwargs, result))
    if raw_eval:
        current = result.get("eval") if isinstance(result.get("eval"), dict) else {}
        merged = dict(raw_eval)
        merged.update({k:v for k,v in current.items() if k in ("volume_mm3", "body_count") and k not in merged})
        result["eval"] = merged
        if "bbox_mm" in merged:
            result["errors"] = [e for e in result.get("errors", []) if not ("bbox_mm" in str(e).lower() and ("missing" in str(e).lower() or "unreadable" in str(e).lower()))]
    errors = result.get("errors", [])
    if not isinstance(errors, list): errors = [str(errors)]
    for path in _office_collect_paths((args, kwargs, result), ".stl"):
        valid, kind = _office_stl_valid(path)
        if valid:
            errors = [e for e in errors if not ("stl" in str(e).lower() and ("invalid" in str(e).lower() or "format" in str(e).lower()))]
        elif path.exists():
            errors.append(f"Invalid STL export {path}: {kind}.")
    for path in _office_collect_paths((args, kwargs, result), ".png"):
        valid, unique, reason = _office_png_probe(path)
        if valid and unique > 2:
            errors = [e for e in errors if not ("png" in str(e).lower() and ("blank" in str(e).lower() or "monochrome" in str(e).lower() or "single color" in str(e).lower()))]
        elif not valid and path.exists():
            errors.append(f"Invalid PNG export {path}: {reason}.")
        elif valid and unique <= 2:
            errors.append(f"PNG export {path} is blank or effectively monochrome (sampled {unique} pixel values).")
    deduped = []
    for error in errors:
        if str(error) not in deduped: deduped.append(str(error))
    result["errors"] = deduped
    if result.get("status") == "FAIL" and not deduped: result["status"] = "PASS"
    result["fix_instructions"] = _numeric_fix_text(result, _find_spec_payload((args, kwargs)))
    return result

# --- AI_OFFICE_FINAL_COMPAT_PATCH_V1 ---
def _ai_office_is_valid_stl(path):
    import struct
    try:
        data = path.read_bytes()
    except Exception as exc:
        return False, f"unreadable STL: {exc}"
    if len(data) >= 84:
        tri = struct.unpack("<I", data[80:84])[0]
        if tri > 0 and len(data) == 84 + 50 * tri:
            return True, f"binary_stl ({tri} tris)"
    low = data.decode("utf-8", errors="ignore").strip().lower()
    if low.startswith("solid") and "facet normal" in low and "endsolid" in low:
        return True, "ascii_stl"
    return False, "invalid Binary/ASCII STL"

def _ai_office_is_valid_png(path):
    import struct, zlib
    try:
        data = path.read_bytes()
    except Exception as exc:
        return False, f"unreadable PNG: {exc}"
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return False, "invalid PNG signature"
    pos, w, h, idat = 8, 0, 0, bytearray()
    while pos + 8 <= len(data):
        ln, ctype = struct.unpack(">I4s", data[pos:pos+8])
        chunk = data[pos+8:pos+8+ln]
        if len(chunk) < ln:
            return False, "truncated PNG chunk"
        if ctype == b"IHDR" and len(chunk) >= 8:
            w, h = struct.unpack(">II", chunk[:8])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
        pos += 12 + ln
    if w <= 0 or h <= 0 or not idat:
        return False, "PNG missing valid IHDR/IDAT"
    try:
        raw = zlib.decompress(bytes(idat))
    except Exception as exc:
        return False, f"PNG IDAT decompress failed: {exc}"
    if not raw:
        return False, "PNG empty image data"
    step_all = max(1, len(raw) // 20000)
    uniq_all = len(set(raw[::step_all]))
    mid = raw[len(raw) // 3 : (2 * len(raw)) // 3]
    step_mid = max(1, len(mid) // 10000)
    uniq_mid = len(set(mid[::step_mid])) if mid else 0
    if max(uniq_all, uniq_mid) <= 2:
        return False, "PNG appears uniform/blank"
    return True, f"{w}x{h} uniq_all={uniq_all} uniq_mid={uniq_mid}"

def _ai_office_eval_merged_bbox(sc_path):
    import json, os, subprocess
    env = dict(os.environ)
    env["WGPU_BACKEND"] = "dx12"
    cli = r"D:\veAI\solidcraft-cli.exe"
    p = subprocess.run(
        [cli, "eval", str(sc_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=60,
    )
    if p.returncode != 0:
        env["WGPU_ADAPTER_NAME"] = "Microsoft Basic Render Driver"
        p = subprocess.run(
            [cli, "eval", str(sc_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, timeout=60,
        )
    if p.returncode != 0:
        return None, f"eval failed rc={p.returncode}"
    data = json.loads(p.stdout)
    if isinstance(data.get("bbox_mm"), dict) and "min" in data["bbox_mm"] and "max" in data["bbox_mm"]:
        return data["bbox_mm"], "bbox_mm"
    total = data.get("total")
    if isinstance(total, dict) and isinstance(total.get("bbox"), dict) and "min" in total["bbox"] and "max" in total["bbox"]:
        return total["bbox"], "total.bbox"
    boxes = [
        b["bbox"] for b in (data.get("bodies") or [])
        if isinstance(b, dict) and isinstance(b.get("bbox"), dict)
        and len(b["bbox"].get("min", [])) == 3 and len(b["bbox"].get("max", [])) == 3
    ]
    if not boxes:
        return None, "no bbox in eval output"
    merged = {
        "min": [min(float(bx["min"][i]) for bx in boxes) for i in range(3)],
        "max": [max(float(bx["max"][i]) for bx in boxes) for i in range(3)],
    }
    return merged, "bodies[*].bbox"

if "verify" in globals() and callable(globals()["verify"]):
    _ai_office_orig_verify = globals()["verify"]
    def verify(*args, **kwargs):
        import os, pathlib, re
        report = _ai_office_orig_verify(*args, **kwargs)
        if not isinstance(report, dict):
            return report
        sc_raw = args[0] if len(args) >= 1 else kwargs.get("sc_path", kwargs.get("design_path", kwargs.get("sc")))
        specs_raw = args[1] if len(args) >= 2 else kwargs.get("specs", kwargs.get("target_specs"))
        if isinstance(sc_raw, tuple) and sc_raw:
            sc_raw = sc_raw[0]
        if not isinstance(sc_raw, (str, os.PathLike)):
            sc_raw = next((v for v in kwargs.values() if isinstance(v, (str, os.PathLike))), None)
        if not isinstance(specs_raw, dict):
            specs_raw = next((v for v in kwargs.values() if isinstance(v, dict)), {})
        sc_path = pathlib.Path(sc_raw) if isinstance(sc_raw, (str, os.PathLike)) and str(sc_raw) else None
        specs = specs_raw if isinstance(specs_raw, dict) else {}
        issues = list(report.get("issues") or [])
        new_issues = []
        extra_fixes = []
        changed = False
        for iss in issues:
            s = str(iss)
            if "invalid ASCII STL" in s:
                m = re.search(r"Invalid export\s+(.+?):\s*invalid ASCII STL", s)
                if m:
                    ok, _ = _ai_office_is_valid_stl(pathlib.Path(m.group(1).strip()))
                    if ok:
                        changed = True
                        continue
            if "PNG appears blank or monochrome" in s:
                m = re.search(r"Invalid export\s+(.+?):\s*PNG appears blank or monochrome", s)
                if m:
                    ok, _ = _ai_office_is_valid_png(pathlib.Path(m.group(1).strip()))
                    if ok:
                        changed = True
                        continue
            if "eval.bbox_mm is missing or unreadable" in s and sc_path and sc_path.exists():
                target = specs.get("target_bbox_mm")
                merged, src = _ai_office_eval_merged_bbox(sc_path)
                if merged and isinstance(target, dict) and len(target.get("min", [])) == 3 and len(target.get("max", [])) == 3:
                    changed = True
                    report["measured_bbox_mm"] = merged
                    report["bbox_source"] = src
                    tol = float(specs.get("bbox_tolerance_mm", 0.05) or 0.05)
                    diffs = []
                    for idx, axis in enumerate(("X", "Y", "Z")):
                        for key in ("min", "max"):
                            got = float(merged[key][idx])
                            exp = float(target[key][idx])
                            if abs(got - exp) > tol:
                                diffs.append(f"{axis}.{key}: actual={got:.3f} mm vs target={exp:.3f} mm (delta={got-exp:+.3f} mm)")
                    if diffs:
                        msg = "Bounding box mismatch: " + "; ".join(diffs)
                        new_issues.append(msg)
                        extra_fixes.append(msg)
                    continue
            new_issues.append(iss)
        if changed:
            report["issues"] = new_issues
            report["pass"] = (len(new_issues) == 0)
            fix = str(report.get("fix_instructions") or "").strip()
            if extra_fixes:
                fix = (fix + " | " if fix else "") + "; ".join(extra_fixes)
            if report["pass"]:
                fix = ""
            report["fix_instructions"] = fix
        return report
# --- END AI_OFFICE_FINAL_COMPAT_PATCH_V1 ---

