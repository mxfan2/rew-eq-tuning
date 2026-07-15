#Requires AutoHotkey v2.0
#SingleInstance Force

; Simple DSP C III entry helper. Each values file contains one value per line
; in repeating Frequency, Q, Gain order.
;
; Single-channel usage:
; AutoHotkey64.exe dsp_values_entry.ahk values.txt CH1 [channelX channelY firstFcX firstFcY]
;
; All-channel usage (TSV: channel, values path, channel X/Y, first Fc X/Y):
; AutoHotkey64.exe dsp_values_entry.ahk --manifest dsp_entry_manifest.tsv

CoordMode "Mouse", "Screen"
SetTitleMatchMode 2

channelPoints := Map(
    "CH1", [759, 1023],
    "CH2", [951, 1028],
    "CH3", [1131, 1015],
    "CH4", [1323, 1021],
    "CH5", [1507, 1025],
    "CH6", [1692, 1022],
    "CH7", [1887, 1018],
    "CH8", [2095, 1029]
)
firstFrequency := [546, 694]

if A_Args.Length >= 1 && A_Args[1] = "--validate"
    ExitApp 0

LoadValues(filePath) {
    if !FileExist(filePath)
        throw Error("Values file was not found: " filePath)
    values := []
    for rawValue in StrSplit(FileRead(filePath), "`n", "`r") {
        value := Trim(rawValue)
        if value = ""
            continue
        if !IsNumber(value)
            throw Error("Non-numeric value in " filePath ": " value)
        values.Push(value)
    }
    if values.Length = 0
        throw Error("The values file is empty: " filePath)
    if Mod(values.Length, 3) != 0
        throw Error("The file must contain complete Frequency, Q, Gain groups: " filePath)
    return values
}

EnterChannelValues(values, point, firstFc) {
    Click point[1], point[2]
    Sleep 250
    Click firstFc[1], firstFc[2]
    Sleep 200
    for value in values {
        SendText value
        Send "{Enter}"
        Sleep 100
    }
}

if A_Args.Length >= 1 && A_Args[1] = "--manifest" {
    if A_Args.Length < 2 || !FileExist(A_Args[2]) {
        MsgBox "The DSP entry manifest was not found.", "DSP entry stopped", "Iconx"
        ExitApp 1
    }
    entries := []
    totalFilters := 0
    try {
        for rawLine in StrSplit(FileRead(A_Args[2]), "`n", "`r") {
            line := Trim(rawLine)
            if line = ""
                continue
            parts := StrSplit(line, "`t")
            if parts.Length != 6
                throw Error("Each manifest row must contain channel, file, and four coordinates.")
            values := LoadValues(parts[2])
            entries.Push({
                channel: StrUpper(Trim(parts[1])),
                values: values,
                point: [Integer(parts[3]), Integer(parts[4])],
                firstFc: [Integer(parts[5]), Integer(parts[6])]
            })
            totalFilters += values.Length // 3
        }
        if entries.Length = 0
            throw Error("The DSP entry manifest is empty.")
    } catch as err {
        MsgBox err.Message, "DSP entry stopped", "Iconx"
        ExitApp 1
    }
    MsgBox "Click OK. The script will wait 5 seconds, then enter " totalFilters " filters across " entries.Length " channels. Keep DSP C III visible and do not use the mouse or keyboard.", "All-channel DSP entry"
    Sleep 5000
    for entry in entries
        EnterChannelValues(entry.values, entry.point, entry.firstFc)
    MsgBox "Finished entering " totalFilters " filters across " entries.Length " channels.", "DSP entry complete"
    ExitApp 0
}

filePath := A_Args.Length >= 1 ? A_Args[1] : A_ScriptDir "\..\outputs\values.txt"
if !FileExist(filePath) {
    filePath := FileSelect(1, A_ScriptDir "\..\outputs", "Select Frequency-Q-Gain values file", "Text files (*.txt)")
    if filePath = ""
        ExitApp
}

if A_Args.Length >= 2 {
    channel := StrUpper(Trim(A_Args[2]))
} else {
    answer := InputBox("Enter CH1 through CH8.", "DSP channel", "w300 h130", "CH1")
    if answer.Result != "OK"
        ExitApp
    channel := StrUpper(Trim(answer.Value))
}

if !channelPoints.Has(channel) {
    MsgBox "Unknown channel: " channel "`nUse CH1 through CH8.", "DSP entry stopped", "Iconx"
    ExitApp 1
}

try {
    values := LoadValues(filePath)
} catch as err {
    MsgBox err.Message, "DSP entry stopped", "Iconx"
    ExitApp 1
}

point := channelPoints[channel]
if A_Args.Length >= 6 {
    point := [Integer(A_Args[3]), Integer(A_Args[4])]
    firstFrequency := [Integer(A_Args[5]), Integer(A_Args[6])]
}
MsgBox "Click OK. The script will wait 5 seconds, select " channel ", click the first Frequency field, and enter " values.Length // 3 " filters."
Sleep 5000
EnterChannelValues(values, point, firstFrequency)
MsgBox "Finished entering " values.Length // 3 " filters into " channel ".", "DSP entry complete"
