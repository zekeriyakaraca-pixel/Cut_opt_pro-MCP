"""
backend/utils/error_handler.py — Merkezi Hata Yönetimi
=======================================================
GlobalExceptionHandler: yakalanamayan tüm istisnaları loglar ve
kullanıcıya anlaşılır bir diyalog gösterir.

wrap_slot: Qt slot'larını try/except ile saran dekoratör — slot içinde
oluşan hatalar programı çökertmeden yakalar ve loglar.

Qt gerektirmez (saf Python); diyalog gösterimi için QWidget parent gerekir.

Kullanım:
    # main.py __init__() içinde:
    from backend.utils.error_handler import GlobalExceptionHandler
    GlobalExceptionHandler.install(self)

    # slot'larda:
    from backend.utils.error_handler import wrap_slot
    @wrap_slot
    def _on_button_clicked(self):
        risky_operation()
"""

import sys
import traceback
import functools

from backend.log import log


# ─────────────────────────────────────────────
#  GLOBAL EXCEPTION HANDLER
# ─────────────────────────────────────────────

class GlobalExceptionHandler:
    """
    Yakalanmamış Python istisnalarını işler.

    install() çağrısı sys.excepthook'u bu sınıfa yönlendirir.
    Hata oluştuğunda:
      1. logs/app.log'a critical seviyesinde yazılır
      2. uygulama_hatasi sinyali emit edilir
      3. Kullanıcıya collapse edilebilir QDialog gösterilir
    """

    _parent_widget = None

    @classmethod
    def install(cls, parent_widget) -> None:
        """
        Hata işleyiciyi kur. main.py __init__() içinde çağrılır.

        Args:
            parent_widget: QWidget — hata diyaloglarının sahibi
        """
        cls._parent_widget = parent_widget
        sys.excepthook = cls.handle_exception
        log.info("[HataYönetici] GlobalExceptionHandler kuruldu.")

    @staticmethod
    def handle_exception(exc_type, exc_value, exc_tb) -> None:
        """sys.excepthook callback — yakalanmamış istisnaları işler."""
        if issubclass(exc_type, KeyboardInterrupt):
            # Ctrl+C normal çıkış olarak bırakılır
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return

        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log.critical(f"[Yakalanmamış İstisna]\n{tb_text}")

        # Sinyal emit et (Qt mevcut ve başlatılmışsa)
        try:
            from frontend.state.signals import get_signals
            get_signals().uygulama_hatasi.emit(str(exc_value))
        except Exception:
            pass  # Qt başlatılmamışsa veya sinyal bağlı değilse atla

        # Kullanıcı diyalogu göster
        parent = GlobalExceptionHandler._parent_widget
        if parent is not None:
            try:
                GlobalExceptionHandler.user_friendly_dialog(parent, exc_value, tb_text)
            except Exception:
                pass  # diyalog açılamazsa sadece logla

    @staticmethod
    def user_friendly_dialog(parent, exc: Exception, tb_text: str = "") -> None:
        """
        Kullanıcıya anlaşılır hata diyalogu gösterir.

        Üst kısım: kısa, anlaşılır hata mesajı
        Alt kısım: teknik detaylar (collapse edilebilir ▶/▼)
        """
        from PySide6.QtWidgets import (
            QDialog, QVBoxLayout, QLabel,
            QPushButton, QTextEdit, QDialogButtonBox,
        )
        from PySide6.QtCore import Qt

        dlg = QDialog(parent)
        dlg.setWindowTitle("Beklenmeyen Hata")
        dlg.setMinimumWidth(500)
        dlg.setWindowFlags(
            dlg.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        layout = QVBoxLayout(dlg)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Kısa mesaj
        msg_label = QLabel(
            f"<b>Beklenmeyen bir hata oluştu:</b><br>"
            f"<span style='color:#e05252'>{type(exc).__name__}: {exc}</span>"
        )
        msg_label.setWordWrap(True)
        layout.addWidget(msg_label)

        # Teknik detay alanı (başta gizli)
        detail_edit = QTextEdit()
        detail_edit.setReadOnly(True)
        detail_edit.setPlainText(tb_text or traceback.format_exc())
        detail_edit.setFixedHeight(180)
        detail_edit.setVisible(False)
        detail_edit.setStyleSheet("font-family: Consolas; font-size: 8pt;")

        toggle_btn = QPushButton("▶  Teknik Detayları Göster")
        toggle_btn.setFlat(True)
        toggle_btn.setStyleSheet(
            "color: #1e90d4; text-align: left; padding: 0; border: none;"
        )

        def _toggle():
            visible = not detail_edit.isVisible()
            detail_edit.setVisible(visible)
            toggle_btn.setText(
                "▼  Teknik Detayları Gizle" if visible else "▶  Teknik Detayları Göster"
            )
            dlg.adjustSize()

        toggle_btn.clicked.connect(_toggle)
        layout.addWidget(toggle_btn)
        layout.addWidget(detail_edit)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        btn_box.accepted.connect(dlg.accept)
        layout.addWidget(btn_box)

        dlg.exec()


# ─────────────────────────────────────────────
#  WRAP_SLOT DEKORATÖRü
# ─────────────────────────────────────────────

def wrap_slot(fn):
    """
    Qt slot'larını try/except ile saran dekoratör.

    Slot içinde oluşan hatalar log'a yazılır ve uygulama_hatasi
    sinyali emit edilir; program çökmez.

    Kullanım:
        @wrap_slot
        def _on_button_clicked(self):
            risky_operation()
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            tb_text = traceback.format_exc()
            log.error(f"[wrap_slot] {fn.__qualname__} içinde hata:\n{tb_text}")
            try:
                from frontend.state.signals import get_signals
                get_signals().uygulama_hatasi.emit(str(exc))
            except Exception:
                pass
    return wrapper
