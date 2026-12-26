import json, os, subprocess
from pathlib import Path
from dataclasses import dataclass

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"config"/"office_config.json"
RUNTIME=ROOT/"_runtime"
TEMP=RUNTIME/"tmp"
class CadError(RuntimeError): pass
@dataclass
class CadResult:
    args:list
    returncode:int|None
    stdout:str
    stderr:str
    timed_out:bool=False
    @property
    def crashed(self): return self.returncode in (-1073741819,3221225477,0xC0000005)
    @property
    def ok(self): return self.returncode==0
    @property
    def crash_message(self): return "SolidCraft kết thúc bằng access violation 0xC0000005; trong sandbox có thể bị chặn. Đã thu stdout/stderr và sẽ tiếp tục kiểm tra artifact nếu có." if self.crashed else ""

def config(): return json.loads(CONFIG.read_text(encoding="utf-8-sig"))
def cli_path(): return config()["solidcraft_cli"]
def environment():
    env=os.environ.copy()
    for key,path in {"TEMP":TEMP,"TMP":TEMP,"PIP_CACHE_DIR":RUNTIME/"cache"/"pip","UV_CACHE_DIR":RUNTIME/"cache"/"uv","PYTHONPYCACHEPREFIX":RUNTIME/"pycache"}.items():
        path.mkdir(parents=True,exist_ok=True); env[key]=str(path)
    env["SOLIDCRAFT_MCP_COMPACT"]="1"
    env["GIT_CONFIG_COUNT"]="1"; env["GIT_CONFIG_KEY_0"]="safe.directory"; env["GIT_CONFIG_VALUE_0"]="D:/AI-Office-SolidCraft"
    return env
def invoke(*args,timeout=240,cwd=ROOT):
    full=[cli_path(),*map(str,args)]
    try:
        p=subprocess.run(full,cwd=cwd,env=environment(),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
        return CadResult(full,p.returncode,p.stdout,p.stderr)
    except subprocess.TimeoutExpired as e: return CadResult(full,None,e.stdout.decode(errors="replace") if isinstance(e.stdout,bytes) else (e.stdout or ""),e.stderr.decode(errors="replace") if isinstance(e.stderr,bytes) else (e.stderr or ""),True)
def run_script(script,save,exports=(),timeout=300):
    args=["run",str(script),"--save",str(save),"--param-check","strict"]
    for export in exports: args.extend(["--out",str(export)])
    return invoke(*args,timeout=timeout)
def eval_design(path,timeout=180): return invoke("eval",str(path),timeout=timeout)
def snapshot(path,out,view="iso",width=1000,height=750,timeout=180): return invoke("snapshot","--in",str(path),"--out",str(out),"--view",view,"--width",str(width),"--height",str(height),"--no-grid","--no-axes",timeout=timeout)
def require_ok(result,operation):
    if result.timed_out: raise CadError(f"{operation}: SolidCraft timeout")
    if not result.ok and not result.crashed: raise CadError(f"{operation}: exit {result.returncode}: {result.stderr[-2000:]}")

# Final SolidCraft launcher: DX12 first, software-adapter fallback once on Windows GPU crash.
_invoke_before_dx12=invoke
def invoke(*args,timeout=240,cwd=ROOT):
    def call(adapter=None):
        env=environment(); env["WGPU_BACKEND"]="dx12"
        if adapter: env["WGPU_ADAPTER_NAME"]=adapter
        full=[cli_path(),*map(str,args)]
        try:
            p=subprocess.run(full,cwd=cwd,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
            return CadResult(full,p.returncode,p.stdout,p.stderr)
        except subprocess.TimeoutExpired as e: return CadResult(full,None,e.stdout.decode(errors="replace") if isinstance(e.stdout,bytes) else (e.stdout or ""),e.stderr.decode(errors="replace") if isinstance(e.stderr,bytes) else (e.stderr or ""),True)
    result=call()
    if result.crashed: return call("Microsoft Basic Render Driver")
    return result
def run_script(script,save,exports=(),timeout=300):
    args=["run",str(script),"--save",str(save),"--param-check","strict","--results"]
    for export in exports: args.extend(["--out",str(export)])
    return invoke(*args,timeout=timeout)
