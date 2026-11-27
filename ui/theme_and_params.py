#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Theme (QSS), Typography & Studio DSP Parameter Guide
"""

import os
import re
import time
import uuid
import json
import shutil
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QFont, QFontDatabase, QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QComboBox,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QStackedWidget,
    QLineEdit,
    QFileDialog,
    QMessageBox,
)

from core.config_manager import ConfigManager, PROJECT_ROOT
from core.studyo_motoru import (
    gpu_vram_durumu_getir,
    gpu_sicakligi_oku,
    arapca_harekeleri_soy,
    hareke_siralamasini_normallestir,
)

APP_VERSION = "2.0.0"
VARSAYILAN_GITHUB_REPO = "muallimun/LumaVox-Studio"

_OTURUM_ARAPCA_FONT_BOYUTU: int = 24
_SECILEN_ARAPCA_FONT_AILESI: Optional[str] = None

def oturum_arapca_font_boyutu_getir() -> int:
    """Oturum boyunca seçilen Arapça metin yazı boyutunu döndürür."""
    return _OTURUM_ARAPCA_FONT_BOYUTU


def oturum_arapca_font_boyutu_ayarla(yeni_boyut: int) -> int:
    """Arapça metin yazı boyutunu 14 pt ile 44 pt arasında sınırlandırarak oturum belleğine kaydeder."""
    global _OTURUM_ARAPCA_FONT_BOYUTU
    _OTURUM_ARAPCA_FONT_BOYUTU = max(14, min(44, int(yeni_boyut)))
    return _OTURUM_ARAPCA_FONT_BOYUTU


def profesyonel_arapca_font_ailesi_bul() -> str:
    """
    Sistemde yüklü olan en net, harekeleri birbirine karıştırmayan Mushaf / Amiri / Naskh
    kalitesindeki Arapça font ailesini tespit eder.
    """
    global _SECILEN_ARAPCA_FONT_AILESI
    if _SECILEN_ARAPCA_FONT_AILESI:
        return _SECILEN_ARAPCA_FONT_AILESI

    oncelikli_fontlar = [
        "Amiri",
        "Amiri Quran",
        "Scheherazade New",
        "Scheherazade",
        "Noto Naskh Arabic",
        "KFGQPC Uthman Taha Naskh",
        "UthmanicHafs",
        "Sakkal Majalla",
        "Arabic Typesetting",
        "Simplified Arabic",
        "Dubai",
        "Segoe UI",
        "Traditional Arabic",
    ]
    try:
        mevcut_aileler = {f.lower(): f for f in QFontDatabase.families()}
        for aday in oncelikli_fontlar:
            if aday.lower() in mevcut_aileler:
                _SECILEN_ARAPCA_FONT_AILESI = mevcut_aileler[aday.lower()]
                return _SECILEN_ARAPCA_FONT_AILESI
    except Exception:
        pass

    _SECILEN_ARAPCA_FONT_AILESI = "Simplified Arabic"
    return _SECILEN_ARAPCA_FONT_AILESI


def profesyonel_arapca_font_olustur(punto: Optional[int] = None, kalin: bool = False) -> QFont:
    """
    Harekeli Arapça metinlerde harflerin ve harekelerin çakışmaması için
    yüksek okunabilirlikli ve anti-alias destekli QFont nesnesi oluşturur.
    """
    aile = profesyonel_arapca_font_ailesi_bul()
    boyut = int(punto) if punto is not None else _OTURUM_ARAPCA_FONT_BOYUTU
    font = QFont(aile, boyut)
    if kalin:
        font.setBold(True)
    font.setStyleStrategy(QFont.PreferAntialias | QFont.PreferQuality)
    font.setLetterSpacing(QFont.PercentageSpacing, 103.0)
    return font


# ==============================================================================
# 0. 3. SEKMEDEKİ 18+ İNCE AYAR İÇİN ANLAŞILIR BİLGİ REHBERİ VE RENKLİ PENCERE
# ==============================================================================
DSP_VE_PRESET_PARAMETRE_REHBERI: Dict[str, Dict[str, str]] = {
    "preset_modu": {
        "baslik": "🎛️ Düzenlenecek İçerik Modu (Preset)",
        "kategori": "Genel Mod Seçimi",
        "ozet": "Hangi içerik türünün (Tek Kelime, Cümle, Atasözü, Diyalog veya Uzun Metin) ses ve filtre ayarlarını düzenleyeceğinizi seçer.",
        "ne_ise_yarar": (
            "Uygulamadaki 5 içerik türünün her biri farklı okuma hızı ve ses temizleme ayarlarına sahiptir. "
            "Örneğin 'Tek Kelime' modu daha tane tane ve net okurken, 'Diyalog' modu daha canlı ve akıcı okur."
        ),
        "artirilirsa": "Seçtiğiniz modun kayıtlı ayarları ekrana yüklenir.",
        "azaltilirsa": "'Seçili Modu Fabrika Ayarlarına Sıfırla' butonuyla ilk kurulum değerlerine dönebilirsiniz.",
        "onerilen": "Düzenlemek istediğiniz içerik türünü seçip alttaki 'Kaydet' butonuna basın.",
    },
    "hiz": {
        "baslik": "⚡ Okuma Hızı (Atempo / Speed)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Seslendirmenin ne kadar hızlı veya yavaş okunacağını belirler (Sesin kalınlığını/inceliğini bozmaz).",
        "ne_ise_yarar": (
            "Arapça ders materyallerinde öğrencilerin harfleri ve harekeleri rahatça duyabilmesi için konuşma hızını ayarlar. "
            "0.89x – 0.96x aralığında ses sündürme filtresi devreye girmeden referans konuşmacının en doğal ritmi korunur."
        ),
        "artirilirsa": "Konuşma hızlanır (Örn: 1.05x canlı ve hızlı konuşma sağlar).",
        "azaltilirsa": "Konuşma yavaşlar, kelimeler daha tane tane duyulur (Örn: 0.85x – 0.90x).",
        "onerilen": "Tek Kelime: 0.90 | Cümle: 0.92 | Atasözü: 0.89 | Diyalog: 0.94 | Uzun Metin: 0.92",
    },
    "temperature": {
        "baslik": "🌡️ Sıcaklık (Temperature — Tonlama Doğallığı)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Yapay zekanın ses tonlamasındaki duygusal çeşitliliği ve esnekliği kontrol eder.",
        "ne_ise_yarar": (
            "Düşük değerlerde model her kelimeyi düz, ciddi ve standart bir spiker gibi okur. "
            "Yüksek değerlerde ise ses tonu inişli çıkışlı, duygulu ve daha insani olur."
        ),
        "artirilirsa": "Ses daha canlı, coşkulu ve vurgulu çıkar (Ancak 0.78 üstünde telaffuz hataları başlayabilir).",
        "azaltilirsa": "Ses daha sakin, kararlı ve sözlük spikeri gibi net çıkar (0.50 altı sesi mekanikleştirebilir).",
        "onerilen": "Tek Kelime: 0.50 – 0.52 | Cümle ve Metin: 0.54 – 0.56 | Diyalog: 0.55 – 0.58",
    },
    "top_k": {
        "baslik": "🎯 Top-K Örnekleme (Ses Havuzu Genişliği)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Modelin her ses adımında en olası kaç farklı ses tonu arasından seçim yapacağını sınırlar.",
        "ne_ise_yarar": (
            "Yapay zeka sesi oluştururken her milisaniyede yüzlerce olası ses dalgası üretir. "
            "Top-K ayarı, en kaliteli ilk K adet ses adayını tutup geri kalan zayıf adayları eler."
        ),
        "artirilirsa": "Tonlama zenginliği artar, diyaloglar daha doğal duyulur (Örn: 50 – 60).",
        "azaltilirsa": "Model sadece en güvenli sesleri seçer; tek kelimeler çok net okunur (Örn: 30 – 40).",
        "onerilen": "Tek Kelime: 22 – 25 | Cümle ve Metin: 26 – 28 | Diyalog: 28 – 32",
    },
    "top_p": {
        "baslik": "🔮 Top-P / Nucleus (Olasılık Eşiği)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Ses üretiminde doğallık ile netlik arasındaki hassas dengeyi kurar.",
        "ne_ise_yarar": (
            "Toplam olasılığı belirlenen yüzdelik dilime (Örn: %94 = 0.94) ulaşan en güçlü ses dalgalarını seçer. "
            "Sıcaklık (Temperature) ayarıyla birlikte çalışarak sesin pürüzsüz çıkmasını sağlar."
        ),
        "artirilirsa": "Ses geçişleri daha esnek ve teatral olur (0.94 – 0.96).",
        "azaltilirsa": "Ses daha kontrollü, sade ve ders odaklı olur (0.85 – 0.90).",
        "onerilen": "Tek Kelime: 0.80 – 0.82 | Cümle ve Metin: 0.84 – 0.85 | Diyalog: 0.85 – 0.87",
    },
    "min_tokens": {
        "baslik": "📏 Min Yeni Token (En Kısa Ses Uzunluğu Sınırı)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Modelin cümleyi yarıda kesip erken susmasını önleyen alt güvenlik sınırıdır.",
        "ne_ise_yarar": (
            "Bazen yapay zeka uzun bir cümlenin ilk birkaç kelimesinden sonra cümle bitti sanıp durabilir. "
            "Min Token ayarı, modelin en az bu kadar ses parçası üretmeden durmamasını sağlar."
        ),
        "artirilirsa": "Uzun cümlelerin erken kesilmesi önlenir.",
        "azaltilirsa": "Tek kelimelerin ve kısa repliklerin biter bitmez hemen durmasını sağlar.",
        "onerilen": "Tek Kelime: 12 – 15 | Cümle ve Diyalog: 25 | Uzun Metin: 30",
    },
    "max_tokens": {
        "baslik": "📐 Maks Yeni Token (En Uzun Ses Bütçesi)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Tek bir cümlenin alabileceği en yüksek ses uzunluğu kapasitesidir.",
        "ne_ise_yarar": (
            "Uzun Arapça cümlelerin son kelimelerinin yutulmaması için yeterli üst sınır tanımlar; "
            "aynı zamanda ekran kartı belleğinin (VRAM) taşmasını engeller."
        ),
        "artirilirsa": "15-20 kelimelik uzun cümleler bölünmeden tek nefeste tamamlanır (Örn: 650 – 850).",
        "azaltilirsa": "Ekran kartı belleği daha az kullanılır; tek kelimeler için 140 yeterlidir.",
        "onerilen": "Tek Kelime: 140 | Cümle: 550 – 650 | Diyalog: 650 | Uzun Metin: 750",
    },
    "kelime_turu": {
        "baslik": "🕌 Varsayılan Kelime Türü (Vakıf / Durak Kuralı)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Kelime veya cümle sonlarında durulurken Arapça vakıf (sükûn) kuralının nasıl uygulanacağını belirler.",
        "ne_ise_yarar": (
            "• 'genel' ve 'isim': Durak sonunda son harekeyi sükûn yapar, yuvarlak tâ'yı (ة) 'h' (هْ) sesine çevirir.\n"
            "• 'fiil': Tekil fiil çekimlerinde (Örn: يَكْتُبُ) son harekenin duyulması istendiğinde harekeyi korur."
        ),
        "artirilirsa": "'isim / genel' seçildiğinde doğal Arapça durak (vakıf) kuralları tam uygulanır.",
        "azaltilirsa": "'fiil' seçildiğinde tek kelimelik fiillerin son harekesi sükûn yapılmaz.",
        "onerilen": "Cümle, Diyalog ve Metinlerde: 'genel' | Tek Kelimede: 'isim' veya 'fiil'",
    },
    "varsayilan_format": {
        "baslik": "💿 Varsayılan Çıktı Formatı (WAV / MP3)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Üretilen ses dosyalarının sıkıştırmasız WAV mı yoksa küçük boyutlu MP3 mü olacağını belirler.",
        "ne_ise_yarar": (
            "• WAV: 24kHz 16-bit kayıpsız stüdyo kalitesidir (Dosya boyutu biraz daha büyüktür).\n"
            "• MP3: 192kbps yüksek kaliteli sıkıştırılmış formattır; web siteleri, flipbook ve mobil uygulamalar için idealdir."
        ),
        "artirilirsa": "WAV seçildiğinde sıfır kayıplı ham stüdyo sesi kaydedilir.",
        "azaltilirsa": "MP3 seçildiğinde dosya boyutu %80 küçülür, web ve mobil hızlanır.",
        "onerilen": "Tek Kelime: WAV veya MP3 | Cümle, Diyalog ve Uzun Metin: MP3",
    },
    "birlesik_bosluk_ms": {
        "baslik": "⏱️ Birleştirme Boşluğu (Nefes Süresi — ms)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Diyalog replikleri veya uzun metin cümleleri tek dosyada birleştirilirken araya konulan sessizlik süresidir.",
        "ne_ise_yarar": (
            "Cümleler peş peşe eklendiğinde spikerin doğal nefes alması kadar boşluk bırakır. "
            "1000 ms = 1 saniyedir (Örn: 400 ms = saniyenin onda dördü kadar doğal duraksama)."
        ),
        "artirilirsa": "Cümleler ve konuşmacılar arasındaki bekleme süresi uzar, dinleyici cümleyi daha rahat sindirir (Örn: 450 – 600 ms).",
        "azaltilirsa": "Cümleler birbirine daha hızlı bağlanır (Örn: 250 – 300 ms).",
        "onerilen": "Uzun Metin Cümle Arası: 300 – 350 ms | Diyalog Replik Arası: 400 – 500 ms",
    },
    "cift_uretim_erkek_kadin": {
        "baslik": "👨+👩 Varsayılan Çift Üretim (Erkek + Kadın)",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Toplu seslendirmede her kelime veya cümlenin hem Erkek hem Kadın sesiyle ayrı ayrı üretilmesini sağlar.",
        "ne_ise_yarar": (
            "İşaretli olduğunda toplu üretimde otomatik olarak 'erkek/' ve 'kadin/' klasörleri açılır "
            "ve her kayıt iki farklı karakterle seslendirilir."
        ),
        "artirilirsa": "İşaretlenirse çift üretim aktif olur.",
        "azaltilirsa": "İşaret kaldırılırsa yalnızca seçili tek karakterle üretim yapılır (Süre yarı yarıya kısalır).",
        "onerilen": "Kelime ve Cümle listelerinde: Açık | Diyalog ve Uzun Metinlerde: Kapalı",
    },
    "hikmetli_durak_ekle": {
        "baslik": "🌿 Hikmetli Tefekkür Durağı (،) Ekle",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Uzun cümlelerde ve atasözlerinde bağlaçlardan önce otomatik kısa nefes durağı ekler.",
        "ne_ise_yarar": (
            "Arapça cümle içindeki 'وَلَا، بَلْ، وَإِنَّمَا' gibi geçiş bağlaçlarından önce "
            "doğal bir virgül durağı koyarak anlam vurgusunu güçlendirir."
        ),
        "artirilirsa": "İşaretlendiğinde atasözleri ve uzun cümleler daha anlamlı ve vakur okunur.",
        "azaltilirsa": "İşaret kaldırıldığında yalnızca sizin yazdığınız noktalama işaretlerinde durulur.",
        "onerilen": "Atasözü ve Uzun Metin modlarında: Açık | Kısa Cümlelerde: İsteğe bağlı",
    },
    "dinamik_tonlama": {
        "baslik": "🎭 Soru / Ünlem Dinamik Tonlama Aktif",
        "kategori": "1. Neural Sentez ve Tempo",
        "ozet": "Cümledeki soru (؟) ve ünlem (!) işaretlerini algılayıp ses tonunu otomatik canlandırır.",
        "ne_ise_yarar": (
            "Tonlama 'Otomatik' seçiliyken cümlenin soru mu, ünlem mi yoksa uzun bir açıklama mı olduğunu "
            "analiz ederek hız ve sıcaklık değerlerini cümleye göre otomatik uyarlar."
        ),
        "artirilirsa": "İşaretli olduğunda soru ve ünlem cümleleri daha doğal bir vurguyla okunur.",
        "azaltilirsa": "İşaret kaldırıldığında tüm cümleler sabit hız ve sıcaklıkla okunur.",
        "onerilen": "Tüm modlarda Açık tutulması önerilir.",
    },
    "hp_freq": {
        "baslik": "🔊 High-Pass (Dip Gürültü Filtresi — Hz)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Sesteki kalın dip uğultularını, mikrofon patlamalarını (p/b harfleri) ve boğukluğu temizler.",
        "ne_ise_yarar": (
            "Belirlenen frekansın (Örn: 75–85 Hz) altındaki insan sesine ait olmayan mekanik uğultuları "
            "Butterworth stüdyo filtresiyle keser, sesi berraklaştırır."
        ),
        "artirilirsa": "Ses daha ince ve temiz duyulur (Ancak 130 Hz üstüne çıkılırsa erkek seslerinin bas dolgunluğu azalır).",
        "azaltilirsa": "Erkek sesleri daha bas ve tok çıkar (Ancak 60 Hz altında hafif dip uğultusu kalabilir).",
        "onerilen": "Standart Stüdyo Değeri: 75 Hz – 85 Hz",
    },
    "lp_freq": {
        "baslik": "🔉 Low-Pass (Tiz Parazit Filtresi — Hz)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Yapay zeka seslerinde oluşabilen aşırı tiz, metalik cızırtıları yumuşatır.",
        "ne_ise_yarar": (
            "Belirlenen frekansın (Örn: 11200 Hz) üzerindeki kulak tırmalayıcı dijital parazitleri süzerek "
            "sese doğal ve kadifemsi bir stüdyo mikrofonu karakteri kazandırır."
        ),
        "artirilirsa": "S, Ş, الث, الص gibi harflerin tiz parlaklığı artar (11500 Hz).",
        "azaltilirsa": "Metalik tizlik azalır, ses daha yumuşak olur (Ancak 8000 Hz altına inilirse ses boğuklaşır).",
        "onerilen": "Standart Stüdyo Değeri: 11200 Hz – 11500 Hz",
    },
    "gate_esigi": {
        "baslik": "🚪 RMS Gate Eşiği (Nefes ve Arka Plan Gürültü Kapısı)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Kelime aralarındaki hafif hışırtıları ve boşluk parazitlerini yumuşakça azaltır.",
        "ne_ise_yarar": (
            "Konuşmacı sustuğu anda devreye girerek arka plandaki ince tıslamayı azaltır. "
            "Arapça kelime sonlarındaki hafif harfleri (هْ، حْ، ثْ، سْ) ve doğal nefesleri yutmamak için yumuşak geçişli çalışır."
        ),
        "artirilirsa": "Kelime araları daha sessiz olur.",
        "azaltilirsa": "Kelime sonundaki en hafif fısıltı harfleri ve doğal nefesler tamamen korunur (0.015 – 0.025).",
        "onerilen": "Cümle ve Diyalog: 0.020 – 0.028 | Tek Kelime: 0.024 – 0.028",
    },
    "aktif_esik_katsayi": {
        "baslik": "✂️ Kırpma / Trim Eşiği (Başlangıç Algılama)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Ses dosyasının başındaki gereksiz uzun boşluğu nereden kırpacağını belirler.",
        "ne_ise_yarar": (
            "Yapay zeka ses ürettiğinde başta bazen boşluk bırakabilir. "
            "Bu ayar konuşmanın başladığı tam noktayı bulur; cümle sonu ise son harfin kesilmemesi için çok hassas (0.005) korunur."
        ),
        "artirilirsa": "Başlangıç daha sıkı kırpılır.",
        "azaltilirsa": "Başlangıçtaki nefes alışları korunur.",
        "onerilen": "Standart Stüdyo Değeri: 0.018 – 0.024",
    },
    "bas_pay_ms": {
        "baslik": "⏮️ Başlangıç Payı (Ön Boşluk / Pad — ms)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Ses dosyası çalmaya başladığında ilk harfin yutulmaması için en başa bırakılan koruma boşluğudur.",
        "ne_ise_yarar": (
            "Bazı medya oynatıcılar veya web tarayıcıları sesi açarken ilk 20-30 milisaniyeyi yutabilir. "
            "Başlangıç payı, ilk harfin her cihazda net duyulmasını garanti eder."
        ),
        "artirilirsa": "Tuşa basıldıktan sonra ses biraz daha sakin başlar (Örn: 65 – 90 ms).",
        "azaltilirsa": "Tuşa basılır basılmaz ses anında başlar (Örn: 40 – 55 ms).",
        "onerilen": "Tek Kelime: 45 ms | Cümle ve Diyalog: 55 – 65 ms",
    },
    "son_pay_ms": {
        "baslik": "⏭️ Bitiş Payı (Son Vakıf Nefes Payı — ms)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Son kelimenin sükûnunun ve yankısının aniden kesilmemesi için dosya sonuna bırakılan doğal paydır.",
        "ne_ise_yarar": (
            "Arapçada vakıf (durak) harflerinin doğal tınısının sönümlenmesi ve yumuşak çıkış (fade-out) için "
            "cümle sonunda rahat bir kapanış süresi bırakır."
        ),
        "artirilirsa": "Cümle sonu daha dingin ve doğal biter, son kelime asla aniden kesilmez (Örn: 240 – 320 ms).",
        "azaltilirsa": "Ses dosyası daha erken kapanır (Örn: 120 – 180 ms).",
        "onerilen": "Tek Kelime: 180 – 220 ms | Cümle ve Metin: 240 – 300 ms",
    },
    "drive": {
        "baslik": "🔥 Tanh Drive (Harmonik Ses Dolgunluğu ve Sıcaklık)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Sese hafif radyo/stüdyo mikrofonu sıcaklığı ve dolgunluğu katar.",
        "ne_ise_yarar": (
            "Cılız kalan ses dalgalarını nazikçe güçlendirerek konuşmacının sesini daha tok ve anlaşılır hale getirir. "
            "Anti-aliasing Low-Pass filtreden önce uygulandığı için seste metalik sertlik oluşturmaz."
        ),
        "artirilirsa": "Ses daha tok ve dolgun çıkar (Örn: 1.10 – 1.18).",
        "azaltilirsa": "1.00 yapıldığında hiçbir doygunluk eklenmez, tamamen saf sinyal kalır.",
        "onerilen": "Standart Stüdyo Değeri: 1.04 – 1.12 (Maksimum Güvenli Sınır: 1.18)",
    },
    "fade_ms": {
        "baslik": "🌊 Fade In / Out Süresi (Yumuşak Giriş/Çıkış — ms)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Ses başlarken ve biterken 'çıt / tık' sesi çıkmasını önleyen yumuşak kosinüs geçişidir.",
        "ne_ise_yarar": (
            "Sesin girişini yumuşatır; cümle çıkışında ise son kelimenin doğal sönümlenmesi için "
            "kosinüs eğrisi (Raised-Cosine Fade-Out) otomatik uygulanır."
        ),
        "artirilirsa": "Giriş ve çıkış daha yumuşak olur (12 – 20 ms).",
        "azaltilirsa": "Daha hızlı giriş sağlar (8 – 10 ms).",
        "onerilen": "Standart Stüdyo Değeri: 10 ms – 12 ms",
    },
    "tepe_normalizasyon": {
        "baslik": "📊 Tepe Normalizasyon (Standart Ses Yüksekliği Sınırı)",
        "kategori": "2. 5-Katmanlı Stüdyo DSP Mastering",
        "ozet": "Üretilen tüm ses dosyalarının aynı standart ses yüksekliğinde (seviyesinde) çıkmasını sağlar.",
        "ne_ise_yarar": (
            "0.891 değeri profesyonel yayıncılıkta '-1.0 dBFS' tavanına karşılık gelir. "
            "Böylece ne çok kısık ne de hoparlörü patlatacak kadar yüksek ses oluşur."
        ),
        "artirilirsa": "Genel ses yüksekliği biraz daha artar (0.95 üstü MP3 dönüşümünde kırpılma yapabilir).",
        "azaltilirsa": "Genel ses yüksekliği daha sakin olur (Örn: 0.80).",
        "onerilen": "Standart Stüdyo Değeri: 0.891 (-1.0 dBFS)",
    },
    "varsayilan_cikti_klasoru": {
        "baslik": "📁 Varsayılan Çıktı Klasörü ve Otomatik Oynatma",
        "kategori": "3. Genel Klasör ve Oynatma Tercihleri",
        "ozet": "Üretilen tüm ses dosyalarının bilgisayarınızda kaydedileceği ana klasörü belirler.",
        "ne_ise_yarar": (
            "Tekli stüdyo, toplu seslendirme, diyaloglar ve uzun metinler bu ana klasörün altındaki "
            "düzenli alt klasörlere ('tekli_studyo/', 'diyaloglar/', 'metinler/') kaydedilir."
        ),
        "artirilirsa": "'Gözat...' butonuyla farklı bir disk veya klasör seçebilirsiniz.",
        "azaltilirsa": "'Toplu İşlem Bitince Son Sesi Otomatik Çal' kutusuyla bitiş uyarısını açıp kapatabilirsiniz.",
        "onerilen": "Proje içindeki 'cikti_sesler' klasörü veya Masaüstünüzdeki özel bir klasör.",
    },
}


class ParametreBilgiDialog(QDialog):
    """
    3. Sekmedeki (Stüdyo DSP & Preset İnce Ayar) 18+ parametrenin yanındaki ℹ️ ikonuna
    tıklandığında açılan, renkli ve anlaşılır bilgi penceresi.
    """
    def __init__(self, secili_anahtar: str = "hiz", koyu_tema: bool = True, parent=None):
        super().__init__(parent)
        self.koyu_tema = koyu_tema
        self.setWindowTitle("ℹ️ Stüdyo İnce Ayar ve DSP Parametre Rehberi (Anlaşılır Açıklamalar)")
        self.setMinimumSize(700, 470)
        self.resize(750, 510)
        self.setStyleSheet(studyo_tema_qss_olustur("koyu" if koyu_tema else "aydinlik"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        ust_bar = QHBoxLayout()
        lbl_sec = QLabel("🔍 <b>İncelemek İstediğiniz Ayar:</b>")
        ust_bar.addWidget(lbl_sec)

        self.cmb_parametre = QComboBox()
        for k, v in DSP_VE_PRESET_PARAMETRE_REHBERI.items():
            self.cmb_parametre.addItem(f"{v['baslik']}  —  [{v['kategori']}]", k)
        idx = self.cmb_parametre.findData(secili_anahtar)
        if idx >= 0:
            self.cmb_parametre.setCurrentIndex(idx)
        self.cmb_parametre.currentIndexChanged.connect(self._icerigi_guncelle)
        ust_bar.addWidget(self.cmb_parametre, stretch=1)
        layout.addLayout(ust_bar)

        self.tarayici = QTextBrowser()
        self.tarayici.setOpenExternalLinks(True)
        layout.addWidget(self.tarayici, stretch=1)

        alt_bar = QHBoxLayout()
        lbl_not = QLabel("💡 İpucu: Üstteki açılır listeden diğer tüm ince ayarların ne işe yaradığına da bakabilirsiniz.")
        lbl_not.setStyleSheet("color: #64748b; font-size: 9pt;")
        alt_bar.addWidget(lbl_not)
        alt_bar.addStretch()

        btn_kapat = QPushButton("Anladım / Kapat")
        btn_kapat.setFixedHeight(34)
        btn_kapat.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 18px; font-weight: bold;")
        btn_kapat.clicked.connect(self.accept)
        alt_bar.addWidget(btn_kapat)
        layout.addLayout(alt_bar)

        self._icerigi_guncelle()

    def _icerigi_guncelle(self) -> None:
        anahtar = self.cmb_parametre.currentData() or "hiz"
        bilgi = DSP_VE_PRESET_PARAMETRE_REHBERI.get(anahtar, DSP_VE_PRESET_PARAMETRE_REHBERI["hiz"])

        kart_bg = "#111827" if self.koyu_tema else "#ffffff"
        kart_border = "#1e293b" if self.koyu_tema else "#cbd5e1"
        artir_bg = "#064e3b" if self.koyu_tema else "#d1fae5"
        artir_fg = "#ecfdf5" if self.koyu_tema else "#065f46"
        azalt_bg = "#1e3a8a" if self.koyu_tema else "#dbeafe"
        azalt_fg = "#e0f2fe" if self.koyu_tema else "#1e3a8a"
        oneri_bg = "#451a03" if self.koyu_tema else "#fef3c7"
        oneri_fg = "#fde68a" if self.koyu_tema else "#92400e"

        html = f"""
        <div style='font-family: "Segoe UI", sans-serif; font-size: 11pt; line-height: 1.65; padding: 4px;'>
            <div style='background-color: #0284c7; color: white; padding: 12px 16px; border-radius: 8px; margin-bottom: 12px;'>
                <div style='font-size: 9pt; opacity: 0.9;'>{bilgi['kategori']}</div>
                <div style='font-size: 14pt; font-weight: bold;'>{bilgi['baslik']}</div>
            </div>

            <div style='background-color: {kart_bg}; border: 1px solid {kart_border}; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px;'>
                <div style='color: #10b981; font-weight: bold; font-size: 11.5pt; margin-bottom: 4px;'>🎯 Kısaca Ne İşe Yarar?</div>
                <div><b>{bilgi['ozet']}</b></div>
                <p style='margin-top: 8px; margin-bottom: 2px;'>{bilgi['ne_ise_yarar']}</p>
            </div>

            <table width='100%' cellspacing='8' cellpadding='0' style='margin-bottom: 8px;'>
                <tr>
                    <td width='50%' style='background-color: {artir_bg}; color: {artir_fg}; border: 1px solid #10b981; border-radius: 8px; padding: 12px;'>
                        <div style='font-weight: bold; font-size: 11pt; margin-bottom: 4px;'>📈 Değeri Artırırsanız / Açarsanız:</div>
                        <div>{bilgi['artirilirsa']}</div>
                    </td>
                    <td width='50%' style='background-color: {azalt_bg}; color: {azalt_fg}; border: 1px solid #38bdf8; border-radius: 8px; padding: 12px;'>
                        <div style='font-weight: bold; font-size: 11pt; margin-bottom: 4px;'>📉 Değeri Azaltırsanız / Kapatırsanız:</div>
                        <div>{bilgi['azaltilirsa']}</div>
                    </td>
                </tr>
            </table>

            <div style='background-color: {oneri_bg}; color: {oneri_fg}; border: 1px solid #f59e0b; border-radius: 8px; padding: 10px 14px;'>
                <b>⭐ Önerilen Stüdyo Değeri:</b> {bilgi['onerilen']}
            </div>
        </div>
        """
        self.tarayici.setHtml(html)

def studyo_tema_qss_olustur(tema_kodu: str = "koyu") -> str:
    if tema_kodu == "aydinlik":
        return """
            QMainWindow, QDialog, QWidget {
                background-color: #f1f5f9;
                color: #0f172a;
                font-family: 'Segoe UI';
                font-size: 9.5pt;
            }
            QGroupBox {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
                color: #0369a1;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #0284c7;
            }
            QTabWidget::pane {
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                background-color: #ffffff;
            }
            QTabBar::tab {
                background-color: #e2e8f0;
                color: #475569;
                border: 1px solid #cbd5e1;
                padding: 7px 13px;
                margin-right: 3px;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
                color: #0284c7;
                border-top: 3px solid #0284c7;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #94a3b8;
                border-radius: 6px;
                padding: 4px 8px;
            }
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #0f172a;
                selection-background-color: #0284c7;
                selection-color: #ffffff;
            }
            QTableWidget {
                background-color: #ffffff;
                alternate-background-color: #f8fafc;
                color: #0f172a;
                gridline-color: #cbd5e1;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #e2e8f0;
                color: #0f172a;
                padding: 6px;
                border: 1px solid #cbd5e1;
                font-weight: bold;
            }
            QPushButton {
                background-color: #e2e8f0;
                color: #0f172a;
                border: 1px solid #94a3b8;
                border-radius: 6px;
                padding: 5px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
            QPushButton:disabled {
                background-color: #e2e8f0;
                color: #94a3b8;
                border-color: #cbd5e1;
            }
            QCheckBox {
                spacing: 6px;
                color: #0f172a;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 2px solid #0284c7;
                background-color: #ffffff;
            }
            QCheckBox::indicator:checked {
                background-color: #10b981;
                border-color: #059669;
            }
            QProgressBar {
                border: 1px solid #94a3b8;
                border-radius: 6px;
                text-align: center;
                background-color: #e2e8f0;
                color: #0f172a;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #10b981;
                border-radius: 5px;
            }
            QToolTip {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #0284c7;
                padding: 6px;
                border-radius: 5px;
            }
            QMenu {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #94a3b8;
                padding: 4px;
            }
            QMenu::item:selected {
                background-color: #0284c7;
                color: #ffffff;
            }
        """

    return """
        QMainWindow, QDialog, QWidget {
            background-color: #0b0f19;
            color: #f8fafc;
            font-family: 'Segoe UI';
            font-size: 9.5pt;
        }
        QGroupBox {
            background-color: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 8px;
            margin-top: 10px;
            padding-top: 10px;
            font-weight: bold;
            color: #38bdf8;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
            color: #38bdf8;
        }
        QTabWidget::pane {
            border: 1px solid #1e293b;
            border-radius: 8px;
            background-color: #0f172a;
        }
        QTabBar::tab {
            background-color: #111827;
            color: #94a3b8;
            border: 1px solid #1e293b;
            padding: 7px 13px;
            margin-right: 3px;
            border-top-left-radius: 7px;
            border-top-right-radius: 7px;
            font-weight: bold;
        }
        QTabBar::tab:selected {
            background-color: #0f172a;
            color: #38bdf8;
            border-top: 3px solid #0ea5e9;
        }
        QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
            background-color: #090d16;
            color: #f8fafc;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 4px 8px;
        }
        QComboBox QAbstractItemView {
            background-color: #0f172a;
            color: #f8fafc;
            selection-background-color: #0284c7;
            selection-color: #ffffff;
        }
        QTableWidget {
            background-color: #090d16;
            alternate-background-color: #0f172a;
            color: #f8fafc;
            gridline-color: #1e293b;
            border: 1px solid #1e293b;
            border-radius: 6px;
        }
        QHeaderView::section {
            background-color: #111827;
            color: #38bdf8;
            padding: 6px;
            border: 1px solid #1e293b;
            font-weight: bold;
        }
        QPushButton {
            background-color: #1e293b;
            color: #f8fafc;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 5px 10px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #334155;
        }
        QPushButton:disabled {
            background-color: #0f172a;
            color: #475569;
            border-color: #1e293b;
        }
        QCheckBox {
            spacing: 6px;
            color: #e2e8f0;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border: 2px solid #38bdf8;
            background-color: #090d16;
        }
        QCheckBox::indicator:checked {
            background-color: #10b981;
            border-color: #34d399;
        }
        QProgressBar {
            border: 1px solid #334155;
            border-radius: 6px;
            text-align: center;
            background-color: #090d16;
            color: #f8fafc;
            font-weight: bold;
        }
        QProgressBar::chunk {
            background-color: #10b981;
            border-radius: 5px;
        }
        QToolTip {
            background-color: #0f172a;
            color: #f8fafc;
            border: 1px solid #38bdf8;
            padding: 6px;
            border-radius: 5px;
        }
        QMenu {
            background-color: #0f172a;
            color: #f8fafc;
            border: 1px solid #38bdf8;
            padding: 4px;
        }
        QMenu::item:selected {
            background-color: #0284c7;
            color: #ffffff;
        }
    """
