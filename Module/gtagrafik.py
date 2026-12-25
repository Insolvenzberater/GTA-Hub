"""Verständliche Namen für die Werte aus GTAs settings.xml (Seite „GTA-Hotkeys“, Reiter Grafik) – auch für die, die GTA im
Menü nicht zeigt. Nur Namen und kurze Hinweise, die Werte selbst liegen in gtaeinstellungen."""
import re

from Lib import sprache

GRUPPEN = [("bild", "Bild und Fenster", "Image and window"), ("qualitaet", "Qualität", "Quality"),
           ("welt", "Welt und Sichtweite", "World and distance"), ("schatten", "Schatten und Licht", "Shadows and light"),
           ("schaerfe", "Schärfe, DLSS, FSR", "Sharpness, DLSS, FSR"), ("rt", "Raytracing", "Ray tracing"),
           ("system", "System und Aufnahme", "System and recording")]
_T = """ScreenWidth|bild|Breite|Width|
ScreenHeight|bild|Höhe|Height|
RefreshRate|bild|Bildrate (Hz)|Refresh rate (Hz)|
Windowed|bild|Anzeigemodus|Display mode|0 Vollbild, 1 Fenster, 2 randloses Fenster, 3 randlos Vollbild/0 fullscreen, 1 window, 2 borderless window, 3 borderless fullscreen
VSync|bild|VSync|VSync|0 aus, 1 an/0 off, 1 on
FrameLimit|bild|FPS-Limit|FPS limit|
AspectRatio|bild|Seitenverhältnis|Aspect ratio|0 automatisch/0 automatic
AdapterIndex|bild|Grafikkarte|Graphics card|0 ist die erste/0 is the first
OutputIndex|bild|Monitor|Monitor|0 ist der erste/0 is the first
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
AnisotropicFiltering|qualitaet|Anisotrope Filterung|Anisotropic filtering|0, 2, 4, 8 oder 16/0, 2, 4, 8 or 16
MotionBlurStrength|qualitaet|Bewegungsunschärfe|Motion blur|0 aus, 1 voll/0 off, 1 full
DoF|qualitaet|Tiefenunschärfe|Depth of field|
LensFlare_HalfRes|qualitaet|Blendenflecke in halber Auflösung|Lens flares at half resolution|
LensArtefacts_HalfRes|qualitaet|Linseneffekte in halber Auflösung|Lens artefacts at half resolution|
CityDensity|welt|Dichte der Stadt|City density|0 bis 1, weniger spart CPU/0 to 1, less saves CPU
PedVarietyMultiplier|welt|Vielfalt der Passanten|Pedestrian variety|0 bis 1/0 to 1
VehicleVarietyMultiplier|welt|Vielfalt der Fahrzeuge|Vehicle variety|0 bis 1/0 to 1
LodScale|welt|Sichtweite|Draw distance|0 bis 1/0 to 1
MaxLodScale|welt|Erweiterte Sichtweite|Extended distance|0 bis 1, kostet viel CPU/0 to 1, costs a lot of CPU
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
TAA_SharpenIntensity|schaerfe|TAA-Schärfe|TAA sharpness|0 bis 1/0 to 1
ResScalingType|schaerfe|Hochskalierung|Upscaling|
FrameGenType|schaerfe|Zwischenbilder|Frame generation|
dlssQuality|schaerfe|DLSS-Qualität|DLSS quality|
dlssSharpen|schaerfe|DLSS-Schärfe|DLSS sharpness|0 bis 1/0 to 1
fsrQuality|schaerfe|FSR-Qualität|FSR quality|
fsrSharpen|schaerfe|FSR-Schärfe|FSR sharpness|0 bis 1/0 to 1
fsr3Quality|schaerfe|FSR-3-Qualität|FSR 3 quality|
fsr3Sharpen|schaerfe|FSR-3-Schärfe|FSR 3 sharpness|0 bis 1/0 to 1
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
    return sprache.aktiv == "en"


def gruppe_von(bereich: str, name: str) -> str:
    if name in _N:
        return _N[name][0]
    if name.startswith(("RT", "Raytracing", "BVH")):
        return "rt"
    if name.startswith(("Shadow", "Shader")):
        return "schatten"
    if name.startswith(("fsr", "dlss", "TAA", "Sampling")):
        return "schaerfe"
    return {"video": "bild", "graphics": "qualitaet"}.get(bereich, "qualitaet" if bereich == "Presets" else "system")


def text(name: str) -> str:
    """Verständlicher Name; ohne Übersetzung GTAs eigener, in Wörter zerlegt."""
    if name in _N:
        return _N[name][2 if _en() else 1]
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name.replace("_", " "))


def tipp(name: str) -> str:
    h = _N[name][3] if name in _N else ""
    return h.split("/")[1 if _en() else 0] if h else ""
