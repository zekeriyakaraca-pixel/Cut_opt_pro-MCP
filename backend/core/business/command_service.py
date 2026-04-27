"""
backend/core/business/command_service.py — Komut Kaydı (Qt-free)
================================================================
CommandRecord; undo/redo sistemi için yapılan her değişikliği
tanımlayan saf-Python dataclass'ıdır.  Qt içermez — birim test edilebilir.

QUndoCommand subclass'ları frontend/commands.py içindedir (Qt katmanı).

Kullanım (sadece referans — gerçek kullanım frontend/commands.py üzerinden):
    from backend.core.business.command_service import CommandRecord
    rec = CommandRecord(
        operation="stok_ekle",
        before=None,
        after={"cinsi": "IPE200", ...},
        description="IPE200 stoka eklendi",
    )
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class CommandRecord:
    """
    Bir undo/redo işleminin meta verisi.

    Fields:
        operation:   İşlem kodu — "stok_ekle" | "stok_sil" | "stok_guncelle"
                     | "parca_ekle" | "parca_sil" | "parca_guncelle"
        before:      Değişiklik öncesi snapshot (deep copy)
        after:       Değişiklik sonrası snapshot (deep copy)
        timestamp:   İşlem zamanı
        description: İnsan okunabilir açıklama (QUndoView için)
    """

    operation: str
    before: Any
    after: Any
    timestamp: datetime = field(default_factory=datetime.now)
    description: str = ""

    def __post_init__(self) -> None:
        # Snapshot'lar derin kopya olmalı — referans tutmaktan kaçın
        if self.before is not None and not isinstance(self.before, (str, int, float, bool)):
            self.before = copy.deepcopy(self.before)
        if self.after is not None and not isinstance(self.after, (str, int, float, bool)):
            self.after = copy.deepcopy(self.after)

    def summary(self) -> str:
        """İnsan okunabilir özet."""
        ts = self.timestamp.strftime("%H:%M:%S")
        return f"[{ts}] {self.operation}: {self.description}"

    def __repr__(self) -> str:
        return self.summary()
