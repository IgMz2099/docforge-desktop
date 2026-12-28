"""Worker executado no ambiente isolado do motor selecionado."""
from __future__ import annotations
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from motores import ENGINE_DISTRIBUTIONS, emit, result_dir, sha256, write_json, publish


def safe_extract(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            path = (destination / member.filename).resolve()
            if not path.is_relative_to(destination.resolve()):
                raise ValueError('Arquivo ZIP contém caminho inválido')
        z.extractall(destination)


def make_converter(engine, options):
    if engine == 'pymupdf4llm':
        import pymupdf
        # 4LLM foi incorporado ao PyMuPDF 2.x; API nativa da versão atual.
        def convert(source, folder):
            tessdata = Path(r'C:\DevWorkspace\Tesseract-OCR\tessdata')
            if tessdata.is_dir():
                os.environ.setdefault('TESSDATA_PREFIX', str(tessdata))
            (folder/'imagens').mkdir()
            with pymupdf.open(str(source)) as doc:
                expected_pages = doc.page_count
                chunks = doc.to_markdown(page_chunks=True, write_images=True, image_path='imagens',
                                         use_ocr=options['ocr'], ocr_language=options['language'], ocr_dpi=200)
            contents = []
            blank = []
            for i, page in enumerate(chunks, 1):
                text = page.get('text','').strip()
                if not text:
                    blank.append(i)
                contents.append(f'<!-- Página {i} -->\n\n{text}')
            if not contents or len(blank) == len(contents):
                raise RuntimeError('Nenhuma página produziu texto; tente Docling ou MinerU.')
            (folder/'documento.md').write_text('\n\n'.join(contents), encoding='utf-8')
            write_json(folder/'paginas.json', chunks)
            warnings = [f'Páginas sem texto: {blank}'] if blank else []
            if len(chunks) != expected_pages:
                warnings.append(f'Cobertura: {len(chunks)} de {expected_pages} páginas')
            return folder/'documento.md', warnings, len(chunks)
        return convert
    if engine == 'docling':
        from docling.document_converter import DocumentConverter, PdfFormatOption
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
        from docling_core.types.doc import ImageRefMode
        opts = PdfPipelineOptions(do_ocr=options['ocr'], do_table_structure=True, generate_picture_images=True)
        if options['ocr']:
            tesseract = shutil.which('tesseract') or next((str(p) for p in [Path(r'C:\DevWorkspace\Tesseract-OCR\tesseract.exe'),Path(r'C:\Program Files\Tesseract-OCR\tesseract.exe')] if p.is_file()), None)
            if tesseract:
                opts.ocr_options = TesseractCliOcrOptions(lang=options['language'].split('+'), tesseract_cmd=tesseract)
        converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        def convert(source, folder):
            result = converter.convert(source)
            status = str(getattr(result.status,'value',result.status)).lower()
            if status not in ('success','partial_success'):
                raise RuntimeError(f'Docling: {status}')
            doc = result.document
            md = folder/'documento.md'
            doc.save_as_markdown(md, image_mode=ImageRefMode.REFERENCED)
            doc.save_as_json(folder/'estrutura.json')
            return md, ['Docling retornou sucesso parcial'] if status != 'success' else [], len(doc.pages)
        return convert
    if engine == 'mineru':
        exe = Path(sys.executable).with_name('mineru-kit.exe' if os.name == 'nt' else 'mineru-kit')
        if not exe.is_file():
            raise RuntimeError('mineru-kit não encontrado. Reinstale MinerU 4.x.')
        def convert(source, folder):
            archive = folder/'pacote.zip'
            env = {**os.environ, 'MINERU_TELEMETRY_DISABLED': '1'}
            subprocess.run([str(exe), 'parse', str(source), '-o', str(archive), '--format', 'zip', '--tier', 'standard'], check=True, env=env)
            zips = [archive] if archive.is_file() else list(folder.rglob('*.zip'))
            if len(zips) != 1:
                raise RuntimeError('MinerU não produziu um ZIP de resultado identificável')
            extracted = folder/'conteudo'
            extracted.mkdir()
            safe_extract(zips[0], extracted)
            mds = list(extracted.rglob('*.md'))
            if len(mds) != 1:
                raise RuntimeError('MinerU não produziu um único Markdown')
            return mds[0], [], None
        return convert
    raise ValueError('Motor desconhecido')


def maybe_publish(job, rec):
    if not job.get('auto_publish') or rec.get('status') != 'OK':
        return
    try:
        target = publish(job['base'], rec)
        emit('published', source=rec['source'], engine=rec['engine'], message=str(target))
    except FileExistsError:
        emit('publish_skipped', source=rec['source'], engine=rec['engine'], message='MARKDOWN existente preservado')
    except Exception as exc:
        emit('publish_skipped', source=rec['source'], engine=rec['engine'], message=str(exc))


def run(job):
    engine, options = job['engine'], job['options']
    base = Path(job['base']).resolve()
    version = importlib.metadata.version(ENGINE_DISTRIBUTIONS[engine])
    converter = make_converter(engine, options)
    failures = 0
    for i, filename in enumerate(job['files'], 1):
        source = Path(filename).resolve()
        temporary = None
        rel = str(source.relative_to(base))
        emit('start', source=rel, engine=engine, index=i, total=len(job['files']))
        try:
            digest = sha256(source)
            dest = result_dir(base, source, engine, digest, options, version)
            if (dest/'resultado.json').is_file():
                rec = json.loads((dest/'resultado.json').read_text(encoding='utf-8'))
                md = dest/rec['markdown']
                if md.is_file():
                    rec.update(path=str(md), bundle=str(dest))
                    emit('result', **rec, cached=True)
                    maybe_publish(job, rec)
                    continue
                raise RuntimeError('Pacote anterior incompleto; remova-o manualmente para reprocessar.')
            dest.parent.mkdir(parents=True, exist_ok=True)
            temporary = Path(tempfile.mkdtemp(prefix='.processando-', dir=dest.parent))
            old = Path.cwd()
            try:
                os.chdir(temporary)
                md, warnings, pages = converter(source, temporary)
            finally:
                os.chdir(old)
            if not md.is_file() or not md.read_text(encoding='utf-8').strip():
                raise RuntimeError('Markdown vazio ou ausente')
            if sha256(source) != digest:
                raise RuntimeError('PDF foi alterado durante a conversão')
            # Não certifica fidelidade: apenas registra problemas detectáveis.
            rec = {'source': rel, 'engine': engine, 'version': version, 'sha256': digest, 'options': options,
                   'status': 'Revisar' if warnings else 'OK', 'warnings': warnings, 'pages': pages,
                   'markdown': str(md.relative_to(temporary)), 'created': datetime.now().isoformat(timespec='seconds')}
            write_json(temporary/'resultado.json', rec)
            temporary.rename(dest)
            temporary = None
            rec.update(path=str(dest/rec['markdown']), bundle=str(dest))
            emit('result', **rec, cached=False)
            maybe_publish(job, rec)
        except Exception as exc:
            failures += 1
            emit('error', source=rel, engine=engine, message=str(exc))
        finally:
            if temporary is not None:
                shutil.rmtree(temporary, ignore_errors=True)
    return bool(failures)

if __name__ == '__main__':
    try:
        job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
        raise SystemExit(run(job))
    except Exception as exc:
        emit('fatal', message=str(exc))
        raise SystemExit(1)
