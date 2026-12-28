"""Exercise the regular launcher and fixed day/night shortcuts offline."""
import os
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import QEvent, QEventLoop, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication


def verify(home):
    os.environ.update(QT_QPA_PLATFORM='offscreen', DAILYNEWS_HOME=str(home))
    sys.argv = ['test', '--smoke']
    import portable_runtime as runtime
    import ledger
    import hub
    import taste_ui
    from desktop_v2 import Desk, STYLE
    for name in runtime.store.ROOTS:
        Path(runtime.config()[name]).mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setStyle('Fusion')
    app.setStyleSheet(hub.theme_style(STYLE))
    assert taste_ui.light()
    for filename in ('taste-up.svg', 'taste-down.svg'):
        assert (runtime.APP / filename).is_file()
    window = Desk()
    window.resize(1040, 670)
    window.show()
    app.processEvents()
    try:
        center = window.theme_switch.mapTo(window, window.theme_switch.rect().center())
        assert window.childAt(center) is window.theme_switch
        window.theme_switch.click()
        assert not taste_ui.light() and ledger.pref('theme') == 'dark'
        assert '夜刊' in window.windowTitle()
        for event in (QEvent.KeyPress, QEvent.KeyRelease):
            app.sendEvent(window, QKeyEvent(event, Qt.Key_L, Qt.ControlModifier | Qt.ShiftModifier))
        loop = QEventLoop()
        QTimer.singleShot(250, loop.quit)
        loop.exec()
        assert taste_ui.light() and ledger.pref('theme') == 'light'
        for preset, saved in [('dark', 'light'), ('light', 'dark')]:
            ledger.setpref('theme', saved)
            app.setProperty('tastePreset', preset)
            app.setStyleSheet(hub.theme_style(STYLE))
            assert taste_ui.light() == (preset == 'light')
            window.theme_switch.click()
            assert app.property('tastePreset') == saved
            window.theme_switch.click()
            assert ledger.pref('theme') == saved
            assert ('夜刊' in window.windowTitle()) == (preset == 'dark')
    finally:
        window.close()
        app.processEvents()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
