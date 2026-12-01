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

from core.multilingual_datasets import get_batch_examples_for_lang
from core.language_phonetics import dil_ornek_metin_getir, sentez_dili_arapca_mi, sentez_dili_rtl_mi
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
    on_language_changed,
    bind_text,
    bind_tooltip,
    bind_title,
    bind_format,
    bind_header_labels,
    add_combo_item,
    STATUS_READY,
    STATUS_EXISTING,
    STATUS_GENERATING,
    STATUS_PREPARING,
    STATUS_CORRUPT,
    STATUS_STOPPED,
    status_text,
    status_code_from_legacy,
    set_status_item,
    item_status_code,
    bind_status_column,
    status_is_ok,
    status_is_failed,
    status_is_pending,
    LV_STATUS_ROLE,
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

# Durum hücresinde "🎯 Seçili (Sırada)" işaretini dil-bağımsız tutan rol (kod: STATUS_READY).
_SECILI_SIRADA_ROLE = int(Qt.UserRole) + 121

# İçerik türü (preset kodu) → çeviri anahtarı: batch.mode_<kod>
_BILINEN_MOD_KODLARI = ("tek_kelime", "cumle", "atasozu", "diyalog", "uzun_metin")
# Duygu tonu kodu → çeviri anahtarı: batch.emotion_<kod>
_BILINEN_DUYGU_KODLARI = frozenset({
    "otomatik",
    "tek_kelime_sozluk",
    "muallim_net",
    "babacan_hikmetli",
    "canli_diyalog",
    "soru_merak",
    "coskulu_hitabet",
    "oykuleyici_dingin",
})

# Kuyruk tablosu sütun başlıkları ve ipuçları (sütun sırasıyla)
_KUYRUK_BASLIK_ANAHTARLARI: List[Tuple[str, str]] = [
    ("batch.col_id", "batch.col_id_tip"),
    ("batch.col_arabic", "batch.col_arabic_tip"),
    ("batch.col_waqf", "batch.col_waqf_tip"),
    ("batch.col_meaning", "batch.col_meaning_tip"),
    ("batch.col_voice", "batch.col_voice_tip"),
    ("batch.col_status", "batch.col_status_tip"),
    ("batch.col_listen", "batch.col_listen_tip"),
    ("batch.col_action", "batch.col_action_tip"),
]


# core/studyo_motoru ve core/batch_worker'ın gönderdiği (Türkçe) ilerleme mesajları → çeviri anahtarı.
# Yalnızca görüntüleme için eşlenir; hiçbir mantık bu metinlere bağlı değildir.
_MOTOR_ILERLEME_ANAHTARLARI: List[Tuple[str, str]] = [
    ("⏳ Ses motoru belleğe yükleniyor...", "batch.progress_engine_loading"),
    ("⚡ Hızlı Direkt Neural TTS (Çevrimiçi) sentezleniyor...", "batch.eng_fast_tts_synth"),
    ("🎚️ 24kHz 5-Katmanlı Stüdyo DSP uygulanıyor...", "batch.eng_dsp_5layer"),
    ("🔊 BiCodec 24kHz ses dalgası çözülüyor...", "batch.eng_bicodec_decode"),
    ("📥 Spark-TTS 24kHz modeli belleğe yükleniyor...", "batch.eng_spark_loading"),
    ("🎛️ Referans ses kimliği ve tonlama aktarılıyor...", "batch.eng_ref_transfer"),
    ("🔄 Akustik kalite koruması: 2. deneme yapılıyor...", "batch.eng_quality_retry"),
    ("🛡️ Saf Akustik Klonlama güvencesi uygulanıyor...", "batch.eng_pure_clone"),
    ("🗣️ Coqui XTTS v2 ses dalgası sentezleniyor...", "batch.eng_xtts_synth"),
    ("🎚️ Doğal Sönümlenmeli Stüdyo DSP Mastering uygulanıyor...", "batch.eng_dsp_mastering"),
    ("⏳ Metin ve ses motoru hazırlanıyor...", "batch.eng_preparing"),
    ("✅ Hızlı Direkt TTS ile ses üretildi!", "batch.eng_fast_tts_done"),
    ("✅ Ses üretimi tamamlandı!", "batch.eng_done"),
    ("🎨 OmniVoice 0.6B ses tasarımı / klonlama sentezleniyor...", "fazc.eng_omnivoice_synth"),
    ("⏳ Ses motoru hazırlanıyor...", "workers.engine_preparing"),
    ("⚡ Kokoro-82M sentezleniyor...", "phase3.eng_kokoro_synth"),
    ("🇮🇷 Meta MMS-TTS Farsça (Çevrimdışı) sentezleniyor...", "phase3.eng_mms_fa_synth"),
    ("🎭 Chatterbox Multilingual sentezleniyor...", "phase3.eng_chatterbox_synth"),
]

_RE_ILERLEME_YUZDE = re.compile(r"^%(\d+)\s*—\s*(.*)$", re.S)
_RE_ILERLEME_TERMAL = re.compile(r"GPU Termal Koruma:\s*(\d+)\s*°C\s*->\s*(\d+)\s*°C.*?\((\d+)\s*sn\)", re.S)
_RE_ILERLEME_MOLA = re.compile(r"GPU Dinlendirme Molası\s*\((\d+)\.\s*satır\)\s*(?:\[(\d+)\s*°C\])?\s*:\s*(\d+)\s*sn", re.S)
_RE_ILERLEME_SATIR = re.compile(r"^\[Satır\s+(\d+)([^\]]*)\]\s*(.*)$", re.S)
_RE_ILERLEME_BOLUM = re.compile(r"^\[Bölüm\s+(\d+)\s*/\s*(\d+)\]\s*(.*)$", re.S)


def _motor_mesajini_yerellestir(mesaj: str) -> str:
    # Motorun serbest ilerleme veya hata metnini aktif arayüz diline çevirir.
    m = str(mesaj or "").strip()
    if not m:
        return ""
    if m.startswith("[Erkek] "):
        return f"[{tr('phase3.tag_male')}] {_motor_mesajini_yerellestir(m[8:])}"
    if m.startswith("[Kadın] "):
        return f"[{tr('phase3.tag_female')}] {_motor_mesajini_yerellestir(m[8:])}"
    bolum = _RE_ILERLEME_BOLUM.match(m)
    if bolum:
        return tr(
            "batch.progress_part",
            part=int(bolum.group(1)),
            parts=int(bolum.group(2)),
            message=_motor_mesajini_yerellestir(bolum.group(3)),
        )
    if "henüz kurulu değil" in m or "kurulu değil" in m:
        for _eng_ad in ("OmniVoice 0.6B", "Chatterbox Multilingual", "Kokoro-82M", "Meta MMS-TTS Farsça", "Coqui XTTS v2", "Edge-TTS"):
            if _eng_ad.lower() in m.lower():
                return tr("phase3.err_engine_not_installed", engine=_eng_ad)
    if "y?klenemedi" in m or "y?kleme hatas?" in m:
        _m_err = re.match(r"^(.+?)\s+(?:modeli\s+)?(?:y?klenemedi|y?kleme hatas?)[:\s]*(.*)$", m)
        if _m_err:
            return tr("phase3.err_engine_load_failed", engine=_m_err.group(1).strip(), detail=_m_err.group(2).strip())
    if "Cızırtı/gürültü reddedildi" in m or "kalite kontrolünden geçemedi" in m or "Cızırtı/gürültü reddi" in m:
        return tr("phase3.err_quality_rejected")
    cekirdek = m.rstrip(".…! ")
    if len(cekirdek) >= 8:
        for orijinal, anahtar in _MOTOR_ILERLEME_ANAHTARLARI:
            orijinal_cekirdek = orijinal.rstrip(".…! ")
            if orijinal_cekirdek.startswith(cekirdek) or cekirdek.startswith(orijinal_cekirdek):
                return tr(anahtar)
    return m


def _ilerleme_aciklamasini_yerellestir(aciklama: str) -> str:
    """StudyoBatchWorker.ilerleme_sinyali açıklamasını (\"%N — ...\" sonrası) yerelleştirir."""
    a = str(aciklama or "").strip()
    if not a:
        return ""
    termal = _RE_ILERLEME_TERMAL.search(a)
    if termal:
        return tr(
            "batch.progress_thermal",
            current=int(termal.group(1)),
            target=int(termal.group(2)),
            seconds=int(termal.group(3)),
        )
    mola = _RE_ILERLEME_MOLA.search(a)
    if mola:
        if mola.group(2):
            return tr(
                "batch.progress_rest_break_temp",
                row=int(mola.group(1)),
                temp=int(mola.group(2)),
                seconds=int(mola.group(3)),
            )
        return tr("batch.progress_rest_break", row=int(mola.group(1)), seconds=int(mola.group(3)))
    satir = _RE_ILERLEME_SATIR.match(a)
    if satir:
        etiket = satir.group(2)
        mesaj = _motor_mesajini_yerellestir(satir.group(3))
        if "Erkek" in etiket:
            anahtar = "batch.progress_row_male"
        elif "Kadın" in etiket:
            anahtar = "batch.progress_row_female"
        else:
            anahtar = "batch.progress_row"
        return tr(anahtar, row=int(satir.group(1)), message=mesaj)
    return _motor_mesajini_yerellestir(a)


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
        self._durdur_devam_modu: bool = False
        self._son_hedef_indisler: List[int] = []
        self.aktif_kaynak_dosya: str = "demo_listesi"
        self.uzman_mod: bool = False
        self.koyu_tema: bool = (self.config_manager.user_settings.get("tema_modu", "koyu") != "aydinlik")
        self._tablo_yukleniyor: bool = False

        self.setAcceptDrops(True)
        self._arayuzu_olustur()
        self.uzman_mod_guncelle(False)
        on_language_changed(self, self._dil_degisti)

    # ── Faz 2B: canlı dil değişimi yardımcıları ─────────────────────────
    def _baslik_ipuclarini_uygula(self) -> None:
        for c_i, (_, ipucu_anahtari) in enumerate(_KUYRUK_BASLIK_ANAHTARLARI):
            h_item = self.tablo_kuyruk.horizontalHeaderItem(c_i)
            if h_item is not None:
                h_item.setToolTip(tr(ipucu_anahtari))

    def _secili_sirada_isaretle(self, durum_it: QTableWidgetItem, secili: bool) -> None:
        """"🎯 Seçili (Sırada)" görünümü: kod STATUS_READY kalır, işaret ayrı rolde tutulur."""
        set_status_item(durum_it, STATUS_READY)
        durum_it.setData(_SECILI_SIRADA_ROLE, bool(secili))
        if secili:
            durum_it.setText(tr("batch.secili_sirada"))

    def _dil_degisti(self) -> None:
        """Dil değişiminde bağlama ile kapsanmayan dinamik metinleri yeniler."""
        self._baslik_ipuclarini_uygula()
        onceki = self._tablo_yukleniyor
        self._tablo_yukleniyor = True
        try:
            for r in range(self.tablo_kuyruk.rowCount()):
                it = self.tablo_kuyruk.item(r, 5)
                if it is not None and it.data(_SECILI_SIRADA_ROLE):
                    it.setText(tr("batch.secili_sirada"))
            # Satır ses seçicileri (kısa E1/K1 etiketleri) seçimi koruyarak yeniden kurulur.
            self._referans_listelerini_doldur()
        finally:
            self._tablo_yukleniyor = onceki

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

        adim1_grup = bind_text(QGroupBox(), "batch.adim_1_veri_dosyasi_yukleyin")
        adim1_v = QVBoxLayout(adim1_grup)
        adim1_v.setContentsMargins(10, 8, 10, 8)
        adim1_v.setSpacing(6)

        a1_satir1 = QHBoxLayout()
        a1_satir1.setSpacing(6)
        _lbl_td, self.cmb_toplu_sentez_dili = _sentez_dili_secici_olustur(self.ana_pencere, "cmb_toplu_sentez_dili", 142)
        a1_satir1.addWidget(_lbl_td)
        a1_satir1.addWidget(self.cmb_toplu_sentez_dili)
        a1_satir1.addWidget(bind_text(QLabel(), "batch.icerik_turu"))
        self.cmb_toplu_mod = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_mod, 145)
        for kod in ["tek_kelime", "cumle", "atasozu", "diyalog", "uzun_metin"]:
            p = self.config_manager.get_preset(kod)
            add_combo_item(self.cmb_toplu_mod, f"batch.mode_{kod}", kod, default=str(p["baslik"]))
        self.cmb_toplu_mod.setCurrentIndex(1)
        bind_tooltip(self.cmb_toplu_mod, "batch.toplu_seslendirilecek_icerigin_turunu_ke")
        self.cmb_toplu_mod.currentIndexChanged.connect(self._toplu_mod_degisti)
        a1_satir1.addWidget(self.cmb_toplu_mod, stretch=1)

        btn_demo_yukle = bind_text(QPushButton(), "batch.ornek_demo_yukle")
        btn_demo_yukle.setFixedHeight(28)
        bind_tooltip(btn_demo_yukle, "batch.secili_icerik_turune_ait_hazir")
        btn_demo_yukle.clicked.connect(self._gomulu_demo_setini_yukle)
        a1_satir1.addWidget(btn_demo_yukle)
        adim1_v.addLayout(a1_satir1)

        a1_satir2 = QHBoxLayout()
        a1_satir2.setSpacing(6)
        btn_dosya_ac = bind_text(QPushButton(), "batch.bilgisayardan_dosya_yukle")
        btn_dosya_ac.setFixedHeight(28)
        bind_tooltip(btn_dosya_ac, "batch.bilgisayarinizdan_excel_xlsx_json_csv")
        btn_dosya_ac.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 4px 12px; font-weight: bold;"
        )
        btn_dosya_ac.clicked.connect(self._dosyadan_ice_aktar_diyalogu)
        a1_satir2.addWidget(btn_dosya_ac, stretch=1)

        a1_satir2.addWidget(bind_text(QLabel(), "batch.sablon"))
        self.cmb_sablon_format = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_sablon_format, 105)
        add_combo_item(self.cmb_sablon_format, "batch.excel_xlsx", ".xlsx")
        add_combo_item(self.cmb_sablon_format, "batch.json_json", ".json")
        add_combo_item(self.cmb_sablon_format, "batch.csv_csv", ".csv")
        add_combo_item(self.cmb_sablon_format, "batch.metin_txt", ".txt")
        bind_tooltip(self.cmb_sablon_format, "batch.indirmek_istediginiz_ornek_sablonun_dosy")
        a1_satir2.addWidget(self.cmb_sablon_format)

        btn_sablon_indir = bind_text(QPushButton(), "batch.sablon_indir")
        btn_sablon_indir.setFixedHeight(28)
        bind_tooltip(btn_sablon_indir, "batch.secili_icerik_turu_icin_ornek")
        btn_sablon_indir.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 4px 10px;")
        btn_sablon_indir.clicked.connect(self._ornek_sablon_indir)
        a1_satir2.addWidget(btn_sablon_indir)
        adim1_v.addLayout(a1_satir2)

        ust_kartlar_h.addWidget(adim1_grup, stretch=1)

        adim2_grup = bind_text(QGroupBox(), "batch.adim_2_seslendirme_motoru_ve")
        adim2_v = QVBoxLayout(adim2_grup)
        adim2_v.setContentsMargins(10, 8, 10, 8)
        adim2_v.setSpacing(6)

        a2_satir1 = QHBoxLayout()
        a2_satir1.setSpacing(8)
        a2_satir1.addWidget(bind_text(QLabel(), "batch.motor"))
        self.cmb_toplu_motor = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_motor, 175)
        aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        _motor_secici_doldur(self.cmb_toplu_motor, aktif_m, dil_kodu=self.config_manager.user_settings.get("sentez_dili", "ar"))
        self.cmb_toplu_motor.currentIndexChanged.connect(self._toplu_motor_secimi_degisti)
        a2_satir1.addWidget(self.cmb_toplu_motor, stretch=1)

        self.chk_toplu_cift = bind_text(QCheckBox(), "batch.erkek_kadin_cift_uretim")
        self.chk_toplu_cift.setChecked(True)
        bind_tooltip(self.chk_toplu_cift, "batch.isaretli_oldugunda_her_satiri_hem")
        self.chk_toplu_cift.setStyleSheet("font-weight: bold; color: #0284c7;")
        self.chk_toplu_cift.toggled.connect(self._toplu_cift_secimi_degisti)
        a2_satir1.addWidget(self.chk_toplu_cift)
        adim2_v.addLayout(a2_satir1)

        a2_satir2 = QHBoxLayout()
        a2_satir2.setSpacing(6)
        self.lbl_toplu_erkek = bind_text(QLabel(), "batch.erkek")
        self.cmb_toplu_erkek_ref = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_erkek_ref, 130)
        bind_tooltip(self.cmb_toplu_erkek_ref, "batch.varsayilan_erkek_ses_karakterini_secin")
        a2_satir2.addWidget(self.lbl_toplu_erkek)
        a2_satir2.addWidget(self.cmb_toplu_erkek_ref, stretch=1)

        self.lbl_toplu_kadin = bind_text(QLabel(), "batch.kadin")
        self.cmb_toplu_kadin_ref = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_kadin_ref, 130)
        bind_tooltip(self.cmb_toplu_kadin_ref, "batch.varsayilan_kadin_ses_karakterini_secin")
        a2_satir2.addWidget(self.lbl_toplu_kadin)
        a2_satir2.addWidget(self.cmb_toplu_kadin_ref, stretch=1)
        adim2_v.addLayout(a2_satir2)

        ust_kartlar_h.addWidget(adim2_grup, stretch=1)
        layout.addLayout(ust_kartlar_h)

        self.uzman_ayar_kutusu = bind_text(QGroupBox(), "batch.uzman_mod_duygu_tonu_cikti")
        uz_grid = QHBoxLayout(self.uzman_ayar_kutusu)
        uz_grid.setContentsMargins(10, 6, 10, 6)
        uz_grid.setSpacing(8)

        uz_grid.addWidget(bind_text(QLabel(), "batch.tonlama"))
        self.cmb_toplu_duygu = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_toplu_duygu, 140)
        for d_kod, d_bilgi in DUYGU_TONU_PROFILLERI.items():
            add_combo_item(self.cmb_toplu_duygu, f"emotion.{d_kod}", d_kod, default=str(d_bilgi["ad"]))
        bind_tooltip(self.cmb_toplu_duygu, "batch.toplu_uretimde_kullanilacak_akustik_okum")
        uz_grid.addWidget(self.cmb_toplu_duygu, stretch=1)

        self.chk_mevcut_atla = bind_text(QCheckBox(), "batch.mevcutlari_atla_checkpoint")
        self.chk_mevcut_atla.setChecked(True)
        bind_tooltip(self.chk_mevcut_atla, "batch.daha_once_ayni_metin_ses")
        uz_grid.addWidget(self.chk_mevcut_atla)

        uz_grid.addWidget(bind_text(QLabel(), "batch.cikti_klasoru"))
        self.edt_toplu_cikti = QLineEdit(str(self.config_manager.get_default_output_dir()))
        fix_direction(self.edt_toplu_cikti, "ltr")
        self.edt_toplu_cikti.setMinimumWidth(130)
        bind_tooltip(self.edt_toplu_cikti, "batch.uretilen_ses_dosyalarinin_kaydedilecegi")
        uz_grid.addWidget(self.edt_toplu_cikti, stretch=1)

        btn_klasor_sec = bind_text(QPushButton(), "batch.degistir")
        btn_klasor_sec.setFixedHeight(26)
        bind_tooltip(btn_klasor_sec, "batch.ciktilarin_kaydedilecegi_klasoru_degisti")
        btn_klasor_sec.clicked.connect(self._cikti_klasoru_sec)
        uz_grid.addWidget(btn_klasor_sec)

        self.btn_vakif_yenile = bind_text(QPushButton(), "batch.vakiflari_guncelle")
        self.btn_vakif_yenile.setFixedHeight(26)
        bind_tooltip(self.btn_vakif_yenile, "batch.tablodaki_tum_arapca_metinlerin_vakifli")
        self.btn_vakif_yenile.clicked.connect(self._tablodaki_vakiflari_yenile)
        uz_grid.addWidget(self.btn_vakif_yenile)

        self.btn_checkpoint_sifirla = bind_text(QPushButton(), "batch.gecmisi_sifirla")
        self.btn_checkpoint_sifirla.setFixedHeight(26)
        bind_tooltip(self.btn_checkpoint_sifirla, "batch.bu_listeye_ait_checkpoint_gecmisini")
        self.btn_checkpoint_sifirla.clicked.connect(self._checkpoint_gecmisini_temizle)
        uz_grid.addWidget(self.btn_checkpoint_sifirla)

        layout.addWidget(self.uzman_ayar_kutusu)

        tablo_ust_bar = QHBoxLayout()
        tablo_ust_bar.setContentsMargins(2, 0, 2, 0)
        tablo_ust_bar.setSpacing(6)

        self.lbl_kuyruk_sayac = bind_text(QLabel(), "batch.adim_3_seslendirme_kuyrugu_0")
        self.lbl_kuyruk_sayac.setStyleSheet("font-weight: bold; color: #0284c7;")
        tablo_ust_bar.addWidget(self.lbl_kuyruk_sayac)
        tablo_ust_bar.addStretch()

        tablo_ust_bar.addWidget(bind_text(QLabel(), "batch.gorunum"))
        self.cmb_kuyruk_filtre = QComboBox()
        _kompakt_combobox_ayarla(self.cmb_kuyruk_filtre, 175)
        add_combo_item(self.cmb_kuyruk_filtre, "batch.tum_kayitlari_goster", "TUMU")
        add_combo_item(self.cmb_kuyruk_filtre, "batch.sadece_secilenleri_goster", "SECILENLER")
        add_combo_item(self.cmb_kuyruk_filtre, "batch.sadece_hatalilari_goster", "HATALILAR")
        add_combo_item(self.cmb_kuyruk_filtre, "batch.tamamlananlari_goster", "TAMAMLANANLAR")
        add_combo_item(self.cmb_kuyruk_filtre, "batch.bekleyenleri_goster", "BEKLEYENLER")
        bind_tooltip(self.cmb_kuyruk_filtre, "batch.kuyruk_tablosundaki_satirlari_durumlarin")
        self.cmb_kuyruk_filtre.currentIndexChanged.connect(self._kuyruk_filtresini_uygula)
        tablo_ust_bar.addWidget(self.cmb_kuyruk_filtre)

        self.btn_oto_harekele = bind_text(QPushButton(), "batch.harekesizleri_harekele")
        btn_oto_harekele = self.btn_oto_harekele
        btn_oto_harekele.setFixedHeight(26)
        btn_oto_harekele.setStyleSheet("background-color: #059669; color: white; border: none; padding: 2px 10px;")
        bind_tooltip(btn_oto_harekele, "batch.tablodaki_harekesiz_veya_eksik_harekeli")
        btn_oto_harekele.clicked.connect(lambda: self._tablodaki_harekesizleri_otomatik_harekele(sessiz=False))
        tablo_ust_bar.addWidget(btn_oto_harekele)

        self.btn_hatalilari_tekrarla = bind_text(QPushButton(), "batch.hatalilari_uret")
        self.btn_hatalilari_tekrarla.setFixedHeight(26)
        bind_tooltip(self.btn_hatalilari_tekrarla, "batch.tabloda_hata_veren_satirlari_tek")
        self.btn_hatalilari_tekrarla.clicked.connect(self._hatali_satirlari_yeniden_uret)
        tablo_ust_bar.addWidget(self.btn_hatalilari_tekrarla)
        
        self.btn_sesleri_denetle = bind_text(QPushButton(), "batch.sesleri_denetle")
        self.btn_sesleri_denetle.setFixedHeight(26)
        bind_tooltip(self.btn_sesleri_denetle, "batch.uretilmis_mevcut_ses_dosyalarini_4")
        self.btn_sesleri_denetle.clicked.connect(self._mevcut_sesleri_akustik_denetle)
        tablo_ust_bar.addWidget(self.btn_sesleri_denetle)

        self.btn_kuyrugu_kaydet = bind_text(QPushButton(), "batch.kuyrugu_kaydet")
        self.btn_kuyrugu_kaydet.setFixedHeight(26)
        bind_tooltip(self.btn_kuyrugu_kaydet, "batch.tablodaki_guncel_ve_harekelenmis_listeyi")
        self.btn_kuyrugu_kaydet.clicked.connect(self._guncel_kuyrugu_disa_aktar_diyalogu)
        tablo_ust_bar.addWidget(self.btn_kuyrugu_kaydet)

        self.btn_toplu_ifade_ekle = bind_text(QPushButton(), "fazb.btn_insert_expr")
        self.btn_toplu_ifade_ekle.setFixedHeight(26)
        bind_tooltip(self.btn_toplu_ifade_ekle, "fazb.btn_insert_expr_tip")
        self.btn_toplu_ifade_ekle.setStyleSheet(
            "background-color: #7c3aed; color: white; border: none; border-radius: 5px; padding: 3px 9px; font-weight: bold;"
        )
        self.btn_toplu_ifade_ekle.clicked.connect(self._toplu_ifade_menusu_ac)
        tablo_ust_bar.addWidget(self.btn_toplu_ifade_ekle)

        self.btn_toplu_telaffuz = bind_text(QPushButton(), "fazb.btn_lexicon")
        self.btn_toplu_telaffuz.setFixedHeight(26)
        bind_tooltip(self.btn_toplu_telaffuz, "fazb.btn_lexicon_tip")
        self.btn_toplu_telaffuz.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 3px 9px; font-weight: bold;"
        )
        self.btn_toplu_telaffuz.clicked.connect(self._toplu_telaffuz_penceresi_ac)
        tablo_ust_bar.addWidget(self.btn_toplu_telaffuz)

        btn_satir_ekle = bind_text(QPushButton(), "batch.satir_ekle")
        btn_satir_ekle.setFixedHeight(26)
        bind_tooltip(btn_satir_ekle, "batch.kuyruk_tablosunun_sonuna_yeni_bir")
        btn_satir_ekle.clicked.connect(self._tabloya_bos_satir_ekle)
        tablo_ust_bar.addWidget(btn_satir_ekle)

        btn_satir_sil = bind_text(QPushButton(), "batch.satir_sil")
        btn_satir_sil.setFixedHeight(26)
        bind_tooltip(btn_satir_sil, "batch.tabloda_tiklayarak_sectiginiz_satiri_ses")
        btn_satir_sil.clicked.connect(self._tablodan_secili_satiri_sil)
        tablo_ust_bar.addWidget(btn_satir_sil)

        btn_tablo_temizle = bind_text(QPushButton(), "batch.kaynagi_kaldir")
        btn_tablo_temizle.setFixedHeight(26)
        bind_tooltip(btn_tablo_temizle, "batch.mevcut_listeyi_temizler_ve_kuyrugu")
        btn_tablo_temizle.setStyleSheet("background-color: #475569; color: white;")
        btn_tablo_temizle.clicked.connect(self._tabloyu_temizle)
        tablo_ust_bar.addWidget(btn_tablo_temizle)
        layout.addLayout(tablo_ust_bar)

        self.tablo_kuyruk = QTableWidget(0, 8)
        self.tablo_kuyruk.setObjectName("tablo_kuyruk")
        self.tablo_kuyruk.verticalHeader().setDefaultSectionSize(42)
        bind_header_labels(self.tablo_kuyruk, [b[0] for b in _KUYRUK_BASLIK_ANAHTARLARI])
        self._baslik_ipuclarini_uygula()
        # Durum sütunu (5): dil değişiminde LV_STATUS_ROLE kodundan yeniden çevrilir.
        bind_status_column(self.tablo_kuyruk, 5)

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

        self.btn_toplu_baslat = bind_text(QPushButton(), "batch.tumunu_seslendir")
        self.btn_toplu_baslat.setFixedHeight(36)
        bind_tooltip(self.btn_toplu_baslat, "batch.tablodaki_tum_kayitlari_sirayla_seslendi")
        self.btn_toplu_baslat.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; border: none; border-radius: 6px; padding: 4px 14px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_toplu_baslat.clicked.connect(lambda: self.toplu_islemi_baslat(sadece_secili_indisler=None))

        self.btn_toplu_secmeli = bind_text(QPushButton(), "batch.secmeli_satir_sec_uret")
        self.btn_toplu_secmeli.setFixedHeight(36)
        bind_tooltip(self.btn_toplu_secmeli, "batch.arama_yaparak_tek_tek_isaretleyerek")
        self.btn_toplu_secmeli.setStyleSheet(
            "QPushButton { background-color: #7c3aed; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } ""QPushButton:disabled { background-color: #475569; color: #94a3b8; }"
        )
        self.btn_toplu_secmeli.clicked.connect(self._secmeli_satirlari_sec_ve_uret_diyalogu)

        self.btn_toplu_duraklat = bind_text(QPushButton(), "common.pause")
        self.btn_toplu_duraklat.setFixedHeight(36)
        self.btn_toplu_duraklat.setEnabled(False)
        bind_tooltip(self.btn_toplu_duraklat, "batch.toplu_uretimi_gecici_olarak_duraklatir")
        self.btn_toplu_duraklat.clicked.connect(self._duraklat_veya_devam_et)

        self.btn_toplu_durdur = bind_text(QPushButton(), "common.stop")
        self.btn_toplu_durdur.setFixedHeight(36)
        self.btn_toplu_durdur.setEnabled(False)
        bind_tooltip(self.btn_toplu_durdur, "batch.devam_eden_toplu_seslendirme_islemini")
        self.btn_toplu_durdur.setStyleSheet(
            'QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }'
        )
        self.btn_toplu_durdur.clicked.connect(self._toplu_durdur_veya_devam_et)

        self.chk_toplu_grup_birlestir = bind_text(QCheckBox(), "batch.grup_cumlelerini_birlestir")
        self.chk_toplu_grup_birlestir.setChecked(
            bool(self.config_manager.user_settings.get("toplu_grup_birlestir", False))
        )
        bind_tooltip(self.chk_toplu_grup_birlestir, "batch.isaretli_oldugunda_diyalog_veya_uzun")
        self.chk_toplu_grup_birlestir.toggled.connect(self._toplu_grup_birlestir_degisti)

        self.progress_toplu = QProgressBar()
        self.progress_toplu.setFixedHeight(26)
        self.progress_toplu.setMinimumWidth(160)
        self.progress_toplu.setRange(0, 100)
        self.progress_toplu.setValue(0)
        bind_format(self.progress_toplu, "batch.hazir_p")

        self.cmb_toplu_guc = _guc_secici_kombo_olustur()
        self.cmb_toplu_guc.setFixedHeight(34)

        self.btn_toplu_klasor_ac = bind_text(QPushButton(), "batch.cikti_klasorunu_ac")
        self.btn_toplu_klasor_ac.setFixedHeight(36)
        bind_tooltip(self.btn_toplu_klasor_ac, "batch.uretilen_ses_dosyalarinin_kaydedildigi_k")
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
                    tr("batch.otomatik_harekeleme_tamamlandi"),
                    tr("batch.toplam_harekesiz_eksik_harekeli_satir", degisen_sayisi=degisen_sayisi),
                )
            else:
                QMessageBox.information(self, tr("common.info"), tr("batch.listedeki_tum_satirlar_zaten_tam"))
        return degisen_sayisi

    def tema_guncelle(self, tema_kodu: str) -> None:
        self.koyu_tema = (tema_kodu != "aydinlik")
        onceki_durum = self._tablo_yukleniyor
        self._tablo_yukleniyor = True
        try:
            for r in range(self.tablo_kuyruk.rowCount()):
                kod = item_status_code(self.tablo_kuyruk.item(r, 5))
                if r == self.aktif_okunan_satir:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "aktif", self.koyu_tema)
                elif status_is_ok(kod):
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "tamam", self.koyu_tema)
                elif status_is_failed(kod):
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "hata", self.koyu_tema)
                elif r in self.secili_satir_indisleri:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "secili", self.koyu_tema)
                else:
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "normal", self.koyu_tema)
        finally:
            self._tablo_yukleniyor = onceki_durum

    def _toplu_ifade_menusu_ac(self) -> None:
        from ui.expressive_widgets import tabloya_ifade_menusu_goster
        tabloya_ifade_menusu_goster(
            dugme=self.btn_toplu_ifade_ekle,
            tablo=self.tablo_kuyruk,
            metin_sutunu=1,
            aktif_motor_getir=lambda: str(self.cmb_toplu_motor.currentData() or "SPARK_ARABIC"),
            koyu_tema=getattr(self, "koyu_tema", True),
            dil_kodu=str(self.config_manager.user_settings.get("sentez_dili", "ar")),
            parent_win=self,
        )

    def _toplu_telaffuz_penceresi_ac(self) -> None:
        from ui.expressive_widgets import TelaffuzSozluguDialog
        dlg = TelaffuzSozluguDialog(
            baslangic_dili=str(self.config_manager.user_settings.get("sentez_dili", "tr")),
            koyu_tema=getattr(self, "koyu_tema", True),
            parent=self,
        )
        dlg.exec()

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
            kod = item_status_code(self.tablo_kuyruk.item(r, 5))
            goster = True
            if secim in ("SECILENLER", "SECILI"):
                goster = (r in self.secili_satir_indisleri)
            elif secim in ("BEKLEYENLER", "BEKLEYEN"):
                goster = status_is_pending(kod)
            elif secim in ("TAMAMLANANLAR", "TAMAMLANAN"):
                goster = status_is_ok(kod)
            elif secim in ("HATALILAR", "HATALI"):
                goster = status_is_failed(kod)

            self.tablo_kuyruk.setRowHidden(r, not goster)
            if goster:
                gorunen += 1

        bind_text(self.lbl_kuyruk_sayac, "batch.adim_3_kuyruk", gorunen=gorunen, toplam=toplam)
        bind_tooltip(self.lbl_kuyruk_sayac, "batch.toplam_kayittan_tanesi_tabloda_goruntule", toplam=toplam, gorunen=gorunen)

    def _hatali_satirlari_yeniden_uret(self) -> None:
        hatali_indisler = []
        for r in range(self.tablo_kuyruk.rowCount()):
            if status_is_failed(item_status_code(self.tablo_kuyruk.item(r, 5))):
                hatali_indisler.append(r)
        if not hatali_indisler:
            QMessageBox.information(self, tr("batch.hatali_satir_yok"), tr("batch.kuyrukta_yeniden_uretilecek_hatali_satir"))
            return
        self.secili_satir_indisleri = set(hatali_indisler)
        self.toplu_islemi_baslat(sadece_secili_indisler=hatali_indisler)

    def _secmeli_satirlari_sec_ve_uret_diyalogu(self) -> None:
        if not self.yuklu_kayitlar:
            QMessageBox.warning(self, tr("batch.liste_bos"), tr("batch.lutfen_once_bir_veri_dosyasi"))
            return

        self._tablodaki_guncel_verileri_senkronize_et()
        dlg = CokluKayitSecimDialog(
            self.yuklu_kayitlar,
            baslik=tr("batch.secmeli_kelime_cumle_seslendirme"),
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
                    kod = item_status_code(durum_it)
                    if r in self.secili_satir_indisleri:
                        if durum_it and kod in (STATUS_READY, STATUS_STOPPED):
                            self._secili_sirada_isaretle(durum_it, True)
                        _tablo_satirini_vurgula(self.tablo_kuyruk, r, "secili", self.koyu_tema)
                    else:
                        if durum_it and durum_it.data(_SECILI_SIRADA_ROLE):
                            self._secili_sirada_isaretle(durum_it, False)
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


    def sentez_dilini_uygula(self, dil_kodu: str, ornek_guncelle: bool = False) -> None:
        ar_mi = sentez_dili_arapca_mi(dil_kodu)
        rtl_mi = sentez_dili_rtl_mi(dil_kodu)
        if hasattr(self, "cmb_toplu_sentez_dili"):
            idx_d = self.cmb_toplu_sentez_dili.findData(dil_kodu)
            if idx_d >= 0 and self.cmb_toplu_sentez_dili.currentData() != dil_kodu:
                self.cmb_toplu_sentez_dili.blockSignals(True)
                self.cmb_toplu_sentez_dili.setCurrentIndex(idx_d)
                self.cmb_toplu_sentez_dili.blockSignals(False)
        if hasattr(self, "cmb_toplu_motor"):
            aktif_m = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
            _motor_secici_doldur(self.cmb_toplu_motor, aktif_m, dil_kodu=dil_kodu)
        if hasattr(self, "btn_oto_harekele"):
            self.btn_oto_harekele.setVisible(ar_mi)
        if hasattr(self, "btn_vakif_yenile"):
            self.btn_vakif_yenile.setVisible(ar_mi)
        self.tablo_kuyruk.setColumnHidden(2, (not self.uzman_mod) or (not ar_mi))
        hdr = self.tablo_kuyruk.horizontalHeaderItem(1)
        if hdr is not None:
            hdr.setText(tr("batch.col_arabic_text") if ar_mi else tr("phase3.col_text_editable"))
        hiza = (Qt.AlignRight if rtl_mi else Qt.AlignLeft) | Qt.AlignVCenter
        satir_font = profesyonel_arapca_font_olustur(16) if rtl_mi else QFont("Segoe UI", 10)
        for r in range(self.tablo_kuyruk.rowCount()):
            it = self.tablo_kuyruk.item(r, 1)
            if it is not None:
                it.setFont(satir_font)
                it.setTextAlignment(hiza)
        if ornek_guncelle and str(getattr(self, "aktif_kaynak_dosya", "")).startswith(("demo_", "oturum_")):
            self._gomulu_demo_setini_yukle()

    def uzman_mod_guncelle(self, uzman_mi: bool) -> None:
        self.uzman_mod = uzman_mi
        self.uzman_ayar_kutusu.setVisible(uzman_mi)
        _ar = sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar"))
        self.tablo_kuyruk.setColumnHidden(2, (not uzman_mi) or (not _ar))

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
            etiket = tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else f"{ses.get('ad', ses['id'])}"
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
        _kompakt_combobox_ayarla(cmb, 145)
        add_combo_item(cmb, "batch.otomatik_ust_ayar", "otomatik")
        add_combo_item(cmb, "batch.ikisi_cift_uretim", "IKISI")
        add_combo_item(cmb, "batch.direkt_hizli_tts", "_varsayilan_sentetik_ref")

        kisa_etiketler = {
            "ref_erkek_1": tr("batch.erkek_1_e1"),
            "ref_erkek_2": tr("batch.erkek_2_e2"),
            "ref_kadin_1": tr("batch.kadin_1_k1"),
            "ref_kadin_2": tr("batch.kadin_2_k2"),
            "ref_erkek_cocuk_1": tr("batch.e_cocuk_1_ec1"),
            "ref_erkek_cocuk_2": tr("batch.e_cocuk_2_ec2"),
            "ref_kiz_cocuk_1": tr("batch.k_cocuk_1_kc1"),
            "ref_kiz_cocuk_2": tr("batch.k_cocuk_2_kc2"),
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
        if str(getattr(self, "aktif_kaynak_dosya", "")).startswith("demo_"):
            self._gomulu_demo_setini_yukle()

    def _cikti_klasoru_sec(self) -> None:
        klasor = QFileDialog.getExistingDirectory(self, tr("batch.toplu_cikti_klasoru_sec"), self.edt_toplu_cikti.text())
        if klasor:
            self.edt_toplu_cikti.setText(klasor)

    def _ornek_sablon_indir(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        uzanti = self.cmb_sablon_format.currentData() or ".xlsx"
        _dil_s = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        varsayilan_ad = f"lumavox_sablon_{_dil_s}_{mod_kodu}{uzanti}"

        filtre_haritasi = {
            ".xlsx": tr_raw("batch.excel_dosyasi_xlsx_json_dosyasi.filter"),
            ".json": tr_raw("batch.json_dosyasi_json_excel_dosyasi.filter"),
            ".csv": tr_raw("batch.csv_tablosu_csv_excel_dosyasi.filter"),
            ".txt": tr_raw("batch.metin_dosyasi_txt_excel_dosyasi.filter"),
        }

        hedef_yol, _ = QFileDialog.getSaveFileName(
            self,
            tr("batch.ornek_sablonu_kaydet"),
            str(Path.home() / "Desktop" / varsayilan_ad),
            filtre_haritasi.get(uzanti, tr_raw("batch.all_files.filter")),
        )
        if not hedef_yol:
            return
        try:
            kaydedilen = OrnekSablonOlusturucu.sablon_kaydet(mod_kodu, hedef_yol, dil_kodu=str(self.config_manager.user_settings.get("sentez_dili", "ar")))
            QMessageBox.information(
                self,
                tr("batch.ornek_sablon_indirildi"),
                tr("batch.ornek_sablon_basariyla_kaydedildi", kaydedilen=kaydedilen),
            )
        except Exception as e:
            QMessageBox.critical(self, tr("batch.sablon_hatasi"), tr("batch.sablon_olusturulurken_hata_olustu", e=e))

    def _dosyadan_ice_aktar_diyalogu(self) -> None:
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            tr("batch.veri_dosyasi_sec_csv_excel"),
            str(Path.home() / "Desktop"),
            tr_raw("batch.veri_dosyalari_json_csv_xlsx.filter"),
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
        _kyn = str(oturum.get("aktif_kaynak_dosya") or "")
        _cur_dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        _eski_demo_uyumsuz = _kyn.startswith("demo_") and not (
            _kyn.startswith(f"demo_{_cur_dil}_") or (_cur_dil == "ar" and _kyn in ("demo_tek_kelime", "demo_cumle", "demo_atasozu", "demo_diyalog", "demo_uzun_metin"))
        )
        if isinstance(kayitlar, list) and len(kayitlar) > 0 and not _eski_demo_uyumsuz:
            self.aktif_kaynak_dosya = _kyn or "oturum_listesi"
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
                        self.tablo_kuyruk.setItem(r_idx, 5, set_status_item(QTableWidgetItem(), STATUS_EXISTING))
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
            QMessageBox.information(self, tr("batch.liste_bos"), tr("batch.denetlenecek_kayit_bulunamadi"))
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
                    self.tablo_kuyruk.setItem(
                        r_idx, 5, set_status_item(QTableWidgetItem(), STATUS_CORRUPT, str(bozuk_neden)[:24])
                    )
                    self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r_idx, "hata", self.koyu_tema)
        finally:
            self._tablo_yukleniyor = False

        self._kuyruk_filtresini_uygula()
        if bozuk_indisler:
            cevap = QMessageBox.question(
                self,
                tr("batch.akustik_kalite_denetimi_tamamlandi"),
                tr("batch.taranan_satirdan_tanesinde_cizirti_bozuk", incelenen=incelenen, bozuk_indisler_count=len(bozuk_indisler)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if cevap == QMessageBox.Yes:
                self.toplu_islemi_baslat(sadece_secili_indisler=bozuk_indisler)
        else:
            QMessageBox.information(
                self,
                tr("batch.akustik_denetim_temiz"),
                tr("batch.taranan_mevcut_ses_dosyasinin_tamami", incelenen=incelenen),
            )

    def _guncel_kuyrugu_disa_aktar_diyalogu(self) -> None:
        if not self.yuklu_kayitlar:
            QMessageBox.warning(self, tr("batch.liste_bos"), tr("batch.disa_aktarilacak_kayit_bulunamadi"))
            return
        self._tablodaki_guncel_verileri_senkronize_et()
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        hedef, _ = QFileDialog.getSaveFileName(
            self,
            tr("batch.guncel_kuyruk_listesini_kaydet"),
            str(Path.home() / "Desktop" / f"muallimun_kuyruk_{mod_kodu}.xlsx"),
            tr_raw("batch.excel_dosyasi_xlsx_json_dosyasi_2.filter"),
        )
        if not hedef:
            return
        try:
            kaydedilen = VeriIceAktarici.kuyrugu_disa_aktar(self.yuklu_kayitlar, hedef)
            QMessageBox.information(self, tr("batch.kuyruk_kaydedildi"), tr("batch.guncel_liste_basariyla_kaydedildi", kaydedilen=kaydedilen))
        except Exception as e:
            QMessageBox.critical(self, tr("batch.kaydetme_hatasi"), tr("batch.liste_kaydedilirken_hata_olustu", e=e))

    def _gomulu_demo_setini_yukle(self) -> None:
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        _dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        ham_ornekler = get_batch_examples_for_lang(_dil, mod_kodu, OrnekSablonOlusturucu.ORNEK_VERILER)
        self.yuklu_kayitlar = VeriIceAktarici._duz_sozluk_listesini_normallestir(ham_ornekler, mod_kodu)
        self.aktif_kaynak_dosya = f"demo_{_dil}_{mod_kodu}"
        self.secili_satir_indisleri.clear()
        if hasattr(self, "_durdur_butonu_modu_ayarla"):
            self._durdur_butonu_modu_ayarla("pasif")
        self._tabloyu_kayitlardan_doldur()
        self._mevcut_dosya_durumlarini_tabloya_yansit()
        self.oturum_durumunu_kaydet()

    def dosya_yukle(self, dosya_yolu: str) -> None:
        try:
            varsayilan_mod = self.cmb_toplu_mod.currentData() or "cumle"
            kayitlar, algilanan_mod = VeriIceAktarici.dosyadan_yukle(dosya_yolu, varsayilan_mod=varsayilan_mod)
            if not kayitlar:
                QMessageBox.warning(self, tr("batch.bos_dosya"), tr("batch.secilen_dosyada_seslendirilecek_arapca_k"))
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
            QMessageBox.critical(self, tr("batch.ice_aktarma_hatasi"), tr("batch.dosya_okunurken_hata_olustu", e=e))

    def _dinleme_hucresi_olustur(self, erkek_veya_tek_yol: str = "", kadin_yol: str = "") -> QWidget:
        kutu = QWidget()
        h = QHBoxLayout(kutu)
        h.setContentsMargins(4, 2, 4, 2)
        h.setSpacing(4)

        erkek_var = bool(erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol))
        kadin_var = bool(kadin_yol and os.path.exists(kadin_yol))

        if not erkek_var and not kadin_var:
            lbl = bind_text(QLabel(), "batch.henuz_uretilmedi")
            lbl.setStyleSheet("color: #64748b; font-size: 8.5pt;")
            lbl.setAlignment(Qt.AlignCenter)
            h.addWidget(lbl)
            return kutu

        if erkek_var:
            etiket = tr("batch.erkek_2") if kadin_var else tr("batch.dinle")
            btn_e = QPushButton(etiket)
            btn_e.setFixedHeight(26)
            bind_tooltip(btn_e, "batch.dosya", erkek_veya_tek_yol=erkek_veya_tek_yol)
            btn_e.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 8px;")
            btn_e.clicked.connect(lambda checked=False, p=erkek_veya_tek_yol: self.ana_pencere.ses_dosyasini_cal(p))
            h.addWidget(btn_e)

        if kadin_var:
            btn_k = bind_text(QPushButton(), "batch.kadin_2")
            btn_k.setFixedHeight(26)
            bind_tooltip(btn_k, "batch.dosya_2", kadin_yol=kadin_yol)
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
            _dil_t = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
            _rtl_t = sentez_dili_rtl_mi(_dil_t)
            arapca_font = profesyonel_arapca_font_olustur(16) if _rtl_t else QFont("Segoe UI", 10)
            _hiza_t = (Qt.AlignRight if _rtl_t else Qt.AlignLeft) | Qt.AlignVCenter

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
                    bind_tooltip(id_item, "batch.ozel_cikti_dosya_adi", ozel_dosya=ozel_dosya)
                self.tablo_kuyruk.setItem(r_idx, 0, id_item)

                ar_item = QTableWidgetItem(_rtl_gorunum_metni(arapca))
                ar_item.setFont(arapca_font)
                ar_item.setTextAlignment(_hiza_t)
                self.tablo_kuyruk.setItem(r_idx, 1, ar_item)

                ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
                ak_item.setFont(arapca_font)
                ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ak_item.setForeground(QColor("#10b981"))
                self.tablo_kuyruk.setItem(r_idx, 2, ak_item)

                self.tablo_kuyruk.setItem(r_idx, 3, QTableWidgetItem(turkce))
                self.tablo_kuyruk.setCellWidget(r_idx, 4, self._satir_ses_secici_olustur(referans_ses))
                self.tablo_kuyruk.setItem(r_idx, 5, set_status_item(QTableWidgetItem(), STATUS_READY))

                self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))

                btn_tek_uret = bind_text(QPushButton(), "batch.uret")
                btn_tek_uret.setFixedHeight(26)
                bind_tooltip(btn_tek_uret, "batch.yalnizca_bu_satiri_tek_basina")
                btn_tek_uret.clicked.connect(lambda checked=False, row=r_idx: self.toplu_islemi_baslat(sadece_secili_indisler=[row]))
                self.tablo_kuyruk.setCellWidget(r_idx, 7, btn_tek_uret)

            _ar = sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar"))
            self.tablo_kuyruk.setColumnHidden(2, (not self.uzman_mod) or (not _ar))
            self._kuyruk_filtresini_uygula()
        finally:
            self._tablo_yukleniyor = False

    def _tabloya_bos_satir_ekle(self) -> None:
        self._tablodaki_guncel_verileri_senkronize_et()
        yeni_sira = len(self.yuklu_kayitlar) + 1
        mod_kodu = self.cmb_toplu_mod.currentData() or "cumle"
        preset = self.config_manager.get_preset(mod_kodu)
        hikmetli = bool(preset.get("hikmetli_durak_ekle", False))
        _dil_b = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        arapca = dil_ornek_metin_getir(_dil_b, mod_kodu)
        kelime_turu = "isim" if mod_kodu == "tek_kelime" else "genel"
        akustik = arapca_akustik_metin_hazirla(arapca, kelime_turu=kelime_turu, hikmetli_durak_ekle=hikmetli)

        yeni_kayit = {
            "id": f"{mod_kodu}_{yeni_sira:04d}",
            "sira": yeni_sira,
            "arapca": arapca,
            "akustik_metin": akustik,
            "kaynak_metin_ozeti": hashlib.sha1(arapca.encode("utf-8")).hexdigest()[:10],
            "turkce": "İlim faydalıdır." if _dil_b == "ar" else "",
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

            _rtl_b = sentez_dili_rtl_mi(_dil_b)
            ar_item = QTableWidgetItem(_rtl_gorunum_metni(arapca))
            ar_item.setFont(arapca_font if _rtl_b else QFont("Segoe UI", 10))
            ar_item.setTextAlignment((Qt.AlignRight if _rtl_b else Qt.AlignLeft) | Qt.AlignVCenter)
            self.tablo_kuyruk.setItem(r_idx, 1, ar_item)

            ak_item = QTableWidgetItem(_rtl_gorunum_metni(akustik))
            ak_item.setFont(arapca_font)
            ak_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ak_item.setForeground(QColor("#10b981"))
            self.tablo_kuyruk.setItem(r_idx, 2, ak_item)

            self.tablo_kuyruk.setItem(r_idx, 3, QTableWidgetItem(yeni_kayit["turkce"]))
            self.tablo_kuyruk.setCellWidget(r_idx, 4, self._satir_ses_secici_olustur("otomatik"))
            self.tablo_kuyruk.setItem(r_idx, 5, set_status_item(QTableWidgetItem(), STATUS_READY))
            self.tablo_kuyruk.setCellWidget(r_idx, 6, self._dinleme_hucresi_olustur("", ""))

            btn_tek_uret = bind_text(QPushButton(), "batch.uret")
            btn_tek_uret.setFixedHeight(26)
            bind_tooltip(btn_tek_uret, "batch.yalnizca_bu_satiri_tek_basina")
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
            self._toplu_islemi_durdur(sifirla_mi=True)
        self.yuklu_kayitlar.clear()
        self.secili_satir_indisleri.clear()
        self.aktif_okunan_satir = -1
        self.aktif_kaynak_dosya = "bos_liste"
        self.tablo_kuyruk.setRowCount(0)
        bind_text(self.lbl_kuyruk_sayac, "batch.adim_3_seslendirme_kuyrugu_kaynak")
        self.progress_toplu.setValue(0)
        bind_format(self.progress_toplu, "batch.hazir_p")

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
            QMessageBox.warning(self, tr("batch.islem_suruyor"), tr("batch.seslendirme_devam_ederken_satir_silineme"))
            return
        secili_row = self.tablo_kuyruk.currentRow()
        if secili_row < 0 or secili_row >= len(self.yuklu_kayitlar):
            QMessageBox.information(self, tr("batch.satir_secilmedi"), tr("batch.lutfen_silmek_istediginiz_satira_tabloda"))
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
                kod = item_status_code(it)
                if it and kod in (STATUS_GENERATING, STATUS_PREPARING):
                    set_status_item(it, STATUS_STOPPED)
                    it.setForeground(QColor("#f59e0b"))
                    kod = STATUS_STOPPED
                if status_is_ok(kod):
                    _tablo_satirini_vurgula(self.tablo_kuyruk, r, "tamam", self.koyu_tema)
                elif status_is_failed(kod):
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
            QMessageBox.warning(self, tr("batch.liste_bos"), tr("batch.lutfen_once_bir_veri_dosyasi"))
            return

        if self.batch_worker is not None and self.batch_worker.isRunning():
            self.batch_worker.durdur()
            if not self.batch_worker.wait(2500):
                QMessageBox.information(
                    self,
                    tr("common.gpu_releasing_title"),
                    tr("batch.onceki_islem_durduruluyor_ekran_karti"),
                )
                return

        self._tablodaki_guncel_verileri_senkronize_et()
        secilen_motor_tipi = self.cmb_toplu_motor.currentData() or "SPARK_ARABIC"

        hedef_indisler = (
            sadece_secili_indisler
            if sadece_secili_indisler is not None
            else list(range(len(self.yuklu_kayitlar)))
        )
        if hasattr(self.ana_pencere, "motor_hazirlik_kontrol_et"):
            secilen_motor_tipi = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor_tipi)
            if not secilen_motor_tipi:
                return
        if sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar")) and secilen_motor_tipi == "SPARK_ARABIC" and oturumda_hareke_uyarisi_aktif_mi():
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

        self._son_hedef_indisler = list(hedef_indisler)
        self.btn_toplu_baslat.setEnabled(False)
        self.btn_toplu_secmeli.setEnabled(False)
        self.btn_toplu_duraklat.setEnabled(True)
        self._durdur_butonu_modu_ayarla("durdur")

        # İlk tıklamada satırda ve ilerleme çubuğunda anında bildirim göster (Arayüz asla donmaz!)
        ilk_hedef_idx = hedef_indisler[0] if hedef_indisler else 0
        if 0 <= ilk_hedef_idx < self.tablo_kuyruk.rowCount():
            self.aktif_okunan_satir = ilk_hedef_idx
            self.tablo_kuyruk.setItem(ilk_hedef_idx, 5, set_status_item(QTableWidgetItem(), STATUS_PREPARING))
            _tablo_satirini_vurgula(self.tablo_kuyruk, ilk_hedef_idx, "aktif", self.koyu_tema)

        motor_hazir_mi = (
            self.ana_pencere.studyo_motor is not None
            and (secilen_motor_tipi != "SPARK_ARABIC" or self.ana_pencere.studyo_motor.spark_model is not None)
        )
        self.progress_toplu.setValue(4)
        if not motor_hazir_mi:
            bind_format(self.progress_toplu, "batch.p_ses_motoru_bellege_yukleniyor")
        else:
            bind_format(self.progress_toplu, "batch.p_ses_uretimi_baslatiliyor")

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
        if not getattr(self, '_durdur_devam_modu', False):
            self._durdur_butonu_modu_ayarla('pasif')

    def _toplu_ilerleme_guncelle(self, tamamlanan: int, toplam: int, yuzde_metni: str, kaynak_worker: Optional[QThread] = None) -> None:
        if kaynak_worker is not None and kaynak_worker is not self.batch_worker:
            return
        m_yuzde = re.search(r"^%(\d+)\s*—\s*(.*)$", str(yuzde_metni or ""))
        if m_yuzde:
            yuzde = int(m_yuzde.group(1))
            aciklama = _ilerleme_aciklamasini_yerellestir(m_yuzde.group(2).strip())
            self.progress_toplu.setValue(yuzde)
            self.progress_toplu.setToolTip(f"[{tamamlanan}/{toplam}] {aciklama}")
            kisa_aciklama = (aciklama[:24] + "…") if len(aciklama) > 25 else aciklama
            bind_format(self.progress_toplu, "batch.p", tamamlanan=tamamlanan, toplam=toplam, aciklama=kisa_aciklama)
        else:
            yuzde = int(round((tamamlanan / max(1, toplam)) * 100))
            self.progress_toplu.setValue(yuzde)
            bind_format(self.progress_toplu, "batch.tamamlanan_p", tamamlanan=tamamlanan, toplam=toplam)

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
                eski_kod = item_status_code(self.tablo_kuyruk.item(self.aktif_okunan_satir, 5))
                eski_tip = "tamam" if status_is_ok(eski_kod) else ("hata" if status_is_failed(eski_kod) else "normal")
                _tablo_satirini_vurgula(self.tablo_kuyruk, self.aktif_okunan_satir, eski_tip, self.koyu_tema)

            if self.tablo_kuyruk.item(satir_idx, 2) and akustik_metin:
                self.tablo_kuyruk.item(satir_idx, 2).setText(_rtl_gorunum_metni(akustik_metin))

            # core/batch_worker (Türkçe görünen metin) veya kod yükü → dil-bağımsız durum kodu
            kod, detay = status_code_from_legacy(durum)
            detay = _motor_mesajini_yerellestir(detay) if detay else ''
            durum_item = set_status_item(QTableWidgetItem(), kod, detay)
            durum_item.setToolTip(durum_item.text())
            self.tablo_kuyruk.setItem(satir_idx, 5, durum_item)

            if kod == STATUS_GENERATING:
                self.aktif_okunan_satir = satir_idx
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "aktif", self.koyu_tema)
            elif status_is_ok(kod):
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "tamam", self.koyu_tema)
            elif status_is_failed(kod):
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "hata", self.koyu_tema)
            else:
                _tablo_satirini_vurgula(self.tablo_kuyruk, satir_idx, "normal", self.koyu_tema)

            if (erkek_veya_tek_yol and os.path.exists(erkek_veya_tek_yol)) or (kadin_yol and os.path.exists(kadin_yol)):
                self.tablo_kuyruk.setCellWidget(
                    satir_idx, 6, self._dinleme_hucresi_olustur(erkek_veya_tek_yol, kadin_yol)
                )
                btn_yeniden = self.tablo_kuyruk.cellWidget(satir_idx, 7)
                if isinstance(btn_yeniden, QPushButton):
                    bind_text(btn_yeniden, "batch.yeniden")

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
            bind_text(self.btn_toplu_duraklat, "common.pause")
        else:
            self.batch_worker.mola_atla()
            self.batch_worker.duraklat()
            bind_text(self.btn_toplu_duraklat, "common.resume")

    def _durdur_butonu_modu_ayarla(self, mod: str) -> None:
        if mod == "durdur":
            self._durdur_devam_modu = False
            bind_text(self.btn_toplu_durdur, "common.stop")
            self.btn_toplu_durdur.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            self.btn_toplu_durdur.setEnabled(True)
        elif mod == "devam":
            self._durdur_devam_modu = True
            bind_text(self.btn_toplu_durdur, "common.resume_stopped")
            self.btn_toplu_durdur.setStyleSheet('QPushButton { background-color: #d97706; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b45309; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            self.btn_toplu_durdur.setEnabled(True)
        else:
            self._durdur_devam_modu = False
            bind_text(self.btn_toplu_durdur, "common.stop")
            self.btn_toplu_durdur.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; border-radius: 6px; padding: 4px 12px; font-weight: bold; } QPushButton:hover { background-color: #b91c1c; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
            self.btn_toplu_durdur.setEnabled(False)

    def _kalan_tamamlanmamis_indisler(self) -> List[int]:
        havuz = self._son_hedef_indisler if self._son_hedef_indisler else list(range(self.tablo_kuyruk.rowCount()))
        kalan: List[int] = []
        for r in havuz:
            if 0 <= r < self.tablo_kuyruk.rowCount():
                if not status_is_ok(item_status_code(self.tablo_kuyruk.item(r, 5))):
                    kalan.append(r)
        return kalan

    def _toplu_durdur_veya_devam_et(self) -> None:
        if getattr(self, "_durdur_devam_modu", False):
            kalan = self._kalan_tamamlanmamis_indisler()
            if not kalan:
                self._durdur_butonu_modu_ayarla("pasif")
                return
            self.toplu_islemi_baslat(sadece_secili_indisler=kalan)
        else:
            self._toplu_islemi_durdur(sifirla_mi=False)

    def _toplu_islemi_durdur(self, sifirla_mi: bool = False) -> None:
        if self.batch_worker is not None:
            self.batch_worker.durdur()

        self._asili_uretim_satirlarini_sifirla()
        self.btn_toplu_duraklat.setEnabled(False)
        bind_text(self.btn_toplu_duraklat, "common.pause")
        self.btn_toplu_baslat.setEnabled(True)
        self.btn_toplu_secmeli.setEnabled(True)

        kalan = [] if sifirla_mi else self._kalan_tamamlanmamis_indisler()
        if kalan and self.yuklu_kayitlar:
            self._durdur_butonu_modu_ayarla("devam")
            bind_format(self.progress_toplu, "common.stopped_can_resume")
        else:
            self._durdur_butonu_modu_ayarla("pasif")
            bind_format(self.progress_toplu, "common.stopped_ready")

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
        QMessageBox.information(self, tr("batch.gecmis_sifirlandi"), tr("batch.bu_veri_setine_ait_checkpoint"))

    
    def _toplu_islem_tamamlandi(self, ozet: Dict[str, Any], kaynak_worker: Optional[QThread] = None) -> None:
        if kaynak_worker is not None and kaynak_worker is not self.batch_worker:
            return
        self._asili_uretim_satirlarini_sifirla()
        self.btn_toplu_baslat.setEnabled(True)
        self.btn_toplu_secmeli.setEnabled(True)
        self.btn_toplu_duraklat.setEnabled(False)
        bind_text(self.btn_toplu_duraklat, "common.pause")
        self.oturum_durumunu_kaydet()
        if hasattr(self.ana_pencere, "_aktif_uretim_kilidini_guncelle"):
            self.ana_pencere._aktif_uretim_kilidini_guncelle()

        if ozet.get("durduruldu_mu"):
            if self._kalan_tamamlanmamis_indisler():
                self._durdur_butonu_modu_ayarla("devam")
                bind_format(self.progress_toplu, "common.stopped_can_resume")
            else:
                self._durdur_butonu_modu_ayarla("pasif")
                bind_format(self.progress_toplu, "common.stopped_ready")
            return
        self._durdur_butonu_modu_ayarla("pasif")

        self.progress_toplu.setValue(100)
        birlestirilen_not = tr("batch.birlesen_grup", v1=ozet.get('birlestirilen_grup')) if ozet.get("birlestirilen_grup") else ""
        ozet_args = dict(
            v1=ozet.get('basarili'), v2=ozet.get('atlanan'), v3=ozet.get('hatali'),
            birlestirilen_not=birlestirilen_not, v4=ozet.get('gecen_saniye'),
        )
        ozet_metni = tr("batch.tamamlandi_uretilen_atlanan_hatali_sn", **ozet_args)
        bind_format(self.progress_toplu, "batch.tamamlandi_uretilen_atlanan_hatali_sn", **ozet_args)

        guc_eylemi = self.cmb_toplu_guc.currentData() if hasattr(self, "cmb_toplu_guc") else "YOK"
        if guc_eylemi and guc_eylemi != "YOK" and not ozet.get("tek_satir_mi", False):
            islem_sonu_guc_eylemini_calistir(self.ana_pencere, str(guc_eylemi), ozet_metni)
            return

        if self.config_manager.user_settings.get("otomatik_oynat_toplu_bitis", False):
            if self.ana_pencere.son_erkek_veya_tek_ses and os.path.exists(self.ana_pencere.son_erkek_veya_tek_ses):
                self.ana_pencere.ses_dosyasini_cal(self.ana_pencere.son_erkek_veya_tek_ses)
