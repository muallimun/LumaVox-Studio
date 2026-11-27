#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Onboarding Tour, User Guide & GitHub Release Updater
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

from ui.theme_and_params import (
    APP_VERSION,
    VARSAYILAN_GITHUB_REPO,
    DSP_VE_PRESET_PARAMETRE_REHBERI,
    ParametreBilgiDialog,
    oturum_arapca_font_boyutu_getir,
    oturum_arapca_font_boyutu_ayarla,
    profesyonel_arapca_font_ailesi_bul,
    profesyonel_arapca_font_olustur,
    studyo_tema_qss_olustur,
)

from ui.arabic_tashkeel import oturumda_hareke_uyarisi_aktif_mi, oturumda_hareke_uyarisini_sustur

class BaslangicTuruDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.setWindowTitle("🎓 Muallimun AI Ses Stüdyosu Pro — Adım Adım Başlangıç Turu ve Sistem Hazırlığı")
        self.setMinimumSize(860, 560)
        self.resize(920, 600)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        ust_bar = QHBoxLayout()
        self.lbl_baslik = QLabel("🎓 Hoş Geldiniz — 5 Adımda Stüdyo Başlangıç Turu")
        self.lbl_baslik.setStyleSheet("font-size: 13.5pt; font-weight: bold; color: #10b981;")
        ust_bar.addWidget(self.lbl_baslik)
        ust_bar.addStretch()

        self.lbl_adim_sayac = QLabel("Adım 1 / 5")
        self.lbl_adim_sayac.setStyleSheet(
            "background-color: #0284c7; color: white; padding: 5px 14px; border-radius: 12px; font-weight: bold;"
        )
        ust_bar.addWidget(self.lbl_adim_sayac)
        layout.addLayout(ust_bar)

        self.stack = QStackedWidget()
        self._sayfalari_olustur()
        layout.addWidget(self.stack, stretch=1)

        alt_bar = QHBoxLayout()
        self.chk_bir_daha_gosterme = QCheckBox("Açılışta bu başlangıç turunu bir daha otomatik gösterme")
        self.chk_bir_daha_gosterme.setChecked(True)
        alt_bar.addWidget(self.chk_bir_daha_gosterme)
        alt_bar.addStretch()

        self.btn_geri = QPushButton("⬅️ Önceki Adım")
        self.btn_geri.setFixedHeight(34)
        self.btn_geri.clicked.connect(self._onceki_adim)
        alt_bar.addWidget(self.btn_geri)

        self.btn_ileri = QPushButton("Sonraki Adım ➡️")
        self.btn_ileri.setFixedHeight(34)
        self.btn_ileri.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 16px; font-weight: bold;")
        self.btn_ileri.clicked.connect(self._sonraki_adim)
        alt_bar.addWidget(self.btn_ileri)

        self.btn_bitir = QPushButton("🚀 Stüdyoyu Kullanmaya Başla")
        self.btn_bitir.setFixedHeight(34)
        self.btn_bitir.setStyleSheet("background-color: #059669; color: white; padding: 6px 18px; font-weight: bold;")
        self.btn_bitir.clicked.connect(self._turu_tamamla)
        alt_bar.addWidget(self.btn_bitir)

        layout.addLayout(alt_bar)
        self._buton_durumlarini_guncelle()

    def _sistem_sagligi_html_uret(self) -> str:
        gpu_bilgi = gpu_vram_durumu_getir()
        anlik_c = gpu_sicakligi_oku()
        sicaklik_ek = f" • 🌡️ Anlık Sıcaklık: {anlik_c}°C" if anlik_c is not None else ""
        termal = self.config_manager.termal_ayarlari_getir()
        ffmpeg_var = bool(shutil.which("ffmpeg"))
        mevcut_ref = sum(
            1 for s in self.config_manager.voice_pool
            if self.config_manager.resolve_voice_path(s["id"]).exists()
        )
        toplam_ref = len(self.config_manager.voice_pool)

        gpu_durum = (
            f"<span style='color:#10b981; font-weight:bold;'>✅ Aktif ({gpu_bilgi['cihaz_adi']} — Boş VRAM: {gpu_bilgi.get('bos_gb', 0)}/{gpu_bilgi.get('toplam_gb', 0)} GB{sicaklik_ek})</span>"
            if gpu_bilgi["aktif"]
            else "<span style='color:#f59e0b; font-weight:bold;'>💻 CPU Modu (Harici CUDA GPU Bulunamadı)</span>"
        )
        termal_durum = (
            f"<span style='color:#10b981; font-weight:bold;'>🛡️ Aktif ({termal['duraklat_derece']}°C Duraklat → {termal['devam_derece']}°C Devam • {termal['mola_satir_araligi']} satırda {termal['mola_suresi_sn']} sn mola)</span>"
            if termal.get("aktif", True)
            else "<span style='color:#f59e0b; font-weight:bold;'>⚪ Kapalı (⚡ GPU Optimize penceresinden açılabilir)</span>"
        )
        ffmpeg_durum = (
            "<span style='color:#10b981; font-weight:bold;'>✅ Kurulu (192kbps MP3, Limiter ve Hız Ayarı Hazır)</span>"
            if ffmpeg_var
            else "<span style='color:#ef4444; font-weight:bold;'>⚠️ Eksik (Yalnızca WAV üretilebilir; MP3 için Modeller & Kurulum'dan FFmpeg kurun)</span>"
        )
        ref_durum = (
            f"<span style='color:#10b981; font-weight:bold;'>✅ {mevcut_ref} / {toplam_ref} Referans Ses Dosyası Hazır</span>"
            if mevcut_ref >= 8
            else f"<span style='color:#f59e0b; font-weight:bold;'>⚠️ {mevcut_ref} / {toplam_ref} Referans Ses Bulundu</span>"
        )

        return f"""
        <div style='line-height: 1.65; font-size: 11.5pt; padding: 8px;'>
            <h2 style='color:#0284c7; margin-top:0;'>🩺 Adım 1: Canlı Sistem Sağlığı, Donanım ve Termal Koruma</h2>
            <p><b>Muallimun AI Ses Stüdyosu Pro (v{APP_VERSION})</b>, Arapça eğitim materyallerini (sözlük kelimeleri, gramer cümleleri, atasözleri,
            çoklu karakter diyalogları ve uzun okuma metinlerini) vakıf/vasıl kurallarına uygun olarak seslendirmek için tasarlanmıştır.</p>
            <table width='100%' cellpadding='9' cellspacing='0' style='border: 1px solid #334155; border-radius: 8px; margin-top: 8px;'>
                <tr>
                    <td width='34%'><b>🚀 Grafik İşlemci (GPU / VRAM):</b></td>
                    <td>{gpu_durum}</td>
                </tr>
                <tr>
                    <td><b>🌡️ GPU Termal Koruma Kalkanı:</b></td>
                    <td>{termal_durum}</td>
                </tr>
                <tr>
                    <td><b>⚙️ Önerilen Çalışma Kademesi:</b></td>
                    <td><span style='color:#0284c7; font-weight:bold;'>{gpu_bilgi['profil_detay']['ad']}</span></td>
                </tr>
                <tr>
                    <td><b>🎞️ FFmpeg Ses Motoru:</b></td>
                    <td>{ffmpeg_durum}</td>
                </tr>
                <tr>
                    <td><b>🎙️ Stüdyo Referans Ses Havuzu:</b></td>
                    <td>{ref_durum}</td>
                </tr>
                <tr>
                    <td><b>⭐ Varsayılan Ana Ses Motoru:</b></td>
                    <td><span style='color:#10b981; font-weight:bold;'>IbrahimSalah/Arabic-TTS-Spark (24kHz BiCodec Klonlama)</span></td>
                </tr>
            </table>
            <p style='margin-top:12px;'>💡 <b>Hızlı İpucu:</b> Üst bardaki <b>⚡ GPU Optimize</b> butonundan ekran kartı sıcaklık kalkanını ve dinlendirme sürelerini yönetebilirsiniz.</p>
        </div>
        """

    def _sayfa_widget_olustur(self, html_icerik: str) -> QWidget:
        sayfa = QWidget()
        v = QVBoxLayout(sayfa)
        v.setContentsMargins(4, 4, 4, 4)
        tarayici = QTextBrowser()
        tarayici.setOpenExternalLinks(True)
        tarayici.setHtml(html_icerik)
        v.addWidget(tarayici)
        return sayfa

    def _sayfalari_olustur(self) -> None:
        self.stack.addWidget(self._sayfa_widget_olustur(self._sistem_sagligi_html_uret()))

        sayfa2_html = """
        <div style='line-height: 1.65; font-size: 11.5pt; padding: 8px;'>
            <h2 style='color:#0284c7; margin-top:0;'>🧠 Adım 2: Ses Motorları ve Harekeleme Kuralı (Çok Önemli!)</h2>
            <p>Uygulamada farklı ihtiyaçlara göre <b>3 seslendirme motoru</b> bulunur:</p>
            <ul>
                <li><b style='color:#10b981;'>1. ⭐ Spark-TTS (24kHz BiCodec — Önerilen Ana Stüdyo Motoru):</b><br>
                Tam harekeli Arapça metinlerde <b>en yüksek mahreç, hareke ve ses klonlama kalitesini</b> sunar.
                8 stüdyo sesini veya kendi eklediğiniz sesi birebir klonlar ve tamamen çevrimdışı çalışır.<br>
                <span style='color:#ef4444; font-weight:bold;'>⚠️ Kritik Kural:</span> Spark-TTS yalnızca <b>tam harekeli metinleri</b> doğru okuyabilir;
                harekesiz veya yarım harekeli metin girildiğinde uygulama sizi otomatik uyarır ve <b>✨ Otomatik Harekele</b> aracıyla eksik harfleri tamamlar.</li>
                <br>
                <li><b style='color:#0284c7;'>2. ⚡ Hızlı Direkt Neural TTS (Çevrimiçi Hazır Ses + 24kHz DSP):</b><br>
                İnternet üzerinden hazır Arapça neural sesleri kullanır. Hem harekeli hem harekesiz metinleri ~1 saniyede okur.</li>
                <br>
                <li><b style='color:#f59e0b;'>3. 🗣️ Coqui XTTS v2 (Alternatif Çok Dilli Motor):</b><br>
                Genel amaçlı çok dilli modeldir. Arapça ses doğallığı Spark-TTS kadar yüksek değildir; yalnızca alternatif amaçlıdır.</li>
            </ul>
        </div>
        """
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa2_html))

        sayfa3_html = """
        <div style='line-height: 1.65; font-size: 11.5pt; padding: 8px;'>
            <h2 style='color:#0284c7; margin-top:0;'>🎙️ Adım 3: Tekli Stüdyo, Yazı Boyutu (+/-) ve 8 Tonlama Profili</h2>
            <p><b>1. Seslendirme Stüdyosu</b> sekmesinde tek bir kelime, cümle veya atasözünü anında sentezleyebilirsiniz:</p>
            <ol>
                <li><b>🔍 Arapça Yazı Boyutu (+ / -):</b> Metin kutusunun üstündeki <b>A+</b> ve <b>A-</b> butonlarıyla harekeli Arapça metni
                göz konforunuza göre büyütebilir veya küçültebilirsiniz.</li>
                <li><b>🎭 8 Akustik Tonlama Profili:</b> <i>Sözlük & Tek Kelime</i>, <i>Akademik Muallim</i>, <i>Babacan Nasihat</i>,
                <i>Canlı Diyalog</i>, <i>Soru Vurgusu</i>, <i>Coşkulu Hitabet</i> ve <i>Dingin Öyküleyici</i> profilleri hız, sıcaklık ve DSP parametrelerini otomatik ayarlar.</li>
                <li><b>✨ Otomatik Harekele Butonu:</b> Harekesiz veya eksik harekeli bir Arapça cümle yapıştırdığınızda
                <b>✨ Otomatik Harekele</b> butonuna basarak tüm kelimeleri eksiksiz harekeleyebilirsiniz.</li>
            </ol>
        </div>
        """
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa3_html))

        sayfa4_html = """
        <div style='line-height: 1.65; font-size: 11.5pt; padding: 8px;'>
            <h2 style='color:#0284c7; margin-top:0;'>📦 Adım 4: Toplu Seslendirme, Kalıcı Oturum ve Termal Koruma</h2>
            <p><b>4. Toplu Seslendirme</b> sekmesi Excel (<code>.xlsx</code>), JSON, CSV ve TXT listelerini güvenle seslendirir:</p>
            <ul>
                <li><b>💾 Kalıcı Oturum Belleği ve Kuyruk Kaydetme:</b> Yüklediğiniz kaynak dosyalar ve tablo düzenlemeleri uygulamayı kapatıp açtığınızda kaybolmaz.
                Harekelenmiş güncel tabloyu <b>💾 Kuyruğu Kaydet</b> butonuyla Excel veya JSON olarak dışa aktarabilirsiniz.</li>
                <li><b>🩺 4 Boyutlu Cızırtı Kalkanı ve Sesleri Denetle:</b> Üretim sırasında cızırtılı veya bozuk sesler otomatik reddedilir.
                <b>🩺 Sesleri Denetle</b> butonuyla mevcut ses klasörlerinizi tarayıp bozuk kayıtları tek tıkla yeniden üretebilirsiniz.</li>
                <li><b>🌡️ GPU Termal Kalkanı ve İşlem Sonu Güç Yönetimi:</b> Uzun listelerde GPU <b>75°C</b>'ye ulaştığında soğutma molası verilir (<b>62°C</b>'de devam eder)
                ve her <b>40 satırda 60 sn</b> dinlendirilir. Alt bardan işlem bitince <b>Bilgisayarı Kapat / Uykuya Al</b> seçebilirsiniz.</li>
            </ul>
        </div>
        """
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa4_html))

        sayfa5_html = """
        <div style='line-height: 1.65; font-size: 11.5pt; padding: 8px;'>
            <h2 style='color:#0284c7; margin-top:0;'>🎭 Adım 5: Çoklu Rol Diyalog (8 Karakter) ve Uzun Metin Stüdyosu</h2>
            <p><b>5. Diyalog & Uzun Metin</b> sekmesi ders kitaplarındaki karşılıklı konuşmaları ve okuma parçalarını üretir:</p>
            <ul>
                <li><b>🎲 8 Sesten Otomatik Rol Ata:</b> Diyalogdaki konuşmacıların isimlerine (Öğretmen, Anne, Baba, Çocuk vb.) ve cinsiyetlerine göre
                çakışmasız ses karakteri dağıtır.</li>
                <li><b>📚 Çoklu Seç & Üret ve Kalıcı Kaynak Hafızası:</b> Yüklediğiniz çoklu diyalog ve metin JSON dosyaları oturum hafızasında saklanır;
                seçtiğiniz gruplar kendi klasörlerinde (<code>cikti_sesler/diyaloglar/dlg_001/</code>) hem satır satır hem de birleşik üretilir.</li>
                <li><b>🔗 İsteğe Bağlı Birleştirme ve Güç Yönetimi:</b> Alt bardaki <b>🔗 Tek Dosyada Birleştir</b> kutusuyla <code>tamami.mp3</code> üretimini yönetebilir,
                uzun çoklu üretimlerin sonunda bilgisayarın otomatik kapanmasını veya uykuya geçmesini sağlayabilirsiniz.</li>
            </ul>
        </div>
        """
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa5_html))

    def _onceki_adim(self) -> None:
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self._buton_durumlarini_guncelle()

    def _sonraki_adim(self) -> None:
        idx = self.stack.currentIndex()
        if idx < self.stack.count() - 1:
            self.stack.setCurrentIndex(idx + 1)
            self._buton_durumlarini_guncelle()

    def _buton_durumlarini_guncelle(self) -> None:
        idx = self.stack.currentIndex()
        toplam = self.stack.count()
        self.lbl_adim_sayac.setText(f"Adım {idx + 1} / {toplam}")
        self.btn_geri.setEnabled(idx > 0)
        self.btn_ileri.setVisible(idx < toplam - 1)
        self.btn_bitir.setVisible(idx == toplam - 1)

    def _turu_tamamla(self) -> None:
        self.config_manager.user_settings["ilk_acilis_turu_gosterildi"] = self.chk_bir_daha_gosterme.isChecked()
        self.config_manager.save_user_settings()
        self.accept()


# ==============================================================================
# 5. KAPSAMLI TANITIM REHBERİ VE KULLANIM KILAVUZU PENCERESİ
# ==============================================================================
class KullanimKilavuzuDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.setWindowTitle("📘 Muallimun AI Ses Stüdyosu Pro — Kapsamlı Tanıtım Rehberi ve Kullanım Kılavuzu")
        self.setMinimumSize(1040, 650)
        self.resize(1140, 720)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.koyu_mu = (tema != "aydinlik")
        self.setStyleSheet(
            studyo_tema_qss_olustur(tema)
            + "\nQTabBar::tab { padding: 7px 11px; font-size: 9.3pt; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        ust = QHBoxLayout()
        lbl = QLabel("📘 MUALLİMUN AI SES STÜDYOSU PRO — KULLANIM KILAVUZU VE TEKNİK REHBER")
        lbl.setStyleSheet("font-size: 12pt; font-weight: bold; color: #0284c7;")
        ust.addWidget(lbl)
        ust.addStretch()

        btn_tur_ac = QPushButton("🎓 5 Adımlı Başlangıç Turunu Aç")
        btn_tur_ac.clicked.connect(self._baslangic_turunu_ac)
        ust.addWidget(btn_tur_ac)

        btn_disa_aktar = QPushButton("🌐 Çevrimiçi Web Kılavuzunu Aç (muallimun.com)")
        btn_disa_aktar.setCursor(Qt.PointingHandCursor)
        btn_disa_aktar.setToolTip("https://muallimun.com/muallimun_ses_studyosu/ adresindeki görsel stüdyo rehberini tarayıcıda açar.")
        btn_disa_aktar.setStyleSheet("background-color: #059669; color: white;")
        btn_disa_aktar.clicked.connect(self._kilavuzu_html_kaydet)
        ust.addWidget(btn_disa_aktar)
        layout.addLayout(ust)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setUsesScrollButtons(False)
        self._sekmeleri_hazirla()
        layout.addWidget(self.tabs, stretch=1)

        alt = QHBoxLayout()
        alt.addWidget(QLabel(f"Sürüm: v{APP_VERSION} • Muallimun Dijital Eğitim Teknolojileri (muallimun.net)"))
        alt.addStretch()
        btn_kapat = QPushButton("Kapat")
        btn_kapat.setFixedWidth(110)
        btn_kapat.clicked.connect(self.accept)
        alt.addWidget(btn_kapat)
        layout.addLayout(alt)

    def _baslangic_turunu_ac(self) -> None:
        dlg = BaslangicTuruDialog(self.config_manager, parent=self)
        dlg.exec()

    def _sekme_ekle(self, baslik: str, ic_html: str) -> None:
        kart_bg = "#111827" if self.koyu_mu else "#f8fafc"
        kart_border = "#1e293b" if self.koyu_mu else "#cbd5e1"
        uyari_bg = "#451a03" if self.koyu_mu else "#fef3c7"
        uyari_fg = "#fde68a" if self.koyu_mu else "#92400e"
        bilgi_bg = "#064e3b" if self.koyu_mu else "#d1fae5"
        bilgi_fg = "#ecfdf5" if self.koyu_mu else "#065f46"

        sarili_html = f"""
        <style>
            body {{ font-family: 'Segoe UI', sans-serif; font-size: 11.5pt; line-height: 1.7; margin: 10px; }}
            h2 {{ color: #0284c7; font-size: 15pt; margin-top: 4px; margin-bottom: 10px; border-bottom: 2px solid {kart_border}; padding-bottom: 6px; }}
            h3 {{ color: #10b981; font-size: 12.5pt; margin-top: 14px; margin-bottom: 6px; }}
            .kart {{ background-color: {kart_bg}; border: 1px solid {kart_border}; border-radius: 8px; padding: 14px 18px; margin-bottom: 14px; }}
            .uyari {{ background-color: {uyari_bg}; color: {uyari_fg}; border: 1px solid #f59e0b; border-radius: 8px; padding: 12px 16px; margin-bottom: 14px; }}
            .ipucu {{ background-color: {bilgi_bg}; color: {bilgi_fg}; border: 1px solid #10b981; border-radius: 8px; padding: 12px 16px; margin-bottom: 14px; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 8px; margin-bottom: 12px; font-size: 11pt; }}
            th {{ background-color: #0284c7; color: #ffffff; padding: 8px 12px; text-align: left; }}
            td {{ border: 1px solid {kart_border}; padding: 8px 12px; }}
            code {{ font-family: Consolas, monospace; font-weight: bold; color: #0284c7; }}
        </style>
        <body>{ic_html}</body>
        """
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        b = QTextBrowser()
        b.setOpenExternalLinks(True)
        b.setHtml(sarili_html)
        v.addWidget(b)
        self.tabs.addTab(w, baslik)

    def _sekmeleri_hazirla(self) -> None:
        self._sekme_ekle(
            "1. 🌟 Genel && Modeller",
            """
            <h2>Muallimun AI Ses Stüdyosu Pro (v1.2.2) Nedir?</h2>
            <div class='kart'>
                <p><b>Muallimun AI Ses Stüdyosu Pro</b>; Arapça ders kitapları, dijital sözlükler, etkileşimli flipbook'lar,
                mobil eğitim uygulamaları ve e-öğrenme portalları için <b>24kHz stüdyo kalitesinde, hareke ve vakıf/vasıl kurallarına duyarlı</b>
                yapay zeka dublaj ve toplu seslendirme üretmek amacıyla geliştirilmiştir.</p>
                <ul>
                    <li><b>💾 Kalıcı Oturum Belleği:</b> 4. ve 5. sekmelere yüklediğiniz kaynak dosyalar, harekelemeler ve mevcut ses durumları uygulama kapatılıp açıldığında korunur.</li>
                    <li><b>🌡️ GPU Termal Kalkanı & Canlı Sıcaklık:</b> Ekran kartı sıcaklığını <code>nvml.dll</code> ile anlık izler; <b>75°C</b>'de soğutma molasına girer, <b>62°C</b>'de devam eder ve her <b>40 satırda 60 sn</b> periyodik dinlendirme uygular.</li>
                    <li><b>🩺 4 Boyutlu Akustik Kalite Kalkanı:</b> Cızırtılı veya konuşma içermeyen bozuk seslerin kaydedilmesini engeller; mevcut sesleri tarayıp onarır.</li>
                </ul>
            </div>

            <div class='uyari'>
                <b>⚠️ KRİTİK KALİTE KURALI (Spark-TTS ve Tam Harekeli Metin Zorunluluğu):</b><br>
                Varsayılan ana motorumuz olan <b>⭐ Spark-TTS (IbrahimSalah/Arabic-TTS-Spark)</b> yalnızca <b>tam harekeli Arapça metinlerle</b>
                eğitilmiştir. Harekesiz veya yarım harekeli bir metin girildiğinde model kelimenin harekelerini tahmin edemez.<br>
                • Metninizde eksik hareke varsa üst bardaki <b>✨ Otomatik Harekele</b> butonuna basarak tüm harfleri eksiksiz harekeleyin,<br>
                • Veya harekesiz metinleri doğrudan okutmak için <b>⚡ Hızlı Direkt Neural TTS</b> motorunu seçin.
            </div>

            <h3>Desteklenen 3 Seslendirme Motoru Karşılaştırması</h3>
            <table>
                <tr>
                    <th width='26%'>Ses Motoru</th>
                    <th width='22%'>Çalışma Ortamı</th>
                    <th width='24%'>Hareke & Klonlama</th>
                    <th>En Uygun Kullanım Senaryosu</th>
                </tr>
                <tr>
                    <td><b>1. ⭐ Spark-TTS (Önerilen Ana Motor)</b></td>
                    <td>Yerel GPU / CPU (Çevrimdışı)</td>
                    <td><b>Tam Harekeli Metin Zorunlu</b> • Birebir Ses Klonlama</td>
                    <td>Harekeli ders kitapları, sözlük kelimeleri, gramer cümleleri, atasözleri ve 8 karakterli diyaloglar.</td>
                </tr>
                <tr>
                    <td><b>2. ⚡ Hızlı Direkt Neural TTS</b></td>
                    <td>Çevrimiçi Servis (0 MB VRAM)</td>
                    <td>Harekeli ve Harekesiz Okur • Hazır Ses Kullanır</td>
                    <td>Harekesiz metinler, hızlı ön-izleme ve ekran kartı olmayan bilgisayarlarda seri üretim.</td>
                </tr>
                <tr>
                    <td><b>3. 🗣️ Coqui XTTS v2</b></td>
                    <td>Yerel GPU / CPU (Çevrimdışı)</td>
                    <td>Alternatif / Deneysel</td>
                    <td>Genel amaçlı 17 dilli modeldir; Arapça mahreç ve hareke kalitesi Spark-TTS kadar yüksek değildir.</td>
                </tr>
            </table>
            """,
        )

        self._sekme_ekle(
            "2. 🕌 Vakıf && Harekeleme",
            """
            <h2>Fasih Arapça Vakıf/Vasıl Motoru, 8 Tonlama Profili ve Otomatik Harekeleme</h2>
            <div class='kart'>
                <h3>1. ✨ 2 Aşamalı Eksiksiz Otomatik Harekeleme (Auto-Tashkeel)</h3>
                <p>Harekesiz veya kısmi harekeli bir Arapça cümle girdiğinizde <b>✨ Otomatik Harekele</b> butonu:</p>
                <ol>
                    <li>Önce <b>Öğrenen Stüdyo Sözlüğü (<code>config/tashkeel_sozluk.json</code>)</b> ve <b>Çevrimiçi Mishkal Neural Tashkeel</b> servisini çalıştırır,</li>
                    <li>Ardından <b>2. Aşama İ'rab Tamamlayıcı</b> ile cümlede harekesiz bırakılan tüm harfleri ve kelime sonlarını
                    (Harf-i Cer sonrası kesra, İnne/Nasb sonrası fetha, Elif-Lam ve Tâ-i Merbûta kuralları) eksiksiz tamamlar.</li>
                </ol>
            </div>

            <div class='kart'>
                <h3>2. 🎭 8 Akustik Tonlama Profili Ses Çıktısını Nasıl Etkiler?</h3>
                <table>
                    <tr>
                        <th width='32%'>Tonlama Profili</th>
                        <th>Akustik ve DSP Etkisi</th>
                    </tr>
                    <tr>
                        <td><b>🔤 Sözlük & Tek Kelime</b></td>
                        <td>Düşük sıcaklık (<code>0.50</code>), dar örnekleme (<code>top_k=22</code>, <code>top_p=0.80</code>) ve net vakıf sükûnu ile mahreç odaklı okur.</td>
                    </tr>
                    <tr>
                        <td><b>🎓 Akademik Muallim</b></td>
                        <td>Tane tane ders anlatım hızı (<code>0.94x</code>) ve dengeli vurgu sağlar.</td>
                    </tr>
                    <tr>
                        <td><b>🌿 Babacan & Hikmetli Nasihat</b></td>
                        <td>Ağırbaşlı tempo (<code>0.89x</code>), bağlaçlardan önce otomatik tefekkür durağı (<code>،</code>) ve sıcak tını uygular.</td>
                    </tr>
                    <tr>
                        <td><b>🎭 Canlı Diyalog / ❓ Soru / ❗ Hitabet</b></td>
                        <td>Soru, ünlem ve karşılıklı konuşmalarda tonlama dinamizmini ve vurguyu artırır.</td>
                    </tr>
                </table>
            </div>
            """,
        )

        self._sekme_ekle(
            "3. 📦 Toplu && Termal Koruma",
            """
            <h2>Toplu Seslendirme, Kalıcı Kuyruk, Termal Koruma ve Güç Yönetimi</h2>
            <div class='ipucu'>
                <b>💾 Kalıcı Oturum Belleği, 🩺 Sesleri Denetle ve 💾 Kuyruğu Kaydet:</b><br>
                • Yüklediğiniz listeler uygulama kapanıp açıldığında <code>config/oturum_durumu.json</code> üzerinden otomatik geri yüklenir.<br>
                • <b>🩺 Sesleri Denetle</b> butonu mevcut ses klasörünü 4 boyutlu akustik analizörle tarar; cızırtılı/bozuk olanları ❌ Hata olarak işaretleyip yeniden üretmenizi sağlar.<br>
                • <b>💾 Kuyruğu Kaydet</b> butonuyla otomatik harekelediğiniz veya düzenlediğiniz tabloyu <code>.xlsx</code> veya <code>.json</code> olarak kaydedebilirsiniz.
            </div>

            <div class='kart'>
                <h3>🌡️ GPU Termal Koruma (75°C / 62°C) ve İşlem Sonu Güç Yönetimi</h3>
                <ul>
                    <li><b>Canlı Sıcaklık Kalkanı ve Periyodik Dinlendirme:</b> Uzun toplu üretimlerde GPU sıcaklığı <b>75°C</b>'ye ulaşırsa üretim otomatik duraklatılır ve kart <b>62°C</b>'ye soğuduğunda devam eder. Ayrıca her <b>40 aktif üretim satırında bir 60 saniye</b> dinlendirme molası verilir (Üst bardaki <b>⚡ GPU Optimize</b> butonundan özelleştirilebilir).</li>
                    <li><b>⚡ İşlem Bitince Otomatik Güç Yönetimi:</b> Alt çubuktaki açılır menüden <b>Bilgisayarı Kapat, Yeniden Başlat, Uykuya Al, Ekranı Kilitle veya Uygulamayı Kapat</b> seçebilirsiniz. İşlem bittiğinde 60 saniyelik iptal edilebilir geri sayım penceresi açılır ve çıktı klasörüne <code>son_uretim_raporu.txt</code> kaydedilir.</li>
                    <li><b>🔗 Grup Cümlelerini Birleştir:</b> 4. sekmede yalnızca tekil satır sesleri üretmek için varsayılan olarak kapalıdır; grup birleştirmesi (<code>tamami.mp3</code>) istediğinizde kutucuğu işaretleyebilirsiniz.</li>
                </ul>
            </div>

            <div class='kart'>
                <h3>Desteklenen Sütun / Alan İsimleri (JSON, CSV ve Excel)</h3>
                <table>
                    <tr>
                        <th>Alan / Sütun Adı</th>
                        <th>Zorunlu mu?</th>
                        <th>Ne İşe Yarar?</th>
                    </tr>
                    <tr>
                        <td><code>arapca</code> (veya <code>metin</code>, <code>kelime</code>)</td>
                        <td>✅ Zorunlu</td>
                        <td>Seslendirilecek Arapça kelime veya cümle.</td>
                    </tr>
                    <tr>
                        <td><code>ses_dosyasi</code> (veya <code>dosya_adi</code>, <code>filename</code>)</td>
                        <td>İsteğe Bağlı</td>
                        <td>Tekil üretimde çıkacak ses dosyasının özel adı (Örn: <code>unite1_kelime05.mp3</code>). Yoksa <code>id</code> kullanılır.</td>
                    </tr>
                    <tr>
                        <td><code>ses_erkek</code> / <code>ses_kadin</code></td>
                        <td>İsteğe Bağlı</td>
                        <td>Çift üretimde (Erkek+Kadın) erkek ve kadın ses dosyalarına verilecek özel dosya adları.</td>
                    </tr>
                    <tr>
                        <td><code>id</code> (veya <code>kod</code>, <code>sira</code>)</td>
                        <td>Önerilir</td>
                        <td>Özel dosya adı belirtilmemişse ses dosyasının kaydedileceği benzersiz kimlik (Örn: <code>cumle_0001</code>).</td>
                    </tr>
                    <tr>
                        <td><code>ses_secimi</code> (veya <code>referans_ses</code>)</td>
                        <td>İsteğe Bağlı</td>
                        <td><code>IKISI</code> (Çift üretim), <code>E1</code>, <code>E2</code>, <code>K1</code>, <code>K2</code>, <code>EC1</code>, <code>EC2</code>, <code>KC1</code>, <code>KC2</code>, <code>DIREKT</code>.</td>
                    </tr>
                </table>
            </div>
            """,
        )

        self._sekme_ekle(
            "4. 🎭 Diyalog && Metin",
            """
            <h2>Çoklu Rol Diyalog (8 Karakter) ve Uzun Metin / Paragraf Stüdyosu</h2>
            <div class='kart'>
                <h3>🎭 A) Çoklu Rol Diyalog Stüdyosu (Kalıcı Kaynak Hafızalı)</h3>
                <ul>
                    <li><b>🎲 8 Sesten Otomatik Rol Ata:</b> Diyalogdaki konuşmacıların adlarını (Öğretmen, Anne, Baba, Ömer, Leyla, Çocuk vb.)
                    ve cinsiyetlerini (<code>E</code> / <code>K</code>) analiz ederek 8 stüdyo karakterinden çakışmasız rol dağıtır.</li>
                    <li><b>📚 Çoklu Seç & Üret ve 🩺 Sesleri Denetle:</b> Yüklediğiniz çoklu diyalog JSON dosyaları uygulama kapanıp açıldığında korunur.
                    Her diyalog kendi klasörü içinde (<code>cikti_sesler/diyaloglar/&lt;diyalog_id&gt;/</code>) hem satır satır hem de isteğe bağlı
                    <code>diyalog_tamami.mp3</code> olarak kaydedilir.</li>
                </ul>
            </div>

            <div class='kart'>
                <h3>📖 B) Uzun Metin / Paragraf Stüdyosu</h3>
                <ul>
                    <li><b>✂️ Harf-i Cer ve Tamlama Korumalı Cümle Bölücü:</b> Uzun Arapça paragrafları satır sonlarını ve noktalama işaretlerini koruyarak
                    doğal cümlelere ayırır; edatları ve izafet tamlamalarını satır sonunda bölmez.</li>
                    <li><b>🔗 Cümleleri Birleştir (<code>tamami.mp3</code>) ve Güç Yönetimi:</b> Alt bardaki onay kutusu işaretli olduğunda,
                    cümle cümle seslendirme biter bitmez cümleler aktif konuşma enerjisi (Gated RMS) dengelenerek tek dosyada birleştirilir.</li>
                </ul>
            </div>
            """,
        )

        self._sekme_ekle(
            "5. 🎚️ DSP && Kalite (QA)",
            """
            <h2>5-Katmanlı 24kHz Stüdyo DSP Mastering ve 4 Boyutlu Akustik Cızırtı Kalkanı</h2>
            <div class='kart'>
                <h3>Sentez Sonrası Uygulanan Akustik Katmanlar</h3>
                <ol>
                    <li><b>Saf Referans Klonlama:</b> Referans sesin doğal nefesleri, vurguları ve konuşma ritmi korunarak BiCodec modeline aktarılır.</li>
                    <li><b>18ms Onset Yumuşatma & Sıfır Fazlı Butterworth HPF:</b> Sesin doğal gövdesini koruyarak dip uğultularını temizler.</li>
                    <li><b>Kenar Dolgulu (Edge-Padded) RMS Gate ve İlk Hece Kalkanı:</b> İlk 50 ms'de ses kaybı yaşatmadan kelime arası tıslamaları süzer.</li>
                    <li><b>Anti-Aliasing Harmonik Sıcaklık (Tanh Drive -> LPF):</b> Tanh doygunluğu Low-Pass filtreden önce uygulanarak üst harmonik cızırtılar süzülür.</li>
                    <li><b>Kosinüs Eğrili Doğal Çıkış (Raised-Cosine Fade-Out) ve FFmpeg True-Peak Limiter (<code>-1.0 dBFS</code>):</b> Son kelimenin kesilmesini ve MP3 kırpılmasını önler.</li>
                </ol>
            </div>

            <div class='ipucu'>
                <b>🩺 4 Boyutlu Akustik Kalite ve Cızırtı Kalkanı Neleri Denetler?</b><br>
                Üretilen her ses diske yazılmadan önce tüm cümle boyunca şu 4 kriterle denetlenir:<br>
                1. <b>İnsan Sesi Harmonik Perdesi (80–420 Hz Voicing):</b> Sesin gerçek insan konuşması içerdiğini doğrular.<br>
                2. <b>Spektral Tıslama Oranı (&gt;5.5 kHz):</b> Yüksek frekanslı beyaz gürültü ve tıslamaları yakalar.<br>
                3. <b>Genel ve Kuyruk Sıfır Geçiş Oranı (ZCR):</b> Cümle sonundaki robotik cızırtıları tespit eder.<br>
                4. <b>Kelime Başına Süre ve Zarf Dinamizmi (CV):</b> Erken kesilen veya uzayan halüsinasyonları reddeder.
            </div>
            """,
        )

        self._sekme_ekle(
            "6. ⌨️ Kısayollar && SSS",
            """
            <h2>Klavye Kısayolları ve Sık Karşılaşılan Sorunların Çözümü</h2>
            <div class='kart'>
                <table>
                    <tr>
                        <th width='28%'>Klavye Kısayolu</th>
                        <th>İşlevi</th>
                    </tr>
                    <tr>
                        <td><b>Ctrl + Enter</b></td>
                        <td>1. Sekmede (Tekli Stüdyo) yazılan Arapça metni anında seslendirir.</td>
                    </tr>
                    <tr>
                        <td><b>Esc (Escape)</b></td>
                        <td>1. Sekmede devam eden tekli seslendirme işlemini güvenli şekilde durdurur.</td>
                    </tr>
                    <tr>
                        <td><b>Ctrl + + / Ctrl + -</b></td>
                        <td>Arapça metin yazı boyutunu büyütür veya küçültür.</td>
                    </tr>
                    <tr>
                        <td><b>F1</b></td>
                        <td>Kapsamlı Kullanım Kılavuzu penceresini açar.</td>
                    </tr>
                </table>
            </div>

            <div class='kart'>
                <h3>Sık Sorulan Sorular (SSS)</h3>
                <ul>
                    <li><b>Soru: Uzun toplu üretimlerde ekran kartımın aşırı ısınmasını nasıl önlerim?</b><br>
                    <b>Cevap:</b> Üst bardaki <b>⚡ GPU Optimize</b> penceresinde yer alan <b>🛡️ GPU Sıcaklık Kalkanı ve Periyodik Dinlendirme</b> özelliği varsayılan olarak açıktır (75°C'de duraklatır, 62°C'de devam eder ve her 40 satırda 60 sn dinlendirir).</li>
                    <li><b>Soru: Toplu üretim sürerken diğer sekmelerde gezinebilir miyim?</b><br>
                    <b>Cevap:</b> Evet! Toplu üretim sürerken sekmeler arasında gezinebilir, kılavuzu okuyabilir ve tamamlanan sesleri dinleyebilirsiniz; çakışmayı önlemek için yalnızca diğer sekmelerdeki sentez başlatma butonları geçici olarak kilitlenir.</li>
                    <li><b>Soru: Önceden üretilmiş bir klasördeki cızırtılı veya bozuk sesleri nasıl bulabilirim?</b><br>
                    <b>Cevap:</b> 4. veya 5. sekmedeki <b>🩺 Sesleri Denetle</b> butonuna tıklayın; uygulama tüm mevcut sesleri tarayıp bozuk olanları ❌ Hata olarak işaretler ve tek tıkla yeniden üretmenizi sağlar.</li>
                </ul>
            </div>
            """,
        )

    def _kilavuzu_html_kaydet(self) -> None:
        QDesktopServices.openUrl(QUrl("https://muallimun.com/muallimun_ses_studyosu/"))


# ==============================================================================
# 6. GITHUB YENİ VERSİYON VE GÜNCELLEME KONTROLÜ (ARKA PLAN QTHREAD + DİYALOG)
# ==============================================================================
def _surum_tuple_cevir(surum_str: str) -> Tuple[int, ...]:
    rakamlar = re.findall(r"\d+", str(surum_str or "0.0.0"))
    return tuple(int(x) for x in rakamlar[:4]) if rakamlar else (0, 0, 0)

class GitHubGuncellemeKontrolWorker(QThread):
    sonuc_sinyali = Signal(bool, dict)

    def __init__(self, github_repo: str = VARSAYILAN_GITHUB_REPO, mevcut_surum: str = APP_VERSION):
        super().__init__()
        self.github_repo = str(github_repo or VARSAYILAN_GITHUB_REPO).strip().strip("/")
        self.mevcut_surum = mevcut_surum

    def run(self) -> None:
        headers = {
            "User-Agent": f"MuallimunStudyoPro/{self.mevcut_surum}",
            "Accept": "application/vnd.github.v3+json",
        }
        raw_url = f"https://raw.githubusercontent.com/{self.github_repo}/main/version.json"
        api_url = f"https://api.github.com/repos/{self.github_repo}/releases/latest"

        try:
            req = urllib.request.Request(raw_url, headers=headers)
            with urllib.request.urlopen(req, timeout=6) as resp:
                veri = json.loads(resp.read().decode("utf-8"))
                uzak_surum = str(veri.get("version", self.mevcut_surum)).lstrip("vV")
                yeni_var = _surum_tuple_cevir(uzak_surum) > _surum_tuple_cevir(self.mevcut_surum)
                self.sonuc_sinyali.emit(True, {
                    "yeni_surum_var": yeni_var,
                    "mevcut_surum": self.mevcut_surum,
                    "uzak_surum": uzak_surum,
                    "yayin_notlari": str(veri.get("notes", "")),
                    "indir_url": str(veri.get("download_url", f"https://github.com/{self.github_repo}/releases")),
                })
                return
        except Exception:
            pass

        try:
            req2 = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req2, timeout=6) as resp2:
                veri2 = json.loads(resp2.read().decode("utf-8"))
                uzak_surum = str(veri2.get("tag_name", self.mevcut_surum)).lstrip("vV")
                yeni_var = _surum_tuple_cevir(uzak_surum) > _surum_tuple_cevir(self.mevcut_surum)
                self.sonuc_sinyali.emit(True, {
                    "yeni_surum_var": yeni_var,
                    "mevcut_surum": self.mevcut_surum,
                    "uzak_surum": uzak_surum,
                    "yayin_notlari": str(veri2.get("body", "")),
                    "indir_url": str(veri2.get("html_url", f"https://github.com/{self.github_repo}/releases")),
                })
        except Exception as e:
            self.sonuc_sinyali.emit(False, {
                "hata": str(e),
                "mevcut_surum": self.mevcut_surum,
                "indir_url": f"https://github.com/{self.github_repo}",
            })


class GuncellemeKontrolDialog(QDialog):
    def __init__(
        self,
        config_manager: ConfigManager,
        otomatik_bildirim_mi: bool = False,
        bilgisiz_bilgi: Optional[Dict[str, Any]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.config_manager = config_manager
        self.worker: Optional[GitHubGuncellemeKontrolWorker] = None
        repo_varsayilan = self.config_manager.user_settings.get("github_repo", VARSAYILAN_GITHUB_REPO)
        self.indir_url = f"https://github.com/{repo_varsayilan}"

        self.setWindowTitle("🔄 GitHub Sürüm ve Güncelleme Kontrolü")
        self.setMinimumSize(620, 380)
        self.resize(660, 420)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        lbl_ust = QLabel(f"📦 Mevcut Uygulama Sürümü: <b>v{APP_VERSION}</b>")
        lbl_ust.setStyleSheet("font-size: 11pt; color: #10b981;")
        layout.addWidget(lbl_ust)

        repo_bar = QHBoxLayout()
        repo_bar.addWidget(QLabel("GitHub Deposu:"))
        self.edt_repo = QLineEdit(repo_varsayilan)
        repo_bar.addWidget(self.edt_repo, stretch=1)

        self.btn_denetle = QPushButton("🔍 Şimdi Kontrol Et")
        self.btn_denetle.setStyleSheet("background-color: #0284c7; color: white;")
        self.btn_denetle.clicked.connect(self.guncelleme_sorgula)
        repo_bar.addWidget(self.btn_denetle)
        layout.addLayout(repo_bar)

        self.lbl_durum = QLabel("⏳ Sürüm durumu sorgulanmaya hazır.")
        self.lbl_durum.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(self.lbl_durum)

        self.txt_notlar = QTextBrowser()
        self.txt_notlar.setPlaceholderText("Yeni sürüm değişiklik notları (Changelog) burada görüntülenir...")
        layout.addWidget(self.txt_notlar, stretch=1)

        alt_bar = QHBoxLayout()
        self.chk_oto_kontrol = QCheckBox("Uygulama açılışında yeni sürümü otomatik kontrol et")
        self.chk_oto_kontrol.setChecked(bool(self.config_manager.user_settings.get("otomatik_guncelleme_kontrolu", True)))
        self.chk_oto_kontrol.toggled.connect(self._oto_ayar_kaydet)
        alt_bar.addWidget(self.chk_oto_kontrol)
        alt_bar.addStretch()

        self.btn_github_ac = QPushButton("🌐 GitHub Sayfasını / İndirmeyi Aç")
        self.btn_github_ac.setStyleSheet("background-color: #059669; color: white; padding: 6px 14px;")
        self.btn_github_ac.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.indir_url)))
        alt_bar.addWidget(self.btn_github_ac)

        btn_kapat = QPushButton("Kapat")
        btn_kapat.clicked.connect(self.accept)
        alt_bar.addWidget(btn_kapat)
        layout.addLayout(alt_bar)

        if bilgisiz_bilgi is not None:
            self._sonuc_goster(True, bilgisiz_bilgi)
        elif not otomatik_bildirim_mi:
            self.guncelleme_sorgula()

    def _isciyi_bekle(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.quit()
            self.worker.wait(1500)

    def reject(self) -> None:
        self._isciyi_bekle()
        super().reject()

    def accept(self) -> None:
        self._isciyi_bekle()
        super().accept()

    def closeEvent(self, event) -> None:
        self._isciyi_bekle()
        super().closeEvent(event)

    def _oto_ayar_kaydet(self, aktif: bool) -> None:
        self.config_manager.user_settings["otomatik_guncelleme_kontrolu"] = aktif
        self.config_manager.save_user_settings()

    def guncelleme_sorgula(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        repo = self.edt_repo.text().strip() or VARSAYILAN_GITHUB_REPO
        self.config_manager.user_settings["github_repo"] = repo
        self.config_manager.save_user_settings()

        self.btn_denetle.setEnabled(False)
        self.lbl_durum.setText("⏳ GitHub üzerinden yeni sürüm kontrol ediliyor...")
        self.worker = GitHubGuncellemeKontrolWorker(github_repo=repo, mevcut_surum=APP_VERSION)
        self.worker.sonuc_sinyali.connect(self._sonuc_goster)
        self.worker.start()

    def _sonuc_goster(self, basarili: bool, bilgi: Dict[str, Any]) -> None:
        self.btn_denetle.setEnabled(True)
        self.indir_url = str(bilgi.get("indir_url", self.indir_url))

        if not basarili:
            self.lbl_durum.setText("ℹ️ GitHub deposuna şu an ulaşılamadı veya henüz sürüm (Release) yayınlanmadı.")
            self.txt_notlar.setHtml(
                f"<p>GitHub deponuz (<code>{self.edt_repo.text().strip()}</code>) yayına alındığında ve kök dizine "
                f"<code>version.json</code> eklendiğinde yeni sürümler otomatik olarak burada görünecektir.</p>"
            )
            return

        uzak = bilgi.get("uzak_surum", APP_VERSION)
        notlar = bilgi.get("yayin_notlari") or "Değişiklik notu belirtilmemiş."
        if bilgi.get("yeni_surum_var"):
            self.lbl_durum.setText(f"🎉 Yeni Sürüm Mevcut: v{uzak} (Mevcut: v{APP_VERSION})")
            self.lbl_durum.setStyleSheet("color: #10b981; font-weight: bold; font-size: 10.5pt;")
            self.txt_notlar.setHtml(f"<h3>🚀 v{uzak} Yenilikleri:</h3><pre style='white-space:pre-wrap;'>{notlar}</pre>")
        else:
            self.lbl_durum.setText(f"✅ Uygulamanız Güncel! (v{APP_VERSION})")
            self.txt_notlar.setHtml(f"<p>En güncel sürümü (<b>v{APP_VERSION}</b>) kullanıyorsunuz.</p><pre>{notlar}</pre>")
