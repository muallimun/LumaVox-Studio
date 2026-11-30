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
# Faz 2B: canlı dil değişimi için çeviri/bağlama yardımcıları
from ui.i18n_bridge import (  # noqa: F811
    tr,
    tr_raw,
    lazy_tr,
    ltr,
    bind_text,
    bind_tooltip,
    bind_placeholder,
    bind_format,
    bind_window_title,
    bind_title,
    bind_html,
    bind_header_labels,
    bind_tab_text,
    add_combo_item,
    add_tab,
    fix_direction,
    on_language_changed,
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
    Sistemde yüklü olan en net, harekeleri birbirine karıştırmayan ve bitişik yazımı (ligature)
    tam destekleyen Arapça Naskh / Mushaf font ailesini tespit eder.
    """
    global _SECILEN_ARAPCA_FONT_AILESI
    if _SECILEN_ARAPCA_FONT_AILESI:
        return _SECILEN_ARAPCA_FONT_AILESI

    oncelikli_fontlar = [
        "Arakom",
        "Amiri",
        "Amiri Quran",
        "Scheherazade New",
        "Scheherazade",
        "Noto Naskh Arabic",
        "KFGQPC Uthman Taha Naskh",
        "UthmanicHafs",
        "Sakkal Majalla",
        "Traditional Arabic",
        "Arabic Typesetting",
        "Simplified Arabic",
        "Dubai",
        "Tahoma",
        "Segoe UI",
    ]
    try:
        mevcut_aileler = {f.lower(): f for f in QFontDatabase.families()}
        for aday in oncelikli_fontlar:
            if aday.lower() in mevcut_aileler:
                _SECILEN_ARAPCA_FONT_AILESI = mevcut_aileler[aday.lower()]
                return _SECILEN_ARAPCA_FONT_AILESI
    except Exception:
        pass

    _SECILEN_ARAPCA_FONT_AILESI = "Traditional Arabic"
    return _SECILEN_ARAPCA_FONT_AILESI


def profesyonel_arapca_font_olustur(punto: Optional[int] = None, kalin: bool = False) -> QFont:
    """
    Qt6 / HarfBuzz üzerinde Arapça harflerin kopmaması için %100 doğal harf aralığı (PercentageSpacing=100.0)
    ve tam OpenType ligature (kerning) desteğiyle QFont nesnesi oluşturur.
    """
    aile = profesyonel_arapca_font_ailesi_bul()
    boyut = int(punto) if punto is not None else _OTURUM_ARAPCA_FONT_BOYUTU
    font = QFont(aile, boyut)
    if kalin:
        font.setBold(True)
    font.setKerning(True)
    font.setStyleStrategy(QFont.PreferAntialias | QFont.PreferQuality)
    font.setLetterSpacing(QFont.PercentageSpacing, 100.0)
    return font


def qtextedit_yon_ve_hiza_uygula(editor: QTextEdit, rtl_mi: bool = True, font: Optional[QFont] = None) -> None:
    # Qt6 QTextEdit bileşeninde RTL diller (Arapça/Farsça) için metni kesin olarak SAĞA (Qt.AlignRight | Qt.AlignAbsolute),
    # LTR diller için kesin olarak SOLA (Qt.AlignLeft | Qt.AlignAbsolute) yaslar; harf birleşimini (%100 kerning) korur.
    if editor is None:
        return
    from PySide6.QtGui import QTextBlockFormat, QTextCursor, QTextOption

    yon = Qt.RightToLeft if rtl_mi else Qt.LeftToRight
    mutlak_hiza = (Qt.AlignRight | Qt.AlignAbsolute) if rtl_mi else (Qt.AlignLeft | Qt.AlignAbsolute)

    editor.blockSignals(True)
    try:
        editor.setLayoutDirection(yon)
        if editor.viewport() is not None:
            editor.viewport().setLayoutDirection(yon)
        if font is not None:
            editor.setFont(font)

        doc = editor.document()
        if font is not None:
            doc.setDefaultFont(font)

        opt = QTextOption(mutlak_hiza)
        opt.setTextDirection(yon)
        doc.setDefaultTextOption(opt)

        eski_cur = editor.textCursor()
        eski_pos = eski_cur.position()
        eski_anc = eski_cur.anchor()

        cur = QTextCursor(doc)
        cur.select(QTextCursor.Document)
        bf = QTextBlockFormat()
        bf.setAlignment(mutlak_hiza)
        bf.setLayoutDirection(yon)
        cur.mergeBlockFormat(bf)

        if font is not None:
            cf = cur.charFormat()
            cf.setFont(font)
            cf.setFontLetterSpacingType(QFont.PercentageSpacing)
            cf.setFontLetterSpacing(100.0)
            cur.mergeCharFormat(cf)

        editor.setAlignment(mutlak_hiza)

        geri_cur = editor.textCursor()
        belge_uz = max(0, doc.characterCount() - 1)
        geri_cur.setPosition(min(eski_anc, belge_uz))
        if eski_pos != eski_anc:
            geri_cur.setPosition(min(eski_pos, belge_uz), QTextCursor.KeepAnchor)
        editor.setTextCursor(geri_cur)
    finally:
        editor.blockSignals(False)


# ==============================================================================
# 0. 3. SEKMEDEKİ 18+ İNCE AYAR İÇİN ANLAŞILIR BİLGİ REHBERİ VE RENKLİ PENCERE
# ==============================================================================
DSP_VE_PRESET_PARAMETRE_REHBERI: Dict[str, Dict[str, str]] = {
    "preset_modu": {
        "baslik": lazy_tr("params.duzenlenecek_icerik_modu_preset"),
        "kategori": lazy_tr("params.genel_mod_secimi"),
        "ozet": lazy_tr("params.hangi_icerik_turunun_tek_kelime"),
        "ne_ise_yarar": (
            lazy_tr("params.uygulamadaki_5_icerik_turunun_her")
        ),
        "artirilirsa": lazy_tr("params.sectiginiz_modun_kayitli_ayarlari_ekrana"),
        "azaltilirsa": lazy_tr("params.secili_modu_fabrika_ayarlarina_sifirla"),
        "onerilen": lazy_tr("params.duzenlemek_istediginiz_icerik_turunu_sec"),
    },
    "hiz": {
        "baslik": lazy_tr("params.okuma_hizi_atempo_speed"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.seslendirmenin_ne_kadar_hizli_veya"),
        "ne_ise_yarar": (
            lazy_tr("params.arapca_ders_materyallerinde_ogrencilerin")
        ),
        "artirilirsa": lazy_tr("params.konusma_hizlanir_orn_1_05x"),
        "azaltilirsa": lazy_tr("params.konusma_yavaslar_kelimeler_daha_tane"),
        "onerilen": lazy_tr("params.tek_kelime_0_90_cumle"),
    },
    "temperature": {
        "baslik": lazy_tr("params.sicaklik_temperature_tonlama_dogalligi"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.yapay_zekanin_ses_tonlamasindaki_duygusa"),
        "ne_ise_yarar": (
            lazy_tr("params.dusuk_degerlerde_model_her_kelimeyi")
        ),
        "artirilirsa": lazy_tr("params.ses_daha_canli_coskulu_ve"),
        "azaltilirsa": lazy_tr("params.ses_daha_sakin_kararli_ve"),
        "onerilen": lazy_tr("params.tek_kelime_0_50_0"),
    },
    "top_k": {
        "baslik": lazy_tr("params.top_k_ornekleme_ses_havuzu"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.modelin_her_ses_adiminda_en"),
        "ne_ise_yarar": (
            lazy_tr("params.yapay_zeka_sesi_olustururken_her")
        ),
        "artirilirsa": lazy_tr("params.tonlama_zenginligi_artar_diyaloglar_daha"),
        "azaltilirsa": lazy_tr("params.model_sadece_en_guvenli_sesleri"),
        "onerilen": lazy_tr("params.tek_kelime_22_25_cumle"),
    },
    "top_p": {
        "baslik": lazy_tr("params.top_p_nucleus_olasilik_esigi"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.ses_uretiminde_dogallik_ile_netlik"),
        "ne_ise_yarar": (
            lazy_tr("params.toplam_olasiligi_belirlenen_yuzdelik_dil")
        ),
        "artirilirsa": lazy_tr("params.ses_gecisleri_daha_esnek_ve"),
        "azaltilirsa": lazy_tr("params.ses_daha_kontrollu_sade_ve"),
        "onerilen": lazy_tr("params.tek_kelime_0_80_0"),
    },
    "min_tokens": {
        "baslik": lazy_tr("params.min_yeni_token_en_kisa"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.modelin_cumleyi_yarida_kesip_erken"),
        "ne_ise_yarar": (
            lazy_tr("params.bazen_yapay_zeka_uzun_bir")
        ),
        "artirilirsa": lazy_tr("params.uzun_cumlelerin_erken_kesilmesi_onlenir"),
        "azaltilirsa": lazy_tr("params.tek_kelimelerin_ve_kisa_repliklerin"),
        "onerilen": lazy_tr("params.tek_kelime_12_15_cumle"),
    },
    "max_tokens": {
        "baslik": lazy_tr("params.maks_yeni_token_en_uzun"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.tek_bir_cumlenin_alabilecegi_en"),
        "ne_ise_yarar": (
            lazy_tr("params.uzun_arapca_cumlelerin_son_kelimelerinin")
        ),
        "artirilirsa": lazy_tr("params.15_20_kelimelik_uzun_cumleler"),
        "azaltilirsa": lazy_tr("params.ekran_karti_bellegi_daha_az"),
        "onerilen": lazy_tr("params.tek_kelime_140_cumle_550"),
    },
    "kelime_turu": {
        "baslik": lazy_tr("params.varsayilan_kelime_turu_vakif_durak"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.kelime_veya_cumle_sonlarinda_durulurken"),
        "ne_ise_yarar": (
            lazy_tr("params.genel_ve_isim_durak_sonunda")
        ),
        "artirilirsa": lazy_tr("params.isim_genel_secildiginde_dogal_arapca"),
        "azaltilirsa": lazy_tr("params.fiil_secildiginde_tek_kelimelik_fiilleri"),
        "onerilen": lazy_tr("params.cumle_diyalog_ve_metinlerde_genel"),
    },
    "varsayilan_format": {
        "baslik": lazy_tr("params.varsayilan_cikti_formati_wav_mp3"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.uretilen_ses_dosyalarinin_sikistirmasiz"),
        "ne_ise_yarar": (
            lazy_tr("params.wav_24khz_16_bit_kayipsiz")
        ),
        "artirilirsa": lazy_tr("params.wav_secildiginde_sifir_kayipli_ham"),
        "azaltilirsa": lazy_tr("params.mp3_secildiginde_dosya_boyutu_80"),
        "onerilen": lazy_tr("params.tek_kelime_wav_veya_mp3"),
    },
    "birlesik_bosluk_ms": {
        "baslik": lazy_tr("params.birlestirme_boslugu_nefes_suresi_ms"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.diyalog_replikleri_veya_uzun_metin"),
        "ne_ise_yarar": (
            lazy_tr("params.cumleler_pes_pese_eklendiginde_spikerin")
        ),
        "artirilirsa": lazy_tr("params.cumleler_ve_konusmacilar_arasindaki_bekl"),
        "azaltilirsa": lazy_tr("params.cumleler_birbirine_daha_hizli_baglanir"),
        "onerilen": lazy_tr("params.uzun_metin_cumle_arasi_300"),
    },
    "cift_uretim_erkek_kadin": {
        "baslik": lazy_tr("params.varsayilan_cift_uretim_erkek_kadin"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.toplu_seslendirmede_her_kelime_veya"),
        "ne_ise_yarar": (
            lazy_tr("params.isaretli_oldugunda_toplu_uretimde_otomat")
        ),
        "artirilirsa": lazy_tr("params.isaretlenirse_cift_uretim_aktif_olur"),
        "azaltilirsa": lazy_tr("params.isaret_kaldirilirsa_yalnizca_secili_tek"),
        "onerilen": lazy_tr("params.kelime_ve_cumle_listelerinde_acik"),
    },
    "hikmetli_durak_ekle": {
        "baslik": lazy_tr("params.hikmetli_tefekkur_duragi_ekle"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.uzun_cumlelerde_ve_atasozlerinde_baglacl"),
        "ne_ise_yarar": (
            lazy_tr("params.arapca_cumle_icindeki_gibi_gecis")
        ),
        "artirilirsa": lazy_tr("params.isaretlendiginde_atasozleri_ve_uzun_cuml"),
        "azaltilirsa": lazy_tr("params.isaret_kaldirildiginda_yalnizca_sizin_ya"),
        "onerilen": lazy_tr("params.atasozu_ve_uzun_metin_modlarinda"),
    },
    "dinamik_tonlama": {
        "baslik": lazy_tr("params.soru_unlem_dinamik_tonlama_aktif"),
        "kategori": lazy_tr("params.1_neural_sentez_ve_tempo"),
        "ozet": lazy_tr("params.cumledeki_soru_ve_unlem_isaretlerini"),
        "ne_ise_yarar": (
            lazy_tr("params.tonlama_otomatik_seciliyken_cumlenin_sor")
        ),
        "artirilirsa": lazy_tr("params.isaretli_oldugunda_soru_ve_unlem"),
        "azaltilirsa": lazy_tr("params.isaret_kaldirildiginda_tum_cumleler_sabi"),
        "onerilen": lazy_tr("params.tum_modlarda_acik_tutulmasi_onerilir"),
    },
    "hp_freq": {
        "baslik": lazy_tr("params.high_pass_dip_gurultu_filtresi"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.sesteki_kalin_dip_ugultularini_mikrofon"),
        "ne_ise_yarar": (
            lazy_tr("params.belirlenen_frekansin_orn_75_85")
        ),
        "artirilirsa": lazy_tr("params.ses_daha_ince_ve_temiz"),
        "azaltilirsa": lazy_tr("params.erkek_sesleri_daha_bas_ve"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_75_hz"),
    },
    "lp_freq": {
        "baslik": lazy_tr("params.low_pass_tiz_parazit_filtresi"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.yapay_zeka_seslerinde_olusabilen_asiri"),
        "ne_ise_yarar": (
            lazy_tr("params.belirlenen_frekansin_orn_11200_hz")
        ),
        "artirilirsa": lazy_tr("params.s_s_gibi_harflerin_tiz"),
        "azaltilirsa": lazy_tr("params.metalik_tizlik_azalir_ses_daha"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_11200_hz"),
    },
    "gate_esigi": {
        "baslik": lazy_tr("params.rms_gate_esigi_nefes_ve"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.kelime_aralarindaki_hafif_hisirtilari_ve"),
        "ne_ise_yarar": (
            lazy_tr("params.konusmaci_sustugu_anda_devreye_girerek")
        ),
        "artirilirsa": lazy_tr("params.kelime_aralari_daha_sessiz_olur"),
        "azaltilirsa": lazy_tr("params.kelime_sonundaki_en_hafif_fisilti"),
        "onerilen": lazy_tr("params.cumle_ve_diyalog_0_020"),
    },
    "aktif_esik_katsayi": {
        "baslik": lazy_tr("params.kirpma_trim_esigi_baslangic_algilama"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.ses_dosyasinin_basindaki_gereksiz_uzun"),
        "ne_ise_yarar": (
            lazy_tr("params.yapay_zeka_ses_urettiginde_basta")
        ),
        "artirilirsa": lazy_tr("params.baslangic_daha_siki_kirpilir"),
        "azaltilirsa": lazy_tr("params.baslangictaki_nefes_alislari_korunur"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_0_018"),
    },
    "bas_pay_ms": {
        "baslik": lazy_tr("params.baslangic_payi_on_bosluk_pad"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.ses_dosyasi_calmaya_basladiginda_ilk"),
        "ne_ise_yarar": (
            lazy_tr("params.bazi_medya_oynaticilar_veya_web")
        ),
        "artirilirsa": lazy_tr("params.tusa_basildiktan_sonra_ses_biraz"),
        "azaltilirsa": lazy_tr("params.tusa_basilir_basilmaz_ses_aninda"),
        "onerilen": lazy_tr("params.tek_kelime_45_ms_cumle"),
    },
    "son_pay_ms": {
        "baslik": lazy_tr("params.bitis_payi_son_vakif_nefes"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.son_kelimenin_sukununun_ve_yankisinin"),
        "ne_ise_yarar": (
            lazy_tr("params.arapcada_vakif_durak_harflerinin_dogal")
        ),
        "artirilirsa": lazy_tr("params.cumle_sonu_daha_dingin_ve"),
        "azaltilirsa": lazy_tr("params.ses_dosyasi_daha_erken_kapanir"),
        "onerilen": lazy_tr("params.tek_kelime_180_220_ms"),
    },
    "drive": {
        "baslik": lazy_tr("params.tanh_drive_harmonik_ses_dolgunlugu"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.sese_hafif_radyo_studyo_mikrofonu"),
        "ne_ise_yarar": (
            lazy_tr("params.ciliz_kalan_ses_dalgalarini_nazikce")
        ),
        "artirilirsa": lazy_tr("params.ses_daha_tok_ve_dolgun"),
        "azaltilirsa": lazy_tr("params.1_00_yapildiginda_hicbir_doygunluk"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_1_04"),
    },
    "fade_ms": {
        "baslik": lazy_tr("params.fade_in_out_suresi_yumusak"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.ses_baslarken_ve_biterken_cit"),
        "ne_ise_yarar": (
            lazy_tr("params.sesin_girisini_yumusatir_cumle_cikisinda")
        ),
        "artirilirsa": lazy_tr("params.giris_ve_cikis_daha_yumusak"),
        "azaltilirsa": lazy_tr("params.daha_hizli_giris_saglar_8"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_10_ms"),
    },
    "tepe_normalizasyon": {
        "baslik": lazy_tr("params.tepe_normalizasyon_standart_ses_yuksekli"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("params.uretilen_tum_ses_dosyalarinin_ayni"),
        "ne_ise_yarar": (
            lazy_tr("params.0_891_degeri_profesyonel_yayincilikta")
        ),
        "artirilirsa": lazy_tr("params.genel_ses_yuksekligi_biraz_daha"),
        "azaltilirsa": lazy_tr("params.genel_ses_yuksekligi_daha_sakin"),
        "onerilen": lazy_tr("params.standart_studyo_degeri_0_891"),
    },
    "hedef_lufs": {
        "baslik": lazy_tr("faza.param_lufs_title"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("faza.param_lufs_summary"),
        "ne_ise_yarar": lazy_tr("faza.param_lufs_what"),
        "artirilirsa": lazy_tr("faza.param_lufs_inc"),
        "azaltilirsa": lazy_tr("faza.param_lufs_dec"),
        "onerilen": lazy_tr("faza.param_lufs_rec"),
    },
    "ic_bosluk_sikistir": {
        "baslik": lazy_tr("faza.param_post_title"),
        "kategori": lazy_tr("params.2_5_katmanli_studyo_dsp"),
        "ozet": lazy_tr("faza.param_post_summary"),
        "ne_ise_yarar": lazy_tr("faza.param_post_summary"),
        "artirilirsa": lazy_tr("faza.param_post_summary"),
        "azaltilirsa": lazy_tr("faza.param_post_rec"),
        "onerilen": lazy_tr("faza.param_post_rec"),
    },
    "varsayilan_cikti_klasoru": {
        "baslik": lazy_tr("params.varsayilan_cikti_klasoru_ve_otomatik"),
        "kategori": lazy_tr("params.3_genel_klasor_ve_oynatma"),
        "ozet": lazy_tr("params.uretilen_tum_ses_dosyalarinin_bilgisayar"),
        "ne_ise_yarar": (
            lazy_tr("params.tekli_studyo_toplu_seslendirme_diyalogla")
        ),
        "artirilirsa": lazy_tr("params.gozat_butonuyla_farkli_bir_disk"),
        "azaltilirsa": lazy_tr("params.toplu_islem_bitince_son_sesi"),
        "onerilen": lazy_tr("params.proje_icindeki_cikti_sesler_klasoru"),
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
        bind_window_title(self, "params.studyo_ince_ayar_ve_dsp")
        self.setMinimumSize(700, 470)
        self.resize(750, 510)
        self.setStyleSheet(studyo_tema_qss_olustur("koyu" if koyu_tema else "aydinlik"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        ust_bar = QHBoxLayout()
        lbl_sec = bind_text(QLabel(), "params.incelemek_istediginiz_ayar")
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
        lbl_not = bind_text(QLabel(), "params.ipucu_ustteki_acilir_listeden_diger")
        lbl_not.setStyleSheet("color: #64748b; font-size: 9pt;")
        alt_bar.addWidget(lbl_not)
        alt_bar.addStretch()

        btn_kapat = bind_text(QPushButton(), "params.anladim_kapat")
        btn_kapat.setFixedHeight(34)
        btn_kapat.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 18px; font-weight: bold;")
        btn_kapat.clicked.connect(self.accept)
        alt_bar.addWidget(btn_kapat)
        layout.addLayout(alt_bar)

        self._icerigi_guncelle()
        # Dil değişiminde HTML açıklama kartı da geçerli dilde yeniden üretilir.
        on_language_changed(self, self._icerigi_guncelle)

    def _icerigi_guncelle(self) -> None:
        for _i_p in range(self.cmb_parametre.count()):
            _k_p = self.cmb_parametre.itemData(_i_p)
            if _k_p in DSP_VE_PRESET_PARAMETRE_REHBERI:
                _v_p = DSP_VE_PRESET_PARAMETRE_REHBERI[_k_p]
                self.cmb_parametre.setItemText(_i_p, f"{_v_p['baslik']}  —  [{_v_p['kategori']}]")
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

        html = tr(
            "params.kisaca_ne_ise_yarar_degeri",
            kategori=str(bilgi['kategori']),
            baslik=str(bilgi['baslik']),
            kart_bg=kart_bg,
            kart_border=kart_border,
            ozet=str(bilgi['ozet']),
            ne_ise_yarar=str(bilgi['ne_ise_yarar']),
            artir_bg=artir_bg,
            artir_fg=artir_fg,
            artirilirsa=str(bilgi['artirilirsa']),
            azalt_bg=azalt_bg,
            azalt_fg=azalt_fg,
            azaltilirsa=str(bilgi['azaltilirsa']),
            oneri_bg=oneri_bg,
            oneri_fg=oneri_fg,
            onerilen=str(bilgi['onerilen']),
        )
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
            QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton, QWidget#infoEtiketKapsayici {
                background-color: transparent;
            }
            QCheckBox {
                background-color: transparent;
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
            QPushButton#btnParamInfo { background-color: transparent; color: #38bdf8; border: none; border-radius: 4px; font-size: 9.5pt; padding: 0px; }
            QPushButton#btnParamInfo:hover { background-color: rgba(56, 189, 248, 0.18); }
            QPushButton#btnParamInfo { background-color: transparent; color: #38bdf8; border: none; border-radius: 4px; font-size: 9.5pt; padding: 0px; }
        QPushButton#btnParamInfo:hover { background-color: rgba(56, 189, 248, 0.18); }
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
        QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton, QWidget#infoEtiketKapsayici {
            background-color: transparent;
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
