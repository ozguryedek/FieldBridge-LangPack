import json
import os
import re

import qgis.utils
from qgis.PyQt.QtCore import QObject, QTimer
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QTabWidget, QWidget
)
from qgis.core import QgsSettings

try:
    from qgis.PyQt.QtGui import QAction, QActionGroup
except ImportError:
    from qgis.PyQt.QtWidgets import QAction, QActionGroup

NS = "FieldBridge_LangPack/"
TARGET_PLUGIN_KEY = "FieldBridge"
TARGET_MENU = "&FieldBridge Kobo and ODK Central"


class _DialogTranslator(QObject):
    """Translates all widgets of an active FieldBridgeDialog instance cleanly across any language switch."""

    def __init__(self, dialog, get_dict_fn, on_lang_selected_fn, get_languages_fn, get_current_code_fn):
        super().__init__(dialog)
        self.dialog = dialog
        self.get_dict = get_dict_fn
        self.on_lang_selected = on_lang_selected_fn
        self.get_languages = get_languages_fn
        self.get_current_code = get_current_code_fn

        # Build a reverse lookup table (any known translation -> canonical French source string)
        # so even if a widget's text was already translated or refreshed, we always recover its French key!
        self._reverse_to_fr = {}
        for _code, meta in self.get_languages().items():
            for fr_src, translated in meta.get("strings", {}).items():
                if translated:
                    self._reverse_to_fr[translated] = fr_src
                self._reverse_to_fr[fr_src] = fr_src

        # Keep strong Python references to every child QWidget so PyQt never garbage-collects
        # or reuses Python wrapper objects across apply() calls!
        self._retained_widgets = []
        self._orig_tabs = {
            0: "Collecte",
            1: "Aperçu",
            2: "PostGIS",
            3: "WebSIG",
        }
        self._lang_combo = None
        self._lang_label = None
        self._inject_selector()
        self._patch_host_methods()
        self._hook_signals()

    def _canonical_fr(self, text):
        if not text:
            return text
        if text in self._reverse_to_fr:
            return self._reverse_to_fr[text]
        return text

    def _inject_selector(self):
        layout = self.dialog.layout()
        if layout is None:
            return
        bar = QWidget(self.dialog)
        h = QHBoxLayout(bar)
        h.setContentsMargins(0, 0, 0, 4)
        h.addStretch(1)
        self._lang_label = QLabel("Language / Dil:")
        self._lang_label.setStyleSheet("color:#444;font-weight:600;")
        self._lang_combo = QComboBox(bar)
        langs = self.get_languages()
        cur = self.get_current_code()
        for idx, (code, meta) in enumerate(langs.items()):
            self._lang_combo.addItem(f"{meta['name']}  [{meta['region']}]", code)
            if code == cur:
                self._lang_combo.setCurrentIndex(idx)
        self._lang_combo.currentIndexChanged.connect(self._on_combo_changed)
        h.addWidget(self._lang_label)
        h.addWidget(self._lang_combo)
        layout.insertWidget(0, bar)

    def _on_combo_changed(self, idx):
        code = self._lang_combo.itemData(idx)
        if code:
            self.on_lang_selected(code)

    def sync_combo(self, code):
        if self._lang_combo is None:
            return
        self._lang_combo.blockSignals(True)
        for i in range(self._lang_combo.count()):
            if self._lang_combo.itemData(i) == code:
                self._lang_combo.setCurrentIndex(i)
                break
        self._lang_combo.blockSignals(False)

    def _patch_host_methods(self):
        orig_on_tab_changed = getattr(self.dialog, "_on_tab_changed", None)
        if callable(orig_on_tab_changed) and not getattr(orig_on_tab_changed, "_fb_lang_patched", False):
            def wrapped_on_tab_changed(index):
                if index == 2 and hasattr(self.dialog, "_reload_pg_connections"):
                    self.dialog._reload_pg_connections()
                else:
                    orig_on_tab_changed(index)
            wrapped_on_tab_changed._fb_lang_patched = True
            self.dialog._on_tab_changed = wrapped_on_tab_changed

        orig_on_pg_mode = getattr(self.dialog, "_on_pg_mode", None)
        if callable(orig_on_pg_mode) and not getattr(orig_on_pg_mode, "_fb_lang_patched", False):
            def wrapped_on_pg_mode(*args):
                pg_conn = getattr(self.dialog, "pg_conn", None)
                if isinstance(pg_conn, QComboBox) and pg_conn.count() > 0:
                    saved_text = pg_conn.itemText(0)
                    pg_conn.blockSignals(True)
                    pg_conn.setItemText(0, "Saisie manuelle (psycopg2)")
                    pg_conn.blockSignals(False)
                    try:
                        orig_on_pg_mode(*args)
                    finally:
                        pg_conn.blockSignals(True)
                        pg_conn.setItemText(0, saved_text)
                        pg_conn.blockSignals(False)
                else:
                    orig_on_pg_mode(*args)
            wrapped_on_pg_mode._fb_lang_patched = True
            self.dialog._on_pg_mode = wrapped_on_pg_mode

        orig_pg_config = getattr(self.dialog, "pg_config", None)
        if callable(orig_pg_config) and not getattr(orig_pg_config, "_fb_lang_patched", False):
            def wrapped_pg_config():
                pg_conn = getattr(self.dialog, "pg_conn", None)
                if isinstance(pg_conn, QComboBox) and pg_conn.currentIndex() == 0:
                    saved_text = pg_conn.itemText(0)
                    pg_conn.blockSignals(True)
                    pg_conn.setItemText(0, "Saisie manuelle (psycopg2)")
                    pg_conn.blockSignals(False)
                    try:
                        return orig_pg_config()
                    finally:
                        pg_conn.blockSignals(True)
                        pg_conn.setItemText(0, saved_text)
                        pg_conn.blockSignals(False)
                return orig_pg_config()
            wrapped_pg_config._fb_lang_patched = True
            self.dialog.pg_config = wrapped_pg_config

    def _hook_signals(self):
        for attr in ("provider", "pg_conn"):
            w = getattr(self.dialog, attr, None)
            if isinstance(w, QComboBox):
                w.currentTextChanged.connect(lambda *_: QTimer.singleShot(0, self.apply))
        tabs = getattr(self.dialog, "tabs", None)
        if isinstance(tabs, QTabWidget):
            tabs.currentChanged.connect(lambda *_: QTimer.singleShot(0, self.apply))

    def _tr(self, raw_fr, mapping):
        if not raw_fr:
            return raw_fr
        if raw_fr in mapping:
            return mapping[raw_fr]
        m = re.match(r"^(\d+) soumission\(s\); (\d+) géométrie\(s\) ponctuelle\(s\) reconnue\(s\)\.$", raw_fr)
        if m and "%d soumission(s); %d géométrie(s) ponctuelle(s) reconnue(s)." in mapping:
            return mapping["%d soumission(s); %d géométrie(s) ponctuelle(s) reconnue(s)."] % (int(m.group(1)), int(m.group(2)))
        if raw_fr.startswith("Erreur : ") and "Erreur : " in mapping:
            return mapping["Erreur : "] + raw_fr[len("Erreur : "):]
        if raw_fr.startswith("Problème : ") and "Problème : " in mapping:
            return mapping["Problème : "] + raw_fr[len("Problème : "):]
        if raw_fr.startswith("Export terminé : ") and "Export terminé : " in mapping:
            return mapping["Export terminé : "] + raw_fr[len("Export terminé : "):]
        return raw_fr

    def _collect_all_widgets(self):
        # Retain strong references so Python wrapper attributes persist across calls
        found = self.dialog.findChildren((QLabel, QPushButton, QCheckBox))
        for w in found:
            if w not in self._retained_widgets:
                self._retained_widgets.append(w)
        return self._retained_widgets

    def _translate_widget(self, w, mapping):
        if w is None or w is self._lang_label:
            return
        try:
            cur = w.text()
        except RuntimeError:
            return

        orig = getattr(w, "_fb_orig_text", None)
        # If never captured, or if the host plugin updated the widget's text (e.g. switching Kobo <-> ODK),
        # resolve the current text back to its canonical French key!
        canon = self._canonical_fr(cur)
        if orig is None or (cur != getattr(w, "_fb_last_set_text", None) and canon in self._reverse_to_fr):
            orig = canon
            w._fb_orig_text = orig

        new_text = self._tr(orig, mapping)
        if cur != new_text:
            w.setText(new_text)
        w._fb_last_set_text = new_text

        tip = w.toolTip()
        if tip:
            orig_tip = getattr(w, "_fb_orig_tip", None)
            canon_tip = self._canonical_fr(tip)
            if orig_tip is None or (tip != getattr(w, "_fb_last_set_tip", None) and canon_tip in self._reverse_to_fr):
                orig_tip = canon_tip
                w._fb_orig_tip = orig_tip
            new_tip = self._tr(orig_tip, mapping)
            if tip != new_tip:
                w.setToolTip(new_tip)
            w._fb_last_set_tip = new_tip

    def apply(self):
        mapping = self.get_dict()

        # 1. Translate QTabWidget tab titles
        tabs = getattr(self.dialog, "tabs", None)
        if isinstance(tabs, QTabWidget):
            for i in range(tabs.count()):
                orig_tab = self._orig_tabs.get(i, self._canonical_fr(tabs.tabText(i)))
                new_tab = self._tr(orig_tab, mapping)
                if tabs.tabText(i) != new_tab:
                    tabs.setTabText(i, new_tab)

        # 2. Translate every QLabel, QPushButton, and QCheckBox inside all tabs and root layout
        for w in self._collect_all_widgets():
            self._translate_widget(w, mapping)

        # 3. Translate manual PostGIS entry item in pg_conn combobox
        pg_conn = getattr(self.dialog, "pg_conn", None)
        if isinstance(pg_conn, QComboBox) and pg_conn.count() > 0:
            txt = pg_conn.itemText(0)
            orig_item = self._canonical_fr(txt)
            new_txt = self._tr(orig_item, mapping)
            if txt != new_txt:
                pg_conn.blockSignals(True)
                pg_conn.setItemText(0, new_txt)
                pg_conn.blockSignals(False)


class FieldBridgeLangPackPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.languages = self._load_languages()
        self.current_lang = QgsSettings().value(NS + "lang", "en_US", type=str)
        if self.current_lang not in self.languages:
            self.current_lang = "en_US"
        self._translator = None
        self._menu_actions = []
        self._orig_action_texts = {}
        self._poll_timer = QTimer()
        self._poll_timer.setInterval(800)
        self._poll_timer.timeout.connect(self._attach_if_ready)

    def _load_languages(self):
        path = os.path.join(os.path.dirname(__file__), "languages.json")
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def _active_dict(self):
        return self.languages.get(self.current_lang, {}).get("strings", {})

    def initGui(self):
        group = QActionGroup(self.iface.mainWindow())
        group.setExclusive(True)
        for code, meta in self.languages.items():
            act = QAction(f"Language: {meta['name']}", self.iface.mainWindow())
            act.setCheckable(True)
            act.setChecked(code == self.current_lang)
            act.triggered.connect(lambda checked, c=code: checked and self.set_language(c))
            group.addAction(act)
            self.iface.addPluginToMenu(TARGET_MENU, act)
            self._menu_actions.append((code, act))

        self._poll_timer.start()
        self._attach_if_ready()

    def unload(self):
        self._poll_timer.stop()
        for _, act in self._menu_actions:
            self.iface.removePluginMenu(TARGET_MENU, act)
        self._menu_actions.clear()
        if self._translator is not None:
            prev = self.current_lang
            self.current_lang = "fr"
            self._translator.apply()
            self.current_lang = prev
            self._translator = None

    def set_language(self, code):
        if code not in self.languages:
            return
        self.current_lang = code
        QgsSettings().setValue(NS + "lang", code)
        for c, act in self._menu_actions:
            act.blockSignals(True)
            act.setChecked(c == code)
            act.blockSignals(False)
        self._translate_host_actions()
        if self._translator is not None:
            self._translator.sync_combo(code)
            self._translator.apply()

    def _translate_host_actions(self):
        host = qgis.utils.plugins.get(TARGET_PLUGIN_KEY)
        if host is None:
            return
        mapping = self._active_dict()
        for attr in ("action", "kit_action"):
            act = getattr(host, attr, None)
            if act is not None:
                cur_tip = act.toolTip()
                if attr not in self._orig_action_texts or cur_tip in mapping:
                    self._orig_action_texts[attr] = cur_tip
                orig = self._orig_action_texts[attr]
                act.setToolTip(mapping.get(orig, orig))
                if attr == "kit_action":
                    cur_txt = act.text()
                    key = attr + "_txt"
                    if key not in self._orig_action_texts or cur_txt in mapping:
                        self._orig_action_texts[key] = cur_txt
                    orig_t = self._orig_action_texts[key]
                    act.setText(mapping.get(orig_t, orig_t))

    def _attach_if_ready(self):
        host = qgis.utils.plugins.get(TARGET_PLUGIN_KEY)
        if host is None:
            return
        self._translate_host_actions()
        dlg = getattr(host, "dialog", None)
        if dlg is not None and (self._translator is None or self._translator.dialog is not dlg):
            self._translator = _DialogTranslator(
                dlg,
                self._active_dict,
                self.set_language,
                lambda: self.languages,
                lambda: self.current_lang,
            )
            self._translator.apply()
        elif self._translator is not None:
            self._translator.apply()
