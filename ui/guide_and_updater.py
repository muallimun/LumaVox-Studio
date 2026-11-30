#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Onboarding Tour, User Guide & GitHub Release Updater
"""

import os
import re
import time
import uuid
import html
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
from core.i18n import i18n as _lv_i18n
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

class BaslangicTuruDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        bind_window_title(self, "guide.lumavox_studio_adim_adim_baslangic")
        self.setMinimumSize(860, 560)
        self.resize(920, 600)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        ust_bar = QHBoxLayout()
        self.lbl_baslik = bind_text(QLabel(), "guide.hos_geldiniz_5_adimda_studyo")
        self.lbl_baslik.setStyleSheet("font-size: 13.5pt; font-weight: bold; color: #10b981;")
        ust_bar.addWidget(self.lbl_baslik)
        ust_bar.addStretch()

        self.lbl_adim_sayac = bind_text(QLabel(), "guide.adim_1_5")
        self.lbl_adim_sayac.setStyleSheet(
            "background-color: #0284c7; color: white; padding: 5px 14px; border-radius: 12px; font-weight: bold;"
        )
        ust_bar.addWidget(self.lbl_adim_sayac)
        layout.addLayout(ust_bar)

        self.stack = QStackedWidget()
        self._sayfalari_olustur()
        layout.addWidget(self.stack, stretch=1)

        alt_bar = QHBoxLayout()
        self.chk_bir_daha_gosterme = bind_text(QCheckBox(), "guide.acilista_bu_baslangic_turunu_bir")
        self.chk_bir_daha_gosterme.setChecked(True)
        alt_bar.addWidget(self.chk_bir_daha_gosterme)
        alt_bar.addStretch()

        self.btn_geri = bind_text(QPushButton(), "guide.onceki_adim")
        self.btn_geri.setFixedHeight(34)
        self.btn_geri.clicked.connect(self._onceki_adim)
        alt_bar.addWidget(self.btn_geri)

        self.btn_ileri = bind_text(QPushButton(), "guide.sonraki_adim")
        self.btn_ileri.setFixedHeight(34)
        self.btn_ileri.setStyleSheet("background-color: #0284c7; color: white; padding: 6px 16px; font-weight: bold;")
        self.btn_ileri.clicked.connect(self._sonraki_adim)
        alt_bar.addWidget(self.btn_ileri)

        self.btn_bitir = bind_text(QPushButton(), "guide.studyoyu_kullanmaya_basla")
        self.btn_bitir.setFixedHeight(34)
        self.btn_bitir.setStyleSheet("background-color: #059669; color: white; padding: 6px 18px; font-weight: bold;")
        self.btn_bitir.clicked.connect(self._turu_tamamla)
        alt_bar.addWidget(self.btn_bitir)

        layout.addLayout(alt_bar)
        self._buton_durumlarini_guncelle()
        on_language_changed(self, self._dili_canli_yenile_tur)

    def _sistem_sagligi_html_uret(self) -> str:
        gpu_bilgi = gpu_vram_durumu_getir()
        anlik_c = gpu_sicakligi_oku()
        sicaklik_ek = tr("guide.anlik_sicaklik_c", anlik_c=anlik_c) if anlik_c is not None else ""
        termal = self.config_manager.termal_ayarlari_getir()
        ffmpeg_var = bool(shutil.which("ffmpeg"))
        mevcut_ref = sum(
            1 for s in self.config_manager.voice_pool
            if self.config_manager.resolve_voice_path(s["id"]).exists()
        )
        toplam_ref = len(self.config_manager.voice_pool)

        gpu_durum = (
            tr("guide.aktif_bos_vram_gb", cihaz_adi=gpu_bilgi['cihaz_adi'], v1=gpu_bilgi.get('bos_gb', 0), v2=gpu_bilgi.get('toplam_gb', 0), sicaklik_ek=sicaklik_ek)
            if gpu_bilgi["aktif"]
            else tr("guide.cpu_modu_harici_cuda_gpu")
        )
        termal_durum = (
            tr("guide.aktif_c_duraklat_c_devam", duraklat_derece=termal['duraklat_derece'], devam_derece=termal['devam_derece'], mola_satir_araligi=termal['mola_satir_araligi'], mola_suresi_sn=termal['mola_suresi_sn'])
            if termal.get("aktif", True)
            else tr("guide.kapali_gpu_optimize_penceresinden_acilab")
        )
        ffmpeg_durum = (
            tr("guide.kurulu_192kbps_mp3_limiter_ve")
            if ffmpeg_var
            else tr("guide.eksik_yalnizca_wav_uretilebilir_mp3")
        )
        ref_durum = (
            tr("guide.referans_ses_dosyasi_hazir", mevcut_ref=mevcut_ref, toplam_ref=toplam_ref)
            if mevcut_ref >= 8
            else tr("guide.referans_ses_bulundu", mevcut_ref=mevcut_ref, toplam_ref=toplam_ref)
        )

        return tr("guide.adim_1_canli_sistem_sagligi", APP_VERSION=APP_VERSION, gpu_durum=gpu_durum, termal_durum=termal_durum, ad=tr(f"hw_tier.{gpu_bilgi['profil_detay']['kod']}.title", gpu_bilgi['profil_detay']['ad']), ffmpeg_durum=ffmpeg_durum, ref_durum=ref_durum)

    def _sayfa_widget_olustur(self, html_icerik: str) -> QWidget:
        sayfa = QWidget()
        v = QVBoxLayout(sayfa)
        v.setContentsMargins(4, 4, 4, 4)
        tarayici = QTextBrowser()
        tarayici.setOpenExternalLinks(True)
        tarayici.setHtml(html_icerik)
        v.addWidget(tarayici)
        return sayfa

    def _dili_canli_yenile_tur(self) -> None:
        eski_idx = self.stack.currentIndex()
        while self.stack.count() > 0:
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self._sayfalari_olustur()
        if 0 <= eski_idx < self.stack.count():
            self.stack.setCurrentIndex(eski_idx)
        self._buton_durumlarini_guncelle()

    def _sayfalari_olustur(self) -> None:
        self.stack.addWidget(self._sayfa_widget_olustur(self._sistem_sagligi_html_uret()))

        sayfa2_html = tr("guide.adim_2_ses_motorlari_ve")
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa2_html))

        sayfa3_html = tr("guide.adim_3_tekli_studyo_yazi")
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa3_html))

        sayfa4_html = tr("guide.adim_4_toplu_seslendirme_kalici")
        self.stack.addWidget(self._sayfa_widget_olustur(sayfa4_html))

        sayfa5_html = tr("guide.adim_5_coklu_rol_diyalog")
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
        bind_text(self.lbl_adim_sayac, "guide.adim", v1=idx + 1, toplam=toplam)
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
        bind_window_title(self, "guide.lumavox_studio_kapsamli_tanitim_rehberi")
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
        lbl = bind_text(QLabel(), "guide.lumavox_studio_kullanim_kilavuzu_ve")
        lbl.setStyleSheet("font-size: 12pt; font-weight: bold; color: #0284c7;")
        ust.addWidget(lbl)
        ust.addStretch()

        btn_tur_ac = bind_text(QPushButton(), "guide.5_adimli_baslangic_turunu_ac")
        btn_tur_ac.clicked.connect(self._baslangic_turunu_ac)
        ust.addWidget(btn_tur_ac)

        btn_disa_aktar = bind_text(QPushButton(), "guide.cevrimici_web_kilavuzunu_ac_muallimun")
        btn_disa_aktar.setCursor(Qt.PointingHandCursor)
        bind_tooltip(btn_disa_aktar, "guide.web_guide_tip", url="https://github.com/muallimun/LumaVox-Studio")
        btn_disa_aktar.setStyleSheet("background-color: #059669; color: white;")
        btn_disa_aktar.clicked.connect(self._kilavuzu_html_kaydet)
        ust.addWidget(btn_disa_aktar)
        layout.addLayout(ust)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setUsesScrollButtons(False)
        self._sekmeleri_hazirla()
        on_language_changed(self, self._dili_canli_yenile_kilavuz)
        layout.addWidget(self.tabs, stretch=1)

        alt = QHBoxLayout()
        alt.addWidget(bind_text(QLabel(), "guide.surum_v_muallimun_dijital_egitim", APP_VERSION=APP_VERSION))
        alt.addStretch()
        btn_kapat = bind_text(QPushButton(), "common.close")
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
        self.tabs.addTab(w, str(baslik).replace("&&", "&").replace("&", "&&"))

    def _dili_canli_yenile_kilavuz(self) -> None:
        eski_idx = self.tabs.currentIndex()
        self.tabs.clear()
        self._sekmeleri_hazirla()
        if 0 <= eski_idx < self.tabs.count():
            self.tabs.setCurrentIndex(eski_idx)

    def _sekmeleri_hazirla(self) -> None:
        self._sekme_ekle(
            tr("guide.1_genel_modeller"),
            tr("guide.lumavox_studio_v1_2_2"),
        )

        self._sekme_ekle(
            tr("guide.2_vakif_harekeleme"),
            tr("guide.fasih_arapca_vakif_vasil_motoru"),
        )

        self._sekme_ekle(
            tr("guide.3_toplu_termal_koruma"),
            tr("guide.toplu_seslendirme_kalici_kuyruk_termal"),
        )

        self._sekme_ekle(
            tr("guide.4_diyalog_metin"),
            tr("guide.coklu_rol_diyalog_8_karakter"),
        )

        self._sekme_ekle(
            tr("guide.5_dsp_kalite_qa"),
            tr("guide.5_katmanli_24khz_studyo_dsp"),
        )

        self._sekme_ekle(
            tr("guide.6_kisayollar_sss"),
            tr("guide.klavye_kisayollari_ve_sik_karsilasilan"),
        )

    def _kilavuzu_html_kaydet(self) -> None:
        QDesktopServices.openUrl(QUrl("https://github.com/muallimun/LumaVox-Studio"))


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
            "User-Agent": f"LumaVoxStudio/{self.mevcut_surum}",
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
                    "yayin_notlari": str(veri.get(f"notes_{_lv_i18n.current_lang}", "") or veri.get("notes", "") or veri.get("notes_en", "") or veri.get("notes_tr", "")),
                    "indir_url": re.sub(r"^\[([^\[\]]+)\]\(.*\)$", r"\1", str(veri.get("download_url", f"https://github.com/{self.github_repo}/releases")).strip()),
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

        bind_window_title(self, "guide.github_surum_ve_guncelleme_kontrolu")
        self.setMinimumSize(620, 380)
        self.resize(660, 420)

        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        self.setStyleSheet(studyo_tema_qss_olustur(tema))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        lbl_ust = bind_text(QLabel(), "guide.mevcut_uygulama_surumu_v", APP_VERSION=APP_VERSION)
        lbl_ust.setStyleSheet("font-size: 11pt; color: #10b981;")
        layout.addWidget(lbl_ust)

        repo_bar = QHBoxLayout()
        repo_bar.addWidget(bind_text(QLabel(), "guide.github_deposu"))
        self.edt_repo = QLineEdit(repo_varsayilan)
        fix_direction(self.edt_repo, "ltr")
        repo_bar.addWidget(self.edt_repo, stretch=1)

        self.btn_denetle = bind_text(QPushButton(), "guide.simdi_kontrol_et")
        self.btn_denetle.setStyleSheet("background-color: #0284c7; color: white;")
        self.btn_denetle.clicked.connect(self.guncelleme_sorgula)
        repo_bar.addWidget(self.btn_denetle)
        layout.addLayout(repo_bar)

        self.lbl_durum = bind_text(QLabel(), "guide.surum_durumu_sorgulanmaya_hazir")
        self.lbl_durum.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(self.lbl_durum)

        self.txt_notlar = QTextBrowser()
        bind_placeholder(self.txt_notlar, "guide.yeni_surum_degisiklik_notlari_changelog")
        layout.addWidget(self.txt_notlar, stretch=1)

        alt_bar = QHBoxLayout()
        self.chk_oto_kontrol = bind_text(QCheckBox(), "guide.uygulama_acilisinda_yeni_surumu_otomatik")
        self.chk_oto_kontrol.setChecked(bool(self.config_manager.user_settings.get("otomatik_guncelleme_kontrolu", True)))
        self.chk_oto_kontrol.toggled.connect(self._oto_ayar_kaydet)
        alt_bar.addWidget(self.chk_oto_kontrol)
        alt_bar.addStretch()

        self.btn_github_ac = bind_text(QPushButton(), "guide.github_sayfasini_indirmeyi_ac")
        self.btn_github_ac.setStyleSheet("background-color: #059669; color: white; padding: 6px 14px;")
        self.btn_github_ac.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.indir_url)))
        alt_bar.addWidget(self.btn_github_ac)

        btn_kapat = bind_text(QPushButton(), "common.close")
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
        bind_text(self.lbl_durum, "guide.github_uzerinden_yeni_surum_kontrol")
        self.worker = GitHubGuncellemeKontrolWorker(github_repo=repo, mevcut_surum=APP_VERSION)
        self.worker.sonuc_sinyali.connect(self._sonuc_goster)
        self.worker.start()

    def _sonuc_goster(self, basarili: bool, bilgi: Dict[str, Any]) -> None:
        self.btn_denetle.setEnabled(True)
        self.indir_url = str(bilgi.get("indir_url", self.indir_url))

        if not basarili:
            bind_text(self.lbl_durum, "guide.github_deposuna_su_an_ulasilamadi")
            self.txt_notlar.setHtml(
                tr("guide.github_deponuz_yayina_alindiginda_ve", v1=self.edt_repo.text().strip())
            )
            return

        uzak = bilgi.get("uzak_surum", APP_VERSION)
        notlar = html.escape(str(bilgi.get("yayin_notlari") or tr("guide.degisiklik_notu_belirtilmemis")))
        if bilgi.get("yeni_surum_var"):
            bind_text(self.lbl_durum, "guide.yeni_surum_mevcut_v_mevcut", uzak=uzak, APP_VERSION=APP_VERSION)
            self.lbl_durum.setStyleSheet("color: #10b981; font-weight: bold; font-size: 10.5pt;")
            self.txt_notlar.setHtml(tr("guide.v_yenilikleri", uzak=uzak, notlar=notlar))
        else:
            bind_text(self.lbl_durum, "guide.uygulamaniz_guncel_v", APP_VERSION=APP_VERSION)
            self.txt_notlar.setHtml(tr("guide.en_guncel_surumu_v_kullaniyorsunuz", APP_VERSION=APP_VERSION, notlar=notlar))
