#Requires AutoHotkey v2.0
#SingleInstance Force

CoordMode "Mouse", "Screen"

; Resolve project files from this script's location, not from the process
; working directory (which differs when the script is opened from Explorer).
projectDir := A_ScriptDir "\.."
labelPath := projectDir "\config\calibration_labels.txt"
outputDir := projectDir "\outputs"
outputPath := outputDir "\calibration_points.tsv"

if !FileExist(labelPath) {
    MsgBox "Missing " labelPath ". Run: python -m rew_tuner.cli calibration-files", "Calibration", "Iconx"
    ExitApp 1
}

DirCreate outputDir
labels := []
for rawLine in StrSplit(FileRead(labelPath), "`n", "`r") {
    line := Trim(rawLine)
    if line != "" {
        labels.Push(line)
    }
}

index := 1
if FileExist(outputPath) {
    FileDelete outputPath
}

ShowPrompt() {
    global labels, index
    if index > labels.Length {
        ToolTip "Calibration complete. Ctrl+Alt+Q exits."
        return
    }
    ToolTip "Calibration " index "/" labels.Length "`nPoint at: " labels[index]
        . "`nPress Ctrl+Alt+C to record. Ctrl+Alt+Q exits."
}

ShowPrompt()

^!c:: {
    global labels, index, outputPath
    if index > labels.Length {
        ToolTip "Calibration already complete. Ctrl+Alt+Q exits."
        return
    }
    MouseGetPos &x, &y
    FileAppend labels[index] "`t" x "`t" y "`n", outputPath
    index += 1
    ShowPrompt()
}

^!q:: {
    ToolTip
    ExitApp 0
}
