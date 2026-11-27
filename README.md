# 🎙️ LumaVox Studio (v2.0)

**Offline-Capable 24kHz Neural Voice Cloning, Multi-Role Dialogue & Batch TTS Production Studio**

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52.svg)](https://pypi.org/project/PySide6/)
[![GPU: NVIDIA CUDA](https://img.shields.io/badge/GPU-NVIDIA%20CUDA%20%2F%20RTX-76B900.svg)](https://developer.nvidia.com/cuda-zone)

> 🌍 **Languages:** Built-in multilingual interface (**English, Türkçe, العربية, Español, فارسی**) with automatic Right-to-Left (RTL) layout switching. Developed by **[Muallimun EdTech](https://www.muallimun.com)**.

---

## ✨ Key Capabilities

- **📦 High-Volume Batch Audio Production:** Import hundreds of rows from `.xlsx`, `.json`, `.csv`, or `.txt` files with **SQLite WAL Checkpoint v2** crash-safe resume protection.
- **🎭 Multi-Role Dialogue & Long-Text Studio:** Automatic conflict-free speaker casting across **8 studio-calibrated 24kHz reference voices** (Adult Male/Female, Boy/Girl) plus custom zero-shot voice cloning.
- **🌡️ Real-Time NVIDIA GPU Thermal Shield (`nvml.dll`):** Live GPU core temperature & VRAM telemetry with automatic thermal throttling (`75°C pause -> 62°C resume`) and 4-tier VRAM scaling (smooth operation even on **4 GB Laptop GPUs** like RTX 3050 Ti).
- **🎚️ 5-Layer 24kHz Studio DSP Mastering & 4D Acoustic QA:** Edge-padded RMS noise gate, Butterworth high/low-pass filters, soft-knee drive, Gated-RMS loudness normalization, and automated 4D crackle/truncation detection.
- **🕌 Specialized Classical/MSA Phonetics Engine:** Context-aware Arabic *Waqf/Wasl* (pause/liaison) preview, solar assimilation, and hybrid *Tashkeel* (diacritization) assistant.

---

## 🗂️ Modular Architecture

```text
LumaVox-Studio/
├── main.py                      # Safe launcher, DPI scaling & single-instance mutex
├── locales/                     # UI language packs (en, tr, ar, es, fa)
├── assets/voices/               # 8 built-in 24kHz studio reference voices
├── config/                      # Factory DSP presets & voice pool configuration
├── core/                        # Synthesis engines, DSP mastering, SQLite batch worker & i18n
├── ui/                          # Modular PySide6 studio tabs, waveform visualizer & dialogs
└── packaging/                   # PyInstaller (.spec) & Inno Setup (.iss) build scripts
```

---

## 🚀 Quick Start (From Source)

1. **Clone the repository & install dependencies** (Python 3.12+ recommended):
   ```powershell
   git clone https://github.com/muallimun/LumaVox-Studio.git
   cd LumaVox-Studio
   pip install -r requirements.txt
   ```
2. **FFmpeg Setup (for 192kbps MP3 & True-Peak Limiter):** Place `ffmpeg.exe` inside the `tools/` folder or ensure `ffmpeg` is available on your system `PATH`.
3. **Launch LumaVox Studio:**
   ```powershell
   python main.py
   ```

---

## 🇹🇷 Türkçe Özet
**LumaVox Studio**, dil eğitimcileri, ders kitabı yazarları ve dijital içerik üreticileri için geliştirilmiş açık kaynaklı, çevrimdışı çalışabilen **24kHz Yapay Zeka Ses Klonlama, Çoklu Rol Diyalog ve Toplu Seslendirme Stüdyosudur**. Canlı NVIDIA GPU Sıcaklık Kalkanı, 5 katmanlı DSP ses işleme ve 5 dilli arayüz desteği sunar.

## 🇸🇦 ملخص بالعربية
**استوديو لوما فوكس (LumaVox Studio)** هو منصة مفتوحة المصدر تعمل محلياً لاستنساخ الصوت بالذكاء الاصطناعي بدقة 24kHz، وتوليد الحوارات متعددة الشخصيات والنصوص التعليمية الطويلة مع معالجة صوتية احترافية وحماية حرارية ذكية لمعالجات NVIDIA RTX.

---

## 📄 License & Ethical AI Notice
- **Source Code:** Licensed under the [MIT License](LICENSE).
- **Downloadable Neural Models:** Subject to their respective upstream licenses displayed inside the Model Manager.
- **Responsible Voice Cloning:** Users must obtain explicit consent before cloning any living person's voice. See [SECURITY.md](SECURITY.md).
