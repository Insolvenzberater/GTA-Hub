; ==============================================================================
; ViGEm-Anbindung: virtueller Xbox-360-Controller
; ==============================================================================
; Gleiches Prinzip wie das Python-AFK-Skript (vgamepad): Über den Treiber
; ViGEmBus wird ein echter Xbox-Controller simuliert. Controller-Eingaben
; kommen in GTA auch an, wenn das Fenster im Hintergrund ist.
;
; Braucht:
;   1. ViGEmBus-Treiber (installiert)
;   2. ViGEmClient.dll (64-Bit) in diesem Lib-Ordner
; ==============================================================================

class ViGEmPad {
    static OK := 0x20000000

    static BTN := Map(
        "Up", 0x0001, "Down", 0x0002, "Left", 0x0004, "Right", 0x0008,
        "Start", 0x0010, "Back", 0x0020, "LB", 0x0100, "RB", 0x0200,
        "A", 0x1000, "B", 0x2000, "X", 0x4000, "Y", 0x8000
    )

    static FEHLER := Map(
        0xE0000001, "ViGEmBus-Treiber nicht gefunden (nicht installiert?)",
        0xE0000002, "Kein freier Controller-Slot mehr",
        0xE0000007, "Virtueller Controller ist (noch) nicht eingesteckt",
        0xE0000008, "ViGEmBus-Treiber und DLL passen nicht zusammen",
        0xE0000009, "Kein Zugriff auf den ViGEmBus-Treiber"
    )

    static Text(err) => this.FEHLER.Has(err) ? this.FEHLER[err] : Format("ViGEm-Fehler 0x{:08X}", err)

    hDll := 0
    client := 0
    target := 0
    plugged := false

    __New(dllPfad) {
        if A_PtrSize != 8
            throw Error("Bitte die 64-Bit-Version von AutoHotkey verwenden.")
        if !FileExist(dllPfad)
            throw Error("ViGEmClient.dll fehlt:`n" dllPfad)

        this.hDll := DllCall("LoadLibrary", "str", dllPfad, "ptr")
        if !this.hDll
            throw Error("ViGEmClient.dll konnte nicht geladen werden.")

        this.fn := Map()
        for name in ["vigem_alloc", "vigem_free", "vigem_connect", "vigem_disconnect",
                     "vigem_target_x360_alloc", "vigem_target_free", "vigem_target_add",
                     "vigem_target_remove", "vigem_target_x360_update"] {
            p := DllCall("GetProcAddress", "ptr", this.hDll, "astr", name, "ptr")
            if !p
                throw Error("Funktion fehlt in ViGEmClient.dll: " name)
            this.fn[name] := p
        }

        ; XUSB_REPORT: wButtons(2) LT(1) RT(1) LX(2) LY(2) RX(2) RY(2) = 12 Byte
        this.report := Buffer(12, 0)

        this.client := DllCall(this.fn["vigem_alloc"], "ptr")
        err := DllCall(this.fn["vigem_connect"], "ptr", this.client, "uint")
        if err != ViGEmPad.OK {
            DllCall(this.fn["vigem_free"], "ptr", this.client)
            this.client := 0
            throw Error(ViGEmPad.Text(err))
        }

        this.target := DllCall(this.fn["vigem_target_x360_alloc"], "ptr")
        err := DllCall(this.fn["vigem_target_add"], "ptr", this.client, "ptr", this.target, "uint")
        if err != ViGEmPad.OK {
            this.Close()
            throw Error(ViGEmPad.Text(err))
        }
        this.plugged := true

        ; Beim allerersten Einstecken richtet Windows den Xbox-Treiber noch ein
        ; -> bis zu 5 s warten, solange "nicht eingesteckt" gemeldet wird
        ende := A_TickCount + 5000
        loop {
            err := this.Senden()
            if err = ViGEmPad.OK
                break
            if err != 0xE0000007 || A_TickCount > ende {
                this.Close()
                throw Error(ViGEmPad.Text(err))
            }
            Sleep(200)
        }
    }

    Senden() => DllCall(this.fn["vigem_target_x360_update"], "ptr", this.client, "ptr", this.target, "ptr", this.report, "uint")

    ; Aktuellen Report an den Treiber schicken
    ; (12-Byte-Struct "by value" wird unter x64 als Zeiger übergeben)
    Update() {
        err := this.Senden()
        if err = 0xE0000007 {             ; kurz nicht bereit -> einmal nachfassen
            Sleep(200)
            err := this.Senden()
        }
        if err != ViGEmPad.OK
            throw Error(ViGEmPad.Text(err))
    }

    ; Alles loslassen
    Reset() {
        NumPut("int64", 0, this.report, 0)
        NumPut("int", 0, this.report, 8)
        this.Update()
    }

    ; Taste kurz drücken. name = Button aus BTN oder "Stick_Vor" (linker Stick nach vorne)
    Tap(name, halten := 100) {
        if name = "Stick_Vor"
            NumPut("short", 32767, this.report, 6)
        else
            NumPut("ushort", ViGEmPad.BTN[name], this.report, 0)
        this.Update()
        Sleep(halten)
        this.Reset()
    }

    ; Linken Stick eine Zeit lang halten (x/y: -32768..32767, y positiv = nach vorne)
    Stick(x, y, halten) {
        NumPut("short", x, this.report, 4)
        NumPut("short", y, this.report, 6)
        this.Update()
        Sleep(halten)
        this.Reset()
    }

    Close() {
        if this.target {
            if this.plugged {
                try this.Reset()
                DllCall(this.fn["vigem_target_remove"], "ptr", this.client, "ptr", this.target, "uint")
                this.plugged := false
            }
            DllCall(this.fn["vigem_target_free"], "ptr", this.target)
            this.target := 0
        }
        if this.client {
            DllCall(this.fn["vigem_disconnect"], "ptr", this.client)
            DllCall(this.fn["vigem_free"], "ptr", this.client)
            this.client := 0
        }
    }

    __Delete() => this.Close()
}
