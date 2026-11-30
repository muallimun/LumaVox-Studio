# -*- coding: utf-8 -*-
# LumaVox Studio v2.0.0 — Tanıtım Web Sayfası (index.html) Onarım ve NVIDIA-Hazır Yayına Hazırlık Betiği

from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "index.html"

PAGE_URL = "https://muallimun.com/LumaVox-Studio/"
OG_IMAGE_URL = "https://muallimun.com/LumaVox-Studio/Screenshot_22.png"
DOWNLOAD_URL = "https://github.com/muallimun/LumaVox-Studio/releases/download/v2.0.0/LumaVox_Studio_Setup.exe"
GITHUB_URL = "https://github.com/muallimun/LumaVox-Studio"
SETUP_SHA256 = "33AB1F461C598C33569AD815A4764D87271807FF57A54D659A3883E6C03C9B32"
VT_URL = "https://www.virustotal.com/gui/file/d78dfcb643fff85023e5b6d91fcc8a52f3fbdc0afb00d775ed6285f624745605"

NVIDIA_CSS = """
        .nvidia-showcase {
            margin-top: 26px;
            border: 1px solid rgba(118, 185, 0, 0.42);
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.94), rgba(20, 46, 18, 0.42));
            border-radius: 18px;
            padding: 26px;
        }
        .nvidia-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 800;
            letter-spacing: 0.03em;
            background: rgba(118, 185, 0, 0.16);
            color: #a3e635;
            border: 1px solid rgba(118, 185, 0, 0.45);
        }
        .nvidia-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 14px;
            margin-top: 18px;
        }
        .nvidia-item {
            background: rgba(2, 6, 23, 0.82);
            border: 1px solid rgba(71, 85, 105, 0.55);
            border-radius: 12px;
            padding: 14px;
        }
        .nvidia-item strong {
            display: block;
            color: #bef264;
            font-size: 0.88rem;
            margin-bottom: 5px;
        }
        .nvidia-item span {
            font-size: 0.81rem;
            color: var(--text-muted);
            line-height: 1.5;
        }
        .lightbox-img {
            cursor: zoom-in;
            transition: transform 0.22s ease;
        }
        .lightbox-img.zoomed {
            max-height: none;
            max-width: 96vw;
            cursor: zoom-out;
        }
        .lightbox {
            overflow: auto;
        }
        @media (max-width: 1080px) {
            .nvidia-grid { grid-template-columns: repeat(2, 1fr); }
        }
        @media (max-width: 640px) {
            .nvidia-grid { grid-template-columns: 1fr; }
        }
"""

NVIDIA_SECTION_HTML = """
            <!-- NVIDIA RTX & CUDA ARCHITECTURE SHOWCASE -->
            <div class="nvidia-showcase" id="nvidia-rtx">
                <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;">
                    <div>
                        <span class="nvidia-badge" data-i18n="nv_badge">⚡ NVIDIA CUDA &amp; GEFORCE RTX ARCHITECTURE</span>
                        <h3 style="font-size:1.35rem; font-weight:800; color:#fff; margin-top:8px;" data-i18n="nv_title">
                            GeForce RTX İçin Optimize Edilmiş Yerel Yapay Zeka Ses Mimarisi
                        </h3>
                        <p style="font-size:0.88rem; color:var(--text-muted); margin-top:4px; max-width:860px;" data-i18n="nv_desc">
                            LumaVox Studio, 4 GB VRAM dizüstü RTX kartlardan 16–24 GB+ masaüstü RTX iş istasyonlarına kadar tüm NVIDIA CUDA donanımlarında yüksek verimlilik ve termal kararlılık için tasarlanmıştır.
                        </p>
                    </div>
                    <a href="https://github.com/muallimun/LumaVox-Studio" target="_blank" rel="noopener" class="btn btn-dark" style="border-color:rgba(118,185,0,0.5); color:#bef264;" data-i18n="nv_btn_arch">
                        🔬 Açık Kaynak Mimariyi İncele ↗
                    </a>
                </div>
                <div class="nvidia-grid">
                    <div class="nvidia-item">
                        <strong data-i18n="nv_c1_t">🚀 CUDA FP16 &amp; TF32 Tensor Cores</strong>
                        <span data-i18n="nv_c1_d">Ampere / Ada / Blackwell mimarilerinde otomatik TF32 hızlandırma ve 64-adım Ultra difüzyon desteği.</span>
                    </div>
                    <div class="nvidia-item">
                        <strong data-i18n="nv_c2_t">🌡️ Canlı NVML (nvml.dll) Termal Kalkan</strong>
                        <span data-i18n="nv_c2_d">Alt-süreç açmadan doğrudan C-API üzerinden çekirdek sıcaklığı okur (75°C duraklat → 62°C devam et).</span>
                    </div>
                    <div class="nvidia-item">
                        <strong data-i18n="nv_c3_t">🛡️ 4 GB VRAM İzole Yan-Süreç &amp; OOM Koruması</strong>
                        <span data-i18n="nv_c3_d">Kütüphane çakışmasız yan-süreç, otomatik VRAM boşaltma ve 4 GB kartlarda 16-adım akıllı kurtarma.</span>
                    </div>
                    <div class="nvidia-item">
                        <strong data-i18n="nv_c4_t">🔒 %100 Yerel Gizlilik &amp; MIT Açık Kaynak</strong>
                        <span data-i18n="nv_c4_d">Sıfır telemetri, buluta bağımlılık olmadan yerel sentez, doğrulanabilir SHA256 ve açık kaynak kod.</span>
                    </div>
                </div>
            </div>
"""

NV_I18N = {
    "tr": {
        "nv_badge": "⚡ NVIDIA CUDA & GEFORCE RTX MİMARİSİ",
        "nv_title": "GeForce RTX İçin Optimize Edilmiş Yerel Yapay Zeka Ses Mimarisi",
        "nv_desc": "LumaVox Studio, 4 GB VRAM dizüstü RTX kartlardan 16–24 GB+ masaüstü RTX iş istasyonlarına kadar tüm NVIDIA CUDA donanımlarında yüksek verimlilik ve termal kararlılık için tasarlanmıştır.",
        "nv_btn_arch": "🔬 Açık Kaynak Mimariyi İncele ↗",
        "nv_c1_t": "🚀 CUDA FP16 & TF32 Tensor Cores",
        "nv_c1_d": "Ampere / Ada / Blackwell mimarilerinde otomatik TF32 hızlandırma ve 64-adım Ultra difüzyon desteği.",
        "nv_c2_t": "🌡️ Canlı NVML (nvml.dll) Termal Kalkan",
        "nv_c2_d": "Alt-süreç açmadan doğrudan C-API üzerinden çekirdek sıcaklığı okur (75°C duraklat → 62°C devam et).",
        "nv_c3_t": "🛡️ 4 GB VRAM İzole Yan-Süreç & OOM Koruması",
        "nv_c3_d": "Kütüphane çakışmasız yan-süreç, otomatik VRAM boşaltma ve 4 GB kartlarda 16-adım akıllı kurtarma.",
        "nv_c4_t": "🔒 %100 Yerel Gizlilik & MIT Açık Kaynak",
        "nv_c4_d": "Sıfır telemetri, buluta bağımlılık olmadan yerel sentez, doğrulanabilir SHA256 ve açık kaynak kod.",
    },
    "en": {
        "nv_badge": "⚡ NVIDIA CUDA & GEFORCE RTX ARCHITECTURE",
        "nv_title": "Local Neural Speech Architecture Engineered for GeForce RTX",
        "nv_desc": "LumaVox Studio is engineered for end-to-end local AI audio production across NVIDIA CUDA GPUs—scaling automatically from 4 GB RTX laptop GPUs to 16–24 GB+ RTX workstations with zero cloud dependency.",
        "nv_btn_arch": "🔬 Inspect Open-Source Architecture ↗",
        "nv_c1_t": "🚀 CUDA FP16 & TF32 Tensor Cores",
        "nv_c1_d": "Automatic TF32 Tensor Core acceleration on Ampere, Ada & Blackwell GPUs with up to 64-step Ultra diffusion refinement.",
        "nv_c2_t": "🌡️ Direct NVML (nvml.dll) Thermal Shield",
        "nv_c2_d": "Sub-millisecond C-API GPU core temperature and VRAM telemetry (75°C auto-pause → 62°C auto-resume) for marathon batches.",
        "nv_c3_t": "🛡️ 4 GB VRAM Isolated Sidecar & OOM Guard",
        "nv_c3_d": "Conflict-free isolated sidecar subprocess, deterministic VRAM flushing, and automatic 16-step OOM recovery on 4 GB cards.",
        "nv_c4_t": "🔒 100% On-Device Privacy & MIT Open Source",
        "nv_c4_d": "Zero telemetry, offline neural inference, verifiable SHA256 + VirusTotal reports, and auditable GitHub source code.",
    },
    "ar": {
        "nv_badge": "⚡ معمارية NVIDIA CUDA وGEFORCE RTX",
        "nv_title": "بنية صوتية عصبية محلية مُحسَّنة لبطاقات GeForce RTX",
        "nv_desc": "صُمم LumaVox Studio للإنتاج الصوتي المحلي عبر بطاقات NVIDIA CUDA، ويتدرّج تلقائيًا من بطاقات 4 GB المحمولة حتى محطات العمل 16–24 GB+ بثبات حراري كامل.",
        "nv_btn_arch": "🔬 استعراض المعمارية مفتوحة المصدر ↗",
        "nv_c1_t": "🚀 تسريع CUDA FP16 وTF32 Tensor Cores",
        "nv_c1_d": "تسريع تلقائي على معماريات Ampere وAda وBlackwell مع دقة 64 خطوة فائقة.",
        "nv_c2_t": "🌡️ درع حراري مباشر عبر NVML (nvml.dll)",
        "nv_c2_d": "قراءة فورية لحرارة البطاقة الرسومية والذاكرة عبر C-API (إيقاف 75°C ← استئناف 62°C).",
        "nv_c3_t": "🛡️ عملية جانبية معزولة وحماية 4 GB VRAM",
        "nv_c3_d": "بيئة معزولة بلا تعارض مع تفريغ تلقائي للذاكرة واسترداد ذكي عند امتلاء VRAM.",
        "nv_c4_t": "🔒 خصوصية محلية 100% ورخصة MIT",
        "nv_c4_d": "دون تتبّع أو اعتماد سحابي، مع بصمة SHA256 وتقرير VirusTotal وشفرة مفتوحة بالكامل.",
    },
    "es": {
        "nv_badge": "⚡ ARQUITECTURA NVIDIA CUDA Y GEFORCE RTX",
        "nv_title": "Arquitectura Vocal Neuronal Local Optimizada para GeForce RTX",
        "nv_desc": "LumaVox Studio escala automáticamente en todo el ecosistema NVIDIA CUDA, desde portátiles GeForce RTX de 4 GB VRAM hasta estaciones de trabajo de 16–24 GB+ sin depender de la nube.",
        "nv_btn_arch": "🔬 Ver Arquitectura de Código Abierto ↗",
        "nv_c1_t": "🚀 CUDA FP16 y Tensor Cores TF32",
        "nv_c1_d": "Aceleración automática TF32 en arquitecturas Ampere, Ada y Blackwell con refinamiento Ultra de 64 pasos.",
        "nv_c2_t": "🌡️ Escudo Térmico Directo NVML (nvml.dll)",
        "nv_c2_d": "Telemetría directa por C-API de temperatura y VRAM (pausa automática a 75°C → reanudación a 62°C).",
        "nv_c3_t": "🛡️ Sidecar Aislado 4 GB VRAM y Protección OOM",
        "nv_c3_d": "Subproceso aislado sin conflictos, limpieza automática de VRAM y recuperación OOM en 16 pasos.",
        "nv_c4_t": "🔒 100% Privacidad Local y Código Abierto MIT",
        "nv_c4_d": "Cero telemetría, inferencia local sin conexión, verificación SHA256 + VirusTotal y código auditable.",
    },
    "fa": {
        "nv_badge": "⚡ معماری NVIDIA CUDA و GEFORCE RTX",
        "nv_title": "معماری صدای عصبی محلی بهینه‌شده برای GeForce RTX",
        "nv_desc": "LumaVox Studio برای تولید صوتی کاملاً محلی روی پردازشگرهای NVIDIA CUDA ساخته شده و از لپ‌تاپ‌های 4 GB RTX تا ایستگاه‌های کاری 16–24 GB+ به‌صورت خودکار مقیاس می‌گیرد.",
        "nv_btn_arch": "🔬 بررسی معماری متن‌باز ↗",
        "nv_c1_t": "🚀 شتاب CUDA FP16 و هسته‌های TF32 Tensor",
        "nv_c1_d": "شتاب‌دهی خودکار TF32 روی معماری‌های Ampere، Ada و Blackwell همراه با کیفیت ۶۴ گام فوق‌العاده.",
        "nv_c2_t": "🌡️ سپر حرارتی مستقیم NVML (nvml.dll)",
        "nv_c2_d": "خوانش مستقیم دمای GPU و حافظه VRAM از طریق C-API (توقف در 75°C ← ادامه در 62°C).",
        "nv_c3_t": "🛡️ محیط جانبی ایزوله 4 GB VRAM و محافظ OOM",
        "nv_c3_d": "اجرای بدون تداخل در فرآیند مجزا، آزادسازی خودکار VRAM و بازیابی هوشمند ۱۶ گام.",
        "nv_c4_t": "🔒 حریم خصوصی ۱۰۰٪ محلی و مجوز MIT",
        "nv_c4_d": "بدون ردیابی، اجرای آفلاین، کد SHA256 و گزارش VirusTotal قابل راستی‌آزمایی و سورس‌کد باز.",
    },
}

NEW_INIT_AND_HELPERS = """        let currentLang = "en";
        let currentFilter = "all";
        let currentLbIndex = 0;

        function detectBrowserLang() {
            const candidates = [];
            if (Array.isArray(navigator.languages) && navigator.languages.length) {
                candidates.push(...navigator.languages);
            }
            if (navigator.language) candidates.push(navigator.language);
            if (navigator.userLanguage) candidates.push(navigator.userLanguage);
            for (const raw of candidates) {
                const code = String(raw || "").trim().slice(0, 2).toLowerCase();
                if (I18N[code]) return code;
            }
            return "en";
        }

        function syncReleaseMetadata() {
            document.querySelectorAll('a[href*="LumaVox_Studio_Setup.exe"]').forEach(a => {
                a.href = RELEASE_CONFIG.downloadUrl;
            });
            const shaEl = document.getElementById("sha256-text");
            if (shaEl) {
                shaEl.textContent = RELEASE_CONFIG.setupSha256;
                const hashBox = shaEl.closest(".hash-box");
                if (hashBox && !document.getElementById("vt-report-link")) {
                    const vtRow = document.createElement("div");
                    vtRow.style.cssText = "margin-top:8px; padding-top:8px; border-top:1px solid rgba(51,65,85,0.65); font-size:0.78rem;";
                    const vtLink = document.createElement("a");
                    vtLink.id = "vt-report-link";
                    vtLink.href = RELEASE_CONFIG.vtUrl;
                    vtLink.target = "_blank";
                    vtLink.rel = "noopener";
                    vtLink.style.cssText = "color:var(--emerald-light); font-weight:700;";
                    vtRow.appendChild(vtLink);
                    hashBox.appendChild(vtRow);
                }
            }
        }

        function setLang(lang, persistChoice) {
            if (!I18N[lang]) lang = "en";
            currentLang = lang;
            if (persistChoice !== false) {
                try { localStorage.setItem("lumavox_web_lang", lang); } catch (e) {}
            }

            const dict = I18N[lang];
            const isRtl = (lang === "ar" || lang === "fa");
            document.documentElement.lang = lang;
            document.documentElement.dir = isRtl ? "rtl" : "ltr";
            if (dict.meta_title) document.title = dict.meta_title;
            const metaDesc = document.querySelector('meta[name="description"]');
            if (metaDesc && dict.meta_desc) metaDesc.setAttribute("content", dict.meta_desc);

            document.querySelectorAll("[data-i18n]").forEach(el => {
                const k = el.getAttribute("data-i18n");
                if (dict[k]) el.textContent = dict[k];
            });

            document.querySelectorAll(".lang-btn").forEach(btn => {
                btn.classList.toggle("active", btn.getAttribute("data-lang") === lang);
            });

            const vtLink = document.getElementById("vt-report-link");
            if (vtLink && dict.vt_label) vtLink.textContent = dict.vt_label;

            renderGallery();
            const lbModal = document.getElementById("lightbox-modal");
            if (lbModal && lbModal.classList.contains("active")) {
                updateLightboxView();
            }
        }

        function renderGallery() {
            const grid = document.getElementById("gallery-grid");
            if (!grid) return;
            const shotsDict = (I18N[currentLang] && I18N[currentLang].shots) || I18N.en.shots;
            grid.innerHTML = "";

            SHOTS_META.forEach((item, idx) => {
                if (currentFilter !== "all" && item.cat !== currentFilter) return;
                const cap = shotsDict[item.key] || I18N.en.shots[item.key] || item.src;
                const card = document.createElement("div");
                card.className = "glass-card glass-card-hover gallery-card";
                card.onclick = () => openLightbox(idx);
                card.innerHTML =
                    '<div class="gallery-img-wrap">' +
                        '<span class="gallery-num mono">#' + String(idx + 1).padStart(2, "0") + '</span>' +
                        '<img src="' + item.src + '" alt="' + cap.split('"').join("&quot;") + '" loading="lazy" class="gallery-img">' +
                    '</div>' +
                    '<div class="gallery-title">' + cap + '</div>';
                grid.appendChild(card);
            });
        }

        function filterGallery(cat) {
            currentFilter = cat;
            document.querySelectorAll(".filter-btn").forEach(btn => {
                btn.classList.toggle("active", btn.getAttribute("data-filter") === cat);
            });
            renderGallery();
        }

        function updateLightboxView() {
            const item = SHOTS_META[currentLbIndex];
            const shotsDict = (I18N[currentLang] && I18N[currentLang].shots) || I18N.en.shots;
            const imgEl = document.getElementById("lightbox-img");
            if (imgEl) {
                imgEl.classList.remove("zoomed");
                imgEl.src = item.src;
            }
            document.getElementById("lightbox-counter").textContent = (currentLbIndex + 1) + " / " + SHOTS_META.length;
            document.getElementById("lightbox-caption").textContent = shotsDict[item.key] || item.src;
        }

        function openLightbox(idx) {
            currentLbIndex = ((idx % SHOTS_META.length) + SHOTS_META.length) % SHOTS_META.length;
            updateLightboxView();
            document.getElementById("lightbox-modal").classList.add("active");
            document.body.style.overflow = "hidden";
        }

        function closeLightbox() {
            const imgEl = document.getElementById("lightbox-img");
            if (imgEl) imgEl.classList.remove("zoomed");
            document.getElementById("lightbox-modal").classList.remove("active");
            document.body.style.overflow = "";
        }

        function changeLightbox(delta) {
            currentLbIndex = (currentLbIndex + delta + SHOTS_META.length) % SHOTS_META.length;
            updateLightboxView();
        }

        function bindAllScreenshots() {
            document.querySelectorAll("img").forEach(img => {
                if (img.id === "lightbox-img") return;
                const srcAttr = img.getAttribute("src") || "";
                const idx = SHOTS_META.findIndex(s => s.src.toLowerCase() === srcAttr.toLowerCase());
                if (idx >= 0) {
                    img.style.cursor = "zoom-in";
                    const host = img.closest(".window-frame, .shot-card, .gallery-card") || img;
                    if (!host.getAttribute("onclick")) {
                        host.onclick = () => openLightbox(idx);
                    }
                }
            });
            const lbImg = document.getElementById("lightbox-img");
            if (lbImg) {
                lbImg.onclick = (e) => {
                    e.stopPropagation();
                    lbImg.classList.toggle("zoomed");
                };
            }
        }

        function copySha256() {
            const hash = (document.getElementById("sha256-text")?.textContent || RELEASE_CONFIG.setupSha256).trim();
            const btn = document.getElementById("copy-sha-btn");
            const dict = I18N[currentLang] || I18N.en;
            const onOk = () => {
                if (!btn) return;
                btn.textContent = dict.btn_copied || "✅";
                setTimeout(() => { btn.textContent = dict.btn_copy_sha || "📋"; }, 2200);
            };
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(hash).then(onOk).catch(() => {});
            } else {
                const ta = document.createElement("textarea");
                ta.value = hash;
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
                onOk();
            }
        }

        document.getElementById("lightbox-modal")?.addEventListener("click", (e) => {
            if (e.target.id === "lightbox-modal") closeLightbox();
        });

        document.addEventListener("keydown", (e) => {
            const modal = document.getElementById("lightbox-modal");
            if (!modal || !modal.classList.contains("active")) return;
            if (e.key === "Escape") closeLightbox();
            if (e.key === "ArrowRight") changeLightbox(1);
            if (e.key === "ArrowLeft") changeLightbox(-1);
        });

        (function initPage() {
            syncReleaseMetadata();
            bindAllScreenshots();
            let initialLang = detectBrowserLang();
            let persist = false;
            try {
                const urlLang = (new URLSearchParams(window.location.search).get("lang") || "").slice(0, 2).toLowerCase();
                const saved = localStorage.getItem("lumavox_web_lang");
                if (urlLang && I18N[urlLang]) {
                    initialLang = urlLang;
                    persist = true;
                } else if (saved && I18N[saved]) {
                    initialLang = saved;
                }
            } catch (e) {}
            setLang(initialLang, persist);
        })();"""


def verify_js_strings_and_braces(html: str) -> None:
    m = re.search(r'<script data-cfasync="false">(.*)</script>', html, re.S)
    if not m:
        raise RuntimeError("<script> bloğu bulunamadı!")
    js_code = m.group(1)

    in_str = None
    esc = False
    stack = []
    pairs = {"{": "}", "(": ")", "[": "]"}
    for ln_no, line in enumerate(js_code.splitlines(), 1):
        i = 0
        while i < len(line):
            ch = line[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == in_str:
                    in_str = None
            else:
                if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                    break
                elif ch in ('"', "'", "`"):
                    in_str = ch
                elif ch in pairs:
                    stack.append((ch, ln_no))
                elif ch in pairs.values():
                    if not stack or pairs[stack[-1][0]] != ch:
                        raise AssertionError(f"Eşleşmeyen {ch} (JS satır {ln_no})")
                    stack.pop()
            i += 1
        if in_str in ('"', "'"):
            raise AssertionError(f"Kapatılmamış string ({in_str}) JS satır {ln_no}: {line[:90]}")

    if stack or in_str is not None:
        raise AssertionError(f"Kapanmamış parantez/blok: {stack}")

    html_keys = sorted(set(re.findall(r'data-i18n="([^"]+)"', html)))
    markers = {
        "tr": js_code.index("            tr: {"),
        "en": js_code.index("            en: {"),
        "ar": js_code.index("            ar: {"),
        "es": js_code.index("            es: {"),
        "fa": js_code.index("            fa: {"),
        "end": js_code.index("        I18N.tr.vt_label"),
    }
    order = ["tr", "en", "ar", "es", "fa", "end"]
    for i in range(5):
        lg = order[i]
        seg = js_code[markers[lg]:markers[order[i + 1]]]
        found = set(re.findall(r'\b([a-z0-9_]+)\s*:', seg))
        miss = [k for k in html_keys if k not in found and k != "vt_label"]
        miss_shots = [f"s{j:02d}" for j in range(1, 23) if f"s{j:02d}" not in found]
        if miss or miss_shots:
            raise AssertionError(f"[{lg}] Eksik anahtar: {miss} | Eksik ekran: {miss_shots}")


def main() -> int:
    if not HTML_PATH.is_file():
        print(f"HATA: {HTML_PATH} bulunamadı! Lütfen bu betiği index.html ile aynı klasöre koyup çalıştırın.")
        return 1

    html = HTML_PATH.read_text(encoding="utf-8")

    html = re.sub(
        r'(eng_desc:\s*"[^"\r\n]*والألمانية)\r?\n\s*\.",',
        r'\1.",',
        html,
    )

    html = html.replace(
        "https://github.com/muallimun/LumaVox-Studio/releases/latest/download/LumaVox_Studio_Setup.exe",
        DOWNLOAD_URL,
    )
    html = html.replace(
        "59B07E4013490E971E3C17FEDAADD3B84A86B8F19C72EA08DFFD6CA15CD38FE5",
        SETUP_SHA256,
    )

    if 'id="vt-report-link"' not in html:
        sha_div = f'<div class="hash-value mono" id="sha256-text">{SETUP_SHA256}</div>'
        vt_static = (
            sha_div
            + '\n                            <div style="margin-top:8px; padding-top:8px; border-top:1px solid rgba(51,65,85,0.65); font-size:0.78rem;">'
            + f'\n                                <a id="vt-report-link" href="{VT_URL}" target="_blank" rel="noopener" style="color:var(--emerald-light); font-weight:700;" data-i18n="vt_label">🛡️ Ana Çalıştırılabilir Dosya VirusTotal Raporu (LumaVoxStudio.exe — 80.65 MB): 58/60 Temiz ↗</a>'
            + '\n                            </div>'
        )
        html = html.replace(sha_div, vt_static, 1)

    if 'rel="canonical"' not in html:
        html = html.replace(
            '<meta property="og:type" content="website">',
            f'<link rel="canonical" href="{PAGE_URL}">\n    <meta property="og:type" content="website">\n    <meta property="og:url" content="{PAGE_URL}">',
            1,
        )
    html = html.replace(
        '<meta property="og:image" content="Screenshot_22.png">',
        f'<meta property="og:image" content="{OG_IMAGE_URL}">\n'
        '    <meta name="twitter:card" content="summary_large_image">\n'
        '    <meta name="twitter:title" content="LumaVox Studio v2.0.0 — 24kHz Multilingual Neural Voice Design &amp; Cloning Studio">\n'
        '    <meta name="twitter:description" content="7 Neural TTS Engines, NVIDIA CUDA/TF32 &amp; NVML Thermal Shield, 7 Synthesis Languages, Expressive Tags &amp; 24kHz LUFS/Raw Mastering.">\n'
        f'    <meta name="twitter:image" content="{OG_IMAGE_URL}">',
    )

    if '"softwareRequirements"' not in html:
        html = html.replace(
            '"applicationCategory": "MultimediaApplication",',
            '"applicationCategory": "MultimediaApplication",\n'
            f'      "url": "{PAGE_URL}",\n'
            '      "softwareRequirements": "Windows 10/11 (64-bit), NVIDIA CUDA GPU (4 GB to 24 GB+ VRAM) recommended; CPU/Cloud supported",\n'
            f'      "license": "{GITHUB_URL}/blob/main/LICENSE",\n'
            '      "featureList": "7 Neural TTS Engines, Zero-Reference Voice Design, Custom Voice Cloning, NVIDIA CUDA FP16/TF32 Tensor Core Acceleration, Real-Time NVML Thermal Shield, 24kHz -18.5 LUFS & Raw Mastering",',
            1,
        )

    if ".nvidia-showcase" not in html:
        html = html.replace("    </style>", NVIDIA_CSS + "    </style>", 1)

    if 'id="nvidia-rtx"' not in html:
        anchor_eng_end = "            </div>\n        </div>\n    </section>\n\n    <!-- İNDİRME VE SHA256 DOĞRULAMA MERKEZİ -->"
        if anchor_eng_end not in html:
            raise RuntimeError("#engines bölüm sonu bulunamadı!")
        html = html.replace(
            anchor_eng_end,
            "            </div>\n" + NVIDIA_SECTION_HTML + "        </div>\n    </section>\n\n    <!-- İNDİRME VE SHA256 DOĞRULAMA MERKEZİ -->",
            1,
        )

    html = html.replace("\t\t\tfa: {", "            fa: {")
    for lg, pairs in NV_I18N.items():
        if f'nv_badge: "{pairs["nv_badge"]}"' in html:
            continue
        extra_lines = ",\n".join(f'                {k}: "{v}"' for k, v in pairs.items())
        pat_lg = re.compile(rf'(            {lg}: \{{.*?)(\n                shots: \{{)', re.S)
        m_lg = pat_lg.search(html)
        if not m_lg:
            raise RuntimeError(f"I18N.{lg}.shots bulunamadı!")
        html = html[:m_lg.start(2)] + "\n" + extra_lines + "," + html[m_lg.start(2):]

    js_pat = re.compile(
        r'        let currentLang = "(?:tr|en)";.*?\)\(\);',
        re.S,
    )
    if not js_pat.search(html):
        raise RuntimeError("JavaScript başlatma bloğu bulunamadı!")
    html = js_pat.sub(lambda _m: NEW_INIT_AND_HELPERS, html, count=1)

    verify_js_strings_and_braces(html)

    with open(HTML_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)

    print("==================================================================")
    print("[index.html BAŞARIYLA ONARILDI VE YAYINA HAZIRLANDI!]")
    print("1) Kırık JS satır sonu onarıldı -> Dil seçici, 22'li galeri ve tıklayınca büyütme (Lightbox) aktif!")
    print("2) Tarayıcı dili algılama eklendi (TR/EN/AR/ES/FA; diğer tüm dillerde otomatik EN).")
    print("3) v2.0.0 indirme linkleri, SHA256, VirusTotal (58/60), SEO & NVIDIA RTX/CUDA vitrini eklendi.")
    print("==================================================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())