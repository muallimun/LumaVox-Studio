# -*- coding: utf-8 -*-
# LumaVox Studio v2.0 — Setup.exe Acil Düzeltme & Kurulu Olmayan Motor Yönlendirme Yaması (Girinti Korumalı)

from __future__ import annotations

import ast
import json
import py_compile
import re
import sys
from pathlib import Path
from typing import Any, Dict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
LOCALES_DIR = ROOT / "locales"
LANGS = ("en", "tr", "ar", "es", "fa")


def write_lf(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


UX18_LOCALES: Dict[str, Dict[str, str]] = {
    "ux18.engine_not_ready_title": {
        "tr": "Seçili Ses Motoru Henüz Kurulu Değil",
        "en": "Selected Voice Engine Not Installed Yet",
        "es": "El Motor de Voz Seleccionado Aún No Está Instalado",
        "ar": "المحرك الصوتي المحدد غير مثبّت بعد",
        "fa": "موتور صوتی انتخاب‌شده هنوز نصب نشده است",
    },
    "ux18.engine_not_ready_body": {
        "tr": (
            "Seçtiğiniz «{engine}» motorunun model dosyaları bu bilgisayarda henüz indirilmemiş veya kurulmamış.\n\n"
            "• Modeli şimdi tek tıkla indirmek/kurmak için «⚙️ Modeller & Kurulum'u Aç» butonuna tıklayın.\n"
            "• Kurulum beklemeden anında ses üretmek için «☁️ Hızlı Direkt TTS ile Seslendir» seçeneğini kullanabilirsiniz."
        ),
        "en": (
            "The model files for «{engine}» have not been downloaded or installed on this computer yet.\n\n"
            "• Click «⚙️ Open Models & Setup» to download and install this engine now.\n"
            "• Or click «☁️ Synthesize with Fast Direct TTS» to generate audio immediately with zero setup."
        ),
        "es": (
            "Los archivos del motor «{engine}» aún no se han descargado o instalado en este equipo.\n\n"
            "• Haga clic en «⚙️ Abrir Modelos e Instalación» para instalarlo ahora.\n"
            "• O elija «☁️ Sintetizar con Direct TTS» para generar audio al instante sin esperas."
        ),
        "ar": (
            "ملفات المحرك الصوتي «{engine}» غير محمّلة أو غير مثبّتة على هذا الحاسوب بعد.\n\n"
            "• انقر على «⚙️ فتح النماذج والإعداد» لتحميل المحرك وتثبيته الآن.\n"
            "• أو اختر «☁️ التوليد الفوري عبر Direct TTS» لإنتاج الصوت مباشرة دون انتظار."
        ),
        "fa": (
            "فایل‌های موتور صوتی «{engine}» هنوز روی این رایانه دانلود یا نصب نشده است.\n\n"
            "• برای دانلود و نصب تک‌کلیکی روی «⚙️ باز کردن مدل‌ها و نصب» کلیک کنید.\n"
            "• یا برای تولید فوری صدا بدون نصب، گزینه «☁️ گویندگی فوری با Direct TTS» را انتخاب نمایید."
        ),
    },
    "ux18.btn_open_setup": {
        "tr": "⚙️ Modeller & Kurulum'u Aç",
        "en": "⚙️ Open Models & Setup",
        "es": "⚙️ Abrir Modelos e Instalación",
        "ar": "⚙️ فتح النماذج والإعداد",
        "fa": "⚙️ باز کردن مدل‌ها و نصب",
    },
    "ux18.btn_use_direct_tts": {
        "tr": "☁️ Hızlı Direkt TTS ile Seslendir",
        "en": "☁️ Synthesize with Fast Direct TTS",
        "es": "☁️ Sintetizar con Direct TTS",
        "ar": "☁️ التوليد الفوري عبر Direct TTS",
        "fa": "☁️ گویندگی فوری با Direct TTS",
    },
    "ux18.frozen_optional_pkg_msg": {
        "tr": (
            "ℹ️ Bu opsiyonel kütüphane hazır EXE paketine dahil değildir; yalnızca Python 3.12 geliştirici ortamında kurulabilir.\n\n"
            "Kurulu EXE sürümünde «🎨 OmniVoice 0.6B», «⭐ Spark-TTS (Arapça)», «🇮🇷 Meta MMS-TTS (Farsça)» ve «☁️ Hızlı Direkt TTS» motorlarını doğrudan kullanabilirsiniz."
        ),
        "en": (
            "ℹ️ This optional package is not bundled inside the standalone EXE build and can only be installed in a Python 3.12 environment.\n\n"
            "In the standalone EXE edition, you can directly use «🎨 OmniVoice 0.6B», «⭐ Spark-TTS (Arabic)», «🇮🇷 Meta MMS-TTS (Persian)», and «☁️ Fast Direct TTS»."
        ),
        "es": (
            "ℹ️ Este paquete opcional no está incluido en la edición EXE independiente (solo instalable en entorno Python 3.12).\n\n"
            "Puede usar directamente «🎨 OmniVoice 0.6B», «⭐ Spark-TTS», «🇮🇷 Meta MMS-TTS» y «☁️ Direct Neural TTS»."
        ),
        "ar": (
            "ℹ️ هذه الحزمة الاختيارية غير مدمجة في نسخة EXE المستقلة (تُثبّت في بيئة Python 3.12 فقط).\n\n"
            "يمكنك استخدام محركات «🎨 OmniVoice 0.6B» و«⭐ Spark-TTS» و«🇮🇷 Meta MMS-TTS» و«☁️ Direct Neural TTS» مباشرة."
        ),
        "fa": (
            "ℹ️ این بسته اختیاری در نسخه مستقل EXE گنجانده نشده است (فقط در محیط Python 3.12 قابل نصب است).\n\n"
            "در نسخه EXE می‌توانید مستقیماً از موتورهای «🎨 OmniVoice 0.6B»، «⭐ Spark-TTS»، «🇮🇷 Meta MMS-TTS» و «☁️ Direct Neural TTS» استفاده کنید."
        ),
    },
}


ENGINE_PREFLIGHT_METHOD = '''    def motor_hazirlik_kontrol_et(self, motor_kodu: str) -> Optional[str]:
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

'''


def _inject_preflight_preserving_indent(code: str, pattern: str) -> str:
    if "motor_hazirlik_kontrol_et" in code:
        return code

    def _repl(m: re.Match) -> str:
        indent = m.group(1)
        satir = m.group(0)
        return (
            f"{satir}\n"
            f"{indent}if hasattr(self.ana_pencere, 'motor_hazirlik_kontrol_et'):\n"
            f"{indent}    secilen_motor = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor)\n"
            f"{indent}    if not secilen_motor:\n"
            f"{indent}        return"
        )

    return re.sub(pattern, _repl, code)


def patch_core_and_spec() -> None:
    sm_p = ROOT / "core" / "studyo_motoru.py"
    sm = sm_p.read_text(encoding="utf-8")

    sm = sm.replace(
        "referans_ses_metnini_cozumle(orijinal_yol)",
        "referans_metni_getir(str(orijinal_yol))",
    )

    if "uretilen_konusma_sayisi = 0" not in sm:
        sm = sm.replace(
            "        konusma_sayac = 0\n",
            "        konusma_sayac = 0\n        uretilen_konusma_sayisi = 0\n",
            1,
        )

    old_seg_chk = '''                if not ok_seg or not gecici_wav.exists():
                    continue

                seg_veri = _ses_dosyasini_guvenli_oku_np(str(gecici_wav), hedef_sr=24000)
                if seg_veri.size < 200:
                    continue'''
    new_seg_chk = '''                if not ok_seg or not gecici_wav.exists():
                    if not self.son_hata_mesaji:
                        self.son_hata_mesaji = f"Bölüm {konusma_sayac}/{konusma_sayisi} seslendirilemedi."
                    return False

                seg_veri = _ses_dosyasini_guvenli_oku_np(str(gecici_wav), hedef_sr=24000)
                if seg_veri.size < 200:
                    if not self.son_hata_mesaji:
                        self.son_hata_mesaji = f"Bölüm {konusma_sayac}/{konusma_sayisi} boş ses üretti."
                    return False'''
    if old_seg_chk in sm:
        sm = sm.replace(old_seg_chk, new_seg_chk, 1)

    if "uretilen_konusma_sayisi += 1" not in sm:
        sm = sm.replace(
            '                son_ses_np = seg_veri\n                birlesik_parcalar.append((seg_veri, float(getattr(seg, "gain_db", 0.0) or 0.0)))',
            '                son_ses_np = seg_veri\n                uretilen_konusma_sayisi += 1\n                birlesik_parcalar.append((seg_veri, float(getattr(seg, "gain_db", 0.0) or 0.0)))',
            1,
        )
    sm = sm.replace(
        "if not any(arr.size > 400 for arr, _ in birlesik_parcalar):",
        "if uretilen_konusma_sayisi == 0 or not any(arr.size > 400 for arr, _ in birlesik_parcalar):",
    )

    ast.parse(sm)
    write_lf(sm_p, sm)
    py_compile.compile(str(sm_p), doraise=True)

    ov_p = ROOT / "core" / "omnivoice_sidecar.py"
    ov = ov_p.read_text(encoding="utf-8")
    if 'Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)' not in ov:
        ov = ov.replace(
            "PROJECT_ROOT = Path(__file__).resolve().parent.parent",
            'PROJECT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent',
        )
    if 'PROJECT_ROOT / "core" / "omnivoice_sidecar.py"' not in ov:
        ov = ov.replace(
            'str(Path(__file__).resolve()), "--worker"',
            'str((PROJECT_ROOT / "core" / "omnivoice_sidecar.py") if getattr(sys, "frozen", False) else Path(__file__).resolve()), "--worker"',
        )
    ast.parse(ov)
    write_lf(ov_p, ov)
    py_compile.compile(str(ov_p), doraise=True)

    ep_p = ROOT / "core" / "expressive_parser.py"
    ep = ep_p.read_text(encoding="utf-8")
    if 'getattr(sys, "frozen", False)' not in ep:
        ep = ep.replace(
            "PROJECT_ROOT = Path(__file__).resolve().parent.parent",
            'import sys\nPROJECT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent',
            1,
        )
        ast.parse(ep)
        write_lf(ep_p, ep)
        py_compile.compile(str(ep_p), doraise=True)

    spec_p = ROOT / "packaging" / "LumaVoxStudio.spec"
    if spec_p.is_file():
        sp = spec_p.read_text(encoding="utf-8")
        if 'DIST_APP_DIR / "core" / "omnivoice_sidecar.py"' not in sp:
            sp = sp.replace(
                '    for sub in ("assets/voices", "locales", "config", "tools", "cikti_sesler", "referans_sesler_ozel"):',
                '    for sub in ("assets/voices", "locales", "config", "core", "tools", "cikti_sesler", "referans_sesler_ozel"):',
            )
            sp = sp.replace(
                '    print("[DONE] dist/LumaVoxStudio is ready for Inno Setup!\\n")',
                '    (DIST_APP_DIR / "core").mkdir(parents=True, exist_ok=True)\n'
                '    shutil.copy2(PROJECT_DIR / "core" / "omnivoice_sidecar.py", DIST_APP_DIR / "core" / "omnivoice_sidecar.py")\n'
                '    print("[DONE] dist/LumaVoxStudio is ready for Inno Setup!\\n")',
            )
            ast.parse(sp)
            write_lf(spec_p, sp)


def patch_locales_and_ui() -> None:
    ph_re = re.compile(r"\{([a-zA-Z0-9_]+)\}")
    locs: Dict[str, Dict[str, Any]] = {lg: json.loads((LOCALES_DIR / f"{lg}.json").read_text(encoding="utf-8")) for lg in LANGS}
    for k, m in UX18_LOCALES.items():
        for lg in LANGS:
            locs[lg][k] = m[lg]

    for k in UX18_LOCALES:
        en_ph = set(ph_re.findall(str(locs["en"][k])))
        for lg in LANGS:
            if set(ph_re.findall(str(locs[lg][k]))) != en_ph:
                raise RuntimeError(f"Yer tutucu uyumsuzluğu: {k} ({lg})")

    rev_map: Dict[str, str] = {}
    for lg in ("tr", "en", "es", "ar", "fa"):
        for k, val in locs[lg].items():
            if k == "_meta" or k.startswith("gender.") or not isinstance(val, str) or "{" in val:
                continue
            clean = re.sub(r"[\u2066-\u2069\u202a-\u202c\u200e\u200f]", "", val).strip()
            if len(clean) >= 2:
                rev_map.setdefault(clean, k)
                col = re.sub(r"&(.)|&$", lambda m: m.group(1) or "", clean)
                if len(col) >= 2:
                    rev_map.setdefault(col, k)

    for lg in LANGS:
        write_lf(LOCALES_DIR / f"{lg}.json", json.dumps(locs[lg], ensure_ascii=False, indent=2) + "\n")
    write_lf(LOCALES_DIR / "_lv_reverse_map.json", json.dumps(rev_map, ensure_ascii=False, indent=2) + "\n")

    wz_p = ROOT / "ui" / "setup_wizard.py"
    wz = wz_p.read_text(encoding="utf-8")
    if "            py_exe = _python_yorumlayici_bul()\n" in wz:
        wz = wz.replace(
            "            py_exe = _python_yorumlayici_bul()\n",
            '            py_exe = _python_yorumlayici_bul() if self.gorev_tipi in ("omnivoice_kur", "torch_cu121", "torchaudio_cu121", "pip") else ""\n',
        )
    old_cb_k = '''        elif kod in ("CHATTERBOX_MULTI", "KOKORO_82M"):
            if model_yerelde_hazir_mi(kod):'''
    new_cb_k = '''        elif kod in ("CHATTERBOX_MULTI", "KOKORO_82M"):
            if getattr(sys, "frozen", False) and not model_yerelde_hazir_mi(kod):
                QMessageBox.information(self, tr("wizard.opsiyonel_motor_bilgilendirmesi"), tr("ux18.frozen_optional_pkg_msg"))
                return
            if model_yerelde_hazir_mi(kod):'''
    if 'tr("ux18.frozen_optional_pkg_msg")' not in wz and old_cb_k in wz:
        wz = wz.replace(old_cb_k, new_cb_k, 1)
    ast.parse(wz)
    write_lf(wz_p, wz)
    py_compile.compile(str(wz_p), doraise=True)

    mw_p = ROOT / "ui" / "main_window.py"
    mw = mw_p.read_text(encoding="utf-8")
    if "def motor_hazirlik_kontrol_et(" not in mw:
        mw = mw.replace(
            "    def _kurulum_sihirbazini_ac(self) -> None:",
            ENGINE_PREFLIGHT_METHOD + "    def _kurulum_sihirbazini_ac(self) -> None:",
            1,
        )
    old_t1_start = '''        secilen_motor = self.cmb_tekli_motor.currentData() or "SPARK_ARABIC"
        referans_kullan = self.chk_referans_kullan.isChecked()'''
    new_t1_start = '''        secilen_motor = self.motor_hazirlik_kontrol_et(self.cmb_tekli_motor.currentData() or "SPARK_ARABIC")
        if not secilen_motor:
            return
        referans_kullan = self.chk_referans_kullan.isChecked()'''
    if "self.motor_hazirlik_kontrol_et(" not in mw and old_t1_start in mw:
        mw = mw.replace(old_t1_start, new_t1_start, 1)
    ast.parse(mw)
    write_lf(mw_p, mw)
    py_compile.compile(str(mw_p), doraise=True)

    tb_p = ROOT / "ui" / "tab_batch.py"
    tb = tb_p.read_text(encoding="utf-8")
    anchor_tb = '        if sentez_dili_arapca_mi(self.config_manager.user_settings.get("sentez_dili", "ar")) and secilen_motor_tipi == "SPARK_ARABIC"'
    if "motor_hazirlik_kontrol_et" not in tb and anchor_tb in tb:
        tb = tb.replace(
            anchor_tb,
            '        if hasattr(self.ana_pencere, "motor_hazirlik_kontrol_et"):\n'
            '            secilen_motor_tipi = self.ana_pencere.motor_hazirlik_kontrol_et(secilen_motor_tipi)\n'
            '            if not secilen_motor_tipi:\n'
            '                return\n' + anchor_tb,
            1,
        )
        ast.parse(tb)
        write_lf(tb_p, tb)
        py_compile.compile(str(tb_p), doraise=True)

    td_p = ROOT / "ui" / "tab_dialogue_mixin.py"
    td = td_p.read_text(encoding="utf-8")
    td = _inject_preflight_preserving_indent(
        td,
        r'(?m)^([ ]+)secilen_motor = self\.cmb_diyalog_motor\.currentData\(\) or "SPARK_ARABIC"$',
    )
    ast.parse(td)
    write_lf(td_p, td)
    py_compile.compile(str(td_p), doraise=True)

    tl_p = ROOT / "ui" / "tab_longtext_mixin.py"
    tl = tl_p.read_text(encoding="utf-8")
    tl = _inject_preflight_preserving_indent(
        tl,
        r'(?m)^([ ]+)secilen_motor = self\.cmb_metin_motor\.currentData\(\) or "SPARK_ARABIC"$',
    )
    ast.parse(tl)
    write_lf(tl_p, tl)
    py_compile.compile(str(tl_p), doraise=True)


def main() -> int:
    patch_core_and_spec()
    patch_locales_and_ui()

    compiled = 0
    for pyf in sorted(ROOT.rglob("*.py")):
        if any(p in pyf.parts for p in ("__pycache__", ".venvs", "venv", ".git", "_yama_arsivi", "build", "dist")) or pyf.name.startswith("yama_") or "_yedek" in str(pyf):
            continue
        py_compile.compile(str(pyf), doraise=True)
        compiled += 1

    print("==================================================================")
    print("[ACİL SETUP & MOTOR YÖNLENDİRME YAMASI TAMAMLANDI!]")
    print(f"Doğrulanan modül sayısı: {compiled} | NameError + Sessiz MP3 + Frozen EXE yolları + Ön-Uyarı aktif!")
    print("==================================================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())