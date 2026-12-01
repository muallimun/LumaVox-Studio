#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Multi-Role Dialogue, Long-Text & Acoustic QA Background Workers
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


def _motor_mesajini_yerellestir(mesaj: str) -> str:
    try:
        from ui.tab_batch import _motor_mesajini_yerellestir as _fn
        return _fn(mesaj)
    except Exception:
        return str(mesaj or '')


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
from ui.i18n_bridge import (
    tr,
    STATUS_GENERATING,
    STATUS_SUCCESS,
    STATUS_ERROR,
    STATUS_SKIPPED,
    STATUS_STOPPED,
    STATUS_NOT_GENERATED,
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

# Worker sonuç kodları (dil-bağımsız): tamamlandi_sinyali gönderilmeden önce
# ``worker.sonuc_kodu`` alanına yazılır. Tüketiciler mesaj metnini incelemek yerine
# ``worker.sonuc_kodu == SONUC_DURDURULDU`` (veya ``worker.kullanici_durdurdu``) kullanmalıdır.
SONUC_BASARILI = "SUCCESS"
SONUC_KISMI = "PARTIAL"
SONUC_DURDURULDU = "STOPPED"
SONUC_HATA = "ERROR"


def _durum_kodu(kod: str, detay: Any = "") -> str:
    """Satır durum sinyali yükü: ``"STATUS_X"`` veya ``"STATUS_X|ham detay"``."""
    d = str(detay or "").replace("|", "/").strip()
    return f"{kod}|{d}" if d else kod


class DiyalogVeMetinOzelWorker(QThread):
    satir_durum_sinyali = Signal(int, str, str)
    ilerleme_sinyali = Signal(int, int, str)
    log_sinyali = Signal(str)
    tamamlandi_sinyali = Signal(bool, str, str)

    def __init__(
        self,
        ana_pencere,
        satirlar: List[Dict[str, Any]],
        mod_kodu: str,
        secilen_motor_tipi: str,
        cikti_klasoru: Path,
        birlesik_dosya_adi: str,
        bosluk_ms: int,
        hiz: float,
        temperature: float,
        referans_ses_kullan: bool = True,
        birlestir_aktif: bool = True,
        secilen_duygu_tonu: str = "otomatik",
        mevcut_sesleri_atla: bool = False,
        sadece_secili_satirlar: Optional[List[int]] = None,
    ):
        super().__init__()
        self.ana_pencere = ana_pencere
        self.satirlar = satirlar
        self.mod_kodu = mod_kodu
        self.secilen_motor_tipi = secilen_motor_tipi
        self.cikti_klasoru = cikti_klasoru
        self.birlesik_dosya_adi = birlesik_dosya_adi
        self.bosluk_ms = bosluk_ms
        self.hiz = hiz
        self.temperature = temperature
        self.referans_ses_kullan = referans_ses_kullan
        self.birlestir_aktif = bool(birlestir_aktif)
        self.secilen_duygu_tonu = secilen_duygu_tonu or "otomatik"
        self.mevcut_sesleri_atla = bool(mevcut_sesleri_atla)
        self.sadece_secili_satirlar = set(sadece_secili_satirlar) if sadece_secili_satirlar is not None else None
        self.cancel_token = CancelToken()
        self._durdur = False
        self._duraklat_istegi = False
        self.sonuc_kodu = ""
        self.kullanici_durdurdu = False

    def duraklat(self) -> None:
        self._duraklat_istegi = True

    def devam_et(self) -> None:
        self._duraklat_istegi = False

    def durdur(self) -> None:
        self._durdur = True
        self._duraklat_istegi = False
        self.cancel_token.cancel()
        if self.ana_pencere.studyo_motor is not None:
            self.ana_pencere.studyo_motor.durdur()

    def run(self) -> None:
        import time
        try:
            self.ilerleme_sinyali.emit(3, 100, tr("workers.engine_preparing"))
            motor = self.ana_pencere.motoru_getir_veya_yukle(
                log_fn=self.log_sinyali.emit,
                zorunlu_motor_tipi=self.secilen_motor_tipi,
            )
            motor.durdur_istegi = False
            cfg = self.ana_pencere.config_manager
            preset = cfg.get_preset(self.mod_kodu)

            self.cikti_klasoru.mkdir(parents=True, exist_ok=True)
            hedef_indisler = (
                sorted(list(self.sadece_secili_satirlar))
                if self.sadece_secili_satirlar is not None
                else list(range(len(self.satirlar)))
            )
            toplam = max(1, len(hedef_indisler))
            son_uretilen_satir_yolu = ""
            tum_satir_dosyalari: List[str] = []
            hatali_sayisi = 0
            islenen_sayac = 0

            varsayilan_duygu = (
                self.secilen_duygu_tonu
                if self.secilen_duygu_tonu != "otomatik"
                else ("canli_diyalog" if self.mod_kodu == "diyalog" else "oykuleyici_dingin")
            )

            for idx, satir in enumerate(self.satirlar):
                ham_dosya_adi = os.path.basename(str(satir.get("dosya_adi", f"satir_{idx + 1:02d}.mp3")).replace("\\", "/"))
                dosya_adi = guvenli_kimlik_temizle(ham_dosya_adi, varsayilan=f"satir_{idx + 1:02d}.mp3")
                if not dosya_adi.lower().endswith((".mp3", ".wav")):
                    dosya_adi += ".mp3"
                satir_hedef = guvenli_hedef_yol_cozumle(self.cikti_klasoru, dosya_adi)
                tum_satir_dosyalari.append(str(satir_hedef))

                if self.sadece_secili_satirlar is not None and idx not in self.sadece_secili_satirlar:
                    continue

                while self._duraklat_istegi and not self._durdur and not self.cancel_token.is_cancelled:
                    time.sleep(0.15)

                if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.satir_durum_sinyali.emit(idx, STATUS_STOPPED, "")
                    self.sonuc_kodu = SONUC_DURDURULDU
                    self.kullanici_durdurdu = True
                    self.tamamlandi_sinyali.emit(False, tr("common.stopped_by_user"), "")
                    return

                arapca = str(satir.get("arapca", "")).strip()
                if not arapca:
                    islenen_sayac += 1
                    continue
                akustik = str(satir.get("akustik", "")).strip()
                ref_id = str(satir.get("ref_id", "ref_erkek_1")).strip()
                kelime_turu_str = str(preset.get("kelime_turu", "genel"))

                if self.mevcut_sesleri_atla and self.sadece_secili_satirlar is None:
                    if satir_hedef.exists() and satir_hedef.stat().st_size > 2000:
                        islenen_sayac += 1
                        son_uretilen_satir_yolu = str(satir_hedef)
                        self.satir_durum_sinyali.emit(idx, STATUS_SKIPPED, str(satir_hedef))
                        self.ilerleme_sinyali.emit(
                            islenen_sayac, toplam, tr("workers.row_skipped_existing", row=idx + 1)
                        )
                        continue

                _yerlesik_ov = (self.secilen_motor_tipi == "OMNIVOICE_DESIGN" and cfg.is_builtin_voice(ref_id))
                satir_ref_kullan = (
                    self.referans_ses_kullan
                    and (ref_id != "REFERANSSIZ")
                    and (self.secilen_motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA"))
                    and (not _yerlesik_ov)
                )
                _konusmaci_imza = f"{satir.get('konusmaci', '')}|{ref_id}"
                _satir_tohum = (int(hashlib.sha1(_konusmaci_imza.encode("utf-8")).hexdigest()[:7], 16) % 900_000 + 100_000) if (self.secilen_motor_tipi == "OMNIVOICE_DESIGN" and not satir_ref_kullan) else None
                ref_yol = str(cfg.resolve_voice_path(ref_id if ref_id != "REFERANSSIZ" else "ref_erkek_1"))
                ref_metin = cfg.get_voice_prompt_text(ref_id if ref_id != "REFERANSSIZ" else "ref_erkek_1")

                ton_detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, varsayilan_duygu)
                from core.language_phonetics import motor_duyarli_oransal_hiz
                satir_hiz = motor_duyarli_oransal_hiz(ton_detay["hiz"], preset, str(self.ana_pencere.config_manager.user_settings.get("sentez_dili", "ar")), self.secilen_motor_tipi)
                satir_temp = ton_detay["temp"]
                if ton_detay["hikmetli_durak"] and "،" not in akustik:
                    akustik = arapca_akustik_metin_hazirla(
                        arapca, kelime_turu=kelime_turu_str, hikmetli_durak_ekle=True
                    )

                self.satir_durum_sinyali.emit(idx, STATUS_GENERATING, "")
                self.ilerleme_sinyali.emit(
                    islenen_sayac,
                    toplam,
                    tr("workers.row_synthesizing", row=idx + 1, total=len(self.satirlar)),
                )

                def _alt_ilerleme(p_yuzde: int, p_mesaj: str, s_sayac=islenen_sayac, s_idx=idx):
                    if not self._durdur and not self.cancel_token.is_cancelled:
                        genel_tamam = int(((s_sayac + (p_yuzde / 100.0)) / float(toplam)) * 100)
                        self.ilerleme_sinyali.emit(
                            genel_tamam, 100, tr("workers.row_sub_progress", row=s_idx + 1, message=_motor_mesajini_yerellestir(str(p_mesaj)))
                        )

                ok = motor.uret_ve_kaydet(
                    arapca_metin=arapca,
                    ref_wav_yolu=ref_yol,
                    cikti_yolu=satir_hedef,
                    hiz=satir_hiz,
                    temperature=satir_temp,
                    kelime_turu=kelime_turu_str,
                    tek_kelime_mi=False,
                    hikmetli_durak_ekle=ton_detay["hikmetli_durak"],
                    wav_formatini_zorla=satir_hedef.suffix.lower() == ".wav",
                    ozel_ref_metin=ref_metin,
                    onceden_hazirlanmis_akustik_metin=akustik,
                    min_tokens_override=preset.get("min_tokens"),
                    max_tokens_override=preset.get("max_tokens"),
                    dsp_ayar=ton_detay["dsp"],
                    referans_ses_kullan=satir_ref_kullan,
                    tohum=_satir_tohum,
                    oturum_capasi_kullan=True,
                    ilerleme_callback=_alt_ilerleme,
                    cancel_token=self.cancel_token,
                    top_p_override=ton_detay["top_p"],
                    top_k_override=ton_detay["top_k"],
                    sentez_dili=str(self.ana_pencere.config_manager.user_settings.get("sentez_dili", "ar")),
                    wav_hassasiyeti=str(self.ana_pencere.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                )

                if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.satir_durum_sinyali.emit(idx, STATUS_STOPPED, "")
                    self.sonuc_kodu = SONUC_DURDURULDU
                    self.kullanici_durdurdu = True
                    self.tamamlandi_sinyali.emit(False, tr("common.stopped_by_user"), "")
                    return

                islenen_sayac += 1
                if not ok:
                    hatali_sayisi += 1
                    detay = str(getattr(motor, "son_hata_mesaji", "") or tr("workers.err_synthesis_default"))
                    self.satir_durum_sinyali.emit(idx, _durum_kodu(STATUS_ERROR, _motor_mesajini_yerellestir(detay)[:26]), "")
                    continue

                son_uretilen_satir_yolu = str(satir_hedef)
                self._aktif_uretilen_sayac = getattr(self, "_aktif_uretilen_sayac", 0) + 1
                if islenen_sayac < toplam:
                    _ortak_termal_mola_kontrolu(
                        self, cfg, self.secilen_motor_tipi, 
                        self._aktif_uretilen_sayac, islenen_sayac, toplam, self.ilerleme_sinyali
                    )
                self.satir_durum_sinyali.emit(idx, STATUS_SUCCESS, str(satir_hedef))

            if not self.birlestir_aktif:
                self.ilerleme_sinyali.emit(100, 100, tr("workers.lines_generated_separately"))
                self.sonuc_kodu = SONUC_BASARILI if hatali_sayisi == 0 else SONUC_KISMI
                self.tamamlandi_sinyali.emit(
                    hatali_sayisi == 0,
                    tr("workers.lines_voiced_summary", failed=hatali_sayisi, path=str(self.cikti_klasoru)),
                    son_uretilen_satir_yolu,
                )
                return

            mevcut_satir_dosyalari = [
                p for p in tum_satir_dosyalari
                if os.path.exists(p) and os.path.getsize(p) > 1200
            ]

            if len(mevcut_satir_dosyalari) >= 2:
                birlesik_hedef = guvenli_hedef_yol_cozumle(self.cikti_klasoru, self.birlesik_dosya_adi)
                self.ilerleme_sinyali.emit(98, 100, tr("workers.merging_with_gap", ms=self.bosluk_ms))
                self.log_sinyali.emit(
                    tr("workers.log_merging_parts", count=len(mevcut_satir_dosyalari), name=birlesik_hedef.name)
                )

                birlesim_ok = sesleri_studyo_kalitesinde_birlestir(
                    girdi_dosyalari=mevcut_satir_dosyalari,
                    cikti_dosyasi=birlesik_hedef,
                    bosluk_ms=self.bosluk_ms,
                    mikro_fade_ms=25,
                    birlestirilmis_seviye_dengele=True,
                    wav_hassasiyeti=str(self.ana_pencere.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                )
                if birlesim_ok:
                    self.ilerleme_sinyali.emit(100, 100, tr("workers.completed"))
                    self.sonuc_kodu = SONUC_BASARILI
                    self.tamamlandi_sinyali.emit(
                        True,
                        tr("workers.all_lines_merged", name=birlesik_hedef.name),
                        str(birlesik_hedef),
                    )
                    return

            self.sonuc_kodu = SONUC_BASARILI if hatali_sayisi == 0 else SONUC_KISMI
            self.tamamlandi_sinyali.emit(
                hatali_sayisi == 0,
                tr("workers.job_done_failed_lines", failed=hatali_sayisi),
                son_uretilen_satir_yolu,
            )
        except Exception as e:
            self.sonuc_kodu = SONUC_HATA
            self.tamamlandi_sinyali.emit(False, tr("workers.studio_error", error=str(e)), "")


class CokluGrupSentezWorker(QThread):
    grup_degisti_sinyali = Signal(str)
    satir_durum_sinyali = Signal(int, str, str)
    ilerleme_sinyali = Signal(int, int, str)
    log_sinyali = Signal(str)
    tamamlandi_sinyali = Signal(bool, str, str)

    def __init__(
        self,
        ana_pencere,
        secilen_gruplar: List[Dict[str, Any]],
        mod_kodu: str,
        secilen_motor_tipi: str,
        ust_cikti_klasoru: Path,
        birlesik_dosya_adi: str,
        bosluk_ms: int,
        varsayilan_anlatici_id: str = "ref_erkek_1",
        birlestir_aktif: bool = True,
        secilen_duygu_tonu: str = "otomatik",
        mevcut_sesleri_atla: bool = True,
    ):
        super().__init__()
        self.ana_pencere = ana_pencere
        self.secilen_gruplar = secilen_gruplar
        self.mod_kodu = mod_kodu
        self.secilen_motor_tipi = secilen_motor_tipi
        self.ust_cikti_klasoru = ust_cikti_klasoru
        self.birlesik_dosya_adi = birlesik_dosya_adi
        self.bosluk_ms = bosluk_ms
        self.varsayilan_anlatici_id = varsayilan_anlatici_id
        self.birlestir_aktif = bool(birlestir_aktif)
        self.secilen_duygu_tonu = secilen_duygu_tonu or "otomatik"
        self.mevcut_sesleri_atla = bool(mevcut_sesleri_atla)
        self.cancel_token = CancelToken()
        self._durdur = False
        self._duraklat_istegi = False
        self.sonuc_kodu = ""
        self.kullanici_durdurdu = False

    def duraklat(self) -> None:
        self._duraklat_istegi = True

    def devam_et(self) -> None:
        self._duraklat_istegi = False

    def durdur(self) -> None:
        self._durdur = True
        self._duraklat_istegi = False
        self.cancel_token.cancel()
        

    def run(self) -> None:
        import time
        try:
            self.ilerleme_sinyali.emit(2, 100, tr("workers.engine_preparing"))
            motor = self.ana_pencere.motoru_getir_veya_yukle(
                log_fn=self.log_sinyali.emit,
                zorunlu_motor_tipi=self.secilen_motor_tipi,
            )
            motor.durdur_istegi = False
            cfg = self.ana_pencere.config_manager
            preset = cfg.get_preset(self.mod_kodu)
            ref_kullan = (self.secilen_motor_tipi != "FAST_DIRECT_TTS")

            varsayilan_duygu = (
                self.secilen_duygu_tonu
                if self.secilen_duygu_tonu != "otomatik"
                else ("canli_diyalog" if self.mod_kodu == "diyalog" else "oykuleyici_dingin")
            )

            toplam_grup = max(1, len(self.secilen_gruplar))
            basarili_grup = 0
            son_ses_yolu = ""

            for g_idx, grup in enumerate(self.secilen_gruplar):
                while self._duraklat_istegi and not self._durdur and not self.cancel_token.is_cancelled:
                    time.sleep(0.15)

                if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.sonuc_kodu = SONUC_DURDURULDU
                    self.kullanici_durdurdu = True
                    self.tamamlandi_sinyali.emit(
                        False, tr("workers.stopped_folders", done=basarili_grup, total=toplam_grup), son_ses_yolu
                    )
                    return

                ham_grup_id = str(grup.get("id", f"{self.mod_kodu}_{g_idx + 1:03d}"))
                grup_id = guvenli_kimlik_temizle(ham_grup_id)
                grup_klasor = guvenli_hedef_yol_cozumle(self.ust_cikti_klasoru, grup_id)
                grup_klasor.mkdir(parents=True, exist_ok=True)

                # Arayüzdeki tabloyu canlı olarak bu diyaloğa / metne geçir!
                self.grup_degisti_sinyali.emit(ham_grup_id)
                time.sleep(0.08)

                ham_satirlar = grup.get("satirlar", [])
                if not ham_satirlar:
                    continue

                raw_eksik_satirlar = grup.get("_eksik_satir_indisleri")
                eksik_satir_set = (
                    set(int(x) for x in raw_eksik_satirlar)
                    if isinstance(raw_eksik_satirlar, (list, set, tuple))
                    else None
                )

                rol_haritasi = (
                    diyalog_icin_otomatik_rol_haritasi_olustur(cfg.voice_pool, ham_satirlar, rotasyon_sayaci=0)
                    if self.mod_kodu == "diyalog"
                    else {}
                )

                uretilen_dosyalar: List[str] = []
                satir_toplam = max(1, len(ham_satirlar))

                for s_idx, s in enumerate(ham_satirlar):
                    if eksik_satir_set is not None and s_idx not in eksik_satir_set:
                        ozel_dosya_ham = str(s.get("ses_dosyasi") or s.get("dosya_adi") or "").strip()
                        ozel_dosya = os.path.basename(ozel_dosya_ham.replace("\\", "/")) if ozel_dosya_ham else ""
                        cins = str(s.get("cinsiyet", "E")).strip().upper()
                        dosya_adi = guvenli_kimlik_temizle(ozel_dosya) if ozel_dosya else f"satir_{s_idx + 1:02d}_{cins}.mp3"
                        if not dosya_adi.lower().endswith((".mp3", ".wav")):
                            dosya_adi += ".mp3"
                        mevcut_satir_yolu = guvenli_hedef_yol_cozumle(grup_klasor, dosya_adi)
                        if mevcut_satir_yolu.exists() and mevcut_satir_yolu.stat().st_size > 1200:
                            uretilen_dosyalar.append(str(mevcut_satir_yolu))
                            son_ses_yolu = str(mevcut_satir_yolu)
                        continue
                    while self._duraklat_istegi and not self._durdur and not self.cancel_token.is_cancelled:
                        time.sleep(0.15)

                    if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                        self.satir_durum_sinyali.emit(s_idx, STATUS_STOPPED, "")
                        self.sonuc_kodu = SONUC_DURDURULDU
                        self.kullanici_durdurdu = True
                        self.tamamlandi_sinyali.emit(
                            False, tr("workers.stopped_folders", done=basarili_grup, total=toplam_grup), son_ses_yolu
                        )
                        return

                    arapca = str(s.get("arapca", "")).strip()
                    if not arapca:
                        continue

                    ton_detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, varsayilan_duygu)
                    akustik = arapca_akustik_metin_hazirla(
                        arapca, kelime_turu="genel", hikmetli_durak_ekle=ton_detay["hikmetli_durak"]
                    )

                    ozel_dosya_ham = str(s.get("ses_dosyasi") or s.get("dosya_adi") or "").strip()
                    # Klasör yolunu soyup sadece dosya adını al (/sesler/metinler/metin_01/satir_01.mp3 -> satir_01.mp3)
                    ozel_dosya = os.path.basename(ozel_dosya_ham.replace("\\", "/")) if ozel_dosya_ham else ""

                    if self.mod_kodu == "diyalog":
                        konusmaci = str(s.get("konusmaci", f"Kisi_{s_idx}")).strip()
                        cins = str(s.get("cinsiyet", "E")).strip().upper()
                        ozel_secim = ses_secimi_kodunu_cozumle(
                            str(s.get("ref_id") or s.get("ses_secimi") or s.get("referans_ses") or "otomatik")
                        )
                        ref_id = ozel_secim if ozel_secim not in ("otomatik", "", "IKISI") else rol_haritasi.get(konusmaci, "ref_erkek_1")
                        dosya_adi = guvenli_kimlik_temizle(ozel_dosya) if ozel_dosya else f"satir_{s_idx + 1:02d}_{cins}.mp3"
                    else:
                        ozel_secim = ses_secimi_kodunu_cozumle(
                            str(
                                s.get("ref_id")
                                or s.get("ses_secimi")
                                or s.get("referans_ses")
                                or grup.get("anlatici_ref_id")
                                or grup.get("ses_secimi")
                                or "otomatik"
                            )
                        )
                        ref_id = (
                            ozel_secim
                            if ozel_secim not in ("otomatik", "", "IKISI")
                            else self.varsayilan_anlatici_id
                        )
                        dosya_adi = guvenli_kimlik_temizle(ozel_dosya) if ozel_dosya else f"satir_{s_idx + 1:02d}.mp3"

                    if not dosya_adi.lower().endswith((".mp3", ".wav")):
                        dosya_adi += ".mp3"

                    satir_hedef = guvenli_hedef_yol_cozumle(grup_klasor, dosya_adi)

                    if self.mevcut_sesleri_atla and satir_hedef.exists() and satir_hedef.stat().st_size > 2000:
                        uretilen_dosyalar.append(str(satir_hedef))
                        son_ses_yolu = str(satir_hedef)
                        self.satir_durum_sinyali.emit(s_idx, STATUS_SKIPPED, str(satir_hedef))
                        genel_yuzde = int(((g_idx + ((s_idx + 1) / float(satir_toplam))) / float(toplam_grup)) * 100)
                        self.ilerleme_sinyali.emit(
                            genel_yuzde,
                            100,
                            tr(
                                "workers.group_row_progress_existing",
                                group=g_idx + 1, groups=toplam_grup, id=grup_id, row=s_idx + 1, rows=satir_toplam,
                            ),
                        )
                        continue

                    self.satir_durum_sinyali.emit(s_idx, STATUS_GENERATING, "")
                    ref_yol = str(cfg.resolve_voice_path(ref_id))
                    ref_metin = cfg.get_voice_prompt_text(ref_id)
                    _ov_yerlesik_g = (self.secilen_motor_tipi == "OMNIVOICE_DESIGN" and cfg.is_builtin_voice(ref_id))
                    _etkin_ref_g = ref_kullan and (self.secilen_motor_tipi not in ("FAST_DIRECT_TTS", "KOKORO_82M", "MMS_TTS_FA")) and (not _ov_yerlesik_g)
                    _g_tohum = (int(hashlib.sha1(f"{s.get('konusmaci', '')}|{ref_id}".encode("utf-8")).hexdigest()[:7], 16) % 900_000 + 100_000) if (self.secilen_motor_tipi == "OMNIVOICE_DESIGN" and not _etkin_ref_g) else None

                    genel_yuzde = int(((g_idx + (s_idx / float(satir_toplam))) / float(toplam_grup)) * 100)
                    self.ilerleme_sinyali.emit(
                        genel_yuzde,
                        100,
                        tr(
                            "workers.group_row_progress",
                            group=g_idx + 1, groups=toplam_grup, id=grup_id, row=s_idx + 1, rows=satir_toplam,
                        ),
                    )

                    ok = motor.uret_ve_kaydet(
                        arapca_metin=arapca,
                        ref_wav_yolu=ref_yol,
                        cikti_yolu=satir_hedef,
                        hiz=__import__("core.language_phonetics", fromlist=["motor_duyarli_oransal_hiz"]).motor_duyarli_oransal_hiz(ton_detay["hiz"], preset, str(self.ana_pencere.config_manager.user_settings.get("sentez_dili", "ar")), self.secilen_motor_tipi),
                        temperature=ton_detay["temp"],
                        kelime_turu=str(preset.get("kelime_turu", "genel")),
                        tek_kelime_mi=False,
                        hikmetli_durak_ekle=ton_detay["hikmetli_durak"],
                        wav_formatini_zorla=satir_hedef.suffix.lower() == ".wav",
                        ozel_ref_metin=ref_metin,
                        onceden_hazirlanmis_akustik_metin=akustik,
                        min_tokens_override=preset.get("min_tokens"),
                        max_tokens_override=preset.get("max_tokens"),
                        dsp_ayar=ton_detay["dsp"],
                        referans_ses_kullan=_etkin_ref_g,
                        tohum=_g_tohum,
                        oturum_capasi_kullan=True,
                        cancel_token=self.cancel_token,
                        top_p_override=ton_detay["top_p"],
                        top_k_override=ton_detay["top_k"],
                        sentez_dili=str(self.ana_pencere.config_manager.user_settings.get("sentez_dili", "ar")),
                        wav_hassasiyeti=str(self.ana_pencere.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                    )
                    if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                        self.satir_durum_sinyali.emit(s_idx, STATUS_STOPPED, "")
                        self.sonuc_kodu = SONUC_DURDURULDU
                        self.kullanici_durdurdu = True
                        self.tamamlandi_sinyali.emit(
                            False, tr("workers.stopped_folders", done=basarili_grup, total=toplam_grup), son_ses_yolu
                        )
                        return

                    if ok and satir_hedef.exists() and satir_hedef.stat().st_size > 1200:
                        uretilen_dosyalar.append(str(satir_hedef))
                        son_ses_yolu = str(satir_hedef)
                        self.satir_durum_sinyali.emit(s_idx, STATUS_SUCCESS, str(satir_hedef))
                        self._aktif_uretilen_sayac = getattr(self, "_aktif_uretilen_sayac", 0) + 1
                        _ortak_termal_mola_kontrolu(self, cfg, self.secilen_motor_tipi, self._aktif_uretilen_sayac, g_idx, toplam_grup, self.ilerleme_sinyali)
                    else:
                        detay = str(getattr(motor, "son_hata_mesaji", "") or "")
                        self.satir_durum_sinyali.emit(s_idx, _durum_kodu(STATUS_NOT_GENERATED, _motor_mesajini_yerellestir(detay)[:24]), "")

                if uretilen_dosyalar:
                    if self.birlestir_aktif:
                        birlesik_hedef = guvenli_hedef_yol_cozumle(grup_klasor, self.birlesik_dosya_adi)
                        if sesleri_studyo_kalitesinde_birlestir(
                            girdi_dosyalari=uretilen_dosyalar,
                            cikti_dosyasi=birlesik_hedef,
                            bosluk_ms=self.bosluk_ms,
                            mikro_fade_ms=25,
                            birlestirilmis_seviye_dengele=True,
                            wav_hassasiyeti=str(self.ana_pencere.config_manager.user_settings.get("wav_hassasiyeti", "PCM_16")),
                        ):
                            basarili_grup += 1
                            son_ses_yolu = str(birlesik_hedef)
                    else:
                        basarili_grup += 1

            self.ilerleme_sinyali.emit(100, 100, tr("workers.folders_done", done=basarili_grup, total=toplam_grup))
            sonuc_anahtari = (
                "workers.groups_voiced_merged" if self.birlestir_aktif else "workers.groups_voiced_separate"
            )
            self.sonuc_kodu = SONUC_BASARILI if basarili_grup >= toplam_grup else (
                SONUC_KISMI if basarili_grup > 0 else SONUC_HATA
            )
            self.tamamlandi_sinyali.emit(
                basarili_grup > 0,
                tr(sonuc_anahtari, total=toplam_grup, done=basarili_grup, path=str(self.ust_cikti_klasoru)),
                son_ses_yolu,
            )
        except Exception as e:
            self.sonuc_kodu = SONUC_HATA
            self.tamamlandi_sinyali.emit(False, tr("workers.group_synthesis_error", error=str(e)), "")

class DiyalogSesDenetimWorker(QThread):
    ilerleme_sinyali = Signal(int, int, str)
    tamamlandi_sinyali = Signal(dict)

    def __init__(
        self,
        hedef_gruplar: List[Dict[str, Any]],
        ust_kok: Path,
        aktif_dlg_id: str,
    ):
        super().__init__()
        self.hedef_gruplar = hedef_gruplar
        self.ust_kok = ust_kok
        self.aktif_dlg_id = aktif_dlg_id
        self._durdur = False

    def durdur(self) -> None:
        self._durdur = True

    def run(self) -> None:
        toplam_grup = max(1, len(self.hedef_gruplar))
        incelenen = 0
        bozuk_sayisi = 0
        eksik_sayisi = 0
        aktif_tablo_sorunlu_indisler: List[int] = []
        sorunlu_gruplar: List[Dict[str, Any]] = []

        for g_idx, grup in enumerate(self.hedef_gruplar):
            if self._durdur:
                self.tamamlandi_sinyali.emit({
                    "durduruldu": True,
                    "grup_sayisi": len(self.hedef_gruplar),
                    "incelenen": incelenen,
                    "bozuk_sayisi": bozuk_sayisi,
                    "eksik_sayisi": eksik_sayisi,
                    "aktif_sorunlu_indisler": aktif_tablo_sorunlu_indisler,
                    "sorunlu_gruplar": sorunlu_gruplar,
                })
                return

            g_id = guvenli_kimlik_temizle(str(grup.get("id", "dlg_001")), varsayilan="dlg_001")
            grup_klasor = guvenli_hedef_yol_cozumle(self.ust_kok, g_id)
            satirlar = grup.get("satirlar", [])
            grup_eksik_satir_indisleri: List[int] = []

            self.ilerleme_sinyali.emit(
                g_idx,
                toplam_grup,
                tr("workers.audit_scanning", group=g_idx + 1, groups=toplam_grup, id=g_id),
            )

            for r_idx, s in enumerate(satirlar):
                if self._durdur:
                    break
                arapca = _rtl_temiz_metin(str(s.get("arapca", "")))
                if not arapca:
                    continue
                cins = str(s.get("cinsiyet", "E")).strip().upper()
                ozel_dosya_ham = str(s.get("ses_dosyasi") or s.get("dosya_adi") or "").strip()
                dosya_adi = (
                    os.path.basename(ozel_dosya_ham.replace("\\", "/"))
                    if ozel_dosya_ham
                    else f"satir_{r_idx + 1:02d}_{cins}.mp3"
                )
                if not dosya_adi.lower().endswith((".mp3", ".wav")):
                    dosya_adi += ".mp3"
                yol = grup_klasor / guvenli_kimlik_temizle(dosya_adi)

                if not yol.exists() or yol.stat().st_size <= 1200:
                    eksik_sayisi += 1
                    grup_eksik_satir_indisleri.append(r_idx)
                    if g_id == self.aktif_dlg_id:
                        aktif_tablo_sorunlu_indisler.append((r_idx, "eksik", ""))
                    continue

                incelenen += 1
                bozuk_mu, neden = ses_dosyasi_bozuk_mu(yol, kelime_sayisi=max(1, len(arapca.split())))
                if bozuk_mu:
                    bozuk_sayisi += 1
                    grup_eksik_satir_indisleri.append(r_idx)
                    try:
                        yol.unlink()
                    except OSError:
                        pass
                    if g_id == self.aktif_dlg_id:
                        aktif_tablo_sorunlu_indisler.append((r_idx, "bozuk", neden))

            if grup_eksik_satir_indisleri:
                sorunlu_gruplar.append({
                    **grup,
                    "_eksik_satir_indisleri": grup_eksik_satir_indisleri,
                })

        self.ilerleme_sinyali.emit(toplam_grup, toplam_grup, tr("workers.audit_done"))
        self.tamamlandi_sinyali.emit({
            "durduruldu": self._durdur,
            "grup_sayisi": len(self.hedef_gruplar),
            "incelenen": incelenen,
            "bozuk_sayisi": bozuk_sayisi,
            "eksik_sayisi": eksik_sayisi,
            "aktif_sorunlu_indisler": aktif_tablo_sorunlu_indisler,
            "sorunlu_gruplar": sorunlu_gruplar,
        })
