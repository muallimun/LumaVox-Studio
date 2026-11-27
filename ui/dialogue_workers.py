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
            self.ilerleme_sinyali.emit(3, 100, "⏳ Ses motoru hazırlanıyor...")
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
                    self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", "")
                    self.tamamlandi_sinyali.emit(False, "⏹️ İşlem kullanıcı tarafından durduruldu.", "")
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
                        self.satir_durum_sinyali.emit(idx, "⏭️ Atlandı (Mevcut)", str(satir_hedef))
                        self.ilerleme_sinyali.emit(islenen_sayac, toplam, f"Satır {idx + 1} mevcut (Atlandı)")
                        continue

                satir_ref_kullan = (
                    self.referans_ses_kullan
                    and (ref_id != "REFERANSSIZ")
                    and (self.secilen_motor_tipi != "FAST_DIRECT_TTS")
                )
                ref_yol = str(cfg.resolve_voice_path(ref_id if ref_id != "REFERANSSIZ" else "ref_erkek_1"))
                ref_metin = cfg.get_voice_prompt_text(ref_id if ref_id != "REFERANSSIZ" else "ref_erkek_1")

                ton_detay = duygu_ve_tonlama_detayli_hesapla(arapca, preset, varsayilan_duygu)
                satir_hiz = ton_detay["hiz"]
                satir_temp = ton_detay["temp"]
                if ton_detay["hikmetli_durak"] and "،" not in akustik:
                    akustik = arapca_akustik_metin_hazirla(
                        arapca, kelime_turu=kelime_turu_str, hikmetli_durak_ekle=True
                    )

                self.satir_durum_sinyali.emit(idx, "🎙️ Üretiliyor...", "")
                self.ilerleme_sinyali.emit(islenen_sayac, toplam, f"Satır {idx + 1}/{len(self.satirlar)} sentezleniyor...")

                def _alt_ilerleme(p_yuzde: int, p_mesaj: str, s_sayac=islenen_sayac, s_idx=idx):
                    if not self._durdur and not self.cancel_token.is_cancelled:
                        genel_tamam = int(((s_sayac + (p_yuzde / 100.0)) / float(toplam)) * 100)
                        self.ilerleme_sinyali.emit(genel_tamam, 100, f"[Satır {s_idx + 1}] {p_mesaj}")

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
                    ilerleme_callback=_alt_ilerleme,
                    cancel_token=self.cancel_token,
                    top_p_override=ton_detay["top_p"],
                    top_k_override=ton_detay["top_k"],
                )

                if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                    self.satir_durum_sinyali.emit(idx, "⏹️ Durduruldu", "")
                    self.tamamlandi_sinyali.emit(False, "⏹️ İşlem kullanıcı tarafından durduruldu.", "")
                    return

                islenen_sayac += 1
                if not ok:
                    hatali_sayisi += 1
                    detay = getattr(motor, "son_hata_mesaji", "") or "Sentez hatası"
                    self.satir_durum_sinyali.emit(idx, f"❌ Hata: {detay[:22]}", "")
                    continue

                son_uretilen_satir_yolu = str(satir_hedef)
                self._aktif_uretilen_sayac = getattr(self, "_aktif_uretilen_sayac", 0) + 1
                if islenen_sayac < toplam:
                    _ortak_termal_mola_kontrolu(
                        self, cfg, self.secilen_motor_tipi, 
                        self._aktif_uretilen_sayac, islenen_sayac, toplam, self.ilerleme_sinyali
                    )
                self.satir_durum_sinyali.emit(idx, "✅ Hazır", str(satir_hedef))

            if not self.birlestir_aktif:
                self.ilerleme_sinyali.emit(100, 100, "✅ Cümleler ayrı ayrı üretildi!")
                self.tamamlandi_sinyali.emit(
                    hatali_sayisi == 0,
                    f"Cümleler seslendirildi (Hatalı: {hatali_sayisi}).\nKlasör: {self.cikti_klasoru}",
                    son_uretilen_satir_yolu,
                )
                return

            mevcut_satir_dosyalari = [
                p for p in tum_satir_dosyalari
                if os.path.exists(p) and os.path.getsize(p) > 1200
            ]

            if len(mevcut_satir_dosyalari) >= 2:
                birlesik_hedef = guvenli_hedef_yol_cozumle(self.cikti_klasoru, self.birlesik_dosya_adi)
                self.ilerleme_sinyali.emit(98, 100, f"{self.bosluk_ms}ms doğal boşlukla birleştiriliyor...")
                self.log_sinyali.emit(f"🔗 {len(mevcut_satir_dosyalari)} parça birleştiriliyor -> {birlesik_hedef.name}")

                birlesim_ok = sesleri_studyo_kalitesinde_birlestir(
                    girdi_dosyalari=mevcut_satir_dosyalari,
                    cikti_dosyasi=birlesik_hedef,
                    bosluk_ms=self.bosluk_ms,
                    mikro_fade_ms=25,
                    birlestirilmis_seviye_dengele=True,
                )
                if birlesim_ok:
                    self.ilerleme_sinyali.emit(100, 100, "✅ Tamamlandı!")
                    self.tamamlandi_sinyali.emit(
                        True,
                        f"Tüm satırlar üretildi ve '{birlesik_hedef.name}' olarak birleştirildi!",
                        str(birlesik_hedef),
                    )
                    return

            self.tamamlandi_sinyali.emit(
                hatali_sayisi == 0,
                f"İşlem tamamlandı (Hatalı satır: {hatali_sayisi}).",
                son_uretilen_satir_yolu,
            )
        except Exception as e:
            self.tamamlandi_sinyali.emit(False, f"Stüdyo hatası: {e}", "")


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
            self.ilerleme_sinyali.emit(2, 100, "⏳ Ses motoru hazırlanıyor...")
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
                    self.tamamlandi_sinyali.emit(
                        False, f"⏹️ İşlem durduruldu ({basarili_grup}/{toplam_grup} klasör tamamlandı).", son_ses_yolu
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
                        self.satir_durum_sinyali.emit(s_idx, "⏹️ Durduruldu", "")
                        self.tamamlandi_sinyali.emit(
                            False, f"⏹️ İşlem durduruldu ({basarili_grup}/{toplam_grup} klasör tamamlandı).", son_ses_yolu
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
                        self.satir_durum_sinyali.emit(s_idx, "⏭️ Atlandı (Mevcut)", str(satir_hedef))
                        genel_yuzde = int(((g_idx + ((s_idx + 1) / float(satir_toplam))) / float(toplam_grup)) * 100)
                        self.ilerleme_sinyali.emit(
                            genel_yuzde,
                            100,
                            f"[{g_idx + 1}/{toplam_grup} - {grup_id}] Satır {s_idx + 1}/{satir_toplam} (Mevcut)",
                        )
                        continue

                    self.satir_durum_sinyali.emit(s_idx, "🎙️ Üretiliyor...", "")
                    ref_yol = str(cfg.resolve_voice_path(ref_id))
                    ref_metin = cfg.get_voice_prompt_text(ref_id)

                    genel_yuzde = int(((g_idx + (s_idx / float(satir_toplam))) / float(toplam_grup)) * 100)
                    self.ilerleme_sinyali.emit(
                        genel_yuzde,
                        100,
                        f"[{g_idx + 1}/{toplam_grup} - {grup_id}] Satır {s_idx + 1}/{satir_toplam}",
                    )

                    ok = motor.uret_ve_kaydet(
                        arapca_metin=arapca,
                        ref_wav_yolu=ref_yol,
                        cikti_yolu=satir_hedef,
                        hiz=ton_detay["hiz"],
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
                        referans_ses_kullan=ref_kullan,
                        cancel_token=self.cancel_token,
                        top_p_override=ton_detay["top_p"],
                        top_k_override=ton_detay["top_k"],
                    )
                    if self._durdur or self.cancel_token.is_cancelled or motor.durdur_istegi:
                        self.satir_durum_sinyali.emit(s_idx, "⏹️ Durduruldu", "")
                        self.tamamlandi_sinyali.emit(
                            False, f"⏹️ İşlem durduruldu ({basarili_grup}/{toplam_grup} klasör tamamlandı).", son_ses_yolu
                        )
                        return

                    if ok and satir_hedef.exists() and satir_hedef.stat().st_size > 1200:
                        uretilen_dosyalar.append(str(satir_hedef))
                        son_ses_yolu = str(satir_hedef)
                        self.satir_durum_sinyali.emit(s_idx, "✅ Hazır", str(satir_hedef))
                        self._aktif_uretilen_sayac = getattr(self, "_aktif_uretilen_sayac", 0) + 1
                        _ortak_termal_mola_kontrolu(self, cfg, self.secilen_motor_tipi, self._aktif_uretilen_sayac, g_idx, toplam_grup, self.ilerleme_sinyali)
                    else:
                        detay = getattr(motor, "son_hata_mesaji", "") or "Üretilmedi"
                        self.satir_durum_sinyali.emit(s_idx, f"❌ Üretilmedi: {detay[:20]}", "")

                if uretilen_dosyalar:
                    if self.birlestir_aktif:
                        birlesik_hedef = guvenli_hedef_yol_cozumle(grup_klasor, self.birlesik_dosya_adi)
                        if sesleri_studyo_kalitesinde_birlestir(
                            girdi_dosyalari=uretilen_dosyalar,
                            cikti_dosyasi=birlesik_hedef,
                            bosluk_ms=self.bosluk_ms,
                            mikro_fade_ms=25,
                            birlestirilmis_seviye_dengele=True,
                        ):
                            basarili_grup += 1
                            son_ses_yolu = str(birlesik_hedef)
                    else:
                        basarili_grup += 1

            self.ilerleme_sinyali.emit(100, 100, f"✅ {basarili_grup}/{toplam_grup} klasör tamamlandı!")
            ek_not = "ve kendi klasörlerinde birleştirildi" if self.birlestir_aktif else "(ayrı cümleler halinde)"
            self.tamamlandi_sinyali.emit(
                basarili_grup > 0,
                f"Seçilen {toplam_grup} kayıttan {basarili_grup} tanesi ayrı klasörlerde seslendirildi {ek_not}!\n"
                f"Ana Klasör: {self.ust_cikti_klasoru}",
                son_ses_yolu,
            )
        except Exception as e:
            self.tamamlandi_sinyali.emit(False, f"Toplu grup sentez hatası: {e}", "")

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
                f"🩺 Taranıyor [{g_idx + 1}/{toplam_grup} — {g_id}]...",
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

        self.ilerleme_sinyali.emit(toplam_grup, toplam_grup, "✅ Ses denetimi tamamlandı")
        self.tamamlandi_sinyali.emit({
            "durduruldu": self._durdur,
            "grup_sayisi": len(self.hedef_gruplar),
            "incelenen": incelenen,
            "bozuk_sayisi": bozuk_sayisi,
            "eksik_sayisi": eksik_sayisi,
            "aktif_sorunlu_indisler": aktif_tablo_sorunlu_indisler,
            "sorunlu_gruplar": sorunlu_gruplar,
        })
