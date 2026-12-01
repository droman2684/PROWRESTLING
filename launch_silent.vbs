Set fso = CreateObject("Scripting.FileSystemObject")
rootDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = rootDir
sh.Run """" & rootDir & "\.venv\Scripts\python.exe"" """ & rootDir & "\src\main.py""", 0, False
