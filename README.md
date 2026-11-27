# 🎙️ LumaVox Studio (v2.0)

**Multilingual 24kHz Neural Voice Cloning, Multi-Role Dialogue & Batch Audio Production Studio**
*Developed by [Muallimun EdTech](https://www.muallimun.com) • Powered by NVIDIA CUDA & PySide6*

---

## 🌍 Overview

**LumaVox Studio** is an open-source, offline-capable desktop AI voice production studio designed for language educators, textbook authors, e-learning developers, and content creators.

### ✨ Core Highlights
- **📦 High-Volume Batch Synthesis:** Convert hundreds of Excel (`.xlsx`), JSON, CSV, or TXT rows into studio-grade audio with SQLite WAL Checkpoint v2 resume protection.
- **🎭 Multi-Role Dialogue & Long-Text Studio:** Automatic conflict-free character casting across 8 built-in 24kHz reference voices + custom voice cloning.
- **🌡️ Real-Time NVIDIA GPU Thermal Shield (`nvml.dll`):** Live GPU core temperature telemetry with automatic cooling pauses (75°C / 62°C) and 4-tier VRAM scaling (from 4 GB laptop GPUs up to 12 GB+ workstation GPUs).
- **🎚️ 5-Layer 24kHz DSP Mastering & 4D Acoustic QA:** Edge-padded RMS noise gate, Butterworth filters, Gated RMS loudness matching, and 4-dimensional speech/crackle verification.
- **🌐 Multilingual Interface & On-Demand TTS Engines:** Native UI support (EN, TR, AR, ES, FA with automatic RTL layout) and one-click model downloader.

---

## 🛠️ Development Setup (From Source)

1. Clone this repository and install dependencies (Python 3.12+ recommended):
   ```powershell
   pip install -r requirements.txt
   ```
2. Place `ffmpeg.exe` in the `tools/` (or project root) directory for MP3 mastering.
3. Run the studio:
   ```powershell
   python main.py
   ```

## 📄 License
Source code is licensed under the **MIT License**. Third-party downloadable neural TTS weights are subject to their respective model licenses displayed in the in-app Model Manager.
