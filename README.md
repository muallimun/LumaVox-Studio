# 🎙️ LumaVox Studio (v2.0.0)

**24kHz Multilingual Neural Voice Design, Zero-Shot Voice Cloning, Multi-Role Dialogue & Batch TTS Production Studio**

[![Release: v2.0.0](https://img.shields.io/badge/Release-v2.0.0-10b981.svg)](https://github.com/muallimun/LumaVox-Studio/releases/tag/v2.0.0)
[![YouTube Demo](https://img.shields.io/badge/YouTube-Official%20Demo%20(1%3A57)-FF0000?logo=youtube&logoColor=white)](https://youtu.be/nvybK9xSmRA)
[![Website](https://img.shields.io/badge/Website-muallimun.com%2FLumaVox--Studio-0284c7.svg)](https://muallimun.com/LumaVox-Studio/?lang=en)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-0284c7.svg)](https://www.python.org/)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52.svg)](https://pypi.org/project/PySide6/)
[![GPU: NVIDIA CUDA & TF32](https://img.shields.io/badge/GPU-NVIDIA%20RTX%20%7C%20CUDA%204GB--24GB%2B-76B900.svg)](#nvidia-cuda--geforce-rtx-architecture)
<!-- LUMAVOX_EXTRA_BADGES_START -->[![YouTube TR Demo](https://img.shields.io/badge/YouTube-T%C3%BCrk%C3%A7e%20Tan%C4%B1t%C4%B1m-FF0000?logo=youtube&logoColor=white)](https://youtu.be/7kccBoXC1mw) [![AlternativeTo](https://img.shields.io/badge/AlternativeTo-Live%20Listing-0088cc?logo=alternativeto&logoColor=white)](https://alternativeto.net/software/lumavox-studio/about/)<!-- LUMAVOX_EXTRA_BADGES_END -->

<!-- LUMAVOX_TR_VIDEO_ALT_START -->
<div align="center">

### 🇹🇷 Türkçe Tanıtım & Canlı Fasih Arapça Demo  •  🌐 Official AlternativeTo Listing

<a href="https://www.youtube.com/watch?v=7kccBoXC1mw" target="_blank">
  <img src="https://img.youtube.com/vi/7kccBoXC1mw/maxresdefault.jpg" alt="LumaVox Studio v2.0.0 — Türkçe Tanıtım ve Canlı Fasih Arapça Demo" width="760" style="border-radius:12px;" />
</a>

<p>
  <a href="https://youtu.be/7kccBoXC1mw"><strong>🎬 Türkçe Tanıtım Videosunu İzle (YouTube)</strong></a>
  &nbsp;•&nbsp;
  <a href="https://youtu.be/nvybK9xSmRA"><strong>🎬 Watch English Walkthrough (YouTube)</strong></a>
  &nbsp;•&nbsp;
  <a href="https://alternativeto.net/software/lumavox-studio/about/"><strong>⭐ LumaVox Studio on AlternativeTo.net</strong></a>
</p>

> **Yayında / Now Live on AlternativeTo:** LumaVox Studio resmi olarak **[AlternativeTo.net](https://alternativeto.net/software/lumavox-studio/about/)** yazılım dizininde yayınlanmıştır — sayfayı ziyaret ederek inceleyebilir ve beğeni (*Like*) bırakabilirsiniz.

</div>
<!-- LUMAVOX_TR_VIDEO_ALT_END -->

> 🎬 **Official Video Demo (100% Local RTX Voices):** **[Watch the 2-Minute Studio Walkthrough on YouTube](https://youtu.be/nvybK9xSmRA)**
>
> 🌐 **Official Website & 22-Screen Interactive Gallery:** **[muallimun.com/LumaVox-Studio](https://muallimun.com/LumaVox-Studio/?lang=en)**
>
> 🌍 **5 UI Languages & 7 Synthesis Languages:** Native interface in **English, Türkçe, العربية, Español, فارسی** (automatic `Qt.AlignAbsolute` RTL/LTR switching) and neural speech synthesis across **Arabic, English, Turkish, Spanish, Persian, French, and German**. Developed by **[Muallimun EdTech](https://www.muallimun.com)**.

[![LumaVox Studio v2.0.0 Main Workspace](https://muallimun.com/LumaVox-Studio/Screenshot_22.png)](https://youtu.be/nvybK9xSmRA)

---

## ⬇️ Download & Security Verification (Windows 10/11 x64)

Download the all-in-one Windows installer (bundles Python 3.12, PyTorch CUDA, PySide6, FFmpeg, and 8 built-in studio reference voices — no UAC admin prompt required):

* **Windows Installer:** **[Download `LumaVox_Studio_Setup.exe` (1.70 GB)](https://github.com/muallimun/LumaVox-Studio/releases/download/v2.0.0/LumaVox_Studio_Setup.exe)**
* **Release Notes:** **[GitHub Release v2.0.0](https://github.com/muallimun/LumaVox-Studio/releases/tag/v2.0.0)**
* **Official Video Demo:** **[Watch on YouTube (`1:57`)](https://youtu.be/nvybK9xSmRA)**

| File | Size | SHA256 Checksum | VirusTotal |
| :--- | :--- | :--- | :--- |
| **`LumaVox_Studio_Setup.exe`** *(Windows Installer)* | 1.70 GB | `29B69DF6AAAD4575B6F014198411CB7F75C24706E069B314293C6EB7D001DB60` | *Exceeds 650 MB file upload limit* |
| **`LumaVoxStudio.exe`** *(Main Application Binary)* | 82.85 MB | `AFA583B06B557CF1424BE93A0BED11DC9BAE6AED787634ADB954965C291F20B9` | [View Report](https://www.virustotal.com/gui/file/afa583b06b557cf1424be93a0bed11dc9bae6aed787634adb954965c291f20b9) |

---

## ✨ Highlights & Core Capabilities

- **🧠 7 Integrated Neural TTS Engines (Offline GPU/CPU & Instant Cloud):**
  1. **🎨 OmniVoice 0.6B (`k2-fsa/OmniVoice`):** 600+ language Zero-Reference Voice Design (`Child, Teenager, Young Adult, Middle-Aged, Elderly, Whisper`, 7 one-click starting profiles, up to **64-Step Ultra Studio** refinement, deterministic speaker seeds) & custom voice cloning with RAM prompt caching inside an isolated sidecar subprocess.
  2. **⭐ Spark-TTS (`IbrahimSalah/Arabic-TTS-Spark`):** Dedicated 24kHz BiCodec reference cloning engine for Classical & Modern Standard Arabic (MSA) with strict diacritic/mahraj fidelity, *Medd al-'Iwad*, relative pronoun gemination, and *Waqf/Wasl* rules.
  3. **🎭 Chatterbox Multilingual (`ResembleAI`):** High-naturalness 23-language neural synthesis & custom voice cloning with native emotion exaggeration control.
  4. **🗣️ Coqui XTTS v2:** 17-language alternative studio speaker & voice cloning engine with bundled runtime configs.
  5. **⚡ Kokoro-82M (`hexgrad/Kokoro-82M`):** Ultra-fast continuous-wave (`StyleTTS2`) local synthesis on CPU/GPU for English, Spanish, and French with 20 ms raised-cosine crossfade.
  6. **🇮🇷 Meta MMS-TTS Persian (`facebook/mms-tts-fas`):** Lightweight offline neural VITS engine for Persian.
  7. **☁️ Fast Direct Neural TTS (`Edge-TTS`):** Zero-VRAM instant `+0Hz` cloud neural voices across 100+ languages — ready immediately out of the box.
- **🎭 Engine-Aware Expressive Speech, W3C Lexicon & Alphabet Teaching:**
  - Inline non-spoken tags: `[pause]`, `[pause 500ms]`, `[pause 1s]`, `[emphasis]...[/emphasis]`, `[slow]...[/slow]`, `[fast]...[/fast]`, `[spell]...[/spell]`, `[[custom reading]]`, `[emotion:excited/calm/serious/sad]`, and `[laughter]` / `[sigh]`, backed by automatic engine capability gating and a 5-card **Visual Expression Guide**.
  - Persistent 7-language **Pronunciation Lexicon** with atomic `.json` and standard **W3C PLS (`.pls` XML)** import/export.
  - Dedicated **Single-Letter / Alphabet & Arabic Harakah Teaching** across all 7 languages (`ض → ضَادْ.`, `بَ → بَهْ.`, `Ç, H, Ñ, گ, Y, ß`).
- **🎚️ Dual-Mode 24kHz Studio DSP & Mastering:**
  - **Pure 24kHz Broadcast Signal Path:** Speech-gated phrase leveler (`400 ms` window), **ITU-R BS.1770-4 (`-18.5 LUFS`)** loudness normalization, lookahead peak ceiling (`-1.0 dBFS`), **1024-point FFT Spectral Room-Tone** gap filling, **Smart Reference Window (`12s / 20s` transcript-aware)** preparation, and **4D Acoustic QA**.
  - **100% Raw Model Output Mode:** Uncheck *Even Out Volume* for bit-exact neural output without added EQ or leveling.
  - **Lossless Studio Formats:** Export in `16-bit PCM WAV`, `24-bit Studio WAV`, `32-bit Float WAV`, or `192 kbps MP3` *(FFmpeg bundled)*.
- **📦 High-Volume Batch, Long-Text & Multi-Role Dialogue Production:**
  - **140 Localized Batch Templates** (7 languages × 5 modes × `.xlsx / .csv / .json / .txt`, including localized 2nd-sheet Excel tag guides and RTL sheet view) backed by **SQLite WAL Checkpoint v2** crash-safe resume.
  - **8 Built-in Roles + Custom Voice Pool:** Conflict-free speaker casting across Adult Male/Female and Boy/Girl roles, automatic Role Anchoring, one-click *Save to Pool*, and custom merged **WAV (24kHz) / MP3** export in both Multi-Role Dialogue and Long-Text Studios.

---

## ⚡ NVIDIA CUDA & GeForce RTX Architecture

LumaVox Studio is engineered to scale automatically across the entire NVIDIA GeForce RTX & CUDA lineup with zero telemetry:

| Hardware Tier | VRAM Class | Automatic Runtime Optimizations |
| :--- | :--- | :--- |
| **🚀 Tier 1 — Pro Studio** | `12–24 GB+ VRAM` | Automatic **TF32 Tensor Core** acceleration (`Ampere / Ada / Blackwell`), **64-Step Ultra Studio** diffusion quality, and wide paragraph chunking. |
| **⚖️ Tier 2 — Balanced** | `7–10 GB VRAM` | Smooth multi-engine switching and balanced `32 / 48-step` studio synthesis. |
| **⚡ Tier 3 — Laptop Mode** | `4–6 GB VRAM` | Isolated sidecar subprocess (`.venvs/omnivoice_env`), deterministic VRAM flushing, FP16 inference, and automatic `16-step` OOM recovery. |
| **💻 Tier 4 — CPU & Cloud** | `0 MB VRAM` | GPU-free local synthesis via `Kokoro-82M` / `Meta MMS-TTS` and instant `Fast Direct Neural TTS`. |

* **Direct NVML (`nvml.dll`) Thermal Shield:** Sub-millisecond C-API GPU core temperature and VRAM telemetry with automatic cooldown pauses (`75°C pause → 62°C resume`) for long unattended batch renders.
* **Smart Engine Readiness:** Instant **Models & Setup** diagnostics and interactive guidance whenever an uncached local engine is selected.

---

## 🗂️ Project Structure

~~~text
LumaVox_Studio/
├── main.py                      # Safe launcher, CUDA Python 3.12 auto-handoff & single-instance lock
├── baslat_lumavox.bat           # One-click Windows Python 3.12 + CUDA launcher
├── locales/                     # Synchronized 5-language UI packs (en, tr, ar, es, fa)
├── config/                      # Presets, voice pool, pronunciation lexicon & SQLite checkpoints
├── core/                        # 7-engine orchestrator, OmniVoice sidecar, DSP, phonetics & batch worker
├── packaging/                   # PyInstaller (.spec) & Inno Setup (.iss) build configs
└── ui/                          # 5-tab PySide6 studio interface, expressive tools, wizard & guides
~~~

---

## 🚀 Run from Source (Windows / Linux)

1. **Install Python 3.12 & CUDA PyTorch (recommended for NVIDIA GPUs):**
~~~powershell
git clone https://github.com/muallimun/LumaVox-Studio.git
cd LumaVox-Studio
py -3.12 -m pip install torch==2.5.1+cu121 torchaudio==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121
py -3.12 -m pip install -r requirements.txt
~~~
2. **Optional Engines & FFmpeg:** Launch the app and click **`⚙️ Models & Setup`** in the top bar to install or verify `OmniVoice 0.6B` (auto-isolated inside `.venvs/omnivoice_env`), `Spark-TTS`, `Chatterbox`, `Coqui XTTS v2`, `Kokoro-82M`, `MMS-TTS`, or `FFmpeg`.
3. **Run LumaVox Studio:**
~~~powershell
.\baslat_lumavox.bat
# or: py -3.12 main.py
~~~

---

## 🇹🇷 Türkçe Özet
**LumaVox Studio v2.0.0**; eğitimciler, yayınevleri ve içerik üreticileri için geliştirilmiş **7 ses motorlu, 7 sentez dilli (`AR, TR, EN, ES, FA, FR, DE`) ve 5 arayüz dilli** 24kHz yapay zekâ ses tasarımı, sıfır-örneklem ses klonlama, çoklu rol diyalog ve toplu seslendirme stüdyosudur. Sıfır-referans çocuk/genç/yetişkin/yaşlı ses tasarımı, ifade etiketleri, W3C telaffuz sözlüğü, `-18.5 LUFS` / `%100 Raw` sinyal işleme ve canlı NVIDIA GPU termal koruma kalkanı sunar. Tanıtım videosu ve 22 ekranlık galeri: **[muallimun.com/LumaVox-Studio](https://muallimun.com/LumaVox-Studio/)** • **[YouTube Tanıtımı](https://youtu.be/nvybK9xSmRA)**

## 🇸🇦 ملخص بالعربية
**استوديو لوما فوكس (LumaVox Studio v2.0.0)** هو منصة احترافية مفتوحة المصدر لتصميم الأصوات بالذكاء الاصطناعي واستنساخها بدقة `24kHz` عبر **7 محركات صوتية** و**7 لغات نطق**، مع دعم كامل للتشكيل التلقائي وأحكام الوقف والوصل وتعليم الحروف الهجائية، ووسوم التعبير، ومعالجة صوتية نقية بمعيار `-18.5 LUFS` وحماية حرارية ذكية لمعالجات NVIDIA RTX. الموقع الرسمي والفيديو التعريفي: **[muallimun.com/LumaVox-Studio](https://muallimun.com/LumaVox-Studio/?lang=ar)** • **[فيديو يوتيوب](https://youtu.be/nvybK9xSmRA)**

---

## 📄 License & Responsible AI
- **Application Source Code:** Licensed under the [MIT License](LICENSE).
- **Neural TTS Weights:** Governed by their respective upstream model licenses clearly badged inside **`⚙️ Models & Setup`**.
- **Ethical Voice Cloning:** Explicit speaker consent is mandatory before cloning any real person's voice. See [SECURITY.md](SECURITY.md).