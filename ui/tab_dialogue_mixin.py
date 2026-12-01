#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Tab 5A: Multi-Role Dialogue Studio Mixin
"""
from core.i18n import tr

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

from core.language_phonetics import sentez_dili_arapca_mi
from core.language_phonetics import dil_ornek_metin_getir, sentez_dili_rtl_mi
from core.multilingual_datasets import get_dialogues_for_lang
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
from ui.i18n_bridge import (
    tr,
    tr_raw,
    fix_direction,
    bind_text,
    bind_tooltip,
    bind_title,
    bind_format,
    bind_header_labels,
    add_combo_item,
    STATUS_READY,
    STATUS_EXISTING,
    STATUS_GENERATING,
    STATUS_CORRUPT,
    STATUS_NOT_GENERATED,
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

# Üretilen ses yolunu satır işlem butonunda dil-bağımsız tutan Qt dinamik özelliği
_SES_YOLU_OZELLIGI = "lvGeneratedAudioPath"


def _durum_vurgu_tipi(item: Optional[QTableWidgetItem], aktif_izinli: bool = False) -> str:
    """Durum hücresinin koduna göre ``_tablo_satirini_vurgula`` tipi.

    Eski davranış korunur: yalnızca o an üretilen satır "aktif" vurgulanır; diğer
    durumlarda 🎙️ (üretiliyor) satırı "normal" görünür.
    """
    tip = status_highlight_type(item_status_code(item))
    if tip == "aktif" and not aktif_izinli:
        return "normal"
    return tip


class DiyalogAltSekmeMixin:
    def _alt_sekme_diyalog_olustur(self) -> QWidget:
        sayfa = QWidget()
        layout = QVBoxLayout(sayfa)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)

        # 4. Sekme ile Birebir Uyumlu Yan Yana İkiz Kart Düzeni (Adım 1 ve Adım 2)
        ust_kartlar_h = QHBoxLayout()
        ust_kartlar_h.setSpacing(10)

        adim1_kutu = QGroupBox()
        bind_title(adim1_kutu, "dialogue.step1_title")
        adim1_v = QVBoxLayout(adim1_kutu)
        adim1_v.setContentsMargins(10, 8, 10, 8)
        adim1_v.setSpacing(6)

        adim1_ust = QHBoxLayout()
        adim1_ust.setSpacing(6)
        _lbl_dd, self.cmb_diyalog_sentez_dili = _sentez_dili_secici_olustur(self.ana_pencere, "cmb_diyalog_sentez_dili", 168)
        adim1_ust.addWidget(_lbl_dd)
        adim1_ust.addWidget(self.cmb_diyalog_sentez_dili)
        adim1_ust.addWidget(bind_text(QLabel(), "dialogue.lbl_dialogue"))
        self.cmb_hazir_diyalog = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_hazir_diyalog, 160)
        bind_tooltip(self.cmb_hazir_diyalog, "dialogue.cmb_dialogue_tip")
        self.cmb_hazir_diyalog.currentIndexChanged.connect(self._secili_diyalogu_tabloya_yukle)
        adim1_ust.addWidget(self.cmb_hazir_diyalog, stretch=1)
        adim1_v.addLayout(adim1_ust)

        adim1_alt = QHBoxLayout()
        adim1_alt.setSpacing(6)
        btn_harici_dlg = QPushButton()
        bind_text(btn_harici_dlg, "dialogue.btn_open_json")
        btn_harici_dlg.setFixedHeight(28)
        bind_tooltip(btn_harici_dlg, "dialogue.btn_open_json_tip")
        btn_harici_dlg.setStyleSheet("background-color: #059669; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold;")
        btn_harici_dlg.clicked.connect(self._disaridan_diyalog_json_ac)
        adim1_alt.addWidget(btn_harici_dlg, stretch=1)

        btn_dlg_demo = QPushButton()
        bind_text(btn_dlg_demo, "dialogue.btn_load_demo")
        btn_dlg_demo.setFixedHeight(28)
        bind_tooltip(btn_dlg_demo, "dialogue.btn_load_demo_tip")
        btn_dlg_demo.clicked.connect(self._diyalog_demo_yukle)
        adim1_alt.addWidget(btn_dlg_demo)
        adim1_v.addLayout(adim1_alt)
        ust_kartlar_h.addWidget(adim1_kutu, stretch=1)

        adim2_kutu = QGroupBox()
        bind_title(adim2_kutu, "dialogue.step2_title")
        adim2_bar = QHBoxLayout(adim2_kutu)
        adim2_bar.setContentsMargins(10, 8, 10, 8)
        adim2_bar.setSpacing(8)

        adim2_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_engine"))
        self.cmb_diyalog_motor = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_diyalog_motor, 175)
        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        _motor_secici_doldur(self.cmb_diyalog_motor, aktif_m, dil_kodu=self.config_manager.user_settings.get("sentez_dili", "ar"))
        self.cmb_diyalog_motor.currentIndexChanged.connect(
            lambda: self._motor_tercihini_kaydet(self.cmb_diyalog_motor)
        )
        adim2_bar.addWidget(self.cmb_diyalog_motor, stretch=1)

        btn_oto_rol = QPushButton()
        bind_text(btn_oto_rol, "dialogue.btn_auto_roles")
        btn_oto_rol.setFixedHeight(28)
        bind_tooltip(btn_oto_rol, "dialogue.btn_auto_roles_tip")
        btn_oto_rol.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 4px 12px; font-weight: bold;")
        btn_oto_rol.clicked.connect(lambda: self._diyalog_cakismasiz_ses_ata(kullanici_tikladi=True))
        adim2_bar.addWidget(btn_oto_rol)
        ust_kartlar_h.addWidget(adim2_kutu, stretch=1)

        layout.addLayout(ust_kartlar_h)

        # Orta Kutu: 4. Sekme ile Birebir Aynı Duygu Tonu, Çıktı Klasörü ve Checkpoint Ayarları
        ayar_kutu = QGroupBox()
        bind_title(ayar_kutu, "dialogue.settings_title")
        ayar_bar = QHBoxLayout(ayar_kutu)
        ayar_bar.setContentsMargins(10, 6, 10, 6)
        ayar_bar.setSpacing(8)

        ayar_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_tone"))
        self.cmb_diyalog_duygu = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_diyalog_duygu, 145)
        for d_kod, d_bilgi in DUYGU_TONU_PROFILLERI.items():
            # Bilinmeyen (yeni eklenmiş) profil kodlarında çekirdekteki Türkçe ad yedek olarak gösterilir.
            add_combo_item(self.cmb_diyalog_duygu, f"emotion.{d_kod}", d_kod, default=str(d_bilgi["ad"]))
        idx_canli = self.cmb_diyalog_duygu.findData("canli_diyalog")
        if idx_canli >= 0:
            self.cmb_diyalog_duygu.setCurrentIndex(idx_canli)
        bind_tooltip(self.cmb_diyalog_duygu, "dialogue.cmb_tone_tip")
        ayar_bar.addWidget(self.cmb_diyalog_duygu, stretch=1)

        self.chk_diyalog_mevcut_atla = QCheckBox()
        bind_text(self.chk_diyalog_mevcut_atla, "dialogue.chk_skip_existing")
        self.chk_diyalog_mevcut_atla.setChecked(True)
        bind_tooltip(self.chk_diyalog_mevcut_atla, "dialogue.chk_skip_existing_tip")
        ayar_bar.addWidget(self.chk_diyalog_mevcut_atla)

        ayar_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_output_dir"))
        self.edt_diyalog_ust_cikti = QLineEdit(str(self.config_manager.get_default_output_dir() / "diyaloglar"))
        self.edt_diyalog_ust_cikti.setMinimumWidth(130)
        fix_direction(self.edt_diyalog_ust_cikti, "ltr")
        ayar_bar.addWidget(self.edt_diyalog_ust_cikti, stretch=1)

        btn_dlg_cikti_sec = QPushButton()
        bind_text(btn_dlg_cikti_sec, "dialogue.btn_change_dir")
        btn_dlg_cikti_sec.setFixedHeight(26)
        btn_dlg_cikti_sec.clicked.connect(self._diyalog_ust_cikti_sec)
        ayar_bar.addWidget(btn_dlg_cikti_sec)

        self.btn_dlg_vakif = QPushButton()
        btn_dlg_vakif = self.btn_dlg_vakif
        bind_text(btn_dlg_vakif, "dialogue.btn_update_waqf")
        bind_tooltip(btn_dlg_vakif, "dialogue.btn_update_waqf_tip")
        btn_dlg_vakif.setFixedHeight(26)
        btn_dlg_vakif.clicked.connect(self._diyalog_vakiflarini_guncelle)
        ayar_bar.addWidget(btn_dlg_vakif)
        layout.addWidget(ayar_kutu)

        # Tablo Üst Barı: 4. Sekme ile Birebir Aynı Kuyruk Araç Çubuğu
        tablo_ust_bar = QHBoxLayout()
        tablo_ust_bar.setContentsMargins(2, 0, 2, 0)
        tablo_ust_bar.setSpacing(6)

        self.lbl_diyalog_sayac = QLabel()
        bind_text(self.lbl_diyalog_sayac, "dialogue.lbl_step3")
        self.lbl_diyalog_sayac.setStyleSheet("color: #0284c7; font-weight: bold;")
        tablo_ust_bar.addWidget(self.lbl_diyalog_sayac)
        tablo_ust_bar.addStretch()

        tablo_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_view"))
        self.cmb_diyalog_filtre = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_diyalog_filtre, 175)
        add_combo_item(self.cmb_diyalog_filtre, "dialogue.filter_all", "TUMU")
        add_combo_item(self.cmb_diyalog_filtre, "dialogue.filter_selected", "SECILENLER")
        add_combo_item(self.cmb_diyalog_filtre, "dialogue.filter_failed", "HATALILAR")
        add_combo_item(self.cmb_diyalog_filtre, "dialogue.filter_completed", "TAMAMLANANLAR")
        self.cmb_diyalog_filtre.currentIndexChanged.connect(self._diyalog_filtresini_uygula)
        tablo_ust_bar.addWidget(self.cmb_diyalog_filtre)

        self.btn_dlg_harekele = QPushButton()
        btn_dlg_harekele = self.btn_dlg_harekele
        bind_text(btn_dlg_harekele, "dialogue.btn_auto_harakat")
        btn_dlg_harekele.setFixedHeight(26)
        btn_dlg_harekele.setStyleSheet("background-color: #059669; color: white; border: none; padding: 2px 10px;")
        bind_tooltip(btn_dlg_harekele, "dialogue.btn_auto_harakat_tip")
        btn_dlg_harekele.clicked.connect(self._diyalog_repliklerini_otomatik_harekele)
        tablo_ust_bar.addWidget(btn_dlg_harekele)

        btn_dlg_hatali = QPushButton()
        bind_text(btn_dlg_hatali, "dialogue.btn_retry_failed")
        btn_dlg_hatali.setFixedHeight(26)
        bind_tooltip(btn_dlg_hatali, "dialogue.btn_retry_failed_tip")
        btn_dlg_hatali.clicked.connect(self._diyalog_hatalilari_uret)
        tablo_ust_bar.addWidget(btn_dlg_hatali)
        
        btn_dlg_denetle = QPushButton()
        bind_text(btn_dlg_denetle, "dialogue.btn_audit")
        btn_dlg_denetle.setFixedHeight(26)
        bind_tooltip(btn_dlg_denetle, "dialogue.btn_audit_tip")
        btn_dlg_denetle.clicked.connect(self._diyalog_mevcut_sesleri_denetle)
        tablo_ust_bar.addWidget(btn_dlg_denetle)

        self.btn_diyalog_ifade_ekle = QPushButton()
        bind_text(self.btn_diyalog_ifade_ekle, "fazb.btn_insert_expr")
        self.btn_diyalog_ifade_ekle.setFixedHeight(26)
        bind_tooltip(self.btn_diyalog_ifade_ekle, "fazb.btn_insert_expr_tip")
        self.btn_diyalog_ifade_ekle.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; border-radius: 5px; padding: 3px 9px; font-weight: bold;"
        )
        self.btn_diyalog_ifade_ekle.clicked.connect(self._diyalog_ifade_menusu_ac)
        tablo_ust_bar.addWidget(self.btn_diyalog_ifade_ekle)

        self.btn_diyalog_telaffuz = QPushButton()
        bind_text(self.btn_diyalog_telaffuz, "fazb.btn_lexicon")
        self.btn_diyalog_telaffuz.setFixedHeight(26)
        bind_tooltip(self.btn_diyalog_telaffuz, "fazb.btn_lexicon_tip")
        self.btn_diyalog_telaffuz.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 3px 9px; font-weight: bold;"
        )
        self.btn_diyalog_telaffuz.clicked.connect(self._diyalog_telaffuz_penceresi_ac)
        tablo_ust_bar.addWidget(self.btn_diyalog_telaffuz)

        btn_replik_ekle = QPushButton()
        bind_text(btn_replik_ekle, "dialogue.btn_add_row")
        btn_replik_ekle.setFixedHeight(26)
        bind_tooltip(btn_replik_ekle, "dialogue.btn_add_row_tip")
        btn_replik_ekle.clicked.connect(self._diyalog_bos_replik_ekle)
        tablo_ust_bar.addWidget(btn_replik_ekle)

        btn_replik_sil = QPushButton()
        bind_text(btn_replik_sil, "dialogue.btn_delete_row")
        btn_replik_sil.setFixedHeight(26)
        bind_tooltip(btn_replik_sil, "dialogue.btn_delete_row_tip")
        btn_replik_sil.clicked.connect(self._diyalog_secili_replik_sil)
        tablo_ust_bar.addWidget(btn_replik_sil)

        btn_dlg_kaynak_kaldir = QPushButton()
        bind_text(btn_dlg_kaynak_kaldir, "dialogue.btn_remove_source")
        btn_dlg_kaynak_kaldir.setFixedHeight(26)
        bind_tooltip(btn_dlg_kaynak_kaldir, "dialogue.btn_remove_source_tip")
        btn_dlg_kaynak_kaldir.setStyleSheet("background-color: #475569; color: white;")
        btn_dlg_kaynak_kaldir.clicked.connect(self._diyalog_kaynagini_kaldir)
        tablo_ust_bar.addWidget(btn_dlg_kaynak_kaldir)

        layout.addLayout(tablo_ust_bar)

        self.tablo_diyalog = QTableWidget(0, 8)
        self.tablo_diyalog.verticalHeader().setDefaultSectionSize(42)
        bind_header_labels(self.tablo_diyalog, [
            "dialogue.col_order",
            "dialogue.col_speaker",
            "dialogue.col_gender",
            "dialogue.col_voice",
            "dialogue.col_arabic",
            "dialogue.col_live_waqf",
            "dialogue.col_status",
            "dialogue.col_actions",
        ])
        # Durum sütunu (6) dil değişiminde LV_STATUS_ROLE kodundan yeniden çevrilir.
        bind_status_column(self.tablo_diyalog, 6)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.tablo_diyalog.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.tablo_diyalog.cellChanged.connect(self._diyalog_hucre_duzenlendi)
        layout.addWidget(self.tablo_diyalog, stretch=1)

        alt_ust_bar = QHBoxLayout()
        alt_ust_bar.setSpacing(8)
        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_folder"))
        self.edt_diyalog_id = QLineEdit("dlg_001")
        self.edt_diyalog_id.setFixedWidth(118)
        fix_direction(self.edt_diyalog_id, "ltr")
        alt_ust_bar.addWidget(self.edt_diyalog_id)

        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_gap"))
        self.spn_diyalog_bosluk = QSpinBox()
        self.spn_diyalog_bosluk.setRange(100, 1500)
        self.spn_diyalog_bosluk.setSingleStep(50)
        self.spn_diyalog_bosluk.setValue(450)
        self.spn_diyalog_bosluk.setSuffix(" ms")
        fix_direction(self.spn_diyalog_bosluk, "ltr")
        alt_ust_bar.addWidget(self.spn_diyalog_bosluk)

        self.chk_diyalog_birlestir = QCheckBox()
        bind_text(self.chk_diyalog_birlestir, "dialogue.chk_merge")
        self.chk_diyalog_birlestir.setChecked(
            bool(self.config_manager.user_settings.get("diyalog_birlestir_aktif", True))
        )
        self.chk_diyalog_birlestir.toggled.connect(self._diyalog_birlestir_secimi_degisti)
        alt_ust_bar.addWidget(self.chk_diyalog_birlestir)

        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_merged_name"))
        self.edt_diyalog_birlesik_ad = QLineEdit(
            str(self.config_manager.user_settings.get("diyalog_birlesik_ad", "diyalog_tamami") or "diyalog_tamami")
        )
        self.edt_diyalog_birlesik_ad.setPlaceholderText("diyalog_tamami")
        self.edt_diyalog_birlesik_ad.setFixedWidth(135)
        fix_direction(self.edt_diyalog_birlesik_ad, "ltr")
        self.edt_diyalog_birlesik_ad.setEnabled(self.chk_diyalog_birlestir.isChecked())
        self.edt_diyalog_birlesik_ad.textChanged.connect(self._diyalog_birlesik_ad_degisti)
        alt_ust_bar.addWidget(self.edt_diyalog_birlesik_ad)

        alt_ust_bar.addWidget(bind_text(QLabel(), "dialogue.lbl_format"))
        self.cmb_diyalog_format = QComboBox()
        self.cmb_diyalog_format.addItem("MP3", "mp3")
        self.cmb_diyalog_format.addItem("WAV (24kHz)", "wav")
        self.cmb_diyalog_format.setFixedWidth(104)
        _kayitli_fmt = str(self.config_manager.user_settings.get("diyalog_cikti_format", "mp3") or "mp3").lower()
        _fmt_idx = self.cmb_diyalog_format.findData(_kayitli_fmt)
        if _fmt_idx >= 0:
            self.cmb_diyalog_format.setCurrentIndex(_fmt_idx)
        self.cmb_diyalog_format.currentIndexChanged.connect(self._diyalog_format_degisti)
        alt_ust_bar.addWidget(self.cmb_diyalog_format)

        alt_ust_bar.addStretch()

        alt_bar = QHBoxLayout()
        alt_bar.setSpacing(6)
        self.btn_diyalog_uret = QPushButton()
        bind_text(self.btn_diyalog_uret, "dialogue.btn_generate_selected")
        self.btn_diyalog_uret.setFixedHeight(34)
        self.btn_diyalog_uret.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_diyalog_uret.clicked.connect(lambda: self._diyalog_sentez_ve_birlestir_baslat(sadece_satirlar=None))
        alt_bar.addWidget(self.btn_diyalog_uret)

        self.btn_diyalog_coklu_uret = QPushButton()
        bind_text(self.btn_diyalog_coklu_uret, "dialogue.btn_multi_generate")
        self.btn_diyalog_coklu_uret.setFixedHeight(34)
        self.btn_diyalog_coklu_uret.setStyleSheet(
            "QPushButton { background-color: #7c3aed; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_diyalog_coklu_uret.clicked.connect(self._coklu_diyalog_sec_ve_uret_diyalogu)
        alt_bar.addWidget(self.btn_diyalog_coklu_uret)

        self.btn_diyalog_duraklat = QPushButton()
        bind_text(self.btn_diyalog_duraklat, "common.pause")
        self.btn_diyalog_duraklat.setFixedHeight(34)
        self.btn_diyalog_duraklat.setEnabled(False)
        self.btn_diyalog_duraklat.clicked.connect(self._ozel_duraklat_veya_devam)
        alt_bar.addWidget(self.btn_diyalog_duraklat)

        self.btn_diyalog_durdur = QPushButton()
        bind_text(self.btn_diyalog_durdur, "common.stop")
        self.btn_diyalog_durdur.setFixedHeight(34)
        self.btn_diyalog_durdur.setEnabled(False)
        self.btn_diyalog_durdur.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
        self.btn_diyalog_durdur.clicked.connect(self._diyalog_durdur_veya_devam)
        alt_bar.addWidget(self.btn_diyalog_durdur)

        self.progress_diyalog = QProgressBar()
        self.progress_diyalog.setFixedHeight(26)
        self.progress_diyalog.setMinimumWidth(105)
        self.progress_diyalog.setRange(0, 100)
        self.progress_diyalog.setValue(0)
        bind_format(self.progress_diyalog, "dialogue.progress_ready")
        alt_bar.addWidget(self.progress_diyalog, stretch=1)

        self.btn_diyalog_tam_dinle = QPushButton()
        bind_text(self.btn_diyalog_tam_dinle, "dialogue.btn_play_all")
        self.btn_diyalog_tam_dinle.setFixedHeight(34)
        self.btn_diyalog_tam_dinle.setEnabled(False)
        self.btn_diyalog_tam_dinle.clicked.connect(lambda: self.ana_pencere.ses_dosyasini_cal(self.son_birlesik_diyalog_yolu))
        alt_bar.addWidget(self.btn_diyalog_tam_dinle)
        
        self.cmb_diyalog_guc = _guc_secici_kombo_olustur()
        self.cmb_diyalog_guc.setFixedHeight(34)
        alt_ust_bar.addWidget(self.cmb_diyalog_guc)

        self.btn_diyalog_klasor_ac = QPushButton()
        bind_text(self.btn_diyalog_klasor_ac, "dialogue.btn_open_folder")
        self.btn_diyalog_klasor_ac.setFixedHeight(34)
        self.btn_diyalog_klasor_ac.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_diyalog_klasor_ac.clicked.connect(self._diyalog_cikti_klasorunu_ac)
        alt_ust_bar.addWidget(self.btn_diyalog_klasor_ac)

        layout.addLayout(alt_ust_bar)
        layout.addLayout(alt_bar)
        return sayfa

    def _diyalog_ust_cikti_sec(self) -> None:
        klasor = QFileDialog.getExistingDirectory(self, tr("dialogue.dlg_select_output_dir"), self.edt_diyalog_ust_cikti.text())
        if klasor:
            self.edt_diyalog_ust_cikti.setText(klasor)

    def _diyalog_vakiflarini_guncelle(self) -> None:
        self._diyalog_tablo_yukleniyor = True
        try:
            duygu = self.cmb_diyalog_duygu.currentData() or "canli_diyalog"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
            for r in range(self.tablo_diyalog.rowCount()):
                ar_it = self.tablo_diyalog.item(r, 4)
                if ar_it and self.tablo_diyalog.item(r, 5):
                    temiz_ar = _rtl_temiz_metin(ar_it.text())
                    ar_it.setText(_rtl_gorunum_metni(temiz_ar))
                    yeni_ak = arapca_akustik_metin_hazirla(temiz_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                    self.tablo_diyalog.item(r, 5).setText(_rtl_gorunum_metni(yeni_ak))
        finally:
            self._diyalog_tablo_yukleniyor = False

    def _diyalog_filtresini_uygula(self) -> None:
        filtre = self.cmb_diyalog_filtre.currentData() or "TUMU"
        mevcut_gercek_idx = self.cmb_hazir_diyalog.currentData()
        self.cmb_hazir_diyalog.blockSignals(True)
        self.cmb_hazir_diyalog.clear()
        for i, d in enumerate(self.diyalog_listesi):
            if filtre == "SECILENLER" and self.secili_diyalog_indisleri and (i not in self.secili_diyalog_indisleri):
                continue
            isaret = "🎯 " if i in self.secili_diyalog_indisleri else ""
            from ui.i18n_bridge import _lv_translate_combo_or_cell_text
            _ham_b = str(d.get('baslik_tr', ''))
            _cev_b = _lv_translate_combo_or_cell_text(_ham_b) or _ham_b
            add_combo_item(self.cmb_hazir_diyalog, "dialogue.text", i, isaret=isaret, v1=d.get('id'), v2=_cev_b)
        if mevcut_gercek_idx is not None:
            idx_bul = self.cmb_hazir_diyalog.findData(mevcut_gercek_idx)
            if idx_bul >= 0:
                self.cmb_hazir_diyalog.setCurrentIndex(idx_bul)
            elif self.cmb_hazir_diyalog.count() > 0:
                self.cmb_hazir_diyalog.setCurrentIndex(0)
        self.cmb_hazir_diyalog.blockSignals(False)

        gorunen = 0
        for r in range(self.tablo_diyalog.rowCount()):
            kod = item_status_code(self.tablo_diyalog.item(r, 6))
            gizle = False
            if filtre == "HATALILAR":
                gizle = not status_is_failed(kod)
            elif filtre == "TAMAMLANANLAR":
                gizle = not status_is_ok(kod)
            self.tablo_diyalog.setRowHidden(r, gizle)
            if not gizle:
                gorunen += 1

        secili_not = tr("dialogue.diyalog_secili", secili_diyalog_indisleri_count=len(self.secili_diyalog_indisleri)) if self.secili_diyalog_indisleri else ""
        bind_text(self.lbl_diyalog_sayac, "dialogue.adim_3_diyalog_replikleri_satir", gorunen=gorunen, v1=self.tablo_diyalog.rowCount(), diyalog_listesi_count=len(self.diyalog_listesi), secili_not=secili_not)

    def _diyalog_hatalilari_uret(self) -> None:
        hatali = [
            r for r in range(self.tablo_diyalog.rowCount())
            if status_is_failed(item_status_code(self.tablo_diyalog.item(r, 6)))
        ]
        if not hatali:
            QMessageBox.information(self, tr("batch.hatali_satir_yok"), tr("dialogue.diyalog_tablosunda_yeniden_uretilecek_ha"))
            return
        self._diyalog_sentez_ve_birlestir_baslat(sadece_satirlar=hatali)

    def _diyalog_cikti_uzantisi(self) -> str:
        fmt = str(self.cmb_diyalog_format.currentData() or 'mp3').lower() if hasattr(self, 'cmb_diyalog_format') else 'mp3'
        return '.wav' if fmt == 'wav' else '.mp3'

    def _diyalog_birlesik_dosya_adi_getir(self) -> str:
        ham = self.edt_diyalog_birlesik_ad.text().strip() if hasattr(self, 'edt_diyalog_birlesik_ad') else 'diyalog_tamami'
        kok = re.sub(r'\.(mp3|wav)$', '', ham, flags=re.IGNORECASE).strip()
        temiz = guvenli_kimlik_temizle(kok, varsayilan='diyalog_tamami')
        return f'{temiz}{self._diyalog_cikti_uzantisi()}'

    def _diyalog_format_degisti(self, _idx: int = 0) -> None:
        if hasattr(self, 'cmb_diyalog_format'):
            self.config_manager.user_settings['diyalog_cikti_format'] = str(self.cmb_diyalog_format.currentData() or 'mp3')

    def _diyalog_birlesik_ad_degisti(self, metin: str) -> None:
        self.config_manager.user_settings['diyalog_birlesik_ad'] = str(metin or '').strip() or 'diyalog_tamami'

    def _diyalog_birlestir_secimi_degisti(self, aktif_mi: bool) -> None:
        self.config_manager.user_settings["diyalog_birlestir_aktif"] = bool(aktif_mi)
        if hasattr(self, 'edt_diyalog_birlesik_ad'):
            self.edt_diyalog_birlesik_ad.setEnabled(bool(aktif_mi))
        self.config_manager.save_user_settings()
        self.oturum_durumunu_kaydet()

    def _diyalog_mevcut_sesleri_denetle(self) -> None:
        if self.ozel_worker is not None and self.ozel_worker.isRunning():
            QMessageBox.information(self, tr("batch.islem_suruyor"), tr("dialogue.mevcut_sentez_islemi_devam_ederken"))
            return

        ust_kok = Path(
            self.edt_diyalog_ust_cikti.text().strip()
            or str(self.config_manager.get_default_output_dir() / "diyaloglar")
        )

        if self.secili_diyalog_indisleri and self.diyalog_listesi:
            hedef_gruplar = [
                self.diyalog_listesi[i]
                for i in sorted(self.secili_diyalog_indisleri)
                if 0 <= i < len(self.diyalog_listesi)
            ]
        else:
            aktif_idx = self.cmb_hazir_diyalog.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.diyalog_listesi):
                hedef_gruplar = [self.diyalog_listesi[aktif_idx]]
            else:
                dlg_id = guvenli_kimlik_temizle(self.edt_diyalog_id.text().strip(), varsayilan="dlg_001")
                satirlar_anlik = []
                for r in range(self.tablo_diyalog.rowCount()):
                    cins = (self.tablo_diyalog.item(r, 2).text() if self.tablo_diyalog.item(r, 2) else "E").strip().upper()
                    arapca = _rtl_temiz_metin(self.tablo_diyalog.item(r, 4).text() if self.tablo_diyalog.item(r, 4) else "")
                    sira_it = self.tablo_diyalog.item(r, 0)
                    ozel_dosya = str(sira_it.data(Qt.UserRole) or "") if sira_it else ""
                    satirlar_anlik.append({
                        "sira": r + 1,
                        "cinsiyet": cins,
                        "arapca": arapca,
                        "ses_dosyasi": ozel_dosya,
                    })
                hedef_gruplar = [{"id": dlg_id, "satirlar": satirlar_anlik}]

        aktif_dlg_id = guvenli_kimlik_temizle(self.edt_diyalog_id.text().strip(), varsayilan="dlg_001")
        self.btn_diyalog_uret.setEnabled(False)
        self.btn_diyalog_coklu_uret.setEnabled(False)
        self.btn_diyalog_durdur.setEnabled(True)
        self.progress_diyalog.setValue(0)
        bind_format(self.progress_diyalog, "dialogue.ses_denetimi_baslatiliyor_0", v1=max(1, len(hedef_gruplar)))

        worker = DiyalogSesDenetimWorker(
            hedef_gruplar=hedef_gruplar,
            ust_kok=ust_kok,
            aktif_dlg_id=aktif_dlg_id,
        )
        self.ozel_worker = worker
        self._bekleyen_ozel_isciler.append(worker)
        worker.ilerleme_sinyali.connect(
            lambda t, top, m, w=worker: self._diyalog_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None
        )
        worker.tamamlandi_sinyali.connect(
            lambda sonuc, w=worker: self._diyalog_ses_denetimi_tamamlandi(sonuc, ust_kok, aktif_dlg_id)
            if w is self.ozel_worker
            else None
        )
        worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
        worker.start()

    def _diyalog_ses_denetimi_tamamlandi(
        self, sonuc: Dict[str, Any], ust_kok: Path, aktif_dlg_id: str
    ) -> None:
        self.btn_diyalog_uret.setEnabled(True)
        self.btn_diyalog_coklu_uret.setEnabled(True)
        self.btn_diyalog_durdur.setEnabled(False)

        if sonuc.get("durduruldu"):
            bind_format(self.progress_diyalog, "dialogue.ses_denetimi_durduruldu")
            return

        grup_sayisi = int(sonuc.get("grup_sayisi", 0))
        incelenen = int(sonuc.get("incelenen", 0))
        bozuk_sayisi = int(sonuc.get("bozuk_sayisi", 0))
        eksik_sayisi = int(sonuc.get("eksik_sayisi", 0))
        aktif_sorunlu = sonuc.get("aktif_sorunlu_indisler", [])
        sorunlu_gruplar = sonuc.get("sorunlu_gruplar", [])

        self._diyalog_tablo_yukleniyor = True
        try:
            for r_idx, tur, neden in aktif_sorunlu:
                if 0 <= r_idx < self.tablo_diyalog.rowCount():
                    if tur == "eksik":
                        durum_hucre = set_status_item(QTableWidgetItem(), STATUS_NOT_GENERATED)
                    else:
                        durum_hucre = set_status_item(QTableWidgetItem(), STATUS_CORRUPT, str(neden)[:20])
                    self.tablo_diyalog.setItem(r_idx, 6, durum_hucre)
                    self.tablo_diyalog.setCellWidget(r_idx, 7, self._diyalog_islem_hucresi_olustur(r_idx, ""))
                    _tablo_satirini_vurgula(
                        self.tablo_diyalog, r_idx, "hata", self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6)
                    )
        finally:
            self._diyalog_tablo_yukleniyor = False

        toplam_sorun = bozuk_sayisi + eksik_sayisi
        if toplam_sorun > 0:
            self.progress_diyalog.setValue(100)
            bind_format(self.progress_diyalog, "dialogue.eksik_bozuk_replik_bulundu", toplam_sorun=toplam_sorun)
            rapor = (
                tr("dialogue.taranan_diyalogda_mevcut_ses_incelendi", grup_sayisi=grup_sayisi, incelenen=incelenen, bozuk_sayisi=bozuk_sayisi, eksik_sayisi=eksik_sayisi)
            )
            if QMessageBox.question(
                self,
                tr("dialogue.eksik_bozuk_diyalog_replikleri_tespit"),
                rapor,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            ) == QMessageBox.Yes:
                if len(sorunlu_gruplar) > 1 or (
                    len(sorunlu_gruplar) == 1
                    and guvenli_kimlik_temizle(str(sorunlu_gruplar[0].get("id", ""))) != aktif_dlg_id
                ):
                    if not self._ozel_isci_hazirla_ve_bekle():
                        return
                    secilen_motor = self.cmb_diyalog_motor.currentData() or "SPARK_ARABIC"
                    if hasattr(self.ana_pencere, 'motor_hazirlik_kontrol_et'):
                        secilen_motor = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor)
                        if not secilen_motor:
                            return
                    self.btn_diyalog_uret.setEnabled(False)
                    self.btn_diyalog_coklu_uret.setEnabled(False)
                    self.btn_diyalog_duraklat.setEnabled(True)
                    self.btn_diyalog_durdur.setEnabled(True)
                    self._son_diyalog_tek_satir_mi = False
                    worker = CokluGrupSentezWorker(
                        ana_pencere=self.ana_pencere,
                        secilen_gruplar=sorunlu_gruplar,
                        mod_kodu="diyalog",
                        secilen_motor_tipi=secilen_motor,
                        ust_cikti_klasoru=ust_kok,
                        birlesik_dosya_adi=self._diyalog_birlesik_dosya_adi_getir(),
                        bosluk_ms=int(self.spn_diyalog_bosluk.value()),
                        birlestir_aktif=self.chk_diyalog_birlestir.isChecked(),
                        secilen_duygu_tonu=self.cmb_diyalog_duygu.currentData() or "canli_diyalog",
                        mevcut_sesleri_atla=True,
                    )
                    self.ozel_worker = worker
                    self._bekleyen_ozel_isciler.append(worker)
                    worker.grup_degisti_sinyali.connect(lambda g_id, w=worker: self._coklu_grup_degisti_diyalog(g_id) if w is self.ozel_worker else None)
                    worker.satir_durum_sinyali.connect(lambda i, d, y, w=worker: self._diyalog_satir_durumu_guncelle(i, d, y) if w is self.ozel_worker else None)
                    worker.ilerleme_sinyali.connect(lambda t, top, m, w=worker: self._diyalog_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None)
                    worker.tamamlandi_sinyali.connect(lambda b, m, y, w=worker: self._diyalog_birlestirme_tamamlandi(b, m, y) if w is self.ozel_worker else None)
                    worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
                    worker.start()
                else:
                    hedef_satirlar = sorted(set(idx for idx, _, _ in aktif_sorunlu))
                    self._diyalog_sentez_ve_birlestir_baslat(sadece_satirlar=hedef_satirlar or None)
        else:
            self.progress_diyalog.setValue(100)
            bind_format(self.progress_diyalog, "dialogue.denetim_temiz_100")
            QMessageBox.information(
                self,
                tr("dialogue.denetim_temiz"),
                tr("dialogue.taranan_diyalogdaki_replik_sesinin_tamam", grup_sayisi=grup_sayisi, incelenen=incelenen),
            )

    def _diyalog_islem_hucresi_olustur(self, row_idx: int, uretilen_yol: str = "") -> QWidget:
        kutu = QWidget()
        h = QHBoxLayout(kutu)
        h.setContentsMargins(3, 2, 3, 2)
        h.setSpacing(4)

        if uretilen_yol and os.path.exists(uretilen_yol):
            btn_dinle = bind_text(QPushButton(), "batch.dinle")
            btn_dinle.setFixedHeight(26)
            bind_tooltip(btn_dinle, "dialogue.uretilen_sesi_dinle", uretilen_yol=uretilen_yol)
            btn_dinle.setProperty(_SES_YOLU_OZELLIGI, uretilen_yol)
            btn_dinle.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 8px;")
            btn_dinle.clicked.connect(lambda checked=False, p=uretilen_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_dinle)
        else:
            btn_ref = bind_text(QPushButton(), "dialogue.ref")
            btn_ref.setFixedHeight(26)
            bind_tooltip(btn_ref, "dialogue.atanan_karakterin_orijinal_referans_sesi")
            btn_ref.clicked.connect(lambda checked=False, r=row_idx: self._diyalog_satir_referansini_dinle(r))
            h.addWidget(btn_ref)

        btn_uret = QPushButton("🔄") if (uretilen_yol and os.path.exists(uretilen_yol)) else bind_text(QPushButton(), "batch.uret")
        btn_uret.setFixedHeight(26)
        bind_tooltip(btn_uret, "dialogue.yalnizca_bu_repligi_tek_basina")
        btn_uret.clicked.connect(lambda checked=False, r=row_idx: self._diyalog_sentez_ve_birlestir_baslat(sadece_satirlar=[r]))
        h.addWidget(btn_uret)
        return kutu

    def _diyalog_repliklerini_otomatik_harekele(self, hedef_indisler: Optional[List[int]] = None) -> None:
        self._diyalog_tablo_yukleniyor = True
        try:
            duygu = self.cmb_diyalog_duygu.currentData() or "canli_diyalog"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
            aktif_idx = self.cmb_hazir_diyalog.currentData()
            kaynak_satirlar = (
                self.diyalog_listesi[aktif_idx].get("satirlar", [])
                if (aktif_idx is not None and 0 <= aktif_idx < len(self.diyalog_listesi))
                else []
            )
            indisler = (
                sorted(set(hedef_indisler))
                if isinstance(hedef_indisler, list)
                else range(self.tablo_diyalog.rowCount())
            )
            for r in indisler:
                if r < 0 or r >= self.tablo_diyalog.rowCount():
                    continue
                ar_it = self.tablo_diyalog.item(r, 4)
                if not ar_it:
                    continue
                mevcut = _rtl_temiz_metin(ar_it.text())
                if not arapca_hareke_analizi_yap(mevcut)["spark_uygun"]:
                    yeni_ar, _ = ArapcaHarekelemeMotoru.metni_otomatik_harekele(mevcut)
                    ar_it.setText(_rtl_gorunum_metni(yeni_ar))
                    yeni_ak = arapca_akustik_metin_hazirla(yeni_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                    if self.tablo_diyalog.item(r, 5):
                        self.tablo_diyalog.item(r, 5).setText(_rtl_gorunum_metni(yeni_ak))
                    if r < len(kaynak_satirlar):
                        kaynak_satirlar[r]["arapca"] = yeni_ar
        finally:
            self._diyalog_tablo_yukleniyor = False

    def _diyalog_hucre_duzenlendi(self, row: int, col: int) -> None:
        if self._diyalog_tablo_yukleniyor:
            return
        aktif_idx = self.cmb_hazir_diyalog.currentData()
        kaynak_satirlar = (
            self.diyalog_listesi[aktif_idx].get("satirlar", [])
            if (aktif_idx is not None and 0 <= aktif_idx < len(self.diyalog_listesi))
            else []
        )
        if col in (1, 2) and 0 <= row < len(kaynak_satirlar):
            if col == 1 and self.tablo_diyalog.item(row, 1):
                kaynak_satirlar[row]["konusmaci"] = self.tablo_diyalog.item(row, 1).text().strip()
            elif col == 2 and self.tablo_diyalog.item(row, 2):
                kaynak_satirlar[row]["cinsiyet"] = ("K" if str(self.tablo_diyalog.item(row, 2).data(Qt.UserRole) or self.tablo_diyalog.item(row, 2).text()).strip().upper() in ("K", "F", "أ", "ز") else "E")
            return
        if col != 4:
            return
        ar_item = self.tablo_diyalog.item(row, 4)
        if not ar_item:
            return
        temiz_ar = _rtl_temiz_metin(ar_item.text())
        duygu = self.cmb_diyalog_duygu.currentData() or "canli_diyalog"
        hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))
        yeni_ak = arapca_akustik_metin_hazirla(temiz_ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
        self._diyalog_tablo_yukleniyor = True
        try:
            ar_item.setText(_rtl_gorunum_metni(temiz_ar))
            if self.tablo_diyalog.item(row, 5):
                self.tablo_diyalog.item(row, 5).setText(_rtl_gorunum_metni(yeni_ak))
            if 0 <= row < len(kaynak_satirlar):
                kaynak_satirlar[row]["arapca"] = temiz_ar
        finally:
            self._diyalog_tablo_yukleniyor = False

    def _diyalog_ifade_menusu_ac(self) -> None:
        from ui.expressive_widgets import tabloya_ifade_menusu_goster
        tabloya_ifade_menusu_goster(
            dugme=self.btn_diyalog_ifade_ekle,
            tablo=self.tablo_diyalog,
            metin_sutunu=4,
            aktif_motor_getir=lambda: str(self.cmb_diyalog_motor.currentData() or "SPARK_ARABIC"),
            koyu_tema=getattr(self, "koyu_tema", True),
            dil_kodu=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
            parent_win=self,
        )

    def _diyalog_telaffuz_penceresi_ac(self) -> None:
        from ui.expressive_widgets import TelaffuzSozluguDialog
        dlg = TelaffuzSozluguDialog(
            baslangic_dili=str(self.config_manager.user_settings.get("sentez_dili", "tr")),
            koyu_tema=getattr(self, "koyu_tema", True),
            parent=self,
        )
        dlg.exec()

    def _diyalog_cikti_klasorunu_ac(self) -> None:
        ust = Path(self.edt_diyalog_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "diyaloglar"))
        dlg_id = guvenli_kimlik_temizle(self.edt_diyalog_id.text().strip(), varsayilan="")
        alt = ust / dlg_id if dlg_id else ust
        _klasoru_sistemde_ac(alt if alt.exists() else ust)

    def _diyalog_kaynagini_kaldir(self) -> None:
        self._ozel_islemi_durdur(sifirla_mi=True)
        self.diyalog_listesi.clear()
        self.secili_diyalog_indisleri.clear()
        self.cmb_hazir_diyalog.blockSignals(True)
        self.cmb_hazir_diyalog.clear()
        self.cmb_hazir_diyalog.blockSignals(False)
        self.tablo_diyalog.setRowCount(0)
        self.edt_diyalog_id.setText("")
        self.progress_diyalog.setValue(0)
        bind_format(self.progress_diyalog, "dialogue.kaynak_kaldirildi_liste_bos")
        self._diyalog_filtresini_uygula()
        self.oturum_durumunu_kaydet()

    def _diyalog_demo_yukle(self) -> None:
        self._ozel_islemi_durdur(sifirla_mi=True)
        self._diyalog_demo_aktif_mi = True
        _dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        self.diyalog_listesi = get_dialogues_for_lang(_dil, GOMULU_DEMO_DIYALOGLAR)
        self.secili_diyalog_indisleri.clear()
        idx_f = self.cmb_diyalog_filtre.findData("TUMU")
        if idx_f >= 0:
            self.cmb_diyalog_filtre.setCurrentIndex(idx_f)
        self._diyalog_ve_metin_secicilerini_yenile()
        self.oturum_durumunu_kaydet()

    def _disaridan_diyalog_json_ac(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            tr("dialogue.diyalog_json_dosyasi_sec"),
            str(Path.home() / "Desktop"),
            tr_raw("dialogue.json_dosyalari_json.filter"),
        )
        if not dosya:
            return
        try:
            with open(dosya, "r", encoding="utf-8-sig") as f:
                veri = json.load(f)
            if isinstance(veri, list) and veri and isinstance(veri[0], dict) and "satirlar" in veri[0]:
                self._diyalog_demo_aktif_mi = False
                self.diyalog_listesi = veri
                self.secili_diyalog_indisleri.clear()
                idx_f = self.cmb_diyalog_filtre.findData("TUMU")
                if idx_f >= 0:
                    self.cmb_diyalog_filtre.setCurrentIndex(idx_f)
                self._diyalog_ve_metin_secicilerini_yenile()
                self.oturum_durumunu_kaydet()
                QMessageBox.information(
                    self,
                    tr("dialogue.diyaloglar_yuklendi"),
                    tr("dialogue.toplam_diyalog_basariyla_yuklendi_tek", veri_count=len(veri)),
                )
            else:
                QMessageBox.warning(self, tr("dialogue.format_uyarisi"), tr("dialogue.secilen_json_dosyasi_coklu_diyalog"))
        except Exception as e:
            QMessageBox.critical(self, tr("common.error"), tr("dialogue.dosya_okunamadi", e=e))

    def _coklu_grup_degisti_diyalog(self, grup_id: str) -> None:
        """Çoklu diyalog üretimi sırasında aktif diyaloğu ekranda canlı olarak açar."""
        for i, d in enumerate(self.diyalog_listesi):
            if str(d.get("id", "")) == str(grup_id):
                idx_cmb = self.cmb_hazir_diyalog.findData(i)
                if idx_cmb >= 0:
                    self.cmb_hazir_diyalog.setCurrentIndex(idx_cmb)
                else:
                    self._diyalogu_dogrudan_tabloya_yaz(d)
                break

    def _secili_diyalogu_tabloya_yukle(self) -> None:
        idx = self.cmb_hazir_diyalog.currentData()
        if idx is None or idx < 0 or idx >= len(self.diyalog_listesi):
            return
        self._diyalogu_dogrudan_tabloya_yaz(self.diyalog_listesi[idx])

    def _diyalogu_dogrudan_tabloya_yaz(self, dlg: Dict[str, Any]) -> None:
        dlg_id = guvenli_kimlik_temizle(str(dlg.get("id", "dlg_001")))
        self.edt_diyalog_id.setText(dlg_id)
        ust_kok = Path(self.edt_diyalog_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "diyaloglar"))
        grup_klasor = guvenli_hedef_yol_cozumle(ust_kok, dlg_id)

        self._diyalog_tablo_yukleniyor = True
        try:
            satirlar = dlg.get("satirlar", [])
            self.tablo_diyalog.setRowCount(len(satirlar))
            arapca_font = profesyonel_arapca_font_olustur(16)
            duygu = self.cmb_diyalog_duygu.currentData() or "canli_diyalog"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))

            for r_idx, s in enumerate(satirlar):
                sira = str(s.get("sira", r_idx + 1))
                konusmaci = str(s.get("konusmaci", "Ömer"))
                cinsiyet = str(s.get("cinsiyet", "E")).upper()
                arapca = _rtl_temiz_metin(str(s.get("arapca") or s.get("metin") or s.get("text") or ""))
                akustik = arapca_akustik_metin_hazirla(arapca, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)

                ozel_dosya_ham = str(s.get("ses_dosyasi") or s.get("dosya_adi") or "").strip()
                ozel_dosya = os.path.basename(ozel_dosya_ham.replace("\\", "/")) if ozel_dosya_ham else f"satir_{r_idx + 1:02d}_{cinsiyet}.mp3"
                if not ozel_dosya.lower().endswith((".mp3", ".wav")):
                    ozel_dosya += ".mp3"
                olasi_yol = grup_klasor / guvenli_kimlik_temizle(ozel_dosya)
                mevcut_yol_str = str(olasi_yol) if (olasi_yol.exists() and olasi_yol.stat().st_size > 2000) else ""

                sira_it = QTableWidgetItem(sira)
                sira_it.setData(Qt.UserRole, ozel_dosya)
                self.tablo_diyalog.setItem(r_idx, 0, sira_it)
                self.tablo_diyalog.setItem(r_idx, 1, QTableWidgetItem(konusmaci))
                _c_kod = 'K' if str(cinsiyet).upper() in ('K', 'F', 'أ', 'ز') else 'E'
                _c_it = QTableWidgetItem(tr(f'gender.{_c_kod}', _c_kod))
                _c_it.setData(Qt.UserRole, _c_kod)
                _c_it.setTextAlignment(Qt.AlignCenter)
                self.tablo_diyalog.setItem(r_idx, 2, _c_it)

                cmb_ses = QComboBox()
                _kompakt_combobox_ayarla(cmb_ses, 150)
                for ses in self.config_manager.voice_pool:
                    cmb_ses.addItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"]), ses["id"])
                self.tablo_diyalog.setCellWidget(r_idx, 3, cmb_ses)

                _rtl_d = sentez_dili_rtl_mi(self.config_manager.user_settings.get("sentez_dili", "ar"))
                ar_item = QTableWidgetItem(_rtl_gorunum_metni(arapca))
                ar_item.setFont(arapca_font if _rtl_d else QFont("Segoe UI", 10))
                ar_item.setTextAlignment((Qt.AlignRight if _rtl_d else Qt.AlignLeft) | Qt.AlignVCenter)
                self.tablo_diyalog.setItem(r_idx, 4, ar_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_diyalog.setItem(r_idx, 5, ak_item)

                durum_kodu = STATUS_EXISTING if mevcut_yol_str else STATUS_READY
                self.tablo_diyalog.setItem(r_idx, 6, set_status_item(QTableWidgetItem(), durum_kodu))
                self.tablo_diyalog.setCellWidget(r_idx, 7, self._diyalog_islem_hucresi_olustur(r_idx, mevcut_yol_str))

            self._diyalog_cakismasiz_ses_ata(kullanici_tikladi=False)
            for r_idx, s in enumerate(satirlar):
                ozel_kod = ses_secimi_kodunu_cozumle(
                    str(s.get("ref_id") or s.get("ses_secimi") or s.get("referans_ses") or "")
                )
                if ozel_kod and ozel_kod not in ("otomatik", "", "IKISI"):
                    cmb_w = self.tablo_diyalog.cellWidget(r_idx, 3)
                    if isinstance(cmb_w, QComboBox):
                        idx_s = cmb_w.findData(ozel_kod)
                        if idx_s >= 0:
                            cmb_w.setCurrentIndex(idx_s)
            bind_text(self.lbl_diyalog_sayac, "dialogue.adim_3_diyalog_replikleri_satir_2", satirlar_count=len(satirlar), dlg_id=dlg_id)
            if self.ozel_worker is None or not self.ozel_worker.isRunning():
                bind_format(self.progress_diyalog, "batch.hazir_p")
        finally:
            self._diyalog_tablo_yukleniyor = False

    def _diyalog_satir_referansini_dinle(self, row_idx: int) -> None:
        cmb = self.tablo_diyalog.cellWidget(row_idx, 3)
        if isinstance(cmb, QComboBox):
            ref_id = cmb.currentData()
            yol = self.config_manager.resolve_voice_path(ref_id)
            self.ana_pencere.ses_dosyasini_cal(str(yol))

    def _diyalog_cakismasiz_ses_ata(self, kullanici_tikladi: bool = False) -> None:
        if self.tablo_diyalog.rowCount() == 0:
            return
        if kullanici_tikladi:
            self._rol_rotasyon_sayaci += 1

        gecici_satirlar = []
        for r_idx in range(self.tablo_diyalog.rowCount()):
            konusmaci = (self.tablo_diyalog.item(r_idx, 1).text() if self.tablo_diyalog.item(r_idx, 1) else f"Kisi_{r_idx}").strip()
            cinsiyet = ("K" if str((self.tablo_diyalog.item(r_idx, 2).data(Qt.UserRole) or self.tablo_diyalog.item(r_idx, 2).text()) if self.tablo_diyalog.item(r_idx, 2) else "E").strip().upper() in ("K", "F", "أ", "ز") else "E")
            _akt_i = self.cmb_hazir_diyalog.currentData()
            _k_sat = self.diyalog_listesi[_akt_i].get('satirlar', []) if (_akt_i is not None and 0 <= _akt_i < len(self.diyalog_listesi)) else []
            _yg = str(_k_sat[r_idx].get('yas_grubu', '')) if r_idx < len(_k_sat) else ''
            gecici_satirlar.append({"konusmaci": konusmaci, "cinsiyet": cinsiyet, "yas_grubu": _yg})

        harita = diyalog_icin_otomatik_rol_haritasi_olustur(
            self.config_manager.voice_pool,
            gecici_satirlar,
            rotasyon_sayaci=self._rol_rotasyon_sayaci,
        )
        ses_ad_sozlugu = {v["id"]: v.get("ad", v["id"]) for v in self.config_manager.voice_pool}

        for r_idx in range(self.tablo_diyalog.rowCount()):
            konusmaci = gecici_satirlar[r_idx]["konusmaci"]
            cmb = self.tablo_diyalog.cellWidget(r_idx, 3)
            if isinstance(cmb, QComboBox) and konusmaci in harita:
                idx_ses = cmb.findData(harita[konusmaci])
                if idx_ses >= 0:
                    cmb.setCurrentIndex(idx_ses)

        if kullanici_tikladi:
            ozet_parcalar = [f"{k} -> {ses_ad_sozlugu.get(vid, vid)}" for k, vid in harita.items()]
            ozet_metin = " | ".join(ozet_parcalar)
            bind_format(self.progress_diyalog, "dialogue.yeni_roller", v1=ozet_metin[:55])

    def _diyalog_bos_replik_ekle(self) -> None:
        self._diyalog_tablo_yukleniyor = True
        try:
            r_idx = self.tablo_diyalog.rowCount()
            self.tablo_diyalog.insertRow(r_idx)
            self.tablo_diyalog.setItem(r_idx, 0, QTableWidgetItem(str(r_idx + 1)))
            self.tablo_diyalog.setItem(r_idx, 1, QTableWidgetItem(tr('auto.tab_dialogue_mixin_71b278dbbc')))
            self.tablo_diyalog.setItem(r_idx, 2, QTableWidgetItem("E"))

            cmb_ses = QComboBox()
            _kompakt_combobox_ayarla(cmb_ses, 150)
            for ses in self.config_manager.voice_pool:
                cmb_ses.addItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"]), ses["id"])
            self.tablo_diyalog.setCellWidget(r_idx, 3, cmb_ses)

            arapca_font = profesyonel_arapca_font_olustur(16)
            _dil_dr = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
            ar = dil_ornek_metin_getir(_dil_dr, "diyalog")
            ak = arapca_akustik_metin_hazirla(ar)

            _rtl_dr = sentez_dili_rtl_mi(_dil_dr)
            ar_it = QTableWidgetItem(_rtl_gorunum_metni(ar))
            ar_it.setFont(arapca_font if _rtl_dr else QFont("Segoe UI", 10))
            ar_it.setTextAlignment((Qt.AlignRight if _rtl_dr else Qt.AlignLeft) | Qt.AlignVCenter)
            self.tablo_diyalog.setItem(r_idx, 4, ar_it)

            ak_it = QTableWidgetItem(_rtl_gorunum_metni(ak))
            ak_it.setFont(arapca_font)
            ak_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ak_it.setForeground(QColor("#10b981"))
            self.tablo_diyalog.setItem(r_idx, 5, ak_it)

            self.tablo_diyalog.setItem(r_idx, 6, set_status_item(QTableWidgetItem(), STATUS_READY))
            self.tablo_diyalog.setCellWidget(r_idx, 7, self._diyalog_islem_hucresi_olustur(r_idx, ""))

            aktif_idx = self.cmb_hazir_diyalog.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.diyalog_listesi):
                self.diyalog_listesi[aktif_idx].setdefault("satirlar", []).append(
                    {"sira": r_idx + 1, "konusmaci": "Ömer", "cinsiyet": "E", "arapca": ar, "turkce": ""}
                )
            self._diyalog_filtresini_uygula()
        finally:
            self._diyalog_tablo_yukleniyor = False

    def _diyalog_secili_replik_sil(self) -> None:
        if self.ozel_worker is not None and self.ozel_worker.isRunning():
            QMessageBox.warning(self, tr("batch.islem_suruyor"), tr("dialogue.seslendirme_devam_ederken_satir_silineme"))
            return
        secili = self.tablo_diyalog.currentRow()
        if secili < 0:
            QMessageBox.information(self, tr("batch.satir_secilmedi"), tr("dialogue.lutfen_silmek_istediginiz_replik_satirin"))
            return

        aktif_idx = self.cmb_hazir_diyalog.currentData()
        if aktif_idx is not None and 0 <= aktif_idx < len(self.diyalog_listesi):
            satirlar = self.diyalog_listesi[aktif_idx].get("satirlar", [])
            if 0 <= secili < len(satirlar):
                satirlar.pop(secili)

        self._diyalog_tablo_yukleniyor = True
        try:
            self.tablo_diyalog.removeRow(secili)
            for r_i in range(self.tablo_diyalog.rowCount()):
                if self.tablo_diyalog.item(r_i, 0):
                    self.tablo_diyalog.item(r_i, 0).setText(str(r_i + 1))
                uretilen_yol = ""
                mevcut_w = self.tablo_diyalog.cellWidget(r_i, 7)
                if isinstance(mevcut_w, QWidget):
                    for btn in mevcut_w.findChildren(QPushButton):
                        # Ses yolu görünen metinden değil, dil-bağımsız dinamik özellikten okunur.
                        yol_ozellik = btn.property(_SES_YOLU_OZELLIGI)
                        if yol_ozellik:
                            uretilen_yol = str(yol_ozellik)
                            break
                self.tablo_diyalog.setCellWidget(r_i, 7, self._diyalog_islem_hucresi_olustur(r_i, uretilen_yol))
        finally:
            self._diyalog_tablo_yukleniyor = False
        self._diyalog_filtresini_uygula()

    def _diyalog_sentez_ve_birlestir_baslat(self, sadece_satirlar: Optional[List[int]] = None) -> None:
        if self.tablo_diyalog.rowCount() == 0:
            QMessageBox.warning(self, tr("dialogue.tablo_bos"), tr("dialogue.seslendirilecek_diyalog_repligi_bulunama"))
            return
        if not self._ozel_isci_hazirla_ve_bekle():
            return

        secilen_motor = self.cmb_diyalog_motor.currentData() or "SPARK_ARABIC"
        if hasattr(self.ana_pencere, 'motor_hazirlik_kontrol_et'):
            secilen_motor = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor)
            if not secilen_motor:
                return
        kontrol_satirlari = sadece_satirlar if sadece_satirlar is not None else list(range(self.tablo_diyalog.rowCount()))
        if sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar")) and secilen_motor == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
            harekesiz_say = sum(
                1 for r in kontrol_satirlari
                if self.tablo_diyalog.item(r, 4)
                and _rtl_temiz_metin(self.tablo_diyalog.item(r, 4).text())
                and not arapca_hareke_analizi_yap(_rtl_temiz_metin(self.tablo_diyalog.item(r, 4).text()))["spark_uygun"]
            )
            if harekesiz_say > 0:
                karar = _toplu_harekesiz_satir_onayi_al(self, harekesiz_say, len(kontrol_satirlari))
                if karar == "IPTAL":
                    return
                if karar == "OTOMATIK_HAREKELE":
                    self._diyalog_repliklerini_otomatik_harekele(hedef_indisler=sadece_satirlar)
                elif karar == "DIREKT_TTS_GEC":
                    secilen_motor = "FAST_DIRECT_TTS"
                    idx_m = self.cmb_diyalog_motor.findData("FAST_DIRECT_TTS")
                    if idx_m >= 0:
                        self.cmb_diyalog_motor.setCurrentIndex(idx_m)

        satirlar: List[Dict[str, Any]] = []
        duygu = self.cmb_diyalog_duygu.currentData() or "canli_diyalog"
        hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))

        self._diyalog_tablo_yukleniyor = True
        try:
            for r_idx in range(self.tablo_diyalog.rowCount()):
                cins = ("K" if str((self.tablo_diyalog.item(r_idx, 2).data(Qt.UserRole) or self.tablo_diyalog.item(r_idx, 2).text()) if self.tablo_diyalog.item(r_idx, 2) else "E").strip().upper() in ("K", "F", "أ", "ز") else "E")
                arapca = _rtl_temiz_metin(self.tablo_diyalog.item(r_idx, 4).text() if self.tablo_diyalog.item(r_idx, 4) else "")
                mevcut_ak = _rtl_temiz_metin(self.tablo_diyalog.item(r_idx, 5).text() if self.tablo_diyalog.item(r_idx, 5) else "")
                yeni_ak = mevcut_ak or (arapca_akustik_metin_hazirla(arapca, kelime_turu="genel", hikmetli_durak_ekle=hikmetli) if arapca else "")
                if arapca and self.tablo_diyalog.item(r_idx, 5) and not mevcut_ak:
                    self.tablo_diyalog.item(r_idx, 5).setText(_rtl_gorunum_metni(yeni_ak))
                cmb = self.tablo_diyalog.cellWidget(r_idx, 3)
                ref_id = cmb.currentData() if isinstance(cmb, QComboBox) else "ref_erkek_1"
                sira_it = self.tablo_diyalog.item(r_idx, 0)
                ozel_dosya = str(sira_it.data(Qt.UserRole) or "") if sira_it else ""
                _d_ext = self._diyalog_cikti_uzantisi()
                dosya_adi = (re.sub(r"\.(mp3|wav)$", "", ozel_dosya, flags=re.IGNORECASE) + _d_ext) if ozel_dosya else f"satir_{r_idx + 1:02d}_{cins}{_d_ext}"
                satirlar.append({
                    "arapca": arapca,
                    "akustik": yeni_ak,
                    "ref_id": ref_id,
                    "dosya_adi": dosya_adi,
                })
        finally:
            self._diyalog_tablo_yukleniyor = False

        if not any(s.get("arapca") for s in satirlar):
            QMessageBox.warning(self, tr("dialogue.metin_bos"), tr("dialogue.seslendirilecek_dolu_bir_replik_satiri"))
            return

        dlg_id = guvenli_kimlik_temizle(self.edt_diyalog_id.text().strip(), varsayilan="dlg_001")
        ust_kok = Path(self.edt_diyalog_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "diyaloglar"))
        cikti_klasor = guvenli_hedef_yol_cozumle(ust_kok, dlg_id)
        preset = self.config_manager.get_preset("diyalog")

        self.cmb_hazir_diyalog.setEnabled(False)
        self.btn_diyalog_uret.setEnabled(False)
        self.btn_diyalog_coklu_uret.setEnabled(False)
        self._aktif_ozel_sekme = 'diyalog'
        self._son_diyalog_coklu = False
        self._son_diyalog_satirlar = list(sadece_satirlar) if sadece_satirlar is not None else None
        self.btn_diyalog_duraklat.setEnabled(True)
        self._ozel_durdur_butonu_ayarla('diyalog', 'durdur')
        self.progress_diyalog.setValue(2)
        bind_format(self.progress_diyalog, "dialogue.baslatiliyor_p")
        
        self._son_diyalog_tek_satir_mi = bool(sadece_satirlar is not None and len(sadece_satirlar) <= 1)
        
        worker = DiyalogVeMetinOzelWorker(
            ana_pencere=self.ana_pencere,
            satirlar=satirlar,
            mod_kodu="diyalog",
            secilen_motor_tipi=secilen_motor,
            cikti_klasoru=cikti_klasor,
            birlesik_dosya_adi=self._diyalog_birlesik_dosya_adi_getir(),
            bosluk_ms=int(self.spn_diyalog_bosluk.value()),
            hiz=float(preset.get("hiz", 0.94)),
            temperature=float(preset.get("temperature", 0.56)),
            referans_ses_kullan=(secilen_motor != "FAST_DIRECT_TTS"),
            birlestir_aktif=self.chk_diyalog_birlestir.isChecked(),
            secilen_duygu_tonu=duygu,
            mevcut_sesleri_atla=self.chk_diyalog_mevcut_atla.isChecked() if sadece_satirlar is None else False,
            sadece_secili_satirlar=sadece_satirlar,
        )
        self.ozel_worker = worker
        self._bekleyen_ozel_isciler.append(worker)
        worker.ilerleme_sinyali.connect(lambda t, top, m, w=worker: self._diyalog_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None)
        worker.satir_durum_sinyali.connect(lambda i, d, y, w=worker: self._diyalog_satir_durumu_guncelle(i, d, y) if w is self.ozel_worker else None)
        worker.tamamlandi_sinyali.connect(lambda b, m, y, w=worker: self._diyalog_birlestirme_tamamlandi(b, m, y) if w is self.ozel_worker else None)
        worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
        worker.start()

    def _coklu_diyalog_sec_ve_uret_diyalogu(self) -> None:
        if not self.diyalog_listesi:
            QMessageBox.warning(self, tr("dialogue.diyalog_yok"), tr("dialogue.lutfen_once_json_ac_veya"))
            return

        dlg = CokluKayitSecimDialog(
            self.diyalog_listesi,
            baslik=tr("dialogue.coklu_diyalog_secimi_ayri_klasorlerde"),
            varsayilan_hepsi_secili=False if self.secili_diyalog_indisleri else True,
            onceden_secili_indisler=self.secili_diyalog_indisleri,
            koyu_tema=self.koyu_tema,
            parent=self,
        )
        if dlg.exec() != QDialog.Accepted or not dlg.secilen_indisler:
            return

        self.secili_diyalog_indisleri = set(dlg.secilen_indisler)
        idx_f = self.cmb_diyalog_filtre.findData("SECILENLER")
        if idx_f >= 0:
            self.cmb_diyalog_filtre.setCurrentIndex(idx_f)
        self._diyalog_filtresini_uygula()

        ilk_idx = dlg.secilen_indisler[0]
        idx_cmb = self.cmb_hazir_diyalog.findData(ilk_idx)
        if idx_cmb >= 0:
            self.cmb_hazir_diyalog.setCurrentIndex(idx_cmb)
            self._secili_diyalogu_tabloya_yukle()

        if not dlg.hemen_uret_istendi:
            return
        if not self._ozel_isci_hazirla_ve_bekle():
            return

        secilenler = [self.diyalog_listesi[i] for i in dlg.secilen_indisler]
        secilen_motor = self.cmb_diyalog_motor.currentData() or "SPARK_ARABIC"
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
                    self._secili_diyalogu_tabloya_yukle()
                elif karar == "DIREKT_TTS_GEC":
                    secilen_motor = "FAST_DIRECT_TTS"
                    idx_m = self.cmb_diyalog_motor.findData("FAST_DIRECT_TTS")
                    if idx_m >= 0:
                        self.cmb_diyalog_motor.setCurrentIndex(idx_m)

        ust_klasor = Path(self.edt_diyalog_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "diyaloglar"))

        self.btn_diyalog_uret.setEnabled(False)
        self.btn_diyalog_coklu_uret.setEnabled(False)
        self._aktif_ozel_sekme = 'diyalog'
        self._son_diyalog_coklu = True
        self._son_diyalog_satirlar = None
        self.btn_diyalog_duraklat.setEnabled(True)
        self._ozel_durdur_butonu_ayarla('diyalog', 'durdur')
        self.progress_diyalog.setValue(2)
        bind_format(self.progress_diyalog, "dialogue.coklu_uretim_baslatiliyor_p")

        self._son_diyalog_tek_satir_mi = False
        worker = CokluGrupSentezWorker(
            ana_pencere=self.ana_pencere,
            secilen_gruplar=secilenler,
            mod_kodu="diyalog",
            secilen_motor_tipi=secilen_motor,
            ust_cikti_klasoru=ust_klasor,
            birlesik_dosya_adi=self._diyalog_birlesik_dosya_adi_getir(),
            bosluk_ms=int(self.spn_diyalog_bosluk.value()),
            birlestir_aktif=self.chk_diyalog_birlestir.isChecked(),
            secilen_duygu_tonu=self.cmb_diyalog_duygu.currentData() or "canli_diyalog",
            mevcut_sesleri_atla=self.chk_diyalog_mevcut_atla.isChecked(),
        )
        self.ozel_worker = worker
        self._bekleyen_ozel_isciler.append(worker)
        worker.grup_degisti_sinyali.connect(lambda g_id, w=worker: self._coklu_grup_degisti_diyalog(g_id) if w is self.ozel_worker else None)
        worker.satir_durum_sinyali.connect(lambda i, d, y, w=worker: self._diyalog_satir_durumu_guncelle(i, d, y) if w is self.ozel_worker else None)
        worker.ilerleme_sinyali.connect(lambda t, top, m, w=worker: self._diyalog_ilerleme_guncelle(t, top, m) if w is self.ozel_worker else None)
        worker.tamamlandi_sinyali.connect(lambda b, m, y, w=worker: self._diyalog_birlestirme_tamamlandi(b, m, y) if w is self.ozel_worker else None)
        worker.finished.connect(lambda w=worker: self._ozel_isci_bitti_temizle(w))
        worker.start()

    def _diyalog_ilerleme_guncelle(self, tamam: int, toplam: int, mesaj: str) -> None:
        yuzde = int(round((tamam / float(max(1, toplam))) * 100))
        self.progress_diyalog.setValue(yuzde)
        self.progress_diyalog.setFormat(f"%p% — {mesaj[:48]}")

    def _diyalog_satir_durumu_guncelle(self, idx: int, durum: str, dosya_yolu: str) -> None:
        if idx < 0 or idx >= self.tablo_diyalog.rowCount():
            return
        # İşçi yükü: "STATUS_X", "STATUS_X|detay" veya eski Türkçe metin → dil-bağımsız kod
        kod, detay = status_code_from_legacy(durum)
        self.tablo_diyalog.setItem(idx, 6, set_status_item(QTableWidgetItem(), kod, detay))
        if kod == STATUS_GENERATING:
            for r in range(self.tablo_diyalog.rowCount()):
                if r != idx:
                    eski_tip = _durum_vurgu_tipi(self.tablo_diyalog.item(r, 6))
                    _tablo_satirini_vurgula(self.tablo_diyalog, r, eski_tip, self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
            _tablo_satirini_vurgula(self.tablo_diyalog, idx, "aktif", self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
        elif status_is_ok(kod):
            _tablo_satirini_vurgula(self.tablo_diyalog, idx, "tamam", self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
        elif status_is_failed(kod):
            _tablo_satirini_vurgula(self.tablo_diyalog, idx, "hata", self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
        else:
            _tablo_satirini_vurgula(self.tablo_diyalog, idx, "normal", self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))

        if dosya_yolu and os.path.exists(dosya_yolu):
            self.tablo_diyalog.setCellWidget(idx, 7, self._diyalog_islem_hucresi_olustur(idx, dosya_yolu))

    def _diyalog_birlestirme_tamamlandi(self, basarili: bool, mesaj: str, birlesik_yol: str) -> None:
        self.cmb_hazir_diyalog.setEnabled(True)
        self.btn_diyalog_uret.setEnabled(True)
        self.btn_diyalog_coklu_uret.setEnabled(True)
        self.btn_diyalog_duraklat.setEnabled(False)
        bind_text(self.btn_diyalog_duraklat, "common.pause")
        if basarili:
            self._ozel_durdur_butonu_ayarla('diyalog', 'pasif')
        elif self._diyalog_kalan_satirlar():
            self._ozel_durdur_butonu_ayarla('diyalog', 'devam')
        else:
            self._ozel_durdur_butonu_ayarla('diyalog', 'pasif')
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

        if basarili:
            self.progress_diyalog.setValue(100)
            bind_format(self.progress_diyalog, "dialogue.tamamlandi_100")
            if birlesik_yol and os.path.exists(birlesik_yol):
                self.son_birlesik_diyalog_yolu = birlesik_yol
                self.ana_pencere.son_erkek_veya_tek_ses = birlesik_yol
                self.btn_diyalog_tam_dinle.setEnabled(True)

            guc = self.cmb_diyalog_guc.currentData() if hasattr(self, "cmb_diyalog_guc") else "YOK"
            if guc and guc != "YOK" and not getattr(self, "_son_diyalog_tek_satir_mi", False):
                islem_sonu_guc_eylemini_calistir(self.ana_pencere, str(guc), mesaj)
                return

            if birlesik_yol and os.path.exists(birlesik_yol):
                self.ana_pencere.ses_dosyasini_cal(birlesik_yol)
        else:
            bind_format(self.progress_diyalog, "common.stopped_can_resume" if getattr(self, '_diyalog_devam_modu', False) else "common.stopped_ready")
            # Durdurma kararı mesaj metninden değil, işçinin dil-bağımsız sonuç kodundan okunur.
            w = self.ozel_worker
            kullanici_durdurdu = bool(getattr(w, "kullanici_durdurdu", False)) or getattr(w, "sonuc_kodu", "") == "STOPPED"
            if not kullanici_durdurdu:
                QMessageBox.warning(self, tr("dialogue.diyalog_uyarisi"), mesaj)
