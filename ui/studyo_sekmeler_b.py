# -*- coding: utf-8 -*-
"""Backward-compatible facade re-exporting Tab 4, Tab 5, workers, and shared utilities."""

from ui.tab_shared import *
from ui.dialogue_workers import (
    DiyalogVeMetinOzelWorker,
    CokluGrupSentezWorker,
    DiyalogSesDenetimWorker,
)
from ui.tab_batch import TopluSeslendirmeSekmesi
from ui.tab_dialogue_text import DiyalogUzunMetinSekmesi
