"""Install per-user Northstar shortcuts, without administrator access."""
from pathlib import Path
import subprocess
import os
import ctypes

ROOT=Path(__file__).resolve().parent
SETUP=r"""
$ErrorActionPreference='Stop'
$ws=New-Object -ComObject WScript.Shell
$exe="$pwd\.venv\Scripts\pythonw.exe"
$script="$pwd\northstar_desktop.py"
if(!(Test-Path -LiteralPath $exe) -or !(Test-Path -LiteralPath $script)){throw 'Run this inside the installed Northstar-Platform folder.'}
foreach($folder in @('DesktopDirectory','Startup')){
 $file=Join-Path ([Environment]::GetFolderPath($folder)) 'Northstar Career Intelligence.lnk'
 $link=$ws.CreateShortcut($file)
 $options='"'+$script+'"'
 if($folder -eq 'Startup'){$options=$options+' --background'}
 if((Test-Path -LiteralPath $file) -and ($link.TargetPath -ne $exe -or $link.Arguments -ne $options)){throw "Different shortcut present at $file"}
 $link.TargetPath=$exe
 $link.Arguments=$options
 $link.WorkingDirectory=$pwd.Path
 $link.Description='Northstar v1.0 - Career Intelligence'
 $link.Save()
 $read=$ws.CreateShortcut($file)
 if(!(Test-Path -LiteralPath $file) -or $read.TargetPath -ne $exe -or $read.Arguments -ne $options){throw "Could not verify $file"}
}
"""


def install(script):
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
                          cwd=ROOT,env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1'),creationflags=subprocess.CREATE_NO_WINDOW,
                          capture_output=True,text=True,errors='replace')
    if result.returncode:
        raise RuntimeError(result.stderr[:450] or 'Unable to create Windows shortcuts.')


if __name__=='__main__':
    try:
        install(SETUP)
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None,str(exc),'Northstar setup',16)
    else:
        ctypes.windll.user32.MessageBoxW(None,'Northstar will start in the background when you sign in to Windows. Use the Northstar Career Intelligence shortcut on your desktop to open the board.','Northstar setup',64)
