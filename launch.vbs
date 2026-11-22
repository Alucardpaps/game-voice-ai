Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("Wscript.Shell")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = dir

If fso.FileExists(dir & "\EXE\GameVoiceAI.exe") Then
  sh.Run """" & dir & "\EXE\GameVoiceAI.exe""", 0, False
ElseIf fso.FileExists(dir & "\GameVoiceAI.exe") Then
  sh.Run """" & dir & "\GameVoiceAI.exe""", 0, False
ElseIf fso.FileExists(dir & "\dist\GameVoiceAI\GameVoiceAI.exe") Then
  sh.Run """" & dir & "\dist\GameVoiceAI\GameVoiceAI.exe""", 0, False
ElseIf fso.FileExists(dir & "\.venv\Scripts\pythonw.exe") Then
  sh.Run """" & dir & "\.venv\Scripts\pythonw.exe"" """ & dir & "\desktop_app.py""", 0, False
End If
