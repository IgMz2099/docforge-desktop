"""OCR de fila, em terminal ou na janela integrada; checkpoints por página."""
import argparse
import json
import time
from pathlib import Path

import ocr_core as core
from motores import emit


def read_control(path):
    if path is None:
        return 'run'
    try:
        state = json.loads(path.read_text(encoding='utf-8')).get('state')
        return state if state in ('run', 'pause', 'stop') else 'stop'
    except (OSError, ValueError):
        return 'stop'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', nargs='?', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--controle', type=Path)
    args = parser.parse_args(argv)
    base = args.base.resolve()
    queue = base / '_ocr_fila.json'
    checkpoint = base / '_ocr_state.json'
    output = base / 'MARKDOWN'
    def event(kind, **data):
        if args.controle:
            emit(kind, **data)
    if core.fitz is None:
        print('Falta instalar os utilitários clássicos.'); return 1
    tesseract = core.localizar_tesseract()
    if not tesseract:
        print('Tesseract não encontrado.'); return 1
    if not queue.exists():
        print('Fila OCR ausente. Rode a auditoria primeiro.'); return 1
    tasks = list(dict.fromkeys(core.carregar_fila(queue)))
    state = core.carregar_estado(checkpoint)
    done = set(state['done']); failed = set(state.get('failed', []))
    # Preserve o único checkpoint antes de seguir para outros documentos.
    tasks.sort(key=lambda pair: pair[0] != state.get('current_file'))
    completed = sum(rel in done for rel, _ in tasks)
    event('ocr_total', total=len(tasks), done=completed)
    print(f'Fila: {len(tasks)} arquivos | já concluídos: {completed}')
    errors = 0
    for rel, lang in tasks:
        if rel in done or read_control(args.controle) == 'stop':
            continue
        while read_control(args.controle) == 'pause':
            time.sleep(.3)
        if read_control(args.controle) == 'stop':
            break
        event('ocr_start', source=rel)
        destination = output / Path(rel).with_suffix('.md')
        if not (base / rel).resolve().is_relative_to(base) or not destination.resolve().is_relative_to(output.resolve()) or Path(rel).suffix.lower() != '.pdf':
            event('ocr_result', source=rel, status='Erro', message='Caminho inválido.'); errors += 1; continue
        resume = state.get('current_file') == rel
        if destination.exists() and not resume:
            print(f'[AVISO] Resultado existente preservado: {rel}')
            event('ocr_result', source=rel, status='Ignorado', message='Markdown existente preservado.'); continue
        if resume and not destination.exists():
            state['current_page'] = 0
        print(f'>> {rel} ({lang})')
        def progress(page, pages):
            event('ocr_page', source=rel, page=page, pages=pages)
            if page % 5 == 0 or page == pages:
                print(f'   página {page}/{pages}')
        try:
            result, info = core.converter_um_arquivo(base, output, rel, lang, tesseract, state, done, failed,
                salvar_cb=lambda s: core.salvar_estado(checkpoint, s), progresso_cb=progress,
                deve_parar=lambda: read_control(args.controle) == 'stop',
                deve_pausar=lambda: read_control(args.controle) == 'pause')
        except Exception as exc:
            print(f'[ERRO] {exc}'); event('ocr_result', source=rel, status='Erro', message=str(exc)); errors += 1; break
        if result == 'ok':
            event('ocr_result', source=rel, status='OK', message=f'{info} páginas'); print(f'[OK] {info} páginas')
        elif result == 'parcial':
            print('OCR interrompido; checkpoint preservado.'); break
        else:
            event('ocr_result', source=rel, status='Erro', message=str(info)); print(f'[ERRO] {info}'); errors += 1
            if state.get('current_file') == rel:
                break
    return int(errors > 0)


if __name__ == '__main__':
    raise SystemExit(main())
