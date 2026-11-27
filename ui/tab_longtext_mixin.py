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

class UzunMetinAltSekmeMixin:
    def _alt_sekme_uzun_metin_olustur(self) -> QWidget:
        sayfa = QWidget()
        layout = QVBoxLayout(sayfa)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)

        # 4. Sekme ve Diyalog Sekmesi ile Birebir Uyumlu Yan Yana İkiz Kart Düzeni
        ust_kartlar_h = QHBoxLayout()
        ust_kartlar_h.setSpacing(10)

        adim1_kutu = QGroupBox("Adım 1 — Okuma Metnini Seçin veya Dosya Yükleyin")
        adim1_bar = QHBoxLayout(adim1_kutu)
        adim1_bar.setContentsMargins(10, 8, 10, 8)
        adim1_bar.setSpacing(6)

        adim1_bar.addWidget(QLabel("Metin:"))
        self.cmb_hazir_metin = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_hazir_metin, 150)
        self.cmb_hazir_metin.setToolTip("4 hazır okuma metninden veya yüklediğiniz dosyadaki metinlerden birini seçin.")
        self.cmb_hazir_metin.currentIndexChanged.connect(self._secili_metni_yukle)
        adim1_bar.addWidget(self.cmb_hazir_metin, stretch=1)

        btn_harici_metin = QPushButton("📂 Bilgisayardan Dosya Aç")
        btn_harici_metin.setFixedHeight(28)
        btn_harici_metin.setToolTip("Bilgisayarınızdan JSON veya TXT formatında okuma metni yükler.")
        btn_harici_metin.setStyleSheet("background-color: #059669; color: white; border: none; padding: 4px 12px; font-weight: bold;")
        btn_harici_metin.clicked.connect(self._disaridan_metin_dosyasi_ac)
        adim1_bar.addWidget(btn_harici_metin)

        btn_metin_demo = QPushButton("✨ Örnek Demo Yükle")
        btn_metin_demo.setFixedHeight(28)
        btn_metin_demo.setToolTip("Uygulama içindeki 4 hazır okuma metnini yükler.")
        btn_metin_demo.clicked.connect(self._metin_demo_yukle)
        adim1_bar.addWidget(btn_metin_demo)
        ust_kartlar_h.addWidget(adim1_kutu, stretch=1)

        adim2_kutu = QGroupBox("Adım 2 — Seslendirme Motoru, Anlatıcı Karakter ve Metin Araçları")
        adim2_bar = QHBoxLayout(adim2_kutu)
        adim2_bar.setContentsMargins(10, 8, 10, 8)
        adim2_bar.setSpacing(6)

        adim2_bar.addWidget(QLabel("Motor:"))
        self.cmb_metin_motor = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_motor, 145)
        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        _motor_secici_doldur(self.cmb_metin_motor, aktif_m)
        self.cmb_metin_motor.currentIndexChanged.connect(
            lambda: self._motor_tercihini_kaydet(self.cmb_metin_motor)
        )
        adim2_bar.addWidget(self.cmb_metin_motor, stretch=1)

        adim2_bar.addWidget(QLabel("Anlatıcı:"))
        self.cmb_metin_anlatici = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_anlatici, 130)
        for ses in self.config_manager.voice_pool:
            self.cmb_metin_anlatici.addItem(f"{ses.get('ad')}", ses["id"])
        adim2_bar.addWidget(self.cmb_metin_anlatici, stretch=1)

        btn_metin_kucult = QPushButton("➖ A-")
        btn_metin_kucult.setFixedSize(40, 28)
        btn_metin_kucult.setToolTip("Paragraf kutusundaki Arapça yazı boyutunu küçültür.")
        btn_metin_kucult.clicked.connect(lambda: self._paragraf_yazi_boyutunu_degistir(-2))
        adim2_bar.addWidget(btn_metin_kucult)

        btn_metin_buyut = QPushButton("➕ A+")
        btn_metin_buyut.setFixedSize(40, 28)
        btn_metin_buyut.setToolTip("Paragraf kutusundaki Arapça yazı boyutunu büyütür.")
        btn_metin_buyut.clicked.connect(lambda: self._paragraf_yazi_boyutunu_degistir(+2))
        adim2_bar.addWidget(btn_metin_buyut)

        btn_bol = QPushButton("✂️ Cümlelere Böl")
        btn_bol.setFixedHeight(28)
        btn_bol.setToolTip("Paragraf kutusundaki metni doğal nefes ve noktalama sınırlarından cümlelere ayırır.")
        btn_bol.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 4px 10px; font-weight: bold;")
        btn_bol.clicked.connect(self._uzun_metni_parcalara_ayir_ve_tabloya_yaz)
        adim2_bar.addWidget(btn_bol)
        ust_kartlar_h.addWidget(adim2_kutu, stretch=1)

        layout.addLayout(ust_kartlar_h)

        # Orta Kutu: 4. Sekme ile Birebir Aynı Duygu Tonu, Çıktı Klasörü ve Checkpoint Ayarları
        metin_ayar_kutu = QGroupBox("Duygu Tonu, Çıktı Klasörü ve Checkpoint Ayarları")
        m_ayar_bar = QHBoxLayout(metin_ayar_kutu)
        m_ayar_bar.setContentsMargins(10, 6, 10, 6)
        m_ayar_bar.setSpacing(8)

        m_ayar_bar.addWidget(QLabel("Tonlama:"))
        self.cmb_metin_duygu = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_duygu, 145)
        for d_kod, d_bilgi in DUYGU_TONU_PROFILLERI.items():
            self.cmb_metin_duygu.addItem(d_bilgi["ad"], d_kod)
        idx_oyku = self.cmb_metin_duygu.findData("oykuleyici_dingin")
        if idx_oyku >= 0:
            self.cmb_metin_duygu.setCurrentIndex(idx_oyku)
        self.cmb_metin_duygu.setToolTip("Okuma metninde kullanılacak duygu ve tonlama profilini seçin.")
        m_ayar_bar.addWidget(self.cmb_metin_duygu, stretch=1)

        self.chk_metin_mevcut_atla = QCheckBox("⏭️ Mevcutları Atla (Checkpoint)")
        self.chk_metin_mevcut_atla.setChecked(True)
        self.chk_metin_mevcut_atla.setToolTip("Daha önce üretilmiş sağlam cümle seslerini atlayarak kaldığı yerden devam eder.")
        m_ayar_bar.addWidget(self.chk_metin_mevcut_atla)

        m_ayar_bar.addWidget(QLabel("Çıktı Klasörü:"))
        self.edt_metin_ust_cikti = QLineEdit(str(self.config_manager.get_default_output_dir() / "metinler"))
        self.edt_metin_ust_cikti.setMinimumWidth(130)
        m_ayar_bar.addWidget(self.edt_metin_ust_cikti, stretch=1)

        btn_metin_cikti_sec = QPushButton("📁 Değiştir...")
        btn_metin_cikti_sec.setFixedHeight(26)
        btn_metin_cikti_sec.clicked.connect(self._metin_ust_cikti_sec)
        m_ayar_bar.addWidget(btn_metin_cikti_sec)

        btn_metin_vakif = QPushButton("🔄 Vakıfları Güncelle")
        btn_metin_vakif.setFixedHeight(26)
        btn_metin_vakif.clicked.connect(self._metin_vakiflarini_guncelle)
        m_ayar_bar.addWidget(btn_metin_vakif)
        layout.addWidget(metin_ayar_kutu)

        self.txt_uzun_paragraf = QTextEdit()
        self.txt_uzun_paragraf.setLayoutDirection(Qt.RightToLeft)
        self.txt_uzun_paragraf.setFont(profesyonel_arapca_font_olustur(max(16, oturum_arapca_font_boyutu_getir() - 4)))
        self.txt_uzun_paragraf.setMaximumHeight(74)
        self.txt_uzun_paragraf.setPlaceholderText("اِلْصَقِ النَّصَّ الْعَرَبِيَّ الطَّوِيلَ أَوِ الْفِقْرَةَ هُنَا...")
        layout.addWidget(self.txt_uzun_paragraf)

        # Tablo Üst Barı: 4. Sekme ve Diyalog Sekmesi ile Birebir Aynı Kuyruk Araç Çubuğu
        tablo_ust_bar = QHBoxLayout()
        tablo_ust_bar.setContentsMargins(2, 0, 2, 0)
        tablo_ust_bar.setSpacing(6)

        self.lbl_metin_sayac = QLabel("📋 Adım 3 — Okuma Metni Cümle Kuyruğu:")
        self.lbl_metin_sayac.setStyleSheet("color: #0284c7; font-weight: bold;")
        tablo_ust_bar.addWidget(self.lbl_metin_sayac)
        tablo_ust_bar.addStretch()

        tablo_ust_bar.addWidget(QLabel("🔍 Görünüm:"))
        self.cmb_metin_filtre = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_metin_filtre, 145)
        self.cmb_metin_filtre.addItem("📋 Tüm Kayıtları Göster", "TUMU")
        self.cmb_metin_filtre.addItem("🎯 Sadece Seçilenleri Göster", "SECILENLER")
        self.cmb_metin_filtre.addItem("❌ Sadece Hatalıları Göster", "HATALILAR")
        self.cmb_metin_filtre.addItem("✅ Tamamlananları Göster", "TAMAMLANANLAR")
        self.cmb_metin_filtre.currentIndexChanged.connect(self._metin_filtresini_uygula)
        tablo_ust_bar.addWidget(self.cmb_metin_filtre)

        btn_metin_harekele = QPushButton("✨ Harekesizleri Harekele")
        btn_metin_harekele.setFixedHeight(26)
        btn_metin_harekele.setStyleSheet("background-color: #059669; color: white; border: none; padding: 2px 10px;")
        btn_metin_harekele.setToolTip("Metindeki harekesiz veya eksik harekeli cümleleri otomatik harekeler.")
        btn_metin_harekele.clicked.connect(self._uzun_metni_otomatik_harekele)
        tablo_ust_bar.addWidget(btn_metin_harekele)

        btn_metin_hatali = QPushButton("🔄 Hatalıları Üret")
        btn_metin_hatali.setFixedHeight(26)
        btn_metin_hatali.setToolTip("Tabloda ❌ Hata veren cümleleri yeniden üretir.")
        btn_metin_hatali.clicked.connect(self._metin_hatalilari_uret)
        tablo_ust_bar.addWidget(btn_metin_hatali)
        
        btn_metin_denetle = QPushButton("🩺 Sesleri Denetle")
        btn_metin_denetle.setFixedHeight(26)
        btn_metin_denetle.setToolTip("Mevcut cümle seslerini tarar; cızırtılı veya bozuk olanları ❌ Hata olarak işaretler.")
        btn_metin_denetle.clicked.connect(self._metin_mevcut_sesleri_denetle)
        tablo_ust_bar.addWidget(btn_metin_denetle)

        btn_cumle_ekle = QPushButton("➕ Satır Ekle")
        btn_cumle_ekle.setFixedHeight(26)
        btn_cumle_ekle.setToolTip("Cümle kuyruğunun sonuna yeni bir düzenlenebilir cümle satırı ekler.")
        btn_cumle_ekle.clicked.connect(self._metin_bos_cumle_ekle)
        tablo_ust_bar.addWidget(btn_cumle_ekle)

        btn_cumle_sil = QPushButton("➖ Satır Sil")
        btn_cumle_sil.setFixedHeight(26)
        btn_cumle_sil.setToolTip("Tabloda tıklayarak seçtiğiniz cümle satırını kuyruktan siler.")
        btn_cumle_sil.clicked.connect(self._metin_secili_cumle_sil)
        tablo_ust_bar.addWidget(btn_cumle_sil)

        btn_metin_kaynak_kaldir = QPushButton("✖️ Kaynağı Kaldır")
        btn_metin_kaynak_kaldir.setFixedHeight(26)
        btn_metin_kaynak_kaldir.setToolTip("Yüklü okuma metni listesini temizler.")
        btn_metin_kaynak_kaldir.setStyleSheet("background-color: #475569; color: white;")
        btn_metin_kaynak_kaldir.clicked.connect(self._metin_kaynagini_kaldir)
        tablo_ust_bar.addWidget(btn_metin_kaynak_kaldir)

        layout.addLayout(tablo_ust_bar)

        self.tablo_metin_cumleler = QTableWidget(0, 5)
        self.tablo_metin_cumleler.verticalHeader().setDefaultSectionSize(42)
        self.tablo_metin_cumleler.setHorizontalHeaderLabels([
            "No",
            "Orijinal Cümle (Düzenlenebilir)",
            "Vakıflı Akustik Metin (Düzenlenebilir)",
            "Durum",
            "Dinle & İşlem",
        ])
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.tablo_metin_cumleler.cellChanged.connect(self._metin_hucre_duzenlendi)
        layout.addWidget(self.tablo_metin_cumleler, stretch=1)

        alt_bar = QHBoxLayout()
        alt_bar.setSpacing(6)
        alt_bar.addWidget(QLabel("Klasör:"))
        self.edt_metin_id = QLineEdit("metin_001")
        self.edt_metin_id.setFixedWidth(90)
        alt_bar.addWidget(self.edt_metin_id)

        alt_bar.addWidget(QLabel("Nefes:"))
        self.spn_metin_bosluk = QSpinBox()
        self.spn_metin_bosluk.setRange(100, 1500)
        self.spn_metin_bosluk.setSingleStep(50)
        self.spn_metin_bosluk.setValue(300)
        self.spn_metin_bosluk.setSuffix(" ms")
        alt_bar.addWidget(self.spn_metin_bosluk)

        self.chk_metin_birlestir = QCheckBox("🔗 Cümleleri Birleştir (tamami.mp3)")
        self.chk_metin_birlestir.setChecked(
            bool(self.config_manager.user_settings.get("metin_birlestir_aktif", True))
        )
        self.chk_metin_birlestir.toggled.connect(self._metin_birlestir_secimi_degisti)
        alt_bar.addWidget(self.chk_metin_birlestir)

        self.btn_metin_uret = QPushButton("🎧 Seçiliyi Üret")
        self.btn_metin_uret.setFixedHeight(34)
        self.btn_metin_uret.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_metin_uret.clicked.connect(lambda: self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=None))
        alt_bar.addWidget(self.btn_metin_uret)

        self.btn_metin_coklu_uret = QPushButton("📚 Çoklu Seç && Üret...")
        self.btn_metin_coklu_uret.setFixedHeight(34)
        self.btn_metin_coklu_uret.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_metin_coklu_uret.clicked.connect(self._coklu_metin_sec_ve_uret_diyalogu)
        alt_bar.addWidget(self.btn_metin_coklu_uret)

        self.btn_metin_duraklat = QPushButton("⏸️ Duraklat")
        self.btn_metin_duraklat.setFixedHeight(34)
        self.btn_metin_duraklat.setEnabled(False)
        self.btn_metin_duraklat.clicked.connect(self._ozel_duraklat_veya_devam)
        alt_bar.addWidget(self.btn_metin_duraklat)

        self.btn_metin_durdur = QPushButton("⏹️ DURDUR")
        self.btn_metin_durdur.setFixedHeight(34)
        self.btn_metin_durdur.setEnabled(False)
        self.btn_metin_durdur.setStyleSheet("background-color: #dc2626; color: white; border: none; padding: 4px 10px;")
        self.btn_metin_durdur.clicked.connect(self._ozel_islemi_durdur)
        alt_bar.addWidget(self.btn_metin_durdur)

        self.progress_metin = QProgressBar()
        self.progress_metin.setFixedHeight(26)
        self.progress_metin.setMinimumWidth(150)
        self.progress_metin.setRange(0, 100)
        self.progress_metin.setValue(0)
        self.progress_metin.setFormat("Hazır (%p%)")
        alt_bar.addWidget(self.progress_metin, stretch=1)

        self.btn_metin_tam_dinle = QPushButton("🔊 Tümünü Dinle")
        self.btn_metin_tam_dinle.setFixedHeight(34)
        self.btn_metin_tam_dinle.setEnabled(False)
        self.btn_metin_tam_dinle.clicked.connect(lambda: self.ana_pencere.ses_dosyasini_cal(self.son_birlesik_metin_yolu))
        alt_bar.addWidget(self.btn_metin_tam_dinle)
        
        self.cmb_metin_guc = _guc_secici_kombo_olustur()
        self.cmb_metin_guc.setFixedHeight(34)
        alt_bar.addWidget(self.cmb_metin_guc)

        self.btn_metin_klasor_ac = QPushButton("📂 Klasörü Aç")
        self.btn_metin_klasor_ac.setFixedHeight(34)
        self.btn_metin_klasor_ac.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 4px 10px; font-weight: bold;"
        )
        self.btn_metin_klasor_ac.clicked.connect(self._metin_cikti_klasorunu_ac)
        alt_bar.addWidget(self.btn_metin_klasor_ac)

        layout.addLayout(alt_bar)
        return sayfa

    def _metin_ust_cikti_sec(self) -> None:
        klasor = QFileDialog.getExistingDirectory(self, "Okuma Metni Çıktı Klasörü Seç", self.edt_metin_ust_cikti.text())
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
            self.cmb_hazir_metin.addItem(f"{isaret}{m.get('id')} — {m.get('baslik_tr', '')}", i)
        if mevcut_gercek_idx is not None:
            idx_bul = self.cmb_hazir_metin.findData(mevcut_gercek_idx)
            if idx_bul >= 0:
                self.cmb_hazir_metin.setCurrentIndex(idx_bul)
            elif self.cmb_hazir_metin.count() > 0:
                self.cmb_hazir_metin.setCurrentIndex(0)
        self.cmb_hazir_metin.blockSignals(False)

        gorunen = 0
        for r in range(self.tablo_metin_cumleler.rowCount()):
            durum_txt = self.tablo_metin_cumleler.item(r, 3).text() if self.tablo_metin_cumleler.item(r, 3) else ""
            gizle = False
            if filtre == "HATALILAR":
                gizle = ("❌" not in durum_txt)
            elif filtre == "TAMAMLANANLAR":
                gizle = ("✅" not in durum_txt and "⏭️" not in durum_txt)
            self.tablo_metin_cumleler.setRowHidden(r, gizle)
            if not gizle:
                gorunen += 1

        secili_not = f" | 🎯 {len(self.secili_metin_indisleri)} metin seçili" if self.secili_metin_indisleri else ""
        self.lbl_metin_sayac.setText(
            f"📋 Adım 3 — Okuma Metni Cümle Kuyruğu ({gorunen}/{self.tablo_metin_cumleler.rowCount()} cümle görünür • Toplam {len(self.metin_listesi)} metin{secili_not})"
        )

    def _metin_hatalilari_uret(self) -> None:
        hatali = [
            r for r in range(self.tablo_metin_cumleler.rowCount())
            if self.tablo_metin_cumleler.item(r, 3) and "❌" in self.tablo_metin_cumleler.item(r, 3).text()
        ]
        if not hatali:
            QMessageBox.information(self, "Hatalı Satır Yok", "Metin tablosunda yeniden üretilecek hatalı (❌) cümle bulunamadı.")
            return
        self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=hatali)

    def _metin_birlestir_secimi_degisti(self, aktif_mi: bool) -> None:
        self.config_manager.user_settings["metin_birlestir_aktif"] = bool(aktif_mi)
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
            dosya_adi = ozel_dosya if ozel_dosya else f"satir_{r + 1:02d}.mp3"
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
                self.tablo_metin_cumleler.setItem(r, 3, QTableWidgetItem(f"❌ Bozuk: {neden[:22]}"))
                self.tablo_metin_cumleler.setCellWidget(r, 4, self._metin_islem_hucresi_olustur(r, ""))
                _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, "hata", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        if bozuk_indisler:
            if QMessageBox.question(
                self, "Bozuk Cümle Sesi Tespit Edildi",
                f"Taranan {incelenen} cümleden {len(bozuk_indisler)} tanesi cızırtılı/bozuk bulundu.\nŞimdi yeniden üretilsin mi?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            ) == QMessageBox.Yes:
                self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=bozuk_indisler)
        else:
            QMessageBox.information(self, "Denetim Temiz", f"Taranan {incelenen} cümle sesinin tamamı sağlam.")

    def _metin_islem_hucresi_olustur(self, row_idx: int, uretilen_yol: str = "") -> QWidget:
        kutu = QWidget()
        h = QHBoxLayout(kutu)
        h.setContentsMargins(3, 2, 3, 2)
        h.setSpacing(4)

        if uretilen_yol and os.path.exists(uretilen_yol):
            btn_dinle = QPushButton("🔊 Dinle")
            btn_dinle.setFixedHeight(26)
            btn_dinle.setToolTip(f"Üretilen Cümleyi Dinle: {uretilen_yol}")
            btn_dinle.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 8px;")
            btn_dinle.clicked.connect(lambda checked=False, p=uretilen_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_dinle)

        btn_uret = QPushButton("🔄 Yeniden" if (uretilen_yol and os.path.exists(uretilen_yol)) else "🎙️ Üret")
        btn_uret.setFixedHeight(26)
        btn_uret.setToolTip("Yalnızca bu cümleyi tek başına üretir / yeniler.")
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
        self._ozel_islemi_durdur()
        self.metin_listesi.clear()
        self.secili_metin_indisleri.clear()
        self.cmb_hazir_metin.blockSignals(True)
        self.cmb_hazir_metin.clear()
        self.cmb_hazir_metin.blockSignals(False)
        self.txt_uzun_paragraf.clear()
        self.tablo_metin_cumleler.setRowCount(0)
        self.edt_metin_id.setText("")
        self.progress_metin.setValue(0)
        self.progress_metin.setFormat("Kaynak kaldırıldı (Metin boş)")
        self._metin_filtresini_uygula()
        self.oturum_durumunu_kaydet()

    def _metin_demo_yukle(self) -> None:
        self._ozel_islemi_durdur()
        self.metin_listesi = [
            {**m, "satirlar": [dict(s) for s in m.get("satirlar", [])]}
            for m in GOMULU_DEMO_METINLER
        ]
        self.secili_metin_indisleri.clear()
        idx_f = self.cmb_metin_filtre.findData("TUMU")
        if idx_f >= 0:
            self.cmb_metin_filtre.setCurrentIndex(idx_f)
        self._diyalog_ve_metin_secicilerini_yenile()
        self.oturum_durumunu_kaydet()

    def _disaridan_metin_dosyasi_ac(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            "Okuma Metni Dosyası Seç (.json / .txt)",
            str(Path.home() / "Desktop"),
            "Metin ve JSON Dosyaları (*.json *.txt)",
        )
        if not dosya:
            return
        try:
            yol = Path(dosya)
            if yol.suffix.lower() == ".json":
                with open(yol, "r", encoding="utf-8-sig") as f:
                    veri = json.load(f)
                if isinstance(veri, list) and veri and isinstance(veri[0], dict) and "satirlar" in veri[0]:
                    self.metin_listesi = veri
                    self.secili_metin_indisleri.clear()
                    idx_f = self.cmb_metin_filtre.findData("TUMU")
                    if idx_f >= 0:
                        self.cmb_metin_filtre.setCurrentIndex(idx_f)
                    self._diyalog_ve_metin_secicilerini_yenile()
                    self.oturum_durumunu_kaydet()
                    QMessageBox.information(
                        self,
                        "Metinler Yüklendi",
                        f"Toplam {len(veri)} okuma metni başarıyla yüklendi.\n\n"
                        "• Tek bir metni üretmek için '🎬 Seçiliyi Üret' butonuna,\n"
                        "• İstediğiniz metinleri seçip ayrı klasörlerde üretmek için '📚 Çoklu Seç & Üret...' butonuna basabilirsiniz.",
                    )
                    return
            with open(yol, "r", encoding="utf-8-sig") as f:
                icerik = f.read().strip()
            if icerik:
                yeni_id = guvenli_kimlik_temizle(yol.stem, varsayilan="metin_ozel")
                cumleler = uzun_metni_cumlelere_bol(icerik)
                yeni_kayit = {
                    "id": yeni_id,
                    "baslik_tr": f"Özel Metin: {yol.stem}",
                    "satirlar": [{"sira": i + 1, "arapca": c} for i, c in enumerate(cumleler)],
                }
                self.metin_listesi.append(yeni_kayit)
                self._diyalog_ve_metin_secicilerini_yenile()
                self.cmb_hazir_metin.setCurrentIndex(len(self.metin_listesi) - 1)
                self.oturum_durumunu_kaydet()
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Metin dosyası okunamadı:\n{e}")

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
            ar = "اَلْعِلْمُ نُورٌ يُضِيءُ طَرِيقَ الْإِنْسَانِ."
            ak = arapca_akustik_metin_hazirla(ar, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)

            no_it = QTableWidgetItem(f"{r_idx + 1}")
            no_it.setData(Qt.UserRole, f"satir_{r_idx + 1:02d}.mp3")
            self.tablo_metin_cumleler.setItem(r_idx, 0, no_it)

            orij_item = QTableWidgetItem(_rtl_gorunum_metni(ar))
            orij_item.setFont(arapca_font)
            orij_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

            ak_item = QTableWidgetItem(_rtl_gorunum_metni(ak))
            ak_item.setFont(arapca_font)
            ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ak_item.setForeground(QColor("#10b981"))
            self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

            self.tablo_metin_cumleler.setItem(r_idx, 3, QTableWidgetItem("⏳ Hazır"))
            self.tablo_metin_cumleler.setCellWidget(r_idx, 4, self._metin_islem_hucresi_olustur(r_idx, ""))

            aktif_idx = self.cmb_hazir_metin.currentData()
            if aktif_idx is not None and 0 <= aktif_idx < len(self.metin_listesi):
                self.metin_listesi[aktif_idx].setdefault("satirlar", []).append({"sira": r_idx + 1, "arapca": ar})
            self._metin_filtresini_uygula()
        finally:
            self._metin_tablo_yukleniyor = False

    def _metin_secili_cumle_sil(self) -> None:
        if self.ozel_worker is not None and self.ozel_worker.isRunning():
            QMessageBox.warning(self, "İşlem Sürüyor", "Seslendirme devam ederken satır silinemez.")
            return
        secili = self.tablo_metin_cumleler.currentRow()
        if secili < 0:
            QMessageBox.information(self, "Satır Seçilmedi", "Lütfen silmek istediğiniz cümle satırına tablodan tıklayın.")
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
                        if "Dinle" in btn.text():
                            uretilen_yol = btn.toolTip().replace("Üretilen Cümleyi Dinle: ", "").strip()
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

                orij_item = QTableWidgetItem(_rtl_gorunum_metni(c))
                orij_item.setFont(arapca_font)
                orij_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

                durum_str = "✅ Hazır (Mevcut)" if mevcut_yol_str else "⏳ Hazır"
                self.tablo_metin_cumleler.setItem(r_idx, 3, QTableWidgetItem(durum_str))
                self.tablo_metin_cumleler.setCellWidget(r_idx, 4, self._metin_islem_hucresi_olustur(r_idx, mevcut_yol_str))

            self.lbl_metin_sayac.setText(
                f"📋 Adım 3 — Okuma Metni Cümle Kuyruğu ({len(satir_nesneleri)} cümle • Aktif: {m_id})"
            )
            if self.ozel_worker is None or not self.ozel_worker.isRunning():
                self.progress_metin.setFormat("Hazır (%p%)")
        finally:
            self._metin_tablo_yukleniyor = False

    def _uzun_metni_parcalara_ayir_ve_tabloya_yaz(self) -> None:
        self._metin_tablo_yukleniyor = True
        try:
            paragraf = _rtl_temiz_metin(self.txt_uzun_paragraf.toPlainText())
            cumleler = uzun_metni_cumlelere_bol(paragraf)
            self.tablo_metin_cumleler.setRowCount(len(cumleler))
            arapca_font = profesyonel_arapca_font_olustur(16)
            duygu = self.cmb_metin_duygu.currentData() or "oykuleyici_dingin"
            hikmetli = bool(DUYGU_TONU_PROFILLERI.get(duygu, {}).get("hikmetli_durak_zorla", False))

            for r_idx, c in enumerate(cumleler):
                akustik = arapca_akustik_metin_hazirla(c, kelime_turu="genel", hikmetli_durak_ekle=hikmetli)
                no_it = QTableWidgetItem(f"{r_idx + 1}")
                no_it.setData(Qt.UserRole, f"satir_{r_idx + 1:02d}.mp3")
                self.tablo_metin_cumleler.setItem(r_idx, 0, no_it)

                orij_item = QTableWidgetItem(_rtl_gorunum_metni(c))
                orij_item.setFont(arapca_font)
                orij_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.tablo_metin_cumleler.setItem(r_idx, 1, orij_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_metin_cumleler.setItem(r_idx, 2, ak_item)

                self.tablo_metin_cumleler.setItem(r_idx, 3, QTableWidgetItem("⏳ Hazır"))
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
            QMessageBox.warning(self, "Metin Boş", "Lütfen seslendirilecek bir Arapça metin girin.")
            return
        if not self._ozel_isci_hazirla_ve_bekle():
            return

        anlatici_id = self.cmb_metin_anlatici.currentData() or "ref_erkek_1"
        secilen_motor = self.cmb_metin_motor.currentData() or "SPARK_ARABIC"
        kontrol_satirlari = sadece_satirlar if sadece_satirlar is not None else list(range(self.tablo_metin_cumleler.rowCount()))

        if secilen_motor == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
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
            dosya_adi = ozel_dosya if ozel_dosya else f"satir_{r_idx + 1:02d}.mp3"
            satirlar.append({
                "arapca": arapca,
                "akustik": (akustik or arapca_akustik_metin_hazirla(arapca)) if arapca else "",
                "ref_id": anlatici_id,
                "dosya_adi": dosya_adi,
            })

        if not any(s.get("arapca") for s in satirlar):
            QMessageBox.warning(self, "Metin Boş", "Seslendirilecek dolu bir cümle satırı bulunamadı.")
            return

        m_id = guvenli_kimlik_temizle(self.edt_metin_id.text().strip(), varsayilan="metin_001")
        ust_kok = Path(self.edt_metin_ust_cikti.text().strip() or str(self.config_manager.get_default_output_dir() / "metinler"))
        cikti_klasor = guvenli_hedef_yol_cozumle(ust_kok, m_id)
        preset = self.config_manager.get_preset("uzun_metin")

        self.btn_metin_uret.setEnabled(False)
        self.btn_metin_coklu_uret.setEnabled(False)
        self.btn_metin_duraklat.setEnabled(True)
        self.btn_metin_durdur.setEnabled(True)
        self.progress_metin.setValue(2)
        self.progress_metin.setFormat("Başlatılıyor... (%p%)")
        
        self._son_metin_tek_satir_mi = bool(sadece_satirlar is not None and len(sadece_satirlar) <= 1)
        
        worker = DiyalogVeMetinOzelWorker(
            ana_pencere=self.ana_pencere,
            satirlar=satirlar,
            mod_kodu="uzun_metin",
            secilen_motor_tipi=secilen_motor,
            cikti_klasoru=cikti_klasor,
            birlesik_dosya_adi="tamami.mp3",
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
            QMessageBox.warning(self, "Metin Yok", "Lütfen önce '📂 Dosya Aç' veya '✨ Demo' ile okuma metni yükleyin.")
            return

        dlg = CokluKayitSecimDialog(
            self.metin_listesi,
            baslik="Çoklu Okuma Metni Seçimi — Ayrı Klasörlerde Toplu Seslendirme",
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
        if secilen_motor == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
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
        self.btn_metin_duraklat.setEnabled(True)
        self.btn_metin_durdur.setEnabled(True)
        self.progress_metin.setValue(2)
        self.progress_metin.setFormat("Çoklu üretim başlatılıyor... (%p%)")
        
        self._son_metin_tek_satir_mi = False
        
        worker = CokluGrupSentezWorker(
            ana_pencere=self.ana_pencere,
            secilen_gruplar=secilenler,
            mod_kodu="uzun_metin",
            secilen_motor_tipi=secilen_motor,
            ust_cikti_klasoru=ust_klasor,
            birlesik_dosya_adi="tamami.mp3",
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
        self.tablo_metin_cumleler.setItem(idx, 3, QTableWidgetItem(durum))
        if "🎙️" in durum:
            for r in range(self.tablo_metin_cumleler.rowCount()):
                if r != idx:
                    eski_d = self.tablo_metin_cumleler.item(r, 3).text() if self.tablo_metin_cumleler.item(r, 3) else ""
                    eski_tip = "tamam" if ("✅" in eski_d or "⏭️" in eski_d) else ("hata" if "❌" in eski_d else "normal")
                    _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, eski_tip, self.koyu_tema, metin_sutunlari=(0, 1, 3))
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "aktif", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        elif "✅" in durum or "⏭️" in durum:
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, idx, "tamam", self.koyu_tema, metin_sutunlari=(0, 1, 3))
        elif "❌" in durum:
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
        self.btn_metin_duraklat.setText("⏸️ Duraklat")
        self.btn_metin_durdur.setEnabled(False)
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

        if basarili:
            self.progress_metin.setValue(100)
            self.progress_metin.setFormat("✅ Tamamlandı (%100)")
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
            self.progress_metin.setFormat("⏹️ Durduruldu / Yeni işleme hazır")
            if "durduruldu" not in mesaj.lower():
                QMessageBox.warning(self, "Diyalog / Metin Uyarısı", mesaj)
