"""Gera o relatório da triagem em HTML (para ler), CSV (planilha) e JSON (integrações)."""

import csv
import json
from dataclasses import asdict
from datetime import datetime
from html import escape
from pathlib import Path

from triagem.pipeline import ResultadoTriagem

ROTULO = {"atende": "Atende", "parcial": "Parcial", "nao_atende": "Não atende"}


def salvar_json(res: ResultadoTriagem, caminho: Path) -> None:
    dados = {
        "titulo_vaga": res.titulo_vaga,
        "requisitos": [asdict(r) for r in res.requisitos],
        "candidatos": [asdict(c) for c in res.candidatos],
    }
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def salvar_csv(res: ResultadoTriagem, caminho: Path) -> None:
    with caminho.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel abre com acentos
        w = csv.writer(f, delimiter=";")
        w.writerow(["posicao", "arquivo", "nota", "atende_obrigatorios", *[r.id for r in res.requisitos], "erro"])
        for i, c in enumerate(res.candidatos, start=1):
            vereditos = {a.requisito_id: a.veredito for a in c.avaliacoes}
            w.writerow(
                [
                    i,
                    c.arquivo,
                    f"{c.nota:.1f}".replace(".", ","),
                    "sim" if c.atende_obrigatorios else "não",
                    *[ROTULO.get(vereditos.get(r.id, ""), "-") for r in res.requisitos],
                    c.erro or "",
                ]
            )


def _lista(itens: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in itens) + "</ul>" if itens else "<p>—</p>"


def gerar_html(res: ResultadoTriagem) -> str:
    reqs = {r.id: r for r in res.requisitos}
    linhas_req = "".join(
        f"<tr><td>{r.id}</td><td>{escape(r.descricao)}</td>"
        f"<td>{'Obrigatório' if r.tipo == 'obrigatorio' else 'Desejável'}</td><td>{r.peso}</td></tr>"
        for r in res.requisitos
    )

    cards = []
    for pos, c in enumerate(res.candidatos, start=1):
        if c.erro:
            cards.append(
                f'<section class="card erro"><h2>{pos}. {escape(c.arquivo)}</h2>'
                f"<p>Não foi possível avaliar: {escape(c.erro)}</p></section>"
            )
            continue
        selo = (
            '<span class="selo ok">Atende obrigatórios</span>'
            if c.atende_obrigatorios
            else '<span class="selo nao">Falta requisito obrigatório</span>'
        )
        linhas = "".join(
            f'<tr class="{a.veredito}"><td>{a.requisito_id}</td>'
            f"<td>{escape(reqs[a.requisito_id].descricao)}</td>"
            f"<td>{ROTULO[a.veredito]}{'' if a.evidencia_verificada else ' ⚠️'}</td>"
            f"<td><q>{escape(a.evidencia)}</q></td><td>{escape(a.justificativa)}</td></tr>"
            for a in sorted(c.avaliacoes, key=lambda a: int(a.requisito_id[1:]))
        )
        alertas = f'<div class="alertas"><strong>Alertas</strong>{_lista(c.alertas)}</div>' if c.alertas else ""
        cards.append(f"""
<section class="card">
  <h2>{pos}. {escape(c.arquivo)} <span class="nota">{c.nota:.1f}</span> {selo}</h2>
  <p>{escape(c.resumo)}</p>
  <div class="cols">
    <div><strong>Pontos fortes</strong>{_lista(c.pontos_fortes)}</div>
    <div><strong>Lacunas</strong>{_lista(c.lacunas)}</div>
    <div><strong>Perguntas para entrevista</strong>{_lista(c.perguntas_entrevista)}</div>
  </div>
  {alertas}
  <details><summary>Avaliação por requisito</summary>
    <table><tr><th>ID</th><th>Requisito</th><th>Veredito</th><th>Evidência</th><th>Justificativa</th></tr>{linhas}</table>
  </details>
</section>""")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Triagem — {escape(res.titulo_vaga)}</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#1f2328;line-height:1.5}}
 h1{{margin-bottom:.2rem}} .sub{{color:#666;margin-top:0}}
 table{{border-collapse:collapse;width:100%;font-size:.9rem;margin:.5rem 0}}
 th,td{{border:1px solid #ddd;padding:.4rem;text-align:left;vertical-align:top}} th{{background:#f6f8fa}}
 .card{{border:1px solid #d0d7de;border-radius:10px;padding:1rem 1.2rem;margin:1rem 0}}
 .card.erro{{border-color:#cf222e;background:#fff5f5}}
 .nota{{background:#0969da;color:#fff;border-radius:8px;padding:.1rem .5rem;margin-left:.4rem}}
 .selo{{font-size:.75rem;border-radius:10px;padding:.15rem .5rem;margin-left:.3rem;vertical-align:middle}}
 .ok{{background:#dafbe1;color:#116329}} .nao{{background:#ffebe9;color:#a40e26}}
 .cols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1rem}}
 tr.atende td:nth-child(3){{color:#116329}} tr.parcial td:nth-child(3){{color:#9a6700}}
 tr.nao_atende td:nth-child(3){{color:#a40e26}}
 .alertas{{background:#fff8c5;border-radius:8px;padding:.5rem 1rem;margin:.5rem 0}}
 .aviso{{background:#f6f8fa;border-left:4px solid #0969da;padding:.6rem 1rem}}
</style></head><body>
<h1>Triagem: {escape(res.titulo_vaga)}</h1>
<p class="sub">Gerado em {datetime.now().strftime("%d/%m/%Y %H:%M")} · {len(res.candidatos)} currículos</p>
<p class="aviso">Ferramenta de apoio. A nota organiza a leitura dos currículos, mas a decisão é sempre de uma pessoa.
Confira as evidências antes de descartar alguém.</p>
<h2>Requisitos extraídos da vaga</h2>
<table><tr><th>ID</th><th>Requisito</th><th>Tipo</th><th>Peso</th></tr>{linhas_req}</table>
<h2>Ranking</h2>
{"".join(cards)}
</body></html>"""


def salvar_relatorios(res: ResultadoTriagem, pasta: str | Path) -> dict[str, Path]:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    caminhos = {"html": pasta / "relatorio.html", "csv": pasta / "ranking.csv", "json": pasta / "resultado.json"}
    caminhos["html"].write_text(gerar_html(res), encoding="utf-8")
    salvar_csv(res, caminhos["csv"])
    salvar_json(res, caminhos["json"])
    return caminhos
