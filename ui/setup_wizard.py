#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LUMAVOX STUDIO - MODÜL, MODEL REHBERİ VE TIKLA-KUR YÖNETİM MERKEZİ (ui/setup_wizard.py)
Özellikler:
  1. 3 Gerçek Seslendirme Motoru Rehberi (⭐ Spark-TTS Önerilen, ⚡ Hızlı Direkt TTS, 🗣️ Coqui XTTS v2)
  2. Gerçekçi Model Yetenek Rozetleri (Yerel GPU / Çevrimiçi Servis / Hareke & Klonlama Bilgilendirmesi)
  3. EXE Dağıtımı İçin Gömülü Python (runtime/python.exe) Destekli 'Tıkla-Kur / Onar' İşçisi
  4. Aydınlık ve Karanlık Stüdyo Teması (Light / Dark Mode) Tam Uyumu
"""

import os
import sys
import shutil
import subprocess
import importlib
import importlib.metadata
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QColor, QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QTabWidget,
    QRadioButton,
    QButtonGroup,
    QMessageBox,
    QFrame,
    QScrollArea,
)

from core.config_manager import ConfigManager, PROJECT_ROOT
from core.language_phonetics import (
    GLOBAL_ENGINE_IDS,
    GLOBAL_MODEL_SPECS,
    donanim_uyumluluk_rozeti,
    model_yerelde_hazir_mi,
)
from core.studyo_motoru import (
    SPARK_HF_MODEL_ID,
    gpu_vram_durumu_getir,
    referans_sesi_on_temizle,
)
from ui.rehber_ve_guncelleyici import profesyonel_arapca_font_olustur
from ui.i18n_bridge import (
    tr,
    fix_direction,
    on_language_changed,
    bind_text,
    bind_tooltip,
    bind_placeholder,
    bind_window_title,
    bind_format,
    bind_html,
    bind_tab_text,
    bind_header_labels,
    STATUS_EXISTING,
    STATUS_MISSING,
    set_status_item,
    bind_status_column,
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


def _python_yorumlayici_bul() -> str:
    """
    Uygulama normal Python ile çalışırken 'sys.executable' döndürür.
    PyInstaller ile .EXE yapıldığında ise uygulama klasöründeki gömülü
    'runtime/python.exe' veya sistemdeki Python yorumlayıcısını bulur;
    böylece EXE içinden 'pip install' çağrıldığında arayüz kendini tekrar açmaz.
    """
    if not getattr(sys, "frozen", False):
        return sys.executable

    adaylar = [
        PROJECT_ROOT / "runtime" / "python.exe",
        Path(sys.executable).resolve().parent / "runtime" / "python.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python" / "Python312" / "python.exe",
    ]
    for aday in adaylar:
        if aday.exists():
            return str(aday)

    sistem_py = shutil.which("python") or shutil.which("py")
    if sistem_py:
        return sistem_py
    raise RuntimeError(tr("wizard.err_no_python"))


# ==============================================================================
# 1. DESTEKLENEN 3 SES MODELİ VE GERÇEKÇİ KULLANIM REHBERİ
# ==============================================================================
SES_MODELLERI_REHBERI: List[Dict[str, Any]] = [
    {
        "kod": "SPARK_ARABIC",
        "ad": lazy_tr("wizard.1_ibrahimsalah_arabic_tts_spark"),
        "rozet": lazy_tr("wizard.en_yuksek_kalite_onerilen_yerel"),
        "rozet_renk": "#10b981",
        "hf_repo": "IbrahimSalah/Arabic-TTS-Spark",
        "gereksinim": lazy_tr("wizard.nvidia_gpu_4gb_vram_veya"),
        "amac": lazy_tr("wizard.8_studyo_karakterini_veya_ozel"),
        "aciklama": (
            lazy_tr("wizard.referans_ses_ile_referans_arapca")
        ),
        "tooltip": (
            lazy_tr("wizard.onerilen_ana_studyo_motoru_harekeli")
        ),
        "pip_paketler": ["transformers==4.48.3", "accelerate==1.2.1", "huggingface_hub", "einops", "einx", "omegaconf", "soxr"],
    },
    {
        "kod": "FAST_DIRECT_TTS",
        "ad": lazy_tr("wizard.2_hizli_direkt_neural_tts"),
        "rozet": lazy_tr("wizard.cevrimici_hizli_servis_internet_gerekir"),
        "rozet_renk": "#0284c7",
        "hf_repo": "edge-tts",
        "gereksinim": lazy_tr("wizard.internet_baglantisi_ekran_karti_vram"),
        "amac": lazy_tr("wizard.hizli_on_izleme_harekesiz_harekeli"),
        "aciklama": (
            lazy_tr("wizard.yerel_gpu_modeli_yuklemeden_microsoft")
        ),
        "tooltip": (
            lazy_tr("wizard.hizli_direkt_neural_tts_internet")
        ),
        "pip_paketler": ["edge-tts"],
    },
    {
        "kod": "XTTS_STUDIO",
        "ad": lazy_tr("wizard.3_coqui_xtts_v2_studio"),
        "rozet": lazy_tr("wizard.alternatif_deneysel_arapca_kalitesi_spar"),
        "rozet_renk": "#f59e0b",
        "hf_repo": "tts_models/multilingual/multi-dataset/xtts_v2",
        "gereksinim": lazy_tr("wizard.nvidia_gpu_4gb_vram_coqui"),
        "amac": lazy_tr("wizard.metin_dokumu_olmayan_kisa_seslerden"),
        "aciklama": (
            lazy_tr("wizard.17_dili_destekleyen_genel_amacli")
        ),
        "tooltip": (
            lazy_tr("wizard.gercekci_kalite_notu_coqui_xtts")
        ),
        "pip_paketler": ["coqui-tts", "transformers==4.48.3", "accelerate==1.2.1", "six"],
    },
]

# ==============================================================================
# 2. MODÜL VE KÜTÜPHANE TABLOSU TANIMLARI (8 TEMEL BİLEŞEN)
# ==============================================================================
MODUL_KONTROL_LISTESI: List[Dict[str, Any]] = [
    {
        "id": "torch_cuda",
        "ad": lazy_tr("wizard.pytorch_cuda_gpu_hizlandirici"),
        "import_adi": "torch",
        "dist_adi": "torch",
        "aciklama": lazy_tr("wizard.nvidia_ekran_karti_uzerinde_yapay"),
        "kurulum_tipi": "torch_cu121",
        "zorunlu": True,
    },
    {
        "id": "torchaudio",
        "ad": lazy_tr("wizard.torchaudio_bicodec_melspectrogram"),
        "import_adi": "torchaudio",
        "dist_adi": "torchaudio",
        "aciklama": lazy_tr("wizard.spark_tts_bicodec_ses_cozucusu"),
        "kurulum_tipi": "torchaudio_cu121",
        "zorunlu": True,
    },
    {
        "id": "transformers",
        "ad": lazy_tr("wizard.transformers_4_48_3_ve"),
        "import_adi": "transformers",
        "dist_adi": "transformers",
        "aciklama": lazy_tr("wizard.ibrahimsalah_arabic_tts_spark_modelini"),
        "kurulum_tipi": "pip",
        "pip_paketler": ["transformers==4.48.3", "accelerate==1.2.1", "huggingface_hub"],
        "zorunlu": True,
    },
    {
        "id": "studyo_dsp",
        "ad": lazy_tr("wizard.5_katmanli_studyo_dsp_paketleri"),
        "import_adi": "scipy",
        "dist_adi": "scipy",
        "aciklama": lazy_tr("wizard.soundfile_scipy_librosa_ve_soxr"),
        "kurulum_tipi": "pip",
        "pip_paketler": ["soundfile", "scipy", "librosa", "soxr", "einops", "einx", "omegaconf"],
        "zorunlu": True,
    },
    {
        "id": "edge_tts",
        "ad": lazy_tr("wizard.edge_tts_cevrimici_hizli_direkt"),
        "import_adi": "edge_tts",
        "dist_adi": "edge-tts",
        "aciklama": lazy_tr("wizard.internet_uzerinden_hizli_arapca_ses"),
        "kurulum_tipi": "pip",
        "pip_paketler": ["edge-tts"],
        "zorunlu": True,
    },
    {
        "id": "openpyxl",
        "ad": lazy_tr("wizard.openpyxl_excel_xlsx_sablon_motoru"),
        "import_adi": "openpyxl",
        "dist_adi": "openpyxl",
        "aciklama": lazy_tr("wizard.toplu_seslendirme_icin_renkli_ve"),
        "kurulum_tipi": "pip",
        "pip_paketler": ["openpyxl"],
        "zorunlu": True,
    },
    {
        "id": "omnivoice_iso",
        "ad": lazy_tr("ux11.mod_omnivoice_title"),
        "import_adi": "omnivoice_sidecar",
        "dist_adi": "omnivoice",
        "aciklama": lazy_tr("ux11.mod_omnivoice_desc"),
        "kurulum_tipi": "omnivoice_kur",
        "zorunlu": False,
    },
    {
        "id": "coqui_tts",
        "ad": lazy_tr("wizard.coqui_tts_opsiyonel_xtts_v2"),
        "import_adi": "TTS",
        "dist_adi": "coqui-tts",
        "aciklama": lazy_tr("wizard.alternatif_xtts_v2_cok_dilli"),
        "kurulum_tipi": "pip",
        "pip_paketler": ["coqui-tts", "transformers==4.48.3", "accelerate==1.2.1", "six"],
        "zorunlu": False,
    },
    {
        "id": "ffmpeg",
        "ad": lazy_tr("wizard.ffmpeg_mp3_donusturucu_limiter_ve"),
        "import_adi": "ffmpeg_bin",
        "dist_adi": "ffmpeg",
        "aciklama": lazy_tr("wizard.uretilen_sesleri_kirpilmasiz_192kbps_mp3"),
        "kurulum_tipi": "ffmpeg",
        "zorunlu": True,
    },
]


# ==============================================================================
# 3. ARKA PLAN KURULUM VE İNDİRME İŞÇİSİ (GÖMÜLÜ PYTHON DESTEKLİ QTHREAD)
# ==============================================================================
class TekilKurulumWorker(QThread):
    ilerleme_sinyali = Signal(int, str)
    log_sinyali = Signal(str)
    tamamlandi_sinyali = Signal(bool, str)

    def __init__(
        self,
        gorev_tipi: str,
        config_manager: ConfigManager,
        pip_paketler: Optional[List[str]] = None,
        hf_repo_id: Optional[str] = None,
    ):
        super().__init__()
        self.gorev_tipi = gorev_tipi
        self.config_manager = config_manager
        self.pip_paketler = pip_paketler or []
        self.hf_repo_id = hf_repo_id
        self._durdur_istegi = False
        self._aktif_proc: Optional[subprocess.Popen] = None

    def durdur(self) -> None:
        self._durdur_istegi = True
        if self._aktif_proc is not None:
            try:
                self._aktif_proc.terminate()
            except Exception:
                pass

    def _komut_calistir(self, komut: List[str]) -> None:
        self._aktif_proc = subprocess.Popen(
            komut,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
        )
        son_satirlar: List[str] = []
        if self._aktif_proc.stdout is not None:
            for satir in self._aktif_proc.stdout:
                if self._durdur_istegi:
                    self._aktif_proc.terminate()
                    raise RuntimeError(tr("wizard.kurulum_islemi_kullanici_tarafindan_durd"))
                temiz = satir.strip()
                if temiz:
                    son_satirlar.append(temiz)
                    self.log_sinyali.emit(f"   {temiz}")
        self._aktif_proc.wait()
        if self._durdur_istegi:
            raise RuntimeError(tr("wizard.kurulum_islemi_kullanici_tarafindan_durd"))
        if self._aktif_proc.returncode != 0:
            ozet_hata = "\n".join(son_satirlar[-4:]) if son_satirlar else tr("wizard.hata_kodu", returncode=self._aktif_proc.returncode)
            raise RuntimeError(ozet_hata)

    def run(self) -> None:
        try:
            py_exe = _python_yorumlayici_bul() if self.gorev_tipi in ("omnivoice_kur", "torch_cu121", "torchaudio_cu121", "pip") else ""

            if self.gorev_tipi == "xtts_indir":
                self.ilerleme_sinyali.emit(20, tr("ux19.xtts_prog_checking"))
                self.log_sinyali.emit(tr("ux19.xtts_log_checking"))
                from core.studyo_motoru import _frozen_jit_script_korumasi
                _frozen_jit_script_korumasi()
                os.environ["COQUI_TOS_AGREED"] = "1"
                import torch as _t_x
                from TTS.api import TTS as _CoquiTTS
                _orig_tl = _t_x.load
                try:
                    _t_x.load = lambda *a, **kw: _orig_tl(*a, **{**kw, "weights_only": False})
                    _CoquiTTS("tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
                finally:
                    _t_x.load = _orig_tl
                self.ilerleme_sinyali.emit(100, tr("ux19.xtts_prog_ready"))
                self.tamamlandi_sinyali.emit(True, tr("ux19.xtts_done_ok"))
                return

            if self.gorev_tipi == "omnivoice_kur":
                from core.omnivoice_sidecar import omnivoice_ortamini_kur
                basarili_ov, mesaj_ov = omnivoice_ortamini_kur(
                    ana_python=py_exe,
                    ilerleme_fn=self.ilerleme_sinyali.emit,
                    log_fn=self.log_sinyali.emit,
                    iptal_kontrol_fn=lambda: self._durdur_istegi,
                )
                self.tamamlandi_sinyali.emit(basarili_ov, mesaj_ov)
                return

            if self.gorev_tipi == "torch_cu121":
                self.ilerleme_sinyali.emit(20, tr("wizard.pytorch_cuda_2_5_1"))
                self.log_sinyali.emit(tr("wizard.cakisan_torchvision_kaldirilip_torch_2"))
                subprocess.call(
                    [py_exe, "-m", "pip", "uninstall", "-y", "torchvision"],
                    creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
                )
                self._komut_calistir([
                    py_exe, "-m", "pip", "install",
                    "torch==2.5.1+cu121", "torchaudio==2.5.1+cu121",
                    "--index-url", "https://download.pytorch.org/whl/cu121"
                ])
                self.ilerleme_sinyali.emit(100, tr("wizard.pytorch_torchaudio_cuda_hazir"))
                self.tamamlandi_sinyali.emit(True, tr("wizard.pytorch_2_5_1_cu121"))
                return

            if self.gorev_tipi == "torchaudio_cu121":
                import torch
                t_ver = torch.__version__.split("+")[0]
                cuda_ek = "+cu121" if "+cu121" in torch.__version__ else ""
                paket = f"torchaudio=={t_ver}{cuda_ek}"
                self.ilerleme_sinyali.emit(30, f"{paket} kuruluyor...")
                self.log_sinyali.emit(tr("wizard.mevcut_pytorch_korunarak_kuruluyor", paket=paket))
                komut = [py_exe, "-m", "pip", "install", paket, "--no-deps"]
                if cuda_ek:
                    komut += ["--index-url", "https://download.pytorch.org/whl/cu121"]
                self._komut_calistir(komut)
                self.ilerleme_sinyali.emit(100, tr("wizard.torchaudio_hazir"))
                self.tamamlandi_sinyali.emit(True, tr("wizard.basariyla_kuruldu", paket=paket))
                return

            if self.gorev_tipi == "pip" and self.pip_paketler:
                paket_metni = ", ".join(self.pip_paketler)
                self.ilerleme_sinyali.emit(25, tr("wizard.paketler_kuruluyor", paket_metni=paket_metni))
                self.log_sinyali.emit(tr("wizard.pip_ile_kuruluyor", paket_metni=paket_metni))
                pip_komut = [py_exe, "-m", "pip", "install", *self.pip_paketler]
                if shutil.which("nvidia-smi"):
                    pip_komut += ["--extra-index-url", "https://download.pytorch.org/whl/cu121"]
                self._komut_calistir(pip_komut)

                if shutil.which("nvidia-smi"):
                    _cuda_test = subprocess.run(
                        [py_exe, "-c", "import sys, torch; sys.exit(0 if torch.cuda.is_available() else 1)"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    if _cuda_test.returncode != 0:
                        self.log_sinyali.emit(tr("wizard.cuda_pytorch_kilidi_korunuyor_torch"))
                        self._komut_calistir([
                            py_exe, "-m", "pip", "install",
                            "torch==2.5.1+cu121", "torchaudio==2.5.1+cu121",
                            "--no-deps", "--force-reinstall",
                            "--index-url", "https://download.pytorch.org/whl/cu121"
                        ])

                self.ilerleme_sinyali.emit(100, tr("wizard.paket_kurulumu_tamamlandi"))
                self.tamamlandi_sinyali.emit(True, tr("wizard.kurulum_basariyla_tamamlandi", paket_metni=paket_metni))
                return

            if self.gorev_tipi == "ffmpeg":
                self.ilerleme_sinyali.emit(30, tr("wizard.ffmpeg_winget_uzerinden_kontrol_ediliyor"))
                self.log_sinyali.emit(tr("wizard.windows_paket_yoneticisi_winget_ile"))
                subprocess.call(
                    [
                        "winget", "install", "--id=Gyan.FFmpeg", "-e",
                        "--accept-source-agreements", "--accept-package-agreements"
                    ],
                    creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
                )
                self.ilerleme_sinyali.emit(100, tr("wizard.ffmpeg_islemi_tamamlandi"))
                self.tamamlandi_sinyali.emit(
                    True,
                    tr("wizard.ffmpeg_kurulum_komutu_tamamlandi_etkili")
                )
                return

            if self.gorev_tipi in ("model_indir", "ref_temizle"):
                repo = str(self.hf_repo_id or "").strip()
                self.ilerleme_sinyali.emit(25, tr("wizard.referans_sesler_24khz_dsp_on"))
                temizlenen_sayisi = 0
                eksik_yerlesik_sesler: List[str] = []

                for ses_kaydi in self.config_manager.voice_pool:
                    if self._durdur_istegi:
                        raise RuntimeError(tr("wizard.islem_kullanici_tarafindan_durduruldu"))
                    yol = self.config_manager.resolve_voice_path(ses_kaydi["id"])
                    if yol.exists() and yol.stat().st_size > 1000:
                        referans_sesi_on_temizle(yol)
                        temizlenen_sayisi += 1
                        self.log_sinyali.emit(tr("wizard.on_temizlendi", name=yol.name))
                    elif ses_kaydi.get("yerlesik", False):
                        eksik_yerlesik_sesler.append(ses_kaydi.get("dosya", ses_kaydi["id"]))

                if eksik_yerlesik_sesler:
                    self.log_sinyali.emit(
                        tr("wizard.not_yerlesik_ses_dosyasi_dizinde", eksik_yerlesik_sesler_count=len(eksik_yerlesik_sesler), v1=', '.join(eksik_yerlesik_sesler[:4]))
                    )

                # Yalnızca açıkça bir HuggingFace repo kimliği verilmişse model indirme/doğrulama yap!
                if repo and "/" in repo and not repo.startswith("tts_models"):
                    self.ilerleme_sinyali.emit(60, tr("wizard.huggingface_modeli_indiriliyor_dogrulani", repo=repo))
                    self.log_sinyali.emit(tr("wizard.model_dosyalari_kontrol_ediliyor", repo=repo))
                    import huggingface_hub.file_download
                    # Windows Administrator hesaplarında bozuk symlink ([Errno 22] Invalid argument) oluşmasını önler
                    huggingface_hub.file_download.are_symlinks_supported = lambda *a, **kw: False
                    from huggingface_hub import snapshot_download
                    try:
                        yerel_yol = snapshot_download(repo_id=repo)
                        cfg_dosya = Path(yerel_yol) / "config.json"
                        # Dosyanın gerçekten okunabildiğini (bozuk symlink olmadığını) doğrula
                        with open(cfg_dosya, "rb") as f_kontrol:
                            if len(f_kontrol.read(16)) == 0:
                                raise OSError("config.json boş")
                    except OSError as os_err:
                        self.log_sinyali.emit(tr("wizard.bozuk_model_onbellegi_algilandi_temizlen", os_err=os_err))
                        hf_kok = Path.home() / ".cache" / "huggingface" / "hub" / f"models--{repo.replace('/', '--')}"
                        if hf_kok.exists():
                            shutil.rmtree(hf_kok, ignore_errors=True)
                        yerel_yol = snapshot_download(repo_id=repo, force_download=True)

                    self.log_sinyali.emit(tr("wizard.model_cevrimdisi_kullanima_hazir", yerel_yol=yerel_yol))
                    self.ilerleme_sinyali.emit(100, tr("wizard.model_ve_referans_sesler_hazir"))
                    self.tamamlandi_sinyali.emit(
                        True,
                        tr("wizard.modeli_ve_referans_ses_onbellegi", repo=repo, temizlenen_sayisi=temizlenen_sayisi),
                    )
                else:
                    self.ilerleme_sinyali.emit(100, tr("wizard.referans_ses_on_temizligi_tamamlandi"))
                    self.tamamlandi_sinyali.emit(
                        True,
                        tr("wizard.toplam_referans_ses_dosyasi_24khz", temizlenen_sayisi=temizlenen_sayisi),
                    )
                return

        except Exception as e:
            self.log_sinyali.emit(tr("wizard.islem_durduruldu_hata", e=e))
            self.tamamlandi_sinyali.emit(False, str(e))


# ==============================================================================
# 4. KURULUM, MODEL SEÇİMİ VE MODÜL YÖNETİM DİYALOĞU (AYDINLIK / KOYU TEMA UYUMLU)
# ==============================================================================
class SetupWizardDialog(QDialog):
    def __init__(self, config_manager: ConfigManager, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.ana_pencere = parent
        self.worker: Optional[TekilKurulumWorker] = None

        bind_window_title(self, "wizard.muallimun_studyo_ses_modelleri_rehberi")
        self.setMinimumSize(980, 600)
        self.resize(1100, 640)

        self._init_gpu_bilgi = gpu_vram_durumu_getir()
        self._arayuzu_olustur()
        self._tema_stili_uygula()
        self.sistem_durumunu_yenile()
        self._init_gpu_bilgi = None

    def _tema_stili_uygula(self) -> None:
        tema = self.config_manager.user_settings.get("tema_modu", "koyu")
        if tema == "aydinlik":
            self.setStyleSheet("""
                QDialog { background-color: #f8fafc; color: #0f172a; font-family: 'Segoe UI'; font-size: 9.5pt; }
                QToolTip { background-color: #ffffff; color: #0f172a; border: 1px solid #0284c7; padding: 5px; border-radius: 4px; }
                QTabWidget::pane { border: 1px solid #cbd5e1; border-radius: 8px; background-color: #ffffff; }
                QTabBar::tab {
                    background-color: #e2e8f0; color: #475569; border: 1px solid #cbd5e1;
                    padding: 8px 16px; margin-right: 4px; border-top-left-radius: 7px; border-top-right-radius: 7px; font-weight: bold;
                }
                QTabBar::tab:selected { background-color: #ffffff; color: #0284c7; border-top: 2px solid #0284c7; }
                QFrame#modelKart { background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; }
                QFrame#modelKartOnerilen { background-color: #ecfdf5; border: 2px solid #10b981; border-radius: 8px; }
                QLabel, QRadioButton { background-color: transparent; color: #0f172a; }
                QRadioButton { spacing: 8px; font-weight: bold; font-size: 10pt; color: #0369a1; }
                QRadioButton::indicator { width: 18px; height: 18px; border-radius: 10px; border: 2px solid #0284c7; background-color: #ffffff; }
                QRadioButton::indicator:checked { background-color: #10b981; border: 3px solid #0284c7; }
                QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 6px; padding: 6px 12px; font-weight: bold; }
                QPushButton:hover { background-color: #0369a1; }
                QPushButton:disabled { background-color: #cbd5e1; color: #64748b; }
                QTableWidget { background-color: #ffffff; color: #0f172a; gridline-color: #e2e8f0; border: 1px solid #cbd5e1; border-radius: 6px; }
                QHeaderView::section { background-color: #f1f5f9; color: #0369a1; padding: 6px; border: 1px solid #cbd5e1; font-weight: bold; }
                QTextEdit { background-color: #0f172a; color: #a7f3d0; border: 1px solid #cbd5e1; border-radius: 6px; font-family: Consolas, monospace; font-size: 9pt; }
                QProgressBar { border: 1px solid #cbd5e1; border-radius: 5px; text-align: center; background-color: #e2e8f0; color: #0f172a; font-weight: bold; }
                QProgressBar::chunk { background-color: #10b981; border-radius: 4px; }
            """)
        else:
            self.setStyleSheet("""
                QDialog { background-color: #0b0f19; color: #f8fafc; font-family: 'Segoe UI'; font-size: 9.5pt; }
                QToolTip { background-color: #0f172a; color: #f8fafc; border: 1px solid #38bdf8; padding: 5px; border-radius: 4px; }
                QTabWidget::pane { border: 1px solid #1e293b; border-radius: 8px; background-color: #0f172a; }
                QTabBar::tab {
                    background-color: #111827; color: #94a3b8; border: 1px solid #1e293b;
                    padding: 8px 16px; margin-right: 4px; border-top-left-radius: 7px; border-top-right-radius: 7px; font-weight: bold;
                }
                QTabBar::tab:selected { background-color: #0f172a; color: #38bdf8; border-top: 2px solid #0ea5e9; }
                QFrame#modelKart { background-color: #111827; border: 1px solid #1e293b; border-radius: 8px; }
                QFrame#modelKartOnerilen { background-color: #0c192c; border: 2px solid #10b981; border-radius: 8px; }
                QLabel, QRadioButton { background-color: transparent; color: #e2e8f0; }
                QRadioButton { spacing: 8px; font-weight: bold; font-size: 10pt; color: #38bdf8; }
                QRadioButton::indicator { width: 18px; height: 18px; border-radius: 10px; border: 2px solid #38bdf8; background-color: #090d16; }
                QRadioButton::indicator:checked { background-color: #10b981; border: 3px solid #38bdf8; }
                QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 6px; padding: 6px 12px; font-weight: bold; }
                QPushButton:hover { background-color: #0369a1; }
                QPushButton:disabled { background-color: #334155; color: #94a3b8; }
                QTableWidget { background-color: #090d16; color: #f8fafc; gridline-color: #1e293b; border: 1px solid #1e293b; border-radius: 6px; }
                QHeaderView::section { background-color: #111827; color: #38bdf8; padding: 6px; border: 1px solid #1e293b; font-weight: bold; }
                QTextEdit { background-color: #020617; color: #a7f3d0; border: 1px solid #1e293b; border-radius: 6px; font-family: Consolas, monospace; font-size: 9pt; }
                QProgressBar { border: 1px solid #334155; border-radius: 5px; text-align: center; background-color: #090d16; color: white; font-weight: bold; }
                QProgressBar::chunk { background-color: #10b981; border-radius: 4px; }
            """)

    def _arayuzu_olustur(self) -> None:
        ana_layout = QVBoxLayout(self)
        ana_layout.setContentsMargins(12, 10, 12, 10)
        ana_layout.setSpacing(8)

        ust_bar = QHBoxLayout()
        self.lbl_gpu = QLabel(tr("wizard.gpu_kontrol_ediliyor"))
        bind_tooltip(self.lbl_gpu, "wizard.bilgisayarinizdaki_aktif_grafik_islemci")
        self.lbl_gpu.setStyleSheet("color: #10b981; font-weight: bold; font-size: 9.5pt;")

        self.lbl_onerilen_bilgi = QLabel("")
        bind_tooltip(self.lbl_onerilen_bilgi, "wizard.donanim_gucunuze_ve_bos_vram")
        self.lbl_onerilen_bilgi.setStyleSheet(
            "background-color: #1e293b; color: #38bdf8; padding: 4px 10px; border-radius: 5px; font-weight: bold; font-size: 9pt;"
        )
        ust_bar.addWidget(self.lbl_gpu)
        ust_bar.addStretch()
        ust_bar.addWidget(self.lbl_onerilen_bilgi)
        ana_layout.addLayout(ust_bar)

        self.lbl_nvidia_banner = QLabel('')
        self.lbl_nvidia_banner.setWordWrap(True)
        self.lbl_nvidia_banner.setStyleSheet(
            'background-color: #0f172a; color: #34d399; border: 1px solid #059669; '
            'border-radius: 6px; padding: 6px 10px; font-size: 8.8pt; font-weight: bold;'
        )
        ana_layout.addWidget(self.lbl_nvidia_banner)

        self.tabs = QTabWidget()
        add_tab(self.tabs, self._sekme_1_model_secim_merkezi(), "wizard.1_ses_modelleri_secimi_rehberi")
        self.tabs.setTabToolTip(
            0, tr("wizard.onerilen_spark_tts_klonlama_motoru")
        )
        add_tab(self.tabs, self._sekme_2_kutuphane_tikla_kur(), "wizard.2_modul_kutuphane_durumu_tikla")
        self.tabs.setTabToolTip(
            1, tr("wizard.eksik_veya_onarilmasi_gereken_python")
        )
        add_tab(self.tabs, self._sekme_3_referans_ses_denetimi(), "wizard.3_8_studyo_referans_sesi")
        self.tabs.setTabToolTip(
            2, tr("wizard.8_studyo_referans_sesinin_varligini")
        )
        ana_layout.addWidget(self.tabs, stretch=1)

        prog_bar_layout = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(24)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        prog_bar_layout.addWidget(self.progress_bar, stretch=1)

        self.btn_islem_durdur = bind_text(QPushButton(), "wizard.islemi_durdur")
        self.btn_islem_durdur.setFixedHeight(24)
        self.btn_islem_durdur.setEnabled(False)
        self.btn_islem_durdur.setStyleSheet('QPushButton { background-color: #dc2626; color: white; border: none; padding: 2px 12px; font-weight: bold; } QPushButton:disabled { background-color: #475569; color: #94a3b8; }')
        self.btn_islem_durdur.clicked.connect(self._aktif_islemi_durdur)
        prog_bar_layout.addWidget(self.btn_islem_durdur)
        ana_layout.addLayout(prog_bar_layout)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setFixedHeight(78)
        bind_placeholder(self.txt_log, "wizard.kurulum_ve_model_dogrulama_ciktilari")
        ana_layout.addWidget(self.txt_log)

        btn_layout = QHBoxLayout()
        self.btn_yenile = bind_text(QPushButton(), "wizard.tum_durumlari_yenile")
        self.btn_yenile.clicked.connect(self.sistem_durumunu_yenile)

        _ak_dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().upper()
        self.btn_varsayilan_spark = bind_text(QPushButton(), "phase3.btn_set_best_for_lang", lang=_ak_dil)
        self.btn_varsayilan_spark.setStyleSheet("background-color: #0284c7; color: white; padding: 7px 14px; font-weight: bold;")
        self.btn_varsayilan_spark.clicked.connect(self._spark_varsayilan_sec)

        self.btn_kapat = bind_text(QPushButton(), "wizard.secimi_kaydet_ve_studyoya_don")
        self.btn_kapat.setStyleSheet("background-color: #059669; padding: 7px 18px;")
        self.btn_kapat.clicked.connect(self._kaydet_ve_kapat)

        btn_layout.addWidget(self.btn_yenile)
        btn_layout.addWidget(self.btn_varsayilan_spark)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_kapat)
        ana_layout.addLayout(btn_layout)

    def _spark_varsayilan_sec(self) -> None:
        from core.language_phonetics import dil_icin_en_uygun_motor_oner
        aktif_dil = str(self.config_manager.user_settings.get("sentez_dili", "ar")).strip().lower()
        gpu_var = bool(gpu_vram_durumu_getir().get("aktif", False))
        if not gpu_var:
            if aktif_dil == "fa" and model_yerelde_hazir_mi("MMS_TTS_FA"):
                hedef_kod = "MMS_TTS_FA"
            elif aktif_dil in ("en", "es", "fr") and model_yerelde_hazir_mi("KOKORO_82M"):
                hedef_kod = "KOKORO_82M"
            else:
                hedef_kod = "FAST_DIRECT_TTS"
        else:
            hedef_kod = dil_icin_en_uygun_motor_oner(aktif_dil, "")
        secilen_baslik = hedef_kod
        for btn in self.model_radio_grup.buttons():
            if btn.property("model_kodu") == hedef_kod:
                btn.setChecked(True)
                secilen_baslik = btn.text()
                break
        self.config_manager.user_settings["aktif_motor_tercihi"] = hedef_kod
        self.config_manager.save_user_settings()
        self.txt_log.append(tr("phase3.log_best_engine_selected", lang=aktif_dil.upper(), engine=secilen_baslik))

    def _sekme_1_model_secim_merkezi(self) -> QWidget:
        sayfa = QWidget()
        dis_layout = QVBoxLayout(sayfa)
        dis_layout.setContentsMargins(10, 6, 10, 6)
        dis_layout.setSpacing(6)

        aciklama = bind_text(QLabel(), "wizard.studyo_seslendirme_motoru_rehberi_en")
        aciklama.setWordWrap(True)
        dis_layout.addWidget(aciklama)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_icerik = QWidget()
        kart_layout = QVBoxLayout(scroll_icerik)
        kart_layout.setContentsMargins(2, 2, 6, 2)
        kart_layout.setSpacing(8)

        self.model_radio_grup = QButtonGroup(self)
        self._model_kart_etiketleri: Dict[str, Dict[str, Any]] = {}
        aktif_motor = self.config_manager.user_settings.get("aktif_motor_tercihi", "SPARK_ARABIC")
        if aktif_motor not in GLOBAL_ENGINE_IDS:
            aktif_motor = "SPARK_ARABIC"

        gpu_bilgi = getattr(self, '_init_gpu_bilgi', None) or gpu_vram_durumu_getir()

        for idx, m in enumerate(GLOBAL_MODEL_SPECS):
            kart = QFrame()
            from core.language_phonetics import dil_icin_en_uygun_motor_oner as _oner_m
            _onerilen_kod = _oner_m(str(self.config_manager.user_settings.get("sentez_dili", "ar")), "")
            kart.setObjectName("modelKartOnerilen" if m["kod"] == _onerilen_kod else "modelKart")
            bind_tooltip(kart, m["tooltip_key"])
            k_v = QVBoxLayout(kart)
            k_v.setContentsMargins(12, 8, 12, 8)
            k_v.setSpacing(4)

            ust_satir = QHBoxLayout()
            ust_satir.setSpacing(8)

            rb = bind_text(QRadioButton(), m["title_key"])
            rb.setCursor(Qt.PointingHandCursor)
            rb.setProperty("model_kodu", m["kod"])
            bind_tooltip(rb, m["tooltip_key"])
            if m["kod"] == aktif_motor:
                rb.setChecked(True)
            self.model_radio_grup.addButton(rb, idx)
            ust_satir.addWidget(rb, stretch=1)

            hazir_mi = model_yerelde_hazir_mi(m["kod"])
            lbl_durum = bind_text(QLabel(), "phase3.status_installed" if hazir_mi else "phase3.status_not_installed")
            lbl_durum.setStyleSheet(
                f"color: {'#10b981' if hazir_mi else '#f59e0b'}; font-size: 8.2pt; font-weight: bold; padding: 0 4px;"
            )
            ust_satir.addWidget(lbl_durum)

            btn_model_kur = bind_text(
                QPushButton(),
                "phase3.btn_reverify_model" if hazir_mi else "phase3.btn_install_model",
            )
            btn_model_kur.setFixedHeight(26)
            btn_model_kur.setMinimumWidth(126)
            btn_model_kur.clicked.connect(lambda checked=False, model_bilgi=m: self._secili_modeli_kur(model_bilgi))
            ust_satir.addWidget(btn_model_kur)
            k_v.addLayout(ust_satir)

            rozet_satir = QHBoxLayout()
            rozet_satir.setContentsMargins(24, 0, 0, 0)
            rozet_satir.setSpacing(6)

            lbl_rozet = bind_text(QLabel(), m["badge_key"])
            lbl_rozet.setStyleSheet(
                f"background-color: {m['badge_color']}; color: #ffffff; padding: 2px 8px; "
                "border-radius: 4px; font-size: 7.8pt; font-weight: bold;"
            )
            rozet_satir.addWidget(lbl_rozet)

            hw_key, hw_renk = donanim_uyumluluk_rozeti(m, gpu_bilgi)
            lbl_hw = bind_text(QLabel(), hw_key)
            lbl_hw.setStyleSheet(
                f"background-color: #1e293b; color: {hw_renk}; border: 1px solid {hw_renk}; "
                "padding: 2px 7px; border-radius: 4px; font-size: 7.8pt; font-weight: bold;"
            )
            rozet_satir.addWidget(lbl_hw)
            if m.get("license_key"):
                _l_col = m.get("license_color", "#059669")
                lbl_lic = bind_text(QLabel(), m["license_key"])
                lbl_lic.setStyleSheet(
                    f"background-color: #0f172a; color: {_l_col}; border: 1px solid {_l_col}; "
                    "padding: 2px 7px; border-radius: 4px; font-size: 7.6pt; font-weight: bold;"
                )
                rozet_satir.addWidget(lbl_lic)
            rozet_satir.addStretch()
            k_v.addLayout(rozet_satir)

            orta_satir = QHBoxLayout()
            orta_satir.setContentsMargins(24, 0, 0, 0)
            orta_satir.setSpacing(8)

            lbl_amac = bind_text(QLabel(), m["purpose_key"])
            lbl_amac.setWordWrap(True)
            lbl_amac.setStyleSheet("font-size: 8.6pt;")
            orta_satir.addWidget(lbl_amac, stretch=1)

            lbl_dil = QLabel(m["langs_badge"])
            lbl_dil.setStyleSheet(
                "background-color: #0f172a; color: #38bdf8; padding: 2px 7px; "
                "border-radius: 4px; font-size: 7.8pt; font-weight: bold;"
            )
            orta_satir.addWidget(lbl_dil)

            lbl_req = bind_text(QLabel(), m["req_key"])
            lbl_req.setStyleSheet(
                "background-color: #1e293b; color: #fbbf24; padding: 2px 7px; "
                "border-radius: 4px; font-size: 7.8pt; font-weight: bold;"
            )
            orta_satir.addWidget(lbl_req)
            k_v.addLayout(orta_satir)

            lbl_detay = bind_text(QLabel(), m["desc_key"])
            lbl_detay.setWordWrap(True)
            lbl_detay.setStyleSheet("font-size: 8.3pt; margin-left: 24px;")
            k_v.addWidget(lbl_detay)

            self._model_kart_etiketleri[m["kod"]] = {
                "spec": m,
                "lbl_hw": lbl_hw,
                "lbl_durum": lbl_durum,
                "btn_kur": btn_model_kur,
            }
            kart_layout.addWidget(kart)

        kart_layout.addStretch()
        scroll.setWidget(scroll_icerik)
        dis_layout.addWidget(scroll, stretch=1)
        return sayfa

    def _sekme_2_kutuphane_tikla_kur(self) -> QWidget:
        sayfa = QWidget()
        layout = QVBoxLayout(sayfa)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        ust_bilgi = QHBoxLayout()
        lbl = bind_text(QLabel(), "wizard.sisteminizdeki_tum_ses_yapay_zeka")
        lbl.setWordWrap(True)
        ust_bilgi.addWidget(lbl, stretch=1)

        btn_hepsini_dogrula = bind_text(QPushButton(), "wizard.ana_spark_tts_modelini_ve")
        btn_hepsini_dogrula.setStyleSheet("background-color: #059669; padding: 7px 14px;")
        btn_hepsini_dogrula.clicked.connect(
            lambda: self._gorev_baslat("model_indir", hf_repo_id=SPARK_HF_MODEL_ID)
        )
        ust_bilgi.addWidget(btn_hepsini_dogrula)
        layout.addLayout(ust_bilgi)

        self.tablo_moduller = QTableWidget(len(MODUL_KONTROL_LISTESI), 5)
        self.tablo_moduller.verticalHeader().setDefaultSectionSize(36)
        bind_header_labels(self.tablo_moduller, ["wizard.modul_kutuphane_adi", "wizard.durum_ve_surum", "wizard.ne_ise_yarar_kullanim_amaci", "wizard.tur", "wizard.islem"])
        self.tablo_moduller.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_moduller.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo_moduller.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tablo_moduller.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tablo_moduller.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        layout.addWidget(self.tablo_moduller, stretch=1)

        return sayfa

    def _sekme_3_referans_ses_denetimi(self) -> QWidget:
        sayfa = QWidget()
        layout = QVBoxLayout(sayfa)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        ust = QHBoxLayout()
        ust.addWidget(bind_text(QLabel(), "wizard.studyo_referans_ses_havuzu_ve"))
        ust.addStretch()
        btn_on_temizle = bind_text(QPushButton(), "wizard.tum_referans_sesleri_24khz_on")
        bind_tooltip(btn_on_temizle, "wizard.model_indirmeden_yalnizca_mevcut_referan")
        btn_on_temizle.setStyleSheet("background-color: #059669;")
        btn_on_temizle.clicked.connect(lambda: self._gorev_baslat("ref_temizle", hf_repo_id=None))
        ust.addWidget(btn_on_temizle)
        layout.addLayout(ust)

        self.tablo_ref = QTableWidget(0, 5)
        self.tablo_ref.verticalHeader().setDefaultSectionSize(44)
        self.tablo_ref.setWordWrap(False)
        bind_header_labels(self.tablo_ref, ["wizard.ses_adi_rol", "wizard.dosya_adi", "shared.durum", "wizard.referans_seste_okunan_arapca_metin", "wizard.dinle"])
        bind_status_column(self.tablo_ref, 2)
        self.tablo_ref.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablo_ref.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo_ref.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tablo_ref.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tablo_ref.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        layout.addWidget(self.tablo_ref, stretch=1)

        return sayfa

    def _modul_durumu_sorgula(self, m: Dict[str, Any]) -> tuple[bool, str]:
        """(kurulu_mu, yerelleştirilmiş durum metni). Dil-bağımsız seviye kodu
        ("ok"/"warn"/"missing") ``self._son_modul_seviyeleri`` sözlüğüne yazılır."""
        kurulu_mu, seviye, metin = self._modul_durum_kodu_sorgula(m)
        if not hasattr(self, "_son_modul_seviyeleri"):
            self._son_modul_seviyeleri = {}
        self._son_modul_seviyeleri[str(m.get("id", m.get("import_adi", "")))] = seviye
        return kurulu_mu, metin

    def _modul_durum_kodu_sorgula(self, m: Dict[str, Any]) -> tuple[bool, str, str]:
        imp = m["import_adi"]
        dist_adi = m.get("dist_adi", imp)

        if imp == "omnivoice_sidecar":
            from core.omnivoice_sidecar import omnivoice_kurulu_mu
            hazir = omnivoice_kurulu_mu()
            return (True, "ok", tr("phase3.status_installed")) if hazir else (False, "warn", tr("phase3.status_not_installed"))

        if imp == "ffmpeg_bin":
            yol = shutil.which("ffmpeg")
            return (True, "ok", tr("wizard.kurulu_path")) if yol else (False, "warn", tr("wizard.eksik_mp3_icin_gerekli"))

        if imp == "torch":
            try:
                import torch
                ver = torch.__version__
                if torch.cuda.is_available():
                    return True, "ok", tr("wizard.cuda_aktif", ver=ver)
                return False, "warn", tr("wizard.sadece_cpu", ver=ver)
            except Exception:
                return False, "missing", tr("wizard.kurulu_degil_2")

        if imp == "torchaudio":
            try:
                _ta_mod = sys.modules.get("torchaudio")
                if _ta_mod is None and importlib.util.find_spec("torchaudio") is None:
                    return False, "missing", tr("wizard.eksik")
                ver = getattr(_ta_mod, "__version__", None)
                try:
                    ver = importlib.metadata.version("torchaudio")
                    return True, "ok", tr("wizard.resmi_paket", ver=ver)
                except Exception:
                    return True, "ok", tr("wizard.dahili_melspectrogram_aktif")
            except Exception:
                return False, "missing", tr("wizard.eksik")

        try:
            _sp_m = importlib.util.find_spec(imp)
            if _sp_m is None:
                return False, "missing", tr("wizard.kurulu_degil")
            if imp == "TTS" and _sp_m.origin:
                if not (Path(_sp_m.origin).resolve().parent / "vocoder" / "configs").exists():
                    return False, "warn", tr("wizard.kurulu_degil")
            _yuklu_mod = sys.modules.get(imp)
            ver = getattr(_yuklu_mod, "__version__", None) if _yuklu_mod is not None else None
            if not ver:
                for aday_dist in (dist_adi, imp, "edge-tts", "coqui-tts", "TTS"):
                    try:
                        ver = importlib.metadata.version(aday_dist)
                        break
                    except Exception:
                        pass
            return True, "ok", tr("wizard.installed_version", ver=str(ver or tr("wizard.installed")))
        except Exception:
            return False, "missing", tr("wizard.kurulu_degil")

    def sistem_durumunu_yenile(self) -> None:
        gpu_bilgi = getattr(self, '_init_gpu_bilgi', None) or gpu_vram_durumu_getir()
        if gpu_bilgi.get("aktif"):
            self.lbl_gpu.setText(
                tr(
                    "ux19.wizard_gpu_active",
                    dev=gpu_bilgi.get("cihaz_adi", "GPU"),
                    used=f"{float(gpu_bilgi.get('kullanilan_gb', 0.0)):.2f}",
                    free=f"{float(gpu_bilgi.get('bos_gb', 0.0)):.1f}",
                    total=f"{float(gpu_bilgi.get('toplam_gb', 0.0)):.1f}",
                )
            )
        else:
            self.lbl_gpu.setText(tr("ux16.badge_cpu_mode"))
        prof_detay = gpu_bilgi.get("profil_detay", {})
        _tk_kod = str(gpu_bilgi.get("onerilen_profil", "CPU_MODU"))
        _tk_ad = tr(f"hw_tier.{_tk_kod}.title", default=prof_detay.get("ad", _tk_kod))
        bind_text(self.lbl_onerilen_bilgi, "wizard.onerilen_kademe", v1=_tk_ad)
        if hasattr(self, "lbl_nvidia_banner"):
            if gpu_bilgi.get("aktif"):
                bind_text(
                    self.lbl_nvidia_banner,
                    "phase3.nvidia_banner_active",
                    gpu=gpu_bilgi.get("cihaz_adi", "NVIDIA GPU"),
                    vram=float(gpu_bilgi.get("toplam_gb", 0.0) or 0.0),
                )
                self.lbl_nvidia_banner.setStyleSheet(
                    "background-color: #052e16; color: #34d399; border: 1px solid #10b981; "
                    "border-radius: 6px; padding: 6px 10px; font-size: 8.8pt; font-weight: bold;"
                )
            else:
                bind_text(self.lbl_nvidia_banner, "phase3.nvidia_banner_cpu")
                self.lbl_nvidia_banner.setStyleSheet(
                    "background-color: #451a03; color: #fbbf24; border: 1px solid #f59e0b; "
                    "border-radius: 6px; padding: 6px 10px; font-size: 8.8pt; font-weight: bold;"
                )
        for _mkod, _info in getattr(self, "_model_kart_etiketleri", {}).items():
            _hw_k, _hw_c = donanim_uyumluluk_rozeti(_info["spec"], gpu_bilgi)
            bind_text(_info["lbl_hw"], _hw_k)
            _info["lbl_hw"].setStyleSheet(
                f"background-color: #1e293b; color: {_hw_c}; border: 1px solid {_hw_c}; "
                "padding: 2px 7px; border-radius: 4px; font-size: 7.8pt; font-weight: bold;"
            )
            _hazir = model_yerelde_hazir_mi(_mkod)
            bind_text(_info["lbl_durum"], "phase3.status_installed" if _hazir else "phase3.status_not_installed")
            _info["lbl_durum"].setStyleSheet(
                f"color: {'#10b981' if _hazir else '#f59e0b'}; font-size: 8pt; font-weight: bold; padding: 0 4px;"
            )
            bind_text(_info["btn_kur"], "phase3.btn_reverify_model" if _hazir else "phase3.btn_install_model")

        self._son_modul_seviyeleri = {}
        for r_idx, m in enumerate(MODUL_KONTROL_LISTESI):
            kurulu_mu, durum_metni = self._modul_durumu_sorgula(m)
            zorunlu_mu = bool(m.get("zorunlu", True))

            ad_item = QTableWidgetItem(str(m["ad"]))
            ad_item.setToolTip(str(m["aciklama"]))
            self.tablo_moduller.setItem(r_idx, 0, ad_item)

            durum_item = QTableWidgetItem(durum_metni)
            # Renk kararı görünen metinden değil, dil-bağımsız seviye kodundan verilir.
            seviye = self._son_modul_seviyeleri.get(str(m.get("id", m.get("import_adi", ""))), "")
            if seviye == "ok":
                durum_item.setForeground(QColor("#10b981"))
            elif seviye == "warn":
                durum_item.setForeground(QColor("#f59e0b"))
            else:
                durum_item.setForeground(QColor("#ef4444") if zorunlu_mu else QColor("#94a3b8"))
            self.tablo_moduller.setItem(r_idx, 1, durum_item)

            aciklama_item = QTableWidgetItem(str(m["aciklama"]))
            aciklama_item.setToolTip(str(m["aciklama"]))
            self.tablo_moduller.setItem(r_idx, 2, aciklama_item)
            self.tablo_moduller.setItem(
                r_idx, 3, QTableWidgetItem(tr("wizard.required") if zorunlu_mu else tr("wizard.optional"))
            )

            btn_kur = QPushButton(tr("wizard.onar") if kurulu_mu else tr("wizard.tikla_kur"))
            btn_kur.setFixedHeight(26)
            if not kurulu_mu:
                btn_kur.setStyleSheet("background-color: #059669; color: white;")
            btn_kur.clicked.connect(lambda checked=False, modul_bilgi=m: self._tekil_modul_kur(modul_bilgi))
            self.tablo_moduller.setCellWidget(r_idx, 4, btn_kur)

        havuz = self.config_manager.voice_pool
        self.tablo_ref.setRowCount(len(havuz))
        arapca_font = profesyonel_arapca_font_olustur(15)

        for row_idx, ses in enumerate(havuz):
            yol = self.config_manager.resolve_voice_path(ses["id"])
            var_mi = yol.exists() and yol.stat().st_size > 1000
            dosya_adi_str = str(ses.get("dosya") or ses.get("dosya_adi") or yol.name)

            self.tablo_ref.setItem(row_idx, 0, QTableWidgetItem(tr(f"voice.{ses['id']}.name", default=ses.get("ad", ses["id"])) if self.config_manager.is_builtin_voice(ses["id"]) else ses.get("ad", ses["id"])))
            self.tablo_ref.setItem(row_idx, 1, QTableWidgetItem(dosya_adi_str))

            durum_item = set_status_item(QTableWidgetItem(), STATUS_EXISTING if var_mi else STATUS_MISSING)
            durum_item.setForeground(QColor("#10b981") if var_mi else QColor("#ef4444"))
            self.tablo_ref.setItem(row_idx, 2, durum_item)

            metin_item = QTableWidgetItem(ses.get("ref_metin", ""))
            metin_item.setFont(arapca_font)
            metin_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            metin_item.setToolTip(ses.get("ref_metin", ""))
            self.tablo_ref.setItem(row_idx, 3, metin_item)

            btn_dinle = bind_text(QPushButton(), "batch.dinle")
            btn_dinle.setFixedHeight(26)
            btn_dinle.setEnabled(var_mi)
            btn_dinle.clicked.connect(lambda checked=False, p=str(yol): self._ses_cal(p))
            self.tablo_ref.setCellWidget(row_idx, 4, btn_dinle)

    def _tekil_modul_kur(self, modul_bilgi: Dict[str, Any]) -> None:
        kurulu_mu, durum_metni = self._modul_durumu_sorgula(modul_bilgi)
        if getattr(sys, "frozen", False):
            if kurulu_mu:
                self.txt_log.append(tr("wizard.studyo_paketi_icinde_zaten_kurulu", ad=modul_bilgi['ad'], durum_metni=durum_metni))
                QMessageBox.information(
                    self,
                    tr("wizard.modul_hazir_ve_aktif"),
                    tr("wizard.uygulama_paketi_icinde_zaten_kurulu", ad=modul_bilgi['ad'], durum_metni=durum_metni),
                )
                return
            if modul_bilgi.get("id") == "coqui_tts":
                QMessageBox.information(
                    self,
                    tr("wizard.opsiyonel_modul_bilgilendirmesi"),
                    tr("wizard.coqui_xtts_v2_yalnizca_python"),
                )
                return

        ktip = modul_bilgi["kurulum_tipi"]
        paketler = modul_bilgi.get("pip_paketler", [])
        self._gorev_baslat(ktip, pip_paketler=paketler)

    def _secili_modeli_kur(self, model_bilgi: Dict[str, Any]) -> None:
        try:
            kod = model_bilgi["kod"]
            if kod == "SPARK_ARABIC":
                self._spark_varsayilan_sec()
                self._gorev_baslat("model_indir", hf_repo_id=model_bilgi["hf_repo"])
            elif kod == "FAST_DIRECT_TTS":
                try:
                    import edge_tts  # noqa: F401
                    for btn in self.model_radio_grup.buttons():
                        if btn.property("model_kodu") == "FAST_DIRECT_TTS":
                            btn.setChecked(True)
                            break
                    self.txt_log.append(tr("wizard.2_hizli_direkt_neural_tts_2"))
                    QMessageBox.information(self, tr("wizard.motor_hazir"), tr("wizard.2_hizli_direkt_neural_tts_3"))
                except Exception:
                    self._gorev_baslat("pip", pip_paketler=model_bilgi["pip_paketler"])
            elif kod == "XTTS_STUDIO":
                spec_tts = importlib.util.find_spec("TTS")
                paket_tam_mi = bool(
                    spec_tts
                    and spec_tts.origin
                    and (Path(spec_tts.origin).resolve().parent / "vocoder" / "configs").exists()
                )
                if paket_tam_mi:
                    for btn in self.model_radio_grup.buttons():
                        if btn.property("model_kodu") == "XTTS_STUDIO":
                            btn.setChecked(True)
                            break
                    self._gorev_baslat("xtts_indir")
                elif getattr(sys, "frozen", False):
                    self.txt_log.append(tr("ux19.xtts_missing_configs_log"))
                    QMessageBox.information(
                        self,
                        tr("wizard.opsiyonel_motor_bilgilendirmesi"),
                        tr("ux18.frozen_optional_pkg_msg"),
                    )
                else:
                    self._gorev_baslat("pip", pip_paketler=model_bilgi["pip_paketler"])
            elif kod == "OMNIVOICE_DESIGN":
                for btn in self.model_radio_grup.buttons():
                    if btn.property("model_kodu") == "OMNIVOICE_DESIGN":
                        btn.setChecked(True)
                        break
                self._gorev_baslat("omnivoice_kur")
            elif kod == "MMS_TTS_FA":
                for btn in self.model_radio_grup.buttons():
                    if btn.property("model_kodu") == "MMS_TTS_FA":
                        btn.setChecked(True)
                        break
                self._gorev_baslat("model_indir", hf_repo_id=model_bilgi["hf_repo"])
            elif kod in ("CHATTERBOX_MULTI", "KOKORO_82M"):
                if getattr(sys, "frozen", False) and not model_yerelde_hazir_mi(kod):
                    QMessageBox.information(self, tr("wizard.opsiyonel_motor_bilgilendirmesi"), tr("ux18.frozen_optional_pkg_msg"))
                    return
                if model_yerelde_hazir_mi(kod):
                    for btn in self.model_radio_grup.buttons():
                        if btn.property("model_kodu") == kod:
                            btn.setChecked(True)
                            break
                    QMessageBox.information(self, tr("wizard.motor_hazir"), tr("phase3.msg_model_ready"))
                else:
                    self._gorev_baslat("pip", pip_paketler=model_bilgi["pip_paketler"])
            else:
                self._gorev_baslat("pip", pip_paketler=model_bilgi["pip_paketler"])
        except Exception as err:
            self.txt_log.append(tr("ux19.install_start_err_log", err=err))
            QMessageBox.warning(self, tr("common.warning"), tr("ux19.install_start_err_box", err=err))

    def _gorev_baslat(
        self,
        gorev_tipi: str,
        pip_paketler: Optional[List[str]] = None,
        hf_repo_id: Optional[str] = None,
    ) -> None:
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, tr("batch.islem_suruyor"), tr("wizard.lutfen_mevcut_kurulum_isleminin_bitmesin"))
            return

        self.btn_yenile.setEnabled(False)
        self.btn_islem_durdur.setEnabled(True)
        self.txt_log.clear()
        _gorev_etiket = tr(f"ux19.task_{gorev_tipi}", default=gorev_tipi)
        self.txt_log.append(tr("wizard.islem_baslatildi", gorev_tipi=_gorev_etiket))

        self.worker = TekilKurulumWorker(
            gorev_tipi=gorev_tipi,
            config_manager=self.config_manager,
            pip_paketler=pip_paketler,
            hf_repo_id=hf_repo_id,
        )
        self.worker.ilerleme_sinyali.connect(self._ilerleme_guncelle)
        self.worker.log_sinyali.connect(self.txt_log.append)
        self.worker.tamamlandi_sinyali.connect(self._gorev_tamamlandi)
        self.worker.start()

    def _aktif_islemi_durdur(self) -> None:
        if self.worker and self.worker.isRunning():
            self.btn_islem_durdur.setEnabled(False)
            self.txt_log.append(tr("wizard.durdurma_istegi_gonderildi"))
            self.worker.durdur()

    def _ilerleme_guncelle(self, yuzde: int, mesaj: str) -> None:
        self.progress_bar.setValue(yuzde)
        self.progress_bar.setFormat(f"%p% - {mesaj}")

    def _gorev_tamamlandi(self, basarili: bool, mesaj: str) -> None:
        self.btn_yenile.setEnabled(True)
        self.btn_islem_durdur.setEnabled(False)
        self.sistem_durumunu_yenile()
        if basarili:
            QMessageBox.information(self, tr("wizard.islem_tamamlandi"), mesaj)
        else:
            self.progress_bar.setValue(0)
            bind_format(self.progress_bar, "wizard.durduruldu_uyarili")
            QMessageBox.warning(self, tr("wizard.kurulum_bilgilendirmesi"), mesaj)

    def _ses_cal(self, dosya_yolu: str) -> None:
        if self.ana_pencere and hasattr(self.ana_pencere, "ses_dosyasini_cal"):
            self.ana_pencere.ses_dosyasini_cal(dosya_yolu)
        elif sys.platform == "win32" and os.path.exists(dosya_yolu):
            try:
                import winsound
                winsound.PlaySound(dosya_yolu, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass

    def _isciyi_guvenli_durdur(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.durdur()
            if not self.worker.wait(4000):
                self.worker.wait(1000)

    def _kaydet_ve_kapat(self) -> None:
        self._isciyi_guvenli_durdur()
        secili_btn = self.model_radio_grup.checkedButton()
        if secili_btn:
            secili_kod = secili_btn.property("model_kodu")
            self.config_manager.user_settings["aktif_motor_tercihi"] = secili_kod
            self.config_manager.user_settings["acilis_varsayilan_spark_koru"] = (secili_kod == "SPARK_ARABIC")
        self.config_manager.save_user_settings()
        self.accept()

    def reject(self) -> None:
        self._isciyi_guvenli_durdur()
        super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._isciyi_guvenli_durdur()
        super().closeEvent(event)