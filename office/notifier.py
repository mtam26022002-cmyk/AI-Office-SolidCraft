import json, os, subprocess
from datetime import datetime,timezone
from .cad_bridge import ROOT, environment
def notify(title,message,kind="info",show=True):
    log=ROOT/"logs"/"notifications.jsonl"; log.parent.mkdir(parents=True,exist_ok=True)
    item={"time":datetime.now(timezone.utc).isoformat(),"kind":kind,"title":title,"message":message}
    with log.open("a",encoding="utf-8") as f: f.write(json.dumps(item,ensure_ascii=False)+"\n")
    if not show: return item
    # Windows built-in WinForms balloon; no external package or global configuration.
    ps="$n=New-Object System.Windows.Forms.NotifyIcon; $n.Icon=[System.Drawing.SystemIcons]::Information; $n.Visible=$true; $n.BalloonTipTitle=$env:OFFICE_TITLE; $n.BalloonTipText=$env:OFFICE_MESSAGE; $n.ShowBalloonTip(5000); Start-Sleep -Seconds 6; $n.Dispose()"
    env=environment(); env["OFFICE_TITLE"]=str(title); env["OFFICE_MESSAGE"]=str(message)
    try: return subprocess.Popen(["powershell.exe","-NoProfile","-Command","Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; "+ps],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError: return item
