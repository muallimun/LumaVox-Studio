#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0 — Faz 3) — Dil Fonetik Adaptörü, Çok Dilli Örnek Kataloğu
ve Küresel TTS Model / NVIDIA CUDA Uyumluluk Kayıt Defteri
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.arabic_phonetics import (
    arapca_akustik_metin_hazirla,
    uzun_metni_cumlelere_bol,
)

SUPPORTED_TTS_LANGUAGES: List[Dict[str, Any]] = [
    {"code": "ar", "label": "🇸🇦 العربية — Arabic", "rtl": True, "arabic_tools": True, "xtts": "ar", "kokoro": None},
    {"code": "en", "label": "🇬🇧 English", "rtl": False, "arabic_tools": False, "xtts": "en", "kokoro": "a"},
    {"code": "tr", "label": "🇹🇷 Türkçe — Turkish", "rtl": False, "arabic_tools": False, "xtts": "tr", "kokoro": None},
    {"code": "es", "label": "🇪🇸 Español — Spanish", "rtl": False, "arabic_tools": False, "xtts": "es", "kokoro": "e"},
    {"code": "fa", "label": "🇮🇷 فارسی — Persian", "rtl": True, "arabic_tools": False, "xtts": None, "kokoro": None},
    {"code": "fr", "label": "🇫🇷 Français — French", "rtl": False, "arabic_tools": False, "xtts": "fr", "kokoro": "f"},
    {"code": "de", "label": "🇩🇪 Deutsch — German", "rtl": False, "arabic_tools": False, "xtts": "de", "kokoro": None},
]

TTS_LANG_MAP: Dict[str, Dict[str, Any]] = {item["code"]: item for item in SUPPORTED_TTS_LANGUAGES}


def sentez_dili_bilgisi(dil_kodu: str) -> Dict[str, Any]:
    kod = str(dil_kodu or "ar").strip().lower()
    return TTS_LANG_MAP.get(kod, TTS_LANG_MAP["ar"])


def sentez_dili_rtl_mi(dil_kodu: str) -> bool:
    return bool(sentez_dili_bilgisi(dil_kodu).get("rtl", False))


def sentez_dili_arapca_mi(dil_kodu: str) -> bool:
    return str(dil_kodu or "ar").strip().lower() == "ar"


MULTILINGUAL_EDGE_VOICES: Dict[str, Dict[str, Dict[str, str]]] = {
    "ar": {
        "ref_erkek_1":       {"voice": "ar-SA-HamedNeural",   "pitch": "+0Hz", "rate": "-3%"},
        "ref_erkek_2":       {"voice": "ar-EG-ShakirNeural",  "pitch": "+0Hz", "rate": "-2%"},
        "ref_kadin_1":       {"voice": "ar-SA-ZariyahNeural", "pitch": "+0Hz", "rate": "-3%"},
        "ref_kadin_2":       {"voice": "ar-EG-SalmaNeural",   "pitch": "+0Hz", "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "ar-EG-SalmaNeural",   "pitch": "+5Hz", "rate": "+2%"},
        "ref_erkek_cocuk_2": {"voice": "ar-SA-ZariyahNeural", "pitch": "+3Hz", "rate": "+1%"},
        "ref_kiz_cocuk_1":   {"voice": "ar-EG-SalmaNeural",   "pitch": "+6Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "ar-SA-ZariyahNeural", "pitch": "+4Hz", "rate": "+1%"},
    },
    "en": {
        "ref_erkek_1":       {"voice": "en-US-AndrewMultilingualNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "en-GB-RyanNeural",               "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_1":       {"voice": "en-US-AvaMultilingualNeural",    "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "en-GB-SoniaNeural",              "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_1": {"voice": "en-US-AnaNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_2": {"voice": "en-US-BrianMultilingualNeural",  "pitch": "+0Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "en-US-AnaNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_kiz_cocuk_2":   {"voice": "en-GB-MaisieNeural",             "pitch": "+0Hz", "rate": "+0%"},
    },
    "tr": {
        "ref_erkek_1":       {"voice": "tr-TR-AhmetNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "tr-TR-AhmetNeural", "pitch": "-2Hz", "rate": "-2%"},
        "ref_kadin_1":       {"voice": "tr-TR-EmelNeural",  "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "tr-TR-EmelNeural",  "pitch": "-2Hz", "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "tr-TR-EmelNeural",  "pitch": "+4Hz", "rate": "+2%"},
        "ref_erkek_cocuk_2": {"voice": "tr-TR-AhmetNeural", "pitch": "+4Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "tr-TR-EmelNeural",  "pitch": "+6Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "tr-TR-EmelNeural",  "pitch": "+3Hz", "rate": "+1%"},
    },
    "es": {
        "ref_erkek_1":       {"voice": "es-ES-AlvaroNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "es-MX-JorgeNeural",  "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_1":       {"voice": "es-ES-ElviraNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "es-MX-DaliaNeural",  "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_1": {"voice": "es-MX-MarinaNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_2": {"voice": "es-ES-ElviraNeural", "pitch": "+4Hz", "rate": "+1%"},
        "ref_kiz_cocuk_1":   {"voice": "es-MX-MarinaNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_kiz_cocuk_2":   {"voice": "es-MX-DaliaNeural",  "pitch": "+4Hz", "rate": "+1%"},
    },
    "fa": {
        "ref_erkek_1":       {"voice": "fa-IR-FaridNeural",  "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "fa-IR-FaridNeural",  "pitch": "-2Hz", "rate": "-2%"},
        "ref_kadin_1":       {"voice": "fa-IR-DilaraNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "fa-IR-DilaraNeural", "pitch": "-2Hz", "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "fa-IR-DilaraNeural", "pitch": "+4Hz", "rate": "+2%"},
        "ref_erkek_cocuk_2": {"voice": "fa-IR-FaridNeural",  "pitch": "+4Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "fa-IR-DilaraNeural", "pitch": "+6Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "fa-IR-DilaraNeural", "pitch": "+3Hz", "rate": "+1%"},
    },
    "fr": {
        "ref_erkek_1":       {"voice": "fr-FR-HenriNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "fr-FR-RemyMultilingualNeural",     "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_1":       {"voice": "fr-FR-DeniseNeural",               "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "fr-FR-VivienneMultilingualNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_1": {"voice": "fr-FR-EloiseNeural",               "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_2": {"voice": "fr-FR-RemyMultilingualNeural",     "pitch": "+3Hz", "rate": "+1%"},
        "ref_kiz_cocuk_1":   {"voice": "fr-FR-EloiseNeural",               "pitch": "+0Hz", "rate": "+0%"},
        "ref_kiz_cocuk_2":   {"voice": "fr-FR-VivienneMultilingualNeural", "pitch": "+3Hz", "rate": "+1%"},
    },
    "de": {
        "ref_erkek_1":       {"voice": "de-DE-ConradNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_2":       {"voice": "de-DE-FlorianMultilingualNeural",   "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_1":       {"voice": "de-DE-KatjaNeural",                 "pitch": "+0Hz", "rate": "+0%"},
        "ref_kadin_2":       {"voice": "de-DE-SeraphinaMultilingualNeural", "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_1": {"voice": "de-DE-GiselaNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_erkek_cocuk_2": {"voice": "de-DE-FlorianMultilingualNeural",   "pitch": "+3Hz", "rate": "+1%"},
        "ref_kiz_cocuk_1":   {"voice": "de-DE-GiselaNeural",                "pitch": "+0Hz", "rate": "+0%"},
        "ref_kiz_cocuk_2":   {"voice": "de-DE-SeraphinaMultilingualNeural", "pitch": "+3Hz", "rate": "+1%"},
    },
}

def edge_ses_sec(dil_kodu: str, rol_anahtari: str) -> Dict[str, str]:
    dil = str(dil_kodu or "ar").strip().lower()
    harita = MULTILINGUAL_EDGE_VOICES.get(dil, MULTILINGUAL_EDGE_VOICES["en"])
    return harita.get(rol_anahtari, harita["ref_erkek_1"])


_ABBREV_RULES: Dict[str, List[Tuple[str, str]]] = {
    "en": [
        (r"\bDr\.", "Doctor"),
        (r"\bProf\.", "Professor"),
        (r"\bMr\.", "Mister"),
        (r"\bMrs\.", "Missus"),
        (r"\bMs\.", "Ms"),
        (r"\be\.g\.", "for example"),
        (r"\bi\.e\.", "that is"),
        (r"\b(\d+)\s*kHz\b", r"\1 kilohertz"),
        (r"\b(\d+)\s*Hz\b", r"\1 hertz"),
        (r"\b(\d+)\s*%", r"\1 percent"),
    ],
    "tr": [
        (r"\bDr\.", "Doktor"),
        (r"\bProf\.", "Profesör"),
        (r"\bDoç\.", "Doçent"),
        (r"\bAv\.", "Avukat"),
        (r"\bvb\.", "ve benzeri"),
        (r"\bvs\.", "vesaire"),
        (r"\bÖrn\.", "Örneğin"),
        (r"\b(\d+)\s*kHz\b", r"\1 kilohertz"),
        (r"\b(\d+)\s*Hz\b", r"\1 hertz"),
        (r"%\s*(\d+)", r"yüzde \1"),
    ],
    "es": [
        (r"\bDr\.", "Doctor"),
        (r"\bDra\.", "Doctora"),
        (r"\bProf\.", "Profesor"),
        (r"\bSr\.", "Señor"),
        (r"\bSra\.", "Señora"),
        (r"\b(\d+)\s*kHz\b", r"\1 kilohercios"),
        (r"\b(\d+)\s*%", r"\1 por ciento"),
    ],
    "fr": [
        (r"\bDr\.", "Docteur"),
        (r"\bProf\.", "Professeur"),
        (r"\bM\.", "Monsieur"),
        (r"\bMme\.", "Madame"),
        (r"\b(\d+)\s*%", r"\1 pour cent"),
    ],
    "de": [
        (r"\bDr\.", "Doktor"),
        (r"\bProf\.", "Professor"),
        (r"\bz\.B\.", "zum Beispiel"),
        (r"\b(\d+)\s*%", r"\1 Prozent"),
    ],
    "fa": [
        (r"ك", "ک"),
        (r"ي", "ی"),
        (r"\b(\d+)\s*%", r"\1 درصد"),
    ],
}


_COK_DILLI_TEK_HARF_OKUNUS: Dict[str, Dict[str, str]] = {
    "tr": {
        "A": "A", "B": "Be", "C": "Ce", "Ç": "Çe", "D": "De", "E": "E", "F": "Fe",
        "G": "Ge", "Ğ": "Yumuşak ge", "H": "He", "I": "I", "İ": "İ", "J": "Je", "K": "Ke",
        "L": "Le", "M": "Me", "N": "Ne", "O": "O", "Ö": "Ö", "P": "Pe", "R": "Re",
        "S": "Se", "Ş": "Şe", "T": "Te", "U": "U", "Ü": "Ü", "V": "Ve", "Y": "Ye", "Z": "Ze",
        "Q": "Kü", "W": "Dabulyu", "X": "İks",
    },
    "en": {
        "A": "Ay", "B": "Bee", "C": "See", "D": "Dee", "E": "Ee", "F": "Eff", "G": "Jee",
        "H": "Aitch", "I": "Eye", "J": "Jay", "K": "Kay", "L": "Ell", "M": "Emm", "N": "Enn",
        "O": "Oh", "P": "Pee", "Q": "Cue", "R": "Arr", "S": "Ess", "T": "Tee", "U": "You",
        "V": "Vee", "W": "Double-u", "X": "Ex", "Y": "Why", "Z": "Zee",
    },
    "es": {
        "A": "A", "B": "Be", "C": "Ce", "D": "De", "E": "E", "F": "Efe", "G": "Ge",
        "H": "Hache", "I": "I", "J": "Jota", "K": "Ka", "L": "Ele", "M": "Eme", "N": "Ene",
        "Ñ": "Eñe", "O": "O", "P": "Pe", "Q": "Cu", "R": "Erre", "S": "Ese", "T": "Te",
        "U": "U", "V": "Uve", "W": "Uve doble", "X": "Equis", "Y": "Ye", "Z": "Zeta",
    },
    "fa": {
        "ا": "الف", "آ": "آ", "ب": "بِ", "پ": "پِ", "ت": "تِ", "ث": "ثِ", "ج": "جیم",
        "چ": "چِ", "ح": "حِ", "خ": "خِ", "د": "دال", "ذ": "ذال", "ر": "رِ", "ز": "زِ",
        "ژ": "ژِ", "س": "سین", "ش": "شین", "ص": "صاد", "ض": "ضاد", "ط": "طا", "ظ": "ظا",
        "ع": "عین", "غ": "غین", "ف": "فِ", "ق": "قاف", "ک": "کاف", "ك": "کاف", "گ": "گاف",
        "ل": "لام", "م": "میم", "ن": "نون", "و": "واو", "ه": "هِ", "ی": "یِ", "ي": "یِ",
    },
    "fr": {
        "A": "A", "B": "Bé", "C": "Cé", "D": "Dé", "E": "E", "F": "Effe", "G": "Gé",
        "H": "Ache", "I": "I", "J": "Ji", "K": "Ka", "L": "Elle", "M": "Emme", "N": "Enne",
        "O": "O", "P": "Pé", "Q": "Qu", "R": "Erre", "S": "Esse", "T": "Té", "U": "U",
        "V": "Vé", "W": "Double vé", "X": "Ixe", "Y": "I grec", "Z": "Zède",
    },
    "de": {
        "A": "A", "B": "Be", "C": "Ce", "D": "De", "E": "E", "F": "Eff", "G": "Ge",
        "H": "Ha", "I": "I", "J": "Jot", "K": "Ka", "L": "Ell", "M": "Emm", "N": "Enn",
        "O": "O", "P": "Pe", "Q": "Ku", "R": "Err", "S": "Ess", "T": "Te", "U": "U",
        "V": "Fau", "W": "We", "X": "Iks", "Y": "Ypsilon", "Z": "Zett",
        "Ä": "Ä", "Ö": "Ö", "Ü": "Ü", "ß": "Eszett",
    },
}


def dil_akustik_metin_hazirla(
    metin: str,
    dil_kodu: str = "ar",
    kelime_turu: str = "genel",
    hikmetli_durak_ekle: bool = False,
    ara_parca_mi: bool = False,
) -> str:
    ham = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not ham:
        return ""
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return arapca_akustik_metin_hazirla(ham, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli_durak_ekle, ara_parca_mi=ara_parca_mi)
    _yaln_h = re.sub(r"^[\s«\"'()]+|[\s.,!?;:،؛؟…»\"'()]+$", "", ham)
    if len(_yaln_h) == 1 and _yaln_h != 'ß':
        _ust_h = _yaln_h.replace("i", "İ").replace("ı", "I").upper() if dil == "tr" else _yaln_h.upper()
        _ok_h = _COK_DILLI_TEK_HARF_OKUNUS.get(dil, {}).get(_ust_h) or _COK_DILLI_TEK_HARF_OKUNUS.get(dil, {}).get(_yaln_h)
        if _ok_h:
            return f"{_ok_h}{chr(44) if ara_parca_mi else chr(46)}"
    elif _yaln_h == 'ß' and dil == 'de':
        return f"Eszett{chr(44) if ara_parca_mi else chr(46)}"

    temiz = re.sub(r"[ \t]+", " ", ham)
    for desen, karsilik in _ABBREV_RULES.get(dil, []):
        temiz = re.sub(desen, karsilik, temiz)
    if hikmetli_durak_ekle:
        if dil == "fa":
            temiz = re.sub(r"\s+(و|اما|ولی)\s+", r"، \1 ", temiz)
        elif dil == "tr":
            temiz = re.sub(r"\s+(ve|fakat|ancak)\s+", r", \1 ", temiz)
        elif dil == "en":
            temiz = re.sub(r"\s+(and|but|however)\s+", r", \1 ", temiz)
    temiz = re.sub(r"\s+([.,!?;:،؛؟])", r"\1", temiz).strip()
    if ara_parca_mi:
        if not re.search(r"[.!?؟…,;،؛]$", temiz):
            temiz += ","
    temiz = re.sub(r"([!?؟…])\s*\.+$", r"\1", temiz)
    if not ara_parca_mi and not re.search(r"[.!?؟…]$", temiz):
        temiz += "."
    return temiz


_CLAUSE_CONJUNCTIONS = {
    "tr": {"ve", "ama", "fakat", "ancak", "lakin", "çünkü", "veya", "ya", "hem", "ile", "ki", "oysa", "hatta"},
    "en": {"and", "but", "because", "while", "although", "though", "or", "yet", "so", "whereas", "which", "that"},
    "es": {"y", "e", "pero", "porque", "aunque", "mientras", "o", "sino", "cuando", "donde"},
    "fa": {"و", "اما", "ولی", "زیرا", "چون", "اگرچه", "یا", "که", "بنابراین"},
    "fr": {"et", "mais", "parce", "puisque", "quoique", "ou", "donc", "car", "lorsque"},
    "de": {"und", "aber", "weil", "obwohl", "während", "oder", "denn", "sodass", "wenn"},
}


def dil_cumlelere_bol(metin: str, dil_kodu: str = "ar", maks_kelime: int = 22) -> List[str]:
    ham = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not ham:
        return []
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return uzun_metni_cumlelere_bol(ham, maks_kelime=maks_kelime)

    _etiket_sakla: List[str] = []
    def _etk_mask(m: re.Match) -> str:
        _etiket_sakla.append(m.group(0))
        return f"__LVTAG{len(_etiket_sakla) - 1}__"
    korunan_etk = re.sub(
        r"\[\[[^\[\]]+\]\]|\[(slow|fast|emphasis|spell|yavas|yavaş|hizli|hızlı|vurgu|harf)\].*?\[/\1\]|\[[^\[\]]+\]",
        _etk_mask, ham, flags=re.IGNORECASE | re.DOTALL,
    )
    korunan = re.sub(r"\b(Dr|Prof|Mr|Mrs|Ms|Sr|Sra|Doç|Av|vb|vs|Örn)\.", r"\1<DOT>", korunan_etk)
    baglaclar = _CLAUSE_CONJUNCTIONS.get(dil, _CLAUSE_CONJUNCTIONS["en"])
    satirlar: List[str] = []

    for blok in re.split(r"[\r\n]+", korunan):
        blok = blok.strip()
        if not blok:
            continue
        for p in re.split(r"(?<=[.!?؟])\s+", blok):
            p_temiz = p.replace("<DOT>", ".").strip()
            if not p_temiz:
                continue
            kelimeler = p_temiz.split()
            if len(kelimeler) <= maks_kelime + 4:
                satirlar.append(p_temiz)
                continue

            bas = 0
            n = len(kelimeler)
            while bas < n:
                if (n - bas) <= maks_kelime + 4:
                    satirlar.append(" ".join(kelimeler[bas:]))
                    break

                alt_sinir = bas + max(6, maks_kelime // 2)
                ust_sinir = min(n - 5, bas + maks_kelime)
                kesim = -1

                for i in range(ust_sinir, alt_sinir - 1, -1):
                    if kelimeler[i - 1].endswith((",", "،", ";", "؛", ":", "—")):
                        kesim = i
                        break

                if kesim == -1:
                    for i in range(ust_sinir, alt_sinir - 1, -1):
                        temiz_k = kelimeler[i].strip(".,!?;:،؛؟()\"").lower()
                        if temiz_k in baglaclar:
                            kesim = i
                            break

                if kesim == -1:
                    kesim = ust_sinir

                parca = " ".join(kelimeler[bas:kesim]).rstrip(",،;؛ ")
                if not re.search(r"[.!?؟,;،؛]$", parca):
                    parca += ","
                satirlar.append(parca)
                bas = kesim

    return [
        re.sub(r"__LVTAG(\d+)__", lambda m: _etiket_sakla[int(m.group(1))], s)
        for s in satirlar
    ]


MULTILINGUAL_SAMPLES: Dict[str, Dict[str, str]] = {
    "ar": {
        "tek_kelime": "مَدْرَسَةٌ",
        "cumle": "أُمِّي مُعَلِّمَةٌ نَشِيطَةٌ تُحِبُّ عَمَلَهَا كَثِيرًا.",
        "atasozu": "مَنْ جَدَّ وَجَدَ، وَمَنْ زَرَعَ حَصَدَ.",
        "diyalog": "السَّلَامُ عَلَيْكُمْ يَا أَحْمَدُ، كَيْفَ حَالُكَ الْيَوْمَ؟",
        "uzun_metin": "اَلْعِلْمُ نُورٌ سَاطِعٌ يُضِيءُ طَرِيقَ الْإِنْسَانِ فِي الْحَيَاةِ، [pause 450ms] وَ[emphasis]الْقِرَاءَةُ الْمُتَأَنِّيَةُ كُلَّ يَوْمٍ[/emphasis] تَفْتَحُ لَنَا أَبْوَابَ الْحِكْمَةِ وَالْفَهْمِ الْعَمِيقِ. [pause 600ms] وَفِي اسْتُودْيُو [[لُومَا فُوكْس]] الصَّوْتِيِّ، [pause 350ms] [slow]تَخْرُجُ الْحُرُوفُ وَالْكَلِمَاتُ بِمَخَارِجَ وَاضِحَةٍ وَأَدَاءٍ طَبِيعِيٍّ،[/slow] [pause 450ms] فَيَصِلُ الْمَعْنَى إِلَى الْمُسْتَمِعِ بِكُلِّ يُسْرٍ وَجَمَالٍ.",
    },
    "en": {
        "tek_kelime": "Inspiration",
        "cumle": "Welcome to LumaVox Studio, where natural neural voices bring every story and lesson to life.",
        "atasozu": "Knowledge is a light that guides the human mind through every challenge.",
        "diyalog": "Good morning! Are you ready to record today's interactive studio session?",
        "uzun_metin": "In educational storytelling, [emphasis]clear articulation and natural breathing pauses[/emphasis] keep every listener deeply engaged. [pause 450ms] With [[Luma-Vox]] Studio, [pause 350ms] [slow]important concepts are delivered at a calm and steady pace[/slow] so students absorb every detail. [pause 550ms] Balanced studio mastering ensures each lesson sounds warm, crisp, and natural.",
    },
    "tr": {
        "tek_kelime": "Bilgelik",
        "cumle": "LumaVox Stüdyo ile doğal, akıcı ve duygulu yapay zeka seslendirmeleri saniyeler içinde hazırlanır.",
        "atasozu": "Bilgi insanın yolunu aydınlatan en güçlü ışıktır.",
        "diyalog": "Günaydın! Bugünkü çok dilli seslendirme stüdyo kaydına hazır mısın?",
        "uzun_metin": "Etkili bir eğitim seslendirmesinde [emphasis]doğru vurgu ve doğal nefes durakları[/emphasis] dinleyicinin dikkatini her an canlı tutar. [pause 450ms] [[Luma-Voks]] Stüdyo ile hazırlanan ders içeriklerinde, [pause 350ms] [slow]önemli kavramları tane tane ve anlaşılır bir tempoyla[/slow] öne çıkarabilirsiniz. [pause 550ms] Böylece her cümle stüdyo berraklığında, dengeli ve samimi bir anlatıma kavuşur.",
    },
    "es": {
        "tek_kelime": "Sabiduría",
        "cumle": "Bienvenido a LumaVox Studio, donde las voces neuronales dan vida a cada historia y lección.",
        "atasozu": "El conocimiento es una luz que ilumina el camino de la vida.",
        "diyalog": "¡Buenos días! ¿Estás listo para grabar la sesión interactiva de hoy?",
        "uzun_metin": "En una narración educativa, [emphasis]la claridad vocal y las pausas naturales[/emphasis] despiertan el interés de cada estudiante. [pause 450ms] Con [[Luma-Vox]] Studio, [pause 350ms] [slow]las ideas principales se pronuncian con calma y precisión[/slow] para facilitar el aprendizaje. [pause 550ms] Así, cada grabación mantiene una sonoridad limpia, cálida y equilibrada.",
    },
    "fa": {
        "tek_kelime": "دانایی",
        "cumle": "به استودیو لوما واکس خوش آمدید؛ جایی که صداهای عصبی طبیعی به هر درس و داستان جان می‌بخشند.",
        "atasozu": "دانش نوری است که مسیر زندگی انسان را روشن می‌سازد.",
        "diyalog": "سلام و صبح بخیر! آیا برای ضبط گفت‌وگوی امروز آماده هستید؟",
        "uzun_metin": "در گویندگی آموزشی، [emphasis]ادای روشن واژه‌ها و مکث‌های طبیعی تنفسی[/emphasis] توجه شنونده را همواره زنده نگه می‌دارد. [pause 450ms] در استودیو [[لوما-واکس]]، [pause 350ms] [slow]مفاهیم کلیدی با آرامش و شمرده‌خوانی دقیق[/slow] بیان می‌شوند تا یادگیری عمیق‌تر گردد. [pause 550ms] به‌این‌ترتیب، هر جمله با کیفیتی شفاف، گرم و متوازن شنیده خواهد شد.",
    },
    "fr": {
        "tek_kelime": "Sagesse",
        "cumle": "Bienvenue dans LumaVox Studio, où les voix neuronales naturelles donnent vie à chaque récit.",
        "atasozu": "Le savoir est une lumière qui éclaire le chemin de l'humanité.",
        "diyalog": "Bonjour ! Êtes-vous prêt pour l'enregistrement d'aujourd'hui ?",
        "uzun_metin": "Dans une narration pédagogique, [emphasis]une diction claire et des pauses naturelles[/emphasis] captivent immédiatement l'attention. [pause 450ms] Grâce à [[Luma-Vox]] Studio, [pause 350ms] [slow]les notions essentielles sont présentées avec calme et précision[/slow] pour favoriser la mémorisation. [pause 550ms] Chaque phrase conserve ainsi une sonorité fluide, chaleureuse et équilibrée.",
    },
    "de": {
        "tek_kelime": "Weisheit",
        "cumle": "Willkommen bei LumaVox Studio, wo natürliche neuronale Stimmen jede Geschichte lebendig machen.",
        "atasozu": "Wissen ist ein Licht, das den Weg durch das Leben erhellt.",
        "diyalog": "Guten Morgen! Bist du bereit für die heutige Studioaufnahme?",
        "uzun_metin": "Bei lehrreichen Sprachaufnahmen sorgen [emphasis]klare Aussprache und natürliche Atempausen[/emphasis] für höchste Aufmerksamkeit. [pause 450ms] Mit [[Luma-Vox]] Studio lassen sich [pause 350ms] [slow]wichtige Kernaussagen ruhig und deutlich hervorheben,[/slow] damit jedes Detail verständlich bleibt. [pause 550ms] So klingt jeder Abschnitt ausgewogen, lebendig und angenehm natürlich.",
    },
}


def dil_ornek_metin_getir(dil_kodu: str, mod_kodu: str = "cumle") -> str:
    dil = str(dil_kodu or "ar").strip().lower()
    havuz = MULTILINGUAL_SAMPLES.get(dil, MULTILINGUAL_SAMPLES["en"])
    return havuz.get(mod_kodu, havuz["cumle"])


def _ornek_karsilastirma_normallestir(metin: str) -> str:
    s = str(metin or "").replace("\u200f", "").replace("\u200e", "")
    s = s.replace('"', " ").replace("'", " ")
    s = re.sub(r"\[\[([^\[\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[[^\[\]]*\]", " ", s)
    s = re.sub(r"[\u0640\u064B-\u065F\u0670]", "", s)
    s = re.sub(r"[.,!?;:،؛؟…«»()\-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def varsayilan_ornek_metin_mi(metin: str) -> bool:
    temiz = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not temiz:
        return True
    norm_girdi = _ornek_karsilastirma_normallestir(temiz)
    if not norm_girdi:
        return True
    for havuz in MULTILINGUAL_SAMPLES.values():
        for ornek in havuz.values():
            if temiz == ornek or norm_girdi == _ornek_karsilastirma_normallestir(ornek):
                return True
    return False

GLOBAL_ENGINE_IDS = (
    "SPARK_ARABIC",
    "OMNIVOICE_DESIGN",
    "FAST_DIRECT_TTS",
    "XTTS_STUDIO",
    "CHATTERBOX_MULTI",
    "KOKORO_82M",
    "MMS_TTS_FA",
)

GLOBAL_MODEL_SPECS: List[Dict[str, Any]] = [
    {
        "kod": "SPARK_ARABIC",
        "license_key": "fazc.lic_apache2",
        "license_color": "#059669",
        "title_key": "wizard.1_ibrahimsalah_arabic_tts_spark",
        "badge_key": "phase3.badge_nvidia_ar",
        "badge_color": "#10b981",
        "req_key": "phase3.req_nvidia_4gb",
        "purpose_key": "wizard.8_studyo_karakterini_veya_ozel",
        "desc_key": "wizard.referans_ses_ile_referans_arapca",
        "tooltip_key": "wizard.onerilen_ana_studyo_motoru_harekeli",
        "langs": ["ar"],
        "langs_badge": "🇸🇦 AR (Classical & MSA)",
        "min_vram_gb": 4.0,
        "nvidia_recommended": True,
        "cpu_friendly": False,
        "cloud": False,
        "hf_repo": "IbrahimSalah/Arabic-TTS-Spark",
        "import_check": "transformers",
        "pip_paketler": ["transformers==4.48.3", "accelerate==1.2.1", "huggingface_hub", "einops", "einx", "omegaconf", "soxr"],
    },
    {
        "kod": "OMNIVOICE_DESIGN",
        "title_key": "fazc.model_omnivoice_title",
        "badge_key": "fazc.badge_voice_design",
        "badge_color": "#db2777",
        "req_key": "fazc.req_nvidia_3gb_or_cpu",
        "purpose_key": "fazc.model_omnivoice_purpose",
        "desc_key": "fazc.model_omnivoice_desc",
        "tooltip_key": "fazc.model_omnivoice_tip",
        "license_key": "fazc.lic_nc_research",
        "license_color": "#f59e0b",
        "langs": ["ar", "en", "tr", "es", "fa", "fr", "de"],
        "langs_badge": "🌐 600+ Languages (Zero-Ref Voice Design & Clone)",
        "min_vram_gb": 2.5,
        "nvidia_recommended": True,
        "cpu_friendly": True,
        "cloud": False,
        "hf_repo": "k2-fsa/OmniVoice",
        "import_check": "omnivoice_sidecar",
        "pip_paketler": ["omnivoice"],
    },
    {
        "kod": "CHATTERBOX_MULTI",
        "license_key": "fazc.lic_mit_commercial",
        "license_color": "#059669",
        "title_key": "phase3.model_chatterbox_title",
        "badge_key": "phase3.badge_emotion_nvidia",
        "badge_color": "#7c3aed",
        "req_key": "phase3.req_nvidia_8gb",
        "purpose_key": "phase3.model_chatterbox_purpose",
        "desc_key": "phase3.model_chatterbox_desc",
        "tooltip_key": "phase3.model_chatterbox_tip",
        "langs": ["en", "tr", "ar", "es", "fr", "de"],
        "langs_badge": "🌍 23 Languages (EN/TR/AR/ES/FR/DE)",
        "min_vram_gb": 8.0,
        "nvidia_recommended": True,
        "cpu_friendly": False,
        "cloud": False,
        "hf_repo": "ResembleAI/chatterbox",
        "import_check": "chatterbox",
        "pip_paketler": ["chatterbox-tts"],
    },
    {
        "kod": "XTTS_STUDIO",
        "license_key": "fazc.lic_cpml_nc",
        "license_color": "#d97706",
        "title_key": "wizard.3_coqui_xtts_v2_studio",
        "badge_key": "phase3.badge_multilingual_clone",
        "badge_color": "#f59e0b",
        "req_key": "phase3.req_nvidia_4gb",
        "purpose_key": "phase3.model_xtts_purpose",
        "desc_key": "wizard.17_dili_destekleyen_genel_amacli",
        "tooltip_key": "wizard.gercekci_kalite_notu_coqui_xtts",
        "langs": ["en", "tr", "ar", "es", "fr", "de"],
        "langs_badge": "🌍 17 Languages (EN/TR/AR/ES/FR/DE)",
        "min_vram_gb": 4.0,
        "nvidia_recommended": True,
        "cpu_friendly": False,
        "cloud": False,
        "hf_repo": "tts_models/multilingual/multi-dataset/xtts_v2",
        "import_check": "TTS",
        "pip_paketler": ["coqui-tts", "transformers==4.48.3", "accelerate==1.2.1", "six"],
    },
    {
        "kod": "KOKORO_82M",
        "license_key": "fazc.lic_apache2",
        "license_color": "#059669",
        "title_key": "phase3.model_kokoro_title",
        "badge_key": "phase3.badge_cpu_fast",
        "badge_color": "#0ea5e9",
        "req_key": "phase3.req_cpu_or_nvidia",
        "purpose_key": "phase3.model_kokoro_purpose",
        "desc_key": "phase3.model_kokoro_desc",
        "tooltip_key": "phase3.model_kokoro_tip",
        "langs": ["en", "es", "fr"],
        "langs_badge": "⚡ EN / ES / FR / IT / JA / ZH",
        "min_vram_gb": 0.0,
        "nvidia_recommended": False,
        "cpu_friendly": True,
        "cloud": False,
        "hf_repo": "hexgrad/Kokoro-82M",
        "import_check": "kokoro",
        "pip_paketler": ["kokoro>=0.9.2", "soundfile"],
    },
    {
        "kod": "MMS_TTS_FA",
        "license_key": "fazc.lic_nc_research",
        "license_color": "#d97706",
        "title_key": "phase3.model_mms_fa_title",
        "badge_key": "phase3.badge_offline_fa",
        "badge_color": "#0d9488",
        "req_key": "phase3.req_cpu_or_nvidia",
        "purpose_key": "phase3.model_mms_fa_purpose",
        "desc_key": "phase3.model_mms_fa_desc",
        "tooltip_key": "phase3.model_mms_fa_tip",
        "langs": ["fa"],
        "langs_badge": "🇮🇷 فارسی — Persian (Offline VITS)",
        "min_vram_gb": 0.0,
        "nvidia_recommended": False,
        "cpu_friendly": True,
        "cloud": False,
        "hf_repo": "facebook/mms-tts-fas",
        "import_check": "transformers",
        "pip_paketler": ["transformers==4.48.3", "huggingface_hub"],
    },
    {
        "kod": "FAST_DIRECT_TTS",
        "license_key": "fazc.lic_cloud_tos",
        "license_color": "#0284c7",
        "title_key": "wizard.2_hizli_direkt_neural_tts",
        "badge_key": "wizard.cevrimici_hizli_servis_internet_gerekir",
        "badge_color": "#0284c7",
        "req_key": "wizard.internet_baglantisi_ekran_karti_vram",
        "purpose_key": "phase3.model_edge_purpose",
        "desc_key": "wizard.yerel_gpu_modeli_yuklemeden_microsoft",
        "tooltip_key": "wizard.hizli_direkt_neural_tts_internet",
        "langs": ["ar", "en", "tr", "es", "fa", "fr", "de"],
        "langs_badge": "☁️ 100+ Languages (All UI & TTS Languages)",
        "min_vram_gb": 0.0,
        "nvidia_recommended": False,
        "cpu_friendly": True,
        "cloud": True,
        "hf_repo": "edge-tts",
        "import_check": "edge_tts",
        "pip_paketler": ["edge-tts"],
    },
]


def model_yerelde_hazir_mi(model_kod: str) -> bool:
    if model_kod == "OMNIVOICE_DESIGN":
        from core.omnivoice_sidecar import omnivoice_kurulu_mu
        return omnivoice_kurulu_mu()
    spec = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == model_kod), None)
    if not spec:
        return False
    imp = spec.get("import_check", "")
    if not imp or importlib.util.find_spec(imp) is None:
        return False
    if model_kod == "SPARK_ARABIC":
        hf_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--IbrahimSalah--Arabic-TTS-Spark"
        return hf_dir.exists()
    if model_kod == "MMS_TTS_FA":
        hf_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--facebook--mms-tts-fas"
        return hf_dir.exists()
    if model_kod == "XTTS_STUDIO":
        _sp_x = importlib.util.find_spec("TTS")
        if _sp_x is None or not _sp_x.origin:
            return False
        if not (Path(_sp_x.origin).resolve().parent / "vocoder" / "configs").exists():
            return False
        import os as _os
        _tts_kokler = [
            Path(_os.environ.get("LOCALAPPDATA", "")) / "tts" / "tts_models--multilingual--multi-dataset--xtts_v2",
            Path.home() / ".local" / "share" / "tts" / "tts_models--multilingual--multi-dataset--xtts_v2",
        ]
        return any(p.exists() for p in _tts_kokler)
    return True


def dil_icin_en_uygun_motor_oner(dil_kodu: str, mevcut_motor: str = "SPARK_ARABIC") -> str:
    dil = str(dil_kodu or "ar").strip().lower()
    oncelik_haritasi = {
        "ar": ("SPARK_ARABIC", "CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN"),
        "en": ("KOKORO_82M", "CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN", "XTTS_STUDIO"),
        "es": ("KOKORO_82M", "CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN", "XTTS_STUDIO"),
        "fr": ("KOKORO_82M", "CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN", "XTTS_STUDIO"),
        "tr": ("CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN", "XTTS_STUDIO"),
        "de": ("CHATTERBOX_MULTI", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN", "XTTS_STUDIO"),
        "fa": ("MMS_TTS_FA", "FAST_DIRECT_TTS", "OMNIVOICE_DESIGN"),
    }
    mevcut_spec = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == mevcut_motor), None)
    if mevcut_spec and dil in mevcut_spec["langs"]:
        if mevcut_motor == "FAST_DIRECT_TTS" or model_yerelde_hazir_mi(mevcut_motor):
            return mevcut_motor
    for aday in oncelik_haritasi.get(dil, ("FAST_DIRECT_TTS",)):
        sp = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == aday), None)
        if sp and dil in sp["langs"] and (aday == "FAST_DIRECT_TTS" or model_yerelde_hazir_mi(aday)):
            return aday
    return "FAST_DIRECT_TTS"

def donanim_uyumluluk_rozeti(model_spec: Dict[str, Any], gpu_bilgi: Dict[str, Any]) -> Tuple[str, str]:
    if model_spec.get("cloud"):
        return "phase3.hw_badge_cloud", "#0284c7"
    cuda_aktif = bool(gpu_bilgi.get("aktif"))
    toplam_vram = float(gpu_bilgi.get("toplam_gb", 0.0) or 0.0)
    min_vram = float(model_spec.get("min_vram_gb", 0.0) or 0.0)
    if model_spec.get("cpu_friendly"):
        return ("phase3.hw_badge_nvidia_fast" if cuda_aktif else "phase3.hw_badge_cpu_ready"), "#0ea5e9"
    if cuda_aktif and toplam_vram >= min_vram - 0.3:
        return "phase3.hw_badge_nvidia_ok", "#10b981"
    if cuda_aktif and toplam_vram >= 3.5:
        return "phase3.hw_badge_nvidia_tight", "#f59e0b"
    return "phase3.hw_badge_needs_nvidia", "#ef4444"


ENGINE_COMBO_ITEMS: List[Tuple[str, str]] = [
    ("SPARK_ARABIC", "shared.spark_tts_onerilen_klonlama"),
    ("OMNIVOICE_DESIGN", "fazc.engine_omnivoice_combo"),
    ("CHATTERBOX_MULTI", "phase3.engine_chatterbox_combo"),
    ("XTTS_STUDIO", "shared.coqui_xtts_v2_alternatif_dusuk"),
    ("KOKORO_82M", "phase3.engine_kokoro_combo"),
    ("MMS_TTS_FA", "phase3.engine_mms_fa_combo"),
    ("FAST_DIRECT_TTS", "shared.hizli_direkt_tts_cevrimici_hazir"),
]

LOCAL_ROLE_PROFILES: Dict[str, Tuple[float, float]] = {
    "ref_erkek_1": (0.0, 1.00),
    "ref_erkek_2": (-1.3, 0.97),
    "ref_kadin_1": (1.5, 1.01),
    "ref_kadin_2": (1.1, 1.00),
    "ref_erkek_cocuk_1": (1.4, 1.05),
    "ref_erkek_cocuk_2": (1.0, 1.03),
    "ref_kiz_cocuk_1": (1.8, 1.05),
    "ref_kiz_cocuk_2": (1.4, 1.03),
}


def dil_uyumlu_motorlar(dil_kodu: str) -> List[Tuple[str, str]]:
    dil = str(dil_kodu or "ar").strip().lower()
    desteklenen = {m["kod"] for m in GLOBAL_MODEL_SPECS if dil in m.get("langs", [])}
    return [(kod, i18n_k) for kod, i18n_k in ENGINE_COMBO_ITEMS if kod in desteklenen]


def motor_klonlama_destekler_mi(motor_kodu: str) -> bool:
    return str(motor_kodu or "") in ("SPARK_ARABIC", "OMNIVOICE_DESIGN", "CHATTERBOX_MULTI", "XTTS_STUDIO")


def rol_anahtari_cozumle(ref_yol_veya_id: str) -> str:
    stem = re.sub(r"_[0-9a-f]{12}$", "", Path(str(ref_yol_veya_id or "ref_erkek_1")).stem.lower())
    if stem in LOCAL_ROLE_PROFILES:
        return stem
    if any(k in stem for k in ("cocuk", "çocuk", "boy", "girl")):
        return "ref_kiz_cocuk_1" if any(k in stem for k in ("kiz", "kız", "kadin", "kadın", "female")) else "ref_erkek_cocuk_1"
    if any(k in stem for k in ("kiz", "kız", "kadin", "kadın", "female")):
        return "ref_kadin_1"
    return "ref_erkek_1"


def ornek_metin_dille_uyumsuz_mu(metin: str, dil_kodu: str) -> bool:
    temiz = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not temiz:
        return True
    dil = str(dil_kodu or "ar").strip().lower()
    hedef_havuz = MULTILINGUAL_SAMPLES.get(dil, MULTILINGUAL_SAMPLES["en"])
    norm_girdi = _ornek_karsilastirma_normallestir(temiz)
    for hedef_ornek in hedef_havuz.values():
        if temiz == hedef_ornek or norm_girdi == _ornek_karsilastirma_normallestir(hedef_ornek):
            return False
    if varsayilan_ornek_metin_mi(temiz):
        return True

    etiketsiz = re.sub(r"\[\[([^\[\]]*)\]\]", r"\1", temiz)
    etiketsiz = re.sub(r"\[[^\[\]]*\]", " ", etiketsiz)
    arap_harf = len(re.findall(r"[\u0600-\u06FF]", etiketsiz))
    latin_harf = len(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüÁÉÍÓÚÑáéíóúñÄÖÜßäöüÀÂÇÉÈÊËÎÏÔÛÙàâçéèêëîïôûù]", etiketsiz))
    if dil in ("ar", "fa") and latin_harf > arap_harf and latin_harf >= 2:
        return True
    if dil not in ("ar", "fa") and arap_harf > latin_harf and arap_harf >= 2:
        return True
    if dil == "ar" and re.search(r"[پچژگ]", etiketsiz):
        return True
    if dil == "fa" and re.search(r"[ة]", etiketsiz) and not re.search(r"[پچژگک]", etiketsiz):
        return True
    return False

def cok_dilli_oransal_hiz(hesaplanan_hiz: float, preset: Dict[str, Any], dil_kodu: str) -> float:
    # Arapça dışında fabrika yavaşlatmasını 1.00x doğal hıza dengelerken 3. Sekme ve Tonlama hız çarpanını korur.
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return round(max(0.60, min(1.25, float(hesaplanan_hiz))), 2)
    mod_kodu = str(preset.get("kod", "cumle"))
    fabrika_baz = {"tek_kelime": 0.90, "cumle": 0.92, "atasozu": 0.89, "diyalog": 0.94, "uzun_metin": 0.92}.get(mod_kodu, 0.92)
    oran = float(hesaplanan_hiz) / max(0.60, fabrika_baz)
    return round(max(0.60, min(1.25, oran)), 2)


def motor_duyarli_oransal_hiz(
    hesaplanan_hiz: float,
    preset: Dict[str, Any],
    dil_kodu: str,
    motor_tipi: str = "",
) -> float:
    return cok_dilli_oransal_hiz(hesaplanan_hiz, preset, dil_kodu)
