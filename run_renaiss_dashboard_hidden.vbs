Set shell = CreateObject("WScript.Shell")
scriptPath = Replace(WScript.ScriptFullName, "run_renaiss_dashboard_hidden.vbs", "start_dashboard.ps1")
command = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & scriptPath & """"
shell.Run command, 0, False
