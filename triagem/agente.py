"""Etapas que usam o modelo: extrair requisitos da vaga e avaliar um currículo."""

import json
from typing import Any

from triagem.llm import chamar_ferramenta
from triagem.modelos import AvaliacaoRequisito, Requisito
from triagem.prompts import FERRAMENTA_AVALIACAO, FERRAMENTA_REQUISITOS, SYSTEM_AVALIACAO, SYSTEM_REQUISITOS


def extrair_requisitos(cliente: Any, texto_vaga: str) -> tuple[str, list[Requisito]]:
    dados = chamar_ferramenta(
        cliente,
        SYSTEM_REQUISITOS,
        f"<vaga>\n{texto_vaga}\n</vaga>",
        FERRAMENTA_REQUISITOS,
    )
    requisitos = [
        Requisito(id=f"R{i}", descricao=r["descricao"].strip(), tipo=r["tipo"], peso=int(r.get("peso", 1)))
        for i, r in enumerate(dados["requisitos"], start=1)
    ]
    return dados.get("titulo_vaga", "Vaga"), requisitos


def avaliar_curriculo(cliente: Any, requisitos: list[Requisito], curriculo_anonimizado: str) -> dict[str, Any]:
    lista = json.dumps(
        [{"id": r.id, "descricao": r.descricao, "tipo": r.tipo} for r in requisitos],
        ensure_ascii=False,
        indent=2,
    )
    # O currículo vai entre tags: deixa claro ao modelo onde começa e termina o conteúdo
    # não confiável (o candidato escreveu esse texto) — ajuda contra prompt injection.
    mensagem = (
        f"Requisitos da vaga:\n{lista}\n\n"
        f"<curriculo>\n{curriculo_anonimizado}\n</curriculo>\n\n"
        "Avalie TODOS os requisitos, usando exatamente os ids informados."
    )
    dados = chamar_ferramenta(cliente, SYSTEM_AVALIACAO, mensagem, FERRAMENTA_AVALIACAO)

    ids_validos = {r.id for r in requisitos}
    dados["avaliacoes"] = [
        AvaliacaoRequisito(
            requisito_id=a["requisito_id"],
            veredito=a["veredito"],
            evidencia=a.get("evidencia", "").strip(),
            justificativa=a.get("justificativa", "").strip(),
        )
        for a in dados.get("avaliacoes", [])
        if a.get("requisito_id") in ids_validos  # descarta ids inventados
    ]
    return dados
