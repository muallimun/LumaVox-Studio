# -*- coding: utf-8 -*-
"""Backward-compatible facade re-exporting split UI modules."""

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
from ui.arabic_tashkeel import (
    ARAPCA_HARF_REGEX,
    ARAPCA_HAREKE_REGEX,
    HARF_VE_HAREKE_CIFT_REGEX,
    YEREL_EGITIM_HAREKE_SOZLUGU,
    arapca_hareke_analizi_yap,
    ArapcaHarekelemeMotoru,
    HarekeUyariVeOnayDialog,
    oturumda_hareke_uyarisi_aktif_mi,
    oturumda_hareke_uyarisini_sustur,
)
from ui.guide_and_updater import (
    BaslangicTuruDialog,
    KullanimKilavuzuDialog,
    GitHubGuncellemeKontrolWorker,
    GuncellemeKontrolDialog,
)
