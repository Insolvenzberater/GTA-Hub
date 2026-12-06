; ==============================================================================
; GTA-TON – GTA im Hintergrund stumm
; ==============================================================================
; "Pause im Hintergrund" ist immer aus (GtaEinstellungen.PauseAus) – sonst kommt der
; Controller im Hintergrund nicht an. Dafür spielt GTA im Hintergrund weiter Ton ab.
; Deshalb, für jedes GTA (egal ob vom Hub oder von dir gestartet):
;   GTA nicht vorne -> GTA im Windows-Lautstärkemixer stumm
;   GTA vorne       -> wieder laut
; Nur GTA selbst – deine anderen Programme und die Windows-Lautstärke bleiben, wie sie sind.
;
; Windows merkt sich "stumm" pro Programm, auch über einen GTA-Neustart hinweg.
; Daher Daten\gta-stumm.txt: Solange sie da ist, hat der Hub GTA stumm geschaltet und
; macht es wieder laut, sobald GTA vorne ist – auch nach
; einem Absturz. Beim Beenden des Hubs und vor dem Schließen von GTA ebenfalls laut.
; ==============================================================================

class GtaTon {
    static FLAG := A_ScriptDir "\Daten\gta-stumm.txt"
    static NAMEN := ["GTA5_Enhanced.exe", "GTA5.exe"]
    static NACHLEGEN := 5000                 ; stumm: alle 5 s neue GTA-Tonkanäle mit erfassen
    static NOCH_KEIN_TON := 1000             ; GTA hat noch keinen Tonkanal: jede Sekunde schauen
    static Zuletzt := 0
    static GemeldetPid := 0                  ; Protokoll nur einmal pro GTA

    ; Hub-Timer (alle 300 ms)
    static Pruefen() {
        pid := this.GtaPid()
        if !pid
            return
        if !WinActive(GTA) {
            stumm := FileExist(this.FLAG)
            if A_TickCount - this.Zuletzt < (stumm ? this.NACHLEGEN : this.NOCH_KEIN_TON)
                return
            this.Zuletzt := A_TickCount
            if !this.Setzen(true) || stumm
                return
            try FileAppend("GTA vom Hub stumm geschaltet: " A_Now, this.FLAG, "UTF-8")
            if pid != this.GemeldetPid {
                this.GemeldetPid := pid
                Protokoll("GTA im Hintergrund -> Ton aus (vorne wieder an)")
            }
        } else {
            this.Laut()
        }
    }

    ; Vom Hub stumm geschaltet -> wieder laut (Datei erst weg, wenn es geklappt hat)
    static Laut() {
        if !FileExist(this.FLAG)
            return
        if this.Setzen(false)
            try FileDelete(this.FLAG)
        this.Zuletzt := 0
    }

    static GtaPid() {
        for name in this.NAMEN
            if pid := ProcessExist(name)
                return pid
        return 0
    }

    ; Alle Windows-Tonkanäle von GTA (jedes Ausgabegerät) stumm/laut.
    ; -> Anzahl erwischter Kanäle (0 = GTA hat noch keinen Ton geöffnet)
    static Setzen(stumm) {
        pids := Map()
        for name in this.NAMEN
            if pid := ProcessExist(name)
                pids[pid] := 1
        if !pids.Count
            return 0
        treffer := 0
        try {
            enum := ComObject("{BCDE0395-E52F-467C-8E3D-C4579291692E}", "{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            ComCall(3, enum, "int", 0, "uint", 1, "ptr*", &p := 0)      ; EnumAudioEndpoints(Ausgabe, aktiv)
            geraete := ComValue(13, p)
            ComCall(3, geraete, "uint*", &anzahl := 0)
            iid := Buffer(16)
            DllCall("ole32\CLSIDFromString", "wstr", "{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}", "ptr", iid)
            loop anzahl {
                try {
                    ComCall(4, geraete, "uint", A_Index - 1, "ptr*", &p := 0)
                    geraet := ComValue(13, p)
                    ComCall(3, geraet, "ptr", iid, "uint", 23, "ptr", 0, "ptr*", &p := 0)   ; Activate
                    sitzungen := ComValue(13, p)
                    ComCall(5, sitzungen, "ptr*", &p := 0)                  ; GetSessionEnumerator
                    liste := ComValue(13, p)
                    ComCall(3, liste, "int*", &sn := 0)
                    loop sn {
                        try {
                            ComCall(4, liste, "int", A_Index - 1, "ptr*", &p := 0)
                            s := ComValue(13, p)
                            s2 := ComObjQuery(s, "{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
                            ComCall(14, s2, "uint*", &spid := 0)            ; GetProcessId
                            if !pids.Has(spid)
                                continue
                            vol := ComObjQuery(s, "{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
                            ComCall(5, vol, "int", stumm, "ptr", 0)         ; SetMute
                            treffer++
                        }
                    }
                }
            }
        }
        return treffer
    }
}
