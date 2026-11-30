#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Tab 5 Coordinator: Multi-Role Dialogue & Long-Text Studio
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

from ui.tab_dialogue_mixin import DiyalogAltSekmeMixin
from ui.tab_longtext_mixin import UzunMetinAltSekmeMixin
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

from ui.i18n_bridge import (
    STATUS_GENERATING,
    STATUS_STOPPED,
    item_status_code,
    set_status_item,
    status_is_failed,
    status_is_ok,
)


def _durum_tipi_aktifsiz(item: Optional[QTableWidgetItem]) -> str:
    """Durum hücresinin dil-bağımsız koduna göre vurgu tipi (tema yenilemede 'aktif' kullanılmaz)."""
    kod = item_status_code(item)
    if status_is_ok(kod):
        return "tamam"
    if status_is_failed(kod):
        return "hata"
    return "normal"



def _liste_gomulu_demo_mu(liste: List[Dict[str, Any]]) -> Tuple[bool, str]:
    # Listenin gömülü demo verisi olup olmadığını ve hangi dile ait olduğunu döndürür.
    if not liste or not isinstance(liste[0], dict):
        return True, ""
    ilk_id = str(liste[0].get("id", "")).strip().lower()
    for pfx in ("tr_", "en_", "es_", "fa_", "fr_", "de_"):
        if ilk_id.startswith(pfx):
            return True, pfx[:2]
    if ilk_id.startswith(("dlg_00", "metin_00")):
        return True, "ar"
    return False, ""


class DiyalogUzunMetinSekmesi(QWidget, DiyalogAltSekmeMixin, UzunMetinAltSekmeMixin):
    def __init__(self, ana_pencere):
        super().__init__(ana_pencere)
        self.ana_pencere = ana_pencere
        self.config_manager = ana_pencere.config_manager
        self.ozel_worker: Optional[QThread] = None
        self._bekleyen_ozel_isciler: List[QThread] = []
        self.diyalog_listesi: List[Dict[str, Any]] = [dict(d) for d in GOMULU_DEMO_DIYALOGLAR]
        self.metin_listesi: List[Dict[str, Any]] = [dict(m) for m in GOMULU_DEMO_METINLER]
        self.secili_diyalog_indisleri: Set[int] = set()
        self.secili_metin_indisleri: Set[int] = set()
        self.son_birlesik_diyalog_yolu: str = ""
        self.son_birlesik_metin_yolu: str = ""
        self._rol_rotasyon_sayaci: int = 0
        self.uzman_mod: bool = False
        self.koyu_tema: bool = (self.config_manager.user_settings.get("tema_modu", "koyu") != "aydinlik")
        self._diyalog_tablo_yukleniyor: bool = False
        self._metin_tablo_yukleniyor: bool = False

        self._son_diyalog_tek_satir_mi: bool = False
        self._son_metin_tek_satir_mi: bool = False
        self._aktif_ozel_sekme: str = ''
        self._diyalog_devam_modu: bool = False
        self._metin_devam_modu: bool = False
        self._son_diyalog_coklu: bool = False
        self._son_metin_coklu: bool = False
        self._son_diyalog_satirlar: Optional[List[int]] = None
        self._son_metin_satirlar: Optional[List[int]] = None

        self._arayuzu_olustur()
        self._oturum_veya_demo_yukle()

    def _arayuzu_olustur(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)

        self.alt_tabs = QTabWidget()
        layout.addWidget(self.alt_tabs)

        idx_a = add_tab(self.alt_tabs, self._alt_sekme_diyalog_olustur(), "tabs.tab5_dialogue")
        idx_b = add_tab(self.alt_tabs, self._alt_sekme_uzun_metin_olustur(), "tabs.tab5_longtext")
        del idx_a, idx_b

    def sentez_dilini_uygula(self, dil_kodu: str, ornek_guncelle: bool = False) -> None:
        from core.language_phonetics import sentez_dili_arapca_mi, sentez_dili_rtl_mi
        ar_mi = sentez_dili_arapca_mi(dil_kodu)
        rtl_mi = sentez_dili_rtl_mi(dil_kodu)
        for cmb_d in (getattr(self, "cmb_diyalog_sentez_dili", None), getattr(self, "cmb_metin_sentez_dili", None)):
            if isinstance(cmb_d, QComboBox):
                idx_d = cmb_d.findData(dil_kodu)
                if idx_d >= 0 and cmb_d.currentData() != dil_kodu:
                    cmb_d.blockSignals(True)
                    cmb_d.setCurrentIndex(idx_d)
                    cmb_d.blockSignals(False)

        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        if hasattr(self, "cmb_diyalog_motor"):
            _motor_secici_doldur(self.cmb_diyalog_motor, aktif_m, dil_kodu=dil_kodu)
        if hasattr(self, "cmb_metin_motor"):
            _motor_secici_doldur(self.cmb_metin_motor, aktif_m, dil_kodu=dil_kodu)

        for ad in ("btn_dlg_vakif", "btn_dlg_harekele", "btn_metin_vakif", "btn_metin_harekele"):
            w = getattr(self, ad, None)
            if w is not None:
                w.setVisible(ar_mi)

        hiza = (Qt.AlignRight if rtl_mi else Qt.AlignLeft) | Qt.AlignVCenter
        satir_font = profesyonel_arapca_font_olustur(16) if rtl_mi else QFont("Segoe UI", 10)
        if hasattr(self, "tablo_diyalog"):
            self.tablo_diyalog.setColumnHidden(5, not ar_mi)
            hdr_d = self.tablo_diyalog.horizontalHeaderItem(4)
            if hdr_d is not None:
                hdr_d.setText(tr("dialogue.col_arabic") if ar_mi else tr("phase3.col_dialogue_line"))
            for r in range(self.tablo_diyalog.rowCount()):
                it = self.tablo_diyalog.item(r, 4)
                if it is not None:
                    it.setFont(satir_font)
                    it.setTextAlignment(hiza)
        if hasattr(self, "tablo_metin_cumleler"):
            self.tablo_metin_cumleler.setColumnHidden(2, not ar_mi)
            for r in range(self.tablo_metin_cumleler.rowCount()):
                it = self.tablo_metin_cumleler.item(r, 1)
                if it is not None:
                    it.setFont(satir_font)
                    it.setTextAlignment(hiza)
        if hasattr(self, "txt_uzun_paragraf"):
            from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula
            qtextedit_yon_ve_hiza_uygula(self.txt_uzun_paragraf, rtl_mi=rtl_mi, font=satir_font)

        _d_dm, _d_lg = _liste_gomulu_demo_mu(getattr(self, "diyalog_listesi", []))
        if (_d_dm and _d_lg != dil_kodu) or (ornek_guncelle and getattr(self, "_diyalog_demo_aktif_mi", False)):
            if hasattr(self, "_diyalog_demo_yukle"):
                self._diyalog_demo_yukle()
        _m_dm, _m_lg = _liste_gomulu_demo_mu(getattr(self, "metin_listesi", []))
        if (_m_dm and _m_lg != dil_kodu) or (ornek_guncelle and getattr(self, "_metin_demo_aktif_mi", False)):
            if hasattr(self, "_metin_demo_yukle"):
                self._metin_demo_yukle()

    def uzman_mod_guncelle(self, uzman_mi: bool) -> None:
        self.uzman_mod = uzman_mi

    def tema_guncelle(self, tema_kodu: str) -> None:
        self.koyu_tema = (tema_kodu != "aydinlik")
        for r in range(self.tablo_diyalog.rowCount()):
            tip = _durum_tipi_aktifsiz(self.tablo_diyalog.item(r, 6))
            _tablo_satirini_vurgula(self.tablo_diyalog, r, tip, self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
        for r in range(self.tablo_metin_cumleler.rowCount()):
            tip = _durum_tipi_aktifsiz(self.tablo_metin_cumleler.item(r, 3))
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, tip, self.koyu_tema, metin_sutunlari=(0, 1, 3))

    def _motor_tercihini_kaydet(self, cmb: QComboBox) -> None:
        kod = cmb.currentData() or "SPARK_ARABIC"
        self.config_manager.user_settings["aktif_motor_tercihi"] = kod
        self.config_manager.save_user_settings()
        ana = getattr(self, "ana_pencere", None)
        if ana is not None and hasattr(ana, "_motor_secimini_tum_sekmelere_senkronize_et"):
            ana._motor_secimini_tum_sekmelere_senkronize_et(kod)

    def _referans_listelerini_doldur(self) -> None:
        if hasattr(self, "cmb_metin_anlatici"):
            eski_anlatici = self.cmb_metin_anlatici.currentData()
            self.cmb_metin_anlatici.clear()
            for ses in self.config_manager.voice_pool:
                self.cmb_metin_anlatici.addItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"]), ses["id"])
            if eski_anlatici:
                idx_a = self.cmb_metin_anlatici.findData(eski_anlatici)
                if idx_a >= 0:
                    self.cmb_metin_anlatici.setCurrentIndex(idx_a)

        if hasattr(self, "tablo_diyalog") and self.tablo_diyalog.rowCount() > 0:
            for r_idx in range(self.tablo_diyalog.rowCount()):
                cmb = self.tablo_diyalog.cellWidget(r_idx, 3)
                if isinstance(cmb, QComboBox):
                    eski_secim = cmb.currentData()
                    cmb.clear()
                    for ses in self.config_manager.voice_pool:
                        cmb.addItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"]), ses["id"])
                    if eski_secim:
                        idx_s = cmb.findData(eski_secim)
                        if idx_s >= 0:
                            cmb.setCurrentIndex(idx_s)

    def oturum_durumunu_kaydet(self) -> None:
        """5. sekmedeki diyalog ve uzun metin listelerini kalıcı oturum dosyasına kaydeder."""
        try:
            veri = {
                "diyalog_listesi": self.diyalog_listesi,
                "metin_listesi": self.metin_listesi,
                "aktif_diyalog_idx": self.cmb_hazir_diyalog.currentData(),
                "aktif_metin_idx": self.cmb_hazir_metin.currentData(),
                "diyalog_ust_cikti": self.edt_diyalog_ust_cikti.text().strip(),
                "metin_ust_cikti": self.edt_metin_ust_cikti.text().strip(),
                "diyalog_birlestir": self.chk_diyalog_birlestir.isChecked(),
                "metin_birlestir": self.chk_metin_birlestir.isChecked(),
            }
            self.config_manager.oturum_durumu_kaydet("sekme_5_diyalog", veri)
        except Exception as e:
            print(f"⚠️ 5. sekme oturum kayıt uyarısı: {e}")

    def _oturum_veya_demo_yukle(self) -> None:
        """Açılışta 5. sekmenin son yüklenen diyalog ve metin listelerini geri yükler."""
        oturum = self.config_manager.oturum_durumu_yukle().get("sekme_5_diyalog", {})
        from core.multilingual_datasets import get_dialogues_for_lang, get_passages_for_lang
        _cur_dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        _k_dlg = oturum.get("diyalog_listesi") if isinstance(oturum.get("diyalog_listesi"), list) else []
        _d_demo, _d_dil = _liste_gomulu_demo_mu(_k_dlg)
        self._diyalog_demo_aktif_mi = _d_demo
        if _k_dlg and not (_d_demo and _d_dil != _cur_dil):
            self.diyalog_listesi = _k_dlg
        else:
            self.diyalog_listesi = get_dialogues_for_lang(_cur_dil, GOMULU_DEMO_DIYALOGLAR)

        _k_mtn = oturum.get("metin_listesi") if isinstance(oturum.get("metin_listesi"), list) else []
        _m_demo, _m_dil = _liste_gomulu_demo_mu(_k_mtn)
        self._metin_demo_aktif_mi = _m_demo
        if _k_mtn and not (_m_demo and _m_dil != _cur_dil):
            self.metin_listesi = _k_mtn
        else:
            self.metin_listesi = get_passages_for_lang(_cur_dil, GOMULU_DEMO_METINLER)

        if oturum.get("diyalog_ust_cikti"):
            self.edt_diyalog_ust_cikti.setText(str(oturum["diyalog_ust_cikti"]))
        if oturum.get("metin_ust_cikti"):
            self.edt_metin_ust_cikti.setText(str(oturum["metin_ust_cikti"]))
        if "diyalog_birlestir" in oturum:
            self.chk_diyalog_birlestir.blockSignals(True)
            self.chk_diyalog_birlestir.setChecked(bool(oturum["diyalog_birlestir"]))
            self.chk_diyalog_birlestir.blockSignals(False)
        if "metin_birlestir" in oturum:
            self.chk_metin_birlestir.blockSignals(True)
            self.chk_metin_birlestir.setChecked(bool(oturum["metin_birlestir"]))
            self.chk_metin_birlestir.blockSignals(False)

        self._diyalog_ve_metin_secicilerini_yenile()

        d_idx = oturum.get("aktif_diyalog_idx")
        if d_idx is not None:
            bul_d = self.cmb_hazir_diyalog.findData(d_idx)
            if bul_d >= 0:
                self.cmb_hazir_diyalog.setCurrentIndex(bul_d)
        m_idx = oturum.get("aktif_metin_idx")
        if m_idx is not None:
            bul_m = self.cmb_hazir_metin.findData(m_idx)
            if bul_m >= 0:
                self.cmb_hazir_metin.setCurrentIndex(bul_m)

    def _ozel_duraklat_veya_devam(self) -> None:
        if not self.ozel_worker or not hasattr(self.ozel_worker, "_duraklat_istegi"):
            return
        if getattr(self.ozel_worker, "_duraklat_istegi", False):
            self.ozel_worker.devam_et()
            bind_text(self.btn_diyalog_duraklat, "common.pause")
            bind_text(self.btn_metin_duraklat, "common.pause")
        else:
            self.ozel_worker.duraklat()
            bind_text(self.btn_diyalog_duraklat, "common.resume")
            bind_text(self.btn_metin_duraklat, "common.resume")

    def _ozel_isci_hazirla_ve_bekle(self) -> bool:
        if self.ozel_worker is not None and self.ozel_worker.isRunning():
            if hasattr(self.ozel_worker, "durdur"):
                self.ozel_worker.durdur()
            if not self.ozel_worker.wait(2500):
                QMessageBox.information(
                    self,
                    tr("common.gpu_releasing_title"),
                    tr("common.gpu_releasing_msg"),
                )
                return False
        return True

    def _ozel_isci_bitti_temizle(self, w: QThread) -> None:
        if w in self._bekleyen_ozel_isciler:
            self._bekleyen_ozel_isciler.remove(w)
        if w is not self.ozel_worker and self.ozel_worker is not None and self.ozel_worker.isRunning():
            return
        self.cmb_hazir_diyalog.setEnabled(True)
        self.cmb_hazir_metin.setEnabled(True)
        self.btn_diyalog_uret.setEnabled(True)
        self.btn_diyalog_coklu_uret.setEnabled(True)
        self.btn_diyalog_duraklat.setEnabled(False)
        bind_text(self.btn_diyalog_duraklat, "common.pause")
        if not getattr(self, "_diyalog_devam_modu", False):
            self._ozel_durdur_butonu_ayarla("diyalog", "pasif")
        self.btn_metin_uret.setEnabled(True)
        self.btn_metin_coklu_uret.setEnabled(True)
        self.btn_metin_duraklat.setEnabled(False)
        bind_text(self.btn_metin_duraklat, "common.pause")
        if not getattr(self, "_metin_devam_modu", False):
            self._ozel_durdur_butonu_ayarla("metin", "pasif")
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

    def _ozel_durdur_butonu_ayarla(self, sekme: str, mod: str) -> None:
        btn = self.btn_diyalog_durdur if sekme == "diyalog" else self.btn_metin_durdur
        attr = "_diyalog_devam_modu" if sekme == "diyalog" else "_metin_devam_modu"
        if mod == "durdur":
            setattr(self, attr, False)
            bind_text(btn, "common.stop")
            btn.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            btn.setEnabled(True)
        elif mod == "devam":
            setattr(self, attr, True)
            bind_text(btn, "common.resume_stopped")
            btn.setStyleSheet('QPushButton { background-color: #d97706; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b45309; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            btn.setEnabled(True)
        else:
            setattr(self, attr, False)
            bind_text(btn, "common.stop")
            btn.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            btn.setEnabled(False)

    def _diyalog_kalan_satirlar(self) -> List[int]:
        havuz = self._son_diyalog_satirlar if self._son_diyalog_satirlar is not None else list(range(self.tablo_diyalog.rowCount()))
        return [r for r in havuz if 0 <= r < self.tablo_diyalog.rowCount() and not status_is_ok(item_status_code(self.tablo_diyalog.item(r, 6)))]

    def _metin_kalan_satirlar(self) -> List[int]:
        havuz = self._son_metin_satirlar if self._son_metin_satirlar is not None else list(range(self.tablo_metin_cumleler.rowCount()))
        return [r for r in havuz if 0 <= r < self.tablo_metin_cumleler.rowCount() and not status_is_ok(item_status_code(self.tablo_metin_cumleler.item(r, 3)))]

    def _diyalog_durdur_veya_devam(self) -> None:
        if getattr(self, "_diyalog_devam_modu", False):
            kalan = self._diyalog_kalan_satirlar()
            if not kalan:
                self._ozel_durdur_butonu_ayarla("diyalog", "pasif")
                return
            self._diyalog_sentez_ve_birlestir_baslat(sadece_satirlar=kalan)
        else:
            self._ozel_islemi_durdur(sifirla_mi=False)

    def _metin_durdur_veya_devam(self) -> None:
        if getattr(self, "_metin_devam_modu", False):
            kalan = self._metin_kalan_satirlar()
            if not kalan:
                self._ozel_durdur_butonu_ayarla("metin", "pasif")
                return
            self._uzun_metin_sentez_ve_birlestir_baslat(sadece_satirlar=kalan)
        else:
            self._ozel_islemi_durdur(sifirla_mi=False)

    def _ozel_islemi_durdur(self, sifirla_mi: bool = False) -> None:
        if self.ozel_worker is not None and hasattr(self.ozel_worker, "durdur"):
            self.ozel_worker.durdur()

        for r in range(self.tablo_diyalog.rowCount()):
            it = self.tablo_diyalog.item(r, 6)
            if it and item_status_code(it) == STATUS_GENERATING:
                set_status_item(it, STATUS_STOPPED)
            _tablo_satirini_vurgula(self.tablo_diyalog, r, _durum_tipi_aktifsiz(it), self.koyu_tema, metin_sutunlari=(0, 1, 2, 4, 6))
        for r in range(self.tablo_metin_cumleler.rowCount()):
            it = self.tablo_metin_cumleler.item(r, 3)
            if it and item_status_code(it) == STATUS_GENERATING:
                set_status_item(it, STATUS_STOPPED)
            _tablo_satirini_vurgula(self.tablo_metin_cumleler, r, _durum_tipi_aktifsiz(it), self.koyu_tema, metin_sutunlari=(0, 1, 3))

        self.cmb_hazir_diyalog.setEnabled(True)
        self.cmb_hazir_metin.setEnabled(True)
        self.btn_diyalog_uret.setEnabled(True)
        self.btn_diyalog_coklu_uret.setEnabled(True)
        self.btn_diyalog_duraklat.setEnabled(False)
        bind_text(self.btn_diyalog_duraklat, "common.pause")

        self.btn_metin_uret.setEnabled(True)
        self.btn_metin_coklu_uret.setEnabled(True)
        self.btn_metin_duraklat.setEnabled(False)
        bind_text(self.btn_metin_duraklat, "common.pause")

        if not sifirla_mi and self._aktif_ozel_sekme == "diyalog" and self._diyalog_kalan_satirlar():
            self._ozel_durdur_butonu_ayarla("diyalog", "devam")
            bind_format(self.progress_diyalog, "common.stopped_can_resume")
        else:
            self._ozel_durdur_butonu_ayarla("diyalog", "pasif")
            bind_format(self.progress_diyalog, "common.stopped_ready")

        if not sifirla_mi and self._aktif_ozel_sekme == "metin" and self._metin_kalan_satirlar():
            self._ozel_durdur_butonu_ayarla("metin", "devam")
            bind_format(self.progress_metin, "common.stopped_can_resume")
        else:
            self._ozel_durdur_butonu_ayarla("metin", "pasif")
            bind_format(self.progress_metin, "common.stopped_ready")

        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

    def _diyalog_ve_metin_secicilerini_yenile(self) -> None:
        self._diyalog_filtresini_uygula()
        if self.cmb_hazir_diyalog.count() > 0:
            self.cmb_hazir_diyalog.setCurrentIndex(0)
            self._secili_diyalogu_tabloya_yukle()

        self._metin_filtresini_uygula()
        if self.cmb_hazir_metin.count() > 0:
            self.cmb_hazir_metin.setCurrentIndex(0)
            self._secili_metni_yukle()
