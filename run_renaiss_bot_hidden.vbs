Set shell = CreateObject("WScript.Shell")
scriptPath = Replace(WScript.ScriptFullName, "run_renaiss_bot_hidden.vbs", "start_renaiss_bot.ps1")
command = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & scriptPath & """"
shell.Run command, 0, False
