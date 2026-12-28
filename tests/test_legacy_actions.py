import json
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from unittest.mock import patch

from legacy_actions import ACTIONS, BY_KEY, command_args
from ocr_cli import read_control, main


class IntegratedToolsTests(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(ACTIONS), 19)
        self.assertEqual(len(BY_KEY), len(ACTIONS))
        for action in ACTIONS:
            self.assertTrue((Path(__file__).resolve().parents[1] / "src" / action.script).is_file())

    def test_simulation(self):
        for action in ACTIONS:
            if action.mode == 'simulate':
                self.assertIn('--dry-run', command_args(action, '.'))
                self.assertNotIn('--dry-run', command_args(action, '.', simulation=False))
        self.assertNotIn('--aplicar', command_args(BY_KEY['undo'], '.'))
        self.assertIn('--aplicar', command_args(BY_KEY['undo'], '.', simulation=False))
        self.assertIn('--aplicar', command_args(BY_KEY['rename'], '.'))

    def test_parameters(self):
        self.assertEqual(command_args(BY_KEY['ask'], '.', question='--responder'), ['--','--responder'])
        self.assertEqual(command_args(BY_KEY['ask'], '.', question='teste', remote=True), ['--responder','--','teste'])
        with self.assertRaises(ValueError): command_args(BY_KEY['consolidate'], '.', staging='.')
        self.assertEqual(command_args(BY_KEY['ocr'], '.', control='control.json')[-2:], ['--controle','control.json'])

    def test_control(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'control.json'
            self.assertEqual(read_control(p), 'stop')
            for state in ('run','pause','stop'):
                p.write_text(json.dumps({'state':state}),encoding='utf8')
                self.assertEqual(read_control(p),state)
            self.assertEqual(read_control(None),'run')

    def test_existing_markdown_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d); (base/'MARKDOWN').mkdir()
            existing=base/'MARKDOWN'/'test.md';existing.write_text('original',encoding='utf8')
            (base/'_ocr_fila.json').write_text(json.dumps({'fila_en':['test.pdf']}),encoding='utf8')
            with patch('ocr_cli.core.fitz',object()),patch('ocr_cli.core.localizar_tesseract',return_value='fake'),patch('ocr_cli.core.converter_um_arquivo') as run:
                self.assertEqual(main([d]),0);run.assert_not_called()
            self.assertEqual(existing.read_text(encoding='utf8'),'original')


if __name__ == '__main__': unittest.main()
