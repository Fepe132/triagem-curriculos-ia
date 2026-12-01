"""Linha de comando.

Uso:
    python -m triagem --vaga exemplos/vaga_estagio_ia.md --curriculos exemplos/curriculos
"""

import argparse
import logging
import sys

from triagem.config import settings
from triagem.llm import criar_cliente
from triagem.modelos import ResultadoCandidato
from triagem.pipeline import executar_triagem
from triagem.relatorio import salvar_relatorios


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="triagem", description="Triagem de currículos com IA")
    parser.add_argument("--vaga", required=True, help="Arquivo com a descrição da vaga (.md, .txt, .pdf, .docx)")
    parser.add_argument("--curriculos", required=True, help="Pasta com os currículos")
    parser.add_argument("--saida", default="saida", help="Pasta dos relatórios (padrão: saida/)")
    parser.add_argument("--workers", type=int, default=None, help="Avaliações em paralelo")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s"
    )

    if not settings.anthropic_api_key:
        print("Defina ANTHROPIC_API_KEY no arquivo .env (veja .env.example).", file=sys.stderr)
        return 2

    def progresso(c: ResultadoCandidato) -> None:
        status = f"ERRO: {c.erro}" if c.erro else f"nota {c.nota:5.1f}"
        print(f"  ✓ {c.arquivo:<40} {status}")

    print(f"Lendo a vaga e avaliando currículos com {settings.modelo}...")
    resultado = executar_triagem(criar_cliente(), args.vaga, args.curriculos, args.workers, progresso)
    caminhos = salvar_relatorios(resultado, args.saida)

    print(f"\nRanking — {resultado.titulo_vaga}")
    for i, c in enumerate(resultado.candidatos, start=1):
        marca = "✅" if c.atende_obrigatorios else ("❌" if not c.erro else "⚠️")
        print(f"  {i}. {marca} {c.arquivo:<40} {c.nota:5.1f}")
    print(f"\nRelatórios: {caminhos['html']} | {caminhos['csv']} | {caminhos['json']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
