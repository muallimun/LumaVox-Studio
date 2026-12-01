#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0) - Main Studio Window (Tabs 1-5 Orchestrator)
"""
from core.i18n import tr_raw
from core.i18n import tr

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
    QPalette,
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
    QSizePolicy,
    QScrollArea,
    QInputDialog,
    QApplication,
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
from core.language_phonetics import (
    GLOBAL_ENGINE_IDS,
    SUPPORTED_TTS_LANGUAGES,
    cok_dilli_oransal_hiz,
    dil_akustik_metin_hazirla,
    dil_icin_en_uygun_motor_oner,
    dil_uyumlu_motorlar,
    motor_klonlama_destekler_mi,
    dil_ornek_metin_getir,
    sentez_dili_arapca_mi,
    sentez_dili_bilgisi,
    sentez_dili_rtl_mi,
    varsayilan_ornek_metin_mi,
)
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

from ui.studio_widgets import (
    _kompakt_kutu_ayarla,
    GarantiliStudyoSesOynatici,
    StudyoWaveformWidget,
    GpuKademeSecimDialog,
    OzelReferansSesEkleDialog,
    TekliSentezWorker,
)

class MuallimunStudyoMainWindow(QMainWindow):
    arka_plan_log_sinyali = Signal(str)
    arka_plan_gpu_yenile_sinyali = Signal()

    def __init__(self, config_manager: ConfigManager):
        super().__init__()
        self.config_manager = config_manager
        self.arka_plan_log_sinyali.connect(self._teknik_log_ekle)
        self.arka_plan_gpu_yenile_sinyali.connect(self.gpu_durumunu_guncelle)
        if self.config_manager.user_settings.get("github_repo") in (
            "", None, "abdullahtat/muallimun-ai-ses-studyosu-pro"
        ):
            self.config_manager.user_settings["github_repo"] = VARSAYILAN_GITHUB_REPO
            self.config_manager.save_user_settings()

        self.studyo_motor: Optional[MuallimunStudyoSesMotoru] = None
        self.tekli_worker: Optional[TekliSentezWorker] = None
        self._bekleyen_tekli_isciler: List[QThread] = []
        self._guncelleme_worker: Optional[GitHubGuncellemeKontrolWorker] = None

        self.ses_oynatici = GarantiliStudyoSesOynatici()
        self.son_erkek_veya_tek_ses: str = ""
        self.son_kadin_ses: str = ""
        self.uzman_mod: bool = bool(self.config_manager.user_settings.get("uzman_mod_aktif", False))
        self.tema_modu: str = str(self.config_manager.user_settings.get("tema_modu", "koyu"))
        self._mod_senkron_kilidi: bool = False

        self.setWindowTitle(
            tr('auto.main_window_872197ed17', v0=APP_VERSION)
        )
        self.setMinimumSize(1020, 650)
        self.resize(1240, 740)

        self._arayuzu_olustur()
        self._kisayollari_bagla()
        self._temayi_uygula(self.tema_modu)
        self._gorunum_modunu_uygula(self.uzman_mod)
        self.gpu_durumunu_guncelle()

        self._gpu_telemetri_timer = QTimer(self)
        self._gpu_telemetri_timer.timeout.connect(self.gpu_durumunu_guncelle)
        self._gpu_telemetri_timer.start(5000)

        QTimer.singleShot(350, self._acilis_kontrollerini_calistir)

    def _kisayollari_bagla(self) -> None:
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._tekli_sentez_baslat)
        QShortcut(QKeySequence("Escape"), self, activated=self._tekli_sentez_durdur)
        QShortcut(QKeySequence("F1"), self, activated=self._kullanim_kilavuzunu_ac)
        QShortcut(QKeySequence("Ctrl++"), self, activated=lambda: self._arapca_yazi_boyutunu_degistir(+2))
        QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: self._arapca_yazi_boyutunu_degistir(+2))
        QShortcut(QKeySequence("Ctrl+-"), self, activated=lambda: self._arapca_yazi_boyutunu_degistir(-2))

    def _acilis_kontrollerini_calistir(self) -> None:
        if not self.config_manager.user_settings.get("ilk_acilis_turu_gosterildi", False):
            dlg = BaslangicTuruDialog(self.config_manager, parent=self)
            dlg.exec()

        if self.config_manager.user_settings.get("otomatik_guncelleme_kontrolu", True):
            repo = self.config_manager.user_settings.get("github_repo", VARSAYILAN_GITHUB_REPO)
            self._guncelleme_worker = GitHubGuncellemeKontrolWorker(github_repo=repo, mevcut_surum=APP_VERSION)
            self._guncelleme_worker.sonuc_sinyali.connect(self._arka_plan_guncelleme_sonucu)
            self._guncelleme_worker.start()

    def _arka_plan_guncelleme_sonucu(self, basarili: bool, bilgi: Dict[str, Any]) -> None:
        if basarili and bilgi.get("yeni_surum_var"):
            uzak = bilgi.get("uzak_surum", "")
            self.btn_guncelleme.setText("🎉")
            self.btn_guncelleme.setToolTip(tr('auto.main_window_e2016a91b8', v0=uzak))
            self.btn_guncelleme.setStyleSheet(
                "background-color: #10b981; color: white; border: none; font-size: 12pt; font-weight: bold;"
            )
            dlg = GuncellemeKontrolDialog(
                self.config_manager, otomatik_bildirim_mi=True, bilgisiz_bilgi=bilgi, parent=self
            )
            dlg.exec()

    def motoru_getir_veya_yukle(
        self,
        log_fn: Optional[Any] = None,
        zorunlu_motor_tipi: Optional[str] = None,
    ) -> MuallimunStudyoSesMotoru:
        hedef_motor = (
            zorunlu_motor_tipi
            or self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        )
        if hedef_motor not in GLOBAL_ENGINE_IDS:
            hedef_motor = "SPARK_ARABIC"

        zorunlu_kademe = self.config_manager.user_settings.get("zorunlu_donanim_kademesi", "OTOMATIK")
        kademe_param = None if zorunlu_kademe == "OTOMATIK" else zorunlu_kademe

        if self.studyo_motor is None:
            self.studyo_motor = MuallimunStudyoSesMotoru(
                motor_tercihi=hedef_motor,
                log_callback=log_fn or self.arka_plan_log_sinyali.emit,
                zorunlu_kademe=kademe_param,
            )
        else:
            self.studyo_motor.log_callback = log_fn or self.arka_plan_log_sinyali.emit
            if self.studyo_motor.motor_tipi != hedef_motor:
                self.studyo_motor.aktif_motoru_degistir(hedef_motor)

        self.arka_plan_gpu_yenile_sinyali.emit()
        return self.studyo_motor

    # ------------------------------------------------------------------
    # 3. SEKME İÇİN ETİKET + 'ℹ️' BİLGİ İKONU OLUŞTURUCU YARDIMCI METOT
    # ------------------------------------------------------------------
    def _parametre_bilgi_penceresi_ac(self, parametre_anahtari: str) -> None:
        dlg = ParametreBilgiDialog(
            secili_anahtar=parametre_anahtari,
            koyu_tema=(self.tema_modu != "aydinlik"),
            parent=self,
        )
        dlg.exec()

    def _parametre_ipucu_html_olustur(self, etiket_metni: str, parametre_anahtari: str) -> str:
        bilgi = DSP_VE_PRESET_PARAMETRE_REHBERI.get(parametre_anahtari, {})
        baslik = str(bilgi.get("baslik", etiket_metni))
        ozet = str(bilgi.get("ozet", ""))
        onerilen = str(bilgi.get("onerilen", ""))
        koyu_mu = getattr(self, "tema_modu", "koyu") != "aydinlik"
        metin_renk = "#f8fafc" if koyu_mu else "#0f172a"
        vurgu_renk = "#38bdf8" if koyu_mu else "#0369a1"
        oneri_renk = "#fbbf24" if koyu_mu else "#b45309"
        return (
            f"<div style='color:{metin_renk}; font-family:Segoe UI; font-size:9.2pt; line-height:1.45;'>"
            f"<b>{baslik}</b><br>"
            f"{ozet}<br>"
            f"<i style='color:{oneri_renk};'>{tr('params.recommended_prefix')} {onerilen}</i><br>"
            f"<span style='color:{vurgu_renk}; font-weight:bold;'>{tr('params.click_info_hint')}</span>"
            f"</div>"
        )

    def _sekme3_info_ipuclarini_yenile(self) -> None:
        for lbl, btn_info, widget_hedef, p_key, fallback_etk in getattr(self, "_sekme3_info_kayitlari", []):
            try:
                html = self._parametre_ipucu_html_olustur(fallback_etk, p_key)
                if lbl is not None:
                    lbl.setToolTip(html)
                if btn_info is not None:
                    btn_info.setToolTip(html)
                if widget_hedef is not None:
                    widget_hedef.setToolTip(html)
            except RuntimeError:
                continue

    def _etiket_ve_info_olustur(self, etiket_metni: str, parametre_anahtari: str, widget_hedef: Optional[QWidget] = None) -> QWidget:
        if not hasattr(self, "_sekme3_info_kayitlari"):
            self._sekme3_info_kayitlari = []
        ipucu_html = self._parametre_ipucu_html_olustur(etiket_metni, parametre_anahtari)

        btn_info = QPushButton("ℹ️")
        btn_info.setObjectName("btnParamInfo")
        btn_info.setFixedSize(22, 22)
        btn_info.setCursor(Qt.PointingHandCursor)
        btn_info.setToolTip(ipucu_html)
        btn_info.clicked.connect(lambda checked=False, k=parametre_anahtari: self._parametre_bilgi_penceresi_ac(k))

        if widget_hedef is not None:
            widget_hedef.setToolTip(ipucu_html)

        if not str(etiket_metni or "").strip():
            self._sekme3_info_kayitlari.append((None, btn_info, widget_hedef, parametre_anahtari, ""))
            return btn_info

        kapsayici = QWidget()
        kapsayici.setObjectName("infoEtiketKapsayici")
        kapsayici.setAttribute(Qt.WA_StyledBackground, True)
        kapsayici.setStyleSheet("background: transparent; border: none;")
        h = QHBoxLayout(kapsayici)
        h.setContentsMargins(0, 0, 4, 0)
        h.setSpacing(6)

        lbl = QLabel(etiket_metni)
        lbl.setStyleSheet("background: transparent;")
        lbl.setToolTip(ipucu_html)
        h.addWidget(lbl)
        h.addStretch()
        h.addWidget(btn_info)

        self._sekme3_info_kayitlari.append((lbl, btn_info, widget_hedef, parametre_anahtari, etiket_metni))
        return kapsayici

    # ------------------------------------------------------------------
    # ARAPÇA METİN YAZI BOYUTU (+ / -) YÖNETİMİ
    # (Yalnızca Arapça metin alanının puntosunu değiştirir; yeşil kutunun yüksekliğini etkilemez!)
    # ------------------------------------------------------------------
    def _arapca_yazi_boyutunu_degistir(self, fark: int) -> None:
        mevcut = oturum_arapca_font_boyutu_getir()
        yeni_boyut = oturum_arapca_font_boyutu_ayarla(mevcut + fark)
        self._arapca_font_boyutunu_uygula(yeni_boyut)

    def _arapca_font_boyutunu_uygula(self, punto: int) -> None:
        from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula

        aile = profesyonel_arapca_font_ailesi_bul()
        rtl_mi = sentez_dili_rtl_mi(self._aktif_sentez_dilini_getir()) if hasattr(self, "cmb_sentez_dili") else True

        if hasattr(self, "txt_arapca_girdi"):
            if rtl_mi:
                hedef_font = profesyonel_arapca_font_olustur(punto)
                qss = f"QTextEdit {{ font-family: '{aile}'; font-size: {punto}pt; letter-spacing: 0px; line-height: 1.45; padding: 6px 10px; }}"
            else:
                lat_punto = max(12, min(20, int(punto) - 6))
                hedef_font = QFont("Segoe UI", lat_punto)
                hedef_font.setLetterSpacing(QFont.PercentageSpacing, 100.0)
                qss = f"QTextEdit {{ font-family: 'Segoe UI'; font-size: {lat_punto}pt; letter-spacing: 0px; line-height: 1.40; padding: 6px 10px; }}"

            self.txt_arapca_girdi.blockSignals(True)
            self.txt_arapca_girdi.setStyleSheet(qss)
            self.txt_arapca_girdi.blockSignals(False)
            qtextedit_yon_ve_hiza_uygula(self.txt_arapca_girdi, rtl_mi=rtl_mi, font=hedef_font)

        if hasattr(self, "edt_akustik_onizleme"):
            self.edt_akustik_onizleme.setLayoutDirection(Qt.RightToLeft if rtl_mi else Qt.LeftToRight)
            self.edt_akustik_onizleme.setAlignment(
                (Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
                if rtl_mi
                else (Qt.AlignLeft | Qt.AlignAbsolute | Qt.AlignVCenter)
            )

        if hasattr(self, "lbl_yazi_boyutu"):
            self.lbl_yazi_boyutu.setText(f"{punto} pt")
            self.lbl_yazi_boyutu.setToolTip(
                tr("auto.main_window_88b4ef2905", v0=aile, v1=punto)
            )

    def _yesil_vakif_kutusu_stilini_uygula(self) -> None:
        """Alttaki yeşil Canlı Vakıflı Okunuş kutusunun yüksekliğini ve puntosunu sabit tutar."""
        if not hasattr(self, "edt_akustik_onizleme"):
            return
        aile = profesyonel_arapca_font_ailesi_bul()
        sabit_font = profesyonel_arapca_font_olustur(19)
        self.edt_akustik_onizleme.setFont(sabit_font)
        self.edt_akustik_onizleme.setFixedHeight(44)
        self.edt_akustik_onizleme.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        koyu_mu = (self.tema_modu != "aydinlik")
        if koyu_mu:
            self.edt_akustik_onizleme.setStyleSheet(
                f"QLineEdit {{ background-color: #063928; color: #ecfdf5; border: 1px solid #10b981; "
                f"border-radius: 6px; padding: 4px 10px; font-family: '{aile}'; font-size: 19pt; }}"
            )
        else:
            self.edt_akustik_onizleme.setStyleSheet(
                f"QLineEdit {{ background-color: #d1fae5; color: #065f46; border: 1px solid #059669; "
                f"border-radius: 6px; padding: 4px 10px; font-family: '{aile}'; font-size: 19pt; }}"
            )

    # ------------------------------------------------------------------
    # ARAYÜZ OLUŞTURMA (KOMPAKT ÜST BAR, 5 SEKME VE ALT DURUM ÇUBUĞU)
    # ------------------------------------------------------------------
    def _arayuzu_olustur(self) -> None:
        merkez = QWidget()
        self.setCentralWidget(merkez)
        ana_v = QVBoxLayout(merkez)
        ana_v.setContentsMargins(10, 8, 10, 8)
        ana_v.setSpacing(6)

        ust_bar = QHBoxLayout()
        ust_bar.setSpacing(6)

        baslik_kutu = QVBoxLayout()
        baslik_kutu.setSpacing(1)
        self.lbl_ana_baslik = QLabel("🎙️ LUMAVOX STUDIO")
        self.lbl_ana_baslik.setStyleSheet("font-size: 12.5pt; font-weight: bold; color: #0284c7;")
        self.lbl_alt_baslik = QLabel(tr('auto.main_window_598394c3f8'))
        self.lbl_alt_baslik.setStyleSheet("font-size: 8.2pt; color: #64748b;")
        baslik_kutu.addWidget(self.lbl_ana_baslik)
        baslik_kutu.addWidget(self.lbl_alt_baslik)
        ust_bar.addLayout(baslik_kutu)
        ust_bar.addStretch()

        self.btn_gorunum_modu = QPushButton(tr('auto.main_window_562e39be59'))
        self.btn_gorunum_modu.setFixedHeight(32)
        self.btn_gorunum_modu.setToolTip(tr('auto.main_window_cf7de53fac'))
        self.btn_gorunum_modu.clicked.connect(self._gorunum_modu_degistir)
        ust_bar.addWidget(self.btn_gorunum_modu)

        self.lbl_gpu_durum = QLabel("🚀 GPU...")
        self.lbl_gpu_durum.setFixedHeight(32)
        self.lbl_gpu_durum.setStyleSheet(
            "background-color: #111827; color: #10b981; border: 1px solid #1e293b; "
            "border-radius: 6px; padding: 4px 10px; font-weight: bold; font-size: 8.5pt;"
        )
        ust_bar.addWidget(self.lbl_gpu_durum)

        self.btn_gpu_optimize = QPushButton("⚡ GPU Optimize")
        self.btn_gpu_optimize.setFixedHeight(32)
        self.btn_gpu_optimize.setToolTip(tr('auto.main_window_9cce7699c2'))
        self.btn_gpu_optimize.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; padding: 5px 10px; font-weight: bold;"
        )
        self.btn_gpu_optimize.clicked.connect(self._gpu_optimize_diyalogu_ac)
        ust_bar.addWidget(self.btn_gpu_optimize)

        self.btn_kurulum_merkezi = QPushButton("⚙️ Modeller && Kurulum")
        self.btn_kurulum_merkezi.setFixedHeight(32)
        self.btn_kurulum_merkezi.setToolTip(tr('auto.main_window_185bc1dff1'))
        self.btn_kurulum_merkezi.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 5px 10px; font-weight: bold;"
        )
        self.btn_kurulum_merkezi.clicked.connect(self._kurulum_sihirbazini_ac)
        ust_bar.addWidget(self.btn_kurulum_merkezi)

        self.btn_tema = QPushButton("☀️" if self.tema_modu == "koyu" else "🌙")
        self.btn_tema.setFixedSize(36, 32)
        self.btn_tema.setStyleSheet("font-size: 12pt; padding: 0px;")
        self.btn_tema.setToolTip(tr('auto.main_window_029a068409'))
        self.btn_tema.clicked.connect(self._tema_degistir)
        ust_bar.addWidget(self.btn_tema)

        self.btn_kilavuz = QPushButton("📘")
        self.btn_kilavuz.setFixedSize(36, 32)
        self.btn_kilavuz.setStyleSheet("font-size: 12pt; padding: 0px;")
        self.btn_kilavuz.setToolTip(tr('auto.main_window_272b29dd68'))
        self.btn_kilavuz.clicked.connect(self._kullanim_kilavuzunu_ac)
        ust_bar.addWidget(self.btn_kilavuz)

        self.btn_guncelleme = QPushButton("🔄")
        self.btn_guncelleme.setFixedSize(36, 32)
        self.btn_guncelleme.setStyleSheet("font-size: 12pt; padding: 0px;")
        self.btn_guncelleme.setToolTip(tr('auto.main_window_011f966de3'))
        self.btn_guncelleme.clicked.connect(self._guncelleme_penceresini_ac)
        ust_bar.addWidget(self.btn_guncelleme)

        ana_v.addLayout(ust_bar)

        self.ana_tabs = QTabWidget()
        self.sekme_1_tekli = self._sekme_1_tekli_studyo_olustur()
        self.sekme_2_referans = self._sekme_2_referans_havuzu_olustur()
        self.sekme_3_dsp = self._sekme_3_dsp_ve_preset_olustur()
        self.sekme_4_toplu = TopluSeslendirmeSekmesi(self)
        self.sekme_5_diyalog = DiyalogUzunMetinSekmesi(self)

        self.ana_tabs.addTab(self.sekme_1_tekli, tr('tabs.tab1'))
        self.ana_tabs.setTabToolTip(0, tr('auto.main_window_5b6973f00b'))
        self.ana_tabs.addTab(self.sekme_2_referans, tr('auto.main_window_aeb00868fc'))
        self.ana_tabs.setTabToolTip(1, tr('auto.main_window_7d39c7d559'))
        self.ana_tabs.addTab(self.sekme_3_dsp, tr('auto.main_window_7b0e035562'))
        self.ana_tabs.setTabToolTip(2, tr('auto.main_window_70eac87487'))
        self.ana_tabs.addTab(self.sekme_4_toplu, "📦 4. Toplu Seslendirme")
        self.ana_tabs.setTabToolTip(3, tr('auto.main_window_0af3bfde51'))
        self.ana_tabs.addTab(self.sekme_5_diyalog, tr('auto.main_window_b3ee15f5a2'))
        self.ana_tabs.setTabToolTip(4, tr('auto.main_window_a1ab1c5aee'))

        ana_v.addWidget(self.ana_tabs, stretch=1)

        alt_bar = QHBoxLayout()
        alt_bar.setSpacing(8)

        self.btn_son_sesi_dinle = QPushButton(tr('footer.play_last'))
        self.btn_son_sesi_dinle.setFixedHeight(30)
        self.btn_son_sesi_dinle.setToolTip(tr('auto.main_window_2a41cb33c1'))
        self.btn_son_sesi_dinle.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        self.btn_son_sesi_dinle.clicked.connect(self._son_uretilen_sesi_dinle)
        alt_bar.addWidget(self.btn_son_sesi_dinle)

        self.btn_sesi_durdur = QPushButton(tr('footer.stop_audio'))
        self.btn_sesi_durdur.setFixedHeight(30)
        self.btn_sesi_durdur.setToolTip(tr('auto.main_window_d77a9ef662'))
        self.btn_sesi_durdur.clicked.connect(self._oynatmayi_durdur)
        alt_bar.addWidget(self.btn_sesi_durdur)

        self.lbl_durum_cubugu = QLabel(tr('auto.main_window_d427ce988f'))
        self.lbl_durum_cubugu.setObjectName('lbl_durum_cubugu')
        self.lbl_durum_cubugu.setStyleSheet("color: #64748b; font-size: 9pt;")
        alt_bar.addWidget(self.lbl_durum_cubugu, stretch=1)

        btn_github_repo = QPushButton("🐙 GitHub")
        btn_github_repo.setFixedHeight(28)
        btn_github_repo.setCursor(Qt.PointingHandCursor)
        btn_github_repo.setToolTip("https://github.com/muallimun/LumaVox-Studio")
        btn_github_repo.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/muallimun/LumaVox-Studio"))
        )
        alt_bar.addWidget(btn_github_repo)

        btn_portal = QPushButton(tr('auto.main_window_2baead341f'))
        btn_portal.setFixedHeight(28)
        btn_portal.setCursor(Qt.PointingHandCursor)
        btn_portal.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://www.muallimun.com")))
        alt_bar.addWidget(btn_portal)

        ana_v.addLayout(alt_bar)

        self.txt_teknik_log = QTextEdit()
        self.txt_teknik_log.setReadOnly(True)
        self.sentez_dilini_merkezi_degistir(self._aktif_sentez_dilini_getir(), ornek_guncelle=False)

    # ------------------------------------------------------------------
    # SEKME 1: TEKLİ SESLENDİRME STÜDYOSU (YAZI BOYUTU +/- VE PROFESYONEL ARAPÇA FONT)
    # ------------------------------------------------------------------
    def _sekme_1_tekli_studyo_olustur(self) -> QWidget:
        sayfa = QWidget()
        dis_h = QHBoxLayout(sayfa)
        dis_h.setContentsMargins(8, 6, 8, 6)

        splitter = QSplitter(Qt.Horizontal)
        dis_h.addWidget(splitter)

        sol_panel = QWidget()
        sol_v = QVBoxLayout(sol_panel)
        sol_v.setContentsMargins(0, 0, 6, 0)
        sol_v.setSpacing(6)

        adim1_kutu = QGroupBox(tr('auto.main_window_d1f88e9dfe'))
        a1_h = QHBoxLayout(adim1_kutu)
        a1_h.setContentsMargins(10, 8, 10, 8)
        a1_h.setSpacing(8)

        self.lbl_sentez_dili = QLabel(tr('phase3.lbl_tts_lang'))
        a1_h.addWidget(self.lbl_sentez_dili)
        self.cmb_sentez_dili = QComboBox()
        self.cmb_sentez_dili.setObjectName('cmb_sentez_dili')
        self.cmb_sentez_dili.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.cmb_sentez_dili.setMinimumWidth(168)
        for _ld in SUPPORTED_TTS_LANGUAGES:
            self.cmb_sentez_dili.addItem(_ld['label'], _ld['code'])
        _kayitli_tts_dil = str(self.config_manager.user_settings.get('sentez_dili', 'ar')).strip().lower()
        _idx_td = self.cmb_sentez_dili.findData(_kayitli_tts_dil)
        if _idx_td >= 0:
            self.cmb_sentez_dili.setCurrentIndex(_idx_td)
        self.cmb_sentez_dili.setToolTip(tr('phase3.tts_lang_tip'))
        self.cmb_sentez_dili.currentIndexChanged.connect(self._sentez_dili_degisti)
        a1_h.addWidget(self.cmb_sentez_dili)

        a1_h.addWidget(QLabel(tr('auto.main_window_b77fc0ed16')))
        self.cmb_tekli_mod = QComboBox()
        _kompakt_kutu_ayarla(self.cmb_tekli_mod, 165)
        from ui.i18n_bridge import add_combo_item as _aci_m1
        for kod in ["tek_kelime", "cumle", "atasozu", "diyalog", "uzun_metin"]:
            p = self.config_manager.get_preset(kod)
            _aci_m1(self.cmb_tekli_mod, f"preset.{kod}.baslik", kod, default=p["baslik"])
        self.cmb_tekli_mod.setCurrentIndex(1)
        self.cmb_tekli_mod.setToolTip(
            tr('auto.main_window_97938a9bcc')
        )
        self.cmb_tekli_mod.currentIndexChanged.connect(self._tekli_mod_degisti)
        a1_h.addWidget(self.cmb_tekli_mod, stretch=1)

        a1_h.addWidget(QLabel(tr('longtext.lbl_tone')))
        self.cmb_tekli_tonlama = QComboBox()
        _kompakt_kutu_ayarla(self.cmb_tekli_tonlama, 175)
        from ui.i18n_bridge import add_combo_item as _aci_t1
        for i_t, (d_kod, d_bilgi) in enumerate(DUYGU_TONU_PROFILLERI.items()):
            _aci_t1(self.cmb_tekli_tonlama, f"emotion.{d_kod}", d_kod, default=str(d_bilgi["ad"]))
            self.cmb_tekli_tonlama.setItemData(i_t, d_bilgi.get("aciklama", ""), Qt.ToolTipRole)
        self.cmb_tekli_tonlama.setToolTip(
            tr('auto.main_window_40c5c163fc')
        )
        self.cmb_tekli_tonlama.currentIndexChanged.connect(self._tekli_tonlama_degisti)
        a1_h.addWidget(self.cmb_tekli_tonlama, stretch=1)

        self.lbl_vakif_turu = QLabel(tr('auto.main_window_7511d5b47e'))
        self.cmb_vakif_turu = QComboBox()
        _aci_t1(self.cmb_vakif_turu, "auto.main_window_0b75b3ab3e", "isim")
        _aci_t1(self.cmb_vakif_turu, "phase3.waqf_verb_keep", "fiil")
        self.cmb_vakif_turu.setToolTip(tr('auto.main_window_8804a07617'))
        self.cmb_vakif_turu.currentIndexChanged.connect(self._canli_vakif_onizleme_guncelle)
        a1_h.addWidget(self.lbl_vakif_turu)
        a1_h.addWidget(self.cmb_vakif_turu)
        sol_v.addWidget(adim1_kutu)

        self.adim2_kutu = QGroupBox(tr('auto.main_window_d0acfe9b1c'))
        adim2_kutu = self.adim2_kutu
        a2_v = QVBoxLayout(adim2_kutu)
        a2_v.setContentsMargins(10, 8, 10, 8)
        a2_v.setSpacing(6)

        hareke_ust_bar = QHBoxLayout()
        hareke_ust_bar.setSpacing(4)
        self.btn_hareke_goster = QPushButton(tr('auto.main_window_d8e683199c'))
        self.btn_hareke_goster.setCheckable(True)
        self.btn_hareke_goster.setToolTip(tr('auto.main_window_c2f2b612ae'))
        self.btn_hareke_goster.toggled.connect(lambda acik: self.hareke_cubugu.setVisible(acik))
        hareke_ust_bar.addWidget(self.btn_hareke_goster)

        self.btn_otomatik_harekele = QPushButton(tr('auto.main_window_77dbc7c7d6'))
        self.btn_otomatik_harekele.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 5px 10px; font-weight: bold;"
        )
        self.btn_otomatik_harekele.setToolTip(
            tr('auto.main_window_1d65c29672')
        )
        self.btn_otomatik_harekele.clicked.connect(self._tekli_metni_otomatik_harekele)
        hareke_ust_bar.addWidget(self.btn_otomatik_harekele)

        self.lbl_hareke_durum = QLabel("🟢 Tam Harekeli (%100)")
        self.lbl_hareke_durum.setStyleSheet("font-size: 8.4pt; font-weight: bold; color: #10b981; padding: 2px 4px;")
        self.lbl_hareke_durum.setToolTip(tr('auto.main_window_dd47ac74e0'))
        hareke_ust_bar.addWidget(self.lbl_hareke_durum)
        from ui.i18n_bridge import bind_text as _bt_exp, bind_tooltip as _btip_exp
        self.btn_ifade_ekle = _bt_exp(QPushButton(), "fazb.btn_insert_expr")
        self.btn_ifade_ekle.setFixedHeight(28)
        self.btn_ifade_ekle.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; border-radius: 5px; padding: 4px 10px; font-weight: bold;"
        )
        _btip_exp(self.btn_ifade_ekle, "fazb.btn_insert_expr_tip")
        self.btn_ifade_ekle.clicked.connect(self._tekli_ifade_menusu_ac)

        self.btn_telaffuz_sozlugu = _bt_exp(QPushButton(), "fazb.btn_lexicon")
        self.btn_telaffuz_sozlugu.setFixedHeight(28)
        self.btn_telaffuz_sozlugu.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 4px 10px; font-weight: bold;"
        )
        _btip_exp(self.btn_telaffuz_sozlugu, "fazb.btn_lexicon_tip")
        self.btn_telaffuz_sozlugu.clicked.connect(self._telaffuz_sozlugu_penceresi_ac)

        hareke_ust_bar.addStretch()

        self.btn_font_kucult = QPushButton("A-")
        self.btn_font_kucult.setFixedSize(46, 28)
        self.btn_font_kucult.setToolTip(tr('auto.main_window_f36aa6f014'))
        self.btn_font_kucult.clicked.connect(lambda: self._arapca_yazi_boyutunu_degistir(-2))
        hareke_ust_bar.addWidget(self.btn_font_kucult)

        baslangic_punto = oturum_arapca_font_boyutu_getir()
        self.lbl_yazi_boyutu = QLabel(f"{baslangic_punto} pt")
        self.lbl_yazi_boyutu.setAlignment(Qt.AlignCenter)
        self.lbl_yazi_boyutu.setFixedWidth(44)
        self.lbl_yazi_boyutu.setStyleSheet("font-size: 8.5pt; font-weight: bold; color: #0284c7;")
        hareke_ust_bar.addWidget(self.lbl_yazi_boyutu)

        self.btn_font_buyut = QPushButton("A+")
        self.btn_font_buyut.setFixedSize(46, 28)
        self.btn_font_buyut.setToolTip(tr('auto.main_window_ac73eee43c'))
        self.btn_font_buyut.clicked.connect(lambda: self._arapca_yazi_boyutunu_degistir(+2))
        hareke_ust_bar.addWidget(self.btn_font_buyut)

        btn_kopyala = QPushButton(tr('auto.main_window_6d6de4f27e'))
        btn_kopyala.setToolTip(tr('auto.main_window_7e04f6dbb6'))
        btn_kopyala.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.txt_arapca_girdi.toPlainText()))
        hareke_ust_bar.addWidget(btn_kopyala)

        btn_yapistir = QPushButton(tr('auto.main_window_dc418fccb8'))
        btn_yapistir.setToolTip(tr('auto.main_window_57259dcf35'))
        btn_yapistir.clicked.connect(lambda: (self.txt_arapca_girdi.setPlainText(QGuiApplication.clipboard().text()), self._arapca_font_boyutunu_uygula(oturum_arapca_font_boyutu_getir())))
        hareke_ust_bar.addWidget(btn_yapistir)

        btn_temizle_metin = QPushButton(tr('auto.main_window_7f6ce3d179'))
        btn_temizle_metin.setToolTip(tr('auto.main_window_c3be1b14ff'))
        btn_temizle_metin.clicked.connect(lambda: (self.txt_arapca_girdi.clear(), self._arapca_font_boyutunu_uygula(oturum_arapca_font_boyutu_getir())))
        hareke_ust_bar.addWidget(btn_temizle_metin)

        btn_ornek_metin = QPushButton(tr('auto.main_window_f6dcff2d09'))
        btn_ornek_metin.setToolTip(tr('auto.main_window_54ca3e3689'))
        btn_ornek_metin.clicked.connect(self._tekli_ornek_metin_getir)
        hareke_ust_bar.addWidget(btn_ornek_metin)
        a2_v.addLayout(hareke_ust_bar)
        ifade_alt_bar = QHBoxLayout()
        ifade_alt_bar.setContentsMargins(0, 0, 0, 0)
        ifade_alt_bar.setSpacing(6)
        ifade_alt_bar.addWidget(self.btn_ifade_ekle)
        ifade_alt_bar.addWidget(self.btn_telaffuz_sozlugu)

        self.btn_ifade_rehberi = _bt_exp(QPushButton(), "ux4.btn_expr_guide")
        self.btn_ifade_rehberi.setFixedHeight(27)
        self.btn_ifade_rehberi.setStyleSheet(
            "background-color: #0d9488; color: white; border: none; border-radius: 5px; padding: 3px 10px; font-weight: bold;"
        )
        _btip_exp(self.btn_ifade_rehberi, "ux4.btn_expr_guide_tip")
        self.btn_ifade_rehberi.clicked.connect(self._tekli_ifade_rehberi_ac)
        ifade_alt_bar.addWidget(self.btn_ifade_rehberi)

        self.lbl_ifade_canli_ipucu = _bt_exp(QLabel(), "ux4.live_hint_idle")
        self.lbl_ifade_canli_ipucu.setStyleSheet("color: #64748b; font-size: 8.5pt; padding-left: 4px;")
        self.lbl_ifade_canli_ipucu.setWordWrap(True)
        ifade_alt_bar.addWidget(self.lbl_ifade_canli_ipucu, stretch=1)
        a2_v.addLayout(ifade_alt_bar)

        self.hareke_cubugu = QWidget()
        h_layout = QHBoxLayout(self.hareke_cubugu)
        h_layout.setContentsMargins(0, 2, 0, 2)
        h_layout.setSpacing(4)
        harekeler = [
            ("Fetha (ـَ)", "\u064E"),
            ("Kesra (ـِ)", "\u0650"),
            ("Damme (ـُ)", "\u064F"),
            ("Sükûn (ـْ)", "\u0652"),
            ("Şedde (ـّ)", "\u0651"),
            ("Tenvin Fetha (ـً)", "\u064B"),
            ("Tenvin Kesra (ـٍ)", "\u064D"),
            ("Tenvin Damme (ـٌ)", "\u064C"),
            ("Virgül (،)", "، "),
            ("Soru (؟)", "؟"),
        ]
        for etiket, karakter in harekeler:
            b_h = QPushButton(etiket)
            b_h.setFixedHeight(26)
            b_h.clicked.connect(lambda checked=False, ch=karakter: self._metne_hareke_ekle(ch))
            h_layout.addWidget(b_h)
        self.hareke_cubugu.setVisible(False)
        a2_v.addWidget(self.hareke_cubugu)

        self.txt_arapca_girdi = QTextEdit()
        self.txt_arapca_girdi.setLayoutDirection(Qt.RightToLeft)
        self.txt_arapca_girdi.setMinimumHeight(115)
        self.txt_arapca_girdi.setPlainText("أُمِّي مُعَلِّمَةٌ نَشِيطَةٌ تُحِبُّ عَمَلَهَا كَثِيرًا.")
        self.txt_arapca_girdi.textChanged.connect(self._canli_vakif_onizleme_guncelle)
        a2_v.addWidget(self.txt_arapca_girdi, stretch=1)

        vakif_bar = QHBoxLayout()
        self.lbl_vakif = QLabel(tr('auto.main_window_88df6cd3b2'))
        lbl_vakif = self.lbl_vakif
        lbl_vakif.setStyleSheet("color: #10b981; font-size: 9pt;")
        vakif_bar.addWidget(lbl_vakif)
        vakif_bar.addStretch()
        self.lbl_metin_sayac_bilgi = QLabel("")
        self.lbl_metin_sayac_bilgi.setStyleSheet("color: #94a3b8; font-size: 8.4pt; padding: 0 6px;")
        vakif_bar.addWidget(self.lbl_metin_sayac_bilgi)

        self.btn_vakif_sifirla = QPushButton(tr('auto.main_window_16ddf709d7'))
        btn_vakif_sifirla = self.btn_vakif_sifirla
        btn_vakif_sifirla.setFixedHeight(24)
        btn_vakif_sifirla.setToolTip(tr('auto.main_window_45013e2859'))
        btn_vakif_sifirla.clicked.connect(self._canli_vakif_onizleme_guncelle)
        vakif_bar.addWidget(btn_vakif_sifirla)
        a2_v.addLayout(vakif_bar)

        self.edt_akustik_onizleme = QLineEdit()
        self.edt_akustik_onizleme.setLayoutDirection(Qt.RightToLeft)
        self.edt_akustik_onizleme.setFixedHeight(44)
        self.edt_akustik_onizleme.setToolTip(
            tr('auto.main_window_9f2fcce361')
        )
        a2_v.addWidget(self.edt_akustik_onizleme)
        sol_v.addWidget(adim2_kutu, stretch=1)

        self._arapca_font_boyutunu_uygula(baslangic_punto)
        self._yesil_vakif_kutusu_stilini_uygula()

        adim3_kutu = QGroupBox(tr('auto.main_window_2e328b8950'))
        a3_v = QVBoxLayout(adim3_kutu)
        a3_v.setContentsMargins(10, 8, 10, 8)
        a3_v.setSpacing(6)

        self.waveform_widget = StudyoWaveformWidget(self)
        a3_v.addWidget(self.waveform_widget)

        dinle_bar = QHBoxLayout()
        self.btn_tekil_dinle = QPushButton(tr('auto.main_window_22b327a3ec'))
        self.btn_tekil_dinle.setFixedHeight(32)
        self.btn_tekil_dinle.setEnabled(False)
        self.btn_tekil_dinle.clicked.connect(lambda: self.ses_dosyasini_cal(self.son_erkek_veya_tek_ses))
        dinle_bar.addWidget(self.btn_tekil_dinle)

        self.btn_kadin_dinle = QPushButton(tr('auto.main_window_78e8d9d27f'))
        self.btn_kadin_dinle.setFixedHeight(32)
        self.btn_kadin_dinle.setEnabled(False)
        self.btn_kadin_dinle.clicked.connect(lambda: self.ses_dosyasini_cal(self.son_kadin_ses))
        dinle_bar.addWidget(self.btn_kadin_dinle)

        dinle_bar.addStretch()

        btn_klasor_ac = QPushButton(tr('batch.cikti_klasorunu_ac'))
        btn_klasor_ac.setFixedHeight(32)
        btn_klasor_ac.setToolTip(tr('auto.main_window_e39428e8e7'))
        btn_klasor_ac.clicked.connect(self._tekli_cikti_klasorunu_ac)
        dinle_bar.addWidget(btn_klasor_ac)

        self.btn_farkli_kaydet = QPushButton(tr('auto.main_window_d2323de1c2'))
        self.btn_farkli_kaydet.setFixedHeight(32)
        self.btn_farkli_kaydet.setEnabled(False)
        self.btn_farkli_kaydet.setToolTip(tr('auto.main_window_2e7479624a'))
        self.btn_farkli_kaydet.clicked.connect(self._uretilen_sesi_farkli_kaydet)
        dinle_bar.addWidget(self.btn_farkli_kaydet)

        a3_v.addLayout(dinle_bar)
        sol_v.addWidget(adim3_kutu)

        splitter.addWidget(sol_panel)

        # SAĞ PANEL (3 BÖLGELİ: ÜSTTE SABİT MOTOR + ORTADA ÇIKTI + ALTTA SABİT SESLENDİR)
        sag_kapsayici = QWidget()
        sag_kapsayici.setMinimumWidth(390)
        sag_kapsayici.setMaximumWidth(500)
        sag_dis_v = QVBoxLayout(sag_kapsayici)
        sag_dis_v.setContentsMargins(6, 0, 0, 0)
        sag_dis_v.setSpacing(4)

        sag_panel = QWidget()
        sag_v = QVBoxLayout(sag_panel)
        sag_v.setContentsMargins(0, 0, 2, 0)
        sag_v.setSpacing(4)

        motor_kutu = QGroupBox(tr('auto.main_window_84369e8f19'))
        m_v = QVBoxLayout(motor_kutu)
        m_v.setContentsMargins(8, 5, 8, 5)
        m_v.setSpacing(3)

        m_satir = QHBoxLayout()
        m_satir.addWidget(QLabel(tr('longtext.lbl_engine')))
        self.cmb_tekli_motor = QComboBox()
        _kompakt_kutu_ayarla(self.cmb_tekli_motor, 180)
        from ui.i18n_bridge import add_combo_item as _aci_eng
        _aci_eng(self.cmb_tekli_motor, "shared.spark_tts_onerilen_klonlama", "SPARK_ARABIC")
        _aci_eng(self.cmb_tekli_motor, "auto.main_window_ce7e3074e7", "FAST_DIRECT_TTS")
        _aci_eng(self.cmb_tekli_motor, "shared.coqui_xtts_v2_alternatif_dusuk", "XTTS_STUDIO")
        _aci_eng(self.cmb_tekli_motor, "phase3.engine_chatterbox_combo", "CHATTERBOX_MULTI")
        _aci_eng(self.cmb_tekli_motor, "phase3.engine_kokoro_combo", "KOKORO_82M")
        self.cmb_tekli_motor.setToolTip(
            tr('auto.main_window_9dd0e07133')
        )
        aktif_motor = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        idx_m = self.cmb_tekli_motor.findData(aktif_motor)
        if idx_m >= 0:
            self.cmb_tekli_motor.setCurrentIndex(idx_m)
        self.cmb_tekli_motor.currentIndexChanged.connect(self._tekli_motor_secimi_degisti)
        m_satir.addWidget(self.cmb_tekli_motor, stretch=1)
        m_v.addLayout(m_satir)

        self.chk_referans_kullan = QCheckBox(tr('auto.main_window_799d5b8733'))
        self.chk_referans_kullan.setChecked(True)
        self.chk_referans_kullan.setToolTip(tr('auto.main_window_1a8e9baceb'))
        self.chk_referans_kullan.setStyleSheet("font-weight: bold; color: #10b981;")
        self.chk_referans_kullan.toggled.connect(self._referans_veya_cift_secimi_guncelle)
        m_v.addWidget(self.chk_referans_kullan)

        self.chk_cift_uretim = QCheckBox(tr('auto.main_window_f03434627e'))
        self.chk_cift_uretim.setChecked(False)
        self.chk_cift_uretim.setToolTip(tr('auto.main_window_26a061c172'))
        self.chk_cift_uretim.setStyleSheet("font-weight: bold; color: #0284c7;")
        self.chk_cift_uretim.toggled.connect(self._referans_veya_cift_secimi_guncelle)
        m_v.addWidget(self.chk_cift_uretim)

        self.lbl_tek_ses = QLabel(tr('auto.main_window_0d884f3772'))
        self.cmb_tek_ses = QComboBox()
        self.cmb_tek_ses.setToolTip(tr('auto.main_window_c655111457'))
        m_v.addWidget(self.lbl_tek_ses)
        self.cmb_tek_ses.currentIndexChanged.connect(self._tek_ses_karakteri_degisti)
        m_v.addWidget(self.cmb_tek_ses)

        self.lbl_cift_erkek = QLabel(tr('auto.main_window_517d6b86d5'))
        self.cmb_cift_erkek = QComboBox()
        self.lbl_cift_kadin = QLabel(tr('auto.main_window_a71f5f76e3'))
        self.cmb_cift_kadin = QComboBox()
        m_v.addWidget(self.lbl_cift_erkek)
        m_v.addWidget(self.cmb_cift_erkek)
        m_v.addWidget(self.lbl_cift_kadin)
        m_v.addWidget(self.cmb_cift_kadin)

        self.wid_ref_btn_bar = QWidget()
        ref_btn_bar = QHBoxLayout(self.wid_ref_btn_bar)
        ref_btn_bar.setContentsMargins(0, 0, 0, 0)
        ref_btn_bar.setSpacing(6)
        btn_ref_dinle = QPushButton(tr('auto.main_window_6fc1dd3d66'))
        btn_ref_dinle.setFixedHeight(25)
        btn_ref_dinle.setToolTip(tr('auto.main_window_ddc215d47f'))
        btn_ref_dinle.setStyleSheet("background-color: #0284c7; color: white; border: none;")
        btn_ref_dinle.clicked.connect(self._secili_referans_sesini_dinle)
        ref_btn_bar.addWidget(btn_ref_dinle)

        btn_ref_metin_gor = QPushButton(tr('auto.main_window_c5c1ade22f'))
        btn_ref_metin_gor.setFixedHeight(25)
        btn_ref_metin_gor.setToolTip(tr('auto.main_window_6b42a5bfbc'))
        btn_ref_metin_gor.clicked.connect(self._secili_referans_metnini_goster)
        ref_btn_bar.addWidget(btn_ref_metin_gor)
        m_v.addWidget(self.wid_ref_btn_bar)

        from ui.i18n_bridge import add_combo_item as _aci_ov, bind_text as _bt_ov, bind_tooltip as _btip_ov
        self.wid_omnivoice_tasarim = QFrame()
        self.wid_omnivoice_tasarim.setObjectName("omniTasarimKutu")
        self.wid_omnivoice_tasarim.setMinimumHeight(112)
        self.wid_omnivoice_tasarim.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.wid_omnivoice_tasarim.setStyleSheet(
            "QFrame#omniTasarimKutu { border: 1px solid #db2777; border-radius: 6px; padding: 2px; margin-top: 2px; }"
        )
        ov_v = QVBoxLayout(self.wid_omnivoice_tasarim)
        ov_v.setContentsMargins(6, 3, 6, 3)
        ov_v.setSpacing(3)

        ov_ust = QHBoxLayout()
        ov_ust.setSpacing(6)
        lbl_ov_bas = _bt_ov(QLabel(), "fazc.design_box_title")
        lbl_ov_bas.setStyleSheet("color: #db2777; font-weight: bold; font-size: 8.5pt; background: transparent; border: none;")
        ov_ust.addWidget(lbl_ov_bas, stretch=1)
        self.chk_ov_fisilti = _bt_ov(QCheckBox(), "fazc.chk_whisper")
        self.chk_ov_fisilti.toggled.connect(self._ov_elle_degisti)
        ov_ust.addWidget(self.chk_ov_fisilti)
        ov_v.addLayout(ov_ust)

        ov_r0 = QHBoxLayout()
        ov_r0.setSpacing(4)
        ov_r0.addWidget(_bt_ov(QLabel(), "ux17.lbl_preset"))
        self.cmb_ov_hazir_profil = QComboBox()
        self.cmb_ov_hazir_profil.setFixedHeight(25)
        for _pk_i18n, _pk_kod in (
            ("ux17.p_custom", "custom"),
            ("ux17.p_narrator", "narrator"),
            ("ux17.p_anchor", "anchor"),
            ("ux17.p_storyteller", "storyteller"),
            ("ux17.p_youth", "youth"),
            ("ux17.p_child", "child"),
            ("ux17.p_elder", "elder"),
            ("ux17.p_whisper", "whisper"),
        ):
            _aci_ov(self.cmb_ov_hazir_profil, _pk_i18n, _pk_kod)
        _btip_ov(self.cmb_ov_hazir_profil, "ux17.preset_tip")
        self.cmb_ov_hazir_profil.currentIndexChanged.connect(self._ov_hazir_profil_secildi)
        ov_r0.addWidget(self.cmb_ov_hazir_profil, stretch=1)
        ov_v.addLayout(ov_r0)

        ov_r1 = QHBoxLayout()
        ov_r1.setSpacing(4)
        ov_r1.addWidget(_bt_ov(QLabel(), "fazc.lbl_age"))
        self.cmb_ov_yas = QComboBox()
        self.cmb_ov_yas.setFixedHeight(25)
        _aci_ov(self.cmb_ov_yas, "fazc.age_auto", "auto")
        _aci_ov(self.cmb_ov_yas, "fazc.age_child", "child")
        _aci_ov(self.cmb_ov_yas, "fazc.age_teenager", "teenager")
        _aci_ov(self.cmb_ov_yas, "fazc.age_young_adult", "young adult")
        _aci_ov(self.cmb_ov_yas, "fazc.age_middle_aged", "middle-aged")
        _aci_ov(self.cmb_ov_yas, "fazc.age_elderly", "elderly")
        self.cmb_ov_yas.currentIndexChanged.connect(self._ov_elle_degisti)
        ov_r1.addWidget(self.cmb_ov_yas, stretch=1)

        ov_r1.addWidget(_bt_ov(QLabel(), "fazc.lbl_pitch"))
        self.cmb_ov_perde = QComboBox()
        self.cmb_ov_perde.setFixedHeight(25)
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_auto", "auto")
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_vlow", "very low pitch")
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_low", "low pitch")
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_mod", "moderate pitch")
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_high", "high pitch")
        _aci_ov(self.cmb_ov_perde, "fazc.pitch_vhigh", "very high pitch")
        self.cmb_ov_perde.currentIndexChanged.connect(self._ov_elle_degisti)
        ov_r1.addWidget(self.cmb_ov_perde, stretch=1)
        ov_v.addLayout(ov_r1)

        ov_r2 = QHBoxLayout()
        ov_r2.setSpacing(5)
        self.cmb_ov_adim = QComboBox()
        self.cmb_ov_adim.setFixedHeight(26)
        _aci_ov(self.cmb_ov_adim, "fazc.steps_16", 16)
        _aci_ov(self.cmb_ov_adim, "fazc.steps_32", 32)
        _aci_ov(self.cmb_ov_adim, "fazc.steps_48", 48)
        _aci_ov(self.cmb_ov_adim, "ux17.steps_64", 64)
        self.cmb_ov_adim.setCurrentIndex(1)
        ov_r2.addWidget(self.cmb_ov_adim)

        self.btn_tasarim_havuz_kaydet = _bt_ov(QPushButton(), "fazc.btn_lock_to_pool")
        self.btn_tasarim_havuz_kaydet.setFixedHeight(26)
        self.btn_tasarim_havuz_kaydet.setStyleSheet(
            "background-color: #db2777; color: white; border: none; border-radius: 5px; padding: 2px 8px; font-size: 8.3pt; font-weight: bold;"
        )
        _btip_ov(self.btn_tasarim_havuz_kaydet, "fazc.btn_lock_to_pool_tip")
        self.btn_tasarim_havuz_kaydet.clicked.connect(self._son_sesi_karakter_havuzuna_kilitle)
        ov_r2.addWidget(self.btn_tasarim_havuz_kaydet, stretch=1)
        ov_v.addLayout(ov_r2)

        self.wid_omnivoice_tasarim.setVisible(False)
        m_v.addWidget(self.wid_omnivoice_tasarim)
        sag_dis_v.addWidget(motor_kutu)

        cikti_kutu = QGroupBox(tr('auto.main_window_86ae9ffbff'))
        c_v = QVBoxLayout(cikti_kutu)
        c_v.setContentsMargins(8, 5, 8, 5)
        c_v.setSpacing(3)

        from ui.i18n_bridge import add_combo_item, bind_text, bind_tooltip
        c_satir1 = QHBoxLayout()
        c_satir1.setSpacing(6)
        c_satir1.addWidget(bind_text(QLabel(), "ux14.lbl_format"))
        self.cmb_cikti_format = QComboBox()
        self.cmb_cikti_format.addItems(["WAV", "MP3"])
        self.cmb_cikti_format.setToolTip(tr('auto.main_window_c9e8ae80e1'))
        self.cmb_cikti_format.currentTextChanged.connect(self._cikti_formati_degisti_wav_guncelle)
        c_satir1.addWidget(self.cmb_cikti_format)

        self.cmb_wav_hassasiyet = QComboBox()
        add_combo_item(self.cmb_wav_hassasiyet, "faza.wav_16bit", "PCM_16")
        add_combo_item(self.cmb_wav_hassasiyet, "faza.wav_24bit", "PCM_24")
        add_combo_item(self.cmb_wav_hassasiyet, "faza.wav_32float", "FLOAT")
        _kayitli_wh = str(self.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")).upper()
        _idx_wh = self.cmb_wav_hassasiyet.findData(_kayitli_wh)
        if _idx_wh >= 0:
            self.cmb_wav_hassasiyet.setCurrentIndex(_idx_wh)
        bind_tooltip(self.cmb_wav_hassasiyet, "faza.wav_precision_tip")
        self.cmb_wav_hassasiyet.currentIndexChanged.connect(self._wav_hassasiyeti_degisti)
        c_satir1.addWidget(self.cmb_wav_hassasiyet, stretch=1)
        c_v.addLayout(c_satir1)

        c_satir_ad = QHBoxLayout()
        c_satir_ad.setSpacing(6)
        c_satir_ad.addWidget(bind_text(QLabel(), "auto.main_window_154c982637"))
        self.edt_dosya_adi = QLineEdit("studyo_kayit_001")
        self.edt_dosya_adi.setToolTip(tr('auto.main_window_b174201568'))
        c_satir_ad.addWidget(self.edt_dosya_adi, stretch=1)
        c_v.addLayout(c_satir_ad)

        self.chk_ses_dengele = bind_text(QCheckBox(), "ux2.chk_even_volume")
        self.chk_ses_dengele.setChecked(bool(self.config_manager.user_settings.get("ses_dengele_aktif", True)))
        bind_tooltip(self.chk_ses_dengele, "ux2.chk_even_volume_tip")
        self.chk_ses_dengele.toggled.connect(self._ses_dengele_secimi_degisti)
        c_v.addWidget(self.chk_ses_dengele)

        self.wid_tekli_uzman_ayar = QWidget()
        uz_h = QHBoxLayout(self.wid_tekli_uzman_ayar)
        uz_h.setContentsMargins(0, 2, 0, 2)
        uz_h.setSpacing(6)

        self._hiz_kullanici_override: bool = False
        self._temp_kullanici_override: bool = False

        uz_h.addWidget(QLabel(tr('auto.main_window_74fa2716f5')))
        self.spn_tekli_hiz = QDoubleSpinBox()
        self.spn_tekli_hiz.setRange(0.60, 1.25)
        self.spn_tekli_hiz.setSingleStep(0.02)
        self.spn_tekli_hiz.setValue(0.92)
        self.spn_tekli_hiz.setSuffix("x")
        self.spn_tekli_hiz.setToolTip(
            tr('auto.main_window_9e06f0211f')
        )
        self.spn_tekli_hiz.valueChanged.connect(lambda _v: setattr(self, "_hiz_kullanici_override", True))
        uz_h.addWidget(self.spn_tekli_hiz, stretch=1)

        self.lbl_tekli_temp = QLabel(tr("fazb.lbl_temp_short"))
        uz_h.addWidget(self.lbl_tekli_temp)
        self.spn_tekli_temp = QDoubleSpinBox()
        self.spn_tekli_temp.setRange(0.25, 0.85)
        self.spn_tekli_temp.setSingleStep(0.01)
        self.spn_tekli_temp.setValue(0.55)
        self.spn_tekli_temp.setToolTip(
            tr('auto.main_window_90b5c09bba')
        )
        self.spn_tekli_temp.valueChanged.connect(lambda _v: setattr(self, "_temp_kullanici_override", True))
        uz_h.addWidget(self.spn_tekli_temp, stretch=1)
        c_v.addWidget(self.wid_tekli_uzman_ayar)

        self.wid_tohum_bar = QWidget()
        tohum_h = QHBoxLayout(self.wid_tohum_bar)
        tohum_h.setContentsMargins(0, 1, 0, 1)
        tohum_h.setSpacing(6)
        self.chk_tohum_kilitle = bind_text(QCheckBox(), "faza.chk_lock_seed")
        self.chk_tohum_kilitle.setChecked(False)
        bind_tooltip(self.chk_tohum_kilitle, "faza.seed_tip")
        tohum_h.addWidget(self.chk_tohum_kilitle)

        self.spn_tekli_tohum = QSpinBox()
        self.spn_tekli_tohum.setRange(1, 999_999_999)
        self.spn_tekli_tohum.setValue(42)
        self.spn_tekli_tohum.setLayoutDirection(Qt.LeftToRight)
        bind_tooltip(self.spn_tekli_tohum, "faza.seed_tip")
        tohum_h.addWidget(self.spn_tekli_tohum, stretch=1)

        self.btn_tohum_rastgele = QPushButton("🎲")
        self.btn_tohum_rastgele.setFixedSize(30, 26)
        bind_tooltip(self.btn_tohum_rastgele, "faza.btn_random_seed_tip")
        self.btn_tohum_rastgele.clicked.connect(self._yeni_rastgele_tohum_uret)
        tohum_h.addWidget(self.btn_tohum_rastgele)
        c_v.addWidget(self.wid_tohum_bar)
        self._cikti_formati_degisti_wav_guncelle(self.cmb_cikti_format.currentText())

        self.chk_otomatik_numaralandir = QCheckBox(tr('auto.main_window_7f6bceaf31'))
        self.chk_otomatik_numaralandir.setChecked(False)
        self.chk_otomatik_numaralandir.setToolTip(tr('auto.main_window_74d25972fa'))
        c_v.addWidget(self.chk_otomatik_numaralandir)

        self.chk_zaman_damgasi_ekle = QCheckBox(tr('auto.main_window_af29d4cc90'))
        self.chk_zaman_damgasi_ekle.setChecked(False)
        self.chk_zaman_damgasi_ekle.setToolTip(
            tr('auto.main_window_bc530ff484')
        )
        c_v.addWidget(self.chk_zaman_damgasi_ekle)
        sag_v.addWidget(cikti_kutu)

        aksiyon_bar = QHBoxLayout()
        self.btn_seslendir = QPushButton(tr('auto.main_window_bc80562ff9'))
        self.btn_seslendir.setFixedHeight(36)
        self.btn_seslendir.setToolTip(tr('auto.main_window_90fd63816e'))
        self.btn_seslendir.setStyleSheet(
            "background-color: #10b981; color: white; border: none; border-radius: 7px; font-size: 11pt; font-weight: bold;"
        )
        self.btn_seslendir.clicked.connect(self._tekli_sentez_baslat)
        aksiyon_bar.addWidget(self.btn_seslendir, stretch=1)

        self.btn_tekli_durdur = QPushButton(tr('common.stop'))
        self.btn_tekli_durdur.setFixedHeight(36)
        self.btn_tekli_durdur.setEnabled(False)
        self.btn_tekli_durdur.setToolTip(tr('auto.main_window_b7ad9887c5'))
        self.btn_tekli_durdur.setStyleSheet(
            'QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }'
        )
        self.btn_tekli_durdur.clicked.connect(self._tekli_sentez_durdur)
        aksiyon_bar.addWidget(self.btn_tekli_durdur)
        sag_dis_v.addLayout(aksiyon_bar)

        self.btn_alternatif_uret = QPushButton(tr('auto.main_window_f313321797'))
        self.btn_alternatif_uret.setFixedHeight(25)
        self.btn_alternatif_uret.setToolTip(tr('auto.main_window_4b24100404'))
        self.btn_alternatif_uret.clicked.connect(self._alternatif_tonlamayla_uret)
        sag_dis_v.addWidget(self.btn_alternatif_uret)

        durum_kutu = QGroupBox(tr('auto.main_window_d95129d31a'))
        d_v = QVBoxLayout(durum_kutu)
        d_v.setContentsMargins(8, 5, 8, 5)
        d_v.setSpacing(4)

        self.progress_tekli = QProgressBar()
        self.progress_tekli.setFixedHeight(20)
        self.progress_tekli.setRange(0, 100)
        self.progress_tekli.setValue(0)
        self.progress_tekli.setFormat(tr('longtext.progress_ready'))
        d_v.addWidget(self.progress_tekli)

        durum_alt_h = QHBoxLayout()
        durum_alt_h.setContentsMargins(0, 0, 0, 0)
        durum_alt_h.setSpacing(6)
        self.lbl_tekli_sonuc = QLabel(tr('auto.main_window_85f1f775e9'))
        self.lbl_tekli_sonuc.setWordWrap(True)
        self.lbl_tekli_sonuc.setStyleSheet("font-size: 8.4pt; color: #10b981;")
        durum_alt_h.addWidget(self.lbl_tekli_sonuc, stretch=1)

        btn_log_gor = QPushButton(tr('auto.main_window_46c147ec6e'))
        btn_log_gor.setFixedHeight(24)
        btn_log_gor.setToolTip(tr('auto.main_window_0c00f16427'))
        btn_log_gor.clicked.connect(self._teknik_log_penceresi_ac)
        durum_alt_h.addWidget(btn_log_gor)
        d_v.addLayout(durum_alt_h)

        sag_v.addStretch()

        sag_scroll = QScrollArea()
        sag_scroll.setWidgetResizable(True)
        sag_scroll.setFrameShape(QFrame.NoFrame)
        sag_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sag_scroll.setStyleSheet('QScrollArea { background: transparent; border: none; }')
        sag_scroll.setWidget(sag_panel)

        sag_dis_v.insertWidget(1, sag_scroll, stretch=1)
        sag_dis_v.addWidget(durum_kutu)
        splitter.addWidget(sag_kapsayici)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        self._referans_kombolarini_doldur()
        self._referans_veya_cift_secimi_guncelle()
        self._tekli_mod_degisti()
        self._sentez_dili_arayuzunu_uygula(ornek_guncelle=False)
        return sayfa

    def _tekli_metni_otomatik_harekele(self) -> None:
        mevcut = self.txt_arapca_girdi.toPlainText().strip()
        if not mevcut:
            QMessageBox.information(self, tr('dialogue.metin_bos'), tr('auto.main_window_86b3cff3fc'))
            return
        harekeli, kaynak = ArapcaHarekelemeMotoru.metni_otomatik_harekele(mevcut)
        if harekeli:
            self.txt_arapca_girdi.setPlainText(harekeli)
            self.lbl_durum_cubugu.setText(tr('auto.main_window_ddaee68e97', v0=kaynak))

    # ------------------------------------------------------------------
    # SEKME 2: REFERANS SES HAVUZU YÖNETİMİ
    # ------------------------------------------------------------------
    def _sekme_2_referans_havuzu_olustur(self) -> QWidget:
        sayfa = QWidget()
        v = QVBoxLayout(sayfa)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(8)

        ust = QHBoxLayout()
        from ui.tab_shared import _sentez_dili_secici_olustur
        _lbl_rd, self.cmb_ref_sentez_dili = _sentez_dili_secici_olustur(self, 'cmb_ref_sentez_dili', 168)
        ust.addWidget(_lbl_rd)
        ust.addWidget(self.cmb_ref_sentez_dili)
        ust.addSpacing(8)
        ust.addWidget(QLabel(tr('auto.main_window_31a044fd05')))
        ust.addStretch()

        btn_on_temizle_hepsi = QPushButton(tr('auto.main_window_1f246ec425'))
        btn_on_temizle_hepsi.setToolTip(tr('auto.main_window_4309faca3e'))
        btn_on_temizle_hepsi.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 12px;")
        btn_on_temizle_hepsi.clicked.connect(self._tum_referanslari_on_temizle)
        ust.addWidget(btn_on_temizle_hepsi)

        btn_ozel_ekle = QPushButton(tr('auto.main_window_06232f401a'))
        btn_ozel_ekle.setToolTip(tr('auto.main_window_9dd6197da2'))
        btn_ozel_ekle.setStyleSheet("background-color: #059669; color: white; padding: 6px 14px;")
        btn_ozel_ekle.clicked.connect(self._ozel_referans_ses_ekle_diyalogu)
        ust.addWidget(btn_ozel_ekle)

        btn_secili_sil = QPushButton(tr('auto.main_window_ff9f8cd52c'))
        btn_secili_sil.setToolTip(tr('auto.main_window_765cadd4ea'))
        btn_secili_sil.clicked.connect(self._secili_ozel_sesi_sil)
        ust.addWidget(btn_secili_sil)
        v.addLayout(ust)

        self.tablo_ses_havuzu = QTableWidget(0, 6)
        self.tablo_ses_havuzu.verticalHeader().setDefaultSectionSize(40)
        from ui.i18n_bridge import bind_header_labels as _bhl_t2
        _bhl_t2(self.tablo_ses_havuzu, [
            "ux16.col_id", "auto.main_window_c2f80747a8", "ux16.col_gender_cat",
            "auto.main_window_d9ed200f75", "auto.main_window_b846f469ae", "wizard.islem"
        ])
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tablo_ses_havuzu.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        v.addWidget(self.tablo_ses_havuzu, stretch=1)

        alt = QHBoxLayout()
        btn_klasor_ozel = QPushButton(tr('auto.main_window_ba28dc54cb'))
        btn_klasor_ozel.clicked.connect(lambda: os.startfile(str(self.config_manager.custom_voices_dir)) if os.name == "nt" else None)
        alt.addWidget(btn_klasor_ozel)
        alt.addStretch()

        self.btn_ref_metin_kaydet = QPushButton(tr('auto.main_window_d8ee3f9097'))
        btn_metin_kaydet = self.btn_ref_metin_kaydet
        btn_metin_kaydet.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 14px;")
        btn_metin_kaydet.clicked.connect(self._referans_tablo_metinlerini_kaydet)
        alt.addWidget(btn_metin_kaydet)
        v.addLayout(alt)

        self._referans_havuzu_tablosunu_yenile()
        return sayfa

    # ------------------------------------------------------------------
    # SEKME 3: 18+ PARAMETRELİ TAM STÜDYO DSP & PRESET İNCE AYAR PANELİ
    # ------------------------------------------------------------------
    def _sekme_3_dsp_ve_preset_olustur(self) -> QWidget:
        sayfa = QWidget()
        v = QVBoxLayout(sayfa)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(8)

        ust_v = QVBoxLayout()
        ust_v.setSpacing(6)

        ust_satir1 = QHBoxLayout()
        ust_satir1.setSpacing(8)
        from ui.tab_shared import _sentez_dili_secici_olustur
        _lbl_p3d, self.cmb_preset_sentez_dili = _sentez_dili_secici_olustur(self, 'cmb_preset_sentez_dili', 168)
        ust_satir1.addWidget(_lbl_p3d)
        ust_satir1.addWidget(self.cmb_preset_sentez_dili)
        self.lbl_sekme3_baglam = QLabel('')
        self.lbl_sekme3_baglam.setObjectName('lbl_sekme3_baglam')
        self.lbl_sekme3_baglam.setStyleSheet(
            'background-color: #0f172a; color: #38bdf8; border: 1px solid #0284c7; '
            'border-radius: 5px; padding: 4px 10px; font-size: 8.4pt; font-weight: bold;'
        )
        ust_satir1.addWidget(self.lbl_sekme3_baglam)
        ust_satir1.addStretch()

        btn_fabrika_don = QPushButton(tr('auto.main_window_b0b446b578'))
        btn_fabrika_don.setToolTip(tr('auto.main_window_4f171996b2'))
        btn_fabrika_don.clicked.connect(self._secili_preseti_sifirla)
        ust_satir1.addWidget(btn_fabrika_don)

        btn_tumunu_sifirla = QPushButton(tr('auto.main_window_0fe2a1e2e4'))
        btn_tumunu_sifirla.setToolTip(tr('auto.main_window_15a0280d0b'))
        btn_tumunu_sifirla.setStyleSheet("background-color: #dc2626; color: white;")
        btn_tumunu_sifirla.clicked.connect(self._tum_presetleri_sifirla)
        ust_satir1.addWidget(btn_tumunu_sifirla)
        ust_v.addLayout(ust_satir1)

        ust_satir2 = QHBoxLayout()
        ust_satir2.setSpacing(8)
        self.cmb_preset_sec = QComboBox()
        from ui.i18n_bridge import add_combo_item as _aci_p3
        for kod in ["tek_kelime", "cumle", "atasozu", "diyalog", "uzun_metin"]:
            p = self.config_manager.get_preset(kod)
            _aci_p3(self.cmb_preset_sec, f"preset.{kod}.baslik", kod, default=p["baslik"])
        self.cmb_preset_sec.setCurrentIndex(1)
        self.cmb_preset_sec.currentIndexChanged.connect(self._preset_secimi_degisti_3_sekme)

        ust_satir2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_81e611fe81'), "preset_modu", self.cmb_preset_sec))
        ust_satir2.addWidget(self.cmb_preset_sec, stretch=1)

        btn_rehber_tumu = QPushButton(tr('auto.main_window_ecd054cd91'))
        btn_rehber_tumu.setToolTip(tr('auto.main_window_27bdf24119'))
        btn_rehber_tumu.setStyleSheet("background-color: #0284c7; color: white;")
        btn_rehber_tumu.clicked.connect(lambda: self._parametre_bilgi_penceresi_ac("hiz"))
        ust_satir2.addWidget(btn_rehber_tumu)
        ust_v.addLayout(ust_satir2)
        v.addLayout(ust_v)

        sentez_kutu = QGroupBox(tr('auto.main_window_b4f77682e8'))
        g1 = QGridLayout(sentez_kutu)
        g1.setSpacing(8)

        self.spn_p_hiz = QDoubleSpinBox()
        self.spn_p_hiz.setRange(0.60, 1.25)
        self.spn_p_hiz.setSingleStep(0.02)

        self.spn_p_temp = QDoubleSpinBox()
        self.spn_p_temp.setRange(0.25, 0.85)
        self.spn_p_temp.setSingleStep(0.01)

        self.spn_p_topk = QSpinBox()
        self.spn_p_topk.setRange(15, 80)

        self.spn_p_topp = QDoubleSpinBox()
        self.spn_p_topp.setRange(0.70, 0.95)
        self.spn_p_topp.setSingleStep(0.01)

        self.spn_p_min_tok = QSpinBox()
        self.spn_p_min_tok.setRange(8, 90)

        self.spn_p_max_tok = QSpinBox()
        self.spn_p_max_tok.setRange(120, 1200)

        self.cmb_p_kelime_turu = QComboBox()
        for _kt_kod in ("genel", "isim", "fiil"):
            _aci_p3(self.cmb_p_kelime_turu, f"word_type.{_kt_kod}", _kt_kod, default=_kt_kod)

        self.cmb_p_format = QComboBox()
        self.cmb_p_format.addItems(["wav", "mp3"])

        self.spn_p_birlesik_bosluk = QSpinBox()
        self.spn_p_birlesik_bosluk.setRange(100, 1500)
        self.spn_p_birlesik_bosluk.setSingleStep(50)
        self.spn_p_birlesik_bosluk.setSuffix(" ms")

        g1.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_bbb72dbf7f'), "hiz", self.spn_p_hiz), 0, 0)
        g1.addWidget(self.spn_p_hiz, 0, 1)
        g1.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_bf86ad9381'), "temperature", self.spn_p_temp), 0, 2)
        g1.addWidget(self.spn_p_temp, 0, 3)
        g1.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_096d90eb6a'), "top_k", self.spn_p_topk), 0, 4)
        g1.addWidget(self.spn_p_topk, 0, 5)

        g1.addWidget(self._etiket_ve_info_olustur("Top-P (Nucleus):", "top_p", self.spn_p_topp), 1, 0)
        g1.addWidget(self.spn_p_topp, 1, 1)
        self.wid_lbl_min_tok = self._etiket_ve_info_olustur(tr("ux13.lbl_min_tokens"), "min_tokens", self.spn_p_min_tok)
        g1.addWidget(self.wid_lbl_min_tok, 1, 2)
        g1.addWidget(self.spn_p_min_tok, 1, 3)
        self.wid_lbl_max_tok = self._etiket_ve_info_olustur(tr("ux13.lbl_max_tokens"), "max_tokens", self.spn_p_max_tok)
        g1.addWidget(self.wid_lbl_max_tok, 1, 4)
        g1.addWidget(self.spn_p_max_tok, 1, 5)

        self.wid_lbl_kelime_turu = self._etiket_ve_info_olustur(tr('auto.main_window_d7f9f0ca75'), "kelime_turu", self.cmb_p_kelime_turu)
        g1.addWidget(self.wid_lbl_kelime_turu, 2, 0)
        g1.addWidget(self.cmb_p_kelime_turu, 2, 1)
        g1.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_dfe6e42797'), "varsayilan_format", self.cmb_p_format), 2, 2)
        g1.addWidget(self.cmb_p_format, 2, 3)
        g1.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_095d718ed5'), "birlesik_bosluk_ms", self.spn_p_birlesik_bosluk), 2, 4)
        g1.addWidget(self.spn_p_birlesik_bosluk, 2, 5)

        chk_bar = QHBoxLayout()
        self.chk_p_cift = QCheckBox(tr('auto.main_window_41e82afaf2'))
        chk_bar.addWidget(self.chk_p_cift)
        chk_bar.addWidget(self._etiket_ve_info_olustur("", "cift_uretim_erkek_kadin", self.chk_p_cift))
        chk_bar.addSpacing(18)

        self.chk_p_hikmet = QCheckBox(tr('params.hikmetli_tefekkur_duragi_ekle'))
        chk_bar.addWidget(self.chk_p_hikmet)
        chk_bar.addWidget(self._etiket_ve_info_olustur("", "hikmetli_durak_ekle", self.chk_p_hikmet))
        chk_bar.addSpacing(18)

        self.chk_p_dinamik = QCheckBox(tr('auto.main_window_826f9c3fd5'))
        chk_bar.addWidget(self.chk_p_dinamik)
        chk_bar.addWidget(self._etiket_ve_info_olustur("", "dinamik_tonlama", self.chk_p_dinamik))

        chk_bar.addStretch()
        g1.addLayout(chk_bar, 3, 0, 1, 6)
        v.addWidget(sentez_kutu)

        self.lbl_sekme3_dsp_mod_bilgi = QLabel()
        self.lbl_sekme3_dsp_mod_bilgi.setWordWrap(True)
        self.lbl_sekme3_dsp_mod_bilgi.setStyleSheet("background-color: #0f172a; color: #38bdf8; border: 1px solid #0284c7; border-radius: 6px; padding: 6px 10px; font-size: 8.6pt; font-weight: bold;")
        v.addWidget(self.lbl_sekme3_dsp_mod_bilgi)

        dsp_kutu = QGroupBox(tr('auto.main_window_c5d1a9b4a6'))
        g2 = QGridLayout(dsp_kutu)
        g2.setSpacing(8)

        self.spn_dsp_hp = QDoubleSpinBox()
        self.spn_dsp_hp.setRange(40.0, 200.0)
        self.spn_dsp_hp.setSuffix(" Hz")

        self.spn_dsp_lp = QDoubleSpinBox()
        self.spn_dsp_lp.setRange(6000.0, 11800.0)
        self.spn_dsp_lp.setSuffix(" Hz")

        self.spn_dsp_gate = QDoubleSpinBox()
        self.spn_dsp_gate.setDecimals(3)
        self.spn_dsp_gate.setRange(0.000, 0.080)
        self.spn_dsp_gate.setSingleStep(0.004)

        self.spn_dsp_aktif_esik = QDoubleSpinBox()
        self.spn_dsp_aktif_esik.setDecimals(3)
        self.spn_dsp_aktif_esik.setRange(0.005, 0.080)
        self.spn_dsp_aktif_esik.setSingleStep(0.004)

        self.spn_dsp_bas_pay = QDoubleSpinBox()
        self.spn_dsp_bas_pay.setRange(25.0, 95.0)
        self.spn_dsp_bas_pay.setSuffix(" ms")

        self.spn_dsp_son_pay = QDoubleSpinBox()
        self.spn_dsp_son_pay.setRange(120.0, 420.0)
        self.spn_dsp_son_pay.setSuffix(" ms")

        self.spn_dsp_drive = QDoubleSpinBox()
        self.spn_dsp_drive.setRange(1.00, 1.18)
        self.spn_dsp_drive.setSingleStep(0.01)

        self.spn_dsp_fade = QDoubleSpinBox()
        self.spn_dsp_fade.setRange(2.0, 60.0)
        self.spn_dsp_fade.setSuffix(" ms")

        self.spn_dsp_tepe = QDoubleSpinBox()
        self.spn_dsp_tepe.setDecimals(3)
        self.spn_dsp_tepe.setRange(0.500, 0.980)
        self.spn_dsp_tepe.setSingleStep(0.010)

        g2.addWidget(self._etiket_ve_info_olustur(tr("ux13.lbl_high_pass"), "hp_freq", self.spn_dsp_hp), 0, 0)
        g2.addWidget(self.spn_dsp_hp, 0, 1)
        g2.addWidget(self._etiket_ve_info_olustur(tr("ux13.lbl_low_pass"), "lp_freq", self.spn_dsp_lp), 0, 2)
        g2.addWidget(self.spn_dsp_lp, 0, 3)
        g2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_4d82e16697'), "gate_esigi", self.spn_dsp_gate), 0, 4)
        g2.addWidget(self.spn_dsp_gate, 0, 5)

        g2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_035bcfb529'), "aktif_esik_katsayi", self.spn_dsp_aktif_esik), 1, 0)
        g2.addWidget(self.spn_dsp_aktif_esik, 1, 1)
        g2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_874df6228f'), "bas_pay_ms", self.spn_dsp_bas_pay), 1, 2)
        g2.addWidget(self.spn_dsp_bas_pay, 1, 3)
        g2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_9cca6b818f'), "son_pay_ms", self.spn_dsp_son_pay), 1, 4)
        g2.addWidget(self.spn_dsp_son_pay, 1, 5)

        g2.addWidget(self._etiket_ve_info_olustur(tr("ux13.lbl_tanh_drive"), "drive", self.spn_dsp_drive), 2, 0)
        g2.addWidget(self.spn_dsp_drive, 2, 1)
        g2.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_b7f04d9f94'), "fade_ms", self.spn_dsp_fade), 2, 2)
        g2.addWidget(self.spn_dsp_fade, 2, 3)
        g2.addWidget(self._etiket_ve_info_olustur(tr("ux13.lbl_peak_norm"), "tepe_normalizasyon", self.spn_dsp_tepe), 2, 4)
        g2.addWidget(self.spn_dsp_tepe, 2, 5)

        from ui.i18n_bridge import bind_text as _bt_dsp
        dsp_faza_bar = QHBoxLayout()
        dsp_faza_bar.setSpacing(12)
        self.chk_dsp_lufs = _bt_dsp(QCheckBox(), "faza.chk_lufs_enable")
        self.chk_dsp_lufs.setChecked(True)
        dsp_faza_bar.addWidget(self.chk_dsp_lufs)

        self.spn_dsp_hedef_lufs = QDoubleSpinBox()
        self.spn_dsp_hedef_lufs.setRange(-24.0, -14.0)
        self.spn_dsp_hedef_lufs.setSingleStep(0.5)
        self.spn_dsp_hedef_lufs.setDecimals(1)
        self.spn_dsp_hedef_lufs.setValue(-18.5)
        self.spn_dsp_hedef_lufs.setSuffix(" LUFS")
        self.spn_dsp_hedef_lufs.setLayoutDirection(Qt.LeftToRight)
        dsp_faza_bar.addWidget(self._etiket_ve_info_olustur(tr("faza.lbl_target_lufs"), "hedef_lufs", self.spn_dsp_hedef_lufs))
        self.chk_dsp_lufs.toggled.connect(self.spn_dsp_hedef_lufs.setEnabled)
        dsp_faza_bar.addWidget(self.spn_dsp_hedef_lufs)
        dsp_faza_bar.addSpacing(16)

        self.chk_dsp_ic_bosluk = _bt_dsp(QCheckBox(), "faza.chk_postprocess_gaps")
        self.chk_dsp_ic_bosluk.setChecked(True)
        dsp_faza_bar.addWidget(self.chk_dsp_ic_bosluk)
        dsp_faza_bar.addWidget(self._etiket_ve_info_olustur("", "ic_bosluk_sikistir", self.chk_dsp_ic_bosluk))
        dsp_faza_bar.addStretch()
        g2.addLayout(dsp_faza_bar, 3, 0, 1, 6)
        v.addWidget(dsp_kutu)

        genel_kutu = QGroupBox(tr('auto.main_window_eb3681e103'))
        g3_dis = QVBoxLayout(genel_kutu)
        g3_dis.setSpacing(6)
        g3 = QHBoxLayout()
        g3.setSpacing(8)
        self.edt_genel_cikti_klasor = QLineEdit(str(self.config_manager.get_default_output_dir()))
        self.edt_genel_cikti_klasor.setLayoutDirection(Qt.LeftToRight)
        g3.addWidget(self._etiket_ve_info_olustur(tr('auto.main_window_f65fd71fa7'), "varsayilan_cikti_klasoru", self.edt_genel_cikti_klasor))
        g3.addWidget(self.edt_genel_cikti_klasor, stretch=1)

        btn_genel_klasor_sec = QPushButton(tr('auto.main_window_c374938d84'))
        btn_genel_klasor_sec.clicked.connect(self._genel_cikti_klasoru_sec)
        g3.addWidget(btn_genel_klasor_sec)
        g3_dis.addLayout(g3)

        g3_alt = QHBoxLayout()
        g3_alt.setSpacing(18)
        self.chk_tekli_bitis_oynat = QCheckBox(tr('auto.main_window_4c4a870b10'))
        self.chk_tekli_bitis_oynat.setToolTip(tr('auto.main_window_3465d4ece0'))
        self.chk_tekli_bitis_oynat.setChecked(
            bool(self.config_manager.user_settings.get("otomatik_oynat_tekli", True))
        )
        g3_alt.addWidget(self.chk_tekli_bitis_oynat)

        self.chk_toplu_bitis_oynat = QCheckBox(tr('auto.main_window_806348f347'))
        self.chk_toplu_bitis_oynat.setToolTip(tr('auto.main_window_6f512070f0'))
        self.chk_toplu_bitis_oynat.setChecked(
            bool(self.config_manager.user_settings.get("otomatik_oynat_toplu_bitis", False))
        )
        g3_alt.addWidget(self.chk_toplu_bitis_oynat)
        g3_alt.addStretch()
        g3_dis.addLayout(g3_alt)
        v.addWidget(genel_kutu)

        btn_preset_kaydet = QPushButton(tr('auto.main_window_178908da3c'))
        btn_preset_kaydet.setFixedHeight(36)
        btn_preset_kaydet.setToolTip(tr('auto.main_window_5a966c761f'))
        btn_preset_kaydet.setStyleSheet("background-color: #059669; color: white; font-weight: bold;")
        btn_preset_kaydet.clicked.connect(self._preset_ayarlarini_kaydet)
        v.addWidget(btn_preset_kaydet)
        v.addStretch()

        self._preset_ayarlari_forma_yukle()
        return sayfa

    # ------------------------------------------------------------------
    # TEMA, GÖRÜNÜM MODU VE SENKRONİZASYON METOTLARI
    # ------------------------------------------------------------------
    def _tema_degistir(self) -> None:
        yeni_tema = "aydinlik" if self.tema_modu == "koyu" else "koyu"
        self._temayi_uygula(yeni_tema)

    def _temayi_uygula(self, tema_kodu: str) -> None:
        self.tema_modu = tema_kodu
        self.config_manager.user_settings["tema_modu"] = tema_kodu
        self.config_manager.save_user_settings()

        _qss = studyo_tema_qss_olustur(tema_kodu)
        self.setStyleSheet(_qss)
        koyu_mu = (tema_kodu != "aydinlik")
        _app = QApplication.instance()
        if _app is not None:
            _pal = _app.palette()
            _pal.setColor(QPalette.ToolTipBase, QColor('#0f172a' if koyu_mu else '#ffffff'))
            _pal.setColor(QPalette.ToolTipText, QColor('#f8fafc' if koyu_mu else '#0f172a'))
            _app.setPalette(_pal)
            _tip_qss = (
                'QToolTip { background-color: #0f172a; color: #f8fafc; border: 1px solid #38bdf8; padding: 6px; border-radius: 5px; }'
                if koyu_mu
                else 'QToolTip { background-color: #ffffff; color: #0f172a; border: 1px solid #0284c7; padding: 6px; border-radius: 5px; }'
            )
            _app.setStyleSheet(_tip_qss)

        if hasattr(self, "btn_tema"):
            self.btn_tema.setText("☀️" if koyu_mu else "🌙")
            self.btn_tema.setToolTip(
                tr('auto.main_window_b4aec27325') if koyu_mu else tr('auto.main_window_a8e48dd2fb')
            )

        if hasattr(self, "waveform_widget"):
            self.waveform_widget.tema_ayarla(koyu_mu)

        self._arapca_font_boyutunu_uygula(oturum_arapca_font_boyutu_getir())
        self._yesil_vakif_kutusu_stilini_uygula()

        if hasattr(self, "sekme_4_toplu"):
            self.sekme_4_toplu.tema_guncelle(tema_kodu)
        if hasattr(self, "sekme_5_diyalog"):
            self.sekme_5_diyalog.tema_guncelle(tema_kodu)
        if hasattr(self, "_sekme3_info_ipuclarini_yenile"):
            self._sekme3_info_ipuclarini_yenile()
        if hasattr(self, "tablo_ses_havuzu"):
            self._referans_havuzu_tablosunu_yenile()

    def _gorunum_modu_degistir(self) -> None:
        self._gorunum_modunu_uygula(not self.uzman_mod)

    def _gorunum_modunu_uygula(self, uzman_mi: bool) -> None:
        self.uzman_mod = uzman_mi
        self.config_manager.user_settings["uzman_mod_aktif"] = uzman_mi
        self.config_manager.save_user_settings()

        if uzman_mi:
            self.btn_gorunum_modu.setText(tr('toolbar.expert_mode'))
            self.btn_gorunum_modu.setStyleSheet("background-color: #0284c7; color: white; padding: 5px 10px; font-weight: bold;")
        else:
            self.btn_gorunum_modu.setText(tr('toolbar.easy_mode'))
            self.btn_gorunum_modu.setStyleSheet("background-color: #059669; color: white; padding: 5px 10px; font-weight: bold;")

        self.ana_tabs.setTabVisible(2, uzman_mi)
        if hasattr(self, "wid_tekli_uzman_ayar"):
            self.wid_tekli_uzman_ayar.setVisible(uzman_mi)
        if hasattr(self, "wid_tohum_bar"):
            self.wid_tohum_bar.setVisible(uzman_mi)
        if hasattr(self, "sekme_4_toplu"):
            self.sekme_4_toplu.uzman_mod_guncelle(uzman_mi)

    def gpu_durumunu_guncelle(self) -> None:
        bilgi = gpu_vram_durumu_getir()
        if bilgi.get("aktif"):
            kisa_ad = str(bilgi.get("cihaz_adi", "GPU")).replace("NVIDIA GeForce ", "").replace(" Laptop GPU", "")
            anlik_c = gpu_sicakligi_oku()
            c_ek = f" | 🌡️ \u200e{anlik_c}°C\u200e" if anlik_c is not None else ""
            kullanilan = float(bilgi.get("kullanilan_gb", 0.0))
            toplam = float(bilgi.get("toplam_gb", 0.0))
            bos = float(bilgi.get("bos_gb", 0.0))
            if kullanilan >= 0.4:
                bellek_str = f"VRAM: {kullanilan:.1f}/{toplam:.1f} GB"
            else:
                bellek_str = tr('auto.main_window_22e02cb049', v0=f'{bos:.1f}', v1=f'{toplam:.1f}')
            self.lbl_gpu_durum.setText(f"🚀 {kisa_ad} | {bellek_str}{c_ek}")
            if anlik_c is not None and anlik_c >= 74:
                self.lbl_gpu_durum.setStyleSheet(
                    "background-color: #7c2d12; color: #fef3c7; border: 1px solid #f59e0b; "
                    "border-radius: 6px; padding: 4px 10px; font-weight: bold; font-size: 8.5pt;"
                )
            else:
                self.lbl_gpu_durum.setStyleSheet(
                    "background-color: #111827; color: #10b981; border: 1px solid #1e293b; "
                    "border-radius: 6px; padding: 4px 10px; font-weight: bold; font-size: 8.5pt;"
                )
            _tk = str(bilgi.get("onerilen_profil", "HAFIF_4_6GB"))
            self.lbl_gpu_durum.setToolTip(
                tr(
                    "ux16.gpu_tip_active",
                    dev=bilgi.get("cihaz_adi", "GPU"),
                    used=f"{kullanilan:.2f}",
                    free=f"{bos:.1f}",
                    total=f"{toplam:.1f}",
                    tier_title=tr(f"hw_tier.{_tk}.title", ""),
                    tier_desc=tr(f"hw_tier.{_tk}.desc", ""),
                )
            )
        else:
            self.lbl_gpu_durum.setProperty("lvTextKey", None)
            self.lbl_gpu_durum.setText(tr("ux16.badge_cpu_mode"))
            self.lbl_gpu_durum.setToolTip(f"{tr('hw_tier.CPU_MODU.title')} — {tr('hw_tier.CPU_MODU.desc')}")

    def _gpu_optimize_diyalogu_ac(self) -> None:
        dlg = GpuKademeSecimDialog(self.config_manager, self.studyo_motor, parent=self)
        dlg.exec()
        self.gpu_durumunu_guncelle()

    def motor_hazirlik_kontrol_et(self, motor_kodu: str) -> Optional[str]:
        from core.language_phonetics import GLOBAL_MODEL_SPECS, model_yerelde_hazir_mi
        kod = str(motor_kodu or "SPARK_ARABIC").strip()
        if kod == "FAST_DIRECT_TTS" or model_yerelde_hazir_mi(kod):
            return kod

        spec = next((m for m in GLOBAL_MODEL_SPECS if m["kod"] == kod), None)
        motor_ad = tr(spec["title_key"]) if spec and spec.get("title_key") else kod

        kutusu = QMessageBox(self)
        kutusu.setIcon(QMessageBox.Warning)
        kutusu.setWindowTitle(tr("ux18.engine_not_ready_title"))
        kutusu.setText(tr("ux18.engine_not_ready_body", engine=motor_ad))
        btn_kur = kutusu.addButton(tr("ux18.btn_open_setup"), QMessageBox.AcceptRole)
        btn_direkt = kutusu.addButton(tr("ux18.btn_use_direct_tts"), QMessageBox.ActionRole)
        kutusu.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        kutusu.setDefaultButton(btn_kur)
        kutusu.exec()

        tiklanan = kutusu.clickedButton()
        if tiklanan == btn_kur:
            self._kurulum_sihirbazini_ac()
            secili_sonra = str(self.config_manager.user_settings.get("aktif_motor_tercihi", kod))
            if secili_sonra == "FAST_DIRECT_TTS" or model_yerelde_hazir_mi(secili_sonra):
                return secili_sonra
            if model_yerelde_hazir_mi(kod):
                return kod
            return None
        if tiklanan == btn_direkt:
            self.config_manager.user_settings["aktif_motor_tercihi"] = "FAST_DIRECT_TTS"
            self.config_manager.save_user_settings()
            self._motor_secimini_tum_sekmelere_senkronize_et("FAST_DIRECT_TTS")
            return "FAST_DIRECT_TTS"
        return None

    def _kurulum_sihirbazini_ac(self) -> None:
        dlg = SetupWizardDialog(self.config_manager, parent=self)
        if dlg.exec() == QDialog.Accepted:
            secilen_motor = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
            idx = self.cmb_tekli_motor.findData(secilen_motor)
            if idx >= 0:
                self.cmb_tekli_motor.setCurrentIndex(idx)
            self._referans_kombolarini_doldur()
            self.gpu_durumunu_guncelle()

    def _kullanim_kilavuzunu_ac(self) -> None:
        dlg = KullanimKilavuzuDialog(self.config_manager, parent=self)
        dlg.exec()

    def _guncelleme_penceresini_ac(self) -> None:
        dlg = GuncellemeKontrolDialog(self.config_manager, parent=self)
        dlg.exec()

    def _tekli_mod_degisti(self) -> None:
        mod_kodu = self.cmb_tekli_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        fmt = str(preset.get("varsayilan_format", "wav")).upper()
        idx_f = self.cmb_cikti_format.findText(fmt)
        if idx_f >= 0:
            self.cmb_cikti_format.setCurrentIndex(idx_f)

        if hasattr(self, "cmb_preset_sec") and not self._mod_senkron_kilidi:
            self._mod_senkron_kilidi = True
            try:
                idx_p = self.cmb_preset_sec.findData(mod_kodu)
                if idx_p >= 0:
                    self.cmb_preset_sec.setCurrentIndex(idx_p)
                    self._preset_ayarlari_forma_yukle()
            finally:
                self._mod_senkron_kilidi = False

        varsayilan_ton_haritasi = {
            "tek_kelime": "tek_kelime_sozluk",
            "cumle": "otomatik",
            "atasozu": "babacan_hikmetli",
            "diyalog": "canli_diyalog",
            "uzun_metin": "oykuleyici_dingin",
        }
        hedef_ton = varsayilan_ton_haritasi.get(mod_kodu, "otomatik")
        idx_t = self.cmb_tekli_tonlama.findData(hedef_ton)
        if idx_t >= 0:
            self.cmb_tekli_tonlama.blockSignals(True)
            self.cmb_tekli_tonlama.setCurrentIndex(idx_t)
            self.cmb_tekli_tonlama.blockSignals(False)

        _ar_mi = sentez_dili_arapca_mi(self._aktif_sentez_dilini_getir())
        tek_kelime_mi = (mod_kodu == "tek_kelime") and _ar_mi
        self.lbl_vakif_turu.setVisible(tek_kelime_mi)
        self.cmb_vakif_turu.setVisible(tek_kelime_mi)
        if hasattr(self, 'txt_arapca_girdi') and varsayilan_ornek_metin_mi(self.txt_arapca_girdi.toPlainText()):
            self.txt_arapca_girdi.setPlainText(dil_ornek_metin_getir(self._aktif_sentez_dilini_getir(), mod_kodu))
        self._tekli_tonlama_degisti()
        self._canli_vakif_onizleme_guncelle()

    def _preset_secimi_degisti_3_sekme(self) -> None:
        self._preset_ayarlari_forma_yukle()
        if hasattr(self, "cmb_tekli_mod") and not self._mod_senkron_kilidi:
            self._mod_senkron_kilidi = True
            try:
                kod = self.cmb_preset_sec.currentData() or "cumle"
                idx_m = self.cmb_tekli_mod.findData(kod)
                if idx_m >= 0:
                    self.cmb_tekli_mod.setCurrentIndex(idx_m)
            finally:
                self._mod_senkron_kilidi = False

    def _tekli_tonlama_degisti(self) -> None:
        self._hiz_kullanici_override = False
        self._temp_kullanici_override = False
        if not hasattr(self, "spn_tekli_hiz"):
            return
        self._hiz_kullanici_override = False
        self._temp_kullanici_override = False
        mod_kodu = self.cmb_tekli_mod.currentData() or "cumle"
        duygu_kodu = self.cmb_tekli_tonlama.currentData() or "otomatik"
        preset = self.config_manager.get_preset(mod_kodu)
        arapca = self.txt_arapca_girdi.toPlainText().strip() if hasattr(self, "txt_arapca_girdi") else ""
        detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, duygu_kodu)
        self.spn_tekli_hiz.blockSignals(True)
        self.spn_tekli_temp.blockSignals(True)
        self.spn_tekli_hiz.setValue(cok_dilli_oransal_hiz(detay["hiz"], preset, self._aktif_sentez_dilini_getir()))
        self.spn_tekli_temp.setValue(detay["temp"])
        self.spn_tekli_hiz.blockSignals(False)
        self.spn_tekli_temp.blockSignals(False)
        self.cmb_tekli_tonlama.setToolTip(
            tr('auto.main_window_4f640f4698', v0=detay['algilanan_kip'], v1=detay['aciklama'], v2=detay['hiz'], v3=detay['temp'], v4=detay['top_p'], v5=detay['top_k'])
        )
        self._canli_vakif_onizleme_guncelle()

    def _motor_secimini_tum_sekmelere_senkronize_et(self, kod: str) -> None:
        if not motor_klonlama_destekler_mi(kod):
            self.chk_referans_kullan.setChecked(False)
            self.chk_referans_kullan.setEnabled(False)
        elif kod == "OMNIVOICE_DESIGN":
            self.chk_referans_kullan.setEnabled(True)
            self.chk_referans_kullan.setChecked(False)
        else:
            self.chk_referans_kullan.setEnabled(True)
            self.chk_referans_kullan.setChecked(True)
        if hasattr(self, "_omnivoice_tasarim_gorunurluk_guncelle"):
            self._omnivoice_tasarim_gorunurluk_guncelle()

        for cmb in (
            getattr(self, "cmb_tekli_motor", None),
            getattr(getattr(self, "sekme_4_toplu", None), "cmb_toplu_motor", None),
            getattr(getattr(self, "sekme_5_diyalog", None), "cmb_diyalog_motor", None),
            getattr(getattr(self, "sekme_5_diyalog", None), "cmb_metin_motor", None),
        ):
            if isinstance(cmb, QComboBox):
                idx = cmb.findData(kod)
                if idx >= 0 and cmb.currentData() != kod:
                    cmb.blockSignals(True)
                    cmb.setCurrentIndex(idx)
                    cmb.blockSignals(False)

        toplu_calisiyor = (
            hasattr(self, "sekme_4_toplu")
            and self.sekme_4_toplu.batch_worker is not None
            and self.sekme_4_toplu.batch_worker.isRunning()
        )
        ozel_calisiyor = (
            hasattr(self, "sekme_5_diyalog")
            and self.sekme_5_diyalog.ozel_worker is not None
            and self.sekme_5_diyalog.ozel_worker.isRunning()
        )
        tekli_calisiyor = self.tekli_worker is not None and self.tekli_worker.isRunning()

        _t1_temp_aktif = kod in ('SPARK_ARABIC', 'XTTS_STUDIO', 'CHATTERBOX_MULTI')
        if hasattr(self, 'lbl_tekli_temp'):
            self.lbl_tekli_temp.setProperty('lvTextKey', None)
            self.lbl_tekli_temp.setText(
                tr('fazb.lbl_exaggeration') if kod == 'CHATTERBOX_MULTI' else tr('fazb.lbl_temp_short')
            )
            self.lbl_tekli_temp.setEnabled(_t1_temp_aktif)
        if hasattr(self, 'spn_tekli_temp'):
            self.spn_tekli_temp.setEnabled(_t1_temp_aktif)
            self.spn_tekli_temp.setToolTip(
                tr('auto.main_window_90b5c09bba') if _t1_temp_aktif else tr('phase3.tab3_tip_sampling_engines')
            )
        if hasattr(self, '_sekme_3_dil_ve_motor_uyumu_guncelle'):
            self._sekme_3_dil_ve_motor_uyumu_guncelle()
        if hasattr(self, 'txt_arapca_girdi'):
            self._canli_vakif_onizleme_guncelle()
        if hasattr(self, 'lbl_durum_cubugu') and hasattr(self, 'cmb_tekli_motor'):
            self.lbl_durum_cubugu.setProperty('lvTextKey', None)
            self.lbl_durum_cubugu.setText(tr('phase3.status_bar_ready', engine=self.cmb_tekli_motor.currentText()))
        if self.studyo_motor is not None and not (tekli_calisiyor or toplu_calisiyor or ozel_calisiyor):
            self.studyo_motor.aktif_motoru_degistir(kod)
            self.gpu_durumunu_guncelle()

    def _tekli_motor_secimi_degisti(self) -> None:
        kod = self.cmb_tekli_motor.currentData() or "SPARK_ARABIC"
        self.config_manager.user_settings["aktif_motor_tercihi"] = kod
        self.config_manager.save_user_settings()
        self._motor_secimini_tum_sekmelere_senkronize_et(kod)

    def _referans_veya_cift_secimi_guncelle(self) -> None:
        cift_mi = self.chk_cift_uretim.isChecked()
        ref_acik = self.chk_referans_kullan.isChecked()
        self.lbl_tek_ses.setVisible(not cift_mi)
        self.cmb_tek_ses.setVisible(not cift_mi)
        self.lbl_cift_erkek.setVisible(cift_mi)
        self.cmb_cift_erkek.setVisible(cift_mi)
        self.lbl_cift_kadin.setVisible(cift_mi)
        self.cmb_cift_kadin.setVisible(cift_mi)
        if hasattr(self, "wid_ref_btn_bar"):
            self.wid_ref_btn_bar.setVisible(ref_acik)
        if hasattr(self, "lbl_tek_ses"):
            self.lbl_tek_ses.setProperty("lvTextKey", None)
            self.lbl_tek_ses.setText(tr("ux2.lbl_role_clone") if ref_acik else tr("ux2.lbl_role_zeroref"))
        if hasattr(self, "_omnivoice_tasarim_gorunurluk_guncelle"):
            self._omnivoice_tasarim_gorunurluk_guncelle()

    def _tek_ses_karakteri_degisti(self) -> None:
        if hasattr(self, "cmb_ov_hazir_profil"):
            self.cmb_ov_hazir_profil.blockSignals(True)
            self.cmb_ov_hazir_profil.setCurrentIndex(0)
            self.cmb_ov_hazir_profil.blockSignals(False)
        if hasattr(self, "cmb_ov_yas"):
            self.cmb_ov_yas.blockSignals(True)
            self.cmb_ov_yas.setCurrentIndex(0)
            self.cmb_ov_yas.blockSignals(False)
        if hasattr(self, "cmb_ov_perde"):
            self.cmb_ov_perde.blockSignals(True)
            self.cmb_ov_perde.setCurrentIndex(0)
            self.cmb_ov_perde.blockSignals(False)
        if hasattr(self, "_omnivoice_tasarim_gorunurluk_guncelle"):
            self._omnivoice_tasarim_gorunurluk_guncelle()

    def _referans_kombolarini_doldur(self) -> None:
        eski_tek = self.cmb_tek_ses.currentData()
        eski_e = self.cmb_cift_erkek.currentData()
        eski_k = self.cmb_cift_kadin.currentData()

        self.cmb_tek_ses.clear()
        self.cmb_cift_erkek.clear()
        self.cmb_cift_kadin.clear()

        for ses in self.config_manager.voice_pool:
            vid = ses["id"]
            ham_ad = ses.get("ad", vid)
            ad = tr(f"voice.{vid}.name", default=ham_ad) if self.config_manager.is_builtin_voice(vid) else ham_ad
            self.cmb_tek_ses.addItem(ad, vid)
            if ses.get("cinsiyet", "E").upper() == "K":
                self.cmb_cift_kadin.addItem(ad, vid)
            else:
                self.cmb_cift_erkek.addItem(ad, vid)

        if eski_tek:
            idx_t = self.cmb_tek_ses.findData(eski_tek)
            if idx_t >= 0:
                self.cmb_tek_ses.setCurrentIndex(idx_t)
        if eski_e:
            idx_e = self.cmb_cift_erkek.findData(eski_e)
            if idx_e >= 0:
                self.cmb_cift_erkek.setCurrentIndex(idx_e)
        if eski_k:
            idx_k = self.cmb_cift_kadin.findData(eski_k)
            if idx_k >= 0:
                self.cmb_cift_kadin.setCurrentIndex(idx_k)

        if hasattr(self, "sekme_4_toplu"):
            self.sekme_4_toplu._referans_listelerini_doldur()
        if hasattr(self, "sekme_5_diyalog") and hasattr(self.sekme_5_diyalog, "_referans_listelerini_doldur"):
            self.sekme_5_diyalog._referans_listelerini_doldur()

    def _aktif_sentez_dilini_getir(self) -> str:
        if hasattr(self, "cmb_sentez_dili"):
            return str(self.cmb_sentez_dili.currentData() or "ar").strip().lower()
        return str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()

    def _sentez_dili_degisti(self) -> None:
        self.sentez_dilini_merkezi_degistir(self._aktif_sentez_dilini_getir(), ornek_guncelle=True)

    def _tekli_motor_kombosunu_dile_gore_yenile(self, dil: str, tercih_kod: str) -> str:
        uyumlu = dil_uyumlu_motorlar(dil)
        uyumlu_kodlar = [k for k, _ in uyumlu]
        secilecek = tercih_kod if tercih_kod in uyumlu_kodlar else dil_icin_en_uygun_motor_oner(dil, tercih_kod)
        if hasattr(self, "cmb_tekli_motor"):
            self.cmb_tekli_motor.blockSignals(True)
            self.cmb_tekli_motor.clear()
            from ui.i18n_bridge import add_combo_item as _aci_dyn
            for m_kod, i18n_k in uyumlu:
                _aci_dyn(self.cmb_tekli_motor, i18n_k, m_kod)
            idx = self.cmb_tekli_motor.findData(secilecek)
            self.cmb_tekli_motor.setCurrentIndex(idx if idx >= 0 else 0)
            self.cmb_tekli_motor.blockSignals(False)
        return secilecek

    def sentez_dilini_merkezi_degistir(self, yeni_dil: str, ornek_guncelle: bool = True) -> None:
        if getattr(self, "_sentez_dil_senkron_kilidi", False):
            return
        self._sentez_dil_senkron_kilidi = True
        try:
            dil = str(yeni_dil or "ar").strip().lower()
            self.config_manager.user_settings["sentez_dili"] = dil
            self.config_manager.save_user_settings()

            for cmb in (
                getattr(self, "cmb_sentez_dili", None),
                getattr(self, "cmb_ref_sentez_dili", None),
                getattr(self, "cmb_preset_sentez_dili", None),
                getattr(getattr(self, "sekme_4_toplu", None), "cmb_toplu_sentez_dili", None),
                getattr(getattr(self, "sekme_5_diyalog", None), "cmb_diyalog_sentez_dili", None),
                getattr(getattr(self, "sekme_5_diyalog", None), "cmb_metin_sentez_dili", None),
            ):
                if isinstance(cmb, QComboBox):
                    idx = cmb.findData(dil)
                    if idx >= 0 and cmb.currentData() != dil:
                        cmb.blockSignals(True)
                        cmb.setCurrentIndex(idx)
                        cmb.blockSignals(False)

            self._sentez_dili_arayuzunu_uygula(ornek_guncelle=ornek_guncelle)
        finally:
            self._sentez_dil_senkron_kilidi = False

    def _sentez_dili_arayuzunu_uygula(self, ornek_guncelle: bool = False) -> None:
        dil = self._aktif_sentez_dilini_getir()
        bilgi = sentez_dili_bilgisi(dil)
        arapca_mi = sentez_dili_arapca_mi(dil)
        rtl_mi = sentez_dili_rtl_mi(dil)

        for w_ad in ("btn_hareke_goster", "btn_otomatik_harekele", "lbl_hareke_durum", "lbl_vakif", "btn_vakif_sifirla", "edt_akustik_onizleme"):
            w = getattr(self, w_ad, None)
            if w is not None:
                w.setVisible(arapca_mi)
        if not arapca_mi and hasattr(self, "hareke_cubugu"):
            self.hareke_cubugu.setVisible(False)
            if hasattr(self, "btn_hareke_goster"):
                self.btn_hareke_goster.setChecked(False)

        mod_kodu = self.cmb_tekli_mod.currentData() if hasattr(self, "cmb_tekli_mod") else "cumle"
        vakif_goster = arapca_mi and (mod_kodu == "tek_kelime")
        if hasattr(self, "lbl_vakif_turu"):
            self.lbl_vakif_turu.setVisible(vakif_goster)
        if hasattr(self, "cmb_vakif_turu"):
            self.cmb_vakif_turu.setVisible(vakif_goster)

        if hasattr(self, "adim2_kutu"):
            from ui.i18n_bridge import bind_title as _bt_a2
            if arapca_mi:
                _bt_a2(self.adim2_kutu, "auto.main_window_d0acfe9b1c")
            else:
                _bt_a2(self.adim2_kutu, "phase3.step2_multilingual_title", lang_name=bilgi["label"])

        if hasattr(self, "txt_arapca_girdi"):
            punto = oturum_arapca_font_boyutu_getir()
            from core.language_phonetics import ornek_metin_dille_uyumsuz_mu
            _mevcut_girdi = self.txt_arapca_girdi.toPlainText()
            if (ornek_guncelle and varsayilan_ornek_metin_mi(_mevcut_girdi)) or ornek_metin_dille_uyumsuz_mu(_mevcut_girdi, dil):
                self.txt_arapca_girdi.setPlainText(dil_ornek_metin_getir(dil, mod_kodu or "cumle"))
            self._arapca_font_boyutunu_uygula(punto)

        mevcut_motor = str(self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC"))
        secilen_motor = self._tekli_motor_kombosunu_dile_gore_yenile(dil, mevcut_motor)
        self.config_manager.user_settings["aktif_motor_tercihi"] = secilen_motor
        self.config_manager.save_user_settings()

        if hasattr(self, "sekme_4_toplu") and hasattr(self.sekme_4_toplu, "sentez_dilini_uygula"):
            self.sekme_4_toplu.sentez_dilini_uygula(dil, ornek_guncelle=ornek_guncelle)
        if hasattr(self, "sekme_5_diyalog") and hasattr(self.sekme_5_diyalog, "sentez_dilini_uygula"):
            self.sekme_5_diyalog.sentez_dilini_uygula(dil, ornek_guncelle=ornek_guncelle)
        if hasattr(self, "tablo_ses_havuzu"):
            self._referans_havuzu_tablosunu_yenile()

        self._motor_secimini_tum_sekmelere_senkronize_et(secilen_motor)
        self._canli_vakif_onizleme_guncelle()

    def _sekme_3_dil_ve_motor_uyumu_guncelle(self) -> None:
        dil = self._aktif_sentez_dilini_getir()
        ar_mi = sentez_dili_arapca_mi(dil)
        motor_kod = self.cmb_tekli_motor.currentData() if hasattr(self, "cmb_tekli_motor") else "SPARK_ARABIC"
        motor_ad = self.cmb_tekli_motor.currentText() if hasattr(self, "cmb_tekli_motor") else str(motor_kod)
        _kisa_m = motor_ad.split("(")[0].strip() if "(" in motor_ad else motor_ad
        spark_mi = (motor_kod == "SPARK_ARABIC")
        temp_destekli = motor_kod in ("SPARK_ARABIC", "XTTS_STUDIO", "CHATTERBOX_MULTI")
        topk_destekli = motor_kod in ("SPARK_ARABIC", "XTTS_STUDIO")

        if hasattr(self, "lbl_sekme3_baglam"):
            self.lbl_sekme3_baglam.setProperty("lvTextKey", None)
            self.lbl_sekme3_baglam.setText(
                tr("phase3.tab3_badge_context", lang=sentez_dili_bilgisi(dil)["label"], engine=_kisa_m)
            )
            self.lbl_sekme3_baglam.setToolTip(f"{sentez_dili_bilgisi(dil)['label']} • {motor_ad}")

        if hasattr(self, "lbl_sekme3_dsp_mod_bilgi"):
            self.lbl_sekme3_dsp_mod_bilgi.setProperty("lvTextKey", None)
            if spark_mi:
                self.lbl_sekme3_dsp_mod_bilgi.setText(tr("ux4.tab3_banner_spark", engine=_kisa_m))
                self.lbl_sekme3_dsp_mod_bilgi.setStyleSheet(
                    "background-color: #064e3b; color: #a7f3d0; border: 1px solid #10b981; border-radius: 6px; padding: 6px 10px; font-size: 8.6pt; font-weight: bold;"
                )
            else:
                self.lbl_sekme3_dsp_mod_bilgi.setText(tr("ux4.tab3_banner_pure", engine=_kisa_m))
                self.lbl_sekme3_dsp_mod_bilgi.setStyleSheet(
                    "background-color: #0f172a; color: #7dd3fc; border: 1px solid #0284c7; border-radius: 6px; padding: 6px 10px; font-size: 8.6pt; font-weight: bold;"
                )

        for w in (getattr(self, "wid_lbl_kelime_turu", None), getattr(self, "cmb_p_kelime_turu", None)):
            if w is not None:
                w.setEnabled(ar_mi)
                if not ar_mi:
                    w.setToolTip(tr("phase3.tab3_tip_arabic_only"))

        for w in (
            getattr(self, "wid_lbl_min_tok", None),
            getattr(self, "spn_p_min_tok", None),
            getattr(self, "wid_lbl_max_tok", None),
            getattr(self, "spn_p_max_tok", None),
        ):
            if w is not None:
                w.setEnabled(spark_mi)
                if not spark_mi:
                    w.setToolTip(tr("phase3.tab3_tip_spark_only"))

        if hasattr(self, "spn_p_temp"):
            self.spn_p_temp.setEnabled(temp_destekli)
            if not temp_destekli:
                self.spn_p_temp.setToolTip(tr("phase3.tab3_tip_sampling_engines"))

        for w in (getattr(self, "spn_p_topk", None), getattr(self, "spn_p_topp", None)):
            if w is not None:
                w.setEnabled(topk_destekli)
                if not topk_destekli:
                    w.setToolTip(tr("ux4.tip_chatterbox_topk_bypass"))

        for w_ad in ("spn_dsp_hp", "spn_dsp_gate", "spn_dsp_aktif_esik", "spn_dsp_bas_pay", "spn_dsp_son_pay", "spn_dsp_drive", "spn_dsp_fade"):
            w_dsp = getattr(self, w_ad, None)
            if w_dsp is not None:
                w_dsp.setEnabled(spark_mi)
                w_dsp.setToolTip("" if spark_mi else tr("ux4.tip_pure_signal_bypass"))

        if hasattr(self, "chk_dsp_ic_bosluk"):
            ov_mu = (motor_kod == "OMNIVOICE_DESIGN")
            self.chk_dsp_ic_bosluk.setEnabled(not ov_mu)
            self.chk_dsp_ic_bosluk.setToolTip(tr("ux4.tip_omnivoice_gaps_internal") if ov_mu else "")

        if hasattr(self, "chk_p_hikmet"):
            hedef_etiket = tr("params.hikmetli_tefekkur_duragi_ekle") if ar_mi else tr("phase3.tab3_pause_clause")
            self.chk_p_hikmet.setText(hedef_etiket.replace("&", "&&"))

        if hasattr(self, "cmb_preset_sec") and hasattr(self, "spn_p_hiz"):
            _pkod = self.cmb_preset_sec.currentData() or "cumle"
            _p = self.config_manager.get_preset(_pkod)
            self.spn_p_hiz.blockSignals(True)
            self.spn_p_hiz.setValue(cok_dilli_oransal_hiz(float(_p.get("hiz", 0.92)), _p, dil))
            self.spn_p_hiz.blockSignals(False)

    def _canli_vakif_onizleme_guncelle(self) -> None:
        from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula as _qte_hiza
        if hasattr(self, 'txt_arapca_girdi'):
            _rtl_c = sentez_dili_rtl_mi(self._aktif_sentez_dilini_getir())
            _hedef_al = (Qt.AlignRight | Qt.AlignAbsolute) if _rtl_c else (Qt.AlignLeft | Qt.AlignAbsolute)
            if self.txt_arapca_girdi.document().defaultTextOption().alignment() != _hedef_al or self.txt_arapca_girdi.textCursor().blockFormat().alignment() != _hedef_al:
                _qte_hiza(self.txt_arapca_girdi, rtl_mi=_rtl_c)
        arapca = self.txt_arapca_girdi.toPlainText().replace("\u200f", "").replace("\u200e", "").strip()
        mod_kodu = self.cmb_tekli_mod.currentData() or "cumle"
        duygu_kodu = self.cmb_tekli_tonlama.currentData() or "otomatik"
        preset = self.config_manager.get_preset(mod_kodu)
        ton_detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, duygu_kodu)
        hikmetli = ton_detay["hikmetli_durak"]

        # Yalnızca kullanıcı elle hız/sıcaklık değiştirmediyse otomatik MSA profilini yansıt
        if hasattr(self, "spn_tekli_hiz") and hasattr(self, "spn_tekli_temp"):
            if not getattr(self, "_hiz_kullanici_override", False):
                self.spn_tekli_hiz.blockSignals(True)
                self.spn_tekli_hiz.setValue(cok_dilli_oransal_hiz(ton_detay["hiz"], preset, self._aktif_sentez_dilini_getir()))
                self.spn_tekli_hiz.blockSignals(False)
            if not getattr(self, "_temp_kullanici_override", False):
                self.spn_tekli_temp.blockSignals(True)
                self.spn_tekli_temp.setValue(ton_detay["temp"])
                self.spn_tekli_temp.blockSignals(False)

        kelime_turu = (
            self.cmb_vakif_turu.currentData()
            if mod_kodu == "tek_kelime"
            else str(preset.get("kelime_turu", "genel"))
        )
        _dil = self._aktif_sentez_dilini_getir()
        if sentez_dili_arapca_mi(_dil):
            akustik = arapca_akustik_metin_hazirla(arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)
            self.edt_akustik_onizleme.setText(f"\u200f{akustik}\u200f" if akustik else "")
            if hasattr(self, "lbl_hareke_durum"):
                analiz = arapca_hareke_analizi_yap(arapca)
                self.lbl_hareke_durum.setText(analiz["etiket"])
                self.lbl_hareke_durum.setStyleSheet(
                    f"font-size: 8.4pt; font-weight: bold; color: {analiz['renk']}; padding: 2px 4px;"
                )
        else:
            akustik = dil_akustik_metin_hazirla(arapca, dil_kodu=_dil, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)
            self.edt_akustik_onizleme.setText(akustik)
        if hasattr(self, "lbl_ifade_canli_ipucu"):
            from ui.expressive_widgets import ifade_etiket_canli_durum_analizi
            _ip_mtn, _ip_renk = ifade_etiket_canli_durum_analizi(arapca, str(self.cmb_tekli_motor.currentData() or "SPARK_ARABIC") if hasattr(self, "cmb_tekli_motor") else "")
            self.lbl_ifade_canli_ipucu.setProperty('lvTextKey', None)
            self.lbl_ifade_canli_ipucu.setText(_ip_mtn)
            self.lbl_ifade_canli_ipucu.setStyleSheet(f"color: {_ip_renk}; font-size: 8.5pt; font-weight: {'bold' if _ip_renk != '#64748b' else 'normal'}; padding-left: 4px;")

        if hasattr(self, "lbl_metin_sayac_bilgi"):
            _temiz_s = re.sub(r"\[\[([^\[\]]+)\]\]", r"\1", arapca)
            _temiz_s = re.sub(r"\[[^\[\]]*\]", " ", _temiz_s)
            _temiz_s = re.sub(r"\s+", " ", _temiz_s).strip()
            _krk_n = len(_temiz_s)
            _klm_n = len(_temiz_s.split()) if _temiz_s else 0
            _tahmini_sn = max(1, int(round(_klm_n / 2.3))) if _klm_n > 0 else 0
            self.lbl_metin_sayac_bilgi.setProperty("lvTextKey", None)
            self.lbl_metin_sayac_bilgi.setText(
                tr("ux17.live_text_counter", words=_klm_n, chars=_krk_n, sec=_tahmini_sn) if _krk_n > 0 else ""
            )

    def _tekli_ifade_menusu_ac(self) -> None:
        from ui.expressive_widgets import ifade_ekle_menusu_goster
        ifade_ekle_menusu_goster(
            dugme=self.btn_ifade_ekle,
            editor=self.txt_arapca_girdi,
            aktif_motor_getir=lambda: str(self.cmb_tekli_motor.currentData() or "SPARK_ARABIC"),
            koyu_tema=(getattr(self, "tema_modu", "koyu") != "aydinlik"),
            dil_kodu=self._aktif_sentez_dilini_getir(),
            parent_win=self,
        )

    def _tekli_ifade_rehberi_ac(self) -> None:
        from ui.expressive_widgets import IfadeKullanimRehberiDialog
        dlg = IfadeKullanimRehberiDialog(
            hedef_editor=self.txt_arapca_girdi,
            dil_kodu=self._aktif_sentez_dilini_getir(),
            koyu_tema=(getattr(self, "tema_modu", "koyu") != "aydinlik"),
            motor_kodu=str(self.cmb_tekli_motor.currentData() or "SPARK_ARABIC") if hasattr(self, "cmb_tekli_motor") else "",
            parent=self,
        )
        dlg.exec()

    def _telaffuz_sozlugu_penceresi_ac(self) -> None:
        from ui.expressive_widgets import TelaffuzSozluguDialog
        dlg = TelaffuzSozluguDialog(
            baslangic_dili=self._aktif_sentez_dilini_getir(),
            koyu_tema=(getattr(self, "tema_modu", "koyu") != "aydinlik"),
            parent=self,
        )
        dlg.exec()

    def _metne_hareke_ekle(self, karakter: str) -> None:
        cursor = self.txt_arapca_girdi.textCursor()
        cursor.insertText(karakter)
        self.txt_arapca_girdi.setFocus()

    def _tekli_ornek_metin_getir(self) -> None:
        mod_kodu = self.cmb_tekli_mod.currentData() or "cumle"
        dil = self._aktif_sentez_dilini_getir()
        self.txt_arapca_girdi.setPlainText(dil_ornek_metin_getir(dil, mod_kodu))
        self._arapca_font_boyutunu_uygula(oturum_arapca_font_boyutu_getir())

    def _secili_referans_sesini_dinle(self) -> None:
        ref_id = self.cmb_cift_erkek.currentData() if self.chk_cift_uretim.isChecked() else self.cmb_tek_ses.currentData()
        yol = self.config_manager.resolve_voice_path(ref_id)
        self.ses_dosyasini_cal(str(yol))

    def _secili_referans_metnini_goster(self) -> None:
        ref_id = self.cmb_cift_erkek.currentData() if self.chk_cift_uretim.isChecked() else self.cmb_tek_ses.currentData()
        metin = self.config_manager.get_voice_prompt_text(ref_id)
        if not metin:
            QMessageBox.information(
                self,
                tr('auto.main_window_2a17e95ad8'),
                tr('auto.main_window_06f4e42bf3', v0=ref_id),
            )
        else:
            QMessageBox.information(
                self,
                tr('auto.main_window_2a17e95ad8'),
                tr('auto.main_window_92b2a201a7', v0=ref_id, v1=metin),
            )

    # ------------------------------------------------------------------
    # TEKLİ SENTEZ BAŞLATMA, OTURUM HAREKE UYARISI VE ZAMAN DAMGASI
    # ------------------------------------------------------------------
    def _cikti_formati_degisti_wav_guncelle(self, fmt_metin: str) -> None:
        if hasattr(self, "cmb_wav_hassasiyet"):
            wav_mi = str(fmt_metin or "").strip().upper() == "WAV"
            self.cmb_wav_hassasiyet.setVisible(wav_mi)

    def _ses_dengele_secimi_degisti(self, aktif_mi: bool) -> None:
        self.config_manager.user_settings["ses_dengele_aktif"] = bool(aktif_mi)
        try:
            for _pk, _pv in self.config_manager.user_settings.get("presets", {}).items():
                if isinstance(_pv, dict) and isinstance(_pv.get("dsp"), dict):
                    _pv["dsp"]["lufs_dengele"] = bool(aktif_mi)
        except Exception:
            pass
        self.config_manager.save_user_settings()
        if hasattr(self, "chk_dsp_lufs"):
            self.chk_dsp_lufs.blockSignals(True)
            self.chk_dsp_lufs.setChecked(bool(aktif_mi))
            self.chk_dsp_lufs.blockSignals(False)

    def _wav_hassasiyeti_degisti(self) -> None:
        if hasattr(self, "cmb_wav_hassasiyet"):
            kod = str(self.cmb_wav_hassasiyet.currentData() or "PCM_16").upper()
            self.config_manager.user_settings["wav_hassasiyeti"] = kod
            self.config_manager.save_user_settings()

    def _yeni_rastgele_tohum_uret(self) -> None:
        import random
        if hasattr(self, "spn_tekli_tohum"):
            self.spn_tekli_tohum.setValue(random.SystemRandom().randint(100_000, 999_999_999))
        if hasattr(self, "chk_tohum_kilitle"):
            self.chk_tohum_kilitle.setChecked(True)

    def _ov_hazir_profil_secildi(self) -> None:
        if not hasattr(self, "cmb_ov_hazir_profil"):
            return
        kod = str(self.cmb_ov_hazir_profil.currentData() or "custom")
        harita = {
            "narrator": ("middle-aged", "low pitch", False),
            "anchor": ("young adult", "moderate pitch", False),
            "storyteller": ("middle-aged", "moderate pitch", False),
            "youth": ("teenager", "high pitch", False),
            "child": ("child", "high pitch", False),
            "elder": ("elderly", "low pitch", False),
            "whisper": ("young adult", "moderate pitch", True),
        }
        if kod not in harita:
            return
        yas_k, perde_k, fis_mi = harita[kod]
        if hasattr(self, "cmb_ov_yas"):
            self.cmb_ov_yas.blockSignals(True)
            i_y = self.cmb_ov_yas.findData(yas_k)
            if i_y >= 0:
                self.cmb_ov_yas.setCurrentIndex(i_y)
            self.cmb_ov_yas.blockSignals(False)
        if hasattr(self, "cmb_ov_perde"):
            self.cmb_ov_perde.blockSignals(True)
            i_p = self.cmb_ov_perde.findData(perde_k)
            if i_p >= 0:
                self.cmb_ov_perde.setCurrentIndex(i_p)
            self.cmb_ov_perde.blockSignals(False)
        if hasattr(self, "chk_ov_fisilti"):
            self.chk_ov_fisilti.blockSignals(True)
            self.chk_ov_fisilti.setChecked(fis_mi)
            self.chk_ov_fisilti.blockSignals(False)

    def _ov_elle_degisti(self, *_args: Any) -> None:
        if hasattr(self, "cmb_ov_hazir_profil") and self.cmb_ov_hazir_profil.currentIndex() != 0:
            self.cmb_ov_hazir_profil.blockSignals(True)
            self.cmb_ov_hazir_profil.setCurrentIndex(0)
            self.cmb_ov_hazir_profil.blockSignals(False)

    def _omnivoice_tasarim_gorunurluk_guncelle(self) -> None:
        if not hasattr(self, "wid_omnivoice_tasarim"):
            return
        motor_kod = str(self.cmb_tekli_motor.currentData() or "") if hasattr(self, "cmb_tekli_motor") else ""
        ov_aktif = (motor_kod == "OMNIVOICE_DESIGN")
        self.wid_omnivoice_tasarim.setVisible(ov_aktif)
        if ov_aktif:
            secili_ses = str(self.cmb_tek_ses.currentData() or "ref_erkek_1") if hasattr(self, "cmb_tek_ses") else "ref_erkek_1"
            yerlesik_rol_mu = self.config_manager.is_builtin_voice(secili_ses) and (not self.chk_cift_uretim.isChecked())
            if yerlesik_rol_mu or self.chk_cift_uretim.isChecked():
                if self.chk_referans_kullan.isChecked():
                    self.chk_referans_kullan.blockSignals(True)
                    self.chk_referans_kullan.setChecked(False)
                    self.chk_referans_kullan.blockSignals(False)
                self.chk_referans_kullan.setEnabled(False)
                self.chk_referans_kullan.setToolTip(tr("ux5.ov_builtin_zeroref_tip"))
                if hasattr(self, "wid_ref_btn_bar"):
                    self.wid_ref_btn_bar.setVisible(False)
                if hasattr(self, "lbl_tek_ses"):
                    self.lbl_tek_ses.setProperty("lvTextKey", None)
                    self.lbl_tek_ses.setText(tr("ux2.lbl_role_zeroref"))
            else:
                self.chk_referans_kullan.setEnabled(True)
                self.chk_referans_kullan.setToolTip(tr("auto.main_window_1a8e9baceb"))
            tasarim_modu = not self.chk_referans_kullan.isChecked()
            for w in (getattr(self, "cmb_ov_hazir_profil", None), getattr(self, "cmb_ov_yas", None), getattr(self, "cmb_ov_perde", None), getattr(self, "chk_ov_fisilti", None)):
                if w is not None:
                    w.setEnabled(tasarim_modu)

    def _omnivoice_tasarim_sozlugu_al(self) -> Dict[str, Any]:
        return {
            "age": str(self.cmb_ov_yas.currentData() or "auto") if hasattr(self, "cmb_ov_yas") else "auto",
            "pitch": str(self.cmb_ov_perde.currentData() or "auto") if hasattr(self, "cmb_ov_perde") else "auto",
            "whisper": bool(self.chk_ov_fisilti.isChecked()) if hasattr(self, "chk_ov_fisilti") else False,
            "steps": int(self.cmb_ov_adim.currentData() or 32) if hasattr(self, "cmb_ov_adim") else 32,
        }

    def _son_sesi_karakter_havuzuna_kilitle(self) -> None:
        kaynak = getattr(self, "son_erkek_veya_tek_ses", "")
        if not kaynak or not os.path.exists(kaynak) or os.path.getsize(kaynak) < 1500:
            QMessageBox.information(self, tr("fazc.lock_dlg_title"), tr("fazc.lock_no_audio"))
            return

        secili_rol = str(self.cmb_tek_ses.currentData() or "ref_erkek_1")
        kadin_mi = ("kadin" in secili_rol) or ("kiz" in secili_rol)
        yas_kod = str(self.cmb_ov_yas.currentData() or "auto") if hasattr(self, "cmb_ov_yas") else "auto"
        cocuk_mu = (yas_kod == "child") or (yas_kod == "auto" and "cocuk" in secili_rol)
        cinsiyet = "K" if kadin_mi else "E"
        kategori = f"cocuk_{cinsiyet}" if cocuk_mu else f"yetiskin_{cinsiyet}"
        dil_etiket = self._aktif_sentez_dilini_getir().upper()
        _rol_k_ad = tr(f'ux14.cat_{kategori}', kategori).split()[-1]
        onerilen_isim = tr('ux17.design_voice_default', role=_rol_k_ad, lang=dil_etiket)

        ad, onay = QInputDialog.getText(
            self,
            tr("fazc.lock_dlg_title"),
            tr("fazc.lock_dlg_prompt"),
            text=onerilen_isim,
        )
        if not onay or not str(ad).strip():
            return

        try:
            _ham_mtn = getattr(self, "_son_uretilen_duz_metin", "") or self.txt_arapca_girdi.toPlainText()
            _temiz_ref_mtn = re.sub(r"\[\[([^\[\]]+)\]\]", r"\1", str(_ham_mtn or ""))
            _temiz_ref_mtn = re.sub(r"\[[^\[\]]*\]", " ", _temiz_ref_mtn)
            _temiz_ref_mtn = re.sub(r"\s+", " ", _temiz_ref_mtn).strip()
            eklenen = self.config_manager.add_custom_voice(
                kaynak_dosya_yolu=kaynak,
                gorunen_ad=str(ad).strip(),
                cinsiyet=cinsiyet,
                kategori=kategori,
                ref_metin=_temiz_ref_mtn if len(_temiz_ref_mtn) <= 280 else "",
                dil="universal",
            )
            self._referans_kombolarini_doldur()
            self._referans_havuzu_tablosunu_yenile()
            if hasattr(self, "sekme_4_toplu") and hasattr(self.sekme_4_toplu, "_referans_listelerini_yenile"):
                self.sekme_4_toplu._referans_listelerini_yenile()
            if hasattr(self, "sekme_5_diyalog") and hasattr(self.sekme_5_diyalog, "referans_havuzunu_yenile"):
                self.sekme_5_diyalog.referans_havuzunu_yenile()
            idx_yeni = self.cmb_tek_ses.findData(eklenen["id"])
            if idx_yeni >= 0:
                self.cmb_tek_ses.setCurrentIndex(idx_yeni)
            QMessageBox.information(self, tr("fazc.lock_dlg_title"), tr("fazc.lock_saved_ok", name=eklenen["ad"]))
        except Exception as e:
            QMessageBox.warning(self, tr("common.error"), str(e))

    def _tekli_sentez_baslat(self) -> None:
        arapca = self.txt_arapca_girdi.toPlainText().replace("\u200f", "").replace("\u200e", "").strip()
        if not arapca:
            QMessageBox.warning(self, tr('dialogue.metin_bos'), tr('longtext.lutfen_seslendirilecek_bir_arapca_metin'))
            return

        if self.tekli_worker is not None and self.tekli_worker.isRunning():
            self.tekli_worker.durdur()
            if not self.tekli_worker.wait(2000):
                QMessageBox.information(self, tr('auto.main_window_cbf1ba6dae'), tr('auto.main_window_f97109d0d3'))
                return

        secilen_motor = self.motor_hazirlik_kontrol_et(self.cmb_tekli_motor.currentData() or "SPARK_ARABIC")
        if not secilen_motor:
            return
        referans_kullan = self.chk_referans_kullan.isChecked()

        sentez_dili = self._aktif_sentez_dilini_getir()
        if sentez_dili_arapca_mi(sentez_dili) and secilen_motor == "SPARK_ARABIC" and referans_kullan and oturumda_hareke_uyarisi_aktif_mi():
            analiz = arapca_hareke_analizi_yap(arapca)
            if not analiz["spark_uygun"]:
                dlg = HarekeUyariVeOnayDialog(arapca, koyu_tema=(self.tema_modu != "aydinlik"), parent=self)
                if dlg.exec() != QDialog.Accepted or dlg.secim_sonucu == "IPTAL":
                    return
                if dlg.secim_sonucu == "HAREKELE_VE_SPARK":
                    arapca = dlg.onaylanan_metin
                    self.txt_arapca_girdi.setPlainText(arapca)
                    self._canli_vakif_onizleme_guncelle()
                elif dlg.secim_sonucu == "DIREKT_TTS_GEC":
                    secilen_motor = "FAST_DIRECT_TTS"
                    referans_kullan = False
                    self._motor_secimini_tum_sekmelere_senkronize_et("FAST_DIRECT_TTS")

        self.ses_oynatici.durdur()
        self._son_uretilen_duz_metin = arapca

        _etk_soy = re.sub(r"\[[^\[\]]*\]", " ", arapca)
        _ar_say = len(re.findall(r"[\u0600-\u06FF]", _etk_soy))
        _lat_say = len(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]", _etk_soy))
        if sentez_dili not in ("ar", "fa") and _ar_say > _lat_say and (_ar_say >= 2 or (_ar_say == 1 and _lat_say == 0)):
            sentez_dili = "fa" if re.search(r"[پچژگک]", _etk_soy) else "ar"
        elif sentez_dili in ("ar", "fa") and _lat_say > _ar_say and (_lat_say >= 2 or (_lat_say == 1 and _ar_say == 0)):
            sentez_dili = "tr" if re.search(r"[ğĞşŞıİçÇöÖüÜ]", _etk_soy) else "en"

        if sentez_dili_arapca_mi(sentez_dili) and ("[" not in arapca):
            akustik = (
                self.edt_akustik_onizleme.text().replace("\u200f", "").replace("\u200e", "").strip()
                or dil_akustik_metin_hazirla(arapca, dil_kodu="ar")
            )
        else:
            akustik = ""
        mod_kodu = self.cmb_tekli_mod.currentData() or "cumle"
        duygu_kodu = self.cmb_tekli_tonlama.currentData() or "otomatik"
        dosya_adi = re.sub(r"\.(wav|mp3|flac|ogg|m4a)$", "", self.edt_dosya_adi.text().strip(), flags=re.IGNORECASE).strip() or "studyo_kayit_001"

        if self.chk_zaman_damgasi_ekle.isChecked():
            damga = datetime.now().strftime("%Y%m%d_%H%M%S")
            dosya_adi = f"{dosya_adi}_{damga}"

        uzanti = self.cmb_cikti_format.currentText()
        ozel_hiz = round(float(self.spn_tekli_hiz.value()), 2) if self.uzman_mod else None
        ozel_temp = self.spn_tekli_temp.value() if (self.uzman_mod and getattr(self, "_temp_kullanici_override", False)) else None

        self.btn_seslendir.setEnabled(False)
        self.btn_alternatif_uret.setEnabled(False)
        self.btn_tekli_durdur.setEnabled(True)
        self.progress_tekli.setValue(4)
        self.progress_tekli.setFormat(tr('auto.main_window_ec006e4b5e'))
        self.lbl_tekli_sonuc.setText(tr('auto.main_window_cb5d2d268a'))

        worker = TekliSentezWorker(
            ana_pencere=self,
            arapca_metin=arapca,
            akustik_metin=akustik,
            mod_kodu=mod_kodu,
            duygu_kodu=duygu_kodu,
            secilen_motor_tipi=secilen_motor,
            referans_kullan=referans_kullan,
            cift_uretim=self.chk_cift_uretim.isChecked(),
            tek_ref_id=self.cmb_tek_ses.currentData() or "ref_erkek_1",
            erkek_ref_id=self.cmb_cift_erkek.currentData() or "ref_erkek_1",
            kadin_ref_id=self.cmb_cift_kadin.currentData() or "ref_kadin_1",
            dosya_adi_temel=dosya_adi,
            uzanti=uzanti,
            ozel_hiz=ozel_hiz,
            ozel_temp=ozel_temp,
            sentez_dili=sentez_dili,
            tohum=(int(self.spn_tekli_tohum.value()) if (hasattr(self, "chk_tohum_kilitle") and self.chk_tohum_kilitle.isChecked()) else None),
            wav_hassasiyeti=(str(self.cmb_wav_hassasiyet.currentData() or "PCM_16") if hasattr(self, "cmb_wav_hassasiyet") else "PCM_16"),
            omnivoice_tasarim=self._omnivoice_tasarim_sozlugu_al(),
            ses_dengele_aktif=(self.chk_ses_dengele.isChecked() if hasattr(self, "chk_ses_dengele") else True),
        )
        self.tekli_worker = worker
        self._bekleyen_tekli_isciler.append(worker)

        worker.ilerleme_sinyali.connect(
            lambda y, m, w=worker: self._tekli_ilerleme_guncelle(y, m) if w is self.tekli_worker else None
        )
        worker.log_sinyali.connect(self._teknik_log_ekle)
        worker.tamamlandi_sinyali.connect(
            lambda b, m, e, k, w=worker: self._tekli_sentez_tamamlandi(b, m, e, k) if w is self.tekli_worker else None
        )
        worker.finished.connect(lambda w=worker: self._tekli_isci_temizle(w))
        worker.start()

    def _tekli_isci_temizle(self, w: QThread) -> None:
        if w in self._bekleyen_tekli_isciler:
            self._bekleyen_tekli_isciler.remove(w)
        if w is not self.tekli_worker and self.tekli_worker is not None and self.tekli_worker.isRunning():
            return
        self.btn_seslendir.setEnabled(True)
        self.btn_alternatif_uret.setEnabled(True)
        self.btn_tekli_durdur.setEnabled(False)
        self.gpu_durumunu_guncelle()

    def _tekli_sentez_durdur(self) -> None:
        if self.tekli_worker is not None:
            self.tekli_worker.durdur()
        if self.studyo_motor is not None:
            self.studyo_motor.durdur()
        self.btn_tekli_durdur.setEnabled(False)
        self.btn_seslendir.setEnabled(True)
        self.btn_alternatif_uret.setEnabled(True)
        self.progress_tekli.setFormat(tr("phase3.progress_stopped"))
        self.lbl_tekli_sonuc.setText(tr('auto.main_window_80117828bb'))

    def _alternatif_tonlamayla_uret(self) -> None:
        mevcut_idx = self.cmb_tekli_tonlama.currentIndex()
        yeni_idx = (mevcut_idx + 1) % max(1, self.cmb_tekli_tonlama.count())
        self.cmb_tekli_tonlama.setCurrentIndex(yeni_idx)
        self._tekli_sentez_baslat()

    def _tekli_ilerleme_guncelle(self, yuzde: int, mesaj: str) -> None:
        from ui.tab_batch import _motor_mesajini_yerellestir
        yerel = _motor_mesajini_yerellestir(mesaj)
        self.progress_tekli.setValue(yuzde)
        self.progress_tekli.setToolTip(yerel)
        kisa = (yerel[:36] + "…") if len(yerel) > 37 else yerel
        self.progress_tekli.setFormat(f"%p% — {kisa}")
        self.lbl_tekli_sonuc.setText(yerel)

    def _tekli_sentez_tamamlandi(self, basarili: bool, mesaj: str, erkek_veya_tek_yol: str, kadin_yol: str) -> None:
        self.btn_seslendir.setEnabled(True)
        self.btn_alternatif_uret.setEnabled(True)
        self.btn_tekli_durdur.setEnabled(False)
        self.lbl_tekli_sonuc.setText(mesaj)

        if basarili and erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol):
            if hasattr(self, 'spn_tekli_tohum') and hasattr(self, 'chk_tohum_kilitle') and not self.chk_tohum_kilitle.isChecked():
                _son_t = int(getattr(self.tekli_worker, 'son_uretilen_tohum', 0) or 0)
                if _son_t > 0:
                    self.spn_tekli_tohum.setValue(_son_t)
            self.progress_tekli.setValue(100)
            self.progress_tekli.setFormat(tr('dialogue.tamamlandi_100'))
            self.son_erkek_veya_tek_ses = erkek_veya_tek_yol
            self.son_kadin_ses = kadin_yol
            self.btn_tekil_dinle.setEnabled(True)
            self.btn_farkli_kaydet.setEnabled(True)
            self.btn_kadin_dinle.setEnabled(bool(kadin_yol and os.path.exists(kadin_yol)))

            if self.chk_otomatik_numaralandir.isChecked():
                mevcut_ad = re.sub(r"\.(wav|mp3|flac|ogg|m4a)$", "", self.edt_dosya_adi.text().strip(), flags=re.IGNORECASE).strip()
                m = re.search(r"^(.*?)(\d+)$", mevcut_ad)
                if m:
                    onek, sayi_str = m.group(1), m.group(2)
                    yeni_sayi = str(int(sayi_str) + 1).zfill(len(sayi_str))
                    self.edt_dosya_adi.setText(f"{onek}{yeni_sayi}")
                else:
                    self.edt_dosya_adi.setText(f"{mevcut_ad}_002")

            if self.config_manager.user_settings.get("otomatik_oynat_tekli", True):
                self.ses_dosyasini_cal(erkek_veya_tek_yol)
            else:
                kelime_sayisi = max(1, len(self.txt_arapca_girdi.toPlainText().split()))
                self.waveform_widget.ses_dosyasini_yukle(erkek_veya_tek_yol, kelime_sayisi=kelime_sayisi)
        else:
            self.ses_oynatici.durdur()
            _tek_satir = ' '.join(str(mesaj or '').split())
            self.lbl_tekli_sonuc.setText((_tek_satir[:115] + '…') if len(_tek_satir) > 116 else _tek_satir)
            self.lbl_tekli_sonuc.setToolTip(str(mesaj or ''))
            self.lbl_durum_cubugu.setText((_tek_satir[:88] + '…') if len(_tek_satir) > 89 else _tek_satir)
            self.lbl_durum_cubugu.setToolTip(str(mesaj or ''))
            self.progress_tekli.setFormat(tr('wizard.durduruldu_uyarili'))
            if ("⏹" not in mesaj) and ("durduruldu" not in mesaj.lower()) and ("stopped" not in mesaj.lower()):
                QMessageBox.warning(self, tr('auto.main_window_87a940066a'), mesaj)
    # ------------------------------------------------------------------
    # SES ÇALMA, DALGA FORMU VE DOSYA İŞLEMLERİ
    # ------------------------------------------------------------------
    def ses_dosyasini_cal(self, dosya_yolu: str) -> None:
        if not dosya_yolu or not os.path.exists(dosya_yolu):
            return
        kelime_sayisi = max(1, len(self.txt_arapca_girdi.toPlainText().split()))
        self.waveform_widget.ses_dosyasini_yukle(dosya_yolu, kelime_sayisi=kelime_sayisi)
        ok, durum = self.ses_oynatici.cal(dosya_yolu)
        self.lbl_durum_cubugu.setText(durum)

    def _son_uretilen_sesi_dinle(self) -> None:
        if self.son_erkek_veya_tek_ses and os.path.exists(self.son_erkek_veya_tek_ses):
            self.ses_dosyasini_cal(self.son_erkek_veya_tek_ses)
        else:
            QMessageBox.information(self, tr('auto.main_window_9c7fac3996'), tr('auto.main_window_50ff027b4a'))

    def _oynatmayi_durdur(self) -> None:
        self.ses_oynatici.durdur()
        self.lbl_durum_cubugu.setText(tr('auto.main_window_21a9e2fb22'))

    def _tekli_cikti_klasorunu_ac(self) -> None:
        hedef = self.config_manager.get_default_output_dir() / "tekli_studyo"
        hedef.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(hedef.resolve()))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(hedef.resolve())))

    def _uretilen_sesi_farkli_kaydet(self) -> None:
        if not self.son_erkek_veya_tek_ses or not os.path.exists(self.son_erkek_veya_tek_ses):
            return
        kaynak = Path(self.son_erkek_veya_tek_ses)
        hedef, _ = QFileDialog.getSaveFileName(
            self,
            tr('auto.main_window_97c068be22'),
            str(Path.home() / "Desktop" / kaynak.name),
            tr_raw('auto.main_window_7d3fadb0e1', v0=kaynak.suffix),
        )
        if hedef:
            shutil.copy2(str(kaynak), str(hedef))
            QMessageBox.information(self, tr('common.info'), tr('auto.main_window_91c7fdf8f1', v0=hedef))

    def _teknik_log_ekle(self, mesaj: str) -> None:
        self.txt_teknik_log.append(mesaj)

    def _teknik_log_penceresi_ac(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle(tr('auto.main_window_24983f566f'))
        dlg.resize(740, 440)
        v = QVBoxLayout(dlg)
        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setPlainText(self.txt_teknik_log.toPlainText())
        v.addWidget(txt)
        btn = QPushButton(tr('common.close'))
        btn.clicked.connect(dlg.accept)
        v.addWidget(btn)
        dlg.exec()

    # ------------------------------------------------------------------
    # REFERANS HAVUZU VE TAM PRESET/DSP METOTLARI
    # ------------------------------------------------------------------
    def _referans_havuzu_tablosunu_yenile(self) -> None:
        _ar_h = sentez_dili_arapca_mi(self._aktif_sentez_dilini_getir())
        _hdr4 = self.tablo_ses_havuzu.horizontalHeaderItem(4)
        if _hdr4 is not None:
            _hdr4.setText(tr('auto.main_window_b846f469ae') if _ar_h else tr('phase3.col_universal_voice_profile'))
        if hasattr(self, 'btn_ref_metin_kaydet'):
            self.btn_ref_metin_kaydet.setVisible(_ar_h)
        havuz = self.config_manager.voice_pool
        self.tablo_ses_havuzu.setRowCount(len(havuz))
        arapca_font = profesyonel_arapca_font_olustur(16)

        for r_idx, ses in enumerate(havuz):
            vid = ses.get("id", "")
            yol = self.config_manager.resolve_voice_path(vid)
            var_mi = yol.exists() and yol.stat().st_size > 1000

            _gorunen_ad = tr(f"voice.{vid}.name", default=ses.get("ad", vid)) if self.config_manager.is_builtin_voice(vid) else ses.get("ad", vid)
            _kat_ham = str(ses.get("kategori", "") or "")
            _kat_ceviri = tr(f"ux14.cat_{_kat_ham}", default=f"{tr('gender.' + str(ses.get('cinsiyet', 'E')).upper(), ses.get('cinsiyet', 'E'))} / {_kat_ham}")
            self.tablo_ses_havuzu.setItem(r_idx, 0, QTableWidgetItem(vid))
            self.tablo_ses_havuzu.setItem(r_idx, 1, QTableWidgetItem(_gorunen_ad))
            self.tablo_ses_havuzu.setItem(r_idx, 2, QTableWidgetItem(_kat_ceviri))

            durum_it = QTableWidgetItem(tr('auto.main_window_89f60fd596') if var_mi else tr('auto.main_window_2fb980f52a'))
            _ok_yesil = "#34d399" if getattr(self, "tema_modu", "koyu") != "aydinlik" else "#047857"
            durum_it.setForeground(QColor(_ok_yesil) if var_mi else QColor("#dc2626"))
            self.tablo_ses_havuzu.setItem(r_idx, 3, durum_it)

            _ar_havuz = sentez_dili_arapca_mi(self._aktif_sentez_dilini_getir())
            _yerlesik_s = bool(ses.get('yerlesik', True))
            _ses_dil_low = str(ses.get('dil', 'universal')).lower()
            if _ar_havuz or (not _yerlesik_s):
                _ham_ref = str(ses.get('ref_metin', '')).replace('\u200f', '').replace('\u200e', '').strip()
                _rtl_h = _ar_havuz if _yerlesik_s else (_ses_dil_low in ('ar', 'fa') or bool(re.search(r'[\u0600-\u06FF]', _ham_ref)))
                metin_it = QTableWidgetItem((f'\u200f{_ham_ref}\u200f' if (_ham_ref and _rtl_h) else _ham_ref))
                metin_it.setFont(arapca_font if _rtl_h else QFont('Segoe UI', 10))
                metin_it.setTextAlignment(((Qt.AlignRight if _rtl_h else Qt.AlignLeft) | Qt.AlignAbsolute) | Qt.AlignVCenter)
            else:
                metin_it = QTableWidgetItem(tr('phase3.voice_universal_badge'))
                metin_it.setFlags(metin_it.flags() & ~Qt.ItemIsEditable)
                metin_it.setForeground(QColor('#cbd5e1' if getattr(self, 'tema_modu', 'koyu') != 'aydinlik' else '#1e3a8a'))
            self.tablo_ses_havuzu.setItem(r_idx, 4, metin_it)

            btn_dinle = QPushButton(tr('batch.dinle'))
            btn_dinle.setEnabled(var_mi)
            btn_dinle.clicked.connect(lambda checked=False, p=str(yol): self.ses_dosyasini_cal(p))
            self.tablo_ses_havuzu.setCellWidget(r_idx, 5, btn_dinle)

    def _tum_referanslari_on_temizle(self) -> None:
        sayac = 0
        for ses in self.config_manager.voice_pool:
            yol = self.config_manager.resolve_voice_path(ses["id"])
            if yol.exists():
                try:
                    referans_sesi_on_temizle(yol)
                    sayac += 1
                except Exception as e:
                    self._teknik_log_ekle(f"⚠️ Ön-temizlik hatası ({yol.name}): {e}")
        self._referans_havuzu_tablosunu_yenile()
        QMessageBox.information(
            self,
            tr('auto.main_window_e23bd8cd07'),
            tr('auto.main_window_78b259d162', v0=sayac),
        )

    def _ozel_referans_ses_ekle_diyalogu(self) -> None:
        dlg = OzelReferansSesEkleDialog(self.config_manager, self.ses_oynatici, parent=self)
        if dlg.exec() == QDialog.Accepted and dlg.eklenen_kayit:
            self._referans_havuzu_tablosunu_yenile()
            self._referans_kombolarini_doldur()
            QMessageBox.information(
                self,
                tr('auto.main_window_6c4ca9b7af'),
                tr('auto.main_window_9eadacb91d', v0=dlg.eklenen_kayit['ad']),
            )

    def _secili_ozel_sesi_sil(self) -> None:
        row = self.tablo_ses_havuzu.currentRow()
        if row < 0:
            return
        vid = self.tablo_ses_havuzu.item(row, 0).text() if self.tablo_ses_havuzu.item(row, 0) else ""
        if not self.config_manager.remove_custom_voice(vid):
            QMessageBox.warning(self, tr('common.info'), tr('auto.main_window_f5a4de518e'))
            return
        self._referans_havuzu_tablosunu_yenile()
        self._referans_kombolarini_doldur()

    def _referans_tablo_metinlerini_kaydet(self) -> None:
        degisen = 0
        for r in range(self.tablo_ses_havuzu.rowCount()):
            vid_it, mtn_it = self.tablo_ses_havuzu.item(r, 0), self.tablo_ses_havuzu.item(r, 4)
            if vid_it is None or mtn_it is None or not (mtn_it.flags() & Qt.ItemIsEditable):
                continue
            if vid_it.text().strip():
                self.config_manager.update_voice_prompt_text(vid_it.text().strip(), mtn_it.text().replace('\u200f', '').replace('\u200e', '').strip())
                degisen += 1
        if degisen:
            self._referans_havuzu_tablosunu_yenile()
            QMessageBox.information(self, tr('common.info'), tr('auto.main_window_34d7b2ea54'))

    def _genel_cikti_klasoru_sec(self) -> None:
        secilen = QFileDialog.getExistingDirectory(self, tr('auto.main_window_1ba982c6ed'), self.edt_genel_cikti_klasor.text())
        if secilen:
            self.edt_genel_cikti_klasor.setText(secilen)

    def _preset_ayarlari_forma_yukle(self) -> None:
        kod = self.cmb_preset_sec.currentData() or "cumle"
        p = self.config_manager.get_preset(kod)
        dsp = p.get("dsp", {})

        self.spn_p_hiz.setValue(cok_dilli_oransal_hiz(float(p.get("hiz", 0.92)), p, self._aktif_sentez_dilini_getir()))
        self.spn_p_temp.setValue(float(p.get("temperature", 0.55)))
        self.spn_p_topk.setValue(int(p.get("top_k", 28)))
        self.spn_p_topp.setValue(float(p.get("top_p", 0.85)))
        self.spn_p_min_tok.setValue(int(p.get("min_tokens", 25)))
        self.spn_p_max_tok.setValue(int(p.get("max_tokens", 550)))

        _kt_val = str(p.get("kelime_turu", "genel"))
        idx_kt = self.cmb_p_kelime_turu.findData(_kt_val)
        if idx_kt < 0:
            idx_kt = self.cmb_p_kelime_turu.findText(_kt_val)
        if idx_kt >= 0:
            self.cmb_p_kelime_turu.setCurrentIndex(idx_kt)

        idx_fmt = self.cmb_p_format.findText(str(p.get("varsayilan_format", "wav")).lower())
        if idx_fmt >= 0:
            self.cmb_p_format.setCurrentIndex(idx_fmt)

        self.spn_p_birlesik_bosluk.setValue(int(p.get("birlesik_bosluk_ms", 350)))
        self.chk_p_cift.setChecked(bool(p.get("cift_uretim_erkek_kadin", True)))
        self.chk_p_hikmet.setChecked(bool(p.get("hikmetli_durak_ekle", False)))
        self.chk_p_dinamik.setChecked(bool(p.get("dinamik_tonlama", True)))

        self.spn_dsp_hp.setValue(float(dsp.get("hp_freq", 80.0)))
        self.spn_dsp_lp.setValue(float(dsp.get("lp_freq", 11200.0)))
        self.spn_dsp_gate.setValue(float(dsp.get("gate_esigi", 0.020)))
        self.spn_dsp_aktif_esik.setValue(float(dsp.get("aktif_esik_katsayi", 0.018)))
        self.spn_dsp_bas_pay.setValue(float(dsp.get("bas_pay_ms", 55.0)))
        self.spn_dsp_son_pay.setValue(float(dsp.get("son_pay_ms", 250.0)))
        self.spn_dsp_drive.setValue(float(dsp.get("drive", 1.06)))
        self.spn_dsp_fade.setValue(float(dsp.get("fade_ms", 12.0)))
        self.spn_dsp_tepe.setValue(float(dsp.get("tepe_normalizasyon", 0.891)))
        if hasattr(self, "chk_dsp_lufs"):
            self.chk_dsp_lufs.setChecked(bool(dsp.get("lufs_dengele", True)))
        if hasattr(self, "spn_dsp_hedef_lufs"):
            self.spn_dsp_hedef_lufs.setValue(float(dsp.get("hedef_lufs", -18.5)))
            self.spn_dsp_hedef_lufs.setEnabled(bool(dsp.get("lufs_dengele", True)))
        if hasattr(self, "chk_dsp_ic_bosluk"):
            self.chk_dsp_ic_bosluk.setChecked(bool(dsp.get("ic_bosluk_sikistir", True)))

    def _preset_ayarlarini_kaydet(self) -> None:
        kod = self.cmb_preset_sec.currentData() or "cumle"
        _aktif_dil = self._aktif_sentez_dilini_getir()
        _girilen_hiz = float(self.spn_p_hiz.value())
        _fab_baz = {"tek_kelime": 0.90, "cumle": 0.92, "atasozu": 0.89, "diyalog": 0.94, "uzun_metin": 0.92}.get(kod, 0.92)
        _kayit_hiz = round(_girilen_hiz, 2) if sentez_dili_arapca_mi(_aktif_dil) else round(max(0.50, min(1.25, _girilen_hiz * _fab_baz)), 4)
        yeni = {
            "hiz": _kayit_hiz,
            "temperature": round(self.spn_p_temp.value(), 2),
            "top_k": int(self.spn_p_topk.value()),
            "top_p": round(self.spn_p_topp.value(), 2),
            "min_tokens": int(self.spn_p_min_tok.value()),
            "max_tokens": int(min(1200, max(self.spn_p_min_tok.value() + 20, self.spn_p_max_tok.value()))),
            "kelime_turu": str(self.cmb_p_kelime_turu.currentData() or self.cmb_p_kelime_turu.currentText()),
            "varsayilan_format": self.cmb_p_format.currentText(),
            "birlesik_bosluk_ms": int(self.spn_p_birlesik_bosluk.value()),
            "cift_uretim_erkek_kadin": self.chk_p_cift.isChecked(),
            "hikmetli_durak_ekle": self.chk_p_hikmet.isChecked(),
            "dinamik_tonlama": self.chk_p_dinamik.isChecked(),
            "dsp": {
                "hp_freq": round(self.spn_dsp_hp.value(), 1),
                "lp_freq": round(self.spn_dsp_lp.value(), 1),
                "gate_esigi": round(self.spn_dsp_gate.value(), 3),
                "aktif_esik_katsayi": round(self.spn_dsp_aktif_esik.value(), 3),
                "bas_pay_ms": round(self.spn_dsp_bas_pay.value(), 1),
                "son_pay_ms": round(self.spn_dsp_son_pay.value(), 1),
                "drive": round(self.spn_dsp_drive.value(), 2),
                "fade_ms": round(self.spn_dsp_fade.value(), 1),
                "tepe_normalizasyon": round(self.spn_dsp_tepe.value(), 3),
                "lufs_dengele": bool(self.chk_dsp_lufs.isChecked()) if hasattr(self, "chk_dsp_lufs") else True,
                "hedef_lufs": round(self.spn_dsp_hedef_lufs.value(), 1) if hasattr(self, "spn_dsp_hedef_lufs") else -18.5,
                "ic_bosluk_sikistir": bool(self.chk_dsp_ic_bosluk.isChecked()) if hasattr(self, "chk_dsp_ic_bosluk") else True,
            },
        }
        self.config_manager.user_settings["varsayilan_cikti_klasoru"] = self.edt_genel_cikti_klasor.text().strip() or "cikti_sesler"
        if hasattr(self, "chk_tekli_bitis_oynat"):
            self.config_manager.user_settings["otomatik_oynat_tekli"] = self.chk_tekli_bitis_oynat.isChecked()
        self.config_manager.user_settings["otomatik_oynat_toplu_bitis"] = self.chk_toplu_bitis_oynat.isChecked()
        self.config_manager.save_user_preset(kod, yeni)

        varsayilan_kok = self.config_manager.get_default_output_dir()
        if hasattr(self, "sekme_4_toplu"):
            self.sekme_4_toplu.edt_toplu_cikti.setText(str(varsayilan_kok))
            if self.sekme_4_toplu.cmb_toplu_mod.currentData() == kod:
                self.sekme_4_toplu.chk_toplu_cift.setChecked(bool(yeni["cift_uretim_erkek_kadin"]))
        if hasattr(self, "sekme_5_diyalog"):
            if hasattr(self.sekme_5_diyalog, "edt_diyalog_ust_cikti"):
                self.sekme_5_diyalog.edt_diyalog_ust_cikti.setText(str(varsayilan_kok / "diyaloglar"))
            if hasattr(self.sekme_5_diyalog, "edt_metin_ust_cikti"):
                self.sekme_5_diyalog.edt_metin_ust_cikti.setText(str(varsayilan_kok / "metinler"))
            if kod == "diyalog" and hasattr(self.sekme_5_diyalog, "spn_diyalog_bosluk"):
                self.sekme_5_diyalog.spn_diyalog_bosluk.setValue(int(yeni["birlesik_bosluk_ms"]))
            elif kod == "uzun_metin" and hasattr(self.sekme_5_diyalog, "spn_metin_bosluk"):
                self.sekme_5_diyalog.spn_metin_bosluk.setValue(int(yeni["birlesik_bosluk_ms"]))

        _lufs_yeni = bool(yeni["dsp"].get("lufs_dengele", True))
        self.config_manager.user_settings["ses_dengele_aktif"] = _lufs_yeni
        self.config_manager.save_user_settings()
        if hasattr(self, "chk_ses_dengele"):
            self.chk_ses_dengele.blockSignals(True)
            self.chk_ses_dengele.setChecked(_lufs_yeni)
            self.chk_ses_dengele.blockSignals(False)

        if self.cmb_tekli_mod.currentData() == kod:
            fmt = str(yeni["varsayilan_format"]).upper()
            idx_f = self.cmb_cikti_format.findText(fmt)
            if idx_f >= 0:
                self.cmb_cikti_format.setCurrentIndex(idx_f)
            if hasattr(self, "chk_cift_uretim"):
                self.chk_cift_uretim.setChecked(bool(yeni["cift_uretim_erkek_kadin"]))
        self._tekli_tonlama_degisti()

        QMessageBox.information(
            self,
            tr("phase3.saved_and_synced"),
            tr('auto.main_window_7fb7ce6e63', v0=kod),
        )

    def _secili_preseti_sifirla(self) -> None:
        kod = self.cmb_preset_sec.currentData() or "cumle"
        self.config_manager.reset_preset_to_factory(kod)
        self._preset_ayarlari_forma_yukle()
        if self.cmb_tekli_mod.currentData() == kod and hasattr(self, 'chk_cift_uretim'):
            self.chk_cift_uretim.setChecked(bool(self.config_manager.get_preset(kod).get('cift_uretim_erkek_kadin', False)))
        self._tekli_tonlama_degisti()
        QMessageBox.information(self, tr('auto.main_window_2fce175aa3'), tr('auto.main_window_7a870cc96d'))

    def _tum_presetleri_sifirla(self) -> None:
        cevap = QMessageBox.question(
            self,
            tr('auto.main_window_b74d466e57'),
            tr('auto.main_window_d0e8ea32df'),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if cevap == QMessageBox.Yes:
            self.config_manager.reset_all_to_factory()
            self._preset_ayarlari_forma_yukle()
            self._tekli_tonlama_degisti()
            QMessageBox.information(self, tr('auto.main_window_2fce175aa3'), tr('auto.main_window_ee9aa9392d'))

    # ------------------------------------------------------------------
    # GÜVENLİ KAPATMA (closeEvent — terminate() Kullanmadan VRAM Korumalı)
    # ------------------------------------------------------------------
    def _iscileri_guvenli_durdur_ve_bekle(self, worker: Optional[QThread], bekleme_ms: int = 6000) -> bool:
        if worker is None:
            return True
        try:
            if not worker.isRunning():
                return True
            if hasattr(worker, "durdur"):
                worker.durdur()
            else:
                worker.quit()
            if not worker.wait(bekleme_ms):
                self._teknik_log_ekle("⚠️ İş parçacığı güvenli durdurma için ek süre bekliyor...")
                worker.wait(2500)
            return not worker.isRunning()
        except RuntimeError:
            return True

    def _aktif_uretim_kilidini_guncelle(self) -> None:
        """
        Toplu veya tekli üretim sürerken sekmeler arası gezinmeyi ve dinlemeyi açık bırakır;
        yalnızca diğer sekmelerdeki çakışan üretim/kurulum butonlarını geçici olarak kilitler.
        """
        tekli_calisiyor = bool(self.tekli_worker is not None and self.tekli_worker.isRunning())
        toplu_calisiyor = bool(
            hasattr(self, "sekme_4_toplu")
            and self.sekme_4_toplu.batch_worker is not None
            and self.sekme_4_toplu.batch_worker.isRunning()
        )
        ozel_calisiyor = bool(
            hasattr(self, "sekme_5_diyalog")
            and self.sekme_5_diyalog.ozel_worker is not None
            and self.sekme_5_diyalog.ozel_worker.isRunning()
        )
        herhangi_biri_calisiyor = tekli_calisiyor or toplu_calisiyor or ozel_calisiyor

        if hasattr(self, "btn_kurulum_merkezi"):
            self.btn_kurulum_merkezi.setEnabled(not herhangi_biri_calisiyor)

        if hasattr(self, "btn_seslendir") and not tekli_calisiyor:
            self.btn_seslendir.setEnabled(not (toplu_calisiyor or ozel_calisiyor))
            self.btn_alternatif_uret.setEnabled(not (toplu_calisiyor or ozel_calisiyor))

        if hasattr(self, "sekme_4_toplu") and not toplu_calisiyor:
            self.sekme_4_toplu.btn_toplu_baslat.setEnabled(not (tekli_calisiyor or ozel_calisiyor))
            self.sekme_4_toplu.btn_toplu_secmeli.setEnabled(not (tekli_calisiyor or ozel_calisiyor))

        if hasattr(self, "sekme_5_diyalog") and not ozel_calisiyor:
            self.sekme_5_diyalog.btn_diyalog_uret.setEnabled(not (tekli_calisiyor or toplu_calisiyor))
            self.sekme_5_diyalog.btn_diyalog_coklu_uret.setEnabled(not (tekli_calisiyor or toplu_calisiyor))
            self.sekme_5_diyalog.btn_metin_uret.setEnabled(not (tekli_calisiyor or toplu_calisiyor))
            self.sekme_5_diyalog.btn_metin_coklu_uret.setEnabled(not (tekli_calisiyor or toplu_calisiyor))

        self.gpu_durumunu_guncelle()

    def tum_oturum_durumlarini_kaydet(self) -> None:
        """Uygulama kapanırken 4. ve 5. sekmelerdeki güncel kaynak dosya ve tablo verilerini diske kaydeder."""
        try:
            if hasattr(self, "sekme_4_toplu") and hasattr(self.sekme_4_toplu, "oturum_durumunu_kaydet"):
                self.sekme_4_toplu.oturum_durumunu_kaydet()
            if hasattr(self, "sekme_5_diyalog") and hasattr(self.sekme_5_diyalog, "oturum_durumunu_kaydet"):
                self.sekme_5_diyalog.oturum_durumunu_kaydet()
        except Exception as e:
            print(f"⚠️ Kapanış oturum kaydı uyarısı: {e}")

    def closeEvent(self, event: QCloseEvent) -> None:
        calisan_var = (
            (self.tekli_worker is not None and self.tekli_worker.isRunning())
            or (hasattr(self, "sekme_4_toplu") and self.sekme_4_toplu.batch_worker is not None and self.sekme_4_toplu.batch_worker.isRunning())
            or (hasattr(self, "sekme_5_diyalog") and self.sekme_5_diyalog.ozel_worker is not None and self.sekme_5_diyalog.ozel_worker.isRunning())
        )

        if calisan_var:
            cevap = QMessageBox.question(
                self,
                tr('auto.main_window_2e26953fbd'),
                tr('auto.main_window_3d7e7c68db'),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if cevap != QMessageBox.Yes:
                event.ignore()
                return

        if hasattr(self, "_gpu_telemetri_timer"):
            self._gpu_telemetri_timer.stop()

        self.tum_oturum_durumlarini_kaydet()
        self.ses_oynatici.durdur()

        if self.studyo_motor is not None:
            self.studyo_motor.durdur()

        toplu_w = self.sekme_4_toplu.batch_worker if hasattr(self, "sekme_4_toplu") else None
        ozel_w = self.sekme_5_diyalog.ozel_worker if hasattr(self, "sekme_5_diyalog") else None
        eski_toplu = list(getattr(self.sekme_4_toplu, "_bekleyen_eski_isciler", [])) if hasattr(self, "sekme_4_toplu") else []
        eski_ozel = list(getattr(self.sekme_5_diyalog, "_bekleyen_ozel_isciler", [])) if hasattr(self, "sekme_5_diyalog") else []

        ses_iscileri = (
            [
                (self.tekli_worker, 6000),
                (toplu_w, 6000),
                (ozel_w, 6000),
            ]
            + [(w, 3000) for w in list(getattr(self, "_bekleyen_tekli_isciler", []))]
            + [(w, 3000) for w in eski_toplu]
            + [(w, 3000) for w in eski_ozel]
        )

        ses_iscileri_durdu = all([self._iscileri_guvenli_durdur_ve_bekle(w, sure) for w, sure in ses_iscileri])
        self._iscileri_guvenli_durdur_ve_bekle(self._guncelleme_worker, 800)

        if not ses_iscileri_durdu:
            if self.studyo_motor is not None and hasattr(self.studyo_motor, "durdur_istegi"):
                self.studyo_motor.durdur_istegi = False
            if hasattr(self, "_gpu_telemetri_timer") and not self._gpu_telemetri_timer.isActive():
                self._gpu_telemetri_timer.start(5000)
            self._aktif_uretim_kilidini_guncelle()
            QMessageBox.information(
                self,
                tr('auto.main_window_980552a0f7'),
                tr('auto.main_window_1eb2a2910e'),
            )
            event.ignore()
            return

        if self.studyo_motor is not None:
            self.studyo_motor.bosalt()

        super().closeEvent(event)

from ui.i18n_bridge import LumaVoxI18nMixin, erken_dil_yukle


class LumaVoxMainWindow(LumaVoxI18nMixin, MuallimunStudyoMainWindow):
    def __init__(self, config_manager: ConfigManager, *args, **kwargs):
        # Faz 2B: Kayıtlı arayüz dili widget'lar oluşturulmadan önce yüklenir;
        # böylece Sekme 4/5 ve diyaloglar ilk açılışta doğru dilde doğar.
        erken_dil_yukle(config_manager)
        super().__init__(config_manager=config_manager, *args, **kwargs)
        self._lumavox_i18n_baslat()

    def _gorunum_modunu_uygula(self, *args, **kwargs) -> None:
        super()._gorunum_modunu_uygula(*args, **kwargs)
        if hasattr(self, "_gorunum_buton_metnini_dil_ile_guncelle"):
            self._gorunum_buton_metnini_dil_ile_guncelle()

