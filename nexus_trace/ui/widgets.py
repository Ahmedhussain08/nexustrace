"""Custom painted widgets: KPI card, live line chart, stacked bars, top-process bars, toast, bar delegate."""
from __future__ import annotations
from collections import deque

from PySide6.QtCore import QLineF, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QLabel, QStyledItemDelegate, QVBoxLayout, QWidget)

from . import theme as T


def card(title: str, body: QWidget) -> QFrame:
    f = QFrame(); f.setObjectName("card")
    lay = QVBoxLayout(f); lay.setContentsMargins(16, 14, 16, 14); lay.setSpacing(8)
    t = QLabel(title.upper()); t.setObjectName("cardTitle")
    lay.addWidget(t); lay.addWidget(body, 1)
    return f


class KpiCard(QFrame):
    def __init__(self, title: str, color: str):
        super().__init__()
        self.setObjectName("card"); self.color = color
        self.setStyleSheet(f"QFrame#card {{ border-left: 4px solid {color}; }}")
        lay = QVBoxLayout(self); lay.setContentsMargins(16, 12, 16, 12); lay.setSpacing(2)
        self.title = QLabel(title); self.title.setObjectName("cardTitle")
        self.value = QLabel("-"); self.sub = QLabel("")
        self.sub.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        self._color(color)
        lay.addWidget(self.title); lay.addWidget(self.value); lay.addWidget(self.sub)

    def _color(self, c):
        self.value.setStyleSheet(f"color:{c}; font-size:28px; font-weight:700;")

    def set(self, value, sub=None, color=None):
        self.value.setText(str(value))
        if sub is not None:
            self.sub.setText(sub)
        if color:
            self._color(color)
            self.setStyleSheet(f"QFrame#card {{ border-left: 4px solid {color}; }}")


class LineChart(QWidget):
    def __init__(self, series, maxlen=90):
        super().__init__()
        self.series, self.maxlen = series, maxlen
        self.data = [deque(maxlen=maxlen) for _ in series]
        self.setMinimumHeight(170)

    def push(self, values):
        for d, v in zip(self.data, values):
            d.append(v)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        l, t, r, b = 34, 28, 8, 8
        pw, ph = w - l - r, h - t - b
        f = p.font(); f.setPointSize(8); p.setFont(f)
        for v in (0, 25, 50, 75, 100):
            y = t + ph - ph * v / 100
            p.setPen(QPen(QColor(T.BORDER), 1, Qt.DotLine)); p.drawLine(QLineF(l, y, l + pw, y))
            p.setPen(QColor(T.MUTED)); p.drawText(QRectF(0, y - 8, l - 6, 16), Qt.AlignRight | Qt.AlignVCenter, str(v))
        step = pw / max(self.maxlen - 1, 1)
        for (name, color), d in zip(self.series, self.data):
            n = len(d)
            if n < 2:
                continue
            pts = [QPointF(l + pw - (n - 1 - i) * step, t + ph - ph * min(max(v, 0), 100) / 100) for i, v in enumerate(d)]
            path = QPainterPath(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            area = QPainterPath(path)
            area.lineTo(pts[-1].x(), t + ph); area.lineTo(pts[0].x(), t + ph); area.closeSubpath()
            g = QLinearGradient(0, t, 0, t + ph)
            c1, c2 = QColor(color), QColor(color); c1.setAlpha(95); c2.setAlpha(0)
            g.setColorAt(0, c1); g.setColorAt(1, c2)
            p.fillPath(area, QBrush(g))
            p.setPen(QPen(QColor(color), 2)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        x = l
        for (name, color), d in zip(self.series, self.data):
            cur = f"{d[-1]:.0f}%" if d else "-"
            p.setBrush(QColor(color)); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(x + 4, 14), 4, 4)
            p.setPen(QColor(T.TEXT)); p.drawText(QRectF(x + 14, 4, 120, 20), Qt.AlignVCenter | Qt.AlignLeft, f"{name}  {cur}")
            x += 120


class StackedBars(QWidget):
    """cats: [(key, label, color)]; rows: list (oldest -> newest) of {key: count}."""
    def __init__(self, cats):
        super().__init__()
        self.cats, self.rows = cats, []
        self.setMinimumHeight(150)

    def set_rows(self, rows):
        self.rows = rows; self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        l, t, r, b = 8, 28, 8, 18
        pw, ph = w - l - r, h - t - b
        f = p.font(); f.setPointSize(8); p.setFont(f)
        n = max(len(self.rows), 1)
        bw = pw / n
        maxv = max([sum(r.values()) for r in self.rows] + [1])
        p.setPen(QPen(QColor(T.BORDER), 1)); p.drawLine(QLineF(l, t + ph, l + pw, t + ph))
        for i, row in enumerate(self.rows):
            y = t + ph
            for key, _lbl, color in self.cats:
                hh = ph * row.get(key, 0) / maxv
                if hh > 0:
                    p.fillRect(QRectF(l + i * bw + 1.5, y - hh, max(bw - 3, 1), hh), QColor(color)); y -= hh
        x = l
        for key, label, color in self.cats:
            p.setBrush(QColor(color)); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(x + 4, 12), 4, 4)
            p.setPen(QColor(T.TEXT)); p.drawText(QRectF(x + 14, 3, 120, 18), Qt.AlignVCenter | Qt.AlignLeft, label); x += 120
        p.setPen(QColor(T.MUTED))
        p.drawText(QRectF(l, h - 16, 120, 14), Qt.AlignLeft, f"{len(self.rows)} min ago")
        p.drawText(QRectF(w - 128, h - 16, 120, 14), Qt.AlignRight, "now")


class TopBars(QWidget):
    def __init__(self, n=5):
        super().__init__()
        self.n, self.rows = n, []
        self.setMinimumHeight(n * 30 + 6)

    def set_rows(self, rows):
        self.rows = rows[: self.n]; self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        rh = max(self.height() / self.n, 24)
        for i, (name, cpu, mem) in enumerate(self.rows):
            y = i * rh
            p.setPen(QColor(T.TEXT)); p.drawText(QRectF(0, y, self.width() * 0.34, rh), Qt.AlignVCenter | Qt.AlignLeft, name[:16])
            x0, bw = self.width() * 0.36, self.width() * 0.46
            p.setPen(Qt.NoPen); p.setBrush(QColor(T.BORDER)); p.drawRoundedRect(QRectF(x0, y + rh / 2 - 5, bw, 10), 5, 5)
            col = T.RED if cpu > 70 else T.AMBER if cpu > 30 else T.CYAN
            p.setBrush(QColor(col)); p.drawRoundedRect(QRectF(x0, y + rh / 2 - 5, max(bw * min(cpu, 100) / 100, 6), 10), 5, 5)
            p.setPen(QColor(T.MUTED)); p.drawText(QRectF(x0 + bw + 6, y, self.width() - x0 - bw - 6, rh), Qt.AlignVCenter | Qt.AlignRight, f"{cpu:.0f}%")


class BarDelegate(QStyledItemDelegate):
    """Draws a numeric cell as a coloured progress bar."""
    def __init__(self, parent=None, maxv=100.0):
        super().__init__(parent)
        self.maxv = maxv

    def paint(self, p, opt, idx):
        try:
            v = float(idx.data(Qt.DisplayRole))
        except (TypeError, ValueError):
            return super().paint(p, opt, idx)
        p.save(); p.setRenderHint(QPainter.Antialiasing)
        bg = idx.data(Qt.BackgroundRole)
        if bg is not None:
            p.fillRect(opt.rect, bg)
        r = QRectF(opt.rect.adjusted(6, 7, -6, -7))
        p.setPen(Qt.NoPen); p.setBrush(QColor(T.BORDER)); p.drawRoundedRect(r, 5, 5)
        frac = min(v / self.maxv, 1.0)
        if frac > 0:
            rr = QRectF(r); rr.setWidth(max(8.0, r.width() * frac))
            p.setBrush(QColor(T.RED if frac > .7 else T.AMBER if frac > .3 else T.CYAN)); p.drawRoundedRect(rr, 5, 5)
        p.setPen(QColor(T.TEXT)); p.drawText(r.adjusted(8, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, f"{v:.1f}")
        p.restore()


class Toast(QLabel):
    """Slide-in style notification shown in the top right corner."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setWordWrap(True); self.setFixedWidth(360); self.hide()
        self.fx = QGraphicsOpacityEffect(self); self.setGraphicsEffect(self.fx)
        self.anim = QPropertyAnimation(self.fx, b"opacity", self); self.anim.setDuration(350)
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self._fade_out)

    def pop(self, text, color):
        self.setStyleSheet(f"background:{T.PANEL2}; color:{T.TEXT}; border:1px solid {color}; border-left:5px solid {color};"
                           f"border-radius:10px; padding:12px 16px; font-size:13px;")
        self.setText(text); self.adjustSize()
        self.move(self.parent().width() - self.width() - 24, self.parent().height() - self.height() - 24)
        self.raise_(); self.show()
        self.anim.stop(); self.anim.setStartValue(0.0); self.anim.setEndValue(1.0); self.anim.start()
        self.timer.start(5000)

    def _fade_out(self):
        self.anim.stop(); self.anim.setStartValue(1.0); self.anim.setEndValue(0.0)
        self.anim.finished.connect(self._hide_once); self.anim.start()

    def _hide_once(self):
        try:
            self.anim.finished.disconnect(self._hide_once)
        except (RuntimeError, TypeError):
            pass
        self.hide()
