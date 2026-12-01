# -*- coding: utf-8 -*-
# LumaVox Studio v2.0 — Isolated k2-fsa/OmniVoice (0.6B) Sidecar Subprocess Engine & Venv Manager

from __future__ import annotations

import atexit
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
OMNIVOICE_VENV_DIR = PROJECT_ROOT / ".venvs" / "omnivoice_env"
OMNIVOICE_HF_REPO = "k2-fsa/OmniVoice"

_OV_EN_FALLBACK = {'ov_creating_venv': 'Creating isolated OmniVoice runtime (.venvs/omnivoice_env)...', 'ov_log_creating_venv': '?? Creating isolated subprocess environment (inheriting CUDA PyTorch via --system-site-packages)...', 'ov_err_venv': 'Failed to create virtual environment: {detail}', 'ov_cancelled': 'Installation stopped by user.', 'ov_installing_pkg': 'Installing OmniVoice & Transformers 5.x into isolated runtime...', 'ov_log_installing_pkg': "?? Installing 'omnivoice' into isolated runtime (your main studio environment remains untouched)...", 'ov_err_pip': 'OmniVoice pip installation error:', 'ov_log_inherit_cuda': '??? Activating host CUDA PyTorch inheritance in isolated runtime...', 'ov_downloading_weights': 'Downloading / verifying k2-fsa/OmniVoice (0.6B) model weights...', 'ov_log_verifying_hf': "?? Verifying / downloading 'k2-fsa/OmniVoice' (0.6B) weights from HuggingFace...", 'ov_dl_cancelled': 'Download stopped by user.', 'ov_err_weights': 'Failed to download model weights:', 'ov_ready_100': 'OmniVoice 0.6B Voice Design Engine Ready!', 'ov_verified_ok': '? k2-fsa/OmniVoice (0.6B) isolated sidecar engine installed and verified successfully!', 'ov_starting_engine': '?? Starting OmniVoice 0.6B Voice Design Engine ({device})...'}

def _ov_tr(short_key: str, **kwargs) -> str:
    try:
        from core.i18n import tr as _host_tr
        res = _host_tr(f'phase3.{short_key}', **kwargs)
        if res and res != f'phase3.{short_key}':
            return res
    except Exception:
        pass
    tpl = _OV_EN_FALLBACK.get(short_key, short_key)
    return tpl.format(**kwargs) if kwargs else tpl

OMNIVOICE_LANGUAGE_NAMES: Dict[str, str] = {
    "ar": "Arabic",
    "en": "English",
    "tr": "Turkish",
    "es": "Spanish",
    "fa": "Persian",
    "fr": "French",
    "de": "German",
}

OMNIVOICE_ROLE_INSTRUCT_MAP: Dict[str, str] = {
    "ref_erkek_1": "male, young adult, moderate pitch",
    "ref_erkek_2": "male, middle-aged, low pitch",
    "ref_kadin_1": "female, young adult, moderate pitch",
    "ref_kadin_2": "female, middle-aged, moderate pitch",
    "ref_erkek_cocuk_1": "male, child, high pitch",
    "ref_erkek_cocuk_2": "male, teenager, moderate pitch",
    "ref_kiz_cocuk_1": "female, child, high pitch",
    "ref_kiz_cocuk_2": "female, teenager, high pitch",
}

_PRUNE_AGE_PITCH: Dict[str, Tuple[str, ...]] = {
    "child": ("very low pitch", "low pitch"),
    "teenager": ("very low pitch",),
    "elderly": ("very high pitch",),
}

VALID_AGES = ("child", "teenager", "young adult", "middle-aged", "elderly")
VALID_PITCHES = ("very low pitch", "low pitch", "moderate pitch", "high pitch", "very high pitch")
VALID_ACCENTS = (
    "american accent",
    "british accent",
    "australian accent",
    "canadian accent",
    "indian accent",
)


def omnivoice_venv_python() -> Path:
    if sys.platform == "win32":
        return OMNIVOICE_VENV_DIR / "Scripts" / "python.exe"
    return OMNIVOICE_VENV_DIR / "bin" / "python"


def omnivoice_kurulu_mu() -> bool:
    py_yol = omnivoice_venv_python()
    if not py_yol.is_file():
        return False
    site_dir = (
        OMNIVOICE_VENV_DIR / "Lib" / "site-packages"
        if sys.platform == "win32"
        else next(OMNIVOICE_VENV_DIR.glob("lib/python*/site-packages"), OMNIVOICE_VENV_DIR)
    )
    if not (site_dir / "omnivoice").exists():
        return False
    hf_cache = Path.home() / ".cache" / "huggingface" / "hub" / "models--k2-fsa--OmniVoice"
    return hf_cache.exists()


def omnivoice_instruct_olustur(
    rol_kodu: str = "ref_erkek_1",
    cinsiyet_ovr: str = "auto",
    yas_ovr: str = "auto",
    perde_ovr: str = "auto",
    fisilti_mi: bool = False,
    aksan_ovr: str = "auto",
    dil_kodu: str = "tr",
) -> str:
    rol = str(rol_kodu or "ref_erkek_1")
    baz = OMNIVOICE_ROLE_INSTRUCT_MAP.get(rol, "male, young adult, moderate pitch")
    parcalar = [p.strip() for p in baz.split(",") if p.strip()]
    mevcut_cins = parcalar[0] if len(parcalar) > 0 else "male"
    mevcut_yas = parcalar[1] if len(parcalar) > 1 else "young adult"
    mevcut_perde = parcalar[2] if len(parcalar) > 2 else "moderate pitch"

    kadin_rol_mu = ("kadin" in rol) or ("kiz" in rol)
    cins = cinsiyet_ovr if cinsiyet_ovr in ("male", "female") else ("female" if kadin_rol_mu else mevcut_cins)
    yas = yas_ovr if yas_ovr in VALID_AGES else mevcut_yas

    if perde_ovr in VALID_PITCHES:
        perde = perde_ovr
    elif yas_ovr == "child":
        perde = "high pitch"
    elif yas_ovr == "teenager":
        perde = "high pitch" if cins == "female" else "moderate pitch"
    elif yas_ovr == "elderly":
        perde = "low pitch"
    else:
        perde = mevcut_perde

    if perde in _PRUNE_AGE_PITCH.get(yas, ()):
        perde = "high pitch" if yas in ("child", "teenager") else "low pitch"

    sonuc: List[str] = [cins, yas, perde]
    if fisilti_mi:
        sonuc.append("whisper")
    if str(dil_kodu or "").lower() == "en" and aksan_ovr in VALID_ACCENTS:
        sonuc.append(aksan_ovr)
    return ", ".join(sonuc)


OMNIVOICE_ROLE_DEFAULT_SEEDS: Dict[str, int] = {
    "ref_erkek_1": 611953,
    "ref_erkek_2": 746773,
    "ref_kadin_1": 882377,
    "ref_kadin_2": 999983,
    "ref_erkek_cocuk_1": 104729,
    "ref_erkek_cocuk_2": 350377,
    "ref_kiz_cocuk_1": 224737,
    "ref_kiz_cocuk_2": 479909,
}


def omnivoice_rol_varsayilan_tohumu(rol_kodu: str = "ref_erkek_1", instruct_metni: Optional[str] = None) -> int:
    import hashlib as _hl
    rol = str(rol_kodu or "ref_erkek_1").strip().lower()
    if rol in OMNIVOICE_ROLE_DEFAULT_SEEDS:
        return OMNIVOICE_ROLE_DEFAULT_SEEDS[rol]
    temiz_inst = ", ".join(p.strip().lower() for p in str(instruct_metni or "").split(",") if p.strip())
    return int(_hl.sha256(f"{rol}|{temiz_inst}".encode("utf-8")).hexdigest()[:7], 16) % 900_000 + 100_000


def omnivoice_duygu_instruct_uyarla(
    baz_instruct: Optional[str],
    duygu_etiketi: str,
) -> Tuple[Optional[str], float, float]:
    duygu = str(duygu_etiketi or "").strip().lower()
    if not baz_instruct or not duygu:
        return baz_instruct, 2.0, 0.15

    parcalar = [p.strip().lower() for p in baz_instruct.split(",") if p.strip()]
    perde_sirasi = ["very low pitch", "low pitch", "moderate pitch", "high pitch", "very high pitch"]
    yas = next((p for p in parcalar if p in VALID_AGES), "young adult")
    mevcut_p = next((p for p in parcalar if p in perde_sirasi), "moderate pitch")
    p_idx = perde_sirasi.index(mevcut_p)

    cfg_scale = 2.0
    cls_temp = 0.15
    yeni_p = mevcut_p
    fisilti_ekle = False

    if duygu in ("excited", "angry"):
        yeni_p = perde_sirasi[min(len(perde_sirasi) - 1, p_idx + 1)]
        cfg_scale = 2.35
        cls_temp = 0.38
    elif duygu == "emphasis":
        if yas != "elderly" and p_idx < 3:
            yeni_p = perde_sirasi[p_idx + 1]
        cfg_scale = 2.30
        cls_temp = 0.25
    elif duygu == "calm":
        if yas not in ("child", "teenager") and p_idx > 1:
            yeni_p = perde_sirasi[p_idx - 1]
        cfg_scale = 1.90
        cls_temp = 0.12
    elif duygu == "serious":
        if yas not in ("child", "teenager") and p_idx > 1:
            yeni_p = perde_sirasi[p_idx - 1]
        cfg_scale = 2.20
        cls_temp = 0.08
    elif duygu == "sad":
        if yas != "child" and p_idx > 0:
            yeni_p = perde_sirasi[max(1 if yas == "teenager" else 0, p_idx - 1)]
        cfg_scale = 1.80
        cls_temp = 0.32
    elif duygu == "whisper":
        fisilti_ekle = True
        cfg_scale = 2.10
        cls_temp = 0.18

    if yeni_p in _PRUNE_AGE_PITCH.get(yas, ()):
        yeni_p = mevcut_p

    yeni_parcalar = [yeni_p if p in perde_sirasi else p for p in parcalar]
    if fisilti_ekle and "whisper" not in yeni_parcalar:
        yeni_parcalar.append("whisper")
    return ", ".join(yeni_parcalar), cfg_scale, cls_temp


def omnivoice_ortamini_kur(
    ana_python: str,
    ilerleme_fn: Optional[Callable[[int, str], None]] = None,
    log_fn: Optional[Callable[[str], None]] = None,
    iptal_kontrol_fn: Optional[Callable[[], bool]] = None,
) -> Tuple[bool, str]:
    def _log(m: str) -> None:
        if log_fn:
            log_fn(m)

    def _prog(p: int, m: str) -> None:
        if ilerleme_fn:
            ilerleme_fn(p, m)

    cflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    venv_py = omnivoice_venv_python()

    if not venv_py.is_file():
        _prog(10, "OmniVoice izole çalışma ortamı (.venvs/omnivoice_env) oluşturuluyor...")
        _log("📦 İzole alt-süreç ortamı oluşturuluyor (--system-site-packages ile CUDA PyTorch miras alınıyor)...")
        OMNIVOICE_VENV_DIR.parent.mkdir(parents=True, exist_ok=True)
        res_v = subprocess.run(
            [ana_python, "-m", "venv", "--system-site-packages", str(OMNIVOICE_VENV_DIR)],
            capture_output=True,
            text=True,
            creationflags=cflags,
        )
        if res_v.returncode != 0 or not venv_py.is_file():
            return False, f"Sanal ortam oluşturulamadı: {(res_v.stderr or res_v.stdout)[-250:]}"

    if iptal_kontrol_fn and iptal_kontrol_fn():
        return False, "Kurulum kullanıcı tarafından durduruldu."

    _prog(30, _ov_tr("ov_installing_pkg"))
    _log("📥 İzole ortama 'omnivoice' paketi kuruluyor (Ana stüdyo ortamınız etkilenmez)...")

    pip_cmd = [
        str(venv_py),
        "-m",
        "pip",
        "install",
        "--upgrade",
        "omnivoice",
        "--extra-index-url",
        "https://download.pytorch.org/whl/cu121",
    ]
    proc = subprocess.Popen(
        pip_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=cflags,
    )
    son_satirlar: List[str] = []
    if proc.stdout is not None:
        for ln in proc.stdout:
            if iptal_kontrol_fn and iptal_kontrol_fn():
                proc.terminate()
                return False, "Kurulum kullanıcı tarafından durduruldu."
            s = ln.strip()
            if s:
                son_satirlar.append(s)
                _log(f"   {s}")
    proc.wait()
    if proc.returncode != 0:
        return False, "OmniVoice pip kurulum hatası:" + chr(10) + chr(10).join(son_satirlar[-5:])

    chk_cuda = subprocess.run(
        [str(venv_py), "-c", "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)"],
        capture_output=True,
        creationflags=cflags,
    )
    chk_host_cuda = subprocess.run(
        [ana_python, "-c", "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)"],
        capture_output=True,
        creationflags=cflags,
    )
    if chk_host_cuda.returncode == 0 and chk_cuda.returncode != 0:
        _log("🛡️ İzole ortamda ana CUDA PyTorch mirası etkinleştiriliyor...")
        subprocess.call(
            [str(venv_py), "-m", "pip", "uninstall", "-y", "torch", "torchaudio", "torchvision"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=cflags,
        )

    if iptal_kontrol_fn and iptal_kontrol_fn():
        return False, "Kurulum kullanıcı tarafından durduruldu."

    _prog(65, "k2-fsa/OmniVoice (0.6B) model ağırlıkları indiriliyor...")
    _log("🌐 HuggingFace üzerinden 'k2-fsa/OmniVoice' (0.6B) ağırlıkları doğrulanıyor / indiriliyor...")
    dl_code = (
        "import os; os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING']='1'; "
        "from huggingface_hub import snapshot_download; "
        f"p = snapshot_download('{OMNIVOICE_HF_REPO}'); print('READY:', p)"
    )
    proc_dl = subprocess.Popen(
        [str(venv_py), "-c", dl_code],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=cflags,
    )
    dl_log: List[str] = []
    if proc_dl.stdout is not None:
        for ln in proc_dl.stdout:
            if iptal_kontrol_fn and iptal_kontrol_fn():
                proc_dl.terminate()
                return False, "İndirme kullanıcı tarafından durduruldu."
            s = ln.strip()
            if s:
                dl_log.append(s)
                _log(f"   {s}")
    proc_dl.wait()
    if proc_dl.returncode != 0:
        return False, "Model ağırlıkları indirilemedi:" + chr(10) + chr(10).join(dl_log[-5:])

    _prog(100, "OmniVoice 0.6B Ses Tasarım Motoru Hazır!")
    return True, "✅ k2-fsa/OmniVoice (0.6B) izole alt-süreç motoru başarıyla kuruldu ve doğrulandı!"


def _win32_bagla_olum_kilidi(proc: subprocess.Popen) -> Optional[int]:
    if sys.platform != "win32" or proc is None:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None

        class _BASIC(ctypes.Structure):
            _fields_ = [
                ("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                ("ws1", ctypes.c_size_t), ("ws2", ctypes.c_size_t), ("act", wintypes.DWORD),
                ("aff", ctypes.c_size_t), ("pri", wintypes.DWORD), ("sch", wintypes.DWORD),
            ]

        class _EXT(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _BASIC), ("io", ctypes.c_uint64 * 6),
                ("m1", ctypes.c_size_t), ("m2", ctypes.c_size_t), ("p1", ctypes.c_size_t), ("p2", ctypes.c_size_t),
            ]

        info = _EXT()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            return None
        if not k32.AssignProcessToJobObject(job, int(proc._handle)):
            k32.CloseHandle(job)
            return None
        return int(job)
    except Exception:
        return None


class OmniVoiceSidecarManager:
    def __init__(self, log_fn: Optional[Callable[[str], None]] = None) -> None:
        from collections import deque
        import queue
        self.log_fn = log_fn
        self._proc: Optional[subprocess.Popen] = None
        self._job_handle: Optional[int] = None
        self._lock = threading.RLock()
        self._stdout_q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stderr_halka: "deque[str]" = deque(maxlen=40)
        self.device: str = "cuda"
        atexit.register(self.durdur)

    def _log(self, m: str) -> None:
        if self.log_fn:
            self.log_fn(m)

    def calisiyor_mu(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _boru_okuyuculari_baslat(self, proc: subprocess.Popen) -> None:
        import queue
        while not self._stdout_q.empty():
            try:
                self._stdout_q.get_nowait()
            except queue.Empty:
                break
        self._stderr_halka.clear()

        def _stderr_tuket() -> None:
            if proc.stderr is not None:
                try:
                    for ln in iter(proc.stderr.readline, ""):
                        if ln.strip():
                            self._stderr_halka.append(ln.rstrip())
                except Exception:
                    pass

        def _stdout_tuket() -> None:
            if proc.stdout is not None:
                try:
                    for ln in iter(proc.stdout.readline, ""):
                        self._stdout_q.put(ln)
                except Exception:
                    pass
            self._stdout_q.put(None)

        threading.Thread(target=_stderr_tuket, name="OmniVoiceStderrDrain", daemon=True).start()
        threading.Thread(target=_stdout_tuket, name="OmniVoiceStdoutRead", daemon=True).start()

    def _son_stderr_ozeti(self) -> str:
        return " | ".join(list(self._stderr_halka)[-6:]).strip()

    def baslat(self, device: str = "cuda") -> Tuple[bool, str]:
        import queue
        with self._lock:
            self.device = device
            if self.calisiyor_mu():
                return True, "Hazır"
            self.durdur()
            venv_py = omnivoice_venv_python()
            if not venv_py.is_file():
                return False, "OmniVoice 0.6B henüz kurulu değil. Lütfen 'Modeller & Kurulum' ekranından indirin."

            self._log(f"🎨 OmniVoice 0.6B Ses Tasarım Motoru ({device.upper()}) başlatılıyor...")
            env = dict(os.environ, PYTHONIOENCODING="utf-8", HF_HUB_DISABLE_SYMLINKS_WARNING="1", TRANSFORMERS_NO_TORCHVISION="1")
            cflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            self._proc = subprocess.Popen(
                [str(venv_py), "-u", str((PROJECT_ROOT / "core" / "omnivoice_sidecar.py") if getattr(sys, "frozen", False) else Path(__file__).resolve()), "--worker", "--device", device],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", bufsize=1, env=env, creationflags=cflags,
            )
            self._job_handle = _win32_bagla_olum_kilidi(self._proc)
            self._boru_okuyuculari_baslat(self._proc)

            bitis_ani = time.monotonic() + 180.0
            while time.monotonic() < bitis_ani:
                if self._proc.poll() is not None:
                    err_txt = self._son_stderr_ozeti()
                    self.durdur()
                    return False, f"OmniVoice alt-süreci başlatılamadı: {err_txt or 'Alt-süreç kapandı'}"
                try:
                    satir = self._stdout_q.get(timeout=0.25)
                except queue.Empty:
                    continue
                if satir is None:
                    err_txt = self._son_stderr_ozeti()
                    self.durdur()
                    return False, f"OmniVoice alt-süreci beklenmedik şekilde kapandı: {err_txt}"
                s = satir.strip()
                if s.startswith("{") and s.endswith("}"):
                    try:
                        veri = json.loads(s)
                        if veri.get("ready"):
                            self._log(f"✅ OmniVoice 0.6B Hazır! ({veri.get('device', device)})")
                            return True, "Hazır"
                        if veri.get("error"):
                            self.durdur()
                            return False, str(veri["error"])
                    except Exception:
                        pass
            self.durdur()
            return False, "OmniVoice yükleme zaman aşımı (180 sn)."

    def durdur(self) -> None:
        with self._lock:
            proc, self._proc = self._proc, None
            job, self._job_handle = self._job_handle, None
            if proc is not None:
                try:
                    if proc.poll() is None and proc.stdin is not None:
                        try:
                            proc.stdin.write(json.dumps({"cmd": "shutdown"}) + chr(10))
                            proc.stdin.flush()
                            proc.stdin.close()
                        except Exception:
                            pass
                        try:
                            proc.wait(timeout=1.5)
                        except subprocess.TimeoutExpired:
                            try:
                                proc.terminate()
                                proc.wait(timeout=1.0)
                            except Exception:
                                pass
                    if proc.poll() is None:
                        try:
                            proc.kill()
                        except Exception:
                            pass
                        try:
                            proc.wait(timeout=3.0)
                        except Exception:
                            pass
                finally:
                    for p in (proc.stdin, proc.stdout, proc.stderr):
                        if p is not None:
                            try:
                                p.close()
                            except Exception:
                                pass
            if job is not None and sys.platform == "win32":
                try:
                    import ctypes
                    ctypes.windll.kernel32.CloseHandle(int(job))
                except Exception:
                    pass

    def sentezle_float_wav(
        self,
        metin: str,
        dil_kodu: str = "tr",
        instruct: Optional[str] = None,
        ref_audio: Optional[str] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        num_step: int = 32,
        guidance_scale: float = 2.0,
        class_temperature: float = 0.0,
        position_temperature: float = 5.0,
        seed: Optional[int] = None,
        seed_locked: bool = False,
        postprocess_output: bool = True,
        iptal_kontrol_fn: Optional[Callable[[], bool]] = None,
    ) -> Tuple[Optional[str], int, str]:
        import math
        import queue

        with self._lock:
            ok, msg = self.baslat(self.device)
            if not ok or self._proc is None or self._proc.stdin is None:
                return None, 24000, msg

            while not self._stdout_q.empty():
                try:
                    self._stdout_q.get_nowait()
                except queue.Empty:
                    break

            temiz_mtn = str(metin or "").strip()
            g_sc = float(guidance_scale) if math.isfinite(float(guidance_scale)) else 2.0
            g_sc = max(0.5, min(4.5, g_sc))

            cikti_gecici = Path(tempfile.gettempdir()) / f"_lv_omnivoice_{uuid.uuid4().hex[:10]}.wav"
            istek = {
                "cmd": "synthesize",
                "text": temiz_mtn,
                "language": str(dil_kodu or "tr").strip().lower(),
                "instruct": instruct if (instruct and not ref_audio) else None,
                "ref_audio": ref_audio if (ref_audio and os.path.exists(ref_audio)) else None,
                "ref_text": ref_text if (ref_audio and ref_text) else None,
                "speed": max(0.45, min(1.40, float(speed))),
                "num_step": max(8, min(64, int(num_step or 32))),
                "guidance_scale": g_sc,
                "class_temperature": max(0.0, min(0.50, float(class_temperature))),
                "position_temperature": max(0.0, min(8.0, float(position_temperature))),
                "seed": int(seed) if seed is not None else None,
                "seed_locked": bool(seed_locked),
                "postprocess_output": bool(postprocess_output),
                "out_wav": str(cikti_gecici),
            }

            try:
                self._proc.stdin.write(json.dumps(istek, ensure_ascii=False) + chr(10))
                self._proc.stdin.flush()
            except Exception as e:
                self.durdur()
                return None, 24000, f"OmniVoice iletişim hatası: {e}"

            zaman_asimi = max(120.0, min(420.0, 90.0 + len(temiz_mtn) * 0.45))
            bitis_ani = time.monotonic() + zaman_asimi
            sonuc_kutusu: Dict[str, Any] = {}

            while time.monotonic() < bitis_ani:
                if iptal_kontrol_fn and iptal_kontrol_fn():
                    self.durdur()
                    cikti_gecici.unlink(missing_ok=True)
                    return None, 24000, "İşlem kullanıcı tarafından durduruldu."
                try:
                    ln = self._stdout_q.get(timeout=0.15)
                except queue.Empty:
                    if not self.calisiyor_mu():
                        sonuc_kutusu["error"] = f"OmniVoice alt-süreci kapandı: {self._son_stderr_ozeti()}"
                        break
                    continue
                if ln is None:
                    sonuc_kutusu["error"] = f"OmniVoice alt-süreci beklenmedik şekilde kapandı: {self._son_stderr_ozeti()}"
                    break
                s = ln.strip()
                if s.startswith("{") and s.endswith("}"):
                    try:
                        sonuc_kutusu.update(json.loads(s))
                        break
                    except Exception as ex:
                        sonuc_kutusu["error"] = str(ex)
                        break
            else:
                self.durdur()
                cikti_gecici.unlink(missing_ok=True)
                return None, 24000, f"OmniVoice sentez zaman aşımı ({int(zaman_asimi)} sn)."

            if sonuc_kutusu.get("ok") and cikti_gecici.exists():
                return str(cikti_gecici), int(sonuc_kutusu.get("sr", 24000)), ""
            cikti_gecici.unlink(missing_ok=True)
            return None, 24000, str(sonuc_kutusu.get("error") or "OmniVoice ses üretemedi.")

def _worker_main(hedef_cihaz: str = "cuda") -> int:
    import builtins
    import contextlib
    import importlib.metadata as _im
    import importlib.util as _iu
    import inspect
    import traceback
    import types

    gercek_stdout = sys.stdout
    sys.stdout = sys.stderr

    def _yanit_gonder(veri: Dict[str, Any]) -> None:
        gercek_stdout.write(json.dumps(veri, ensure_ascii=False) + chr(10))
        gercek_stdout.flush()

    def _hata_zinciri_metni(exc: BaseException) -> str:
        parcalar = [f"{type(exc).__name__}: {exc}"]
        alt = exc.__cause__ or exc.__context__
        sayac = 0
        while alt is not None and sayac < 3:
            parcalar.append(f"[Alt Neden -> {type(alt).__name__}: {alt}]")
            alt = alt.__cause__ or alt.__context__
            sayac += 1
        tb_kisa = " | ".join(
            f"{Path(fr.filename).name}:{fr.lineno}" for fr in traceback.extract_tb(exc.__traceback__)[-3:]
        )
        return " ".join(parcalar) + (f" ({tb_kisa})" if tb_kisa else "")

    # 0) Uyumsuz torchvision / torchcodec ikili paketlerinin yüklenmesini engelle
    _ENGEL_MODULLER = ("torchvision", "torchcodec", "av")
    for _m_ad in list(sys.modules.keys()):
        if _m_ad in _ENGEL_MODULLER or _m_ad.startswith(("torchvision.", "torchcodec.")):
            sys.modules.pop(_m_ad, None)

    _orig_find_spec = _iu.find_spec

    def _sidecar_guvenli_find_spec(name: str, package: Optional[str] = None):
        if name in _ENGEL_MODULLER or name.startswith(("torchvision.", "torchcodec.")):
            return None
        try:
            return _orig_find_spec(name, package)
        except ValueError:
            return None

    _iu.find_spec = _sidecar_guvenli_find_spec

    import numpy as np
    import soundfile as sf
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class _NoOpContextDecorator(contextlib.ContextDecorator):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass
        def __enter__(self) -> "_NoOpContextDecorator":
            return self
        def __exit__(self, *exc: Any) -> bool:
            return False

    # 1) torchaudio + Windows DLL/SoX gerektirmeyen güvenli torchaudio.load yedeği
    try:
        import torchaudio
        _orig_ta_load = getattr(torchaudio, "load", None)

        def _guvenli_ta_load(filepath, *args, **kwargs):
            if _orig_ta_load is not None:
                try:
                    return _orig_ta_load(filepath, *args, **kwargs)
                except Exception:
                    pass
            veri_np, sr_okunan = sf.read(str(filepath), dtype="float32", always_2d=True)
            tensor_wav = torch.from_numpy(veri_np.T.copy())
            return tensor_wav, int(sr_okunan)

        torchaudio.load = _guvenli_ta_load
    except Exception:
        pass

    # 2) PyTorch 2.6 'torch.accelerator' ve 'torch.accelerator.memory' tam köprüsü
    if not hasattr(torch, "accelerator"):
        _acc_mod = types.ModuleType("torch.accelerator")
        _acc_mem = types.ModuleType("torch.accelerator.memory")
        _acc_mod.__package__ = "torch.accelerator"
        _acc_mod.__path__ = []

        def _cuda_hazir() -> bool:
            try:
                return bool(torch.cuda.is_available())
            except Exception:
                return False

        def _acc_is_available() -> bool:
            return _cuda_hazir()

        def _acc_device_count() -> int:
            return int(torch.cuda.device_count()) if _cuda_hazir() else 0

        def _acc_current_accelerator(check_available: bool = False):
            return torch.device("cuda") if _cuda_hazir() else None

        def _acc_current_device_index() -> int:
            return int(torch.cuda.current_device()) if _cuda_hazir() else 0

        def _acc_set_device_index(idx: int) -> None:
            if _cuda_hazir():
                torch.cuda.set_device(int(idx))

        def _acc_device_index(idx: int):
            return torch.cuda.device(int(idx)) if _cuda_hazir() else contextlib.nullcontext()

        def _acc_current_stream(device=None):
            return torch.cuda.current_stream(device) if _cuda_hazir() else None

        def _acc_set_stream(stream) -> None:
            if _cuda_hazir() and stream is not None:
                torch.cuda.set_stream(stream)

        def _acc_synchronize(device=None) -> None:
            if _cuda_hazir():
                torch.cuda.synchronize(device)

        def _acc_empty_cache() -> None:
            if _cuda_hazir():
                torch.cuda.empty_cache()

        def _acc_mem_alloc(device=None) -> int:
            return int(torch.cuda.memory_allocated(device)) if _cuda_hazir() else 0

        def _acc_max_mem_alloc(device=None) -> int:
            return int(torch.cuda.max_memory_allocated(device)) if _cuda_hazir() else 0

        def _acc_mem_res(device=None) -> int:
            return int(torch.cuda.memory_reserved(device)) if _cuda_hazir() else 0

        def _acc_max_mem_res(device=None) -> int:
            return int(torch.cuda.max_memory_reserved(device)) if _cuda_hazir() else 0

        def _acc_mem_stats(device=None):
            return torch.cuda.memory_stats(device) if _cuda_hazir() else {}

        def _acc_mem_info(device=None):
            return torch.cuda.mem_get_info(device) if _cuda_hazir() else (0, 0)

        def _acc_reset_peak(device=None) -> None:
            if _cuda_hazir():
                torch.cuda.reset_peak_memory_stats(device)

        def _acc_reset_accum(device=None) -> None:
            if _cuda_hazir():
                torch.cuda.reset_accumulated_memory_stats(device)

        for _fn_ad, _fn_ref in (
            ("empty_cache", _acc_empty_cache),
            ("memory_allocated", _acc_mem_alloc),
            ("max_memory_allocated", _acc_max_mem_alloc),
            ("memory_reserved", _acc_mem_res),
            ("max_memory_reserved", _acc_max_mem_res),
            ("memory_stats", _acc_mem_stats),
            ("get_memory_info", _acc_mem_info),
            ("reset_peak_memory_stats", _acc_reset_peak),
            ("reset_accumulated_memory_stats", _acc_reset_accum),
        ):
            setattr(_acc_mem, _fn_ad, _fn_ref)
            setattr(_acc_mod, _fn_ad, _fn_ref)

        _acc_mod.is_available = _acc_is_available  # type: ignore[attr-defined]
        _acc_mod.device_count = _acc_device_count  # type: ignore[attr-defined]
        _acc_mod.current_accelerator = _acc_current_accelerator  # type: ignore[attr-defined]
        _acc_mod.current_device_index = _acc_current_device_index  # type: ignore[attr-defined]
        _acc_mod.current_device_idx = _acc_current_device_index  # type: ignore[attr-defined]
        _acc_mod.set_device_index = _acc_set_device_index  # type: ignore[attr-defined]
        _acc_mod.set_device_idx = _acc_set_device_index  # type: ignore[attr-defined]
        _acc_mod.device_index = _acc_device_index  # type: ignore[attr-defined]
        _acc_mod.current_stream = _acc_current_stream  # type: ignore[attr-defined]
        _acc_mod.set_stream = _acc_set_stream  # type: ignore[attr-defined]
        _acc_mod.synchronize = _acc_synchronize  # type: ignore[attr-defined]
        _acc_mod.memory = _acc_mem  # type: ignore[attr-defined]

        sys.modules["torch.accelerator"] = _acc_mod
        sys.modules["torch.accelerator.memory"] = _acc_mem
        torch.accelerator = _acc_mod  # type: ignore[attr-defined]

    # 3) TorchDynamo & Higher-Order Ops köprüsü (masking_utils.py: with TransformGetItemToIndex(): için)
    try:
        import torch._higher_order_ops.utils as _hop_utils
        if not hasattr(_hop_utils, "setup_compilation_env"):
            _hop_utils.setup_compilation_env = _NoOpContextDecorator  # type: ignore[attr-defined]
    except Exception:
        pass

    try:
        import torch._dynamo._trace_wrapped_higher_order_op as _dyn_hop
        if not hasattr(_dyn_hop, "TransformGetItemToIndex"):
            _dyn_hop.TransformGetItemToIndex = _NoOpContextDecorator  # type: ignore[attr-defined]
    except Exception:
        try:
            import torch._dynamo as _dyn_pkg
        except Exception:
            _dyn_pkg = types.ModuleType("torch._dynamo")
            sys.modules["torch._dynamo"] = _dyn_pkg
        _dyn_hop = types.ModuleType("torch._dynamo._trace_wrapped_higher_order_op")
        _dyn_hop.TransformGetItemToIndex = _NoOpContextDecorator  # type: ignore[attr-defined]
        sys.modules["torch._dynamo._trace_wrapped_higher_order_op"] = _dyn_hop
        setattr(_dyn_pkg, "_trace_wrapped_higher_order_op", _dyn_hop)

    try:
        import torch._dynamo as _dyn_main
        for _d_fn in ("mark_static_address", "maybe_mark_dynamic", "mark_dynamic"):
            if not hasattr(_dyn_main, _d_fn):
                setattr(_dyn_main, _d_fn, lambda *a, **k: None)
        if not hasattr(_dyn_main, "is_compiling"):
            _dyn_main.is_compiling = lambda: False  # type: ignore[attr-defined]
    except Exception:
        pass

    # 4) Temel builtins, istisna sınıfları, compiler, library ve serialization uyumluluğu
    builtins.torch = torch
    builtins.nn = nn
    builtins.F = F
    builtins.Tensor = torch.Tensor

    if not hasattr(torch, "AcceleratorError"):
        torch.AcceleratorError = RuntimeError  # type: ignore[attr-defined]
    if not hasattr(torch, "OutOfMemoryError"):
        torch.OutOfMemoryError = getattr(torch.cuda, "OutOfMemoryError", RuntimeError)  # type: ignore[attr-defined]

    if not hasattr(torch, "compiler"):
        torch.compiler = types.SimpleNamespace()  # type: ignore[attr-defined]
    for _c_fn in ("is_compiling", "is_dynamo_compiling", "is_exporting"):
        if not hasattr(torch.compiler, _c_fn):
            setattr(torch.compiler, _c_fn, lambda: False)
    if not hasattr(torch.compiler, "set_stance"):
        torch.compiler.set_stance = _NoOpContextDecorator  # type: ignore[attr-defined]
    if not hasattr(torch.compiler, "disable"):
        torch.compiler.disable = lambda fn=None, *a, **k: (fn if fn is not None else (lambda f: f))  # type: ignore[attr-defined]

    if hasattr(torch, "library"):
        if not hasattr(torch.library, "wrap_triton"):
            torch.library.wrap_triton = lambda fn=None, *a, **k: fn  # type: ignore[attr-defined]
        if not hasattr(torch.library, "triton_op"):
            torch.library.triton_op = lambda *a, **k: (lambda fn: fn)  # type: ignore[attr-defined]
        if not hasattr(torch.library, "infer_schema"):
            torch.library.infer_schema = lambda *a, **k: "()"  # type: ignore[attr-defined]

    if hasattr(torch, "serialization"):
        if not hasattr(torch.serialization, "safe_globals"):
            torch.serialization.safe_globals = _NoOpContextDecorator  # type: ignore[attr-defined]
        if not hasattr(torch.serialization, "add_safe_globals"):
            torch.serialization.add_safe_globals = lambda *a, **k: None  # type: ignore[attr-defined]
        if not hasattr(torch.serialization, "clear_safe_globals"):
            torch.serialization.clear_safe_globals = lambda *a, **k: None  # type: ignore[attr-defined]

    # 5) FSDP2, DTensor, experimental, DeviceMesh ve Checkpoint köprüsü
    try:
        import torch.distributed as _dist
    except Exception:
        _dist = types.ModuleType("torch.distributed")
        sys.modules["torch.distributed"] = _dist
        torch.distributed = _dist  # type: ignore[attr-defined]
    if not hasattr(_dist, "is_available"):
        _dist.is_available = lambda: False  # type: ignore[attr-defined]
    if not hasattr(_dist, "is_initialized"):
        _dist.is_initialized = lambda: False  # type: ignore[attr-defined]

    try:
        import torch.distributed.fsdp as _fsdp_mod
    except Exception:
        _fsdp_mod = types.ModuleType("torch.distributed.fsdp")
        sys.modules["torch.distributed.fsdp"] = _fsdp_mod
        _dist.fsdp = _fsdp_mod  # type: ignore[attr-defined]

    try:
        import torch.distributed._composable.fsdp as _cfsdp
        for _attr in dir(_cfsdp):
            if not _attr.startswith("_") and not hasattr(_fsdp_mod, _attr):
                setattr(_fsdp_mod, _attr, getattr(_cfsdp, _attr))
    except Exception:
        pass

    for _fsdp_cls in (
        "OffloadPolicy",
        "CPUOffloadPolicy",
        "MixedPrecisionPolicy",
        "CustomPolicy",
        "FSDPModule",
        "UnshardHandle",
        "FullyShardedDataParallel",
        "CPUOffload",
        "MixedPrecision",
        "BackwardPrefetch",
        "ShardingStrategy",
        "StateDictType",
        "FullStateDictConfig",
        "FullOptimStateDictConfig",
        "ShardedStateDictConfig",
        "ShardedOptimStateDictConfig",
    ):
        if not hasattr(_fsdp_mod, _fsdp_cls):
            setattr(_fsdp_mod, _fsdp_cls, type(_fsdp_cls, (), {"__init__": lambda self, *a, **k: None}))

    for _fsdp_fn in ("fully_shard", "register_fsdp_forward_method", "share_storage"):
        if not hasattr(_fsdp_mod, _fsdp_fn):
            setattr(_fsdp_mod, _fsdp_fn, lambda obj=None, *a, **k: obj)

    try:
        import torch.distributed.fsdp.wrap as _fsdp_wrap  # noqa: F401
    except Exception:
        _fsdp_wrap = types.ModuleType("torch.distributed.fsdp.wrap")
        _fsdp_wrap.transformer_auto_wrap_policy = lambda *a, **k: None  # type: ignore[attr-defined]
        _fsdp_wrap.size_based_auto_wrap_policy = lambda *a, **k: None  # type: ignore[attr-defined]
        _fsdp_wrap.ModuleWrapPolicy = type("ModuleWrapPolicy", (), {"__init__": lambda self, *a, **k: None})  # type: ignore[attr-defined]
        sys.modules["torch.distributed.fsdp.wrap"] = _fsdp_wrap
        _fsdp_mod.wrap = _fsdp_wrap  # type: ignore[attr-defined]

    try:
        import torch.distributed.tensor as _dt_mod
    except Exception:
        _dt_mod = types.ModuleType("torch.distributed.tensor")
        sys.modules["torch.distributed.tensor"] = _dt_mod
        _dist.tensor = _dt_mod  # type: ignore[attr-defined]

    for _dt_cls in ("DTensor", "Placement", "Shard", "Replicate", "Partial"):
        if not hasattr(_dt_mod, _dt_cls):
            setattr(_dt_mod, _dt_cls, type(_dt_cls, (), {"__init__": lambda self, *a, **k: None}))
    for _dt_fn in ("distribute_tensor", "distribute_module", "zeros", "ones", "empty", "full"):
        if not hasattr(_dt_mod, _dt_fn):
            setattr(_dt_mod, _dt_fn, lambda x=None, *a, **k: x)

    try:
        import torch.distributed.tensor.placement_types as _dt_pt  # noqa: F401
    except Exception:
        _dt_pt = types.ModuleType("torch.distributed.tensor.placement_types")
        for _c in ("Placement", "Shard", "Replicate", "Partial"):
            setattr(_dt_pt, _c, getattr(_dt_mod, _c))
        sys.modules["torch.distributed.tensor.placement_types"] = _dt_pt
        _dt_mod.placement_types = _dt_pt  # type: ignore[attr-defined]

    try:
        import torch.distributed.tensor.experimental as _dt_exp  # noqa: F401
    except Exception:
        _dt_exp = types.ModuleType("torch.distributed.tensor.experimental")
        _dt_exp.context_parallel = _NoOpContextDecorator  # type: ignore[attr-defined]
        _dt_exp.implicit_replication = _NoOpContextDecorator  # type: ignore[attr-defined]
        sys.modules["torch.distributed.tensor.experimental"] = _dt_exp
        _dt_mod.experimental = _dt_exp  # type: ignore[attr-defined]

    try:
        import torch.distributed.device_mesh as _dm_mod  # noqa: F401
    except Exception:
        _dm_mod = types.ModuleType("torch.distributed.device_mesh")
        _dm_mod.DeviceMesh = type("DeviceMesh", (), {"__init__": lambda self, *a, **k: None})  # type: ignore[attr-defined]
        _dm_mod.init_device_mesh = lambda *a, **k: None  # type: ignore[attr-defined]
        sys.modules["torch.distributed.device_mesh"] = _dm_mod
        _dist.device_mesh = _dm_mod  # type: ignore[attr-defined]

    try:
        import torch.distributed.checkpoint.state_dict as _dcp_sd  # noqa: F401
    except Exception:
        _dcp_pkg = sys.modules.get("torch.distributed.checkpoint") or types.ModuleType("torch.distributed.checkpoint")
        sys.modules["torch.distributed.checkpoint"] = _dcp_pkg
        _dcp_sd = types.ModuleType("torch.distributed.checkpoint.state_dict")
        _dcp_sd.StateDictOptions = type("StateDictOptions", (), {"__init__": lambda self, *a, **k: None})  # type: ignore[attr-defined]
        for _sd_fn in ("get_model_state_dict", "get_state_dict", "set_model_state_dict", "set_state_dict"):
            setattr(_dcp_sd, _sd_fn, lambda *a, **k: {})
        sys.modules["torch.distributed.checkpoint.state_dict"] = _dcp_sd
        _dcp_pkg.state_dict = _dcp_sd  # type: ignore[attr-defined]

    try:
        import torch.nn.attention.flex_attention as _flex_mod
        if not hasattr(_flex_mod, "_DEFAULT_SPARSE_BLOCK_SIZE"):
            _flex_mod._DEFAULT_SPARSE_BLOCK_SIZE = 128  # type: ignore[attr-defined]
        if not hasattr(_flex_mod, "and_masks"):
            _flex_mod.and_masks = lambda *masks: (lambda b, h, q, kv: True)  # type: ignore[attr-defined]
        if not hasattr(_flex_mod, "or_masks"):
            _flex_mod.or_masks = lambda *masks: (lambda b, h, q, kv: True)  # type: ignore[attr-defined]
    except Exception:
        pass

    # 6) Güvenli GQA SDPA sarmalayıcısı
    _orig_sdpa = F.scaled_dot_product_attention

    def _guvenli_sdpa(query, key, value, attn_mask=None, dropout_p=0.0, is_causal=False, scale=None, enable_gqa=False):
        if enable_gqa and query.size(-3) != key.size(-3):
            rep = max(1, query.size(-3) // key.size(-3))
            key = key.repeat_interleave(rep, dim=-3)
            value = value.repeat_interleave(rep, dim=-3)
            return _orig_sdpa(query, key, value, attn_mask=attn_mask, dropout_p=dropout_p, is_causal=is_causal, scale=scale)
        return _orig_sdpa(query, key, value, attn_mask=attn_mask, dropout_p=dropout_p, is_causal=is_causal, scale=scale)

    F.scaled_dot_product_attention = _guvenli_sdpa
    torch.nn.functional.scaled_dot_product_attention = _guvenli_sdpa

    # 7) Kalıcı sürüm ve yetenek köprüsü (Windows'ta yerel CUDA SDPA seçilir)
    _gercek_ver = str(torch.__version__)
    if _gercek_ver.startswith(("2.4.", "2.5.")):
        _ek = "+cu121" if "+cu" in _gercek_ver else ""
        torch.__version__ = f"2.6.0{_ek}"

    _orig_im_version = _im.version

    def _kalici_uyumlu_surum(paket_adi: str) -> str:
        if str(paket_adi).lower() in ("torchvision", "torchcodec"):
            raise _im.PackageNotFoundError(paket_adi)
        v = _orig_im_version(paket_adi)
        if str(paket_adi).lower() in ("torch", "pytorch", "torchaudio") and str(v).startswith(("2.4.", "2.5.")):
            return "2.6.0"
        return v

    _im.version = _kalici_uyumlu_surum

    try:
        from packaging import version as _pkg_ver
        import transformers.utils.import_utils as _tf_iu
        _tf_iu._torch_available = True
        _tf_iu._torch_version = "2.6.0"
        _tf_iu._torchvision_available = False
        _tf_iu._torchvision_transforms_v2_available = False
        _tf_iu._torch_flex_attn_available = False
        if hasattr(_tf_iu, "TORCH_MINIMUM_VERSION"):
            _tf_iu.TORCH_MINIMUM_VERSION = _pkg_ver.parse("2.5.0")
        _tf_iu.is_torch_available = lambda: True
        _tf_iu.is_torchvision_available = lambda: False
        _tf_iu.is_torchvision_v2_available = lambda: False
        _tf_iu.is_torch_flex_attn_available = lambda: False
        if hasattr(_tf_iu, "BACKENDS_MAPPING") and "torch" in _tf_iu.BACKENDS_MAPPING:
            _tf_iu.BACKENDS_MAPPING["torch"] = (lambda: True, _tf_iu.BACKENDS_MAPPING["torch"][1])
        if hasattr(_tf_iu, "is_torch_greater_or_equal") and hasattr(_tf_iu.is_torch_greater_or_equal, "cache_clear"):
            _tf_iu.is_torch_greater_or_equal.cache_clear()
        import transformers.utils as _tf_u
        _tf_u.is_torch_available = lambda: True
        _tf_u.is_torch_flex_attn_available = lambda: False
    except Exception:
        pass

    if "--probe-imports" in sys.argv:
        try:
            import transformers.masking_utils  # noqa: F401
            from transformers.models.qwen3.modeling_qwen3 import Qwen3ForCausalLM, Qwen3Model  # noqa: F401
            from transformers.models.higgs_audio_v2_tokenizer.modeling_higgs_audio_v2_tokenizer import (
                HiggsAudioV2TokenizerModel,  # noqa: F401
            )
            from omnivoice import OmniVoice, OmniVoiceGenerationConfig  # noqa: F401
            _yanit_gonder({"probe_ok": True, "cuda": bool(torch.cuda.is_available())})
            return 0
        except Exception as e_pr:
            _yanit_gonder({"probe_ok": False, "error": _hata_zinciri_metni(e_pr)})
            return 2

    try:
        from omnivoice import OmniVoice
        try:
            from omnivoice import OmniVoiceGenerationConfig as _OVGenCfg
            _cfg_alanlari = set(inspect.signature(_OVGenCfg).parameters.keys())
        except Exception:
            _OVGenCfg = None
            _cfg_alanlari = set()

        use_cuda = (hedef_cihaz.startswith("cuda") and torch.cuda.is_available())
        if use_cuda:
            try:
                torch.backends.cuda.matmul.allow_tf32 = True
                torch.backends.cudnn.allow_tf32 = True
            except Exception:
                pass
        dev_map = "cuda:0" if use_cuda else "cpu"
        ver_tip = torch.float16 if use_cuda else torch.float32

        _orig_tload = torch.load
        try:
            torch.load = (
                lambda *a, **kw: _orig_tload(*a, **{**kw, "weights_only": False})
                if "weights_only" not in kw
                else _orig_tload(*a, **kw)
            )
            try:
                model = OmniVoice.from_pretrained(OMNIVOICE_HF_REPO, device_map=dev_map, dtype=ver_tip)
            except Exception:
                try:
                    model = OmniVoice.from_pretrained(OMNIVOICE_HF_REPO, dtype=ver_tip).to(dev_map)
                except TypeError:
                    model = OmniVoice.from_pretrained(OMNIVOICE_HF_REPO, torch_dtype=ver_tip).to(dev_map)
        finally:
            torch.load = _orig_tload

        gen_sig = inspect.signature(model.generate)
        desteklenen_parametreler = set(gen_sig.parameters.keys()) | _cfg_alanlari
        model_sr = int(getattr(model, "sampling_rate", 24000) or 24000)

        _yanit_gonder({"ready": True, "device": dev_map, "sr": model_sr})
    except Exception as e:
        _yanit_gonder({"ready": False, "error": f"OmniVoice model yükleme hatası: {_hata_zinciri_metni(e)}"})
        return 1

    _ISO_KISA = {
        "Arabic": "ar", "English": "en", "Turkish": "tr",
        "Spanish": "es", "Persian": "fa", "French": "fr", "German": "de",
    }
    _vc_prompt_onbellek: Dict[Tuple[Any, ...], Any] = {}
    _vc_prompt_fn = getattr(model, "create_voice_clone_prompt", None)
    _vc_prompt_params = set(inspect.signature(_vc_prompt_fn).parameters.keys()) if callable(_vc_prompt_fn) else set()

    for ham_satir in sys.stdin:
        s = ham_satir.strip()
        if not s:
            continue
        try:
            istek = json.loads(s)
        except Exception:
            continue

        komut = istek.get("cmd")
        if komut == "shutdown":
            _yanit_gonder({"ok": True, "bye": True})
            break

        if komut != "synthesize":
            continue

        try:
            tohum = istek.get("seed")
            t_int = (int(tohum) % 2_147_483_647) if tohum is not None else None
            tohum_kilitli = bool(istek.get("seed_locked", False))
            if t_int is not None:
                torch.manual_seed(t_int)
                np.random.seed(t_int % (2**32 - 1))
                if torch.cuda.is_available():
                    torch.cuda.manual_seed_all(t_int)

            dil_ham = str(istek.get("language") or "en").strip()
            dil_iso = _ISO_KISA.get(dil_ham, dil_ham.lower())
            istenen_hiz = max(0.45, min(1.40, float(istek.get("speed", 1.0))))
            adim_sayisi = max(8, min(64, int(istek.get("num_step", 32))))
            cfg_olcek = float(istek.get("guidance_scale", 2.0))
            post_aktif = bool(istek.get("postprocess_output", True))

            gen_cfg_obj = None
            if _OVGenCfg is not None:
                cfg_aday = {
                    "num_step": adim_sayisi,
                    "guidance_scale": cfg_olcek,
                    "t_shift": 0.1,
                    "layer_penalty_factor": 5.0,
                    "position_temperature": max(0.0, min(8.0, float(istek.get("position_temperature", 5.0)))),
                    "class_temperature": max(0.0, min(0.50, float(istek.get("class_temperature", 0.0)))),
                    "denoise": True,
                    "preprocess_prompt": True,
                    "postprocess_output": post_aktif,
                }
                cfg_gecerli = {k: v for k, v in cfg_aday.items() if k in _cfg_alanlari}
                try:
                    gen_cfg_obj = _OVGenCfg(**cfg_gecerli)
                except Exception:
                    gen_cfg_obj = None

            gen_dogrudan_param = set(gen_sig.parameters.keys())
            has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in gen_sig.parameters.values())

            ref_ses = istek.get("ref_audio")
            ref_mtn = istek.get("ref_text")
            inst_istek = istek.get("instruct")
            vc_prompt = None
            if ref_ses and os.path.exists(str(ref_ses)) and callable(_vc_prompt_fn) and ("voice_clone_prompt" in gen_dogrudan_param or has_varkw):
                try:
                    _st_r = os.stat(str(ref_ses))
                    _vc_key = (str(ref_ses), _st_r.st_mtime_ns, _st_r.st_size, str(ref_mtn or "").strip())
                    if _vc_key in _vc_prompt_onbellek:
                        vc_prompt = _vc_prompt_onbellek[_vc_key]
                    else:
                        _p_kw: Dict[str, Any] = {}
                        if "ref_audio" in _vc_prompt_params:
                            _p_kw["ref_audio"] = str(ref_ses)
                        if ref_mtn and str(ref_mtn).strip() and "ref_text" in _vc_prompt_params:
                            _p_kw["ref_text"] = str(ref_mtn).strip()
                        if "preprocess_prompt" in _vc_prompt_params:
                            _p_kw["preprocess_prompt"] = True
                        if _p_kw:
                            with torch.inference_mode():
                                vc_prompt = _vc_prompt_fn(**_p_kw)
                            if vc_prompt is not None:
                                if len(_vc_prompt_onbellek) >= 16:
                                    _vc_prompt_onbellek.pop(next(iter(_vc_prompt_onbellek)))
                                _vc_prompt_onbellek[_vc_key] = vc_prompt
                except Exception:
                    vc_prompt = None

            # Doğrudan hedef dilde yerel Voice Design (instruct) kullanılır

            aday_kwargs: Dict[str, Any] = {
                "text": istek["text"],
                "speed": istenen_hiz,
            }
            if t_int is not None and ("seed" in gen_dogrudan_param or has_varkw):
                aday_kwargs["seed"] = t_int
            if vc_prompt is not None and ("voice_clone_prompt" in gen_dogrudan_param or has_varkw):
                aday_kwargs["voice_clone_prompt"] = vc_prompt
            elif ref_ses:
                aday_kwargs["ref_audio"] = ref_ses
                if ref_mtn and str(ref_mtn).strip():
                    aday_kwargs["ref_text"] = str(ref_mtn).strip()
            elif inst_istek:
                aday_kwargs["instruct"] = inst_istek

            if gen_cfg_obj is not None and ("generation_config" in gen_dogrudan_param or has_varkw):
                aday_kwargs["generation_config"] = gen_cfg_obj
            else:
                aday_kwargs["num_step"] = adim_sayisi
                aday_kwargs["guidance_scale"] = cfg_olcek
                aday_kwargs["class_temperature"] = max(0.0, min(0.50, float(istek.get("class_temperature", 0.0))))
                aday_kwargs["position_temperature"] = max(0.0, min(8.0, float(istek.get("position_temperature", 5.0))))
                aday_kwargs["denoise"] = True
                aday_kwargs["postprocess_output"] = post_aktif

            cikti = None
            son_dil_hatasi = None
            for d_aday in [dil_iso, OMNIVOICE_LANGUAGE_NAMES.get(dil_iso), None]:
                deneme_kw = dict(aday_kwargs)
                if d_aday is not None:
                    deneme_kw["language"] = d_aday
                temiz_kwargs = {
                    k: v
                    for k, v in deneme_kw.items()
                    if v is not None and (has_varkw or k in gen_dogrudan_param or k in _cfg_alanlari)
                }
                try:
                    with torch.inference_mode():
                        cikti = model.generate(**temiz_kwargs)
                    son_dil_hatasi = None
                    break
                except RuntimeError as re_oom:
                    if "out of memory" in str(re_oom).lower() and torch.cuda.is_available():
                        import gc as _gc
                        _gc.collect()
                        torch.cuda.empty_cache()
                        if gen_cfg_obj is not None and hasattr(gen_cfg_obj, "num_step"):
                            gen_cfg_obj.num_step = min(int(gen_cfg_obj.num_step), 16)
                        elif "num_step" in temiz_kwargs:
                            temiz_kwargs["num_step"] = 16
                        with torch.inference_mode():
                            cikti = model.generate(**temiz_kwargs)
                        son_dil_hatasi = None
                        break
                    raise
                except ValueError as ve:
                    son_dil_hatasi = ve
                    if "lang" in str(ve).lower():
                        continue
                    raise
            if cikti is None and son_dil_hatasi is not None:
                raise son_dil_hatasi

            ses = cikti[0] if isinstance(cikti, (list, tuple)) else (cikti["audio"] if isinstance(cikti, dict) and "audio" in cikti else cikti)
            ses_np = ses.detach().cpu().float().numpy() if hasattr(ses, "detach") else np.asarray(ses, dtype=np.float32)
            ses_np = np.asarray(ses_np, dtype=np.float32).squeeze()
            while ses_np.ndim > 1:
                ses_np = np.mean(ses_np, axis=int(np.argmin(ses_np.shape)))
            ses_np = np.clip(ses_np.flatten(), -1.0, 1.0)

            hedef_yol = istek["out_wav"]
            sf.write(hedef_yol, ses_np, model_sr, subtype="FLOAT")
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            _yanit_gonder({"ok": True, "wav_path": hedef_yol, "sr": model_sr, "samples": int(ses_np.size)})
        except Exception as e:
            _yanit_gonder({"ok": False, "error": _hata_zinciri_metni(e)})

    return 0

if __name__ == "__main__":
    if "--worker" in sys.argv:
        dev = "cuda"
        if "--device" in sys.argv:
            idx = sys.argv.index("--device")
            if idx + 1 < len(sys.argv):
                dev = sys.argv[idx + 1]
        sys.exit(_worker_main(dev))
