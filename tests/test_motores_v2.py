"""Testes da infraestrutura v2 (sem modelos de IA nem acesso à internet)."""
import json
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from unittest.mock import patch
from motores import source_files, publish, read_results, result_dir, sha256
from motor_worker import run, safe_extract
import zipfile


class TestV2(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.source = self.base / 'Acervo' / 'Artigo.pdf'
        self.source.parent.mkdir()
        self.source.write_bytes(b'%PDF-test-original')
        self.job = {'base': str(self.base), 'files': [str(self.source)], 'engine': 'docling', 'options': {'ocr':True,'language':'por+eng'}}

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def fake_converter(source, folder):
        (folder/'imagens').mkdir()
        (folder/'imagens'/'figura.png').write_bytes(b'test')
        md=folder/'documento.md'
        md.write_text('# Título\n\n![Figura](imagens/figura.png)',encoding='utf-8')
        return md,[],4

    def execute(self, job=None, converter=None):
        with patch('motor_worker.make_converter',return_value=converter or self.fake_converter), patch('motor_worker.importlib.metadata.version',return_value='test'), patch('motor_worker.emit'):
            return run(job or self.job)

    def test_scan_excludes_generated_subtrees(self):
        for name in ('relatorios','MARKDOWN','_APAGAR','.runtime'):
            p=self.base/name;p.mkdir();(p/'ignore.pdf').write_bytes(b'ignore')
        self.assertEqual(source_files(self.base),[self.source])
        self.assertEqual(source_files(self.base,False),[])

    def test_distinct_engines_and_idempotence(self):
        for engine in ('docling','mineru','pymupdf4llm'):
            self.assertFalse(self.execute({**self.job,'engine':engine}))
        records=read_results(self.base)
        self.assertEqual(len(records),3)
        self.assertEqual(len({r['path'] for r in records}),3)
        self.assertEqual(self.source.read_bytes(),b'%PDF-test-original')
        self.assertFalse(self.execute(converter=lambda *_:self.fail('Não deveria reconverter')))
        self.assertEqual(len(read_results(self.base)),3)

    def test_publish_preserves_original_and_existing_markdown(self):
        self.assertFalse(self.execute({**self.job,'auto_publish':True}))
        rec=read_results(self.base)[0]
        dest=self.base/'MARKDOWN'/'Acervo'/'Artigo.md'
        self.assertTrue(dest.is_file())
        self.assertIn('relatorios/conversoes_v2',dest.read_text(encoding='utf-8'))
        dest.write_text('edição manual',encoding='utf-8')
        with self.assertRaises(FileExistsError):publish(self.base,rec)
        self.assertEqual(dest.read_text(encoding='utf-8'),'edição manual')
        self.source.write_bytes(b'new')
        with self.assertRaises(ValueError):publish(self.base,rec)

    def test_partial_no_publish(self):
        def partial(src,folder):
            md,_,pages=self.fake_converter(src,folder)
            return md,['Página ausente'],pages
        self.assertFalse(self.execute({**self.job,'auto_publish':True},partial))
        self.assertEqual(read_results(self.base)[0]['status'],'Revisar')
        self.assertFalse((self.base/'MARKDOWN').exists())

    def test_failure_does_not_publish(self):
        def fail(src,folder):raise RuntimeError('Falha simulada')
        self.assertTrue(self.execute(converter=fail))
        self.assertEqual(read_results(self.base),[])
        self.assertFalse((self.base/'MARKDOWN').exists())

    def test_zip_rejects_traversal(self):
        z=self.base/'test.zip';target=self.base/'extract';target.mkdir()
        with zipfile.ZipFile(z,'w') as f:f.writestr('../escape.txt','blocked')
        with self.assertRaises(ValueError):safe_extract(z,target)
        self.assertFalse((self.base/'escape.txt').exists())

if __name__=='__main__':unittest.main()
