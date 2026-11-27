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

GOMULU_DEMO_DIYALOGLAR: List[Dict[str, Any]] = ORNEK_COKLU_DIYALOGLAR_JSON
GOMULU_DEMO_METINLER: List[Dict[str, Any]] = ORNEK_COKLU_METINLER_JSON


def _kompakt_combobox_ayarla(cmb: QComboBox, min_genislik: int = 115) -> None:
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cmb.setMinimumContentsLength(10)
    cmb.setMinimumWidth(min_genislik)


def _rtl_gorunum_metni(metin: str) -> str:
    """Arapça tablo hücrelerinde cümle sonundaki nokta (.) ve ünlemin (!) sağa (cümle başına) kaymasını önler."""
    temiz = str(metin or "").replace("\u200f", "").replace("\u200e", "").strip()
    return f"\u200f{temiz}\u200f" if temiz else ""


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


def _motor_secici_doldur(cmb: QComboBox, varsayilan_kod: str = "SPARK_ARABIC") -> None:
    """Tüm sekmelerde Spark-TTS'i birinci ve önerilen motor olarak doldurur."""
    cmb.blockSignals(True)
    try:
        cmb.clear()
        cmb.addItem("🎙️ ⭐ Spark-TTS (Önerilen Klonlama)", "SPARK_ARABIC")
        cmb.addItem("⚡ Hızlı Direkt TTS (Çevrimiçi Hazır Ses)", "FAST_DIRECT_TTS")
        cmb.addItem("🗣️ Coqui XTTS v2 (Alternatif - Düşük Kalite)", "XTTS_STUDIO")
        cmb.setToolTip(
            "• ⭐ Spark-TTS (Önerilen): Tam harekeli Arapçada en yüksek mahreç ve ses klonlama kalitesi (Yerel GPU/CPU).\n"
            "• ⚡ Hızlı Direkt TTS: İnternet üzerinden hazır seslerle ~1 saniyede hızlı üretim (Harekesiz metinleri de okur).\n"
            "• 🗣️ Coqui XTTS v2: Alternatif çok dilli model (Arapça ses kalitesi Spark-TTS kadar yüksek değildir)."
        )
        idx = cmb.findData(
            varsayilan_kod if varsayilan_kod in ("SPARK_ARABIC", "FAST_DIRECT_TTS", "XTTS_STUDIO") else "SPARK_ARABIC"
        )
        cmb.setCurrentIndex(idx if idx >= 0 else 0)
    finally:
        cmb.blockSignals(False)


def _toplu_harekesiz_satir_onayi_al(parent: QWidget, harekesiz_adet: int, toplam_adet: int) -> str:
    """
    Spark-TTS seçiliyken listede harekesiz/eksik harekeli satırlar varsa kullanıcıya ne yapmak istediğini sorar.
    Kullanıcı 'Bu oturum boyunca bir daha gösterme' seçeneğini işaretlemişse uyarıyı göstermeden devam eder.
    Dönüş: 'OTOMATIK_HAREKELE' | 'DIREKT_TTS_GEC' | 'MEVCUT_DEVAM' | 'IPTAL'
    """
    if not oturumda_hareke_uyarisi_aktif_mi():
        return "MEVCUT_DEVAM"

    msg = QMessageBox(parent)
    msg.setWindowTitle("⚠️ Harekesiz / Eksik Harekeli Metin Tespit Edildi")
    msg.setIcon(QMessageBox.Warning)
    msg.setText(
        f"Seçili listedeki <b>{toplam_adet}</b> satırdan <b>{harekesiz_adet}</b> tanesinde eksik hareke bulundu.<br><br>"
        "Seçili olan <b>⭐ Spark-TTS</b> motoru yalnızca <b>tam harekeli metinleri</b> doğru okuyabilir; "
        "harekesiz kelimelerde erken durabilir veya hatalı ses üretebilir. Ne yapmak istersiniz?"
    )

    chk_oturum_sustur = QCheckBox("Bu oturum boyunca bir daha gösterme")
    chk_oturum_sustur.setToolTip(
        "İşaretlendiğinde uygulama kapatılana kadar bu uyarı tekrar gösterilmez.\n"
        "Uygulama yeniden başlatıldığında varsayılan uyarı davranışı geri yüklenir."
    )
    msg.setCheckBox(chk_oturum_sustur)

    btn_harekele = msg.addButton("✨ Eksik Harekeleri Otomatik Tamamla ve Spark-TTS ile Üret (Önerilen)", QMessageBox.AcceptRole)
    btn_direkt = msg.addButton("⚡ Harekesiz Olarak 'Hızlı Direkt TTS' ile Üret", QMessageBox.ActionRole)
    btn_devam = msg.addButton("▶️ Mevcut Haliyle Devam Et", QMessageBox.DestructiveRole)
    btn_iptal = msg.addButton("İptal", QMessageBox.RejectRole)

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

        kesin_cocuk = any(r in isim_kucuk for r in COCUK_ROLLER) and not any(r in isim_kucuk for r in YETISKIN_ROLLER)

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
    ("⚡ İşlem Bitince: Hiçbir Şey Yapma", "YOK"),
    ("🌙 İşlem Bitince: Bilgisayarı Uykuya Al", "UYKU"),
    ("🔒 İşlem Bitince: Ekranı Kilitle", "KILITLE"),
    ("🚪 İşlem Bitince: Uygulamayı Kapat", "UYGULAMAYI_KAPAT"),
    ("🔄 İşlem Bitince: Bilgisayarı Yeniden Başlat", "YENIDEN_BASLAT"),
    ("🛑 İşlem Bitince: Bilgisayarı Kapat", "KAPAT"),
]


def _guc_secici_kombo_olustur() -> QComboBox:
    cmb = QComboBox()
    cmb.setMinimumWidth(245)
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    for etiket, kod in ISLEM_SONU_GUC_SECENEKLERI:
        cmb.addItem(etiket, kod)
    cmb.setCurrentIndex(0)
    if cmb.view() is not None:
        cmb.view().setMinimumWidth(320)
    cmb.setToolTip(
        "Toplu seslendirme tamamlandığında yapılacak güç işlemi:\n"
        "• Bilgisayarı Kapat / Yeniden Başlat / Uykuya Al seçildiğinde işlem bitiminde 60 saniyelik onay sayacı açılır.\n"
        "• Güvenlik için uygulama her açıldığında varsayılan olarak 'Hiçbir Şey Yapma' seçili gelir."
    )
    return cmb


class IslemSonuGucSayacDialog(QDialog):
    def __init__(self, eylem_kodu: str, özet_bilgi: str = "", parent=None):
        super().__init__(parent)
        self.eylem_kodu = eylem_kodu
        self.kalan_saniye = 60
        self.setWindowTitle("⏳ Toplu İşlem Tamamlandı — Otomatik Güç Yönetimi")
        self.setMinimumSize(480, 230)
        self.setModal(True)

        eylem_adlari = {
            "UYKU": "🌙 Bilgisayar Uykuya Alınacak",
            "KILITLE": "🔒 Bilgisayar Ekranı Kilitlenecek",
            "UYGULAMAYI_KAPAT": "🚪 Muallimun Ses Stüdyosu Kapatılacak",
            "YENIDEN_BASLAT": "🔄 Bilgisayar Yeniden Başlatılacak",
            "KAPAT": "🛑 Bilgisayar Kapatılacak",
        }
        self.eylem_baslik = eylem_adlari.get(eylem_kodu, "İşlem Uygulanacak")

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(12)

        lbl_ust = QLabel(f"<b style='font-size:12pt; color:#f59e0b;'>{self.eylem_baslik}</b>")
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
        btn_simdi = QPushButton("⚡ Beklemeden Şimdi Uygula")
        btn_simdi.setStyleSheet("background-color: #d97706; color: white; font-weight: bold; padding: 7px 14px;")
        btn_simdi.clicked.connect(self.accept)

        btn_iptal = QPushButton("🛑 İptal Et (Kapatma)")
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
        self.lbl_sayac.setText(
            f"⏱️ <b>{self.kalan_saniye} saniye</b> içinde işlem otomatik gerçekleştirilecek.\n"
            "İptal etmek için '🛑 İptal Et' butonuna tıklayın."
        )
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
            subprocess.Popen(["shutdown", "/r", "/t", "5", "/c", "Muallimun AI Ses Stüdyosu Pro toplu işlemi tamamlandı."], creationflags=NoWin)
            if ana_pencere is not None:
                ana_pencere.close()
        elif eylem_kodu == "KAPAT":
            subprocess.Popen(["shutdown", "/s", "/t", "5", "/c", "Muallimun AI Ses Stüdyosu Pro toplu işlemi tamamlandı."], creationflags=NoWin)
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
                f"🌡️ GPU Termal Koruma: {anlik_c}°C -> {devam_c}°C ({maks_bekleme - gecen} sn)...",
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
            c_ek = f" [{okunan_c}°C]" if okunan_c is not None else ""
            ilerleme_sinyali.emit(
                tamamlanan,
                toplam,
                f"❄️ GPU Dinlendirme Molası ({aktif_satir_sayaci}. satır){c_ek}: {kalan} sn...",
            )
            time.sleep(1.0)
            
# ==============================================================================
# 4 SÜTUNLU ÇOKLU KAYIT / KELİME / CÜMLE / DİYALOG SEÇİM PENCERESİ
# ==============================================================================
class CokluKayitSecimDialog(QDialog):
    def __init__(
        self,
        kayit_listesi: List[Dict[str, Any]],
        baslik: str = "Seçmeli Seslendirme",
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

        self.setWindowTitle(f"☑️ {baslik}")
        self.setMinimumSize(780, 520)
        self.resize(860, 580)

        self._tema_uygula()
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        ust_bilgi = aciklama_metni or (
            "💡 <b>Seslendirilecek Satırları Seçin:</b> Tablodaki herhangi bir satıra tıklayarak seçebilir, "
            "arama kutusuyla filtreleyebilir veya <b>Belirli Satır Aralığını (Örn: 1 - 50)</b> işaretleyebilirsiniz."
        )
        lbl_aciklama = QLabel(ust_bilgi)
        lbl_aciklama.setWordWrap(True)
        layout.addWidget(lbl_aciklama)

        ust_bar = QHBoxLayout()
        self.edt_ara = QLineEdit()
        self.edt_ara.setPlaceholderText("🔍 Sıra no, ID, dosya adı, Arapça metin veya Türkçe anlama göre filtrele...")
        self.edt_ara.textChanged.connect(self._filtrele)
        ust_bar.addWidget(self.edt_ara, stretch=1)

        btn_tumu = QPushButton("☑️ Görünenlerin Tümünü Seç")
        btn_tumu.clicked.connect(lambda: self._gorunenleri_isaretle(True))
        ust_bar.addWidget(btn_tumu)

        btn_kaldir = QPushButton("☐ Seçimi Temizle")
        btn_kaldir.setStyleSheet("background-color: #475569; color: white;")
        btn_kaldir.clicked.connect(lambda: self._gorunenleri_isaretle(False))
        ust_bar.addWidget(btn_kaldir)
        layout.addLayout(ust_bar)

        aralik_bar = QHBoxLayout()
        aralik_bar.addWidget(QLabel("📏 <b>Satır Aralığı Seç:</b>  Başlangıç:"))
        toplam_adet = max(1, len(self.kayit_listesi))

        self.spn_baslangic = QSpinBox()
        self.spn_baslangic.setRange(1, toplam_adet)
        self.spn_baslangic.setValue(1)
        aralik_bar.addWidget(self.spn_baslangic)

        aralik_bar.addWidget(QLabel("Bitiş:"))
        self.spn_bitis = QSpinBox()
        self.spn_bitis.setRange(1, toplam_adet)
        self.spn_bitis.setValue(min(50, toplam_adet))
        aralik_bar.addWidget(self.spn_bitis)

        btn_aralik_sec = QPushButton("🎯 Sadece Bu Aralığı İşaretle")
        btn_aralik_sec.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold;")
        btn_aralik_sec.setToolTip("Belirtilen satır aralığını işaretler ve tabloda yalnızca bu aralığı gösterir.")
        btn_aralik_sec.clicked.connect(self._araligi_isaretle)
        aralik_bar.addWidget(btn_aralik_sec)

        btn_tum_satirlar = QPushButton("📋 Tüm Satırları Göster")
        btn_tum_satirlar.setStyleSheet("background-color: #475569; color: white;")
        btn_tum_satirlar.setToolTip("Filtrelenmiş görünümü kaldırıp listedeki tüm satırları tekrar gösterir.")
        btn_tum_satirlar.clicked.connect(self._tum_satirlari_goster)
        aralik_bar.addWidget(btn_tum_satirlar)

        aralik_bar.addStretch()
        layout.addLayout(aralik_bar)

        self.tablo = QTableWidget(len(self.kayit_listesi), 4)
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.verticalHeader().setDefaultSectionSize(42)
        self.tablo.setSelectionMode(QAbstractItemView.NoSelection)
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setHorizontalHeaderLabels([
            "Durum",
            "Sıra & ID / Dosya Adı",
            "Arapça Metin / Diyalog Başlığı",
            "Türkçe Anlamı / Detay",
        ])
        self.tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)

        arapca_font = profesyonel_arapca_font_olustur(16)

        for idx, k in enumerate(self.kayit_listesi):
            k_id = str(k.get("id", f"kayit_{idx+1:04d}"))
            ozel_dosya = str(k.get("ses_dosyasi", "")).strip()
            etiket_id = f"#{idx + 1}  [{k_id}]" + (f" ({ozel_dosya})" if ozel_dosya else "")

            if "satirlar" in k and isinstance(k["satirlar"], list):
                ana_metin = str(k.get("baslik_tr", k_id))
                detay_metin = f"{len(k['satirlar'])} satırlık çoklu kayıt"
                ar_mi = False
            else:
                ana_metin = _rtl_temiz_metin(str(k.get("arapca", "")))
                detay_metin = str(k.get("turkce", "")).strip()
                ar_mi = True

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

        btn_sadece_filtrele = QPushButton("🔍 Kuyrukta Sadece Seçilenleri Göster")
        btn_sadece_filtrele.setToolTip("Üretimi hemen başlatmadan sadece seçtiğiniz satırları ana tabloda filtreler.")
        btn_sadece_filtrele.setStyleSheet("background-color: #0284c7; color: white; padding: 7px 14px; font-weight: bold;")
        btn_sadece_filtrele.clicked.connect(self._sadece_sec_ve_kapat)
        alt_bar.addWidget(btn_sadece_filtrele)

        btn_baslat = QPushButton("🚀 Seçili Kayıtları Seslendirmeye Başla")
        btn_baslat.setStyleSheet("background-color: #059669; color: white; padding: 7px 16px; font-weight: bold;")
        btn_baslat.clicked.connect(self._onayla_ve_uret)
        alt_bar.addWidget(btn_baslat)

        btn_iptal = QPushButton("İptal")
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
            durum_item.setText("☑️ SEÇİLİ" if secili else "☐ Seç")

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
        self.lbl_secili_sayac.setText(f"✅ Toplam {len(self.kayit_listesi)} kayıttan {secili} tanesi seçildi")

    def _secimleri_topla(self) -> bool:
        self.secilen_indisler = sorted([r for r, secili in self._secim_durumlari.items() if secili])
        if not self.secilen_indisler:
            QMessageBox.warning(self, "Seçim Yok", "Lütfen en az bir kayıt işaretleyin.")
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
