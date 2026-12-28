"""Teste rápido dos motores reais, com dois PDFs sintéticos e relatório local."""
from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from motores import BASE, RUNTIME, ENGINES, ENGINE_DISTRIBUTIONS, new_job, python_for, process_command, sha256, read_results, write_json


def create_samples(folder):
    import pymupdf
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        page.insert_text((52, 90), 'Validation sample', fontsize=28)
        page.insert_text((52, 155), 'Document code 12345', fontsize=26)
        page.insert_text((52, 215), 'Research text for testing PDF conversion.', fontsize=18)
        doc.save(folder/'digital.pdf')
        image = page.get_pixmap(dpi=180)
    with pymupdf.open() as scan:
        page = scan.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=image.tobytes('png'))
        scan.save(folder/'digitalizado.pdf', deflate=True)


def installed_version(engine):
    py = python_for(engine)
    if not py.is_file():
        return None
    result = subprocess.run([str(py), '-c', 'import importlib.metadata as m; import sys; print(m.version(sys.argv[1]))', ENGINE_DISTRIBUTIONS[engine]], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--criar-amostras', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.criar_amostras:
        create_samples(args.criar_amostras); return 0
    folder = RUNTIME/'validacao'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True)
    versions = {engine: installed_version(engine) for engine in ENGINES}
    report = {'motores': {}, 'amostras': ['digital.pdf','digitalizado.pdf']}
    for engine, version in versions.items():
        if not version:
            report['motores'][engine] = {'status':'NAO INSTALADO'}
    if not any(versions.values()):
        print('Nenhum dos três motores está instalado. Rode instalar_v2.bat novamente quando houver acesso ao índice de pacotes.')
    else:
        # O gerador usa PyMuPDF, independente da extração a validar. O ambiente
        # legado, quando existente, serve apenas para criar os PDFs sintéticos.
        generator = python_for('pymupdf4llm') if versions['pymupdf4llm'] else Path(sys.executable)
        env = dict(os.environ)
        env.pop('PYTHONPATH', None)
        legacy = BASE/'.venv'/'Lib'/'site-packages'
        if not versions['pymupdf4llm'] and (legacy/'pymupdf').is_dir():
            env['PYTHONPATH'] = str(legacy)
        try:
            subprocess.run([str(generator), str(Path(__file__).resolve()), '--criar-amostras', str(folder)], env=env, check=True)
        except (subprocess.CalledProcessError, OSError) as exc:
            report['erro_amostras'] = str(exc)
        else:
            files = [folder/name for name in report['amostras']]
            originals = {p: sha256(p) for p in files}
            for engine, version in versions.items():
                if not version: continue
                print(f'\n=== {ENGINES[engine][0]} {version}: PDF digital e OCR ===',flush=True)
                print('O primeiro uso pode baixar modelos. Aguarde; o log registra a execução (limite de 30 minutos por motor).',flush=True)
                options = {'ocr':True,'language':'eng'} if engine != 'mineru' else {'tier':'standard','ocr':'auto'}
                job = new_job(folder, files, engine, options, auto_publish=False)
                log = folder/f'{engine}.log'
                code = None
                try:
                    with log.open('w',encoding='utf8') as stream:
                        code = subprocess.run(process_command(engine,job), cwd=BASE, stdout=stream, stderr=subprocess.STDOUT, timeout=1800, env={**os.environ,'PYTHONUTF8':'1','PYTHONUNBUFFERED':'1'}).returncode
                except (OSError,subprocess.TimeoutExpired) as exc:
                    print(f'Execução interrompida: {exc}')
                finally:
                    job.unlink(missing_ok=True)
                records = {r['source']:r for r in read_results(folder) if r['engine']==engine}
                checks={}
                for pdf in files:
                    record=records.get(pdf.name)
                    text=Path(record['path']).read_text(encoding='utf8') if record else ''
                    text=re.sub(r'[^a-z0-9]+',' ',text.lower())
                    checks[pdf.name]={'markdown':bool(record),'texto_esperado':'validation sample' in text and '12345' in text,'pdf_preservado':sha256(pdf)==originals[pdf],'estado':record['status'] if record else None}
                good = code==0 and all(v['markdown'] and v['texto_esperado'] and v['pdf_preservado'] and v['estado']=='OK' for v in checks.values())
                report['motores'][engine]={'versao':version,'status':'APROVADO' if good else 'REVISAR','codigo_saida':code,'testes':checks,'log':log.name}
                print(report['motores'][engine]['status'],flush=True)
    for engine, version in versions.items():
        if engine not in report['motores']:
            report['motores'][engine]={'versao':version,'status':'NAO TESTADO'}
    write_json(folder/'validacao.json',report)
    print('\nResumo:')
    for engine, result in report['motores'].items(): print(f'  {engine}: {result["status"]}')
    print(f'\nRelatório e logs: {folder}')
    return int(not all(v['status']=='APROVADO' for v in report['motores'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
