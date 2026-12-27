"""Verständliche Namen für die Werte aus GTAs settings.xml (Seite „GTA-Hotkeys“, Reiter Grafik) – auch für die, die GTA im
Menü nicht zeigt. Nur Namen und kurze Hinweise, die Werte selbst liegen in gtaeinstellungen."""
import ctypes
import re

from Lib import language

GRUPPEN = [("bild", "Bild, Fenster", "Image, window"), ("qualitaet", "Qualität", "Quality"),
           ("welt", "Welt, Weite", "World, distance"), ("schatten", "Schatten, Licht", "Shadows, light"),
           ("schaerfe", "DLSS, FSR", "DLSS, FSR"), ("rt", "Raytracing", "Ray tracing"),
           ("system", "Aufnahme", "Recording"), ("experte", "Technische Werte", "Technical values")]
_T = """ScreenWidth|bild|Breite|Width|
ScreenHeight|bild|Höhe|Height|
RefreshRate|bild|Bildrate (Hz)|Refresh rate (Hz)|
Windowed|bild|Anzeigemodus|Display mode|
VSync|bild|VSync|VSync|
FrameLimit|bild|FPS-Limit|FPS limit|
AspectRatio|bild|Seitenverhältnis|Aspect ratio|
AdapterIndex|bild|Grafikkarte|Graphics card|
OutputIndex|bild|Monitor|Monitor|
PauseOnFocusLoss|bild|Pause im Hintergrund|Pause in background|Bleibt aus, dafür sorgt der Hub/Stays off, the hub makes sure of it
ReflexMode|bild|NVIDIA Reflex|NVIDIA Reflex|
PresetLevel|qualitaet|Voreinstellung|Preset|
TextureQuality|qualitaet|Texturen|Textures|
ShaderQuality|qualitaet|Shader|Shaders|
ParticleQuality|qualitaet|Partikel|Particles|
WaterQuality|qualitaet|Wasser|Water|
GrassQuality|qualitaet|Gras|Grass|
ReflectionQuality|qualitaet|Spiegelungen|Reflections|
Reflection_MipBlur|qualitaet|Weiche Spiegelungen|Soft reflections|
Tessellation|qualitaet|Tessellation|Tessellation|
PostFX|qualitaet|Nachbearbeitung|Post effects|
PostFXQuality|qualitaet|Nachbearbeitung (Stufe)|Post effects (level)|
AnisotropicFiltering|qualitaet|Anisotrope Filterung|Anisotropic filtering|
MotionBlurStrength|qualitaet|Bewegungsunschärfe|Motion blur|
DoF|qualitaet|Tiefenunschärfe|Depth of field|
LensFlare_HalfRes|qualitaet|Blendenflecke in halber Auflösung|Lens flares at half resolution|
LensArtefacts_HalfRes|qualitaet|Linseneffekte in halber Auflösung|Lens artefacts at half resolution|
CityDensity|welt|Dichte der Stadt|City density|Weniger spart CPU/Less saves CPU
PedVarietyMultiplier|welt|Vielfalt der Passanten|Pedestrian variety|
VehicleVarietyMultiplier|welt|Vielfalt der Fahrzeuge|Vehicle variety|
LodScale|welt|Sichtweite|Draw distance|
MaxLodScale|welt|Erweiterte Sichtweite|Extended distance|Kostet viel CPU/Costs a lot of CPU
PedLodBias|welt|Details bei Personen|People detail|
VehicleLodBias|welt|Details bei Fahrzeugen|Vehicle detail|
HdStreamingInFlight|welt|Hohe Details beim Fliegen|High detail while flying|
VehicleDamageCacheSize|welt|Speicher für Fahrzeugschäden|Vehicle damage cache|
VehicleDamageTextureSize|welt|Schadenstexturen|Damage textures|
PedOverlayTextureSize|welt|Tattoos und Kleidung|Tattoos and clothing|
PedOverlayCloseUpTextureSize|welt|Tattoos und Kleidung aus der Nähe|Tattoos and clothing up close|
HDTextureSwapsPerFrame|welt|HD-Texturen je Bild|HD textures per frame|
ShadowQuality|schatten|Schatten|Shadows|
Shadow_SoftShadows|schatten|Weiche Schatten|Soft shadows|
Shadow_ParticleShadows|schatten|Schatten von Partikeln|Particle shadows|
Shadow_LongShadows|schatten|Lange Schatten|Long shadows|
Shadow_Distance|schatten|Schatten-Reichweite|Shadow distance|
UltraShadows_Enabled|schatten|Hochaufgelöste Schatten|High resolution shadows|
SSAOType|schatten|Umgebungsverdeckung|Ambient occlusion|
Lighting_FogVolumes|schatten|Licht im Nebel|Light in fog|
LightingQuality|schatten|Beleuchtung|Lighting|
VehicleHeadlightDistanceMultiplier|schatten|Reichweite der Scheinwerfer|Headlight distance|
PlayerHeadlightShadowsQuality|schatten|Schatten deiner Scheinwerfer|Your headlight shadows|
NetPlayerHeadlightsCastShadows|schatten|Schatten von Scheinwerfern anderer Spieler|Other players' headlight shadows|
AllVehicleHeadlightShadowsQuality|schatten|Schatten aller Scheinwerfer|All headlight shadows|
AAType|schaerfe|Kantenglättung|Anti-aliasing|
TAA_Quality|schaerfe|TAA-Qualität|TAA quality|
TAA_SharpenIntensity|schaerfe|TAA-Schärfe|TAA sharpness|
ResScalingType|schaerfe|Hochskalierung|Upscaling|
FrameGenType|schaerfe|Zwischenbilder|Frame generation|
dlssQuality|schaerfe|DLSS-Qualität|DLSS quality|
dlssSharpen|schaerfe|DLSS-Schärfe|DLSS sharpness|
fsrQuality|schaerfe|FSR-Qualität|FSR quality|
fsrSharpen|schaerfe|FSR-Schärfe|FSR sharpness|
fsr3Quality|schaerfe|FSR-3-Qualität|FSR 3 quality|
fsr3Sharpen|schaerfe|FSR-3-Schärfe|FSR 3 sharpness|
Raytracing_Enabled|rt|Raytracing|Ray tracing|
RTShadows_Enabled|rt|Schatten|Shadows|
RTShadows_Quality|rt|Schatten (Stufe)|Shadows (level)|
RTAmbientOcclusion_Enabled|rt|Umgebungsverdeckung|Ambient occlusion|
RTAmbientOcclusion_Quality|rt|Umgebungsverdeckung (Stufe)|Ambient occlusion (level)|
RTReflection_Enabled|rt|Spiegelungen|Reflections|
RTReflection_Quality|rt|Spiegelungen (Stufe)|Reflections (level)|
RTReflection_FullRes_Enabled|rt|Spiegelungen in voller Auflösung|Reflections at full resolution|
RTIndirectDiffuse_Enabled|rt|Globale Beleuchtung|Global illumination|
RTIndirectDiffuse_Quality|rt|Globale Beleuchtung (Stufe)|Global illumination (level)|
RTIndirectDiffuse_SecondBounce_Enabled|rt|Globale Beleuchtung: zweiter Abpraller|Global illumination: second bounce|
RTCharacterShadow_Enabled|rt|Schatten von Personen|Character shadows|
Audio3d|system|3D-Ton|3D audio|
maxFileStoreSize|system|Speicherplatz für Clips (MB)|Disk space for clips (MB)|
maxSizeOfStreamingReplay|system|Größe einer Aufnahme (MB)|Size of one recording (MB)|
numReplayBlocks|system|Länge der Aufnahme (Blöcke)|Recording length (blocks)|"""
_N = {z.split("|")[0]: z.split("|")[1:] for z in _T.splitlines()}


def _en() -> bool:
    return language.aktiv == "en"


def gruppe_von(bereich: str, name: str) -> str:
    """Was GTA im Menü nicht zeigt und keinen verständlichen Namen hat, steht für sich."""
    return _N[name][0] if name in _N and bereich != "Presets" else "experte"


def text(name: str) -> str:
    """Verständlicher Name; ohne Übersetzung GTAs eigener, in Wörter zerlegt."""
    if name in _N:
        return _N[name][2 if _en() else 1]
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name.replace("_", " "))


# --- Regler statt Zahlen eintippen (1.4.1) ------------------------------------------------------------------------------
FPS = (0, 30, 40, 45, 50, 60, 72, 75, 90, 100, 120, 144, 160, 165, 180, 200, 240)
# Namen und Reihenfolge aus GTAs Menü-Datei (pausemenu.xml, Enhanced); welche Zahl dazu in settings.xml steht, hat das Projekt
# Game-Setting-Aligner-Agent am Spiel gemessen (1.4.11). Nicht nachgemessen: DLAA, DLSS-Zwischenbilder -> bleiben Zahlen
_NORMAL = [("0", "Normal", "Normal"), ("1", "Hoch", "High"), ("2", "Sehr hoch", "Very high"), ("3", "Ultra", "Ultra")]
_SCHATTEN = [("0", "Aus", "Off"), ("1", "Normal", "Normal"), ("2", "Hoch", "High"), ("3", "Sehr hoch", "Very high")]
_RT = [("0", "Aus", "Off"), ("1", "Hoch", "High"), ("2", "Sehr hoch", "Very high"), ("3", "Ultra", "Ultra")]
_LEISTUNG = [("0", "Leistung", "Performance"), ("1", "Ausgewogen", "Balanced"), ("2", "Qualität", "Quality")]
_WAHL = {**{n: _NORMAL[:3] for n in ("TextureQuality", "ShaderQuality")},
         **{n: _NORMAL for n in ("ParticleQuality", "WaterQuality", "GrassQuality", "ReflectionQuality", "LightingQuality", "PostFX",
                                 "PostFXQuality")},
         **{n: _SCHATTEN for n in ("ShadowQuality", "Tessellation")},
         **{n: _RT for n in ("RTShadows_Quality", "RTReflection_Quality", "RTIndirectDiffuse_Quality", "RTAmbientOcclusion_Quality",
                             "RTShadowQuality", "RTReflectionQuality", "RTAOQuality", "RTGIQuality")},
         **{n: _NORMAL[:2] for n in ("RTDynamicQuality", "RTStaticQuality", "RTVehicleQuality", "RTTreeQuality", "RTGrassQuality")},
         "BVHQuality": [("0", "Hoch", "High"), ("1", "Sehr hoch", "Very high")],
         "Shadow_SoftShadows": [("0", "Scharf", "Sharp"), ("1", "Weich", "Soft"), ("2", "Weicher", "Softer"), ("3", "Am weichsten", "Softest")],
         "DoF": [("0", "Aus", "Off"), ("1", "Normal", "Normal"), ("2", "Hoch", "High")],
         "SSAOType": [("0", "Aus", "Off"), ("1", "HBAO", "HBAO"), ("2", "SSDO", "SSDO")],
         "AAType": [("0", "Aus", "Off"), ("1", "FXAA", "FXAA"), ("2", "TAA", "TAA")],
         "ResScalingType": [("0", "Aus", "Off"), ("1", "Feste Skalierung", "Sampling"), ("2", "FSR 1", "FSR 1"), ("3", "FSR 3", "FSR 3"),
                            ("4", "DLSS", "DLSS")],
         "SamplingMode": [(str(i), f"{n} (× {z})", f"{n} (× {z})") for i, (n, z) in enumerate((
             ("1/2", "0.5"), ("2/3", "0.67"), ("3/4", "0.75"), ("5/6", "0.83"), ("5/4", "1.25"), ("3/2", "1.5"), ("7/4", "1.75"),
             ("2/1", "2"), ("5/2", "2.5")))],
         "fsrQuality": [("1", "Ultra-Qualität", "Ultra quality"), ("2", "Qualität", "Quality"), ("3", "Ausgewogen", "Balanced"),
                        ("4", "Leistung", "Performance")],
         "fsr3Quality": _LEISTUNG + [("3", "Volle Auflösung", "Native AA")], "dlssQuality": _LEISTUNG,
         "FrameGenType": [("0", "Aus", "Off"), ("1", "DLSS", "DLSS"), ("2", "FSR 3", "FSR 3")],
         "fsr3FrameGenMode": [("0", "Aus", "Off"), ("1", "An", "On")],
         "ReflexMode": [("0", "Aus", "Off"), ("1", "An", "On"), ("2", "An + Boost", "On + boost")],
         "PresetLevel": [("0", "Eigene", "Custom"), ("1", "Niedrigste", "Lowest"), ("2", "Hoch", "High"), ("3", "Hoch + Raytracing", "High + ray tracing"),
                         ("4", "Sehr hoch", "Very high"), ("5", "Sehr hoch + Raytracing", "Very high + ray tracing"),
                         ("6", "Maximum + Raytracing", "Maximum + ray tracing")],
         "Windowed": [("0", "Vollbild", "Fullscreen"), ("1", "Fenster", "Window"), ("2", "Randloses Fenster", "Borderless window"),
                      ("3", "Randlos Vollbild", "Borderless fullscreen")],
         "AspectRatio": [("0", "Automatisch", "Automatic")] + [(str(i), n, n) for i, n in enumerate(("3:2", "4:3", "5:3", "5:4", "16:9", "16:10", "17:9", "21:9"), 1)],
         "AdapterIndex": [("0", "Erste", "First"), ("1", "Zweite", "Second"), ("2", "Dritte", "Third")],
         "VSync": [("0", "Aus", "Off"), ("1", "An", "On"), ("2", "Halb", "Half")],
         "FrameLimit": [(str(n), str(n) if n else "Ohne Limit", str(n) if n else "No limit") for n in FPS],
         "AnisotropicFiltering": [("0", "Aus", "Off")] + [(str(n), f"{n}x", f"{n}x") for n in (2, 4, 8, 16)],
         "VehicleDamageTextureSize": [(str(n), str(n), str(n)) for n in (128, 256, 512, 1024)],
         "PedOverlayTextureSize": [(str(n), str(n), str(n)) for n in (128, 256, 512, 1024, 2048)],
         "PedOverlayCloseUpTextureSize": [(str(n), str(n), str(n)) for n in (256, 512, 1024, 2048, 4096)]}
# name -> (kleinster, größter Wert, Schritt); Stufen, deren Namen GTAs Datei nicht verrät, bleiben Zahlen
_BEREICH = {"TAA_Quality": (0, 3, 1), "VehicleDamageCacheSize": (10, 200, 10), "HDTextureSwapsPerFrame": (10, 200, 10),
            "maxFileStoreSize": (1024, 131072, 1024), "maxSizeOfStreamingReplay": (128, 4096, 128), "numReplayBlocks": (5, 60, 1),
            "numBytesPerReplayBlock": (1000000, 20000000, 1000000), "VehicleHeadlightDistanceMultiplier": (0, 1, 0.01)}
_ENDE = [("Radius", (0, 512, 1)), ("AngularThreshold", (0, 5, 0.05)), ("BvhDensity", (0, 3, 0.05))]
_NUMMER = ("dlssFrameGenMode", "AdapterIndex", "OutputIndex")
# ändert, wo oder ob GTA ein Bild zeigt: nie ohne Rückfrage
SENSIBEL = {"ScreenWidth", "ScreenHeight", "RefreshRate", "Windowed", "AdapterIndex", "OutputIndex", "AspectRatio", "ResScalingType",
            "FrameGenType", "AAType", "Raytracing_Enabled"}


def wahl(name: str, jetzt: str) -> list:
    """[(Wert, Name)] oder [] – der jetzige Wert ist immer dabei, damit er nie still ersetzt wird."""
    l = [(w, e if _en() else d) for w, d, e in _WAHL.get(name, [])]
    if name == "OutputIndex":
        from Module import gtawindow
        l = [(str(i), f"Monitor {i + 1}") for i in range(len(gtawindow.monitore()))]
    if l and jetzt not in [w for w, _ in l]:
        l.append((jetzt, jetzt))
        if jetzt.isdigit():
            l.sort(key=lambda x: int(x[0]))
    return l


def bereich(name: str, jetzt: str) -> tuple:
    """(kleinster, größter, Schritt) für den Regler; was gerade eingestellt ist, passt immer hinein."""
    komma = "." in jetzt
    b = _BEREICH.get(name) or next((g for e, g in _ENDE if name.endswith(e)), None) or ((0, 1, 0.01) if komma else (0, 3, 1))
    try:
        z = float(jetzt)
    except ValueError:
        return b
    while z > b[1]:
        b = (b[0], b[1] * 2 or 1, b[2])
    return (min(b[0], z), *b[1:])


def stufig(name: str, b: tuple) -> bool:
    """Regler mit „niedrig … hoch“? Nummern ohne klare Richtung bekommen nur ihre Zahlen."""
    return b[2] == 1 and b[1] <= 4 and name not in _NUMMER


class _DEVMODE(ctypes.Structure):
    _fields_ = [("name", ctypes.c_wchar * 32), ("ver", ctypes.c_ushort * 4), ("felder", ctypes.c_ulong), ("lage", ctypes.c_byte * 16),
                ("farbe", ctypes.c_short * 5), ("form", ctypes.c_wchar * 32), ("pixel", ctypes.c_ushort), ("bit", ctypes.c_ulong),
                ("b", ctypes.c_ulong), ("h", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("hz", ctypes.c_ulong), ("rest", ctypes.c_ulong * 8)]


class _GERAET(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("name", ctypes.c_wchar * 32), ("text", ctypes.c_wchar * 128), ("flags", ctypes.c_ulong),
                ("id", ctypes.c_wchar * 128), ("key", ctypes.c_wchar * 128)]


_modi = []


def modi() -> list:
    """[(Breite, Höhe, Hz)], die deine Monitore können (einmal gelesen)."""
    if not _modi:
        u, i = ctypes.windll.user32, 0
        while i < 16:
            g = _GERAET()
            g.cb = ctypes.sizeof(g)
            if not u.EnumDisplayDevicesW(None, i, ctypes.byref(g), 0):
                break
            i += 1
            n, m = 0, _DEVMODE()
            m.ver[2] = ctypes.sizeof(m)
            while g.flags & 1 and u.EnumDisplaySettingsW(g.name, n, ctypes.byref(m)):
                if m.b >= 800 and m.h >= 600 and (m.b, m.h, m.hz) not in _modi:
                    _modi.append((m.b, m.h, m.hz))
                n += 1
        _modi.sort(reverse=True)
    return _modi


def tipp(name: str) -> str:
    h = _N[name][3] if name in _N else ""
    return h.split("/")[1 if _en() else 0] if h else ""
