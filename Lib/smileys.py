"""Wunsch 18.12.: Server-eigene Discord-Emojis (Bilder wie :Topkek_lmao:, :pepelove:) kommen im Spiegel nur als
Name an. Statt „:sad:“ zeigt der Hub ein passendes echtes Smiley – über Stichwörter im Namen, für jeden Server.
Normale Smileys (😆 👍) liefert Discord schon als Zeichen; die bleiben, wie sie sind."""
import re

# Reihenfolge zählt: das erste passende Stichwort gewinnt (spezielle vor allgemeinen)
STICHWOERTER = [
    (("rofl", "lmao", "lmfao", "kek", "topkek", "xd", "lul", "lol", "haha", "laugh", "lach", "joy", "crylaugh", "snort", "giggle", "kekw"), "😂"),
    (("love", "heart", "herz", "liebe", "luv", "hug", "kiss", "kuss", "uwu", "blush"), "🥰"),
    (("cry", "sad", "traurig", "weep", "tear", "pensive", "feelsbad", "sadge", "depress"), "😢"),
    (("angry", "mad", "rage", "wut", "sauer", "triggered", "pout", "grr"), "😠"),
    (("skull", "dead", "tot", "rip", "ded"), "💀"),
    (("fire", "feuer", "lit", "hot"), "🔥"),
    (("clap", "applaus", "bravo"), "👏"),
    (("wave", "hello", "hallo", "hi", "bye", "tschues", "gn", "gm"), "👋"),
    (("thumbsup", "thumbup", "like", "yes", "ja", "ok", "okay", "check", "done", "gg", "nice", "pog", "poggers", "hype"), "👍"),
    (("thumbsdown", "dislike", "no", "nein", "nope"), "👎"),
    (("think", "hmm", "denk", "monkahmm", "sus", "suspicious"), "🤔"),
    (("shock", "wow", "omg", "surprise", "gasp", "monka", "scared", "fear", "angst"), "😱"),
    (("cool", "sunglass", "chad", "ez", "gigachad"), "😎"),
    (("smirk", "evil", "devil", "teufel", "sneaky"), "😏"),
    (("sleep", "tired", "schlaf", "muede", "zzz", "yawn"), "😴"),
    (("party", "tada", "celebrate", "feier", "birthday"), "🥳"),
    (("money", "cash", "geld", "rich", "dollar", "stonks"), "🤑"),
    (("car", "auto", "race"), "🏎️"),
    (("gun", "shoot", "pew"), "🔫"),
    (("cringe", "yikes", "awkward", "grimace"), "😬"),
    (("facepalm", "palm", "bruh"), "🤦"),
    (("shrug", "idk"), "🤷"),
    (("pray", "please", "bitte", "thanks", "danke", "thx"), "🙏"),
    (("eyes", "look", "stare", "watching"), "👀"),
    (("happy", "smile", "glad", "froh", "grin", "pepehappy"), "😄"),
    (("wink", "zwinker"), "😉"),
    (("tongue", "silly", "crazy", "derp", "goofy"), "🤪"),
    (("sick", "ill", "krank", "vomit", "puke"), "🤢"),
    (("muscle", "strong", "flex", "stark"), "💪"),
    (("star", "stern"), "⭐"),
    (("pepe", "frog", "frosch"), "🐸"),
    (("cat", "katze", "kitty"), "🐱"),
    (("dog", "hund", "doge"), "🐶"),
]

# Nur als ganzes Wort – als Teil anderer Wörter zu oft falsch („skill“, „shot“, „total“, „trip“)
NUR_GANZ = {"ill", "hot", "rip", "car", "gun", "lit", "mad", "cat", "tot", "ded", "hi", "gn", "gm", "ok", "no", "ja",
            "ez", "gg", "xd", "lul", "pew", "fear", "like", "yes", "star", "look", "auto", "race", "palm", "done"}

_TEIL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")


def _woerter(name: str) -> list:
    """„Topkek_lmao“ -> [topkek, lmao, topkeklmao]; „PepeLove“ -> [pepe, love, pepelove]."""
    teile = [t.lower() for t in _TEIL.findall(name)]
    return teile + ["".join(teile)]


def smiley(name: str) -> str:
    """„:Topkek_lmao:“ -> „😂“. Kein passendes Stichwort -> der Name bleibt (ohne Doppelpunkte, damit es nicht
    nach kaputtem Text aussieht)."""
    roh = (name or "").strip().strip(":")
    if not roh:
        return name or ""
    woerter = _woerter(roh)
    for stich, zeichen in STICHWOERTER:         # ganze Wörter zuerst („no“ nicht in „nope“), Gefühl vor Figur
        if any(wort in stich for wort in woerter):
            return zeichen
    ganz = woerter[-1]
    for stich, zeichen in STICHWOERTER:         # dann als Teil eines Wortes („sadcat“, „pepelaugh“)
        if any(len(s) >= 3 and s not in NUR_GANZ and s in ganz for s in stich):
            return zeichen
    return f":{roh}:"
