# modulo_esquema.py
from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional

# Imports tolerantes a diferentes layouts de projeto
try:
    from agente_narrativo.grafo_utils import GrafoConceitual
except Exception:  # pragma: no cover
    from grafo_utils import GrafoConceitual  # fallback

DEFAULT_DIR = os.path.join("base_dados")
CAMINHO_ESQUEMA = os.path.join(DEFAULT_DIR, "esquema.json")


class EsquemaConceitual:
    """
    Fachada para o grafo conceitual, impondo:
      - Assinaturas em PT-BR/PT-PT claras
      - Justificativa/proveniência quando faz sentido
      - Persistência automática (opcional) no caminho padrão
    """

    def __init__(self, caminho: str = CAMINHO_ESQUEMA, autossalvar: bool = True) -> None:
        self.caminho = caminho
        self.autossalvar = autossalvar
        self.grafo = GrafoConceitual()
        # carregar se existir
        try:
            self.grafo.carregar_de_json(self.caminho)
        except Exception as e:
            print(f"[EsquemaConceitual] Aviso ao carregar: {e}")
        os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)

    # ---------------------------------------------------------
    # Persistência
    # ---------------------------------------------------------

    def salvar(self) -> None:
        try:
            self.grafo.exportar_para_json(self.caminho)
        except Exception as e:
            print(f"[EsquemaConceitual] Erro ao salvar: {e}")

    def carregar(self) -> None:
        try:
            self.grafo.carregar_de_json(self.caminho)
        except Exception as e:
            print(f"[EsquemaConceitual] Erro ao carregar: {e}")

    def _auto(self) -> None:
        if self.autossalvar:
            self.salvar()

    # ---------------------------------------------------------
    # Nós (conceitos/acontecimentos/enunciações)
    # ---------------------------------------------------------

    def adicionar_conceito(
        self,
        nome: str,
        definicao: Optional[str] = None,
        *,
        tipo: str = "Conceito",
        camada: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.grafo.adicionar_conceito(nome, definicao, tipo=tipo, camada=camada, proveniencia=proveniencia)
        self._auto()

    def atualizar_definicao(self, nome: str, definicao: str, *, proveniencia: Optional[Dict[str, Any]] = None) -> None:
        self.grafo.atualizar_definicao(nome, definicao, proveniencia=proveniencia)
        self._auto()

    # ---------------------------------------------------------
    # Relações
    # ---------------------------------------------------------

    def relacionar_conceitos(
        self,
        origem: str,
        destino: str,
        tipo: str,
        *,
        estado: str = "corrente",
        peso: float = 1.0,
        confianca: Optional[float] = None,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
        **attrs: Any,
    ) -> None:
        self.grafo.relacionar(
            origem,
            destino,
            tipo,
            estado=estado,
            peso=peso,
            confianca=confianca,
            justificacao=justificacao,
            proveniencia=proveniencia,
            **attrs,
        )
        self._auto()

    # ---------------------------------------------------------
    # Operações de redescrição
    # ---------------------------------------------------------

    def fundir_conceitos(
        self,
        a: str,
        b: str,
        novo: str,
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        op = self.grafo.fundir_conceitos(a, b, novo, justificacao=justificacao, proveniencia=proveniencia)
        self._auto()
        return op

    def dividir_conceito(
        self,
        c: str,
        novos: List[str],
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        op = self.grafo.dividir_conceito(c, novos, justificacao=justificacao, proveniencia=proveniencia)
        self._auto()
        return op

    def reenquadrar_conceito(
        self,
        c: str,
        nova_definicao: str,
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        op = self.grafo.reenquadrar_conceito(c, nova_definicao, justificacao=justificacao, proveniencia=proveniencia)
        self._auto()
        return op

    # ---------------------------------------------------------
    # Hipóteses
    # ---------------------------------------------------------

    def registrar_hipotese(
        self,
        anotacao_id: str,
        conceitos: Iterable[str],
        *,
        confianca: Optional[float] = None,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        hip = self.grafo.registrar_hipotese(
            anotacao_id,
            conceitos,
            confianca=confianca,
            justificacao=justificacao,
            proveniencia=proveniencia,
        )
        self._auto()
        return hip

    def escolher_hipotese_corrente(
        self,
        anotacao_id: str,
        hip_id: Optional[str] = None,
        *,
        regra: str = "caridade",
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        escolhido = self.grafo.escolher_hipotese_corrente(
            anotacao_id,
            hip_id,
            regra=regra,
            justificacao=justificacao,
            proveniencia=proveniencia,
        )
        self._auto()
        return escolhido

    # ---------------------------------------------------------
    # Consultas
    # ---------------------------------------------------------

    def obter_conceitos(self, tipo: Optional[str] = None) -> List[str]:
        return self.grafo.obter_conceitos(tipo=tipo)

    def obter_relacoes(self, tipo: Optional[str] = None):
        return self.grafo.obter_relacoes(tipo=tipo)

    def obter_definicoes_conceito(self, conceito: str):
        return self.grafo.obter_definicoes(conceito)

    def existe(self, nome: str) -> bool:
        return self.grafo.existe(nome)

    # ---------------------------------------------------------
    # Medidas simples (opcional, úteis para heurísticas)
    # ---------------------------------------------------------

    def grau(self, nome: str) -> int:
        return self.grafo.grau(nome)

