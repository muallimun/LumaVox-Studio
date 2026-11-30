# -*- coding: utf-8 -*-
# LumaVox Studio v2.0 — VoiceStudio-Compatible Expressive Speech (SSML-Lite v4) & Pronunciation Lexicon
# Tek kelimelik sarmalayıcılarda cümleyi bölmeden bütünlüğü korur; [spell] ve [[...]] etiketlerini
# satır içinde açar; yalnızca gerçek [pause] ve tam cümle/yan-cümle değişimlerinde segment oluşturur.

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import sys
PROJECT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
DEFAULT_LEXICON_PATH = PROJECT_ROOT / "config" / "pronunciation_lexicon.json"

ENGINE_EXPRESSION_CAPS: Dict[str, Dict[str, Any]] = {
    "SPARK_ARABIC": {"emotion": "none", "supports_emotion_tags": False, "native_tags": set(), "supports_exaggeration": False},
    "CHATTERBOX_MULTI": {"emotion": "exaggeration", "supports_emotion_tags": True, "native_tags": set(), "supports_exaggeration": True},
    "XTTS_STUDIO": {"emotion": "none", "supports_emotion_tags": False, "native_tags": set(), "supports_exaggeration": False},
    "KOKORO_82M": {"emotion": "none", "supports_emotion_tags": False, "native_tags": set(), "supports_exaggeration": False},
    "MMS_TTS_FA": {"emotion": "none", "supports_emotion_tags": False, "native_tags": set(), "supports_exaggeration": False},
    "FAST_DIRECT_TTS": {"emotion": "prosody", "supports_emotion_tags": True, "native_tags": set(), "supports_exaggeration": False},
    "OMNIVOICE_DESIGN": {
        "emotion": "none",
        "supports_emotion_tags": False,
        "native_tags": {
            "[laughter]", "[sigh]", "[confirmation-en]", "[question-en]",
            "[question-ah]", "[question-oh]", "[question-ei]", "[question-yi]",
            "[surprise-ah]", "[surprise-oh]", "[surprise-wa]", "[surprise-yo]",
            "[dissatisfaction-hnn]",
        },
        "supports_exaggeration": False,
    },
}


def motor_duygu_etiketi_destekler_mi(motor_tipi: str) -> bool:
    return bool(ENGINE_EXPRESSION_CAPS.get(str(motor_tipi or "").strip(), {}).get("supports_emotion_tags", False))

_EMOTION_KEYWORDS: List[Tuple[Tuple[str, ...], str, float, float]] = [
    (("excited", "heyecan", "coşku", "cosku", "enerjik", "lively", "enthusiastic", "happy", "neşeli", "neseli", "متحمس", "سعيد", "شاد"), "excited", 1.07, +0.08),
    (("angry", "kızgın", "kizgin", "sert", "furious", "غاضب", "عصبانی"), "angry", 1.05, +0.09),
    (("surprised", "şaşkın", "saskin", "hayret", "مندهش", "متعجب"), "excited", 1.06, +0.08),
    (("terrified", "afraid", "scared", "korku", "endişe", "endise", "خائف", "ترسیده"), "sad", 1.02, +0.06),
    (("sad", "melancholic", "hüzün", "huzun", "üzgün", "uzgun", "حزين", "غمگین"), "sad", 0.88, +0.04),
    (("calm", "sakin", "dingin", "huzurlu", "soft", "gentle", "هادئ", "آرام"), "calm", 0.90, -0.05),
    (("reflective", "hikmet", "tefekkür", "tefekkur", "nasihat", "wise", "حكيم"), "calm", 0.88, -0.05),
    (("whisper", "whispers", "whispering", "fısıltı", "fisilti", "همس", "نجوا"), "whisper", 0.91, -0.04),
    (("serious", "academic", "ciddi", "akademik", "muallim", "جاد", "جدی"), "serious", 0.93, -0.04),
]

_TR_HARF_OKUNUS: Dict[str, str] = {
    "A": "A", "B": "Be", "C": "Ce", "Ç": "Çe", "D": "De", "E": "E", "F": "Fe",
    "G": "Ge", "Ğ": "Yumuşak Ge", "H": "He", "I": "I", "İ": "İ", "J": "Je",
    "K": "Ke", "L": "Le", "M": "Me", "N": "Ne", "O": "O", "Ö": "Ö", "P": "Pe",
    "R": "Re", "S": "Se", "Ş": "Şe", "T": "Te", "U": "U", "Ü": "Ü", "V": "Ve",
    "W": "Dabıl-yu", "X": "İks", "Y": "Ye", "Z": "Ze",
}

_AR_HARF_OKUNUS: Dict[str, str] = {
    "ا": "أَلِفْ", "أ": "أَلِفْ", "ب": "بَاءْ", "ت": "تَاءْ", "ث": "ثَاءْ", "ج": "جِيمْ",
    "ح": "حَاءْ", "خ": "خَاءْ", "د": "دَالْ", "ذ": "ذَالْ", "ر": "رَاءْ", "ز": "زَايْ",
    "س": "سِينْ", "ش": "شِينْ", "ص": "صَادْ", "ض": "ضَادْ", "ط": "طَاءْ", "ظ": "ظَاءْ",
    "ع": "عَيْنْ", "غ": "غَيْنْ", "ف": "فَاءْ", "ق": "قَافْ", "ك": "كَافْ", "ل": "لَامْ",
    "م": "مِيمْ", "ن": "نُونْ", "ه": "هَاءْ", "و": "وَاوْ", "ي": "يَاءْ",
}

_RE_UNSAFE_BIDI = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
_RE_INLINE_PRON = re.compile(r"\[\[([^\[\]]{1,120})\]\]")
_RE_PAUSE_TAG = re.compile(
    r"\[\s*(?:pause|durak|وقفة|مکث)(?:\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(ms|s|sn)?)?\s*\]",
    flags=re.IGNORECASE,
)
_RE_STRONG_HTML = re.compile(r"<strong>(.*?)</strong>", flags=re.IGNORECASE | re.DOTALL)
_RE_SPELL_SPAN = re.compile(r"\[(?:spell|harf)\](.*?)\[/(?:spell|harf)\]", flags=re.IGNORECASE | re.DOTALL)
_RE_SPAN_TAGS = re.compile(
    r"\[(slow|fast|emphasis|yavas|yavaş|hizli|hızlı|vurgu)\](.*?)\[/\1\]",
    flags=re.IGNORECASE | re.DOTALL,
)
_RE_EMOTION_TAG = re.compile(r"\[\s*(?:emotion|duygu)\s*:\s*([^\[\]]{0,200})\]", flags=re.IGNORECASE)
_RE_ANY_SINGLE_BRACKET = re.compile(r"\[([^\[\]]{1,80})\]")


@dataclass
class ExpressiveSegment:
    kind: str = "speech"
    text: str = ""
    pause_ms: int = 0
    speed_mult: float = 1.0
    temp_delta: float = 0.0
    emotion_label: str = ""
    gain_db: float = 0.0


@dataclass
class ExpressivePlan:
    segments: List[ExpressiveSegment] = field(default_factory=list)
    cok_parcali_mi: bool = False
    duz_metin: str = ""
    hiz_carpani: float = 1.0
    temp_farki: float = 0.0
    etiket_kullanildi_mi: bool = False
    aktif_duygu: str = ""


DEFAULT_LEXICON_DATA: Dict[str, Dict[str, str]] = {
    "global": {},
    "tr": {"LumaVox": "Luma-Voks"},
    "en": {},
    "ar": {},
    "es": {},
    "fa": {},
    "fr": {},
    "de": {},
}


def telaffuz_sozlugu_yukle(yol: Optional[Path] = None) -> Dict[str, Dict[str, str]]:
    hedef = yol or DEFAULT_LEXICON_PATH
    if not hedef.exists():
        try:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            with open(hedef, "w", encoding="utf-8", newline="\n") as f:
                json.dump(DEFAULT_LEXICON_DATA, f, ensure_ascii=False, indent=2)
        except Exception:
            return dict(DEFAULT_LEXICON_DATA)
    try:
        veri = json.loads(hedef.read_text(encoding="utf-8"))
        if isinstance(veri, dict):
            sonuc: Dict[str, Dict[str, str]] = {k: {} for k in DEFAULT_LEXICON_DATA}
            for kapsam, eslesmeler in veri.items():
                if isinstance(eslesmeler, dict):
                    sonuc[str(kapsam).lower()] = {
                        str(a).strip(): str(b).strip()
                        for a, b in eslesmeler.items()
                        if str(a).strip()
                    }
            return sonuc
    except Exception:
        pass
    return dict(DEFAULT_LEXICON_DATA)


def telaffuz_sozlugu_kaydet(veri: Dict[str, Dict[str, str]], yol: Optional[Path] = None) -> None:
    import os
    import shutil
    hedef = yol or DEFAULT_LEXICON_PATH
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(hedef.suffix + ".tmp")
    yedek = hedef.with_suffix(hedef.suffix + ".bak")
    icerik = json.dumps(veri, ensure_ascii=False, indent=2) + "\n"
    with open(gecici, "w", encoding="utf-8", newline="\n") as f:
        f.write(icerik)
        f.flush()
        os.fsync(f.fileno())
    if hedef.is_file():
        try:
            shutil.copy2(hedef, yedek)
        except Exception:
            pass
    os.replace(gecici, hedef)


def _turkce_duyarli_kelime_deseni(kaynak: str) -> re.Pattern:
    parcalar: List[str] = []
    for ch in kaynak:
        if ch in ("i", "İ", "ı", "I"):
            parcalar.append("[iİıI]")
        else:
            parcalar.append(re.escape(ch))
    govde = "".join(parcalar)
    return re.compile(rf"(?<!\w){govde}(?!\w)", flags=re.IGNORECASE | re.UNICODE)


def _duygu_metninden_carpan_cozumle(duygu_metni: str) -> Tuple[str, float, float]:
    temiz = str(duygu_metni or "").strip().lower()
    if not temiz or temiz in ("normal", "neutral", "reset", "auto", "varsayilan", "varsayılan"):
        return "", 1.0, 0.0
    for anahtarlar, kanonik, hiz_m, temp_d in _EMOTION_KEYWORDS:
        if any(k in temiz for k in anahtarlar):
            return kanonik, hiz_m, temp_d
    return temiz, 1.0, +0.03


def _harf_harf_ac(metin: str, dil_kodu: str = "tr", cumle_ici_mi: bool = True) -> str:
    temiz = re.sub(r"\s+", "", str(metin or "").strip())
    temiz = re.sub(r"^[.,!?;:،؛؟…]+|[.,!?;:،؛؟…]+$", "", temiz)
    if not temiz:
        return ""
    dil = str(dil_kodu or "tr").lower()
    harfler: List[str] = []
    for ch in temiz:
        if not ch.strip():
            continue
        if dil == "tr":
            ust = ch.replace("i", "İ").replace("ı", "I").upper()
            harfler.append(_TR_HARF_OKUNUS.get(ust, ch))
        elif dil == "ar" and ch in _AR_HARF_OKUNUS:
            harfler.append(_AR_HARF_OKUNUS[ch])
        else:
            harfler.append(ch.upper())
    if not harfler:
        return ""
    ayrac = "، " if dil in ("ar", "fa") else ", "
    acik = ayrac.join(harfler)
    return acik if cumle_ici_mi else (acik + ".")


def _sozluk_uygula_korumali(metin: str, kurallar: List[Tuple[str, str]]) -> str:
    if not metin or not kurallar:
        return metin
    korunanlar: List[str] = []

    def _koru(m: re.Match) -> str:
        idx = len(korunanlar)
        korunanlar.append(m.group(0))
        return f"\ue000P{idx}\ue001"

    islenen = _RE_INLINE_PRON.sub(_koru, metin)
    islenen = _RE_ANY_SINGLE_BRACKET.sub(_koru, islenen)

    sirali_kurallar = sorted(kurallar, key=lambda x: len(x[0]), reverse=True)
    for kaynak, okunus in sirali_kurallar:
        if not kaynak:
            continue
        kalip = _turkce_duyarli_kelime_deseni(kaynak)

        def _degistir(_m: re.Match, hedef_okunus: str = okunus) -> str:
            idx = len(korunanlar)
            korunanlar.append(hedef_okunus)
            return f"\ue000P{idx}\ue001"

        islenen = kalip.sub(_degistir, islenen)

    for _ in range(2):
        if "\ue000P" not in islenen:
            break
        islenen = re.sub(
            r"\ue000P(\d+)\ue001",
            lambda m: korunanlar[int(m.group(1))] if int(m.group(1)) < len(korunanlar) else "",
            islenen,
        )
    return islenen


def metin_telaffuz_cozumle(
    metin: str,
    dil_kodu: str = "ar",
    sozluk_aktif: bool = True,
    sozluk_yolu: Optional[Path] = None,
) -> Tuple[str, bool]:
    if not metin:
        return "", False
    temiz = unicodedata.normalize("NFC", str(metin))
    temiz = _RE_UNSAFE_BIDI.sub("", temiz)
    degisti = False

    if sozluk_aktif:
        sozluk = telaffuz_sozlugu_yukle(sozluk_yolu)
        dil = str(dil_kodu or "ar").strip().lower()
        birlesik: Dict[str, str] = {}
        birlesik.update(sozluk.get("global", {}))
        birlesik.update(sozluk.get(dil, {}))
        kurallar = [(k, v) for k, v in birlesik.items() if k]
        if kurallar:
            yeni = _sozluk_uygula_korumali(temiz, kurallar)
            if yeni != temiz:
                degisti = True
                temiz = yeni

    if "[[" in temiz and "]]" in temiz:
        yeni_inl = _RE_INLINE_PRON.sub(lambda m: m.group(1).strip(), temiz)
        if yeni_inl != temiz:
            degisti = True
            temiz = yeni_inl

    return temiz, degisti


def _anlamli_kelime_sayisi(s: str) -> int:
    etiketsiz = _RE_ANY_SINGLE_BRACKET.sub(" ", str(s or ""))
    return len(re.findall(r"[\w\u0600-\u06FF]+", etiketsiz, flags=re.UNICODE))


def hazirla_ifade_plani(
    metin: str,
    dil_kodu: str = "ar",
    motor_tipi: str = "SPARK_ARABIC",
    sozluk_aktif: bool = True,
    paragraf_bosluk_ms: int = 0,
) -> ExpressivePlan:
    dil = str(dil_kodu or "ar").strip().lower()
    caps = ENGINE_EXPRESSION_CAPS.get(str(motor_tipi or ""), {"native_tags": set()})
    yerel_etiketler: Set[str] = set(caps.get("native_tags", set()))
    duygu_destekli = motor_duygu_etiketi_destekler_mi(motor_tipi)

    islenen, telaffuz_degisti = metin_telaffuz_cozumle(metin, dil_kodu=dil, sozluk_aktif=sozluk_aktif)
    if not islenen.strip():
        return ExpressivePlan()

    etiket_var = telaffuz_degisti

    if "<strong" in islenen.lower():
        islenen = _RE_STRONG_HTML.sub(r"[emphasis]\1[/emphasis]", islenen)
        etiket_var = True

    # 1) [spell]...[/spell] etiketini cümleyi bölmeden doğrudan satır içinde harf harf aç (Sıfır ses kopması!)
    if _RE_SPELL_SPAN.search(islenen):
        etiket_var = True
        virgul_ayrac = "، " if dil in ("ar", "fa") else ", "

        def _spell_ac(m: re.Match) -> str:
            ic_s = _harf_harf_ac(m.group(1), dil_kodu=dil, cumle_ici_mi=True)
            return f" {ic_s}{virgul_ayrac}" if ic_s else ""

        islenen = _RE_SPELL_SPAN.sub(_spell_ac, islenen)

    # 2) Sarmalayıcı etiketleri ([slow], [fast], [emphasis]) yakala;
    #    ancak VoiceStudio kuralı gereği cümle ortasındaki 1-2 kelimelik kısa vurguları cümleyi bölmeden koru!
    toplam_cumle_kelime = _anlamli_kelime_sayisi(islenen)
    span_listesi: List[Tuple[str, str]] = []

    def _span_yakala(m: re.Match) -> str:
        nonlocal etiket_var
        etiket_var = True
        tur = m.group(1).strip().lower()
        ic_metin = m.group(2).strip()
        ic_klm_sayisi = _anlamli_kelime_sayisi(ic_metin)
        if ic_klm_sayisi == 0:
            return " "
        # Eğer sarmalayıcı tüm cümleyi KAPSAYAMIYORSA ve yalnızca 1-2 kelimelik küçük bir parçaysa,
        # cümleyi 3 parçaya bölüp prosodiyi bozmak yerine doğal virgül odaklamasıyla tek nefeste okut!
        if ic_klm_sayisi < toplam_cumle_kelime and ic_klm_sayisi <= 2:
            return f" {ic_metin} "
        idx = len(span_listesi)
        span_listesi.append((tur, ic_metin))
        return f"\ue010SPAN:{idx}\ue011"

    for _ in range(3):
        yeni_s = _RE_SPAN_TAGS.sub(_span_yakala, islenen)
        if yeni_s == islenen:
            break
        islenen = yeni_s

    if paragraf_bosluk_ms > 0 and re.search(r"\n\s*\n", islenen):
        p_ms = min(5000, max(150, int(paragraf_bosluk_ms)))
        islenen = re.sub(r"\n\s*\n+", f" [pause {p_ms}ms] ", islenen)
        etiket_var = True

    token_re = re.compile(
        r"(\ue010SPAN:\d+\ue011"
        r"|\[\s*(?:pause|durak|وقفة|مکث)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:ms|s|sn)?)?\s*\]"
        r"|\[\s*(?:emotion|duygu)\s*:\s*[^\[\]]{0,200}\]"
        r"|\[[^\[\]]{1,80}\])",
        flags=re.IGNORECASE,
    )

    parcalar = token_re.split(islenen)
    aktif_duygu_hiz = 1.0
    aktif_duygu_temp = 0.0
    aktif_duygu_ad = ""
    son_bosta_duygu: Optional[Tuple[str, float, float]] = None
    toplam_durak_ms = 0
    ham_segmentler: List[ExpressiveSegment] = []

    def _konusma_ekle(
        yazi: str,
        ek_hiz: float = 1.0,
        ek_temp: float = 0.0,
        ozel_duygu: Optional[str] = None,
        ek_kazanc_db: float = 0.0,
    ) -> None:
        nonlocal son_bosta_duygu
        t = re.sub(r"[ \t]+", " ", yazi).strip()
        if not t:
            return
        if _anlamli_kelime_sayisi(t) == 0 and not any(et in t.lower() for et in yerel_etiketler):
            return
        son_bosta_duygu = None
        etkin_duygu = ozel_duygu if ozel_duygu is not None else aktif_duygu_ad
        h_mult = round(max(0.60, min(1.30, aktif_duygu_hiz * ek_hiz)), 3)
        t_delt = round(max(-0.15, min(0.20, aktif_duygu_temp + ek_temp)), 3)
        if (
            ham_segmentler
            and ham_segmentler[-1].kind == "speech"
            and abs(ham_segmentler[-1].speed_mult - h_mult) < 0.005
            and abs(ham_segmentler[-1].temp_delta - t_delt) < 0.005
            and ham_segmentler[-1].emotion_label == etkin_duygu
            and abs(ham_segmentler[-1].gain_db - ek_kazanc_db) < 0.05
        ):
            ham_segmentler[-1].text = f"{ham_segmentler[-1].text} {t}".strip()
        else:
            ham_segmentler.append(
                ExpressiveSegment(
                    kind="speech",
                    text=t,
                    speed_mult=h_mult,
                    temp_delta=t_delt,
                    emotion_label=etkin_duygu,
                    gain_db=ek_kazanc_db,
                )
            )

    def _durak_ekle(ms: int) -> None:
        nonlocal toplam_durak_ms
        if ms <= 0 or toplam_durak_ms >= 900_000:
            return
        etkin_ms = max(80, min(10_000, int(ms)))
        toplam_durak_ms += etkin_ms
        if ham_segmentler and ham_segmentler[-1].kind == "pause":
            ham_segmentler[-1].pause_ms = min(10_000, ham_segmentler[-1].pause_ms + etkin_ms)
        else:
            ham_segmentler.append(ExpressiveSegment(kind="pause", pause_ms=etkin_ms))

    for parca in parcalar:
        if not parca:
            continue

        if parca.startswith("\ue010SPAN:") and parca.endswith("\ue011"):
            idx = int(parca[len("\ue010SPAN:") : -1])
            tur, ic = span_listesi[idx]
            ic_temiz = _RE_ANY_SINGLE_BRACKET.sub(
                lambda m: m.group(0) if m.group(0).lower() in yerel_etiketler else "",
                ic,
            ).strip()
            if _anlamli_kelime_sayisi(ic_temiz) == 0:
                continue
            if tur in ("slow", "yavas", "yavaş"):
                _konusma_ekle(ic_temiz, ek_hiz=0.84, ek_temp=-0.02)
            elif tur in ("fast", "hizli", "hızlı"):
                _konusma_ekle(ic_temiz, ek_hiz=1.16, ek_temp=+0.02)
            elif tur in ("emphasis", "vurgu"):
                _konusma_ekle(ic_temiz, ek_hiz=0.92, ek_temp=+0.04, ek_kazanc_db=+2.0)
            continue

        m_pause = _RE_PAUSE_TAG.fullmatch(parca)
        if m_pause:
            etiket_var = True
            sayi_str, birim = m_pause.group(1), (m_pause.group(2) or "ms").lower()
            if not sayi_str:
                ms_deger = 400
            else:
                val = float(sayi_str)
                ms_deger = int(round(val * 1000.0)) if birim in ("s", "sn") else int(round(val))
            _durak_ekle(ms_deger)
            continue

        m_emo = _RE_EMOTION_TAG.fullmatch(parca)
        if m_emo:
            etiket_var = True
            if duygu_destekli:
                emo_txt = m_emo.group(1).strip()
                _coz = _duygu_metninden_carpan_cozumle(emo_txt)
                if len(_coz) == 3:
                    aktif_duygu_ad, aktif_duygu_hiz, aktif_duygu_temp = _coz
                else:
                    aktif_duygu_ad = emo_txt
                    aktif_duygu_hiz, aktif_duygu_temp = _coz
                son_bosta_duygu = (aktif_duygu_ad, aktif_duygu_hiz, aktif_duygu_temp) if aktif_duygu_ad else None
            continue

        if parca.startswith("[") and parca.endswith("]"):
            kucuk_etk = parca.strip().lower()
            etiket_var = True
            if kucuk_etk in yerel_etiketler:
                _konusma_ekle(kucuk_etk)
                continue
            ic_k = kucuk_etk[1:-1].strip()
            if ic_k in ("breath", "nefes", "sigh", "iç çekme", "ic cekme", "inhale", "gasp"):
                _durak_ekle(380)
                continue
            if ic_k in ("laughter", "laugh", "gülüş", "gulus", "kahkaha"):
                _durak_ekle(240)
                continue
            if duygu_destekli:
                kan_k, eh, et = _duygu_metninden_carpan_cozumle(ic_k)
                if kan_k and (abs(eh - 1.0) > 0.01 or abs(et) > 0.01):
                    aktif_duygu_ad, aktif_duygu_hiz, aktif_duygu_temp = kan_k, eh, et
                    son_bosta_duygu = (kan_k, eh, et)
            continue

        _konusma_ekle(parca)

    # Eğer bir yerel etiket ([laughter] / [sigh]) konuşma segmentinde tek başına kaldıysa yanındaki cümleyle birleştir!
    birlestirilmis_seg: List[ExpressiveSegment] = []
    for seg in ham_segmentler:
        if (
            seg.kind == "speech"
            and _anlamli_kelime_sayisi(seg.text) == 0
            and birlestirilmis_seg
            and birlestirilmis_seg[-1].kind == "speech"
        ):
            birlestirilmis_seg[-1].text = f"{birlestirilmis_seg[-1].text} {seg.text}".strip()
        else:
            birlestirilmis_seg.append(seg)
    ham_segmentler = birlestirilmis_seg

    konusma_seg = [s for s in ham_segmentler if s.kind == "speech" and (_anlamli_kelime_sayisi(s.text) > 0 or any(et in s.text.lower() for et in yerel_etiketler))]
    if son_bosta_duygu is not None and len(konusma_seg) == 1 and not konusma_seg[0].emotion_label:
        d_ad, d_hiz, d_tmp = son_bosta_duygu
        konusma_seg[0].emotion_label = d_ad
        konusma_seg[0].speed_mult = round(max(0.60, min(1.30, konusma_seg[0].speed_mult * d_hiz)), 3)
        konusma_seg[0].temp_delta = round(max(-0.15, min(0.20, konusma_seg[0].temp_delta + d_tmp)), 3)

    if not konusma_seg:
        return ExpressivePlan()

    # Tek konuşma segmenti varsa (uçlarda pause veya +2dB vurgu olsa dahi) ASLA cümleyi alt-çağrıya bölme; tek seferde pürüzsüz üret!
    cok_parcali = len(konusma_seg) > 1 or (len(ham_segmentler) > 1 and any(s.kind == "pause" for s in ham_segmentler[1:-1]))
    ilk = konusma_seg[0]
    duz_birlesik = " ".join(s.text for s in konusma_seg).strip()

    return ExpressivePlan(
        segments=ham_segmentler,
        cok_parcali_mi=cok_parcali,
        duz_metin=duz_birlesik,
        hiz_carpani=ilk.speed_mult,
        temp_farki=ilk.temp_delta,
        etiket_kullanildi_mi=etiket_var,
        aktif_duygu=ilk.emotion_label,
    )
