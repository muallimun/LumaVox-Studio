#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LUMAVOX STUDIO - ÇEKİRDEK SES, FONETİK VAKIF/VASIL VE DSP MASTERING MOTORU
Desteklenen Motorlar:
  1. SPARK_ARABIC    : 🎙️ IbrahimSalah/Arabic-TTS-Spark (24kHz BiCodec — ⭐ Önerilen Ana Stüdyo Motoru)
  2. FAST_DIRECT_TTS : ⚡ Hızlı Direkt Neural TTS (Çevrimiçi Edge Neural 24kHz + Stüdyo DSP)
  3. XTTS_STUDIO     : 🗣️ Coqui XTTS v2 Studio (Opsiyonel Çok Dilli Ses Klonlama Motoru)
"""
from core.i18n import tr

import os
import re
import gc
import sys
import time
import uuid
import math
import random
import types
import shutil
import asyncio
import hashlib
import logging
import warnings
import functools
import threading
import subprocess
import unicodedata
import importlib.util
import importlib.machinery
from contextlib import nullcontext
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple, Callable
import numpy as np

# ==============================================================================
# 0. TORCHVISION 'nms' KALKANI VE TEMEL SABİTLER
# ==============================================================================
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TRANSFORMERS_NO_TORCHVISION"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["COQUI_TOS_AGREED"] = "1"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

warnings.filterwarnings("ignore", category=UserWarning)
logging.getLogger("transformers").setLevel(logging.ERROR)

sys.modules["torchvision"] = None

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
    CORE_DIR = BASE_DIR / "core"
else:
    CORE_DIR = Path(__file__).resolve().parent
    BASE_DIR = CORE_DIR.parent if CORE_DIR.name == "core" else CORE_DIR

# EXE yanında bulunan taşınabilir ffmpeg.exe'nin shutil.which("ffmpeg") tarafından otomatik bulunmasını sağlar
if str(BASE_DIR) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(BASE_DIR) + os.pathsep + os.environ.get("PATH", "")

# Konsolsuz (--noconsole) EXE modunda print() ve HuggingFace indirme çubuklarının çökmesini önler
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# v8: Doğal nefes korumalı, Raised-Cosine Crossfade destekli referans önbelleği
_TOOLS_DIR = BASE_DIR / "tools"
if _TOOLS_DIR.is_dir() and str(_TOOLS_DIR) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(_TOOLS_DIR) + os.pathsep + os.environ.get("PATH", "")
REF_CACHE_DIR = BASE_DIR / ".lumavox_ref_cache"

# ==============================================================================
# 1. 8 STÜDYO REFERANS SES DOSYASI VE OKUTULAN ARAPÇA REFERANS METİNLERİ
# ==============================================================================
REF_METIN_1 = (
    "الْعِلْمُ نُورٌ يُضِيءُ طَرِيقَ الْإِنْسَانِ فِي الْحَيَاةِ، "
    "وَالْقِرَاءَةُ الْمُسْتَمِرَّةُ تَفْتَحُ لَنَا أَبْوَابَ الْمَعْرِفَةِ وَالْحِكْمَةِ كُلَّ يَوْمْ."
)

REF_METIN_2 = (
    "ذَهَبَ الطُّلَّابُ فِي الصَّبَاحِ الْبَاكِرِ إِلَى الْمَكْتَبَةِ الْكَبِيرَةِ، "
    "وَقَرَؤُوا كُتُبًا مُفِيدَةً عَنْ تَارِيخِ الْحَضَارَةِ الْإِسْلَامِيَّهْ."
)

REFERANS_SES_HAVUZU = {
    "yetiskin_E": ["ref_erkek_1.wav", "ref_erkek_2.wav"],
    "cocuk_E":    ["ref_erkek_cocuk_1.wav", "ref_erkek_cocuk_2.wav"],
    "yetiskin_K": ["ref_kadin_1.wav", "ref_kadin_2.wav"],
    "cocuk_K":    ["ref_kiz_cocuk_1.wav", "ref_kiz_cocuk_2.wav"],
}

TUM_8_REFERANS_SES = [
    "ref_erkek_1.wav", "ref_erkek_2.wav",
    "ref_erkek_cocuk_1.wav", "ref_erkek_cocuk_2.wav",
    "ref_kadin_1.wav", "ref_kadin_2.wav",
    "ref_kiz_cocuk_1.wav", "ref_kiz_cocuk_2.wav",
]

YERLESIK_8_SES_STEMLERI = {
    "ref_erkek_1", "ref_erkek_2",
    "ref_erkek_cocuk_1", "ref_erkek_cocuk_2",
    "ref_kadin_1", "ref_kadin_2",
    "ref_kiz_cocuk_1", "ref_kiz_cocuk_2",
}

ANA_REF_ERKEK = "ref_erkek_1.wav"
ANA_REF_KADIN = "ref_kadin_1.wav"

SPARK_HF_MODEL_ID = "IbrahimSalah/Arabic-TTS-Spark"
AKTIF_MOTOR_TERCIHI = "SPARK_ARABIC"

DIREKT_TTS_SES_HARITASI: Dict[str, Dict[str, str]] = {
    "ref_erkek_1":       {"voice": "ar-SA-HamedNeural",   "pitch": "+0Hz",  "rate": "-5%"},
    "ref_erkek_2":       {"voice": "ar-EG-ShakirNeural",  "pitch": "-2Hz",  "rate": "-4%"},
    "ref_kadin_1":       {"voice": "ar-SA-ZariyahNeural", "pitch": "+0Hz",  "rate": "-5%"},
    "ref_kadin_2":       {"voice": "ar-EG-SalmaNeural",   "pitch": "+0Hz",  "rate": "-4%"},
    "ref_erkek_cocuk_1": {"voice": "ar-EG-ShakirNeural",  "pitch": "+8Hz",  "rate": "+3%"},
    "ref_erkek_cocuk_2": {"voice": "ar-SA-HamedNeural",   "pitch": "+7Hz",  "rate": "+2%"},
    "ref_kiz_cocuk_1":   {"voice": "ar-EG-SalmaNeural",   "pitch": "+8Hz",  "rate": "+3%"},
    "ref_kiz_cocuk_2":   {"voice": "ar-SA-ZariyahNeural", "pitch": "+6Hz",  "rate": "+2%"},
}

YETISKIN_ROLLER = [
    "anne", "baba", "bey", "hanım", "hanim", "öğretmen", "ogretmen", "doktor", "satıcı", "satici",
    "bakkal", "görevli", "gorevli", "sekreter", "profesör", "profesor", "ihtiyar", "mühendis", "muhendis",
    "rehber", "teknisyen", "balıkçı", "balikci", "kuaför", "kuafor", "hostes", "ressam",
    "müşteri", "musteri", "kütüphaneci", "kutuphaneci", "eczacı", "eczaci", "müdür", "mudur", "memur", "imam",
    "dede", "nine", "amca", "teyze", "hala", "dayı", "dayi", "komşu", "komsu",
    "polis", "şoför", "sofor", "garson", "aşçı", "asci", "çiftçi", "ciftci", "kasap", "terzi",
    "dişçi", "disci", "hemşire", "hemsire", "ev sahibi", "emlakçı", "emlakci", "avukat", "hakim", "uzman", "muallim"
]

# "öğrenci" yetişkin/genç sınıf diyaloglarında da geçtiği için yalnızca net çocuk ifadeleri çocuk sesine atanır
COCUK_ROLLER = [
    "çocuk", "cocuk", "oğul", "ogul", "kızım", "kizim", "oğlum", "oglum",
    "torun", "küçük", "kucuk", "bebek", "kardeş", "kardes", "yavrum"
]

from core.expressive_parser import hazirla_ifade_plani
from core.omnivoice_sidecar import OmniVoiceSidecarManager, omnivoice_duygu_instruct_uyarla, omnivoice_instruct_olustur, omnivoice_rol_varsayilan_tohumu
from core.language_phonetics import (
    GLOBAL_ENGINE_IDS,
    dil_akustik_metin_hazirla,
    dil_cumlelere_bol,
    edge_ses_sec,
    model_yerelde_hazir_mi,
    LOCAL_ROLE_PROFILES,
    rol_anahtari_cozumle,
    sentez_dili_bilgisi,
)
from core.arabic_phonetics import (
    BOLUNMEZ_ARAPCA_EDATLAR,
    arapca_harekeleri_soy,
    BOLUNMEZ_ARAPCA_EDATLAR_HAREKESIZ,
)

_TR_HARF_HARITASI = str.maketrans({"İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç"})


def tr_kucult(metin: str) -> str:
    """Türkçe büyük İ/I harflerini bozmadan küçük harfe çevirir."""
    return str(metin or "").translate(_TR_HARF_HARITASI).lower().replace("i\u0307", "i").strip()


def rol_tahmin_et(konusmaci_adi: str, cinsiyet: str = "E") -> str:
    cins = "K" if str(cinsiyet or "E").strip().upper().startswith("K") else "E"
    kucuk = tr_kucult(konusmaci_adi)
    if any(k in kucuk for k in YETISKIN_ROLLER):
        return f"yetiskin_{cins}"
    if any(k in kucuk for k in COCUK_ROLLER):
        return f"cocuk_{cins}"
    return f"yetiskin_{cins}"


def yerlesik_ref_ses_mi(yol_veya_ad: str | Path) -> bool:
    """Verilen ses dosyasının yerleşik 8 hazır stüdyo sesinden biri olup olmadığını döndürür."""
    stem = Path(str(yol_veya_ad or "")).stem.lower()
    temiz_stem = re.sub(r"_[0-9a-f]{12}$", "", stem)
    return temiz_stem in YERLESIK_8_SES_STEMLERI


def _eski_gecici_onbellek_dosyalarini_temizle(maks_yas_saniye: int = 3600) -> None:
    """REF_CACHE_DIR içinde kalan geçici (_play_, _decode_, _direkt_tts_, _tmp_) dosyaları temizler."""
    if not REF_CACHE_DIR.exists():
        return
    simdi = time.time()
    gecici_onekler = ("_play_", "_decode_", "_direkt_tts_", "_tmp_")
    try:
        for p in REF_CACHE_DIR.iterdir():
            if p.is_file() and p.name.startswith(gecici_onekler):
                try:
                    if (simdi - p.stat().st_mtime) > maks_yas_saniye:
                        p.unlink()
                except OSError:
                    pass
    except Exception:
        pass


# ==============================================================================
# 1.A. İŞ PARÇACIĞI GÜVENLİ İPTAL ANAHTARI (CancelToken)
# ==============================================================================
class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    def reset(self) -> None:
        self._event.clear()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()


DONANIM_PROFILLERI: Dict[str, Dict[str, Any]] = {
    "PRO_STUDYO_12GB_USTU": {
        "kod": "PRO_STUDYO_12GB_USTU",
        "ad": "🚀 Kademe 1: Pro Stüdyo Tam Kapasite (10 GB / 12 GB+ VRAM)",
        "max_token_ust_sinir": 1180,
        "kelime_token_carpani": 55,
        "bolme_esigi_kelime": 16,
        "parca_maks_kelime": 12,
        "her_uretimde_cache_temizle": False,
        "aciklama": "16 kelimeye kadar tek nefeste, daha uzun cümleleri ise bağlaç sınırlarından doğal nefes gruplarıyla üretir.",
    },
    "DENGELI_8GB": {
        "kod": "DENGELI_8GB",
        "ad": "⚖️ Kademe 2: Dengeli Stüdyo Performansı (7 GB – 10 GB VRAM)",
        "max_token_ust_sinir": 1050,
        "kelime_token_carpani": 54,
        "bolme_esigi_kelime": 15,
        "parca_maks_kelime": 11,
        "her_uretimde_cache_temizle": False,
        "aciklama": "15 kelimeye kadar tek nefeste okur, uzun cümleleri bağlaç sınırlarından kesintisiz nefes gruplarına böler.",
    },
    "HAFIF_4_6GB": {
        "kod": "HAFIF_4_6GB",
        "ad": "⚡ Kademe 3: Hafif ve Hızlı Laptop Modu (4 GB – 6 GB VRAM)",
        "max_token_ust_sinir": 980,
        "kelime_token_carpani": 52,
        "bolme_esigi_kelime": 14,
        "parca_maks_kelime": 10,
        "her_uretimde_cache_temizle": True,
        "aciklama": "14 kelimeye kadar tek nefeste okur; daha uzun cümleleri doğal nefes gruplarıyla sıfır kesilmeyle üretir.",
    },
    "CPU_MODU": {
        "kod": "CPU_MODU",
        "ad": "💻 Kademe 4: CPU (İşlemci) Modu (GPU Kullanmadan Üretim)",
        "max_token_ust_sinir": 850,
        "kelime_token_carpani": 50,
        "bolme_esigi_kelime": 12,
        "parca_maks_kelime": 9,
        "her_uretimde_cache_temizle": False,
        "aciklama": "Ekran kartı belleğini kullanmadan işlemci (CPU) üzerinde güvenli üretim yapar.",
    },
}

_OZEL_REF_METIN_HARITASI: Dict[str, str] = {}
_OZEL_REF_KATEGORI_HARITASI: Dict[str, Dict[str, str]] = {}


def ozel_referans_metni_kaydet(ses_yolu_veya_ad: str, arapca_metin: str) -> None:
    temiz = str(arapca_metin or "").strip()
    anahtar_ad = os.path.basename(str(ses_yolu_veya_ad)).lower()
    anahtar_stem = Path(str(ses_yolu_veya_ad)).stem.lower()
    anahtar_tam = str(ses_yolu_veya_ad)
    if temiz:
        _OZEL_REF_METIN_HARITASI[anahtar_ad] = temiz
        _OZEL_REF_METIN_HARITASI[anahtar_stem] = temiz
        _OZEL_REF_METIN_HARITASI[anahtar_tam] = temiz
    else:
        _OZEL_REF_METIN_HARITASI.pop(anahtar_ad, None)
        _OZEL_REF_METIN_HARITASI.pop(anahtar_stem, None)
        _OZEL_REF_METIN_HARITASI.pop(anahtar_tam, None)


def ozel_referans_kategori_kaydet(ses_yolu_veya_ad: str, cinsiyet: str = "E", kategori: str = "yetiskin_E") -> None:
    """Özel eklenen referans seslerin cinsiyet ve rol kategorisini Direkt TTS eşleştirmesi için kaydeder."""
    cins = "K" if str(cinsiyet or "E").upper().startswith("K") else "E"
    kat = str(kategori or f"yetiskin_{cins}").strip()
    bilgi = {"cinsiyet": cins, "kategori": kat}
    anahtar_ad = os.path.basename(str(ses_yolu_veya_ad)).lower()
    anahtar_stem = Path(str(ses_yolu_veya_ad)).stem.lower()
    anahtar_tam = str(ses_yolu_veya_ad)
    _OZEL_REF_KATEGORI_HARITASI[anahtar_ad] = bilgi
    _OZEL_REF_KATEGORI_HARITASI[anahtar_stem] = bilgi
    _OZEL_REF_KATEGORI_HARITASI[anahtar_tam] = bilgi


def referans_metni_getir(
    wav_dosya_adi: str,
    ozel_metin: Optional[str] = None,
    ozel_ref_metin: Optional[str] = None,
    **kwargs,
) -> str:
    """
    Referans sese ait Arapça metni döndürür.
    KRİTİK KORUMA:
    - Yerleşik 8 hazır ses için her zaman kendi REF_METIN_1 veya REF_METIN_2 metnini döndürür.
    - Kullanıcı tarafından eklenen özel seslerde ('ozel_...') metin boş bırakılmışsa
      ASLA 'REF_METIN_1' döndürmez; '' (boş metin) döndürür.
    """
    secilen_ozel = ozel_metin if ozel_metin is not None else ozel_ref_metin
    if secilen_ozel is not None and str(secilen_ozel).strip():
        return str(secilen_ozel).strip()

    tam_str = str(wav_dosya_adi)
    ad = os.path.basename(tam_str).lower()
    stem = Path(tam_str).stem.lower()
    temiz_stem = re.sub(r"_[0-9a-f]{12}$", "", stem)

    for aday in (tam_str, ad, stem, temiz_stem):
        if aday in _OZEL_REF_METIN_HARITASI:
            return _OZEL_REF_METIN_HARITASI[aday]

    if yerlesik_ref_ses_mi(tam_str):
        if "_2" in ad:
            return REF_METIN_2
        return REF_METIN_1

    return ""


import torch
import soundfile as sf
from scipy import signal


def _frozen_jit_script_korumasi() -> None:
    # PyInstaller EXE modunda torch.jit.script 'could not get source code' verirse eager moda düşer.
    if not getattr(sys, "frozen", False):
        return
    try:
        os.environ.setdefault("NUMBA_CACHE_DIR", str(Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "LumaVoxStudio" / "numba_cache"))
        if getattr(torch.jit, "_lumavox_safe_script", False):
            return
        _orig_script = torch.jit.script

        def _guvenli_script(obj=None, *args, **kwargs):
            if obj is None:
                return lambda fn: _guvenli_script(fn, *args, **kwargs)
            try:
                return _orig_script(obj, *args, **kwargs)
            except OSError as _je:
                if "source code" in str(_je).lower():
                    return obj
                raise

        torch.jit.script = _guvenli_script  # type: ignore
        torch.jit._lumavox_safe_script = True  # type: ignore
    except Exception:
        pass

_frozen_jit_script_korumasi()


def _chatterbox_guvenli_filigran_hazirla() -> None:
    # perth (resemble-perth) paketi None ise veya PyInstaller içinde eksik ağırlık yüzünden
    # AssertionError/FileNotFoundError fırlatırsa Chatterbox yüklemesinin çökmesini önler.
    try:
        import perth  # type: ignore

        if getattr(perth, "_lumavox_safe_wrapped", False):
            return

        class _DummyWatermarker:
            def __init__(self, *args, **kwargs):
                pass

            def apply_watermark(self, wav, sample_rate=None, *args, **kwargs):
                return wav

        orig_cls = getattr(perth, "PerthImplicitWatermarker", None)
        if orig_cls is None:
            perth.PerthImplicitWatermarker = _DummyWatermarker  # type: ignore
        else:
            def _guvenli_perth_fabrika(*args, **kwargs):
                try:
                    return orig_cls(*args, **kwargs)
                except Exception:
                    return _DummyWatermarker()

            perth.PerthImplicitWatermarker = _guvenli_perth_fabrika  # type: ignore
        perth._lumavox_safe_wrapped = True  # type: ignore
    except Exception:
        pass

def _yuksek_kalite_resample(veri: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Anti-aliasing filtreli yüksek kaliteli yeniden örnekleme (soxr / resample_poly)."""
    if orig_sr == target_sr or veri.size == 0:
        return veri.astype(np.float32)
    try:
        import soxr
        return soxr.resample(veri, orig_sr, target_sr, quality="VHQ").astype(np.float32)
    except Exception:
        ortak = math.gcd(int(orig_sr), int(target_sr))
        up = int(target_sr) // ortak
        down = int(orig_sr) // ortak
        return signal.resample_poly(veri, up, down).astype(np.float32)


# ==============================================================================
# 1.B. PYTORCH VE DAHİLİ TORCHAUDIO (MelSpectrogram) KÖPRÜSÜ
# ==============================================================================
try:
    import torch._higher_order_ops.utils as _hop_utils
    if not hasattr(_hop_utils, "setup_compilation_env"):
        _hop_utils.setup_compilation_env = lambda *args, **kwargs: nullcontext()
except Exception:
    pass

try:
    import torch._dynamo._trace_wrapped_higher_order_op as _dyn_hop
    if not hasattr(_dyn_hop, "TransformGetItemToIndex"):
        _dyn_hop.TransformGetItemToIndex = type("TransformGetItemToIndex", (), {})
except Exception:
    pass


def _dahili_torchaudio_koprusunu_kur():
    try:
        import torchaudio
        import torchaudio.transforms as TT
        if hasattr(TT, "MelSpectrogram") and hasattr(TT, "Resample"):
            return
    except Exception:
        pass

    sahte_ta = types.ModuleType("torchaudio")
    sahte_ta.__version__ = torch.__version__
    sahte_ta.__spec__ = importlib.machinery.ModuleSpec("torchaudio", loader=None)

    sahte_transforms = types.ModuleType("torchaudio.transforms")
    sahte_transforms.__spec__ = importlib.machinery.ModuleSpec("torchaudio.transforms", loader=None)

    sahte_functional = types.ModuleType("torchaudio.functional")
    sahte_functional.__spec__ = importlib.machinery.ModuleSpec("torchaudio.functional", loader=None)

    def _ta_load(filepath, *args, **kwargs):
        data, sr = sf.read(str(filepath), dtype="float32")
        if data.ndim == 1:
            tensor = torch.from_numpy(data).unsqueeze(0)
        else:
            tensor = torch.from_numpy(data.T)
        return tensor, int(sr)

    def _ta_save(filepath, src, sample_rate, *args, **kwargs):
        arr = src.detach().cpu().numpy()
        if arr.ndim > 1 and arr.shape[0] <= 2:
            arr = arr.T
        sf.write(str(filepath), arr, int(sample_rate), subtype="PCM_16")

    class _Resample(torch.nn.Module):
        def __init__(self, orig_freq: int = 16000, new_freq: int = 16000, *args, **kwargs):
            super().__init__()
            self.orig_freq = int(orig_freq)
            self.new_freq = int(new_freq)

        def forward(self, waveform: torch.Tensor) -> torch.Tensor:
            if self.orig_freq == self.new_freq:
                return waveform
            device = waveform.device
            dtype = waveform.dtype
            np_wav = waveform.detach().cpu().float().numpy()
            son_boyut = np_wav.shape[-1]
            yeni_boyut = int(round(son_boyut * float(self.new_freq) / float(self.orig_freq)))
            yeniden = signal.resample(np_wav, yeni_boyut, axis=-1)
            return torch.from_numpy(yeniden).to(device=device, dtype=dtype)

    class _SpectrogramSub(torch.nn.Module):
        def __init__(self, win_length: int):
            super().__init__()
            self.register_buffer("window", torch.hann_window(win_length), persistent=True)

    class _MelScaleSub(torch.nn.Module):
        def __init__(self, fb_tensor: torch.Tensor):
            super().__init__()
            self.register_buffer("fb", fb_tensor, persistent=True)

    class _MelSpectrogram(torch.nn.Module):
        def __init__(
            self,
            sample_rate: int = 16000,
            n_fft: int = 400,
            win_length: Optional[int] = None,
            hop_length: Optional[int] = None,
            f_min: float = 0.0,
            f_max: Optional[float] = None,
            pad: int = 0,
            n_mels: int = 128,
            window_fn: Callable = torch.hann_window,
            power: float = 2.0,
            normalized: bool = False,
            wkwargs: Optional[dict] = None,
            center: bool = True,
            pad_mode: str = "reflect",
            onesided: Optional[bool] = None,
            norm: Optional[str] = None,
            mel_scale: str = "htk",
            **kwargs,
        ):
            super().__init__()
            self.sample_rate = int(sample_rate)
            self.n_fft = int(n_fft)
            self.win_length = int(win_length) if win_length is not None else self.n_fft
            self.hop_length = int(hop_length) if hop_length is not None else self.win_length // 2
            self.pad = int(pad)
            self.power = float(power) if power is not None else 1.0
            self.normalized = bool(normalized)
            self.center = bool(center)
            self.pad_mode = pad_mode
            self.n_mels = int(n_mels)
            self.f_min = float(f_min)
            self.f_max = float(f_max) if f_max is not None else float(self.sample_rate // 2)

            import librosa
            mel_np = librosa.filters.mel(
                sr=self.sample_rate,
                n_fft=self.n_fft,
                n_mels=self.n_mels,
                fmin=self.f_min,
                fmax=self.f_max,
                htk=(mel_scale == "htk"),
                norm=norm,
            )
            fb_tensor = torch.from_numpy(mel_np.T).float()
            self.spectrogram = _SpectrogramSub(self.win_length)
            self.mel_scale = _MelScaleSub(fb_tensor)

        def forward(self, waveform: torch.Tensor) -> torch.Tensor:
            orig_shape = waveform.shape
            if waveform.ndim == 1:
                waveform = waveform.unsqueeze(0)
            elif waveform.ndim == 3:
                waveform = waveform.reshape(-1, orig_shape[-1])

            if self.pad > 0:
                waveform = torch.nn.functional.pad(waveform, (self.pad, self.pad), mode="constant")

            win = self.spectrogram.window.to(device=waveform.device, dtype=waveform.dtype)
            spec_c = torch.stft(
                waveform,
                n_fft=self.n_fft,
                hop_length=self.hop_length,
                win_length=self.win_length,
                window=win,
                center=self.center,
                pad_mode=self.pad_mode,
                normalized=self.normalized,
                onesided=True,
                return_complex=True,
            )
            spec = spec_c.abs()
            if self.power != 1.0:
                spec = spec.pow(self.power)

            fb = self.mel_scale.fb.to(device=spec.device, dtype=spec.dtype)
            mel_spec = torch.matmul(spec.transpose(-1, -2), fb).transpose(-1, -2)

            if len(orig_shape) == 1:
                return mel_spec.squeeze(0)
            elif len(orig_shape) == 3:
                return mel_spec.reshape(orig_shape[0], orig_shape[1], self.n_mels, -1)
            return mel_spec

    sahte_ta.load = _ta_load
    sahte_ta.save = _ta_save
    sahte_transforms.Resample = _Resample
    sahte_transforms.MelSpectrogram = _MelSpectrogram
    sahte_functional.resample = lambda waveform, orig_freq, new_freq, *a, **kw: _Resample(orig_freq, new_freq)(waveform)
    sahte_ta.transforms = sahte_transforms
    sahte_ta.functional = sahte_functional

    sys.modules["torchaudio"] = sahte_ta
    sys.modules["torchaudio.transforms"] = sahte_transforms
    sys.modules["torchaudio.functional"] = sahte_functional


_dahili_torchaudio_koprusunu_kur()


# ==============================================================================
# 2. TRANSFORMERS DynamicCache YAMASI
# ==============================================================================
try:
    import transformers
    transformers.logging.set_verbosity_error()
    from transformers.cache_utils import DynamicCache

    def _guvenli_get_seq_length(self, layer_idx=0):
        try:
            if hasattr(self, "key_cache") and len(self.key_cache) > layer_idx:
                kc = self.key_cache[layer_idx]
                if kc is not None and hasattr(kc, "shape") and len(kc.shape) >= 2:
                    return int(kc.shape[-2])
            if hasattr(self, "_seen_tokens") and self._seen_tokens is not None:
                return int(self._seen_tokens)
            if hasattr(self, "value_cache") and len(self.value_cache) > layer_idx:
                vc = self.value_cache[layer_idx]
                if vc is not None and hasattr(vc, "shape") and len(vc.shape) >= 2:
                    return int(vc.shape[-2])
            return 0
        except Exception:
            return 0

    DynamicCache.get_seq_length = _guvenli_get_seq_length

    if not hasattr(DynamicCache, "seen_tokens"):
        DynamicCache.seen_tokens = property(lambda self: self.get_seq_length())
    if not hasattr(DynamicCache, "get_usable_length"):
        DynamicCache.get_usable_length = lambda self, new_seq_length, layer_idx=0: self.get_seq_length(layer_idx)
    if not hasattr(DynamicCache, "get_max_length"):
        DynamicCache.get_max_length = lambda self: None
except Exception:
    pass


# ==============================================================================
# 3. 4 KADEMELİ GPU / GERÇEK BOŞ VRAM ANALİZİ VE DONANIM OPTİMİZASYONU
# ==============================================================================
def vram_miktarina_gore_kademe_belirle(toplam_gb: float, cuda_aktif: bool = True, bos_gb: Optional[float] = None) -> str:
    if not cuda_aktif or toplam_gb <= 0.1:
        return "CPU_MODU"
    etkin_gb = bos_gb if (bos_gb is not None and bos_gb > 0.5) else toplam_gb
    if toplam_gb >= 9.6 and etkin_gb >= 6.5:
        return "PRO_STUDYO_12GB_USTU"
    if toplam_gb >= 6.8 and etkin_gb >= 4.2:
        return "DENGELI_8GB"
    return "HAFIF_4_6GB"

_NVML_LIB = None
_NVML_HANDLE = None


def gpu_sicakligi_oku() -> Optional[int]:
    """
    NVIDIA GPU çekirdek sıcaklığını (°C) okur.
    1. Katman: Windows nvml.dll üzerinden (0.1 ms, alt süreç açmadan) doğrudan okur.
    2. Katman: nvidia-smi.exe tam yollarıyla yedek okuma yapar.
    """
    global _NVML_LIB, _NVML_HANDLE
    if not torch.cuda.is_available():
        return None

    # 1. KATMAN: Doğrudan NVML (nvml.dll) C-API Okuması (En Hızlı ve Garantili Yöntem)
    if sys.platform == "win32":
        try:
            import ctypes
            if _NVML_LIB is None:
                aday_dll_yollari = [
                    "nvml.dll",
                    r"C:\Windows\System32\nvml.dll",
                    r"C:\Program Files\NVIDIA Corporation\NVSMI\nvml.dll",
                ]
                for dll_yol in aday_dll_yollari:
                    try:
                        lib = ctypes.WinDLL(dll_yol)
                        if lib.nvmlInit_v2() == 0:
                            handle = ctypes.c_void_p()
                            if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) == 0:
                                _NVML_LIB = lib
                                _NVML_HANDLE = handle
                                break
                    except Exception:
                        continue

            if _NVML_LIB is not None and _NVML_HANDLE is not None:
                c_temp = ctypes.c_uint(0)
                # 0 = NVML_TEMPERATURE_GPU
                if _NVML_LIB.nvmlDeviceGetTemperature(_NVML_HANDLE, 0, ctypes.byref(c_temp)) == 0:
                    derece = int(c_temp.value)
                    if 20 <= derece <= 115:
                        return derece
        except Exception:
            pass

    # 2. KATMAN: nvidia-smi.exe Yedek Okuma
    smi_yolu = shutil.which("nvidia-smi")
    if not smi_yolu and sys.platform == "win32":
        for aday in (
            r"C:\Windows\System32\nvidia-smi.exe",
            r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
        ):
            if os.path.exists(aday):
                smi_yolu = aday
                break

    if smi_yolu:
        try:
            res = subprocess.run(
                [smi_yolu, "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2.5,
                creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
            )
            if res.returncode == 0 and res.stdout:
                eslesme = re.search(r"(\d+)", res.stdout)
                if eslesme:
                    derece = int(eslesme.group(1))
                    if 20 <= derece <= 115:
                        return derece
        except Exception:
            pass
    return None
    
def gpu_vram_durumu_getir() -> Dict[str, Any]:
    if not torch.cuda.is_available():
        prof = DONANIM_PROFILLERI["CPU_MODU"]
        return {
            "aktif": False,
            "cihaz_adi": "CPU Modu (CUDA Bulunamadı)",
            "kullanilan_gb": 0.0,
            "ayrilan_gb": 0.0,
            "bos_gb": 0.0,
            "toplam_gb": 0.0,
            "yuzde": 0,
            "onerilen_profil": "CPU_MODU",
            "profil_detay": prof,
            "oneri_metni": f"{prof['ad']} — {prof['aciklama']}",
            "metin": "💻 CPU Modu",
        }
    try:
        cihaz_adi = torch.cuda.get_device_name(0)
        props = torch.cuda.get_device_properties(0)
        toplam_gb = props.total_memory / (1024 ** 3)
        kullanilan_gb = torch.cuda.memory_allocated(0) / (1024 ** 3)
        ayrilan_gb = torch.cuda.memory_reserved(0) / (1024 ** 3)

        try:
            bos_byte, top_byte = torch.cuda.mem_get_info(0)
            bos_gb = bos_byte / (1024 ** 3)
            sistem_kullanilan_gb = max(kullanilan_gb, (top_byte - bos_byte) / (1024 ** 3))
        except Exception:
            bos_gb = max(0.0, toplam_gb - ayrilan_gb)
            sistem_kullanilan_gb = kullanilan_gb

        yuzde = min(100, int(round((sistem_kullanilan_gb / max(0.1, toplam_gb)) * 100)))
        kademe_kodu = vram_miktarina_gore_kademe_belirle(toplam_gb, cuda_aktif=True, bos_gb=bos_gb)
        prof = DONANIM_PROFILLERI[kademe_kodu]

        return {
            "aktif": True,
            "cihaz_adi": cihaz_adi,
            "kullanilan_gb": round(kullanilan_gb, 2),
            "ayrilan_gb": round(ayrilan_gb, 2),
            "bos_gb": round(bos_gb, 2),
            "toplam_gb": round(toplam_gb, 2),
            "yuzde": yuzde,
            "onerilen_profil": kademe_kodu,
            "profil_detay": prof,
            "oneri_metni": f"{prof['ad']} — {prof['aciklama']}",
            "metin": f"🚀 {cihaz_adi} | Model VRAM: {kullanilan_gb:.2f} GB (Boş: {bos_gb:.1f}/{toplam_gb:.1f} GB)",
        }
    except Exception as e:
        prof = DONANIM_PROFILLERI["CPU_MODU"]
        return {
            "aktif": False,
            "cihaz_adi": "CUDA Hatası",
            "kullanilan_gb": 0.0,
            "ayrilan_gb": 0.0,
            "bos_gb": 0.0,
            "toplam_gb": 0.0,
            "yuzde": 0,
            "onerilen_profil": "CPU_MODU",
            "profil_detay": prof,
            "oneri_metni": tr('auto.studyo_motoru_78d4e4acad'),
            "metin": f"⚠️ GPU Hatası: {e}",
        }


def gpu_bellegini_optimize_et(
    studyo_motor: Optional["MuallimunStudyoSesMotoru"] = None,
    zorunlu_kademe_kodu: Optional[str] = None,
) -> Dict[str, Any]:
    bilgi = gpu_vram_durumu_getir()
    if zorunlu_kademe_kodu and zorunlu_kademe_kodu in DONANIM_PROFILLERI:
        secilen_kod = zorunlu_kademe_kodu
    else:
        secilen_kod = bilgi["onerilen_profil"]

    gc.collect()
    if torch.cuda.is_available():
        try:
            torch.backends.cudnn.benchmark = False
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            if hasattr(torch.cuda, "ipc_collect"):
                torch.cuda.ipc_collect()
        except Exception:
            pass
    else:
        try:
            cekirdek = max(2, (os.cpu_count() or 4) - 1)
            torch.set_num_threads(cekirdek)
        except Exception:
            pass

    if studyo_motor is not None:
        studyo_motor.donanim_kademesini_uygula(secilen_kod, kullanici_zorunlu=(zorunlu_kademe_kodu is not None))

    guncel = gpu_vram_durumu_getir()
    guncel["uygulanan_profil"] = secilen_kod
    guncel["profil_detay"] = DONANIM_PROFILLERI[secilen_kod]
    return guncel


# ==============================================================================
# 4. FASİH ARAPÇA FONETİK VAKIF, VASIL, ULAMA VE DOĞAL MSA ÖN-İŞLEME MOTORU
# ==============================================================================
from core.arabic_phonetics import (
    GUNES_HARFLERI_KUMESI,
    EL_TAKISI_OLMAYAN_KOKLER,
    IMLA_FONETIK_SOZLUGU,
    OZEL_ISIMLER_TENVINSIZ_KUMESI,
    TENVINI_KORUNACAK_YALIN_KELIMELER,
    _tenvin_fethi_acik_nuna_cevir,
    _ibtida_vasil_harekesi_ata,
    hareke_siralamasini_normallestir,
    _gunes_harfi_idgamini_duzenle,
    kelime_sonunu_vakif_yap,
    arapca_akustik_metin_hazirla,
    _referans_prompt_metni_hazirla,
)


# ==============================================================================
# 5. ÖZEL REFERANS SES İÇ BOŞLUK SIKIŞTIRICI, CIZIRTI DENETLEYİCİ VE DSP MASTERING
# ==============================================================================
def _ozel_referans_ses_ic_bosluk_sikistir(
    audio: np.ndarray,
    sample_rate: int = 24000,
    maks_ic_bosluk_ms: float = 420.0,
    hedef_ic_bosluk_ms: float = 220.0,
    maks_toplam_sure_sn: float = 12.0,
    metin_var_mi: bool = False,
) -> np.ndarray:
    """
    Kullanıcının eklediği özel referans seslerde doğal nefes ve konuşma ritmini koruyarak
    aşırı uzun (280 ms üstü) ölü sessizlik koridorlarını 150 ms doğal nefes payına sıkıştırır,
    birleştirme noktalarında 15 ms Raised-Cosine yumuşatma uygular ve sondaki ölü kuyruğu kırpar.
    """
    veri = np.asarray(audio, dtype=np.float32).flatten()
    if veri.size < int(sample_rate * 0.4):
        return veri

    veri = veri - np.mean(veri)
    tepe = float(np.max(np.abs(veri)))
    if tepe < 1e-5:
        return veri
    veri = (veri / tepe) * 0.891

    win_len = max(1, int(sample_rate * 0.020))
    kernel = np.ones(win_len, dtype=np.float32) / float(win_len)
    rms = np.sqrt(np.convolve(veri ** 2, kernel, mode="same")[:veri.size] + 1e-12)
    rms_tepe = float(np.max(rms)) if np.max(rms) > 1e-6 else 1.0

    # Nefes ve hafif son harfleri korumak için hassas eşik (%2.5)
    aktif_maske = rms > (rms_tepe * 0.025)
    if not np.any(aktif_maske):
        return veri

    maks_bosluk_ornek = int(sample_rate * (maks_ic_bosluk_ms / 1000.0))
    hedef_bosluk_ornek = int(sample_rate * (hedef_ic_bosluk_ms / 1000.0))
    min_ada_ornek = int(sample_rate * 0.075)

    fark = np.diff(aktif_maske.astype(np.int8))
    baslar = list(np.where(fark == 1)[0] + 1)
    sonlar = list(np.where(fark == -1)[0] + 1)
    if aktif_maske[0]:
        baslar.insert(0, 0)
    if aktif_maske[-1]:
        sonlar.append(veri.size)

    ham_adalar: List[Tuple[int, int]] = []
    for b, s in zip(baslar, sonlar):
        if s - b >= min_ada_ornek:
            ham_adalar.append((b, s))

    if not ham_adalar:
        return veri

    birlesik_adalar: List[List[int]] = [[ham_adalar[0][0], ham_adalar[0][1]]]
    for b, s in ham_adalar[1:]:
        if b - birlesik_adalar[-1][1] <= maks_bosluk_ornek:
            birlesik_adalar[-1][1] = s
        else:
            birlesik_adalar.append([b, s])

    parcalar: List[np.ndarray] = []
    ara_sessizlik = np.zeros(hedef_bosluk_ornek, dtype=np.float32)
    # 22 ms Raised-Cosine yumuşak geçiş (Zero-crossing tıklamalarını önler)
    fade_n = max(1, int(sample_rate * 0.022))
    giris_egrisi = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
    cikis_egrisi = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))

    bas_pad = int(sample_rate * 0.060)
    son_pad = int(sample_rate * 0.095)

    for idx, (b, s) in enumerate(birlesik_adalar):
        b_pay = max(0, b - (bas_pad if idx == 0 else int(sample_rate * 0.035)))
        s_pay = min(veri.size, s + (son_pad if idx == len(birlesik_adalar) - 1 else int(sample_rate * 0.045)))
        dilim = veri[b_pay:s_pay].copy()
        if dilim.size > fade_n * 3:
            dilim[:fade_n] *= giris_egrisi
            dilim[-fade_n:] *= cikis_egrisi
        parcalar.append(dilim)
        if idx < len(birlesik_adalar) - 1:
            parcalar.append(ara_sessizlik)

    sikistirilmis = np.concatenate(parcalar).astype(np.float32)

    etkin_maks_sn = max(float(maks_toplam_sure_sn), 20.0) if metin_var_mi else float(maks_toplam_sure_sn)
    maks_ornek = int(sample_rate * etkin_maks_sn)
    if sikistirilmis.size > maks_ornek:
        cerceve = max(1, int(sample_rate * 0.005))
        if (not metin_var_mi) and sikistirilmis.size >= int(maks_ornek * 1.12):
            # Metinsiz uzun referanslarda en yoğun ve kırpılmasız (clipping'siz) 12 sn konuşma penceresini seç
            adim_ornek = max(cerceve, int(sample_rate * 0.250))
            en_iyi_bas = 0
            en_iyi_skor = -1.0
            for bas_aday in range(0, sikistirilmis.size - maks_ornek + 1, adim_ornek):
                penc = sikistirilmis[bas_aday : bas_aday + maks_ornek]
                p_abs = np.abs(penc)
                konusma_orani = float(np.mean(p_abs > 0.025))
                p_rms = float(np.sqrt(np.mean(penc * penc) + 1e-12))
                kirpilma_cezasi = 0.65 if float(np.max(p_abs)) > 0.97 else 1.0
                skor = konusma_orani * (0.4 + min(0.6, p_rms * 3.0)) * kirpilma_cezasi
                if skor > en_iyi_skor:
                    en_iyi_skor = skor
                    en_iyi_bas = bas_aday

            # Başlangıç ve bitişi en yakın doğal nefes çukuruna (5 ms min enerji) hizala
            arama_b = min(int(sample_rate * 0.300), maks_ornek // 6)
            if en_iyi_bas > arama_b:
                b_dilim = sikistirilmis[en_iyi_bas - arama_b : en_iyi_bas + arama_b]
                tb_b = (b_dilim.size // cerceve) * cerceve
                if tb_b >= cerceve * 3:
                    en_b = np.sqrt(np.mean(b_dilim[:tb_b].reshape(-1, cerceve) ** 2, axis=1) + 1e-12)
                    en_iyi_bas = (en_iyi_bas - arama_b) + int(np.argmin(en_b)) * cerceve

            hedef_son = min(sikistirilmis.size, en_iyi_bas + maks_ornek)
            arama_s = min(int(sample_rate * 0.450), maks_ornek // 4)
            s_alt = max(en_iyi_bas + int(sample_rate * 3.0), hedef_son - arama_s)
            s_dilim = sikistirilmis[s_alt:hedef_son]
            tb_s = (s_dilim.size // cerceve) * cerceve
            kesim_son = hedef_son
            if tb_s >= cerceve * 3:
                en_s = np.sqrt(np.mean(s_dilim[:tb_s].reshape(-1, cerceve) ** 2, axis=1) + 1e-12)
                kesim_son = s_alt + int(np.argmin(en_s)) * cerceve

            sikistirilmis = sikistirilmis[en_iyi_bas:kesim_son].copy()
            bas_fade = min(int(sample_rate * 0.025), sikistirilmis.size // 8)
            if bas_fade > 1:
                sikistirilmis[:bas_fade] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, bas_fade, dtype=np.float32)))
        else:
            # Transkriptli kayıtlarda başlangıcı asla kaydırma; 20 sn sınırında en düşük enerjili noktadan yumuşat
            arama_ornek = min(int(sample_rate * 0.600), maks_ornek // 3)
            alt_sinir = max(1, maks_ornek - arama_ornek)
            dilim = sikistirilmis[alt_sinir:maks_ornek]
            tam_boy = (dilim.size // cerceve) * cerceve
            kesim_noktasi = maks_ornek
            if tam_boy >= cerceve * 3:
                enerji = np.sqrt(np.mean(dilim[:tam_boy].reshape(-1, cerceve) ** 2, axis=1) + 1e-12)
                kesim_noktasi = alt_sinir + int(np.argmin(enerji)) * cerceve
            kesim_noktasi = max(int(sample_rate * 3.0), min(maks_ornek, kesim_noktasi))
            sikistirilmis = sikistirilmis[:kesim_noktasi].copy()

        son_fade = min(int(sample_rate * 0.075), sikistirilmis.size // 4)
        if son_fade > 0:
            son_e = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, son_fade, dtype=np.float32)))
            sikistirilmis[-son_fade:] *= son_e

    son_tepe = float(np.max(np.abs(sikistirilmis)))
    if son_tepe > 1e-6:
        sikistirilmis = (sikistirilmis / son_tepe) * 0.891
    return sikistirilmis


def _ses_cizirti_veya_bozuk_mu(
    wav_np: np.ndarray, sample_rate: int = 24000, kelime_sayisi: int = 1
) -> bool:
    """
    Üretilen sesin boş, kesik, aşırı uzun halüsinasyon veya konuşma içermeyen
    cızırtı/gürültü/robotik vızıltı olup olmadığını tüm cümle boyunca 4 boyutlu denetler.
    """
    veri = np.asarray(wav_np, dtype=np.float32).flatten()
    if veri.size < int(sample_rate * (0.10 if kelime_sayisi <= 1 else 0.16)) or not np.all(np.isfinite(veri)):
        return True

    veri = veri - float(np.mean(veri))
    ilk_darbe = min(int(sample_rate * 0.018), veri.size // 8)
    if ilk_darbe > 0:
        veri = veri.copy()
        veri[:ilk_darbe] *= np.linspace(0.0, 1.0, ilk_darbe, dtype=np.float32)

    sure_sn = float(veri.size) / float(max(1, sample_rate))
    k_sayisi = max(1, int(kelime_sayisi))
    min_beklenen_sure = 0.10 if k_sayisi <= 1 else max(0.38, min(2.2, k_sayisi * 0.14))
    maks_beklenen_sure = 3.2 if k_sayisi <= 1 else max(4.2, min(28.0, k_sayisi * 1.45 + 1.2))
    if sure_sn < min_beklenen_sure or sure_sn > maks_beklenen_sure:
        return True

    mutlak_tepe = float(np.max(np.abs(veri)))
    if mutlak_tepe < 0.012:
        return True

    cerceve_boyu = max(1, int(sample_rate * 0.025))
    tam_boy = (veri.size // cerceve_boyu) * cerceve_boyu
    if tam_boy < cerceve_boyu * (4 if k_sayisi <= 1 else 5):
        return True

    matris = veri[:tam_boy].reshape(-1, cerceve_boyu)
    cerceve_rms = np.sqrt(np.mean(matris ** 2, axis=1) + 1e-12)
    ref_rms = float(np.percentile(cerceve_rms, 95))
    if ref_rms < 0.004:
        return True

    aktif_maske = cerceve_rms > (ref_rms * 0.10)
    aktif_rms = cerceve_rms[aktif_maske]
    min_aktif_cerceve = 2 if k_sayisi <= 1 else max(5, min(24, int(k_sayisi * 2.0)))
    if aktif_rms.size < min_aktif_cerceve:
        return True

    # 1. Zarf (RMS) Değişim Katsayısı: Sabit osilasyon veya tek düze vızıltıyı yakalar
    degisim_katsayisi = float(np.std(aktif_rms)) / max(1e-6, float(np.mean(aktif_rms)))
    if (sure_sn > 0.85 and degisim_katsayisi < 0.085) or (sure_sn <= 0.85 and degisim_katsayisi < 0.045):
        return True

    # 2. Genel ve Kuyruk (Son %30) Sıfır Geçiş Oranı (ZCR) Kontrolü
    aktif_cerceveler = matris[aktif_maske]
    isaret_degisimi = np.mean(np.diff(np.signbit(aktif_cerceveler), axis=1), axis=1)
    ort_zcr = float(np.mean(isaret_degisimi))
    if ort_zcr > 0.45:
        return True
    if isaret_degisimi.size >= 10:
        kuyruk_zcr = float(np.mean(isaret_degisimi[int(isaret_degisimi.size * 0.70) :]))
        if kuyruk_zcr > 0.48:
            return True

    # 3. Spektral Tıslama Oranı (>5.5 kHz enerji / Toplam enerji)
    aktif_tek_dizi = aktif_cerceveler.flatten()
    if aktif_tek_dizi.size >= 512:
        spektrum = np.abs(np.fft.rfft(aktif_tek_dizi)) ** 2
        frekanslar = np.fft.rfftfreq(aktif_tek_dizi.size, d=1.0 / float(sample_rate))
        toplam_guc = float(np.sum(spektrum)) + 1e-12
        tiz_guc = float(np.sum(spektrum[frekanslar >= 5500.0]))
        if (tiz_guc / toplam_guc) > 0.58:
            return True

    # 4. Tüm Cümleye Yayılı İnsan Sesi Perdesi (80Hz - 420Hz Harmonik Voicing Kontrolü)
    min_lag = max(2, int(sample_rate / 420.0))
    maks_lag = min(cerceve_boyu - 2, int(sample_rate / 80.0))
    ornek_indisler = np.linspace(0, len(aktif_cerceveler) - 1, min(48, len(aktif_cerceveler)), dtype=int)
    sesli_cerceve_sayisi = 0
    en_yuksek_harmonik = 0.0
    for idx_cr in ornek_indisler:
        cr = aktif_cerceveler[idx_cr]
        cr_merkez = cr - float(np.mean(cr))
        enerji = float(np.dot(cr_merkez, cr_merkez))
        if enerji < 1e-7:
            continue
        oto = np.correlate(cr_merkez, cr_merkez, mode="full")[cerceve_boyu - 1 :]
        if maks_lag > min_lag and maks_lag < oto.size:
            harmonik_tepe = float(np.max(oto[min_lag:maks_lag])) / enerji
            if harmonik_tepe > en_yuksek_harmonik:
                en_yuksek_harmonik = harmonik_tepe
            if harmonik_tepe >= 0.38:
                sesli_cerceve_sayisi += 1

    voicing_orani = float(sesli_cerceve_sayisi) / float(max(1, len(ornek_indisler)))
    if en_yuksek_harmonik < 0.34 or voicing_orani < 0.18:
        return True

    return False


def _ses_dogallik_puani_hesapla(wav_np: np.ndarray, sample_rate: int = 24000, kelime_sayisi: int = 1) -> float:
    """Cızırtılı seslere sıfır puan verir; sağlam seslerde harmonik netlik ve dinamizmi puanlar."""
    if _ses_cizirti_veya_bozuk_mu(wav_np, sample_rate=sample_rate, kelime_sayisi=kelime_sayisi):
        return 0.0
    veri = np.asarray(wav_np, dtype=np.float32).flatten()
    cerceve_boyu = max(1, int(sample_rate * 0.025))
    tam_boy = (veri.size // cerceve_boyu) * cerceve_boyu
    matris = veri[:tam_boy].reshape(-1, cerceve_boyu)
    cerceve_rms = np.sqrt(np.mean(matris ** 2, axis=1) + 1e-12)
    tepe_rms = float(np.max(cerceve_rms))
    aktif_rms = cerceve_rms[cerceve_rms > (tepe_rms * 0.12)]
    if aktif_rms.size < 3:
        return 0.05
    cv = float(np.std(aktif_rms)) / max(1e-6, float(np.mean(aktif_rms)))
    return min(1.5, cv)


def ses_dosyasi_bozuk_mu(dosya_yolu: str | Path, kelime_sayisi: int = 1) -> Tuple[bool, str]:
    """Diskteki mevcut bir ses dosyasının cızırtılı veya bozuk olup olmadığını denetler."""
    yol_str = str(dosya_yolu or "")
    if not yol_str or not os.path.exists(yol_str) or os.path.getsize(yol_str) < 1000:
        return True, "Dosya eksik veya çok küçük"
    try:
        veri = _ses_dosyasini_guvenli_oku_np(yol_str, hedef_sr=24000)
        if _ses_cizirti_veya_bozuk_mu(veri, sample_rate=24000, kelime_sayisi=kelime_sayisi):
            return True, "Akustik cızırtı / gürültü tespit edildi"
        return False, "Sağlam"
    except Exception as e:
        return True, f"Okuma hatası: {e}"


def _token_tekrar_dongusu_var_mi(token_dizisi: List[int]) -> bool:
    """Üretilen semantik tokenlarda aynı 1-4 tokenlık kalıbın arka arkaya 16+ kez tekrarlanıp tekrarlanmadığını denetler."""
    if len(token_dizisi) < 35:
        return False
    sayac = 1
    for i in range(1, len(token_dizisi)):
        if token_dizisi[i] == token_dizisi[i - 1]:
            sayac += 1
            if sayac >= 16:
                return True
        else:
            sayac = 1
    son_dilim = token_dizisi[-60:] if len(token_dizisi) >= 60 else token_dizisi
    if len(son_dilim) >= 45 and len(set(son_dilim)) <= 4:
        return True
    return False


# ==============================================================================
# FAZ A — ITU-R BS.1770-4 (-18.5 LUFS) SEVİYELEME, ODA NEFESİ (ROOM-TONE)
# VE SENTEZ SONRASI CÜMLE İÇİ ÖLÜ BOŞLUK SIKIŞTIRICI (POSTPROCESS)
# ==============================================================================
def _parcalari_yumusak_birlestir_24k(parcalar: List[np.ndarray], gecis_ms: float = 20.0, sr: int = 24000) -> np.ndarray:
    temizler = [np.asarray(p, dtype=np.float32).flatten() for p in parcalar if p is not None and np.asarray(p).size > 0]
    if not temizler:
        return np.array([], dtype=np.float32)
    if len(temizler) == 1:
        return temizler[0]
    gecis_n = max(16, int(sr * (gecis_ms / 1000.0)))
    sonuc = temizler[0]
    for siradaki in temizler[1:]:
        n_ov = min(gecis_n, sonuc.size // 4, siradaki.size // 4)
        if n_ov > 4:
            t_lin = np.linspace(0.0, math.pi, n_ov, dtype=np.float32)
            ortak = sonuc[-n_ov:] * (0.5 * (1.0 + np.cos(t_lin))) + siradaki[:n_ov] * (0.5 * (1.0 - np.cos(t_lin)))
            sonuc = np.concatenate([sonuc[:-n_ov], ortak, siradaki[n_ov:]]).astype(np.float32)
        else:
            sonuc = np.concatenate([sonuc, siradaki]).astype(np.float32)
    return sonuc


def itu_bs1770_lufs_olc(audio: np.ndarray, sample_rate: int = 24000) -> float:
    # 24kHz dahil tüm örnekleme hızları için 2 aşamalı K-ağırlıklı entegre LUFS ölçümü.
    x = np.asarray(audio, dtype=np.float64).flatten()
    if x.size < max(64, int(sample_rate * 0.05)):
        return -70.0

    f0 = 1681.974450955533
    G = 3.999843853973347
    Q = 0.7071752369554196
    K = math.tan(math.pi * f0 / float(sample_rate))
    Vh = 10.0 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K / Q + K * K
    b_hs = [(Vh + Vb * K / Q + K * K) / a0, 2.0 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a_hs = [1.0, 2.0 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    y = signal.lfilter(b_hs, a_hs, x)

    f1 = 38.13547087602444
    Q1 = 0.5003270373238773
    K1 = math.tan(math.pi * f1 / float(sample_rate))
    a0_2 = 1.0 + K1 / Q1 + K1 * K1
    b_hp = [1.0 / a0_2, -2.0 / a0_2, 1.0 / a0_2]
    a_hp = [1.0, 2.0 * (K1 * K1 - 1.0) / a0_2, (1.0 - K1 / Q1 + K1 * K1) / a0_2]
    y = signal.lfilter(b_hp, a_hp, y)

    blok_n = int(round(sample_rate * 0.400))
    adim_n = int(round(sample_rate * 0.100))
    if y.size < blok_n + adim_n:
        win = max(1, int(sample_rate * 0.025))
        tam = (y.size // win) * win
        if tam < win:
            return float(-0.691 + 10.0 * math.log10(max(1e-12, float(np.mean(y * y)))))
        cerceveler = np.mean(y[:tam].reshape(-1, win) ** 2, axis=1)
        aktif = cerceveler[cerceveler > max(1e-7, float(np.max(cerceveler)) * 0.10)]
        ms = float(np.mean(aktif)) if aktif.size > 0 else float(np.mean(cerceveler))
        return float(-0.691 + 10.0 * math.log10(max(1e-12, ms)))

    bloklar = [float(np.mean(y[b : b + blok_n] ** 2)) for b in range(0, y.size - blok_n + 1, adim_n)]
    z = np.asarray(bloklar, dtype=np.float64)
    z_abs = z[z > (10.0 ** ((-70.0 + 0.691) / 10.0))]
    if z_abs.size == 0:
        return -70.0
    rel_esik = float(np.mean(z_abs)) * 0.1
    z_rel = z_abs[z_abs >= rel_esik]
    ort = float(np.mean(z_rel)) if z_rel.size > 0 else float(np.mean(z_abs))
    return float(-0.691 + 10.0 * math.log10(max(1e-12, ort)))


# ==============================================================================
# VOICESTUDIO SAF STÜDYO DSP: KONUŞMA-KAPILI SEVİYELEME VE TAVAN KORUYUCU
# VE SPEKTRAL ODA NEFESİ — SIFIR DİSTORSİYON / SIFIR METALİK TIRMALAMA
# ==============================================================================
def _vs_box_mean_np(values: np.ndarray, width: int) -> np.ndarray:
    n = values.shape[0]
    csum = np.concatenate(([0.0], np.cumsum(values, dtype=np.float64)))
    lo = np.clip(np.arange(n) - width // 2, 0, n)
    hi = np.clip(np.arange(n) + width - width // 2, 0, n)
    return (csum[hi] - csum[lo]) / np.maximum(hi - lo, 1)


def _vs_window_min_np(values: np.ndarray, before: int, after: int) -> np.ndarray:
    width = before + after + 1
    n = values.shape[0]
    tail = (-(n + width - 1)) % width
    padded = np.pad(values, (before, after + tail), constant_values=np.inf)
    blocks = padded.reshape(-1, width)
    prefix = np.minimum.accumulate(blocks, axis=1).ravel()
    suffix = np.minimum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    start = np.arange(n)
    return np.minimum(suffix[start], prefix[start + width - 1])


def _vs_level_speech_np(
    audio: np.ndarray,
    sample_rate: int = 24000,
    window_ms: float = 400.0,
    amount: float = 0.65,
    max_gain_db: float = 6.0,
    smooth_ms: float = 200.0,
) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float64).flatten()
    n = x.size
    if n < int(sample_rate * 0.14):
        return x.astype(np.float32)

    hop = max(1, int(sample_rate * 0.010))
    frames = -(-n // hop)
    padded = np.zeros(frames * hop, dtype=np.float64)
    padded[:n] = x * x
    frame_power = padded.reshape(frames, hop).mean(axis=1)

    short_power = _vs_box_mean_np(frame_power, 5)
    short_db = 10.0 * np.log10(short_power + 1e-20)
    if not (float(short_db.max()) > -50.0):
        return x.astype(np.float32)

    floor_db = max(-70.0, float(short_db.max()) - 40.0)
    ust = short_power[short_db > floor_db]
    if ust.size == 0:
        return x.astype(np.float32)
    avg_db = 10.0 * np.log10(float(ust.mean()) + 1e-20)
    speech = short_db > max(floor_db, avg_db - 25.0)
    if not np.any(speech):
        return x.astype(np.float32)

    speech_db = 10.0 * np.log10(float(frame_power[speech].mean()) + 1e-20)
    win = max(1, round(window_ms / 10.0))
    speech_power = _vs_box_mean_np(np.where(speech, frame_power, 0.0), win)
    speech_share = _vs_box_mean_np(speech.astype(np.float64), win)
    level_db = 10.0 * np.log10(speech_power / np.maximum(speech_share, 1e-12) + 1e-20)

    gain_db = np.clip(amount * (speech_db - level_db), -max_gain_db, max_gain_db)
    idx = np.where(speech, np.arange(frames), -1)
    idx = np.maximum.accumulate(idx)
    idx[idx < 0] = int(np.argmax(speech))
    gain_db = gain_db[idx]

    alpha = math.exp(-1.0 / max(1.0, smooth_ms / 10.0))
    for sl in (slice(None), slice(None, None, -1)):
        g = gain_db[sl]
        gain_db[sl] = signal.lfilter([1.0 - alpha], [1.0, -alpha], g, zi=[g[0] * alpha])[0]

    centers = np.arange(frames) * hop + hop / 2.0
    sample_gain = 10.0 ** (np.interp(np.arange(n), centers, gain_db) / 20.0)
    return (x * sample_gain).astype(np.float32)


def _vs_peak_limit_np(
    audio: np.ndarray,
    sample_rate: int = 24000,
    tavan_genlik: float = 0.891,
    lookahead_ms: float = 5.0,
    release_ms: float = 40.0,
) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float64).flatten()
    if x.size == 0:
        return x.astype(np.float32)
    ceiling = max(0.50, min(0.98, float(tavan_genlik)))
    if float(np.max(np.abs(x))) <= ceiling:
        return x.astype(np.float32)

    ramp = max(1, int(sample_rate * lookahead_ms / 2000.0))
    hold = max(0, int(sample_rate * release_ms / 1000.0))
    gain = np.minimum(1.0, ceiling / np.maximum(np.abs(x), 1e-12))
    held = _vs_window_min_np(gain, ramp + hold, ramp)
    csum = np.concatenate(([0.0], np.cumsum(np.pad(held, ramp, mode="edge"))))
    smooth = (csum[2 * ramp + 1 :] - csum[: -(2 * ramp + 1)]) / float(2 * ramp + 1)
    applied = np.minimum(smooth, gain)
    return (x * applied).astype(np.float32)


def _lufs_ve_tavan_dengele(
    audio: np.ndarray,
    sample_rate: int = 24000,
    hedef_lufs: float = -18.5,
    tavan_genlik: float = 0.891,
    lufs_aktif: bool = True,
) -> np.ndarray:
    veri = np.asarray(audio, dtype=np.float32).flatten()
    if veri.size < 200:
        return veri
    tepe = float(np.max(np.abs(veri)))
    if tepe <= 0.00316:
        return veri

    tavan = max(0.50, min(0.98, float(tavan_genlik)))
    if not lufs_aktif:
        return (veri * (0.98 / tepe)).astype(np.float32) if tepe > 0.98 else veri

    kisa_klip_mi = veri.size < int(sample_rate * 0.400)
    if not kisa_klip_mi:
        veri = _vs_level_speech_np(veri, sample_rate=sample_rate, window_ms=400.0, amount=0.60, max_gain_db=5.5, smooth_ms=200.0)
    mevcut_lufs = itu_bs1770_lufs_olc(veri, sample_rate=sample_rate)
    if mevcut_lufs > -60.0:
        ust_sinir = 1.45 if kisa_klip_mi else 3.00
        kazanc = max(0.35, min(ust_sinir, 10.0 ** ((float(hedef_lufs) - mevcut_lufs) / 20.0)))
        veri = (veri * kazanc).astype(np.float32)
    else:
        veri = ((veri / max(1e-6, float(np.max(np.abs(veri))))) * min(tavan, 0.794)).astype(np.float32)

    return _vs_peak_limit_np(veri, sample_rate=sample_rate, tavan_genlik=tavan, lookahead_ms=5.0, release_ms=40.0)


def _oda_nefesi_boslugu_uret(
    kaynak_ses: np.ndarray,
    ornek_sayisi: int,
    sample_rate: int = 24000,
    tohum: int = 3611,
) -> np.ndarray:
    n = max(0, int(ornek_sayisi))
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    x = np.asarray(kaynak_ses, dtype=np.float64).flatten()
    cerceve_boy = 1024
    c_sayisi = x.size // cerceve_boy
    if c_sayisi < 4:
        return np.zeros(n, dtype=np.float32)

    bloklar = x[: c_sayisi * cerceve_boy].reshape(c_sayisi, cerceve_boy)
    rms_dizi = np.sqrt(np.mean(bloklar * bloklar, axis=1))
    canli = rms_dizi > (10.0 ** (-90.0 / 20.0))
    if int(np.sum(canli)) < 4:
        return np.zeros(n, dtype=np.float32)

    sessiz_dilim = bloklar[canli & (rms_dizi <= np.percentile(rms_dizi[canli], 15))]
    if sessiz_dilim.shape[0] < 2:
        return np.zeros(n, dtype=np.float32)

    seviye = float(np.sqrt(np.mean(sessiz_dilim * sessiz_dilim)))
    if seviye <= 0.0 or seviye > (10.0 ** (-35.0 / 20.0)):
        return np.zeros(n, dtype=np.float32)

    hedef_seviye = min(0.00075, seviye * 0.85)
    pencere = np.hanning(cerceve_boy)
    genlik_spektrumu = np.abs(np.fft.rfft(sessiz_dilim * pencere, axis=1)).mean(axis=0)

    rng = np.random.default_rng(abs(int(tohum)) % (2**31 - 1))
    spek = np.fft.rfft(rng.standard_normal(n))
    sekil = np.interp(
        np.linspace(0.0, 1.0, spek.shape[0]),
        np.linspace(0.0, 1.0, genlik_spektrumu.shape[0]),
        genlik_spektrumu,
    )
    gurultu = np.fft.irfft(spek * sekil, n)
    g_rms = float(np.sqrt(np.mean(gurultu * gurultu))) if n else 0.0
    oda = (gurultu * (hedef_seviye / g_rms) if g_rms > 1e-12 else np.zeros(n)).astype(np.float32)

    fade_n = min(int(sample_rate * 0.040), n // 2)
    if fade_n > 1:
        oda[:fade_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
        oda[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
    return oda


def _cumle_ici_olu_bosluk_sikistir(
    audio: np.ndarray,
    sample_rate: int = 24000,
    esik_bosluk_ms: float = 410.0,
    hedef_nefes_ms: float = 205.0,
) -> np.ndarray:
    # Otoregresif motorların cümle ortasında bıraktığı aşırı uzun (>410ms) takılma boşluklarını doğal nefese daraltır.
    veri = np.asarray(audio, dtype=np.float32).flatten()
    if veri.size < int(sample_rate * 0.90):
        return veri
    tepe = float(np.max(np.abs(veri)))
    if tepe < 0.008:
        return veri

    win = max(1, int(sample_rate * 0.020))
    yarim = win // 2
    kare_pad = np.pad(veri * veri, (yarim, win - 1 - yarim), mode="edge")
    rms = np.sqrt(np.convolve(kare_pad, np.ones(win, dtype=np.float32) / float(win), mode="valid")[: veri.size] + 1e-12)
    peak_rms = float(np.max(rms)) if np.max(rms) > 1e-6 else 1.0

    aktif = (rms > (peak_rms * 0.022)) | (np.abs(veri) > (tepe * 0.012))
    if not np.any(aktif):
        return veri

    fark = np.diff(aktif.astype(np.int8))
    baslar = list(np.where(fark == 1)[0] + 1)
    sonlar = list(np.where(fark == -1)[0] + 1)
    if aktif[0]:
        baslar.insert(0, 0)
    if aktif[-1]:
        sonlar.append(veri.size)

    min_ada = int(sample_rate * 0.045)
    adalar = [[b, s] for b, s in zip(baslar, sonlar) if (s - b) >= min_ada]
    if len(adalar) < 2:
        return veri

    esik_ornek = int(sample_rate * (esik_bosluk_ms / 1000.0))
    hedef_ornek = int(sample_rate * (hedef_nefes_ms / 1000.0))

    birlesik: List[List[int]] = [adalar[0]]
    for b, s in adalar[1:]:
        if (b - birlesik[-1][1]) <= esik_ornek:
            birlesik[-1][1] = s
        else:
            birlesik.append([b, s])

    if len(birlesik) == 1:
        return veri

    fade_n = max(2, int(sample_rate * 0.032))
    g_egri = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
    c_egri = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
    cikti_parcalar: List[np.ndarray] = []

    for idx, (b, s) in enumerate(birlesik):
        b_ind = 0 if idx == 0 else max(0, b - int(sample_rate * 0.035))
        s_ind = veri.size if idx == len(birlesik) - 1 else min(veri.size, s + int(sample_rate * 0.045))
        dilim = veri[b_ind:s_ind].copy()
        if idx > 0 and dilim.size > fade_n * 2:
            dilim[:fade_n] *= g_egri
        if idx < len(birlesik) - 1 and dilim.size > fade_n * 2:
            dilim[-fade_n:] *= c_egri
        cikti_parcalar.append(dilim)
        if idx < len(birlesik) - 1:
            cikti_parcalar.append(_oda_nefesi_boslugu_uret(veri, hedef_ornek, sample_rate=sample_rate, tohum=100 + idx))

    return np.concatenate(cikti_parcalar).astype(np.float32)


# ==============================================================================
# AKUSTİK BERRAKLIK (ANTI-MUFFLE EQ) VE GERÇEK ÇOCUK VOKAL YOLU DÖNÜŞÜMÜ
# ==============================================================================
def _studyo_kutu_boguklugu_ve_tiz_eq(
    audio: np.ndarray,
    sample_rate: int = 24000,
    mud_fc: float = 310.0,
    mud_gain_db: float = -2.8,
    shelf_fc: float = 3200.0,
    shelf_gain_db: float = 4.2,
) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float64).flatten()
    if x.size < 64:
        return x.astype(np.float32)

    if abs(mud_gain_db) >= 0.1:
        A_m = 10.0 ** (mud_gain_db / 40.0)
        w0_m = 2.0 * math.pi * mud_fc / float(sample_rate)
        alpha_m = math.sin(w0_m) / (2.0 * 1.15)
        cos_m = math.cos(w0_m)
        b_m = [1.0 + alpha_m * A_m, -2.0 * cos_m, 1.0 - alpha_m * A_m]
        a_m = [1.0 + alpha_m / A_m, -2.0 * cos_m, 1.0 - alpha_m / A_m]
        x = signal.lfilter([b / a_m[0] for b in b_m], [a / a_m[0] for a in a_m], x)

    if abs(shelf_gain_db) >= 0.1:
        A = 10.0 ** (shelf_gain_db / 40.0)
        w0 = 2.0 * math.pi * min(shelf_fc, sample_rate * 0.42) / float(sample_rate)
        alpha = math.sin(w0) / (2.0 * 0.707)
        cos_w0 = math.cos(w0)
        b0 = A * ((A + 1.0) + (A - 1.0) * cos_w0 + 2.0 * math.sqrt(A) * alpha)
        b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cos_w0)
        b2 = A * ((A + 1.0) + (A - 1.0) * cos_w0 - 2.0 * math.sqrt(A) * alpha)
        a0 = (A + 1.0) - (A - 1.0) * cos_w0 + 2.0 * math.sqrt(A) * alpha
        a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cos_w0)
        a2 = (A + 1.0) - (A - 1.0) * cos_w0 - 2.0 * math.sqrt(A) * alpha
        x = signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x)

    return x.astype(np.float32)


COCUK_VOKAL_PROFIL_HARITASI: Dict[str, Tuple[float, float, float, float]] = {
    # rol_kodu: (formant_orani, gogus_kesim_hz, tiz_parlaklik_db, canlilik_hizi)
    "ref_erkek_cocuk_1": (1.23, 165.0, 2.0, 1.05),
    "ref_erkek_cocuk_2": (1.17, 150.0, 1.6, 1.03),
    "ref_kiz_cocuk_1":   (1.33, 185.0, 2.6, 1.06),
    "ref_kiz_cocuk_2":   (1.26, 170.0, 2.2, 1.04),
}


def _metin_gercek_dilini_algila(metin: str, varsayilan_dil: str = "ar") -> str:
    s = str(metin or "").strip()
    if not s:
        return varsayilan_dil
    arap_harf = len(re.findall(r"[\u0600-\u06FF]", s))
    latin_harf = len(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüÁÉÍÓÚÑáéíóúñÄÖÜßäöüÀÂÇÉÈÊËÎÏÔÛÙàâçéèêëîïôûù]", s))
    if arap_harf > latin_harf:
        if varsayilan_dil in ("ar", "fa"):
            return varsayilan_dil
        return "fa" if re.search(r"[پچژگک]", s) else "ar"
    if latin_harf > arap_harf and varsayilan_dil in ("ar", "fa"):
        if re.search(r"[ğĞşŞıİ]", s):
            return "tr"
        return "en"
    return varsayilan_dil


# ==============================================================================
# OMNIVOICE HIZ KALİBRASYONU VE CANLI F0 ÖLÇÜMLÜ ÇOCUK/YETİŞKİN/YAŞLI GARANTİSİ
# ==============================================================================
def _hizli_medyan_f0_olc_24k(wav: np.ndarray, sample_rate: int = 24000) -> float:
    x = np.asarray(wav, dtype=np.float32).flatten()
    if x.size < int(sample_rate * 0.15):
        return 0.0
    try:
        sos = signal.butter(2, [70.0, 500.0], btype="bandpass", fs=sample_rate, output="sos")
        xf = signal.sosfilt(sos, x).astype(np.float32)
    except Exception:
        xf = x

    win = int(sample_rate * 0.040)
    hop = int(sample_rate * 0.020)
    min_lag = max(2, int(sample_rate / 450.0))
    max_lag = int(sample_rate / 75.0)
    if xf.size <= win + hop:
        return 0.0

    cerceveler = [xf[b : b + win] for b in range(0, xf.size - win, hop)]
    enerjiler = [float(np.mean(c * c)) for c in cerceveler]
    if not enerjiler:
        return 0.0
    esik = max(1e-6, float(np.percentile(enerjiler, 75)) * 0.18)
    hann = np.hanning(win).astype(np.float32)
    f0_degerleri = []

    for c, e in zip(cerceveler, enerjiler):
        if e < esik:
            continue
        cw = (c - float(np.mean(c))) * hann
        r = np.correlate(cw, cw, mode="full")[win - 1 :]
        if r[0] <= 1e-8:
            continue
        r_norm = r / r[0]
        bolge = r_norm[min_lag : min(max_lag, r_norm.size)]
        if bolge.size < 4:
            continue
        en_iyi = int(np.argmax(bolge)) + min_lag
        if r_norm[en_iyi] >= 0.32:
            f0_degerleri.append(float(sample_rate) / float(en_iyi))

    return float(np.median(f0_degerleri)) if f0_degerleri else 0.0


def _wsola_hassas_zaman_24k(x: np.ndarray, hiz_carpani: float, sr: int = 24000) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32).flatten()
    if x.size < 1200 or abs(hiz_carpani - 1.0) < 0.015:
        return x
    win = int(sr * 0.030)
    hop_s = win // 2
    hop_a = max(1, int(round(hop_s * hiz_carpani)))
    tol = int(sr * 0.012)
    hann = np.hanning(win).astype(np.float32)
    out_frames = int((x.size - win - tol) / max(1, hop_a))
    if out_frames < 2:
        return x
    y = np.zeros(out_frames * hop_s + win, dtype=np.float32)
    norm = np.zeros(out_frames * hop_s + win, dtype=np.float32)
    y[:win] += x[:win] * hann
    norm[:win] += hann
    son_pos = 0
    for m in range(1, out_frames):
        hedef = m * hop_a
        dogal = son_pos + hop_s
        if dogal + win <= x.size:
            ref = x[dogal : dogal + hop_s]
            a_bas = max(0, hedef - tol)
            a_son = min(x.size - win, hedef + tol)
            if a_son > a_bas and float(np.dot(ref, ref)) > 1e-8:
                kor = np.correlate(x[a_bas : a_son + hop_s], ref, mode="valid")
                secilen = a_bas + int(np.argmax(kor))
            else:
                secilen = min(max(0, hedef), x.size - win)
        else:
            secilen = min(max(0, hedef), x.size - win)
        son_pos = secilen
        s_pos = m * hop_s
        y[s_pos : s_pos + win] += x[secilen : secilen + win] * hann
        norm[s_pos : s_pos + win] += hann
    gecerli = norm > 1e-4
    y[gecerli] /= norm[gecerli]
    son_ind = int(np.where(gecerli)[0][-1]) + 1 if np.any(gecerli) else y.size
    return y[:son_ind].astype(np.float32)


def _omnivoice_yas_ve_hiz_kalibre_et(
    wav_24k: np.ndarray,
    instruct_metni: Optional[str],
    rol_kodu: str,
    kullanici_hizi: float = 1.0,
    dil_kodu: str = "tr",
) -> np.ndarray:
    veri = np.asarray(wav_24k, dtype=np.float32).flatten()
    if veri.size < 1600:
        return veri

    inst = str(instruct_metni or "").lower()
    kiz_mi = ("kiz" in rol_kodu) or ("kadin" in rol_kodu and "erkek" not in rol_kodu)
    hedef_tempo_duzeltme = 0.92 if str(dil_kodu or "").lower() in ("ar", "fa") else 0.95

    if "child" in inst:
        mevcut_f0 = _hizli_medyan_f0_olc_24k(veri, sample_rate=24000)
        hedef_f0 = 305.0 if kiz_mi else 272.0
        if 80.0 < mevcut_f0 < (hedef_f0 - 18.0):
            f_oran = max(1.18, min(1.48, hedef_f0 / mevcut_f0))
        elif mevcut_f0 <= 80.0:
            f_oran = 1.32 if kiz_mi else 1.23
        else:
            f_oran = 1.05

        if f_oran > 1.03:
            veri = _yuksek_kalite_resample(veri, int(round(24000 * f_oran)), 24000)
            veri = _wsola_hassas_zaman_24k(veri, hiz_carpani=(hedef_tempo_duzeltme * 1.03) / f_oran, sr=24000)

        try:
            hpf_hz = 190.0 if kiz_mi else 170.0
            sos_hp = signal.butter(2, hpf_hz, btype="highpass", fs=24000, output="sos")
            if veri.size > 64:
                veri = signal.sosfiltfilt(sos_hp, veri).astype(np.float32)
            sos_hi = signal.butter(1, 3400.0, btype="highpass", fs=24000, output="sos")
            if veri.size > 64:
                veri = (veri + (0.22 if kiz_mi else 0.16) * signal.sosfiltfilt(sos_hi, veri)).astype(np.float32)
        except Exception:
            pass
        return veri

    if "teenager" in inst:
        mevcut_f0 = _hizli_medyan_f0_olc_24k(veri, sample_rate=24000)
        hedef_f0 = 250.0 if kiz_mi else 168.0
        if 80.0 < mevcut_f0 < (hedef_f0 - 15.0):
            f_oran = max(1.09, min(1.25, hedef_f0 / mevcut_f0))
            veri = _yuksek_kalite_resample(veri, int(round(24000 * f_oran)), 24000)
            veri = _wsola_hassas_zaman_24k(veri, hiz_carpani=hedef_tempo_duzeltme / f_oran, sr=24000)
        return veri

    if "elderly" in inst:
        mevcut_f0 = _hizli_medyan_f0_olc_24k(veri, sample_rate=24000)
        ust_sinir = 195.0 if kiz_mi else 118.0
        f_oran = 0.90 if (mevcut_f0 == 0.0 or mevcut_f0 > ust_sinir) else 0.95
        veri = _yuksek_kalite_resample(veri, int(round(24000 * f_oran)), 24000)
        veri = _wsola_hassas_zaman_24k(veri, hiz_carpani=(hedef_tempo_duzeltme * 0.93) / f_oran, sr=24000)
        return veri

    if abs(hedef_tempo_duzeltme - 1.0) >= 0.03:
        veri = _wsola_hassas_zaman_24k(veri, hiz_carpani=hedef_tempo_duzeltme, sr=24000)
    return veri


def studyo_dsp_mastering(
    wav_np: np.ndarray,
    sample_rate: int = 24000,
    tek_kelime_mi: bool = False,
    referans_on_temizlik_mi: bool = False,
    ozel_referans_mi: bool = False,
    dsp_ayar: Optional[Dict[str, Any]] = None,
    netlik_koruma_modu: bool = False,
) -> np.ndarray:
    """
    5-Katmanlı 24kHz Stüdyo DSP Mastering (Anti-Aliasing Sıralamalı):
      1. DC Offset Temizliği
      2. Sıfır Fazlı Butterworth High-Pass Filtre (sosfiltfilt)
      3. Doğal Nefes Korumalı Yumuşak RMS Gate
      4. Asimetrik Başlangıç ve Bitiş Kırpma (Preset son_pay_ms değerine saygılı: 80ms - 450ms)
      5. Harmonik Sıcaklık (Tanh Drive: 1.00 - 1.22) -> Anti-Aliasing Butterworth Low-Pass Filtre (LPF, Drive'dan SONRA!)
      6. Kosinüs Eğrili (Raised-Cosine) Giriş ve 150ms Doğal Çıkış + 120ms Sessizlik Yastığı
    """
    audio = np.asarray(wav_np, dtype=np.float32)
    if audio.ndim > 1:
        audio = np.mean(audio, axis=-1)
    audio = audio.flatten()
    if audio.size < 200:
        return audio

    if not np.all(np.isfinite(audio)):
        audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

    if (not referans_on_temizlik_mi) and isinstance(dsp_ayar, dict) and (not bool(dsp_ayar.get("lufs_dengele", True))):
        tp_raw = float(np.max(np.abs(audio))) if audio.size else 0.0
        if tp_raw <= 1e-5:
            return np.array([], dtype=np.float32)
        return (audio * (0.98 / tp_raw)).astype(np.float32) if tp_raw > 0.98 else audio

    audio = audio - np.mean(audio)

    if referans_on_temizlik_mi:
        if ozel_referans_mi:
            return _ozel_referans_ses_ic_bosluk_sikistir(audio, sample_rate=sample_rate)
        abs_ref = np.abs(audio)
        peak_ref = float(np.max(abs_ref)) if np.max(abs_ref) > 1e-6 else 1.0
        aktif_ref = np.where(abs_ref > (peak_ref * 0.005))[0]
        if aktif_ref.size > 0:
            bas_r = max(0, int(aktif_ref[0]) - int(sample_rate * 0.080))
            son_r = min(audio.size, int(aktif_ref[-1]) + int(sample_rate * 0.160))
            audio = audio[bas_r:son_r]
        max_r = float(np.max(np.abs(audio)))
        if max_r > 1e-6:
            audio = (audio / max_r) * 0.891
        return audio.astype(np.float32)

    if netlik_koruma_modu:
        # LumaVox saf 24kHz sinyal hattı: Başlangıca fade uygulanmaz, <EOS> ada silici çalıştırılmaz,
        # tanh doygunluk eklenmez; yalnızca 60 Hz alt-uğultu kesimi ve -50 dBFS nazik kenar kırpma yapılır.
        dsp_cfg = dsp_ayar or {}
        nyq_p = sample_rate * 0.5
        try:
            sos_hp60 = signal.butter(2, min(60.0, nyq_p * 0.8), btype="highpass", fs=sample_rate, output="sos")
            if audio.size > 64:
                audio = signal.sosfiltfilt(sos_hp60, audio).astype(np.float32)
        except Exception:
            pass

        lp_kullanici = float(dsp_cfg.get("lp_freq", 11200.0))
        if lp_kullanici < 10800.0:
            try:
                sos_lp_p = signal.butter(2, min(max(6000.0, lp_kullanici), nyq_p * 0.96), btype="lowpass", fs=sample_rate, output="sos")
                if audio.size > 64:
                    audio = signal.sosfiltfilt(sos_lp_p, audio).astype(np.float32)
            except Exception:
                pass

        # -50 dBFS (0.00316) sessizlik tabanı: cılız/ölü üretimi yükseltip tıslamaya çevirme
        sessizlik_tabani = 0.00316
        zarf = np.abs(audio)
        tepe_p = float(np.max(zarf)) if zarf.size else 0.0
        if tepe_p <= sessizlik_tabani:
            return np.array([], dtype=np.float32)

        sesli_ind = np.where(zarf > sessizlik_tabani)[0]
        if sesli_ind.size > 0:
            bas_m = max(0, int(sesli_ind[0]) - int(sample_rate * 0.050))
            son_m = min(audio.size, int(sesli_ind[-1]) + 1 + int(sample_rate * 0.110))
            if son_m > bas_m + 200:
                audio = audio[bas_m:son_m].copy()

        # Yalnızca kuyruk -60 dBFS (0.001) üstündeyse son 25 ms'yi yumuşat (tıklamayı önler, son harfi yutmaz)
        fade_kuyruk = min(int(sample_rate * 0.025), audio.size // 4)
        if fade_kuyruk > 2 and float(np.max(np.abs(audio[-fade_kuyruk:]))) > 0.001:
            audio[-fade_kuyruk:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_kuyruk, dtype=np.float32)))

        audio = (audio - float(np.mean(audio))).astype(np.float32)

        if not tek_kelime_mi and bool(dsp_cfg.get("ic_bosluk_sikistir", False)):
            audio = _cumle_ici_olu_bosluk_sikistir(audio, sample_rate=sample_rate, esik_bosluk_ms=520.0, hedef_nefes_ms=240.0)

        tavan_p = max(0.50, min(0.98, float(dsp_cfg.get("tepe_normalizasyon", 0.891))))
        lufs_acik = bool(dsp_cfg.get("lufs_dengele", True))
        if lufs_acik:
            # Yalnızca uzun (>6 sn) kayıtlarda çok nazik cümle-arası seviyeleme yap; kısa cümlelerin dinamiğine dokunma!
            if audio.size > int(sample_rate * 6.0):
                audio = _vs_level_speech_np(audio, sample_rate=sample_rate, window_ms=450.0, amount=0.35, max_gain_db=3.5, smooth_ms=240.0)
            mevcut_l = itu_bs1770_lufs_olc(audio, sample_rate=sample_rate)
            hedef_l = float(dsp_cfg.get("hedef_lufs", -18.5))
            if mevcut_l > -58.0:
                _ust_k = 1.45 if audio.size < int(sample_rate * 0.400) else 2.05
                kazanc_l = max(0.40, min(_ust_k, 10.0 ** ((hedef_l - mevcut_l) / 20.0)))
                audio = (audio * kazanc_l).astype(np.float32)
            else:
                audio = ((audio / max(1e-6, float(np.max(np.abs(audio))))) * min(tavan_p, 0.794)).astype(np.float32)
            audio = _vs_peak_limit_np(audio, sample_rate=sample_rate, tavan_genlik=tavan_p, lookahead_ms=5.0, release_ms=40.0)
        else:
            # Saf (Raw) VoiceStudio modu: -2.0 dBFS (0.794) doğrusal tepe normalizasyonu
            son_tp = float(np.max(np.abs(audio)))
            if son_tp > sessizlik_tabani:
                audio = (audio * (min(tavan_p, 0.794) / son_tp)).astype(np.float32)

        kuyruk_pad = np.zeros(int(sample_rate * 0.080), dtype=np.float32)
        return np.concatenate([audio, kuyruk_pad]).astype(np.float32)


    dsp_ayar = dsp_ayar or {}
    hp_istek = float(dsp_ayar.get("hp_freq", 75.0))
    lp_istek = float(dsp_ayar.get("lp_freq", 11200.0))
    varsayilan_gate = 0.018 if tek_kelime_mi else 0.014
    gate_katsayi = float(dsp_ayar.get("gate_esigi", varsayilan_gate))
    bas_aktif_esik = float(dsp_ayar.get("aktif_esik_katsayi", 0.018))
    son_aktif_esik = min(0.005, bas_aktif_esik * 0.25)

    varsayilan_bas_ms = 45.0 if tek_kelime_mi else 55.0
    varsayilan_son_ms = 220.0 if tek_kelime_mi else 260.0
    bas_pay_sn = max(0.025, min(0.095, float(dsp_ayar.get("bas_pay_ms", varsayilan_bas_ms)) / 1000.0))
    # Preset ve tonlama profillerinin son_pay_ms (120ms - 420ms) değerine tam saygı gösterilir
    son_pay_sn = max(0.120, min(0.420, float(dsp_ayar.get("son_pay_ms", varsayilan_son_ms)) / 1000.0))

    drive = float(dsp_ayar.get("drive", 1.06))
    bas_fade_sn = max(0.008, min(0.060, float(dsp_ayar.get("fade_ms", 12.0)) / 1000.0))
    son_fade_sn = 0.120 if tek_kelime_mi else 0.150
    tepe_norm = float(dsp_ayar.get("tepe_normalizasyon", 0.891))

    nyq = sample_rate * 0.5

    # 0. BiCodec çözücüsünün ilk 18ms'lik başlangıç darbesini (mikrofona vurma / pop) filtre öncesi yumuşat
    ilk_darbe_n = min(int(sample_rate * 0.018), audio.size // 8)
    if ilk_darbe_n > 0:
        audio[:ilk_darbe_n] *= np.linspace(0.0, 1.0, ilk_darbe_n, dtype=np.float32)

    # 1. Sıfır Fazlı Butterworth High-Pass Filtre (Dip uğultusu ve mikrofon darbesi temizliği)
    try:
        hp_freq = min(max(65.0, hp_istek), nyq * 0.8)
        sos_hp = signal.butter(2, hp_freq, btype="highpass", fs=sample_rate, output="sos")
        if audio.size > 3 * (2 * len(sos_hp) + 1):
            audio = signal.sosfiltfilt(sos_hp, audio).astype(np.float32)
    except Exception:
        pass

    # 2. Doğal Nefes Korumalı Yumuşak RMS Gürültü Kapısı (Kenar 'edge' dolgulu — ilk heceyi kısmaz)
    win_len = max(1, min(int(sample_rate * 0.020), max(1, audio.size // 2)))
    kernel = np.ones(win_len, dtype=np.float32) / float(win_len)
    yarim_w = win_len // 2
    kare_pad = np.pad(audio * audio, (yarim_w, win_len - 1 - yarim_w), mode="edge")
    rms = np.sqrt(np.convolve(kare_pad, kernel, mode="valid")[:audio.size] + 1e-12)
    peak_rms = float(np.max(rms)) if np.max(rms) > 1e-6 else 1.0

    if gate_katsayi > 0.005 and not netlik_koruma_modu:
        gate_esigi = peak_rms * min(0.026, gate_katsayi)
        ham_oran = np.clip((rms - gate_esigi * 0.25) / (gate_esigi * 0.75 + 1e-9), 0.0, 1.0)
        _taban = 0.65 if netlik_koruma_modu else 0.15
        kazanc = _taban + (1.0 - _taban) * (ham_oran ** 1.15)
        yumusatma_penceresi = max(1, min(int(sample_rate * 0.050), max(1, audio.size // 2)))
        yarim_y = yumusatma_penceresi // 2
        kazanc_pad = np.pad(kazanc, (yarim_y, yumusatma_penceresi - 1 - yarim_y), mode="edge")
        yumusak_kazanc = np.convolve(
            kazanc_pad,
            np.ones(yumusatma_penceresi, dtype=np.float32) / float(yumusatma_penceresi),
            mode="valid",
        )[:audio.size]
        audio = (audio * yumusak_kazanc).astype(np.float32)
        kare_pad2 = np.pad(audio * audio, (yarim_w, win_len - 1 - yarim_w), mode="edge")
        rms = np.sqrt(np.convolve(kare_pad2, kernel, mode="valid")[:audio.size] + 1e-12)
        peak_rms = float(np.max(rms)) if np.max(rms) > 1e-6 else 1.0

    # 3. Yalnızca Cümle Başındaki Kopuk 'Mikrofon Vuruşu / Pop' Darbesini Temizle (<48ms, <%25 enerji — İlk Heceyi Korur!)
    aktif_maske = rms > (peak_rms * 0.065)
    if np.any(aktif_maske):
        fark = np.diff(aktif_maske.astype(np.int8))
        ada_baslar = list(np.where(fark == 1)[0] + 1)
        ada_sonlar = list(np.where(fark == -1)[0] + 1)
        if aktif_maske[0]:
            ada_baslar.insert(0, 0)
        if aktif_maske[-1]:
            ada_sonlar.append(audio.size)

        adalar = [(b, s) for b, s in zip(ada_baslar, ada_sonlar) if (s - b) >= int(sample_rate * 0.012)]
        if len(adalar) >= 2:
            ilk_b, ilk_s = adalar[0]
            ikinci_b, _ = adalar[1]
            ilk_sure = (ilk_s - ilk_b) / float(sample_rate)
            ilk_bosluk = (ikinci_b - ilk_s) / float(sample_rate)
            ilk_enerji = float(np.max(rms[ilk_b:ilk_s]))
            # Yalnızca ilk 60ms içinde başlayan çok kısa (<48ms) ve düşük enerjili (<%25) tık/pop darbesini sıfırla
            if (
                ilk_sure < 0.048
                and ilk_b < int(sample_rate * 0.060)
                and ilk_bosluk > 0.075
                and ilk_enerji < (peak_rms * 0.25)
            ):
                kesim_ind = max(0, ikinci_b - int(sample_rate * 0.018))
                audio[:kesim_ind] = 0.0
                rms[:kesim_ind] = 0.0
                adalar = adalar[1:]

        # 3B. Cümle Sonundaki Kopuk <EOS> Hayalet Ses / Nefes Adacığını Temizle (Son Harfi Korur!)
        for _ in range(2):
            if len(adalar) < 2:
                break
            son_b, son_s = adalar[-1]
            _, onceki_s = adalar[-2]
            ana_govde_sn = (onceki_s - adalar[0][0]) / float(sample_rate)
            son_bosluk_sn = (son_b - onceki_s) / float(sample_rate)
            son_sure_sn = (son_s - son_b) / float(sample_rate)
            son_enerji = float(np.max(rms[son_b:son_s]))
            if (
                ana_govde_sn >= 0.65
                and son_bosluk_sn >= 0.140
                and son_sure_sn <= 0.520
                and son_enerji < (peak_rms * 0.58)
            ):
                kesim_son = min(audio.size, onceki_s + int(sample_rate * 0.045))
                k_fade = min(int(sample_rate * 0.025), max(1, kesim_son - onceki_s))
                if k_fade > 1:
                    audio[kesim_son - k_fade : kesim_son] *= 0.5 * (
                        1.0 + np.cos(np.linspace(0.0, math.pi, k_fade, dtype=np.float32))
                    )
                audio[kesim_son:] = 0.0
                rms[kesim_son:] = 0.0
                adalar.pop()
            else:
                break

    # 4. Asimetrik Başlangıç (RMS Tabanlı Hışırtı Korumalı) ve Bitiş (Son Harf Korumalı) Kırpma
    abs_audio = np.abs(audio)
    peak = float(np.max(abs_audio)) if np.max(abs_audio) > 1e-6 else 1.0
    hassas_son_esik = min(0.003, son_aktif_esik)

    # Başlangıç noktasını cılız hışırtı pikinden değil, gerçek konuşma RMS enerjisinden (%7.5) yakala
    bas_rms_indisler = np.where(rms > (peak_rms * 0.075))[0]
    bas_indisler = bas_rms_indisler if bas_rms_indisler.size > 0 else np.where(abs_audio > (peak * bas_aktif_esik))[0]
    if netlik_koruma_modu:
        son_indisler = np.where((rms > (peak_rms * 0.032)) | (abs_audio > (peak * 0.014)))[0]
        if son_indisler.size == 0:
            son_indisler = np.where(abs_audio > (peak * hassas_son_esik))[0]
    else:
        son_indisler = np.where(abs_audio > (peak * hassas_son_esik))[0]

    if bas_indisler.size > 0 and son_indisler.size > 0:
        bas_pay = int(sample_rate * max(0.025, min(0.095, bas_pay_sn)))
        son_pay = int(sample_rate * max(0.120, min(0.420, son_pay_sn)))
        bas = max(0, int(bas_indisler[0]) - bas_pay)
        son = min(audio.size, int(son_indisler[-1]) + son_pay)
        if son > bas + 400:
            audio = audio[bas:son]
            # Kırpılan başlangıcın ilk 22ms'sine yumuşak kosinüs girişi uygula (darbe/hışırtı kalmasını önler)
            giris_yumusat_n = min(int(sample_rate * 0.022), audio.size // 6)
            if giris_yumusat_n > 0:
                audio[:giris_yumusat_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, giris_yumusat_n, dtype=np.float32)))

    if not tek_kelime_mi and bool(dsp_ayar.get("ic_bosluk_sikistir", True)):
        audio = _cumle_ici_olu_bosluk_sikistir(audio, sample_rate=sample_rate)

    # 4. Harmonik Sıcaklık (%65 Dry + %35 Wet Tanh Drive: 1.00 - 1.18) — Low-Pass Filtreden ÖNCE uygulanır!
    max_deger = float(np.max(np.abs(audio)))
    # Model konuşma yerine sadece cılız bir 'tık' veya dip gürültüsü (< 0.008) ürettiyse bunu 400x yükseltip patlatma!
    if max_deger < 0.008:
        return np.array([], dtype=np.float32)
    if max_deger > 1e-6:
        audio = audio / max_deger
        if netlik_koruma_modu:
            # Fabrika değerlerinde sesi boğma; ancak uzman kullanıcı 3. sekmede Drive > 1.08 veya LPF < 10800 Hz seçtiyse uygula
            if drive > 1.08:
                etkin_d = min(1.18, float(drive))
                wet = np.tanh(audio * etkin_d) / np.tanh(etkin_d)
                audio = (0.72 * audio + 0.28 * wet).astype(np.float32)
            try:
                if lp_istek < 10800.0:
                    lp_freq = min(max(6000.0, lp_istek), nyq * 0.96)
                    sos_lp = signal.butter(2, lp_freq, btype="lowpass", fs=sample_rate, output="sos")
                    if audio.size > 3 * (2 * len(sos_lp) + 1):
                        audio = signal.sosfiltfilt(sos_lp, audio).astype(np.float32)
            except Exception:
                pass
        else:
            etkin_drive = min(1.18, max(1.0, drive))
            if etkin_drive > 1.01:
                wet = np.tanh(audio * etkin_drive) / np.tanh(etkin_drive)
                audio = (0.65 * audio + 0.35 * wet).astype(np.float32)
            try:
                lp_freq = min(max(6000.0, lp_istek), nyq * 0.96)
                sos_lp = signal.butter(2, lp_freq, btype="lowpass", fs=sample_rate, output="sos")
                if audio.size > 3 * (2 * len(sos_lp) + 1):
                    audio = signal.sosfiltfilt(sos_lp, audio).astype(np.float32)
            except Exception:
                pass
    audio = (audio - float(np.mean(audio))).astype(np.float32)

    # 6. Kosinüs Eğrili (Raised-Cosine) Giriş (Fade-In) ve Doğal Çıkış (Fade-Out)
    bas_fade_n = min(int(sample_rate * bas_fade_sn), audio.size // 6)
    if bas_fade_n > 0:
        giris_egrisi = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, bas_fade_n, dtype=np.float32)))
        audio[:bas_fade_n] *= giris_egrisi

    son_fade_n = min(int(sample_rate * son_fade_sn), audio.size // 3)
    if son_fade_n > 0:
        cikis_egrisi = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, son_fade_n, dtype=np.float32)))
        audio[-son_fade_n:] *= cikis_egrisi

    hedef_lufs_degeri = float(dsp_ayar.get("hedef_lufs", -18.5))
    lufs_aktif_mi = bool(dsp_ayar.get("lufs_dengele", True))
    audio = _lufs_ve_tavan_dengele(
        audio,
        sample_rate=sample_rate,
        hedef_lufs=hedef_lufs_degeri,
        tavan_genlik=tepe_norm,
        lufs_aktif=lufs_aktif_mi,
    )

    kapanis_sessizligi = np.zeros(int(sample_rate * 0.120), dtype=np.float32)
    audio = np.concatenate([audio, kapanis_sessizligi]).astype(np.float32)
    return audio


_NATIVE_ROLE_ANCHOR_TEXTS: Dict[str, str] = {
    "tr": "Merhaba, bugünkü eğitim dersimize hoş geldiniz. Şimdi konuyu sakin, anlaşılır ve doğal bir sesle birlikte inceleyelim.",
    "en": "Welcome to our studio lesson today. Let us explore each topic together with a calm, warm, and natural voice.",
    "es": "Bienvenidos a nuestra clase de hoy. Vamos a repasar cada tema juntos con una voz clara, cálida y muy natural.",
    "fa": "سلام و خوش آمدید به درس امروز ما. بیایید با صدایی آرام، روشن و کاملاً طبیعی مطالب را مرور کنیم.",
    "fr": "Bienvenue dans notre leçon d'aujourd'hui. Découvrons ensemble chaque sujet avec une voix claire, douce et naturelle.",
    "de": "Willkommen zu unserer heutigen Unterrichtsstunde. Lassen Sie uns jedes Thema gemeinsam mit einer klaren und natürlichen Stimme entdecken.",
}


def _yerel_dil_kuru_referans_hazirla(dil_kodu: str, rol_kodu: str) -> Optional[str]:
    dil = str(dil_kodu or "tr").strip().lower()
    if dil == "ar" or dil not in _NATIVE_ROLE_ANCHOR_TEXTS:
        return None
    rol = str(rol_kodu or "ref_erkek_1").strip().lower()
    anchor_dir = BASE_DIR / "cache" / "native_role_anchors"
    anchor_dir.mkdir(parents=True, exist_ok=True)
    hedef_wav = anchor_dir / f"dry_{dil}_{rol}.wav"
    if hedef_wav.exists() and hedef_wav.stat().st_size > 12000:
        return str(hedef_wav)

    try:
        import asyncio
        import edge_tts
        ayar = edge_ses_sec(dil, rol)
        gecici_mp3 = anchor_dir / f"_tmp_{dil}_{rol}_{uuid.uuid4().hex[:6]}.mp3"

        async def _uret() -> None:
            comm = edge_tts.Communicate(
                text=_NATIVE_ROLE_ANCHOR_TEXTS[dil],
                voice=ayar["voice"],
                rate="+0%",
                pitch="+0Hz",
            )
            await comm.save(str(gecici_mp3))

        asyncio.run(_uret())
        if gecici_mp3.exists() and gecici_mp3.stat().st_size > 2000:
            veri = _ses_dosyasini_guvenli_oku_np(str(gecici_mp3), hedef_sr=24000)
            try:
                gecici_mp3.unlink()
            except OSError:
                pass
            if veri.size > 4800:
                veri = (veri - float(np.mean(veri))).astype(np.float32)
                tp = float(np.max(np.abs(veri)))
                if tp > 1e-4:
                    veri = (veri * (0.78 / tp)).astype(np.float32)
                sf.write(str(hedef_wav), veri, 24000, subtype="PCM_16")
                return str(hedef_wav)
    except Exception:
        pass
    return None


def referans_sesi_on_temizle(orijinal_wav_yolu: str | Path, metin_var_mi: Optional[bool] = None) -> str:
    orijinal_yol = Path(orijinal_wav_yolu)
    if not orijinal_yol.exists():
        raise FileNotFoundError(f"Referans ses dosyası bulunamadı: {orijinal_yol}")

    orijinal_yol = orijinal_yol.resolve()
    yerlesik_mi = yerlesik_ref_ses_mi(orijinal_yol)
    etkin_metin_var = bool(referans_metni_getir(str(orijinal_yol)).strip()) if metin_var_mi is None else bool(metin_var_mi)
    stat = orijinal_yol.stat()
    kimlik_imzasi = f"{orijinal_yol}|{stat.st_mtime_ns}|{stat.st_size}|v11_smart|{int(yerlesik_mi)}|{int(etkin_metin_var)}"
    kisa_hash = hashlib.sha1(kimlik_imzasi.encode("utf-8")).hexdigest()[:12]

    REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    hedef_cache_yol = REF_CACHE_DIR / f"{orijinal_yol.stem}_{kisa_hash}.wav"
    if hedef_cache_yol.exists() and hedef_cache_yol.stat().st_size > 1000:
        return str(hedef_cache_yol)

    try:
        veri, sr = sf.read(str(orijinal_yol), dtype="float32")
    except Exception:
        if not shutil.which("ffmpeg"):
            raise RuntimeError(f"Referans ses okunamadı ve FFmpeg kurulu değil: {orijinal_yol.name}")
        gecici_wav = REF_CACHE_DIR / f"_tmp_{uuid.uuid4().hex[:8]}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(orijinal_yol), "-ar", "24000", "-ac", "1", str(gecici_wav)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
        )
        veri, sr = sf.read(str(gecici_wav), dtype="float32")
        if gecici_wav.exists():
            os.remove(gecici_wav)

    if veri.ndim > 1:
        veri = np.mean(veri, axis=-1)
    veri = np.asarray(veri, dtype=np.float32).flatten()
    hedef_sr = 24000
    if sr != hedef_sr and veri.size > 0:
        veri = _yuksek_kalite_resample(veri, sr, hedef_sr)

    if veri.size > 64:
        veri = (veri - float(np.mean(veri))).astype(np.float32)

    tepe = float(np.max(np.abs(veri))) if veri.size else 0.0
    if tepe > 1e-4:
        for esik_db in (-50.0, -60.0, -70.0):
            esik_lin = max(10.0 ** (esik_db / 20.0), tepe * 0.008)
            aktif = np.where(np.abs(veri) > esik_lin)[0]
            if aktif.size > 0:
                b_i = max(0, int(aktif[0]) - int(hedef_sr * 0.080))
                s_i = min(veri.size, int(aktif[-1]) + int(hedef_sr * 0.160))
                if (s_i - b_i) >= min(veri.size, int(hedef_sr * 0.50)):
                    veri = veri[b_i:s_i].copy()
                    break

        if not yerlesik_mi and veri.size > int(hedef_sr * 1.2):
            veri = _ozel_referans_ses_ic_bosluk_sikistir(veri, sample_rate=hedef_sr, metin_var_mi=etkin_metin_var)

        yeni_tepe = float(np.max(np.abs(veri)))
        if 0.003 < yeni_tepe < 0.08:
            veri = (veri * (0.45 / yeni_tepe)).astype(np.float32)
        elif yeni_tepe > 0.891:
            veri = (veri * (0.891 / yeni_tepe)).astype(np.float32)

        fade_n = min(int(hedef_sr * 0.015), veri.size // 8)
        if fade_n > 2:
            veri[:fade_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
            veri[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))

    veri = np.clip(veri, -0.99, 0.99).astype(np.float32)
    sf.write(str(hedef_cache_yol), veri, hedef_sr, subtype="PCM_16")
    return str(hedef_cache_yol)


def _kayit_atempo_hesapla(motor_tipi: str, istenen_hiz: float) -> float:
    h = float(istenen_hiz)
    if motor_tipi == "SPARK_ARABIC":
        if 0.88 <= h <= 0.97:
            return 1.0
        return round(max(0.55, min(1.35, h / 0.92)), 3)
    if motor_tipi in ("CHATTERBOX_MULTI", "MMS_TTS_FA"):
        return round(max(0.55, min(1.35, h)), 3)
    return 1.0


def sesi_diske_kaydet(
    wav_np: np.ndarray,
    cikti_yolu: str | Path,
    sample_rate: int = 24000,
    hiz: float = 1.0,
    wav_formatini_zorla: bool = False,
    wav_hassasiyeti: str = "PCM_16",
) -> bool:
    cikti_str = str(cikti_yolu)
    hedef_dir = os.path.dirname(os.path.abspath(cikti_str))
    os.makedirs(hedef_dir, exist_ok=True)

    gecerli_alt_tipler = {"PCM_16": ("PCM_16", "pcm_s16le"), "PCM_24": ("PCM_24", "pcm_s24le"), "FLOAT": ("FLOAT", "pcm_f32le")}
    sf_subtype, ff_codec = gecerli_alt_tipler.get(str(wav_hassasiyeti or "PCM_16").upper(), ("PCM_16", "pcm_s16le"))

    temiz_np = np.asarray(wav_np, dtype=np.float32).flatten()
    if temiz_np.size > 0:
        temiz_np = np.clip(np.nan_to_num(temiz_np, nan=0.0, posinf=0.0, neginf=0.0), -0.999, 0.999).astype(np.float32)

    wav_istendi = wav_formatini_zorla or cikti_str.lower().endswith(".wav")
    ffmpeg_var = bool(shutil.which("ffmpeg"))
    hiz_degisimi_var = (abs(float(hiz) - 1.0) >= 0.025) and (0.50 <= float(hiz) <= 1.40)

    benzersiz_ek = uuid.uuid4().hex[:8]
    gecici_wav = f"{cikti_str}.{benzersiz_ek}.tmp.wav"

    if wav_istendi and (not hiz_degisimi_var or not ffmpeg_var):
        yaz_np = temiz_np
        if sf_subtype == "PCM_16" and yaz_np.size > 0:
            _rng_d = np.random.default_rng(int(yaz_np.size) & 0xFFFFFFFF)
            yaz_np = np.clip(yaz_np + (_rng_d.random(yaz_np.size, dtype=np.float32) - _rng_d.random(yaz_np.size, dtype=np.float32)) * (1.0 / 32768.0), -0.999, 0.999)
        sf.write(gecici_wav, yaz_np, sample_rate, subtype=sf_subtype)
        os.replace(gecici_wav, cikti_str)
        return True

    if not ffmpeg_var and not wav_istendi:
        try:
            gecici_mp3 = f"{cikti_str}.{benzersiz_ek}.tmp.mp3"
            sf.write(gecici_mp3, temiz_np, sample_rate, format="MP3")
            os.replace(gecici_mp3, cikti_str)
            return True
        except Exception:
            raise RuntimeError(
                "MP3 formatında dışa aktarım için sistemde 'FFmpeg' kurulu olmalıdır. "
                "Lütfen çıktı formatını 'WAV' seçin veya 'Modeller & Kurulum' ekranından FFmpeg kurun."
            )

    sf.write(gecici_wav, temiz_np, sample_rate, subtype="FLOAT")
    try:
        komut = ["ffmpeg", "-y", "-i", gecici_wav]
        if hiz_degisimi_var:
            komut += ["-af", f"atempo={hiz:.2f}"]
        if wav_istendi:
            gecici_hedef = f"{cikti_str}.{benzersiz_ek}.out.wav"
            komut += ["-ar", str(sample_rate), "-ac", "1", "-c:a", ff_codec, gecici_hedef]
        else:
            gecici_hedef = f"{cikti_str}.{benzersiz_ek}.out.mp3"
            komut += ["-ar", str(sample_rate), "-ac", "1", "-b:a", "192k", "-write_xing", "0", gecici_hedef]

        res = subprocess.run(
            komut,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
            creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
        )
        if res.returncode == 0 and os.path.exists(gecici_hedef) and os.path.getsize(gecici_hedef) > 800:
            os.replace(gecici_hedef, cikti_str)
            if os.path.exists(gecici_wav):
                os.remove(gecici_wav)
            return True
        if wav_istendi and os.path.exists(gecici_wav):
            sf.write(gecici_wav, temiz_np, sample_rate, subtype=sf_subtype)
            os.replace(gecici_wav, cikti_str)
            return True
        hata_detay = (res.stderr or "")[-200:].strip()
        raise RuntimeError(f"FFmpeg ses dönüştürme hatası: {hata_detay}")
    finally:
        for p in [gecici_wav, f"{cikti_str}.{benzersiz_ek}.out.wav", f"{cikti_str}.{benzersiz_ek}.out.mp3"]:
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


# ==============================================================================
# 6. SATIR SONU VE HAREKESİZ EDAT KORUMALI AKILLI BÖLÜCÜ & SES BİRLEŞTİRİCİ
# ==============================================================================
from core.arabic_phonetics import NEFES_SINIRI_BAGLACLAR_YALIN, uzun_metni_cumlelere_bol


def _ses_dosyasini_guvenli_oku_np(dosya_yolu: str, hedef_sr: int = 24000) -> np.ndarray:
    dosya_str = str(dosya_yolu)
    uzanti = Path(dosya_str).suffix.lower()

    if uzanti == ".mp3" and shutil.which("ffmpeg"):
        REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        gecici_wav = REF_CACHE_DIR / f"_decode_{uuid.uuid4().hex[:8]}.wav"
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-i", dosya_str, "-ar", str(hedef_sr), "-ac", "1", str(gecici_wav)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
                creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
            )
            veri, sr = sf.read(str(gecici_wav), dtype="float32")
        finally:
            try:
                if gecici_wav.exists():
                    gecici_wav.unlink()
            except OSError:
                pass
    else:
        try:
            veri, sr = sf.read(dosya_str, dtype="float32")
        except Exception:
            if not shutil.which("ffmpeg"):
                raise RuntimeError(f"Ses dosyası okunamadı: {dosya_yolu}")
            REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            gecici_wav = REF_CACHE_DIR / f"_decode_{uuid.uuid4().hex[:8]}.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-i", dosya_str, "-ar", str(hedef_sr), "-ac", "1", str(gecici_wav)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
                creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
            )
            veri, sr = sf.read(str(gecici_wav), dtype="float32")
            try:
                gecici_wav.unlink()
            except OSError:
                pass

    if veri.ndim > 1:
        veri = np.mean(veri, axis=-1)
    veri = veri.flatten()
    if sr != hedef_sr and veri.size > 0:
        veri = _yuksek_kalite_resample(veri, sr, hedef_sr)
    return veri.astype(np.float32)


def sesleri_studyo_kalitesinde_birlestir(
    girdi_dosyalari: List[str | Path],
    cikti_dosyasi: str | Path,
    bosluk_ms: int = 260,
    mikro_fade_ms: int = 28,
    birlestirilmis_seviye_dengele: bool = True,
    wav_hassasiyeti: str = "PCM_16",
) -> bool:
    if not girdi_dosyalari:
        return False

    hedef_sr = 24000
    parcalar: List[np.ndarray] = []
    baz_bosluk_sn = max(0.0, float(bosluk_ms) / 1000.0)

    try:
        for i, dosya in enumerate(girdi_dosyalari):
            dosya_str = str(dosya)
            if not os.path.exists(dosya_str) or os.path.getsize(dosya_str) < 400:
                return False

            veri = _ses_dosyasini_guvenli_oku_np(dosya_str, hedef_sr=hedef_sr)
            if veri.size == 0:
                continue

            abs_v = np.abs(veri)
            tepe_v = float(np.max(abs_v)) if np.max(abs_v) > 1e-6 else 1.0
            aktif_ind = np.where(abs_v > max(0.008, tepe_v * 0.012))[0]
            if aktif_ind.size > 0:
                bas_k = 0 if i == 0 else max(0, int(aktif_ind[0]) - int(hedef_sr * 0.035))
                son_k = min(veri.size, int(aktif_ind[-1]) + int(hedef_sr * 0.040))
                if son_k > bas_k + 400:
                    veri = veri[bas_k:son_k].copy()

            if birlestirilmis_seviye_dengele and veri.size > 400:
                veri = _lufs_ve_tavan_dengele(veri, sample_rate=hedef_sr, hedef_lufs=-18.5, tavan_genlik=0.891)

            fade_n = min(int(hedef_sr * (float(mikro_fade_ms) / 1000.0)), veri.size // 4)
            if fade_n > 0:
                veri[:fade_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
                veri[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))

            parcalar.append(veri.astype(np.float32))
            if i < len(girdi_dosyalari) - 1 and baz_bosluk_sn > 0.0:
                hash_deger = int(hashlib.sha1(f"{dosya_str}|{i}".encode("utf-8")).hexdigest()[:6], 16)
                jitter_orani = ((hash_deger % 201) - 100) / 1000.0
                cumle_sure_faktoru = 1.05 if veri.size > (hedef_sr * 3.2) else 1.0
                etkin_bosluk_sn = max(0.080, baz_bosluk_sn * (1.0 + jitter_orani) * cumle_sure_faktoru)
                parcalar.append(
                    _oda_nefesi_boslugu_uret(veri, int(hedef_sr * etkin_bosluk_sn), sample_rate=hedef_sr, tohum=hash_deger)
                )

        if not parcalar:
            return False

        parcalar.append(np.zeros(int(hedef_sr * 0.120), dtype=np.float32))
        birlesik_ses = np.concatenate(parcalar).astype(np.float32)
        if birlestirilmis_seviye_dengele:
            birlesik_ses = _lufs_ve_tavan_dengele(birlesik_ses, sample_rate=hedef_sr, hedef_lufs=-18.5, tavan_genlik=0.891)

        kaydedildi = sesi_diske_kaydet(
            birlesik_ses,
            cikti_yolu=str(cikti_dosyasi),
            sample_rate=hedef_sr,
            hiz=1.0,
            wav_hassasiyeti=wav_hassasiyeti,
        )
        return bool(kaydedildi and os.path.exists(str(cikti_dosyasi)) and os.path.getsize(str(cikti_dosyasi)) > 1000)
    except Exception as e:
        print(f"   ⚠️ Stüdyo ses birleştirme hatası: {e}")
        return False


# ==============================================================================
# 7. TOKEN BAZLI ANINDA DURDURMA VE CANLI İLERLEME KRİTERİ
# ==============================================================================
try:
    from transformers import StoppingCriteria, StoppingCriteriaList

    class _StudyoDurdurmaVeIlerlemeKriteri(StoppingCriteria):
        def __init__(
            self,
            motor: "MuallimunStudyoSesMotoru",
            baslangic_len: int,
            hedef_tok: int,
            ilerleme_cb: Optional[Callable[[int, str], None]] = None,
            cancel_token: Optional[CancelToken] = None,
            tekrar_kontrolu_aktif: bool = False,
        ):
            super().__init__()
            self.motor = motor
            self.baslangic_len = baslangic_len
            self.hedef_tok = max(20, hedef_tok)
            self.ilerleme_cb = ilerleme_cb
            self.cancel_token = cancel_token
            self.tekrar_kontrolu_aktif = tekrar_kontrolu_aktif
            self.tekrar_tespit_edildi = False
            self.son_yuzde = 10

        def __call__(self, input_ids: torch.LongTensor, scores: torch.FloatTensor, **kwargs) -> bool:
            if self.motor.iptal_edildi_mi(self.cancel_token):
                return True
            uretilen = int(input_ids.shape[-1]) - self.baslangic_len

            if self.tekrar_kontrolu_aktif and uretilen >= 40 and (uretilen % 10 == 0):
                son_tokenlar = input_ids[0, self.baslangic_len:].tolist()
                if _token_tekrar_dongusu_var_mi(son_tokenlar):
                    self.tekrar_tespit_edildi = True
                    return True

            if self.ilerleme_cb and uretilen > 0 and (uretilen % 5 == 0):
                yuzde = min(92, 15 + int((uretilen / float(self.hedef_tok)) * 77))
                if yuzde > self.son_yuzde:
                    self.son_yuzde = yuzde
                    try:
                        self.ilerleme_cb(yuzde, "🎙️ Akustik ses dalgaları örülüyor...")
                    except Exception:
                        pass
            return False
except Exception:
    StoppingCriteria = object
    StoppingCriteriaList = list


# ==============================================================================
# 8. ANA STÜDYO SES MOTORU SINIFI (SPARK-TTS + DİREKT HIZLI TTS + XTTS v2)
# ==============================================================================
class MuallimunStudyoSesMotoru:
    def __init__(
        self,
        motor_tercihi: str = AKTIF_MOTOR_TERCIHI,
        log_callback: Optional[Callable[[str], None]] = None,
        zorunlu_kademe: Optional[str] = None,
    ):
        self._sentez_kilidi = threading.RLock()
        self.cuda_mevcut = torch.cuda.is_available()
        self.kullanici_cpu_zorladi = (zorunlu_kademe == "CPU_MODU")
        self.device = "cpu" if (not self.cuda_mevcut or self.kullanici_cpu_zorladi) else "cuda"

        self.motor_tipi = motor_tercihi if motor_tercihi in GLOBAL_ENGINE_IDS else "SPARK_ARABIC"
        self.processor = None
        self.spark_model = None
        self.llm_submodule = None
        self.eos_token_ids: List[int] = []
        self.pad_token_id: int = 151643
        self.xtts_model = None
        self.chatterbox_model = None
        self.kokoro_pipelines: Dict[str, Any] = {}
        self.mms_fa_model = None
        self.mms_fa_tokenizer = None
        self.omnivoice_sidecar = OmniVoiceSidecarManager(log_fn=self._log)
        self._aktif_omnivoice_instruct: Optional[str] = None
        self._aktif_omnivoice_steps: int = 32
        self._omnivoice_tasarim_capalari: Dict[str, Tuple[str, str]] = {}
        self._son_uretilen_akustik_metin: str = ""
        self.latent_onbellek: Dict[str, Any] = {}
        self._audio_token_cache: Dict[Any, Tuple[torch.Tensor, torch.Tensor]] = {}
        self._active_ref_key: Optional[str] = None
        self.log_callback = log_callback
        self._durdur_event = threading.Event()
        self.son_hata_mesaji: str = ""
        self.son_kullanilan_tohum: int = 0

        self.aktif_kademe_kodu = "PRO_STUDYO_12GB_USTU"
        self.dusuk_vram_modu = False
        self.max_token_ust_sinir = 1150
        self.kelime_token_carpani = 52
        self.bolme_esigi_kelime = 34
        self.parca_maks_kelime = 18

        _dahili_torchaudio_koprusunu_kur()
        _eski_gecici_onbellek_dosyalarini_temizle()

        self._log("=" * 68)
        self._log(f"🎛️  MUALLİMUN STÜDYO SES MOTORU BAŞLATILIYOR ({self.motor_tipi})")
        if self.device == "cuda":
            gpu_adi = torch.cuda.get_device_name(0)
            vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            bos_gb = None
            try:
                bos_byte, _ = torch.cuda.mem_get_info(0)
                bos_gb = bos_byte / (1024 ** 3)
            except Exception:
                pass
            secilecek_kademe = (
                zorunlu_kademe
                if (zorunlu_kademe and zorunlu_kademe in DONANIM_PROFILLERI)
                else vram_miktarina_gore_kademe_belirle(vram_gb, cuda_aktif=True, bos_gb=bos_gb)
            )
            self.donanim_kademesini_uygula(secilecek_kademe, kullanici_zorunlu=(zorunlu_kademe is not None))
            self._log(f"🚀 GPU: {gpu_adi} ({vram_gb:.1f} GB VRAM)")
            self._log(f"⚙️ Seçilen Donanım Kademesi: {DONANIM_PROFILLERI[self.aktif_kademe_kodu]['ad']}")
        else:
            self.donanim_kademesini_uygula("CPU_MODU", kullanici_zorunlu=True)
            self._log("💻 CPU Modu aktif: İşlemci çekirdekleri optimize edildi.")
        self._log("=" * 68)

        if self.motor_tipi == "FAST_DIRECT_TTS":
            self._log("⚡ Hızlı Direkt Neural TTS hazır! (VRAM: 0 MB)")
            return
        if self.motor_tipi == "XTTS_STUDIO":
            self._xtts_motorunu_yukle()
            return
        if self.motor_tipi in ("OMNIVOICE_DESIGN", "CHATTERBOX_MULTI", "KOKORO_82M", "MMS_TTS_FA"):
            self._log(f"🎛️ {self.motor_tipi} seçildi (ilk sentezde belleğe yüklenecek).")
            return
        self._spark_motorunu_yukle()

    @property
    def durdur_istegi(self) -> bool:
        return self._durdur_event.is_set()

    @durdur_istegi.setter
    def durdur_istegi(self, deger: bool) -> None:
        if deger:
            self._durdur_event.set()
        else:
            self._durdur_event.clear()

    def _tohum_uygula(self, tohum: Optional[int] = None, parca_ofset: int = 0) -> int:
        if tohum is not None and int(tohum) > 0:
            baz = int(tohum)
        else:
            baz = random.SystemRandom().randint(100_000, 999_999_999)
        if parca_ofset == 0:
            self.son_kullanilan_tohum = baz
        etkin = (baz + max(0, int(parca_ofset))) % 2_147_483_647
        random.seed(etkin)
        np.random.seed(etkin % (2**32 - 1))
        torch.manual_seed(etkin)
        if torch.cuda.is_available():
            try:
                torch.cuda.manual_seed_all(etkin)
            except Exception:
                pass
        return baz

    def durdur(self) -> None:
        self._durdur_event.set()

    def iptal_edildi_mi(self, cancel_token: Optional[CancelToken] = None) -> bool:
        if self._durdur_event.is_set():
            return True
        if cancel_token is not None and cancel_token.is_cancelled:
            return True
        return False

    def bosalt(self, sadece_pasif_modelleri: bool = False) -> None:
        if not self._sentez_kilidi.acquire(timeout=3.0):
            return
        try:
            if not sadece_pasif_modelleri or self.motor_tipi != "SPARK_ARABIC":
                if self.spark_model is not None:
                    try:
                        self.spark_model.to("cpu")
                    except Exception:
                        pass
                    self.spark_model = None
                    self.processor = None
                    self.llm_submodule = None
                    self._audio_token_cache.clear()

            if not sadece_pasif_modelleri or self.motor_tipi != "XTTS_STUDIO":
                if self.xtts_model is not None:
                    try:
                        self.xtts_model.to("cpu")
                    except Exception:
                        pass
                    self.xtts_model = None
                    self.latent_onbellek.clear()

            if not sadece_pasif_modelleri or self.motor_tipi != "CHATTERBOX_MULTI":
                if getattr(self, "chatterbox_model", None) is not None:
                    for _sub in ("t3", "s3gen", "ve"):
                        _m_sub = getattr(self.chatterbox_model, _sub, None)
                        if _m_sub is not None and hasattr(_m_sub, "to"):
                            try:
                                _m_sub.to("cpu")
                            except Exception:
                                pass
                    self.chatterbox_model = None
            if not sadece_pasif_modelleri or self.motor_tipi != "KOKORO_82M":
                if getattr(self, "kokoro_pipelines", None):
                    self.kokoro_pipelines.clear()
            if not sadece_pasif_modelleri or self.motor_tipi != "OMNIVOICE_DESIGN":
                for _cp_yol, _ in list(getattr(self, "_omnivoice_tasarim_capalari", {}).values()):
                    try:
                        if _cp_yol and os.path.exists(_cp_yol):
                            os.remove(_cp_yol)
                    except OSError:
                        pass
                if hasattr(self, "_omnivoice_tasarim_capalari"):
                    self._omnivoice_tasarim_capalari.clear()
                if getattr(self, "omnivoice_sidecar", None) is not None:
                    self.omnivoice_sidecar.durdur()
            if not sadece_pasif_modelleri or self.motor_tipi != "MMS_TTS_FA":
                if getattr(self, "mms_fa_model", None) is not None:
                    self.mms_fa_model = None
                    self.mms_fa_tokenizer = None

            gc.collect()
            if torch.cuda.is_available():
                try:
                    torch.cuda.synchronize()
                    torch.cuda.empty_cache()
                    if hasattr(torch.cuda, "ipc_collect"):
                        torch.cuda.ipc_collect()
                except Exception:
                    pass
        finally:
            self._sentez_kilidi.release()

    def aktif_motoru_degistir(self, yeni_motor_tipi: str) -> None:
        hedef = yeni_motor_tipi if yeni_motor_tipi in GLOBAL_ENGINE_IDS else "SPARK_ARABIC"
        if hedef == self.motor_tipi:
            return
        if self._sentez_kilidi.acquire(timeout=0.35):
            try:
                self.motor_tipi = hedef
                self.bosalt(sadece_pasif_modelleri=True)
            finally:
                self._sentez_kilidi.release()
        else:
            self.motor_tipi = hedef

    def _chatterbox_motorunu_yukle(self) -> bool:
        with self._sentez_kilidi:
            if getattr(self, "chatterbox_model", None) is not None:
                return True
            self.motor_tipi = "CHATTERBOX_MULTI"
            self.bosalt(sadece_pasif_modelleri=True)
            try:
                import importlib.util as _ilu
                if _ilu.find_spec("chatterbox") is None:
                    self.son_hata_mesaji = (
                        "Chatterbox Multilingual bu ortamda kurulu değil. "
                        "Lütfen 'Modeller & Kurulum' ekranından kontrol edin veya 'Hızlı Direkt TTS' seçin."
                    )
                    return False
                _chatterbox_guvenli_filigran_hazirla()
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                self._log(f"🎭 Chatterbox Multilingual ({self.device.upper()}) yükleniyor...")
                orig_load = torch.load
                try:
                    torch.load = lambda *a, **kw: orig_load(*a, **{**kw, "weights_only": False})
                    try:
                        self.chatterbox_model = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
                    except TypeError:
                        self.chatterbox_model = ChatterboxMultilingualTTS.from_pretrained(self.device)
                finally:
                    torch.load = orig_load
                self._log("✅ Chatterbox Multilingual Hazır!")
                return True
            except ImportError as ie:
                detay = str(ie).strip() or "chatterbox paketi bulunamadı"
                self.son_hata_mesaji = (
                    f"Chatterbox Multilingual yüklenemedi ({detay}). "
                    "Lütfen 'Modeller & Kurulum' ekranından kontrol edin veya 'Hızlı Direkt TTS' seçin."
                )
                self._log(f"⚠️ {self.son_hata_mesaji}")
                return False
            except Exception as e:
                import traceback as _tb
                zincir: list[str] = []
                cur: BaseException | None = e
                gorulen: set[int] = set()
                while cur is not None and id(cur) not in gorulen:
                    gorulen.add(id(cur))
                    t = str(cur).strip()
                    if t:
                        zincir.append(t)
                    cur = cur.__cause__ or cur.__context__
                konum = ""
                try:
                    fr = _tb.extract_tb(e.__traceback__)[-1]
                    konum = f" [{Path(fr.filename).name}:{fr.lineno}]"
                except Exception:
                    pass
                ozet = (" | ".join(zincir) if zincir else type(e).__name__) + konum
                self.son_hata_mesaji = f"Chatterbox Multilingual yükleme hatası: {ozet}"
                self._log(f"⚠️ {self.son_hata_mesaji}")
                self.chatterbox_model = None
                gc.collect()
                if torch.cuda.is_available():
                    try:
                        torch.cuda.empty_cache()
                    except Exception:
                        pass
                return False

    def _kokoro_pipeline_getir(self, dil_kodu: str):
        with self._sentez_kilidi:
            ham_k = sentez_dili_bilgisi(dil_kodu).get("kokoro")
            if not ham_k:
                self.son_hata_mesaji = f"Kokoro-82M '{dil_kodu.upper()}' dilini desteklemiyor (Yalnızca EN, ES, FR)."
                return None
            lang_code = str(ham_k)
            if lang_code in self.kokoro_pipelines:
                return self.kokoro_pipelines[lang_code]
            try:
                from kokoro import KPipeline
                self._log(f"⚡ Kokoro-82M pipeline ({lang_code}) yükleniyor...")
                pipe = KPipeline(lang_code=lang_code)
                self.kokoro_pipelines[lang_code] = pipe
                return pipe
            except ImportError:
                self.son_hata_mesaji = (
                    "Kokoro-82M için 'kokoro' paketi kurulu değil. "
                    "Lütfen 'Modeller & Kurulum' ekranından tek tıkla kurun."
                )
                return None
            except Exception as e:
                self.son_hata_mesaji = f"Kokoro-82M yükleme hatası: {e}"
                return None

    def _mms_fa_motorunu_yukle(self) -> bool:
        with self._sentez_kilidi:
            if getattr(self, "mms_fa_model", None) is not None and getattr(self, "mms_fa_tokenizer", None) is not None:
                return True
            try:
                from transformers import AutoTokenizer, VitsModel
                self._log(f"🇮🇷 Meta MMS-TTS Farsça ({self.device.upper()}) yükleniyor...")
                self.mms_fa_tokenizer = AutoTokenizer.from_pretrained("facebook/mms-tts-fas")
                self.mms_fa_model = VitsModel.from_pretrained("facebook/mms-tts-fas").to(self.device)
                self.mms_fa_model.eval()
                return True
            except Exception as e:
                self.son_hata_mesaji = (
                    f"Meta MMS-TTS Farsça modeli yüklenemedi ({e}). "
                    "Lütfen 'Modeller & Kurulum' ekranından 'Meta MMS-TTS Farsça' modelini indirin."
                )
                return False

    @staticmethod
    def _wsola_zaman_dengele_24k(x: np.ndarray, hiz_orani: float, sr: int = 24000) -> np.ndarray:
        # Zaman-düzlemli (Time-Domain) WSOLA hız dengeleyici — STFT faz vokoder metalikliği üretmez.
        x = np.asarray(x, dtype=np.float32).flatten()
        if x.size < 1200 or abs(hiz_orani - 1.0) < 0.015:
            return x
        win = int(sr * 0.030)
        hop_s = win // 2
        hop_a = max(1, int(round(hop_s * hiz_orani)))
        tol = int(sr * 0.012)
        hann = np.hanning(win).astype(np.float32)
        out_frames = int((x.size - win - tol) / max(1, hop_a))
        if out_frames < 2:
            return x
        y = np.zeros(out_frames * hop_s + win, dtype=np.float32)
        norm = np.zeros(out_frames * hop_s + win, dtype=np.float32)
        y[:win] += x[:win] * hann
        norm[:win] += hann
        son_pos = 0
        for m in range(1, out_frames):
            hedef = m * hop_a
            dogal = son_pos + hop_s
            if dogal + win <= x.size:
                ref = x[dogal : dogal + hop_s]
                a_bas = max(0, hedef - tol)
                a_son = min(x.size - win, hedef + tol)
                if a_son > a_bas and float(np.dot(ref, ref)) > 1e-8:
                    kor = np.correlate(x[a_bas : a_son + hop_s], ref, mode="valid")
                    secilen = a_bas + int(np.argmax(kor))
                else:
                    secilen = min(max(0, hedef), x.size - win)
            else:
                secilen = min(max(0, hedef), x.size - win)
            son_pos = secilen
            s_pos = m * hop_s
            y[s_pos : s_pos + win] += x[secilen : secilen + win] * hann
            norm[s_pos : s_pos + win] += hann
        gecerli = norm > 1e-4
        y[gecerli] /= norm[gecerli]
        son_ind = int(np.where(gecerli)[0][-1]) + 1 if np.any(gecerli) else y.size
        return y[:son_ind].astype(np.float32)

    @classmethod
    def _dogal_cocuk_formant_kaydir(cls, wav_24k: np.ndarray, formant_orani: float, canlilik_hizi: float = 1.04) -> np.ndarray:
        # Hem ses perdesini (F0) hem vokal yolu formantlarını (F1-F3) faz bozulması olmadan çocuk boyutuna taşır.
        veri = np.asarray(wav_24k, dtype=np.float32).flatten()
        if veri.size < 1600 or abs(formant_orani - 1.0) < 0.02:
            return veri
        kaydirilmis = _yuksek_kalite_resample(veri, int(round(24000 * formant_orani)), 24000)
        return cls._wsola_zaman_dengele_24k(kaydirilmis, hiz_orani=(canlilik_hizi / formant_orani), sr=24000)

    @classmethod
    def _akustik_rol_perdesi_uygula(cls, wav_24k: np.ndarray, semitone: float) -> np.ndarray:
        if abs(semitone) < 0.15 or wav_24k.size < 1200:
            return wav_24k
        oran = float(2.0 ** (float(semitone) / 12.0))
        canlilik = 1.03 if semitone > 1.2 else 1.00
        return cls._dogal_cocuk_formant_kaydir(wav_24k, formant_orani=oran, canlilik_hizi=canlilik)

    @classmethod
    def _gercekci_cocuk_vokal_donusumu(cls, wav_24k: np.ndarray, rol_kodu: str) -> np.ndarray:
        veri = np.asarray(wav_24k, dtype=np.float32).flatten()
        if veri.size < 1600 or rol_kodu not in COCUK_VOKAL_PROFIL_HARITASI:
            return veri
        f_oran, hpf_hz, parlak_db, canlilik = COCUK_VOKAL_PROFIL_HARITASI[rol_kodu]
        kaydirilmis = _yuksek_kalite_resample(veri, int(round(24000 * f_oran)), 24000)
        try:
            sos_hp = signal.butter(2, hpf_hz, btype="highpass", fs=24000, output="sos")
            if kaydirilmis.size > 64:
                kaydirilmis = signal.sosfiltfilt(sos_hp, kaydirilmis).astype(np.float32)
        except Exception:
            pass
        kaydirilmis = _studyo_kutu_boguklugu_ve_tiz_eq(
            kaydirilmis, sample_rate=24000, mud_fc=340.0, mud_gain_db=-2.2, shelf_fc=3400.0, shelf_gain_db=parlak_db
        )
        return cls._wsola_zaman_dengele_24k(kaydirilmis, hiz_orani=(canlilik / f_oran), sr=24000)

    def _edge_tts_kontrol_et(self) -> None:
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            raise RuntimeError(
                "Hızlı Direkt TTS için 'edge-tts' paketi kurulu değil. "
                "Lütfen 'Modeller & Kurulum' ekranından 'Edge-TTS' modülünü kurun."
            )

    def _xtts_motorunu_yukle(self) -> bool:
        with self._sentez_kilidi:
            if self.xtts_model is not None:
                self._xtts_gpt_inference_yamasi_uygula()
                return True

            self.motor_tipi = "XTTS_STUDIO"
            self.bosalt(sadece_pasif_modelleri=True)

            try:
                import importlib.util as _ilu
                spec_tts = _ilu.find_spec("TTS")
                if spec_tts is None or not spec_tts.origin:
                    self.son_hata_mesaji = (
                        "Coqui XTTS v2 bu pakette kurulu değil. "
                        "Lütfen 'OmniVoice 0.6B', 'Spark-TTS' veya 'Hızlı Direkt TTS' seçin."
                    )
                    return False
                tts_pkg_dir = Path(spec_tts.origin).resolve().parent
                if not (tts_pkg_dir / "vocoder" / "configs").exists():
                    self.son_hata_mesaji = (
                        "Coqui XTTS v2 paket dosyaları (vocoder/configs) bu kurulumda eksik. "
                        "Lütfen 'OmniVoice 0.6B', 'Spark-TTS' veya 'Hızlı Direkt TTS' seçin."
                    )
                    self._log(f"⚠️ {self.son_hata_mesaji}")
                    return False

                from TTS.api import TTS
                self._log("📥 Coqui XTTS v2 Stüdyo Modeli yükleniyor...")

                orig_load = torch.load
                try:
                    torch.load = lambda *a, **kw: orig_load(*a, **{**kw, "weights_only": False})
                    tts_wrapper = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(self.device)
                finally:
                    torch.load = orig_load

                self.xtts_model = tts_wrapper.synthesizer.tts_model
                self._xtts_gpt_inference_yamasi_uygula()
                self._log("✅ Coqui XTTS v2 Hazır!")
                return True
            except Exception as e:
                zincir: list[str] = []
                cur: BaseException | None = e
                gorulen: set[int] = set()
                while cur is not None and id(cur) not in gorulen:
                    gorulen.add(id(cur))
                    t = str(cur).strip()
                    if t:
                        zincir.append(t)
                    cur = cur.__cause__ or cur.__context__
                ozet = " | ".join(zincir) if zincir else type(e).__name__
                self.son_hata_mesaji = f"Coqui XTTS v2 yüklenemedi: {ozet}"
                self._log(f"⚠️ {self.son_hata_mesaji}")
                self.xtts_model = None
                gc.collect()
                if torch.cuda.is_available():
                    try:
                        torch.cuda.empty_cache()
                    except Exception:
                        pass
                return False

    def _xtts_gpt_inference_yamasi_uygula(self) -> None:
        try:
            import importlib.metadata
            try:
                _ct_ver = importlib.metadata.version("coqui-tts")
                _parcalar = [int(x) for x in _ct_ver.split(".")[:2] if x.isdigit()]
                if len(_parcalar) >= 2 and (_parcalar[0], _parcalar[1]) >= (0, 25):
                    if self.xtts_model is not None and hasattr(self.xtts_model, "gpt"):
                        gpt_inf = getattr(self.xtts_model.gpt, "gpt_inference", None)
                        if gpt_inf is not None:
                            gpt_inf._validate_model_kwargs = lambda *a, **k: None
                    return
            except importlib.metadata.PackageNotFoundError:
                pass
            from transformers.cache_utils import DynamicCache
            from transformers.models.gpt2.modeling_gpt2 import GPT2Model
            from TTS.tts.layers.xtts.gpt_inference import GPT2InferenceModel

            if not getattr(GPT2Model, "_muallimun_gpt2_cache_patched", False):
                orig_gpt2_fwd = GPT2Model.forward

                @functools.wraps(orig_gpt2_fwd)
                def _patched_gpt2_fwd(model_self, input_ids=None, past_key_values=None, *args, **kwargs):
                    if past_key_values is not None:
                        if hasattr(past_key_values, "get_seq_length"):
                            if past_key_values.get_seq_length() == 0:
                                past_key_values = None
                            elif hasattr(past_key_values, "to_legacy_cache"):
                                past_key_values = past_key_values.to_legacy_cache()
                        elif isinstance(past_key_values, (tuple, list)) and (
                            len(past_key_values) == 0 or past_key_values[0] is None
                        ):
                            past_key_values = None

                    out = orig_gpt2_fwd(
                        model_self, input_ids=input_ids, past_key_values=past_key_values, *args, **kwargs
                    )
                    if (
                        hasattr(out, "past_key_values")
                        and out.past_key_values is not None
                        and isinstance(out.past_key_values, (tuple, list))
                    ):
                        cache_obj = DynamicCache.from_legacy_cache(out.past_key_values)
                        out.past_key_values = cache_obj
                        if isinstance(out, dict):
                            out["past_key_values"] = cache_obj
                    return out

                GPT2Model.forward = _patched_gpt2_fwd
                GPT2Model._muallimun_gpt2_cache_patched = True

            GPT2InferenceModel._validate_model_kwargs = lambda self, model_kwargs: None

            if not getattr(GPT2InferenceModel, "_muallimun_xtts_cls_patched", False):
                orig_cls_fwd = GPT2InferenceModel.forward

                @functools.wraps(orig_cls_fwd)
                def _xtts_cls_safe_fwd(model_self, input_ids=None, past_key_values=None, *args, **kwargs):
                    if past_key_values is not None:
                        if isinstance(past_key_values, (tuple, list)):
                            if len(past_key_values) == 0 or past_key_values[0] is None:
                                past_key_values = None
                            else:
                                past_key_values = DynamicCache.from_legacy_cache(past_key_values)
                        elif hasattr(past_key_values, "get_seq_length") and past_key_values.get_seq_length() == 0:
                            past_key_values = None

                    out = orig_cls_fwd(
                        model_self, input_ids=input_ids, past_key_values=past_key_values, *args, **kwargs
                    )
                    if (
                        hasattr(out, "past_key_values")
                        and out.past_key_values is not None
                        and isinstance(out.past_key_values, (tuple, list))
                    ):
                        cache_obj = DynamicCache.from_legacy_cache(out.past_key_values)
                        out.past_key_values = cache_obj
                        if isinstance(out, dict):
                            out["past_key_values"] = cache_obj
                    return out

                GPT2InferenceModel.forward = _xtts_cls_safe_fwd
                GPT2InferenceModel._muallimun_xtts_cls_patched = True

            def _xtts_kesin_prepare_inputs(
                model_self, input_ids, past_key_values=None, attention_mask=None, use_cache=None, **kwargs
            ):
                past_len = 0
                if past_key_values is not None:
                    if isinstance(past_key_values, (tuple, list)):
                        if len(past_key_values) > 0 and past_key_values[0] is not None:
                            past_key_values = DynamicCache.from_legacy_cache(past_key_values)
                        else:
                            past_key_values = None
                    if past_key_values is not None and hasattr(past_key_values, "get_seq_length"):
                        past_len = int(past_key_values.get_seq_length())

                if past_len > 0:
                    input_ids = input_ids[:, -1].unsqueeze(-1)
                else:
                    past_key_values = None

                position_ids = kwargs.get("position_ids", None)
                if attention_mask is not None and position_ids is None:
                    position_ids = attention_mask.long().cumsum(-1) - 1
                    position_ids.masked_fill_(attention_mask == 0, 1)
                    if past_len > 0:
                        position_ids = position_ids[:, -1].unsqueeze(-1)
                else:
                    position_ids = None

                return {
                    "input_ids": input_ids,
                    "past_key_values": past_key_values,
                    "use_cache": use_cache,
                    "position_ids": position_ids,
                    "attention_mask": attention_mask,
                    "token_type_ids": kwargs.get("token_type_ids", None),
                }

            GPT2InferenceModel.prepare_inputs_for_generation = _xtts_kesin_prepare_inputs

            if self.xtts_model is not None and hasattr(self.xtts_model, "gpt"):
                if getattr(self.xtts_model.gpt, "gpt_inference", None) is None and hasattr(
                    self.xtts_model.gpt, "init_gpt_for_inference"
                ):
                    self.xtts_model.gpt.init_gpt_for_inference()
                gpt_inf = getattr(self.xtts_model.gpt, "gpt_inference", None)
                if gpt_inf is not None:
                    gpt_inf._validate_model_kwargs = lambda model_kwargs: None
        except Exception as e:
            self._log(f"⚠️ XTTS uyumluluk yaması uyarısı: {e}")

    def _spark_motorunu_yukle(self) -> bool:
        with self._sentez_kilidi:
            if self.spark_model is not None:
                try:
                    self.spark_model.to(self.device)
                except Exception:
                    pass
                return True

            self.motor_tipi = "SPARK_ARABIC"
            self.bosalt(sadece_pasif_modelleri=True)

            try:
                import huggingface_hub.file_download
                # Windows Administrator hesaplarında bozuk symlink ([Errno 22] Invalid argument) oluşmasını önler
                huggingface_hub.file_download.are_symlinks_supported = lambda *a, **kw: False

                from transformers import AutoProcessor, AutoModel
                self._log(f"📥 '{SPARK_HF_MODEL_ID}' (24kHz BiCodec) modeli {self.device.upper()} belleğine yükleniyor...")
                try:
                    self.processor = AutoProcessor.from_pretrained(SPARK_HF_MODEL_ID, trust_remote_code=True)
                    self.spark_model = AutoModel.from_pretrained(
                        SPARK_HF_MODEL_ID, trust_remote_code=True, low_cpu_mem_usage=False
                    ).eval().to(self.device)
                except OSError as os_err:
                    self._log(f"🔄 Bozuk model önbelleği algılandı ({os_err}), otomatik temizlenip onarılıyor...")
                    hf_cache_kok = Path.home() / ".cache" / "huggingface" / "hub" / f"models--{SPARK_HF_MODEL_ID.replace('/', '--')}"
                    if hf_cache_kok.exists():
                        shutil.rmtree(hf_cache_kok, ignore_errors=True)
                    self.processor = AutoProcessor.from_pretrained(
                        SPARK_HF_MODEL_ID, trust_remote_code=True, force_download=True
                    )
                    self.spark_model = AutoModel.from_pretrained(
                        SPARK_HF_MODEL_ID, trust_remote_code=True, low_cpu_mem_usage=False
                    ).eval().to(self.device)

                if hasattr(self.processor, "link_model"):
                    self.processor.link_model(self.spark_model)

                self._spark_v5_uyumluluk_ve_onbellek_yamasi()

                if self.device == "cuda":
                    torch.cuda.empty_cache()

                self._log(f"✅ 'IbrahimSalah/Arabic-TTS-Spark' Hazır! (EOS Kilitleri: {self.eos_token_ids})")
                return True
            except Exception as e:
                self.processor = None
                self.spark_model = None
                self.son_hata_mesaji = f"Spark-TTS modeli yüklenemedi: {e}"
                self._log(f"⚠️ {self.son_hata_mesaji}")
                return False

    def donanim_kademesini_uygula(self, kademe_kodu: str, kullanici_zorunlu: bool = False) -> Dict[str, Any]:
        if kademe_kodu == "CPU_MODU":
            if kullanici_zorunlu or not self.cuda_mevcut:
                self.kullanici_cpu_zorladi = True
                self.device = "cpu"
                if self.spark_model is not None:
                    try:
                        self.spark_model.to("cpu")
                        if self.cuda_mevcut:
                            torch.cuda.empty_cache()
                    except Exception:
                        pass
            else:
                vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
                kademe_kodu = vram_miktarina_gore_kademe_belirle(vram_gb, cuda_aktif=True)
        elif self.cuda_mevcut:
            self.kullanici_cpu_zorladi = False
            self.device = "cuda"

        prof = DONANIM_PROFILLERI.get(kademe_kodu, DONANIM_PROFILLERI["HAFIF_4_6GB"])
        self.aktif_kademe_kodu = prof["kod"]
        self.max_token_ust_sinir = int(prof["max_token_ust_sinir"])
        self.kelime_token_carpani = int(prof["kelime_token_carpani"])
        self.bolme_esigi_kelime = int(prof["bolme_esigi_kelime"])
        self.parca_maks_kelime = int(prof["parca_maks_kelime"])
        self.dusuk_vram_modu = bool(prof["her_uretimde_cache_temizle"])
        return prof

    def _log(self, mesaj: str) -> None:
        print(mesaj)
        if self.log_callback is not None:
            try:
                self.log_callback(mesaj)
            except Exception:
                pass

    def _spark_v5_uyumluluk_ve_onbellek_yamasi(self) -> None:
        cfg = self.spark_model.config
        llm_cfg = getattr(cfg, "llm_config", None) or getattr(cfg, "text_config", None)

        for name, mod in self.spark_model.named_modules():
            if mod is self.spark_model:
                continue
            m_cfg = getattr(mod, "config", None)
            if m_cfg is not None and hasattr(m_cfg, "num_hidden_layers"):
                if (
                    getattr(m_cfg, "vocab_size", 0) > 30000
                    or "qwen" in type(mod).__name__.lower()
                    or name in ("llm", "model", "language_model", "text_model")
                ):
                    self.llm_submodule = mod
                    llm_cfg = m_cfg
                    break

        if isinstance(llm_cfg, dict):
            for k, v in llm_cfg.items():
                if not hasattr(cfg, k) or getattr(cfg, k) is None:
                    setattr(cfg, k, v)
        elif llm_cfg is not None:
            for k in dir(llm_cfg):
                if k.startswith("__"):
                    continue
                try:
                    v = getattr(llm_cfg, k)
                    if not callable(v) and (not hasattr(cfg, k) or getattr(cfg, k) is None):
                        setattr(cfg, k, v)
                except Exception:
                    pass

        aday_eos = []
        tok = getattr(self.processor, "tokenizer", None)
        if tok is not None:
            if getattr(tok, "eos_token_id", None) is not None:
                eid = tok.eos_token_id
                aday_eos.extend(eid if isinstance(eid, list) else [eid])
            try:
                vocab = tok.get_vocab()
                for t_str, t_id in vocab.items():
                    t_low = t_str.lower()
                    if t_low in (
                        "<|im_end|>",
                        "<|endoftext|>",
                        "<|end_semantic_token|>",
                        "<|end_of_semantic|>",
                        "<|end_audio|>",
                    ):
                        aday_eos.append(int(t_id))
            except Exception:
                pass

        if not aday_eos:
            aday_eos = [151643, 151645]

        self.eos_token_ids = sorted(list({int(x) for x in aday_eos if x is not None and int(x) >= 0}))
        self.pad_token_id = int(getattr(tok, "pad_token_id", None) or self.eos_token_ids[0])

        eksik_varsayilanlar = {
            "num_hidden_layers": 24,
            "hidden_size": 896,
            "num_attention_heads": 14,
            "num_key_value_heads": 2,
            "intermediate_size": 4864,
            "max_position_embeddings": 32768,
            "vocab_size": 166000,
            "rms_norm_eps": 1e-6,
            "rope_theta": 1000000.0,
            "sliding_window": 32768,
            "use_sliding_window": False,
            "max_window_layers": 24,
            "hidden_act": "silu",
            "is_encoder_decoder": False,
            "use_cache": True,
            "eos_token_id": self.eos_token_ids,
            "pad_token_id": self.pad_token_id,
        }
        for k, v in eksik_varsayilanlar.items():
            if not hasattr(cfg, k) or getattr(cfg, k) is None or k in ("eos_token_id", "pad_token_id"):
                try:
                    setattr(cfg, k, v)
                except Exception:
                    pass

        if not hasattr(cfg, "head_dim") or getattr(cfg, "head_dim") is None:
            try:
                setattr(cfg, "head_dim", int(cfg.hidden_size // cfg.num_attention_heads))
            except Exception:
                pass

        if hasattr(self.spark_model, "generation_config") and self.spark_model.generation_config is not None:
            try:
                self.spark_model.generation_config.eos_token_id = self.eos_token_ids
                self.spark_model.generation_config.pad_token_id = self.pad_token_id
                self.spark_model.generation_config.use_cache = True
            except Exception:
                pass

        for hedef_mod in (self.spark_model, self.llm_submodule):
            if hedef_mod is not None and hasattr(hedef_mod, "prepare_inputs_for_generation"):
                orig_prep = hedef_mod.prepare_inputs_for_generation

                def _make_safe_prep(fn):
                    @functools.wraps(fn)
                    def _guvenli_prepare_inputs(input_ids, past_key_values=None, **kwargs):
                        bos_cache = (
                            past_key_values is not None
                            and hasattr(past_key_values, "get_seq_length")
                            and past_key_values.get_seq_length() == 0
                        )
                        if bos_cache:
                            res = fn(input_ids, past_key_values=None, **kwargs)
                            res["past_key_values"] = past_key_values
                            return res
                        return fn(input_ids, past_key_values=past_key_values, **kwargs)
                    return _guvenli_prepare_inputs

                hedef_mod.prepare_inputs_for_generation = _make_safe_prep(orig_prep)

        if hasattr(self.spark_model, "tokenize_audio"):
            orig_tokenize_audio = self.spark_model.tokenize_audio

            def _ses_parmak_izi(wav_t) -> str:
                try:
                    dizi = np.asarray(wav_t.detach().cpu().float().numpy(), dtype=np.float32).flatten()
                    imza = f"{dizi.size}|{float(np.mean(dizi)):.6f}|{float(np.std(dizi)):.6f}"
                    return hashlib.blake2b(imza.encode("utf-8"), digest_size=8).hexdigest()
                except Exception:
                    return "varsayilan"

            def _cached_tokenize_audio(wav_tensor, wav_ref, *args, **kwargs):
                ref_anahtar = str(self._active_ref_key) if self._active_ref_key is not None else None
                tam_anahtar = (ref_anahtar, _ses_parmak_izi(wav_tensor)) if ref_anahtar else None
                if tam_anahtar is not None and tam_anahtar in self._audio_token_cache:
                    g_tok, s_tok = self._audio_token_cache[tam_anahtar]
                    return g_tok.to(self.device).clone(), s_tok.to(self.device).clone()
                if hasattr(self.spark_model, "bicodec") and self.spark_model.bicodec is not None:
                    self.spark_model.bicodec.to(self.device)
                g_tok, s_tok = orig_tokenize_audio(wav_tensor, wav_ref, *args, **kwargs)
                if tam_anahtar is not None:
                    if len(self._audio_token_cache) >= 24:
                        ilk_anahtar = next(iter(self._audio_token_cache))
                        self._audio_token_cache.pop(ilk_anahtar, None)
                    self._audio_token_cache[tam_anahtar] = (g_tok.detach().cpu(), s_tok.detach().cpu())
                if self.dusuk_vram_modu and self.device == "cuda":
                    torch.cuda.empty_cache()
                return g_tok, s_tok

            self.spark_model.tokenize_audio = _cached_tokenize_audio

        # BiCodec MelSpectrogram 'window' ve 'fb' buffer'larının bozuk/boş bellekte kalmasını %100 önler
        try:
            import librosa
            for mod in self.spark_model.modules():
                if hasattr(mod, "spectrogram") and hasattr(mod, "mel_scale"):
                    win_len = int(getattr(mod, "win_length", None) or getattr(mod, "n_fft", 1024))
                    yeni_win = torch.hann_window(win_len, device=self.device, dtype=torch.float32)
                    if hasattr(mod.spectrogram, "window"):
                        mod.spectrogram.window = yeni_win
                    sr_m = int(getattr(mod, "sample_rate", 16000))
                    n_fft_m = int(getattr(mod, "n_fft", 1024))
                    n_mels_m = int(getattr(mod, "n_mels", 128))
                    f_min_m = float(getattr(mod, "f_min", 0.0))
                    f_max_m = float(getattr(mod, "f_max", None) or (sr_m // 2))
                    mel_scale_nesnesi = getattr(mod, "mel_scale", None)
                    htk_deger = getattr(mod, "mel_scale_type", None)
                    if htk_deger is None and mel_scale_nesnesi is not None:
                        htk_deger = getattr(mel_scale_nesnesi, "htk", "htk")
                    htk_mi = str(htk_deger).lower() in ("htk", "true")
                    norm_m = getattr(mod, "norm", None)
                    fb_prev = getattr(mod.mel_scale, "fb", None)
                    if fb_prev is None or not torch.isfinite(fb_prev).all() or float( fb_prev.abs().max().item() ) < 1e-5:
                        mel_np = librosa.filters.mel(
                            sr=sr_m, n_fft=n_fft_m, n_mels=n_mels_m, fmin=f_min_m, fmax=f_max_m, htk=htk_mi, norm=norm_m
                        )
                        mod.mel_scale.fb = torch.from_numpy(mel_np.T).to(device=self.device, dtype=torch.float32)
        except Exception:
            pass

    def referans_hazirla_ve_kilitle(
        self,
        ref_wav_yolu: Optional[str | Path] = None,
        ozel_ref_metin: Optional[str] = None,
        referans_ses_kullan: bool = True,
    ) -> Tuple[str, str]:
        if not ref_wav_yolu or "_varsayilan_sentetik_ref" in str(ref_wav_yolu):
            _hedef_ad = ANA_REF_KADIN if any(k in str(ref_wav_yolu or "").lower() for k in ("kadin", "kiz", "female")) else ANA_REF_ERKEK
            varsayilan_yol = (BASE_DIR / "assets" / "voices" / _hedef_ad) if (BASE_DIR / "assets" / "voices" / _hedef_ad).exists() else (BASE_DIR / _hedef_ad)
            temiz_ref_yol = referans_sesi_on_temizle(varsayilan_yol)
            return temiz_ref_yol, (REF_METIN_1 if _hedef_ad == ANA_REF_ERKEK else REF_METIN_1)

        temiz_ref_yol = referans_sesi_on_temizle(ref_wav_yolu)
        istenen_stem = re.sub(r"_[0-9a-f]{12}$", "", Path(str(ref_wav_yolu)).stem.lower())
        gercek_stem = re.sub(r"_[0-9a-f]{12}$", "", Path(str(temiz_ref_yol)).stem.lower())
        yedek_ses_kullanildi = (istenen_stem != gercek_stem)

        if yedek_ses_kullanildi:
            yerlesik_mi = yerlesik_ref_ses_mi(temiz_ref_yol)
            ref_metin = REF_METIN_2 if "_2" in gercek_stem else REF_METIN_1
        else:
            yerlesik_mi = yerlesik_ref_ses_mi(temiz_ref_yol)
            if not yerlesik_mi and ozel_ref_metin is not None:
                ozel_referans_metni_kaydet(str(ref_wav_yolu), ozel_ref_metin)
                ozel_referans_metni_kaydet(temiz_ref_yol, ozel_ref_metin)
            ref_metin = referans_metni_getir(str(ref_wav_yolu), ozel_metin=ozel_ref_metin)

        ref_metin = _referans_prompt_metni_hazirla(ref_metin, yerlesik_mi=yerlesik_mi)

        if not yerlesik_mi and ref_metin:
            if ref_metin.strip() in (REF_METIN_1.strip(), REF_METIN_2.strip()):
                self._log("   ℹ️ Özel seste fabrika metni algılandı; saf ses klonlama moduna geçildi.")
                ref_metin = ""
            else:
                try:
                    ham_sure_sn = 0.0
                    if Path(str(ref_wav_yolu)).exists():
                        ham_sf = sf.info(str(ref_wav_yolu))
                        ham_sure_sn = float(ham_sf.frames) / float(max(1, ham_sf.samplerate))
                    bilgi_sf = sf.info(str(temiz_ref_yol))
                    ref_sure_sn = float(bilgi_sf.frames) / float(max(1, bilgi_sf.samplerate))
                    ref_kelime_sayisi = len(ref_metin.split())
                    if ham_sure_sn > 12.2 and ref_sure_sn >= 11.0:
                        self._log(
                            f"   ℹ️ Özel referans ses ({ham_sure_sn:.1f} sn -> 12 sn) kısaltıldığı için metin hizası koruması adına saf akustik klonlama kullanılıyor."
                        )
                        ref_metin = ""
                    elif ref_sure_sn > 0.5:
                        kelime_sn_orani = ref_kelime_sayisi / ref_sure_sn
                        if kelime_sn_orani > 4.2 or kelime_sn_orani < 0.7:
                            self._log(
                                f"   ℹ️ Özel referans ses süresi ({ref_sure_sn:.1f} sn) ile referans metin ({ref_kelime_sayisi} kelime) uyumsuz; saf akustik klonlama kullanılıyor."
                            )
                            ref_metin = ""
                except Exception:
                    pass

        if self.motor_tipi == "XTTS_STUDIO":
            if self.xtts_model is None:
                self._xtts_motorunu_yukle()
            if self.xtts_model is not None and temiz_ref_yol not in self.latent_onbellek:
                try:
                    self.xtts_model.to(self.device)
                except Exception:
                    pass
                gpt_latent, spk_emb = self.xtts_model.get_conditioning_latents(
                    audio_path=[temiz_ref_yol],
                    gpt_cond_len=12,
                    gpt_cond_chunk_len=4,
                    max_ref_length=10,
                    sound_norm_refs=True,
                )
                if len(self.latent_onbellek) >= 16:
                    ilk = next(iter(self.latent_onbellek))
                    self.latent_onbellek.pop(ilk, None)
                self.latent_onbellek[temiz_ref_yol] = (
                    gpt_latent.detach().cpu(),
                    spk_emb.detach().cpu(),
                )
        return temiz_ref_yol, ref_metin

    def _direkt_tts_sentezle_np(
        self,
        akustik_metin: str,
        ref_wav_yolu: Optional[str | Path],
        hiz: float,
        tek_kelime_mi: bool,
        dsp_ayar: Optional[Dict[str, Any]],
        ilerleme_callback: Optional[Callable[[int, str], None]] = None,
        cancel_token: Optional[CancelToken] = None,
        sentez_dili: str = "ar",
    ) -> np.ndarray:
        if self.iptal_edildi_mi(cancel_token):
            return np.array([], dtype=np.float32)

        self._edge_tts_kontrol_et()
        import edge_tts

        if ilerleme_callback:
            ilerleme_callback(30, "⚡ Hızlı Direkt Neural TTS (Çevrimiçi) sentezleniyor...")

        ref_str = str(ref_wav_yolu or "ref_erkek_1")
        ref_stem = Path(ref_str).stem.lower()
        temiz_stem = re.sub(r"_[0-9a-f]{12}$", "", ref_stem)

        if temiz_stem in DIREKT_TTS_SES_HARITASI:
            secilen_ayar = DIREKT_TTS_SES_HARITASI[temiz_stem]
        else:
            for k_anahtar, k_deger in DIREKT_TTS_SES_HARITASI.items():
                if temiz_stem.startswith(k_anahtar):
                    secilen_ayar = k_deger
                    break
            else:
                # Özel sesler için önce kayıtlı kategori/cinsiyet haritasına bak, yoksa dosya adına bak
                kat_bilgi = (
                    _OZEL_REF_KATEGORI_HARITASI.get(ref_str)
                    or _OZEL_REF_KATEGORI_HARITASI.get(os.path.basename(ref_str).lower())
                    or _OZEL_REF_KATEGORI_HARITASI.get(ref_stem)
                    or _OZEL_REF_KATEGORI_HARITASI.get(temiz_stem)
                )
                if kat_bilgi:
                    kat = kat_bilgi.get("kategori", "")
                    cins = kat_bilgi.get("cinsiyet", "E")
                    if kat == "cocuk_K":
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_kiz_cocuk_1"]
                    elif kat == "cocuk_E":
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_erkek_cocuk_1"]
                    elif cins == "K" or kat == "yetiskin_K":
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_kadin_1"]
                    else:
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_erkek_1"]
                elif "cocuk" in temiz_stem or "çocuk" in temiz_stem:
                    if any(k in temiz_stem for k in ("kiz", "kız", "kadin", "kadın", "female", "irem")):
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_kiz_cocuk_1"]
                    else:
                        secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_erkek_cocuk_1"]
                elif any(k in temiz_stem for k in ("kiz", "kız", "kadin", "kadın", "female", "irem")):
                    secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_kadin_1"]
                else:
                    secilen_ayar = DIREKT_TTS_SES_HARITASI["ref_erkek_1"]

        _rol_anahtari = "ref_erkek_1"
        for _rk in DIREKT_TTS_SES_HARITASI.keys():
            if secilen_ayar is DIREKT_TTS_SES_HARITASI[_rk]:
                _rol_anahtari = _rk
                break
        _etkin_edge_dil = _metin_gercek_dilini_algila(akustik_metin, str(sentez_dili or "ar").strip().lower())
        secilen_ayar = edge_ses_sec(_etkin_edge_dil, _rol_anahtari)
        voice_name = secilen_ayar["voice"]
        pitch_str = secilen_ayar["pitch"]
        temel_rate_yuzde = int(re.sub(r"[^0-9\-+]", "", str(secilen_ayar.get("rate", "0"))) or 0)
        hiz_fark_yuzde = int(round((hiz - 1.0) * 100))
        toplam_rate_yuzde = max(-50, min(50, temel_rate_yuzde + hiz_fark_yuzde))
        rate_str = f"{toplam_rate_yuzde:+d}%"

        REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        is_uuid = uuid.uuid4().hex[:10]
        gecici_mp3 = REF_CACHE_DIR / f"_direkt_tts_{is_uuid}.mp3"
        gecici_wav = REF_CACHE_DIR / f"_direkt_tts_{is_uuid}.wav"

        temiz_direkt_metin = akustik_metin.replace("\u200f", "").replace("\u200e", "").strip()

        _ifade_duygu = str(getattr(self, "_aktif_ifade_duygusu", "") or "").lower()
        _ek_hz, _ek_rt, _vol_str = 0, 0, "+0%"
        if _ifade_duygu in ("excited", "angry"):
            _ek_hz, _ek_rt, _vol_str = +6, +8, "+12%"
        elif _ifade_duygu == "emphasis":
            _ek_hz, _ek_rt, _vol_str = +4, -6, "+15%"
        elif _ifade_duygu == "calm":
            _ek_hz, _ek_rt, _vol_str = -3, -8, "-4%"
        elif _ifade_duygu == "serious":
            _ek_hz, _ek_rt, _vol_str = -3, -5, "+4%"
        elif _ifade_duygu == "sad":
            _ek_hz, _ek_rt, _vol_str = -5, -12, "-6%"
        elif _ifade_duygu == "whisper":
            _ek_hz, _ek_rt, _vol_str = -2, -10, "-18%"
        if _ek_hz != 0:
            _baz_hz = int(re.sub(r"[^0-9\-+]", "", str(pitch_str)) or 0)
            pitch_str = f"{max(-20, min(25, _baz_hz + _ek_hz)):+d}Hz"
        if _ek_rt != 0:
            rate_str = f"{max(-50, min(50, toplam_rate_yuzde + _ek_rt)):+d}%"

        async def _indir():
            comm = edge_tts.Communicate(
                text=temiz_direkt_metin,
                voice=voice_name,
                rate=rate_str,
                pitch=pitch_str,
                volume=_vol_str,
            )
            await comm.save(str(gecici_mp3))

        timeout_sn = max(30.0, min(120.0, len(temiz_direkt_metin) / 25.0))
        son_hata = None
        for deneme in range(2):
            if self.iptal_edildi_mi(cancel_token):
                return np.array([], dtype=np.float32)
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(asyncio.wait_for(_indir(), timeout=timeout_sn))
                if gecici_mp3.exists() and gecici_mp3.stat().st_size > 200:
                    son_hata = None
                    break
            except Exception as e:
                son_hata = e
                time.sleep(0.4)
            finally:
                loop.close()

        if son_hata is not None:
            for p in (gecici_mp3, gecici_wav):
                try:
                    if p.exists():
                        p.unlink()
                except OSError:
                    pass
            if self.iptal_edildi_mi(cancel_token):
                return np.array([], dtype=np.float32)
            raise RuntimeError(
                "Hızlı Direkt TTS çevrimiçi servisine ulaşılamadı. Lütfen internet bağlantınızı kontrol edin "
                "veya çevrimdışı çalışan '⭐ Spark-TTS' motorunu seçin."
            ) from son_hata

        if self.iptal_edildi_mi(cancel_token):
            for p in (gecici_mp3, gecici_wav):
                try:
                    if p.exists():
                        p.unlink()
                except OSError:
                    pass
            return np.array([], dtype=np.float32)

        if ilerleme_callback:
            ilerleme_callback(75, "🎚️ 24kHz 5-Katmanlı Stüdyo DSP uygulanıyor...")

        try:
            veri = _ses_dosyasini_guvenli_oku_np(str(gecici_mp3), hedef_sr=24000)
        finally:
            for p in (gecici_mp3, gecici_wav):
                try:
                    if p.exists():
                        p.unlink()
                except OSError:
                    pass

        _vokal_cocuk_rol = str(secilen_ayar.get("vokal_cocuk", ""))
        return studyo_dsp_mastering(
            veri,
            sample_rate=24000,
            tek_kelime_mi=tek_kelime_mi,
            dsp_ayar=dsp_ayar,
            netlik_koruma_modu=True,
        )

    def _spark_tek_deneme_calistir(
        self,
        akustik_metin: str,
        temiz_ref_yol: str,
        ref_metin: Optional[str],
        min_tok: int,
        max_tok: int,
        baz_temp: float,
        secilen_top_k: int,
        secilen_top_p: float,
        kelime_sayisi: int,
        ozel_ses_mi: bool,
        ilerleme_callback: Optional[Callable[[int, str], None]],
        cancel_token: Optional[CancelToken],
        repetition_penalty_degeri: Optional[float] = None,
    ) -> Tuple[np.ndarray, int, bool]:
        if hasattr(self.spark_model, "bicodec") and self.spark_model.bicodec is not None:
            self.spark_model.bicodec.to(self.device)

        if ref_metin and str(ref_metin).strip():
            try:
                inputs = self.processor(
                    text=akustik_metin,
                    prompt_speech_path=temiz_ref_yol,
                    prompt_text=ref_metin,
                    return_tensors="pt",
                ).to(self.device)
            except TypeError:
                inputs = self.processor(
                    text=akustik_metin,
                    prompt_speech_path=temiz_ref_yol,
                    return_tensors="pt",
                ).to(self.device)
        else:
            inputs = self.processor(
                text=akustik_metin,
                prompt_speech_path=temiz_ref_yol,
                return_tensors="pt",
            ).to(self.device)

        global_tokens_prompt = inputs.pop("global_token_ids_prompt", None)
        input_ids_len = int(inputs["input_ids"].shape[-1])

        kriter_nesnesi = _StudyoDurdurmaVeIlerlemeKriteri(
            motor=self,
            baslangic_len=input_ids_len,
            hedef_tok=min(max_tok, max(60, kelime_sayisi * 32)),
            ilerleme_cb=ilerleme_callback,
            cancel_token=cancel_token,
            tekrar_kontrolu_aktif=True,
        )
        durdurma_kriteri = StoppingCriteriaList([kriter_nesnesi])

        gen_kwargs = dict(
            **inputs,
            min_new_tokens=min_tok,
            max_new_tokens=max_tok,
            eos_token_id=self.eos_token_ids,
            pad_token_id=self.pad_token_id,
            do_sample=True,
            temperature=baz_temp,
            top_k=secilen_top_k,
            top_p=secilen_top_p,
            stopping_criteria=durdurma_kriteri,
        )
        if repetition_penalty_degeri is not None and repetition_penalty_degeri > 1.0:
            gen_kwargs["repetition_penalty"] = float(repetition_penalty_degeri)

        try:
            output_ids = self.spark_model.generate(**gen_kwargs, use_cache=True)
        except torch.cuda.OutOfMemoryError:
            if self.device == "cuda":
                torch.cuda.empty_cache()
            retry_max = max(16, min(int(max_tok) - 1, int(max_tok * 0.70)))
            retry_min = max(1, min(int(min_tok), retry_max - 1))
            gen_kwargs["max_new_tokens"] = retry_max
            gen_kwargs["min_new_tokens"] = retry_min
            output_ids = self.spark_model.generate(**gen_kwargs, use_cache=True)

        if self.iptal_edildi_mi(cancel_token):
            del inputs, output_ids
            return np.array([], dtype=np.float32), 24000, False

        if ilerleme_callback:
            ilerleme_callback(93, "🔊 BiCodec 24kHz ses dalgası çözülüyor...")

        # Model EOS yerine sonda sessizlik tokenı tekrarladıysa üretilen uzunluğa orantılı olarak kuyruğu kırp
        if kriter_nesnesi.tekrar_tespit_edildi:
            uretilen_adet = int(output_ids.shape[-1]) - input_ids_len
            if uretilen_adet > 28:
                kirpilacak = min(12, max(1, uretilen_adet // 3))
                output_ids = output_ids[:, :-kirpilacak]

        if hasattr(self.spark_model, "bicodec") and self.spark_model.bicodec is not None:
            self.spark_model.bicodec.to(self.device)

        decoded = self.processor.decode(
            generated_ids=output_ids,
            global_token_ids_prompt=global_tokens_prompt,
            input_ids_len=input_ids_len,
        )

        aday_wav = decoded.get("audio")
        ham_np = np.array([], dtype=np.float32)
        sr = 24000
        if aday_wav is not None:
            if isinstance(aday_wav, torch.Tensor):
                aday_wav = aday_wav.detach().cpu().numpy()
            ham_np = np.asarray(aday_wav, dtype=np.float32).flatten()
            sr = int(decoded.get("sampling_rate", 24000))

        del inputs, output_ids, decoded

        # Sesin gerçekten boş veya aşırı kısa olup olmadığını kontrol et
        bozuk_mu = _ses_cizirti_veya_bozuk_mu(ham_np, sample_rate=sr, kelime_sayisi=kelime_sayisi)

        return ham_np, sr, bozuk_mu

    def _tek_parca_sentezle_np(
        self,
        akustik_metin: str,
        temiz_ref_yol: str,
        ref_metin: str,
        hiz: float,
        temperature: float,
        tek_kelime_mi: bool,
        min_tokens_override: Optional[int],
        max_tokens_override: Optional[int],
        dsp_ayar: Optional[Dict[str, Any]],
        referans_ses_kullan: bool = True,
        ilerleme_callback: Optional[Callable[[int, str], None]] = None,
        cancel_token: Optional[CancelToken] = None,
        top_p_override: Optional[float] = None,
        top_k_override: Optional[int] = None,
        sentez_dili: str = "ar",
    ) -> np.ndarray:
        if self.iptal_edildi_mi(cancel_token):
            return np.array([], dtype=np.float32)

        if self.motor_tipi == "FAST_DIRECT_TTS" or (self.motor_tipi == "SPARK_ARABIC" and not referans_ses_kullan):
            return self._direkt_tts_sentezle_np(
                akustik_metin=akustik_metin,
                ref_wav_yolu=temiz_ref_yol,
                hiz=hiz,
                tek_kelime_mi=tek_kelime_mi,
                dsp_ayar=dsp_ayar,
                ilerleme_callback=ilerleme_callback,
                cancel_token=cancel_token,
                sentez_dili=sentez_dili,
            )

        if self.motor_tipi == "XTTS_STUDIO":
            yuklendi = self._xtts_motorunu_yukle()
            if not yuklendi:
                raise RuntimeError(self.son_hata_mesaji or "Coqui XTTS v2 modeli yüklenemedi.")
            if temiz_ref_yol not in self.latent_onbellek:
                _yeni_yol, _ = self.referans_hazirla_ve_kilitle(
                    temiz_ref_yol, ozel_ref_metin=ref_metin, referans_ses_kullan=True
                )
                if _yeni_yol != temiz_ref_yol and _yeni_yol in self.latent_onbellek:
                    self.latent_onbellek[temiz_ref_yol] = self.latent_onbellek[_yeni_yol]

        if self.motor_tipi == "OMNIVOICE_DESIGN":
            self.bosalt(sadece_pasif_modelleri=True)
            self.omnivoice_sidecar.device = self.device
            if ilerleme_callback:
                ilerleme_callback(32, "🎨 OmniVoice 0.6B ses tasarımı / klonlama sentezleniyor...")
            _ov_rol = rol_anahtari_cozumle(temiz_ref_yol)
            _ov_yerlesik_mi = yerlesik_ref_ses_mi(temiz_ref_yol)
            _dil_k = str(sentez_dili or "ar").strip().lower()
            _gecici_capa = getattr(self, "_aktif_omnivoice_gecici_ref", None)
            _oturum_capa_aktif = bool(getattr(self, "_aktif_oturum_capasi_kullan", False) or getattr(self, "_aktif_tohum_kilitli_mi", False))
            _baz_ov_inst = self._aktif_omnivoice_instruct or omnivoice_instruct_olustur(rol_kodu=_ov_rol, dil_kodu=sentez_dili)
            if str(getattr(self, "_aktif_ifade_duygusu", "")).lower() == "whisper" and _baz_ov_inst and "whisper" not in _baz_ov_inst:
                _baz_ov_inst = f"{_baz_ov_inst}, whisper"
            _aday_ov_seed = int(self.son_kullanilan_tohum) if (getattr(self, "_aktif_tohum_kilitli_mi", False) and int(getattr(self, "son_kullanilan_tohum", 0) or 0) > 0) else omnivoice_rol_varsayilan_tohumu(_ov_rol, _baz_ov_inst)
            _capa_anahtari = f"{_dil_k}|{_baz_ov_inst}|{_aday_ov_seed}"
            if _gecici_capa is None and _oturum_capa_aktif and (not referans_ses_kullan):
                _kayitli_c = getattr(self, "_omnivoice_tasarim_capalari", {}).get(_capa_anahtari)
                if isinstance(_kayitli_c, tuple) and len(_kayitli_c) == 2 and os.path.exists(str(_kayitli_c[0])):
                    _gecici_capa = _kayitli_c

            if isinstance(_gecici_capa, tuple) and len(_gecici_capa) == 2 and os.path.exists(str(_gecici_capa[0])):
                _ov_ref_ses, _ov_ref_mtn, _ov_inst = str(_gecici_capa[0]), str(_gecici_capa[1]), None
            elif referans_ses_kullan and (not _ov_yerlesik_mi) and temiz_ref_yol and os.path.exists(temiz_ref_yol):
                _ov_ref_ses = temiz_ref_yol
                _ov_ref_mtn = ref_metin if ref_metin else None
                _ov_inst = None
            else:
                _ov_ref_ses, _ov_ref_mtn = None, None
                _ov_inst = self._aktif_omnivoice_instruct or omnivoice_instruct_olustur(rol_kodu=_ov_rol, dil_kodu=sentez_dili)
                if str(getattr(self, "_aktif_ifade_duygusu", "")).lower() == "whisper" and _ov_inst and "whisper" not in _ov_inst:
                    _ov_inst = f"{_ov_inst}, whisper"

            _dil_k = str(sentez_dili or "ar").strip().lower()
            _ov_dil_kalib = {"tr": 0.85, "fa": 0.86, "es": 0.88, "ar": 0.92, "de": 0.92, "fr": 0.92, "en": 0.93}.get(_dil_k, 0.88)
            _etkin_ov_speed = round(max(0.48, min(1.35, float(hiz) * _ov_dil_kalib)), 3)

            # VoiceStudio resmi standardı: normal konuşmada class_temperature=0.0 (en berrak mahreç); yalnızca [laughter]/[sigh] varsa 0.18!
            _tepkili_mi = bool(re.search(r"\[(?:laughter|sigh|confirmation-en|question-en|question-ah|question-oh|question-ei|question-yi|surprise-ah|surprise-oh|surprise-wa|surprise-yo|dissatisfaction-hnn)\]", str(akustik_metin or ""), flags=re.IGNORECASE))
            _ov_cls_temp = 0.18 if _tepkili_mi else 0.0

            _kilitli_mi = bool(getattr(self, "_aktif_tohum_kilitli_mi", False))
            if _kilitli_mi and int(getattr(self, "son_kullanilan_tohum", 0) or 0) > 0:
                _etkin_ov_seed = int(self.son_kullanilan_tohum)
            elif _ov_inst:
                _etkin_ov_seed = omnivoice_rol_varsayilan_tohumu(_ov_rol, _ov_inst)
                self.son_kullanilan_tohum = _etkin_ov_seed
            else:
                _etkin_ov_seed = int(getattr(self, "son_kullanilan_tohum", 0) or 42)

            _ov_wav_yol, _ov_sr, _ov_hata = self.omnivoice_sidecar.sentezle_float_wav(
                metin=akustik_metin,
                dil_kodu=_dil_k,
                instruct=_ov_inst,
                ref_audio=_ov_ref_ses,
                ref_text=_ov_ref_mtn,
                speed=_etkin_ov_speed,
                num_step=int(getattr(self, "_aktif_omnivoice_steps", 32) or 32),
                guidance_scale=2.0,
                class_temperature=_ov_cls_temp,
                position_temperature=5.0,
                seed=_etkin_ov_seed,
                seed_locked=True,
                postprocess_output=True,
                iptal_kontrol_fn=lambda: self.iptal_edildi_mi(cancel_token),
            )
            if not _ov_wav_yol:
                raise RuntimeError(_ov_hata or "OmniVoice 0.6B ses üretemedi.")
            try:
                _ov_np, _gercek_sr = sf.read(_ov_wav_yol, dtype="float32")
            finally:
                try:
                    if os.path.exists(_ov_wav_yol):
                        os.remove(_ov_wav_yol)
                except OSError:
                    pass
            _ov_np = np.asarray(_ov_np, dtype=np.float32).flatten()
            if _gercek_sr != 24000 and _ov_np.size > 0:
                _ov_np = _yuksek_kalite_resample(_ov_np, int(_gercek_sr), 24000)
            if (
                _oturum_capa_aktif
                and (not referans_ses_kullan)
                and _ov_ref_ses is None
                and 28800 <= _ov_np.size <= 24000 * 11
                and not _tepkili_mi
            ):
                try:
                    REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    _kalici_c_yol = REF_CACHE_DIR / f"_ov_role_anchor_{hashlib.sha1(_capa_anahtari.encode('utf-8')).hexdigest()[:10]}.wav"
                    sf.write(str(_kalici_c_yol), np.clip(_ov_np, -0.95, 0.95), 24000, subtype="PCM_16")
                    self._omnivoice_tasarim_capalari[_capa_anahtari] = (str(_kalici_c_yol), str(akustik_metin).strip())
                except Exception:
                    pass

            _ov_dsp = dict(dsp_ayar or {})
            if not bool(_ov_dsp.get("lufs_dengele", True)):
                _tp_raw = float(np.max(np.abs(_ov_np))) if _ov_np.size else 0.0
                return (_ov_np * (0.98 / _tp_raw)).astype(np.float32) if _tp_raw > 0.98 else _ov_np

            _ov_dsp["ic_bosluk_sikistir"] = False
            return studyo_dsp_mastering(_ov_np, sample_rate=24000, tek_kelime_mi=tek_kelime_mi, dsp_ayar=_ov_dsp, netlik_koruma_modu=True)

        if self.motor_tipi == "KOKORO_82M":
            pipe = self._kokoro_pipeline_getir(sentez_dili)
            if pipe is None:
                raise RuntimeError(self.son_hata_mesaji or "Kokoro-82M kurulu değil. 'Modeller & Kurulum' ekranından indirin.")
            if ilerleme_callback:
                ilerleme_callback(35, "⚡ Kokoro-82M sentezleniyor...")
            _rol = rol_anahtari_cozumle(temiz_ref_yol)
            _k_female = ("kadin" in _rol) or ("kiz" in _rol)
            _k_cocuk = "cocuk" in _rol
            _k_lang = str(sentez_dili or "en").lower()
            if _k_lang == "es":
                _k_voice = "ef_dora" if _k_female else "em_alex"
            elif _k_lang == "fr":
                _k_voice = "ff_siwis" if _k_female else "em_alex"
            elif _k_cocuk:
                _k_voice = ("af_sky" if "_2" not in _rol else "af_bella") if _k_female else ("am_puck" if "_2" not in _rol else "am_fenrir")
            else:
                _k_voice = ("af_bella" if "_2" in _rol else "af_heart") if _k_female else ("am_adam" if "_2" in _rol else "am_michael")
            _k_spd = max(0.55, min(1.35, float(hiz)))
            try:
                _parcalar = [np.asarray(aud, dtype=np.float32).flatten() for _, _, aud in pipe(akustik_metin, voice=_k_voice, speed=_k_spd)]
            except Exception:
                if _k_lang == "fr" and _k_voice != "ff_siwis":
                    _parcalar = [np.asarray(aud, dtype=np.float32).flatten() for _, _, aud in pipe(akustik_metin, voice="ff_siwis", speed=_k_spd)]
                else:
                    raise
            if not _parcalar:
                return np.array([], dtype=np.float32)
            _k_np = _parcalari_yumusak_birlestir_24k(_parcalar, gecis_ms=20.0, sr=24000)
            return studyo_dsp_mastering(_k_np, sample_rate=24000, tek_kelime_mi=tek_kelime_mi, dsp_ayar=dsp_ayar, netlik_koruma_modu=True)

        if self.motor_tipi == "MMS_TTS_FA":
            if not self._mms_fa_motorunu_yukle():
                raise RuntimeError(self.son_hata_mesaji or "Meta MMS-TTS Farsça kurulu değil. 'Modeller & Kurulum' ekranından indirin.")
            if ilerleme_callback:
                ilerleme_callback(35, "🇮🇷 Meta MMS-TTS Farsça (Çevrimdışı) sentezleniyor...")
            _fa_inputs = self.mms_fa_tokenizer(akustik_metin, return_tensors="pt")
            if _fa_inputs["input_ids"].numel() == 0:
                raise RuntimeError("Farsça metin geçerli fonetik karakter içermiyor.")
            _fa_inputs = {k: v.to(self.device) for k, v in _fa_inputs.items()}
            with torch.inference_mode():
                _fa_wav = self.mms_fa_model(**_fa_inputs).waveform
            _fa_np = _fa_wav.squeeze().detach().cpu().numpy().astype(np.float32)
            _fa_sr = int(getattr(self.mms_fa_model.config, "sampling_rate", 16000))
            if _fa_sr != 24000:
                _fa_np = _yuksek_kalite_resample(_fa_np, _fa_sr, 24000)
            return studyo_dsp_mastering(_fa_np, sample_rate=24000, tek_kelime_mi=tek_kelime_mi, dsp_ayar=dsp_ayar, netlik_koruma_modu=True)

        if self.motor_tipi == "CHATTERBOX_MULTI":
            if not self._chatterbox_motorunu_yukle():
                raise RuntimeError(self.son_hata_mesaji or "Chatterbox Multilingual kurulu değil. 'Modeller & Kurulum' ekranından indirin.")
            if ilerleme_callback:
                ilerleme_callback(35, "🎭 Chatterbox Multilingual sentezleniyor...")
            _cb_lang = _metin_gercek_dilini_algila(akustik_metin, str(sentez_dili or "en").strip().lower())
            _cb_rol = rol_anahtari_cozumle(temiz_ref_yol)
            _cb_yerlesik_mi = yerlesik_ref_ses_mi(temiz_ref_yol)

            if not referans_ses_kullan:
                _cb_prompt = None
            elif not _cb_yerlesik_mi:
                _cb_prompt = temiz_ref_yol if (temiz_ref_yol and os.path.exists(temiz_ref_yol)) else None
            elif _cb_lang == "ar":
                if _cb_rol in COCUK_VOKAL_PROFIL_HARITASI:
                    _baz_ar = "ref_kadin_1.wav" if "kiz" in _cb_rol else "ref_kadin_2.wav"
                    _p_ar = (BASE_DIR / "assets" / "voices" / _baz_ar) if (BASE_DIR / "assets" / "voices" / _baz_ar).exists() else (BASE_DIR / _baz_ar)
                    _cb_prompt = referans_sesi_on_temizle(_p_ar) if _p_ar.exists() else temiz_ref_yol
                else:
                    _cb_prompt = temiz_ref_yol if (temiz_ref_yol and os.path.exists(temiz_ref_yol)) else None
            else:
                _cb_prompt = _yerel_dil_kuru_referans_hazirla(_cb_lang, _cb_rol)

            _cb_duygu = str(getattr(self, "_aktif_ifade_duygusu", "") or "").lower()
            _cb_cfg_w = 0.50
            if _cb_duygu in ("excited", "angry"):
                _cb_exag, _cb_cfg_w = 0.84, 0.32
            elif _cb_duygu == "emphasis":
                _cb_exag, _cb_cfg_w = 0.74, 0.36
            elif _cb_duygu == "sad":
                _cb_exag, _cb_cfg_w = 0.68, 0.38
            elif _cb_duygu == "calm":
                _cb_exag, _cb_cfg_w = 0.24, 0.60
            elif _cb_duygu == "serious":
                _cb_exag, _cb_cfg_w = 0.26, 0.62
            else:
                _cb_exag = min(0.68, max(0.30, float(temperature) * 0.85))
            import inspect as _insp
            _cb_params = set(_insp.signature(self.chatterbox_model.generate).parameters.keys())
            _cb_kw: Dict[str, Any] = {"language_id": _cb_lang, "audio_prompt_path": _cb_prompt}
            if "exaggeration" in _cb_params:
                _cb_kw["exaggeration"] = _cb_exag
            if "cfg_weight" in _cb_params:
                _cb_kw["cfg_weight"] = _cb_cfg_w
            if _cb_duygu and "exaggeration" not in _cb_params:
                self._log("⚠️ Yüklü Chatterbox sürümü 'exaggeration' parametresini desteklemiyor; varsayılan ton kullanıldı.")
            _cb_wav = self.chatterbox_model.generate(akustik_metin, **{k: v for k, v in _cb_kw.items() if k in _cb_params})
            _cb_np = _cb_wav.squeeze().detach().cpu().numpy().astype(np.float32)
            _cb_sr = int(getattr(self.chatterbox_model, "sr", 24000))
            if _cb_sr != 24000:
                _cb_np = _yuksek_kalite_resample(_cb_np, _cb_sr, 24000)
            return studyo_dsp_mastering(_cb_np, sample_rate=24000, tek_kelime_mi=tek_kelime_mi, dsp_ayar=dsp_ayar, netlik_koruma_modu=True)

        if self.motor_tipi == "SPARK_ARABIC":
            if self.spark_model is None:
                if ilerleme_callback:
                    ilerleme_callback(8, "📥 Spark-TTS 24kHz modeli belleğe yükleniyor...")
                if not self._spark_motorunu_yukle():
                    raise RuntimeError(self.son_hata_mesaji or "Spark-TTS modeli belleğe yüklenemedi.")
            else:
                try:
                    self.spark_model.to(self.device)
                except Exception:
                    pass

        yerlesik_mi = yerlesik_ref_ses_mi(temiz_ref_yol)
        ozel_ses_mi = not yerlesik_mi

        kelime_sayisi = max(1, len(akustik_metin.split()))
        sedde_sayisi = akustik_metin.count("\u0651") + akustik_metin.count("آ")
        arapca_harf_sayisi = max(2, len(arapca_harekeleri_soy(akustik_metin).replace(" ", "")) + sedde_sayisi)
        if tek_kelime_mi or kelime_sayisi == 1:
            if arapca_harf_sayisi <= 4:
                min_tok, max_tok = 6, 85
            else:
                min_tok = max(8, min(35, int(min_tokens_override))) if min_tokens_override is not None else 12
                max_tok = max(60, int(max_tokens_override)) if max_tokens_override is not None else 160
        else:
            baz_min_tok = max(12, min(90, int(min_tokens_override))) if min_tokens_override is not None else 20
            harf_tabanli_ust_min = max(14, int(arapca_harf_sayisi * 3.0))
            etkin_baz_min = min(baz_min_tok, harf_tabanli_ust_min)
            kelime_tabanli_min = min(kelime_sayisi * 10, harf_tabanli_ust_min)
            min_tok = min(175, max(etkin_baz_min, kelime_tabanli_min))
            # max_tok ise son kelimenin yarıda kesilmemesi için geniş tutulur (en az 300 token = 6 sn)
            makul_max = min(
                self.max_token_ust_sinir,
                max(300, kelime_sayisi * self.kelime_token_carpani, arapca_harf_sayisi * 15),
            )
            if ozel_ses_mi:
                max_tok = makul_max
            else:
                max_tok = max(makul_max, int(max_tokens_override)) if max_tokens_override is not None else makul_max
        max_tok = max(16, int(max_tok))
        min_tok = max(1, min(int(min_tok), max(12, max_tok - 30), max_tok - 1))

        _ref_stem = re.sub(r"_[0-9a-f]{12}$", "", Path(temiz_ref_yol).stem.lower())
        _kat_bilgi = (
            _OZEL_REF_KATEGORI_HARITASI.get(_ref_stem)
            or _OZEL_REF_KATEGORI_HARITASI.get(Path(temiz_ref_yol).stem.lower())
        )
        kadin_sesi_mi = (
            any(k in _ref_stem for k in ("kadin", "kiz", "female"))
            or (isinstance(_kat_bilgi, dict) and _kat_bilgi.get("cinsiyet") == "K")
        )
        ust_top_k = 36 if kadin_sesi_mi else 42
        ust_top_p = 0.88 if kadin_sesi_mi else 0.92
        secilen_top_k = min(ust_top_k, max(18, int(top_k_override))) if top_k_override is not None else (28 if kadin_sesi_mi else 30)
        secilen_top_p = min(ust_top_p, max(0.78, float(top_p_override))) if top_p_override is not None else 0.85

        ham_np = np.array([], dtype=np.float32)
        sr = 24000

        with torch.inference_mode():
            if self.motor_tipi == "SPARK_ARABIC" and self.spark_model is not None:
                self._active_ref_key = str(temiz_ref_yol)
                ust_temp = 0.58 if kadin_sesi_mi else 0.62
                baz_temp = max(0.48, min(ust_temp, float(temperature) if temperature >= 0.45 else 0.55))

                if ilerleme_callback:
                    ilerleme_callback(14, "🎛️ Referans ses kimliği ve tonlama aktarılıyor...")

                # 1. DENEME: repetition_penalty=None (Referans sesin doğal başlangıç/onset tokenlarını cezalandırmaz!)
                ham_np, sr, bozuk_mu = self._spark_tek_deneme_calistir(
                    akustik_metin=akustik_metin,
                    temiz_ref_yol=temiz_ref_yol,
                    ref_metin=ref_metin if ref_metin else None,
                    min_tok=min_tok,
                    max_tok=max_tok,
                    baz_temp=baz_temp,
                    secilen_top_k=secilen_top_k,
                    secilen_top_p=secilen_top_p,
                    kelime_sayisi=kelime_sayisi,
                    ozel_ses_mi=ozel_ses_mi,
                    ilerleme_callback=ilerleme_callback,
                    cancel_token=cancel_token,
                    repetition_penalty_degeri=None,
                )

                # 2. DENEME (TÜM SESLER İÇİN): Eğer 1. deneme kısa kaldıysa, boşsa veya 'tık/cızzz' cızırtısı varsa
                if bozuk_mu and not self.iptal_edildi_mi(cancel_token):
                    self._log("   🔄 1. denemede erken durma / gürültü algılandı; 2. deneme (kararlı örnekleme) çalıştırılıyor...")
                    if ilerleme_callback:
                        ilerleme_callback(20, "🔄 Akustik kalite koruması: 2. deneme yapılıyor...")

                    ham_np_2, sr_2, bozuk_mu_2 = self._spark_tek_deneme_calistir(
                        akustik_metin=akustik_metin,
                        temiz_ref_yol=temiz_ref_yol,
                        ref_metin=ref_metin if (ref_metin and not ozel_ses_mi) else None,
                        min_tok=min(max_tok - 15, int(min_tok * 1.15)),
                        max_tok=max_tok,
                        baz_temp=0.52,
                        secilen_top_k=min(40, secilen_top_k),
                        secilen_top_p=min(0.90, secilen_top_p),
                        kelime_sayisi=kelime_sayisi,
                        ozel_ses_mi=ozel_ses_mi,
                        ilerleme_callback=ilerleme_callback,
                        cancel_token=cancel_token,
                        repetition_penalty_degeri=1.06,
                    )
                    if ham_np_2.size > 0 and not bozuk_mu_2:
                        ham_np, sr, bozuk_mu = ham_np_2, sr_2, False

                # 3. DENEME (SON GÜVENCE): Hâlâ kısa veya bozuksa Saf Akustik Klonlama (ref_metin=None) ile üret
                if bozuk_mu and not self.iptal_edildi_mi(cancel_token):
                    self._log("   🛡️ 3. deneme: Saf Akustik Kimlik Klonlama modunda yeniden üretiliyor...")
                    if ilerleme_callback:
                        ilerleme_callback(25, "🛡️ Saf Akustik Klonlama güvencesi uygulanıyor...")

                    ham_np_3, sr_3, bozuk_mu_3 = self._spark_tek_deneme_calistir(
                        akustik_metin=akustik_metin,
                        temiz_ref_yol=temiz_ref_yol,
                        ref_metin=None,
                        min_tok=min_tok,
                        max_tok=max_tok,
                        baz_temp=0.54,
                        secilen_top_k=32,
                        secilen_top_p=0.86,
                        kelime_sayisi=kelime_sayisi,
                        ozel_ses_mi=True,
                        ilerleme_callback=ilerleme_callback,
                        cancel_token=cancel_token,
                        repetition_penalty_degeri=1.05,
                    )
                    if ham_np_3.size > 0 and not bozuk_mu_3:
                        ham_np, sr, bozuk_mu = ham_np_3, sr_3, False

                if bozuk_mu and not self.iptal_edildi_mi(cancel_token):
                    self.son_hata_mesaji = "Cızırtı/gürültü reddi (3 denemede temiz konuşma üretilemedi)"
                    self._log(f"   ❌ {self.son_hata_mesaji}: {akustik_metin[:45]}")
                    return np.array([], dtype=np.float32)

            elif self.xtts_model is not None:
                if ilerleme_callback:
                    ilerleme_callback(35, "🗣️ Coqui XTTS v2 ses dalgası sentezleniyor...")
                self._xtts_gpt_inference_yamasi_uygula()
                try:
                    self.xtts_model.to(self.device)
                except Exception:
                    pass
                _x_rol = rol_anahtari_cozumle(temiz_ref_yol)
                _x_spk_mgr = getattr(self.xtts_model, "speaker_manager", None)
                _x_yerlesik = getattr(_x_spk_mgr, "speakers", None) if _x_spk_mgr is not None else None
                _yerlesik_harita = {
                    "ref_erkek_1": "Craig Gutsy",
                    "ref_erkek_2": "Damien Black",
                    "ref_kadin_1": "Claribel Dervla",
                    "ref_kadin_2": "Daisy Studious",
                    "ref_erkek_cocuk_1": "Sofia Hellen",
                    "ref_erkek_cocuk_2": "Daisy Studious",
                    "ref_kiz_cocuk_1": "Tammie Ema",
                    "ref_kiz_cocuk_2": "Claribel Dervla",
                }
                _sec_spk = _yerlesik_harita.get(_x_rol, "Craig Gutsy")
                _x_hedef_dil_erken = _metin_gercek_dilini_algila(akustik_metin, str(sentez_dili or "ar").lower())
                _sentetik_veya_capraz_yerlesik = yerlesik_mi and ((_x_rol in COCUK_VOKAL_PROFIL_HARITASI) or (_x_hedef_dil_erken != 'ar'))
                _yerlesik_spk_kullanildi = False
                if ((not referans_ses_kullan) or _sentetik_veya_capraz_yerlesik) and isinstance(_x_yerlesik, dict):
                    if _sec_spk not in _x_yerlesik:
                        _yedek_spk = "Claribel Dervla" if ("kadin" in _x_rol or "cocuk" in _x_rol) else "Craig Gutsy"
                        _sec_spk = _yedek_spk if _yedek_spk in _x_yerlesik else next(iter(_x_yerlesik.keys()))
                    _entry = _x_yerlesik[_sec_spk]
                    if isinstance(_entry, dict):
                        gpt_latent = _entry["gpt_cond_latent"].to(self.device)
                        spk_emb = _entry["speaker_embedding"].to(self.device)
                    else:
                        gpt_latent, spk_emb = _entry[0].to(self.device), _entry[1].to(self.device)
                    _yerlesik_spk_kullanildi = True
                else:
                    gpt_latent_cpu, spk_emb_cpu = self.latent_onbellek[temiz_ref_yol]
                    gpt_latent = gpt_latent_cpu.to(self.device)
                    spk_emb = spk_emb_cpu.to(self.device)

                _x_dil = _metin_gercek_dilini_algila(akustik_metin, str(sentez_dili or "ar").lower())
                _x_ar_mi = (_x_dil == "ar")
                _x_temp = max(0.35, min(0.82, float(temperature) if _x_ar_mi else max(0.65, float(temperature) + 0.10)))
                _x_topk = max(20, min(80, int(top_k_override) if top_k_override is not None else (50 if not _x_ar_mi else secilen_top_k)))
                _x_topp = max(0.75, min(0.95, float(top_p_override) if top_p_override is not None else (0.85 if not _x_ar_mi else secilen_top_p)))
                _x_lang_code = sentez_dili_bilgisi(_x_dil).get("xtts")
                if not _x_lang_code:
                    raise RuntimeError(f"Coqui XTTS v2 '{_x_dil.upper()}' dilini desteklemiyor. Lütfen OmniVoice, MMS-TTS veya Direkt TTS seçin.")
                out = self.xtts_model.inference(
                    text=akustik_metin,
                    language=str(_x_lang_code),
                    gpt_cond_latent=gpt_latent,
                    speaker_embedding=spk_emb,
                    temperature=_x_temp,
                    speed=float(hiz),
                    repetition_penalty=2.35 if _x_ar_mi else 2.15,
                    length_penalty=1.0,
                    top_k=_x_topk,
                    top_p=_x_topp,
                    enable_text_splitting=(len(akustik_metin) > 220),
                )
                ham_np = np.asarray(out["wav"], dtype=np.float32).flatten()
                sr = int(out.get("sample_rate", 24000)) if isinstance(out, dict) else 24000
                if sr != 24000 and ham_np.size > 0:
                    ham_np = _yuksek_kalite_resample(ham_np, sr, 24000)
                    sr = 24000
                if not _yerlesik_spk_kullanildi:
                    ham_np = _studyo_kutu_boguklugu_ve_tiz_eq(
                        ham_np, sample_rate=24000, mud_fc=300.0, mud_gain_db=-1.0, shelf_fc=3800.0, shelf_gain_db=0.8
                    )

            if self.dusuk_vram_modu and self.device == "cuda":
                torch.cuda.empty_cache()

        if self.iptal_edildi_mi(cancel_token) or ham_np.size < 1200:
            return np.array([], dtype=np.float32)

        if sr != 24000 and ham_np.size > 0:
            ham_np = _yuksek_kalite_resample(ham_np, sr, 24000)
            sr = 24000

        if ilerleme_callback:
            ilerleme_callback(97, "🎚️ Doğal Sönümlenmeli Stüdyo DSP Mastering uygulanıyor...")

        master_np = studyo_dsp_mastering(
            ham_np,
            sample_rate=sr,
            tek_kelime_mi=tek_kelime_mi,
            dsp_ayar=dsp_ayar,
            netlik_koruma_modu=(self.motor_tipi != 'SPARK_ARABIC'),
        )
        if _ses_cizirti_veya_bozuk_mu(master_np, sample_rate=sr, kelime_sayisi=kelime_sayisi):
            self.son_hata_mesaji = "DSP sonrası ses kalite kontrolünden geçemedi (Cızırtı/Gürültü)"
            self._log(f"   ❌ {self.son_hata_mesaji}: {akustik_metin[:45]}")
            return np.array([], dtype=np.float32)
        return master_np

    def _cok_parcali_ifade_sentezle(
        self,
        ifade_plani: Any,
        ref_wav_yolu: Optional[str | Path],
        cikti_yolu: str | Path,
        baz_hiz: float,
        baz_temp: float,
        kelime_turu: str,
        hikmetli_durak_ekle: bool,
        wav_formatini_zorla: bool,
        ozel_ref_metin: Optional[str],
        min_tokens_override: Optional[int],
        max_tokens_override: Optional[int],
        dsp_ayar: Optional[Dict[str, Any]],
        referans_ses_kullan: bool,
        ilerleme_callback: Optional[Callable[[int, str], None]],
        cancel_token: Optional[CancelToken],
        top_p_override: Optional[float],
        top_k_override: Optional[int],
        sentez_dili: str,
        baz_tohum: int,
        wav_hassasiyeti: str,
    ) -> bool:
        gecici_dosyalar: List[Path] = []
        birlesik_parcalar: List[Tuple[np.ndarray, float]] = []
        REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        konusma_indisler = [i for i, s in enumerate(ifade_plani.segments) if s.kind == "speech"]
        konusma_sayisi = max(1, len(konusma_indisler))
        son_konusma_idx = konusma_indisler[-1] if konusma_indisler else -1
        konusma_sayac = 0
        uretilen_konusma_sayisi = 0
        son_ses_np = np.zeros(0, dtype=np.float32)
        chunk0_ov_capa: Optional[Tuple[str, str]] = None
        saved_ov_inst = getattr(self, "_aktif_omnivoice_instruct", None)
        saved_ov_steps = int(getattr(self, "_aktif_omnivoice_steps", 32) or 32)

        try:
            for s_idx, seg in enumerate(ifade_plani.segments):
                if self.iptal_edildi_mi(cancel_token):
                    self.son_hata_mesaji = "İşlem kullanıcı tarafından durduruldu."
                    return False

                if seg.kind == "pause":
                    ornek_n = int(24000 * (float(seg.pause_ms) / 1000.0))
                    if ornek_n > 0:
                        if "_oda_nefesi_boslugu_uret" in globals() and son_ses_np.size > 400:
                            durak_np = _oda_nefesi_boslugu_uret(son_ses_np, ornek_n, sample_rate=24000, tohum=baz_tohum + s_idx)
                        else:
                            durak_np = np.zeros(ornek_n, dtype=np.float32)
                        birlesik_parcalar.append((durak_np, 0.0))
                    continue

                konusma_sayac += 1
                sonraki_pause_mu = (s_idx + 1 < len(ifade_plani.segments)) and (ifade_plani.segments[s_idx + 1].kind == "pause")
                onceki_pause_mu = (s_idx > 0) and (ifade_plani.segments[s_idx - 1].kind == "pause")
                ara_akis_parcasi = (s_idx != son_konusma_idx) and (not sonraki_pause_mu)

                seg_hiz = round(max(0.55, min(1.30, float(baz_hiz) * float(seg.speed_mult))), 2)
                seg_temp = round(max(0.25, min(0.85, float(baz_temp) + float(seg.temp_delta))), 2)
                gecici_wav = REF_CACHE_DIR / f"_exp_seg_{uuid.uuid4().hex[:8]}_{konusma_sayac}.wav"
                gecici_dosyalar.append(gecici_wav)

                def _seg_prog(yuzde: int, msj: str, k_no: int = konusma_sayac, k_top: int = konusma_sayisi) -> None:
                    if ilerleme_callback:
                        genel = int(((k_no - 1 + (yuzde / 100.0)) / float(k_top)) * 95)
                        ilerleme_callback(genel, f"[Bölüm {k_no}/{k_top}] {msj}")

                seg_dsp = dict(dsp_ayar or {})
                seg_dsp["lufs_dengele"] = False
                seg_dsp["hedef_lufs"] = float((dsp_ayar or {}).get("hedef_lufs", -18.5))

                self._aktif_omnivoice_gecici_ref = chunk0_ov_capa
                try:
                    ok_seg = self.uret_ve_kaydet(
                        arapca_metin=seg.text,
                        ref_wav_yolu=ref_wav_yolu,
                        cikti_yolu=gecici_wav,
                        hiz=seg_hiz,
                        temperature=seg_temp,
                        kelime_turu=kelime_turu,
                        tek_kelime_mi=(len(seg.text.split()) <= 2),
                        hikmetli_durak_ekle=False,
                        wav_formatini_zorla=True,
                        ozel_ref_metin=ozel_ref_metin,
                        onceden_hazirlanmis_akustik_metin=None,
                        min_tokens_override=min_tokens_override,
                        max_tokens_override=max_tokens_override,
                        dsp_ayar=seg_dsp,
                        referans_ses_kullan=referans_ses_kullan,
                        ilerleme_callback=_seg_prog,
                        cancel_token=cancel_token,
                        top_p_override=top_p_override,
                        top_k_override=top_k_override,
                        sentez_dili=sentez_dili,
                        tohum=baz_tohum if baz_tohum > 0 else None,
                        wav_hassasiyeti="FLOAT",
                        _ifade_alt_cagri=True,
                        _ifade_duygusu=str(getattr(seg, "emotion_label", "") or ""),
                        _ara_ifade_parcasi=ara_akis_parcasi,
                        omnivoice_instruct=saved_ov_inst,
                        omnivoice_steps=saved_ov_steps,
                    )
                finally:
                    self._aktif_omnivoice_gecici_ref = None

                if not ok_seg or not gecici_wav.exists():
                    if not self.son_hata_mesaji:
                        self.son_hata_mesaji = f"Bölüm {konusma_sayac}/{konusma_sayisi} seslendirilemedi."
                    return False

                seg_veri = _ses_dosyasini_guvenli_oku_np(str(gecici_wav), hedef_sr=24000)
                if seg_veri.size < 200:
                    if not self.son_hata_mesaji:
                        self.son_hata_mesaji = f"Bölüm {konusma_sayac}/{konusma_sayisi} boş ses üretti."
                    return False

                # Sıfır-referans OmniVoice için ilk konuşma parçasını (1.0sn - 14.0sn) sonraki parçalara ses çapası yap!
                if (
                    chunk0_ov_capa is None
                    and self.motor_tipi == "OMNIVOICE_DESIGN"
                    and (not referans_ses_kullan)
                    and 24000 <= seg_veri.size <= 24000 * 14
                    and "[" not in seg.text
                ):
                    capa_yol = REF_CACHE_DIR / f"_ov_c0_{uuid.uuid4().hex[:8]}.wav"
                    sf.write(str(capa_yol), np.clip(seg_veri, -0.95, 0.95), 24000, subtype="PCM_16")
                    gecici_dosyalar.append(capa_yol)
                    chunk0_ov_capa = (str(capa_yol), str(getattr(self, "_son_uretilen_akustik_metin", "") or seg.text).strip())

                # VoiceStudio trim_speech_padding: parça baş/son sessizliğini 45ms bağlam bırakarak kırp ki [pause] net duyulsun
                abs_s = np.abs(seg_veri)
                akt_s = np.where(abs_s > 0.00316)[0]
                if akt_s.size > 0:
                    bas_pay_sn = 0.045 if (len(birlesik_parcalar) == 0 or onceki_pause_mu) else 0.020
                    son_pay_sn = 0.065 if (sonraki_pause_mu or s_idx == son_konusma_idx) else 0.025
                    b_i = max(0, int(akt_s[0]) - int(24000 * bas_pay_sn))
                    s_i = min(seg_veri.size, int(akt_s[-1]) + int(24000 * son_pay_sn))
                    if s_i > b_i + 200:
                        seg_veri = seg_veri[b_i:s_i].copy()

                fade_n = min(int(24000 * 0.020), seg_veri.size // 4)
                if fade_n > 1:
                    if len(birlesik_parcalar) > 0:
                        seg_veri[:fade_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
                    seg_veri[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))

                son_ses_np = seg_veri
                uretilen_konusma_sayisi += 1
                birlesik_parcalar.append((seg_veri, float(getattr(seg, "gain_db", 0.0) or 0.0)))

            if uretilen_konusma_sayisi == 0 or not any(arr.size > 400 for arr, _ in birlesik_parcalar):
                return False

            dizi_listesi: List[np.ndarray] = []
            vurgu_pencereleri: List[Tuple[int, int, float]] = []
            imlec = 0
            for parca_arr, g_db in birlesik_parcalar:
                uz = int(parca_arr.size)
                if abs(g_db) >= 0.15 and uz > 0:
                    vurgu_pencereleri.append((imlec, imlec + uz, g_db))
                dizi_listesi.append(parca_arr)
                imlec += uz

            dizi_listesi.append(np.zeros(int(24000 * 0.080), dtype=np.float32))
            tam_wav = np.concatenate(dizi_listesi).astype(np.float32)

            _d_cfg = dsp_ayar or {}
            tavan_lim = max(0.50, min(0.98, float(_d_cfg.get("tepe_normalizasyon", 0.891))))
            if bool(_d_cfg.get("lufs_dengele", True)):
                tam_wav = _lufs_ve_tavan_dengele(
                    tam_wav,
                    sample_rate=24000,
                    hedef_lufs=float(_d_cfg.get("hedef_lufs", -18.5)),
                    tavan_genlik=tavan_lim,
                    lufs_aktif=True,
                )
            for v_bas, v_son, v_db in vurgu_pencereleri:
                tam_wav[v_bas:v_son] *= float(10.0 ** (v_db / 20.0))

            if not bool(_d_cfg.get("lufs_dengele", True)):
                tp_all = float(np.max(np.abs(tam_wav))) if tam_wav.size else 0.0
                if tp_all > 0.98:
                    tam_wav = (tam_wav * (0.98 / tp_all)).astype(np.float32)
            else:
                tam_wav = _vs_peak_limit_np(tam_wav, sample_rate=24000, tavan_genlik=tavan_lim, lookahead_ms=5.0, release_ms=40.0)

            sesi_diske_kaydet(
                tam_wav,
                cikti_yolu=cikti_yolu,
                sample_rate=24000,
                hiz=1.0,
                wav_formatini_zorla=wav_formatini_zorla,
                wav_hassasiyeti=wav_hassasiyeti,
            )
            if ilerleme_callback:
                ilerleme_callback(100, "✅ İfadeli ses üretimi tamamlandı!")
            return os.path.exists(str(cikti_yolu)) and os.path.getsize(str(cikti_yolu)) > 800
        finally:
            self._aktif_omnivoice_gecici_ref = None
            for g_dosya in gecici_dosyalar:
                try:
                    if g_dosya.exists():
                        g_dosya.unlink()
                except OSError:
                    pass

    def uret_ve_kaydet(
        self,
        arapca_metin: str,
        ref_wav_yolu: Optional[str | Path] = None,
        cikti_yolu: str | Path = "cikti.wav",
        hiz: float = 0.92,
        temperature: float = 0.65,
        kelime_turu: str = "genel",
        tek_kelime_mi: bool = False,
        hikmetli_durak_ekle: bool = False,
        wav_formatini_zorla: bool = False,
        ozel_ref_metin: Optional[str] = None,
        onceden_hazirlanmis_akustik_metin: Optional[str] = None,
        min_tokens_override: Optional[int] = None,
        max_tokens_override: Optional[int] = None,
        dsp_ayar: Optional[Dict[str, Any]] = None,
        referans_ses_kullan: bool = True,
        ilerleme_callback: Optional[Callable[[int, str], None]] = None,
        cancel_token: Optional[CancelToken] = None,
        top_p_override: Optional[float] = None,
        top_k_override: Optional[int] = None,
        sentez_dili: str = "ar",
        tohum: Optional[int] = None,
        wav_hassasiyeti: str = "PCM_16",
        _ifade_alt_cagri: bool = False,
        _ifade_duygusu: str = "",
        _ara_ifade_parcasi: bool = False,
        omnivoice_instruct: Optional[str] = None,
        omnivoice_steps: int = 32,
        oturum_capasi_kullan: bool = False,
        **_ek_ayarlar: Any,
    ) -> bool:
        with self._sentez_kilidi:
            try:
                if self.iptal_edildi_mi(cancel_token):
                    self.son_hata_mesaji = "İşlem kullanıcı tarafından durduruldu."
                    return False

                self.son_hata_mesaji = ""
                self._aktif_omnivoice_instruct = omnivoice_instruct
                self._aktif_ifade_duygusu = str(_ifade_duygusu or "").strip().lower()
                self._aktif_omnivoice_steps = max(8, min(64, int(omnivoice_steps or 32)))
                self._aktif_oturum_capasi_kullan = bool(oturum_capasi_kullan)
                self._aktif_tohum_kilitli_mi = bool(tohum is not None and int(tohum) > 0)
                _aktif_baz_tohum = self._tohum_uygula(tohum, parca_ofset=0)
                if ilerleme_callback:
                    ilerleme_callback(5, "⏳ Metin ve ses motoru hazırlanıyor...")

                if onceden_hazirlanmis_akustik_metin and ('[' in onceden_hazirlanmis_akustik_metin or '[' in str(arapca_metin or '')):
                    onceden_hazirlanmis_akustik_metin = None
                if not _ifade_alt_cagri:
                    _ifade_plani = hazirla_ifade_plani(
                        arapca_metin,
                        dil_kodu=sentez_dili,
                        motor_tipi=self.motor_tipi,
                        sozluk_aktif=True,
                    )
                    if _ifade_plani.cok_parcali_mi:
                        _baz_t = self._tohum_uygula(tohum, parca_ofset=0) if hasattr(self, "_tohum_uygula") else int(tohum or 0)
                        return self._cok_parcali_ifade_sentezle(
                            ifade_plani=_ifade_plani,
                            ref_wav_yolu=ref_wav_yolu,
                            cikti_yolu=cikti_yolu,
                            baz_hiz=hiz,
                            baz_temp=temperature,
                            kelime_turu=kelime_turu,
                            hikmetli_durak_ekle=hikmetli_durak_ekle,
                            wav_formatini_zorla=wav_formatini_zorla,
                            ozel_ref_metin=ozel_ref_metin,
                            min_tokens_override=min_tokens_override,
                            max_tokens_override=max_tokens_override,
                            dsp_ayar=dsp_ayar,
                            referans_ses_kullan=referans_ses_kullan,
                            ilerleme_callback=ilerleme_callback,
                            cancel_token=cancel_token,
                            top_p_override=top_p_override,
                            top_k_override=top_k_override,
                            sentez_dili=sentez_dili,
                            baz_tohum=_baz_t,
                            wav_hassasiyeti=wav_hassasiyeti,
                        )
                    elif _ifade_plani.etiket_kullanildi_mi and _ifade_plani.duz_metin:
                        arapca_metin = _ifade_plani.duz_metin
                        onceden_hazirlanmis_akustik_metin = None
                        self._aktif_ifade_duygusu = str(getattr(_ifade_plani, "aktif_duygu", "") or "").strip().lower()
                        hiz = round(max(0.55, min(1.30, float(hiz) * float(_ifade_plani.hiz_carpani))), 2)
                        temperature = round(max(0.25, min(0.85, float(temperature) + float(_ifade_plani.temp_farki))), 2)


                if self.motor_tipi == "FAST_DIRECT_TTS" or (self.motor_tipi == "SPARK_ARABIC" and not referans_ses_kullan):
                    if onceden_hazirlanmis_akustik_metin and onceden_hazirlanmis_akustik_metin.strip():
                        akustik_metin = onceden_hazirlanmis_akustik_metin.strip()
                    else:
                        akustik_metin = dil_akustik_metin_hazirla(
                            arapca_metin, dil_kodu=sentez_dili, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli_durak_ekle, ara_parca_mi=_ara_ifade_parcasi
                        )
                    islenmis_wav = self._direkt_tts_sentezle_np(
                        akustik_metin=akustik_metin,
                        ref_wav_yolu=ref_wav_yolu,
                        hiz=hiz,
                        tek_kelime_mi=tek_kelime_mi,
                        dsp_ayar=dsp_ayar,
                        ilerleme_callback=ilerleme_callback,
                        cancel_token=cancel_token,
                        sentez_dili=sentez_dili,
                    )
                    if islenmis_wav.size < 1000:
                        self.son_hata_mesaji = "Hızlı Direkt TTS ses verisi üretemedi."
                        return False
                    sesi_diske_kaydet(
                        islenmis_wav,
                        cikti_yolu=cikti_yolu,
                        sample_rate=24000,
                        hiz=1.0,
                        wav_formatini_zorla=wav_formatini_zorla,
                        wav_hassasiyeti=wav_hassasiyeti,
                    )
                    if ilerleme_callback:
                        ilerleme_callback(100, "✅ Hızlı Direkt TTS ile ses üretildi!")
                    return os.path.exists(str(cikti_yolu)) and os.path.getsize(str(cikti_yolu)) > 800

                if self.motor_tipi in ("OMNIVOICE_DESIGN", "CHATTERBOX_MULTI", "KOKORO_82M", "MMS_TTS_FA") and not model_yerelde_hazir_mi(self.motor_tipi):
                    _ad_harita = {"OMNIVOICE_DESIGN": "OmniVoice 0.6B", "CHATTERBOX_MULTI": "Chatterbox Multilingual", "KOKORO_82M": "Kokoro-82M", "MMS_TTS_FA": "Meta MMS-TTS Farsça"}
                    raise RuntimeError(
                        f"{_ad_harita[self.motor_tipi]} sisteminizde henüz kurulu değil. "
                        "Lütfen üst bardaki Modeller & Kurulum ekranından tek tıkla indirin."
                    )

                temiz_ref_yol, ref_metin = self.referans_hazirla_ve_kilitle(
                    ref_wav_yolu=ref_wav_yolu,
                    ozel_ref_metin=ozel_ref_metin,
                    referans_ses_kullan=referans_ses_kullan,
                )

                if str(sentez_dili or "ar").lower() != "ar":
                    akustik_metin = dil_akustik_metin_hazirla(
                        arapca_metin, dil_kodu=sentez_dili, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli_durak_ekle
                    )
                elif onceden_hazirlanmis_akustik_metin and onceden_hazirlanmis_akustik_metin.strip():
                    akustik_metin = hareke_siralamasini_normallestir(onceden_hazirlanmis_akustik_metin.strip())
                    akustik_metin = re.sub(r"[،؛,:;]+$", ".", akustik_metin)
                    if not re.search(r"[.؟!…]$", akustik_metin):
                        akustik_metin += "."
                else:
                    akustik_metin = arapca_akustik_metin_hazirla(
                        arapca_metin,
                        kelime_turu=kelime_turu,
                        hikmetli_durak_ekle=hikmetli_durak_ekle,
                        ara_parca_mi=_ara_ifade_parcasi,
                    )

                akustik_metin = re.sub(r"([!?؟…])\s*\.+$", r"\1", akustik_metin.strip())
                self._son_uretilen_akustik_metin = akustik_metin
                kelimeler = akustik_metin.split()

                _spark_ar = (self.motor_tipi == "SPARK_ARABIC" and str(sentez_dili or "ar").lower() == "ar")
                if self.motor_tipi == "OMNIVOICE_DESIGN":
                    _etkin_esik, _etkin_maks = {"PRO_STUDYO_12GB_USTU": (58, 42), "DENGELI_8GB": (42, 30)}.get(
                        self.aktif_kademe_kodu, (30, 22)
                    )
                elif _spark_ar:
                    _etkin_esik, _etkin_maks = self.bolme_esigi_kelime, self.parca_maks_kelime
                else:
                    _cd_ek = 16 if self.aktif_kademe_kodu == "PRO_STUDYO_12GB_USTU" else (10 if self.aktif_kademe_kodu == "DENGELI_8GB" else 6)
                    _etkin_esik = max(18, self.bolme_esigi_kelime + _cd_ek)
                    _etkin_maks = max(20, self.parca_maks_kelime * 2 + (_cd_ek // 2))
                if not tek_kelime_mi and len(kelimeler) > _etkin_esik:
                    alt_cumleler = dil_cumlelere_bol(arapca_metin, dil_kodu=sentez_dili, maks_kelime=_etkin_maks)
                    if len(alt_cumleler) > 1:
                        self._log(
                            f"⚡ [{self.aktif_kademe_kodu}] Uzun cümle/paragraf {len(alt_cumleler)} doğal nefes grubuna bölündü..."
                        )
                        parca_dizileri: List[np.ndarray] = []
                        self._aktif_oturum_capasi_kullan = True

                        for idx, alt_c in enumerate(alt_cumleler, start=1):
                            if self.iptal_edildi_mi(cancel_token):
                                self.son_hata_mesaji = "İşlem kullanıcı tarafından durduruldu."
                                self._log("⏹️ İşlem kullanıcı tarafından durduruldu.")
                                return False

                            son_parca_mi = (idx == len(alt_cumleler))
                            # Her nefes grubunun son kelimesine tam vakıf (ara_parca_mi=False) uygulanır ki Spark-TTS parçayı kesintisiz EOS ile bitirsin!
                            alt_akustik = (
                                arapca_akustik_metin_hazirla(alt_c, kelime_turu="genel", hikmetli_durak_ekle=False, ara_parca_mi=False)
                                if str(sentez_dili or "ar").lower() == "ar"
                                else dil_akustik_metin_hazirla(alt_c, dil_kodu=sentez_dili, ara_parca_mi=(not son_parca_mi and not alt_c.rstrip().endswith(('.', '!', '?', '؟'))))
                            )
                            self._tohum_uygula(_aktif_baz_tohum, parca_ofset=0)
                            self._log(f"🎙️ Nefes Grubu {idx}/{len(alt_cumleler)} sentezleniyor: {alt_akustik}")

                            def _parca_progress(p_yuzde: int, p_mesaj: str, b_idx=idx, b_top=len(alt_cumleler)):
                                if ilerleme_callback:
                                    genel_yuzde = int(((b_idx - 1 + (p_yuzde / 100.0)) / float(b_top)) * 95)
                                    ilerleme_callback(genel_yuzde, f"[Bölüm {b_idx}/{b_top}] {p_mesaj}")

                            parca_np = self._tek_parca_sentezle_np(
                                akustik_metin=alt_akustik,
                                temiz_ref_yol=temiz_ref_yol,
                                ref_metin=ref_metin,
                                hiz=hiz,
                                temperature=temperature,
                                tek_kelime_mi=False,
                                min_tokens_override=None,
                                max_tokens_override=None,
                                dsp_ayar=dsp_ayar,
                                referans_ses_kullan=referans_ses_kullan,
                                ilerleme_callback=_parca_progress,
                                cancel_token=cancel_token,
                                top_p_override=top_p_override,
                                top_k_override=top_k_override,
                                sentez_dili=sentez_dili,
                            )
                            if parca_np.size < 1000:
                                self.son_hata_mesaji = f"{idx}. bölüm üretilemedi veya durduruldu."
                                return False

                            # 2. ve sonraki nefes gruplarının başındaki fazla ön boşluğu kırp ki cümle ortası duraksama uzamasın
                            if idx > 1 and parca_np.size > int(24000 * 0.20):
                                abs_bas = np.abs(parca_np)
                                tepe_bas = float(np.max(abs_bas)) if np.max(abs_bas) > 1e-6 else 1.0
                                aktif_bas = np.where(abs_bas > (tepe_bas * 0.015))[0]
                                if aktif_bas.size > 0 and int(aktif_bas[0]) > int(24000 * 0.025):
                                    bas_ind = max(0, int(aktif_bas[0]) - int(24000 * 0.020))
                                    parca_np = parca_np[bas_ind:].copy()

                            # Ara parçaların sonundaki 120ms standart DSP sessizliğini kırp ve 18ms mikro fade-out uygula
                            if not son_parca_mi and parca_np.size > int(24000 * 0.25):
                                abs_p = np.abs(parca_np)
                                tepe_p = float(np.max(abs_p)) if np.max(abs_p) > 1e-6 else 1.0
                                aktif_p = np.where(abs_p > (tepe_p * 0.015))[0]
                                if aktif_p.size > 0:
                                    kuyruk_ind = min(parca_np.size, int(aktif_p[-1]) + int(24000 * 0.045))
                                    parca_np = parca_np[:kuyruk_ind].copy()
                                    m_fade = min(int(24000 * 0.018), parca_np.size // 4)
                                    if m_fade > 0:
                                        parca_np[-m_fade:] *= 0.5 * (
                                            1.0 + np.cos(np.linspace(0.0, math.pi, m_fade, dtype=np.float32))
                                        )

                            parca_dizileri.append(parca_np)
                            if not son_parca_mi:
                                _h = int(hashlib.sha1(f"{idx}|{alt_c}".encode("utf-8")).hexdigest()[:6], 16)
                                _jit = ((_h % 201) - 100) / 1000.0
                                _taban_sn = 0.150 if re.search(r"[،؛,;]$", alt_c.strip()) else 0.185
                                parca_dizileri.append(
                                    _oda_nefesi_boslugu_uret(parca_np, int(24000 * _taban_sn * (1.0 + _jit)), sample_rate=24000, tohum=_h)
                                )

                        birlesik_np = np.concatenate(parca_dizileri).astype(np.float32)
                        _dsp_cfg = dsp_ayar or {}
                        birlesik_np = _lufs_ve_tavan_dengele(
                            birlesik_np,
                            sample_rate=24000,
                            hedef_lufs=float(_dsp_cfg.get("hedef_lufs", -18.5)),
                            tavan_genlik=float(_dsp_cfg.get("tepe_normalizasyon", 0.891)),
                            lufs_aktif=bool(_dsp_cfg.get("lufs_dengele", True)),
                        )
                        sesi_diske_kaydet(
                            birlesik_np,
                            cikti_yolu=cikti_yolu,
                            sample_rate=24000,
                            hiz=_kayit_atempo_hesapla(self.motor_tipi, hiz),
                            wav_formatini_zorla=wav_formatini_zorla,
                            wav_hassasiyeti=wav_hassasiyeti,
                        )
                        if ilerleme_callback:
                            ilerleme_callback(100, "✅ Ses üretimi tamamlandı!")
                        return os.path.exists(str(cikti_yolu)) and os.path.getsize(str(cikti_yolu)) > 1000

                islenmis_wav = self._tek_parca_sentezle_np(
                    akustik_metin=akustik_metin,
                    temiz_ref_yol=temiz_ref_yol,
                    ref_metin=ref_metin,
                    hiz=hiz,
                    temperature=temperature,
                    tek_kelime_mi=tek_kelime_mi,
                    min_tokens_override=min_tokens_override,
                    max_tokens_override=max_tokens_override,
                    dsp_ayar=dsp_ayar,
                    referans_ses_kullan=referans_ses_kullan,
                    ilerleme_callback=ilerleme_callback,
                    cancel_token=cancel_token,
                    top_p_override=top_p_override,
                    top_k_override=top_k_override,
                    sentez_dili=sentez_dili,
                )

                if self.iptal_edildi_mi(cancel_token):
                    self.son_hata_mesaji = "İşlem kullanıcı tarafından durduruldu."
                    self._log("⏹️ İşlem kullanıcı tarafından durduruldu.")
                    return False

                if islenmis_wav.size < 1200:
                    if not self.son_hata_mesaji:
                        self.son_hata_mesaji = "Cızırtı/gürültü reddedildi veya yeterli ses üretilemedi."
                    if os.path.exists(str(cikti_yolu)):
                        try:
                            os.remove(str(cikti_yolu))
                        except OSError:
                            pass
                    self._log(f"   ⚠️ {self.son_hata_mesaji} ({cikti_yolu})")
                    return False

                sesi_diske_kaydet(
                    islenmis_wav,
                    cikti_yolu=cikti_yolu,
                    sample_rate=24000,
                    hiz=_kayit_atempo_hesapla(self.motor_tipi, hiz),
                    wav_formatini_zorla=wav_formatini_zorla,
                    wav_hassasiyeti=wav_hassasiyeti,
                )

                if ilerleme_callback:
                    ilerleme_callback(100, "✅ Ses üretimi tamamlandı!")

                return os.path.exists(str(cikti_yolu)) and os.path.getsize(str(cikti_yolu)) > 1000

            except Exception as e:
                self.son_hata_mesaji = str(e)
                self._log(f"   ⚠️ Stüdyo ses üretim hatası ({cikti_yolu}): {e}")
                return False

# LumaVox v2.0 Alias
LumaVoxTTSEngine = MuallimunStudyoSesMotoru
