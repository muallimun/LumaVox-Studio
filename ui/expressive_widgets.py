# -*- coding: utf-8 -*-
# LumaVox Studio v2.0 — Expressive Tag Inserter (Editor & Table), Live Validator,
# Interactive Placement Guide Dialog & Multilingual Pronunciation Lexicon

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from core.expressive_parser import (
    ENGINE_EXPRESSION_CAPS,
    motor_duygu_etiketi_destekler_mi,
    telaffuz_sozlugu_kaydet,
    telaffuz_sozlugu_yukle,
)
from core.i18n import tr
from core.language_phonetics import SUPPORTED_TTS_LANGUAGES
from ui.theme_and_params import studyo_tema_qss_olustur


def _qmenu_metni(s: str) -> str:
    return str(s or "").replace("&", "&&")


def ifade_etiket_canli_durum_analizi(metin: str, motor_kodu: str = "") -> Tuple[str, str]:
    ham = str(metin or "").strip()
    if not ham or ("[" not in ham and "]" not in ham):
        return tr("ux4.live_hint_idle"), "#64748b"

    if ham.count("[") != ham.count("]"):
        return tr("ux4.live_err_unclosed_bracket"), "#ef4444"

    for sarmal in ("emphasis", "slow", "fast", "spell", "vurgu", "yavas", "yavaş", "hizli", "hızlı", "harf"):
        ac_n = len(re.findall(rf"\[{sarmal}\]", ham, flags=re.IGNORECASE))
        kp_n = len(re.findall(rf"\[/{sarmal}\]", ham, flags=re.IGNORECASE))
        if ac_n != kp_n:
            return tr("ux4.live_err_unclosed_span", tag=f"[/{sarmal}]"), "#f59e0b"

    emo_liste = re.findall(r"\[\s*(?:emotion|duygu)\s*:\s*([^\[\]]*)\]", ham, flags=re.IGNORECASE)
    ciplak_emo = re.findall(
        r"\[(excited|calm|serious|sad|angry|surprised|whisper|heyecan|sakin|ciddi|hüzün|üzgün)\]",
        ham,
        flags=re.IGNORECASE,
    )
    tepki_liste = re.findall(
        r"\[(?:laughter|sigh|confirmation-en|question-en|question-ah|question-oh|question-ei|question-yi|surprise-ah|surprise-oh|surprise-wa|surprise-yo|dissatisfaction-hnn)\]",
        ham,
        flags=re.IGNORECASE,
    )

    if motor_kodu:
        uyumsuz: List[str] = []
        if (emo_liste or ciplak_emo) and not motor_duygu_etiketi_destekler_mi(motor_kodu):
            uyumsuz.append("[emotion:...]")
        yerel_etk = ENGINE_EXPRESSION_CAPS.get(str(motor_kodu), {}).get("native_tags", set())
        for tp in tepki_liste:
            if tp.lower() not in yerel_etk:
                uyumsuz.append(tp)
                break
        if uyumsuz:
            return tr("ux10.live_warn_unsupported_tag", tags=", ".join(uyumsuz)), "#f59e0b"

    maskeli = re.sub(r"\[\[[^\[\]]+\]\]", " ", ham)
    bilinmeyenler: List[str] = []
    bilinen_tekil = {
        "laughter", "sigh", "breath", "nefes", "inhale", "gasp",
        "confirmation-en", "question-en", "question-ah", "question-oh", "question-ei", "question-yi",
        "surprise-ah", "surprise-oh", "surprise-wa", "surprise-yo", "dissatisfaction-hnn",
        "excited", "calm", "serious", "sad", "angry", "surprised", "whisper",
        "slow", "/slow", "fast", "/fast", "emphasis", "/emphasis", "spell", "/spell",
        "yavas", "/yavas", "yavaş", "/yavaş", "hizli", "/hizli", "hızlı", "/hızlı", "vurgu", "/vurgu", "harf", "/harf",
    }
    for m_tek in re.finditer(r"\[([^\[\]]{1,60})\]", maskeli):
        ic = m_tek.group(1).strip()
        ic_low = ic.lower()
        if ic_low in bilinen_tekil:
            continue
        if re.match(r"^(?:pause|durak|وقفة|مکث)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:ms|s|sn)?)?$", ic_low):
            continue
        if re.match(r"^(?:emotion|duygu)\s*:", ic_low):
            continue
        bilinmeyenler.append(f"[{ic}]")
    if bilinmeyenler:
        return tr("ux12.live_warn_unknown_tag", tags=", ".join(bilinmeyenler[:2])), "#f59e0b"

    toplam_klm = len(re.findall(r"[\w\u0600-\u06FF]+", re.sub(r"\[[^\[\]]*\]", " ", ham), flags=re.UNICODE))
    for m_sp in re.finditer(r"\[(slow|fast|emphasis|yavas|yavaş|hizli|hızlı|vurgu)\](.*?)\[/\1\]", ham, flags=re.IGNORECASE | re.DOTALL):
        ic_klm = len(re.findall(r"[\w\u0600-\u06FF]+", m_sp.group(2), flags=re.UNICODE))
        if 0 < ic_klm <= 2 and toplam_klm > ic_klm:
            return tr("ux12.live_info_inline_kept"), "#0284c7"

    ozet_parcalar: List[str] = []
    if emo_liste or ciplak_emo:
        son_e = (emo_liste[-1].strip() if emo_liste else ciplak_emo[-1].strip()) or "reset"
        ozet_parcalar.append(f"🎭 {son_e}")

    durak_n = len(re.findall(r"\[\s*(?:pause|durak|وقفة|مکث)[^\[\]]*\]", ham, flags=re.IGNORECASE))
    if durak_n:
        ozet_parcalar.append(f"⏸️ {durak_n}x")

    sarmal_n = len(re.findall(r"\[(?:slow|fast|emphasis|spell|yavas|yavaş|hizli|hızlı|vurgu|harf)\]", ham, flags=re.IGNORECASE))
    if sarmal_n:
        ozet_parcalar.append(f"🎯 {sarmal_n}x")

    okunus_n = len(re.findall(r"\[\[[^\[\]]+\]\]", ham))
    if okunus_n:
        ozet_parcalar.append(f"🗣️ {okunus_n}x")

    tepki_n = len(re.findall(r"\[(?:laughter|sigh|breath|nefes|confirmation-en|question-en|question-ah|question-oh|question-ei|question-yi|surprise-ah|surprise-oh|surprise-wa|surprise-yo|dissatisfaction-hnn)\]", ham, flags=re.IGNORECASE))
    if tepki_n:
        ozet_parcalar.append(f"😄 {tepki_n}x")

    toplam = len(emo_liste) + len(ciplak_emo) + durak_n + sarmal_n + okunus_n + tepki_n
    if toplam == 0:
        return tr("ux4.live_hint_idle"), "#64748b"

    detay = " • ".join(ozet_parcalar)
    return tr("ux4.live_hint_active", count=toplam, summary=detay), "#10b981"


def metne_ifade_etiketi_ekle(
    editor: QTextEdit,
    acilis: str,
    kapanis: str = "",
    varsayilan_ic: str = "",
    satir_basina_mi: bool = False,
) -> None:
    if editor is None:
        return
    from PySide6.QtGui import QTextCursor

    cursor = editor.textCursor()
    secili = cursor.selectedText().replace("\u2029", " ").strip()

    if kapanis:
        if secili:
            cursor.insertText(f"{acilis}{secili}{kapanis}")
            editor.setFocus()
            return

        tam_metin = editor.toPlainText()
        ac_kucuk = acilis.strip().lower()
        # Seçim yokken [emphasis], [slow] veya [fast] tıklanırsa VoiceStudio kuralına göre tüm satırı/cümleyi sarmala!
        if ac_kucuk in ("[slow]", "[fast]", "[emphasis]") and tam_metin.strip():
            blok_cursor = editor.textCursor()
            blok_cursor.movePosition(QTextCursor.StartOfBlock)
            blok_cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            satir_mtn = blok_cursor.selectedText().replace("\u2029", " ").strip()
            if satir_mtn:
                satir_temiz = re.sub(r"^\[(?:slow|fast|emphasis)\](.*)\[/(?:slow|fast|emphasis)\]$", r"\1", satir_mtn, flags=re.IGNORECASE).strip()
                m_bas_emo = re.match(r"^(\[\s*(?:emotion|duygu)\s*:[^\[\]]*\]\s*)(.+)$", satir_temiz, flags=re.IGNORECASE)
                if m_bas_emo:
                    blok_cursor.insertText(f"{m_bas_emo.group(1)}{acilis}{m_bas_emo.group(2)}{kapanis}")
                else:
                    blok_cursor.insertText(f"{acilis}{satir_temiz}{kapanis}")
                editor.setTextCursor(blok_cursor)
                editor.setFocus()
                return

        if tam_metin.strip():
            kelime_cur = editor.textCursor()
            kelime_cur.select(QTextCursor.WordUnderCursor)
            aday_klm = kelime_cur.selectedText().strip()
            if re.search(r"[\w\u0600-\u06FF]", aday_klm, flags=re.UNICODE):
                ic_deger = varsayilan_ic if (acilis == "[[" and varsayilan_ic != "...") else aday_klm
                kelime_cur.insertText(f"{acilis}{ic_deger}{kapanis}")
                editor.setTextCursor(kelime_cur)
                editor.setFocus()
                return

        cursor.insertText(f"{acilis}{varsayilan_ic if varsayilan_ic != '...' else 'AI'}{kapanis}")
        editor.setFocus()
        return

    if satir_basina_mi or acilis.strip().lower() == "[emotion:]":
        blok_cur = editor.textCursor()
        blok_cur.movePosition(QTextCursor.StartOfBlock)
        blok_cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        satir_mtn = blok_cur.selectedText().replace("\u2029", "")
        temiz_satir = re.sub(r"^\s*\[\s*(?:emotion|duygu)\s*:[^\[\]]*\]\s*", "", satir_mtn, flags=re.IGNORECASE)
        if acilis.strip().lower() == "[emotion:]":
            blok_cur.insertText(temiz_satir)
        else:
            blok_cur.insertText(f"{acilis.strip()} {temiz_satir.lstrip()}" if temiz_satir.strip() else f"{acilis.strip()} ")
        editor.setTextCursor(blok_cur)
        editor.setFocus()
        return

    cursor.insertText(acilis)
    editor.setFocus()


def tablo_hucresine_ifade_eketi_uygula(
    tablo: QTableWidget,
    metin_sutunu: int,
    acilis: str,
    kapanis: str = "",
    varsayilan_ic: str = "",
    basa_ekle: bool = False,
) -> bool:
    if tablo is None or tablo.rowCount() == 0:
        return False

    odak = tablo.focusWidget()
    if isinstance(odak, QLineEdit) and odak is not tablo:
        secili = odak.selectedText().strip()
        if kapanis:
            odak.insert(f"{acilis}{secili or varsayilan_ic}{kapanis}")
        else:
            odak.insert(acilis)
        return True

    satir = tablo.currentRow()
    if satir < 0:
        satir = 0
    hucre = tablo.item(satir, metin_sutunu)
    if hucre is None:
        return False

    mevcut = hucre.text().replace("\u200f", "").replace("\u200e", "").strip()
    if kapanis:
        ek = f"{acilis}{varsayilan_ic}{kapanis}"
        yeni = f"{mevcut} {ek}".strip() if mevcut else ek
    elif basa_ekle:
        temiz_b = re.sub(r"^\[\s*(?:emotion|duygu)\s*:[^\[\]]*\]\s*", "", mevcut, flags=re.IGNORECASE)
        yeni = f"{acilis.strip()} {temiz_b}".strip()
    else:
        yeni = f"{mevcut} {acilis.strip()}".strip() if mevcut else acilis.strip()

    hucre.setText(yeni)
    tablo.setCurrentCell(satir, metin_sutunu)
    return True


def _ifade_menu_stili(koyu_tema: bool) -> str:
    renkler = (
        ("#0f172a", "#f8fafc", "#334155", "#64748b", "#1e293b")
        if koyu_tema
        else ("#ffffff", "#0f172a", "#94a3b8", "#94a3b8", "#e2e8f0")
    )
    return (
        "QMenu { background-color: %s; color: %s; border: 1px solid %s; padding: 6px; border-radius: 7px; font-size: 9.2pt; } "
        "QMenu::item { padding: 5px 18px 5px 12px; border-radius: 4px; } "
        "QMenu::item:selected { background-color: #0284c7; color: #ffffff; } "
        "QMenu::item:disabled { color: %s; background-color: transparent; font-weight: normal; } "
        "QMenu::separator { height: 1px; background: %s; margin: 4px 6px; }" % renkler
    )


def _menu_bolum_basligi_ekle(menu: QMenu, metin: str, koyu_tema: bool) -> None:
    wa = QWidgetAction(menu)
    lbl = QLabel(str(metin or ""))
    renk = "#38bdf8" if koyu_tema else "#0369a1"
    lbl.setStyleSheet(
        f"color: {renk}; font-weight: bold; font-size: 8.6pt; padding: 4px 10px 2px 10px; background: transparent; border: none;"
    )
    wa.setDefaultWidget(lbl)
    menu.addAction(wa)


def _ortak_ifade_menusu_doldur(
    menu: QMenu,
    ekle_cb: Callable[[str, str, str, bool], None],
    rehber_ac_cb: Optional[Callable[[], None]],
    motor_kodu: str,
    koyu_tema: bool = True,
) -> None:
    if rehber_ac_cb is not None:
        act_rehber = menu.addAction(_qmenu_metni(tr("ux4.menu_open_guide")))
        act_rehber.triggered.connect(rehber_ac_cb)
        menu.addSeparator()

    _menu_bolum_basligi_ekle(menu, tr("ux4.menu_sec_pauses_pos"), koyu_tema)
    menu.addAction(_qmenu_metni(tr("fazb.tag_pause_short"))).triggered.connect(
        lambda: ekle_cb(" [pause] ", "", "", False)
    )
    menu.addAction(_qmenu_metni(tr("fazb.tag_pause_mid"))).triggered.connect(
        lambda: ekle_cb(" [pause 500ms] ", "", "", False)
    )
    menu.addAction(_qmenu_metni(tr("fazb.tag_pause_long"))).triggered.connect(
        lambda: ekle_cb(" [pause 1s] ", "", "", False)
    )

    menu.addSeparator()
    _menu_bolum_basligi_ekle(menu, tr("ux4.menu_sec_pacing_pos"), koyu_tema)
    menu.addAction(_qmenu_metni(tr("fazb.tag_emphasis"))).triggered.connect(
        lambda: ekle_cb("[emphasis]", "[/emphasis]", "...", False)
    )
    menu.addAction(_qmenu_metni(tr("fazb.tag_slow"))).triggered.connect(
        lambda: ekle_cb("[slow]", "[/slow]", "...", False)
    )
    menu.addAction(_qmenu_metni(tr("fazb.tag_fast"))).triggered.connect(
        lambda: ekle_cb("[fast]", "[/fast]", "...", False)
    )
    menu.addAction(_qmenu_metni(tr("fazb.tag_spell"))).triggered.connect(
        lambda: ekle_cb("[spell]", "[/spell]", "AI", False)
    )

    menu.addSeparator()
    _menu_bolum_basligi_ekle(menu, tr("ux4.menu_sec_emotion_pos"), koyu_tema)
    duygu_aktif = motor_duygu_etiketi_destekler_mi(motor_kodu)
    if not duygu_aktif:
        not_duygu = menu.addAction(_qmenu_metni(tr("ux10.emotion_disabled_note")))
        not_duygu.setEnabled(False)

    for i18n_k, etk_ac, basa_mi in (
        ("fazb.emo_excited", "[emotion:excited] ", True),
        ("fazb.emo_calm", "[emotion:calm] ", True),
        ("fazb.emo_serious", "[emotion:serious] ", True),
        ("fazb.emo_sad", "[emotion:sad] ", True),
        ("fazb.emo_reset", "[emotion:] ", False),
    ):
        act_e = menu.addAction(_qmenu_metni(tr(i18n_k)))
        act_e.setEnabled(duygu_aktif)
        if duygu_aktif:
            act_e.triggered.connect(lambda _c=False, a=etk_ac, b=basa_mi: ekle_cb(a, "", "", b))

    menu.addSeparator()
    menu.addAction(_qmenu_metni(tr("fazb.tag_inline_pron"))).triggered.connect(
        lambda: ekle_cb("[[", "]]", "okunuş", False)
    )

    yerel_etiketler = ENGINE_EXPRESSION_CAPS.get(str(motor_kodu or ""), {}).get("native_tags", set())
    menu.addSeparator()
    if "[laughter]" in yerel_etiketler:
        menu.addAction(_qmenu_metni(tr("ux4.tag_laughter"))).triggered.connect(
            lambda: ekle_cb(" [laughter] ", "", "", False)
        )
        menu.addAction(_qmenu_metni(tr("ux4.tag_sigh"))).triggered.connect(
            lambda: ekle_cb(" [sigh] ", "", "", False)
        )
    else:
        bilgi_act = menu.addAction(_qmenu_metni(tr("fazb.tag_reactions_note")))
        bilgi_act.setEnabled(False)


def ifade_ekle_menusu_goster(
    dugme: QPushButton,
    editor: QTextEdit,
    aktif_motor_getir: Optional[Callable[[], str]] = None,
    koyu_tema: bool = True,
    dil_kodu: str = "tr",
    parent_win: Optional[QWidget] = None,
) -> None:
    menu = QMenu(dugme)
    menu.setStyleSheet(_ifade_menu_stili(koyu_tema))
    motor_kodu = aktif_motor_getir() if aktif_motor_getir is not None else ""

    def _rehber() -> None:
        dlg = IfadeKullanimRehberiDialog(
            hedef_editor=editor,
            dil_kodu=dil_kodu,
            koyu_tema=koyu_tema,
            motor_kodu=motor_kodu,
            parent=parent_win or dugme.window(),
        )
        dlg.exec()

    _ortak_ifade_menusu_doldur(
        menu=menu,
        ekle_cb=lambda ac, kp, v_ic, basa: metne_ifade_etiketi_ekle(editor, ac, kp, v_ic, satir_basina_mi=basa),
        rehber_ac_cb=_rehber,
        motor_kodu=motor_kodu,
        koyu_tema=koyu_tema,
    )
    menu.exec(dugme.mapToGlobal(dugme.rect().bottomLeft()))


def tabloya_ifade_menusu_goster(
    dugme: QPushButton,
    tablo: QTableWidget,
    metin_sutunu: int,
    aktif_motor_getir: Optional[Callable[[], str]] = None,
    koyu_tema: bool = True,
    dil_kodu: str = "tr",
    parent_win: Optional[QWidget] = None,
) -> None:
    menu = QMenu(dugme)
    menu.setStyleSheet(_ifade_menu_stili(koyu_tema))
    motor_kodu = aktif_motor_getir() if aktif_motor_getir is not None else ""

    def _rehber_tablo() -> None:
        dlg = IfadeKullanimRehberiDialog(
            hedef_editor=None,
            hedef_tablo=(tablo, metin_sutunu),
            dil_kodu=dil_kodu,
            koyu_tema=koyu_tema,
            motor_kodu=motor_kodu,
            parent=parent_win or dugme.window(),
        )
        dlg.exec()

    def _tablo_ekle(ac: str, kp: str, v_ic: str, basa: bool) -> None:
        if not tablo_hucresine_ifade_eketi_uygula(tablo, metin_sutunu, ac, kp, v_ic, basa_ekle=basa):
            QMessageBox.information(dugme.window(), tr("common.info"), tr("ux4.msg_select_table_row"))

    _ortak_ifade_menusu_doldur(
        menu=menu,
        ekle_cb=_tablo_ekle,
        rehber_ac_cb=_rehber_tablo,
        motor_kodu=motor_kodu,
        koyu_tema=koyu_tema,
    )
    menu.exec(dugme.mapToGlobal(dugme.rect().bottomLeft()))

_SAMPLE_BY_LANG: Dict[str, Dict[str, str]] = {
    "tr": {
        "pause": "Merhaba arkadaşlar, [pause 500ms] bugünkü dersimize hoş geldiniz.",
        "span": "Bu kural [emphasis]çok önemlidir[/emphasis] ve [slow]tane tane okunmalıdır.[/slow]",
        "emotion": "[emotion:excited] Yaşasın, yeni bölüm açıldı! [pause 400ms] [emotion:calm] Şimdi sakin bir sesle devam edelim.",
        "pron": "[[Luma-Voks]] Stüdyo ve [spell]MEB[/spell] eğitim içerikleri hazırdır.",
    },
    "en": {
        "pause": "Welcome everyone, [pause 500ms] let us begin today's lesson.",
        "span": "This principle is [emphasis]very important[/emphasis] so read it [slow]step by step.[/slow]",
        "emotion": "[emotion:excited] Great news, we succeeded! [pause 400ms] [emotion:calm] Now let us review calmly.",
        "pron": "[[Luma-Vox]] Studio and [spell]AI[/spell] voice tools are ready.",
    },
    "ar": {
        "pause": "السَّلَامُ عَلَيْكُمْ، [pause 500ms] أَهْلًا بِكُمْ فِي دَرْسِ الْيَوْمِ.",
        "span": "هَذِهِ الْقَاعِدَةُ [emphasis]مُهِمَّةٌ جِدًّا[/emphasis] فَلْنَقْرَأْهَا [slow]بِتَأَنٍّ وَوُضُوحٍ.[/slow]",
        "emotion": "[emotion:excited] مَا شَاءَ اللَّهُ، نَجَحْنَا الْيَوْمَ! [pause 400ms] [emotion:calm] وَالْآنَ لِنُتَابِعِ الدَّرْسَ بِهُدُوءٍ.",
        "pron": "مِنَصَّةُ [[لُومَا فُوكْس]] التَّعْلِيمِيَّةُ جَاهِزَةٌ لِلْعَمَلِ.",
    },
    "es": {
        "pause": "Bienvenidos a todos, [pause 500ms] comencemos la lección de hoy.",
        "span": "Esta regla es [emphasis]muy importante[/emphasis] y se lee [slow]paso a paso.[/slow]",
        "emotion": "[emotion:excited] ¡Qué alegría verte hoy! [pause 400ms] [emotion:calm] Ahora continuemos con calma.",
        "pron": "El estudio [[Luma-Voks]] está listo para grabar.",
    },
    "fa": {
        "pause": "سلام و درود، [pause 500ms] به درس امروز خوش آمدید.",
        "span": "این نکته [emphasis]بسیار مهم است[/emphasis] و باید [slow]شمرده خوانده شود.[/slow]",
        "emotion": "[emotion:excited] چه خبر خوبی، موفق شدیم! [pause 400ms] [emotion:calm] اکنون با آرامش ادامه می‌دهیم.",
        "pron": "استودیو [[لوما-واکس]] برای تولید صدای طبیعی آماده است.",
    },
    "fr": {
        "pause": "Bienvenue à tous, [pause 500ms] commençons la leçon d'aujourd'hui.",
        "span": "Cette règle est [emphasis]très importante pour vous[/emphasis] et se lit [slow]étape par étape avec calme.[/slow]",
        "emotion": "[emotion:excited] Excellente nouvelle, nous avons réussi ! [pause 400ms] [emotion:calm] Continuons maintenant calmement.",
        "pron": "Le studio [[Luma-Vox]] et les outils vocaux sont prêts.",
    },
    "de": {
        "pause": "Willkommen zusammen, [pause 500ms] beginnen wir mit der heutigen Lektion.",
        "span": "Diese Regel ist [emphasis]besonders wichtig für alle[/emphasis] und wird [slow]Schritt für Schritt ruhig gelesen.[/slow]",
        "emotion": "[emotion:excited] Großartige Neuigkeiten, wir haben es geschafft! [pause 400ms] [emotion:calm] Fahren wir nun ruhig fort.",
        "pron": "Das [[Luma-Vox]] Studio ist jetzt bereit für die Aufnahme.",
    },
}


class IfadeKullanimRehberiDialog(QDialog):
    def __init__(
        self,
        hedef_editor: Optional[QTextEdit] = None,
        hedef_tablo: Optional[Tuple[QTableWidget, int]] = None,
        dil_kodu: str = "tr",
        koyu_tema: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.hedef_editor = hedef_editor
        self.hedef_tablo = hedef_tablo
        self.dil_kodu = str(dil_kodu or "tr").lower()
        self.setWindowTitle(tr("ux4.guide_win_title"))
        self.setMinimumSize(720, 520)
        self.resize(780, 560)
        self.setStyleSheet(studyo_tema_qss_olustur("koyu" if koyu_tema else "aydinlik"))

        ana_v = QVBoxLayout(self)
        ana_v.setContentsMargins(14, 12, 14, 12)
        ana_v.setSpacing(8)

        lbl_ust = QLabel(tr("ux4.guide_intro"))
        lbl_ust.setWordWrap(True)
        lbl_ust.setStyleSheet("font-size: 9.5pt; padding: 4px;")
        ana_v.addWidget(lbl_ust)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        icerik_w = QWidget()
        k_v = QVBoxLayout(icerik_w)
        k_v.setContentsMargins(2, 2, 6, 2)
        k_v.setSpacing(8)

        ornek_havuz = _SAMPLE_BY_LANG.get(self.dil_kodu, _SAMPLE_BY_LANG["en"])
        kartlar = [
            ("#0284c7", "ux4.card1_title", "ux4.card1_where", ornek_havuz["pause"]),
            ("#7c3aed", "ux4.card2_title", "ux4.card2_where", ornek_havuz["span"]),
            ("#059669", "ux4.card3_title", "ux4.card3_where", ornek_havuz["emotion"]),
            ("#d97706", "ux4.card4_title", "ux4.card4_where", ornek_havuz["pron"]),
            ("#db2777", "ux15.card5_title", "ux15.card5_where", __import__("core.language_phonetics", fromlist=["dil_ornek_metin_getir"]).dil_ornek_metin_getir(self.dil_kodu, "uzun_metin")),
        ]

        kart_bg = "#1e293b" if koyu_tema else "#f8fafc"
        kod_bg = "#0f172a" if koyu_tema else "#e2e8f0"
        kod_fg = "#38bdf8" if koyu_tema else "#0369a1"

        for renk, bas_k, nereye_k, ornek_mtn in kartlar:
            kart = QFrame()
            kart.setStyleSheet(
                f"QFrame {{ background-color: {kart_bg}; border-left: 4px solid {renk}; border-radius: 6px; padding: 6px; }}"
            )
            cv = QVBoxLayout(kart)
            cv.setContentsMargins(10, 6, 10, 6)
            cv.setSpacing(4)

            lbl_b = QLabel(tr(bas_k))
            lbl_b.setStyleSheet(f"color: {renk}; font-weight: bold; font-size: 9.8pt; border: none;")
            cv.addWidget(lbl_b)

            lbl_n = QLabel(tr(nereye_k))
            lbl_n.setWordWrap(True)
            lbl_n.setStyleSheet("font-size: 9pt; border: none;")
            cv.addWidget(lbl_n)

            alt_s = QHBoxLayout()
            alt_s.setSpacing(8)
            lbl_kod = QLabel(ornek_mtn)
            lbl_kod.setWordWrap(True)
            lbl_kod.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl_kod.setStyleSheet(
                f"background-color: {kod_bg}; color: {kod_fg}; padding: 6px 8px; border-radius: 5px; font-family: Consolas, 'Segoe UI'; font-size: 9.2pt; font-weight: bold; border: none;"
            )
            alt_s.addWidget(lbl_kod, stretch=1)

            if self.hedef_editor is not None or self.hedef_tablo is not None:
                btn_dene = QPushButton(tr("ux4.btn_try_example"))
                btn_dene.setFixedHeight(28)
                btn_dene.setStyleSheet(
                    f"background-color: {renk}; color: white; border: none; border-radius: 5px; padding: 4px 10px; font-weight: bold;"
                )
                btn_dene.clicked.connect(lambda _c=False, m=ornek_mtn: self._ornegi_uygula(m))
                alt_s.addWidget(btn_dene)

            cv.addLayout(alt_s)
            k_v.addWidget(kart)

        lbl_not = QLabel(tr("ux4.guide_batch_tip"))
        lbl_not.setWordWrap(True)
        lbl_not.setStyleSheet("color: #10b981; font-size: 8.9pt; font-weight: bold; padding: 4px;")
        k_v.addWidget(lbl_not)
        k_v.addStretch()

        scroll.setWidget(icerik_w)
        ana_v.addWidget(scroll, stretch=1)

        alt_bar = QHBoxLayout()
        alt_bar.addStretch()
        btn_kapat = QPushButton(tr("common.close") if tr("common.close") != "common.close" else "Kapat")
        btn_kapat.setFixedHeight(32)
        btn_kapat.setStyleSheet("background-color: #0284c7; color: white; padding: 4px 18px; font-weight: bold;")
        btn_kapat.clicked.connect(self.accept)
        alt_bar.addWidget(btn_kapat)
        ana_v.addLayout(alt_bar)

    def _ornegi_uygula(self, metin: str) -> None:
        if self.hedef_editor is not None:
            self.hedef_editor.setPlainText(metin)
            self.accept()
        elif self.hedef_tablo is not None:
            tablo, sutun = self.hedef_tablo
            r = tablo.currentRow()
            if r < 0 and tablo.rowCount() > 0:
                r = 0
            if r >= 0 and tablo.item(r, sutun) is not None:
                tablo.item(r, sutun).setText(metin)
            self.accept()


class TelaffuzSozluguDialog(QDialog):
    def __init__(self, baslangic_dili: str = "tr", koyu_tema: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.koyu_tema = koyu_tema
        self.sozluk_verisi: Dict[str, Dict[str, str]] = telaffuz_sozlugu_yukle()
        self._aktif_kapsam: str = "global"

        self.setWindowTitle(tr("fazb.lex_win_title"))
        self.setMinimumSize(680, 460)
        self.resize(740, 500)
        self.setStyleSheet(studyo_tema_qss_olustur("koyu" if koyu_tema else "aydinlik"))

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        lbl_acik = QLabel(tr("fazb.lex_desc"))
        lbl_acik.setWordWrap(True)
        v.addWidget(lbl_acik)

        ust = QHBoxLayout()
        ust.setSpacing(8)
        ust.addWidget(QLabel(tr("fazb.lex_lbl_scope")))
        self.cmb_kapsam = QComboBox()
        self.cmb_kapsam.addItem(tr("fazb.lex_scope_global"), "global")
        for ld in SUPPORTED_TTS_LANGUAGES:
            self.cmb_kapsam.addItem(ld["label"], ld["code"])
        idx_d = self.cmb_kapsam.findData(str(baslangic_dili or "tr").lower())
        self.cmb_kapsam.setCurrentIndex(idx_d if idx_d >= 0 else 0)
        self._aktif_kapsam = str(self.cmb_kapsam.currentData() or "global")
        self.cmb_kapsam.currentIndexChanged.connect(self._kapsam_degisti)
        ust.addWidget(self.cmb_kapsam, stretch=1)

        btn_ekle = QPushButton(tr("fazb.lex_btn_add"))
        btn_ekle.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold;")
        btn_ekle.clicked.connect(self._bos_satir_ekle)
        ust.addWidget(btn_ekle)

        btn_sil = QPushButton(tr("fazb.lex_btn_del"))
        btn_sil.clicked.connect(self._secili_satiri_sil)
        ust.addWidget(btn_sil)
        v.addLayout(ust)

        self.tablo = QTableWidget(0, 2)
        from ui.i18n_bridge import bind_header_labels as _bhl_lex
        _bhl_lex(self.tablo, ["fazb.lex_col_word", "fazb.lex_col_reading"])
        self.tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo.verticalHeader().setDefaultSectionSize(34)
        v.addWidget(self.tablo, stretch=1)

        alt = QHBoxLayout()
        alt.setSpacing(8)
        btn_ice = QPushButton(tr("fazb.lex_btn_import"))
        btn_ice.clicked.connect(self._dosyadan_ice_aktar)
        alt.addWidget(btn_ice)

        btn_disa = QPushButton(tr("fazb.lex_btn_export"))
        btn_disa.clicked.connect(self._dosyaya_disa_aktar)
        alt.addWidget(btn_disa)

        alt.addStretch()
        btn_kaydet = QPushButton(tr("fazb.lex_btn_save"))
        btn_kaydet.setStyleSheet("background-color: #059669; color: white; padding: 7px 16px; font-weight: bold;")
        btn_kaydet.clicked.connect(self._kaydet_ve_kapat)
        alt.addWidget(btn_kaydet)

        btn_iptal = QPushButton(tr("common.cancel"))
        btn_iptal.clicked.connect(self.reject)
        alt.addWidget(btn_iptal)
        v.addLayout(alt)

        self._tabloyu_yukle(self._aktif_kapsam)

    def _mevcut_tabloyu_hafizaya_yaz(self) -> None:
        eslesme: Dict[str, str] = {}
        for r in range(self.tablo.rowCount()):
            k_it = self.tablo.item(r, 0)
            v_it = self.tablo.item(r, 1)
            k = (k_it.text() if k_it else "").strip()
            val = (v_it.text() if v_it else "").strip()
            if k:
                eslesme[k] = val
        self.sozluk_verisi[self._aktif_kapsam] = eslesme

    def _tabloyu_yukle(self, kapsam: str) -> None:
        kayitlar = self.sozluk_verisi.get(kapsam, {})
        self.tablo.setRowCount(len(kayitlar))
        for r_idx, (kelime, okunus) in enumerate(kayitlar.items()):
            self.tablo.setItem(r_idx, 0, QTableWidgetItem(kelime))
            self.tablo.setItem(r_idx, 1, QTableWidgetItem(okunus))

    def _kapsam_degisti(self) -> None:
        self._mevcut_tabloyu_hafizaya_yaz()
        self._aktif_kapsam = str(self.cmb_kapsam.currentData() or "global")
        self._tabloyu_yukle(self._aktif_kapsam)

    def _bos_satir_ekle(self) -> None:
        r = self.tablo.rowCount()
        self.tablo.insertRow(r)
        self.tablo.setItem(r, 0, QTableWidgetItem(""))
        self.tablo.setItem(r, 1, QTableWidgetItem(""))
        self.tablo.setCurrentCell(r, 0)
        self.tablo.editItem(self.tablo.item(r, 0))

    def _secili_satiri_sil(self) -> None:
        r = self.tablo.currentRow()
        if r >= 0:
            self.tablo.removeRow(r)

    def _dosyadan_ice_aktar(self) -> None:
        self._mevcut_tabloyu_hafizaya_yaz()
        yol, _ = QFileDialog.getOpenFileName(
            self,
            tr("fazb.lex_btn_import"),
            str(Path.home() / "Desktop"),
            "Lexicon Files (*.json *.pls *.xml);;All Files (*)",
        )
        if not yol:
            return
        try:
            icerik = Path(yol).read_text(encoding="utf-8-sig")
            if yol.lower().endswith((".pls", ".xml")):
                if "<!DOCTYPE" in icerik.upper() or "<!ENTITY" in icerik.upper():
                    raise ValueError("Güvenlik nedeniyle DOCTYPE/ENTITY içeren XML reddedildi.")
                kok = ET.fromstring(icerik)
                dil_attr = ""
                for k_ad, k_val in kok.attrib.items():
                    if k_ad.endswith("lang"):
                        dil_attr = str(k_val).split("-")[0].lower()
                hedef_k = dil_attr if dil_attr in ("ar", "tr", "en", "es", "fa", "fr", "de") else self._aktif_kapsam
                mevcut = self.sozluk_verisi.setdefault(hedef_k, {})
                for lexeme in kok.findall(".//{*}lexeme"):
                    grapheme_el = lexeme.find("{*}grapheme")
                    hedef_el = lexeme.find("{*}alias")
                    if hedef_el is None:
                        hedef_el = lexeme.find("{*}phoneme")
                    if grapheme_el is not None and grapheme_el.text and hedef_el is not None and (hedef_el.text or "").strip():
                        mevcut[grapheme_el.text.strip()] = (hedef_el.text or "").strip()
                idx_k = self.cmb_kapsam.findData(hedef_k)
                if idx_k >= 0:
                    self.cmb_kapsam.setCurrentIndex(idx_k)
                self._tabloyu_yukle(self._aktif_kapsam)
            else:
                yuklenen = json.loads(icerik)
                if isinstance(yuklenen, dict):
                    if all(isinstance(v, str) for v in yuklenen.values()):
                        self.sozluk_verisi.setdefault(self._aktif_kapsam, {}).update(yuklenen)
                    else:
                        for k_s, alt_d in yuklenen.items():
                            if isinstance(alt_d, dict):
                                self.sozluk_verisi.setdefault(str(k_s).lower(), {}).update(
                                    {str(a): str(b) for a, b in alt_d.items()}
                                )
                    self._tabloyu_yukle(self._aktif_kapsam)
        except Exception as e:
            QMessageBox.warning(self, tr("common.error"), str(e))

    def _dosyaya_disa_aktar(self) -> None:
        self._mevcut_tabloyu_hafizaya_yaz()
        varsayilan_uz = ".pls" if self._aktif_kapsam != "global" else ".json"
        yol, _ = QFileDialog.getSaveFileName(
            self,
            tr("fazb.lex_btn_export"),
            str(Path.home() / "Desktop" / f"lumavox_lexicon_{self._aktif_kapsam}{varsayilan_uz}"),
            "W3C PLS Lexicon (*.pls);;JSON Lexicon (*.json)",
        )
        if not yol:
            return
        try:
            if yol.lower().endswith(".pls"):
                dil_kod = self._aktif_kapsam if self._aktif_kapsam != "global" else "mul"
                satirlar = [
                    '<?xml version="1.0" encoding="UTF-8"?>',
                    f'<lexicon version="1.0" xmlns="http://www.w3.org/2005/01/pronunciation-lexicon" alphabet="x-alias" xml:lang="{dil_kod}">',
                ]
                for k, val in self.sozluk_verisi.get(self._aktif_kapsam, {}).items():
                    k_esc = k.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    v_esc = val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    satirlar.append(f"  <lexeme><grapheme>{k_esc}</grapheme><alias>{v_esc}</alias></lexeme>")
                satirlar.append("</lexicon>")
                Path(yol).write_text(chr(10).join(satirlar) + chr(10), encoding="utf-8")
            else:
                Path(yol).write_text(json.dumps(self.sozluk_verisi, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
        except Exception as e:
            QMessageBox.warning(self, tr("common.error"), str(e))

    def _kaydet_ve_kapat(self) -> None:
        self._mevcut_tabloyu_hafizaya_yaz()
        telaffuz_sozlugu_kaydet(self.sozluk_verisi)
        self.accept()
