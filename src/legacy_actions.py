"""Catálogo das ferramentas integradas; os scripts existentes continuam reutilizáveis."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Action:
    key: str
    section: str
    label: str
    description: str
    script: str
    mode: str = 'normal'
    confirm: str = ''


ACTIONS = (
    Action('verify', 'library', 'Verificar biblioteca', 'Dependências, inventário e testes disponíveis.', 'verificar.py'),
    Action('audit', 'library', 'Auditar documentos', 'Classifica PDFs e prepara a fila de OCR.', 'auditoria.py'),
    Action('duplicate_pdf', 'library', 'Limpar PDFs duplicados', 'Identifica cópias byte a byte e preserva uma versão.', 'limpar_pdfs_duplicados.py', 'simulate', 'Mover cópias extras para _APAGAR?'),
    Action('plan_title', 'library', 'Identificar títulos', 'Gera plano de renomeação sem alterar arquivos.', 'renomear_titulo.py', 'title_plan'),
    Action('rename', 'library', 'Aplicar renomeação', 'Renomeia PDFs conforme os títulos identificados.', 'renomear_titulo.py', 'title_apply', 'Aplicar a renomeação real? Confira antes o plano e faça backup.'),
    Action('undo', 'library', 'Desfazer renomeação', 'Reverte a última rodada registrada.', 'desfazer_renomeacoes.py', 'undo', 'Desfazer a última renomeação registrada?'),
    Action('organize', 'library', 'Organizar biblioteca', 'Classifica documentos soltos em pastas de assunto.', 'organizar.py', 'simulate', 'Mover os documentos para pastas de assunto?'),
    Action('classic', 'conversion', 'Conversor clássico', 'Extrator original de PDF e documentos de escritório.', 'converter.py'),
    Action('ocr', 'quality', 'OCR clássico', 'Processa a fila de OCR com Tesseract e checkpoint por página.', 'ocr_cli.py', 'ocr'),
    Action('quality', 'quality', 'Verificar qualidade', 'Sinaliza texto vazio, ruidoso e duplicatas de Markdown.', 'qualidade.py'),
    Action('redo_ocr', 'quality', 'Refazer OCR suspeito', 'Recoloca documentos problemáticos na fila.', 'refazer_ocr.py', 'simulate', 'Mover Markdowns suspeitos para _APAGAR e recolocar originais na fila?'),
    Action('metadata', 'knowledge', 'Enriquecer metadados', 'Adiciona cabeçalhos aos arquivos Markdown.', 'metadados.py'),
    Action('manifest', 'knowledge', 'Gerar manifesto', 'Gera índice CSV/JSON dos documentos processados.', 'manifesto.py'),
    Action('index', 'knowledge', 'Indexar para IA', 'Cria ou atualiza o índice vetorial local do acervo.', 'rag_indexar.py'),
    Action('certify', 'knowledge', 'Certificar e exportar corpus', 'Inspeciona qualidade e exporta trechos JSONL.', 'certificar_corpus.py', 'export'),
    Action('consolidate', 'maintenance', 'Consolidar outra pasta', 'Copia documentos e resultados de uma pasta de trabalho.', 'consolidar.py', 'staging', 'Copiar documentos da pasta escolhida para a biblioteca atual?'),
    Action('duplicate_md', 'maintenance', 'Limpar Markdown duplicado', 'Move cópias extras identificadas na auditoria de qualidade.', 'limpar_duplicatas.py', 'simulate', 'Mover duplicatas para _APAGAR? Rode antes Verificar qualidade.'),
    Action('separate', 'maintenance', 'Separar Markdown solto', 'Reorganiza arquivos .md na árvore MARKDOWN.', 'separar_md.py', 'simulate', 'Mover os arquivos Markdown soltos para MARKDOWN?'),
    Action('ask', 'knowledge', 'Consultar biblioteca', 'Busca trechos relevantes no índice RAG local.', 'rag_perguntar.py', 'query'),
)
BY_KEY = {action.key: action for action in ACTIONS}


def command_args(action, base, *, simulation=True, all_titles=False, staging=None, question=None, remote=False, control=None):
    """Não executa processos; centraliza os argumentos e evita aplicação acidental."""
    if action.mode == 'query':
        if not question or not question.strip():
            raise ValueError('Digite uma pergunta.')
        return ['--',question.strip()] if not remote else ['--responder','--',question.strip()]
    base = str(Path(base).resolve())
    if action.mode == 'staging':
        if not staging or Path(staging).resolve() == Path(base):
            raise ValueError('Escolha uma pasta de origem diferente.')
        return [str(Path(staging).resolve()), base]
    args = [base]
    if action.mode == 'simulate' and simulation: args.append('--dry-run')
    elif action.mode == 'title_plan' and all_titles: args.append('--todos')
    elif action.mode == 'title_apply':
        args.append('--aplicar')
        if all_titles: args.append('--todos')
    elif action.mode == 'undo':
        if not simulation: args.append('--aplicar')
    elif action.mode == 'export': args.append('--exportar')
    elif action.mode == 'ocr' and control: args.extend(['--controle',str(control)])
    return args
