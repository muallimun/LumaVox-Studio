#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LumaVox Studio — Classical/MSA Arabic Phonetics, Waqf/Wasl & Sentence Splitter Module
"""

import re
import unicodedata
from typing import Dict, List, Optional, Set, Tuple

BOLUNMEZ_ARAPCA_EDATLAR = {
    "فِي", "مِنْ", "إِلَى", "عَلَى", "عَنْ", "مَعَ", "بَيْنَ", "تَحْتَ", "فَوْقَ",
    "أَمَامَ", "خَلْفَ", "حَوْلَ", "عِنْدَ", "مُنْذُ", "حَتَّى", "أَنْ", "إِنْ",
    "إِنَّ", "أَنَّ", "كَأَنَّ", "لَكِنَّ", "لَعَلَّ", "لَيْتَ", "لَا", "مَا", "لَمْ",
    "لَنْ", "قَدْ", "سَوْفَ", "يَا", "أَيُّهَا", "أَيَّتُهَا", "هَذَا", "هَذِهِ",
    "ذَلِكَ", "تِلْكَ", "الَّذِي", "الَّتِي", "الَّذِينَ", "كُلُّ", "كُلَّ", "بَعْضُ", "غَيْرُ",
    "لَابُدَّ", "بُدَّ"
}


def arapca_harekeleri_soy(metin: str) -> str:
    """Arapça metindeki harekeleri ve keşideyi (tatweel) karşılaştırma amacıyla soyar."""
    return re.sub(r"[\u0640\u064B-\u065F\u0670]", "", str(metin or "")).strip()


BOLUNMEZ_ARAPCA_EDATLAR_HAREKESIZ = {arapca_harekeleri_soy(e) for e in BOLUNMEZ_ARAPCA_EDATLAR}

GUNES_HARFLERI_KUMESI = set("تثدذرزسشصضطظلن")

# Kökünde 'ال' bulunan ve şemsî idgam yapılmaması gereken kelimeler
EL_TAKISI_OLMAYAN_KOKLER = (
    "التق", "التز", "الته", "التف", "التم", "التح", "التص", "التو", "التا",
    "ألمان", "ألبان", "ألماس", "ألعاب", "ألوان", "ألفاظ", "ألسن", "ألغ", "ألحان",
)

# İmla-Fonetik uyumsuzluk düzeltmeleri (Okunmayan elif/vav temizliği ve vezin koruması
IMLA_FONETIK_SOZLUGU = {
    "مائة": "مِئَة",
    "مائتان": "مِئَتَان",
    "مائتين": "مِئَتَيْن",
    "ثلاثمائة": "ثَلَاثُمِئَة",
    "أربعمائة": "أَرْبَعُمِئَة",
    "خمسمائة": "خَمْسُمِئَة",
    "ستمائة": "سِتُّمِئَة",
    "سبعمائة": "سَبْعُمِئَة",
    "ثمانمائة": "ثَمَانُمِئَة",
    "تسعمائة": "تِسْعُمِئَة",
    "أولئك": "أُلَئِكَ",
    "اولئك": "أُلَئِكَ",
    "أولو": "أُلُو",
    "أولي": "أُلِي",
    "أولات": "أُلَات",
    "عمرو": "عَمْر",
}

# Cümle ortasında tenvin-i damm (ـٌ) yerine tek damma (ـُ) ile okunması doğal olan yaygın özel isimler
OZEL_ISIMLER_TENVINSIZ_KUMESI = {
    "أحمد", "احمد", "عمر", "إبراهيم", "إسماعيل", "عثمان", "يوسف",
    "فاطمة", "عائشة", "مريم", "زينب", "خديجة", "مكة", "جدة",
}

# Modern Fasih Arapça eğitiminde ve günlük konuşmada durakta dahi '-en/-an' (ـَنْ) olarak okunan zarf ve kalıplar
TENVINI_KORUNACAK_YALIN_KELIMELER = {
    "عفوا", "شكرا", "مرحبا", "اهلا", "أهلا", "سهلا", "وسهلا",
    "ايضا", "أيضا", "جدا", "دائما", "ابدا", "أبدا", "مثلا",
    "طبعا", "حسنا", "تماما", "تقريبا", "فعلا", "حقا", "حتما",
    "تحديدا", "خصوصا", "عموما", "احيانا", "أحيانا", "غالبا",
    "معا", "اولا", "أولا", "ثانيا", "ثالثا", "رابعا", "خامسا", "اخيرا", "أخيرا",
    "فورا", "حاليا", "مجانا",
}


def _tenvin_fethi_acik_nuna_cevir(govde: str) -> str:
    """
    Spark-TTS'in 'عَفْوًا / أَيْضًا / شُكْرًا' gibi kelimeleri sondaki elif yüzünden 'afvaa / eydaa'
    diye uzatmasını önlemek için tenvin-i feth'i açık 'ـَنْ' (Fetha + Nun + Sükûn) olarak yazar.
    """
    if re.search(r"\u064B[\u0627\u0649]$", govde):
        return re.sub(r"\u064B[\u0627\u0649]$", "\u064E\u0646\u0652", govde)
    if re.search(r"[\u0627\u0649]\u064B$", govde):
        return re.sub(r"[\u0627\u0649]\u064B$", "\u064E\u0646\u0652", govde)
    if re.search(r"\u064B$", govde):
        return re.sub(r"\u064B$", "\u064E\u0646\u0652", govde)
    return govde


ISM_MEVSUL_HARITASI = {
    "الذي": "ال\u0651\u064Eذ\u0650ي",
    "التي": "ال\u0651\u064Eت\u0650ي",
    "الذين": "ال\u0651\u064Eذ\u0650ين\u064E",
    "اللذان": "الل\u0651\u064Eذ\u064Eان\u0650",
    "اللذين": "الل\u0651\u064Eذ\u064Eي\u0652ن\u0650",
    "اللتان": "الل\u0651\u064Eت\u064Eان\u0650",
    "اللتين": "الل\u0651\u064Eت\u064Eي\u0652ن\u0650",
    "اللاتي": "الل\u0651\u064Eات\u0650ي",
    "اللائي": "الل\u0651\u064Eائ\u0650ي",
    "اللواتي": "الل\u0651\u064Eو\u064Eات\u0650ي",
}

ISM_MEVSUL_LIL_HARITASI = {
    "للذي": "ل\u0650ل\u0651\u064Eذ\u0650ي",
    "للتي": "ل\u0650ل\u0651\u064Eت\u0650ي",
    "للذين": "ل\u0650ل\u0651\u064Eذ\u0650ين\u064E",
    "للاتي": "ل\u0650ل\u0651\u064Eات\u0650ي",
    "للائي": "ل\u0650ل\u0651\u064Eائ\u0650ي",
    "للواتي": "ل\u0650ل\u0651\u064Eو\u064Eات\u0650ي",
}


def _tenvin_fethi_meddi_ivaza_cevir(govde: str) -> str:
    if re.search(r"\u064B\u0649$|\u0649\u064B$", govde):
        return re.sub(r"\u064B\u0649$|\u0649\u064B$", "\u064E\u0649", govde)
    if re.search(r"\u064B\u0627$|\u0627\u064B$", govde):
        return re.sub(r"\u064B\u0627$|\u0627\u064B$", "\u064E\u0627", govde)
    if re.search(r"\u064B$", govde):
        return re.sub(r"\u064B$", "\u064E\u0627", govde)
    return govde


def _ism_mevsul_cozumle(yalin: str) -> Optional[str]:
    if yalin in ISM_MEVSUL_HARITASI:
        return ISM_MEVSUL_HARITASI[yalin]
    if yalin in ISM_MEVSUL_LIL_HARITASI:
        return ISM_MEVSUL_LIL_HARITASI[yalin]
    if len(yalin) > 4 and yalin[0] in ("و", "ف") and yalin[1:] in ISM_MEVSUL_LIL_HARITASI:
        return f"{yalin[0]}\u064E{ISM_MEVSUL_LIL_HARITASI[yalin[1:]]}"
    for on_uz, sablon in (
        (2, {"وب": "و\u064Eب\u0650", "فب": "ف\u064Eب\u0650", "وك": "و\u064Eك\u064E", "فك": "ف\u064Eك\u064E"}),
        (1, {"و": "و\u064E", "ف": "ف\u064E", "ب": "ب\u0650", "ك": "ك\u064E"}),
    ):
        if len(yalin) > on_uz + 3 and yalin[:on_uz] in sablon and yalin[on_uz:] in ISM_MEVSUL_HARITASI:
            return f"{sablon[yalin[:on_uz]]}{ISM_MEVSUL_HARITASI[yalin[on_uz:]]}"
    return None


def _ibtida_vasil_harekesi_ata(eslesme: re.Match) -> str:
    """
    Cümle veya nefes başında (İbtida) gelen Hemzetü'l-Vasl kelimelerine (اسْتَرَحْتُ، اشْتَرَيْتُ، انْتَهَى، اكْتُبْ، ابْن، اسْم)
    morfolojik kalıbına göre otomatik Kesra (اِ) veya Damme (اُ) atar.
    """
    on_bosluk = eslesme.group(1)
    kelime_kismi = eslesme.group(2)
    yalin_kelime = arapca_harekeleri_soy(kelime_kismi)
    # Esma-i Semaiyye (اسم، ابن، ابنة، اثنان، اثنتان، امرأة) her zaman Kesra (اِ) ile başlar (اسْمُكَ -> اِسْمُكَ)
    if yalin_kelime.startswith(("اسم", "ابن", "ابنت", "اثن", "امرأ")):
        return f"{on_bosluk}ا\u0650{kelime_kismi[1:]}"
    harfler_ve_harekeler = re.findall(r"([\u0621-\u063A\u0641-\u064A])([\u064B-\u0652\u0670]*)", kelime_kismi)
    if len(harfler_ve_harekeler) >= 4:
        ucuncu_hareke = harfler_ve_harekeler[2][1]
        # 3. harfi dammeli emir (اُكْتُبْ، اُنْظُرْ، اُدْخُلْ) veya meçhul fiil (اُسْتُخْرِجَ) ise Damme (اُ) alır
        if "\u064F" in ucuncu_hareke:
            return f"{on_bosluk}ا\u064F{kelime_kismi[1:]}"
    # Diğer tüm 7-10. bab fiil/mastarlar (اِسْتَرَحْتُ، اِشْتَرَيْتُ، اِنْتَهَى) ve 10 isim (اِبْن، اِسْم) Kesra (اِ) alır
    return f"{on_bosluk}ا\u0650{kelime_kismi[1:]}"


def hareke_siralamasini_normallestir(metin: str, ibtida_uygula: bool = True) -> str:
    if not metin:
        return ""
    metin = unicodedata.normalize("NFC", str(metin))
    metin = metin.replace("\u0640", "").replace("\u0671", "ا")
    # Hareke + Şedde -> Şedde + Hareke
    metin = re.sub(r"([\u064B-\u0650\u0652\u0670])(\u0651)", r"\2\1", metin)
    metin = metin.replace("آَ", "آ").replace("آُ", "آ").replace("آِ", "آ")
    # 'تَمَامِاً' gibi basım hatalarında (kısa hareke + tenvin elifi veya ardışık iki farklı hareke) çakışan ilk harekeyi temizle
    metin = re.sub(r"[\u064E\u064F\u0650\u0652]+(?=[\u064B-\u064D])", "", metin)
    metin = re.sub(r"[\u064E\u064F\u0650\u0652]+([\u0627\u0649])\u064B", "\u064B\\1", metin)
    metin = re.sub(r"([\u064E\u064F\u0650\u0652])[\u064E\u064F\u0650\u0652]+", r"\1", metin)
    metin = re.sub(r"([\u064B-\u0652])\1+", r"\1", metin)

    # Med harflerinin üzerindeki yanlış sükûnları ve kelime sonu med ي/و üzerindeki yanlış tenvinleri temizle (فِيٌ -> فِي، جَدِّيٌ -> جَدِّي)
    metin = re.sub(r"\u0650\u064A[\u0652\u064C\u064D]", "\u0650\u064A", metin)
    metin = re.sub(r"\u064F\u0648[\u0652\u064C\u064D]", "\u064F\u0648", metin)
    metin = re.sub(r"\u064E\u0627[\u0652\u064C\u064D]", "\u064E\u0627", metin)
    metin = metin.replace("اْ", "ا")

    # Cümle başı ve ortası 'اَل' yazımını standart 'ال' yapısına normallendir
    metin = re.sub(r"(^|[\s.،؛؟!?,:;…\n])اَل(?=[ْ\u0621-\u064A])", r"\1ال", metin)
    metin = re.sub(r"([وفبلك][\u064E\u0650\u064F]?)اَل(?=[ْ\u0621-\u064A])", r"\1ال", metin)
    metin = re.sub(r"([وف][\u064E\u0650\u064F]?[بلك][\u064E\u0650\u064F]?)اَل(?=[ْ\u0621-\u064A])", r"\1ال", metin)

    # 1. CÜMLE BAŞI (İBTİDA) HEMZETÜ'L-VASL HAREKESİ ATAMASI:
    # Cümle başında veya noktalama sonrasında 'ا + [ل hariç ünsüz] + ْ (sükûn)' ile başlayan kelimelere (اسْتَرَحْتُ -> اِسْتَرَحْتُ، اشْتَرَيْتُ -> اِشْتَرَيْتُ)
    if ibtida_uygula:
        metin = re.sub(
            r"(^|[.،؛؟!?,:;…\n]\s*)(ا[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652[\u0621-\u0652]*)",
            _ibtida_vasil_harekesi_ata,
            metin,
        )

    # 2. CÜMLE ORTASI (VASIL) HEMZETÜ'L-VASL HAREKESİ DÜŞÜRME:
    # Kat' hemzeli kelimeleri (إِسْلَام، إِحْسَان، إِنْسَان، إِسْمَاعِيل، إِنْشَاء، إِنْصَاف، إِنْفَاق، إِبْرَاهِيم، إِسْطَنْبُول vb.) korumak için:
    # - Hemzesiz 'ا' ile başlayan tüm vasıl kalıplarını,
    # - Yanlışlıkla 'إ' ile yazılmış bilinen vasıl köklerini (3. harften sonra uzatma elifi 'ا' gelmeyenleri) kapsar.
    _vasil_govde_deseni = (
        r"(?:ا[\u0650\u064F]?(?=[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652)"
        r"|إ[\u0650\u064F]?(?=(?:ب\u0652ن|س\u0652م|م\u0652ر|ث\u0652ن|س\u0652ت"
        r"|ن\u0652[طدصسشضجحخعغفقكلمنهوي]"
        r"|[جفمخشعقلمر]\u0652ت)(?!\u064E?\u0627)))"
    )
    metin = re.sub(
        r"(?<![.،؛؟!?,:;…\n]\s)(?<=\s)" + _vasil_govde_deseni,
        "ا",
        metin,
    )
    metin = re.sub(
        r"([وفبلك][\u064E\u0650\u064F]?)" + _vasil_govde_deseni,
        r"\1ا",
        metin,
    )

    # 3. İLTİKAÜ'S-SAKİNEYN (İKİ SAKİN HARF KARŞILAŞMASI GEÇİŞ HAREKELERİ:
    # A) (وَ/فَ)?مِنْ + ال -> مِنَ ال  |  (وَ/فَ)?مِنْ + Vasıl -> مِنِ
    metin = re.sub(r"(?:^|(?<=\s)|(?<=[وف]\u064E))مِنْ(?=\s+ال)", "مِنَ", metin)
    metin = re.sub(r"(?:^|(?<=\s)|(?<=[وف]\u064E))مِنْ(?=\s+ا[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652)", "مِنِ", metin)
    # B) Çoğul zamir/fiil Mîm-i Cem (هُمْ، كُمْ، أَنْتُمْ، عَلَيْكُمْ، عَلَيْهِمْ، بِهِمْ، فِيهِمْ، مِنْهُمْ، ذَهَبْتُمْ vb.) + ال veya Vasıl -> Damme (مُ)
    metin = re.sub(
        r"(هُمْ|كُمْ|أَنْتُمْ|عَلَيْكُمْ|بِكُمْ|لَكُمْ)(?=\s+ا(?:ل|[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652))",
        lambda m: m.group(1)[:-1] + "\u064F",
        metin,
    )
    metin = re.sub(
        r"([\u0647\u0643\u062A]\u064F\u0645|\u0647\u0650\u0645)\u0652(?=\s+ا(?:ل|[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652))",
        lambda m: m.group(1) + "\u064F",
        metin,
    )
    # C) Diğer tüm سكون'lu (ـْ) kelimelerden sonra ال veya Vasıl gelirse -> Kesra (ـِ) (Örn: كَانَتِ ال، قَدِ اجْتَمَعَ، عَنِ ال، أَنِ اسْتَمَعَ)
    metin = re.sub(
        r"([\u0621-\u063A\u0641-\u064A])\u0652(?=\s+ا(?:ل|[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652))",
        "\\1\u0650",
        metin,
    )
    # 4. 'الِامْتِحَانِ / الِاجْتِمَاعُ' gibi kelimelerdeki 'لِا' (Lâm-Elif) ligatürünün modeli durdurmasını önle -> 'الْاِ'
    metin = re.sub(r"الِا(?=[\u0621-\u064A]\u0652)", "الْاِ", metin)
    return metin


def _gunes_harfi_idgamini_duzenle(kelime: str, cumle_ici_mi: bool = True) -> str:
    """
    1. İmla istisnalarını (مائة -> مِئَة، أولئك -> أُلَئِكَ، عمرو -> عَمْر) düzeltir,
    2. Cümle ortasındaki yaygın özel isimlerde (مُحَمَّدٌ -> مُحَمَّدُ) yapay tenvini tek harekeye indirger,
    3. Güneş harfi öncesindeki ال / للـ takısında ل üzerindeki sükûnu kaldırır ve şedde garantisi verir.
    """
    m = re.match(r"^([«\"'()]*)([^\s.،؛؟!?,:;…»\"'()]+)([.،؛؟!?,:;…»\"'()]*)$", kelime)
    if not m:
        return kelime
    on_ek, govde, son_ek = m.group(1), m.group(2), m.group(3)
    yalin = arapca_harekeleri_soy(govde)

    mevsul_tam = _ism_mevsul_cozumle(yalin)
    if mevsul_tam is not None:
        return f"{on_ek}{mevsul_tam}{son_ek}"

    if yalin in IMLA_FONETIK_SOZLUGU:
        if yalin == "عمرو":
            # 'عَمْرٌو / عَمْرٍو' kelimesinde hareke/tenvin 'ر' üzerindedir, sondaki 'و' okunmaz
            govde = govde[:-1]
        else:
            son_hareke_m = re.search(r"([\u064B-\u0652]+)$", govde)
            son_h = son_hareke_m.group(1) if son_hareke_m else ""
            govde = IMLA_FONETIK_SOZLUGU[yalin] + son_h
        yalin = arapca_harekeleri_soy(govde)

    # Cümle ortasındaki yaygın özel isimlerde tenvin-i damm'ı (ـٌ) doğal tek dammaya (ـُ) sadeleştir
    if cumle_ici_mi and yalin in OZEL_ISIMLER_TENVINSIZ_KUMESI and govde.endswith("\u064C"):
        govde = govde[:-1] + "\u064F"

    if any(yalin.startswith(kok) for kok in EL_TAKISI_OLMAYAN_KOKLER):
        return f"{on_ek}{govde}{son_ek}"

    # (و/ف/ب/ك/ل)? + ال (veya لِ + ال -> لِلـ) + Güneş Harfi
    gunes_deseni = (
        r"^((?:[وفبكل][\u064E\u0650\u064F]?)*(?:ا[\u064E]?|ل[\u0650]?)ل)\u0652?(["
        + "".join(GUNES_HARFLERI_KUMESI)
        + r"])(\u0651?)"
    )

    def _idgam_uygula(eslesme):
        el_kismi = eslesme.group(1)
        g_harf = eslesme.group(2)
        sedde = "\u0651"
        return f"{el_kismi}{g_harf}{sedde}"

    govde = re.sub(gunes_deseni, _idgam_uygula, govde)
    return f"{on_ek}{govde}{son_ek}"


def kelime_sonunu_vakif_yap(kelime: str, kelime_turu: str = "genel", virgul_duragi_mi: bool = False, vakif_modu: str = "msa") -> str:
    m = re.match(r"^(.*?)([.،؛؟!?,:;…»\"\']*)$", kelime)
    if not m:
        return kelime
    govde, noktalama = m.group(1), m.group(2)
    if not govde:
        return kelime
    govde = hareke_siralamasini_normallestir(govde, ibtida_uygula=False)

    hareke_var_mi = bool(re.search(r"[\u064B-\u0652]", govde))
    if not hareke_var_mi:
        return govde + noktalama

    # Tek kelime modunda kullanıcı özellikle 'Fiil (Son Harekeyi Koru)' seçtiyse:
    if kelime_turu == "fiil" and not virgul_duragi_mi:
        govde = re.sub(r"[\u064B-\u064D]+$", "\u0652", govde)
        return govde + noktalama

    yalin_govde = arapca_harekeleri_soy(govde)
    klasik_mi = (str(vakif_modu or "").lower() == "klasik") or (str(kelime_turu or "").lower() == "klasik")

    # 1. Tâ-i Merbûta -> Sükûnlu Hâ (مَدْرَسَةٌ / مَدْرَسَةً -> مَدْرَسَهْ)
    if re.search(r"\u0629[\u064B-\u0652]*$", govde):
        govde = re.sub(r"\u0629[\u064B-\u0652]*$", "\u0647\u0652", govde)
        return govde + noktalama

    # 2. Tenvin-i Feth Vakfı: Medd-i İvaz (كِتَابَا / شَيْئَا / هُدَى / عَصَا) vs Diyalog Zarfları (شُكْرَنْ / عَفْوَنْ)
    if re.search(r"\u064B[\u0627\u0649]?$|[\u0627\u0649]\u064B$", govde):
        if (not klasik_mi) and (yalin_govde in TENVINI_KORUNACAK_YALIN_KELIMELER):
            return _tenvin_fethi_acik_nuna_cevir(govde) + noktalama
        return _tenvin_fethi_meddi_ivaza_cevir(govde) + noktalama

    # 3. Şeddeli son harf vakfı (مُهِمٌّ -> مُهِمّ)
    if re.search(r"\u0651[\u064B-\u0650]+$", govde):
        govde = re.sub(r"\u0651[\u064B-\u0650]+$", "\u0651", govde)
        return govde + noktalama

    # 5. Med / illet harfiyle biten isim ve fiiller (ve çoğul كَتَبُوا -> كَتَبُو، رَأَوْا -> رَأَوْ، الْقَاضِيَ -> الْقَاضِي)
    if re.search(r"(?:\u064F\u0648|\u064E\u0648\u0652?)\u0627$", govde):
        return govde[:-1] + noktalama
    if yalin_govde not in ("هو", "هي") and re.search(r"(?:\u0650\u064A|\u064F\u0648)\u064E$", govde):
        return govde[:-1] + noktalama
    if re.search(r"[\u0627\u0648\u064A\u0649]$", govde):
        return govde + noktalama

    # 6. Sahih harfle biten tüm isim ve fiillerde (hem virgülde hem cümle sonunda) harekeyi/tenvini sükûna çevir
    govde = re.sub(r"[\u064B-\u0650]+$", "\u0652", govde)
    return govde + noktalama


ARAPCA_HARF_ADLARI_SOZLUGU: Dict[str, str] = {
    "ا": "أَلِفْ", "أ": "أَلِفْ", "إ": "إِي", "آ": "أَلِفُ مَدّْ",
    "ء": "هَمْزَهْ", "ؤ": "هَمْزَهْ", "ئ": "هَمْزَهْ",
    "ب": "بَاءْ", "ت": "تَاءْ", "ث": "ثَاءْ", "ج": "جِيمْ", "ح": "حَاءْ", "خ": "خَاءْ",
    "د": "دَالْ", "ذ": "ذَالْ", "ر": "رَاءْ", "ز": "زَايْ", "س": "سِينْ", "ش": "شِينْ",
    "ص": "صَادْ", "ض": "ضَادْ", "ط": "طَاءْ", "ظ": "ظَاءْ", "ع": "عَيْنْ", "غ": "غَيْنْ",
    "ف": "فَاءْ", "ق": "قَافْ", "ك": "كَافْ", "ل": "لَامْ", "م": "مِيمْ", "ن": "نُونْ",
    "ه": "هَاءْ", "و": "وَاوْ", "ي": "يَاءْ",
    "ة": "تَاءٌ مَرْبُوطَهْ", "ى": "أَلِفٌ مَقْصُورَهْ", "لا": "لَامْ أَلِفْ",
}


def arapca_tek_harf_mi(metin: str) -> bool:
    s = re.sub(r"[\s.،؛؟!?,:;…«»\"'()\[\]\u200e\u200f\u0640]+", "", str(metin or ""))
    if not s:
        return False
    yalin = arapca_harekeleri_soy(s)
    if yalin == "لا":
        return True
    if len(yalin) == 2 and yalin[1] in ("ا", "ى") and ("\u064B" in s):
        return True
    return len(yalin) == 1 and bool(re.match(r"^[\u0621-\u064A]$", yalin))


def _arapca_tek_harf_akustik_cozumle(metin: str, ara_parca_mi: bool = False) -> Optional[str]:
    ham = unicodedata.normalize("NFC", str(metin or "")).replace("\u0640", "")
    ham = re.sub(r"^[\s«\"'()]+|[\s.،؛؟!?,:;…»\"'()]+$", "", ham)
    if not ham or " " in ham:
        return None
    son_nokta = "،" if ara_parca_mi else "."
    yalin = arapca_harekeleri_soy(ham)
    harekeler = re.findall(r"[\u064B-\u0652\u0670]", ham)

    if yalin == "لا" and not harekeler:
        return ARAPCA_HARF_ADLARI_SOZLUGU["لا"] + son_nokta
    if len(yalin) == 2 and yalin[1] in ("ا", "ى") and ("\u064B" in ham):
        return f"{yalin[0]}\u064E\u0646\u0652{son_nokta}"
    if len(yalin) != 1 or not re.match(r"^[\u0621-\u064A]$", yalin):
        return None

    harf = yalin
    if not harekeler:
        ad = ARAPCA_HARF_ADLARI_SOZLUGU.get(harf)
        return (ad + son_nokta) if ad else None

    h_set = set(harekeler)
    if "\u064B" in h_set:
        return f"{harf}\u064E\u0646\u0652{son_nokta}"
    if "\u064C" in h_set:
        return f"{harf}\u064F\u0646\u0652{son_nokta}"
    if "\u064D" in h_set:
        return f"{harf}\u0650\u0646\u0652{son_nokta}"
    if "\u0652" in h_set and len(h_set) == 1:
        return f"أ\u064E{harf}\u0652{son_nokta}"
    if "\u0651" in h_set:
        unlu = "\u064E" if "\u064E" in h_set else ("\u0650" if "\u0650" in h_set else ("\u064F" if "\u064F" in h_set else "\u064E"))
        ek_h = "" if harf == "ه" else "ه\u0652"
        return f"أ\u064E{harf}\u0651{unlu}{ek_h}{son_nokta}"

    for kisa_h in ("\u064E", "\u0650", "\u064F", "\u0670"):
        if kisa_h in h_set:
            if kisa_h == "\u0670":
                return f"{harf}\u064E\u0627{son_nokta}"
            return f"{harf}{kisa_h}{son_nokta}" if harf == "ه" else f"{harf}{kisa_h}ه\u0652{son_nokta}"
    return None


def arapca_akustik_metin_hazirla(
    metin: str,
    kelime_turu: str = "genel",
    hikmetli_durak_ekle: bool = False,
    ara_parca_mi: bool = False,
) -> str:
    _korunan_etk: List[str] = []

    def _etk_sakla(m: re.Match) -> str:
        _korunan_etk.append(m.group(0))
        return f" __LVARETK{len(_korunan_etk) - 1}__ "

    _maskeli_girdi = re.sub(r"\[\[[^\[\]]+\]\]|\[[^\[\]]+\]", _etk_sakla, str(metin or ""))
    if not _korunan_etk:
        _tek_h_coz = _arapca_tek_harf_akustik_cozumle(_maskeli_girdi, ara_parca_mi=ara_parca_mi)
        if _tek_h_coz is not None:
            return hareke_siralamasini_normallestir(_tek_h_coz, ibtida_uygula=False)
    temiz = hareke_siralamasini_normallestir(_maskeli_girdi.strip().replace("\u200f", "").replace("\u200e", ""))
    _arap_alfabe_mi = bool(re.search(r"[\u0600-\u06FF]", temiz)) and not bool(re.search(r"[پچژگک]", temiz))
    if not _arap_alfabe_mi:
        _yalin = re.sub(r"\s{2,}", " ", temiz).strip()
        if _korunan_etk:
            _yalin = re.sub(r"__LVARETK(\d+)__", lambda m: _korunan_etk[int(m.group(1))], _yalin)
            _yalin = re.sub(r"\s{2,}", " ", _yalin).strip()
        if _yalin and not ara_parca_mi and not re.search(r"[.!?؟…\]]$", _yalin):
            _yalin += "."
        return _yalin
    temiz = (
        temiz.replace("«", "")
        .replace("»", "")
        .replace('"', "")
        .replace("“", "")
        .replace("”", "")
        .replace("(", "")
        .replace(")", "")
    )
    temiz = re.sub(r"(?<!\d):(?!\d)", "،", temiz)

    # Satır ortasında birden fazla cümle varsa (kısaltma أ.د. ve sayı 3.5 hariç) ara noktaları virgüle çevir
    def _ara_noktayi_virgule_cevir(m: re.Match) -> str:
        bas = m.start()
        onceki_dilim = m.string[max(0, bas - 3) : bas + 1]
        if re.search(r"(?:^|[\s.])[\u0621-\u064A]\.$", onceki_dilim):
            return m.group(0)
        if bas > 0 and m.string[bas - 1].isdigit():
            return m.group(0)
        return "، "

    temiz = re.sub(r"[.؛;]+\s+(?=[\u0621-\u064A]{2})", _ara_noktayi_virgule_cevir, temiz)

    kelime_sayisi_ham = len(temiz.split())
    if "،" not in temiz:
        if hikmetli_durak_ekle and kelime_sayisi_ham >= 5:
            for baglac in [" وَلَا ", " بَلْ ", " وَإِنَّمَا ", " فَلَا ", " فَإِنَّهُ ", " ولا ", " بل ", " وإنما "]:
                if baglac in temiz:
                    temiz = temiz.replace(baglac, f"،{baglac}", 1)
                    break
        elif kelime_sayisi_ham >= 9:
            # 9+ kelimelik uzun cümlelerde yan tümce bağlaçlarından önce doğal nefes/vakıf durağı ekle
            for yan_baglac in [" حَيْثُ ", " كَمَا ", " بَيْنَمَا ", " لَكِنَّ ", " وَلَكِنَّ ", " وَلِذَلِكَ ", " لِأَنَّ ", " إِلَّا أَنَّ "]:
                if yan_baglac in temiz:
                    temiz = temiz.replace(yan_baglac, f"،{yan_baglac}", 1)
                    break

    temiz = re.sub(r"\s{2,}", " ", temiz).strip()
    if not temiz:
        return temiz

    kelimeler = temiz.split(" ")
    islenmis = []
    _son_gercek_idx = max((idx_k for idx_k, w_k in enumerate(kelimeler) if not w_k.startswith('__LVARETK')), default=-1)
    for i, klm in enumerate(kelimeler):
        if klm.startswith('__LVARETK') and klm.endswith('__'):
            islenmis.append(klm)
            continue
        # 1. Güneş harfi şeddesi ve imla düzeltmesi (مائة -> مئة)
        klm = _gunes_harfi_idgamini_duzenle(klm)
        # 2. Kelime içindeki (ـاً) yazımını standart (ـًا) sırasına normallendir
        klm = re.sub(r"([\u0627\u0649])\u064B(?=[.،؛؟!?,:;…]*$)", "\u064B\\1", klm)
        # 3. Çoğul fiil (ـَوْا) sonrasında ال veya Vasıl gelirse (رَأَوْا الْوَلَدَ -> رَأَوُ الْوَلَدَ) İltikaü's-Sakineyn dammesi ver
        sonraki_vasl_mi = (i + 1 < len(kelimeler)) and bool(
            re.match(r"^ا(?:ل|[\u0621-\u063A\u0641-\u0643\u0645-\u064A]\u0652)", kelimeler[i + 1])
        )
        if sonraki_vasl_mi:
            klm = re.sub(r"(\u064E\u0648)\u0652?\u0627$", "\\1\u064F", klm)
        # 4. Çoğul fiil sonundaki okunmayan elifü'l-fârika'yı temizle (قَرَؤُوا -> قَرَؤُو، رَأَوْا -> رَأَوْ)
        klm = re.sub(r"(\u064F\u0648|\u064E\u0648\u0652?)\u0627(?=[.،؛؟!?,:;…]*$)", r"\1", klm)

        son_kelime_mi = (i == _son_gercek_idx)
        tam_cumle_duragi_mi = bool(re.search(r"[.؟!?…]$", klm))
        virgul_duragi_mi = bool(re.search(r"[،؛,:;]$", klm)) and not son_kelime_mi

        if (son_kelime_mi and not ara_parca_mi) or tam_cumle_duragi_mi:
            tur_param = kelime_turu if (len(kelimeler) == 1 and son_kelime_mi) else "genel"
            islenmis.append(kelime_sonunu_vakif_yap(klm, kelime_turu=tur_param, virgul_duragi_mi=False))
        elif virgul_duragi_mi:
            islenmis.append(kelime_sonunu_vakif_yap(klm, kelime_turu="genel", virgul_duragi_mi=True))
        else:
            # Cümle ortasındaki tüm fetha tenvinlerde (تُفَّاحًا أَحْمَرَ، شُكْرًا لَكَ) ğunneyi ve uzatmayı önlemek için açık نْ kullan
            m_ic = re.match(r"^(.*?)([.،؛؟!?,:;…»\"\']*)$", klm)
            if m_ic:
                g_ic, n_ic = m_ic.group(1), m_ic.group(2)
                if re.search(r"\u064B[\u0627\u0649]?$|[\u0627\u0649]\u064B$", g_ic):
                    klm = _tenvin_fethi_acik_nuna_cevir(g_ic) + n_ic
            islenmis.append(klm)

    sonuc = " ".join(islenmis)
    if ara_parca_mi:
        if not re.search(r"[.،؛؟!?,:;…]$", sonuc):
            sonuc += "،"
    else:
        sonuc = re.sub(r"[،؛,:;]+$", ".", sonuc)
        if not re.search(r"[.؟!…]$", sonuc):
            sonuc += "."
    if _korunan_etk:
        sonuc = re.sub(r"__LVARETK(\d+)__", lambda m: _korunan_etk[int(m.group(1))], sonuc)
        sonuc = re.sub(r"\s{2,}", " ", sonuc).strip()
    return sonuc


def _referans_prompt_metni_hazirla(ref_metin: str, yerlesik_mi: bool = False) -> str:
    """
    Referans seste okunan Arapça metni (Prompt Text) Spark-TTS için hazırlar.
    - Yerleşik 8 seste REF_METIN_1 / REF_METIN_2 olduğu gibi korunur.
    - Kullanıcı özel seslerinde cümle ortasındaki noktalar ('.', '؟', '!', '؛') virgüle ('،') çevrilir ki
      LLM referans metnin ortasında erken EOS (cümle bitişi) üretip cızırtıya girmesin!
    """
    temiz = str(ref_metin or "").strip()
    if not temiz:
        return ""
    if yerlesik_mi:
        return temiz

    temiz = hareke_siralamasini_normallestir(temiz)
    temiz = re.sub(r"[«»\"“”()]", "", temiz)
    govde = re.sub(r"[.،؛؟!?,:;…]+$", "", temiz).strip()
    _arapca_var = bool(re.search(r"[\u0600-\u06FF]", govde))
    govde = re.sub(r"[.؟!?;:؛]+\s*", "، " if _arapca_var else ", ", govde)
    govde = re.sub(r"\s{2,}", " ", govde).strip()
    if not govde:
        return ""
    return govde + "."

NEFES_SINIRI_BAGLACLAR_YALIN = {
    "و", "ف", "ثم", "أو", "او", "بل", "لكن", "ولكن", "حيث", "كما",
    "بينما", "فيما", "لان", "لأن", "ولذلك", "لذلك", "حتى", "إذ", "اذ", "إلا", "الا",
}


def uzun_metni_cumlelere_bol(arapca_paragraf: str, maks_kelime: int = 12) -> List[str]:
    ham_metin = str(arapca_paragraf or "").strip()
    if not ham_metin:
        return []

    satir_bloklari = [re.sub(r"[ \t]+", " ", s.strip()) for s in ham_metin.splitlines() if s.strip()]
    ham_cumleler: List[str] = []
    for blok in satir_bloklari:
        # Ondalık sayı (3.5) ve tek harfli kısaltma noktalarında cümleyi yanlış bölme
        parcalar = re.split(r"(?<!\b[\u0621-\u064A])(?<!\d)(?<=[.؟!?\u061F…])\s+(?!\d)", blok)
        for p in parcalar:
            if p.strip():
                ham_cumleler.append(p.strip())

    sonuc_parcalar: List[str] = []
    min_grup_kelime = max(5, maks_kelime - 4)

    for cumle in ham_cumleler:
        kelimeler = cumle.split()
        if len(kelimeler) <= maks_kelime:
            sonuc_parcalar.append(cumle)
        else:
            alt_parcalar = re.split(r"(?<=[،؛,;])\s+", cumle)
            tampon: List[str] = []
            for alt in alt_parcalar:
                alt = alt.strip()
                if not alt:
                    continue
                if len(" ".join(tampon + [alt]).split()) <= maks_kelime:
                    tampon.append(alt)
                else:
                    if tampon:
                        sonuc_parcalar.append(" ".join(tampon))
                        tampon = []
                    alt_kelimeler = alt.split()
                    if len(alt_kelimeler) > maks_kelime:
                        gecici_grup: List[str] = []
                        for k_i, klm in enumerate(alt_kelimeler):
                            gecici_grup.append(klm)
                            son_klm_temiz = klm.rstrip(".،؛؟!?,:;…")
                            son_klm_harekesiz = arapca_harekeleri_soy(son_klm_temiz)
                            edat_mi = (
                                son_klm_temiz in BOLUNMEZ_ARAPCA_EDATLAR
                                or son_klm_harekesiz in BOLUNMEZ_ARAPCA_EDATLAR_HAREKESIZ
                            )
                            sonraki_klm = alt_kelimeler[k_i + 1] if (k_i + 1 < len(alt_kelimeler)) else ""
                            sonraki_temiz = sonraki_klm.rstrip(".،؛؟!?,:;…")
                            sonraki_yalin = arapca_harekeleri_soy(sonraki_temiz)

                            # 'وَالِدٌ / وَالِدَةٌ' gibi kök harfi 'و' olan veya tenvinle biten isimleri bağlaç sayma
                            sonraki_tenvinli_mi = bool(re.search(r"[\u064B-\u064D]$", sonraki_temiz))
                            sonraki_walid_mi = sonraki_yalin.startswith(("والد", "فالج", "فالح"))
                            sonraki_baglac_mi = (
                                sonraki_yalin in NEFES_SINIRI_BAGLACLAR_YALIN
                                or (
                                    sonraki_yalin.startswith((
                                        "وال", "فال", "وقد", "فقد", "ولا", "فلا", "وإن", "فإن",
                                        "ولم", "فلم", "ولن", "فلن", "ومن", "وفي", "وعلى", "وإلى",
                                    ))
                                    and not sonraki_tenvinli_mi
                                    and not sonraki_walid_mi
                                )
                            )

                            # İzafet (Muzaf + Muzafun İleyh) ve Sıfat Tamlaması (ال + ال) bütünlüğünü koru
                            izafet_mi = (
                                not son_klm_harekesiz.startswith(("ال", "وال", "فال", "بال", "كال", "لل"))
                                and not bool(re.search(r"[\u064B-\u064D\u0652]$", son_klm_temiz))
                                and sonraki_yalin.startswith("ال")
                                and sonraki_temiz.endswith("\u0650")
                            )
                            sifat_tamlamasi_mi = (
                                son_klm_harekesiz.startswith(("ال", "وال", "فال", "بال", "كال", "لل"))
                                and sonraki_yalin.startswith("ال")
                            )
                            tamlama_korumasi = (izafet_mi or sifat_tamlamasi_mi) and (len(gecici_grup) < maks_kelime + 4)

                            # 1. Öncelik: 6+ kelimeye ulaşıldığında sonraki kelime bağlaçsa doğal nefes sınırından böl
                            if len(gecici_grup) >= min_grup_kelime and sonraki_baglac_mi and not edat_mi and not tamlama_korumasi:
                                sonuc_parcalar.append(" ".join(gecici_grup))
                                gecici_grup = []
                            # 2. Öncelik: Maksimum kelime sınırına ulaşıldıysa ve edat/tamlama değilse böl
                            elif len(gecici_grup) >= maks_kelime and not edat_mi and not tamlama_korumasi:
                                sonuc_parcalar.append(" ".join(gecici_grup))
                                gecici_grup = []

                        if gecici_grup:
                            if sonuc_parcalar and len(gecici_grup) <= 3:
                                sonuc_parcalar[-1] = sonuc_parcalar[-1] + " " + " ".join(gecici_grup)
                            else:
                                sonuc_parcalar.append(" ".join(gecici_grup))
                    else:
                        tampon = [alt]
            if tampon:
                sonuc_parcalar.append(" ".join(tampon))

    return sonuc_parcalar
