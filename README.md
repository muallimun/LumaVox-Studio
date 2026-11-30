# 🎙️ LumaVox Studio (v2.0)

**24kHz Multilingual Neural Voice Design, Zero-Shot Voice Cloning, Multi-Role Dialogue & Batch TTS Production Studio**

[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-0284c7.svg)](https://www.python.org/)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52.svg)](https://pypi.org/project/PySide6/)
[![Audio: 24kHz Mastering](https://img.shields.io/badge/Audio-24kHz%20LUFS%20%26%20Raw-7c3aed.svg)](#studio-dsp--acoustic-architecture)
[![GPU: NVIDIA CUDA](https://img.shields.io/badge/GPU-NVIDIA%20CUDA%20(4GB%2B%20Ready)-76B900.svg)](https://developer.nvidia.com/cuda-zone)

> 🌍 **5 UI Languages & 7 Synthesis Languages:** Native interface in **English, Türkçe, العربية, Español, فارسی** (with automatic `Qt.AlignAbsolute` RTL/LTR switching) and neural speech synthesis across **Arabic, English, Turkish, Spanish, Persian, French, and German**. Developed by **[Muallimun EdTech](https://www.muallimun.com)**.

---

## ✨ Highlights & Core Capabilities

- **🧠 7 Integrated Neural TTS Engines (Offline GPU/CPU & Instant Cloud):**
  1. **🎨 OmniVoice 0.6B (`k2-fsa/OmniVoice`):** 600+ language Zero-Reference Voice Design (`Child, Teenager, Young Adult, Middle-Aged, Elderly, Whisper`, pitch control, deterministic speaker seeds) & custom voice cloning via an isolated sidecar subprocess (`Transformers 5.x` + `HiggsAudioV2` 24kHz).
  2. **⭐ Spark-TTS (`IbrahimSalah/Arabic-TTS-Spark`):** Dedicated 24kHz BiCodec reference cloning engine for Classical & Modern Standard Arabic (MSA) with strict diacritic/mahraj fidelity.
  3. **🎭 Chatterbox Multilingual (`ResembleAI`):** High-naturalness 23-language neural synthesis & custom voice cloning with native emotion exaggeration control and language-matched dry studio anchors.
  4. **⚡ Kokoro-82M (`hexgrad/Kokoro-82M`):** Ultra-fast continuous-wave (`StyleTTS2`) local synthesis on CPU/GPU for English, Spanish, and French.
  5. **🇮🇷 Meta MMS-TTS Persian (`facebook/mms-tts-fas`):** Lightweight offline neural VITS engine for Persian.
  6. **🗣️ Coqui XTTS v2:** 17-language alternative studio speaker & voice cloning engine.
  7. **☁️ Fast Direct Neural TTS (`Edge-TTS`):** Zero-VRAM instant `+0Hz` cloud neural voices across 100+ languages.
- **🎭 Engine-Aware Expressive Speech & Pronunciation Lexicon:**
  - Inline non-spoken tags: `[pause]`, `[pause 500ms]`, `[pause 1s]`, `[emphasis]...[/emphasis]`, `[slow]...[/slow]`, `[fast]...[/fast]`, `[spell]...[/spell]`, `[[custom reading]]`, `[emotion:excited/calm/serious/sad]`, and `[laughter]` / `[sigh]`.
  - Automatic capability gating disables unsupported emotion/reaction tags per engine.
  - Persistent multilingual **Pronunciation Lexicon** with **W3C PLS (`.pls` XML)** and `.json` import/export.
- **🎚️ Studio DSP & Acoustic Architecture:**
  - **Pure 24kHz Signal Path:** Speech-gated phrase leveler (`400 ms` window, zero noise-floor pumping), **ITU-R BS.1770-4 (`-18.5 LUFS`)** loudness normalization, `O(n)` lookahead peak ceiling (`-1.0 dBFS`), **1024-point FFT Spectral Room-Tone** gap filling, dry reference preparation (`v10_dry`), and one-click **Raw Model Output (`-2.0 dBFS`)** bypass.
  - **Lossless Studio Formats:** Export in `16-bit PCM WAV`, `24-bit Studio WAV`, `32-bit Float WAV`, or `192 kbps MP3`.
- **📦 High-Volume Batch & Multi-Role Dialogue Production:**
  - Import/export `.xlsx` (with built-in 2nd-sheet tag guide), `.csv`, `.json`, and `.txt` queues backed by **SQLite WAL Checkpoint v2** crash-safe resume and **4D Acoustic QA** verification.
  - **8 Built-in Roles + Custom Voice Pool:** Conflict-free speaker casting across Adult Male/Female and Boy/Girl roles, plus one-click *Lock Designed Voice to Pool*.
- **🌡️ Real-Time NVIDIA GPU Thermal Shield (`nvml.dll`):** Live GPU core temperature & VRAM telemetry with automatic cooldown pauses (`75°C pause -> 62°C resume`) and smooth operation on **4 GB Laptop GPUs** (`RTX 3050 Ti`).

---


> **Dependency & 4 GB VRAM Architecture Note:** The main studio environment pins `transformers==4.48.3` (for `Spark-TTS`, `MMS-TTS`, and `XTTS v2`), while `OmniVoice 0.6B` runs inside an isolated `.venvs/omnivoice_env` sidecar worker (`transformers>=5.x`) with zero package conflicts. On **4 GB VRAM GPUs**, `Spark-TTS`, `Kokoro-82M`, `MMS-TTS`, and `Direct TTS` run effortlessly; `OmniVoice 0.6B` runs in FP16 with automatic 16-step OOM recovery (6 GB+ VRAM is recommended for long single-pass diffusion paragraphs).

## 🗂️ Project Structure

```text
LumaVox_Studio/
├── main.py                      # Safe launcher, CUDA Python 3.12 auto-handoff & single-instance lock
├── baslat_lumavox.bat           # One-click Windows Python 3.12 + CUDA launcher
├── locales/                     # Synchronized 5-language UI packs (en, tr, ar, es, fa)
├── config/                      # Presets, voice pool, pronunciation lexicon & SQLite checkpoints
├── core/                        # 7-engine orchestrator, OmniVoice sidecar, DSP, phonetics & batch worker
└── ui/                          # 5-tab PySide6 studio interface, expressive tools, wizard & guides
```

---

## 🚀 Quick Start (Windows / Linux)

1. **Install Python 3.12 & CUDA PyTorch (recommended for NVIDIA GPUs):**
   ```powershell
   git clone https://github.com/muallimun/LumaVox-Studio.git
   cd LumaVox-Studio
   py -3.12 -m pip install torch==2.5.1+cu121 torchaudio==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121
   py -3.12 -m pip install -r requirements.txt
   ```
2. **Optional Engines & FFmpeg:** Launch the app and click **`⚙️ Models & Setup`** in the top bar to install `OmniVoice 0.6B` (auto-isolated inside `.venvs/omnivoice_env`), `Spark-TTS`, `Chatterbox`, `Kokoro-82M`, `MMS-TTS`, or `FFmpeg` with one click.
3. **Run LumaVox Studio:**
   ```powershell
   .\baslat_lumavox.bat
   # or: py -3.12 main.py
   ```

---

## 🇹🇷 Türkçe Özet
**LumaVox Studio v2.0**; eğitimciler, yayınevleri ve içerik üreticileri için geliştirilmiş **7 ses motorlu, 7 sentez dilli (`AR, TR, EN, ES, FA, FR, DE`) ve 5 arayüz dilli** 24kHz yapay zeka ses tasarımı, sıfır-örneklem ses klonlama, çoklu rol diyalog ve toplu seslendirme stüdyosudur. Sıfır-referans çocuk/genç/yetişkin/yaşlı ses tasarımı, ifade etiketleri, W3C telaffuz sözlüğü, `-18.5 LUFS` saf sinyal işleme ve canlı NVIDIA GPU termal koruma kalkanı sunar.

## 🇸🇦 ملخص بالعربية
**استوديو لوما فوكس (LumaVox Studio v2.0)** هو منصة احترافية مفتوحة المصدر لتصميم الأصوات بالذكاء الاصطناعي واستنساخها بدقة `24kHz` عبر **7 محركات صوتية** و**7 لغات نطق**، مع دعم كامل للتشكيل التلقائي وأحكام الوقف والوصل في العربية الفصحى، ووسوم التعبير والوقف، ومعالجة صوتية نقية بمعيار `-18.5 LUFS` وحماية حرارية ذكية لمعالجات NVIDIA RTX.

---

## 📄 License & Responsible AI
- **Application Source Code:** Licensed under the [MIT License](LICENSE).
- **Neural TTS Weights:** Governed by their respective upstream model licenses shown inside **`⚙️ Models & Setup`**.
- **Ethical Voice Cloning:** Explicit speaker consent is mandatory before cloning any real person's voice. See [SECURITY.md](SECURITY.md).
