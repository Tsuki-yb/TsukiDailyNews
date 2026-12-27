"""Test English-first display, Chinese disclosure and precise hit selection offline."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout
from card_view import Card
import card_senses
from sentence_view import Sentences
import word_card
from preferences import Preferences


class CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_disclosure(self):
        for visible in (True, False):
            dialog = QDialog()
            view = Card(dialog, {'know': '知道'}, 'know', visible, 'Example News', 12)
            QVBoxLayout(dialog).addWidget(view)
            view.display('know', None, 'We know the answer.', (3, 7), '我们知道答案。')
            dialog.show()
            self.app.processEvents()
            self.assertIn('aware', view.definition.text())
            self.assertEqual(view.meaning.isVisible(), visible)
            self.assertEqual(view.translation.isVisible(), visible)
            view.toggle.click()
            self.assertEqual(view.translation.isVisible(), not visible)
            self.assertNotIn('答案', view.context.toPlainText())
            dialog.close()

    def test_settings(self):
        prefs = Preferences(None, {})
        self.assertFalse(prefs.values['card_show_zh']())
        prefs.fields['card_show_zh'].setChecked(True)
        data = prefs.export_data()
        self.assertTrue(data['preferences']['card_show_zh'])
        prefs.fields['card_show_zh'].setChecked(False)
        prefs.import_data(data)
        self.assertTrue(prefs.values['card_show_zh']())
        prefs.close()

    def test_target(self):
        line = 'They ruled out any delay.'
        rows = [[0, 2, line, '他们排除了延期的可能。']]
        d = SimpleNamespace(rows=rows, sentences=Sentences(rows), d=Path('.'), v='example')
        hit = dict(full=line, index=1, base=0, cue=0, shown=5, phrase=False,
                   hints=[dict(start=1, end=4, text='ruled out any', zh='长串')])
        with patch.object(word_card.rt, 'config', return_value={}):
            self.assertEqual(word_card.lookup(d, hit)[1], 'ruled')
            hit.update(phrase=True, note=(3, '排除'))
            self.assertEqual(word_card.lookup(d, hit)[1], 'ruled out')


if __name__ == '__main__':
    unittest.main()
