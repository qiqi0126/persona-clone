Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
appDir = root & "\app"
sh.Run "pythonw.exe """ & appDir & "\shadow_runner.py"" --mode draft", 0, False
sh.Run "pythonw.exe """ & appDir & "\draft_panel.py""", 0, False