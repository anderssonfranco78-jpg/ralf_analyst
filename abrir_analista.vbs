' Enciende el motor del analista sin ventana negra y abre el panel en el navegador.
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.Run "pythonw.exe servidor.py --abrir", 0, False
