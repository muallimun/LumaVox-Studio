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
        "ref_erkek_1":       {"voice": "ar-SA-HamedNeural",   "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "ar-EG-ShakirNeural",  "pitch": "-2Hz",  "rate": "-2%"},
        "ref_kadin_1":       {"voice": "ar-SA-ZariyahNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "ar-EG-SalmaNeural",   "pitch": "+2Hz",  "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "ar-SA-HamedNeural",   "pitch": "+28Hz", "rate": "+4%"},
        "ref_erkek_cocuk_2": {"voice": "ar-EG-ShakirNeural",  "pitch": "+24Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "ar-SA-ZariyahNeural", "pitch": "+24Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "ar-EG-SalmaNeural",   "pitch": "+20Hz", "rate": "+0%"},
    },
    "en": {
        "ref_erkek_1":       {"voice": "en-US-AndrewMultilingualNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "en-GB-RyanNeural",               "pitch": "-2Hz",  "rate": "-2%"},
        "ref_kadin_1":       {"voice": "en-US-AvaMultilingualNeural",    "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "en-GB-SoniaNeural",              "pitch": "+2Hz",  "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "en-US-BrianNeural",              "pitch": "+18Hz", "rate": "+4%"},
        "ref_erkek_cocuk_2": {"voice": "en-US-ChristopherNeural",        "pitch": "+16Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "en-US-EmmaMultilingualNeural",   "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "en-US-JennyNeural",              "pitch": "+16Hz", "rate": "+0%"},
    },
    "tr": {
        "ref_erkek_1":       {"voice": "tr-TR-AhmetNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "tr-TR-AhmetNeural", "pitch": "-5Hz",  "rate": "-3%"},
        "ref_kadin_1":       {"voice": "tr-TR-EmelNeural",  "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "tr-TR-EmelNeural",  "pitch": "-4Hz",  "rate": "-3%"},
        "ref_erkek_cocuk_1": {"voice": "tr-TR-AhmetNeural", "pitch": "+24Hz", "rate": "+4%"},
        "ref_erkek_cocuk_2": {"voice": "tr-TR-AhmetNeural", "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "tr-TR-EmelNeural",  "pitch": "+20Hz", "rate": "+3%"},
        "ref_kiz_cocuk_2":   {"voice": "tr-TR-EmelNeural",  "pitch": "+15Hz", "rate": "+1%"},
    },
    "es": {
        "ref_erkek_1":       {"voice": "es-ES-AlvaroNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "es-MX-JorgeNeural",  "pitch": "-2Hz",  "rate": "-2%"},
        "ref_kadin_1":       {"voice": "es-ES-ElviraNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "es-MX-DaliaNeural",  "pitch": "+2Hz",  "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "es-ES-AlvaroNeural", "pitch": "+22Hz", "rate": "+4%"},
        "ref_erkek_cocuk_2": {"voice": "es-MX-JorgeNeural",  "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "es-ES-ElviraNeural", "pitch": "+20Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "es-MX-DaliaNeural",  "pitch": "+16Hz", "rate": "+0%"},
    },
    "fa": {
        "ref_erkek_1":       {"voice": "fa-IR-FaridNeural",  "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "fa-IR-FaridNeural",  "pitch": "-5Hz",  "rate": "-3%"},
        "ref_kadin_1":       {"voice": "fa-IR-DilaraNeural", "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "fa-IR-DilaraNeural", "pitch": "-4Hz",  "rate": "-3%"},
        "ref_erkek_cocuk_1": {"voice": "fa-IR-FaridNeural",  "pitch": "+24Hz", "rate": "+4%"},
        "ref_erkek_cocuk_2": {"voice": "fa-IR-FaridNeural",  "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "fa-IR-DilaraNeural", "pitch": "+20Hz", "rate": "+3%"},
        "ref_kiz_cocuk_2":   {"voice": "fa-IR-DilaraNeural", "pitch": "+15Hz", "rate": "+1%"},
    },
    "fr": {
        "ref_erkek_1":       {"voice": "fr-FR-HenriNeural",                "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "fr-FR-RemyMultilingualNeural",     "pitch": "-2Hz",  "rate": "-2%"},
        "ref_kadin_1":       {"voice": "fr-FR-DeniseNeural",               "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "fr-FR-VivienneMultilingualNeural", "pitch": "+2Hz",  "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "fr-FR-HenriNeural",                "pitch": "+20Hz", "rate": "+3%"},
        "ref_erkek_cocuk_2": {"voice": "fr-FR-RemyMultilingualNeural",     "pitch": "+16Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "fr-FR-DeniseNeural",               "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "fr-FR-VivienneMultilingualNeural", "pitch": "+14Hz", "rate": "+0%"},
    },
    "de": {
        "ref_erkek_1":       {"voice": "de-DE-ConradNeural",                "pitch": "+0Hz",  "rate": "+0%"},
        "ref_erkek_2":       {"voice": "de-DE-FlorianMultilingualNeural",   "pitch": "-2Hz",  "rate": "-2%"},
        "ref_kadin_1":       {"voice": "de-DE-KatjaNeural",                 "pitch": "+0Hz",  "rate": "+0%"},
        "ref_kadin_2":       {"voice": "de-DE-SeraphinaMultilingualNeural", "pitch": "+2Hz",  "rate": "-2%"},
        "ref_erkek_cocuk_1": {"voice": "de-DE-ConradNeural",                "pitch": "+20Hz", "rate": "+3%"},
        "ref_erkek_cocuk_2": {"voice": "de-DE-FlorianMultilingualNeural",   "pitch": "+16Hz", "rate": "+2%"},
        "ref_kiz_cocuk_1":   {"voice": "de-DE-KatjaNeural",                 "pitch": "+18Hz", "rate": "+2%"},
        "ref_kiz_cocuk_2":   {"voice": "de-DE-SeraphinaMultilingualNeural", "pitch": "+14Hz", "rate": "+0%"},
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


def dil_akustik_metin_hazirla(
    metin: str,
    dil_kodu: str = "ar",
    kelime_turu: str = "genel",
    hikmetli_durak_ekle: bool = False,
) -> str:
    ham = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not ham:
        return ""
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return arapca_akustik_metin_hazirla(ham, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli_durak_ekle)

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
    if not re.search(r"[.!?؟…]$", temiz):
        temiz += "."
    return temiz


def dil_cumlelere_bol(metin: str, dil_kodu: str = "ar", maks_kelime: int = 22) -> List[str]:
    ham = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not ham:
        return []
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return uzun_metni_cumlelere_bol(ham, maks_kelime=maks_kelime)
    korunan = re.sub(r"\b(Dr|Prof|Mr|Mrs|Ms|Sr|Sra|Doç|Av|vb|vs|Örn)\.", r"\1<DOT>", ham)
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
            if len(kelimeler) <= maks_kelime:
                satirlar.append(p_temiz)
            else:
                mevcut: List[str] = []
                for k in kelimeler:
                    mevcut.append(k)
                    if len(mevcut) >= maks_kelime or (
                        len(mevcut) >= max(8, maks_kelime // 2) and k.endswith((",", "،", ";", "؛"))
                    ):
                        satirlar.append(" ".join(mevcut))
                        mevcut = []
                if mevcut:
                    satirlar.append(" ".join(mevcut))
    return satirlar


MULTILINGUAL_SAMPLES: Dict[str, Dict[str, str]] = {
    "ar": {
        "tek_kelime": "مَدْرَسَةٌ",
        "cumle": "أُمِّي مُعَلِّمَةٌ نَشِيطَةٌ تُحِبُّ عَمَلَهَا كَثِيرًا.",
        "atasozu": "مَنْ جَدَّ وَجَدَ، وَمَنْ زَرَعَ حَصَدَ.",
        "diyalog": "السَّلَامُ عَلَيْكُمْ يَا أَحْمَدُ، كَيْفَ حَالُكَ الْيَوْمَ؟",
        "uzun_metin": "الْعِلْمُ نُورٌ يُضِيءُ طَرِيقَ الْإِنْسَانِ فِي الْحَيَاةِ، وَالْقِرَاءَةُ الْمُسْتَمِرَّةُ تَفْتَحُ لَنَا أَبْوَابَ الْحِكْمَةِ.",
    },
    "en": {
        "tek_kelime": "Inspiration",
        "cumle": "Welcome to LumaVox Studio, where natural neural voices bring every story and lesson to life.",
        "atasozu": "Knowledge is a light that guides the human mind through every challenge.",
        "diyalog": "Good morning! Are you ready to record today's interactive studio session?",
        "uzun_metin": "Clear pronunciation and warm intonation make educational audio memorable. With 24kHz studio mastering, every sentence sounds crisp, balanced, and natural.",
    },
    "tr": {
        "tek_kelime": "Bilgelik",
        "cumle": "LumaVox Stüdyo ile doğal, akıcı ve duygulu yapay zeka seslendirmeleri saniyeler içinde hazırlanır.",
        "atasozu": "Bilgi insanın yolunu aydınlatan en güçlü ışıktır.",
        "diyalog": "Günaydın! Bugünkü çok dilli seslendirme stüdyo kaydına hazır mısın?",
        "uzun_metin": "Etkili bir eğitim içeriğinde net telaffuz ve doğal tonlama büyük fark oluşturur. Stüdyo kalitesinde 24kHz mastering ile her cümle dengeli ve temiz duyulur.",
    },
    "es": {
        "tek_kelime": "Sabiduría",
        "cumle": "Bienvenido a LumaVox Studio, donde las voces neuronales dan vida a cada historia y lección.",
        "atasozu": "El conocimiento es una luz que ilumina el camino de la vida.",
        "diyalog": "¡Buenos días! ¿Estás listo para grabar la sesión interactiva de hoy?",
        "uzun_metin": "Una pronunciación clara y una entonación cálida hacen que cada grabación educativa sea inolvidable. Con masterización de estudio a 24kHz, cada frase suena nítida y natural.",
    },
    "fa": {
        "tek_kelime": "دانایی",
        "cumle": "به استودیو لوما واکس خوش آمدید؛ جایی که صداهای عصبی طبیعی به هر درس و داستان جان می‌بخشند.",
        "atasozu": "دانش نوری است که مسیر زندگی انسان را روشن می‌سازد.",
        "diyalog": "سلام و صبح بخیر! آیا برای ضبط گفت‌وگوی امروز آماده هستید؟",
        "uzun_metin": "تلفظ روشن و لحن گرم، محتوای آموزشی را ماندگار و دلنشین می‌کند. با مسترینگ استودیویی ۲۴ کیلوهرتز، هر جمله شفاف و طبیعی شنیده می‌شود.",
    },
    "fr": {
        "tek_kelime": "Sagesse",
        "cumle": "Bienvenue dans LumaVox Studio, où les voix neuronales naturelles donnent vie à chaque récit.",
        "atasozu": "Le savoir est une lumière qui éclaire le chemin de l'humanité.",
        "diyalog": "Bonjour ! Êtes-vous prêt pour l'enregistrement d'aujourd'hui ?",
        "uzun_metin": "Une prononciation claire et une intonation chaleureuse rendent chaque leçon audio captivante. Grâce au mastering 24kHz, chaque phrase reste fluide et équilibrée.",
    },
    "de": {
        "tek_kelime": "Weisheit",
        "cumle": "Willkommen bei LumaVox Studio, wo natürliche neuronale Stimmen jede Geschichte lebendig machen.",
        "atasozu": "Wissen ist ein Licht, das den Weg durch das Leben erhellt.",
        "diyalog": "Guten Morgen! Bist du bereit für die heutige Studioaufnahme?",
        "uzun_metin": "Eine klare Aussprache und natürliche Betonung machen Lerninhalte besonders einprägsam. Mit 24kHz Studio-Mastering klingt jeder Satz ausgewogen und sauber.",
    },
}


def dil_ornek_metin_getir(dil_kodu: str, mod_kodu: str = "cumle") -> str:
    dil = str(dil_kodu or "ar").strip().lower()
    havuz = MULTILINGUAL_SAMPLES.get(dil, MULTILINGUAL_SAMPLES["en"])
    return havuz.get(mod_kodu, havuz["cumle"])


def varsayilan_ornek_metin_mi(metin: str) -> bool:
    temiz = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not temiz:
        return True
    for havuz in MULTILINGUAL_SAMPLES.values():
        if temiz in havuz.values():
            return True
    return False


GLOBAL_ENGINE_IDS = (
    "SPARK_ARABIC",
    "FAST_DIRECT_TTS",
    "XTTS_STUDIO",
    "CHATTERBOX_MULTI",
    "KOKORO_82M",
)

GLOBAL_MODEL_SPECS: List[Dict[str, Any]] = [
    {
        "kod": "SPARK_ARABIC",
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
        "kod": "CHATTERBOX_MULTI",
        "title_key": "phase3.model_chatterbox_title",
        "badge_key": "phase3.badge_emotion_nvidia",
        "badge_color": "#7c3aed",
        "req_key": "phase3.req_nvidia_8gb",
        "purpose_key": "phase3.model_chatterbox_purpose",
        "desc_key": "phase3.model_chatterbox_desc",
        "tooltip_key": "phase3.model_chatterbox_tip",
        "langs": ["en", "tr", "ar", "es", "fa", "fr", "de"],
        "langs_badge": "🌍 23+ Languages (EN/TR/AR/ES/FA/FR/DE)",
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
        "kod": "FAST_DIRECT_TTS",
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
    spec = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == model_kod), None)
    if not spec:
        return False
    imp = spec.get("import_check", "")
    if not imp or importlib.util.find_spec(imp) is None:
        return False
    if model_kod == "SPARK_ARABIC":
        hf_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--IbrahimSalah--Arabic-TTS-Spark"
        return hf_dir.exists()
    return True


def dil_icin_en_uygun_motor_oner(dil_kodu: str, mevcut_motor: str = "SPARK_ARABIC") -> str:
    dil = str(dil_kodu or "ar").strip().lower()
    mevcut_spec = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == mevcut_motor), None)
    if mevcut_spec and dil in mevcut_spec["langs"]:
        return mevcut_motor
    if dil == "ar":
        return "SPARK_ARABIC"
    for aday in ("CHATTERBOX_MULTI", "XTTS_STUDIO", "KOKORO_82M", "FAST_DIRECT_TTS"):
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
