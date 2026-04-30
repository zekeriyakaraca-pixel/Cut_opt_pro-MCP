"""
main_qt.py — PySide6 ana uygulama penceresi
=============================================
Tkinter main.py karşılığı.

Çalıştırma (Windows):
    python "C:\\Users\\Zekeriya KARACA\\Desktop\\kesim\\main_qt.py"

Kurulum:
    pip install PySide6
"""

import sys
import os

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QHBoxLayout, QVBoxLayout, QFrame, QLabel,
    QStackedWidget, QPushButton, QDialog,
    QDialogButtonBox, QFormLayout, QLineEdit,
    QMessageBox, QScrollArea, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
    QSizePolicy, QGraphicsOpacityEffect
)
from PySide6.QtCore import Qt, QSize, QTimer, QPropertyAnimation, QEasingCurve, QPointF, QThread, Signal
from PySide6.QtGui import QFont, QColor, QIcon, QPixmap, QPainter, QPen, QBrush, QLinearGradient, QConicalGradient, QPainterPath, QRadialGradient, QShortcut, QKeySequence, QUndoStack

from backend.config import RENKLER
from backend.i18n import tr
from backend.log import log
from backend.utils.error_handler import GlobalExceptionHandler
from backend.utils.autosave_manager import AutosaveManager
from backend.utils.license_manager import LicenseManager, get_machine_id
from frontend.state.signals import get_signals
from backend.veri import (
    load_data, save_data, sync_stok, set_aktif_proje,
    load_app_config, save_app_config,
    proje_listesi, yeni_proje, sil_proje, proje_yeniden_adlandir,
    migrate_legacy_data,
)
from controllers.optimizasyon_controller import YedekController
from frontend.widgets import qt_btn, APP_STYLE, table_item, toast
from frontend.ui_stok import StokPage
from frontend.ui_parca import ParcaPage
from frontend.ui_optimizasyon import OptimizasyonPage
from frontend.ui_dashboard import DashboardPage
from frontend.dialogs.license_guard import check_feature, check_limit


# ─────────────────────────────────────────────
#  SIDEBAR BUTONU
# ─────────────────────────────────────────────
class SidebarBtn(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFont(QFont("Segoe UI", 10))
        self.setFixedHeight(44)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self.setStyleSheet(self._stil(False))

    def _stil(self, checked: bool) -> str:
        if checked:
            return f"""
                QPushButton {{
                    background: qlineargradient(
                        x1:0, y1:0, x2:1, y2:0,
                        stop:0 #0e2a4a, stop:1 transparent
                    );
                    color: {RENKLER['accent2']};
                    border: none;
                    border-left: 3px solid {RENKLER['accent']};
                    border-radius: 0;
                    text-align: left;
                    padding-left: 17px;
                    font-weight: bold;
                }}
            """
        return f"""
            QPushButton {{
                background-color: transparent;
                color: {RENKLER['text2']};
                border: none;
                border-left: 3px solid transparent;
                border-radius: 0;
                text-align: left;
                padding-left: 17px;
            }}
            QPushButton:hover {{
                background-color: {RENKLER['surface2']};
                color: {RENKLER['text']};
                border-left: 3px solid {RENKLER['border']};
            }}
        """

    def setChecked(self, val: bool):
        super().setChecked(val)
        self.setStyleSheet(self._stil(val))



# ─────────────────────────────────────────────
#  CUTOPT PRO — QPainter Logo Widget
# ─────────────────────────────────────────────
class CutOptLogo(QWidget):
    """CutOpt Pro logosuna benzer QPainter tabanlı vektör logo."""

    def __init__(self, parent=None, w=190, h=72):
        super().__init__(parent)
        self.setFixedSize(w, h)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        W, H = self.width(), self.height()
        cx = W * 0.22  # ikon merkezi X
        cy = H * 0.50  # ikon merkezi Y
        
        # MAVİ HALKA (Stok / Profil sembolü - Ortası delik)
        R_outer = 22
        R_inner = 11
        path_blue = QPainterPath()
        path_blue.addEllipse(QPointF(cx, cy), R_outer, R_outer)
        
        inner_path = QPainterPath()
        inner_path.addEllipse(QPointF(cx, cy), R_inner, R_inner)
        path_blue = path_blue.subtracted(inner_path) 
        
        # TURUNCU KESİM BARA (Lazer / Bıçak Kesimi sembolü)
        path_cut = QPainterPath()
        path_cut.moveTo(cx + 12, cy - 28)
        path_cut.lineTo(cx + 22, cy - 28)
        path_cut.lineTo(cx - 12, cy + 28)
        path_cut.lineTo(cx - 22, cy + 28)
        path_cut.closeSubpath()
        
        # GAP (Lazer etrafındaki boşluk) - Mavi halkadan çıkarılacak
        path_gap = QPainterPath()
        path_gap.moveTo(cx + 9, cy - 30)
        path_gap.lineTo(cx + 25, cy - 30)
        path_gap.lineTo(cx - 9, cy + 30)
        path_gap.lineTo(cx - 25, cy + 30)
        path_gap.closeSubpath()
        
        path_blue = path_blue.subtracted(path_gap)
        
        # Mavi Halka Boyama
        grad_blue = QLinearGradient(cx - 22, cy - 22, cx + 22, cy + 22)
        grad_blue.setColorAt(0.0, QColor("#38bdf8")) # Açık modern mavi
        grad_blue.setColorAt(1.0, QColor("#0369a1")) # Derin mavi
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_blue))
        p.drawPath(path_blue)
        
        # Turuncu İnce Lazer Boyama
        grad_orange = QLinearGradient(cx - 22, cy + 28, cx + 22, cy - 28)
        grad_orange.setColorAt(0.0, QColor("#ea580c")) # Koyu Turuncu
        grad_orange.setColorAt(1.0, QColor("#fcd34d")) # Parlak Sarımsı Turuncu
        p.setBrush(QBrush(grad_orange))
        p.drawPath(path_cut)
        
        # Tipografi - CutOpt PRO
        tx = cx + 38
        p.setPen(QPen(QColor("#f8fafc"))) # Temiz beyaz
        font_cut = QFont("Segoe UI", 16, QFont.Weight.ExtraBold)
        font_cut.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
        p.setFont(font_cut)
        p.drawText(int(tx), int(cy + 6), "CutOpt")

        fm = p.fontMetrics()
        cut_w = fm.horizontalAdvance("CutOpt")
        
        p.setPen(QPen(QColor("#f97316"))) # Logo turuncusu ile uyumlu
        font_pro = QFont("Segoe UI", 16, QFont.Weight.Light)
        p.setFont(font_pro)
        p.drawText(int(tx + cut_w + 6), int(cy + 6), "PRO")

        # Zarif Zemin Çizgisi
        pen_line = QPen(QColor(100, 140, 180, 30))
        pen_line.setWidthF(1.0)
        p.setPen(pen_line)
        p.drawLine(int(tx), int(cy + 16), int(W - 12), int(cy + 16))

        p.end()

# ─────────────────────────────────────────────
#  ANA PENCERE
# ─────────────────────────────────────────────
class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_baslik"))
        self.resize(1280, 780)
        self.setMinimumSize(1050, 660)

        self.data       = {}
        self.proje_dir  = ""
        self.proje_adi  = ""
        self.frames     = {}   # sayfa adı → widget referansı

        # B1 — Undo/Redo
        self._undo_stack = QUndoStack(self)

        # B2 — Dirty tracking
        self._is_dirty = False

        # ═══════════════════════════════════════════
        # LİSANS VE VERİ GEÇİŞİ (Migration)
        # ═══════════════════════════════════════════
        from backend.utils.migration_manager import check_and_migrate
        migration_yapildi = check_and_migrate()
        if migration_yapildi:
            log.info("Eski veriler AppData'ya başarılı bir şekilde taşındı.")

        self._license_result = self._check_license()

        self._init_projeler()   # proje_dir, proje_adi, data ayarlanır

        self._yedek_ctrl = YedekController(self.data)
        log.info("Program basladi (Qt)")

        # A1 — Hata Yönetimi: yakalanmamış istisnaları yakala
        GlobalExceptionHandler.install(self)

        # Acilis yedegi
        yedek_adi = self._yedek_ctrl.yedek_al("acilis")
        if yedek_adi:
            log.info(f"[Yedek] Acilis yedegi alindi: {yedek_adi}")

        self._build_ui()
        self.show_page("stok")

        # B2 — Autosave & recovery (UI hazır olduktan sonra)
        self._init_autosave()

    # ─────────────────────────────────────────────
    #  ARAYÜZ KURULUM
    # ─────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Sol kenar çubuğu
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(215)
        self.sidebar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 #0a1220, stop:1 {RENKLER['bg']});")
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        self.is_sidebar_collapsed = False

        # Üst Panel: Hamburger
        top_bar = QFrame()
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(8, 8, 8, 0)
        
        self.hamb_btn = QPushButton("☰")
        self.hamb_btn.setFixedSize(40, 40)
        self.hamb_btn.setFlat(True)
        self.hamb_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hamb_btn.setStyleSheet(f"color: {RENKLER['text2']}; font-size: 18pt; border: none;")
        self.hamb_btn.clicked.connect(self.toggle_sidebar)
        
        top_layout.addWidget(self.hamb_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        sidebar_layout.addWidget(top_bar)

        # Logo + başlık
        self.logo_frame = QFrame()
        self.logo_frame.setStyleSheet(
            f"border-bottom: 1px solid {RENKLER['border']};")
        logo_layout = QVBoxLayout(self.logo_frame)
        logo_layout.setContentsMargins(8, 0, 8, 10)
        logo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.logo_widget = CutOptLogo(self.logo_frame, w=195, h=72)
        logo_layout.addWidget(self.logo_widget, alignment=Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(self.logo_frame)

        # Ayraç
        def ayrac():
            f = QFrame()
            f.setFrameShape(QFrame.Shape.HLine)
            f.setStyleSheet(
                f"color: {RENKLER['border']}; margin: 6px 16px;")
            return f

        sidebar_layout.addWidget(ayrac())

        # Sayfa butonları
        self._sidebar_btns = {}
        for label, key in [
            (tr("sidebar_stok"),          "stok"),
            (tr("sidebar_parcalar"),       "parcalar"),
            (tr("sidebar_optimizasyon"),   "optimizasyon"),
            (tr("sidebar_dashboard"),      "dashboard"),
        ]:
            btn = SidebarBtn(label, self.sidebar)
            btn._original_text = label
            btn.clicked.connect(lambda checked, k=key: self.show_page(k))
            sidebar_layout.addWidget(btn)
            self._sidebar_btns[key] = btn

        sidebar_layout.addWidget(ayrac())

        # Projeler butonu
        self.projeler_btn = QPushButton(tr("sidebar_projeler"))
        self.projeler_btn._original_text = tr("sidebar_projeler")
        self.projeler_btn.setFlat(True)
        self.projeler_btn.setFont(QFont("Segoe UI", 10))
        self.projeler_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.projeler_btn.setFixedHeight(44)
        self.projeler_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {RENKLER['accent2']};
                border: none; text-align: left; padding-left: 20px;
            }}
            QPushButton:hover {{
                background: {RENKLER['surface2']}; color: {RENKLER['accent2']};
            }}
        """)
        self.projeler_btn.clicked.connect(self.proje_yonetimi_dialog)
        sidebar_layout.addWidget(self.projeler_btn)

        # Proje özellikleri
        self.proje_btn = QPushButton(tr("sidebar_proje_ozellikleri"))
        self.proje_btn._original_text = tr("sidebar_proje_ozellikleri")
        self.proje_btn.setFlat(True)
        self.proje_btn.setFont(QFont("Segoe UI", 10))
        self.proje_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.proje_btn.setFixedHeight(44)
        self.proje_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {RENKLER['accent2']};
                border: none; text-align: left; padding-left: 20px;
            }}
            QPushButton:hover {{
                background: {RENKLER['surface2']}; color: {RENKLER['accent2']};
            }}
        """)
        self.proje_btn.clicked.connect(self.proje_ozellikleri_dialog)
        sidebar_layout.addWidget(self.proje_btn)

        # Gelişmiş Dışa Aktar (Faz D4)
        self.export_btn = QPushButton(tr("sidebar_export"))
        self.export_btn._original_text = tr("sidebar_export")
        self.export_btn.setFlat(True)
        self.export_btn.setFont(QFont("Segoe UI", 10))
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setFixedHeight(44)
        self.export_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {RENKLER['accent2']};
                border: none; text-align: left; padding-left: 20px;
            }}
            QPushButton:hover {{
                background: {RENKLER['surface2']}; color: {RENKLER['accent2']};
            }}
        """)
        self.export_btn.clicked.connect(self.gelismis_export_dialog)
        sidebar_layout.addWidget(self.export_btn)

        # Aktif proje kartı
        self._proje_kart = QFrame()
        self._proje_kart.setStyleSheet(f"""
            QFrame {{
                background: {RENKLER['surface2']};
                border-left: 3px solid {RENKLER['accent']};
                border-radius: 0;
                margin: 4px 10px 2px 10px;
            }}
        """)
        kart_lay = QVBoxLayout(self._proje_kart)
        kart_lay.setContentsMargins(8, 6, 8, 6)
        kart_lay.setSpacing(1)
        self._proje_ust_lbl = QLabel(tr("aktif_proje"))
        self._proje_ust_lbl.setStyleSheet(
            f"color: {RENKLER['text2']}; font-size: 7pt; background: transparent; border: none;")
        self._proje_ad_lbl = QLabel("")
        self._proje_ad_lbl.setStyleSheet(
            f"color: {RENKLER['accent2']}; font-size: 9pt; font-weight: bold; background: transparent; border: none;")
        self._proje_ad_lbl.setWordWrap(True)
        self._proje_firma_lbl = QLabel("")
        self._proje_firma_lbl.setStyleSheet(
            f"color: {RENKLER['text2']}; font-size: 8pt; background: transparent; border: none;")
        self._proje_firma_lbl.setWordWrap(True)
        kart_lay.addWidget(self._proje_ust_lbl)
        kart_lay.addWidget(self._proje_ad_lbl)
        kart_lay.addWidget(self._proje_firma_lbl)
        sidebar_layout.addWidget(self._proje_kart)
        self._proje_lbl_guncelle()

        sidebar_layout.addWidget(ayrac())

        # Yedekler butonu
        self.yedek_btn = QPushButton(tr("sidebar_yedekler"))
        self.yedek_btn._original_text = tr("sidebar_yedekler")
        self.yedek_btn.setFlat(True)
        self.yedek_btn.setFont(QFont("Segoe UI", 10))
        self.yedek_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.yedek_btn.setFixedHeight(44)
        self.yedek_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {RENKLER['text2']};
                border: none; text-align: left; padding-left: 20px;
            }}
            QPushButton:hover {{
                background: {RENKLER['surface2']}; color: {RENKLER['text']};
            }}
        """)
        self.yedek_btn.clicked.connect(self.yedekler_dialog)
        sidebar_layout.addWidget(self.yedek_btn)

        # Dil seçim butonu
        self.dil_btn = QPushButton(tr("sidebar_dil"))
        self.dil_btn._original_text = tr("sidebar_dil")
        self.dil_btn.setFlat(True)
        self.dil_btn.setFont(QFont("Segoe UI", 10))
        self.dil_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dil_btn.setFixedHeight(44)
        self.dil_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {RENKLER['text2']};
                border: none; text-align: left; padding-left: 20px;
            }}
            QPushButton:hover {{
                background: {RENKLER['surface2']}; color: {RENKLER['text']};
            }}
        """)
        self.dil_btn.clicked.connect(self._dil_sec_dialog)
        sidebar_layout.addWidget(self.dil_btn)

        sidebar_layout.addStretch()

        self.versiyon_lbl = QLabel("v2.0.3")
        self.versiyon_lbl.setStyleSheet(
            f"color: {RENKLER['orange']}; font-size: 8pt; padding: 8px; letter-spacing: 1px;")
        self.versiyon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(self.versiyon_lbl)

        main_layout.addWidget(self.sidebar)

        # ── İçerik alanı (sayfa yönetimi için QStackedWidget)
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(f"background: {RENKLER['bg']};")

        self.frames["stok"]         = StokPage(self.stack, self)
        self.frames["parcalar"]     = ParcaPage(self.stack, self)
        self.frames["optimizasyon"] = OptimizasyonPage(self.stack, self)
        self.frames["dashboard"]    = DashboardPage(self.stack, self)

        for key in ("stok", "parcalar", "optimizasyon", "dashboard"):
            self.stack.addWidget(self.frames[key])

        main_layout.addWidget(self.stack)

        # Trial banner (trial modunda üstte görünür)
        self._trial_bar = self._build_trial_bar()
        if self._trial_bar:
            outer_layout.addWidget(self._trial_bar)
        outer_layout.addLayout(main_layout)

        # ── B2: Status bar — dirty göstergesi
        sb = self.statusBar()
        sb.setStyleSheet(
            f"background: {RENKLER['surface']}; color: {RENKLER['text2']};"
            f"border-top: 1px solid {RENKLER['border']}; font-size: 8pt;"
        )
        self._dirty_lbl = QLabel(tr("durum_kaydedildi"))
        self._dirty_lbl.setStyleSheet(f"color: {RENKLER['success']}; background: transparent;")
        sb.addPermanentWidget(self._dirty_lbl)

        # Makine ID — her zaman sol tarafta görünür (lisans almak için)
        _mid = get_machine_id()
        self._mid_lbl = QLabel(f"  Makine ID: {_mid}")
        self._mid_lbl.setStyleSheet(
            f"color: {RENKLER['text2']}; background: transparent; font-size: 7pt;"
        )
        self._mid_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._mid_lbl.setToolTip("Lisans almak için bu makine kimliğini kopyalayın: " + _mid)
        sb.addWidget(self._mid_lbl)

        # ── Klavye kısayolları
        self._kisayollari_kur()

    def toggle_sidebar(self):
        new_width = 56 if not self.is_sidebar_collapsed else 215
        
        self.sidebar_anim = QPropertyAnimation(self.sidebar, b"minimumWidth")
        self.sidebar_anim.setDuration(250)
        self.sidebar_anim.setStartValue(self.sidebar.width())
        self.sidebar_anim.setEndValue(new_width)
        self.sidebar_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        self.sidebar_anim_max = QPropertyAnimation(self.sidebar, b"maximumWidth")
        self.sidebar_anim_max.setDuration(250)
        self.sidebar_anim_max.setStartValue(self.sidebar.width())
        self.sidebar_anim_max.setEndValue(new_width)
        self.sidebar_anim_max.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        from PySide6.QtCore import QParallelAnimationGroup
        self.anim_group = QParallelAnimationGroup()
        self.anim_group.addAnimation(self.sidebar_anim)
        self.anim_group.addAnimation(self.sidebar_anim_max)
        self.anim_group.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        
        if not self.is_sidebar_collapsed:
            self.logo_frame.hide()
            self._proje_kart.hide()
            self.versiyon_lbl.hide()
            self.hamb_btn.setStyleSheet(f"color: {RENKLER['accent2']}; font-size: 18pt; border: none; padding-left: 5px;")
            
            for btn in list(self._sidebar_btns.values()) + [self.projeler_btn, self.proje_btn, self.export_btn, self.yedek_btn]:
                icon = getattr(btn, "_original_text", " ").split("  ")[0]
                btn.setText(icon)
                btn.setFont(QFont("Segoe UI", 16))
        else:
            self.logo_frame.show()
            self._proje_kart.show()
            self.versiyon_lbl.show()
            self.hamb_btn.setStyleSheet(f"color: {RENKLER['text2']}; font-size: 18pt; border: none; padding-left: 0px;")
            
            for btn in list(self._sidebar_btns.values()) + [self.projeler_btn, self.proje_btn, self.export_btn, self.yedek_btn, self.dil_btn]:
                text = getattr(btn, "_original_text", btn.text())
                btn.setText(text)
                btn.setFont(QFont("Segoe UI", 10))
            
        self.is_sidebar_collapsed = not self.is_sidebar_collapsed

    def _kisayollari_kur(self):
        """Uygulama geneli klavye kısayollarını tanımlar."""
        kisayollar = [
            ("Ctrl+1",       lambda: self.show_page("stok")),
            ("Ctrl+2",       lambda: self.show_page("parcalar")),
            ("Ctrl+3",       lambda: self.show_page("optimizasyon")),
            ("Ctrl+4",       lambda: self.show_page("dashboard")),
            ("Ctrl+S",       self._ks_kaydet),
            ("Ctrl+E",       self._ks_excel),
            ("Ctrl+P",       self._ks_pdf),
            ("F5",           self._ks_yenile),
            ("Ctrl+Q",       self.close),
            # B1 — Undo/Redo
            ("Ctrl+Z",       self._undo_stack.undo),
            ("Ctrl+Y",       self._undo_stack.redo),
        ]
        for seq, slot in kisayollar:
            QShortcut(QKeySequence(seq), self).activated.connect(slot)

    def _ks_kaydet(self):
        opt = self.frames.get("optimizasyon")
        if opt:
            opt.kaydet_birlesik()

    def _ks_excel(self):
        opt = self.frames.get("optimizasyon")
        if opt:
            opt.excel_export_btn()

    def _ks_pdf(self):
        opt = self.frames.get("optimizasyon")
        if opt:
            opt.pdf_export_menu_btn()

    def _ks_yenile(self):
        current = self.stack.currentWidget()
        if hasattr(current, "refresh"):
            current.refresh()

    # ─────────────────────────────────────────────
    #  B2 — OTOMATİK KAYDETME & DIRTY TRACKING
    # ─────────────────────────────────────────────

    def _init_autosave(self) -> None:
        """Autosave altyapısını kur: timer, sinyal bağlantıları, recovery kontrolü."""
        from backend.config import BASE_DIR
        proje_dir = self.proje_dir or BASE_DIR
        self._autosave_manager = AutosaveManager(proje_dir)

        # Gecikmeli Kayıt (Debouncing) Timer'ı
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(2000) # 2 saniye bekler
        self._debounce_timer.timeout.connect(self._gercek_kaydet)

        # Veri değişikliklerinde dirty işaretle ve sayacı sıfırla
        sigs = get_signals()
        sigs.stok_degisti.connect(self._trigger_debounce)
        sigs.parca_degisti.connect(self._trigger_debounce)
        sigs.proje_kaydedildi.connect(lambda: self._set_dirty(False))

        # B1 — Undo stack değişiminde sinyal emit et
        def _undo_degisti():
            try:
                sigs.undo_stack_degisti.emit(
                    self._undo_stack.canUndo(), self._undo_stack.canRedo()
                )
            except RuntimeError:
                pass  # Qt C++ objesi kapanış sırasında silinmiş olabilir

        self._undo_stack.canUndoChanged.connect(_undo_degisti)
        self._undo_stack.canRedoChanged.connect(_undo_degisti)

        # QTimer — her 5 dakikada otomatik kaydet
        interval_ms = self._autosave_manager.interval_sec * 1000
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(interval_ms)
        self._autosave_timer.timeout.connect(self._autosave_tick)
        self._autosave_timer.start()
        log.info(f"[Autosave] Timer başlatıldı: {self._autosave_manager.interval_sec}s")

        # Recovery kontrolü
        self._recovery_kontrol()

    def _set_dirty(self, dirty: bool) -> None:
        """Dirty durumu güncelle ve status bar'ı yansıt."""
        if self._is_dirty == dirty:
            return
        self._is_dirty = dirty
        if dirty:
            self._dirty_lbl.setText(tr("durum_kaydedilmedi"))
            self._dirty_lbl.setStyleSheet(
                f"color: {RENKLER['orange']}; background: transparent;"
            )
        else:
            self._dirty_lbl.setText(tr("durum_kaydedildi"))
            self._dirty_lbl.setStyleSheet(
                f"color: {RENKLER['success']}; background: transparent;"
            )
        get_signals().dirty_degisti.emit(dirty)

    def _autosave_tick(self) -> None:
        """QTimer callback — dirty ise recovery dosyasını güncelle."""
        if not self._is_dirty:
            return
        if not self.proje_dir:
            return
        try:
            self._autosave_manager.update_proje_dir(self.proje_dir)
            path = self._autosave_manager.save_recovery(self.data)
            get_signals().otomatik_kaydedildi.emit(path)
            log.info(f"[Autosave] Recovery güncellendi: {path}")
        except Exception as exc:
            log.error(f"[Autosave] Recovery yazılamadı: {exc}")

    def _trigger_debounce(self) -> None:
        """Herhangi bir veri değiştiğinde çağrılır."""
        self._set_dirty(True)
        # Kullanıcı art arda Ctrl+Z yaparsa timer sürekli 0'dan 2 sn'ye sıfırlanır
        # Böylece art arda basarken disk yazıp UI dondurmaz.
        self._debounce_timer.start()

    def _gercek_kaydet(self) -> None:
        """2 saniye boyunca işlem yapılmazsa diske kaydeder."""
        if not self._is_dirty:
            return
        try:
            self._dirty_lbl.setText(tr("durum_kaydediliyor"))
            self._dirty_lbl.setStyleSheet(f"color: {RENKLER['orange']}; background: transparent;")
            # QCoreApplication process events kullanarak UI'ın güncellenmesine izin ver
            from PySide6.QtCore import QCoreApplication
            QCoreApplication.processEvents()
            
            save_data(self.data)
            self._set_dirty(False)
            log.info("Arka plan gecikmeli kaydı (Debounced Save) tamamlandı.")
        except Exception as e:
            log.error(f"Debounced Save başarısız: {e}")

    def _recovery_kontrol(self) -> None:
        """Başlangıçta recovery dosyası varsa kullanıcıya sor."""
        if not self._autosave_manager.has_recovery():
            return

        ts = self._autosave_manager.recovery_timestamp() or "bilinmiyor"
        get_signals().kurtarma_mevcut.emit(self._autosave_manager._recovery_path())

        cevap = QMessageBox.question(
            self,
            tr("msg_kurtarma_var"),
            tr("msg_kurtarma_soru", ts=ts),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if cevap == QMessageBox.StandardButton.Yes:
            recovered = self._autosave_manager.load_recovery()
            if recovered:
                self.data.update(recovered)
                get_signals().stok_degisti.emit()
                get_signals().parca_degisti.emit()
                log.info("[Autosave] Veri kurtarıldı.")
            self._autosave_manager.clear_recovery()
        else:
            self._autosave_manager.clear_recovery()
            log.info("[Autosave] Kurtarma reddedildi, recovery silindi.")

    # ─────────────────────────────────────────────
    #  SAYFA YÖNETİMİ
    # ─────────────────────────────────────────────
    def show_page(self, key: str):
        # Sidebar buton durumlarını güncelle
        for k, btn in self._sidebar_btns.items():
            btn.setChecked(k == key)

        frame = self.frames.get(key)
        if frame:
            if self.stack.currentWidget() != frame:
                self.opacity_effect = QGraphicsOpacityEffect(frame)
                frame.setGraphicsEffect(self.opacity_effect)
                
                self.anim = QPropertyAnimation(self.opacity_effect, b"opacity")
                self.anim.setDuration(300) # 300ms fade
                self.anim.setStartValue(0.0)
                self.anim.setEndValue(1.0)
                self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                
                self.stack.setCurrentWidget(frame)
                self.anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

            if hasattr(frame, "refresh"):
                frame.refresh()

    def gelismis_export_dialog(self):
        """Faz D4 - Gelişmiş İhracat Modülü (JSON, CSV, XML)"""
        if not self.data:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_acik_proje_yok"))
            return

        from backend.export_manager import ExportManager
        from PySide6.QtWidgets import QInputDialog, QFileDialog
        
        formatlar = [
            tr("export_json"),
            tr("export_csv"),
            tr("export_xml"),
        ]
        secim, ok = QInputDialog.getItem(self, tr("dlg_export"), tr("dlg_export_soru"), formatlar, 0, False)
        
        if not ok or not secim:
            return
            
        try:
            if secim == tr("export_json"):
                path, _ = QFileDialog.getSaveFileName(self, "JSON", f"{self.proje_adi}_export.json", "JSON (*.json)")
                if path:
                    if ExportManager.export_json(self.data, path):
                        QMessageBox.information(self, tr("msg_basarili"), tr("msg_json_basarili", dosya=path))
                    else:
                        QMessageBox.warning(self, tr("msg_hata"), tr("msg_json_hata"))

            elif secim == tr("export_csv"):
                dir_path = QFileDialog.getExistingDirectory(self, "CSV")
                if dir_path:
                    dosyalar = ExportManager.export_csv(self.data, dir_path)
                    if dosyalar:
                        QMessageBox.information(self, tr("msg_basarili"), tr("msg_csv_basarili", n=len(dosyalar), dosyalar=chr(10).join(dosyalar)))
                    else:
                        QMessageBox.warning(self, tr("msg_hata"), tr("msg_csv_hata"))

            elif secim == tr("export_xml"):
                path, _ = QFileDialog.getSaveFileName(self, "XML", f"{self.proje_adi}_export.xml", "XML (*.xml)")
                if path:
                    if ExportManager.export_xml(self.data, path):
                        QMessageBox.information(self, tr("msg_basarili"), tr("msg_xml_basarili", dosya=path))
                    else:
                        QMessageBox.warning(self, tr("msg_hata"), tr("msg_xml_hata"))
        except Exception as e:
            QMessageBox.critical(self, tr("msg_hata"), tr("msg_export_hata", e=e))

    # ─────────────────────────────────────────────
    #  PROJE BAŞLATMA (V7)
    # ─────────────────────────────────────────────
    def _init_projeler(self):
        """Çoklu proje sistemini başlatır: eski veriyi migrate eder, aktif projeyi yükler."""
        from backend.config import PROJELER_DIR

        # projeler/ klasörü yoksa veya boşsa → eski veriyi taşı
        mevcut = proje_listesi()
        if not mevcut:
            proje_dir = migrate_legacy_data()
            if not proje_dir:
                proje_dir = yeni_proje("Proje 1")
            save_app_config({"aktif_proje": proje_dir})
        else:
            cfg       = load_app_config()
            proje_dir = cfg.get("aktif_proje", "")
            if not proje_dir or not os.path.isdir(proje_dir):
                proje_dir = mevcut[0]["klasor_yolu"]
                save_app_config({"aktif_proje": proje_dir})

        set_aktif_proje(proje_dir)
        self.proje_dir = proje_dir
        yeni_veri      = load_data()
        self.data.update(yeni_veri)
        self.proje_adi = self.data.get("proje", {}).get("proje_ismi", "Proje 1") or "Proje 1"
        log.info(f"Aktif proje: {self.proje_adi} ({proje_dir})")

    def _proje_yukle(self, proje_dir: str):
        """Farklı bir projeye geçer: mevcut veriyi kaydeder, yeni projeyi yükler."""
        if proje_dir == self.proje_dir:
            return
        # Mevcut veriyi kaydet
        try:
            save_data(self.data)
        except Exception:
            pass
        # Yeni projeye geç
        set_aktif_proje(proje_dir)
        self.proje_dir = proje_dir
        yeni_veri      = load_data()
        self.data.clear()
        self.data.update(yeni_veri)
        self.proje_adi = self.data.get("proje", {}).get("proje_ismi", "Proje 1") or "Proje 1"
        save_app_config({"aktif_proje": proje_dir})
        self._proje_lbl_guncelle()
        # Tüm sayfaları yenile
        for frame in self.frames.values():
            if hasattr(frame, "refresh"):
                frame.refresh()
        log.info(f"Proje geçişi: {self.proje_adi} ({proje_dir})")
        toast(self, tr("msg_proje_degistirildi", ad=self.proje_adi))

    # ─────────────────────────────────────────────
    #  PROJE ÖZELLİKLERİ DİALOGU
    # ─────────────────────────────────────────────
    def _proje_lbl_guncelle(self):
        proje = self.data.get("proje", {})
        isim  = proje.get("proje_ismi", "") or self.proje_adi or "—"
        firma = proje.get("firma_ismi", "") or ""
        self._proje_ad_lbl.setText(isim)
        self._proje_firma_lbl.setText(firma)
        self._proje_firma_lbl.setVisible(bool(firma))

    def proje_ozellikleri_dialog(self):
        dlg = _ProjeDlg(self, self.data)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            save_data(self.data)  # proje bilgisi doğrudan kaydedilir
            self._proje_lbl_guncelle()

    # ─────────────────────────────────────────────
    #  PROJE YÖNETİMİ DİALOGU (V7)
    # ─────────────────────────────────────────────
    def proje_yonetimi_dialog(self):
        dlg = _ProjelerDlg(self, self.proje_dir)
        dlg.exec()
        if dlg.secilen_proje_dir is not None and dlg.secilen_proje_dir != self.proje_dir:
            self._proje_yukle(dlg.secilen_proje_dir)

    # ─────────────────────────────────────────────
    #  YEDEKLER DİALOGU
    # ─────────────────────────────────────────────
    def yedekler_dialog(self):
        self._yedek_ctrl._frames = self.frames  # frames güncelle
        dlg = _YedeklerDlg(self, self, self._yedek_ctrl)
        dlg.exec()

    # ─────────────────────────────────────────────
    #  DİL SEÇİM DİALOGU
    # ─────────────────────────────────────────────
    def _dil_sec_dialog(self):
        """TR / EN arasında anlık dil geçişi — program kapatılmaz."""
        from backend.i18n import aktif_dil, init as i18n_init
        from PySide6.QtWidgets import QInputDialog

        mevcut_dil = aktif_dil()
        secenekler = [tr("dil_tr"), tr("dil_en")]
        default_idx = 1 if mevcut_dil == "en" else 0

        secim, ok = QInputDialog.getItem(
            self,
            tr("dlg_dil_sec"),
            tr("dlg_dil_sec"),
            secenekler,
            default_idx,
            False,
        )
        if not ok:
            return

        yeni_dil = "en" if secim == tr("dil_en") else "tr"
        if yeni_dil == mevcut_dil:
            return

        # 1. i18n modülünü yeni dille yeniden yükle
        i18n_init(yeni_dil)

        # 2. Config'e kaydet
        try:
            cfg = load_app_config()
            cfg["dil"] = yeni_dil
            save_app_config(cfg)
        except Exception as e:
            log.error(f"[i18n] Dil kaydedilemedi: {e}")

        # 3. Tüm UI'ı anlık güncelle
        self._retranslate_ui()

        # 4. Sinyal emit et (diğer bileşenler de güncellenebilir)
        get_signals().dil_degisti.emit(yeni_dil)

    # ─────────────────────────────────────────────
    #  LİSANS KONTROLÜ
    # ─────────────────────────────────────────────
    def _check_license(self):
        """
        Lisans durumunu kontrol eder ve gerekirse aktivasyon dialog gösterir.

        Returns:
            LicenseResult
        """
        lm = LicenseManager()
        result = lm.dogrula()

        log.info(f"[Lisans] Durum: {result.durum}, Plan: {result.plan}, Mesaj: {result.mesaj}")

        # Trial mod — bilgilendirme yap, devam et
        if result.durum == "TRIAL":
            log.info(f"[Lisans] Trial modu aktif — {result.kalan_gun} gun kaldi")
            # Trial bildirimini bir sonraki adımda yapabiliriz (toast mesajı)
            return result

        # Geçerli lisans — devam et
        if result.durum == "GECERLI":
            log.info(f"[Lisans] Gecerli lisans — Musteri: {result.musteri_adi}, Plan: {result.plan}")
            return result

        # Geçersiz veya süresi dolmuş — dialog göster
        while result.durum in ("GECERSIZ", "SURESI_DOLMUS"):
            log.warning(f"[Lisans] {result.durum} — {result.mesaj}")

            # Aktivasyon dialogu
            from frontend.dialogs.license_dialog import LicenseDialog

            trial_info = {
                "kalan_gun": result.kalan_gun,
                "mesaj": result.mesaj
            } if result.durum == "SURESI_DOLMUS" and result.plan == "trial" else {}

            dlg = LicenseDialog(None, trial_info=trial_info)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                # Kullanıcı dialog'u kapattı → programdan çık (veya trial ile devam dedi ve reject döndü)
                # Trial ile devam butonunda accept/reject duruma göre bakılır:
                # _continue_trial() reject() çağırıyor, bu durumda döngüden çıkmak için:
                if result.durum == "SURESI_DOLMUS" and result.plan == "trial":
                     # Süresi dolmuş trial için devam edilemez.
                     pass 
                
                # Orijinal kodda trial ile devam edilebilir. Eğer reject() döndüyse trial logiği ile çık
                log.info("[Lisans] Dialog kapatıldı, mevcut sonuçla çıkılıyor.")
                return result

            # Kullanıcı lisans yükledi → tekrar doğrula
            result = lm.dogrula()
            log.info(f"[Lisans] Yeni durum: {result.durum}")
            
            if result.durum in ("GECERSIZ", "SURESI_DOLMUS"):
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(None, "Lisans Hatası", f"Yüklenen lisans geçerli değil:\n{result.mesaj}")

        return result

    # ─────────────────────────────────────────────
    #  TRIAL BANNER
    # ─────────────────────────────────────────────
    def _build_trial_bar(self):
        """Trial modunda pencere üstünde uyarı bandı oluşturur."""
        result = self._license_result
        if not result or result.durum != "TRIAL":
            return None

        bar = QFrame()
        bar.setFixedHeight(40)
        bar.setStyleSheet(
            "background: #1a0e00;"
            f"border-bottom: 2px solid {RENKLER['orange']};"
        )
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        uyari_lbl = QLabel(f"⚠  TRIAL SÜRÜM  —  {result.kalan_gun} gün kaldı")
        uyari_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        uyari_lbl.setStyleSheet(f"color: {RENKLER['orange']}; background: transparent;")
        layout.addWidget(uyari_lbl)

        ayrac = QLabel("|")
        ayrac.setStyleSheet("color: #2a3a4a; background: transparent;")
        layout.addWidget(ayrac)

        max_proje = result.ozellikler.get("max_proje", 5)
        mevcut_proje = len(proje_listesi())
        proje_lbl = QLabel(f"Proje: {mevcut_proje}/{max_proje}")
        proje_lbl.setFont(QFont("Segoe UI", 9))
        proje_lbl.setStyleSheet(f"color: {RENKLER['text2']}; background: transparent;")
        layout.addWidget(proje_lbl)

        max_parca = result.ozellikler.get("max_parca", 100)
        mevcut_parca = len(self.data.get("parcalar", []))
        parca_lbl = QLabel(f"Parça: {mevcut_parca}/{max_parca}")
        parca_lbl.setFont(QFont("Segoe UI", 9))
        parca_lbl.setStyleSheet(f"color: {RENKLER['text2']}; background: transparent;")
        layout.addWidget(parca_lbl)

        layout.addStretch()

        akt_btn = QPushButton("🔐  Lisans Satın Al")
        akt_btn.setFixedHeight(28)
        akt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        akt_btn.setStyleSheet(f"""
            QPushButton {{
                background: {RENKLER['orange']};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 0 14px;
                font-size: 9pt;
                font-weight: bold;
            }}
            QPushButton:hover {{ background: #e07010; }}
        """)
        akt_btn.clicked.connect(self._lisans_dialog_goster)
        layout.addWidget(akt_btn)

        return bar

    def _lisans_dialog_goster(self):
        """Lisans aktivasyon dialogunu açar."""
        from frontend.dialogs.license_dialog import LicenseDialog
        trial_info = (
            {"kalan_gun": self._license_result.kalan_gun}
            if self._license_result and self._license_result.durum == "TRIAL"
            else {}
        )
        dlg = LicenseDialog(self, trial_info=trial_info)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            lm = LicenseManager()
            self._license_result = lm.dogrula()
            if self._trial_bar and self._license_result.durum != "TRIAL":
                self._trial_bar.hide()

    def _retranslate_ui(self):
        """Tüm ana pencere widget'larının metnini aktif dile göre günceller."""
        # Pencere başlığı
        self.setWindowTitle(tr("app_baslik"))

        # Sidebar ana sayfa butonları
        yeni_etiketler = [
            tr("sidebar_stok"),
            tr("sidebar_parcalar"),
            tr("sidebar_optimizasyon"),
            tr("sidebar_dashboard"),
        ]
        for (key, _), label in zip(
            [("stok", ""), ("parcalar", ""), ("optimizasyon", ""), ("dashboard", "")],
            yeni_etiketler,
        ):
            btn = self._sidebar_btns.get(key)
            if btn:
                btn._original_text = label
                if not self.is_sidebar_collapsed:
                    btn.setText(label)

        # Sidebar özel butonlar
        for btn, key in [
            (self.projeler_btn, "sidebar_projeler"),
            (self.proje_btn,    "sidebar_proje_ozellikleri"),
            (self.export_btn,   "sidebar_export"),
            (self.yedek_btn,    "sidebar_yedekler"),
            (self.dil_btn,      "sidebar_dil"),
        ]:
            yeni = tr(key)
            btn._original_text = yeni
            if not self.is_sidebar_collapsed:
                btn.setText(yeni)

        # Aktif proje etiketi
        self._proje_ust_lbl.setText(tr("aktif_proje"))

        # Status bar
        if self._is_dirty:
            self._dirty_lbl.setText(tr("durum_kaydedilmedi"))
        else:
            self._dirty_lbl.setText(tr("durum_kaydedildi"))

        # Sayfa retranslate — her sayfa kendi bildiğini günceller
        for frame in self.frames.values():
            if hasattr(frame, "retranslate"):
                frame.retranslate()


# ─────────────────────────────────────────────
#  PROJE ÖZELLİKLERİ DİALOGU
# ─────────────────────────────────────────────
class _ProjeDlg(QDialog):
    def __init__(self, parent, data):
        super().__init__(parent)
        self._data = data
        self.setWindowTitle(tr("dlg_proje_ozellikleri"))
        self.setFixedWidth(420)
        self.setStyleSheet(f"background: {RENKLER['surface']};")
        self._build()

    def _build(self):
        layout   = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)

        form = QFormLayout()
        form.setSpacing(10)

        proje = self._data.get("proje", {})

        def entry(key, default=""):
            e = QLineEdit(proje.get(key, "") or default)
            return e

        self._proje_ismi  = entry("proje_ismi")
        self._firma_ismi  = entry("firma_ismi")
        self._yuklenici   = entry("yuklenici_firma")
        self._hazirlayan  = entry("hazirlayan")

        def lbl(text):
            l = QLabel(text)
            l.setStyleSheet(f"color: {RENKLER['text']};")
            return l

        form.addRow(lbl(tr("form_proje_ismi")), self._proje_ismi)
        form.addRow(lbl(tr("form_firma_ismi")), self._firma_ismi)
        form.addRow(lbl(tr("form_yuklenici")),  self._yuklenici)
        form.addRow(lbl(tr("form_hazirlayan")), self._hazirlayan)
        layout.addLayout(form)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._kaydet)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _kaydet(self):
        if "proje" not in self._data:
            self._data["proje"] = {}
        self._data["proje"].update({
            "proje_ismi":      self._proje_ismi.text().strip(),
            "firma_ismi":      self._firma_ismi.text().strip(),
            "yuklenici_firma": self._yuklenici.text().strip(),
            "hazirlayan":      self._hazirlayan.text().strip(),
        })
        self.accept()


# ─────────────────────────────────────────────
#  GOOGLE DRIVE BAĞLANTI YARDIMCILARI
# ─────────────────────────────────────────────
class _DriveAuthWorker(QThread):
    """Google OAuth akışını arka planda çalıştırır; UI donmaz."""
    auth_done = Signal(bool, str)   # (başarılı_mı, hata_mesajı)

    def run(self):
        try:
            from backend.drive_sync import authenticate
            ok, err = authenticate()
            self.auth_done.emit(ok, err)
        except Exception as exc:
            self.auth_done.emit(False, str(exc))


class _DriveGirisDlg(QDialog):
    """Google Drive hesap bağlantısını yöneten diyalog."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Google Drive Bağlantısı")
        self.setFixedSize(460, 310)
        self.setStyleSheet(f"background: {RENKLER['bg']}; color: {RENKLER['text']};")
        self._worker: _DriveAuthWorker | None = None
        self._build()
        self._guncelle()

    # ── arayüz ───────────────────────────────────────────────
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(10)

        title = QLabel("Google Drive Bağlantısı")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {RENKLER['text']};")
        lay.addWidget(title)

        self._lbl_durum = QLabel()
        self._lbl_durum.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        lay.addWidget(self._lbl_durum)

        aciklama = QLabel(
            "Yedeklerinizi otomatik olarak Google Drive'a göndermek için\n"
            "Google hesabınızla bir kez giriş yapın.\n\n"
            "Giriş yaptıktan sonra yetkiler kaydedilir — bir daha sorulmaz.\n"
            "Bağlantıyı dilediğiniz zaman kesebilirsiniz."
        )
        aciklama.setFont(QFont("Segoe UI", 9))
        aciklama.setStyleSheet(f"color: {RENKLER['text']}; opacity: 0.75;")
        aciklama.setWordWrap(True)
        lay.addWidget(aciklama)

        lay.addStretch()

        btn_lay = QHBoxLayout()
        btn_lay.setSpacing(8)
        self._btn_baglan = qt_btn(self, "  Google ile Giriş Yap", self._baglan, RENKLER["accent"])
        self._btn_kes    = qt_btn(self, "Bağlantıyı Kes",         self._kes,    RENKLER["surface2"])
        btn_kapat        = qt_btn(self, "Kapat",                   self.accept,  RENKLER["surface2"])
        btn_lay.addWidget(self._btn_baglan)
        btn_lay.addWidget(self._btn_kes)
        btn_lay.addStretch()
        btn_lay.addWidget(btn_kapat)
        lay.addLayout(btn_lay)

    # ── durum ────────────────────────────────────────────────
    def _guncelle(self):
        bagli = _DriveGirisDlg._token_var()
        if bagli:
            self._lbl_durum.setText("● Bağlandı ✓")
            self._lbl_durum.setStyleSheet("color: #4ade80;")
            self._btn_baglan.setVisible(False)
            self._btn_kes.setVisible(True)
        else:
            self._lbl_durum.setText("● Bağlı Değil")
            self._lbl_durum.setStyleSheet(f"color: {RENKLER.get('accent2', '#f97316')};")
            self._btn_baglan.setVisible(True)
            self._btn_baglan.setEnabled(True)
            self._btn_baglan.setText("  Google ile Giriş Yap")
            self._btn_kes.setVisible(False)

    @staticmethod
    def _token_var() -> bool:
        try:
            from backend.drive_sync import is_authenticated
            return is_authenticated()
        except Exception:
            return False

    # ── bağlanma ─────────────────────────────────────────────
    def _baglan(self):
        self._btn_baglan.setEnabled(False)
        self._btn_baglan.setText("Tarayıcı açılıyor…")
        self._lbl_durum.setText("⏳ Tarayıcıda giriş ekranını tamamlayın…")
        self._lbl_durum.setStyleSheet(f"color: {RENKLER['text']};")
        self._worker = _DriveAuthWorker(self)
        self._worker.auth_done.connect(self._auth_bitti)
        self._worker.start()

    def _auth_bitti(self, basarili: bool, hata: str):
        if basarili:
            QMessageBox.information(
                self, "Bağlantı Kuruldu",
                "Google Drive hesabınız başarıyla bağlandı!\n"
                "Artık yedeklerinizi buluta gönderebilirsiniz."
            )
        else:
            QMessageBox.warning(self, "Giriş Başarısız",
                                hata or "Kimlik doğrulama tamamlanamadı.")
        self._guncelle()

    # ── bağlantıyı kesme ─────────────────────────────────────
    def _kes(self):
        c = QMessageBox.question(
            self, "Bağlantıyı Kes",
            "Google Drive bağlantısı kesilecek.\n"
            "Yeniden bağlanmak için tekrar giriş yapmanız gerekir.\n"
            "Devam edilsin mi?"
        )
        if c != QMessageBox.StandardButton.Yes:
            return
        try:
            from backend.drive_sync import revoke
            revoke()
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Bağlantı kesilemedi:\n{e}")
        self._guncelle()


# ─────────────────────────────────────────────
#  YEDEKLER DİALOGU
# ─────────────────────────────────────────────
class _YedeklerDlg(QDialog):
    def __init__(self, parent, app, ctrl=None):
        super().__init__(parent)
        self._app  = app
        self._ctrl = ctrl
        self.setWindowTitle(tr("dlg_yedekler"))
        self.setMinimumWidth(600)
        self.setMinimumHeight(400)
        self.setStyleSheet(f"background: {RENKLER['bg']};")
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(8)

        baslik = QLabel(tr("dlg_yedekler_baslik"))
        baslik.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        baslik.setStyleSheet(f"color: {RENKLER['text']};")
        layout.addWidget(baslik)

        # Drive durum çubuğu
        drive_row = QHBoxLayout()
        self._lbl_drive = QLabel()
        self._lbl_drive.setFont(QFont("Segoe UI", 9))
        self._guncelle_drive_durum()
        drive_btn = qt_btn(self, "Drive Bağlantısı", self._drive_baglanti_dlg, RENKLER["surface2"])
        drive_btn.setFixedHeight(24)
        drive_row.addWidget(self._lbl_drive)
        drive_row.addStretch()
        drive_row.addWidget(drive_btn)
        layout.addLayout(drive_row)

        # Tablo
        cols = [tr("yedek_tablo_tarih"), tr("yedek_tablo_etiket"), tr("yedek_tablo_stok"), tr("yedek_tablo_parca"), tr("yedek_tablo_proje")]
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(len(cols))
        self.tbl.setHorizontalHeaderLabels(cols)
        self.tbl.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setStyleSheet(f"""
            QTableWidget {{
                background: {RENKLER['surface']};
                color: {RENKLER['text']};
                gridline-color: {RENKLER['border']};
                selection-background-color: {RENKLER['accent']};
                border: none;
            }}
            QHeaderView::section {{
                background: {RENKLER['header_bg']};
                color: {RENKLER['accent2']};
                padding: 6px;
                border: none;
                font-weight: bold;
            }}
        """)
        layout.addWidget(self.tbl)
        self._yukle_yedekler()

        btn_row = QHBoxLayout()
        karsilastir_btn = qt_btn(self, tr("btn_versiyon_karsilastir"), self._versiyon_karsilastir, RENKLER["surface2"])
        bulut_btn = qt_btn(self, tr("btn_buluta_yukle"), self._buluta_yukle, RENKLER["surface2"])

        yedek_al_btn = qt_btn(self, tr("btn_yedek_al"),
                               self._manuel_yedek, RENKLER["accent"])
        geri_yukle_btn = qt_btn(self, tr("btn_geri_yukle"),
                                 self._geri_yukle, RENKLER["accent2"])
        kapat_btn      = qt_btn(self, tr("btn_kapat"), self.accept, RENKLER["surface2"])
        
        btn_row.addWidget(karsilastir_btn)
        btn_row.addWidget(bulut_btn)
        btn_row.addStretch()
        btn_row.addWidget(yedek_al_btn)
        btn_row.addWidget(geri_yukle_btn)
        btn_row.addWidget(kapat_btn)
        layout.addLayout(btn_row)

    def _yukle_yedekler(self):
        yedekler = self._ctrl.yedek_listesi() if self._ctrl else []
        self.tbl.setRowCount(len(yedekler))
        for ri, y in enumerate(yedekler):
            vals = [
                y.get("tarih", y["klasor"][:15]),
                y.get("etiket", ""),
                str(y.get("stok_sayisi", "")),
                str(y.get("parca_sayisi", "")),
                y.get("proje_ismi", ""),
            ]
            for ci, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.ItemDataRole.UserRole,
                           y.get("klasor_yolu", ""))
                self.tbl.setItem(ri, ci, it)

    def _manuel_yedek(self):
        ctrl = self._ctrl
        ad = ctrl.yedek_al("manuel") if ctrl else None
        if ad:
            QMessageBox.information(self, tr("msg_yedek_alindi"), tr("msg_yedek_alindi_mesaj", ad=ad))
            self._yukle_yedekler()
        else:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_yedek_alinamadi"))

    def _geri_yukle(self):
        secili = self.tbl.selectedItems()
        if not secili:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_yedek_sec"))
            return
        klasor_yolu = self.tbl.item(secili[0].row(), 0).data(
            Qt.ItemDataRole.UserRole)
        if not klasor_yolu:
            return
        if QMessageBox.question(self, tr("msg_onay"),
                tr("msg_geri_yukle_onay")
                ) != QMessageBox.StandardButton.Yes:
            return
        if self._ctrl:
            basarili, mesaj = self._ctrl.geri_yukle(klasor_yolu)
            if basarili:
                QMessageBox.information(self, tr("msg_geri_yuklendi"), mesaj)
                self.accept()
            else:
                QMessageBox.critical(self, tr("msg_hata"), mesaj)

    def _versiyon_karsilastir(self):
        secili = self.tbl.selectedItems()
        if not secili:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_karsilastir_sec"))
            return
            
        row = secili[0].row()
        yedek_stok_str = self.tbl.item(row, 2).text()
        yedek_parca_str = self.tbl.item(row, 3).text()
        yedek_tarih = self.tbl.item(row, 0).text()
        
        try:
            yedek_stok = int(yedek_stok_str)
            yedek_parca = int(yedek_parca_str)
        except ValueError:
            yedek_stok = 0
            yedek_parca = 0
            
        aktif_stok = len(self._app.data.get("stok", []))
        aktif_parca = len(self._app.data.get("parcalar", []))
        
        fark_stok = aktif_stok - yedek_stok
        fark_parca = aktif_parca - yedek_parca
        
        msg = f"Yedek Tarihi: {yedek_tarih}\n\n"
        msg += f"► Stok Kalemleri: {aktif_stok} (Aktif) vs {yedek_stok} (Yedek) -> "
        msg += f"{'+' if fark_stok>=0 else ''}{fark_stok}\n"
        
        msg += f"► Parça Kalemleri: {aktif_parca} (Aktif) vs {yedek_parca} (Yedek) -> "
        msg += f"{'+' if fark_parca>=0 else ''}{fark_parca}\n"
        
        QMessageBox.information(self, tr("msg_versiyon_karsilastirma"), msg)

    def _guncelle_drive_durum(self):
        bagli = _DriveGirisDlg._token_var()
        if bagli:
            self._lbl_drive.setText("☁ Drive: Bağlı ✓")
            self._lbl_drive.setStyleSheet("color: #4ade80;")
        else:
            self._lbl_drive.setText("☁ Drive: Bağlı Değil")
            self._lbl_drive.setStyleSheet(f"color: {RENKLER.get('accent2', '#f97316')};")

    def _drive_baglanti_dlg(self):
        dlg = _DriveGirisDlg(self)
        dlg.exec()
        self._guncelle_drive_durum()

    def _buluta_yukle(self):
        if not check_feature(self, self._app, "drive_sync"):
            return
        secili = self.tbl.selectedItems()
        if not secili:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_buluta_yukle_sec"))
            return

        klasor_yolu = self.tbl.item(secili[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        if not klasor_yolu:
            return

        # Bağlı değilse önce giriş yaptır
        if not _DriveGirisDlg._token_var():
            c = QMessageBox.question(
                self, "Google Drive Bağlantısı",
                "Buluta yüklemek için Google Drive hesabınızla bağlantı kurmanız gerekiyor.\n"
                "Şimdi Google ile giriş yapmak ister misiniz?"
            )
            if c != QMessageBox.StandardButton.Yes:
                return
            dlg = _DriveGirisDlg(self)
            dlg.exec()
            self._guncelle_drive_durum()
            if not _DriveGirisDlg._token_var():
                return  # Kullanıcı giriş yapmadı

        from backend.drive_sync import upload_backup
        ok, err = upload_backup(klasor_yolu)
        if ok:
            QMessageBox.information(self, tr("msg_basarili"), tr("msg_bulut_basarili"))
        else:
            QMessageBox.critical(self, tr("msg_hata"), err or tr("msg_bulut_hata"))


# ─────────────────────────────────────────────
#  PROJE YÖNETİMİ DİALOGU (V7)
# ─────────────────────────────────────────────
class _ProjelerDlg(QDialog):
    def __init__(self, parent, aktif_proje_dir: str):
        super().__init__(parent)
        self._aktif_dir        = aktif_proje_dir
        self.secilen_proje_dir: str | None = None   # "Aç" ile seçilen proje
        self.setWindowTitle(tr("dlg_proje_yonetimi"))
        self.setMinimumWidth(720)
        self.setMinimumHeight(460)
        self.setStyleSheet(f"background: {RENKLER['bg']};")
        self._build()

    def _build(self):
        import datetime

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 14)
        layout.setSpacing(10)

        # ── Başlık + proje sayısı rozeti
        hdr = QHBoxLayout()
        baslik = QLabel(tr("proje_yonetimi_baslik"))
        baslik.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        baslik.setStyleSheet(f"color: {RENKLER['text']};")
        hdr.addWidget(baslik)
        hdr.addStretch()
        self._sayac_lbl = QLabel("")
        self._sayac_lbl.setStyleSheet(f"""
            background: {RENKLER['surface2']};
            color: {RENKLER['accent2']};
            border: 1px solid {RENKLER['border']};
            border-radius: 10px;
            padding: 2px 12px;
            font-size: 9pt;
        """)
        hdr.addWidget(self._sayac_lbl)
        layout.addLayout(hdr)

        # ── Tablo
        cols = [tr("proje_tablo_ad"), tr("proje_tablo_stok"), tr("proje_tablo_parca"), tr("proje_tablo_guncelleme"), tr("proje_tablo_durum")]
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(len(cols))
        self.tbl.setHorizontalHeaderLabels(cols)
        self.tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hdr_v = self.tbl.horizontalHeader()
        hdr_v.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr_v.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr_v.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr_v.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr_v.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setStyleSheet(f"""
            QTableWidget {{
                background: {RENKLER['surface']};
                color: {RENKLER['text']};
                gridline-color: {RENKLER['border']};
                selection-background-color: {RENKLER['accent']};
                border: none;
            }}
            QHeaderView::section {{
                background: {RENKLER['header_bg']};
                color: {RENKLER['accent2']};
                padding: 6px 10px;
                border: none;
                font-weight: bold;
            }}
            QTableWidget::item {{ padding: 5px 8px; }}
        """)
        self.tbl.doubleClicked.connect(self._ac)
        self.tbl.itemSelectionChanged.connect(self._secim_degisti)
        layout.addWidget(self.tbl)

        # ── Durum çubuğu: seçili projenin klasör yolu
        self._yol_lbl = QLabel("")
        self._yol_lbl.setStyleSheet(
            f"color: {RENKLER['text2']}; font-size: 8pt; padding: 1px 2px;")
        self._yol_lbl.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self._yol_lbl)

        # ── Butonlar
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self._ac_btn  = qt_btn(self, "▶  " + tr("btn_proje_ac"),     self._ac,            RENKLER["success"])
        self._ad_btn  = qt_btn(self, tr("btn_yeniden_adlandir"),       self._yeniden_adlan, RENKLER["surface2"])
        self._sablon_btn = qt_btn(self, "📑  Şablon",                   self._sablon_yap,    RENKLER["surface2"])
        self._sil_btn = qt_btn(self, "✕  " + tr("btn_proje_sil")[2:],  self._sil,           RENKLER["danger"])
        yeni_btn      = qt_btn(self, tr("btn_yeni_proje"),              self._yeni,          RENKLER["accent"])
        sablon_yeni_btn = qt_btn(self, "📂  Şablondan Yeni",            self._sablondan_yeni, RENKLER["surface2"])
        kapat_btn     = qt_btn(self, tr("btn_kapat"),                   self.reject,         RENKLER["surface2"])
        # Başta seçim yok → eylem butonları pasif
        for b in (self._ac_btn, self._ad_btn, self._sablon_btn, self._sil_btn):
            b.setEnabled(False)
        btn_row.addWidget(yeni_btn)
        btn_row.addWidget(sablon_yeni_btn)
        btn_row.addWidget(self._ac_btn)
        btn_row.addWidget(self._ad_btn)
        btn_row.addWidget(self._sablon_btn)
        btn_row.addWidget(self._sil_btn)
        btn_row.addStretch()
        btn_row.addWidget(kapat_btn)
        layout.addLayout(btn_row)

        # Klavye kısayolları
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence(Qt.Key.Key_Return), self).activated.connect(self._ac)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self).activated.connect(self._sil)
        QShortcut(QKeySequence(Qt.Key.Key_F2),     self).activated.connect(self._yeniden_adlan)

        self._yukle_projeler()

    def _yukle_projeler(self):
        import datetime
        projeler = proje_listesi()
        # Aktif proje en üste, geri kalanlar ada göre sıralı
        projeler.sort(key=lambda p: (
            0 if p["klasor_yolu"] == self._aktif_dir else 1,
            p["ad"].lower()
        ))

        self.tbl.setRowCount(len(projeler))
        aktif_row = None
        for ri, p in enumerate(projeler):
            aktif = p["klasor_yolu"] == self._aktif_dir
            if aktif:
                aktif_row = ri

            # Son güncelleme: klasör mtime
            try:
                mtime = os.path.getmtime(p["klasor_yolu"])
                son_gunc = datetime.datetime.fromtimestamp(mtime).strftime("%d.%m.%Y  %H:%M")
            except Exception:
                son_gunc = "—"

            ad_item = QTableWidgetItem(p["ad"])
            if aktif:
                ad_item.setForeground(QColor(RENKLER["accent2"]))
                ad_item.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))

            durum_item = QTableWidgetItem(tr("proje_durum_aktif") if aktif else tr("proje_durum_normal"))
            if aktif:
                durum_item.setForeground(QColor(RENKLER["success"]))

            stok_item  = QTableWidgetItem(str(p["stok_sayisi"]))
            parca_item = QTableWidgetItem(str(p["parca_sayisi"]))
            gunc_item  = QTableWidgetItem(son_gunc)

            items = [ad_item, stok_item, parca_item, gunc_item, durum_item]
            for ci, it in enumerate(items):
                if ci > 0:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it.setData(Qt.ItemDataRole.UserRole, p["klasor_yolu"])
                it.setToolTip(p["klasor_yolu"])
                self.tbl.setItem(ri, ci, it)

        self._sayac_lbl.setText(f"  {len(projeler)} proje  ")

        # Aktif projeyi seç
        if aktif_row is not None:
            self.tbl.selectRow(aktif_row)

    def _secim_degisti(self):
        yol = self._secili_proje_yolu()
        has_sel = yol is not None
        self._ac_btn.setEnabled(has_sel)
        self._ad_btn.setEnabled(has_sel)
        self._sablon_btn.setEnabled(has_sel)
        # Sil: aktif proje veya son proje ise pasif
        self._sil_btn.setEnabled(
            has_sel and yol != self._aktif_dir and len(proje_listesi()) > 1
        )
        self._yol_lbl.setText(f"📁  {yol}" if yol else "")

    def _secili_proje_yolu(self) -> str | None:
        rows = self.tbl.selectedItems()
        if not rows:
            return None
        return self.tbl.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def _yeni(self):
        ana_pencere = self.parent()
        if not check_limit(self, ana_pencere, "max_proje", len(proje_listesi())):
            return
        isim, ok = self._sor_isim(tr("btn_yeni_proje"), tr("msg_yeni_proje_adi"))
        if not ok or not isim:
            return
        try:
            yeni_proje(isim)
            self._yukle_projeler()
        except Exception as e:
            QMessageBox.critical(self, tr("msg_hata"), str(e))

    def _ac(self):
        yol = self._secili_proje_yolu()
        if not yol:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_yedek_sec"))
            return
        self.secilen_proje_dir = yol
        self.accept()

    def _yeniden_adlan(self):
        yol = self._secili_proje_yolu()
        if not yol:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_proje_yeniden_adlandir"))
            return
        isim, ok = self._sor_isim(tr("msg_proje_yeniden_adlandir"), tr("msg_yeni_proje_adi"))
        if not ok or not isim:
            return
        try:
            yeni_yol = proje_yeniden_adlandir(yol, isim)
            if yol == self._aktif_dir:
                self._aktif_dir = yeni_yol
                self.secilen_proje_dir = yeni_yol
            self._yukle_projeler()
        except Exception as e:
            QMessageBox.critical(self, tr("msg_hata"), str(e))

    def _sil(self):
        yol = self._secili_proje_yolu()
        if not yol:
            return
        if yol == self._aktif_dir:
            QMessageBox.warning(self, tr("msg_uyari"), tr("msg_aktif_proje_silinemiyor"))
            return
        if len(proje_listesi()) <= 1:
            QMessageBox.warning(self, tr("msg_uyari"), "En az bir proje bulunmalıdır.")
            return
        ad = self.tbl.item(self.tbl.selectedItems()[0].row(), 0).text()
        if QMessageBox.question(
            self, tr("btn_proje_sil"),
            tr("msg_proje_sil_onay", ad=ad)
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            sil_proje(yol)
            self._yukle_projeler()
        except Exception as e:
            QMessageBox.critical(self, tr("msg_hata"), str(e))

    def _sablon_yap(self):
        yol = self._secili_proje_yolu()
        if not yol: return
        ad = self.tbl.item(self.tbl.selectedItems()[0].row(), 0).text()
        from backend.template_manager import TemplateManager
        yeni_ad, ok = self._sor_isim("Şablon Olarak Kaydet", "Şablon Adı:", ad)
        if ok and yeni_ad:
            if TemplateManager.save_as_template(yol, yeni_ad):
                QMessageBox.information(self, "Başarılı", f"'{yeni_ad}' şablonu kaydedildi.")
            else:
                QMessageBox.warning(self, "Hata", "Şablon kaydedilemedi!")

    def _sablondan_yeni(self):
        ana_pencere = self.parent()
        if hasattr(ana_pencere, "_license_result") and getattr(ana_pencere, "_license_result"):
            from frontend.dialogs.license_guard import check_limit
            if not check_limit(self, ana_pencere, "max_proje", len(proje_listesi())):
                return
        
        from backend.template_manager import TemplateManager
        sablons = TemplateManager.list_templates()
        if not sablons:
            QMessageBox.information(self, "Bilgi", "Kayıtlı hiçbir şablon bulunamadı.")
            return
        
        # Basit bir QInputDialog ile şablon listesi göster
        from PySide6.QtWidgets import QInputDialog
        liste = [s["ad"] for s in sablons]
        secilen, ok = QInputDialog.getItem(self, "Şablon Seç", "Yeni proje için şablon seçin:", liste, 0, False)
        if ok and secilen:
            yeni_ad, ok2 = self._sor_isim("Yeni Proje", "Yeni Proje Adı:", f"{secilen}_Kopya")
            if ok2 and yeni_ad:
                yeni_yol = TemplateManager.create_project_from_template(secilen, yeni_ad)
                if yeni_yol:
                    QMessageBox.information(self, "Başarılı", "Proje oluşturuldu.")
                    self._yukle_projeler()
                else:
                    QMessageBox.warning(self, "Hata", "Proje oluşturulamadı!")

    def _sor_isim(self, baslik: str, etiket: str, default_text: str = "") -> tuple[str, bool]:
        dlg = QDialog(self)
        dlg.setWindowTitle(baslik)
        dlg.setFixedWidth(380)
        dlg.setStyleSheet(f"background: {RENKLER['surface']};")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 18, 22, 14)
        lay.setSpacing(8)
        lbl = QLabel(etiket)
        lbl.setStyleSheet(f"color: {RENKLER['text']}; font-size: 10pt;")
        inp = QLineEdit(default_text)
        inp.setStyleSheet(f"""
            QLineEdit {{
                background: {RENKLER['surface2']}; color: {RENKLER['text']};
                border: 1px solid {RENKLER['border']}; border-radius: 4px;
                padding: 8px 10px; font-size: 10pt;
            }}
            QLineEdit:focus {{ border-color: {RENKLER['accent']}; }}
        """)
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        inp.returnPressed.connect(dlg.accept)   # Enter ile onayla
        lay.addWidget(lbl)
        lay.addWidget(inp)
        lay.addWidget(btns)
        inp.setFocus()
        ok = dlg.exec() == QDialog.DialogCode.Accepted
        return inp.text().strip(), ok


# ─────────────────────────────────────────────
#  GİRİŞ NOKTASI
# ─────────────────────────────────────────────
if __name__ == "__main__":
    # Ajan (MCP Server) modu kontrolü
    if "--agent" in sys.argv:
        from agent.server import mcp
        mcp.run()
        sys.exit(0)

    # Windows yüksek DPI — QApplication'dan ÖNCE çağrılmalı
    try:
        from PySide6.QtCore import Qt as QtCoreQt
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            QtCoreQt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)

    window = App()
    window.show()
    sys.exit(app.exec())
