import re
# -*- coding: utf-8 -*-
"""
LumaVox Studio (v2.0) — Live UI Language Switcher & Automatic RTL Bridge Mixin

Bu modül iki şey sağlar:

1. Widget bağlama yardımcıları (``bind_text``, ``bind_tooltip`` ...): Widget'a
   çeviri anahtarını Qt dinamik özelliği olarak yazar ve metni hemen uygular.
   Dil değiştiğinde ``retranslate_widgets()`` tüm bağlı widget'ları yeniden
   çevirir. Özellikler C++ nesnesinde tutulduğu için Python sarmalayıcısı
   çöpe gitse bile bağlama kaybolmaz.

2. Dil-bağımsız durum kodları (``STATUS_*``): Tablo hücrelerinde görünen metin
   yerelleştirilir, fakat filtreleme / hatalıları tekrar üretme / durum kontrolü
   her zaman ``LV_STATUS_ROLE`` içindeki koda göre yapılır.
"""

import json
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QWidget,
)

try:  # PySide6 >= 6.0
    from shiboken6 import isValid as _qt_gecerli_mi
except Exception:  # pragma: no cover
    def _qt_gecerli_mi(_obj: Any) -> bool:  # type: ignore[misc]
        return True

from core.i18n import (
    LRI,
    PDI,
    STATUS_CODES,
    SUPPORTED_LANGUAGES,
    bidi_protect,
    contains_rtl_script,
    i18n,
    is_simple_ltr_token,
    ltr_isolate,
    tr as _core_tr,
    tr_raw,
)

__all__ = [
    "tr",
    "tr_raw",
    "ltr",
    "ltr_isolate",
    "is_rtl",
    "bind_text",
    "bind_tooltip",
    "bind_placeholder",
    "bind_title",
    "bind_window_title",
    "bind_format",
    "bind_html",
    "bind_tab_text",
    "add_tab",
    "LazyText",
    "lazy_tr",
    "bind_header_labels",
    "add_combo_item",
    "bind_combo_item",
    "fix_direction",
    "retranslate_widgets",
    "on_language_changed",
    "LV_STATUS_ROLE",
    "LV_STATUS_DETAIL_ROLE",
    "LV_I18N_KEY_ROLE",
    "LV_I18N_ARGS_ROLE",
    "STATUS_READY",
    "STATUS_EXISTING",
    "STATUS_GENERATING",
    "STATUS_PREPARING",
    "STATUS_SUCCESS",
    "STATUS_ERROR",
    "STATUS_MISSING",
    "STATUS_CORRUPT",
    "STATUS_SKIPPED",
    "STATUS_STOPPED",
    "STATUS_NOT_GENERATED",
    "STATUS_OK_SET",
    "STATUS_FAILED_SET",
    "STATUS_PENDING_SET",
    "STATUS_ACTIVE_SET",
    "status_text",
    "status_key",
    "status_icon",
    "normalize_status",
    "status_code_from_legacy",
    "set_status_item",
    "item_status_code",
    "item_status_detail",
    "bind_status_column",
    "status_is_ok",
    "status_is_failed",
    "status_is_pending",
    "status_is_active",
    "status_highlight_type",
    "LumaVoxI18nMixin",
]


# ════════════════════════════════════════════════════════════════════════
# Çeviri ve yön yardımcıları
# ════════════════════════════════════════════════════════════════════════

def is_rtl() -> bool:
    return i18n.is_rtl()


def ltr(deger: Any) -> str:
    """Çalışma anında metne eklenen sayı / yol / sürüm / dosya adı için yön yalıtımı.

    Yalnızca RTL arayüzde ve değer Arapça/Farsça harf içermiyorsa yalıtır.
    """
    s = str(deger if deger is not None else "")
    if not s or not i18n.is_rtl() or contains_rtl_script(s):
        return s
    return ltr_isolate(s)


def tr(key: str, default: str = "", **kwargs: Any) -> str:
    """``core.i18n.tr`` ile aynı; RTL arayüzde karmaşık biçim argümanlarını (boşluklu yol,
    parantezli dosya adı vb.) önceden yön yalıtımına alır. Basit değerler (sayı, sürüm)
    çekirdek tarafından çevresindeki Latin metinle birlikte yalıtılır."""
    if kwargs and i18n.is_rtl():
        kwargs = {
            k: (ltr(v) if isinstance(v, str) and v and not is_simple_ltr_token(v) else v)
            for k, v in kwargs.items()
        }
    return _core_tr(key, default, **kwargs)


def _qt_amp(metin: str) -> str:
    """QPushButton ve QTabWidget metinlerinde tek '&' isaretinin gizlenmesini onler."""
    return str(metin or "").replace("&", "&&")


def _json_default(o: Any) -> Any:
    if type(o).__name__ == "LazyText":
        return {"__lv_lazy__": o.key, "kw": o.kwargs}
    return str(o)


def _args_json(kwargs: Dict[str, Any]) -> str:
    if not kwargs:
        return ""
    try:
        return json.dumps(kwargs, ensure_ascii=False, default=_json_default)
    except Exception:
        return ""


def _args_yukle(ham: Any) -> Dict[str, Any]:
    if not ham:
        return {}
    try:
        veri = json.loads(str(ham))
    except Exception:
        return {}
    if not isinstance(veri, dict):
        return {}
    for k, v in list(veri.items()):
        if isinstance(v, dict) and "__lv_lazy__" in v:
            veri[k] = LazyText(str(v["__lv_lazy__"]), **(v.get("kw") or {}))
    return veri


def _render(key: str, args: Dict[str, Any], default: str = "") -> str:
    return tr(key, default, **args)


# ════════════════════════════════════════════════════════════════════════
# Widget bağlama (binding) yardımcıları
# ════════════════════════════════════════════════════════════════════════

_P_TEXT = "lvTextKey"
_P_TEXT_ARGS = "lvTextArgs"
_P_TIP = "lvTipKey"
_P_TIP_ARGS = "lvTipArgs"
_P_PH = "lvPlaceholderKey"
_P_PH_ARGS = "lvPlaceholderArgs"
_P_TITLE = "lvTitleKey"
_P_TITLE_ARGS = "lvTitleArgs"
_P_WTITLE = "lvWindowTitleKey"
_P_WTITLE_ARGS = "lvWindowTitleArgs"
_P_FORMAT = "lvFormatKey"
_P_FORMAT_ARGS = "lvFormatArgs"
_P_HTML = "lvHtmlKey"
_P_HTML_ARGS = "lvHtmlArgs"
_P_TABS = "lvTabKeys"
_P_HEADERS = "lvHeaderKeys"
_P_STATUS_COLS = "lvStatusColumns"
_P_FIXED_DIR = "lvFixedDir"

LV_I18N_KEY_ROLE = int(Qt.UserRole) + 103
LV_I18N_ARGS_ROLE = int(Qt.UserRole) + 104


def _qobject_mi(w: Any) -> bool:
    return isinstance(w, QObject)


def _uygula_metin(w: Any, metin: str) -> None:
    if isinstance(w, QGroupBox):
        w.setTitle(_qt_amp(metin))
    elif isinstance(w, QAbstractButton):
        w.setText(_qt_amp(metin))
        if w.maximumWidth() > 1000:
            w.setSizePolicy(QSizePolicy.Minimum, w.sizePolicy().verticalPolicy())
        w.updateGeometry()
    elif isinstance(w, (QLabel, QLineEdit)):
        w.setText(metin)
    elif isinstance(w, (QTextEdit, QPlainTextEdit)):
        w.setPlainText(metin)
    elif hasattr(w, "setText"):
        w.setText(metin)  # type: ignore[attr-defined]
    elif isinstance(w, QWidget) and w.isWindow():
        w.setWindowTitle(metin)


def bind_text(w: Any, key: str, default: str = "", **kwargs: Any) -> Any:
    """Widget'ın görünen metnini (buton/etiket/onay kutusu/QGroupBox başlığı) anahtara bağlar.

    Dinamik değerler için aynı çağrıyı yeni argümanlarla tekrarlayın; dil değişiminde
    son argümanlar korunur. QObject olmayan nesnelerde (ör. QTableWidgetItem) yalnızca
    metin yazılır.
    """
    if _qobject_mi(w):
        w.setProperty(_P_TEXT, key)
        w.setProperty(_P_TEXT_ARGS, _args_json(kwargs))
    _uygula_metin(w, _render(key, kwargs, default))
    return w


def bind_tooltip(w: Any, key: str, default: str = "", **kwargs: Any) -> Any:
    if _qobject_mi(w):
        w.setProperty(_P_TIP, key)
        w.setProperty(_P_TIP_ARGS, _args_json(kwargs))
    w.setToolTip(_render(key, kwargs, default))
    return w


def bind_placeholder(w: Any, key: str, default: str = "", **kwargs: Any) -> Any:
    if _qobject_mi(w):
        w.setProperty(_P_PH, key)
        w.setProperty(_P_PH_ARGS, _args_json(kwargs))
    if hasattr(w, "setPlaceholderText"):
        w.setPlaceholderText(_render(key, kwargs, default))  # type: ignore[attr-defined]
    return w


def bind_title(w: QGroupBox, key: str, default: str = "", **kwargs: Any) -> QGroupBox:
    w.setProperty(_P_TITLE, key)
    w.setProperty(_P_TITLE_ARGS, _args_json(kwargs))
    w.setTitle(_qt_amp(_render(key, kwargs, default)))
    return w


def bind_window_title(w: QWidget, key: str, default: str = "", **kwargs: Any) -> QWidget:
    w.setProperty(_P_WTITLE, key)
    w.setProperty(_P_WTITLE_ARGS, _args_json(kwargs))
    w.setWindowTitle(_render(key, kwargs, default))
    return w


def bind_format(w: QProgressBar, key: str, default: str = "", **kwargs: Any) -> QProgressBar:
    """QProgressBar.setFormat metnini bağlar (``%p`` gibi Qt yer tutucuları korunur)."""
    w.setProperty(_P_FORMAT, key)
    w.setProperty(_P_FORMAT_ARGS, _args_json(kwargs))
    w.setFormat(_render(key, kwargs, default))
    return w


def bind_html(w: QWidget, key: str, default: str = "", **kwargs: Any) -> QWidget:
    """QTextEdit/QTextBrowser içeriğini (setHtml) veya QLabel zengin metnini bağlar."""
    w.setProperty(_P_HTML, key)
    w.setProperty(_P_HTML_ARGS, _args_json(kwargs))
    metin = _render(key, kwargs, default)
    if hasattr(w, "setHtml"):
        w.setHtml(metin)  # type: ignore[attr-defined]
    elif hasattr(w, "setText"):
        w.setText(metin)  # type: ignore[attr-defined]
    return w


def bind_tab_text(tw: QTabWidget, index: int, key: str, default: str = "") -> None:
    harita = _args_yukle(tw.property(_P_TABS))
    harita[str(int(index))] = key
    tw.setProperty(_P_TABS, json.dumps(harita, ensure_ascii=False))
    if 0 <= index < tw.count():
        tw.setTabText(index, _qt_amp(tr(key, default)))


def add_tab(tw: QTabWidget, sayfa: QWidget, key: str, default: str = "") -> int:
    """``tw.addTab(sayfa, metin)`` karşılığı; sekme başlığı dil değişiminde güncellenir."""
    idx = tw.addTab(sayfa, "")
    bind_tab_text(tw, idx, key, default)
    return idx


class LazyText:
    """Modül seviyesindeki sabit sözlüklerde kullanılan tembel çeviri.

    ``str(obj)`` / f-string / ``format`` her çağrıldığında GEÇERLİ dilde çevrilir.
    Qt API'lerine verilirken ``str(...)`` ile dönüştürün.
    """

    __slots__ = ("key", "kwargs")

    def __init__(self, key: str, **kwargs: Any) -> None:
        self.key = key
        self.kwargs = kwargs

    def __str__(self) -> str:
        return tr(self.key, **self.kwargs)

    def __format__(self, spec: str) -> str:
        return format(str(self), spec)

    def __repr__(self) -> str:
        return f"LazyText({self.key!r})"

    def __add__(self, other: Any) -> str:
        return str(self) + str(other)

    def __radd__(self, other: Any) -> str:
        return str(other) + str(self)

    def __len__(self) -> int:
        return len(str(self))

    def __contains__(self, item: Any) -> bool:
        return str(item) in str(self)

    def __getattr__(self, name: str) -> Any:
        # str metotlarını (strip, split, replace, upper ...) şeffaf biçimde destekle
        return getattr(str(self), name)

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, LazyText):
            return self.key == other.key and self.kwargs == other.kwargs
        return str(self) == other

    def __hash__(self) -> int:
        return hash(self.key)


def lazy_tr(key: str, **kwargs: Any) -> LazyText:
    return LazyText(key, **kwargs)


def bind_header_labels(table: QTableWidget, keys: Sequence[str]) -> None:
    """Yatay tablo başlıklarını anahtar listesine bağlar."""
    table.setProperty(_P_HEADERS, json.dumps(list(keys), ensure_ascii=False))
    _basliklari_uygula(table, list(keys))


def _basliklari_uygula(table: QTableWidget, keys: List[str]) -> None:
    if table.columnCount() < len(keys):
        table.setColumnCount(len(keys))
    for col, key in enumerate(keys):
        if not key:
            continue
        it = table.horizontalHeaderItem(col)
        if it is None:
            it = QTableWidgetItem()
            table.setHorizontalHeaderItem(col, it)
        it.setText(tr(key))


def add_combo_item(cmb: QComboBox, key: str, data: Any = None, default: str = "", **kwargs: Any) -> int:
    """QComboBox'a çevrilebilir öğe ekler. Mantık her zaman ``data`` (kod) üzerinden yürümelidir."""
    if not isinstance(cmb, QComboBox):
        cmb.addItem(_render(key, kwargs, default))  # QListWidget vb.
        return cmb.count() - 1 if hasattr(cmb, "count") else -1
    cmb.addItem(_render(key, kwargs, default), data)
    idx = cmb.count() - 1
    cmb.setItemData(idx, key, LV_I18N_KEY_ROLE)
    if kwargs:
        cmb.setItemData(idx, _args_json(kwargs), LV_I18N_ARGS_ROLE)
    return idx


def bind_combo_item(cmb: QComboBox, index: int, key: str, default: str = "", **kwargs: Any) -> None:
    if not (0 <= index < cmb.count()):
        return
    cmb.setItemData(index, key, LV_I18N_KEY_ROLE)
    cmb.setItemData(index, _args_json(kwargs) if kwargs else None, LV_I18N_ARGS_ROLE)
    cmb.setItemText(index, _render(key, kwargs, default))


def fix_direction(w: QWidget, yon: str) -> QWidget:
    """Widget'ın yönünü arayüz dilinden bağımsız sabitler.

    ``"rtl"``: Arapça/Farsça metin giriş kutuları (EN/TR/ES arayüzde de sağdan sola kalır).
    ``"ltr"``: Dosya yolu, sürüm, sayı, ms/kHz değerleri (AR/FA arayüzde ters dönmez).
    """
    kod = "rtl" if str(yon).lower() == "rtl" else "ltr"
    w.setProperty(_P_FIXED_DIR, kod)
    w.setLayoutDirection(Qt.RightToLeft if kod == "rtl" else Qt.LeftToRight)
    return w


_DIL_DEGISIM_KANCALARI: List[Tuple[Optional[QObject], Callable[[], None]]] = []


def on_language_changed(sahip: Optional[QObject], geri_cagirim: Callable[[], None]) -> None:
    """Dil değişince çağrılacak kanca kaydeder (dinamik/sayısal etiketler için).

    ``sahip`` silinmişse kanca otomatik temizlenir.
    """
    _DIL_DEGISIM_KANCALARI.append((sahip, geri_cagirim))


def _kancalari_calistir() -> None:
    canli: List[Tuple[Optional[QObject], Callable[[], None]]] = []
    for sahip, cb in list(_DIL_DEGISIM_KANCALARI):
        if sahip is not None and not _qt_gecerli_mi(sahip):
            continue
        canli.append((sahip, cb))
        try:
            cb()
        except RuntimeError:
            canli.pop()
        except Exception as e:  # pragma: no cover - savunmacı
            print(f"⚠️ i18n hook error: {e}")
    _DIL_DEGISIM_KANCALARI[:] = canli


def _widget_yeniden_cevir(w: QWidget) -> None:
    key = w.property(_P_TEXT)
    if key:
        _uygula_metin(w, _render(str(key), _args_yukle(w.property(_P_TEXT_ARGS))))
    key = w.property(_P_TIP)
    if key:
        w.setToolTip(_render(str(key), _args_yukle(w.property(_P_TIP_ARGS))))
    key = w.property(_P_PH)
    if key and hasattr(w, "setPlaceholderText"):
        w.setPlaceholderText(_render(str(key), _args_yukle(w.property(_P_PH_ARGS))))  # type: ignore[attr-defined]
    key = w.property(_P_TITLE)
    if key and isinstance(w, QGroupBox):
        w.setTitle(_qt_amp(_render(str(key), _args_yukle(w.property(_P_TITLE_ARGS)))))
    key = w.property(_P_WTITLE)
    if key:
        w.setWindowTitle(_render(str(key), _args_yukle(w.property(_P_WTITLE_ARGS))))
    key = w.property(_P_FORMAT)
    if key and isinstance(w, QProgressBar):
        w.setFormat(_render(str(key), _args_yukle(w.property(_P_FORMAT_ARGS))))
    key = w.property(_P_HTML)
    if key:
        metin = _render(str(key), _args_yukle(w.property(_P_HTML_ARGS)))
        if hasattr(w, "setHtml"):
            w.setHtml(metin)  # type: ignore[attr-defined]
        elif hasattr(w, "setText"):
            w.setText(metin)  # type: ignore[attr-defined]

    if isinstance(w, QTabWidget):
        harita = _args_yukle(w.property(_P_TABS))
        for idx_s, tkey in harita.items():
            try:
                idx = int(idx_s)
            except ValueError:
                continue
            if 0 <= idx < w.count():
                w.setTabText(idx, _qt_amp(tr(str(tkey))))

    if isinstance(w, QComboBox):
        for i in range(w.count()):
            ckey = w.itemData(i, LV_I18N_KEY_ROLE)
            if ckey:
                w.setItemText(i, _render(str(ckey), _args_yukle(w.itemData(i, LV_I18N_ARGS_ROLE))))

    if isinstance(w, QTableWidget):
        hkeys = w.property(_P_HEADERS)
        if hkeys:
            try:
                _basliklari_uygula(w, list(json.loads(str(hkeys))))
            except Exception:
                pass
        scols = w.property(_P_STATUS_COLS)
        if scols:
            try:
                for col in json.loads(str(scols)):
                    _durum_sutununu_yeniden_cevir(w, int(col))
            except Exception:
                pass

    sabit = w.property(_P_FIXED_DIR)
    if sabit:
        w.setLayoutDirection(Qt.RightToLeft if sabit == "rtl" else Qt.LeftToRight)


def retranslate_widgets(root: Optional[QWidget] = None) -> None:
    """Bağlı tüm widget'ları geçerli dile göre yeniden çevirir ve dil kancalarını çalıştırır."""
    if root is not None:
        hedefler: Iterable[QWidget] = [root, *root.findChildren(QWidget)]
    else:
        app = QApplication.instance()
        hedefler = list(app.allWidgets()) if app is not None else []
    for w in hedefler:
        try:
            _widget_yeniden_cevir(w)
        except RuntimeError:
            continue
    if root is None:
        _kancalari_calistir()


# ════════════════════════════════════════════════════════════════════════
# Dil-bağımsız durum kodları
# ════════════════════════════════════════════════════════════════════════

STATUS_READY = STATUS_CODES["READY"]
STATUS_EXISTING = STATUS_CODES["EXISTING"]
STATUS_GENERATING = STATUS_CODES["GENERATING"]
STATUS_PREPARING = STATUS_CODES["PREPARING"]
STATUS_SUCCESS = STATUS_CODES["SUCCESS"]
STATUS_ERROR = STATUS_CODES["ERROR"]
STATUS_MISSING = STATUS_CODES["MISSING"]
STATUS_CORRUPT = STATUS_CODES["CORRUPT"]
STATUS_SKIPPED = STATUS_CODES["SKIPPED"]
STATUS_STOPPED = STATUS_CODES["STOPPED"]
STATUS_NOT_GENERATED = STATUS_CODES["NOT_GENERATED"]

STATUS_OK_SET = frozenset({STATUS_SUCCESS, STATUS_EXISTING, STATUS_SKIPPED})
STATUS_FAILED_SET = frozenset({STATUS_ERROR, STATUS_MISSING, STATUS_CORRUPT, STATUS_NOT_GENERATED})
STATUS_PENDING_SET = frozenset({STATUS_READY, STATUS_STOPPED, STATUS_PREPARING})
STATUS_ACTIVE_SET = frozenset({STATUS_GENERATING, STATUS_PREPARING})

_STATUS_ICONS: Dict[str, str] = {
    STATUS_READY: "⏳",
    STATUS_EXISTING: "✅",
    STATUS_GENERATING: "🎙️",
    STATUS_PREPARING: "⏳",
    STATUS_SUCCESS: "✅",
    STATUS_ERROR: "❌",
    STATUS_MISSING: "❌",
    STATUS_CORRUPT: "❌",
    STATUS_SKIPPED: "⏭️",
    STATUS_STOPPED: "⏹️",
    STATUS_NOT_GENERATED: "⚠️",
}

LV_STATUS_ROLE = int(Qt.UserRole) + 101
LV_STATUS_DETAIL_ROLE = int(Qt.UserRole) + 102

_GECERLI_KODLAR = frozenset(STATUS_CODES.values())


def normalize_status(kod: Any) -> str:
    """"SUCCESS", "status_success", "STATUS_SUCCESS" → "STATUS_SUCCESS". Bilinmeyen → ""."""
    s = str(kod or "").strip().upper()
    if not s:
        return ""
    if not s.startswith("STATUS_"):
        s = "STATUS_" + s
    return s if s in _GECERLI_KODLAR else ""


def status_key(kod: str) -> str:
    k = normalize_status(kod) or STATUS_READY
    return "status." + k[len("STATUS_"):].lower()


def status_icon(kod: str) -> str:
    return _STATUS_ICONS.get(normalize_status(kod) or STATUS_READY, "")


def status_text(kod: str, detail: str = "") -> str:
    """Durum kodunun yerelleştirilmiş görünen metni (ikon + etiket [+ ': ' + detay])."""
    k = normalize_status(kod) or STATUS_READY
    etiket = f"{status_icon(k)} {tr(status_key(k))}".strip()
    detay = str(detail or "").strip()
    if detay:
        etiket = f"{etiket}: {ltr(detay)}"
    return etiket


def _detay_ayikla(metin: str, isaretler: Sequence[str]) -> str:
    for isaret in isaretler:
        if isaret in metin:
            return metin.split(isaret, 1)[1].strip()
    return ""


def status_code_from_legacy(metin: Any) -> Tuple[str, str]:
    """Kod VEYA eski (Türkçe/emoji) durum metninden ``(kod, detay)`` döndürür.

    İşçi sinyalleri ve eski oturum dosyaları için tek dönüşüm noktası.
    """
    s = str(metin or "").strip()
    if not s:
        return STATUS_READY, ""
    if s.upper().startswith("STATUS_") and "|" in s:
        bas, _, detay = s.partition("|")
        kod = normalize_status(bas)
        if kod:
            return kod, detay.strip()
    kod = normalize_status(s)
    if kod:
        return kod, ""
    alt = s.lower()
    if "❌" in s or alt.startswith(("hata", "error")):
        if "eksik" in alt or "missing" in alt:
            return STATUS_MISSING, ""
        if "bozuk" in alt or "corrupt" in alt:
            return STATUS_CORRUPT, _detay_ayikla(s, ("Bozuk:", "Corrupt:", ":"))
        if "üretilmedi" in alt or "not generated" in alt:
            return STATUS_NOT_GENERATED, _detay_ayikla(s, ("Üretilmedi:", ":"))
        return STATUS_ERROR, _detay_ayikla(s, ("Hata:", "Error:", ":"))
    if "⚠️" in s or "⚠" in s:
        if "üretilmedi" in alt or "not generated" in alt:
            return STATUS_NOT_GENERATED, _detay_ayikla(s, ("Üretilmedi:", ":"))
        return STATUS_ERROR, _detay_ayikla(s, (":",))
    if "⏭" in s or "atlandı" in alt or "skipped" in alt:
        return STATUS_SKIPPED, ""
    if "✅" in s:
        if "mevcut" in alt or "existing" in alt:
            return STATUS_EXISTING, ""
        detay = ""
        if "(" in s and ")" in s:
            ic = s[s.find("(") + 1:s.rfind(")")].strip()
            if ic and "%" not in ic:
                detay = ic
        return STATUS_SUCCESS, detay
    if "🎙" in s or "üretiliyor" in alt or "generating" in alt:
        return STATUS_GENERATING, ""
    if "⏹" in s or "durduruldu" in alt or "stopped" in alt:
        return STATUS_STOPPED, ""
    if "⏳" in s:
        if "hazırlanıyor" in alt or "preparing" in alt:
            return STATUS_PREPARING, ""
        return STATUS_READY, ""
    return STATUS_READY, ""


def set_status_item(item: QTableWidgetItem, kod: str, detail: str = "") -> QTableWidgetItem:
    """Tablo hücresine durum kodunu (rol) ve yerelleştirilmiş metni yazar."""
    k = normalize_status(kod)
    if not k:
        k, eski_detay = status_code_from_legacy(kod)
        detail = detail or eski_detay
    item.setData(LV_STATUS_ROLE, k)
    item.setData(LV_STATUS_DETAIL_ROLE, str(detail or ""))
    item.setText(status_text(k, detail))
    return item


def item_status_code(item: Optional[QTableWidgetItem]) -> str:
    """Hücrenin dil-bağımsız durum kodu (rol yoksa eski metinden çözümlenir)."""
    if item is None:
        return STATUS_READY
    kod = normalize_status(item.data(LV_STATUS_ROLE))
    if kod:
        return kod
    return status_code_from_legacy(item.text())[0]


def item_status_detail(item: Optional[QTableWidgetItem]) -> str:
    if item is None:
        return ""
    d = item.data(LV_STATUS_DETAIL_ROLE)
    if d is not None:
        return str(d)
    return status_code_from_legacy(item.text())[1]


def bind_status_column(table: QTableWidget, col: int) -> None:
    """Bu sütundaki durum hücreleri dil değişiminde koddan yeniden çevrilir."""
    try:
        liste = list(json.loads(str(table.property(_P_STATUS_COLS) or "[]")))
    except Exception:
        liste = []
    if int(col) not in liste:
        liste.append(int(col))
    table.setProperty(_P_STATUS_COLS, json.dumps(liste))


def _durum_sutununu_yeniden_cevir(table: QTableWidget, col: int) -> None:
    if col < 0 or col >= table.columnCount():
        return
    for r in range(table.rowCount()):
        it = table.item(r, col)
        if it is None:
            continue
        kod = normalize_status(it.data(LV_STATUS_ROLE))
        if not kod:
            continue
        detay = it.data(LV_STATUS_DETAIL_ROLE)
        it.setText(status_text(kod, str(detay or "")))


def status_is_ok(kod: str) -> bool:
    return normalize_status(kod) in STATUS_OK_SET


def status_is_failed(kod: str) -> bool:
    return normalize_status(kod) in STATUS_FAILED_SET


def status_is_pending(kod: str) -> bool:
    return (normalize_status(kod) or STATUS_READY) in STATUS_PENDING_SET


def status_is_active(kod: str) -> bool:
    return normalize_status(kod) in STATUS_ACTIVE_SET


def status_highlight_type(kod: str) -> str:
    """``_tablo_satirini_vurgula`` için tip: "tamam" / "hata" / "aktif" / "normal"."""
    k = normalize_status(kod)
    if k in STATUS_OK_SET:
        return "tamam"
    if k in STATUS_FAILED_SET:
        return "hata"
    if k == STATUS_GENERATING:
        return "aktif"
    return "normal"


# ════════════════════════════════════════════════════════════════════════
# Ana pencere mixini
# ════════════════════════════════════════════════════════════════════════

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


def erken_dil_yukle(config_manager: Any) -> str:
    """Pencere oluşturulmadan önce kayıtlı dili yükler; widget'lar doğru dilde doğar."""
    try:
        kayitli = str(config_manager.user_settings.get("arayuz_dili", "auto")).strip()
    except Exception:
        kayitli = "auto"
    kod = i18n.load_language(kayitli, notify=False)
    app = QApplication.instance()
    if app is not None:
        app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)
    return kod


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
                if w is getattr(self, "txt_arapca_girdi", None) or w is getattr(getattr(self, "sekme_5_diyalog", None), "txt_uzun_paragraf", None):
                    continue
                if w.layoutDirection() == Qt.RightToLeft and not w.property(_P_FIXED_DIR):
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

        sekme5 = getattr(self, "sekme_5_diyalog", None)
        alt_tabs = getattr(sekme5, "alt_tabs", None) if sekme5 is not None else None
        if isinstance(alt_tabs, QTabWidget):
            self._lv_sub_tabs_5 = alt_tabs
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
        self.cmb_arayuz_dili.setObjectName("cmb_arayuz_dili")
        self.cmb_arayuz_dili.setCursor(Qt.PointingHandCursor)
        self.cmb_arayuz_dili.setMinimumWidth(150)
        self.cmb_arayuz_dili.setStyleSheet("QComboBox { font-weight: 600; padding: 4px 8px; }")
        for kod, etiket in SUPPORTED_LANGUAGES:
            self.cmb_arayuz_dili.addItem(etiket, kod)

        idx = self.cmb_arayuz_dili.findData(aktif_kod)
        if idx >= 0:
            self.cmb_arayuz_dili.setCurrentIndex(idx)
        self.cmb_arayuz_dili.currentIndexChanged.connect(self._arayuz_dili_secildi)

        _lumavox_bind_direct_main_refs(self)
        for hedef in (self._lv_btn_models, self._lv_btn_gpu_opt, self._lv_btn_view_mode):
            if hedef is not None and _buton_yanina_ekle(hedef, self.cmb_arayuz_dili):
                break

        _lumavox_install_app_translator()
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
            bind_text(self._lv_btn_view_mode, anahtar)

    def arayuz_dilini_uygula(self) -> None:
        from ui.theme_and_params import APP_VERSION  # dairesel içe aktarmayı önlemek için geç yükleme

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

        self.setWindowTitle(tr_raw("app.window_title", version=APP_VERSION))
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
            # Dil seçici her zaman LTR kalır ("EN — English" gibi etiketler ters dönmesin)
            fix_direction(self.cmb_arayuz_dili, "ltr")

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

        # Faz 2B: Sekme 4/5, rehber, kurulum sihirbazı vb. tüm bağlı widget'ları
        # ve dinamik dil kancalarını yeniden çevir.
        retranslate_widgets()
        _lumavox_live_refresh_main_window(self)


# === LUMAVOX_RUNTIME_TRANSLATOR_V2 ===
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QSizePolicy

_LV_REV_MAP: Optional[Dict[str, str]] = None
_LV_DYN_KEY_PROP = "_lvDynKey"
_LV_DYN_KW_PROP = "_lvDynKw"
_LV_ORIG_ITEM_ROLE = int(Qt.UserRole) + 190
_LV_DLG_PREFIX_RE = re.compile(r"^((?:dlg|metin)_\d+)\s*—\s*(.+)$")
_LV_DLG_SUFFIX_RE = re.compile(r"^(.+?)\s*—\s*((?:dlg|metin)_\d+)$")


def _lv_get_reverse_map() -> Dict[str, str]:
    global _LV_REV_MAP
    if _LV_REV_MAP is None:
        rev_file = i18n.locales_dir / "_lv_reverse_map.json"
        try:
            _LV_REV_MAP = json.loads(rev_file.read_text(encoding="utf-8")) if rev_file.is_file() else {}
        except Exception:
            _LV_REV_MAP = {}
    return _LV_REV_MAP


def _lv_clean_lookup(s: str) -> str:
    return (
        str(s or "")
        .replace("\u2066", "")
        .replace("\u2067", "")
        .replace("\u2068", "")
        .replace("\u2069", "")
        .replace("\u202a", "")
        .replace("\u202b", "")
        .replace("\u202c", "")
        .replace("\u200e", "")
        .replace("\u200f", "")
        .replace("&&", "&")
        .strip()
    )


def _lv_resolve_key_and_kwargs(text: str) -> Tuple[Optional[str], Dict[str, Any]]:
    temiz = _lv_clean_lookup(text)
    if not temiz:
        return None, {}
    rendered_lu = getattr(i18n, "_rendered_lookup", None)
    if isinstance(rendered_lu, dict) and temiz in rendered_lu:
        k, kw = rendered_lu[temiz]
        return str(k), dict(kw or {})
    rev = _lv_get_reverse_map()
    k = rev.get(temiz)
    if k and i18n.has_key(k):
        return k, {}
    return None, {}


def _lv_translate_combo_or_cell_text(raw_text: str) -> Optional[str]:
    temiz = _lv_clean_lookup(raw_text)
    if not temiz:
        return None
    k, kw = _lv_resolve_key_and_kwargs(temiz)
    if k:
        return tr(k, temiz, **kw)
    for rx, id_grp, title_grp in ((_LV_DLG_PREFIX_RE, 1, 2), (_LV_DLG_SUFFIX_RE, 2, 1)):
        m = rx.match(temiz)
        if m:
            kod_id = m.group(id_grp).strip()
            baslik_ham = m.group(title_grp).strip()
            bk, bkw = _lv_resolve_key_and_kwargs(baslik_ham)
            cevrilmis_baslik = tr(bk, baslik_ham, **bkw) if bk else baslik_ham
            return f"{ltr(kod_id)} — {cevrilmis_baslik}"
    return None


def _lv_translate_any_widget(w: QWidget) -> None:
    if not _qt_gecerli_mi(w):
        return

    if isinstance(w, QGroupBox):
        t_key = w.property(_P_TITLE) or w.property(_P_TEXT) or w.property(_LV_DYN_KEY_PROP)
        t_kw = _args_yukle(w.property(_P_TITLE_ARGS) or w.property(_P_TEXT_ARGS) or w.property(_LV_DYN_KW_PROP))
        if not t_key and w.title():
            t_key, t_kw = _lv_resolve_key_and_kwargs(w.title())
            if t_key:
                w.setProperty(_P_TITLE, t_key)
                w.setProperty(_P_TITLE_ARGS, _args_json(t_kw))
        if t_key:
            w.setTitle(_qt_amp(_render(str(t_key), t_kw)))

    elif isinstance(w, (QLabel, QAbstractButton)) and not w.property(_P_HTML):
        x_key = w.property(_P_TEXT) or w.property(_LV_DYN_KEY_PROP)
        x_kw = _args_yukle(w.property(_P_TEXT_ARGS) or w.property(_LV_DYN_KW_PROP))
        cur_txt = w.text()
        if not x_key and cur_txt:
            x_key, x_kw = _lv_resolve_key_and_kwargs(cur_txt)
            if x_key:
                w.setProperty(_P_TEXT, x_key)
                w.setProperty(_P_TEXT_ARGS, _args_json(x_kw))
        elif x_key and cur_txt:
            cand_k, cand_kw = _lv_resolve_key_and_kwargs(cur_txt)
            if cand_k and cand_k != x_key:
                x_key, x_kw = cand_k, cand_kw
                w.setProperty(_P_TEXT, x_key)
                w.setProperty(_P_TEXT_ARGS, _args_json(x_kw))
        if x_key:
            yeni = _render(str(x_key), x_kw)
            hedef = _qt_amp(yeni) if isinstance(w, QAbstractButton) else yeni
            if hedef != cur_txt:
                w.setText(hedef)
            if isinstance(w, QLabel) and not w.wordWrap() and 1 < len(yeni) <= 22 and "<" not in yeni:
                w.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)

    if hasattr(w, "placeholderText") and hasattr(w, "setPlaceholderText") and not w.property(_P_PH):
        ph = w.placeholderText()
        if ph:
            pk, pkw = _lv_resolve_key_and_kwargs(ph)
            if pk:
                bind_placeholder(w, pk, **pkw)

    tip_key = w.property(_P_TIP)
    if not tip_key and w.toolTip():
        tk, tkw = _lv_resolve_key_and_kwargs(w.toolTip())
        if tk:
            bind_tooltip(w, tk, **tkw)
    elif tip_key:
        w.setToolTip(_render(str(tip_key), _args_yukle(w.property(_P_TIP_ARGS))))

    if isinstance(w, QProgressBar) and not w.property(_P_FORMAT):
        fmt = w.format()
        if fmt:
            fk, fkw = _lv_resolve_key_and_kwargs(fmt)
            if fk:
                bind_format(w, fk, **fkw)

    if w.isWindow() and not w.property(_P_WTITLE) and w.windowTitle():
        wk, wkw = _lv_resolve_key_and_kwargs(w.windowTitle())
        if wk and wk != "app.window_title":
            w.setProperty(_P_WTITLE, wk)
            w.setProperty(_P_WTITLE_ARGS, _args_json(wkw))
            w.setWindowTitle(tr_raw(wk, **wkw))

    if isinstance(w, QComboBox) and w.objectName() != "cmb_arayuz_dili" and not w.objectName().endswith("sentez_dili"):
        was_blk = w.blockSignals(True)
        try:
            for i in range(w.count()):
                if w.itemData(i, LV_I18N_KEY_ROLE):
                    continue
                u_data = w.itemData(i, Qt.UserRole)
                cur_it = w.itemText(i)
                orig_it = w.itemData(i, _LV_ORIG_ITEM_ROLE)
                if not orig_it and cur_it and u_data is not None:
                    orig_it = _lv_clean_lookup(cur_it)
                    w.setItemData(i, orig_it, _LV_ORIG_ITEM_ROLE)
                kaynak = str(orig_it) if orig_it else cur_it
                if kaynak and u_data is not None:
                    new_it = _lv_translate_combo_or_cell_text(kaynak)
                    if new_it and new_it != cur_it:
                        w.setItemText(i, new_it)
                it_tip = w.itemData(i, Qt.ToolTipRole)
                if isinstance(it_tip, str) and it_tip:
                    itk, itkw = _lv_resolve_key_and_kwargs(it_tip)
                    if itk:
                        w.setItemData(i, tr(itk, **itkw), Qt.ToolTipRole)
        finally:
            w.blockSignals(was_blk)

    if isinstance(w, QTabWidget):
        for idx in range(w.count()):
            tt = w.tabToolTip(idx)
            if tt:
                ttk, ttkw = _lv_resolve_key_and_kwargs(tt)
                if ttk:
                    w.setTabToolTip(idx, tr(ttk, **ttkw))

    if isinstance(w, QTableWidget):
        was_blk = w.blockSignals(True)
        try:
            for c in range(w.columnCount()):
                hdr = w.horizontalHeaderItem(c)
                if hdr is not None and hdr.text():
                    orig_h = hdr.data(_LV_ORIG_ITEM_ROLE) or _lv_clean_lookup(hdr.text())
                    hdr.setData(_LV_ORIG_ITEM_ROLE, orig_h)
                    nh = _lv_translate_combo_or_cell_text(str(orig_h))
                    if nh and nh != hdr.text():
                        hdr.setText(nh)
            for r in range(w.rowCount()):
                for c in range(w.columnCount()):
                    it = w.item(r, c)
                    if w.objectName() == 'tablo_kuyruk' and c == 3:
                        continue
                    if it is not None and not it.data(LV_STATUS_ROLE):
                        u_role = it.data(Qt.UserRole)
                        if u_role in ("E", "K") and len(it.text().strip()) <= 2:
                            it.setText(tr(f"gender.{u_role}", str(u_role)))
                        elif it.text():
                            orig_c = it.data(_LV_ORIG_ITEM_ROLE)
                            if not orig_c:
                                cl_c = _lv_clean_lookup(it.text())
                                ck, _ = _lv_resolve_key_and_kwargs(cl_c)
                                if ck:
                                    orig_c = cl_c
                                    it.setData(_LV_ORIG_ITEM_ROLE, orig_c)
                            if orig_c:
                                nc = _lv_translate_combo_or_cell_text(str(orig_c))
                                if nc:
                                    if i18n.is_rtl() and not contains_rtl_script(nc):
                                        nc = f"\u200e{nc}\u200e"
                                    if nc != it.text():
                                        it.setText(nc)
        finally:
            w.blockSignals(was_blk)

        for r in range(w.rowCount()):
            for c in range(w.columnCount()):
                cw = w.cellWidget(r, c)
                if cw is not None:
                    _lv_translate_any_widget(cw)
                    for sub in cw.findChildren(QWidget):
                        _lv_translate_any_widget(sub)


class _LumaVoxShowEventFilter(QObject):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Show and isinstance(watched, QWidget):
            try:
                if watched.isWindow():
                    watched.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)
                _lv_translate_any_widget(watched)
                for child in watched.findChildren(QWidget):
                    _lv_translate_any_widget(child)
            except Exception:
                pass
        return False


_LV_APP_FILTER_INSTANCE: Optional[_LumaVoxShowEventFilter] = None


def _lumavox_install_app_translator() -> None:
    global _LV_APP_FILTER_INSTANCE
    app = QApplication.instance()
    if app is not None and _LV_APP_FILTER_INSTANCE is None:
        _LV_APP_FILTER_INSTANCE = _LumaVoxShowEventFilter(app)
        app.installEventFilter(_LV_APP_FILTER_INSTANCE)


def _lumavox_bind_direct_main_refs(win: Any) -> None:
    mapping = (
        ("_lv_lbl_brand", "lbl_ana_baslik"),
        ("_lv_lbl_subtitle", "lbl_alt_baslik"),
        ("_lv_btn_view_mode", "btn_gorunum_modu"),
        ("_lv_btn_gpu_opt", "btn_gpu_optimize"),
        ("_lv_btn_models", "btn_kurulum_merkezi"),
        ("_lv_btn_play_last", "btn_son_sesi_dinle"),
        ("_lv_btn_stop_audio", "btn_sesi_durdur"),
        ("_lv_main_tabs", "ana_tabs"),
    )
    for lv_attr, real_attr in mapping:
        real_w = getattr(win, real_attr, None)
        if real_w is not None:
            setattr(win, lv_attr, real_w)
    if getattr(win, "_lv_btn_vendor", None) is None:
        for btn in win.findChildren(QPushButton):
            if "muallimun." in btn.text().lower():
                win._lv_btn_vendor = btn
                break
    gpu_lbl = getattr(win, "lbl_gpu_durum", None)
    if isinstance(gpu_lbl, QWidget):
        fix_direction(gpu_lbl, "ltr")


def _lumavox_live_refresh_main_window(win: Any) -> None:
    global _LV_REV_MAP
    _LV_REV_MAP = None
    _lumavox_bind_direct_main_refs(win)
    try:
        if hasattr(win, "_gorunum_buton_metnini_dil_ile_guncelle"):
            win._gorunum_buton_metnini_dil_ile_guncelle()
        if hasattr(win, "_temayi_uygula") and hasattr(win, "tema_modu"):
            win._temayi_uygula(win.tema_modu)
        if hasattr(win, "gpu_durumunu_guncelle"):
            win.gpu_durumunu_guncelle()
        if hasattr(win, "_canli_vakif_onizleme_guncelle"):
            win._canli_vakif_onizleme_guncelle()
        if hasattr(win, "_referans_havuzu_tablosunu_yenile"):
            win._referans_havuzu_tablosunu_yenile()
        if hasattr(win, "_referans_kombolarini_doldur"):
            win._referans_kombolarini_doldur()
        sekme5 = getattr(win, "sekme_5_diyalog", None)
        if sekme5 is not None:
            if hasattr(sekme5, "_diyalog_filtresini_uygula"):
                sekme5._diyalog_filtresini_uygula()
            if hasattr(sekme5, "_metin_filtresini_uygula"):
                sekme5._metin_filtresini_uygula()
        if hasattr(win, "_sekme3_info_ipuclarini_yenile"):
            win._sekme3_info_ipuclarini_yenile()
        if hasattr(win, "_sentez_dili_arayuzunu_uygula"):
            win._sentez_dili_arayuzunu_uygula(ornek_guncelle=False)
        if hasattr(win, "waveform_widget"):
            win.waveform_widget.update()
    except Exception:
        pass

    app = QApplication.instance()
    targets = list(app.allWidgets()) if app is not None else [win, *win.findChildren(QWidget)]
    for w in targets:
        try:
            _lv_translate_any_widget(w)
        except Exception:
            continue
    try:
        if hasattr(win, '_sentez_dili_arayuzunu_uygula'):
            win._sentez_dili_arayuzunu_uygula(ornek_guncelle=False)
        if hasattr(win, '_sekme3_info_ipuclarini_yenile'):
            win._sekme3_info_ipuclarini_yenile()
        if hasattr(win, '_sekme_3_dil_ve_motor_uyumu_guncelle'):
            win._sekme_3_dil_ve_motor_uyumu_guncelle()
    except Exception:
        pass

