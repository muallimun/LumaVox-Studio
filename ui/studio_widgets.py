#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Reusable Studio Widgets, Waveform Visualizer, GPU Dialog & Single Worker
"""
from core.i18n import tr, tr_raw
from ui.i18n_bridge import on_language_changed, _lv_translate_combo_or_cell_text

import io
import os
import re
import sys
import uuid
import math
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

import numpy as np
import soundfile as sf

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl
from PySide6.QtGui import (
    QFont,
    QColor,
    QPainter,
    QPen,
    QDesktopServices,
    QCloseEvent,
    QKeySequence,
    QShortcut,
    QGuiApplication,
)
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QCheckBox,
    QTextEdit,
    QLineEdit,
    QSpinBox,
    QDoubleSpinBox,
    QTabWidget,
    QGroupBox,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QProgressBar,
    QMessageBox,
    QFrame,
    QSplitter,
    QRadioButton,
    QButtonGroup,
)

from core.config_manager import ConfigManager, PROJECT_ROOT
from core.studyo_motoru import (
    MuallimunStudyoSesMotoru,
    CancelToken,
    DONANIM_PROFILLERI,
    REF_CACHE_DIR,
    REF_METIN_1,
    arapca_akustik_metin_hazirla,
    gpu_vram_durumu_getir,
    gpu_sicakligi_oku,
    gpu_bellegini_optimize_et,
    referans_sesi_on_temizle,
    _ses_dosyasini_guvenli_oku_np,
    itu_bs1770_lufs_olc,
)
from core.batch_worker import (
    DUYGU_TONU_PROFILLERI,
    duygu_ve_tonlama_hesapla,
    duygu_ve_tonlama_detayli_hesapla,
    guvenli_kimlik_temizle,
    guvenli_hedef_yol_cozumle,
)
from ui.setup_wizard import SetupWizardDialog
from ui.studyo_sekmeler_b import TopluSeslendirmeSekmesi, DiyalogUzunMetinSekmesi
from ui.rehber_ve_guncelleyici import (
    APP_VERSION,
    VARSAYILAN_GITHUB_REPO,
    studyo_tema_qss_olustur,
    arapca_hareke_analizi_yap,
    ArapcaHarekelemeMotoru,
    HarekeUyariVeOnayDialog,
    oturumda_hareke_uyarisi_aktif_mi,
    oturum_arapca_font_boyutu_getir,
    oturum_arapca_font_boyutu_ayarla,
    profesyonel_arapca_font_ailesi_bul,
    profesyonel_arapca_font_olustur,
    DSP_VE_PRESET_PARAMETRE_REHBERI,
    ParametreBilgiDialog,
    BaslangicTuruDialog,
    KullanimKilavuzuDialog,
    GuncellemeKontrolDialog,
    GitHubGuncellemeKontrolWorker,
)

def _kompakt_kutu_ayarla(cmb: QComboBox, min_genislik: int = 120) -> None:
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cmb.setMinimumContentsLength(10)
    cmb.setMinimumWidth(min_genislik)
    if cmb.view() is not None:
        cmb.view().setMinimumWidth(max(320, min_genislik + 90))


# ==============================================================================
# 1. ÇAKIŞMASIZ STÜDYO SES OYNATICI (WAV & MP3 DESTEKLİ, DOSYA KİLİDİ KORUMALI)
# ==============================================================================
class GarantiliStudyoSesOynatici:
    def __init__(self) -> None:
        self.aktif_dosya: str = ""
        self._son_gecici_wav: Optional[Path] = None

    def cal(self, dosya_yolu: str) -> Tuple[bool, str]:
        if not dosya_yolu or not os.path.exists(dosya_yolu):
            return False, tr("phase3.audio_file_not_found")

        self.durdur()
        try:
            REF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            gecici_wav = REF_CACHE_DIR / f"_play_{uuid.uuid4().hex[:8]}.wav"

            veri = _ses_dosyasini_guvenli_oku_np(dosya_yolu, hedef_sr=24000)
            if veri.size < 100:
                return False, tr("phase3.audio_file_empty")
            sf.write(str(gecici_wav), veri, 24000, subtype="PCM_16")
            self._son_gecici_wav = gecici_wav
            self.aktif_dosya = dosya_yolu

            if sys.platform == "win32":
                import winsound
                winsound.PlaySound(str(gecici_wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
                return True, tr("phase3.playing_file", name=os.path.basename(dosya_yolu))
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(dosya_yolu).resolve())))
                return True, tr("phase3.opened_file", name=os.path.basename(dosya_yolu))
        except Exception as e:
            return False, tr("phase3.playback_error", error=str(e))

    def durdur(self) -> None:
        if sys.platform == "win32":
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        if self._son_gecici_wav and self._son_gecici_wav.exists():
            try:
                self._son_gecici_wav.unlink()
            except OSError:
                pass
        self._son_gecici_wav = None
        self.aktif_dosya = ""


# ==============================================================================
# 2. GERÇEK TEKNİK SES KONTROLÜ (QA) VE 24kHz DALGA FORMU GÖSTERGESİ
# ==============================================================================
class StudyoWaveformWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(88)
        self.setMaximumHeight(115)
        self.ornekler: Optional[np.ndarray] = None
        self.dosya_adi: str = ""
        self._son_yuklenen_yol: str = ""
        self._son_kelime_sayisi: int = 1
        on_language_changed(self, self._dil_degisti_yenile)
        self._qa_idle_key: str = 'auto.waveform_d54b8f9ee5'
        self.qa_metni: str = tr(self._qa_idle_key)
        self.qa_durum: str = "beklemede"
        self.koyu_tema: bool = True
        self.setToolTip(
            tr('auto.studio_widgets_32c379a86e')
        )

    def tema_ayarla(self, koyu_mu: bool) -> None:
        self.koyu_tema = koyu_mu
        self.update()

    def _dil_degisti_yenile(self) -> None:
        if self._son_yuklenen_yol and os.path.exists(self._son_yuklenen_yol):
            self.ses_dosyasini_yukle(self._son_yuklenen_yol, kelime_sayisi=self._son_kelime_sayisi)
        else:
            self.qa_metni = tr(self._qa_idle_key)
            self.update()

    def temizle(self) -> None:
        self._son_yuklenen_yol = ""
        self.ornekler = None
        self.dosya_adi = ""
        self._qa_idle_key = 'auto.waveform_81deb770ac'
        self.qa_metni = tr(self._qa_idle_key)
        self.qa_durum = "beklemede"
        self.update()

    def ses_dosyasini_yukle(self, dosya_yolu: str, kelime_sayisi: int = 1) -> bool:
        if not dosya_yolu or not os.path.exists(dosya_yolu):
            self.temizle()
            return False
        try:
            veri = _ses_dosyasini_guvenli_oku_np(dosya_yolu, hedef_sr=24000)
            sr = 24000
            if veri.size < 200 or not np.all(np.isfinite(veri)):
                self.ornekler = None
                self.qa_durum = "uyari"
                self.qa_metni = tr('auto.waveform_56259985bc')
                self.update()
                return False

            sure_sn = float(veri.size) / float(sr)
            tepe = float(np.max(np.abs(veri)))
            rms = float(np.sqrt(np.mean(veri ** 2) + 1e-12))

            tepe_db = 20.0 * math.log10(max(1e-6, tepe))
            rms_db = 20.0 * math.log10(max(1e-6, rms))
            k_sayisi = max(1, int(kelime_sayisi))

            dilim_sayisi = 140
            adim = max(1, veri.size // dilim_sayisi)
            dilimler = [
                float(np.max(np.abs(veri[i : i + adim])))
                for i in range(0, min(veri.size, dilim_sayisi * adim), adim)
            ]
            self.ornekler = np.asarray(dilimler, dtype=np.float32)
            self.dosya_adi = os.path.basename(dosya_yolu)
            self._son_yuklenen_yol = str(dosya_yolu)
            self._son_kelime_sayisi = k_sayisi

            uyarilar = []
            if rms_db < -44.0 or tepe_db < -30.0:
                uyarilar.append(tr('auto.waveform_ee859ed73a'))
            if sure_sn < 0.16 or (k_sayisi > 1 and (sure_sn / float(k_sayisi)) < 0.09):
                uyarilar.append(tr('auto.waveform_80d4501500'))
            if tepe > 0.995:
                uyarilar.append(tr('auto.waveform_ff7fd53e14'))

            if not uyarilar:
                self.qa_durum = "uygun"
                _lufs_db = itu_bs1770_lufs_olc(veri, sample_rate=sr)
                _uz = Path(str(dosya_yolu)).suffix.lower()
                if _uz == ".wav":
                    try:
                        _st = str(sf.info(str(dosya_yolu)).subtype or "PCM_16").upper()
                        _fmt_etk = {"PCM_16": "16-bit", "PCM_24": "24-bit", "FLOAT": "32-bit Float"}.get(_st, _st)
                    except Exception:
                        _fmt_etk = "WAV"
                else:
                    _fmt_etk = _uz.lstrip(".").upper() or "AUDIO"
                self.qa_metni = tr(
                    "faza.waveform_qa_ok_lufs",
                    dur=sure_sn, lufs=_lufs_db, peak=tepe_db, fmt=_fmt_etk,
                )
            else:
                self.qa_durum = "uyari"
                self.qa_metni = tr(
                    "phase3.waveform_qa_warn",
                    warns=", ".join(uyarilar), dur=sure_sn, rms=rms_db, peak=tepe_db,
                )

            self.update()
            return self.qa_durum == "uygun"
        except Exception as e:
            self.ornekler = None
            self.qa_durum = "uyari"
            self.qa_metni = tr('auto.waveform_8168ffc32b', v0=e)
            self.update()
            return False

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        bg = QColor("#060911") if self.koyu_tema else QColor("#f8fafc")
        border = QColor("#1e293b") if self.koyu_tema else QColor("#cbd5e1")
        painter.fillRect(0, 0, w, h, bg)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(1, 1, w - 2, h - 2, 6, 6)

        orta_y = int(h * 0.48)
        cizgi_renk = QColor("#1e293b") if self.koyu_tema else QColor("#cbd5e1")
        painter.setPen(QPen(cizgi_renk, 1, Qt.DashLine))
        painter.drawLine(10, orta_y, w - 10, orta_y)

        if self.ornekler is not None and self.ornekler.size > 0:
            if self.dosya_adi:
                painter.setPen(QColor("#38bdf8") if self.koyu_tema else QColor("#0284c7"))
                painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
                painter.drawText(12, 16, f"🎵 {self.dosya_adi}")

            n = len(self.ornekler)
            kullanilabilir_w = max(50, w - 24)
            adim_x = kullanilabilir_w / float(max(1, n))
            cubuk_w = max(2.0, adim_x * 0.65)
            maks_yukseklik = (h * 0.52) * 0.5

            dalga_renk = (
                (QColor("#10b981") if self.koyu_tema else QColor("#059669"))
                if self.qa_durum == "uygun"
                else QColor("#f59e0b")
            )
            painter.setPen(Qt.NoPen)
            painter.setBrush(dalga_renk)

            for i, val in enumerate(self.ornekler):
                x = 12 + i * adim_x
                oran = max(0.03, min(1.0, float(val)))
                ari_yuk = max(2.0, oran * maks_yukseklik * 2.0)
                painter.drawRoundedRect(int(x), int(orta_y - ari_yuk / 2), int(cubuk_w), int(ari_yuk), 1, 1)

        if self.qa_durum == "uygun":
            metin_renk = QColor("#10b981") if self.koyu_tema else QColor("#047857")
        elif self.qa_durum == "uyari":
            metin_renk = QColor("#f59e0b") if self.koyu_tema else QColor("#b45309")
        else:
            metin_renk = QColor("#64748b")

        painter.setPen(metin_renk)
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        from core.i18n import i18n as _lv_i18n
        from PySide6.QtCore import QRect
        cizilecek_metin = tr(getattr(self, "_qa_idle_key", "")) if self.qa_durum == "beklemede" else self.qa_metni
        hiza = (Qt.AlignRight if _lv_i18n.is_rtl() else Qt.AlignLeft) | Qt.AlignVCenter
        painter.drawText(QRect(12, max(0, h - 24), max(40, w - 24), 20), hiza, cizilecek_metin)


# ==============================================================================
# 3. GPU OPTİMİZASYON VE 4 KADEMELİ DONANIM SEÇİM PENCERESİ
# ==============================================================================
class GpuKademeSecimDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, studyo_motor: Optional[MuallimunStudyoSesMotoru], parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.studyo_motor = studyo_motor
        self.setWindowTitle(tr('auto.studio_widgets_3fd1519231'))
        self.setMinimumSize(720, 560)
        self.resize(820, 620)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        bilgi = gpu_vram_durumu_getir()
        anlik_c = gpu_sicakligi_oku()
        sicaklik_metni = f"  |  {tr('phase3.gpu_live_temp', temp=anlik_c)}" if anlik_c is not None else ""
        lbl_ust = QLabel(
            tr('auto.studio_widgets_e7e9ceee7f', v0=bilgi['cihaz_adi'], v1=sicaklik_metni, v2=bilgi['kullanilan_gb'], v3=bilgi.get('bos_gb', 0), v4=bilgi['toplam_gb'])
        )
        lbl_ust.setStyleSheet("font-size: 10pt; color: #10b981;")
        layout.addWidget(lbl_ust)

        aciklama = QLabel(
            tr('auto.studio_widgets_252c741b5e')
        )
        aciklama.setWordWrap(True)
        layout.addWidget(aciklama)

        lbl_nv = QLabel(tr('phase3.gpu_dialog_nvidia_note'))
        lbl_nv.setWordWrap(True)
        lbl_nv.setStyleSheet(
            'background-color: #0f172a; color: #38bdf8; border: 1px solid #0284c7; '
            'border-radius: 6px; padding: 6px 10px; font-size: 8.6pt;'
        )
        layout.addWidget(lbl_nv)

        self.radio_grup = QButtonGroup(self)
        mevcut_secim = self.config_manager.user_settings.get("zorunlu_donanim_kademesi", "OTOMATIK")

        _onerilen_ad = tr(f"hw_tier.{bilgi['profil_detay']['kod']}.title", str(bilgi['profil_detay']['ad']))
        secenekler = [
            (
                "OTOMATIK",
                tr('phase3.gpu_auto_tier_title', tier=_onerilen_ad),
                tr('phase3.gpu_auto_tier_desc'),
            )
        ]
        for kod, p in DONANIM_PROFILLERI.items():
            _p_ad = tr(f"hw_tier.{kod}.title", str(p['ad']))
            _p_acik = tr(f"hw_tier.{kod}.desc", str(p['aciklama']))
            secenekler.append((kod, _p_ad, _p_acik))

        for idx, (kod, baslik, detay) in enumerate(secenekler):
            _koyu_g = (tema != "aydinlik")
            _kart_bg = "#0f172a" if _koyu_g else "#ffffff"
            _kart_brd = "#334155" if _koyu_g else "#cbd5e1"
            _detay_fg = "#94a3b8" if _koyu_g else "#475569"
            kutu = QFrame()
            kutu.setObjectName("gpuKademeKart")
            kutu.setStyleSheet(
                f"QFrame#gpuKademeKart {{ background-color: {_kart_bg}; border: 1px solid {_kart_brd}; border-radius: 6px; padding: 3px; }}"
            )
            kv = QVBoxLayout(kutu)
            kv.setContentsMargins(8, 4, 8, 4)
            kv.setSpacing(2)

            rb = QRadioButton(baslik)
            rb.setProperty("kademe_kodu", kod)
            rb.setStyleSheet("background: transparent; border: none; font-weight: bold;")
            if kod == mevcut_secim:
                rb.setChecked(True)
            self.radio_grup.addButton(rb, idx)
            kv.addWidget(rb)

            lbl_d = QLabel(f"   ℹ️ {detay}")
            lbl_d.setWordWrap(True)
            lbl_d.setStyleSheet(f"background: transparent; border: none; font-size: 8.4pt; color: {_detay_fg};")
            kv.addWidget(lbl_d)
            layout.addWidget(kutu)

        # 2. UZUN SÜRELİ TOPLU ÜRETİMLER İÇİN GPU TERMAL KORUMA VE DİNLENDİRME KUTUSU
        termal_ayar = self.config_manager.termal_ayarlari_getir()
        termal_grup = QGroupBox(tr('auto.studio_widgets_98e3fdfec3'))
        t_v = QVBoxLayout(termal_grup)
        t_v.setContentsMargins(10, 8, 10, 8)
        t_v.setSpacing(6)

        self.chk_termal_aktif = QCheckBox(
            tr('auto.studio_widgets_461cf3d181')
        )
        self.chk_termal_aktif.setChecked(bool(termal_ayar.get("aktif", True)))
        self.chk_termal_aktif.setStyleSheet("font-weight: bold; color: #10b981;")
        t_v.addWidget(self.chk_termal_aktif)

        t_grid = QGridLayout()
        t_grid.setSpacing(8)

        t_grid.addWidget(QLabel(tr('auto.studio_widgets_6c6d83316e')), 0, 0)
        self.spn_duraklat_c = QSpinBox()
        self.spn_duraklat_c.setRange(65, 88)
        self.spn_duraklat_c.setValue(int(termal_ayar.get("duraklat_derece", 75)))
        self.spn_duraklat_c.setSuffix(" °C")
        self.spn_duraklat_c.setToolTip(tr('auto.studio_widgets_117c635b00'))
        t_grid.addWidget(self.spn_duraklat_c, 0, 1)

        t_grid.addWidget(QLabel(tr('auto.studio_widgets_8bb29fec4d')), 0, 2)
        self.spn_devam_c = QSpinBox()
        self.spn_devam_c.setRange(50, 75)
        self.spn_devam_c.setValue(int(termal_ayar.get("devam_derece", 62)))
        self.spn_devam_c.setSuffix(" °C")
        self.spn_devam_c.setToolTip(tr('auto.studio_widgets_e70250b289'))
        t_grid.addWidget(self.spn_devam_c, 0, 3)

        t_grid.addWidget(QLabel(tr('auto.studio_widgets_aa5f7c61e1')), 1, 0)
        self.spn_mola_satir = QSpinBox()
        self.spn_mola_satir.setRange(0, 500)
        self.spn_mola_satir.setSingleStep(10)
        self.spn_mola_satir.setValue(int(termal_ayar.get("mola_satir_araligi", 40)))
        self.spn_mola_satir.setSuffix(tr("phase3.gpu_every_n_rows_suffix"))
        self.spn_mola_satir.setToolTip(tr('auto.studio_widgets_fd410d770d'))
        t_grid.addWidget(self.spn_mola_satir, 1, 1)

        t_grid.addWidget(QLabel(tr('auto.studio_widgets_fc13c42c87')), 1, 2)
        self.spn_mola_sn = QSpinBox()
        self.spn_mola_sn.setRange(5, 600)
        self.spn_mola_sn.setSingleStep(10)
        self.spn_mola_sn.setValue(int(termal_ayar.get("mola_suresi_sn", 60)))
        self.spn_mola_sn.setSuffix(tr("phase3.gpu_seconds_suffix"))
        self.spn_mola_sn.setToolTip(tr('auto.studio_widgets_fb2679b985'))
        t_grid.addWidget(self.spn_mola_sn, 1, 3)

        t_v.addLayout(t_grid)
        layout.addWidget(termal_grup)

        alt = QHBoxLayout()
        alt.setSpacing(8)
        btn_pasif_bosalt = QPushButton(tr('auto.studio_widgets_f75614d555'))
        btn_pasif_bosalt.setMinimumWidth(205)
        btn_pasif_bosalt.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 12px; font-weight: bold;")
        btn_pasif_bosalt.clicked.connect(self._vram_simdi_temizle)
        alt.addWidget(btn_pasif_bosalt)

        btn_varsayilan_termal = QPushButton(tr('auto.studio_widgets_ac9427c45c'))
        btn_varsayilan_termal.setMinimumWidth(235)
        btn_varsayilan_termal.setToolTip(tr('auto.studio_widgets_ee6da6d8f8'))
        btn_varsayilan_termal.clicked.connect(self._termal_varsayilan_yukle)
        alt.addWidget(btn_varsayilan_termal)
        alt.addStretch()

        btn_kaydet = QPushButton(tr('auto.studio_widgets_736a40b44f'))
        btn_kaydet.setMinimumWidth(250)
        btn_kaydet.setStyleSheet("background-color: #059669; color: white; padding: 6px 14px; font-weight: bold;")
        btn_kaydet.clicked.connect(self._uygula_ve_kapat)
        alt.addWidget(btn_kaydet)

        btn_iptal = QPushButton(tr('common.cancel'))
        btn_iptal.setMinimumWidth(75)
        btn_iptal.clicked.connect(self.reject)
        alt.addWidget(btn_iptal)
        layout.addLayout(alt)

    def _termal_varsayilan_yukle(self) -> None:
        self.chk_termal_aktif.setChecked(True)
        self.spn_duraklat_c.setValue(75)
        self.spn_devam_c.setValue(62)
        self.spn_mola_satir.setValue(40)
        self.spn_mola_sn.setValue(60)

    def _vram_simdi_temizle(self) -> None:
        if self.studyo_motor is not None:
            self.studyo_motor.bosalt(sadece_pasif_modelleri=True)
        gpu_bellegini_optimize_et(self.studyo_motor)
        QMessageBox.information(self, tr('auto.studio_widgets_5e1568c85e'), tr('auto.studio_widgets_f3b240c8d4'))

    def _uygula_ve_kapat(self) -> None:
        secili_btn = self.radio_grup.checkedButton()
        secilen_kod = secili_btn.property("kademe_kodu") if secili_btn else "OTOMATIK"
        duraklat_c = int(self.spn_duraklat_c.value())
        devam_c = min(duraklat_c - 5, int(self.spn_devam_c.value()))

        self.config_manager.user_settings["zorunlu_donanim_kademesi"] = secilen_kod
        self.config_manager.user_settings["termal_koruma_aktif"] = self.chk_termal_aktif.isChecked()
        self.config_manager.user_settings["termal_duraklat_derece"] = duraklat_c
        self.config_manager.user_settings["termal_devam_derece"] = devam_c
        self.config_manager.user_settings["termal_mola_satir_araligi"] = int(self.spn_mola_satir.value())
        self.config_manager.user_settings["termal_mola_suresi_sn"] = int(self.spn_mola_sn.value())
        self.config_manager.save_user_settings()

        gpu_bellegini_optimize_et(
            studyo_motor=self.studyo_motor,
            zorunlu_kademe_kodu=None if secilen_kod == "OTOMATIK" else secilen_kod,
        )
        self.accept()


# ==============================================================================
# 4. DETAYLI ÖZEL REFERANS SES EKLEME PENCERESİ
# (Sahte REF_METIN_1 Ataması Kaldırıldı — Boş Bırakılırsa Saf Akustik Klonlama Çalışır)
# ==============================================================================
class OzelReferansSesEkleDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, ses_oynatici: GarantiliStudyoSesOynatici, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.ses_oynatici = ses_oynatici
        self.eklenen_kayit: Optional[Dict[str, Any]] = None

        self.setWindowTitle(tr('auto.studio_widgets_421292f115'))
        self.setMinimumSize(660, 440)
        self.resize(700, 470)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        aciklama = QLabel(
            tr('auto.studio_widgets_2978257342')
        )
        aciklama.setWordWrap(True)
        layout.addWidget(aciklama)

        dosya_bar = QHBoxLayout()
        dosya_bar.addWidget(QLabel(tr('auto.studio_widgets_950c523256')))
        self.edt_dosya_yolu = QLineEdit()
        self.edt_dosya_yolu.setPlaceholderText(tr('auto.studio_widgets_82faf03d49'))
        dosya_bar.addWidget(self.edt_dosya_yolu, stretch=1)

        btn_gozat = QPushButton(tr('auto.studio_widgets_6b39024c97'))
        btn_gozat.setStyleSheet("background-color: #0284c7; color: white;")
        btn_gozat.clicked.connect(self._dosya_sec)
        dosya_bar.addWidget(btn_gozat)

        btn_dinle = QPushButton(tr('batch.dinle'))
        btn_dinle.clicked.connect(self._secili_dosyayi_dinle)
        dosya_bar.addWidget(btn_dinle)
        layout.addLayout(dosya_bar)

        form_grid = QGridLayout()
        form_grid.setSpacing(8)

        form_grid.addWidget(QLabel(tr('auto.studio_widgets_c97270563a')), 0, 0)
        self.edt_karakter_adi = QLineEdit()
        self.edt_karakter_adi.setPlaceholderText(tr('auto.studio_widgets_4e88d6148c'))
        form_grid.addWidget(self.edt_karakter_adi, 0, 1)

        form_grid.addWidget(QLabel(tr("ux13.lbl_gender")), 1, 0)
        self.cmb_cinsiyet = QComboBox()
        self.cmb_cinsiyet.addItem(tr('auto.studio_widgets_91886df9c1'), "E")
        self.cmb_cinsiyet.addItem(tr('auto.studio_widgets_ee83f8c02e'), "K")
        self.cmb_cinsiyet.currentIndexChanged.connect(self._cinsiyet_degisti)
        form_grid.addWidget(self.cmb_cinsiyet, 1, 1)

        form_grid.addWidget(QLabel(tr("ux13.lbl_role_category")), 2, 0)
        self.cmb_kategori = QComboBox()
        self.cmb_kategori.addItem(tr('auto.studio_widgets_b3f0938612'), "yetiskin_E")
        self.cmb_kategori.addItem(tr('auto.studio_widgets_eb416079a0'), "cocuk_E")
        self.cmb_kategori.addItem(tr('auto.studio_widgets_2d7dde53f1'), "yetiskin_K")
        self.cmb_kategori.addItem(tr('auto.studio_widgets_6a36c3e0fb'), "cocuk_K")
        form_grid.addWidget(self.cmb_kategori, 2, 1)

        form_grid.addWidget(QLabel(tr('phase3.lbl_voice_lang_scope')), 3, 0)
        self.cmb_ses_dili = QComboBox()
        self.cmb_ses_dili.setObjectName('cmb_ozel_ses_sentez_dili')
        self.cmb_ses_dili.addItem(tr('phase3.voice_scope_universal'), 'universal')
        from core.language_phonetics import SUPPORTED_TTS_LANGUAGES
        for _ld in SUPPORTED_TTS_LANGUAGES:
            self.cmb_ses_dili.addItem(_ld['label'], _ld['code'])
        self.cmb_ses_dili.currentIndexChanged.connect(self._ses_dili_degisti_ozel)
        form_grid.addWidget(self.cmb_ses_dili, 3, 1)
        layout.addLayout(form_grid)

        self.lbl_ozel_ref_metin = QLabel(tr('ux11.lbl_custom_ref_transcript'))
        self.lbl_ozel_ref_metin.setWordWrap(True)
        layout.addWidget(self.lbl_ozel_ref_metin)
        self.txt_ref_metin = QTextEdit()
        self.txt_ref_metin.setLayoutDirection(Qt.RightToLeft)
        aile = profesyonel_arapca_font_ailesi_bul()
        from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula
        qtextedit_yon_ve_hiza_uygula(self.txt_ref_metin, rtl_mi=True, font=profesyonel_arapca_font_olustur(18))
        self.txt_ref_metin.setStyleSheet(f"QTextEdit {{ font-family: '{aile}'; font-size: 18pt; }}")
        self.txt_ref_metin.setPlaceholderText(tr('ux11.ph_custom_ref_transcript'))
        layout.addWidget(self.txt_ref_metin, stretch=1)
        self._ses_dili_degisti_ozel()

        alt = QHBoxLayout()
        alt.addStretch()
        btn_ekle = QPushButton(tr('auto.studio_widgets_3de0e3442a'))
        btn_ekle.setStyleSheet("background-color: #059669; color: white; padding: 7px 16px; font-weight: bold;")
        btn_ekle.clicked.connect(self._onayla_ve_ekle)
        alt.addWidget(btn_ekle)

        btn_iptal = QPushButton(tr('common.cancel'))
        btn_iptal.clicked.connect(self.reject)
        alt.addWidget(btn_iptal)
        layout.addLayout(alt)

    def _ses_dili_degisti_ozel(self) -> None:
        sec_kod = str(self.cmb_ses_dili.currentData() or 'universal').lower()
        rtl_mi = sec_kod in ('ar', 'fa')
        if hasattr(self, 'lbl_ozel_ref_metin'):
            self.lbl_ozel_ref_metin.setVisible(True)
        if hasattr(self, 'txt_ref_metin'):
            self.txt_ref_metin.setVisible(True)
            from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula
            if rtl_mi:
                aile = profesyonel_arapca_font_ailesi_bul()
                self.txt_ref_metin.setStyleSheet(f"QTextEdit {{ font-family: '{aile}'; font-size: 16pt; }}")
                qtextedit_yon_ve_hiza_uygula(self.txt_ref_metin, rtl_mi=True, font=profesyonel_arapca_font_olustur(16))
            else:
                self.txt_ref_metin.setStyleSheet("QTextEdit { font-family: 'Segoe UI'; font-size: 11pt; }")
                qtextedit_yon_ve_hiza_uygula(self.txt_ref_metin, rtl_mi=False, font=QFont("Segoe UI", 11))

    def _cinsiyet_degisti(self) -> None:
        cins = self.cmb_cinsiyet.currentData() or "E"
        hedef_kat = "yetiskin_K" if cins == "K" else "yetiskin_E"
        idx = self.cmb_kategori.findData(hedef_kat)
        if idx >= 0:
            self.cmb_kategori.setCurrentIndex(idx)

    def _dosya_sec(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            tr('auto.studio_widgets_ef63854afd'),
            str(Path.home() / "Desktop"),
            tr_raw('auto.studio_widgets_d51f83716d'),
        )
        if dosya:
            self.edt_dosya_yolu.setText(dosya)
            stem_kucuk = Path(dosya).stem.lower()
            if not self.edt_karakter_adi.text().strip():
                self.edt_karakter_adi.setText(tr('auto.studio_widgets_d4c7097736', v0=Path(dosya).stem[:20]))
            if any(k in stem_kucuk for k in ("kiz", "kız", "kadin", "kadın", "female", "irem", "zeynep", "leyla")):
                self.cmb_cinsiyet.setCurrentIndex(1)
                if "kiz" in stem_kucuk or "kız" in stem_kucuk or "cocuk" in stem_kucuk:
                    idx_k = self.cmb_kategori.findData("cocuk_K")
                    if idx_k >= 0:
                        self.cmb_kategori.setCurrentIndex(idx_k)

    def _secili_dosyayi_dinle(self) -> None:
        yol = self.edt_dosya_yolu.text().strip()
        if yol and os.path.exists(yol):
            self.ses_oynatici.cal(yol)
        else:
            QMessageBox.warning(self, tr('auto.studio_widgets_438e216235'), tr('auto.studio_widgets_e784eb2a21'))

    def _onayla_ve_ekle(self) -> None:
        yol = self.edt_dosya_yolu.text().strip()
        if not yol or not os.path.exists(yol):
            QMessageBox.warning(self, tr('auto.studio_widgets_47596d1575'), tr('auto.studio_widgets_809f9b9149'))
            return
        ad = self.edt_karakter_adi.text().strip() or f"Özel Ses ({Path(yol).stem[:18]})"
        cins = self.cmb_cinsiyet.currentData() or "E"
        kat = self.cmb_kategori.currentData() or f"yetiskin_{cins}"
        sec_dil = str(self.cmb_ses_dili.currentData() or 'universal')
        ref_metin = self.txt_ref_metin.toPlainText().strip()

        try:
            self.eklenen_kayit = self.config_manager.add_custom_voice(
                kaynak_dosya_yolu=yol,
                gorunen_ad=ad,
                cinsiyet=cins,
                kategori=kat,
                ref_metin=ref_metin,
                dil=sec_dil,
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, tr('auto.studio_widgets_2bc03dff80'), str(e))


# ==============================================================================
# 5. TEKLİ STÜDYO ARKA PLAN SENTEZ İŞÇİSİ (8 TONLAMA PROFİLİ & UZMAN MOD TAM SENKRON)
# ==============================================================================
class TekliSentezWorker(QThread):
    ilerleme_sinyali = Signal(int, str)
    log_sinyali = Signal(str)
    tamamlandi_sinyali = Signal(bool, str, str, str)

    def __init__(
        self,
        ana_pencere: "MuallimunStudyoMainWindow",
        arapca_metin: str,
        akustik_metin: str,
        mod_kodu: str,
        duygu_kodu: str,
        secilen_motor_tipi: str,
        referans_kullan: bool,
        cift_uretim: bool,
        tek_ref_id: str,
        erkek_ref_id: str,
        kadin_ref_id: str,
        dosya_adi_temel: str,
        uzanti: str,
        ozel_hiz: Optional[float] = None,
        ozel_temp: Optional[float] = None,
        sentez_dili: str = "ar",
        tohum: Optional[int] = None,
        wav_hassasiyeti: str = "PCM_16",
        omnivoice_tasarim: Optional[Dict[str, Any]] = None,
        ses_dengele_aktif: bool = True,
    ):
        super().__init__()
        self.ana_pencere = ana_pencere
        self.arapca_metin = arapca_metin
        self.akustik_metin = akustik_metin
        self.mod_kodu = mod_kodu
        self.duygu_kodu = duygu_kodu
        self.secilen_motor_tipi = secilen_motor_tipi
        self.referans_kullan = referans_kullan
        self.cift_uretim = cift_uretim
        self.tek_ref_id = tek_ref_id
        self.erkek_ref_id = erkek_ref_id
        self.kadin_ref_id = kadin_ref_id
        self.dosya_adi_temel = guvenli_kimlik_temizle(dosya_adi_temel, varsayilan="studyo_kayit_001")
        self.uzanti = ".wav" if uzanti.lower() == "wav" else ".mp3"
        self.ozel_hiz = ozel_hiz
        self.ozel_temp = ozel_temp
        self.sentez_dili = str(sentez_dili or 'ar').strip().lower()
        self.tohum = tohum
        self.wav_hassasiyeti = str(wav_hassasiyeti or 'PCM_16').upper()
        self.son_uretilen_tohum: int = 0
        self.omnivoice_tasarim = dict(omnivoice_tasarim or {})
        self.ses_dengele_aktif = bool(ses_dengele_aktif)
        self.cancel_token = CancelToken()

    def durdur(self) -> None:
        self.cancel_token.cancel()
        if self.ana_pencere.studyo_motor is not None:
            self.ana_pencere.studyo_motor.durdur()

    def run(self) -> None:
        try:
            self.ilerleme_sinyali.emit(4, tr("workers.engine_preparing"))
            motor = self.ana_pencere.motoru_getir_veya_yukle(
                log_fn=self.log_sinyali.emit,
                zorunlu_motor_tipi=self.secilen_motor_tipi,
            )
            motor.durdur_istegi = False

            cfg = self.ana_pencere.config_manager
            preset = cfg.get_preset(self.mod_kodu)
            kelime_turu = str(preset.get("kelime_turu", "genel"))
            tek_kelime_mi = bool(preset.get("tek_kelime_mi", self.mod_kodu == "tek_kelime")) or (self.duygu_kodu == "tek_kelime_sozluk")
            min_tok_ovr = preset.get("min_tokens")
            max_tok_ovr = preset.get("max_tokens")

            ton_detay = duygu_ve_tonlama_detayli_hesapla(self.arapca_metin, preset, self.duygu_kodu)
            from core.language_phonetics import motor_duyarli_oransal_hiz
            _dogal_hiz = motor_duyarli_oransal_hiz(ton_detay["hiz"], preset, self.sentez_dili, self.secilen_motor_tipi)
            hiz = round(float(self.ozel_hiz), 2) if self.ozel_hiz is not None else _dogal_hiz
            temp = round(float(self.ozel_temp), 2) if self.ozel_temp is not None else ton_detay["temp"]
            top_p = ton_detay["top_p"]
            top_k = ton_detay["top_k"]
            dsp_ayar = dict(ton_detay["dsp"])
            dsp_ayar["lufs_dengele"] = bool(self.ses_dengele_aktif)
            hikmetli = ton_detay["hikmetli_durak"]
            algilanan_kip = ton_detay["algilanan_kip"]

            self.log_sinyali.emit(
                f"🎭 Tonlama: {algilanan_kip} (Hız: {hiz}x | Temp: {temp} | Top-P: {top_p} | Top-K: {top_k})"
            )

            ana_cikti = cfg.get_default_output_dir() / "tekli_studyo"
            ana_cikti.mkdir(parents=True, exist_ok=True)
            etkin_ref_kullan = self.referans_kullan and (self.secilen_motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA"))
            from core.omnivoice_sidecar import omnivoice_instruct_olustur
            _ov_cfg = getattr(self, 'omnivoice_tasarim', {}) or {}
            _ov_steps = int(_ov_cfg.get('steps', 32) or 32)
            _ov_yas = str(_ov_cfg.get('age', 'auto'))
            _ov_perde = str(_ov_cfg.get('pitch', 'auto'))
            _ov_fisilti = bool(_ov_cfg.get('whisper', False))

            if self.cift_uretim:
                erkek_hedef = guvenli_hedef_yol_cozumle(ana_cikti, f"erkek/{self.dosya_adi_temel}{self.uzanti}")
                kadin_hedef = guvenli_hedef_yol_cozumle(ana_cikti, f"kadin/{self.dosya_adi_temel}{self.uzanti}")
                erkek_hedef.parent.mkdir(parents=True, exist_ok=True)
                kadin_hedef.parent.mkdir(parents=True, exist_ok=True)

                e_yol = str(cfg.resolve_voice_path(self.erkek_ref_id))
                e_metin = cfg.get_voice_prompt_text(self.erkek_ref_id)
                _ov_inst_e = omnivoice_instruct_olustur(self.erkek_ref_id, cinsiyet_ovr='male', yas_ovr=_ov_yas, perde_ovr=_ov_perde, fisilti_mi=_ov_fisilti, dil_kodu=self.sentez_dili) if (self.secilen_motor_tipi == 'OMNIVOICE_DESIGN' and not etkin_ref_kullan) else None

                ok_e = motor.uret_ve_kaydet(
                    omnivoice_instruct=_ov_inst_e,
                    omnivoice_steps=_ov_steps,
                    arapca_metin=self.arapca_metin,
                    ref_wav_yolu=e_yol,
                    cikti_yolu=erkek_hedef,
                    hiz=hiz,
                    temperature=temp,
                    kelime_turu=kelime_turu,
                    tek_kelime_mi=tek_kelime_mi,
                    hikmetli_durak_ekle=hikmetli,
                    wav_formatini_zorla=(self.uzanti == ".wav"),
                    ozel_ref_metin=e_metin,
                    onceden_hazirlanmis_akustik_metin=self.akustik_metin,
                    min_tokens_override=min_tok_ovr,
                    max_tokens_override=max_tok_ovr,
                    dsp_ayar=dsp_ayar,
                    referans_ses_kullan=etkin_ref_kullan,
                    ilerleme_callback=lambda y, m: self.ilerleme_sinyali.emit(int(y * 0.5), f"[{tr('phase3.tag_male')}] {m}"),
                    cancel_token=self.cancel_token,
                    top_p_override=top_p,
                    top_k_override=top_k,
                    sentez_dili=self.sentez_dili,
                    tohum=self.tohum,
                    wav_hassasiyeti=self.wav_hassasiyeti,
                )
                self.son_uretilen_tohum = int(getattr(motor, 'son_kullanilan_tohum', 0) or 0)

                if self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.tamamlandi_sinyali.emit(False, tr("common.stopped_by_user"), "", "")
                    return

                k_yol = str(cfg.resolve_voice_path(self.kadin_ref_id))
                k_metin = cfg.get_voice_prompt_text(self.kadin_ref_id)
                _ov_inst_k = omnivoice_instruct_olustur(self.kadin_ref_id, cinsiyet_ovr='female', yas_ovr=_ov_yas, perde_ovr=_ov_perde, fisilti_mi=_ov_fisilti, dil_kodu=self.sentez_dili) if (self.secilen_motor_tipi == 'OMNIVOICE_DESIGN' and not etkin_ref_kullan) else None

                ok_k = motor.uret_ve_kaydet(
                    omnivoice_instruct=_ov_inst_k,
                    omnivoice_steps=_ov_steps,
                    arapca_metin=self.arapca_metin,
                    ref_wav_yolu=k_yol,
                    cikti_yolu=kadin_hedef,
                    hiz=hiz,
                    temperature=temp,
                    kelime_turu=kelime_turu,
                    tek_kelime_mi=tek_kelime_mi,
                    hikmetli_durak_ekle=hikmetli,
                    wav_formatini_zorla=(self.uzanti == ".wav"),
                    ozel_ref_metin=k_metin,
                    onceden_hazirlanmis_akustik_metin=self.akustik_metin,
                    min_tokens_override=min_tok_ovr,
                    max_tokens_override=max_tok_ovr,
                    dsp_ayar=dsp_ayar,
                    referans_ses_kullan=etkin_ref_kullan,
                    ilerleme_callback=lambda y, m: self.ilerleme_sinyali.emit(50 + int(y * 0.5), f"[{tr('phase3.tag_female')}] {m}"),
                    cancel_token=self.cancel_token,
                    top_p_override=top_p,
                    top_k_override=top_k,
                    sentez_dili=self.sentez_dili,
                    tohum=self.tohum,
                    wav_hassasiyeti=self.wav_hassasiyeti,
                )
                self.son_uretilen_tohum = int(getattr(motor, 'son_kullanilan_tohum', 0) or 0)

                if ok_e and ok_k:
                    self.tamamlandi_sinyali.emit(
                        True, tr("phase3.single_dual_done"), str(erkek_hedef), str(kadin_hedef)
                    )
                else:
                    from ui.tab_batch import _motor_mesajini_yerellestir
                    hata = _motor_mesajini_yerellestir(motor.son_hata_mesaji) or tr("phase3.single_dual_failed")
                    self.tamamlandi_sinyali.emit(False, f"❌ {hata}", "", "")
            else:
                tek_hedef = guvenli_hedef_yol_cozumle(ana_cikti, f"{self.dosya_adi_temel}{self.uzanti}")
                ref_yol = str(cfg.resolve_voice_path(self.tek_ref_id))
                ref_metin = cfg.get_voice_prompt_text(self.tek_ref_id)
                _ov_inst_t = omnivoice_instruct_olustur(self.tek_ref_id, yas_ovr=_ov_yas, perde_ovr=_ov_perde, fisilti_mi=_ov_fisilti, dil_kodu=self.sentez_dili) if (self.secilen_motor_tipi == 'OMNIVOICE_DESIGN' and not etkin_ref_kullan) else None

                ok = motor.uret_ve_kaydet(
                    omnivoice_instruct=_ov_inst_t,
                    omnivoice_steps=_ov_steps,
                    arapca_metin=self.arapca_metin,
                    ref_wav_yolu=ref_yol,
                    cikti_yolu=tek_hedef,
                    hiz=hiz,
                    temperature=temp,
                    kelime_turu=kelime_turu,
                    tek_kelime_mi=tek_kelime_mi,
                    hikmetli_durak_ekle=hikmetli,
                    wav_formatini_zorla=(self.uzanti == ".wav"),
                    ozel_ref_metin=ref_metin,
                    onceden_hazirlanmis_akustik_metin=self.akustik_metin,
                    min_tokens_override=min_tok_ovr,
                    max_tokens_override=max_tok_ovr,
                    dsp_ayar=dsp_ayar,
                    referans_ses_kullan=etkin_ref_kullan,
                    ilerleme_callback=self.ilerleme_sinyali.emit,
                    cancel_token=self.cancel_token,
                    top_p_override=top_p,
                    top_k_override=top_k,
                    sentez_dili=self.sentez_dili,
                    tohum=self.tohum,
                    wav_hassasiyeti=self.wav_hassasiyeti,
                )
                self.son_uretilen_tohum = int(getattr(motor, 'son_kullanilan_tohum', 0) or 0)

                if self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.tamamlandi_sinyali.emit(False, tr("common.stopped_by_user"), "", "")
                    return

                if ok:
                    self.tamamlandi_sinyali.emit(True, tr("phase3.single_audio_done"), str(tek_hedef), "")
                else:
                    from ui.tab_batch import _motor_mesajini_yerellestir
                    hata = _motor_mesajini_yerellestir(motor.son_hata_mesaji) or tr("phase3.single_audio_failed")
                    self.tamamlandi_sinyali.emit(False, f"❌ {hata}", "", "")

        except Exception as e:
            from ui.tab_batch import _motor_mesajini_yerellestir
            self.tamamlandi_sinyali.emit(False, tr("phase3.single_synth_error", error=_motor_mesajini_yerellestir(str(e))), "", "")
