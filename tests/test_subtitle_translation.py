"""Offline regression tests for keyed translation and resuming subtitle jobs."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class SubtitleTranslationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, DAILYNEWS_HOME=str(home)))
        import pipeline_v2 as pipeline
        self.pipeline = pipeline
        self.folder = home / 'day'
        self.folder.mkdir()
        self.article = dict(v='abcdef12345', source='Example', title='A test report')
        self.rows = [[index, index+1, f'Line {index}.'] for index in range(90)]
        pipeline.save(home / 'abcdef12345.json', [False, self.rows])
        self.enterContext(patch.multiple(pipeline, w=home, d=self.folder, cfg={'gloss_enabled': False}))
        self.enterContext(patch('segment.segment', return_value=self.rows))
        self.enterContext(patch.object(pipeline.contextual, 'guide', return_value={}))
        self.enterContext(patch.object(pipeline.contextual, 'review', side_effect=lambda module, article, rows, guide: rows))
        self.enterContext(patch.object(pipeline.tp, 'delay'))
        self.enterContext(patch.object(pipeline, 'log'))
        self.request = self.enterContext(patch.object(pipeline, 'ask', side_effect=self.translate))

    @staticmethod
    def translate(prompt, payload):
        return {key: '译文'+key for key in reversed(payload['target'])}

    def process(self):
        self.pipeline.process(self.article)
        saved = self.pipeline.read(self.folder / 'abcdef12345.json')
        self.assertEqual([row[3] for row in saved], ['译文'+str(index) for index in range(90)])

    def test_extra_context_is_never_cached_or_used_as_next_translation(self):
        def answer(prompt, payload):
            result = self.translate(prompt, payload)
            if '60' in result:
                for index in range(80, 84):
                    result[str(index)] = '仅作参考'
                return {'target': result}
            return result
        self.request.side_effect = answer
        self.process()
        self.assertEqual(self.request.call_count, 5)
        self.assertEqual(self.request.call_args.args[1]['previous_zh'], ['译文76','译文77','译文78','译文79'])
        path = next(self.pipeline.w.glob('*-60.zh.json'))
        self.assertEqual(list(self.pipeline.read(path)), list(map(str,range(60,80))))

    def test_repair_only_invalid_entries(self):
        def answer(prompt, payload):
            result = self.translate(prompt, payload)
            if '0' in result:
                del result['3']
                result.update({'2': None, '4': '   ', '5': []})
            elif '2' in result:
                result['0'] = '不得覆盖'
            return result
        self.request.side_effect = answer
        self.process()
        self.assertEqual(list(self.request.call_args_list[1].args[1]['target']), ['2','3','4','5'])
        self.assertEqual(self.request.call_count, 6)

    def test_bad_cache_is_read_once_and_replaced(self):
        self.process()
        (self.folder / 'abcdef12345.json').unlink()
        path = next(self.pipeline.w.glob('*-60.zh.json'))
        path.write_text('{',encoding='utf8')
        self.request.reset_mock()
        self.process()
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual(len(self.pipeline.read(path)), 20)

    def test_shifted_numbers_are_not_reassigned(self):
        def shifted(prompt, payload):
            return {str(index):'错位' for index in range(1,21)}
        self.request.side_effect = shifted
        with self.assertRaisesRegex(ValueError, '字幕'):
            self.pipeline.process(self.article)
        self.assertEqual(self.request.call_count, 4)
        self.assertFalse((self.folder / 'abcdef12345.json').exists())
        self.assertFalse(list(self.pipeline.w.glob('*.zh.json')))

    def test_empty_or_unparseable_responses_preserve_the_last_good_batch(self):
        def answer(prompt, payload):
            if '0' in payload['target']:
                return self.translate(prompt, payload)
            if self.request.call_count == 2:
                raise json.JSONDecodeError('invalid', '', 0)
            return None
        self.request.side_effect = answer
        with self.assertRaisesRegex(ValueError, '字幕'):
            self.pipeline.process(self.article)
        self.assertEqual(self.request.call_count, 5)
        self.assertEqual(len(list(self.pipeline.w.glob('*.zh.json'))), 1)
        self.assertFalse((self.folder / 'abcdef12345.json').exists())

    def test_api_budget_is_not_retried(self):
        self.request.side_effect = RuntimeError('已达到当日模型请求上限')
        with self.assertRaises(RuntimeError):
            self.pipeline.process(self.article)
        self.request.assert_called_once()

    def test_progress_explains_the_untranslated_range(self):
        progress = self.pipeline.tp
        error = progress.SubtitleTranslationError(61, 80, 3)
        with patch.object(progress, '_state', {}), patch.object(progress, 'update') as update:
            progress.failure(error)
            warning = update.call_args.kwargs['warning']
            self.assertIn('第 61 至 80 句', warning)
            self.assertIn('3 条译文', warning)
            self.assertNotIn('ValueError', warning)

    def test_network_retry_preserves_batch_without_repeating_denied_requests(self):
        requests = self.pipeline.requests
        def answer(prompt, payload):
            if self.request.call_count == 1:
                raise requests.Timeout()
            return self.translate(prompt, payload)
        self.request.side_effect = answer
        self.process()
        self.assertEqual(self.request.call_count, 6)
        self.request.reset_mock()
        response = requests.Response()
        response.status_code = 401
        self.request.side_effect = requests.HTTPError(response=response)
        with self.assertRaises(requests.HTTPError):
            self.pipeline.translate_batch(self.article, 0, {'0':'abc'}, self.folder/'uncached.json', {})
        self.request.assert_called_once()


if __name__ == '__main__':
    unittest.main()
