"""Estruturas de dados do domínio."""

from dataclasses import dataclass, field
from typing import Literal

TipoRequisito = Literal["obrigatorio", "desejavel"]
Veredito = Literal["atende", "parcial", "nao_atende"]


@dataclass
class Requisito:
    id: str
    descricao: str
    tipo: TipoRequisito
    peso: int = 1  # 1 a 3: importância dentro do seu tipo


@dataclass
class AvaliacaoRequisito:
    requisito_id: str
    veredito: Veredito
    evidencia: str  # trecho copiado do currículo ("" se não houver)
    justificativa: str
    evidencia_verificada: bool = True


@dataclass
class ResultadoCandidato:
    arquivo: str
    nota: float = 0.0  # 0 a 100, calculada em Python (não pelo modelo)
    atende_obrigatorios: bool = False
    avaliacoes: list[AvaliacaoRequisito] = field(default_factory=list)
    resumo: str = ""
    pontos_fortes: list[str] = field(default_factory=list)
    lacunas: list[str] = field(default_factory=list)
    perguntas_entrevista: list[str] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)
    erro: str | None = None
