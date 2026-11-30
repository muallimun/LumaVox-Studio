#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LUMAVOX STUDIO - TOPLU SESLENDİRME, 8 TONLAMA PROFİLİ, ZENGİN ŞABLON VE CHECKPOINT V2 MOTORU
Özellikler:
  1. 8 Akustik Tonlama Profili (Sözlük/Tek Kelime, Muallim, Babacan, Diyalog, Soru, Hitabet, Öyküleyici, Otomatik)
  2. Zenginleştirilmiş Şablonlar (4 Ayrı Çoklu Diyalog, 4 Ayrı Uzun Okuma Parçası, Cümle, Atasözü, Sözlük)
  3. Kaynak Dosyadaki Özel Ses İsimlendirme Desteği (ses_dosyasi, dosya_adi, ses_erkek, ses_kadin, audio)
  4. Path Traversal Korumalı Güvenli Çıktı Yolu Çözümleyici ve İçerik-Adresli SQLite Checkpoint v2
"""

import os
import re
import csv
import time
import json
import sqlite3
import hashlib
from contextlib import closing
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set

from PySide6.QtCore import QThread, Signal

from core.config_manager import PROJECT_ROOT, ConfigManager
from core.studyo_motoru import (
    MuallimunStudyoSesMotoru,
    CancelToken,
    arapca_akustik_metin_hazirla,
    arapca_harekeleri_soy,
    hareke_siralamasini_normallestir,
    sesleri_studyo_kalitesinde_birlestir,
    referans_metni_getir,
    yerlesik_ref_ses_mi,
    YETISKIN_ROLLER,
    COCUK_ROLLER,
    tr_kucult,
    gpu_sicakligi_oku,
    ses_dosyasi_bozuk_mu,
)

# ==============================================================================
# 1. GÜVENLİ DOSYA ADI VE YOL DOĞRULAYICI (PATH TRAVERSAL KORUMASI)
# ==============================================================================
WINDOWS_AYRILMIS_ADLAR = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


def guvenli_kimlik_temizle(ham_deger: str, varsayilan: str = "kayit") -> str:
    temiz = str(ham_deger or "").strip()
    temiz = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", temiz)
    temiz = temiz.replace("..", "_").strip(" ._")
    if not temiz:
        temiz = varsayilan
    kok_ad = temiz.split(".")[0].upper()
    if kok_ad in WINDOWS_AYRILMIS_ADLAR:
        temiz = f"_{temiz}"
    return temiz[:90]


def guvenli_goreli_dosya_yolu_temizle(ham_yol: str, varsayilan_uzanti: str = ".mp3") -> str:
    ham = str(ham_yol or "").strip().replace("\\", "/")
    if not ham:
        return ""
    ham = re.sub(r"^[a-zA-Z]:", "", ham).lstrip("/")

    parcalar = []
    for p in ham.split("/"):
        p_temiz = p.strip()
        if not p_temiz or p_temiz in (".", ".."):
            continue
        parcalar.append(guvenli_kimlik_temizle(p_temiz, varsayilan="ses"))

    if not parcalar:
        return ""

    son_parca = parcalar[-1]
    uzanti_kucuk = Path(son_parca).suffix.lower()
    if uzanti_kucuk not in (".wav", ".mp3"):
        uz = varsayilan_uzanti if varsayilan_uzanti.startswith(".") else f".{varsayilan_uzanti}"
        parcalar[-1] = f"{son_parca}{uz}"

    return "/".join(parcalar)


def guvenli_hedef_yol_cozumle(cikti_kok: Path, goreli_hedef: str | Path) -> Path:
    kok = cikti_kok.resolve()
    ham_str = str(goreli_hedef or "").strip().replace("\\", "/")
    ham_str = re.sub(r"^[a-zA-Z]:", "", ham_str).lstrip("/")

    parcalar = []
    for p in ham_str.split("/"):
        if not p or p in (".", ".."):
            continue
        parcalar.append(guvenli_kimlik_temizle(p, varsayilan="dosya"))

    if not parcalar:
        parcalar = ["cikti_ses.wav"]

    aday_hedef = (kok / Path(*parcalar)).resolve()
    try:
        aday_hedef.relative_to(kok)
    except ValueError:
        raise ValueError(f"Güvenlik ihlali: Hedef yol çıktı klasörü dışına çıkamaz ({goreli_hedef})")

    return aday_hedef


# ==============================================================================
# 2. 8 STÜDYO DUYGU / TONLAMA PROFİLİ (GERÇEK AKUSTİK, SAMPLING VE DSP ETKİLİ)
# ==============================================================================
DUYGU_TONU_PROFILLERI: Dict[str, Dict[str, Any]] = {
    "otomatik": {
        "kod": "otomatik",
        "ad": "✨ Otomatik (Noktalama ve Metne Göre Doğal Tonlama)",
        "hiz_carpani": 1.00,
        "temp_farki": 0.00,
        "top_p": 0.85,
        "top_k": 28,
        "drive_farki": 0.00,
        "son_pay_ek_ms": 0.0,
        "hikmetli_durak_zorla": False,
        "aciklama": "Evet/Hayır sorusu (هَلْ), soru edatı (أَيْنَ/كَيْفَ), ünlem (!) ve cümle uzunluğuna göre en kararlı doğal MSA tonlamasını uygular.",
    },
    "tek_kelime_sozluk": {
        "kod": "tek_kelime_sozluk",
        "ad": "🔤 Sözlük & Tek Kelime (Harf ve Mahreç Odaklı Net Okuma)",
        "hiz_carpani": 0.91,
        "temp_farki": -0.10,
        "top_p": 0.80,
        "top_k": 22,
        "drive_farki": +0.03,
        "son_pay_ek_ms": +25.0,
        "hikmetli_durak_zorla": False,
        "aciklama": "Sözlük maddeleri, tekil kelimeler ve kavramlar için sıfır sapmalı, mahreçleri keskin ve vakıf sonu belirgin okuma.",
    },
    "muallim_net": {
        "kod": "muallim_net",
        "ad": "🎓 Akademik Muallim (Tane Tane & Net Ders Tonu)",
        "hiz_carpani": 0.94,
        "temp_farki": -0.07,
        "top_p": 0.83,
        "top_k": 25,
        "drive_farki": +0.02,
        "son_pay_ek_ms": +20.0,
        "hikmetli_durak_zorla": False,
        "aciklama": "Gramer örnekleri ve ders kitabı cümleleri için tane tane, sakin ve sıfır halüsinasyonlu öğretmen tonu.",
    },
    "babacan_hikmetli": {
        "kod": "babacan_hikmetli",
        "ad": "🌿 Babacan & Hikmetli Nasihat Tonu (Tefekkür Duraklı)",
        "hiz_carpani": 0.89,
        "temp_farki": -0.06,
        "top_p": 0.84,
        "top_k": 26,
        "drive_farki": +0.05,
        "son_pay_ek_ms": +45.0,
        "hikmetli_durak_zorla": True,
        "aciklama": "Atasözleri, vecizeler ve hikmetli sözler için ağırbaşlı, sıcak tınılı ve tefekkür duraklı okuma.",
    },
    "canli_diyalog": {
        "kod": "canli_diyalog",
        "ad": "🎭 Canlı & Enerjik Diyalog Vurgusu",
        "hiz_carpani": 1.01,
        "temp_farki": -0.03,
        "top_p": 0.85,
        "top_k": 28,
        "drive_farki": +0.01,
        "son_pay_ek_ms": 0.0,
        "hikmetli_durak_zorla": False,
        "aciklama": "Karşılıklı konuşma ve diyalog replikleri için kelime uydurmayan, doğal, akıcı ve canlı konuşma tonu.",
    },
    "soru_merak": {
        "kod": "soru_merak",
        "ad": "❓ Soru & Merak Vurgusu (Yükselen Tonlama)",
        "hiz_carpani": 1.00,
        "temp_farki": -0.02,
        "top_p": 0.86,
        "top_k": 30,
        "drive_farki": +0.01,
        "son_pay_ek_ms": +15.0,
        "hikmetli_durak_zorla": False,
        "aciklama": "Soru edatları (هَلْ، مَاذَا، كَيْفَ، أَيْنَ) içeren cümlelerde soru vurgusunu kararlı şekilde belirginleştirir.",
    },
    "coskulu_hitabet": {
        "kod": "coskulu_hitabet",
        "ad": "❗ Coşkulu & Vurgulu Hitabet Tonu",
        "hiz_carpani": 0.98,
        "temp_farki": -0.01,
        "top_p": 0.87,
        "top_k": 32,
        "drive_farki": +0.06,
        "son_pay_ek_ms": +30.0,
        "hikmetli_durak_zorla": True,
        "aciklama": "Ünlem, nida (يَا أَيُّهَا) ve hitabet cümleleri için dolgun gövdeli ve güçlü vurgu.",
    },
    "oykuleyici_dingin": {
        "kod": "oykuleyici_dingin",
        "ad": "📖 Dingin Öyküleyici (Uzun Metin & Hikaye Anlatımı)",
        "hiz_carpani": 0.93,
        "temp_farki": -0.05,
        "top_p": 0.84,
        "top_k": 26,
        "drive_farki": +0.01,
        "son_pay_ek_ms": +35.0,
        "hikmetli_durak_zorla": True,
        "aciklama": "Okuma parçaları ve uzun paragraflar için dinleyiciyi yormayan, dengeli anlatıcı temposu.",
    },
}

SES_KISA_KOD_HARITASI: Dict[str, str] = {
    "OTOMATIK": "otomatik",
    "AUTO": "otomatik",
    "IKISI": "IKISI",
    "İKİSİ": "IKISI",
    "CIFT": "IKISI",
    "ÇİFT": "IKISI",
    "E+K": "IKISI",
    "DIREKT": "_varsayilan_sentetik_ref",
    "FAST": "_varsayilan_sentetik_ref",
    "E1": "ref_erkek_1",
    "ERKEK1": "ref_erkek_1",
    "REF_ERKEK_1": "ref_erkek_1",
    "E2": "ref_erkek_2",
    "ERKEK2": "ref_erkek_2",
    "REF_ERKEK_2": "ref_erkek_2",
    "K1": "ref_kadin_1",
    "KADIN1": "ref_kadin_1",
    "REF_KADIN_1": "ref_kadin_1",
    "K2": "ref_kadin_2",
    "KADIN2": "ref_kadin_2",
    "REF_KADIN_2": "ref_kadin_2",
    "EC1": "ref_erkek_cocuk_1",
    "REF_ERKEK_COCUK_1": "ref_erkek_cocuk_1",
    "EC2": "ref_erkek_cocuk_2",
    "REF_ERKEK_COCUK_2": "ref_erkek_cocuk_2",
    "KC1": "ref_kiz_cocuk_1",
    "REF_KIZ_COCUK_1": "ref_kiz_cocuk_1",
    "KC2": "ref_kiz_cocuk_2",
    "REF_KIZ_COCUK_2": "ref_kiz_cocuk_2",
}


def ses_secimi_kodunu_cozumle(secim_kodu: str) -> str:
    ham = str(secim_kodu or "").strip()
    if not ham:
        return "otomatik"
    ust = ham.upper().replace(" ", "")
    if ust in SES_KISA_KOD_HARITASI:
        return SES_KISA_KOD_HARITASI[ust]
    return ham


EVET_HAYIR_SORU_EDATLARI = {"هل", "أهل", "وهل", "فهل"}
WH_SORU_EDATLARI = {"ما", "ماذا", "أين", "كيف", "متى", "كم", "لماذا", "من", "أي", "بكم", "لكم", "إلى", "منذ"}


def duygu_ve_tonlama_detayli_hesapla(
    arapca_metin: str,
    preset: Dict[str, Any],
    secilen_duygu_kodu: str = "otomatik",
) -> Dict[str, Any]:
    """
    9 AI Raporunun Prosodi ve Tonlama Kurallarına Göre:
    - Evet/Hayır soruları (هَلْ) ile Soru Edatlı (أَيْنَ/كَيْفَ/مَا/كَمْ) soruları ayırt eder,
    - 'لَا، / نَعَمْ، / لِي' gibi kısa kelimelerle başlayan cümlelerde başta 'hmm / ya' eklenmemesi için
      örnekleme havuzunu (top_k, top_p, temp) otomatik daraltır.
    """
    baz_hiz = float(preset.get("hiz", 0.92))
    baz_temp = float(preset.get("temperature", 0.55))
    baz_top_p = float(preset.get("top_p", 0.85))
    baz_top_k = int(preset.get("top_k", 28))
    dinamik_mi = bool(preset.get("dinamik_tonlama", True))
    metin = str(arapca_metin or "").strip()
    kelimeler = metin.split()
    kelime_sayisi = len(kelimeler)

    profil = DUYGU_TONU_PROFILLERI.get(secilen_duygu_kodu, DUYGU_TONU_PROFILLERI["otomatik"])
    hiz = baz_hiz * float(profil.get("hiz_carpani", 1.0))
    temp = baz_temp + float(profil.get("temp_farki", 0.0))
    if secilen_duygu_kodu == "otomatik":
        top_p = baz_top_p
        top_k = baz_top_k
    else:
        top_p = round(baz_top_p + (float(profil.get("top_p", 0.85)) - 0.85), 2)
        top_k = int(baz_top_k + (int(profil.get("top_k", 28)) - 28))
    algilanan_kip = profil["ad"]
    hikmetli_durak = bool(preset.get("hikmetli_durak_ekle", False)) or bool(profil.get("hikmetli_durak_zorla", False))

    dsp_kopya = dict(preset.get("dsp", {}))
    dsp_kopya["drive"] = round(
        max(1.0, min(1.18, float(dsp_kopya.get("drive", 1.06)) + float(profil.get("drive_farki", 0.0)))), 2
    )
    dsp_kopya["son_pay_ms"] = round(
        max(120.0, min(420.0, float(dsp_kopya.get("son_pay_ms", 240.0)) + float(profil.get("son_pay_ek_ms", 0.0)))), 1
    )

    ilk_kelime_yalin = re.sub(r"[\u0640\u064B-\u065F\u0670.،؛؟!?,:;…]", "", kelimeler[0]) if kelimeler else ""
    soru_veya_unlem_mi = ("؟" in metin) or ("?" in metin) or ("!" in metin)

    # Yalnızca 'otomatik' seçiliyken cümle yapısına göre profil ata; özel seçilen profilleri ezme!
    if dinamik_mi and secilen_duygu_kodu == "otomatik":
        if kelime_sayisi == 1:
            hiz = max(0.60, baz_hiz * 0.92)
            temp = 0.50
            top_p, top_k = 0.80, 22
            algilanan_kip = "🔤 Tek Kelime / Sözlük Tonu"
        elif "؟" in metin or "?" in metin:
            if ilk_kelime_yalin in EVET_HAYIR_SORU_EDATLARI:
                # Evet/Hayır sorusu (هَلْ): Hafif yükselen canlı soru tonu
                hiz = min(1.02, hiz * 1.01)
                temp = min(0.56, temp + 0.02)
                top_p, top_k = 0.86, 30
                algilanan_kip = "❓ Evet/Hayır Sorusu (Yükselen Ton)"
            else:
                # Wh- sorusu (أَيْنَ / كَيْفَ / مَا / كَمْ): Vurgu baştaki edattadır, sonu dengeli düşer
                hiz = min(1.00, hiz)
                temp = min(0.54, temp)
                top_p, top_k = 0.84, 26
                algilanan_kip = "❓ Soru Edatı Vurgulu Ton (Wh-Question)"
        elif "!" in metin:
            hiz = min(1.01, hiz)
            temp = min(0.56, temp + 0.02)
            top_p, top_k = 0.86, 30
            algilanan_kip = "❗ Ünlem / Vurgulu Tonlama"
        elif kelime_sayisi >= 12:
            hiz = max(0.60, baz_hiz * 0.96)
            temp = 0.52
            top_p, top_k = 0.84, 26
            hikmetli_durak = True
            algilanan_kip = "📖 Uzun Cümle (Dengeli Soluk)"

    # Soru/ünlem olmayan ve kısa kelimeyle (<=3 harf: لَا، نَعَمْ، لِي، هُوَ، قَدْ) veya selamlama ile başlayan cümlelerde sıkı odaklama
    if (not soru_veya_unlem_mi) and secilen_duygu_kodu == "otomatik" and (
        (ilk_kelime_yalin and len(ilk_kelime_yalin) <= 3)
        or ilk_kelime_yalin in {"عفوا", "شكرا", "أهلا", "اهلا", "سهلا", "مرحبا", "حسنا", "طبعا", "فعلا", "أبدا"}
        or (kelimeler and "،" in kelimeler[0])
    ):
        temp = min(0.52, temp)
        top_p = min(0.83, top_p)
        top_k = min(25, top_k)

    hiz = round(max(0.60, min(1.25, hiz)), 2)
    temp = round(max(0.48, min(0.62, temp)), 2)
    top_p = round(max(0.78, min(0.92, top_p)), 2)
    top_k = max(18, min(42, int(top_k)))
    return {
        "hiz": hiz,
        "temp": temp,
        "top_p": top_p,
        "top_k": top_k,
        "dsp": dsp_kopya,
        "hikmetli_durak": hikmetli_durak,
        "algilanan_kip": algilanan_kip,
        "aciklama": profil.get("aciklama", ""),
    }
def duygu_ve_tonlama_hesapla(
    arapca_metin: str,
    preset: Dict[str, Any],
    secilen_duygu_kodu: str = "otomatik",
) -> Tuple[float, float, str, str]:
    detay = duygu_ve_tonlama_detayli_hesapla(arapca_metin, preset, secilen_duygu_kodu)
    return detay["hiz"], detay["temp"], detay["algilanan_kip"], detay["aciklama"]

# ==============================================================================
# 3. ZENGİNLEŞTİRİLMİŞ ÖRNEK ŞABLONLAR (4 DİYALOG + 4 UZUN METİN + SÖZLÜK & CÜMLE)
# ==============================================================================
ORNEK_COKLU_DIYALOGLAR_JSON: List[Dict[str, Any]] = [
    {
        "id": "dlg_001",
        "seviye": "A1",
        "baslik_tr": "1. Diyalog: Tanışma ve Selamlaşma",
        "satirlar": [
            {
                "sira": 1,
                "konusmaci": "Ömer",
                "cinsiyet": "E",
                "arapca": "اَلسَّلَامُ عَلَيْكُمْ، أَنَا عُمَرُ. مَا اسْمُكِ؟",
                "turkce": "Selamün aleyküm, ben Ömer. Senin adın ne?",
            },
            {
                "sira": 2,
                "konusmaci": "Leyla",
                "cinsiyet": "K",
                "arapca": "وَعَلَيْكُمُ السَّلَامُ، اِسْمِي لَيْلَى. كَيْفَ حَالُكَ؟",
                "turkce": "Aleykümselam, benim adım Leyla. Nasılsın?",
            },
            {
                "sira": 3,
                "konusmaci": "Ömer",
                "cinsiyet": "E",
                "arapca": "أَنَا بِخَيْرٍ وَالْحَمْدُ لِلَّهِ، تَشَرَّفْتُ بِمَعْرِفَتِكِ يَا لَيْلَى!",
                "turkce": "İyiyim elhamdülillah, tanıştığımıza memnun oldum Leyla!",
            },
        ],
    },
    {
        "id": "dlg_002",
        "seviye": "A2",
        "baslik_tr": "2. Diyalog: Sınıfta ve Kütüphanede",
        "satirlar": [
            {
                "sira": 1,
                "konusmaci": "Öğretmen",
                "cinsiyet": "E",
                "arapca": "صَبَاحُ الْخَيْرِ يَا طُلَّابِي، أَيْنَ كِتَابُكَ يَا عَلِيُّ؟",
                "turkce": "Günaydın öğrencilerim, kitabın nerede Ali?",
            },
            {
                "sira": 2,
                "konusmaci": "Öğrenci Ali",
                "cinsiyet": "E",
                "arapca": "كِتَابِي عَلَى الْمَكْتَبِ يَا أُسْتَاذِي.",
                "turkce": "Kitabım sıranın üzerinde öğretmenim.",
            },
            {
                "sira": 3,
                "konusmaci": "Öğretmen",
                "cinsiyet": "E",
                "arapca": "أَحْسَنْتَ يَا عَلِيُّ، اِفْتَحِ الصَّفْحَةَ الْعَاشِرَةَ وَاقْرَأِ الدَّرْسَ.",
                "turkce": "Aferin Ali, onuncu sayfayı aç ve dersi oku.",
            },
        ],
    },
    {
        "id": "dlg_003",
        "seviye": "B1",
        "baslik_tr": "3. Diyalog: Kitapçıda ve Çarşıda",
        "satirlar": [
            {
                "sira": 1,
                "konusmaci": "Müşteri Fatma",
                "cinsiyet": "K",
                "arapca": "مَسَاءُ الْخَيْرِ، أُرِيدُ مُعْجَمًا عَرَبِيًّا جَدِيدًا مِنْ فَضْلِكَ.",
                "turkce": "İyi akşamlar, yeni bir Arapça sözlük istiyorum lütfen.",
            },
            {
                "sira": 2,
                "konusmaci": "Satıcı",
                "cinsiyet": "E",
                "arapca": "مَسَاءُ النُّورِ، تَفَضَّلِي هَذَا الْمُعْجَمُ شَامِلٌ وَمُفِيدٌ جِدًّا لِلطُّلَّابِ.",
                "turkce": "İyi akşamlar, buyurun bu sözlük öğrenciler için kapsamlı ve çok faydalıdır.",
            },
            {
                "sira": 3,
                "konusmaci": "Müşteri Fatma",
                "cinsiyet": "K",
                "arapca": "شُكْرًا جَزِيلًا، سَأَشْتَرِي هَذَا الْمُعْجَمَ وَكِتَابَ الْقَوَاعِدِ أَيْضًا.",
                "turkce": "Çok teşekkür ederim, bu sözlüğü ve gramer kitabını da satın alacağım.",
            },
        ],
    },
    {
        "id": "dlg_004",
        "seviye": "B1",
        "baslik_tr": "4. Diyalog: Aile Bireyleri ve Meslekler",
        "satirlar": [
            {
                "sira": 1,
                "konusmaci": "Anne",
                "cinsiyet": "K",
                "arapca": "مَاذَا تُرِيدِينَ أَنْ تَكُونِي فِي الْمُسْتَقْبَلِ يَا ابْنَتِي زَيْنَبُ؟",
                "turkce": "Gelecekte ne olmak istiyorsun kızım Zeynep?",
            },
            {
                "sira": 2,
                "konusmaci": "Kızım Zeynep",
                "cinsiyet": "K",
                "arapca": "أُرِيدُ أَنْ أَكُونَ مُعَلِّمَةً نَاجِحَةً مِثْلَكِ يَا أُمِّي الْعَزِيزَةُ.",
                "turkce": "Senin gibi başarılı bir öğretmen olmak istiyorum sevgili annem.",
            },
            {
                "sira": 3,
                "konusmaci": "Baba",
                "cinsiyet": "E",
                "arapca": "بَارَكَ اللَّهُ فِيكِ يَا ابْنَتِي، اَلتَّعْلِيمُ مِهْنَةٌ شَرِيفَةٌ وَعَظِيمَةٌ.",
                "turkce": "Allah seni mübarek kılsın kızım, öğretmenlik şerefli ve yüce bir meslektir.",
            },
        ],
    },
]

ORNEK_COKLU_METINLER_JSON: List[Dict[str, Any]] = [
    {
        "id": "metin_001",
        "baslik_tr": "1. Okuma Metni: İlim ve Hikmet",
        "satirlar": [
            {"sira": 1, "arapca": "اَلْعِلْمُ نُورٌ [pause 350ms] يُضِيءُ [emphasis]طَرِيقَ الْإِنْسَانِ دَائِمًا[/emphasis] فِي الْحَيَاةِ."},
            {"sira": 2, "arapca": "وَالْقِرَاءَةُ الْمُسْتَمِرَّةُ تَفْتَحُ لَنَا أَبْوَابَ الْمَعْرِفَةِ وَالْحِكْمَةِ كُلَّ يَوْمٍ."},
            {"sira": 3, "arapca": "فَمَنْ جَدَّ وَجَدَ، وَمَنْ زَرَعَ حَصَدَ، وَمَنْ سَارَ عَلَى الدَّرْبِ وَصَلَ."},
        ],
    },
    {
        "id": "metin_002",
        "baslik_tr": "2. Okuma Metni: Fasih Arapça ve Önemi",
        "satirlar": [
            {"sira": 1, "arapca": "بِدَايَةً لَا بُدَّ أَنْ تَعْلَمَ أَنَّ الْعَرَبَ عِنْدَهُمْ لُغَةٌ رَسْمِيَّةٌ وَهِيَ الْفَصِيحَةُ."},
            {"sira": 2, "arapca": "وَتُسْتَخْدَمُ هَذِهِ اللُّغَةُ الْفَصِيحَةُ فِي الْأَوْرَاقِ الرَّسْمِيَّةِ وَالْكُتُبِ الْعِلْمِيَّةِ وَالْإِعْلَامِ."},
            {"sira": 3, "arapca": "وَمَنْ يَتَعَلَّمِ الْعَرَبِيَّةَ الْفُصْحَى يَسْتَطِيعُ أَنْ يَفْهَمَ الْقُرْآنَ الْكَرِيمَ وَالتُّرَاثَ الْإِسْلَامِيَّ."},
        ],
    },
    {
        "id": "metin_003",
        "baslik_tr": "3. Okuma Metni: İslam Medeniyetinde Kütüphaneler",
        "satirlar": [
            {"sira": 1, "arapca": "كَانَتِ الْمَكْتَبَاتُ فِي الْحَضَارَةِ الْإِسْلَامِيَّةِ مَرَاكِزَ عَظِيمَةً لِلْعِلْمِ وَالْبَحْثِ."},
            {"sira": 2, "arapca": "وَكَانَ الْعُلَمَاءُ وَالطُّلَّابُ يَجْتَمِعُونَ فِيهَا لِقِرَاءَةِ الْمَخْطُوطَاتِ وَمُنَاقَشَةِ الْمَسَائِلِ الْعِلْمِيَّةِ."},
            {"sira": 3, "arapca": "وَلِذَلِكَ انْتَشَرَتِ الْعُلُومُ وَالْمَعَارِفُ فِي جَمِيعِ أَنْحَاءِ الْعَالَمِ."},
        ],
    },
    {
        "id": "metin_004",
        "baslik_tr": "4. Okuma Metni: Günlük Hayat ve Zamanın Değeri",
        "satirlar": [
            {"sira": 1, "arapca": "اَلْوَقْتُ ثَمِينٌ جِدًّا فِي حَيَاةِ الْإِنْسَانِ الْمُؤْمِنِ وَالطَّالِبِ الْمُجْتَهِدِ."},
            {"sira": 2, "arapca": "يَسْتَيْقِظُ الطَّالِبُ النَّشِيطُ فِي الصَّبَاحِ الْبَاكِرِ وَيُرَتِّبُ أَعْمَالَهُ الْيَوْمِيَّةَ بِنِظَامٍ."},
            {"sira": 3, "arapca": "فَالنَّجَاحُ الْحَقِيقِيُّ يَحْتَاجُ إِلَى الصَّبْرِ وَالْعَمَلِ الْمُتَوَاصِلِ دُونَ كَسَلٍ."},
        ],
    },
]


EXCEL_REHBER_VERILERI: Dict[str, Dict[str, Any]] = {
    "tr": {
        "sheet": "Ifade_ve_Ses_Rehberi",
        "rows": [
            ("Etiket / Ses Kodu", "Nereye Yazılır?", "Açıklama ve Örnek Kullanım"),
            ("[pause] / [pause 500ms] / [pause 1s]", "İki kelime veya cümle arasına", "Belirtilen süre kadar doğal nefes durağı ekler: Merhaba, [pause 450ms] dersimize hoş geldiniz."),
            ("[emphasis]...[/emphasis]", "3+ kelimelik önemli ifadenin çevresine", "Vurgulu (+2 dB, hafif yavaş) okutur: Bu kural [emphasis]hepimiz için çok önemlidir[/emphasis]."),
            ("[slow]...[/slow] / [fast]...[/fast]", "Hızı değişecek ifadenin çevresine", "Tane tane (0.84x) veya akıcı (1.16x) okutur: [slow]Adım adım ilerleyelim.[/slow]"),
            ("[spell]...[/spell]", "Kısaltmanın çevresine", "Harf harf okutur: [spell]MEB[/spell] ve [spell]TÜBİTAK[/spell]"),
            ("[[özel okunuş]]", "Kelimenin yerine", "Doğrudan fonetik okunuş verir: [[Luma-Voks]] Stüdyo"),
            ("Tek Harf / Elifbâ (Ç, Ğ, ض, بَ)", "'metin' / 'arapca' hücresine tek başına", "Harf adını veya harekeli heceyi okur (1. Tek Kelime modu önerilir)."),
            ("[emotion:excited] / [emotion:calm]", "Satırın EN BAŞINA (Chatterbox & Direkt TTS)", "Duygu tonu verir: [emotion:excited] Harika bir haberimiz var!"),
            ("[laughter] / [sigh]", "Cümle içine (OmniVoice 0.6B)", "Doğal gülümseme veya iç çekme tepkisi ekler."),
            ("otomatik, IKISI, E1..KC2, DIREKT", "'ses_secimi' sütununa", "Yetişkin Erkek (E1-E2), Kadın (K1-K2), Erkek Çocuk (EC1-EC2), Kız Çocuk (KC1-KC2) veya Çift (IKISI)."),
        ],
    },
    "en": {
        "sheet": "Expression_Voice_Guide",
        "rows": [
            ("Tag / Voice Code", "Where to Place", "Purpose & Example"),
            ("[pause] / [pause 500ms] / [pause 1s]", "Between words or clauses", "Inserts a natural breath pause: Welcome everyone, [pause 450ms] let us begin."),
            ("[emphasis]...[/emphasis]", "Around a 3+ word key phrase", "Adds prosodic emphasis (+2 dB): This rule is [emphasis]essential for every student[/emphasis]."),
            ("[slow]...[/slow] / [fast]...[/fast]", "Around a phrase", "Reads slowly (0.84x) or briskly (1.16x): [slow]Read each step carefully.[/slow]"),
            ("[spell]...[/spell]", "Around an acronym", "Spells out letters: [spell]AI[/spell] and [spell]STEM[/spell]"),
            ("[[custom reading]]", "In place of a word", "Forces exact pronunciation: [[Luma-Vox]] Studio"),
            ("Single Letter (A, H, ض, بَ)", "Alone in the text cell", "Reads the alphabet letter name or vowelized Arabic syllable (Mode 1 recommended)."),
            ("[emotion:excited] / [emotion:calm]", "At the VERY START of a line (Chatterbox & Direct)", "Steers emotion: [emotion:excited] Great news today!"),
            ("[laughter] / [sigh]", "Inline (OmniVoice 0.6B)", "Produces natural non-verbal laughter or sigh."),
            ("otomatik, IKISI, E1..KC2, DIREKT", "In 'ses_secimi' column", "Adult Male (E1-E2), Female (K1-K2), Boy (EC1-EC2), Girl (KC1-KC2), or Dual M+F (IKISI)."),
        ],
    },
    "ar": {
        "sheet": "دليل_التعبير_والأصوات",
        "rows": [
            ("الوسم / رمز الصوت", "موضع الكتابة", "الوظيفة ومثال تطبيقي"),
            ("[pause] / [pause 500ms] / [pause 1s]", "بين الكلمات أو الجمل", "إضافة وقفة تنفس طبيعية: السَّلَامُ عَلَيْكُمْ، [pause 450ms] أَهْلًا بِكُمْ."),
            ("[emphasis]...[/emphasis]", "حول عبارة مهمة (3 كلمات فأكثر)", "إبراز المعنى وتوضيحه: هَذِهِ [emphasis]قَاعِدَةٌ مُهِمَّةٌ لِكُلِّ طَالِبٍ[/emphasis]."),
            ("[slow]...[/slow] / [fast]...[/fast]", "حول العبارة", "قراءة متأنية (0.84x) أو سريعة (1.16x): [slow]لِنَقْرَأْ بِتَأَنٍّ وَوُضُوحٍ.[/slow]"),
            ("[spell]...[/spell]", "حول الاختصار", "تهجئة الحروف منفصلة: [spell]AI[/spell]"),
            ("[[نطق مخصص]]", "بدل الكلمة", "تحديد النطق الصوتي المباشر: استوديو [[لُومَا فُوكْس]]"),
            ("حرف مفرد (ض، ع، بَ، بِ، بُ، بًا)", "مفردًا في خلية النص", "نطق اسم الحرف الهجائي أو الحرف مع حركته بدقة (يُفضّل وضع الكلمة المفردة)."),
            ("[emotion:excited] / [emotion:calm]", "في بداية السطر (Chatterbox & Direct)", "توجيه المشاعر الصوتية في المحركات الداعمة."),
            ("otomatik, IKISI, E1..KC2, DIREKT", "في عمود 'ses_secimi'", "رجل (E1-E2)، امرأة (K1-K2)، فتى (EC1-EC2)، فتاة (KC1-KC2)، أو مزدوج رجل+امرأة (IKISI)."),
        ],
    },
    "es": {
        "sheet": "Guia_Expresion_Voces",
        "rows": [
            ("Etiqueta / Código", "Dónde Escribir", "Función y Ejemplo"),
            ("[pause] / [pause 500ms] / [pause 1s]", "Entre palabras u oraciones", "Pausa respiratoria natural: Bienvenidos, [pause 450ms] comencemos la clase."),
            ("[emphasis]...[/emphasis]", "Alrededor de 3+ palabras clave", "Resalta la frase (+2 dB): Esta regla es [emphasis]muy importante para todos[/emphasis]."),
            ("[slow]...[/slow] / [fast]...[/fast]", "Alrededor de una frase", "Lectura pausada (0.84x) o ágil (1.16x): [slow]Avancemos paso a paso.[/slow]"),
            ("[spell]...[/spell]", "Alrededor de siglas", "Deletrea letra por letra: [spell]ONU[/spell]"),
            ("[[lectura fonética]]", "En lugar de la palabra", "Pronunciación exacta: [[Luma-Vox]] Studio"),
            ("Letra Suelta (A, Ñ, ض, بَ)", "Sola en la celda de texto", "Pronuncia el nombre de la letra del alfabeto."),
            ("otomatik, IKISI, E1..KC2, DIREKT", "En columna 'ses_secimi'", "Hombre (E1-E2), Mujer (K1-K2), Niño (EC1-EC2), Niña (KC1-KC2) o Doble (IKISI)."),
        ],
    },
    "fa": {
        "sheet": "راهنمای_بیان_و_صدا",
        "rows": [
            ("برچسب / کد صدا", "محل نوشتن", "کاربرد و نمونه"),
            ("[pause] / [pause 500ms] / [pause 1s]", "میان واژه‌ها یا جملات", "مکث تنفسی طبیعی: سلام و درود، [pause 450ms] خوش آمدید."),
            ("[emphasis]...[/emphasis]", "پیرامون عبارت مهم (۳+ واژه)", "تأکید معنایی (+2 dB): این نکته [emphasis]برای همه دانش‌آموزان مهم است[/emphasis]."),
            ("[slow]...[/slow] / [fast]...[/fast]", "پیرامون عبارت", "شمرده‌خوانی (0.84x) یا تندخوانی: [slow]گام‌به‌گام پیش برویم.[/slow]"),
            ("[[تلفظ سفارشی]]", "به‌جای واژه", "تلفظ دقیق آوایی: استودیو [[لوما-واکس]]"),
            ("تک‌حرف الفبا (گ، چ، ض، بَ)", "به‌تنهایی در سلول متن", "خوانش نام حرف الفبا (حالت تک‌واژه توصیه می‌شود)."),
            ("otomatik, IKISI, E1..KC2, DIREKT", "در ستون 'ses_secimi'", "مرد (E1-E2)، زن (K1-K2)، پسر (EC1-EC2)، دختر (KC1-KC2) یا دوگانه (IKISI)."),
        ],
    },
}


class OrnekSablonOlusturucu:
    ORNEK_VERILER: Dict[str, List[Dict[str, Any]]] = {
        "tek_kelime": [
            {"id": "kelime_0001", "arapca": "كِتَابٌ", "turkce": "Kitap", "kelime_turu": "isim", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "kelime_0002", "arapca": "مَدْرَسَةٌ", "turkce": "Okul", "kelime_turu": "isim", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "kelime_0003", "arapca": "مُعَلِّمٌ", "turkce": "Öğretmen", "kelime_turu": "isim", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "kelime_0004", "arapca": "مَكْتَبَةٌ", "turkce": "Kütüphane", "kelime_turu": "isim", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "kelime_0005", "arapca": "يَكْتُبُ", "turkce": "Yazıyor", "kelime_turu": "fiil", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "kelime_0006", "arapca": "يَقْرَأُ", "turkce": "Okuyor", "kelime_turu": "fiil", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "harf_0007", "arapca": "ض", "turkce": "Elifbâ • Dâd harfi", "kelime_turu": "isim", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "harf_0008", "arapca": "بَ", "turkce": "Hareke • Fethalı Bâ", "kelime_turu": "isim", "ses_secimi": "K1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {
                "id": "cumle_0001",
                "arapca": "اَلْعِلْمُ نَافِعٌ وَالْجَهْلُ ضَارٌّ.",
                "turkce": "İlim faydalıdır, cehalet zararlıdır.",
                "ses_secimi": "IKISI",
                "ses_dosyasi": "",
            },
            {
                "id": "cumle_0002",
                "arapca": "أُمِّي مُعَلِّمَةٌ نَشِيطَةٌ تُحِبُّ عَمَلَهَا كَثِيرًا.",
                "turkce": "Annem işini çok seven çalışkan bir öğretmendir.",
                "ses_secimi": "K1",
                "ses_dosyasi": "",
            },
            {
                "id": "cumle_0003",
                "arapca": "بِدَايَةً لَا بُدَّ أَنْ تَعْلَمَ أَنَّ الْعَرَبَ عِنْدَهُمْ لُغَةٌ رَسْمِيَّةٌ وَهِيَ الْفَصِيحَةُ، وَتُسْتَخْدَمُ فِي الْأَوْرَاقِ الرَّسْمِيَّةِ.",
                "turkce": "Başlangıç olarak bilmelisin ki Arapların resmi bir dili vardır, o da Fasih Arapçadır ve resmi belgelerde kullanılır.",
                "ses_secimi": "E1",
                "ses_dosyasi": "",
            },
            {
                "id": "cumle_0004",
                "arapca": "هَلْ قَرَأْتَ هَذَا الْكِتَابَ الْجَدِيدَ يَا أَحْمَدُ؟",
                "turkce": "Bu yeni kitabı okudun mu Ahmet?",
                "ses_secimi": "E2",
                "ses_dosyasi": "",
            },
            {
                "id": "cumle_0005",
                "arapca": "ذَهَبَ الطُّلَّابُ فِي الصَّبَاحِ الْبَاكِرِ، [pause 350ms] إِلَى [emphasis]الْمَكْتَبَةِ الْعِلْمِيَّةِ الْكَبِيرَةِ[/emphasis].",
                "turkce": "Öğrenciler sabah erkenden büyük kütüphaneye gittiler.",
                "ses_secimi": "IKISI",
                "ses_dosyasi": "",
            },
        ],
        "atasozu": [
            {
                "id": "ata_0001",
                "arapca": "مَنْ جَدَّ وَجَدَ، وَمَنْ زَرَعَ حَصَدَ.",
                "turkce": "Çalışan kazanır, eken biçer.",
                "ses_secimi": "IKISI",
                "ses_dosyasi": "",
            },
            {
                "id": "ata_0002",
                "arapca": "اَلْعِلْمُ فِي الصِّغَرِ كَالنَّقْشِ عَلَى الْحَجَرِ.",
                "turkce": "Küçükken öğrenilen ilim taşa kazınan yazı gibidir.",
                "ses_secimi": "E1",
                "ses_dosyasi": "",
            },
            {
                "id": "ata_0003",
                "arapca": "إِذَا كَانَ الْكَلَامُ مِنْ فِضَّةٍ فَالسُّكُوتُ مِنْ ذَهَبٍ.",
                "turkce": "Söz gümüşse sükût altındır.",
                "ses_secimi": "K1",
                "ses_dosyasi": "",
            },
            {
                "id": "ata_0004",
                "arapca": "اَلْوَقْتُ كَالسَّيْفِ إِنْ لَمْ تَقْطَعْهُ قَطَعَكَ.",
                "turkce": "Vakit kılıç gibidir, sen onu kesmezsen o seni keser.",
                "ses_secimi": "E2",
                "ses_dosyasi": "",
            },
        ],
        "diyalog": [
            {
                "id": f"{g['id']}_satir_{s['sira']:02d}",
                "grup_id": g["id"],
                "sira": s["sira"],
                "konusmaci": s["konusmaci"],
                "cinsiyet": s["cinsiyet"],
                "arapca": s["arapca"],
                "turkce": s["turkce"],
                "ses_secimi": "otomatik",
                "ses_dosyasi": "",
            }
            for g in ORNEK_COKLU_DIYALOGLAR_JSON
            for s in g["satirlar"]
        ],
        "uzun_metin": [
            {
                "id": f"{m['id']}_satir_{s['sira']:02d}",
                "grup_id": m["id"],
                "sira": s["sira"],
                "arapca": s["arapca"],
                "turkce": m["baslik_tr"],
                "ses_secimi": "E1",
                "ses_dosyasi": "",
            }
            for m in ORNEK_COKLU_METINLER_JSON
            for s in m["satirlar"]
        ],
    }

    @classmethod
    def sablon_kaydet(cls, mod_kodu: str, hedef_yol: str | Path, dil_kodu: str = "ar") -> str:
        from core.language_phonetics import sentez_dili_rtl_mi
        from core.multilingual_datasets import (
            get_batch_examples_for_lang,
            get_dialogues_for_lang,
            get_passages_for_lang,
        )

        dil = str(dil_kodu or "ar").strip().lower()
        rtl_mi = sentez_dili_rtl_mi(dil)
        hedef = Path(hedef_yol).resolve()
        hedef.parent.mkdir(parents=True, exist_ok=True)
        ornekler = get_batch_examples_for_lang(dil, mod_kodu, cls.ORNEK_VERILER)
        uzanti = hedef.suffix.lower()

        if uzanti == ".json":
            if mod_kodu == "diyalog":
                json_veri = get_dialogues_for_lang(dil, ORNEK_COKLU_DIYALOGLAR_JSON)
            elif mod_kodu == "uzun_metin":
                json_veri = get_passages_for_lang(dil, ORNEK_COKLU_METINLER_JSON)
            else:
                json_veri = ornekler
            with open(hedef, "w", encoding="utf-8") as f:
                json.dump(json_veri, f, ensure_ascii=False, indent=2)
            return str(hedef)

        if uzanti == ".txt":
            with open(hedef, "w", encoding="utf-8") as f:
                for k in ornekler:
                    satir_m = k.get("metin") or k.get("arapca") or ""
                    if satir_m:
                        f.write(f"{satir_m}\n")
            return str(hedef)

        if uzanti == ".csv":
            alanlar = list(ornekler[0].keys())
            with open(hedef, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=alanlar, delimiter=";")
                writer.writeheader()
                for k in ornekler:
                    writer.writerow(k)
            return str(hedef)

        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.worksheet.datavalidation import DataValidation

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"LumaVox_{dil}_{mod_kodu}"[:31]

        alanlar = list(ornekler[0].keys())
        ws.append(alanlar)

        baslik_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        baslik_font = Font(name="Segoe UI", size=11, bold=True, color="38BDF8")

        for col_idx in range(1, len(alanlar) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = baslik_fill
            cell.font = baslik_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        if rtl_mi:
            ws.sheet_view.rightToLeft = True
        rtl_font = Font(name=("Tahoma" if dil == "fa" else "Traditional Arabic"), size=(13 if dil == "fa" else 16))
        normal_font = Font(name="Segoe UI", size=11)

        for r_idx, kayit in enumerate(ornekler, start=2):
            for c_idx, alan in enumerate(alanlar, start=1):
                deger = kayit.get(alan, "")
                hucre = ws.cell(row=r_idx, column=c_idx, value=deger)
                if alan in ("arapca", "metin") and rtl_mi:
                    hucre.font = rtl_font
                    hucre.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    hucre.font = normal_font
                    hucre.alignment = Alignment(horizontal="left", vertical="center")

        if "ses_secimi" in alanlar:
            ses_col_idx = alanlar.index("ses_secimi") + 1
            col_harf = openpyxl.utils.get_column_letter(ses_col_idx)
            dv = DataValidation(
                type="list",
                formula1='"otomatik,IKISI,E1,E2,K1,K2,EC1,EC2,KC1,KC2,DIREKT"',
                allow_blank=True,
            )
            ws.add_data_validation(dv)
            dv.add(f"{col_harf}2:{col_harf}500")

        for col in ws.columns:
            en_uzun = max(len(str(cell.value or "")) for cell in col)
            harf = openpyxl.utils.get_column_letter(col[0].column)
            ws.column_dimensions[harf].width = max(16, min(55, en_uzun + 6))

        _rehber_paket = EXCEL_REHBER_VERILERI.get(dil, EXCEL_REHBER_VERILERI["en"])
        ws_rehber = wb.create_sheet(title=str(_rehber_paket["sheet"])[:31])
        if rtl_mi:
            ws_rehber.sheet_view.rightToLeft = True
        rehber_satirlar = _rehber_paket["rows"]
        for r_i, (s1, s2, s3) in enumerate(rehber_satirlar, start=1):
            ws_rehber.append([s1, s2, s3])
            for c_i in range(1, 4):
                hc = ws_rehber.cell(row=r_i, column=c_i)
                if r_i == 1:
                    hc.fill = baslik_fill
                    hc.font = baslik_font
                else:
                    hc.font = normal_font
        ws_rehber.column_dimensions["A"].width = 36
        ws_rehber.column_dimensions["B"].width = 36
        ws_rehber.column_dimensions["C"].width = 72

        wb.save(str(hedef))
        return str(hedef)


# ==============================================================================
# 4. VERİ İÇE AKTARICI (JSON, CSV, EXCEL .XLSX, TXT — ÖZEL SES DOSYASI ADI DESTEKLİ)
# ==============================================================================
class VeriIceAktarici:
    @classmethod
    def dosyadan_yukle(
        cls, dosya_yolu: str | Path, varsayilan_mod: str = "cumle"
    ) -> Tuple[List[Dict[str, Any]], str]:
        yol = Path(dosya_yolu).resolve()
        if not yol.exists():
            raise FileNotFoundError(f"Veri dosyası bulunamadı: {yol}")

        uzanti = yol.suffix.lower()
        algilanan_mod = cls._dosya_adindan_mod_tahmin_et(yol.stem, varsayilan_mod)

        if uzanti == ".json":
            return cls._json_yukle(yol, algilanan_mod)
        if uzanti == ".csv":
            return cls._csv_yukle(yol, algilanan_mod)
        if uzanti == ".xlsx":
            return cls._excel_yukle(yol, algilanan_mod)
        if uzanti == ".xls":
            raise ValueError(
                "Eski '.xls' formatı yerine lütfen dosyayı modern Excel '.xlsx' veya '.csv' olarak kaydedip yükleyin."
            )
        if uzanti == ".txt":
            return cls._txt_yukle(yol, algilanan_mod)

        raise ValueError(f"Desteklenmeyen dosya uzantısı: {uzanti}")

    @staticmethod
    def _dosya_adindan_mod_tahmin_et(dosya_stem: str, varsayilan: str) -> str:
        ad = tr_kucult(dosya_stem)
        if any(k in ad for k in ["kelime", "sozluk", "sözlük", "vocab", "word", "palabra", "mot", "wort"]):
            return "tek_kelime"
        if any(k in ad for k in ["atasoz", "atasöz", "hikmet", "vecize", "proverb", "refran", "sprichwort"]):
            return "atasozu"
        if any(k in ad for k in ["diyalog", "dialogue", "dialog", "dialogo", "konusma", "konuşma"]):
            return "diyalog"
        if any(k in ad for k in ["metin", "paragraf", "hikaye", "okuma", "passage", "lectura", "texte", "lesetext"]):
            return "uzun_metin"
        if any(k in ad for k in ["cumle", "cümle", "sentence", "oracion", "phrase", "satz"]):
            return "cumle"
        return varsayilan

    @classmethod
    def _json_yukle(cls, yol: Path, varsayilan_mod: str) -> Tuple[List[Dict[str, Any]], str]:
        with open(yol, "r", encoding="utf-8-sig") as f:
            veri = json.load(f)

        if isinstance(veri, dict):
            for anahtar in ("kelimeler", "cumleler", "atasozleri", "diyaloglar", "metinler", "items", "data", "kayitlar"):
                if anahtar in veri and isinstance(veri[anahtar], list):
                    veri = veri[anahtar]
                    break
            else:
                veri = [veri]

        if not isinstance(veri, list):
            raise ValueError("JSON dosyası geçerli bir kayıt listesi içermiyor.")

        sozluk_listesi = [x for x in veri if isinstance(x, dict)]
        if not sozluk_listesi:
            raise ValueError("JSON dosyasında seslendirilecek nesne (sözlük) kaydı bulunamadı.")

        if "satirlar" in sozluk_listesi[0] and isinstance(sozluk_listesi[0]["satirlar"], list):
            duz_liste: List[Dict[str, Any]] = []
            ilk_satir = sozluk_listesi[0]["satirlar"][0] if sozluk_listesi[0]["satirlar"] else {}
            mod_kodu = "diyalog" if (isinstance(ilk_satir, dict) and "konusmaci" in ilk_satir) else "uzun_metin"

            for g_idx, grup in enumerate(sozluk_listesi, start=1):
                grup_id = guvenli_kimlik_temizle(grup.get("id", f"{mod_kodu}_{g_idx:03d}"))
                baslik = str(grup.get("baslik_tr", "")).strip()
                for s_idx, satir in enumerate(grup.get("satirlar", []), start=1):
                    if not isinstance(satir, dict):
                        continue
                    arapca = str(satir.get("arapca") or satir.get("metin") or satir.get("text") or "").strip()
                    if not arapca:
                        continue
                    cins = str(satir.get("cinsiyet", "E")).strip().upper()
                    duz_liste.append({
                        "id": str(satir.get("id") or f"{grup_id}_satir_{s_idx:02d}"),
                        "grup_id": grup_id,
                        "sira": int(satir.get("sira", s_idx)),
                        "konusmaci": str(satir.get("konusmaci", "")).strip(),
                        "cinsiyet": cins,
                        "arapca": arapca,
                        "turkce": str(satir.get("turkce", baslik)).strip(),
                        "kelime_turu": "genel",
                        "referans_ses": str(satir.get("ses_secimi", satir.get("referans_ses", "otomatik"))),
                        "ses_dosyasi": str(satir.get("ses_dosyasi") or satir.get("dosya_adi") or satir.get("audio") or ""),
                        "ses_erkek": str(satir.get("ses_erkek") or satir.get("erkek_dosya") or ""),
                        "ses_kadin": str(satir.get("ses_kadin") or satir.get("kadin_dosya") or ""),
                        "mod": mod_kodu,
                    })
            return cls._duz_sozluk_listesini_normallestir(duz_liste, mod_kodu), mod_kodu

        return cls._duz_sozluk_listesini_normallestir(sozluk_listesi, varsayilan_mod), varsayilan_mod

    @classmethod
    def _csv_yukle(cls, yol: Path, varsayilan_mod: str) -> Tuple[List[Dict[str, Any]], str]:
        with open(yol, "r", encoding="utf-8-sig", newline="") as f:
            ornek_metin = f.read(4096)
            f.seek(0)
            ayrac = ";" if ornek_metin.count(";") >= ornek_metin.count(",") else ","

            reader = csv.reader(f, delimiter=ayrac, quotechar='"')
            tum_satirlar = [[h.strip() for h in r] for r in reader if any(h.strip() for h in r)]

        if not tum_satirlar:
            return [], varsayilan_mod

        ilk = [k.lower() for k in tum_satirlar[0]]
        baslik_var = any(
            k in ilk
            for k in ("id", "arapca", "arabic", "metin", "text", "kelime", "turkce", "anlam", "not", "ses_dosyasi", "dosya_adi")
        )

        ham_kayitlar: List[Dict[str, Any]] = []
        if baslik_var:
            basliklar = ilk
            for r in tum_satirlar[1:]:
                sozluk = {basliklar[i]: (r[i] if i < len(r) else "") for i in range(len(basliklar))}
                ham_kayitlar.append(sozluk)
        else:
            for idx, r in enumerate(tum_satirlar, start=1):
                if len(r) >= 3 and re.search(r"[\u0600-\u06FF]", r[1]):
                    ham_kayitlar.append({"id": f"{varsayilan_mod}_{idx:04d}", "arapca": r[1], "turkce": r[2]})
                elif len(r) >= 2 and re.search(r"[\u0600-\u06FF]", r[0]):
                    ham_kayitlar.append({"id": f"{varsayilan_mod}_{idx:04d}", "arapca": r[0], "turkce": r[1]})
                else:
                    ham_kayitlar.append({"id": f"{varsayilan_mod}_{idx:04d}", "arapca": r[0], "turkce": ""})

        return cls._duz_sozluk_listesini_normallestir(ham_kayitlar, varsayilan_mod), varsayilan_mod

    @classmethod
    def _excel_yukle(cls, yol: Path, varsayilan_mod: str) -> Tuple[List[Dict[str, Any]], str]:
        import openpyxl

        wb = openpyxl.load_workbook(str(yol), read_only=True, data_only=True)
        try:
            ws = wb.active
            satirlar = list(ws.iter_rows(values_only=True))
            if not satirlar:
                return [], varsayilan_mod

            basliklar = [str(h or "").strip().lower() for h in satirlar[0]]
            ham_kayitlar: List[Dict[str, Any]] = []
            for r in satirlar[1:]:
                if not r or not any(r):
                    continue
                sozluk = {
                    basliklar[i]: (str(r[i]).strip() if (i < len(r) and r[i] is not None) else "")
                    for i in range(len(basliklar))
                }
                ham_kayitlar.append(sozluk)
            return cls._duz_sozluk_listesini_normallestir(ham_kayitlar, varsayilan_mod), varsayilan_mod
        finally:
            wb.close()

    @classmethod
    def _txt_yukle(cls, yol: Path, varsayilan_mod: str) -> Tuple[List[Dict[str, Any]], str]:
        with open(yol, "r", encoding="utf-8-sig") as f:
            satirlar = [s.strip() for s in f.read().splitlines() if s.strip()]
        varsayilan_grup = guvenli_kimlik_temizle(yol.stem) if varsayilan_mod in ("uzun_metin", "diyalog") else ""
        ham = [
            {"id": f"{varsayilan_mod}_{i:04d}", "grup_id": varsayilan_grup, "sira": i, "arapca": s, "turkce": ""}
            for i, s in enumerate(satirlar, start=1)
        ]
        return cls._duz_sozluk_listesini_normallestir(ham, varsayilan_mod), varsayilan_mod

    @classmethod
    def _duz_sozluk_listesini_normallestir(
        cls, ham_liste: List[Dict[str, Any]], mod_kodu: str
    ) -> List[Dict[str, Any]]:
        norm_liste: List[Dict[str, Any]] = []
        gorulen_idler: Dict[str, int] = {}

        for idx, k in enumerate(ham_liste, start=1):
            if not isinstance(k, dict):
                continue

            arapca = str(
                k.get("arapca")
                or k.get("arabic")
                or k.get("metin")
                or k.get("kelime")
                or k.get("text")
                or ""
            ).strip()
            if not arapca:
                continue
            # Kaynak dosyadaki 'تَمَامِاً' gibi çakışan hareke hatalarını ve 'اَل' yazımlarını yükleme anında temizle
            if re.search(r"[\u0600-\u06FF]", arapca) and not re.search(r"[پچژگک\u200c]", arapca):
                arapca = hareke_siralamasini_normallestir(arapca)

            turkce = str(
                k.get("turkce")
                or k.get("anlam")
                or k.get("anlami")
                or k.get("cevirisi")
                or k.get("translation")
                or k.get("not")
                or ""
            ).strip()

            ozel_tek_dosya = str(
                k.get("ses_dosyasi")
                or k.get("dosya_adi")
                or k.get("filename")
                or k.get("file_name")
                or k.get("audio")
                or k.get("ses_yolu")
                or k.get("hedef_dosya")
                or ""
            ).strip()

            ozel_erkek_dosya = str(
                k.get("ses_erkek")
                or k.get("erkek_dosya")
                or k.get("erkek_ses")
                or k.get("audio_male")
                or ""
            ).strip()

            ozel_kadin_dosya = str(
                k.get("ses_kadin")
                or k.get("kadin_dosya")
                or k.get("kadin_ses")
                or k.get("audio_female")
                or ""
            ).strip()

            varsayilan_id_adayi = Path(ozel_tek_dosya).stem if ozel_tek_dosya else f"{mod_kodu}_{idx:04d}"
            ham_id = str(k.get("id") or k.get("kod") or varsayilan_id_adayi).strip()
            temiz_id = guvenli_kimlik_temizle(ham_id, varsayilan=f"{mod_kodu}_{idx:04d}")
            if temiz_id in gorulen_idler:
                gorulen_idler[temiz_id] += 1
                temiz_id = f"{temiz_id}_{gorulen_idler[temiz_id]}"
            else:
                gorulen_idler[temiz_id] = 1

            kelime_turu = str(
                k.get("kelime_turu") or k.get("tur") or ("isim" if mod_kodu == "tek_kelime" else "genel")
            ).strip().lower()
            ref_secim = ses_secimi_kodunu_cozumle(
                str(k.get("referans_ses") or k.get("ses_secimi") or k.get("voice") or "otomatik")
            )
            grup_id = guvenli_kimlik_temizle(str(k.get("grup_id") or ""), varsayilan="")

            norm_liste.append({
                "id": temiz_id,
                "grup_id": grup_id,
                "sira": int(k.get("sira", idx)) if str(k.get("sira", idx)).isdigit() else idx,
                "konusmaci": str(k.get("konusmaci", "")).strip(),
                "cinsiyet": str(k.get("cinsiyet", "IKISI")).strip().upper(),
                "arapca": arapca,
                "akustik_metin": str(k.get("akustik_metin", "")).strip(),
                "kaynak_metin_ozeti": hashlib.sha1(arapca.encode("utf-8")).hexdigest()[:10],
                "turkce": turkce,
                "kelime_turu": kelime_turu,
                "referans_ses": ref_secim,
                "ses_dosyasi": ozel_tek_dosya,
                "ses_erkek": ozel_erkek_dosya,
                "ses_kadin": ozel_kadin_dosya,
                "mod": str(k.get("mod", mod_kodu)),
            })

        return norm_liste

    @staticmethod
    def kuyrugu_disa_aktar(kayitlar: List[Dict[str, Any]], hedef_yol: str | Path) -> str:
        """Tablodaki güncel ve harekelenmiş kayıt listesini .json veya .xlsx olarak kaydeder."""
        yol = Path(hedef_yol)
        yol.parent.mkdir(parents=True, exist_ok=True)
        uzanti = yol.suffix.lower()

        temiz_liste = []
        for idx, k in enumerate(kayitlar, start=1):
            temiz_liste.append({
                "sira": idx,
                "id": str(k.get("id", f"kayit_{idx:04d}")),
                "arapca": str(k.get("arapca", "")),
                "akustik_metin": str(k.get("akustik_metin", "")),
                "turkce": str(k.get("turkce", "")),
                "kelime_turu": str(k.get("kelime_turu", "genel")),
                "referans_ses": str(k.get("referans_ses", "otomatik")),
                "ses_dosyasi": str(k.get("ses_dosyasi", "")),
                "ses_erkek": str(k.get("ses_erkek", "")),
                "ses_kadin": str(k.get("ses_kadin", "")),
            })

        if uzanti == ".json":
            with open(yol, "w", encoding="utf-8") as f:
                json.dump(temiz_liste, f, ensure_ascii=False, indent=2)
            return str(yol)

        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Seslendirme_Kuyrugu"
        basliklar = [
            "sira", "id", "arapca", "akustik_metin", "turkce",
            "kelime_turu", "referans_ses", "ses_dosyasi", "ses_erkek", "ses_kadin"
        ]
        ws.append(basliklar)
        for satir in temiz_liste:
            ws.append([satir.get(b, "") for b in basliklar])
        wb.save(str(yol))
        return str(yol)
        
# ==============================================================================
# 5. İÇERİK-ADRESLİ CHECKPOINT V2 YÖNETİCİSİ (SQLITE WAL + PARMAK İZİ DOĞRULAMA)
# ==============================================================================
class CheckpointYoneticisi:
    def __init__(self, db_yolu: Optional[Path] = None):
        self.db_yolu = db_yolu or (PROJECT_ROOT / "config" / "studyo_checkpoints.db")
        self.db_yolu.parent.mkdir(parents=True, exist_ok=True)
        self._tabloyu_hazirla()

    def _baglanti_ac(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_yolu), timeout=15.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _tabloyu_hazirla(self) -> None:
        with closing(self._baglanti_ac()) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tamamlanan_satirlar_v2 (
                    job_hash TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    parmak_izi TEXT NOT NULL,
                    durum TEXT NOT NULL,
                    erkek_yol TEXT,
                    kadin_yol TEXT,
                    hata_mesaji TEXT,
                    guncelleme_zamani REAL,
                    PRIMARY KEY (job_hash, item_id)
                )
            """)
            conn.commit()

    def eski_isleri_temizle(self, gun: int = 30) -> None:
        """Veritabanının sınırsız büyümesini önlemek için 30 günden eski kayıtları temizler."""
        try:
            esik_zaman = time.time() - (max(1, int(gun)) * 86400)
            with closing(self._baglanti_ac()) as conn:
                conn.execute(
                    "DELETE FROM tamamlanan_satirlar_v2 WHERE guncelleme_zamani IS NOT NULL AND guncelleme_zamani < ?",
                    (esik_zaman,),
                )
                conn.commit()
        except Exception as e:
            print(f"⚠️ Eski checkpoint temizlik uyarısı: {e}")

    @staticmethod
    def is_ozeti_olustur(
        kaynak_dosya_adi: str,
        mod_kodu: str,
        kayit_sayisi: int,
        motor_tipi: str = "SPARK_ARABIC",
        erkek_ref: str = "ref_erkek_1",
        kadin_ref: str = "ref_kadin_1",
        cift_uretim: bool = True,
        sentez_dili: str = "ar",
        ayar_imzasi: str = "",
    ) -> str:
        temiz_kaynak = os.path.basename(str(kaynak_dosya_adi or "liste"))
        ham = f"{temiz_kaynak}|{mod_kodu}|{kayit_sayisi}|{motor_tipi}|{erkek_ref}|{kadin_ref}|{int(cift_uretim)}|{sentez_dili}|{ayar_imzasi}|v2"
        return hashlib.sha1(ham.encode("utf-8")).hexdigest()[:20]

    @staticmethod
    def satir_parmak_izi_olustur(
        arapca: str,
        akustik: str,
        motor_tipi: str,
        ref_bilgisi: str,
        uzanti: str,
        ek_parametreler: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Satırın metin, motor, referans ses ve sentez/DSP parametrelerini kapsayan
        deterministik parmak izini oluşturur.
        """
        def _sayilari_normallestir(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {k: _sayilari_normallestir(v) for k, v in obj.items()}
            if isinstance(obj, (list, tuple)):
                return [_sayilari_normallestir(x) for x in obj]
            if isinstance(obj, int) and not isinstance(obj, bool):
                return float(obj)
            return obj

        ek_str = ""
        if ek_parametreler:
            try:
                norm_ek = _sayilari_normallestir(ek_parametreler)
                ek_str = "|" + json.dumps(norm_ek, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            except Exception:
                ek_str = ""
        veri = f"{arapca.strip()}|{akustik.strip()}|{motor_tipi}|{ref_bilgisi}|{uzanti.lower()}{ek_str}"
        return hashlib.sha256(veri.encode("utf-8")).hexdigest()[:16]

    def tamamlananlari_getir(self, job_hash: str) -> Dict[str, Dict[str, Any]]:
        sonuc: Dict[str, Dict[str, Any]] = {}
        try:
            with closing(self._baglanti_ac()) as conn:
                cur = conn.execute(
                    "SELECT item_id, parmak_izi, erkek_yol, kadin_yol FROM tamamlanan_satirlar_v2 "
                    "WHERE job_hash = ? AND durum = 'tamamlandi'",
                    (job_hash,),
                )
                for item_id, parmak_izi, e_yol, k_yol in cur.fetchall():
                    sonuc[str(item_id)] = {
                        "parmak_izi": str(parmak_izi or ""),
                        "erkek_yol": str(e_yol or ""),
                        "kadin_yol": str(k_yol or ""),
                    }
        except Exception as e:
            print(f"⚠️ Checkpoint okuma uyarısı: {e}")
        return sonuc

    def kayit_guncelle(
        self,
        job_hash: str,
        item_id: str,
        parmak_izi: str,
        durum: str,
        erkek_yol: str = "",
        kadin_yol: str = "",
        hata_mesaji: str = "",
    ) -> None:
        try:
            with closing(self._baglanti_ac()) as conn:
                conn.execute(
                    """
                    INSERT INTO tamamlanan_satirlar_v2
                        (job_hash, item_id, parmak_izi, durum, erkek_yol, kadin_yol, hata_mesaji, guncelleme_zamani)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(job_hash, item_id) DO UPDATE SET
                        parmak_izi=excluded.parmak_izi,
                        durum=excluded.durum,
                        erkek_yol=excluded.erkek_yol,
                        kadin_yol=excluded.kadin_yol,
                        hata_mesaji=excluded.hata_mesaji,
                        guncelleme_zamani=excluded.guncelleme_zamani
                    """,
                    (job_hash, item_id, parmak_izi, durum, erkek_yol, kadin_yol, hata_mesaji, time.time()),
                )
                conn.commit()
        except Exception as e:
            print(f"⚠️ Checkpoint yazma uyarısı: {e}")

    def is_gecmisini_temizle(self, job_hash: str) -> None:
        try:
            with closing(self._baglanti_ac()) as conn:
                conn.execute("DELETE FROM tamamlanan_satirlar_v2 WHERE job_hash = ?", (job_hash,))
                conn.commit()
        except Exception as e:
            print(f"⚠️ Checkpoint temizleme uyarısı: {e}")
            
    def satir_kaydini_sil(self, job_hash: str, item_id: str) -> None:
        """Bozuk/cızırtılı tespit edilen tek bir satırın veya grubun Checkpoint kaydını siler."""
        try:
            with closing(self._baglanti_ac()) as conn:
                conn.execute(
                    "DELETE FROM tamamlanan_satirlar_v2 WHERE job_hash = ? AND (item_id = ? OR item_id LIKE ?)",
                    (str(job_hash), str(item_id), f"{item_id}%"),
                )
                conn.commit()
        except Exception as e:
            print(f"⚠️ Checkpoint satır silme uyarısı: {e}")     
   


# ==============================================================================
# 6. TOPLU SESLENDİRME ARKA PLAN İŞÇİSİ (ÖZEL DOSYA ADI & GRUP İÇİ BİRLEŞTİRME)
# ==============================================================================
class StudyoBatchWorker(QThread):
    ilerleme_sinyali = Signal(int, int, str)
    satir_durum_sinyali = Signal(int, str, str, str, str)
    log_sinyali = Signal(str)
    hata_sinyali = Signal(str)
    tamamlandi_sinyali = Signal(dict)

    def __init__(
        self,
        motor: MuallimunStudyoSesMotoru,
        config_manager: ConfigManager,
        kayitlar: List[Dict[str, Any]],
        mod_kodu: str,
        cikti_kok_klasor: str | Path,
        cift_uretim_erkek_kadin: bool = True,
        secilen_erkek_ref_id: str = "ref_erkek_1",
        secilen_kadin_ref_id: str = "ref_kadin_1",
        secilen_duygu_tonu: str = "otomatik",
        mevcut_sesleri_atla: bool = True,
        kaynak_dosya_adi: str = "arayuz_listesi",
        sadece_secili_indisler: Optional[List[int]] = None,
        zorunlu_motor_tipi: Optional[str] = None,
        gruplari_birlestir: bool = True,
        ana_pencere: Optional[Any] = None,
    ):
        super().__init__()
        self.motor = motor
        self.ana_pencere = ana_pencere
        self.config_manager = config_manager
        self.kayitlar = kayitlar
        self.mod_kodu = mod_kodu
        self.cikti_kok_klasor = Path(cikti_kok_klasor).resolve()
        self.cift_uretim_erkek_kadin = cift_uretim_erkek_kadin
        self.secilen_erkek_ref_id = secilen_erkek_ref_id
        self.secilen_kadin_ref_id = secilen_kadin_ref_id
        self.secilen_duygu_tonu = secilen_duygu_tonu
        self.mevcut_sesleri_atla = mevcut_sesleri_atla
        self.kaynak_dosya_adi = kaynak_dosya_adi
        self.sadece_secili_indisler = set(sadece_secili_indisler) if sadece_secili_indisler is not None else None
        self.zorunlu_motor_tipi = zorunlu_motor_tipi or (self.motor.motor_tipi if self.motor is not None else "SPARK_ARABIC")
        self.gruplari_birlestir = bool(gruplari_birlestir)

        self.cancel_token = CancelToken()
        self._durdur_istegi = False
        self._duraklat_istegi = False
        
        self._mola_atla_istegi = False
        self._aktif_uretilen_satir_sayaci = 0

    def duraklat(self) -> None:
        self._duraklat_istegi = True

    def devam_et(self) -> None:
        self._duraklat_istegi = False
        self._mola_atla_istegi = True

    def mola_atla(self) -> None:
        """Aktif termal veya periyodik soğutma molasını anında sonlandırıp üretime devam eder."""
        self._mola_atla_istegi = True

    def durdur(self) -> None:
        self._durdur_istegi = True
        self._duraklat_istegi = False
        self._mola_atla_istegi = True
        self.cancel_token.cancel()
        
    def _termal_ve_periyodik_mola_kontrolu(self, tamamlanan: int, toplam: int) -> None:
        """
        1. Her 25 aktif üretimde bir VRAM önbelleğini temizler.
        2. GPU sıcaklığı 75°C'ye ulaştıysa 62°C'ye düşene kadar (maks 180 sn) soğutma molası verir.
        3. Her 40 aktif satırda bir 60 saniye periyodik GPU dinlendirme molası uygular.
        """
        if self._durdur_istegi or self.cancel_token.is_cancelled:
            return

        # Periyodik VRAM temizliği (Her 25 aktif üretimde bir)
        if self._aktif_uretilen_satir_sayaci > 0 and (self._aktif_uretilen_satir_sayaci % 25 == 0):
            import gc
            import torch
            gc.collect()
            if torch.cuda.is_available():
                try:
                    torch.cuda.empty_cache()
                except Exception:
                    pass

        if self.zorunlu_motor_tipi == "FAST_DIRECT_TTS":
            return

        termal = self.config_manager.termal_ayarlari_getir()
        if not termal.get("aktif", True):
            return

        duraklat_c = int(termal.get("duraklat_derece", 75))
        devam_c = int(termal.get("devam_derece", 62))
        mola_aralik = int(termal.get("mola_satir_araligi", 40))
        mola_sure_sn = int(termal.get("mola_suresi_sn", 60))
        yuzde = min(99, max(1, int(round((tamamlanan / float(max(1, toplam))) * 100))))

        # 1. CANLI GPU SICAKLIK KALKANI (75°C Duraklat -> 62°C Devam Et)
        anlik_c = gpu_sicakligi_oku()
        if anlik_c is not None and anlik_c >= duraklat_c:
            import torch
            if torch.cuda.is_available():
                try:
                    torch.cuda.empty_cache()
                except Exception:
                    pass
            self._mola_atla_istegi = False
            maks_bekleme = 180
            for gecen in range(maks_bekleme):
                if self._durdur_istegi or self.cancel_token.is_cancelled or self._mola_atla_istegi:
                    break
                if gecen % 2 == 0:
                    anlik_c = gpu_sicakligi_oku() or devam_c
                if anlik_c <= devam_c or (gecen >= 120 and anlik_c <= devam_c + 6):
                    break
                kalan = maks_bekleme - gecen
                self.ilerleme_sinyali.emit(
                    tamamlanan,
                    toplam,
                    f"%{yuzde} — 🌡️ GPU Termal Koruma: {anlik_c}°C -> {devam_c}°C soğutuluyor ({kalan} sn)...",
                )
                time.sleep(1.0)
            self._mola_atla_istegi = False
            return

        # 2. PERİYODİK DİNLENDİRME MOLASI (Her 40 aktif satırda 60 saniye)
        if mola_aralik > 0 and self._aktif_uretilen_satir_sayaci > 0 and (self._aktif_uretilen_satir_sayaci % mola_aralik == 0):
            import torch
            if torch.cuda.is_available():
                try:
                    torch.cuda.empty_cache()
                except Exception:
                    pass
            self._mola_atla_istegi = False
            for kalan in range(mola_sure_sn, 0, -1):
                if self._durdur_istegi or self.cancel_token.is_cancelled or self._mola_atla_istegi:
                    break
                sicaklik_ek = ""
                if kalan % 3 == 0 or kalan == mola_sure_sn:
                    okunan_c = gpu_sicakligi_oku()
                    if okunan_c is not None:
                        sicaklik_ek = f" [{okunan_c}°C]"
                self.ilerleme_sinyali.emit(
                    tamamlanan,
                    toplam,
                    f"%{yuzde} — ❄️ GPU Dinlendirme Molası ({self._aktif_uretilen_satir_sayaci}. satır){sicaklik_ek}: {kalan} sn...",
                )
                time.sleep(1.0)
            self._mola_atla_istegi = False

    def _uretim_raporu_kaydet(self, ozet: Dict[str, Any], hatali_kayitlar: List[str]) -> None:
        """Toplu üretim sonunda (özellikle gece PC kapatma senaryosu için) kalıcı özet rapor yazar."""
        try:
            hedef_klasor = Path(self.cikti_kok_klasor)
            hedef_klasor.mkdir(parents=True, exist_ok=True)
            rapor_yolu = hedef_klasor / "son_uretim_raporu.txt"
            tarih_str = time.strftime("%Y-%m-%d %H:%M:%S")
            satirlar = [
                "====================================================================",
                f"LUMAVOX STUDIO — TOPLU ÜRETİM RAPORU ({tarih_str})",
                "====================================================================",
                f"Kaynak Liste      : {self.kaynak_dosya_adi}",
                f"İçerik Modu       : {self.mod_kodu}",
                f"Ses Motoru        : {self.zorunlu_motor_tipi or 'SPARK_ARABIC'}",
                f"Toplam Hedef      : {ozet.get('toplam', 0)}",
                f"Başarılı Üretilen : {ozet.get('basarili', 0)}",
                f"Atlanan (Mevcut)  : {ozet.get('atlanan', 0)}",
                f"Hatalı / Red      : {ozet.get('hatali', 0)}",
                f"Birleşen Grup     : {ozet.get('birlestirilen_grup', 0)}",
                f"Toplam Süre       : {ozet.get('gecen_saniye', 0)} saniye",
                f"Durum             : {'Durduruldu' if ozet.get('durduruldu_mu') else 'Tamamlandı'}",
            ]
            if hatali_kayitlar:
                satirlar.append("\n--- HATALI / CIZIRTI NEDENİYLE REDDEDİLEN SATIRLAR ---")
                satirlar.extend(hatali_kayitlar[:200])
            satirlar.append("====================================================================\n")
            with open(rapor_yolu, "w", encoding="utf-8") as f:
                f.write("\n".join(satirlar))
        except Exception as e:
            print(f"⚠️ Üretim raporu yazma uyarısı: {e}")

    def _deterministik_konusmaci_sesi_sec(self, grup_id: str, konusmaci: str, cinsiyet: str) -> str:
        hedef_kat = rol_tahmin_et(konusmaci, cinsiyet)
        cins = "K" if str(cinsiyet or "E").upper().startswith("K") else "E"
        adaylar = [
            v["id"] for v in self.config_manager.voice_pool
            if v.get("kategori") == hedef_kat
        ]
        if not adaylar:
            adaylar = [
                v["id"] for v in self.config_manager.voice_pool
                if v.get("cinsiyet") == cins
            ]
        if not adaylar:
            return self.secilen_kadin_ref_id if cins == "K" else self.secilen_erkek_ref_id

        imza = f"{grup_id}|{tr_kucult(konusmaci)}|{cins}"
        secim_idx = int(hashlib.sha1(imza.encode("utf-8")).hexdigest()[:8], 16) % len(adaylar)
        return adaylar[secim_idx]

    def _referans_ses_imzasi_olustur(self, ref_id: str) -> str:
        """Referans ses dosyasının sürümünü ve prompt metnini Checkpoint parmak izine dahil eder."""
        temiz_id = str(ref_id or "").strip()
        try:
            yol = Path(self.config_manager.resolve_voice_path(temiz_id)).resolve()
            st = yol.stat()
            prompt = str(self.config_manager.get_voice_prompt_text(temiz_id) or "")
            p_hash = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:10]
            return f"{temiz_id}:{st.st_mtime_ns}:{st.st_size}:{p_hash}"
        except Exception:
            return temiz_id

    def _satir_hedef_yollarini_hesapla(
        self,
        mod_alt_klasor: Path,
        kayit: Dict[str, Any],
        item_id: str,
        grup_id: str,
        sira_no: int,
        uzanti: str,
        cift_uretim_mi: bool,
    ) -> Tuple[Path, Path]:
        ozel_tek = guvenli_goreli_dosya_yolu_temizle(str(kayit.get("ses_dosyasi", "")), uzanti)
        ozel_erkek = guvenli_goreli_dosya_yolu_temizle(str(kayit.get("ses_erkek", "")), uzanti)
        ozel_kadin = guvenli_goreli_dosya_yolu_temizle(str(kayit.get("ses_kadin", "")), uzanti)

        if cift_uretim_mi:
            erkek_on_ek = f"{grup_id}/erkek" if grup_id else "erkek"
            kadin_on_ek = f"{grup_id}/kadin" if grup_id else "kadin"
            if ozel_erkek:
                e_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, ozel_erkek)
            elif ozel_tek:
                e_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{erkek_on_ek}/{ozel_tek}")
            else:
                e_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{erkek_on_ek}/{item_id}{uzanti}")

            if ozel_kadin:
                k_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, ozel_kadin)
            elif ozel_tek:
                k_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{kadin_on_ek}/{ozel_tek}")
            else:
                k_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{kadin_on_ek}/{item_id}{uzanti}")

            return e_yol, k_yol

        if ozel_tek:
            hedef_goreli = f"{grup_id}/{ozel_tek}" if (grup_id and "/" not in ozel_tek) else ozel_tek
            tek_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, hedef_goreli)
        elif ozel_erkek:
            tek_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, ozel_erkek)
        elif ozel_kadin:
            tek_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, ozel_kadin)
        elif grup_id:
            tek_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{grup_id}/satir_{sira_no:02d}{uzanti}")
        else:
            tek_yol = guvenli_hedef_yol_cozumle(mod_alt_klasor, f"{item_id}{uzanti}")

        return tek_yol, Path("")

    def run(self) -> None:
        baslangic_zaman = time.time()
        toplam_hedef = len(self.sadece_secili_indisler) if self.sadece_secili_indisler is not None else len(self.kayitlar)
        basarili_sayac = 0
        atlanan_sayac = 0
        hatali_sayac = 0
        birlestirilen_grup_sayac = 0
        hatali_kayitlar_rapor: List[str] = []

        try:
            if self.motor is None and self.ana_pencere is not None:
                self.ilerleme_sinyali.emit(0, max(1, toplam_hedef), "%5 — ⏳ Ses motoru belleğe yükleniyor...")
                self.motor = self.ana_pencere.motoru_getir_veya_yukle(
                    log_fn=self.log_sinyali.emit,
                    zorunlu_motor_tipi=self.zorunlu_motor_tipi,
                )
            self.motor.durdur_istegi = False
            if self.zorunlu_motor_tipi and self.motor.motor_tipi != self.zorunlu_motor_tipi:
                self.motor.aktif_motoru_degistir(self.zorunlu_motor_tipi)

            preset = self.config_manager.get_preset(self.mod_kodu)
            tek_kelime_mi = bool(preset.get("tek_kelime_mi", self.mod_kodu == "tek_kelime"))
            uzanti = ".wav" if str(preset.get("varsayilan_format", "wav")).lower() == "wav" else ".mp3"
            min_tok_ovr = preset.get("min_tokens")
            max_tok_ovr = preset.get("max_tokens")

            cp = CheckpointYoneticisi()
            cp.eski_isleri_temizle(gun=30)
            _aktif_dil_j = str(self.config_manager.user_settings.get("sentez_dili", "ar"))
            _p_imza = json.dumps(self.config_manager.get_preset(self.mod_kodu), sort_keys=True, ensure_ascii=False)
            job_hash = cp.is_ozeti_olustur(
                kaynak_dosya_adi=self.kaynak_dosya_adi,
                mod_kodu=self.mod_kodu,
                kayit_sayisi=len(self.kayitlar),
                motor_tipi=self.motor.motor_tipi,
                erkek_ref=self.secilen_erkek_ref_id,
                kadin_ref=self.secilen_kadin_ref_id,
                cift_uretim=self.cift_uretim_erkek_kadin,
                sentez_dili=_aktif_dil_j,
                ayar_imzasi=hashlib.sha1(_p_imza.encode("utf-8")).hexdigest()[:10],
            )
            onceden_tamamlananlar = cp.tamamlananlari_getir(job_hash) if self.mevcut_sesleri_atla else {}

            mod_alt_klasor = guvenli_hedef_yol_cozumle(self.cikti_kok_klasor, self.mod_kodu)
            mod_alt_klasor.mkdir(parents=True, exist_ok=True)

            islenen_grup_idleri: Set[str] = set()
            grup_uretilen_dosyalar: Dict[str, List[str]] = {}
            islenen_sayac = 0

            for idx, kayit in enumerate(self.kayitlar):
                if self.sadece_secili_indisler is not None and idx not in self.sadece_secili_indisler:
                    continue

                while self._duraklat_istegi and not self._durdur_istegi and not self.cancel_token.is_cancelled:
                    time.sleep(0.15)

                if self._durdur_istegi or self.cancel_token.is_cancelled or self.motor.durdur_istegi:
                    self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", "", "", "")
                    break

                try:
                    item_id = guvenli_kimlik_temizle(kayit.get("id", f"satir_{idx + 1:04d}"))
                    grup_id = guvenli_kimlik_temizle(kayit.get("grup_id", ""), varsayilan="")
                    sira_no = int(kayit.get("sira", idx + 1)) if str(kayit.get("sira", idx + 1)).isdigit() else (idx + 1)
                    arapca = hareke_siralamasini_normallestir(
                        str(kayit.get("arapca", "")).replace("\u200f", "").replace("\u200e", "").strip()
                    )
                    if not arapca:
                        atlanan_sayac += 1
                        islenen_sayac += 1
                        yuzde_str = f"%{int(round((islenen_sayac / max(1, toplam_hedef)) * 100))}"
                        self.ilerleme_sinyali.emit(islenen_sayac, toplam_hedef, yuzde_str)
                        continue

                    ton_detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, self.secilen_duygu_tonu)
                    from core.language_phonetics import motor_duyarli_oransal_hiz
                    satir_hiz = motor_duyarli_oransal_hiz(ton_detay["hiz"], preset, str(self.config_manager.user_settings.get("sentez_dili", "ar")), self.motor.motor_tipi)
                    satir_temp = ton_detay["temp"]
                    satir_top_p = ton_detay["top_p"]
                    satir_top_k = ton_detay["top_k"]
                    dsp_ayar = ton_detay["dsp"]
                    hikmetli = ton_detay["hikmetli_durak"]
                    kelime_turu = str(kayit.get("kelime_turu", preset.get("kelime_turu", "genel")))

                    sentez_ek_kimlik = {
                        "hiz": satir_hiz,
                        "temp": satir_temp,
                        "top_p": satir_top_p,
                        "top_k": satir_top_k,
                        "duygu": self.secilen_duygu_tonu,
                        "dsp": dsp_ayar,
                        "min_tokens": min_tok_ovr,
                        "max_tokens": max_tok_ovr,
                        "kelime_turu": kelime_turu,
                        "hikmetli_durak": hikmetli,
                    }

                    arapca = hareke_siralamasini_normallestir(arapca)
                    akustik = arapca_akustik_metin_hazirla(
                        arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli
                    )
                    kayit["arapca"] = arapca
                    kayit["akustik_metin"] = akustik
                    kayit["kaynak_metin_ozeti"] = hashlib.sha1(arapca.encode("utf-8")).hexdigest()[:10]

                    satir_ref_secimi = ses_secimi_kodunu_cozumle(str(kayit.get("referans_ses", "otomatik")))

                    if satir_ref_secimi == "IKISI":
                        satir_cift_mi = True
                    elif satir_ref_secimi not in ("otomatik", ""):
                        satir_cift_mi = False
                    elif grup_id and self.mod_kodu in ("diyalog", "uzun_metin"):
                        satir_cift_mi = False
                    else:
                        satir_cift_mi = self.cift_uretim_erkek_kadin

                    if grup_id:
                        islenen_grup_idleri.add(grup_id)
                        if grup_id not in grup_uretilen_dosyalar:
                            grup_uretilen_dosyalar[grup_id] = []

                    def _satir_alt_ilerleme(p_yuzde: int, p_mesaj: str, etiket_onek: str = "", s_no: int = idx + 1, b_say: int = islenen_sayac):
                        if not self._durdur_istegi and not self.cancel_token.is_cancelled:
                            genel_yuzde = min(99, max(3, int(((b_say + (p_yuzde / 100.0)) / float(max(1, toplam_hedef))) * 100)))
                            onek = f"[Satır {s_no}{etiket_onek}] "
                            self.ilerleme_sinyali.emit(b_say, toplam_hedef, f"%{genel_yuzde} — {onek}{p_mesaj[:36]}")

                    if satir_cift_mi:
                        erkek_hedef, kadin_hedef = self._satir_hedef_yollarini_hesapla(
                            mod_alt_klasor, kayit, item_id, grup_id, sira_no, uzanti, cift_uretim_mi=True
                        )
                        erkek_hedef.parent.mkdir(parents=True, exist_ok=True)
                        kadin_hedef.parent.mkdir(parents=True, exist_ok=True)

                        parmak_izi = cp.satir_parmak_izi_olustur(
                            arapca,
                            akustik,
                            self.motor.motor_tipi,
                            f"{self._referans_ses_imzasi_olustur(self.secilen_erkek_ref_id)}+{self._referans_ses_imzasi_olustur(self.secilen_kadin_ref_id)}",
                            uzanti,
                            ek_parametreler=sentez_ek_kimlik,
                        )

                        erkek_var = erkek_hedef.exists() and erkek_hedef.stat().st_size > 1000
                        kadin_var = kadin_hedef.exists() and kadin_hedef.stat().st_size > 1000
                        cp_kayit = onceden_tamamlananlar.get(item_id)
                        parmak_izi_ayni = (cp_kayit is not None and cp_kayit.get("parmak_izi") == parmak_izi)

                        if self.mevcut_sesleri_atla and erkek_var and kadin_var and parmak_izi_ayni:
                            atlanan_sayac += 1
                            islenen_sayac += 1
                            self.satir_durum_sinyali.emit(
                                idx, "⏭️ Atlandı (Mevcut)", akustik, str(erkek_hedef), str(kadin_hedef)
                            )
                            yuzde_str = f"%{int(round((islenen_sayac / max(1, toplam_hedef)) * 100))}"
                            self.ilerleme_sinyali.emit(islenen_sayac, toplam_hedef, yuzde_str)
                            continue

                        self.satir_durum_sinyali.emit(idx, "🎙️ Çift Ses Üretiliyor...", akustik, "", "")
                        ref_kullan_e = (self.motor.motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA")) and not (self.motor.motor_tipi == "OMNIVOICE_DESIGN" and self.config_manager.is_builtin_voice(self.secilen_erkek_ref_id))
                        ref_kullan_k = (self.motor.motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA")) and not (self.motor.motor_tipi == "OMNIVOICE_DESIGN" and self.config_manager.is_builtin_voice(self.secilen_kadin_ref_id))

                        e_yol = str(self.config_manager.resolve_voice_path(self.secilen_erkek_ref_id))
                        e_metin = self.config_manager.get_voice_prompt_text(self.secilen_erkek_ref_id)
                        ok_e = self.motor.uret_ve_kaydet(
                            arapca_metin=arapca,
                            ref_wav_yolu=e_yol,
                            cikti_yolu=erkek_hedef,
                            hiz=satir_hiz,
                            temperature=satir_temp,
                            kelime_turu=kelime_turu,
                            tek_kelime_mi=tek_kelime_mi,
                            hikmetli_durak_ekle=hikmetli,
                            wav_formatini_zorla=(erkek_hedef.suffix.lower() == ".wav"),
                            ozel_ref_metin=e_metin,
                            onceden_hazirlanmis_akustik_metin=akustik,
                            min_tokens_override=min_tok_ovr,
                            max_tokens_override=max_tok_ovr,
                            dsp_ayar=dsp_ayar,
                            referans_ses_kullan=ref_kullan_e,
                            tohum=(__import__('core.omnivoice_sidecar', fromlist=['omnivoice_rol_varsayilan_tohumu']).omnivoice_rol_varsayilan_tohumu(self.secilen_erkek_ref_id) if self.motor.motor_tipi == 'OMNIVOICE_DESIGN' and not ref_kullan_e else None),
                            oturum_capasi_kullan=True,
                            ilerleme_callback=lambda y, m: _satir_alt_ilerleme(int(y * 0.5), m, " • Erkek"),
                            cancel_token=self.cancel_token,
                            top_p_override=satir_top_p,
                            top_k_override=satir_top_k,
                            sentez_dili=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
                            wav_hassasiyeti=str(self.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                        )

                        if self._durdur_istegi or self.cancel_token.is_cancelled or self.motor.durdur_istegi:
                            self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", akustik, "", "")
                            break

                        k_yol = str(self.config_manager.resolve_voice_path(self.secilen_kadin_ref_id))
                        k_metin = self.config_manager.get_voice_prompt_text(self.secilen_kadin_ref_id)
                        ok_k = self.motor.uret_ve_kaydet(
                            arapca_metin=arapca,
                            ref_wav_yolu=k_yol,
                            cikti_yolu=kadin_hedef,
                            hiz=satir_hiz,
                            temperature=satir_temp,
                            kelime_turu=kelime_turu,
                            tek_kelime_mi=tek_kelime_mi,
                            hikmetli_durak_ekle=hikmetli,
                            wav_formatini_zorla=(kadin_hedef.suffix.lower() == ".wav"),
                            ozel_ref_metin=k_metin,
                            onceden_hazirlanmis_akustik_metin=akustik,
                            min_tokens_override=min_tok_ovr,
                            max_tokens_override=max_tok_ovr,
                            dsp_ayar=dsp_ayar,
                            referans_ses_kullan=ref_kullan_k,
                            tohum=(__import__('core.omnivoice_sidecar', fromlist=['omnivoice_rol_varsayilan_tohumu']).omnivoice_rol_varsayilan_tohumu(self.secilen_kadin_ref_id) if self.motor.motor_tipi == 'OMNIVOICE_DESIGN' and not ref_kullan_k else None),
                            oturum_capasi_kullan=True,
                            ilerleme_callback=lambda y, m: _satir_alt_ilerleme(50 + int(y * 0.5), m, " • Kadın"),
                            cancel_token=self.cancel_token,
                            top_p_override=satir_top_p,
                            top_k_override=satir_top_k,
                            sentez_dili=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
                            wav_hassasiyeti=str(self.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                        )

                        if self._durdur_istegi or self.cancel_token.is_cancelled or self.motor.durdur_istegi:
                            self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", akustik, "", "")
                            break

                        if ok_e and ok_k:
                            basarili_sayac += 1
                            self._aktif_uretilen_satir_sayaci += 1
                            cp.kayit_guncelle(
                                job_hash, item_id, parmak_izi, "tamamlandi", str(erkek_hedef), str(kadin_hedef)
                            )
                            self.satir_durum_sinyali.emit(
                                idx, "✅ Tamamlandı (E+K)", akustik, str(erkek_hedef), str(kadin_hedef)
                            )
                        else:
                            hatali_sayac += 1
                            gercek_hata = self.motor.son_hata_mesaji or "E/K sentez hatası"
                            hatali_kayitlar_rapor.append(f"Satır {idx + 1} [{item_id}]: {gercek_hata} | {arapca}")
                            cp.kayit_guncelle(job_hash, item_id, parmak_izi, "hatali", hata_mesaji=gercek_hata)
                            self.satir_durum_sinyali.emit(idx, f"❌ Hata: {gercek_hata[:38]}", akustik, "", "")

                    else:
                        if satir_ref_secimi not in ("otomatik", "", "IKISI"):
                            hedef_ref_id = satir_ref_secimi
                        elif grup_id and kayit.get("konusmaci"):
                            hedef_ref_id = self._deterministik_konusmaci_sesi_sec(
                                grup_id, str(kayit.get("konusmaci", "")), str(kayit.get("cinsiyet", "E"))
                            )
                        else:
                            cins_kodu = str(kayit.get("cinsiyet", "E")).upper()
                            hedef_ref_id = self.secilen_kadin_ref_id if cins_kodu.startswith("K") else self.secilen_erkek_ref_id

                        tek_hedef, _ = self._satir_hedef_yollarini_hesapla(
                            mod_alt_klasor, kayit, item_id, grup_id, sira_no, uzanti, cift_uretim_mi=False
                        )
                        tek_hedef.parent.mkdir(parents=True, exist_ok=True)

                        parmak_izi = cp.satir_parmak_izi_olustur(
                            arapca,
                            akustik,
                            self.motor.motor_tipi,
                            self._referans_ses_imzasi_olustur(hedef_ref_id),
                            tek_hedef.suffix,
                            ek_parametreler=sentez_ek_kimlik,
                        )
                        dosya_var = tek_hedef.exists() and tek_hedef.stat().st_size > 1000
                        cp_kayit = onceden_tamamlananlar.get(item_id)
                        parmak_izi_ayni = (cp_kayit is not None and cp_kayit.get("parmak_izi") == parmak_izi)

                        if self.mevcut_sesleri_atla and dosya_var and parmak_izi_ayni:
                            atlanan_sayac += 1
                            islenen_sayac += 1
                            if grup_id:
                                grup_uretilen_dosyalar[grup_id].append(str(tek_hedef))
                            self.satir_durum_sinyali.emit(idx, "⏭️ Atlandı (Mevcut)", akustik, str(tek_hedef), "")
                            yuzde_str = f"%{int(round((islenen_sayac / max(1, toplam_hedef)) * 100))}"
                            self.ilerleme_sinyali.emit(islenen_sayac, toplam_hedef, yuzde_str)
                            continue

                        self.satir_durum_sinyali.emit(idx, "🎙️ Üretiliyor...", akustik, "", "")
                        cozulen_ref = hedef_ref_id if hedef_ref_id != "_varsayilan_sentetik_ref" else self.secilen_erkek_ref_id
                        ref_kullan = (
                            self.motor.motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA")
                            and hedef_ref_id != "_varsayilan_sentetik_ref"
                            and not (self.motor.motor_tipi == "OMNIVOICE_DESIGN" and self.config_manager.is_builtin_voice(cozulen_ref))
                        )
                        _bw_tohum = (int(hashlib.sha1(cozulen_ref.encode("utf-8")).hexdigest()[:7], 16) % 900_000 + 100_000) if (self.motor.motor_tipi == "OMNIVOICE_DESIGN" and not ref_kullan) else None
                        ref_yol = str(self.config_manager.resolve_voice_path(cozulen_ref))
                        ref_metin = self.config_manager.get_voice_prompt_text(cozulen_ref)

                        ok_tek = self.motor.uret_ve_kaydet(
                            arapca_metin=arapca,
                            ref_wav_yolu=ref_yol,
                            cikti_yolu=tek_hedef,
                            hiz=satir_hiz,
                            temperature=satir_temp,
                            kelime_turu=kelime_turu,
                            tek_kelime_mi=tek_kelime_mi,
                            hikmetli_durak_ekle=hikmetli,
                            wav_formatini_zorla=(tek_hedef.suffix.lower() == ".wav"),
                            ozel_ref_metin=ref_metin,
                            onceden_hazirlanmis_akustik_metin=akustik,
                            min_tokens_override=min_tok_ovr,
                            max_tokens_override=max_tok_ovr,
                            dsp_ayar=dsp_ayar,
                            referans_ses_kullan=ref_kullan,
                            tohum=_bw_tohum,
                            oturum_capasi_kullan=True,
                            ilerleme_callback=lambda y, m: _satir_alt_ilerleme(y, m, ""),
                            cancel_token=self.cancel_token,
                            top_p_override=satir_top_p,
                            top_k_override=satir_top_k,
                            sentez_dili=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
                            wav_hassasiyeti=str(self.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                        )

                        if self._durdur_istegi or self.cancel_token.is_cancelled or self.motor.durdur_istegi:
                            self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", akustik, "", "")
                            break

                        if ok_tek:
                            basarili_sayac += 1
                            self._aktif_uretilen_satir_sayaci += 1
                            if grup_id:
                                grup_uretilen_dosyalar[grup_id].append(str(tek_hedef))
                            cp.kayit_guncelle(job_hash, item_id, parmak_izi, "tamamlandi", str(tek_hedef), "")
                            self.satir_durum_sinyali.emit(idx, "✅ Tamamlandı", akustik, str(tek_hedef), "")
                        else:
                            hatali_sayac += 1
                            gercek_hata = self.motor.son_hata_mesaji or "Sentez başarısız"
                            hatali_kayitlar_rapor.append(f"Satır {idx + 1} [{item_id}]: {gercek_hata} | {arapca}")
                            cp.kayit_guncelle(job_hash, item_id, parmak_izi, "hatali", hata_mesaji=gercek_hata)
                            self.satir_durum_sinyali.emit(idx, f"❌ Hata: {gercek_hata[:38]}", akustik, "", "")

                    islenen_sayac += 1
                    yuzde_str = f"%{int(round((islenen_sayac / max(1, toplam_hedef)) * 100))}"
                    self.ilerleme_sinyali.emit(islenen_sayac, toplam_hedef, yuzde_str)

                    if islenen_sayac < toplam_hedef:
                        self._termal_ve_periyodik_mola_kontrolu(islenen_sayac, toplam_hedef)

                except Exception as satir_hatasi:
                    hatali_sayac += 1
                    islenen_sayac += 1
                    hata_kisa = str(satir_hatasi)
                    hatali_kayitlar_rapor.append(f"Satır {idx + 1}: {hata_kisa}")
                    self.log_sinyali.emit(f"⚠️ Satır {idx + 1} hatası: {hata_kisa}")
                    self.satir_durum_sinyali.emit(idx, f"❌ Hata: {hata_kisa[:38]}", "", "", "")
                    yuzde_str = f"%{int(round((islenen_sayac / max(1, toplam_hedef)) * 100))}"
                    self.ilerleme_sinyali.emit(islenen_sayac, toplam_hedef, yuzde_str)

            tek_satir_modu_mu = (
                self.sadece_secili_indisler is not None and len(self.sadece_secili_indisler) <= 1
            )
            if (
                self.gruplari_birlestir
                and not tek_satir_modu_mu
                and not self._durdur_istegi
                and not self.cancel_token.is_cancelled
                and islenen_grup_idleri
            ):
                bosluk_ms = int(preset.get("birlesik_bosluk_ms", 400))
                diyalog_grubu_mu = (self.mod_kodu == "diyalog") or any(k.get("konusmaci") for k in self.kayitlar)
                birlesik_ad = "diyalog_tamami.mp3" if diyalog_grubu_mu else "tamami.mp3"

                for g_id in sorted(islenen_grup_idleri):
                    grup_klasor = guvenli_hedef_yol_cozumle(mod_alt_klasor, g_id)
                    if not grup_klasor.exists():
                        continue

                    mevcut_parcalar = [
                        p for p in grup_uretilen_dosyalar.get(g_id, [])
                        if os.path.exists(p) and os.path.getsize(p) > 800
                    ]
                    if len(mevcut_parcalar) < 2:
                        mevcut_parcalar = sorted(
                            [
                                str(p) for p in grup_klasor.iterdir()
                                if p.is_file()
                                and p.name not in ("diyalog_tamami.mp3", "tamami.mp3")
                                and p.suffix.lower() in (".mp3", ".wav")
                                and p.stat().st_size > 800
                            ]
                        )
                    if len(mevcut_parcalar) >= 2:
                        birlesik_hedef = grup_klasor / birlesik_ad
                        if sesleri_studyo_kalitesinde_birlestir(
                            girdi_dosyalari=mevcut_parcalar,
                            cikti_dosyasi=birlesik_hedef,
                            bosluk_ms=bosluk_ms,
                            mikro_fade_ms=25,
                            birlestirilmis_seviye_dengele=True,
                            wav_hassasiyeti=str(self.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                        ):
                            birlestirilen_grup_sayac += 1

        except Exception as genel_hata:
            self.hata_sinyali.emit(f"Toplu işlem hatası: {genel_hata}")
            self.log_sinyali.emit(f"❌ Toplu işlem genel hatası: {genel_hata}")
        finally:
            gecen = round(time.time() - baslangic_zaman, 1)
            durduruldu_mu = bool(
                self._durdur_istegi
                or self.cancel_token.is_cancelled
                or (self.motor is not None and self.motor.durdur_istegi)
            )
            ozet = {
                "toplam": toplam_hedef,
                "basarili": basarili_sayac,
                "atlanan": atlanan_sayac,
                "hatali": hatali_sayac,
                "birlestirilen_grup": birlestirilen_grup_sayac,
                "gecen_saniye": gecen,
                "durduruldu_mu": durduruldu_mu,
                "tek_satir_mi": bool(
                    self.sadece_secili_indisler is not None and len(self.sadece_secili_indisler) <= 1
                ),
            }
            self._uretim_raporu_kaydet(ozet, hatali_kayitlar_rapor)
            self.tamamlandi_sinyali.emit(ozet)