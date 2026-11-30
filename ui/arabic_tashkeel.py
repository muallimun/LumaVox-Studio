#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio - Hybrid Arabic Tashkeel Engine & Approval Dialog
"""

import os
import re
import time
import uuid
import json
import shutil
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QFont, QFontDatabase, QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QComboBox,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QStackedWidget,
    QLineEdit,
    QFileDialog,
    QMessageBox,
)

from core.config_manager import ConfigManager, PROJECT_ROOT
from core.studyo_motoru import (
    gpu_vram_durumu_getir,
    gpu_sicakligi_oku,
    arapca_harekeleri_soy,
    hareke_siralamasini_normallestir,
)

from ui.theme_and_params import (
    APP_VERSION,
    VARSAYILAN_GITHUB_REPO,
    DSP_VE_PRESET_PARAMETRE_REHBERI,
    ParametreBilgiDialog,
    oturum_arapca_font_boyutu_getir,
    oturum_arapca_font_boyutu_ayarla,
    profesyonel_arapca_font_ailesi_bul,
    profesyonel_arapca_font_olustur,
    studyo_tema_qss_olustur,
)
from ui.i18n_bridge import (
    tr,
    bind_text,
    bind_tooltip,
    bind_window_title,
    fix_direction,
    on_language_changed,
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

_OTURUMDA_HAREKE_UYARISI_GOSTERME: bool = False

def oturumda_hareke_uyarisi_aktif_mi() -> bool:
    """Kullanıcı 'Bu oturum boyunca bir daha gösterme' seçmediyse True döndürür."""
    return not _OTURUMDA_HAREKE_UYARISI_GOSTERME


def oturumda_hareke_uyarisini_sustur(sustur: bool = True) -> None:
    """Aktif uygulama oturumu boyunca hareke uyarı penceresini susturur veya açar."""
    global _OTURUMDA_HAREKE_UYARISI_GOSTERME
    _OTURUMDA_HAREKE_UYARISI_GOSTERME = bool(sustur)

ARAPCA_HARF_REGEX = re.compile(r"[\u0621-\u063A\u0641-\u064A]")
ARAPCA_HAREKE_REGEX = re.compile(r"[\u064B-\u0652\u0670]")
HARF_VE_HAREKE_CIFT_REGEX = re.compile(r"([\u0621-\u063A\u0641-\u064A])([\u064B-\u0652\u0670]*)")

YEREL_EGITIM_HAREKE_SOZLUGU: Dict[str, str] = {
    "بداية": "بِدَايَةً",
    "لابد": "لَا بُدَّ",
    "بد": "بُدَّ",
    "تعلم": "تَعْلَمَ",
    "يتعلم": "يَتَعَلَّمُ",
    "العرب": "الْعَرَبَ",
    "عرب": "عَرَبٌ",
    "عندهم": "عِنْدَهُمْ",
    "عنده": "عِنْدَهُ",
    "عندها": "عِنْدَهَا",
    "عندك": "عِنْدَكَ",
    "عندي": "عِنْدِي",
    "لغة": "لُغَةٌ",
    "اللغة": "اللُّغَةُ",
    "رسمية": "رَسْمِيَّةٌ",
    "الرسمية": "الرَّسْمِيَّةِ",
    "وهي": "وَهِيَ",
    "وهو": "وَهُوَ",
    "فهي": "فَهِيَ",
    "فهو": "فَهُوَ",
    "الفصيحة": "الْفَصِيحَةُ",
    "فصيحة": "فَصِيحَةٌ",
    "الفصحى": "الْفُصْحَى",
    "العربية": "الْعَرَبِيَّةُ",
    "عربية": "عَرَبِيَّةٌ",
    "تستخدم": "تُسْتَخْدَمُ",
    "وتستخدم": "وَتُسْتَخْدَمُ",
    "يستخدم": "يُسْتَخْدَمُ",
    "الأوراق": "الْأَوْرَاقِ",
    "الاوراق": "الْأَوْرَاقِ",
    "أوراق": "أَوْرَاقٌ",
    "اوراق": "أَوْرَاقٌ",
    "ورقة": "وَرَقَةٌ",
    "امتطى": "امْتَطَى",
    "رجلان": "رَجُلَانِ",
    "حصانا": "حِصَانًا",
    "فعلى": "فَعَلَى",
    "أحدهما": "أَحَدِهِمَا",
    "احدهما": "أَحَدِهِمَا",
    "الخلف": "الْخَلْفِ",
    "شيئان": "شَيْئَانِ",
    "تعرف": "تَعْرِفُ",
    "فضلهما": "فَضْلَهُمَا",
    "إلا": "إِلَّا",
    "الا": "إِلَّا",
    "حين": "حِينَ",
    "تفقدهما": "تَفْقِدُهُمَا",
    "الشباب": "الشَّبَابُ",
    "والعافية": "وَالْعَافِيَةُ",
    "العافية": "الْعَافِيَةُ",
    "السلام": "السَّلَامُ",
    "عليكم": "عَلَيْكُمْ",
    "وعليكم": "وَعَلَيْكُمُ",
    "ورحمة": "وَرَحْمَةُ",
    "الله": "اللَّهِ",
    "وبركاته": "وَبَرَكَاتُهُ",
    "صباح": "صَبَاحُ",
    "الخير": "الْخَيْرِ",
    "النور": "النُّورِ",
    "مساء": "مَسَاءُ",
    "مرحبا": "مَرْحَبًا",
    "اهلا": "أَهْلًا",
    "أهلا": "أَهْلًا",
    "وسهلا": "وَسَهْلًا",
    "شكرا": "شُكْرًا",
    "جزيلا": "جَزِيلًا",
    "عفوا": "عَفْوًا",
    "نعم": "نَعَمْ",
    "لا": "لَا",
    "من": "مِنْ",
    "فضلك": "فَضْلِكَ",
    "تفضل": "تَفَضَّلْ",
    "تفضلي": "تَفَضَّلِي",
    "تشرفت": "تَشَرَّفْتُ",
    "بمعرفتك": "بِمَعْرِفَتِكَ",
    "انا": "أَنَا",
    "أنا": "أَنَا",
    "انت": "أَنْتَ",
    "أنت": "أَنْتَ",
    "انتم": "أَنْتُمْ",
    "أنتم": "أَنْتُمْ",
    "هو": "هُوَ",
    "هي": "هِيَ",
    "هم": "هُمْ",
    "نحن": "نَحْنُ",
    "هذا": "هَذَا",
    "هذه": "هَذِهِ",
    "ذلك": "ذَلِكَ",
    "ولذلك": "وَلِذَلِكَ",
    "تلك": "تِلْكَ",
    "هؤلاء": "هَؤُلَاءِ",
    "الذي": "الَّذِي",
    "التي": "الَّتِي",
    "الذين": "الَّذِينَ",
    "هل": "هَلْ",
    "ما": "مَا",
    "ماذا": "مَاذَا",
    "لماذا": "لِمَاذَا",
    "كيف": "كَيْفَ",
    "اين": "أَيْنَ",
    "أين": "أَيْنَ",
    "متى": "مَتَى",
    "كم": "كَمْ",
    "في": "فِي",
    "الى": "إِلَى",
    "إلى": "إِلَى",
    "على": "عَلَى",
    "عن": "عَنْ",
    "مع": "مَعَ",
    "بين": "بَيْنَ",
    "تحت": "تَحْتَ",
    "فوق": "فَوْقَ",
    "امام": "أَمَامَ",
    "أمام": "أَمَامَ",
    "خلف": "خَلْفَ",
    "عند": "عِنْدَ",
    "منذ": "مُنْذُ",
    "حتى": "حَتَّى",
    "ان": "أَنْ",
    "أن": "أَنْ",
    "إن": "إِنَّ",
    "أنّ": "أَنَّ",
    "إنّ": "إِنَّ",
    "انما": "إِنَّمَا",
    "لكن": "لَكِنَّ",
    "كل": "كُلُّ",
    "جميع": "جَمِيعِ",
    "بعض": "بَعْضُ",
    "غير": "غَيْرُ",
    "دون": "دُونَ",
    "مثل": "مِثْلَ",
    "مثلك": "مِثْلَكِ",
    "يا": "يَا",
    "ايها": "أَيُّهَا",
    "أيها": "أَيُّهَا",
    "الآن": "الْآنَ",
    "اليوم": "الْيَوْمَ",
    "غدا": "غَدًا",
    "امس": "أَمْسِ",
    "أمس": "أَمْسِ",
    "جدا": "جِدًّا",
    "كثيرا": "كَثِيرًا",
    "قليلا": "قَلِيلًا",
    "دائما": "دَائِمًا",
    "ايضا": "أَيْضًا",
    "أيضا": "أَيْضًا",
    "هنا": "هُنَا",
    "هناك": "هُنَاكَ",
    "علم": "عِلْمٌ",
    "العلم": "الْعِلْمُ",
    "علوم": "عُلُومٌ",
    "العلوم": "الْعُلُومُ",
    "العلمية": "الْعِلْمِيَّةِ",
    "نور": "نُورٌ",
    "نافع": "نَافِعٌ",
    "ضار": "ضَارٌّ",
    "الجهل": "الْجَهْلُ",
    "كتاب": "كِتَابٌ",
    "الكتاب": "الْكِتَابُ",
    "كتابي": "كِتَابِي",
    "كتابك": "كِتَابُكَ",
    "الكتب": "الْكُتُبِ",
    "معجم": "مُعْجَمٌ",
    "معجما": "مُعْجَمًا",
    "المعجم": "الْمُعْجَمُ",
    "القواعد": "الْقَوَاعِدِ",
    "مدرسة": "مَدْرَسَةٌ",
    "المدرسة": "الْمَدْرَسَةُ",
    "صف": "صَفٌّ",
    "الصف": "الصَّفُّ",
    "الصفحة": "الصَّفْحَةَ",
    "الدرس": "الدَّرْسَ",
    "مكتب": "مَكْتَبٌ",
    "المكتب": "الْمَكْتَبِ",
    "مكتبة": "مَكْتَبَةٌ",
    "المكتبة": "الْمَكْتَبَةِ",
    "المكتبات": "الْمَكْتَبَاتُ",
    "قلم": "قَلَمٌ",
    "القلم": "الْقَلَمُ",
    "دفتر": "دَفْتَرٌ",
    "حقيبة": "حَقِيبَةٌ",
    "الحقيبة": "الْحَقِيبَةُ",
    "كرسي": "كُرْسِيٌّ",
    "الكرسي": "الْكُرْسِيِّ",
    "طاولة": "طَاوِلَةٌ",
    "باب": "بَابٌ",
    "أبواب": "أَبْوَابَ",
    "ابواب": "أَبْوَابَ",
    "نافذة": "نَافِذَةٌ",
    "معلم": "مُعَلِّمٌ",
    "المعلم": "الْمُعَلِّمُ",
    "معلمة": "مُعَلِّمَةٌ",
    "المعلمة": "الْمُعَلِّمَةُ",
    "استاذ": "أُسْتَاذٌ",
    "أستاذ": "أُسْتَاذٌ",
    "استاذي": "أُسْتَاذِي",
    "أستاذي": "أُسْتَاذِي",
    "طالب": "طَالِبٌ",
    "الطالب": "الطَّالِبُ",
    "طالبة": "طَالِبَةٌ",
    "الطلاب": "الطُّلَّابُ",
    "طلابي": "طُلَّابِي",
    "تلميذ": "تِلْمِيذٌ",
    "صديق": "صَدِيقٌ",
    "صديقي": "صَدِيقِي",
    "اسرة": "أُسْرَةٌ",
    "أسرة": "أُسْرَةٌ",
    "اب": "أَبٌ",
    "أب": "أَبٌ",
    "ابي": "أَبِي",
    "أبي": "أَبِي",
    "ام": "أُمٌّ",
    "أم": "أُمٌّ",
    "امي": "أُمِّي",
    "أمي": "أُمِّي",
    "اخ": "أَخٌ",
    "أخ": "أَخٌ",
    "اخت": "أُخْتٌ",
    "أخت": "أُخْتٌ",
    "ابن": "اِبْنٌ",
    "ابنتي": "ابْنَتِي",
    "بنت": "بِنْتٌ",
    "ولد": "وَلَدٌ",
    "الولد": "الْوَلَدُ",
    "طفل": "طِفْلٌ",
    "الاطفال": "الْأَطْفَالُ",
    "الأطفال": "الْأَطْفَالُ",
    "رجل": "رَجُلٌ",
    "امرأة": "اِمْرَأَةٌ",
    "انسان": "إِنْسَانٌ",
    "إنسان": "إِنْسَانٌ",
    "الإنسان": "الْإِنْسَانِ",
    "والد": "وَالِدٌ",
    "والدة": "وَالِدَةٌ",
    "والده": "وَالِدُهُ",
    "والدها": "وَالِدُهَا",
    "بيت": "بَيْتٌ",
    "البيت": "الْبَيْتُ",
    "منزل": "مَنْزِلٌ",
    "غرفة": "غُرْفَةٌ",
    "مدينة": "مَدِينَةٌ",
    "المدينة": "الْمَدِينَةِ",
    "قرية": "قَرْيَةٌ",
    "مسجد": "مَسْجِدٌ",
    "المسجد": "الْمَسْجِدِ",
    "سوق": "سُوقٌ",
    "السوق": "السُّوقِ",
    "مطار": "مَطَارٌ",
    "المطار": "الْمَطَارُ",
    "طريق": "طَرِيقَ",
    "الحياة": "الْحَيَاةِ",
    "القراءة": "الْقِرَاءَةُ",
    "المستمرة": "الْمُسْتَمِرَّةُ",
    "المعرفة": "الْمَعْرِفَةِ",
    "الحكمة": "الْحِكْمَةِ",
    "القرآن": "الْقُرْآنَ",
    "الكريم": "الْكَرِيمَ",
    "التراث": "التُّرَاثَ",
    "الإسلامي": "الْإِسْلَامِيَّ",
    "الإسلامية": "الْإِسْلَامِيَّةِ",
    "الحضارة": "الْحَضَارَةِ",
    "الوقت": "الْوَقْتُ",
    "ثمين": "ثَمِينٌ",
    "النجاح": "النَّجَاحُ",
    "الصبر": "الصَّبْرِ",
    "العمل": "الْعَمَلِ",
    "الناس": "النَّاسُ",
    "خير": "خَيْرُ",
    "بخير": "بِخَيْرٍ",
    "الحمد": "الْحَمْدُ",
    "لله": "لِلَّهِ",
    "حالك": "حَالُكَ",
    "حالكم": "حَالُكُمْ",
    "اسمك": "اسْمُكَ",
    "اسمي": "اِسْمِي",
    "عمر": "عُمَرُ",
    "علي": "عَلِيٌّ",
    "احمد": "أَحْمَدُ",
    "أحمد": "أَحْمَدُ",
    "محمد": "مُحَمَّدٌ",
    "فاطمة": "فَاطِمَةُ",
    "ليلى": "لَيْلَى",
    "خديجة": "خَدِيجَةُ",
    "زينب": "زَيْنَبُ",
    "تركيا": "تُرْكِيَا",
    "اسطنبول": "إِسْطَنْبُولَ",
    "إسطنبول": "إِسْطَنْبُولَ",
    "قونيا": "قُونِيَا",
    "ذهب": "ذَهَبَ",
    "يذهب": "يَذْهَبُ",
    "تذهب": "تَذْهَبُ",
    "جلس": "جَلَسَ",
    "يجلس": "يَجْلِسُ",
    "كتب": "كَتَبَ",
    "يكتب": "يَكْتُبُ",
    "تكتب": "تَكْتُبُ",
    "قرأ": "قَرَأَ",
    "قرأت": "قَرَأْتَ",
    "يقرأ": "يَقْرَأُ",
    "تقرأ": "تَقْرَأُ",
    "اقرأ": "اقْرَأِ",
    "قال": "قَالَ",
    "يقول": "يَقُولُ",
    "تكلم": "تَكَلَّمَ",
    "يتكلم": "يَتَكَلَّمُ",
    "حب": "حَبَّ",
    "يحب": "يُحِبُّ",
    "تحب": "تُحِبُّ",
    "احب": "أُحِبُّ",
    "أحب": "أُحِبُّ",
    "فتح": "فَتَحَ",
    "افتح": "اِفْتَحِ",
    "يفتح": "يَفْتَحُ",
    "تفتح": "تَفْتَحُ",
    "يضيء": "يُضِيءُ",
    "اريد": "أُرِيدُ",
    "أريد": "أُرِيدُ",
    "تريد": "تُرِيدُ",
    "تريدين": "تُرِيدِينَ",
    "يستطيع": "يَسْتَطِيعُ",
    "يحتاج": "يَحْتَاجُ",
    "وجد": "وَجَدَ",
    "جد": "جَدَّ",
    "زرع": "زَرَعَ",
    "حصد": "حَصَدَ",
    "سار": "سَارَ",
    "وصل": "وَصَلَ",
    "يعلم": "يَعْلَمُ",
    "فهم": "فَهِمَ",
    "يفهم": "يَفْهَمُ",
    "درس": "دَرَسَ",
    "يدرس": "يَدْرُسُ",
    "عمل": "عَمِلَ",
    "يعمل": "يَعْمَلُ",
    "عملها": "عَمَلَهَا",
    "عمله": "عَمَلَهُ",
    "كبير": "كَبِيرٌ",
    "كبيرة": "كَبِيرَةٌ",
    "الكبيرة": "الْكَبِيرَةِ",
    "صغير": "صَغِيرٌ",
    "صغيرة": "صَغِيرَةٌ",
    "جديد": "جَدِيدٌ",
    "جديدا": "جَدِيدًا",
    "الجديد": "الْجَدِيدَ",
    "قديم": "قَدِيمٌ",
    "جميل": "جَمِيلٌ",
    "جميلة": "جَمِيلَةٌ",
    "بعيد": "بَعِيدٌ",
    "بعيدة": "بَعِيدَةٌ",
    "قريب": "قَرِيبٌ",
    "قريبة": "قَرِيبَةٌ",
    "نشيط": "نَشِيطٌ",
    "نشيطة": "نَشِيطَةٌ",
    "ناجحة": "نَاجِحَةً",
    "مفتوح": "مَفْتُوحٌ",
    "مفتوحة": "مَفْتُوحَةٌ",
    "مغلق": "مُغْلَقٌ",
    "مغلقة": "مُغْلَقَةٌ",
    "سريع": "سَرِيعٌ",
    "طويل": "طَوِيلٌ",
    "طويلة": "طَوِيلَةٌ",
    "مفيد": "مُفِيدٌ",
    "مفيدة": "مُفِيدَةً",
    "شامل": "شَامِلٌ",
}

HARFI_CER_LISTESI = {"فِي", "مِنْ", "إِلَى", "عَلَى", "عَنْ", "بِ", "لِ", "كَ", "في", "من", "إلى", "الى", "على", "عن", "فَعَلَى", "فعلى"}
INNE_GRUBU_LISTESI = {"إِنَّ", "أَنَّ", "كَأَنَّ", "لَكِنَّ", "لَعَلَّ", "لَيْتَ", "إن", "أن", "لكن", "لعل"}
NASB_EDATLARI = {"أَنْ", "لَنْ", "كَيْ", "حَتَّى", "أن", "لن", "كي"}


def _kelime_hareke_orani_hesapla(kelime: str, cumle_sonu_mu: bool = False) -> Tuple[int, int, bool]:
    """
    Bir kelimedeki:
      (harekeli_harf_sayisi, hedef_harf_sayisi, son_harf_veya_ic_harf_eksik_mi)
    değerlerini döndürür.
    """
    temiz = hareke_siralamasini_normallestir(kelime.strip(".،؛؟!?,:;…\"'()«»-"))
    if not temiz:
        return 0, 0, False

    ciftler = HARF_VE_HAREKE_CIFT_REGEX.findall(temiz)
    if not ciftler:
        return 0, 0, False

    yalin = arapca_harekeleri_soy(temiz)
    el_var = yalin.startswith("ال") and len(ciftler) > 2
    baglacli_el_var = yalin.startswith(("وال", "فال", "بال", "كال", "لال")) and len(ciftler) > 3
    cift_baglacli_el_var = yalin.startswith(("وبال", "فبال", "وكال", "فكال", "ولال", "فلال")) and len(ciftler) > 4
    lil_var = yalin.startswith("لل") and len(ciftler) > 2
    baglacli_lil_var = yalin.startswith(("ولل", "فلل")) and len(ciftler) > 3

    vasil_hemzesi_var = (
        len(ciftler) >= 3
        and ciftler[0][0] == "ا"
        and not ciftler[0][1]
        and ("\u0652" in ciftler[1][1] or "\u0651" in ciftler[1][1])
    )

    hedef_harf_sayisi = 0
    harekeli_harf_sayisi = 0
    eksik_var = False

    for idx, (harf, hareke_grubu) in enumerate(ciftler):
        son_harf_mi = (idx == len(ciftler) - 1)
        sonraki_harf = ciftler[idx + 1][0] if (idx + 1 < len(ciftler)) else ""
        onceki_hareke = ciftler[idx - 1][1] if idx > 0 else ""

        if idx in (0, 1) and el_var and harf in ("ا", "ل"):
            continue
        if idx in (1, 2) and baglacli_el_var and harf in ("ا", "ل"):
            continue
        if idx in (2, 3) and cift_baglacli_el_var and harf in ("ا", "ل"):
            continue
        if idx == 1 and lil_var and harf == "ل":
            continue
        if idx == 2 and baglacli_lil_var and harf == "ل":
            continue
        if idx == 0 and vasil_hemzesi_var:
            continue

        # Elif, Elif-i Maksura ve Med (Uzatma) Vav/Ya harfleri (فِي، جَدِّي، أَبِي، يَدْعُو — kelime sonunda olsa bile!) hareke almaz
        if harf in ("ا", "ى", "آ") and not hareke_grubu:
            continue
        if idx > 0 and harf == "ي" and not hareke_grubu and (not son_harf_mi or "\u0650" in onceki_hareke):
            continue
        if idx > 0 and harf == "و" and not hareke_grubu and (not son_harf_mi or "\u064F" in onceki_hareke):
            continue

        hedef_harf_sayisi += 1
        gecerli_hareke_var = bool(hareke_grubu and hareke_grubu != "\u0651")

        if gecerli_hareke_var:
            harekeli_harf_sayisi += 1
        else:
            if not (cumle_sonu_mu and son_harf_mi) and sonraki_harf not in ("ا", "ى"):
                eksik_var = True
            elif son_harf_mi and not cumle_sonu_mu:
                eksik_var = True

    if hedef_harf_sayisi == 0:
        return 0, 0, False
    return harekeli_harf_sayisi, hedef_harf_sayisi, eksik_var


def hareke_analizi_etiketi(analiz: Dict[str, Any]) -> str:
    """Analiz sonucunun etiketini GEÇERLİ arayüz dilinde yeniden üretir.

    ``arapca_hareke_analizi_yap`` sonucundaki ``etiket`` alanı çağrı anındaki dilde
    üretilir; dil değişiminde etiketi yenilemek için bu yardımcıyı (veya
    ``bind_text(lbl, analiz["etiket_anahtari"], **analiz["etiket_args"])``) kullanın.
    """
    anahtar = str(analiz.get("etiket_anahtari") or "")
    if not anahtar:
        return str(analiz.get("etiket", ""))
    args = analiz.get("etiket_args") or {}
    return tr(anahtar, **args)


def _analiz_sonucu(
    oran: int, eksik: int, durum: str, anahtar: str, renk: str, spark_uygun: bool, **args: Any
) -> Dict[str, Any]:
    return {
        "oran": oran,
        "eksik_kelime_sayisi": eksik,
        "durum": durum,
        "etiket": tr(anahtar, **args),
        "etiket_anahtari": anahtar,
        "etiket_args": dict(args),
        "renk": renk,
        "spark_uygun": spark_uygun,
    }


def arapca_hareke_analizi_yap(metin: str) -> Dict[str, Any]:
    """
    Hem harf bazlı gerçek hareke oranını hem de son/iç harfi harekesiz bırakılmış
    kelime sayısını hesaplar.

    Dönüş alanları: ``oran``, ``eksik_kelime_sayisi``, ``durum`` (dil-bağımsız kod:
    "bos"/"tam"/"kismi"/"harekesiz"), ``etiket`` (yerelleştirilmiş görünen metin),
    ``etiket_anahtari`` + ``etiket_args`` (canlı dil değişimi için), ``renk``, ``spark_uygun``.
    """
    temiz = re.sub(r"\[\[([^\[\]]+)\]\]", r"\1", str(metin or ""))
    temiz = re.sub(r"\[[^\[\]]*\]", " ", temiz).strip()
    if not temiz:
        return _analiz_sonucu(0, 0, "bos", "tashkeel.analysis_empty", "#64748b", False)

    from core.arabic_phonetics import arapca_tek_harf_mi
    if arapca_tek_harf_mi(temiz):
        return _analiz_sonucu(100, 0, "tam", "tashkeel.analysis_full", "#10b981", True, percent=100)
    kelimeler = [k for k in temiz.split() if ARAPCA_HARF_REGEX.search(k)]
    if not kelimeler:
        return _analiz_sonucu(0, 0, "bos", "tashkeel.analysis_no_arabic", "#64748b", False)

    toplam_harekeli_harf = 0
    toplam_hedef_harf = 0
    eksik_kelime_sayisi = 0

    for idx, klm in enumerate(kelimeler):
        son_klm_mi = (idx == len(kelimeler) - 1) or bool(re.search(r"[.،؛؟!?,:;…]$", klm))
        h_var, h_hedef, klm_eksik = _kelime_hareke_orani_hesapla(klm, cumle_sonu_mu=son_klm_mi)
        if h_hedef == 0:
            continue
        toplam_harekeli_harf += h_var
        toplam_hedef_harf += h_hedef
        if klm_eksik or (h_hedef >= 2 and (h_var / float(h_hedef)) < 0.80):
            eksik_kelime_sayisi += 1

    oran = 100 if toplam_hedef_harf == 0 else min(100, int(round((toplam_harekeli_harf / float(max(1, toplam_hedef_harf))) * 100)))

    if oran >= 84 and eksik_kelime_sayisi == 0:
        return _analiz_sonucu(oran, 0, "tam", "tashkeel.analysis_full", "#10b981", True, percent=oran)
    elif oran >= 20:
        if eksik_kelime_sayisi > 0:
            return _analiz_sonucu(
                oran, eksik_kelime_sayisi, "kismi", "tashkeel.analysis_partial_missing", "#f59e0b", False,
                percent=oran, count=eksik_kelime_sayisi,
            )
        return _analiz_sonucu(
            oran, eksik_kelime_sayisi, "kismi", "tashkeel.analysis_partial", "#f59e0b", False, percent=oran
        )
    else:
        return _analiz_sonucu(
            oran, eksik_kelime_sayisi, "harekesiz", "tashkeel.analysis_none", "#ef4444", False, percent=oran
        )


class ArapcaHarekelemeMotoru:
    """
    Eksik Harf Bırakmayan, Önbellekli ve Devre Kesicili (Circuit Breaker)
    2 Aşamalı Hibrit Otomatik Harekeleme Motoru.
    """
    SOZLUK_YOLU = PROJECT_ROOT / "config" / "tashkeel_sozluk.json"
    _MISHKAL_ONBELLEK: Dict[str, str] = {}
    _MISHKAL_ARDISIK_HATA: int = 0
    _MISHKAL_DEVRE_KESICI_BITIS: float = 0.0

    @classmethod
    def kullanici_sozlugunu_yukle(cls) -> Dict[str, str]:
        if cls.SOZLUK_YOLU.exists():
            try:
                with open(cls.SOZLUK_YOLU, "r", encoding="utf-8-sig") as f:
                    veri = json.load(f)
                if isinstance(veri, dict):
                    return veri
            except Exception:
                pass
        return {}

    @classmethod
    def kullanici_sozlugune_ogret(cls, harekesiz_veya_orijinal: str, harekeli_metin: str) -> None:
        sozluk = cls.kullanici_sozlugunu_yukle()
        kelimeler = str(harekeli_metin or "").split()
        degisti = False
        for klm in kelimeler:
            temiz_klm = hareke_siralamasini_normallestir(klm.strip(".،؛؟!?,:;…\"'()«»"))
            h_var, h_hedef, klm_eksik = _kelime_hareke_orani_hesapla(temiz_klm, cumle_sonu_mu=False)
            if not klm_eksik and h_hedef >= 2 and (h_var / float(h_hedef)) >= 0.85:
                anahtar = arapca_harekeleri_soy(temiz_klm)
                if len(anahtar) >= 2 and sozluk.get(anahtar) != temiz_klm:
                    sozluk[anahtar] = temiz_klm
                    degisti = True

        if degisti:
            try:
                cls.SOZLUK_YOLU.parent.mkdir(parents=True, exist_ok=True)
                gecici = cls.SOZLUK_YOLU.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
                with open(gecici, "w", encoding="utf-8") as f:
                    json.dump(sozluk, f, ensure_ascii=False, indent=2)
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except OSError:
                        pass
                os.replace(str(gecici), str(cls.SOZLUK_YOLU))
            except Exception:
                pass

    @classmethod
    def _cevrimici_mishkal_harekele(cls, metin: str, zorla: bool = False) -> Optional[str]:
        anahtar = metin.strip()
        if not anahtar:
            return None
        if anahtar in cls._MISHKAL_ONBELLEK:
            return cls._MISHKAL_ONBELLEK[anahtar]

        simdi = time.time()
        if not zorla and simdi < cls._MISHKAL_DEVRE_KESICI_BITIS:
            return None

        try:
            params = urllib.parse.urlencode({"text": anahtar, "action": "TashkeelText"})
            url = f"https://tahadz.com/mishkal/ajaxGet?{params}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": f"LumaVoxStudio/{APP_VERSION}", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                raw = resp.read(64 * 1024).decode("utf-8", errors="ignore")
                veri = json.loads(raw)
                sonuc = str(veri.get("result", "")).strip()
                cls._MISHKAL_ARDISIK_HATA = 0
                if sonuc and len(ARAPCA_HAREKE_REGEX.findall(sonuc)) > len(ARAPCA_HAREKE_REGEX.findall(anahtar)):
                    norm_sonuc = hareke_siralamasini_normallestir(re.sub(r"\s{2,}", " ", sonuc))
                    if len(cls._MISHKAL_ONBELLEK) >= 256:
                        ilk_k = next(iter(cls._MISHKAL_ONBELLEK))
                        cls._MISHKAL_ONBELLEK.pop(ilk_k, None)
                    cls._MISHKAL_ONBELLEK[anahtar] = norm_sonuc
                    return norm_sonuc
        except Exception:
            cls._MISHKAL_ARDISIK_HATA += 1
            if cls._MISHKAL_ARDISIK_HATA >= 2:
                # Ardışık 2 ağ hatasında 120 saniye boyunca devre kesiciyi aç (toplu işlemleri bekletmez)
                cls._MISHKAL_DEVRE_KESICI_BITIS = time.time() + 120.0
        return None

    @classmethod
    def _eksik_harfleri_tamamla(cls, govde: str, onceki_yalin: str = "", cumle_basi_mi: bool = False) -> str:
        if not govde:
            return govde

        govde = hareke_siralamasini_normallestir(govde)
        kullanici_sozluk = cls.kullanici_sozlugunu_yukle()
        yalin = arapca_harekeleri_soy(govde)

        h_var, h_hedef, klm_eksik = _kelime_hareke_orani_hesapla(govde, cumle_sonu_mu=False)
        if not klm_eksik and h_hedef >= 1 and (h_var / float(h_hedef)) >= 0.90:
            return govde

        if yalin in kullanici_sozluk:
            aday = kullanici_sozluk[yalin]
        elif yalin in YEREL_EGITIM_HAREKE_SOZLUGU:
            aday = YEREL_EGITIM_HAREKE_SOZLUGU[yalin]
        else:
            aday = govde

        ciftler = HARF_VE_HAREKE_CIFT_REGEX.findall(aday)
        if not ciftler:
            return aday

        el_onek_boyu = 0
        lil_mi = False
        if yalin.startswith("ال") and len(ciftler) > 2:
            el_onek_boyu = 2
        elif yalin.startswith(("وال", "فال", "بال", "كال")) and len(ciftler) > 3:
            el_onek_boyu = 3
        elif yalin.startswith(("وبال", "فبال", "وكال", "فكال")) and len(ciftler) > 4:
            el_onek_boyu = 4
        elif yalin.startswith("لل") and len(ciftler) > 2:
            el_onek_boyu = 2
            lil_mi = True
        elif yalin.startswith(("ولل", "فلل")) and len(ciftler) > 3:
            el_onek_boyu = 3
            lil_mi = True

        el_var = (el_onek_boyu > 0)
        bitisik_cer_var = yalin.startswith(("بال", "كال", "لل", "وبال", "فبال", "وكال", "فكال", "ولل", "فلل"))

        vasil_hemzesi_var = (
            len(ciftler) >= 3
            and ciftler[0][0] == "ا"
            and not ciftler[0][1]
            and ("\u0652" in ciftler[1][1] or "\u0651" in ciftler[1][1])
        )
        sonuc_parcalar: List[str] = []
        gunes_harfleri = set("تثدذرزسشصضطظلن")
        el_sonraki_gunes_mi = (el_var and len(ciftler) > el_onek_boyu and ciftler[el_onek_boyu][0] in gunes_harfleri)
        lam_indisi = (el_onek_boyu - 1) if el_var else -1
        elif_indisi = (el_onek_boyu - 2) if (el_var and not lil_mi) else -1

        for i, (harf, mevcut_h) in enumerate(ciftler):
            son_harf_mi = (i == len(ciftler) - 1)
            sonraki_harf = ciftler[i + 1][0] if (i + 1 < len(ciftler)) else ""
            sonraki_med_mi = sonraki_harf in ("ا", "و", "ي", "ى") and (i + 1 < len(ciftler) and not ciftler[i + 1][1])

            if mevcut_h == "\u0651":
                mevcut_h = "\u0651\u064E"

            onek_baglac_siniri = (lam_indisi - 1) if lil_mi else elif_indisi
            if el_var and i < onek_baglac_siniri and not mevcut_h:
                sonuc_parcalar.append(harf + ("\u0650" if harf in ("ب", "ل") else "\u064E"))
                continue
            if lil_mi and i == (lam_indisi - 1) and harf == "ل" and not mevcut_h:
                sonuc_parcalar.append(harf + "\u0650")
                continue
            if el_var and i == elif_indisi and harf == "ا":
                sonuc_parcalar.append(harf)
                continue
            if el_var and i == lam_indisi and harf == "ل":
                # Güneş harfinden önce ل harekesiz kalır (idgam), ay harfinden önce cezim (لْ) alır (izhar)
                sonuc_parcalar.append(harf if el_sonraki_gunes_mi else (harf + "\u0652"))
                continue
            if el_sonraki_gunes_mi and i == el_onek_boyu and "\u0651" not in mevcut_h:
                mevcut_h = "\u0651" + (mevcut_h or "\u064E")

            if mevcut_h and not son_harf_mi:
                sonuc_parcalar.append(harf + mevcut_h)
                continue

            if vasil_hemzesi_var and i == 0:
                sonuc_parcalar.append(harf)
                continue

            onceki_h_grubu = ciftler[i - 1][1] if i > 0 else ""
            if harf in ("ا", "ى", "آ") and not mevcut_h:
                sonuc_parcalar.append(harf)
                continue
            # Kelime ortasında veya sonunda uzatma (med) harfi olan و / ي (فِي، جَدِّي، أَبِي، يَدْعُو) üzerine ASLA hareke/tenvin ekleme!
            if i > 0 and harf == "ي" and not mevcut_h and (not son_harf_mi or "\u0650" in onceki_h_grubu):
                sonuc_parcalar.append(harf)
                continue
            if i > 0 and harf == "و" and not mevcut_h and (not son_harf_mi or "\u064F" in onceki_h_grubu):
                sonuc_parcalar.append(harf)
                continue

            if son_harf_mi:
                if mevcut_h:
                    sonuc_parcalar.append(harf + mevcut_h)
                elif bitisik_cer_var or onceki_yalin in HARFI_CER_LISTESI:
                    son_ek = "\u0650" if (el_var or yalin.endswith(("ه", "ها", "هم", "هما", "ك", "كم"))) else "\u064D"
                    sonuc_parcalar.append(harf + ("\u0651" + son_ek if "\u0651" in mevcut_h else son_ek))
                elif onceki_yalin in INNE_GRUBU_LISTESI or onceki_yalin in NASB_EDATLARI:
                    son_ek = "\u064E" if (el_var or yalin.startswith(("ي", "ت", "ن", "أ"))) else "\u064B"
                    sonuc_parcalar.append(harf + ("\u0651" + son_ek if "\u0651" in mevcut_h else son_ek))
                elif harf == "ة":
                    sonuc_parcalar.append(harf + ("\u064F" if el_var else "\u064C"))
                elif el_var or yalin.startswith(("ي", "ت", "ن", "أ")):
                    sonuc_parcalar.append(harf + "\u064F")
                else:
                    sonuc_parcalar.append(harf + "\u064C")
                continue

            if sonraki_med_mi:
                if sonraki_harf in ("ا", "ى"):
                    sonuc_parcalar.append(harf + "\u064E")
                elif sonraki_harf == "و":
                    sonuc_parcalar.append(harf + "\u064F")
                elif sonraki_harf == "ي":
                    sonuc_parcalar.append(harf + "\u0650")
                continue

            bas_ofset = el_onek_boyu if el_var else 0
            if (i - bas_ofset) % 2 == 0:
                sonuc_parcalar.append(harf + "\u064E")
            else:
                sonuc_parcalar.append(harf + ("\u0652" if i < len(ciftler) - 2 else "\u0650"))

        return hareke_siralamasini_normallestir("".join(sonuc_parcalar))

    # Dil-bağımsız harekeleme kaynağı kodları → çeviri anahtarları
    KAYNAK_BOS = "BOS"
    KAYNAK_YEREL = "YEREL"
    KAYNAK_CEVRIMICI = "CEVRIMICI"
    _KAYNAK_ANAHTARLARI: Dict[str, str] = {
        "BOS": "tashkeel.source_empty",
        "YEREL": "tashkeel.source_local",
        "CEVRIMICI": "tashkeel.source_online",
    }

    @classmethod
    def kaynak_etiketi_getir(cls, kaynak_kodu: str) -> str:
        """Kaynak kodunun (BOS/YEREL/CEVRIMICI) geçerli dildeki görünen etiketi."""
        anahtar = cls._KAYNAK_ANAHTARLARI.get(str(kaynak_kodu or ""), "")
        return tr(anahtar) if anahtar else str(kaynak_kodu or "")

    @classmethod
    def metni_otomatik_harekele(
        cls, metin: str, cevrimici_dene: bool = True, cevrimici_zorla: bool = False
    ) -> Tuple[str, str]:
        """(harekeli_metin, yerelleştirilmiş_kaynak_etiketi) döndürür."""
        sonuc_metin, kaynak_kodu = cls.metni_otomatik_harekele_kodlu(
            metin, cevrimici_dene=cevrimici_dene, cevrimici_zorla=cevrimici_zorla
        )
        return sonuc_metin, cls.kaynak_etiketi_getir(kaynak_kodu)

    @classmethod
    def metni_otomatik_harekele_kodlu(
        cls, metin: str, cevrimici_dene: bool = True, cevrimici_zorla: bool = False
    ) -> Tuple[str, str]:
        """(harekeli_metin, dil-bağımsız kaynak kodu: BOS/YEREL/CEVRIMICI) döndürür."""
        ham = str(metin or "").strip()
        if not ham:
            return "", cls.KAYNAK_BOS

        ham_duzeltilmis = re.sub(r"ل[\u064B-\u0652]*ا\s*ب[\u064B-\u0652]*د[\u064B-\u0652]*", "لَا بُدَّ", ham)

        baz_metin = ham_duzeltilmis
        kaynak_etiketi = cls.KAYNAK_YEREL

        mevcut_analiz = arapca_hareke_analizi_yap(ham_duzeltilmis)
        if cevrimici_zorla or (cevrimici_dene and mevcut_analiz["oran"] < 75):
            yalin_girdi = arapca_harekeleri_soy(ham_duzeltilmis)
            cevrimici_sonuc = cls._cevrimici_mishkal_harekele(yalin_girdi, zorla=cevrimici_zorla)
            if cevrimici_sonuc:
                baz_metin = cevrimici_sonuc
                kaynak_etiketi = cls.KAYNAK_CEVRIMICI

        satirlar = baz_metin.splitlines()
        tamamlanmis_satirlar: List[str] = []

        for satir in satirlar:
            kelimeler = satir.split(" ")
            yeni_kelimeler: List[str] = []
            onceki_yalin = ""

            for k_idx, klm in enumerate(kelimeler):
                if not klm.strip():
                    continue
                m = re.match(r"^([«\"'()]*)([^\s.،؛؟!?,:;…»\"'()]+)([.،؛؟!?,:;…»\"'()]*)$", klm)
                if not m:
                    yeni_kelimeler.append(klm)
                    continue
                on_ek, govde, son_noktalama = m.group(1), m.group(2), m.group(3)
                tam_govde = cls._eksik_harfleri_tamamla(
                    govde, onceki_yalin=onceki_yalin, cumle_basi_mi=(k_idx == 0)
                )
                yeni_kelimeler.append(f"{on_ek}{tam_govde}{son_noktalama}")
                onceki_yalin = arapca_harekeleri_soy(govde)

            tamamlanmis_satirlar.append(" ".join(yeni_kelimeler))

        sonuc_metin = hareke_siralamasini_normallestir("\n".join(tamamlanmis_satirlar))
        sonuc_metin = (
            sonuc_metin.replace("أَنَّ تَعَلُّمَ", "أَنْ تَعْلَمَ")
            .replace("أَنَّ تَعَلُّمٌ", "أَنْ تَعْلَمَ")
            .replace("أَنَّ تَعْلَمَ", "أَنْ تَعْلَمَ")
        )
        return sonuc_metin, kaynak_etiketi


# ==============================================================================
# 2. SPARK-TTS HAREKESİZ METİN UYARI VE ONAYLI HAREKELEME PENCERESİ
# ('☐ Bu oturum boyunca bir daha gösterme' + '🌐 Mishkal Dene' + Geniş Butonlar)
# ==============================================================================
class HarekeUyariVeOnayDialog(QDialog):
    def __init__(self, orijinal_metin: str, koyu_tema: bool = True, parent=None):
        super().__init__(parent)
        self.orijinal_metin = orijinal_metin
        self.onaylanan_metin = orijinal_metin
        self.secim_sonucu = "IPTAL"

        bind_window_title(self, "tashkeel.dlg_window_title")
        self.setMinimumSize(860, 520)
        self.resize(910, 560)
        self.setStyleSheet(studyo_tema_qss_olustur("koyu" if koyu_tema else "aydinlik"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self._analiz = arapca_hareke_analizi_yap(orijinal_metin)
        self.lbl_uyari_baslik = QLabel()
        uyari_baslik = self.lbl_uyari_baslik
        uyari_baslik.setWordWrap(True)
        uyari_baslik.setStyleSheet("font-size: 11.5pt; color: #f59e0b;")
        layout.addWidget(uyari_baslik)

        aciklama = QLabel()
        bind_text(aciklama, "tashkeel.dlg_desc_html")
        aciklama.setWordWrap(True)
        layout.addWidget(aciklama)

        oto_metin, self._kaynak_kodu = ArapcaHarekelemeMotoru.metni_otomatik_harekele_kodlu(orijinal_metin)

        ust_arac = QHBoxLayout()
        self.lbl_kaynak = QLabel()
        self.lbl_kaynak.setStyleSheet("color: #10b981; font-size: 9.5pt;")
        ust_arac.addWidget(self.lbl_kaynak)
        ust_arac.addStretch()

        btn_mishkal = QPushButton()
        bind_text(btn_mishkal, "tashkeel.btn_mishkal")
        btn_mishkal.setFixedHeight(26)
        bind_tooltip(btn_mishkal, "tashkeel.btn_mishkal_tip")
        btn_mishkal.setStyleSheet("background-color: #0284c7; color: white; border: none; padding: 2px 10px;")
        btn_mishkal.clicked.connect(self._mishkal_ile_yeniden_dene)
        ust_arac.addWidget(btn_mishkal)

        harekeler = [
            ("tashkeel.mark_fatha", "\u064E"),
            ("tashkeel.mark_kasra", "\u0650"),
            ("tashkeel.mark_damma", "\u064F"),
            ("tashkeel.mark_sukun", "\u0652"),
            ("tashkeel.mark_shadda", "\u0651"),
            ("tashkeel.mark_tanwin", "\u064C"),
        ]
        for etiket_anahtari, ch in harekeler:
            b = QPushButton()
            bind_text(b, etiket_anahtari)
            b.setFixedHeight(26)
            b.clicked.connect(lambda checked=False, k=ch: self._hareke_ekle(k))
            ust_arac.addWidget(b)
        layout.addLayout(ust_arac)

        from ui.theme_and_params import qtextedit_yon_ve_hiza_uygula
        self.txt_harekeli = QTextEdit()
        fix_direction(self.txt_harekeli, "rtl")
        self.txt_harekeli.setPlainText(oto_metin)
        qtextedit_yon_ve_hiza_uygula(self.txt_harekeli, rtl_mi=True, font=profesyonel_arapca_font_olustur())
        layout.addWidget(self.txt_harekeli, stretch=1)

        ipucu_ve_oturum_bar = QHBoxLayout()
        self.chk_oturum_boyunca_gosterme = QCheckBox()
        bind_text(self.chk_oturum_boyunca_gosterme, "tashkeel.chk_dont_show_session")
        self.chk_oturum_boyunca_gosterme.setChecked(not oturumda_hareke_uyarisi_aktif_mi())
        self.chk_oturum_boyunca_gosterme.setStyleSheet("font-weight: bold; color: #0284c7;")
        bind_tooltip(self.chk_oturum_boyunca_gosterme, "tashkeel.chk_dont_show_session_tip")
        ipucu_ve_oturum_bar.addWidget(self.chk_oturum_boyunca_gosterme)
        ipucu_ve_oturum_bar.addStretch()

        ipucu = QLabel()
        bind_text(ipucu, "tashkeel.hint_html")
        ipucu.setStyleSheet("color: #64748b; font-size: 9pt;")
        ipucu_ve_oturum_bar.addWidget(ipucu)
        layout.addLayout(ipucu_ve_oturum_bar)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(8)

        btn_onayla_spark = QPushButton()
        bind_text(btn_onayla_spark, "tashkeel.btn_approve_spark")
        btn_onayla_spark.setFixedHeight(38)
        btn_onayla_spark.setStyleSheet(
            "background-color: #059669; color: white; border: none; padding: 6px 14px; font-weight: bold;"
        )
        btn_onayla_spark.clicked.connect(self._onayla_spark)
        btn_bar.addWidget(btn_onayla_spark, stretch=2)

        btn_direkt_tts = QPushButton()
        bind_text(btn_direkt_tts, "tashkeel.btn_direct_tts")
        btn_direkt_tts.setFixedHeight(38)
        btn_direkt_tts.setStyleSheet(
            "background-color: #0284c7; color: white; border: none; padding: 6px 12px; font-weight: bold;"
        )
        btn_direkt_tts.clicked.connect(self._direkt_tts_sec)
        btn_bar.addWidget(btn_direkt_tts, stretch=1)

        btn_mevcut = QPushButton()
        bind_text(btn_mevcut, "tashkeel.btn_continue_as_is")
        btn_mevcut.setFixedHeight(38)
        btn_mevcut.clicked.connect(self._mevcut_devam)
        btn_bar.addWidget(btn_mevcut, stretch=1)

        btn_iptal = QPushButton()
        bind_text(btn_iptal, "common.cancel")
        btn_iptal.setFixedHeight(38)
        btn_iptal.clicked.connect(self.reject)
        btn_bar.addWidget(btn_iptal)

        layout.addLayout(btn_bar)

        self._dinamik_metinleri_yenile()
        on_language_changed(self, self._dinamik_metinleri_yenile)

    def _dinamik_metinleri_yenile(self) -> None:
        """Analiz etiketi ve harekeleme kaynağı gibi bileşik metinleri geçerli dilde yeniden yazar."""
        self.lbl_uyari_baslik.setText(
            tr("tashkeel.dlg_header_html", analysis=hareke_analizi_etiketi(self._analiz))
        )
        self.lbl_kaynak.setText(
            tr("tashkeel.dlg_source_html", source=ArapcaHarekelemeMotoru.kaynak_etiketi_getir(self._kaynak_kodu))
        )

    def _mishkal_ile_yeniden_dene(self) -> None:
        yeni_metin, yeni_kaynak_kodu = ArapcaHarekelemeMotoru.metni_otomatik_harekele_kodlu(
            self.orijinal_metin, cevrimici_dene=True, cevrimici_zorla=True
        )
        if yeni_metin:
            self.txt_harekeli.setPlainText(yeni_metin)
            self._kaynak_kodu = yeni_kaynak_kodu
            self._dinamik_metinleri_yenile()

    def _oturum_tercihini_uygula(self) -> None:
        if self.chk_oturum_boyunca_gosterme.isChecked():
            oturumda_hareke_uyarisini_sustur(True)

    def _hareke_ekle(self, karakter: str) -> None:
        cur = self.txt_harekeli.textCursor()
        cur.insertText(karakter)
        self.txt_harekeli.setFocus()

    def _onayla_spark(self) -> None:
        self._oturum_tercihini_uygula()
        self.onaylanan_metin = self.txt_harekeli.toPlainText().strip() or self.orijinal_metin
        ArapcaHarekelemeMotoru.kullanici_sozlugune_ogret(self.orijinal_metin, self.onaylanan_metin)
        self.secim_sonucu = "HAREKELE_VE_SPARK"
        self.accept()

    def _direkt_tts_sec(self) -> None:
        self._oturum_tercihini_uygula()
        self.onaylanan_metin = self.orijinal_metin
        self.secim_sonucu = "DIREKT_TTS_GEC"
        self.accept()

    def _mevcut_devam(self) -> None:
        self._oturum_tercihini_uygula()
        self.onaylanan_metin = self.orijinal_metin
        self.secim_sonucu = "MEVCUT_DEVAM"
        self.accept()
