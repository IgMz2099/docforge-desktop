# Roadmap

O objetivo é manter uma ferramenta pequena, útil e fácil de operar. Não há compromisso de implementar tudo.

## 2.0.0-beta.1 — candidata à primeira versão pública

- [x] Interface Tkinter renovada e seleção de documentos.
- [x] Adaptadores PyMuPDF, Docling e MinerU e seleção múltipla.
- [x] Isolamento de ambientes por motor.
- [x] Pacotes independentes e publicação sem sobrescrita.
- [x] Testes unitários de infraestrutura usando conversores simulados.
- [x] Integração das ferramentas clássicas na interface principal, com alternativa histórica preservada.
- [x] Instalação dos três motores em Windows (PyMuPDF 2.3, Docling 2.159.2 e MinerU 4.5.6).
- [x] Validação real do PyMuPDF com PDF digital e digitalizado.
- [x] Validação informada pelo mantenedor para Docling e MinerU.
- [ ] Recuperar relatório de validação independente de Docling e MinerU (restrições de acesso aos modelos/cache na sessão técnica).
- [x] Compilação do instalador Windows e verificação de extração.
- [ ] Teste de instalação e desinstalação completa em Windows limpo.
- [ ] Confirmação de nome público, titularidade de ativos e composição de licenças de dependências.
- [ ] Publicação da primeira release após revisão pelo mantenedor.

## Depois da prévia

- [ ] Fixar versões comprovadamente compatíveis dos motores.
- [ ] Melhorar diagnóstico de instalação e disponibilidade de modelos.
- [ ] Cobertura e rastreabilidade por página, especialmente documentos mistos.
- [ ] Melhorias pontuais de qualidade, metadados e recuperação de falhas.
- [ ] Avaliar empacotamento desktop e acessibilidade sem incorporar pesos no repositório.

Fora do escopo imediato: treinar modelos próprios, laboratório comparativo extenso, serviço em nuvem e execução paralela pesada sem controle de recursos.
