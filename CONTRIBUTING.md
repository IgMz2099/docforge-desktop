# Contribuindo

O projeto recebe sugestões, correções de documentação e melhorias pontuais. Evite refatorações grandes sem alinhar o impacto primeiro em uma issue.

## Ambiente de desenvolvimento

- Clone o repositório e use Python 3.12/3.13 com Tkinter no Windows.
- Execute `python app.py` para testar a interface.
- Testes rápidos: `python -m unittest discover -s tests -p test_motores_v2.py -v`.
- Verificação de sintaxe: `python -m compileall -q src app.py instalar_motores.py validar_motores.py packaging`.
- Instale apenas o motor necessário para uma alteração e teste com material sintético/licenciado. Ambientes de motores permanecem isolados.

## Pull requests

1. Crie uma branch para o problema específico.
2. Descreva o comportamento anterior e o novo; explique limitações e como reproduzir.
3. Atualize testes e documentação relevantes. Não declare suporte não testado.
4. Não envie acervos, pesos, chaves, logs, preferências, binários ou ambientes virtuais.
5. Novos caminhos de projeto precisam ser incluídos deliberadamente na lista de publicação da `.gitignore`.
6. Ao contribuir, confirme possuir direito de oferecer a contribuição sob a licença do projeto (AGPL-3.0-only), mantendo avisos aplicáveis de terceiros.

## Reportar problemas

Use o formulário de bug ou proposta disponível no GitHub. Inclua versões, passos e logs anonimizados. Para vulnerabilidades, siga [SECURITY.md](SECURITY.md) em vez de abrir issue pública.
