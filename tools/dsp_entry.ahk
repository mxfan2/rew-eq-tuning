#Requires AutoHotkey v2.0
#SingleInstance Force

SetTitleMatchMode 2
CoordMode "Mouse", "Screen"
; DSP C III uses custom/legacy edit controls. SendInput is fast, but these
; controls can silently discard it. Event mode emits normal key down/up
; messages and is much more reliable for this UI.
SendMode "Event"
SetKeyDelay 35, 25

actionPath := A_Args.Length >= 1 ? A_Args[1] : "outputs\ahk_actions.tsv"
logPath := A_Args.Length >= 2 ? A_Args[2] : "outputs\ahk_run_log.txt"

FileAppend("=== AHK run " A_Now " ===`n", logPath)

Log(message) {
    global logPath
    FileAppend(A_Now " " message "`n", logPath)
}

Fail(message) {
    Log("ERROR " message)
    MsgBox message, "DSP entry stopped", "Iconx"
    ExitApp 1
}

TypeValue(value) {
    ; Keep this keyboard-only: Enter advances to the next DSP field, so a
    ; mouse click here would incorrectly return every value to the first cell.
    SendEvent "^a"
    Sleep 75
    SendEvent "{Backspace}"
    Sleep 50
    ; Text mode prevents characters such as '-' from being treated as AHK
    ; modifiers while retaining Event delivery for the custom control.
    SendEvent "{Text}" value
    Sleep 100
    SendEvent "{Enter}"
    Sleep 150
}

if !FileExist(actionPath) {
    Fail("Action file not found: " actionPath)
}

for rawLine in StrSplit(FileRead(actionPath), "`n", "`r") {
    line := Trim(rawLine)
    if line = "" {
        continue
    }

    parts := StrSplit(line, "`t")
    command := parts[1]

    try {
        switch command {
            case "FOCUS":
                title := parts.Length >= 2 ? parts[2] : ""
                if title = "" {
                    Log("WARN empty window title; skipping focus")
                    continue
                }
                Log("FOCUS " title)
                WinActivate title
                if !WinWaitActive(title, , 3) {
                    Fail("Could not focus DSP window containing: " title)
                }
            case "CLICK":
                x := Integer(parts[2])
                y := Integer(parts[3])
                note := parts.Length >= 4 ? parts[4] : ""
                Log("CLICK " x "," y " " note)
                Click x, y
                Sleep 80
            case "CONNECT_IF_RED":
                x := Integer(parts[2])
                y := Integer(parts[3])
                ; Sample away from the white label, then click the button center.
                color := PixelGetColor(x - 50, y, "RGB")
                red := (color >> 16) & 0xFF
                green := (color >> 8) & 0xFF
                blue := color & 0xFF
                if red > 140 && red > green * 1.5 && red > blue * 1.5 {
                    Log("CONNECT_IF_RED clicking " x "," y)
                    Click x, y
                    Sleep 1000
                } else {
                    Log("CONNECT_IF_RED already connected or button not red")
                }
            case "TYPE_ENTER":
                value := parts.Length >= 2 ? parts[2] : ""
                Log("TYPE_ENTER " value)
                TypeValue(value)
            case "SLEEP":
                ms := Integer(parts[2])
                Log("SLEEP " ms)
                Sleep ms
            default:
                Fail("Unknown AHK action: " command)
        }
    } catch as err {
        Fail("Action failed: " line "`n" err.Message)
    }
}

Log("DONE")
ExitApp 0
