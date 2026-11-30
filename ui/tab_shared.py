#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Shared Batch/Dialogue Helpers, Power Manager & Multi-Select Dialog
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
from ui.i18n_bridge import (
    tr,
    tr_raw,
    fix_direction,
    on_language_changed,
    bind_text,
    bind_tooltip,
    bind_placeholder,
    bind_window_title,
    bind_header_labels,
    add_combo_item,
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
    LazyText,
)

# Gömülü demo verileri (Arapça içerik / örnek veri) bilinçli olarak çevrilmez.
GOMULU_DEMO_DIYALOGLAR: List[Dict[str, Any]] = ORNEK_COKLU_DIYALOGLAR_JSON
GOMULU_DEMO_METINLER: List[Dict[str, Any]] = ORNEK_COKLU_METINLER_JSON


def _kompakt_combobox_ayarla(cmb: QComboBox, min_genislik: int = 115) -> None:
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cmb.setMinimumContentsLength(10)
    cmb.setMinimumWidth(min_genislik)


def _rtl_gorunum_metni(metin: str) -> str:
    # RTL metinlerde noktanın sağa, LTR metinlerde (RTL arayüzde) noktanın sola kaymasını önler.
    from core.i18n import contains_rtl_script, i18n
    temiz = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    if not temiz:
        return ""
    if contains_rtl_script(temiz):
        return f"\u200f{temiz}\u200f"
    if i18n.is_rtl():
        return f"\u200e{temiz}\u200e"
    return temiz


def _rtl_temiz_metin(metin: str) -> str:
    """Tablo hücresinden okunan Arapça metindeki görünmez RTL yön karakterlerini temizler."""
    return str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()


def _klasoru_sistemde_ac(klasor_yolu: Path) -> None:
    """Belirtilen çıktı klasörünü oluşturur ve Windows Gezgini'nde açar."""
    try:
        klasor_yolu.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(klasor_yolu.resolve()))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(klasor_yolu.resolve())))
    except Exception as e:
        print(f"Klasör açma hatası: {e}")


def _motor_secici_doldur(cmb: QComboBox, varsayilan_kod: str = "SPARK_ARABIC", dil_kodu: Optional[str] = None) -> None:
    # Yalnızca seçili sentez dilini gerçekten destekleyen ses motorlarını listeler.
    from core.language_phonetics import dil_icin_en_uygun_motor_oner, dil_uyumlu_motorlar
    etkin_dil = str(dil_kodu or "ar").strip().lower()
    uyumlu = dil_uyumlu_motorlar(etkin_dil)
    uyumlu_kodlar = [k for k, _ in uyumlu]
    hedef_kod = varsayilan_kod if varsayilan_kod in uyumlu_kodlar else dil_icin_en_uygun_motor_oner(etkin_dil, varsayilan_kod)

    cmb.blockSignals(True)
    try:
        cmb.clear()
        for m_kod, i18n_key in uyumlu:
            add_combo_item(cmb, i18n_key, m_kod)
        bind_tooltip(cmb, "shared.spark_tts_onerilen_tam_harekeli")
        idx = cmb.findData(hedef_kod)
        cmb.setCurrentIndex(idx if idx >= 0 else 0)
    finally:
        cmb.blockSignals(False)


def _sentez_dili_secici_olustur(ana_pencere: Any, nesne_adi: str, min_genislik: int = 168) -> Tuple[QLabel, QComboBox]:
    # Sekmeler arası çift yönlü senkronize Sentez Dili seçicisi üretir.
    from core.language_phonetics import SUPPORTED_TTS_LANGUAGES
    lbl = bind_text(QLabel(), "phase3.lbl_tts_lang")
    cmb = QComboBox()
    cmb.setObjectName(nesne_adi)
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    cmb.setMinimumWidth(max(168, int(min_genislik)))
    if cmb.view() is not None:
        cmb.view().setMinimumWidth(215)
    fix_direction(cmb, "ltr")
    for ld in SUPPORTED_TTS_LANGUAGES:
        cmb.addItem(ld["label"], ld["code"])
    aktif_dil = "ar"
    if ana_pencere is not None and hasattr(ana_pencere, "config_manager"):
        aktif_dil = str(ana_pencere.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
    idx = cmb.findData(aktif_dil)
    if idx >= 0:
        cmb.setCurrentIndex(idx)
    bind_tooltip(cmb, "phase3.tts_lang_tip")
    if ana_pencere is not None:
        cmb.currentIndexChanged.connect(
            lambda _i=0, c=cmb, w=ana_pencere: w.sentez_dilini_merkezi_degistir(str(c.currentData() or "ar"))
            if hasattr(w, "sentez_dilini_merkezi_degistir")
            else None
        )
    return lbl, cmb


def _toplu_harekesiz_satir_onayi_al(parent: QWidget, harekesiz_adet: int, toplam_adet: int) -> str:
    """
    Spark-TTS seçiliyken listede harekesiz/eksik harekeli satırlar varsa kullanıcıya ne yapmak istediğini sorar.
    Kullanıcı 'Bu oturum boyunca bir daha gösterme' seçeneğini işaretlemişse uyarıyı göstermeden devam eder.
    Dönüş: 'OTOMATIK_HAREKELE' | 'DIREKT_TTS_GEC' | 'MEVCUT_DEVAM' | 'IPTAL'
    """
    if not oturumda_hareke_uyarisi_aktif_mi():
        return "MEVCUT_DEVAM"

    msg = QMessageBox(parent)
    msg.setWindowTitle(tr("shared.diacritics_title"))
    msg.setIcon(QMessageBox.Warning)
    msg.setText(tr("shared.diacritics_body_html", total=toplam_adet, missing=harekesiz_adet))

    chk_oturum_sustur = QCheckBox()
    bind_text(chk_oturum_sustur, "shared.diacritics_dont_show")
    bind_tooltip(chk_oturum_sustur, "shared.diacritics_dont_show_tip")
    msg.setCheckBox(chk_oturum_sustur)

    btn_harekele = msg.addButton(tr("shared.diacritics_btn_auto"), QMessageBox.AcceptRole)
    btn_direkt = msg.addButton(tr("shared.diacritics_btn_direct"), QMessageBox.ActionRole)
    btn_devam = msg.addButton(tr("shared.diacritics_btn_continue"), QMessageBox.DestructiveRole)
    btn_iptal = msg.addButton(tr("common.cancel"), QMessageBox.RejectRole)

    msg.exec()
    tiklanan = msg.clickedButton()
    if tiklanan == btn_iptal:
        return "IPTAL"

    if chk_oturum_sustur.isChecked():
        oturumda_hareke_uyarisini_sustur(True)

    if tiklanan == btn_harekele:
        return "OTOMATIK_HAREKELE"
    if tiklanan == btn_direkt:
        return "DIREKT_TTS_GEC"
    if tiklanan == btn_devam:
        return "MEVCUT_DEVAM"
    return "IPTAL"


def diyalog_icin_otomatik_rol_haritasi_olustur(
    voice_pool: List[Dict[str, Any]],
    satirlar: List[Dict[str, Any]],
    rotasyon_sayaci: int = 0,
) -> Dict[str, str]:
    erkek_yetiskin = [v["id"] for v in voice_pool if v.get("kategori") == "yetiskin_E"]
    erkek_cocuk = [v["id"] for v in voice_pool if v.get("kategori") == "cocuk_E"]
    kadin_yetiskin = [v["id"] for v in voice_pool if v.get("kategori") == "yetiskin_K"]
    kadin_cocuk = [v["id"] for v in voice_pool if v.get("kategori") == "cocuk_K"]

    tum_erkek = erkek_yetiskin + erkek_cocuk
    tum_kadin = kadin_yetiskin + kadin_cocuk
    if not tum_erkek:
        tum_erkek = ["ref_erkek_1"]
    if not tum_kadin:
        tum_kadin = ["ref_kadin_1"]

    konusmaci_ses_haritasi: Dict[str, str] = {}
    kullanilan_sesler: List[str] = []

    for s_idx, s in enumerate(satirlar):
        konusmaci = str(s.get("konusmaci", f"Kisi_{s_idx}")).strip()
        if not konusmaci:
            konusmaci = f"Kisi_{s_idx}"
        if konusmaci in konusmaci_ses_haritasi:
            continue

        cinsiyet_str = str(s.get("cinsiyet", "E")).strip().upper()
        kadin_mi = cinsiyet_str.startswith("K")
        isim_kucuk = tr_kucult(konusmaci)

        _cok_dilli_cocuk = (
            *COCUK_ROLLER,
            "boy", "girl", "child", "kid", "son", "daughter",
            "niño", "nino", "niña", "nina", "hijo", "hija",
            "garçon", "garcon", "fille", "enfant",
            "junge", "mädchen", "madchen", "kind",
            "پسر", "دختر", "کودک", "بچه", "طفل", "طفلة", "ولد", "بنت",
        )
        _cok_dilli_yetiskin = (
            *YETISKIN_ROLLER,
            "father", "mother", "teacher", "dad", "mom", "padre", "madre", "profesor",
            "père", "pere", "mère", "mere", "vater", "mutter", "lehrer", "پدر", "مادر", "معلم",
        )
        kesin_cocuk = (
            str(s.get("yas_grubu", "")).strip().lower() == "cocuk"
            or (any(r in isim_kucuk for r in _cok_dilli_cocuk) and not any(r in isim_kucuk for r in _cok_dilli_yetiskin))
        )

        if kadin_mi:
            if kesin_cocuk and kadin_cocuk:
                havuz = kadin_cocuk + kadin_yetiskin
            else:
                havuz = kadin_yetiskin + kadin_cocuk if kadin_yetiskin else tum_kadin
        else:
            if kesin_cocuk and erkek_cocuk:
                havuz = erkek_cocuk + erkek_yetiskin
            else:
                havuz = erkek_yetiskin + erkek_cocuk if erkek_yetiskin else tum_erkek

        # Diyalog icindeki konusmacilara cinsiyet ve yas grubuna uygun tutarli ses ata
        kaydirma = (max(0, int(rotasyon_sayaci)) + len(konusmaci_ses_haritasi)) % max(1, len(havuz))
        donmus_havuz = havuz[kaydirma:] + havuz[:kaydirma]

        adaylar = [vid for vid in donmus_havuz if vid not in kullanilan_sesler]
        if not adaylar:
            adaylar = donmus_havuz

        secilen_id = adaylar[0]
        kullanilan_sesler.append(secilen_id)
        konusmaci_ses_haritasi[konusmaci] = secilen_id

    return konusmaci_ses_haritasi


def _tablo_satirini_vurgula(
    tablo: QTableWidget,
    aktif_row: int,
    durum_tipi: str = "aktif",
    koyu_tema: bool = True,
    metin_sutunlari: Tuple[int, ...] = (0, 1, 3, 5),
) -> None:
    if aktif_row < 0 or aktif_row >= tablo.rowCount():
        return

    # Dil-bağımsız tip: "aktif" / "tamam" / "hata" / "secili" / "normal".
    # Doğrudan bir durum kodu (STATUS_*) verilirse status_highlight_type() ile eşlenir.
    durum_tipi = str(durum_tipi or "normal").strip().lower()
    if durum_tipi.startswith("status_"):
        durum_tipi = status_highlight_type(durum_tipi.upper())

    renk_haritasi = {
        "aktif": (QColor("#78350f"), QColor("#fef3c7")) if koyu_tema else (QColor("#fef08a"), QColor("#713f12")),
        "tamam": (QColor("#064e3b"), QColor("#ecfdf5")) if koyu_tema else (QColor("#dcfce7"), QColor("#14532d")),
        "hata": (QColor("#7f1d1d"), QColor("#fef2f2")) if koyu_tema else (QColor("#fee2e2"), QColor("#7f1d1d")),
        "secili": (QColor("#1e3a8a"), QColor("#e0f2fe")) if koyu_tema else (QColor("#dbeafe"), QColor("#1e3a8a")),
        "normal": (QColor("#090d16"), QColor("#f8fafc")) if koyu_tema else (QColor("#ffffff"), QColor("#0f172a")),
    }
    bg_color, fg_color = renk_haritasi.get(durum_tipi, renk_haritasi["normal"])

    for col in range(tablo.columnCount()):
        item = tablo.item(aktif_row, col)
        if item is not None:
            item.setBackground(bg_color)
            if col in metin_sutunlari:
                item.setForeground(fg_color)

    if durum_tipi == "aktif":
        ilk_item = tablo.item(aktif_row, 0) or tablo.item(aktif_row, 1)
        if ilk_item:
            tablo.scrollToItem(ilk_item, QAbstractItemView.PositionAtCenter)

# ==============================================================================
# İŞLEM SONU GÜÇ YÖNETİMİ (60 SANİYE GERİ SAYIMLI GÜVENLİ KAPAT / UYKU / YENİDEN BAŞLAT)
# ==============================================================================
ISLEM_SONU_GUC_SECENEKLERI: List[Tuple[str, str]] = [
    (lazy_tr("shared.islem_bitince_hicbir_sey_yapma"), "YOK"),
    (lazy_tr("shared.islem_bitince_bilgisayari_uykuya_al"), "UYKU"),
    (lazy_tr("shared.islem_bitince_ekrani_kilitle"), "KILITLE"),
    (lazy_tr("shared.islem_bitince_uygulamayi_kapat"), "UYGULAMAYI_KAPAT"),
    (lazy_tr("shared.islem_bitince_bilgisayari_yeniden_baslat"), "YENIDEN_BASLAT"),
    (lazy_tr("shared.islem_bitince_bilgisayari_kapat"), "KAPAT"),
]


def _guc_secici_kombo_olustur() -> QComboBox:
    cmb = QComboBox()
    cmb.setMinimumWidth(185)
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    for etiket, kod in ISLEM_SONU_GUC_SECENEKLERI:
        if isinstance(etiket, LazyText):
            add_combo_item(cmb, etiket.key, kod)
        else:
            cmb.addItem(str(etiket), kod)
    cmb.setCurrentIndex(0)
    if cmb.view() is not None:
        cmb.view().setMinimumWidth(320)
    bind_tooltip(cmb, "shared.toplu_seslendirme_tamamlandiginda_yapila")
    return cmb


class IslemSonuGucSayacDialog(QDialog):
    def __init__(self, eylem_kodu: str, özet_bilgi: str = "", parent=None):
        super().__init__(parent)
        self.eylem_kodu = eylem_kodu
        self.kalan_saniye = 60
        bind_window_title(self, "shared.toplu_islem_tamamlandi_otomatik_guc")
        self.setMinimumSize(480, 230)
        self.setModal(True)

        eylem_adlari = {
            "UYKU": tr("shared.bilgisayar_uykuya_alinacak"),
            "KILITLE": tr("shared.bilgisayar_ekrani_kilitlenecek"),
            "UYGULAMAYI_KAPAT": tr("shared.muallimun_ses_studyosu_kapatilacak"),
            "YENIDEN_BASLAT": tr("shared.bilgisayar_yeniden_baslatilacak"),
            "KAPAT": tr("shared.bilgisayar_kapatilacak"),
        }
        self.eylem_baslik = eylem_adlari.get(eylem_kodu, tr("shared.action_will_apply"))

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(12)

        lbl_ust = bind_text(QLabel(), "shared.text", eylem_baslik=self.eylem_baslik)
        v.addWidget(lbl_ust)

        if özet_bilgi:
            lbl_ozet = QLabel(özet_bilgi)
            lbl_ozet.setWordWrap(True)
            lbl_ozet.setStyleSheet("color: #10b981; font-size: 9.5pt;")
            v.addWidget(lbl_ozet)

        self.lbl_sayac = QLabel()
        self.lbl_sayac.setWordWrap(True)
        self.lbl_sayac.setStyleSheet("font-size: 10.5pt; font-weight: bold;")
        v.addWidget(self.lbl_sayac)

        self.prog = QProgressBar()
        self.prog.setRange(0, 60)
        self.prog.setValue(60)
        self.prog.setFixedHeight(22)
        v.addWidget(self.prog)

        btn_bar = QHBoxLayout()
        btn_simdi = bind_text(QPushButton(), "shared.beklemeden_simdi_uygula")
        btn_simdi.setStyleSheet("background-color: #d97706; color: white; font-weight: bold; padding: 7px 14px;")
        btn_simdi.clicked.connect(self.accept)

        btn_iptal = bind_text(QPushButton(), "shared.iptal_et_kapatma")
        btn_iptal.setStyleSheet("background-color: #059669; color: white; font-weight: bold; padding: 7px 18px;")
        btn_iptal.clicked.connect(self.reject)

        btn_bar.addWidget(btn_simdi)
        btn_bar.addStretch()
        btn_bar.addWidget(btn_iptal)
        v.addLayout(btn_bar)

        self._etiketi_guncelle()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._saniye_azalt)
        self._timer.start(1000)

    def _etiketi_guncelle(self) -> None:
        bind_text(self.lbl_sayac, "shared.saniye_icinde_islem_otomatik_gerceklesti", kalan_saniye=self.kalan_saniye)
        self.prog.setValue(self.kalan_saniye)

    def _saniye_azalt(self) -> None:
        self.kalan_saniye -= 1
        if self.kalan_saniye <= 0:
            self._timer.stop()
            self.accept()
        else:
            self._etiketi_guncelle()


def islem_sonu_guc_eylemini_calistir(ana_pencere, eylem_kodu: str, ozet_metni: str = "") -> None:
    """Toplu üretim normal tamamlandığında seçilen güç eylemini 60 sn geri sayımla uygular."""
    if not eylem_kodu or eylem_kodu == "YOK":
        return

    dlg = IslemSonuGucSayacDialog(eylem_kodu=eylem_kodu, özet_bilgi=ozet_metni, parent=ana_pencere)
    if dlg.exec() != QDialog.Accepted:
        return

    # İşlem öncesi oturum durumunu kaydet ve GPU VRAM belleğini güvenli şekilde boşalt
    try:
        if hasattr(ana_pencere, "tum_oturum_durumlarini_kaydet"):
            ana_pencere.tum_oturum_durumlarini_kaydet()
        if getattr(ana_pencere, "studyo_motor", None) is not None:
            ana_pencere.studyo_motor.bosalt()
    except Exception:
        pass

    NoWin = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    if eylem_kodu == "UYGULAMAYI_KAPAT":
        if ana_pencere is not None:
            ana_pencere.close()
        return

    if sys.platform == "win32":
        if eylem_kodu == "KILITLE":
            subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"], creationflags=NoWin)
        elif eylem_kodu == "UYKU":
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], creationflags=NoWin)
        elif eylem_kodu == "YENIDEN_BASLAT":
            subprocess.Popen(["shutdown", "/r", "/t", "5", "/c", tr("shared.lumavox_studio_toplu_islemi_tamamlandi")], creationflags=NoWin)
            if ana_pencere is not None:
                ana_pencere.close()
        elif eylem_kodu == "KAPAT":
            subprocess.Popen(["shutdown", "/s", "/t", "5", "/c", tr("shared.lumavox_studio_toplu_islemi_tamamlandi")], creationflags=NoWin)
            if ana_pencere is not None:
                ana_pencere.close()


def _ortak_termal_mola_kontrolu(
    worker_obj: QThread,
    config_manager,
    secilen_motor_tipi: str,
    aktif_satir_sayaci: int,
    tamamlanan: int,
    toplam: int,
    ilerleme_sinyali,
) -> None:
    """5. Sekme işçileri için 75°C->62°C Termal Kalkan ve 40 Satırda 60 Sn Dinlendirme kontrolü."""
    import time
    if getattr(worker_obj, "_durdur", False) or worker_obj.cancel_token.is_cancelled:
        return

    if aktif_satir_sayaci > 0 and (aktif_satir_sayaci % 25 == 0):
        import gc
        import torch
        gc.collect()
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass

    if secilen_motor_tipi == "FAST_DIRECT_TTS":
        return

    termal = config_manager.termal_ayarlari_getir()
    if not termal.get("aktif", True):
        return

    duraklat_c = int(termal.get("duraklat_derece", 75))
    devam_c = int(termal.get("devam_derece", 62))
    mola_aralik = int(termal.get("mola_satir_araligi", 40))
    mola_sure_sn = int(termal.get("mola_suresi_sn", 60))

    anlik_c = gpu_sicakligi_oku()
    if anlik_c is not None and anlik_c >= duraklat_c:
        import torch
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        maks_bekleme = 180
        for gecen in range(maks_bekleme):
            if getattr(worker_obj, "_durdur", False) or worker_obj.cancel_token.is_cancelled:
                break
            if gecen % 2 == 0:
                anlik_c = gpu_sicakligi_oku() or devam_c
            if anlik_c <= devam_c or (gecen >= 120 and anlik_c <= devam_c + 6):
                break
            ilerleme_sinyali.emit(
                tamamlanan,
                toplam,
                tr("shared.gpu_termal_koruma_c_c", anlik_c=anlik_c, devam_c=devam_c, v1=maks_bekleme - gecen),
            )
            time.sleep(1.0)
        return

    if mola_aralik > 0 and aktif_satir_sayaci > 0 and (aktif_satir_sayaci % mola_aralik == 0):
        import torch
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        for kalan in range(mola_sure_sn, 0, -1):
            if getattr(worker_obj, "_durdur", False) or worker_obj.cancel_token.is_cancelled:
                break
            okunan_c = gpu_sicakligi_oku() if (kalan % 3 == 0 or kalan == mola_sure_sn) else None
            c_ek = tr("shared.c", okunan_c=okunan_c) if okunan_c is not None else ""
            ilerleme_sinyali.emit(
                tamamlanan,
                toplam,
                tr("shared.gpu_dinlendirme_molasi_satir_sn", aktif_satir_sayaci=aktif_satir_sayaci, c_ek=c_ek, kalan=kalan),
            )
            time.sleep(1.0)
            
# ==============================================================================
# 4 SÜTUNLU ÇOKLU KAYIT / KELİME / CÜMLE / DİYALOG SEÇİM PENCERESİ
# ==============================================================================
class CokluKayitSecimDialog(QDialog):
    def __init__(
        self,
        kayit_listesi: List[Dict[str, Any]],
        baslik: Optional[str] = None,
        aciklama_metni: Optional[str] = None,
        varsayilan_hepsi_secili: bool = True,
        onceden_secili_indisler: Optional[Set[int]] = None,
        koyu_tema: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.kayit_listesi = kayit_listesi
        self.koyu_tema = koyu_tema
        self.secilen_indisler: List[int] = []
        self._secim_durumlari: Dict[int, bool] = {}

        for idx in range(len(self.kayit_listesi)):
            if onceden_secili_indisler is not None and len(onceden_secili_indisler) > 0:
                self._secim_durumlari[idx] = (idx in onceden_secili_indisler)
            else:
                self._secim_durumlari[idx] = varsayilan_hepsi_secili

        if not baslik:
            baslik = tr("shared.secmeli_seslendirme")
        bind_window_title(self, "shared.text_2", baslik=baslik)
        self.setMinimumSize(780, 520)
        self.resize(860, 580)

        self._tema_uygula()
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        ust_bilgi = aciklama_metni or (
            tr("shared.seslendirilecek_satirlari_secin_tablodak")
        )
        lbl_aciklama = QLabel(ust_bilgi)
        lbl_aciklama.setWordWrap(True)
        layout.addWidget(lbl_aciklama)

        ust_bar = QHBoxLayout()
        self.edt_ara = QLineEdit()
        _ust_p = parent
        while _ust_p is not None and not hasattr(_ust_p, 'config_manager'):
            _ust_p = _ust_p.parent()
        _aktif_tts_dil = (
            str(_ust_p.config_manager.user_settings.get('sentez_dili', 'ar')).strip().lower()
            if (_ust_p is not None and hasattr(_ust_p, 'config_manager'))
            else 'ar'
        )
        _ar_sentez_mi = (_aktif_tts_dil == 'ar')
        bind_placeholder(
            self.edt_ara,
            "shared.sira_no_id_dosya_adi" if _ar_sentez_mi else "phase3.multi_search_placeholder",
        )
        self.edt_ara.textChanged.connect(self._filtrele)
        ust_bar.addWidget(self.edt_ara, stretch=1)

        btn_tumu = bind_text(QPushButton(), "shared.gorunenlerin_tumunu_sec")
        btn_tumu.clicked.connect(lambda: self._gorunenleri_isaretle(True))
        ust_bar.addWidget(btn_tumu)

        btn_kaldir = bind_text(QPushButton(), "shared.secimi_temizle")
        btn_kaldir.setStyleSheet("background-color: #475569; color: white;")
        btn_kaldir.clicked.connect(lambda: self._gorunenleri_isaretle(False))
        ust_bar.addWidget(btn_kaldir)
        layout.addLayout(ust_bar)

        aralik_bar = QHBoxLayout()
        aralik_bar.addWidget(bind_text(QLabel(), "shared.satir_araligi_sec_baslangic"))
        toplam_adet = max(1, len(self.kayit_listesi))

        self.spn_baslangic = QSpinBox()
        self.spn_baslangic.setRange(1, toplam_adet)
        self.spn_baslangic.setValue(1)
        aralik_bar.addWidget(self.spn_baslangic)

        aralik_bar.addWidget(bind_text(QLabel(), "shared.bitis"))
        self.spn_bitis = QSpinBox()
        self.spn_bitis.setRange(1, toplam_adet)
        self.spn_bitis.setValue(min(50, toplam_adet))
        aralik_bar.addWidget(self.spn_bitis)

        btn_aralik_sec = bind_text(QPushButton(), "shared.sadece_bu_araligi_isaretle")
        btn_aralik_sec.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold;")
        bind_tooltip(btn_aralik_sec, "shared.belirtilen_satir_araligini_isaretler_ve")
        btn_aralik_sec.clicked.connect(self._araligi_isaretle)
        aralik_bar.addWidget(btn_aralik_sec)

        btn_tum_satirlar = bind_text(QPushButton(), "shared.tum_satirlari_goster")
        btn_tum_satirlar.setStyleSheet("background-color: #475569; color: white;")
        bind_tooltip(btn_tum_satirlar, "shared.filtrelenmis_gorunumu_kaldirip_listedeki")
        btn_tum_satirlar.clicked.connect(self._tum_satirlari_goster)
        aralik_bar.addWidget(btn_tum_satirlar)

        aralik_bar.addStretch()
        layout.addLayout(aralik_bar)

        self.tablo = QTableWidget(len(self.kayit_listesi), 4)
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.verticalHeader().setDefaultSectionSize(42)
        self.tablo.setSelectionMode(QAbstractItemView.NoSelection)
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        bind_header_labels(
            self.tablo,
            ["shared.durum", "shared.sira_id_dosya_adi", "shared.arapca_metin_diyalog_basligi", "shared.turkce_anlami_detay"]
            if _ar_sentez_mi
            else ["shared.durum", "shared.sira_id_dosya_adi", "phase3.multi_col_text_or_title", "phase3.multi_col_notes_or_details"],
        )
        self.tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)

        arapca_font = profesyonel_arapca_font_olustur(16)

        for idx, k in enumerate(self.kayit_listesi):
            k_id = str(k.get("id", f"kayit_{idx+1:04d}"))
            ozel_dosya = str(k.get("ses_dosyasi", "")).strip()
            etiket_id = f"#{idx + 1}  [{k_id}]" + (f" ({ozel_dosya})" if ozel_dosya else "")

            from core.i18n import contains_rtl_script
            from ui.i18n_bridge import _lv_translate_combo_or_cell_text
            if "satirlar" in k and isinstance(k["satirlar"], list):
                _ham_b = str(k.get("baslik_tr", k_id))
                ana_metin = _lv_translate_combo_or_cell_text(_ham_b) or _ham_b
                detay_metin = tr("shared.satirlik_coklu_kayit", v1=len(k['satirlar']))
                ar_mi = contains_rtl_script(ana_metin)
            else:
                ana_metin = _rtl_temiz_metin(str(k.get("arapca") or k.get("metin") or k.get("text") or ""))
                detay_metin = str(k.get("turkce") or k.get("not") or "").strip()
                ar_mi = contains_rtl_script(ana_metin)

            durum_item = QTableWidgetItem()
            durum_item.setTextAlignment(Qt.AlignCenter)
            durum_item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            self.tablo.setItem(idx, 0, durum_item)

            id_item = QTableWidgetItem(etiket_id)
            id_item.setFont(QFont("Consolas", 9, QFont.Bold))
            self.tablo.setItem(idx, 1, id_item)

            metin_item = QTableWidgetItem(_rtl_gorunum_metni(ana_metin) if ar_mi else ana_metin)
            if ar_mi:
                metin_item.setFont(arapca_font)
                metin_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tablo.setItem(idx, 2, metin_item)

            detay_item = QTableWidgetItem(detay_metin)
            self.tablo.setItem(idx, 3, detay_item)

            self._satir_gorunumunu_guncelle(idx)

        self.tablo.cellClicked.connect(self._hucre_tiklandi)
        layout.addWidget(self.tablo, stretch=1)

        alt_bar = QHBoxLayout()
        self.lbl_secili_sayac = QLabel("")
        self.lbl_secili_sayac.setStyleSheet("color: #10b981; font-weight: bold; font-size: 10pt;")
        alt_bar.addWidget(self.lbl_secili_sayac)
        alt_bar.addStretch()

        btn_sadece_filtrele = bind_text(QPushButton(), "shared.kuyrukta_sadece_secilenleri_goster")
        bind_tooltip(btn_sadece_filtrele, "shared.uretimi_hemen_baslatmadan_sadece_sectigi")
        btn_sadece_filtrele.setStyleSheet("background-color: #0284c7; color: white; padding: 7px 14px; font-weight: bold;")
        btn_sadece_filtrele.clicked.connect(self._sadece_sec_ve_kapat)
        alt_bar.addWidget(btn_sadece_filtrele)

        btn_baslat = bind_text(QPushButton(), "shared.secili_kayitlari_seslendirmeye_basla")
        btn_baslat.setStyleSheet("background-color: #059669; color: white; padding: 7px 16px; font-weight: bold;")
        btn_baslat.clicked.connect(self._onayla_ve_uret)
        alt_bar.addWidget(btn_baslat)

        btn_iptal = bind_text(QPushButton(), "common.cancel")
        btn_iptal.clicked.connect(self.reject)
        alt_bar.addWidget(btn_iptal)
        layout.addLayout(alt_bar)

        self.hemen_uret_istendi: bool = False
        self._sayaci_guncelle()

    def _tema_uygula(self) -> None:
        if not self.koyu_tema:
            self.setStyleSheet("""
                QDialog { background-color: #f8fafc; color: #0f172a; font-family: 'Segoe UI'; font-size: 9.5pt; }
                QTableWidget { background-color: #ffffff; color: #0f172a; gridline-color: #cbd5e1; border: 1px solid #cbd5e1; border-radius: 6px; }
                QHeaderView::section { background-color: #f1f5f9; color: #0369a1; padding: 6px; border: 1px solid #cbd5e1; font-weight: bold; }
                QLineEdit, QSpinBox { background-color: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; border-radius: 5px; padding: 4px 8px; }
                QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 6px 12px; font-weight: bold; }
            """)
        else:
            self.setStyleSheet("""
                QDialog { background-color: #0b0f19; color: #f8fafc; font-family: 'Segoe UI'; font-size: 9.5pt; }
                QTableWidget { background-color: #090d16; color: #f8fafc; gridline-color: #1e293b; border: 1px solid #1e293b; border-radius: 6px; }
                QHeaderView::section { background-color: #111827; color: #38bdf8; padding: 6px; border: 1px solid #1e293b; font-weight: bold; }
                QLineEdit, QSpinBox { background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 5px; padding: 4px 8px; }
                QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 5px; padding: 6px 12px; font-weight: bold; }
            """)

    def _satir_gorunumunu_guncelle(self, row: int) -> None:
        secili = self._secim_durumlari.get(row, False)
        durum_item = self.tablo.item(row, 0)
        if durum_item:
            durum_item.setText(tr("shared.secili") if secili else tr("shared.sec"))

        if secili:
            bg = QColor("#064e3b") if self.koyu_tema else QColor("#d1fae5")
            fg = QColor("#ecfdf5") if self.koyu_tema else QColor("#065f46")
        else:
            bg = QColor("#090d16") if self.koyu_tema else QColor("#ffffff")
            fg = QColor("#cbd5e1") if self.koyu_tema else QColor("#334155")

        for c in range(self.tablo.columnCount()):
            it = self.tablo.item(row, c)
            if it:
                it.setBackground(bg)
                it.setForeground(fg)

    def _hucre_tiklandi(self, row: int, _col: int) -> None:
        self._secim_durumlari[row] = not self._secim_durumlari.get(row, False)
        self._satir_gorunumunu_guncelle(row)
        self._sayaci_guncelle()

    def _filtrele(self, metin: str) -> None:
        aranan = tr_kucult(metin)
        for r in range(self.tablo.rowCount()):
            satir_metni = " ".join(
                (self.tablo.item(r, c).text() if self.tablo.item(r, c) else "") for c in range(1, 4)
            )
            gizle = bool(aranan and aranan not in tr_kucult(satir_metni) and metin.strip() not in satir_metni)
            self.tablo.setRowHidden(r, gizle)

    def _tum_satirlari_goster(self) -> None:
        self.edt_ara.blockSignals(True)
        self.edt_ara.clear()
        self.edt_ara.blockSignals(False)
        for r in range(self.tablo.rowCount()):
            self.tablo.setRowHidden(r, False)

    def _gorunenleri_isaretle(self, secili_mi: bool) -> None:
        if not secili_mi:
            self._tum_satirlari_goster()
        for r in range(self.tablo.rowCount()):
            if not self.tablo.isRowHidden(r):
                self._secim_durumlari[r] = secili_mi
                self._satir_gorunumunu_guncelle(r)
        self._sayaci_guncelle()

    def _araligi_isaretle(self) -> None:
        bas = min(self.spn_baslangic.value(), self.spn_bitis.value()) - 1
        bit = max(self.spn_baslangic.value(), self.spn_bitis.value()) - 1
        for r in range(self.tablo.rowCount()):
            aralikta_mi = (bas <= r <= bit)
            self._secim_durumlari[r] = aralikta_mi
            self._satir_gorunumunu_guncelle(r)
            # Seçilen aralık dışındaki satırları gizle ki kullanıcı doğrudan seçtiği aralığı görsün
            self.tablo.setRowHidden(r, not aralikta_mi)
        if 0 <= bas < self.tablo.rowCount() and self.tablo.item(bas, 0):
            self.tablo.scrollToItem(self.tablo.item(bas, 0), QAbstractItemView.PositionAtTop)
        self._sayaci_guncelle()

    def _sayaci_guncelle(self) -> None:
        secili = sum(1 for v in self._secim_durumlari.values() if v)
        bind_text(self.lbl_secili_sayac, "shared.toplam_kayittan_tanesi_secildi", kayit_listesi_count=len(self.kayit_listesi), secili=secili)

    def _secimleri_topla(self) -> bool:
        self.secilen_indisler = sorted([r for r, secili in self._secim_durumlari.items() if secili])
        if not self.secilen_indisler:
            QMessageBox.warning(self, tr("shared.secim_yok"), tr("shared.lutfen_en_az_bir_kayit"))
            return False
        return True

    def _sadece_sec_ve_kapat(self) -> None:
        if self._secimleri_topla():
            self.hemen_uret_istendi = False
            self.accept()

    def _onayla_ve_uret(self) -> None:
        if self._secimleri_topla():
            self.hemen_uret_istendi = True
            self.accept()
