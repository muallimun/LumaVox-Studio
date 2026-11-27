#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Tab 4: High-Volume Batch Synthesis Studio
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

class TopluSeslendirmeSekmesi(QWidget):
    def __init__(self, ana_pencere):
        super().__init__(ana_pencere)
        self.ana_pencere = ana_pencere
        self.config_manager = ana_pencere.config_manager
        self.batch_worker: Optional[StudyoBatchWorker] = None
        self._bekleyen_eski_isciler: List[QThread] = []
        self.yuklu_kayitlar: List[Dict[str, Any]] = []
        self.secili_satir_indisleri: Set[int] = set()
        self.aktif_okunan_satir: int = -1
        self.aktif_kaynak_dosya: str = "demo_listesi"
        self.uzman_mod: bool = False
        self.koyu_tema: bool = (self.config_manager.user_settings.get("tema_modu", "koyu") != "aydinlik")
        self._tablo_yukleniyor: bool = False

        self.setAcceptDrops(True)
        self._arayuzu_olustur()
        self.uzman_mod_guncelle(False)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                yerel = url.toLocalFile().lower()
                if yerel.endswith((".xlsx", ".json", ".csv", ".txt")):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                yerel = url.toLocalFile()
                if yerel and yerel.lower().endswith((".xlsx", ".json", ".csv", ".txt")):
                    self.dosya_yukle(yerel)
                    event.acceptProposedAction()
                    return
        event.ignore()

    def _arayuzu_olustur(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)

        ust_kartlar_h = QHBoxLayout()
        ust_kartlar_h.setSpacing(10)

        adim1_grup = QGroupBox("Adım 1 — Veri Dosyası Yükleyin veya Hazır Şablon İndirin")
        adim1_v = QVBoxLayout(adim1_grup)
        adim1_v.setContentsMargins(10, 8, 10, 8)
        adim1_v.setSpacing(6)

        a1_satir1 = QHBoxLayout()
        a1_satir1.setSpacing(6)
        a1_satir1.addWidget(QLabel("İçerik Türü:"))
        self.cmb_toplu_mod = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_mod, 145)
        for kod in ["tek_kelime", "cumle", "atasozu", "diyalog", "uzun_metin"]:
            p = self.config_manager.get_preset(kod)
            self.cmb_toplu_mod.addItem(p["baslik"], kod)
        self.cmb_toplu_mod.setCurrentIndex(1)
        self.cmb_toplu_mod.setToolTip("Toplu seslendirilecek içeriğin türünü (Kelime, Cümle, Atasözü, Diyalog veya Uzun Metin) seçin.")
        self.cmb_toplu_mod.currentIndexChanged.connect(self._toplu_mod_degisti)
        a1_satir1.addWidget(self.cmb_toplu_mod, stretch=1)

        btn_demo_yukle = QPushButton("✨ Örnek Demo Yükle")
        btn_demo_yukle.setFixedHeight(28)
        btn_demo_yukle.setToolTip("Seçili içerik türüne ait hazır örnek kayıtları tabloya yükler.")
        btn_demo_yukle.clicked.connect(self._gomulu_demo_setini_yukle)
        a1_satir1.addWidget(btn_demo_yukle)
        adim1_v.addLayout(a1_satir1)

        a1_satir2 = QHBoxLayout()
        a1_satir2.setSpacing(6)
        btn_dosya_ac = QPushButton("📂 Bilgisayardan Dosya Yükle")
        btn_dosya_ac.setFixedHeight(28)
        btn_dosya_ac.setToolTip(
            "Bilgisayarınızdan Excel (.xlsx), JSON, CSV veya TXT formatında veri dosyası yükler (Sürükle-bırak da desteklenir).\n"
            "Dosyanızda 'ses_dosyasi', 'ses_erkek' veya 'ses_kadin' sütunu varsa çıktılar o isimle kaydedilir."
        )
        btn_dosya_ac.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        btn_dosya_ac.clicked.connect(self._dosyadan_ice_aktar_diyalogu)
        a1_satir2.addWidget(btn_dosya_ac, stretch=1)

        a1_satir2.addWidget(QLabel("Şablon:"))
        self.cmb_sablon_format = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_sablon_format, 105)
        self.cmb_sablon_format.addItem("📊 Excel (.xlsx)", ".xlsx")
        self.cmb_sablon_format.addItem("🧩 JSON (.json)", ".json")
        self.cmb_sablon_format.addItem("📄 CSV (.csv)", ".csv")
        self.cmb_sablon_format.addItem("📝 Metin (.txt)", ".txt")
        self.cmb_sablon_format.setToolTip("İndirmek istediğiniz örnek şablonun dosya formatını seçin.")
        a1_satir2.addWidget(self.cmb_sablon_format)

        btn_sablon_indir = QPushButton("📥 Şablon İndir")
        btn_sablon_indir.setFixedHeight(28)
        btn_sablon_indir.setToolTip("Seçili içerik türü için örnek verilerle dolu hazır şablon dosyasını bilgisayarınıza kaydeder.")
        btn_sablon_indir.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 4px 10px;")
        btn_sablon_indir.clicked.connect(self._ornek_sablon_indir)
        a1_satir2.addWidget(btn_sablon_indir)
        adim1_v.addLayout(a1_satir2)

        ust_kartlar_h.addWidget(adim1_grup, stretch=1)

        adim2_grup = QGroupBox("Adım 2 — Seslendirme Motoru ve Varsayılan Karakter Seçimi")
        adim2_v = QVBoxLayout(adim2_grup)
        adim2_v.setContentsMargins(10, 8, 10, 8)
        adim2_v.setSpacing(6)

        a2_satir1 = QHBoxLayout()
        a2_satir1.setSpacing(8)
        a2_satir1.addWidget(QLabel("Motor:"))
        self.cmb_toplu_motor = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_motor, 175)
        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        _motor_secici_doldur(self.cmb_toplu_motor, aktif_m)
        self.cmb_toplu_motor.currentIndexChanged.connect(self._toplu_motor_secimi_degisti)
        a2_satir1.addWidget(self.cmb_toplu_motor, stretch=1)

        self.chk_toplu_cift = QCheckBox("👨+👩 Erkek + Kadın Çift Üretim")
        self.chk_toplu_cift.setChecked(True)
        self.chk_toplu_cift.setToolTip(
            "İşaretli olduğunda her satırı hem Erkek hem Kadın sesiyle ('erkek/' ve 'kadin/' klasörlerine) ayrı ayrı üretir."
        )
        self.chk_toplu_cift.setStyleSheet("font-weight: bold; color: #0284c7;")
        self.chk_toplu_cift.toggled.connect(self._toplu_cift_secimi_degisti)
        a2_satir1.addWidget(self.chk_toplu_cift)
        adim2_v.addLayout(a2_satir1)

        a2_satir2 = QHBoxLayout()
        a2_satir2.setSpacing(6)
        self.lbl_toplu_erkek = QLabel("👨 Erkek:")
        self.cmb_toplu_erkek_ref = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_erkek_ref, 130)
        self.cmb_toplu_erkek_ref.setToolTip("Varsayılan Erkek ses karakterini seçin.")
        a2_satir2.addWidget(self.lbl_toplu_erkek)
        a2_satir2.addWidget(self.cmb_toplu_erkek_ref, stretch=1)

        self.lbl_toplu_kadin = QLabel("👩 Kadın:")
        self.cmb_toplu_kadin_ref = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_kadin_ref, 130)
        self.cmb_toplu_kadin_ref.setToolTip("Varsayılan Kadın ses karakterini seçin.")
        a2_satir2.addWidget(self.lbl_toplu_kadin)
        a2_satir2.addWidget(self.cmb_toplu_kadin_ref, stretch=1)
        adim2_v.addLayout(a2_satir2)

        ust_kartlar_h.addWidget(adim2_grup, stretch=1)
        layout.addLayout(ust_kartlar_h)

        self.uzman_ayar_kutusu = QGroupBox("Uzman Mod — Duygu Tonu, Çıktı Klasörü ve Checkpoint Ayarları")
        uz_grid = QHBoxLayout(self.uzman_ayar_kutusu)
        uz_grid.setContentsMargins(10, 6, 10, 6)
        uz_grid.setSpacing(8)

        uz_grid.addWidget(QLabel("Tonlama:"))
        self.cmb_toplu_duygu = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_duygu, 140)
        for d_kod, d_bilgi in DUYGU_TONU_PROFILLERI.items():
            self.cmb_toplu_duygu.addItem(d_bilgi["ad"], d_kod)
        self.cmb_toplu_duygu.setToolTip("Toplu üretimde kullanılacak akustik okuma ve duygu tonunu seçin.")
        uz_grid.addWidget(self.cmb_toplu_duygu, stretch=1)

        self.chk_mevcut_atla = QCheckBox("⏭️ Mevcutları Atla (Checkpoint)")
        self.chk_mevcut_atla.setChecked(True)
        self.chk_mevcut_atla.setToolTip(
            "Daha önce aynı metin, ses karakteri ve ayarlarla üretilmiş sağlam dosyaları atlayarak kaldığı yerden devam eder."
        )
        uz_grid.addWidget(self.chk_mevcut_atla)

        uz_grid.addWidget(QLabel("Çıktı Klasörü:"))
        self.edt_toplu_cikti = QLineEdit(str(self.config_manager.get_default_output_dir()))
        self.edt_toplu_cikti.setMinimumWidth(130)
        self.edt_toplu_cikti.setToolTip("Üretilen ses dosyalarının kaydedileceği ana çıktı klasörü.")
        uz_grid.addWidget(self.edt_toplu_cikti, stretch=1)

        btn_klasor_sec = QPushButton("📁 Değiştir...")
        btn_klasor_sec.setFixedHeight(26)
        btn_klasor_sec.setToolTip("Çıktıların kaydedileceği klasörü değiştirir.")
        btn_klasor_sec.clicked.connect(self._cikti_klasoru_sec)
        uz_grid.addWidget(btn_klasor_sec)

        self.btn_vakif_yenile = QPushButton("🔄 Vakıfları Güncelle")
        self.btn_vakif_yenile.setFixedHeight(26)
        self.btn_vakif_yenile.setToolTip("Tablodaki tüm Arapça metinlerin vakıflı/sükûnlu okunuşlarını yeniden hesaplar.")
        self.btn_vakif_yenile.clicked.connect(self._tablodaki_vakiflari_yenile)
        uz_grid.addWidget(self.btn_vakif_yenile)

        self.btn_checkpoint_sifirla = QPushButton("🗑️ Geçmişi Sıfırla")
        self.btn_checkpoint_sifirla.setFixedHeight(26)
        self.btn_checkpoint_sifirla.setToolTip("Bu listeye ait Checkpoint geçmişini siler; tüm satırların baştan üretilmesini sağlar.")
        self.btn_checkpoint_sifirla.clicked.connect(self._checkpoint_gecmisini_temizle)
        uz_grid.addWidget(self.btn_checkpoint_sifirla)

        layout.addWidget(self.uzman_ayar_kutusu)

        tablo_ust_bar = QHBoxLayout()
        tablo_ust_bar.setContentsMargins(2, 0, 2, 0)
        tablo_ust_bar.setSpacing(6)

        self.lbl_kuyruk_sayac = QLabel("📋 Adım 3 — Seslendirme Kuyruğu (0 kayıt)")
        self.lbl_kuyruk_sayac.setStyleSheet("font-weight: bold; color: #0284c7;")
        tablo_ust_bar.addWidget(self.lbl_kuyruk_sayac)
        tablo_ust_bar.addStretch()

        tablo_ust_bar.addWidget(QLabel("🔍 Görünüm:"))
        self.cmb_kuyruk_filtre = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_kuyruk_filtre, 145)
        self.cmb_kuyruk_filtre.addItem("📋 Tüm Kayıtları Göster", "TUMU")
        self.cmb_kuyruk_filtre.addItem("🎯 Sadece Seçilenleri Göster", "SECILENLER")
        self.cmb_kuyruk_filtre.addItem("❌ Sadece Hatalıları Göster", "HATALILAR")
        self.cmb_kuyruk_filtre.addItem("✅ Tamamlananları Göster", "TAMAMLANANLAR")
        self.cmb_kuyruk_filtre.addItem("⏳ Bekleyenleri Göster", "BEKLEYENLER")
        self.cmb_kuyruk_filtre.setToolTip("Kuyruk tablosundaki satırları durumlarına göre filtreler.")
        self.cmb_kuyruk_filtre.currentIndexChanged.connect(self._kuyruk_filtresini_uygula)
        tablo_ust_bar.addWidget(self.cmb_kuyruk_filtre)

        btn_oto_harekele = QPushButton("✨ Harekesizleri Harekele")
        btn_oto_harekele.setFixedHeight(26)
        btn_oto_harekele.setStyleSheet("background-color: #059669; color: white; border: none; padding: 2px 10px;")
        btn_oto_harekele.setToolTip("Tablodaki harekesiz veya eksik harekeli Arapça satırları otomatik harekeler (Spark-TTS için önerilir).")
        btn_oto_harekele.clicked.connect(lambda: self._tablodaki_harekesizleri_otomatik_harekele(sessiz=False))
        tablo_ust_bar.addWidget(btn_oto_harekele)

        self.btn_hatalilari_tekrarla = QPushButton("🔄 Hatalıları Üret")
        self.btn_hatalilari_tekrarla.setFixedHeight(26)
        self.btn_hatalilari_tekrarla.setToolTip("Tabloda ❌ Hata veren satırları tek tıkla yeniden sentezler.")
        self.btn_hatalilari_tekrarla.clicked.connect(self._hatali_satirlari_yeniden_uret)
        tablo_ust_bar.addWidget(self.btn_hatalilari_tekrarla)
        
        self.btn_sesleri_denetle = QPushButton("🩺 Sesleri Denetle")
        self.btn_sesleri_denetle.setFixedHeight(26)
        self.btn_sesleri_denetle.setToolTip(
            "Üretilmiş mevcut ses dosyalarını 4 boyutlu akustik analizörle tarar;\n"
            "cızırtılı veya bozuk olanları ❌ Hata olarak işaretleyip Checkpoint kaydını siler."
        )
        self.btn_sesleri_denetle.clicked.connect(self._mevcut_sesleri_akustik_denetle)
        tablo_ust_bar.addWidget(self.btn_sesleri_denetle)

        self.btn_kuyrugu_kaydet = QPushButton("💾 Kuyruğu Kaydet")
        self.btn_kuyrugu_kaydet.setFixedHeight(26)
        self.btn_kuyrugu_kaydet.setToolTip("Tablodaki güncel ve harekelenmiş listeyi Excel (.xlsx) veya JSON olarak dışa aktarır.")
        self.btn_kuyrugu_kaydet.clicked.connect(self._guncel_kuyrugu_disa_aktar_diyalogu)
        tablo_ust_bar.addWidget(self.btn_kuyrugu_kaydet)

        btn_satir_ekle = QPushButton("➕ Satır Ekle")
        btn_satir_ekle.setFixedHeight(26)
        btn_satir_ekle.setToolTip("Kuyruk tablosunun sonuna yeni bir düzenlenebilir satır ekler.")
        btn_satir_ekle.clicked.connect(self._tabloya_bos_satir_ekle)
        tablo_ust_bar.addWidget(btn_satir_ekle)

        btn_satir_sil = QPushButton("➖ Satır Sil")
        btn_satir_sil.setFixedHeight(26)
        btn_satir_sil.setToolTip("Tabloda tıklayarak seçtiğiniz satırı seslendirme kuyruğundan siler.")
        btn_satir_sil.clicked.connect(self._tablodan_secili_satiri_sil)
        tablo_ust_bar.addWidget(btn_satir_sil)

        btn_tablo_temizle = QPushButton("✖️ Kaynağı Kaldır")
        btn_tablo_temizle.setFixedHeight(26)
        btn_tablo_temizle.setToolTip("Mevcut listeyi temizler ve kuyruğu sıfırlar.")
        btn_tablo_temizle.setStyleSheet("background-color: #475569; color: white;")
        btn_tablo_temizle.clicked.connect(self._tabloyu_temizle)
        tablo_ust_bar.addWidget(btn_tablo_temizle)
        layout.addLayout(tablo_ust_bar)

        self.tablo_kuyruk = QTableWidget(0, 8)
        self.tablo_kuyruk.verticalHeader().setDefaultSectionSize(42)
        baslik_bilgileri = [
            ("ID / Dosya Adı", "Kaydın benzersiz ID'si veya kaynak dosyadaki özel ses_dosyasi adı."),
            ("Arapça Metin (Düzenlenebilir)", "Seslendirilecek Arapça metin (Düzenlendiğinde vakıflı okunuş otomatik güncellenir)."),
            ("Canlı Vakıflı Okunuş", "Motorun okuyacağı vakıflı/sükûnlu metin (Uzman Modda görünür)."),
            ("Türkçe Anlamı / Not", "Bilgi amaçlı Türkçe çeviri veya ders notu."),
            ("Ses Seçimi (Karakter)", "Bu satırın hangi ses karakteriyle okunacağı."),
            ("Durum", "Satırın sentezlenme durumu (Seçili, Hazır, Üretiliyor, Tamamlandı, Hata)."),
            ("Üretilen Sesi Dinle", "Üretilen Erkek ve Kadın seslerini anında dinleme butonları."),
            ("İşlem", "Yalnızca bu satırı tek başına üretme veya yeniden üretme butonu."),
        ]
        self.tablo_kuyruk.setHorizontalHeaderLabels([b[0] for b in baslik_bilgileri])
        for c_i, (_, ipucu) in enumerate(baslik_bilgileri):
            if self.tablo_kuyruk.horizontalHeaderItem(c_i):
                self.tablo_kuyruk.horizontalHeaderItem(c_i).setToolTip(ipucu)

        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.tablo_kuyruk.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.tablo_kuyruk.cellChanged.connect(self._kuyruk_hucre_duzenlendi)
        layout.addWidget(self.tablo_kuyruk, stretch=1)

        alt_btn_bar = QHBoxLayout()
        alt_btn_bar.setSpacing(6)

        self.btn_toplu_baslat = QPushButton("🚀 Tümünü Seslendir")
        self.btn_toplu_baslat.setFixedHeight(36)
        self.btn_toplu_baslat.setToolTip("Tablodaki tüm kayıtları sırayla seslendirmeye başlar.")
        self.btn_toplu_baslat.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 4px 14px; font-weight: bold;"
        )
        self.btn_toplu_baslat.clicked.connect(lambda: self.toplu_islemi_baslat(sadece_secili_indisler=None))

        self.btn_toplu_secmeli = QPushButton("☑️ Seçmeli Satır Seç && Üret...")
        self.btn_toplu_secmeli.setFixedHeight(36)
        self.btn_toplu_secmeli.setToolTip(
            "Arama yaparak, tek tek işaretleyerek veya satır aralığı (örn. 1-50) belirterek sadece seçtiğiniz satırları seslendirir."
        )
        self.btn_toplu_secmeli.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        self.btn_toplu_secmeli.clicked.connect(self._secmeli_satirlari_sec_ve_uret_diyalogu)

        self.btn_toplu_duraklat = QPushButton("⏸️ Duraklat")
        self.btn_toplu_duraklat.setFixedHeight(36)
        self.btn_toplu_duraklat.setEnabled(False)
        self.btn_toplu_duraklat.setToolTip("Toplu üretimi geçici olarak duraklatır veya devam ettirir.")
        self.btn_toplu_duraklat.clicked.connect(self._duraklat_veya_devam_et)

        self.btn_toplu_durdur = QPushButton("⏹️ DURDUR")
        self.btn_toplu_durdur.setFixedHeight(36)
        self.btn_toplu_durdur.setEnabled(False)
        self.btn_toplu_durdur.setToolTip("Devam eden toplu seslendirme işlemini güvenli şekilde durdurur.")
        self.btn_toplu_durdur.setStyleSheet(
            "background-color: #dc2626; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        self.btn_toplu_durdur.clicked.connect(self._toplu_islemi_durdur)

        self.chk_toplu_grup_birlestir = QCheckBox("🔗 Grup Cümlelerini Birleştir")
        self.chk_toplu_grup_birlestir.setChecked(
            bool(self.config_manager.user_settings.get("toplu_grup_birlestir", False))
        )
        self.chk_toplu_grup_birlestir.setToolTip(
            "İşaretli olduğunda Diyalog veya Uzun Metin gruplarında her grubun cümlelerini kendi klasöründe tek dosya (diyalog_tamami.mp3 / tamami.mp3) olarak da birleştirir.\n"
            "Yalnızca tekil satır sesleri istiyorsanız işareti kaldırın."
        )
        self.chk_toplu_grup_birlestir.toggled.connect(self._toplu_grup_birlestir_degisti)

        self.progress_toplu = QProgressBar()
        self.progress_toplu.setFixedHeight(26)
        self.progress_toplu.setMinimumWidth(160)
        self.progress_toplu.setRange(0, 100)
        self.progress_toplu.setValue(0)
        self.progress_toplu.setFormat("Hazır (%p%)")

        self.cmb_toplu_guc = _guc_secici_kombo_olustur()
        self.cmb_toplu_guc.setFixedHeight(34)

        self.btn_toplu_klasor_ac = QPushButton("📂 Çıktı Klasörünü Aç")
        self.btn_toplu_klasor_ac.setFixedHeight(36)
        self.btn_toplu_klasor_ac.setToolTip("Üretilen ses dosyalarının kaydedildiği klasörü Windows Gezgini'nde açar.")
        self.btn_toplu_klasor_ac.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        self.btn_toplu_klasor_ac.clicked.connect(self._toplu_cikti_klasorunu_ac)

        alt_btn_bar.addWidget(self.btn_toplu_baslat)
        alt_btn_bar.addWidget(self.btn_toplu_secmeli)
        alt_btn_bar.addWidget(self.btn_toplu_duraklat)
        alt_btn_bar.addWidget(self.btn_toplu_durdur)
        alt_btn_bar.addWidget(self.chk_toplu_grup_birlestir)
        alt_btn_bar.addWidget(self.progress_toplu, stretch=1)
        alt_btn_bar.addWidget(self.cmb_toplu_guc)
        alt_btn_bar.addWidget(self.btn_toplu_klasor_ac)
        layout.addLayout(alt_btn_bar)

        self._referans_listelerini_doldur()
        self._oturum_veya_demo_yukle()

    def _toplu_motor_secimi_degisti(self) -> None:
        kod = self.cmb_toplu_motor.currentData() or "SPARK_ARABIC"
        self.config_manager.user_settings["aktif_motor_tercihi"] = kod
        self.config_manager.save_user_settings()
        ana = getattr(self, "ana_pencere", None)
        if ana is not None and hasattr(ana, "_motor_secimini_tum_sekmelere_senkronize_et"):
            ana._motor_secimini_tum_sekmelere_senkronize_et(kod)

    def _tablodaki_harekesizleri_otomatik_harekele(
        self, hedef_indisler: Optional[List[int]] = None, sessiz: bool = False
    ) -> int:
        if not self.yuklu_kayitlar:
            return 0
        self._tablo_yukleniyor = True
        degisen_sayisi = 0
        try:
            mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
            preset = self.config_manager.get_preset(mod_kodu)
            hikmetli = bool(preset.get("hikmetli_durak_ekle", False))

            indis_listesi = hedef_indisler if hedef_indisler is not None else list(range(self.tablo_kuyruk.rowCount()))
            for r in indis_listesi:
                if r < 0 or r >= self.tablo_kuyruk.rowCount():
                    continue
                ar_item = self.tablo_kuyruk.item(r, 1)
                if not ar_item:
                    continue
                mevcut_ar = _rtl_temiz_metin(ar_item.text())
                analiz = arapca_hareke_analizi_yap(mevcut_ar)
                if not analiz["spark_uygun"]:
                    yeni_ar, _ = ArapcaHarekelemeMotoru.metni_otomatik_harekele(mevcut_ar, cevrimici_dene=False)
                    if yeni_ar and yeni_ar != mevcut_ar:
                        ar_item.setText(_rtl_gorunum_metni(yeni_ar))
                        kelime_turu = self.yuklu_kayitlar[r].get("kelime_turu", "genel") if r < len(self.yuklu_kayitlar) else "genel"
                        yeni_ak = arapca_akustik_metin_hazirla(yeni_ar, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)
                        if self.tablo_kuyruk.item(r, 2):
                            self.tablo_kuyruk.item(r, 2).setText(_rtl_gorunum_metni(yeni_ak))
                        if r < len(self.yuklu_kayitlar):
                            self.yuklu_kayitlar[r]["arapca"] = yeni_ar
                            self.yuklu_kayitlar[r]["akustik_metin"] = yeni_ak
                            self.yuklu_kayitlar[r]["kaynak_metin_ozeti"] = hashlib.sha1(yeni_ar.encode("utf-8")).hexdigest()[:10]
                        degisen_sayisi += 1
        finally:
            self._tablo_yukleniyor = False

        if not sessiz:
            if degisen_sayisi > 0:
                QMessageBox.information(
                    self,
                    "Otomatik Harekeleme Tamamlandı",
                    f"Toplam {degisen_sayisi} harekesiz/eksik harekeli satır otomatik harekelendi ve vakıflı okunuşları güncellendi.",
                )
            else:
                QMessageBox.information(self, "Bilgi", "Listedeki tüm satırlar zaten tam harekeli durumda.")
        return degisen_sayisi

    def tema_guncelle(self, tema_kodu: str) -> None:
        self.koyu_tema = (tema_kodu != "aydinlik")
        onceki_durum = self._tablo_yukleniyor
        self._tablo_yukleniyor = True
        try:
            for r in range(self.tablo_kuyruk.rowCount()):
                durum_txt = self.tablo_kuyruk.item(r, 5).text() if self.tablo_kuyruk.item(r, 5) else ""
                if r == self.aktif_okunan_satir:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "aktif", self.koyu_tema)
                elif "✅" in durum_txt:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "tamam", self.koyu_tema)
                elif "❌" in durum_txt:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "hata", self.koyu_tema)
                elif r in self.secili_satir_indisleri:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "secili", self.koyu_tema)
                else:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "normal", self.koyu_tema)
        finally:
            self._tablo_yukleniyor = onceki_durum

    def _kuyruk_hucre_duzenlendi(self, row: int, col: int) -> None:
        if self._tablo_yukleniyor or col != 1:
            return
        ar_item = self.tablo_kuyruk.item(row, 1)
        if not ar_item:
            return
        yeni_arapca = _rtl_temiz_metin(ar_item.text())
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        hikmetli = bool(preset.get("hikmetli_durak_ekle", False))
        kelime_turu = self.yuklu_kayitlar[row].get("kelime_turu", "genel") if row < len(self.yuklu_kayitlar) else "genel"
        yeni_akustik = arapca_akustik_metin_hazirla(yeni_arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)

        self._tablo_yukleniyor = True
        try:
            ar_item.setText(_rtl_gorunum_metni(yeni_arapca))
            if self.tablo_kuyruk.item(row, 2):
                self.tablo_kuyruk.item(row, 2).setText(_rtl_gorunum_metni(yeni_akustik))
            if row < len(self.yuklu_kayitlar):
                self.yuklu_kayitlar[row]["arapca"] = yeni_arapca
                self.yuklu_kayitlar[row]["akustik_metin"] = yeni_akustik
                self.yuklu_kayitlar[row]["kaynak_metin_ozeti"] = hashlib.sha1(yeni_arapca.encode("utf-8")).hexdigest()[:10]
        finally:
            self._tablo_yukleniyor = False

    def _kuyruk_filtresini_uygula(self) -> None:
        secim = self.cmb_kuyruk_filtre.currentData() or "TUMU"
        toplam = self.tablo_kuyruk.rowCount()
        gorunen = 0

        for r in range(toplam):
            durum_it = self.tablo_kuyruk.item(r, 5)
            durum_metin = durum_it.text() if durum_it else ""
            goster = True
            if secim in ("SECILENLER", "SECILI"):
                goster = (r in self.secili_satir_indisleri)
            elif secim in ("BEKLEYENLER", "BEKLEYEN"):
                goster = ("⏳" in durum_metin or "Durduruldu" in durum_metin or "Seçili" in durum_metin)
            elif secim in ("TAMAMLANANLAR", "TAMAMLANAN"):
                goster = ("✅" in durum_metin or "⏭️" in durum_metin)
            elif secim in ("HATALILAR", "HATALI"):
                goster = ("❌" in durum_metin)

            self.tablo_kuyruk.setRowHidden(r, not goster)
            if goster:
                gorunen += 1

        self.lbl_kuyruk_sayac.setText(f"📋 Adım 3 — Kuyruk ({gorunen}/{toplam})")
        self.lbl_kuyruk_sayac.setToolTip(f"Toplam {toplam} kayıttan {gorunen} tanesi tabloda görüntüleniyor.")

    def _hatali_satirlari_yeniden_uret(self) -> None:
        hatali_indisler = []
        for r in range(self.tablo_kuyruk.rowCount()):
            durum_txt = self.tablo_kuyruk.item(r, 5).text() if self.tablo_kuyruk.item(r, 5) else ""
            if "❌" in durum_txt:
                hatali_indisler.append(r)
        if not hatali_indisler:
            QMessageBox.information(self, "Hatalı Satır Yok", "Kuyrukta yeniden üretilecek hatalı (❌) satır bulunamadı.")
            return
        self.secili_satir_indisleri = set(hatali_indisler)
        self.toplu_islemi_baslat(sadece_secili_indisler=hatali_indisler)

    def _secmeli_satirlari_sec_ve_uret_diyalogu(self) -> None:
        if not self.yuklu_kayitlar:
            QMessageBox.warning(self, "Liste Boş", "Lütfen önce bir veri dosyası yükleyin veya satır ekleyin.")
            return

        self._tablodaki_guncel_verileri_senkronize_et()
        dlg = CokluKayitSecimDialog(
            self.yuklu_kayitlar,
            baslik="Seçmeli Kelime / Cümle Seslendirme",
            varsayilan_hepsi_secili=False,
            onceden_secili_indisler=self.secili_satir_indisleri,
            koyu_tema=self.koyu_tema,
            parent=self,
        )
        if dlg.exec() == QDialog.Accepted and dlg.secilen_indisler:
            self.secili_satir_indisleri = set(dlg.secilen_indisler)
            self._tablo_yukleniyor = True
            try:
                for r in range(self.tablo_kuyruk.rowCount()):
                    durum_it = self.tablo_kuyruk.item(r, 5)
                    if r in self.secili_satir_indisleri:
                        if durum_it and ("Hazır" in durum_it.text() or "Durduruldu" in durum_it.text()):
                            durum_it.setText("🎯 Seçili (Sırada)")
                        _tablo_satirini_vurgula(self.tablo_kuyruk, r, "secili", self.koyu_tema)
                    else:
                        if durum_it and "Seçili" in durum_it.text():
                            durum_it.setText("⏳ Hazır")
                        _tablo_satirini_vurgula(self.tablo_kuyruk, r, "normal", self.koyu_tema)
            finally:
                self._tablo_yukleniyor = False

            idx_f = self.cmb_kuyruk_filtre.findData("SECILENLER")
            if idx_f >= 0:
                self.cmb_kuyruk_filtre.setCurrentIndex(idx_f)
            self._kuyruk_filtresini_uygula()

            if dlg.hemen_uret_istendi:
                self.toplu_islemi_baslat(sadece_secili_indisler=dlg.secilen_indisler)

    def _toplu_cikti_klasorunu_ac(self) -> None:
        ana_kok = Path(self.edt_toplu_cikti.text().strip() or str(self.config_manager.get_default_output_dir()))
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        alt_klasor = ana_kok / mod_kodu
        hedef = alt_klasor if alt_klasor.exists() else ana_kok
        _klasoru_sistemde_ac(hedef)

    def uzman_mod_guncelle(self, uzman_mi: bool) -> None:
        self.uzman_mod = uzman_mi
        self.uzman_ayar_kutusu.setVisible(uzman_mi)
        self.tablo_kuyruk.setColumnHidden(2, not uzman_mi)

    def _toplu_cift_secimi_degisti(self, cift_mi: bool) -> None:
        self.lbl_toplu_kadin.setVisible(cift_mi)
        self.cmb_toplu_kadin_ref.setVisible(cift_mi)

    def _referans_listelerini_doldur(self) -> None:
        """
        Varsayılan Erkek/Kadın seçicilerini ve kuyruk tablosundaki mevcut satırların
        ses seçici kutularını mevcut seçimleri koruyarak günceller.
        """
        eski_e = self.cmb_toplu_erkek_ref.currentData()
        eski_k = self.cmb_toplu_kadin_ref.currentData()

        self.cmb_toplu_erkek_ref.clear()
        self.cmb_toplu_kadin_ref.clear()
        for ses in self.config_manager.voice_pool:
            etiket = f"{ses.get('ad', ses['id'])}"
            if ses.get("cinsiyet", "E").upper() == "K":
                self.cmb_toplu_kadin_ref.addItem(etiket, ses["id"])
            else:
                self.cmb_toplu_erkek_ref.addItem(etiket, ses["id"])

        if eski_e:
            idx_e = self.cmb_toplu_erkek_ref.findData(eski_e)
            if idx_e >= 0:
                self.cmb_toplu_erkek_ref.setCurrentIndex(idx_e)
        if eski_k:
            idx_k = self.cmb_toplu_kadin_ref.findData(eski_k)
            if idx_k >= 0:
                self.cmb_toplu_kadin_ref.setCurrentIndex(idx_k)

        if hasattr(self, "tablo_kuyruk") and self.tablo_kuyruk.rowCount() > 0:
            for r in range(self.tablo_kuyruk.rowCount()):
                mevcut_w = self.tablo_kuyruk.cellWidget(r, 4)
                secili_deger = mevcut_w.currentData() if isinstance(mevcut_w, QComboBox) else "otomatik"
                self.tablo_kuyruk.setCellWidget(r, 4, self._satir_ses_secici_olustur(str(secili_deger or "otomatik")))

    def _satir_ses_secici_olustur(self, secili_deger: str = "otomatik") -> QComboBox:
        cmb = QComboBox()
        _kompakt_combobox_ayarla(cmb, 130)
        cmb.addItem("⚙️ Otomatik (Üst Ayar)", "otomatik")
        cmb.addItem("👨+👩 İkisi (Çift Üretim)", "IKISI")
        cmb.addItem("⚡ Direkt Hızlı TTS", "_varsayilan_sentetik_ref")

        kisa_etiketler = {
            "ref_erkek_1": "👨 Erkek 1 (E1)",
            "ref_erkek_2": "👨 Erkek 2 (E2)",
            "ref_kadin_1": "👩 Kadın 1 (K1)",
            "ref_kadin_2": "👩 Kadın 2 (K2)",
            "ref_erkek_cocuk_1": "👦 E.Çocuk 1 (EC1)",
            "ref_erkek_cocuk_2": "👦 E.Çocuk 2 (EC2)",
            "ref_kiz_cocuk_1": "👧 K.Çocuk 1 (KC1)",
            "ref_kiz_cocuk_2": "👧 K.Çocuk 2 (KC2)",
        }
        for ses in self.config_manager.voice_pool:
            vid = ses["id"]
            etiket = kisa_etiketler.get(vid, f"🎙️ {ses.get('ad', vid)}")
            cmb.addItem(etiket, vid)

        cozumlenmis = ses_secimi_kodunu_cozumle(secili_deger)
        idx = cmb.findData(cozumlenmis)
        if idx >= 0:
            cmb.setCurrentIndex(idx)
        return cmb

    def _toplu_mod_degisti(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData()
        preset = self.config_manager.get_preset(mod_kodu)
        cift_mi = bool(preset.get("cift_uretim_erkek_kadin", True))
        self.chk_toplu_cift.setChecked(cift_mi)
        self._toplu_cift_secimi_degisti(cift_mi)

    def _cikti_klasoru_sec(self) -> None:
        klasor = QFileDialog.getExistingDirectory(self, "Toplu Çıktı Klasörü Seç", self.edt_toplu_cikti.text())
        if klasor:
            self.edt_toplu_cikti.setText(klasor)

    def _ornek_sablon_indir(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        uzanti = self.cmb_sablon_format.currentData() or ".xlsx"
        varsayilan_ad = f"muallimun_ornek_sablon_{mod_kodu}{uzanti}"

        filtre_haritasi = {
            ".xlsx": "Excel Dosyası (*.xlsx);;JSON Dosyası (*.json);;CSV Tablosu (*.csv);;Metin Dosyası (*.txt)",
            ".json": "JSON Dosyası (*.json);;Excel Dosyası (*.xlsx);;CSV Tablosu (*.csv);;Metin Dosyası (*.txt)",
            ".csv": "CSV Tablosu (*.csv);;Excel Dosyası (*.xlsx);;JSON Dosyası (*.json);;Metin Dosyası (*.txt)",
            ".txt": "Metin Dosyası (*.txt);;Excel Dosyası (*.xlsx);;JSON Dosyası (*.json);;CSV Tablosu (*.csv)",
        }

        hedef_yol, _ = QFileDialog.getSaveFileName(
            self,
            "Örnek Şablonu Kaydet",
            str(Path.home() / "Desktop" / varsayilan_ad),
            filtre_haritasi.get(uzanti, "Tüm Dosyalar (*.*)"),
        )
        if not hedef_yol:
            return
        try:
            kaydedilen = OrnekSablonOlusturucu.sablon_kaydet(mod_kodu, hedef_yol)
            QMessageBox.information(
                self,
                "Örnek Şablon İndirildi",
                f"Örnek şablon başarıyla kaydedildi:\n{kaydedilen}",
            )
        except Exception as e:
            QMessageBox.critical(self, "Şablon Hatası", f"Şablon oluşturulurken hata oluştu:\n{e}")

    def _dosyadan_ice_aktar_diyalogu(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            "Veri Dosyası Seç (CSV / Excel .xlsx / JSON / TXT)",
            str(Path.home() / "Desktop"),
            "Veri Dosyaları (*.json *.csv *.xlsx *.txt)",
        )
        if dosya:
            self.dosya_yukle(dosya)

    def _toplu_grup_birlestir_degisti(self, aktif_mi: bool) -> None:
        self.config_manager.user_settings["toplu_grup_birlestir"] = bool(aktif_mi)
        self.config_manager.save_user_settings()
        self.oturum_durumunu_kaydet()

    def oturum_durumunu_kaydet(self) -> None:
        """4. sekmedeki aktif kaynak dosyayı, tablo verilerini ve seçimleri kalıcı oturum dosyasına yazar."""
        try:
            self._tablodaki_guncel_verileri_senkronize_et()
            veri = {
                "aktif_kaynak_dosya": self.aktif_kaynak_dosya,
                "mod_kodu": self.cmb_toplu_mod.currentData() or "cumle",
                "cikti_klasoru": self.edt_toplu_cikti.text().strip(),
                "cift_uretim": self.chk_toplu_cift.isChecked(),
                "grup_birlestir": self.chk_toplu_grup_birlestir.isChecked(),
                "erkek_ref": self.cmb_toplu_erkek_ref.currentData() or "ref_erkek_1",
                "kadin_ref": self.cmb_toplu_kadin_ref.currentData() or "ref_kadin_1",
                "duygu_tonu": self.cmb_toplu_duygu.currentData() or "otomatik",
                "yuklu_kayitlar": self.yuklu_kayitlar,
            }
            self.config_manager.oturum_durumu_kaydet("sekme_4_toplu", veri)
        except Exception as e:
            print(f"⚠️ 4. sekme oturum kayıt uyarısı: {e}")

    def _oturum_veya_demo_yukle(self) -> None:
        """Açılışta önceki oturumdan kalan kayıtlı listeyi yükler; yoksa örnek demoyu açar."""
        oturum = self.config_manager.oturum_durumu_yukle().get("sekme_4_toplu", {})
        kayitlar = oturum.get("yuklu_kayitlar")
        if isinstance(kayitlar, list) and len(kayitlar) > 0:
            self.aktif_kaynak_dosya = str(oturum.get("aktif_kaynak_dosya") or "oturum_listesi")
            self.yuklu_kayitlar = kayitlar
            self.secili_satir_indisleri.clear()

            mod_kodu = str(oturum.get("mod_kodu") or "cumle")
            idx_m = self.cmb_toplu_mod.findData(mod_kodu)
            if idx_m >= 0:
                self.cmb_toplu_mod.blockSignals(True)
                self.cmb_toplu_mod.setCurrentIndex(idx_m)
                self.cmb_toplu_mod.blockSignals(False)

            if oturum.get("cikti_klasoru"):
                self.edt_toplu_cikti.setText(str(oturum["cikti_klasoru"]))
            if "cift_uretim" in oturum:
                self.chk_toplu_cift.setChecked(bool(oturum["cift_uretim"]))
            if "grup_birlestir" in oturum:
                self.chk_toplu_grup_birlestir.blockSignals(True)
                self.chk_toplu_grup_birlestir.setChecked(bool(oturum["grup_birlestir"]))
                self.chk_toplu_grup_birlestir.blockSignals(False)

            self._tabloyu_kayitlardan_doldur()
            self._mevcut_dosya_durumlarini_tabloya_yansit()
            return

        self._gomulu_demo_setini_yukle()

    def _mevcut_dosya_durumlarini_tabloya_yansit(self) -> None:
        """Tablo yüklendiğinde diskte önceden üretilmiş sağlam sesleri bularak Dinle butonlarını aktif eder."""
        if not self.yuklu_kayitlar:
            return
        try:
            mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
            preset = self.config_manager.get_preset(mod_kodu)
            uzanti = ".wav" if str(preset.get("varsayilan_format", "wav")).lower() == "wav" else ".mp3"
            ana_kok = Path(self.edt_toplu_cikti.text().strip() or str(self.config_manager.get_default_output_dir()))
            mod_alt_klasor = guvenli_hedef_yol_cozumle(ana_kok, mod_kodu)
            if not mod_alt_klasor.exists():
                return

            gecici_isci = StudyoBatchWorker(
                motor=None,
                config_manager=self.config_manager,
                kayitlar=self.yuklu_kayitlar,
                mod_kodu=mod_kodu,
                cikti_kok_klasor=ana_kok,
                cift_uretim_erkek_kadin=self.chk_toplu_cift.isChecked(),
            )
            self._tablo_yukleniyor = True
            try:
                for r_idx, kayit in enumerate(self.yuklu_kayitlar):
                    if r_idx >= self.tablo_kuyruk.rowCount():
                        break
                    item_id = guvenli_kimlik_temizle(kayit.get("id", f"satir_{r_idx + 1:04d}"))
                    grup_id = guvenli_kimlik_temizle(kayit.get("grup_id", ""), varsayilan="")
                    sira_no = int(kayit.get("sira", r_idx + 1)) if str(kayit.get("sira", r_idx + 1)).isdigit() else (r_idx + 1)
                    ref_secim = ses_secimi_kodunu_cozumle(str(kayit.get("referans_ses", "otomatik")))
                    satir_cift = True if ref_secim == "IKISI" else (
                        False if ref_secim not in ("otomatik", "") or (grup_id and mod_kodu in ("diyalog", "uzun_metin"))
                        else self.chk_toplu_cift.isChecked()
                    )
                    e_yol, k_yol = gecici_isci._satir_hedef_yollarini_hesapla(
                        mod_alt_klasor, kayit, item_id, grup_id, sira_no, uzanti, cift_uretim_mi=satir_cift
                    )
                    e_var = e_yol.exists() and e_yol.stat().st_size > 1000
                    k_var = bool(str(k_yol)) and k_yol.exists() and k_yol.stat().st_size > 1000
                    if (satir_cift and e_var and k_var) or (not satir_cift and e_var):
                        self.tablo_kuyruk.setItem(r_idx, 5, QTableWidgetItem("✅ Hazır (Mevcut)"))
                        self.tablo_kuyruk.setCellWidget(
                            r_idx, 6, self._dinleme_hucresi_olustur(str(e_yol), str(k_yol) if satir_cift else "")
                        )
                        _tablo_satirini_vurgula(self.tablo_kuyruk, r_idx, "tamam", self.koyu_tema)
            finally:
                self._tablo_yukleniyor = False
        except Exception as e:
            print(f"⚠️ Mevcut dosya durumu yansıtma uyarısı: {e}")

    def _mevcut_sesleri_akustik_denetle(self) -> None:
        """Diskteki üretilmiş sesleri 4 boyutlu analizörle tarar; cızırtılı/bozuk olanları ❌ Hata yapar."""
        if not self.yuklu_kayitlar:
            QMessageBox.information(self, "Liste Boş", "Denetlenecek kayıt bulunamadı.")
            return
        self._tablodaki_guncel_verileri_senkronize_et()
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        uzanti = ".wav" if str(preset.get("varsayilan_format", "wav")).lower() == "wav" else ".mp3"
        ana_kok = Path(self.edt_toplu_cikti.text().strip() or str(self.config_manager.get_default_output_dir()))
        mod_alt_klasor = guvenli_hedef_yol_cozumle(ana_kok, mod_kodu)

        cp = CheckpointYoneticisi()
        job_hash = cp.is_ozeti_olustur(
            kaynak_dosya_adi=self.aktif_kaynak_dosya,
            mod_kodu=mod_kodu,
            kayit_sayisi=len(self.yuklu_kayitlar),
            motor_tipi=self.cmb_toplu_motor.currentData() or "SPARK_ARABIC",
            erkek_ref=self.cmb_toplu_erkek_ref.currentData() or "ref_erkek_1",
            kadin_ref=self.cmb_toplu_kadin_ref.currentData() or "ref_kadin_1",
            cift_uretim=self.chk_toplu_cift.isChecked(),
        )
        gecici_isci = StudyoBatchWorker(
            motor=None,
            config_manager=self.config_manager,
            kayitlar=self.yuklu_kayitlar,
            mod_kodu=mod_kodu,
            cikti_kok_klasor=ana_kok,
            cift_uretim_erkek_kadin=self.chk_toplu_cift.isChecked(),
        )

        incelenen = 0
        bozuk_indisler: List[int] = []
        self._tablo_yukleniyor = True
        try:
            for r_idx, kayit in enumerate(self.yuklu_kayitlar):
                item_id = guvenli_kimlik_temizle(kayit.get("id", f"satir_{r_idx + 1:04d}"))
                grup_id = guvenli_kimlik_temizle(kayit.get("grup_id", ""), varsayilan="")
                sira_no = int(kayit.get("sira", r_idx + 1)) if str(kayit.get("sira", r_idx + 1)).isdigit() else (r_idx + 1)
                kelime_sayisi = max(1, len(str(kayit.get("arapca", "")).split()))
                ref_secim = ses_secimi_kodunu_cozumle(str(kayit.get("referans_ses", "otomatik")))
                satir_cift = True if ref_secim == "IKISI" else (
                    False if ref_secim not in ("otomatik", "") or (grup_id and mod_kodu in ("diyalog", "uzun_metin"))
                    else self.chk_toplu_cift.isChecked()
                )
                e_yol, k_yol = gecici_isci._satir_hedef_yollarini_hesapla(
                    mod_alt_klasor, kayit, item_id, grup_id, sira_no, uzanti, cift_uretim_mi=satir_cift
                )
                kontrol_listesi = [e_yol, k_yol] if satir_cift else [e_yol]
                mevcut_var = any(p and str(p) and p.exists() for p in kontrol_listesi)
                if not mevcut_var:
                    continue

                incelenen += 1
                satir_bozuk = False
                bozuk_neden = ""
                for p in kontrol_listesi:
                    if p and str(p) and p.exists():
                        b_mi, neden = ses_dosyasi_bozuk_mu(p, kelime_sayisi=kelime_sayisi)
                        if b_mi:
                            satir_bozuk = True
                            bozuk_neden = neden
                            try:
                                p.unlink()
                            except OSError:
                                pass
                if satir_bozuk:
                    bozuk_indisler.append(r_idx)
                    cp.satir_kaydini_sil(job_hash, item_id)
                    self.tablo_kuyruk.setItem(r_idx, 5, QTableWidgetItem(f"❌ Bozuk: {bozuk_neden[:24]}"))
                    self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r_idx, "hata", self.koyu_tema)
        finally:
            self._tablo_yukleniyor = False

        self._kuyruk_filtresini_uygula()
        if bozuk_indisler:
            cevap = QMessageBox.question(
                self,
                "Akustik Kalite Denetimi Tamamlandı",
                f"Taranan {incelenen} satırdan {len(bozuk_indisler)} tanesinde cızırtı/bozukluk tespit edildi ve ❌ Hata olarak işaretlendi.\n\n"
                "Bozuk satırları şimdi otomatik olarak yeniden üretmek ister misiniz?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if cevap == QMessageBox.Yes:
                self.toplu_islemi_baslat(sadece_secili_indisler=bozuk_indisler)
        else:
            QMessageBox.information(
                self,
                "Akustik Denetim Temiz",
                f"Taranan {incelenen} mevcut ses dosyasının tamamı sağlam ve konuşma kalitesi uygun.",
            )

    def _guncel_kuyrugu_disa_aktar_diyalogu(self) -> None:
        if not self.yuklu_kayitlar:
            QMessageBox.warning(self, "Liste Boş", "Dışa aktarılacak kayıt bulunamadı.")
            return
        self._tablodaki_guncel_verileri_senkronize_et()
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        hedef, _ = QFileDialog.getSaveFileName(
            self,
            "Güncel Kuyruk Listesini Kaydet",
            str(Path.home() / "Desktop" / f"muallimun_kuyruk_{mod_kodu}.xlsx"),
            "Excel Dosyası (*.xlsx);;JSON Dosyası (*.json)",
        )
        if not hedef:
            return
        try:
            kaydedilen = VeriIceAktarici.kuyrugu_disa_aktar(self.yuklu_kayitlar, hedef)
            QMessageBox.information(self, "Kuyruk Kaydedildi", f"Güncel liste başarıyla kaydedildi:\n{kaydedilen}")
        except Exception as e:
            QMessageBox.critical(self, "Kaydetme Hatası", f"Liste kaydedilirken hata oluştu:\n{e}")

    def _gomulu_demo_setini_yukle(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        ham_ornekler = OrnekSablonOlusturucu.ORNEK_VERILER.get(mod_kodu, OrnekSablonOlusturucu.ORNEK_VERILER["cumle"])
        self.yuklu_kayitlar = VeriIceAktarici._duz_sozluk_listesini_normallestir(ham_ornekler, mod_kodu)
        self.aktif_kaynak_dosya = f"demo_{mod_kodu}"
        self.secili_satir_indisleri.clear()
        self._tabloyu_kayitlardan_doldur()
        self._mevcut_dosya_durumlarini_tabloya_yansit()
        self.oturum_durumunu_kaydet()

    def dosya_yukle(self, dosya_yolu: str) -> None:
        try:
            varsayilan_mod = self.cmb_toplu_mod.currentData() or "cumle"
            kayitlar, algilanan_mod = VeriIceAktarici.dosyadan_yukle(dosya_yolu, varsayilan_mod=varsayilan_mod)
            if not kayitlar:
                QMessageBox.warning(self, "Boş Dosya", "Seçilen dosyada seslendirilecek Arapça kayıt bulunamadı.")
                return

            self.aktif_kaynak_dosya = dosya_yolu
            self.yuklu_kayitlar = kayitlar
            self.secili_satir_indisleri.clear()

            idx_mod = self.cmb_toplu_mod.findData(algilanan_mod)
            if idx_mod >= 0:
                self.cmb_toplu_mod.setCurrentIndex(idx_mod)

            idx_f = self.cmb_kuyruk_filtre.findData("TUMU")
            if idx_f >= 0:
                self.cmb_kuyruk_filtre.setCurrentIndex(idx_f)

            self._tabloyu_kayitlardan_doldur()
            self._mevcut_dosya_durumlarini_tabloya_yansit()
            self.oturum_durumunu_kaydet()
        except Exception as e:
            QMessageBox.critical(self, "İçe Aktarma Hatası", f"Dosya okunurken hata oluştu:\n{e}")

    def _dinleme_hucresi_olustur(self, erkek_veya_tek_yol: str = "", kadin_yol: str = "") -> QWidget:
        kutu = QWidget()
        h = QHBoxLayout(kutu)
        h.setContentsMargins(4, 2, 4, 2)
        h.setSpacing(4)

        erkek_var = bool(erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol))
        kadin_var = bool(kadin_yol and os.path.exists(kadin_yol))

        if not erkek_var and not kadin_var:
            lbl = QLabel("Henüz Üretilmedi")
            lbl.setStyleSheet("color: #64748b; font-size: 8.5pt;")
            lbl.setAlignment(Qt.AlignCenter)
            h.addWidget(lbl)
            return kutu

        if erkek_var:
            etiket = "🔊 Erkek" if kadin_var else "🔊 Dinle"
            btn_e = QPushButton(etiket)
            btn_e.setFixedHeight(26)
            btn_e.setToolTip(f"Dosya: {erkek_veya_tek_yol}")
            btn_e.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 8px;")
            btn_e.clicked.connect(lambda checked=False, p=erkek_veya_tek_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_e)

        if kadin_var:
            btn_k = QPushButton("🔊 Kadın")
            btn_k.setFixedHeight(26)
            btn_k.setToolTip(f"Dosya: {kadin_yol}")
            btn_k.setStyleSheet("background-color: #db2777; color: white; border: none; padding: 2px 8px;")
            btn_k.clicked.connect(lambda checked=False, p=kadin_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_k)

        return kutu

    def _tabloyu_kayitlardan_doldur(self) -> None:
        self._tablo_yukleniyor = True
        try:
            mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
            preset = self.config_manager.get_preset(mod_kodu)
            hikmetli = bool(preset.get("hikmetli_durak_ekle", False))

            self.tablo_kuyruk.setRowCount(len(self.yuklu_kayitlar))
            arapca_font = profesyonel_arapca_font_olustur(16)

            for r_idx, k in enumerate(self.yuklu_kayitlar):
                item_id = str(k.get("id", f"satir_{r_idx + 1:04d}"))
                ozel_dosya = str(k.get("ses_dosyasi") or k.get("ses_erkek") or "").strip()
                arapca = str(k.get("arapca", ""))
                turkce = str(k.get("turkce", ""))
                kelime_turu = str(k.get("kelime_turu", "genel"))
                referans_ses = str(k.get("referans_ses", "otomatik"))

                akustik = arapca_akustik_metin_hazirla(
                    arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli
                )
                k["akustik_metin"] = akustik
                k["kaynak_metin_ozeti"] = hashlib.sha1(arapca.encode("utf-8")).hexdigest()[:10]

                id_item = QTableWidgetItem(item_id)
                if ozel_dosya:
                    id_item.setToolTip(f"Özel Çıktı Dosya Adı: {ozel_dosya}")
                self.tablo_kuyruk.setItem(r_idx, 0, id_item)

                ar_item = QTableWidgetItem(_rtl_gorunum_metni(arapca))
                ar_item.setFont(arapca_font)
                ar_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.tablo_kuyruk.setItem(r_idx, 1, ar_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_kuyruk.setItem(r_idx, 2, ak_item)

                self.tablo_kuyruk.setItem(r_idx, 3, QTableWidgetItem(turkce))
                self.tablo_kuyruk.setCellWidget(r_idx, 4, self._satir_ses_secici_olustur(referans_ses))
                self.tablo_kuyruk.setItem(r_idx, 5, QTableWidgetItem("⏳ Hazır"))

                self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))

                btn_tek_uret = QPushButton("🎙️ Üret")
                btn_tek_uret.setFixedHeight(26)
                btn_tek_uret.setToolTip("Yalnızca bu satırı tek başına sentezler.")
                btn_tek_uret.clicked.connect(lambda checked=False, row=r_idx: self.toplu_islemi_baslat(sadece_secili_indisler=[row]))
                self.tablo_kuyruk.setCellWidget(r_idx, 7, btn_tek_uret)

            self.tablo_kuyruk.setColumnHidden(2, not self.uzman_mod)
            self._kuyruk_filtresini_uygula()
        finally:
            self._tablo_yukleniyor = False

    def _tabloya_bos_satir_ekle(self) -> None:
        self._tablodaki_guncel_verileri_senkronize_et()
        yeni_sira = len(self.yuklu_kayitlar) + 1
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        hikmetli = bool(preset.get("hikmetli_durak_ekle", False))
        arapca = "اَلْعِلْمُ نَافِعٌ."
        kelime_turu = "isim" if mod_kodu == "tek_kelime" else "genel"
        akustik = arapca_akustik_metin_hazirla(arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)

        yeni_kayit = {
            "id": f"{mod_kodu}_{yeni_sira:04d}",
            "sira": yeni_sira,
            "arapca": arapca,
            "akustik_metin": akustik,
            "kaynak_metin_ozeti": hashlib.sha1(arapca.encode("utf-8")).hexdigest()[:10],
            "turkce": "İlim faydalıdır.",
            "kelime_turu": kelime_turu,
            "duygu_tonu": "otomatik",
            "cinsiyet": "IKISI",
            "referans_ses": "otomatik",
            "ses_dosyasi": "",
            "ses_erkek": "",
            "ses_kadin": "",
            "mod": mod_kodu,
        }
        self.yuklu_kayitlar.append(yeni_kayit)

        self._tablo_yukleniyor = True
        try:
            r_idx = self.tablo_kuyruk.rowCount()
            self.tablo_kuyruk.insertRow(r_idx)
            arapca_font = profesyonel_arapca_font_olustur(16)

            self.tablo_kuyruk.setItem(r_idx, 0, QTableWidgetItem(yeni_kayit["id"]))

            ar_item = QTableWidgetItem(_rtl_gorunum_metni(arapca))
            ar_item.setFont(arapca_font)
            ar_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tablo_kuyruk.setItem(r_idx, 1, ar_item)

            ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
            ak_item.setFont(arapca_font)
            ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ak_item.setForeground(QColor("#10b981"))
            self.tablo_kuyruk.setItem(r_idx, 2, ak_item)

            self.tablo_kuyruk.setItem(r_idx, 3, QTableWidgetItem(yeni_kayit["turkce"]))
            self.tablo_kuyruk.setCellWidget(r_idx, 4, self._satir_ses_secici_olustur("otomatik"))
            self.tablo_kuyruk.setItem(r_idx, 5, QTableWidgetItem("⏳ Hazır"))
            self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))

            btn_tek_uret = QPushButton("🎙️ Üret")
            btn_tek_uret.setFixedHeight(26)
            btn_tek_uret.setToolTip("Yalnızca bu satırı tek başına sentezler.")
            btn_tek_uret.clicked.connect(lambda checked=False, row=r_idx: self.toplu_islemi_baslat(sadece_secili_indisler=[row]))
            self.tablo_kuyruk.setCellWidget(r_idx, 7, btn_tek_uret)

            self._kuyruk_filtresini_uygula()
        finally:
            self._tablo_yukleniyor = False

    def _tablodaki_vakiflari_yenile(self) -> None:
        self._tablo_yukleniyor = True
        try:
            mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
            preset = self.config_manager.get_preset(mod_kodu)
            hikmetli = bool(preset.get("hikmetli_durak_ekle", False))

            for r_idx in range(self.tablo_kuyruk.rowCount()):
                ar_item = self.tablo_kuyruk.item(r_idx, 1)
                if not ar_item:
                    continue
                arapca = _rtl_temiz_metin(ar_item.text())
                ar_item.setText(_rtl_gorunum_metni(arapca))
                kelime_turu = self.yuklu_kayitlar[r_idx].get("kelime_turu", "genel") if r_idx < len(self.yuklu_kayitlar) else "genel"
                akustik = arapca_akustik_metin_hazirla(arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)
                if self.tablo_kuyruk.item(r_idx, 2):
                    self.tablo_kuyruk.item(r_idx, 2).setText(_rtl_gorunum_metni(akustik))
                if r_idx < len(self.yuklu_kayitlar):
                    self.yuklu_kayitlar[r_idx]["akustik_metin"] = akustik
        finally:
            self._tablo_yukleniyor = False

    def _tabloyu_temizle(self) -> None:
        if self.batch_worker and self.batch_worker.isRunning():
            self._toplu_islemi_durdur()
        self.yuklu_kayitlar.clear()
        self.secili_satir_indisleri.clear()
        self.aktif_okunan_satir = -1
        self.aktif_kaynak_dosya = "bos_liste"
        self.tablo_kuyruk.setRowCount(0)
        self.lbl_kuyruk_sayac.setText("📋 Adım 3 — Seslendirme Kuyruğu (Kaynak kaldırıldı — 0 kayıt)")
        self.progress_toplu.setValue(0)
        self.progress_toplu.setFormat("Hazır (%p%)")

    def _tablodaki_guncel_verileri_senkronize_et(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        hikmetli = bool(preset.get("hikmetli_durak_ekle", False))

        self._tablo_yukleniyor = True
        try:
            for r_idx in range(min(self.tablo_kuyruk.rowCount(), len(self.yuklu_kayitlar))):
                if self.tablo_kuyruk.item(r_idx, 0):
                    self.yuklu_kayitlar[r_idx]["id"] = guvenli_kimlik_temizle(self.tablo_kuyruk.item(r_idx, 0).text().strip())
                if self.tablo_kuyruk.item(r_idx, 1):
                    yeni_ar = _rtl_temiz_metin(self.tablo_kuyruk.item(r_idx, 1).text())
                    eski_ozet = self.yuklu_kayitlar[r_idx].get("kaynak_metin_ozeti", "")
                    yeni_ozet = hashlib.sha1(yeni_ar.encode("utf-8")).hexdigest()[:10]
                    self.yuklu_kayitlar[r_idx]["arapca"] = yeni_ar
                    if eski_ozet != yeni_ozet:
                        kelime_turu = self.yuklu_kayitlar[r_idx].get("kelime_turu", "genel")
                        yeni_ak = arapca_akustik_metin_hazirla(yeni_ar, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)
                        self.yuklu_kayitlar[r_idx]["akustik_metin"] = yeni_ak
                        self.yuklu_kayitlar[r_idx]["kaynak_metin_ozeti"] = yeni_ozet
                        if self.tablo_kuyruk.item(r_idx, 2):
                            self.tablo_kuyruk.item(r_idx, 2).setText(_rtl_gorunum_metni(yeni_ak))
                    elif self.tablo_kuyruk.item(r_idx, 2):
                        temiz_ak = _rtl_temiz_metin(self.tablo_kuyruk.item(r_idx, 2).text())
                        self.yuklu_kayitlar[r_idx]["akustik_metin"] = temiz_ak
                        self.tablo_kuyruk.item(r_idx, 2).setText(_rtl_gorunum_metni(temiz_ak))

                if self.tablo_kuyruk.item(r_idx, 3):
                    self.yuklu_kayitlar[r_idx]["turkce"] = self.tablo_kuyruk.item(r_idx, 3).text().strip()

                cmb_ses = self.tablo_kuyruk.cellWidget(r_idx, 4)
                if isinstance(cmb_ses, QComboBox):
                    self.yuklu_kayitlar[r_idx]["referans_ses"] = str(cmb_ses.currentData() or "otomatik")
        finally:
            self._tablo_yukleniyor = False

    def _tablodan_secili_satiri_sil(self) -> None:
        if self.batch_worker is not None and self.batch_worker.isRunning():
            QMessageBox.warning(self, "İşlem Sürüyor", "Seslendirme devam ederken satır silinemez. Lütfen önce işlemi durdurun.")
            return
        secili_row = self.tablo_kuyruk.currentRow()
        if secili_row < 0 or secili_row >= len(self.yuklu_kayitlar):
            QMessageBox.information(self, "Satır Seçilmedi", "Lütfen silmek istediğiniz satıra tablodan tıklayın.")
            return

        self._tablodaki_guncel_verileri_senkronize_et()
        self._tablo_yukleniyor = True
        try:
            self.yuklu_kayitlar.pop(secili_row)
            self.tablo_kuyruk.removeRow(secili_row)
            self.secili_satir_indisleri = {
                (i if i < secili_row else i - 1)
                for i in self.secili_satir_indisleri
                if i != secili_row
            }
            for r_idx in range(self.tablo_kuyruk.rowCount()):
                btn_islem = self.tablo_kuyruk.cellWidget(r_idx, 7)
                if isinstance(btn_islem, QPushButton):
                    try:
                        btn_islem.clicked.disconnect()
                    except Exception:
                        pass
                    btn_islem.clicked.connect(
                        lambda checked=False, row=r_idx: self.toplu_islemi_baslat(sadece_secili_indisler=[row])
                    )
            self._kuyruk_filtresini_uygula()
        finally:
            self._tablo_yukleniyor = False

    def _asili_uretim_satirlarini_sifirla(self) -> None:
        self._tablo_yukleniyor = True
        try:
            for r in range(self.tablo_kuyruk.rowCount()):
                it = self.tablo_kuyruk.item(r, 5)
                if it and ("🎙️" in it.text() or "⏳ Hazırlanıyor" in it.text()):
                    it.setText("⏹️ Durduruldu")
                    it.setForeground(QColor("#f59e0b"))
                durum_txt = it.text() if it else ""
                if "✅" in durum_txt or "⏭️" in durum_txt:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "tamam", self.koyu_tema)
                elif "❌" in durum_txt:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "hata", self.koyu_tema)
                elif r in self.secili_satir_indisleri:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "secili", self.koyu_tema)
                else:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "normal", self.koyu_tema)
            self.aktif_okunan_satir = -1
        finally:
            self._tablo_yukleniyor = False

    def toplu_islemi_baslat(self, sadece_secili_indisler: Optional[List[int]] = None) -> None:
        if not self.yuklu_kayitlar:
            QMessageBox.warning(self, "Liste Boş", "Lütfen önce bir veri dosyası yükleyin veya satır ekleyin.")
            return

        if self.batch_worker is not None and self.batch_worker.isRunning():
            self.batch_worker.durdur()
            if not self.batch_worker.wait(2500):
                QMessageBox.information(
                    self,
                    "GPU Serbest Bırakılıyor",
                    "Önceki işlem durduruluyor, ekran kartı belleği 1-2 saniye içinde hazır olacaktır. Lütfen tekrar tıklayın.",
                )
                return

        self._tablodaki_guncel_verileri_senkronize_et()
        secilen_motor_tipi = self.cmb_toplu_motor.currentData() or "SPARK_ARABIC"

        hedef_indisler = (
            sadece_secili_indisler
            if sadece_secili_indisler is not None
            else list(range(len(self.yuklu_kayitlar)))
        )
        if secilen_motor_tipi == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
            harekesiz_satirlar = [
                i for i in hedef_indisler
                if i < len(self.yuklu_kayitlar)
                and not arapca_hareke_analizi_yap(self.yuklu_kayitlar[i].get("arapca", ""))["spark_uygun"]
            ]
            if harekesiz_satirlar:
                karar = _toplu_harekesiz_satir_onayi_al(self, len(harekesiz_satirlar), len(hedef_indisler))
                if karar == "IPTAL":
                    return
                if karar == "OTOMATIK_HAREKELE":
                    self._tablodaki_harekesizleri_otomatik_harekele(hedef_indisler=harekesiz_satirlar, sessiz=True)
                    self._tablodaki_guncel_verileri_senkronize_et()
                elif karar == "DIREKT_TTS_GEC":
                    secilen_motor_tipi = "FAST_DIRECT_TTS"
                    idx_m = self.cmb_toplu_motor.findData("FAST_DIRECT_TTS")
                    if idx_m >= 0:
                        self.cmb_toplu_motor.setCurrentIndex(idx_m)

        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"

        self.btn_toplu_baslat.setEnabled(False)
        self.btn_toplu_secmeli.setEnabled(False)
        self.btn_toplu_duraklat.setEnabled(True)
        self.btn_toplu_durdur.setEnabled(True)

        # İlk tıklamada satırda ve ilerleme çubuğunda anında bildirim göster (Arayüz asla donmaz!)
        ilk_hedef_idx = hedef_indisler[0] if hedef_indisler else 0
        if 0 <= ilk_hedef_idx < self.tablo_kuyruk.rowCount():
            self.aktif_okunan_satir = ilk_hedef_idx
            self.tablo_kuyruk.setItem(ilk_hedef_idx, 5, QTableWidgetItem("⏳ Hazırlanıyor..."))
            _tablo_satirini_vurgula(self.tablo_kuyruk, ilk_hedef_idx, "aktif", self.koyu_tema)

        motor_hazir_mi = (
            self.ana_pencere.studyo_motor is not None
            and (secilen_motor_tipi != "SPARK_ARABIC" or self.ana_pencere.studyo_motor.spark_model is not None)
        )
        self.progress_toplu.setValue(4)
        if not motor_hazir_mi:
            self.progress_toplu.setFormat("%p% — ⏳ Ses motoru belleğe yükleniyor, lütfen bekleyin...")
        else:
            self.progress_toplu.setFormat("%p% — 🎙️ Ses üretimi başlatılıyor...")

        worker = StudyoBatchWorker(
            motor=self.ana_pencere.studyo_motor,
            config_manager=self.config_manager,
            kayitlar=self.yuklu_kayitlar,
            mod_kodu=mod_kodu,
            cikti_kok_klasor=self.edt_toplu_cikti.text().strip() or str(self.config_manager.get_default_output_dir()),
            cift_uretim_erkek_kadin=self.chk_toplu_cift.isChecked(),
            secilen_erkek_ref_id=self.cmb_toplu_erkek_ref.currentData() or "ref_erkek_1",
            secilen_kadin_ref_id=self.cmb_toplu_kadin_ref.currentData() or "ref_kadin_1",
            secilen_duygu_tonu=self.cmb_toplu_duygu.currentData() or "otomatik",
            mevcut_sesleri_atla=self.chk_mevcut_atla.isChecked() if sadece_secili_indisler is None else False,
            kaynak_dosya_adi=self.aktif_kaynak_dosya,
            sadece_secili_indisler=sadece_secili_indisler,
            zorunlu_motor_tipi=secilen_motor_tipi,
            gruplari_birlestir=self.chk_toplu_grup_birlestir.isChecked(),
            ana_pencere=self.ana_pencere,
        )
        self.batch_worker = worker
        self._bekleyen_eski_isciler.append(worker)

        worker.ilerleme_sinyali.connect(lambda tam, top, ym, w=worker: self._toplu_ilerleme_guncelle(tam, top, ym, w))
        worker.satir_durum_sinyali.connect(lambda s_i, d, ak, e_y, k_y, w=worker: self._toplu_satir_durum_guncelle(s_i, d, ak, e_y, k_y, w))
        worker.tamamlandi_sinyali.connect(lambda oz, w=worker: self._toplu_islem_tamamlandi(oz, w))
        worker.finished.connect(lambda w=worker: self._isci_bellekten_temizle(w))
        worker.start()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

    def _isci_bellekten_temizle(self, w: QThread) -> None:
        if w in self._bekleyen_eski_isciler:
            self._bekleyen_eski_isciler.remove(w)
        # Eğer arkada yeni bir işçi (self.batch_worker) çalışıyorsa butonları kapatma!
        if w is not self.batch_worker and self.batch_worker is not None and self.batch_worker.isRunning():
            return
        self.btn_toplu_baslat.setEnabled(True)
        self.btn_toplu_secmeli.setEnabled(True)
        self.btn_toplu_duraklat.setEnabled(False)
        self.btn_toplu_durdur.setEnabled(False)

    def _toplu_ilerleme_guncelle(self, tamamlanan: int, toplam: int, yuzde_metni: str, kaynak_worker: Optional[QThread] = None) -> None:
        if kaynak_worker is not None and kaynak_worker is not self.batch_worker:
            return
        m_yuzde = re.search(r"^%(\d+)\s*—\s*(.*)$", str(yuzde_metni or ""))
        if m_yuzde:
            yuzde = int(m_yuzde.group(1))
            aciklama = m_yuzde.group(2).strip()
            self.progress_toplu.setValue(yuzde)
            self.progress_toplu.setFormat(f"%p% — [{tamamlanan}/{toplam}] {aciklama}")
        else:
            yuzde = int(round((tamamlanan / max(1, toplam)) * 100))
            self.progress_toplu.setValue(yuzde)
            self.progress_toplu.setFormat(f"Tamamlanan: {tamamlanan} / {toplam} (%p%)")

    def _toplu_satir_durum_guncelle(
        self, satir_idx: int, durum: str, akustik_metin: str, erkek_veya_tek_yol: str, kadin_yol: str, kaynak_worker: Optional[QThread] = None
    ) -> None:
        if kaynak_worker is not None and kaynak_worker is not self.batch_worker:
            return
        if satir_idx < 0 or satir_idx >= self.tablo_kuyruk.rowCount():
            return

        self._tablo_yukleniyor = True
        try:
            if self.aktif_okunan_satir >= 0 and self.aktif_okunan_satir != satir_idx:
                eski_durum = (
                    self.tablo_kuyruk.item(self.aktif_okunan_satir, 5).text()
                    if self.tablo_kuyruk.item(self.aktif_okunan_satir, 5)
                    else ""
                )
                eski_tip = "tamam" if "✅" in eski_durum else ("hata" if "❌" in eski_durum else "normal")
                _tablo_satirini_vurgula(self.tablo_kuyruk, self.aktif_okunan_satir, eski_tip, self.koyu_tema)

            if self.tablo_kuyruk.item(satir_idx, 2) and akustik_metin:
                self.tablo_kuyruk.item(satir_idx, 2).setText(_rtl_gorunum_metni(akustik_metin))

            durum_item = QTableWidgetItem(durum)
            durum_item.setToolTip(durum)
            self.tablo_kuyruk.setItem(satir_idx, 5, durum_item)

            if "🎙️" in durum:
                self.aktif_okunan_satir = satir_idx
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "aktif", self.koyu_tema)
            elif "✅" in durum or "⏭️" in durum:
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "tamam", self.koyu_tema)
            elif "❌" in durum:
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "hata", self.koyu_tema)
            else:
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "normal", self.koyu_tema)

            if (erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol)) or (kadin_yol and os.path.exists(kadin_yol)):
                self.tablo_kuyruk.setCellWidget(
                    satir_idx, 6, self._dinleme_hucresi_olustur(erkek_veya_tek_yol, kadin_yol)
                )
                btn_yeniden = self.tablo_kuyruk.cellWidget(satir_idx, 7)
                if isinstance(btn_yeniden, QPushButton):
                    btn_yeniden.setText("🔄 Yeniden")

                if erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol):
                    self.ana_pencere.son_erkek_veya_tek_ses = erkek_veya_tek_yol
                if kadin_yol and os.path.exists(kadin_yol):
                    self.ana_pencere.son_kadin_ses = kadin_yol
        finally:
            self._tablo_yukleniyor = False

    def _duraklat_veya_devam_et(self) -> None:
        if not self.batch_worker:
            return
        if self.batch_worker._duraklat_istegi:
            self.batch_worker.devam_et()
            self.btn_toplu_duraklat.setText("⏸️ Duraklat")
        else:
            self.batch_worker.mola_atla()
            self.batch_worker.duraklat()
            self.btn_toplu_duraklat.setText("▶️ Devam Et")

    def _toplu_islemi_durdur(self) -> None:
        if self.batch_worker is not None:
            self.batch_worker.durdur()

        self._asili_uretim_satirlarini_sifirla()
        self.btn_toplu_durdur.setEnabled(False)
        self.btn_toplu_duraklat.setEnabled(False)
        self.btn_toplu_duraklat.setText("⏸️ Duraklat")
        self.btn_toplu_baslat.setEnabled(True)
        self.btn_toplu_secmeli.setEnabled(True)
        self.progress_toplu.setFormat("⏹️ Durduruldu — Yeni işleme hazır")
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

    def _checkpoint_gecmisini_temizle(self) -> None:
        if not self.yuklu_kayitlar:
            return
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        secilen_motor = self.cmb_toplu_motor.currentData() or "SPARK_ARABIC"
        cp = CheckpointYoneticisi()
        job_hash = cp.is_ozeti_olustur(
            kaynak_dosya_adi=self.aktif_kaynak_dosya,
            mod_kodu=mod_kodu,
            kayit_sayisi=len(self.yuklu_kayitlar),
            motor_tipi=secilen_motor,
            erkek_ref=self.cmb_toplu_erkek_ref.currentData() or "ref_erkek_1",
            kadin_ref=self.cmb_toplu_kadin_ref.currentData() or "ref_kadin_1",
            cift_uretim=self.chk_toplu_cift.isChecked(),
        )
        cp.is_gecmisini_temizle(job_hash)
        QMessageBox.information(self, "Geçmiş Sıfırlandı", "Bu veri setine ait Checkpoint geçmişi temizlendi.")

    
    def _toplu_islem_tamamlandi(self, ozet: Dict[str, Any], kaynak_worker: Optional[QThread] = None) -> None:
        if kaynak_worker is not None and kaynak_worker is not self.batch_worker:
            return
        self._asili_uretim_satirlarini_sifirla()
        self.btn_toplu_baslat.setEnabled(True)
        self.btn_toplu_secmeli.setEnabled(True)
        self.btn_toplu_duraklat.setEnabled(False)
        self.btn_toplu_duraklat.setText("⏸️ Duraklat")
        self.btn_toplu_durdur.setEnabled(False)
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

        if ozet.get("durduruldu_mu"):
            self.progress_toplu.setFormat("⏹️ Durduruldu — Yeni işleme hazır")
            return

        self.progress_toplu.setValue(100)
        birlestirilen_not = f" • Birleşen Grup: {ozet.get('birlestirilen_grup')}" if ozet.get("birlestirilen_grup") else ""
        ozet_metni = (
            f"✅ Tamamlandı | Üretilen: {ozet.get('basarili')} • Atlanan: {ozet.get('atlanan')} "
            f"• Hatalı: {ozet.get('hatali')}{birlestirilen_not} ({ozet.get('gecen_saniye')} sn)"
        )
        self.progress_toplu.setFormat(ozet_metni)

        guc_eylemi = self.cmb_toplu_guc.currentData() if hasattr(self, "cmb_toplu_guc") else "YOK"
        if guc_eylemi and guc_eylemi != "YOK" and not ozet.get("tek_satir_mi", False):
            islem_sonu_guc_eylemini_calistir(self.ana_pencere, str(guc_eylemi), ozet_metni)
            return

        if self.config_manager.user_settings.get("otomatik_oynat_toplu_bitis", False):
            if self.ana_pencere.son_erkek_veya_tek_ses and os.path.exists(self.ana_pencere.son_erkek_veya_tek_ses):
                self.ana_pencere.ses_dosyasini_cal(self.ana_pencere.son_erkek_veya_tek_ses)
