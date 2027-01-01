"""WAV und MP3 als Zahlen lesen (1.8.7), über den Decoder von Windows (Media Foundation). Ohne Zusatzpaket – gebraucht, um eigene Töne
zu dämpfen, was die normale Wiedergabe von Windows nicht kann."""
import ctypes
import uuid
from ctypes import byref, c_int64, c_ubyte, c_uint32, c_void_p

import numpy as np

AUDIO = 0xFFFFFFFD                                       # „erste Tonspur“
ENDE = 2                                                 # Kennzeichen von ReadSample: Datei zu Ende
SET_GUID, SET_ZAHL, GET_ZAHL = 24, 21, 7                 # Plätze in den COM-Tabellen
TYP_LESEN, TYP_SETZEN, LESEN = 6, 7, 9
PUFFER, SPERREN, FREI = 41, 3, 4


def _guid(text: str):
    return (c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


ART, UNTERART = _guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), _guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
TON, PCM = _guid("73647561-0000-0010-8000-00aa00389b71"), _guid("00000001-0000-0010-8000-00aa00389b71")
RATE, KANAELE = _guid("5faeeae7-0290-4c31-9e8a-c534f68d9dba"), _guid("37e48bf5-645e-4c5b-89de-ada9e29b696a")
BITS = _guid("f2deb57f-40fa-4764-aa33-ed4f2d1ff669")


def _ruf(objekt: c_void_p, platz: int, *werte) -> None:
    tabelle = ctypes.cast(objekt, ctypes.POINTER(ctypes.POINTER(c_void_p)))[0]
    art = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *(type(w) if isinstance(w, ctypes._SimpleCData) else c_void_p for w in werte))
    art(tabelle[platz])(objekt, *(w if isinstance(w, ctypes._SimpleCData) or w is None else ctypes.cast(w, c_void_p) for w in werte))


def _weg(objekt: c_void_p) -> None:
    if objekt:
        tabelle = ctypes.cast(objekt, ctypes.POINTER(ctypes.POINTER(c_void_p)))[0]
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(tabelle[2])(objekt)


def _zahl(typ: c_void_p, was) -> int:
    n = c_uint32()
    _ruf(typ, GET_ZAHL, was, ctypes.pointer(n))
    return n.value


def lesen(pfad: str, max_s: float) -> tuple:
    """(Rate, Samples als float −1…1, Form (Länge, Kanäle)). Wirft OSError, wenn Windows die Datei nicht lesen kann."""
    platt, leser_dll = ctypes.OleDLL("mfplat"), ctypes.OleDLL("mfreadwrite")
    ctypes.windll.ole32.CoInitializeEx(None, 0)
    platt.MFStartup(0x00020070, 0)
    leser, typ, ist = c_void_p(), c_void_p(), c_void_p()
    try:
        leser_dll.MFCreateSourceReaderFromURL(ctypes.c_wchar_p(pfad), None, byref(leser))
        platt.MFCreateMediaType(byref(typ))
        _ruf(typ, SET_GUID, ART, TON)
        _ruf(typ, SET_GUID, UNTERART, PCM)
        _ruf(typ, SET_ZAHL, BITS, c_uint32(16))
        _ruf(leser, TYP_SETZEN, c_uint32(AUDIO), None, typ)
        _ruf(leser, TYP_LESEN, c_uint32(AUDIO), ctypes.pointer(ist))
        rate, kanaele = _zahl(ist, RATE), _zahl(ist, KANAELE)
        stuecke, n = [], 0
        while n < max_s * rate * kanaele * 2:
            stueck, zu_ende = _stueck(leser)
            stuecke.append(stueck)
            n += len(stueck)
            if zu_ende:
                break
        roh = np.frombuffer(b"".join(stuecke), np.int16)
        return rate, roh[:len(roh) // kanaele * kanaele].reshape(-1, kanaele)[:int(max_s * rate)] / 32768
    finally:
        for x in (ist, typ, leser):
            _weg(x)
        platt.MFShutdown()
        ctypes.windll.ole32.CoUninitialize()


def _stueck(leser: c_void_p) -> tuple:
    zeichen, probe, puffer = c_uint32(), c_void_p(), c_void_p()
    _ruf(leser, LESEN, c_uint32(AUDIO), c_uint32(0), ctypes.pointer(c_uint32()), ctypes.pointer(zeichen),
         ctypes.pointer(c_int64()), ctypes.pointer(probe))
    if not probe:
        return b"", bool(zeichen.value & ENDE)
    try:
        _ruf(probe, PUFFER, ctypes.pointer(puffer))
        ort, laenge = c_void_p(), c_uint32()
        _ruf(puffer, SPERREN, ctypes.pointer(ort), None, ctypes.pointer(laenge))
        daten = ctypes.string_at(ort, laenge.value)
        _ruf(puffer, FREI)
        return daten, bool(zeichen.value & ENDE)
    finally:
        _weg(puffer)
        _weg(probe)
