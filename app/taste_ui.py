"""Typography, palette and common controls for the Taste edition."""
from pathlib import Path
from PySide6.QtCore import Qt, QRect, QSize, QDate
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QComboBox, QTabBar, QTabWidget, QSplitter, QSplitterHandle, QStyledItemDelegate, QStyle

DAY = dict(paper='#faf9f5', ink='#21201e', dim='#605d57', line='#d9d6cd',
           accent='#d93821', red='#bc2e19', tint='#fbe4db', soft='#eeece6',
           field='#fffefa', faint='#aaa79e', track='#c4c1b8', green='#276454',
           rule='#21201e', action='#21201e', play_ink='#ffffff', video='#10100f')
NIGHT = dict(paper='#101722', ink='#e9e5da', dim='#abb7c6', line='#303d50',
             accent='#f0b56a', red='#f6c584', tint='#433428', soft='#222e40',
             field='#182231', faint='#8996a8', track='#586b82', green='#8fcbbb',
             rule='#6a7787', action='#e2bd88', play_ink='#171a20', video='#090e16')
ROMAN = 'Times New Roman'
SONG = 'Noto Serif SC'
SANS = 'Microsoft YaHei UI'


def light():
    app = QApplication.instance()
    return app is None or app.property('moonLight') is not False


def palette():
    return DAY if light() else NIGHT


def window_title():
    return '月见 · Taste    4.5.0' if light() else '月见 · Taste 夜刊    4.5.0'


def color(name):
    return QColor(palette()[name])


def face(size, bold=False, family=ROMAN):
    font = QFont(family)
    font.setFamilies([family, SONG, 'SimSun', SANS])
    font.setPixelSize(size)
    if bold:
        font.setWeight(QFont.Bold)
    return font


def heading(text, name='folio'):
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    return label


def theme(day):
    app = QApplication.instance()
    if app:
        app.setProperty('moonLight', day)
        pal = QPalette()
        for role, key in [('Window', 'paper'), ('Base', 'field'), ('Text', 'ink'),
                          ('Button', 'soft'), ('WindowText', 'ink'), ('ButtonText', 'ink'),
                          ('Highlight', 'tint'), ('HighlightedText', 'red'),
                          ('PlaceholderText', 'dim'), ('Link', 'red'), ('AlternateBase', 'soft'),
                          ('ToolTipBase', 'field'), ('ToolTipText', 'ink')]:
            pal.setColor(getattr(QPalette, role), color(key))
        app.setPalette(pal)
    return styles_for(day)


def styles_for(day):
    return STYLES % dict(DAY if day else NIGHT, assets=Path(__file__).resolve().parent.as_posix())


STYLES = """
QWidget {
    font: 14px 'Microsoft YaHei UI';
    background: %(paper)s; color: %(ink)s;
    selection-background-color: %(tint)s; selection-color: %(red)s;
}
QWidget:disabled {color: %(faint)s}
QLabel, QCheckBox, QRadioButton, QGroupBox, QScrollArea {background: transparent; border: none}
QLabel#muted, QLabel#dim, QLabel#caption {color: %(dim)s; font-size: 13px}
QLabel#lead {color: %(ink)s; font-size: 16px}
QLabel#folio, QLabel#sectionName, QLabel#title, QLabel#lookupTitle {
    font: bold 25px 'Noto Serif SC'; color: %(ink)s;
}
QLabel#brand, QLabel#big {font: bold 32px 'Noto Serif SC'}
QLabel#byline, QLabel#group, QLabel#error, QLabel#kicker, QLabel#time {
    color: %(red)s; font-weight: 600;
}
QLabel#group {padding-top: 6px}
QLabel#time, QLabel#duration {font: 14px 'Segoe UI'}
QLabel#duration {color: %(dim)s}
QLabel#kicker {font: bold 16px 'Segoe UI'; padding-right: 14px; border-right: 1px solid %(track)s}
QFrame#rail {border: none; border-bottom: 2px solid %(rule)s}
QToolButton#route {
    border: 0; border-bottom: 3px solid transparent; font: 16px 'Microsoft YaHei UI';
    padding: 2px 5px 0; color: %(ink)s; background: transparent;
}
QToolButton#route:checked {border-color: %(accent)s; color: %(red)s; font-weight: bold}
QToolButton#route:focus {border-top: 1px solid %(accent)s}
QToolButton#route:hover {background: %(soft)s; color: %(red)s}
QPushButton, QComboBox, QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit {
    background: %(field)s; color: %(ink)s; border: 1px solid %(line)s;
    border-radius: 4px; padding: 6px 10px;
}
QComboBox {padding-right: 22px}
QComboBox::drop-down {width: 23px; border: none}
QComboBox::down-arrow, QAbstractSpinBox::down-arrow {
    image: url("%(assets)s/taste-down.svg"); width: 10px; height: 7px;
}
QAbstractSpinBox::up-arrow {
    image: url("%(assets)s/taste-up.svg"); width: 10px; height: 7px;
}
QAbstractSpinBox {padding-right: 21px}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    subcontrol-origin: border; width: 24px; background: %(soft)s; border: none;
}
QAbstractSpinBox::up-button {subcontrol-position: top right}
QAbstractSpinBox::down-button {subcontrol-position: bottom right}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {background: %(tint)s}
QPushButton {font-weight: 500}
QPushButton#plain, QPushButton#minor, QPushButton#iconOnly, QPushButton#brief,
QWidget#transport QPushButton, QWidget#transport QComboBox {
    background: transparent; border: 1px solid transparent; padding: 6px 9px;
}
QWidget#transport QComboBox {padding: 4px 4px 4px 3px; font-weight: 600}
QWidget#transport QPushButton, QPushButton#iconOnly {padding: 0}
QPushButton#lookup {background: %(soft)s; border: 1px solid transparent; padding: 7px 12px; text-align: left; color: %(dim)s}
QPushButton:hover, QComboBox:hover, QPushButton#plain:hover, QPushButton#minor:hover,
QPushButton#brief:hover, QPushButton#iconOnly:hover, QWidget#transport QPushButton:hover,
QWidget#transport QComboBox:hover, QPushButton#soft {
    background: %(soft)s; color: %(ink)s; border-color: %(track)s;
}
QPushButton:pressed, QPushButton:checked, QWidget#transport QPushButton:checked,
QPushButton#plain:checked, QPushButton#lookup:hover {background: %(tint)s; color: %(red)s; border-color: %(tint)s}
QPushButton#primary, QPushButton#collect, QPushButton#go, QPushButton#action {
    border: 1px solid %(action)s; background: %(action)s; color: %(paper)s; font-weight: bold; padding: 7px 15px;
}
QPushButton#collect {padding: 7px 22px 7px 12px}
QPushButton#primary:hover, QPushButton#collect:hover, QPushButton#go:hover, QPushButton#action:hover {
    background: %(red)s; color: %(paper)s; border-color: %(red)s;
}
QWidget#transport QPushButton#round {background: %(accent)s; border: 0; border-radius: 25px}
QWidget#transport QPushButton#round:hover {background: %(red)s}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#action:disabled,
QPushButton#go:disabled, QPushButton#brief:disabled {
    color: %(faint)s; border-color: transparent; background: %(soft)s;
}
QPushButton#iconOnly:disabled {background: transparent}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus,
QPushButton:focus, QPushButton#plain:focus, QPushButton#lookup:focus, QPushButton#primary:focus,
QPushButton#collect:focus, QPushButton#iconOnly:focus, QWidget#transport QPushButton:focus {
    border-color: %(accent)s;
}
QTextBrowser {background: %(paper)s; border: 0; padding: 6px 8px; font-size: 15px}
QTextBrowser#article {padding: 0 12px 0 0}
QWidget#sheet {background: %(paper)s; border-top: 1px solid %(rule)s; border-left: 1px solid %(line)s}
QListWidget#wordIndex {border-top: 1px solid %(rule)s}
QListWidget#wordIndex::item {padding: 11px 8px}
QLabel#emptyTitle {font: bold 30px 'Noto Serif SC'}
QLabel#big {font: bold 37px 'Times New Roman'}
QLabel#example {color: %(dim)s}
QLabel#byline {padding: 0 0 10px; border-bottom: 1px solid %(line)s}
QLabel#mast {font: bold 26px 'Noto Serif SC'; padding: 0 0 10px; border-bottom: 2px solid %(rule)s}
QLabel#deck {font: bold 21px 'Noto Serif SC'}
QLabel#progressName {font: bold 16px 'Microsoft YaHei UI'}
QWidget#sample {border: 1px solid %(line)s}
QWidget#sample QWidget {background: transparent}
QTableWidget#library {border-top: 1px solid %(rule)s}
QTableWidget#library::item {padding: 6px 9px}
QSplitter::handle {background: %(line)s; width: 1px}
QSplitter::handle:hover {background: %(accent)s}
QListWidget, QTableWidget, QTableView {
    background: %(paper)s; alternate-background-color: %(field)s; outline: 0;
    border: none; gridline-color: %(line)s; selection-background-color: %(tint)s; selection-color: %(red)s;
}
QListWidget::item, QTableWidget::item {border: 0; border-bottom: 1px solid %(line)s; padding: 7px 9px}
QListWidget::item:hover, QTableWidget::item:hover {background: %(soft)s}
QListWidget::item:selected, QTableWidget::item:selected {background: %(tint)s; color: %(red)s}
QListWidget::item:focus, QTableWidget::item:focus {border-bottom: 1px solid %(accent)s}
QHeaderView::section {background: %(soft)s; color: %(dim)s; font-weight: 600; padding: 8px 9px; border: none; border-bottom: 1px solid %(line)s}
QTableCornerButton::section {background: %(soft)s; border: 0}
QTabWidget::pane {background: %(paper)s; border: 0; border-top: 1px solid %(rule)s}
QTabWidget#studyTabs::pane {border: none}
QTabBar::tab {background: transparent; border: 0; border-bottom: 2px solid transparent; color: %(dim)s; padding: 11px 16px}
QTabBar::tab:selected {border-color: %(accent)s; color: %(red)s; font-weight: bold}
QTabBar::tab:hover {color: %(red)s; background: %(soft)s}
QComboBox QAbstractItemView, QMenu {background: %(field)s; border: 1px solid %(line)s; padding: 4px; outline: 0}
QMenu::item {padding: 8px 20px}
QMenu::item:selected {background: %(tint)s; color: %(red)s}
QMenu::separator {height: 1px; background: %(line)s; margin: 4px}
QToolTip {background: %(field)s; color: %(ink)s; border: 1px solid %(track)s; padding: 6px}
QScrollBar:vertical {background: transparent; width: 7px; border: none}
QScrollBar:horizontal {background: transparent; height: 7px; border: none}
QScrollBar::handle {background: %(track)s; min-height: 28px; min-width: 28px; border-radius: 3px}
QScrollBar::handle:hover {background: %(dim)s}
QScrollBar::add-line, QScrollBar::sub-line {height: 0; width: 0}
QScrollBar::add-page, QScrollBar::sub-page {background: transparent}
QSlider::groove:horizontal {height: 4px; border-radius: 2px; background: %(line)s}
QSlider::sub-page:horizontal {background: %(ink)s; border-radius: 2px}
QSlider::handle:horizontal {width: 10px; margin: -3px 0; border-radius: 5px; background: %(ink)s}
QSlider::handle:horizontal:hover {background: %(accent)s}
QProgressBar {border: 0; background: %(soft)s; text-align: center}
QProgressBar::chunk {background: %(accent)s}
QListWidget#nav {border-right: 1px solid %(line)s; padding-right: 12px}
QListWidget#nav::item {padding: 14px 6px; font-size: 15px}
QListWidget#nav::item:selected {color: %(red)s; font-weight: bold; background: transparent; border-color: %(accent)s}
QListWidget#feeds {background: %(field)s; border: 1px solid %(line)s}
QCheckBox, QRadioButton {spacing: 7px}
QListWidget#feeds::indicator, QCheckBox::indicator {width: 14px; height: 14px; border: 1px solid %(faint)s; background: %(field)s; border-radius: 3px}
QListWidget#feeds::indicator:checked, QCheckBox::indicator:checked {background: %(accent)s; border: 3px solid %(tint)s; width: 10px; height: 10px}
QListWidget#feeds::indicator:hover, QCheckBox::indicator:hover {border-color: %(red)s}
"""


class EditionDate(QComboBox):
    """Keep ISO values intact for switching library days."""
    def paintEvent(self, event):
        date = QDate.fromString(self.currentText(), 'yyyy-MM-dd')
        stamp = (date.toString('yyyy年M月d日') + '  周' + '一二三四五六日'[date.dayOfWeek()-1]
                 if date.isValid() else '暂无收录')
        p = QPainter(self)
        if self.hasFocus() or self.underMouse():
            p.fillRect(self.rect(), color('soft'))
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(color('dim'), 1.2))
        p.translate(3, self.height()//2)
        p.drawRoundedRect(0, -6, 14, 13, 2, 2)
        p.drawLine(0, -2, 14, -2)
        for x in (4, 10):
            p.drawLine(x, -8, x, -4)
        p.drawText(QRect(23, -14, self.width()-25, 28), Qt.AlignVCenter, stamp)
        p.end()


class Sections(QTabBar):
    def tabSizeHint(self, index):
        return QSize(158 if index == 0 else 50, 49)

    def minimumTabSizeHint(self, index):
        return QSize(110 if index == 0 else 48, 49)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(color('rule'))
        p.drawLine(0, self.height()-1, self.width(), self.height()-1)
        for i in range(self.count()):
            r = self.tabRect(i)
            active = i == self.currentIndex()
            hot = self.underMouse() and r.contains(self.mapFromGlobal(self.cursor().pos()))
            if active and i or hot or active and self.hasFocus():
                p.fillRect(r.left(), r.bottom()-2, r.width(), 3, color('accent'))
            p.setFont(face(25 if self.width() > 340 else 22, True, SONG) if not i else face(15, active, SANS))
            p.setPen(color('red' if hot or active and i else 'ink' if not i else 'dim'))
            p.drawText(r.adjusted(0, 0 if not i else 4, 0, -6),
                       Qt.AlignVCenter | (Qt.AlignLeft if not i else Qt.AlignHCenter),
                       self.tabText(i))
        p.end()


class StudyTabs(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setTabBar(Sections(self))
        self.setDocumentMode(True)
        self.tabBar().setExpanding(True)
        self.tabBar().setDrawBase(False)
        self.setUsesScrollButtons(False)
        self.setMinimumWidth(292)


class Clock(QLabel):
    def __init__(self):
        super().__init__('00:00')
        self.setObjectName('duration')
        self.elapsed = heading('00:00', 'time')

    def setText(self, stamp):
        current, _, total = stamp.partition(' / ')
        self.elapsed.setText(current)
        super().setText(total)


class ColumnRule(QSplitterHandle):
    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.width()//2, 0, 1, self.height(), color('accent' if self.underMouse() else 'line'))
        p.end()


class Columns(QSplitter):
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setChildrenCollapsible(False)

    def createHandle(self):
        return ColumnRule(self.orientation(), self)


def caption_ink(style, key, overlay=False):
    """Follow the theme for stock colors, leaving individual user overrides intact."""
    from sentence_view import DEFAULTS
    value = style.get(key, DEFAULTS[key])
    if value.lower() != DEFAULTS[key].lower():
        return value
    if overlay:
        if key in ('en_color', 'zh_color'):
            return '#fffdf6'
        if not light():
            return '#ffda9e' if key.startswith('alt') else '#ffca82'
        return '#ffb39a' if key.startswith('alt') else '#ff987f'
    return palette()[{'en_color': 'ink', 'zh_color': 'dim', 'alt_color': 'ink'}.get(key, 'red')]


class Vocabulary(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(125, 72)

    def paint(self, p, option, index):
        term, _, meaning = (index.data() or '').partition('\n')
        p.save()
        try:
            r = option.rect
            p.setClipRect(r)
            current = option.state & QStyle.State_Selected
            if current or option.state & QStyle.State_MouseOver:
                p.fillRect(r, color('tint' if current else 'soft'))
            p.fillRect(r.x(), r.bottom(), r.width(), 1, color('line'))
            for value, y, f, key in [(term, 7, face(21, True), 'red' if current else 'ink'),
                                     (meaning, 36, face(14, False, SANS), 'dim')]:
                p.setFont(f)
                p.setPen(color(key))
                width = r.width()-18
                p.drawText(QRect(r.x()+8, r.y()+y, width, 26), Qt.AlignVCenter,
                           p.fontMetrics().elidedText(value, Qt.ElideRight, width))
        finally:
            p.restore()


def draw_intro(p, rect, text, hint):
    """Use the article's existing guide when the video has not been cached."""
    p.save()
    p.fillRect(rect, color('soft'))
    gap = max(20, rect.width()//14)
    area = rect.adjusted(gap, 0, -gap, 0)
    flags = Qt.TextWordWrap | Qt.TextWrapAnywhere
    text = ' '.join(text.split())[:700]
    for px in range(min(26, max(18, rect.width()//36)), 13, -1):
        p.setFont(face(px, False, SONG))
        fm = p.fontMetrics()
        h = fm.boundingRect(area, flags, text).height()
        if h <= rect.height()-92:
            break
    if h > rect.height()-92:
        lines = max(1, (rect.height()-92)//fm.height())
        text = fm.elidedText(text, Qt.ElideRight, max(1, area.width()-px*2)*lines)
        h = min(rect.height()-80, fm.boundingRect(area, flags, text).height())
    top = (rect.height()-h)//2+18
    p.setPen(color('ink'))
    p.drawText(QRect(gap, top, area.width(), h), flags, text)
    p.setFont(face(14, True, SANS))
    p.setPen(color('red'))
    p.drawText(QRect(gap, top-45, area.width(), 24), Qt.AlignVCenter, '新闻简介')
    p.setPen(color('dim'))
    p.drawText(QRect(gap, top-45, area.width(), 24), Qt.AlignRight | Qt.AlignVCenter, hint)
    p.fillRect(gap, top-13, area.width(), 1, color('track'))
    p.restore()
