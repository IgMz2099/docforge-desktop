"""Motor de conversão v2: contratos de saída, isolamento e rastreabilidade."""
from __future__ import annotations
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / 'src'
RUNTIME = BASE / '.runtime'
ENGINES = {
    'pymupdf4llm': ('PyMuPDF4LLM', 'Rápido · PDF digital', 'pymupdf>=2.2,<3'),
    'docling': ('Docling', 'Estrutura · OCR e tabelas', 'docling>=2,<4'),
    'mineru': ('MinerU', 'Documentos complexos · IA', 'mineru>=4,<5'),
}
ENGINE_DISTRIBUTIONS = {'pymupdf4llm': 'pymupdf', 'docling': 'docling', 'mineru': 'mineru'}
IGNORE = {'markdown', 'relatorios', '_apagar', '_antigos', '_ferramentas', '_ferramentas_backups', 'rag_db', '__pycache__'}
EVENT = '@@CONVERSOR@@'


def emit(kind, **data):
    print(EVENT + json.dumps({'kind': kind, **data}, ensure_ascii=False), flush=True)


def python_for(engine):
    return RUNTIME / engine / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def flags():
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def source_files(base, recursive=True):
    base = Path(base).resolve()
    result = []
    for root, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if recursive and d.casefold() not in IGNORE and not d.startswith('.') and not (Path(root)/d).is_symlink())
        for name in sorted(files):
            p = Path(root) / name
            if p.suffix.casefold() == '.pdf' and not p.is_symlink():
                result.append(p)
    return result


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def result_root(base):
    return Path(base) / 'relatorios' / 'conversoes_v2'


def result_dir(base, source, engine, digest, options, version=''):
    rel = source.relative_to(base)
    config = json.dumps({'options': options, 'version': version}, sort_keys=True)
    key = hashlib.sha256(config.encode()).hexdigest()[:10]
    return result_root(base) / engine / rel.parent / rel.name / (digest[:16] + '-' + key)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding='utf-8')


def read_results(base):
    root = result_root(base)
    if not root.is_dir():
        return []
    out = []
    for meta in root.rglob('resultado.json'):
        if any(part.startswith('.processando-') for part in meta.relative_to(root).parts):
            continue
        try:
            d = json.loads(meta.read_text(encoding='utf-8'))
            if d.get('engine') not in ENGINES or d.get('status') not in ('OK', 'Revisar'):
                continue
            md = (meta.parent / d['markdown']).resolve()
            if not md.is_relative_to(meta.parent.resolve()) or not md.is_file():
                continue
            d['path'] = str(md)
            d['bundle'] = str(meta.parent)
            out.append(d)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(out, key=lambda d: (d.get('source',''), d.get('engine',''),d.get('created','')), reverse=False)


def publish(base, record):
    """Publica explicitamente em MARKDOWN sem sobrescrever edição existente."""
    base = Path(base).resolve()
    rel = Path(record['source'])
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError('Caminho de origem inválido')
    source = base / rel
    if not source.is_file() or sha256(source) != record['sha256']:
        raise ValueError('PDF original ausente ou alterado; converta novamente.')
    md = Path(record['path']).resolve()
    bundle = Path(record['bundle']).resolve()
    if not md.is_relative_to(bundle) or not bundle.is_relative_to(result_root(base).resolve()):
        raise ValueError('Resultado fora da biblioteca')
    target = base / 'MARKDOWN' / rel.with_suffix('.md')
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.parent.resolve().is_relative_to((base/'MARKDOWN').resolve()) or not target.parent.resolve().is_relative_to(base):
        raise ValueError('Destino fora da biblioteca')
    text = md.read_text(encoding='utf-8')
    # Mantém imagens no pacote original; links ficam relativos ao MD publicado.
    def link(match):
        raw = match.group(2).strip('<>')
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = md.parent / candidate
        candidate = candidate.resolve()
        if candidate.is_file() and candidate.is_relative_to(bundle):
            return match.group(1) + '<' + os.path.relpath(candidate, target.parent).replace('\\','/') + '>' + match.group(3)
        return match.group(0)
    text = re.sub(r'(!\[[^\]]*\]\()([^\n)]+)(\))', link, text)
    tmp = target.parent / ('.' + target.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        if os.name == 'nt':
            tmp.rename(target)  # Windows: não substitui arquivo existente.
        else:
            os.link(tmp, target)  # criação exclusiva e atômica.
    finally:
        tmp.unlink(missing_ok=True)
    return target


def install_command(engine):
    exe = Path(sys.executable)
    if exe.name.lower() == 'pythonw.exe':
        exe = exe.with_name('python.exe')
    return [str(exe), '-u', str(BASE/'instalar_motores.py'), engine]


def process_command(engine, job_file):
    py = python_for(engine)
    return [str(py), '-u', str(SRC/'motor_worker.py'), str(job_file)]


def new_job(base, files, engine, options, auto_publish=False):
    folder = RUNTIME / 'jobs'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (uuid.uuid4().hex + '.json')
    write_json(path, {'base': str(Path(base).resolve()), 'files': [str(Path(f).resolve()) for f in files], 'engine': engine, 'options': options, 'auto_publish': auto_publish})
    return path
