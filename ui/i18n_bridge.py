# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0) — Live UI Language Switcher & Automatic RTL Bridge Mixin
"""

from typing import List, Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QWidget,
)

from core.i18n import SUPPORTED_LANGUAGES, i18n, tr
from ui.theme_and_params import APP_VERSION


def _qt_amp(metin: str) -> str:
    """QPushButton ve QTabWidget metinlerinde tek '&' isaretinin gizlenmesini onler."""
    return str(metin or "").replace("&", "&&")


def _buton_yanina_ekle(hedef_btn: QWidget, eklenecek_widget: QWidget) -> bool:
    ebeveyn = hedef_btn.parentWidget()
    if ebeveyn is None or ebeveyn.layout() is None:
        return False

    def _ara(lay: QLayout) -> bool:
        for i in range(lay.count()):
            it = lay.itemAt(i)
            if it is None:
                continue
            if it.widget() is hedef_btn and isinstance(lay, QHBoxLayout):
                lay.insertWidget(i + 1, eklenecek_widget)
                return True
            alt_lay = it.layout()
            if alt_lay is not None and _ara(alt_lay):
                return True
        return False

    return _ara(ebeveyn.layout())


class LumaVoxI18nMixin:
    """Ana pencereye ust bar canli dil secicisi ve otomatik RTL/LTR yonlendirmesi ekler."""

    def _lumavox_i18n_baslat(self) -> None:
        self._lv_lbl_brand: Optional[QLabel] = None
        self._lv_lbl_subtitle: Optional[QLabel] = None
        self._lv_btn_view_mode: Optional[QPushButton] = None
        self._lv_btn_gpu_opt: Optional[QPushButton] = None
        self._lv_btn_models: Optional[QPushButton] = None
        self._lv_btn_play_last: Optional[QPushButton] = None
        self._lv_btn_stop_audio: Optional[QPushButton] = None
        self._lv_btn_vendor: Optional[QPushButton] = None
        self._lv_main_tabs: Optional[QTabWidget] = None
        self._lv_sub_tabs_5: Optional[QTabWidget] = None
        self._lv_always_rtl_widgets: List[QWidget] = []

        for cls in (QTextEdit, QLineEdit):
            for w in self.findChildren(cls):
                if w.layoutDirection() == Qt.RightToLeft:
                    self._lv_always_rtl_widgets.append(w)

        for lbl in self.findChildren(QLabel):
            txt = lbl.text()
            if "LUMAVOX STUDIO" in txt.upper() or "SES STÜDYOSU" in txt.upper():
                self._lv_lbl_brand = lbl
            elif "24kHz Neural" in txt or "Vakıf/Vasıl" in txt:
                self._lv_lbl_subtitle = lbl

        for btn in self.findChildren(QPushButton):
            temiz_txt = btn.text().replace("&&", "&")
            if "Görünüm:" in temiz_txt or "KOLAY MOD" in temiz_txt or "UZMAN MOD" in temiz_txt:
                self._lv_btn_view_mode = btn
            elif "GPU Optimize" in temiz_txt:
                self._lv_btn_gpu_opt = btn
            elif "Modeller" in temiz_txt and "Kurulum" in temiz_txt:
                self._lv_btn_models = btn
            elif "Son Üretilen Sesi Dinle" in temiz_txt:
                self._lv_btn_play_last = btn
            elif "Sesi Durdur" in temiz_txt:
                self._lv_btn_stop_audio = btn
            elif "Muallimun" in temiz_txt and "muallimun." in temiz_txt.lower():
                self._lv_btn_vendor = btn

        for tw in self.findChildren(QTabWidget):
            if tw.count() == 5 and self._lv_main_tabs is None:
                self._lv_main_tabs = tw
            elif tw.count() == 2 and self._lv_sub_tabs_5 is None:
                ilk_sekme = tw.tabText(0)
                if "Diyalog" in ilk_sekme or "Dialogue" in ilk_sekme:
                    self._lv_sub_tabs_5 = tw

        kayitli_dil = str(self.config_manager.user_settings.get("arayuz_dili", "auto")).strip()
        aktif_kod = i18n.load_language(kayitli_dil, notify=False)
        if kayitli_dil in ("", "auto"):
            self.config_manager.user_settings["arayuz_dili"] = aktif_kod
            self.config_manager.save_user_settings()

        self.cmb_arayuz_dili = QComboBox(self)
        self.cmb_arayuz_dili.setCursor(Qt.PointingHandCursor)
        self.cmb_arayuz_dili.setMinimumWidth(120)
        self.cmb_arayuz_dili.setStyleSheet("QComboBox { font-weight: 600; padding: 4px 8px; }")
        for kod, etiket in SUPPORTED_LANGUAGES:
            self.cmb_arayuz_dili.addItem(etiket, kod)

        idx = self.cmb_arayuz_dili.findData(aktif_kod)
        if idx >= 0:
            self.cmb_arayuz_dili.setCurrentIndex(idx)
        self.cmb_arayuz_dili.currentIndexChanged.connect(self._arayuz_dili_secildi)

        for hedef in (self._lv_btn_models, self._lv_btn_gpu_opt, self._lv_btn_view_mode):
            if hedef is not None and _buton_yanina_ekle(hedef, self.cmb_arayuz_dili):
                break

        self.arayuz_dilini_uygula()

    def _arayuz_dili_secildi(self, _index: int) -> None:
        secilen_kod = str(self.cmb_arayuz_dili.currentData() or "en")
        self.config_manager.user_settings["arayuz_dili"] = secilen_kod
        self.config_manager.save_user_settings()
        i18n.load_language(secilen_kod, notify=True)
        self.arayuz_dilini_uygula()

    def _gorunum_buton_metnini_dil_ile_guncelle(self) -> None:
        if getattr(self, "_lv_btn_view_mode", None) is not None:
            uzman_mi = bool(
                getattr(
                    self,
                    "uzman_mod",
                    self.config_manager.user_settings.get("uzman_mod_aktif", False),
                )
            )
            anahtar = "toolbar.expert_mode" if uzman_mi else "toolbar.easy_mode"
            self._lv_btn_view_mode.setText(_qt_amp(tr(anahtar)))

    def arayuz_dilini_uygula(self) -> None:
        yon = Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight
        app = QApplication.instance()
        if app is not None:
            app.setLayoutDirection(yon)
        self.setLayoutDirection(yon)

        for rtl_w in self._lv_always_rtl_widgets:
            try:
                rtl_w.setLayoutDirection(Qt.RightToLeft)
            except RuntimeError:
                pass

        self.setWindowTitle(tr("app.window_title", version=APP_VERSION))
        if self._lv_lbl_brand is not None:
            self._lv_lbl_brand.setMaximumWidth(16777215)
            self._lv_lbl_brand.setText(f"🎙️ {tr('app.brand_upper')}")
        if self._lv_lbl_subtitle is not None:
            self._lv_lbl_subtitle.setMaximumWidth(16777215)
            self._lv_lbl_subtitle.setText(tr("app.subtitle"))

        self._gorunum_buton_metnini_dil_ile_guncelle()
        if self._lv_btn_gpu_opt is not None:
            self._lv_btn_gpu_opt.setText(_qt_amp(tr("toolbar.gpu_optimize")))
        if self._lv_btn_models is not None:
            self._lv_btn_models.setText(_qt_amp(tr("toolbar.models_setup")))
        if hasattr(self, "cmb_arayuz_dili"):
            self.cmb_arayuz_dili.setToolTip(tr("toolbar.lang_tooltip"))

        if self._lv_main_tabs is not None and self._lv_main_tabs.count() >= 5:
            for idx, key in enumerate(("tabs.tab1", "tabs.tab2", "tabs.tab3", "tabs.tab4", "tabs.tab5")):
                self._lv_main_tabs.setTabText(idx, _qt_amp(tr(key)))

        if self._lv_sub_tabs_5 is not None and self._lv_sub_tabs_5.count() >= 2:
            self._lv_sub_tabs_5.setTabText(0, _qt_amp(tr("tabs.tab5_dialogue")))
            self._lv_sub_tabs_5.setTabText(1, _qt_amp(tr("tabs.tab5_longtext")))

        if self._lv_btn_play_last is not None:
            self._lv_btn_play_last.setText(_qt_amp(tr("footer.play_last")))
        if self._lv_btn_stop_audio is not None:
            self._lv_btn_stop_audio.setText(_qt_amp(tr("footer.stop_audio")))
        if self._lv_btn_vendor is not None:
            self._lv_btn_vendor.setText(_qt_amp(tr("footer.vendor_btn")))