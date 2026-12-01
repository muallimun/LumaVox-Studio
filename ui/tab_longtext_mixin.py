#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Tab 5B: Long-Text / Paragraph Studio Mixin
"""

import time
import os
import re
import sys
import json
import hashlib
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QTimer
from PySide6.QtGui import QFont, QColor, QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QWidget,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QCheckBox,
    QTextEdit,
    QLineEdit,
    QSpinBox,
    QTabWidget,
    QGroupBox,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
    QProgressBar,
)

from core.language_phonetics import dil_cumlelere_bol, sentez_dili_arapca_mi
from core.language_phonetics import dil_ornek_metin_getir, sentez_dili_rtl_mi
from core.multilingual_datasets import get_passages_for_lang
from core.studyo_motoru import (
    CancelToken,
    arapca_akustik_metin_hazirla,
    uzun_metni_cumlelere_bol,
    sesleri_studyo_kalitesinde_birlestir,
    YETISKIN_ROLLER,
    COCUK_ROLLER,
    tr_kucult,
    gpu_sicakligi_oku,
    ses_dosyasi_bozuk_mu,
)

from core.batch_worker import (
    DUYGU_TONU_PROFILLERI,
    duygu_ve_tonlama_hesapla,
    duygu_ve_tonlama_detayli_hesapla,
    ORNEK_COKLU_DIYALOGLAR_JSON,
    ORNEK_COKLU_METINLER_JSON,
    OrnekSablonOlusturucu,
    VeriIceAktarici,
    CheckpointYoneticisi,
    StudyoBatchWorker,
    ses_secimi_kodunu_cozumle,
    guvenli_kimlik_temizle,
    guvenli_hedef_yol_cozumle,
)
from ui.rehber_ve_guncelleyici import (
    arapca_hareke_analizi_yap,
    ArapcaHarekelemeMotoru,
    oturumda_hareke_uyarisi_aktif_mi,
    oturumda_hareke_uyarisini_sustur,
    oturum_arapca_font_boyutu_getir,
    oturum_arapca_font_boyutu_ayarla,
    profesyonel_arapca_font_olustur,
)

from ui.tab_shared import (
    GOMULU_DEMO_DIYALOGLAR,
    GOMULU_DEMO_METINLER,
    ISLEM_SONU_GUC_SECENEKLERI,
    _kompakt_combobox_ayarla,
    _rtl_gorunum_metni,
    _rtl_temiz_metin,
    _klasoru_sistemde_ac,
    _motor_secici_doldur,
    _sentez_dili_secici_olustur,
    _toplu_harekesiz_satir_onayi_al,
    diyalog_icin_otomatik_rol_haritasi_olustur,
    _tablo_satirini_vurgula,
    _guc_secici_kombo_olustur,
    IslemSonuGucSayacDialog,
    islem_sonu_guc_eylemini_calistir,
    _ortak_termal_mola_kontrolu,
    CokluKayitSecimDialog,
)

from ui.dialogue_workers import (
    DiyalogVeMetinOzelWorker,
    CokluGrupSentezWorker,
    DiyalogSesDenetimWorker,
)
from core.i18n import i18n as _i18n
from ui.i18n_bridge import (
    tr,
    tr_raw,
    fix_direction,
    bind_text,
    bind_tooltip,
    bind_format,
    bind_header_labels,
    add_combo_item,
    STATUS_READY,
    STATUS_EXISTING,
    STATUS_GENERATING,
    STATUS_CORRUPT,
    status_code_from_legacy,
    set_status_item,
    item_status_code,
    bind_status_column,
    status_is_ok,
    status_is_failed,
    status_highlight_type,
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

# Satır işlem hücresindeki "Dinle" butonunda üretilen ses yolunu tutan dinamik özellik
# (görünen metin / ipucu dile göre değiştiği için mantık metinden okunmaz).
_P_SES_YOLU = "lvLongtextAudioPath"


def _metin_durum_hucresi(kod: str, detay: str = "") -> QTableWidgetItem:
    """Dil-bağımsız durum koduyla yerelleştirilmiş tablo hücresi üretir."""
    return set_status_item(QTableWidgetItem(), kod, detay)

class UzunMetinAltSekmeMixin:
    def _alt_sekme_uzun_metin_olustur(self) -> QWidget:
        sayfa = QWidget()
        layout = QVBoxLayout(sayfa)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)

        # 4. Sekme ve Diyalog Sekmesi ile Birebir Uyumlu Yan Yana İkiz Kart Düzeni
        ust_kartlar_h = QHBoxLayout()
        ust_kartlar_h.setSpacing(10)

        adim1_kutu = QGroupBox()
        bind_text(adim1_kutu, "longtext.step1_title")
        adim1_v = QVBoxLayout(adim1_kutu)
        adim1_v.setContentsMargins(10, 8, 10, 8)
        adim1_v.setSpacing(6)

        adim1_ust = QHBoxLayout()
        adim1_ust.setSpacing(6)
        _lbl_md, self.cmb_metin_sentez_dili = _sentez_dili_secici_olustur(self.ana_pencere, "cmb_metin_sentez_dili", 168)
        adim1_ust.addWidget(_lbl_md)
        adim1_ust.addWidget(self.cmb_metin_sentez_dili)
        adim1_ust.addWidget(bind_text(QLabel(), "longtext.lbl_text"))
        self.cmb_hazir_metin = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_hazir_metin, 150)
        bind_tooltip(self.cmb_hazir_metin, "longtext.cmb_text_tip")
        self.cmb_hazir_metin.currentIndexChanged.connect(self._secili_metni_yukle)
        adim1_ust.addWidget(self.cmb_hazir_metin, stretch=1)
        adim1_v.addLayout(adim1_ust)

        adim1_alt = QHBoxLayout()
        adim1_alt.setSpacing(6)
        btn_harici_metin = QPushButton()
        bind_text(btn_harici_metin, "longtext.btn_open_file")
        btn_harici_metin.setFixedHeight(28)
        bind_tooltip(btn_harici_metin, "longtext.btn_open_file_tip")
        btn_harici_metin.setStyleSheet("background-color: #059669; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold;")
        btn_harici_metin.clicked.connect(self._disaridan_metin_dosyasi_ac)
        adim1_alt.addWidget(btn_harici_metin, stretch=1)

        btn_metin_demo = QPushButton()
        bind_text(btn_metin_demo, "longtext.btn_load_demo")
        btn_metin_demo.setFixedHeight(28)
        bind_tooltip(btn_metin_demo, "longtext.btn_load_demo_tip")
        btn_metin_demo.clicked.connect(self._metin_demo_yukle)
        adim1_alt.addWidget(btn_metin_demo)
        adim1_v.addLayout(adim1_alt)
        ust_kartlar_h.addWidget(adim1_kutu, stretch=1)

        adim2_kutu = QGroupBox()
        bind_text(adim2_kutu, "longtext.step2_title")
        adim2_v = QVBoxLayout(adim2_kutu)
        adim2_v.setContentsMargins(10, 8, 10, 8)
        adim2_v.setSpacing(6)

        adim2_ust = QHBoxLayout()
        adim2_ust.setSpacing(6)
        adim2_ust.addWidget(bind_text(QLabel(), "longtext.lbl_engine"))
        self.cmb_metin_motor = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_motor, 180)
        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        _motor_secici_doldur(self.cmb_metin_motor, aktif_m, dil_kodu=self.config_manager.user_settings.get("sentez_dili", "ar"))
        self.cmb_metin_motor.currentIndexChanged.connect(
            lambda: self._motor_tercihini_kaydet(self.cmb_metin_motor)
        )
        adim2_ust.addWidget(self.cmb_metin_motor, stretch=1)
        adim2_v.addLayout(adim2_ust)

        adim2_alt = QHBoxLayout()
        adim2_alt.setSpacing(6)
        adim2_alt.addWidget(bind_text(QLabel(), "longtext.lbl_narrator"))
        self.cmb_metin_anlatici = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_anlatici, 145)
        for ses in self.config_manager.voice_pool:
            self.cmb_metin_anlatici.addItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"]), ses["id"])
        adim2_alt.addWidget(self.cmb_metin_anlatici, stretch=1)

        btn_metin_kucult = QPushButton("A-")
        btn_metin_kucult.setFixedSize(44, 28)
        bind_tooltip(btn_metin_kucult, "longtext.btn_font_smaller_tip")
        btn_metin_kucult.clicked.connect(lambda: self._paragraf_yazi_boyutunu_degistir(-2))
        adim2_alt.addWidget(btn_metin_kucult)

        btn_metin_buyut = QPushButton("A+")
        btn_metin_buyut.setFixedSize(44, 28)
        bind_tooltip(btn_metin_buyut, "longtext.btn_font_larger_tip")
        btn_metin_buyut.clicked.connect(lambda: self._paragraf_yazi_boyutunu_degistir(+2))
        adim2_alt.addWidget(btn_metin_buyut)

        self.btn_metin_ifade_ekle = QPushButton()
        bind_text(self.btn_metin_ifade_ekle, "fazb.btn_insert_expr")
        self.btn_metin_ifade_ekle.setFixedHeight(28)
        bind_tooltip(self.btn_metin_ifade_ekle, "fazb.btn_insert_expr_tip")
        self.btn_metin_ifade_ekle.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; border-radius: 6px; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_metin_ifade_ekle.clicked.connect(self._metin_ifade_menusu_ac)
        adim2_alt.addWidget(self.btn_metin_ifade_ekle)

        btn_bol = QPushButton()
        bind_text(btn_bol, "longtext.btn_split")
        btn_bol.setFixedHeight(28)
        bind_tooltip(btn_bol, "longtext.btn_split_tip")
        btn_bol.setStyleSheet("background-color: #0284c7; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold;")
        btn_bol.clicked.connect(self._uzun_metni_parcalara_ayir_ve_tabloya_yaz)
        adim2_alt.addWidget(btn_bol)
        adim2_v.addLayout(adim2_alt)
        ust_kartlar_h.addWidget(adim2_kutu, stretch=1)

        layout.addLayout(ust_kartlar_h)

        # Orta Kutu: 4. Sekme ile Birebir Aynı Duygu Tonu, Çıktı Klasörü ve Checkpoint Ayarları
        metin_ayar_kutu = QGroupBox()
        bind_text(metin_ayar_kutu, "longtext.settings_title")
        m_ayar_bar = QHBoxLayout(metin_ayar_kutu)
        m_ayar_bar.setContentsMargins(10, 6, 10, 6)
        m_ayar_bar.setSpacing(8)

        m_ayar_bar.addWidget(bind_text(QLabel(), "longtext.lbl_tone"))
        self.cmb_metin_duygu = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_duygu, 145)
        for d_kod, d_bilgi in DUYGU_TONU_PROFILLERI.items():
            add_combo_item(self.cmb_metin_duygu, f"emotion.{d_kod}", d_kod, default=str(d_bilgi["ad"]))
        idx_oyku = self.cmb_metin_duygu.findData("oykuleyici_dingin")
        if idx_oyku >= 0:
            self.cmb_metin_duygu.setCurrentIndex(idx_oyku)
        bind_tooltip(self.cmb_metin_duygu, "longtext.cmb_emotion_tip")
        m_ayar_bar.addWidget(self.cmb_metin_duygu, stretch=1)

        self.chk_metin_mevcut_atla = QCheckBox()
        bind_text(self.chk_metin_mevcut_atla, "longtext.chk_skip_existing")
        self.chk_metin_mevcut_atla.setChecked(True)
        bind_tooltip(self.chk_metin_mevcut_atla, "longtext.chk_skip_existing_tip")
        m_ayar_bar.addWidget(self.chk_metin_mevcut_atla)

        m_ayar_bar.addWidget(bind_text(QLabel(), "longtext.lbl_output_folder"))
        self.edt_metin_ust_cikti = QLineEdit(str(self.config_manager.get_default_output_dir() / "metinler"))
        self.edt_metin_ust_cikti.setMinimumWidth(130)
        fix_direction(self.edt_metin_ust_cikti, "ltr")
        m_ayar_bar.addWidget(self.edt_metin_ust_cikti, stretch=1)

        btn_metin_cikti_sec = QPushButton()
        bind_text(btn_metin_cikti_sec, "longtext.btn_change_folder")
        btn_metin_cikti_sec.setFixedHeight(26)
        btn_metin_cikti_sec.clicked.connect(self._metin_ust_cikti_sec)
        m_ayar_bar.addWidget(btn_metin_cikti_sec)

        self.btn_metin_vakif = QPushButton()
        btn_metin_vakif = self.btn_metin_vakif
        bind_text(btn_metin_vakif, "longtext.btn_update_waqf")
        btn_metin_vakif.setFixedHeight(26)
        btn_metin_vakif.clicked.connect(self._metin_vakiflarini_guncelle)
        m_ayar_bar.addWidget(btn_metin_vakif)
        layout.addWidget(metin_ayar_kutu)

        self.txt_uzun_paragraf = QTextEdit()
        from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula
        qtextedit_yon_ve_hiza_uygula(self.txt_uzun_paragraf, rtl_mi=True, font=profesyonel_arapca_font_olustur(max(16, oturum_arapca_font_boyutu_getir() - 4)))
        self.txt_uzun_paragraf.setMaximumHeight(74)
        bind_placeholder(self.txt_uzun_paragraf, "ux16.ph_long_paragraph")
        layout.addWidget(self.txt_uzun_paragraf)

        # Tablo Üst Barı: 4. Sekme ve Diyalog Sekmesi ile Birebir Aynı Kuyruk Araç Çubuğu
        tablo_ust_bar = QHBoxLayout()
        tablo_ust_bar.setContentsMargins(2, 0, 2, 0)
        tablo_ust_bar.setSpacing(6)

        self.lbl_metin_sayac = QLabel()
        bind_text(self.lbl_metin_sayac, "longtext.queue_title")
        self.lbl_metin_sayac.setStyleSheet("color: #0284c7; font-weight: bold;")
        tablo_ust_bar.addWidget(self.lbl_metin_sayac)
        tablo_ust_bar.addStretch()

        tablo_ust_bar.addWidget(bind_text(QLabel(), "longtext.lbl_view"))
        self.cmb_metin_filtre = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_filtre, 175)
        add_combo_item(self.cmb_metin_filtre, "longtext.filter_all", "TUMU")
        add_combo_item(self.cmb_metin_filtre, "longtext.filter_selected", "SECILENLER")
        add_combo_item(self.cmb_metin_filtre, "longtext.filter_errors", "HATALILAR")
        add_combo_item(self.cmb_metin_filtre, "longtext.filter_done", "TAMAMLANANLAR")
        self.cmb_metin_filtre.currentIndexChanged.connect(self._metin_filtresini_uygula)
        tablo_ust_bar.addWidget(self.cmb_metin_filtre)

        self.btn_metin_harekele = QPushButton()
        btn_metin_harekele = self.btn_metin_harekele
        bind_text(btn_metin_harekele, "longtext.btn_auto_harakat")
        btn_metin_harekele.setFixedHeight(26)
        btn_metin_harekele.setStyleSheet("background-color: #059669; color: white; border: none; padding: 2px 10px;")
        bind_tooltip(btn_metin_harekele, "longtext.btn_auto_harakat_tip")
        btn_metin_harekele.clicked.connect(self._uzun_metni_otomatik_harekele)
        tablo_ust_bar.addWidget(btn_metin_harekele)

        btn_metin_hatali = QPushButton()
        bind_text(btn_metin_hatali, "longtext.btn_retry_errors")
        btn_metin_hatali.setFixedHeight(26)
        bind_tooltip(btn_metin_hatali, "longtext.btn_retry_errors_tip")
        btn_metin_hatali.clicked.connect(self._metin_hatalilari_uret)
        tablo_ust_bar.addWidget(btn_metin_hatali)
        
        btn_metin_denetle = QPushButton()
        bind_text(btn_metin_denetle, "longtext.btn_check_audio")
        btn_metin_denetle.setFixedHeight(26)
        bind_tooltip(btn_metin_denetle, "longtext.btn_check_audio_tip")
        btn_metin_denetle.clicked.connect(self._metin_mevcut_sesleri_denetle)
        tablo_ust_bar.addWidget(btn_metin_denetle)

        btn_cumle_ekle = QPushButton()
        bind_text(btn_cumle_ekle, "longtext.btn_add_row")
        btn_cumle_ekle.setFixedHeight(26)
        bind_tooltip(btn_cumle_ekle, "longtext.btn_add_row_tip")
        btn_cumle_ekle.clicked.connect(self._metin_bos_cumle_ekle)
        tablo_ust_bar.addWidget(btn_cumle_ekle)

        btn_cumle_sil = QPushButton()
        bind_text(btn_cumle_sil, "longtext.btn_delete_row")
        btn_cumle_sil.setFixedHeight(26)
        bind_tooltip(btn_cumle_sil, "longtext.btn_delete_row_tip")
        btn_cumle_sil.clicked.connect(self._metin_secili_cumle_sil)
        tablo_ust_bar.addWidget(btn_cumle_sil)

        btn_metin_kaynak_kaldir = QPushButton()
        bind_text(btn_metin_kaynak_kaldir, "longtext.btn_remove_source")
        btn_metin_kaynak_kaldir.setFixedHeight(26)
        bind_tooltip(btn_metin_kaynak_kaldir, "longtext.btn_remove_source_tip")
        btn_metin_kaynak_kaldir.setStyleSheet("background-color: #475569; color: white;")
        btn_metin_kaynak_kaldir.clicked.connect(self._metin_kaynagini_kaldir)
        tablo_ust_bar.addWidget(btn_metin_kaynak_kaldir)

        layout.addLayout(tablo_ust_bar)

        self.tablo_metin_cumleler = QTableWidget(0, 5)
        self.tablo_metin_cumleler.verticalHeader().setDefaultSectionSize(42)
        bind_header_labels(self.tablo_metin_cumleler, [
            "longtext.col_no",
            "longtext.col_original",
            "longtext.col_acoustic",
            "longtext.col_status",
            "longtext.col_actions",
        ])
        bind_status_column(self.tablo_metin_cumleler, 3)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.cellChanged.connect(self._metin_hucre_duzenlendi)
        layout.addWidget(self.tablo_metin_cumleler, stretch=1)

        alt_ust_bar = QHBoxLayout()
        alt_ust_bar.setSpacing(8)
        alt_ust_bar.addWidget(bind_text(QLabel(), "longtext.lbl_folder"))
        self.edt_metin_id = QLineEdit("metin_001")
        self.edt_metin_id.setFixedWidth(118)
        fix_direction(self.edt_metin_id, "ltr")
        alt_ust_bar.addWidget(self.edt_metin_id)

        alt_ust_bar.addWidget(bind_text(QLabel(), "longtext.lbl_breath"))
        self.spn_metin_bosluk = QSpinBox()
        self.spn_metin_bosluk.setRange(100, 1500)
        self.spn_metin_bosluk.setSingleStep(50)
        self.spn_metin_bosluk.setValue(300)
        self.spn_metin_bosluk.setSuffix(" ms")
        fix_direction(self.spn_metin_bosluk, "ltr")
        alt_ust_bar.addWidget(self.spn_metin_bosluk)

        self.chk_metin_birlestir = QCheckBox()
        bind_text(self.chk_metin_birlestir, "longtext.chk_merge")
        self.chk_metin_birlestir.setChecked(
            bool(self.config_manager.user_settings.get("metin_birlestir_aktif", True))
        )
        self.chk_metin_birlestir.toggled.connect(self._metin_birlestir_secimi_degisti)
        alt_ust_bar.addWidget(self.chk_metin_birlestir)

        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_merged_name"))
        self.edt_metin_birlesik_ad = QLineEdit(
            str(self.config_manager.user_settings.get("metin_birlesik_ad", "tamami") or "tamami")
        )
        self.edt_metin_birlesik_ad.setPlaceholderText("tamami")
        self.edt_metin_birlesik_ad.setFixedWidth(135)
        fix_direction(self.edt_metin_birlesik_ad, "ltr")
        self.edt_metin_birlesik_ad.setEnabled(self.chk_metin_birlestir.isChecked())
        self.edt_metin_birlesik_ad.textChanged.connect(self._metin_birlesik_ad_degisti)
        alt_ust_bar.addWidget(self.edt_metin_birlesik_ad)

        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_format"))
        self.cmb_metin_format = QComboBox()
        self.cmb_metin_format.addItem("MP3", "mp3")
        self.cmb_metin_format.addItem("WAV (24kHz)", "wav")
        self.cmb_metin_format.setFixedWidth(104)
        _m_kayitli_fmt = str(self.config_manager.user_settings.get("metin_cikti_format", "mp3") or "mp3").lower()
        _m_fmt_idx = self.cmb_metin_format.findData(_m_kayitli_fmt)
        if _m_fmt_idx >= 0:
            self.cmb_metin_format.setCurrentIndex(_m_fmt_idx)
        self.cmb_metin_format.currentIndexChanged.connect(self._metin_format_degisti)
        alt_ust_bar.addWidget(self.cmb_metin_format)

        alt_ust_bar.addStretch()

        alt_bar = QHBoxLayout()
        alt_bar.setSpacing(6)
        self.btn_metin_uret = QPushButton()
        bind_text(self.btn_metin_uret, "longtext.btn_generate")
        self.btn_metin_uret.setFixedHeight(34)
        self.btn_metin_uret.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_metin_uret.clicked.connect(lambda: self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=None))
        alt_bar.addWidget(self.btn_metin_uret)

        self.btn_metin_coklu_uret = QPushButton()
        bind_text(self.btn_metin_coklu_uret, "longtext.btn_multi_generate")  # '&' köprüde kaçırılır
        self.btn_metin_coklu_uret.setFixedHeight(34)
        self.btn_metin_coklu_uret.setStyleSheet(
            "QPushButton { background-color: #7c3aed; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_metin_coklu_uret.clicked.connect(self._coklu_metin_sec_ve_uret_diyalogu)
        alt_bar.addWidget(self.btn_metin_coklu_uret)

        self.btn_metin_duraklat = QPushButton()
        bind_text(self.btn_metin_duraklat, "common.pause")
        self.btn_metin_duraklat.setFixedHeight(34)
        self.btn_metin_duraklat.setEnabled(False)
        self.btn_metin_duraklat.clicked.connect(self._ozel_duraklat_veya_devam)
        alt_bar.addWidget(self.btn_metin_duraklat)

        self.btn_metin_durdur = QPushButton()
        bind_text(self.btn_metin_durdur, "common.stop")
        self.btn_metin_durdur.setFixedHeight(34)
        self.btn_metin_durdur.setEnabled(False)
        self.btn_metin_durdur.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
        self.btn_metin_durdur.clicked.connect(self._metin_durdur_veya_devam)
        alt_bar.addWidget(self.btn_metin_durdur)

        self.progress_metin = QProgressBar()
        self.progress_metin.setFixedHeight(26)
        self.progress_metin.setMinimumWidth(105)
        self.progress_metin.setRange(0, 100)
        self.progress_metin.setValue(0)
        bind_format(self.progress_metin, "longtext.progress_ready")
        alt_bar.addWidget(self.progress_metin, stretch=1)

        self.btn_metin_tam_dinle = QPushButton()
        bind_text(self.btn_metin_tam_dinle, "longtext.btn_play_all")
        self.btn_metin_tam_dinle.setFixedHeight(34)
        self.btn_metin_tam_dinle.setEnabled(False)
        self.btn_metin_tam_dinle.clicked.connect(lambda: self.ana_pencere.ses_dosyasini_cal(self.son_birlesik_metin_yolu))
        alt_bar.addWidget(self.btn_metin_tam_dinle)
        
        self.cmb_metin_guc = _guc_secici_kombo_olustur()
        self.cmb_metin_guc.setFixedHeight(34)
        alt_ust_bar.addWidget(self.cmb_metin_guc)

        self.btn_metin_klasor_ac = QPushButton()
        bind_text(self.btn_metin_klasor_ac, "longtext.btn_open_folder")
        self.btn_metin_klasor_ac.setFixedHeight(34)
        self.btn_metin_klasor_ac.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_metin_klasor_ac.clicked.connect(self._metin_cikti_klasorunu_ac)
        alt_ust_bar.addWidget(self.btn_metin_klasor_ac)

        layout.addLayout(alt_ust_bar)
        layout.addLayout(alt_bar)
        return sayfa

    def _metin_ust_cikti_sec(self) -> None:
        klasor = QFileDialog.getExistingDirectory(self, tr("longtext.okuma_metni_cikti_klasoru_sec"), self.edt_metin_ust_cikti.text())
        if klasor:
            self.edt_metin_ust_cikti.setText(klasor)

    def _metin_vakiflarini_guncelle(self) -> None:
        self._metin_tablo_yukleniyor = True
        try:
            duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
            for r in range(self.tablo_metin_cumleler.rowCount()):
                ar_it = self.tablo_metin_cumleler.item(r, 1)
                if ar_it and self.tablo_metin_cumleler.item(r, 2):
                    temiz_ar = _rtl_temiz_metin(ar_it.text())
                    ar_it.setText(_rtl_gorunum_metni(temiz_ar))
                    yeni_ak = arapca_akustik_metin_hazirla(temiz_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                    self.tablo_metin_cumleler.item(r, 2).setText(_rtl_gorunum_metni(yeni_ak))
        finally:
            self._metin_tablo_yukleniyor = False

    def _metin_filtresini_uygula(self) -> None:
        filtre = self.cmb_metin_filtre.currentData() or "TUMU"
        mevcut_gercek_idx = self.cmb_hazir_metin.currentData()
        self.cmb_hazir_metin.blockSignals(True)
        self.cmb_hazir_metin.clear()
        for i, m in enumerate(self.metin_listesi):
            if filtre == "SECILENLER" and self.secili_metin_indisleri and (i not in self.secili_metin_indisleri):
                continue
            isaret = "🎯 " if i in self.secili_metin_indisleri else ""
            from ui.i18n_bridge import _lv_translate_combo_or_cell_text
            _ham_mb = str(m.get('baslik_tr', ''))
            _cev_mb = _lv_translate_combo_or_cell_text(_ham_mb) or _ham_mb
            add_combo_item(self.cmb_hazir_metin, "dialogue.text", i, isaret=isaret, v1=m.get('id'), v2=_cev_mb)
        if mevcut_gercek_idx is not None:
            idx_bul = self.cmb_hazir_metin.findData(mevcut_gercek_idx)
            if idx_bul >= 0:
                self.cmb_hazir_metin.setCurrentIndex(idx_bul)
            elif self.cmb_hazir_metin.count() > 0:
                self.cmb_hazir_metin.setCurrentIndex(0)
        self.cmb_hazir_metin.blockSignals(False)

        gorunen = 0
        for r in range(self.tablo_metin_cumleler.rowCount()):
            kod = item_status_code(self.tablo_metin_cumleler.item(r, 3))
            gizle = False
            if filtre == "HATALILAR":
                gizle = not status_is_failed(kod)
            elif filtre == "TAMAMLANANLAR":
                gizle = not status_is_ok(kod)
            self.tablo_metin_cumleler.setRowHidden(r, gizle)
            if not gizle:
                gorunen += 1

        secili_not = tr("longtext.metin_secili", secili_metin_indisleri_count=len(self.secili_metin_indisleri)) if self.secili_metin_indisleri else ""
        bind_text(self.lbl_metin_sayac, "longtext.adim_3_okuma_metni_cumle", gorunen=gorunen, v1=self.tablo_metin_cumleler.rowCount(), metin_listesi_count=len(self.metin_listesi), secili_not=secili_not)

    def _metin_hatalilari_uret(self) -> None:
        hatali = [
            r for r in range(self.tablo_metin_cumleler.rowCount())
            if status_is_failed(item_status_code(self.tablo_metin_cumleler.item(r, 3)))
        ]
        if not hatali:
            QMessageBox.information(self, tr("batch.hatali_satir_yok"), tr("longtext.metin_tablosunda_yeniden_uretilecek_hata"))
            return
        self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=hatali)

    def _metin_cikti_uzantisi(self) -> str:
        fmt = str(self.cmb_metin_format.currentData() or 'mp3').lower() if hasattr(self, 'cmb_metin_format') else 'mp3'
        return '.wav' if fmt == 'wav' else '.mp3'

    def _metin_birlesik_dosya_adi_getir(self) -> str:
        ham = self.edt_metin_birlesik_ad.text().strip() if hasattr(self, 'edt_metin_birlesik_ad') else 'tamami'
        kok = re.sub(r'\.(mp3|wav)$', '', ham, flags=re.IGNORECASE).strip()
        temiz = guvenli_kimlik_temizle(kok, varsayilan='tamami')
        return f'{temiz}{self._metin_cikti_uzantisi()}'

    def _metin_format_degisti(self, _idx: int = 0) -> None:
        if hasattr(self, 'cmb_metin_format'):
            self.config_manager.user_settings['metin_cikti_format'] = str(self.cmb_metin_format.currentData() or 'mp3')

    def _metin_birlesik_ad_degisti(self, metin: str) -> None:
        self.config_manager.user_settings['metin_birlesik_ad'] = str(metin or '').strip() or 'tamami'

    def _metin_birlestir_secimi_degisti(self, aktif_mi: bool) -> None:
        self.config_manager.user_settings["metin_birlestir_aktif"] = bool(aktif_mi)
        if hasattr(self, 'edt_metin_birlesik_ad'):
            self.edt_metin_birlesik_ad.setEnabled(bool(aktif_mi))
        self.config_manager.save_user_settings()
        self.oturum_durumunu_kaydet()

    def _metin_mevcut_sesleri_denetle(self) -> None:
        m_id = guvenli_kimlik_temizle(self.edt_metin_id.text().strip(), varsayilan="metin_001")
        ust_kok = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))
        grup_klasor = guvenli_hedef_yol_cozumle(ust_kok, m_id)
        incelenen, bozuk_indisler = 0, []
        for r in range(self.tablo_metin_cumleler.rowCount()):
            arapca = _rtl_temiz_metin(self.tablo_metin_cumleler.item(r, 1).text() if self.tablo_metin_cumleler.item(r, 1) else "")
            no_it = self.tablo_metin_cumleler.item(r, 0)
            ozel_dosya = str(no_it.data(Qt.UserRole) or "") if no_it else ""
            _m_ext = self._metin_cikti_uzantisi()
            dosya_adi = (re.sub(r"\.(mp3|wav)$", "", ozel_dosya, flags=re.IGNORECASE) + _m_ext) if ozel_dosya else f"satir_{r + 1:02d}{_m_ext}"
            yol = grup_klasor / guvenli_kimlik_temizle(dosya_adi)
            if not yol.exists():
                continue
            incelenen += 1
            bozuk_mu, neden = ses_dosyasi_bozuk_mu(yol, kelime_sayisi=max(1, len(arapca.split())))
            if bozuk_mu:
                bozuk_indisler.append(r)
                try:
                    yol.unlink()
                except OSError:
                    pass
                self.tablo_metin_cumleler.setItem(r, 3, _metin_durum_hucresi(STATUS_CORRUPT, str(neden)[:22]))
                self.tablo_metin_cumleler.setCellWidget(r, 4, self._metin_islem_hucresi_olustur(r, ""))
                _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, "hata", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        if bozuk_indisler:
            if QMessageBox.question(
                self, tr("longtext.bozuk_cumle_sesi_tespit_edildi"),
                tr("longtext.taranan_cumleden_tanesi_cizirtili_bozuk", incelenen=incelenen, bozuk_indisler_count=len(bozuk_indisler)),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            ) == QMessageBox.Yes:
                self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=bozuk_indisler)
        else:
            QMessageBox.information(self, tr("dialogue.denetim_temiz"), tr("longtext.taranan_cumle_sesinin_tamami_saglam", incelenen=incelenen))

    def _metin_islem_hucresi_olustur(self, row_idx: int, uretilen_yol: str = "") -> QWidget:
        kutu = QWidget()
        h = QHBoxLayout(kutu)
        h.setContentsMargins(3, 2, 3, 2)
        h.setSpacing(4)

        if uretilen_yol and os.path.exists(uretilen_yol):
            btn_dinle = bind_text(QPushButton(), "batch.dinle")
            btn_dinle.setFixedHeight(26)
            bind_tooltip(btn_dinle, "longtext.uretilen_cumleyi_dinle", uretilen_yol=uretilen_yol)
            btn_dinle.setProperty(_P_SES_YOLU, uretilen_yol)
            btn_dinle.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 8px;")
            btn_dinle.clicked.connect(lambda checked=False, p=uretilen_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_dinle)

        btn_uret = bind_text(QPushButton(), "batch.yeniden" if (uretilen_yol and os.path.exists(uretilen_yol)) else "batch.uret")
        btn_uret.setFixedHeight(26)
        bind_tooltip(btn_uret, "longtext.yalnizca_bu_cumleyi_tek_basina")
        btn_uret.clicked.connect(lambda checked=False, r=row_idx: self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=[r]))
        h.addWidget(btn_uret)
        return kutu

    def _paragraf_yazi_boyutunu_degistir(self, fark: int) -> None:
        yeni = oturum_arapca_font_boyutu_ayarla(oturum_arapca_font_boyutu_getir() + fark)
        self.txt_uzun_paragraf.setFont(profesyonel_arapca_font_olustur(max(14, yeni - 3)))
        if hasattr(self.ana_pencere, "_arapca_font_boyutunu_uygula"):
            self.ana_pencere._arapca_font_boyutunu_uygula(yeni)

    def _uzun_metni_otomatik_harekele(self, hedef_indisler: Optional[List[int]] = None) -> None:
        if isinstance(hedef_indisler, list) and self.tablo_metin_cumleler.rowCount() > 0:
            self._metin_tablo_yukleniyor = True
            try:
                duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
                hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
                aktif_idx = self.cmb_hazir_metin.currentData()
                kaynak_satirlar = (
                    self.metin_listesi[aktif_idx].get("satirlar", [])
                    if (aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi))
                    else []
                )
                for r in sorted(set(hedef_indisler)):
                    if 0 <= r < self.tablo_metin_cumleler.rowCount() and self.tablo_metin_cumleler.item(r, 1):
                        mevcut = _rtl_temiz_metin(self.tablo_metin_cumleler.item(r, 1).text())
                        if mevcut and not arapca_hareke_analizi_yap(mevcut)["spark_uygun"]:
                            yeni_ar, _ = ArapcaHarekelemeMotoru.metni_otomatik_harekele(mevcut)
                            self.tablo_metin_cumleler.item(r, 1).setText(_rtl_gorunum_metni(yeni_ar))
                            yeni_ak = arapca_akustik_metin_hazirla(yeni_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                            if self.tablo_metin_cumleler.item(r, 2):
                                self.tablo_metin_cumleler.item(r, 2).setText(_rtl_gorunum_metni(yeni_ak))
                            if r < len(kaynak_satirlar):
                                kaynak_satirlar[r]["arapca"] = yeni_ar
            finally:
                self._metin_tablo_yukleniyor = False
            return

        paragraf = self.txt_uzun_paragraf.toPlainText().strip()
        if not paragraf:
            return
        yeni_p, _ = ArapcaHarekelemeMotoru.metni_otomatik_harekele(paragraf)
        self.txt_uzun_paragraf.setPlainText(yeni_p)
        self._uzun_metni_parcalara_ayir_ve_tabloya_yaz()

    def _metin_hucre_duzenlendi(self, row: int, col: int) -> None:
        if self._metin_tablo_yukleniyor or col != 1:
            return
        ar_item = self.tablo_metin_cumleler.item(row, 1)
        if not ar_item:
            return
        temiz_ar = _rtl_temiz_metin(ar_item.text())
        duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
        hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
        yeni_ak = arapca_akustik_metin_hazirla(temiz_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
        self._metin_tablo_yukleniyor = True
        try:
            ar_item.setText(_rtl_gorunum_metni(temiz_ar))
            if self.tablo_metin_cumleler.item(row, 2):
                self.tablo_metin_cumleler.item(row, 2).setText(_rtl_gorunum_metni(yeni_ak))
            aktif_idx = self.cmb_hazir_metin.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi):
                satirlar = self.metin_listesi[aktif_idx].get("satirlar", [])
                if 0 <= row < len(satirlar):
                    satirlar[row]["arapca"] = temiz_ar
        finally:
            self._metin_tablo_yukleniyor = False

    def _metin_cikti_klasorunu_ac(self) -> None:
        ust = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))
        m_id = guvenli_kimlik_temizle(self.edt_metin_id.text().strip(), varsayilan="")
        alt = ust / m_id if m_id else ust
        _klasoru_sistemde_ac(alt if alt.exists() else ust)

    def _metin_kaynagini_kaldir(self) -> None:
        self._ozel_islemi_durdur(sifirla_mi=True)
        self.metin_listesi.clear()
        self.secili_metin_indisleri.clear()
        self.cmb_hazir_metin.blockSignals(True)
        self.cmb_hazir_metin.clear()
        self.cmb_hazir_metin.blockSignals(False)
        self.txt_uzun_paragraf.clear()
        self.tablo_metin_cumleler.setRowCount(0)
        self.edt_metin_id.setText("")
        self.progress_metin.setValue(0)
        bind_format(self.progress_metin, "longtext.kaynak_kaldirildi_metin_bos")
        self._metin_filtresini_uygula()
        self.oturum_durumunu_kaydet()

    def _metin_demo_yukle(self) -> None:
        self._ozel_islemi_durdur(sifirla_mi=True)
        self._metin_demo_aktif_mi = True
        _dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        self.metin_listesi = get_passages_for_lang(_dil, GOMULU_DEMO_METINLER)
        self.secili_metin_indisleri.clear()
        idx_f = self.cmb_metin_filtre.findData("TUMU")
        if idx_f >= 0:
            self.cmb_metin_filtre.setCurrentIndex(idx_f)
        self._diyalog_ve_metin_secicilerini_yenile()
        self.oturum_durumunu_kaydet()

    def _disaridan_metin_dosyasi_ac(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            tr("longtext.okuma_metni_dosyasi_sec_json"),
            str(Path.home() / "Desktop"),
            tr_raw("longtext.metin_ve_json_dosyalari_json.filter"),
        )
        if not dosya:
            return
        try:
            yol = Path(dosya)
            if yol.suffix.lower() == ".json":
                with open(yol, "r", encoding="utf-8-sig") as f:
                    veri = json.load(f)
                if isinstance(veri, list) and veri and isinstance(veri[0], dict) and "satirlar" in veri[0]:
                    self._metin_demo_aktif_mi = False
                    self.metin_listesi = veri
                    self.secili_metin_indisleri.clear()
                    idx_f = self.cmb_metin_filtre.findData("TUMU")
                    if idx_f >= 0:
                        self.cmb_metin_filtre.setCurrentIndex(idx_f)
                    self._diyalog_ve_metin_secicilerini_yenile()
                    self.oturum_durumunu_kaydet()
                    QMessageBox.information(
                        self,
                        tr("longtext.metinler_yuklendi"),
                        tr("longtext.toplam_okuma_metni_basariyla_yuklendi", veri_count=len(veri)),
                    )
                    return
            with open(yol, "r", encoding="utf-8-sig") as f:
                icerik = f.read().strip()
            if icerik:
                yeni_id = guvenli_kimlik_temizle(yol.stem, varsayilan="metin_ozel")
                cumleler = dil_cumlelere_bol(icerik, dil_kodu=self.config_manager.user_settings.get("sentez_dili", "ar"))
                yeni_kayit = {
                    "id": yeni_id,
                    "baslik_tr": tr("longtext.ozel_metin", stem=yol.stem),
                    "satirlar": [{"sira": i + 1, "arapca": c} for i, c in enumerate(cumleler)],
                }
                self._metin_demo_aktif_mi = False
                self._metin_demo_aktif_mi = False
                self.metin_listesi.append(yeni_kayit)
                self._diyalog_ve_metin_secicilerini_yenile()
                self.cmb_hazir_metin.setCurrentIndex(len(self.metin_listesi) - 1)
                self.oturum_durumunu_kaydet()
        except Exception as e:
            QMessageBox.critical(self, tr("common.error"), tr("longtext.metin_dosyasi_okunamadi", e=e))

    def _coklu_grup_degisti_metin(self, grup_id: str) -> None:
        """Çoklu metin üretimi sırasında aktif okuma metnini ekranda canlı olarak açar."""
        for i, m in enumerate(self.metin_listesi):
            if str(m.get("id", "")) == str(grup_id):
                idx_cmb = self.cmb_hazir_metin.findData(i)
                if idx_cmb >= 0:
                    self.cmb_hazir_metin.setCurrentIndex(idx_cmb)
                else:
                    self._metni_dogrudan_tabloya_yaz(m)
                break

    def _metin_bos_cumle_ekle(self) -> None:
        self._metin_tablo_yukleniyor = True
        try:
            r_idx = self.tablo_metin_cumleler.rowCount()
            self.tablo_metin_cumleler.insertRow(r_idx)
            arapca_font = profesyonel_arapca_font_olustur(16)
            duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
            _dil_mr = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
            ar = dil_ornek_metin_getir(_dil_mr, "cumle")
            ak = arapca_akustik_metin_hazirla(ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)

            no_it = QTableWidgetItem(f"{r_idx + 1}")
            no_it.setData(Qt.UserRole, f"satir_{r_idx + 1:02d}.mp3")
            self.tablo_metin_cumleler.setItem(r_idx, 0, no_it)

            _rtl_mr = sentez_dili_rtl_mi(_dil_mr)
            orij_item = QTableWidgetItem(_rtl_gorunum_metni(ar))
            orij_item.setFont(arapca_font if _rtl_mr else QFont("Segoe UI", 10))
            orij_item.setTextAlignment(((Qt.AlignRight if _rtl_mr else Qt.AlignLeft) | Qt.AlignAbsolute) | Qt.AlignVCenter)
            self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

            ak_item = QTableWidgetItem(_rtl_gorunum_metni(ak))
            ak_item.setFont(arapca_font)
            ak_item.setTextAlignment((Qt.AlignRight | Qt.AlignAbsolute) | Qt.AlignVCenter)
            ak_item.setForeground(QColor("#10b981"))
            self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

            self.tablo_metin_cumleler.setItem(r_idx, 3, _metin_durum_hucresi(STATUS_READY))
            self.tablo_metin_cumleler.setCellWidget(r_idx, 4, self._metin_islem_hucresi_olustur(r_idx, ""))

            aktif_idx = self.cmb_hazir_metin.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi):
                self.metin_listesi[aktif_idx].setdefault("satirlar", []).append({"sira": r_idx + 1, "arapca": ar})
            self._metin_filtresini_uygula()
        finally:
            self._metin_tablo_yukleniyor = False

    def _metin_secili_cumle_sil(self) -> None:
        if self.ozel_worker is not None and self.ozel_worker.isRunning():
            QMessageBox.warning(self, tr("batch.islem_suruyor"), tr("dialogue.seslendirme_devam_ederken_satir_silineme"))
            return
        secili = self.tablo_metin_cumleler.currentRow()
        if secili < 0:
            QMessageBox.information(self, tr("batch.satir_secilmedi"), tr("longtext.lutfen_silmek_istediginiz_cumle_satirina"))
            return

        aktif_idx = self.cmb_hazir_metin.currentData()
        if aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi):
            satirlar = self.metin_listesi[aktif_idx].get("satirlar", [])
            if 0 <= secili < len(satirlar):
                satirlar.pop(secili)

        self._metin_tablo_yukleniyor = True
        try:
            self.tablo_metin_cumleler.removeRow(secili)
            for r_i in range(self.tablo_metin_cumleler.rowCount()):
                if self.tablo_metin_cumleler.item(r_i, 0):
                    self.tablo_metin_cumleler.item(r_i, 0).setText(str(r_i + 1))
                uretilen_yol = ""
                mevcut_w = self.tablo_metin_cumleler.cellWidget(r_i, 4)
                if isinstance(mevcut_w, QWidget):
                    for btn in mevcut_w.findChildren(QPushButton):
                        # Ses yolu görünen metinden değil, dil-bağımsız dinamik özellikten okunur.
                        yol_ozellik = btn.property(_P_SES_YOLU)
                        if yol_ozellik:
                            uretilen_yol = str(yol_ozellik)
                            break
                self.tablo_metin_cumleler.setCellWidget(r_i, 4, self._metin_islem_hucresi_olustur(r_i, uretilen_yol))
            self._metin_filtresini_uygula()
        finally:
            self._metin_tablo_yukleniyor = False

    def _secili_metni_yukle(self) -> None:
        idx = self.cmb_hazir_metin.currentData()
        if idx is None or idx < 0 or idx >= len(self.metin_listesi):
            return
        self._metni_dogrudan_tabloya_yaz(self.metin_listesi[idx])

    def _metni_dogrudan_tabloya_yaz(self, metin: Dict[str, Any]) -> None:
        m_id = guvenli_kimlik_temizle(str(metin.get("id", "metin_001")))
        self.edt_metin_id.setText(m_id)
        ozel_anlatici = ses_secimi_kodunu_cozumle(
            str(metin.get("anlatici_ref_id") or metin.get("ses_secimi") or "")
        )
        if ozel_anlatici and ozel_anlatici not in ("otomatik", "", "IKISI"):
            idx_anl = self.cmb_metin_anlatici.findData(ozel_anlatici)
            if idx_anl >= 0:
                self.cmb_metin_anlatici.setCurrentIndex(idx_anl)
        satir_nesneleri = metin.get("satirlar", [])
        cumleler = [_rtl_temiz_metin(str(s.get("arapca", ""))) for s in satir_nesneleri if s.get("arapca")]
        self.txt_uzun_paragraf.setPlainText("\n".join(cumleler))

        ust_kok = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))
        grup_klasor = guvenli_hedef_yol_cozumle(ust_kok, m_id)

        self._metin_tablo_yukleniyor = True
        try:
            self.tablo_metin_cumleler.setRowCount(len(satir_nesneleri))
            arapca_font = profesyonel_arapca_font_olustur(16)
            duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))

            for r_idx, s in enumerate(satir_nesneleri):
                c = _rtl_temiz_metin(str(s.get("arapca", "")))
                akustik = arapca_akustik_metin_hazirla(c, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)

                ozel_dosya_ham = str(s.get("ses_dosyasi") or s.get("dosya_adi") or "").strip()
                ozel_dosya = os.path.basename(ozel_dosya_ham.replace("\\", "/")) if ozel_dosya_ham else f"satir_{r_idx + 1:02d}.mp3"
                if not ozel_dosya.lower().endswith((".mp3", ".wav")):
                    ozel_dosya += ".mp3"
                olasi_yol = grup_klasor / guvenli_kimlik_temizle(ozel_dosya)
                mevcut_yol_str = str(olasi_yol) if (olasi_yol.exists() and olasi_yol.stat().st_size > 2000) else ""

                no_it = QTableWidgetItem(f"{r_idx + 1}")
                no_it.setData(Qt.UserRole, ozel_dosya)
                self.tablo_metin_cumleler.setItem(r_idx, 0, no_it)

                _rtl_mc = sentez_dili_rtl_mi(self.config_manager.user_settings.get("sentez_dili", "ar"))
                orij_item = QTableWidgetItem(_rtl_gorunum_metni(c))
                orij_item.setFont(arapca_font if _rtl_mc else QFont("Segoe UI", 10))
                orij_item.setTextAlignment(((Qt.AlignRight if _rtl_mc else Qt.AlignLeft) | Qt.AlignAbsolute) | Qt.AlignVCenter)
                self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment((Qt.AlignRight | Qt.AlignAbsolute) | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

                durum_kodu = STATUS_EXISTING if mevcut_yol_str else STATUS_READY
                self.tablo_metin_cumleler.setItem(r_idx, 3, _metin_durum_hucresi(durum_kodu))
                self.tablo_metin_cumleler.setCellWidget(r_idx, 4, self._metin_islem_hucresi_olustur(r_idx, mevcut_yol_str))

            bind_text(self.lbl_metin_sayac, "longtext.adim_3_okuma_metni_cumle_2", satir_nesneleri_count=len(satir_nesneleri), m_id=m_id)
            if self.ozel_worker is None or not self.ozel_worker.isRunning():
                bind_format(self.progress_metin, "batch.hazir_p")
        finally:
            self._metin_tablo_yukleniyor = False

    def _metin_ifade_menusu_ac(self) -> None:
        from ui.expressive_widgets import ifade_ekle_menusu_goster, tabloya_ifade_menusu_goster
        if self.txt_uzun_paragraf.toPlainText().strip() or self.tablo_metin_cumleler.rowCount() == 0:
            ifade_ekle_menusu_goster(
                dugme=self.btn_metin_ifade_ekle,
                editor=self.txt_uzun_paragraf,
                aktif_motor_getir=lambda: str(self.cmb_metin_motor.currentData() or "SPARK_ARABIC"),
                koyu_tema=getattr(self, "koyu_tema", True),
                dil_kodu=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
                parent_win=self,
            )
        else:
            tabloya_ifade_menusu_goster(
                dugme=self.btn_metin_ifade_ekle,
                tablo=self.tablo_metin_cumleler,
                metin_sutunu=1,
                aktif_motor_getir=lambda: str(self.cmb_metin_motor.currentData() or "SPARK_ARABIC"),
                koyu_tema=getattr(self, "koyu_tema", True),
                dil_kodu=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
                parent_win=self,
            )

    def _uzun_metni_parcalara_ayir_ve_tabloya_yaz(self) -> None:
        self._metin_tablo_yukleniyor = True
        try:
            paragraf = _rtl_temiz_metin(self.txt_uzun_paragraf.toPlainText())
            cumleler = dil_cumlelere_bol(paragraf, dil_kodu=self.config_manager.user_settings.get("sentez_dili", "ar"))
            self.tablo_metin_cumleler.setRowCount(len(cumleler))
            arapca_font = profesyonel_arapca_font_olustur(16)
            duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))

            for r_idx, c in enumerate(cumleler):
                akustik = arapca_akustik_metin_hazirla(c, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                no_it = QTableWidgetItem(f"{r_idx + 1}")
                no_it.setData(Qt.UserRole, f"satir_{r_idx + 1:02d}.mp3")
                self.tablo_metin_cumleler.setItem(r_idx, 0, no_it)

                _rtl_mc = sentez_dili_rtl_mi(self.config_manager.user_settings.get("sentez_dili", "ar"))
                orij_item = QTableWidgetItem(_rtl_gorunum_metni(c))
                orij_item.setFont(arapca_font if _rtl_mc else QFont("Segoe UI", 10))
                orij_item.setTextAlignment(((Qt.AlignRight if _rtl_mc else Qt.AlignLeft) | Qt.AlignAbsolute) | Qt.AlignVCenter)
                self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment((Qt.AlignRight | Qt.AlignAbsolute) | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

                self.tablo_metin_cumleler.setItem(r_idx, 3, _metin_durum_hucresi(STATUS_READY))
                self.tablo_metin_cumleler.setCellWidget(r_idx, 4, self._metin_islem_hucresi_olustur(r_idx, ""))

            aktif_idx = self.cmb_hazir_metin.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi):
                self.metin_listesi[aktif_idx]["satirlar"] = [
                    {"sira": i + 1, "arapca": c} for i, c in enumerate(cumleler)
                ]
            self._metin_filtresini_uygula()
        finally:
            self._metin_tablo_yukleniyor = False

    def _uzun_metin_sentez_ve_birlestir_baslat(self, sadece_satirlar: Optional[List[int]] = None) -> None:
        if self.tablo_metin_cumleler.rowCount() == 0:
            self._uzun_metni_parcalara_ayir_ve_tabloya_yaz()
        if self.tablo_metin_cumleler.rowCount() == 0:
            QMessageBox.warning(self, tr("dialogue.metin_bos"), tr("longtext.lutfen_seslendirilecek_bir_arapca_metin"))
            return
        if not self._ozel_isci_hazirla_ve_bekle():
            return

        anlatici_id = self.cmb_metin_anlatici.currentData() or "ref_erkek_1"
        secilen_motor = self.cmb_metin_motor.currentData() or "SPARK_ARABIC"
        if hasattr(self.ana_pencere, 'motor_hazirlik_kontrol_et'):
            secilen_motor = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor)
            if not secilen_motor:
                return
        kontrol_satirlari = sadece_satirlar if sadece_satirlar is not None else list(range(self.tablo_metin_cumleler.rowCount()))

        if sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar")) and secilen_motor == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
            harekesiz_say = sum(
                1 for r in kontrol_satirlari
                if self.tablo_metin_cumleler.item(r, 1)
                and _rtl_temiz_metin(self.tablo_metin_cumleler.item(r, 1).text())
                and not arapca_hareke_analizi_yap(_rtl_temiz_metin(self.tablo_metin_cumleler.item(r, 1).text()))["spark_uygun"]
            )
            if harekesiz_say > 0:
                karar = _toplu_harekesiz_satir_onayi_al(self, harekesiz_say, len(kontrol_satirlari))
                if karar == "IPTAL":
                    return
                if karar == "OTOMATIK_HAREKELE":
                    self._uzun_metni_otomatik_harekele(hedef_indisler=sadece_satirlar)
                elif karar == "DIREKT_TTS_GEC":
                    secilen_motor = "FAST_DIRECT_TTS"
                    idx_m = self.cmb_metin_motor.findData("FAST_DIRECT_TTS")
                    if idx_m >= 0:
                        self.cmb_metin_motor.setCurrentIndex(idx_m)

        satirlar: List[Dict[str, Any]] = []
        for r_idx in range(self.tablo_metin_cumleler.rowCount()):
            arapca = _rtl_temiz_metin(self.tablo_metin_cumleler.item(r_idx, 1).text() if self.tablo_metin_cumleler.item(r_idx, 1) else "")
            akustik = _rtl_temiz_metin(self.tablo_metin_cumleler.item(r_idx, 2).text() if self.tablo_metin_cumleler.item(r_idx, 2) else "")
            no_it = self.tablo_metin_cumleler.item(r_idx, 0)
            ozel_dosya = str(no_it.data(Qt.UserRole) or "") if no_it else ""
            _m_ext = self._metin_cikti_uzantisi()
            dosya_adi = (re.sub(r"\.(mp3|wav)$", "", ozel_dosya, flags=re.IGNORECASE) + _m_ext) if ozel_dosya else f"satir_{r_idx + 1:02d}{_m_ext}"
            satirlar.append({
                "arapca": arapca,
                "akustik": (akustik or arapca_akustik_metin_hazirla(arapca)) if arapca else "",
                "ref_id": anlatici_id,
                "dosya_adi": dosya_adi,
            })

        if not any(s.get("arapca") for s in satirlar):
            QMessageBox.warning(self, tr("dialogue.metin_bos"), tr("longtext.seslendirilecek_dolu_bir_cumle_satiri"))
            return

        m_id = guvenli_kimlik_temizle(self.edt_metin_id.text().strip(), varsayilan="metin_001")
        ust_kok = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))
        cikti_klasor = guvenli_hedef_yol_cozumle(ust_kok, m_id)
        preset = self.config_manager.get_preset("uzun_metin")

        self.btn_metin_uret.setEnabled(False)
        self.btn_metin_coklu_uret.setEnabled(False)
        self._aktif_ozel_sekme = 'metin'
        self._son_metin_coklu = False
        self._son_metin_satirlar = list(sadece_satirlar) if sadece_satirlar is not None else None
        self.btn_metin_duraklat.setEnabled(True)
        self._ozel_durdur_butonu_ayarla('metin', 'durdur')
        self.progress_metin.setValue(2)
        bind_format(self.progress_metin, "dialogue.baslatiliyor_p")
        
        self._son_metin_tek_satir_mi = bool(sadece_satirlar is not None and len(sadece_satirlar) <= 1)
        
        worker = DiyalogVeMetinOzelWorker(
            ana_pencere=self.ana_pencere,
            satirlar=satirlar,
            mod_kodu="uzun_metin",
            secilen_motor_tipi=secilen_motor,
            cikti_klasoru=cikti_klasor,
            birlesik_dosya_adi=self._metin_birlesik_dosya_adi_getir(),
            bosluk_ms=int(self.spn_metin_bosluk.value()),
            hiz=float(preset.get("hiz", 0.92)),
            temperature=float(preset.get("temperature", 0.54)),
            referans_ses_kullan=(secilen_motor != "FAST_DIRECT_TTS"),
            birlestir_aktif=self.chk_metin_birlestir.isChecked(),
            secilen_duygu_tonu=self.cmb_metin_duygu.currentData() or "oykuleyici_dingin",
            mevcut_sesleri_atla=self.chk_metin_mevcut_atla.isChecked() if sadece_satirlar is None else False,
            sadece_secili_satirlar=sadece_satirlar,
        )
        self.ozel_worker = worker
        self._bekleyen_ozel_isciler.append(worker)
        worker.ilerleme_sinyali.connect(lambda t, top, m, w=worker: self._metin_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None)
        worker.satir_durum_sinyali.connect(lambda i, d, y, w=worker: self._metin_satir_durumu_guncelle(i, d, y) if w is self.ozel_worker else None)
        worker.tamamlandi_sinyali.connect(lambda b, m, y, w=worker: self._metin_birlestirme_tamamlandi(b, m, y) if w is self.ozel_worker else None)
        worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
        worker.start()

    def _coklu_metin_sec_ve_uret_diyalogu(self) -> None:
        if not self.metin_listesi:
            QMessageBox.warning(self, tr("longtext.metin_yok"), tr("longtext.lutfen_once_dosya_ac_veya"))
            return

        dlg = CokluKayitSecimDialog(
            self.metin_listesi,
            baslik=tr("longtext.coklu_okuma_metni_secimi_ayri"),
            varsayilan_hepsi_secili=False if self.secili_metin_indisleri else True,
            onceden_secili_indisler=self.secili_metin_indisleri,
            koyu_tema=self.koyu_tema,
            parent=self,
        )
        if dlg.exec() != QDialog.Accepted or not dlg.secilen_indisler:
            return

        self.secili_metin_indisleri = set(dlg.secilen_indisler)
        idx_f = self.cmb_metin_filtre.findData("SECILENLER")
        if idx_f >= 0:
            self.cmb_metin_filtre.setCurrentIndex(idx_f)
        self._metin_filtresini_uygula()

        ilk_idx = dlg.secilen_indisler[0]
        idx_cmb = self.cmb_hazir_metin.findData(ilk_idx)
        if idx_cmb >= 0:
            self.cmb_hazir_metin.setCurrentIndex(idx_cmb)
            self._secili_metni_yukle()

        if not dlg.hemen_uret_istendi:
            return
        if not self._ozel_isci_hazirla_ve_bekle():
            return

        secilenler = [self.metin_listesi[i] for i in dlg.secilen_indisler]
        secilen_motor = self.cmb_metin_motor.currentData() or "SPARK_ARABIC"
        if hasattr(self.ana_pencere, 'motor_hazirlik_kontrol_et'):
            secilen_motor = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor)
            if not secilen_motor:
                return
        if sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar")) and secilen_motor == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
            toplam_s = sum(len(g.get("satirlar", [])) for g in secilenler)
            harekesiz_s = sum(
                1 for g in secilenler for s in g.get("satirlar", [])
                if s.get("arapca") and not arapca_hareke_analizi_yap(_rtl_temiz_metin(str(s.get("arapca", ""))))["spark_uygun"]
            )
            if harekesiz_s > 0:
                karar = _toplu_harekesiz_satir_onayi_al(self, harekesiz_s, max(1, toplam_s))
                if karar == "IPTAL":
                    return
                if karar == "OTOMATIK_HAREKELE":
                    for g in secilenler:
                        for s in g.get("satirlar", []):
                            mevcut_ar = _rtl_temiz_metin(str(s.get("arapca", "")))
                            if mevcut_ar and not arapca_hareke_analizi_yap(mevcut_ar)["spark_uygun"]:
                                yeni_ar, _ = ArapcaHarekelemeMotoru.metni_otomatik_harekele(mevcut_ar)
                                if yeni_ar:
                                    s["arapca"] = yeni_ar
                    self._secili_metni_yukle()
                elif karar == "DIREKT_TTS_GEC":
                    secilen_motor = "FAST_DIRECT_TTS"
                    idx_m = self.cmb_metin_motor.findData("FAST_DIRECT_TTS")
                    if idx_m >= 0:
                        self.cmb_metin_motor.setCurrentIndex(idx_m)

        anlatici_id = self.cmb_metin_anlatici.currentData() or "ref_erkek_1"
        ust_klasor = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))

        self.btn_metin_uret.setEnabled(False)
        self.cmb_hazir_metin.setEnabled(False)
        self.btn_metin_coklu_uret.setEnabled(False)
        self._aktif_ozel_sekme = 'metin'
        self._son_metin_coklu = True
        self._son_metin_satirlar = None
        self.btn_metin_duraklat.setEnabled(True)
        self._ozel_durdur_butonu_ayarla('metin', 'durdur')
        self.progress_metin.setValue(2)
        bind_format(self.progress_metin, "dialogue.coklu_uretim_baslatiliyor_p")
        
        self._son_metin_tek_satir_mi = False
        
        worker = CokluGrupSentezWorker(
            ana_pencere=self.ana_pencere,
            secilen_gruplar=secilenler,
            mod_kodu="uzun_metin",
            secilen_motor_tipi=secilen_motor,
            ust_cikti_klasoru=ust_klasor,
            birlesik_dosya_adi=self._metin_birlesik_dosya_adi_getir(),
            bosluk_ms=int(self.spn_metin_bosluk.value()),
            varsayilan_anlatici_id=anlatici_id,
            birlestir_aktif=self.chk_metin_birlestir.isChecked(),
            secilen_duygu_tonu=self.cmb_metin_duygu.currentData() or "oykuleyici_dingin",
            mevcut_sesleri_atla=self.chk_metin_mevcut_atla.isChecked(),
        )
        self.ozel_worker = worker
        self._bekleyen_ozel_isciler.append(worker)
        worker.grup_degisti_sinyali.connect(lambda g_id, w=worker: self._coklu_grup_degisti_metin(g_id) if w is self.ozel_worker else None)
        worker.satir_durum_sinyali.connect(lambda i, d, y, w=worker: self._metin_satir_durumu_guncelle(i, d, y) if w is self.ozel_worker else None)
        worker.ilerleme_sinyali.connect(lambda t, top, m, w=worker: self._metin_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None)
        worker.tamamlandi_sinyali.connect(lambda b, m, y, w=worker: self._metin_birlestirme_tamamlandi(b, m, y) if w is self.ozel_worker else None)
        worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
        worker.start()

    def _metin_ilerleme_guncelle(self, tamam: int, toplam: int, mesaj: str) -> None:
        yuzde = int(round((tamam / float(max(1, toplam))) * 100))
        self.progress_metin.setValue(yuzde)
        self.progress_metin.setFormat(f"%p% — {mesaj[:48]}")

    def _metin_satir_durumu_guncelle(self, idx: int, durum: str, dosya_yolu: str) -> None:
        if idx < 0 or idx >= self.tablo_metin_cumleler.rowCount():
            return
        # İşçi yükü: "STATUS_X", "STATUS_X|detay" veya eski Türkçe metin → dil-bağımsız kod
        kod, detay = status_code_from_legacy(durum)
        self.tablo_metin_cumleler.setItem(idx, 3, _metin_durum_hucresi(kod, detay))
        if kod == STATUS_GENERATING:
            for r in range(self.tablo_metin_cumleler.rowCount()):
                if r != idx:
                    eski_kod = item_status_code(self.tablo_metin_cumleler.item(r, 3))
                    eski_tip = "tamam" if status_is_ok(eski_kod) else ("hata" if status_is_failed(eski_kod) else "normal")
                    _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, eski_tip, self.koyu_tema, metin_sutunlari=(0, 1, 3))
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "aktif", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        elif status_is_ok(kod):
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "tamam", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        elif status_is_failed(kod):
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "hata", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        else:
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "normal", self.koyu_tema, metin_sutunlari=(0, 1, 3))

        if dosya_yolu and os.path.exists(dosya_yolu):
            self.tablo_metin_cumleler.setCellWidget(idx, 4, self._metin_islem_hucresi_olustur(idx, dosya_yolu))

    def _metin_birlestirme_tamamlandi(self, basarili: bool, mesaj: str, birlesik_yol: str) -> None:
        self.cmb_hazir_metin.setEnabled(True)
        self.btn_metin_uret.setEnabled(True)
        self.btn_metin_coklu_uret.setEnabled(True)
        self.btn_metin_duraklat.setEnabled(False)
        bind_text(self.btn_metin_duraklat, "common.pause")
        if basarili:
            self._ozel_durdur_butonu_ayarla('metin', 'pasif')
        elif self._metin_kalan_satirlar():
            self._ozel_durdur_butonu_ayarla('metin', 'devam')
        else:
            self._ozel_durdur_butonu_ayarla('metin', 'pasif')
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

        if basarili:
            self.progress_metin.setValue(100)
            bind_format(self.progress_metin, "dialogue.tamamlandi_100")
            if birlesik_yol and os.path.exists(birlesik_yol):
                self.son_birlesik_metin_yolu = birlesik_yol
                self.ana_pencere.son_erkek_veya_tek_ses = birlesik_yol
                self.btn_metin_tam_dinle.setEnabled(True)

            guc = self.cmb_metin_guc.currentData() if hasattr(self, "cmb_metin_guc") else "YOK"
            if guc and guc != "YOK" and not getattr(self, "_son_metin_tek_satir_mi", False):
                islem_sonu_guc_eylemini_calistir(self.ana_pencere, str(guc), mesaj)
                return

            if birlesik_yol and os.path.exists(birlesik_yol):
                self.ana_pencere.ses_dosyasini_cal(birlesik_yol)
        else:
            bind_format(self.progress_metin, "common.stopped_can_resume" if getattr(self, '_metin_devam_modu', False) else "common.stopped_ready")
            # Durdurma kararı mesaj metninden değil, işçinin dil-bağımsız sonuç kodundan okunur.
            w = self.ozel_worker
            kullanici_durdurdu = bool(getattr(w, "kullanici_durdurdu", False)) or getattr(w, "sonuc_kodu", "") == "STOPPED"
            if not kullanici_durdurdu:
                QMessageBox.warning(self, tr("longtext.diyalog_metin_uyarisi"), mesaj)
