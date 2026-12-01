"""Orquestra a triagem: vaga -> requisitos -> (para cada currículo) extrair, anonimizar, avaliar, pontuar."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from triagem.agente import avaliar_curriculo, extrair_requisitos
from triagem.anonimizacao import anonimizar
from triagem.config import settings
from triagem.extracao import extrair_texto, listar_curriculos
from triagem.modelos import Requisito, ResultadoCandidato
from triagem.pontuacao import calcular_nota, verificar_evidencias

log = logging.getLogger(__name__)


@dataclass
class ResultadoTriagem:
    titulo_vaga: str
    requisitos: list[Requisito]
    candidatos: list[ResultadoCandidato]  # já ordenados


def triar_curriculo(cliente: Any, requisitos: list[Requisito], caminho: Path) -> ResultadoCandidato:
    resultado = ResultadoCandidato(arquivo=caminho.name)
    try:
        texto = extrair_texto(caminho)
        anon = anonimizar(texto)
        dados = avaliar_curriculo(cliente, requisitos, anon.texto)

        avaliacoes = dados["avaliacoes"]
        avaliados = {a.requisito_id for a in avaliacoes}
        faltando = [r.id for r in requisitos if r.id not in avaliados]

        resultado.avaliacoes = avaliacoes
        resultado.alertas = list(dados.get("alertas", []))
        if faltando:
            resultado.alertas.append(f"O modelo não avaliou {', '.join(faltando)}; contados como não atendidos.")
        resultado.alertas += verificar_evidencias(avaliacoes, anon.texto)
        resultado.nota, resultado.atende_obrigatorios = calcular_nota(requisitos, avaliacoes)
        resultado.resumo = dados.get("resumo", "")
        resultado.pontos_fortes = dados.get("pontos_fortes", [])
        resultado.lacunas = dados.get("lacunas", [])
        resultado.perguntas_entrevista = dados.get("perguntas_entrevista", [])
    except Exception as e:  # um currículo com problema não derruba a triagem inteira
        log.exception("Falha ao avaliar %s", caminho.name)
        resultado.erro = str(e)
    return resultado


def ordenar(candidatos: list[ResultadoCandidato]) -> list[ResultadoCandidato]:
    """Quem atende todos os obrigatórios vem primeiro; depois por nota; erros por último."""
    return sorted(candidatos, key=lambda c: (c.erro is not None, not c.atende_obrigatorios, -c.nota, c.arquivo))


def executar_triagem(
    cliente: Any,
    caminho_vaga: str | Path,
    pasta_curriculos: str | Path,
    workers: int | None = None,
    ao_concluir: Callable[[ResultadoCandidato], None] | None = None,
) -> ResultadoTriagem:
    texto_vaga = extrair_texto(caminho_vaga)
    titulo, requisitos = extrair_requisitos(cliente, texto_vaga)
    arquivos = listar_curriculos(pasta_curriculos)
    log.info("%d requisitos extraídos; %d currículos para avaliar.", len(requisitos), len(arquivos))

    # Cada currículo é independente: avaliamos em paralelo (I/O de rede), limitado por `workers`
    # para não estourar o rate limit da API.
    with ThreadPoolExecutor(max_workers=workers or settings.workers) as pool:
        futuros = [pool.submit(triar_curriculo, cliente, requisitos, a) for a in arquivos]
        candidatos = []
        for f in futuros:
            c = f.result()
            candidatos.append(c)
            if ao_concluir:
                ao_concluir(c)

    return ResultadoTriagem(titulo_vaga=titulo, requisitos=requisitos, candidatos=ordenar(candidatos))
