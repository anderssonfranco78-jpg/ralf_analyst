' Analista Ralf & Co.: sincroniza con GitHub sin ventanas. Lo llama la tarea programada RalfAnalyst_SyncGitHub.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = "C:\Users\ander\AppData\Local\Python\pythoncore-3.14-64\pythonw.exe"
If Not fso.FileExists(pythonw) Then pythonw = "pythonw.exe"
sh.Run """" & pythonw & """ """ & fso.BuildPath(carpeta, "sync_github_silencioso.py") & """", 0, False
