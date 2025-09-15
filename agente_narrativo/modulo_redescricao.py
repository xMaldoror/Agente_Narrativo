# modulo_redescricao.py
from __future__ import annotations

from typing import List, Dict, Any, Optional

# imports tolerantes
try:
    from agente_narrativo.modulo_memoria import MemoriaNarrativa
    from agente_narrativo.modulo_esquema import EsquemaConceitual
    from agente_narrativo.modulo_identidade import IdentidadeNarrativa
except Exception:  # pragma: no cover
    from modulo_memoria import MemoriaNarrativa
    from modulo_esquema import EsquemaConceitual
    from modulo_identidade import IdentidadeNarrativa


class ModuloRedescricao:
    """
    - Detecta mudanças de definição (drift) e regista reflexões/tensões.
    - Expõe operações explícitas: reenquadrar/fundir/dividir, que escrevem no grafo.
    """

    def __init__(self, memoria: MemoriaNarrativa, esquema: EsquemaConceitual, identidade: IdentidadeNarrativa) -> None:
        self.memoria = memoria
        self.esquema = esquema
        self.identidade = identidade

    # ----------------- varredura de mudanças -----------------

    def varrer_mudancas(self, conceitos: Optional[List[str]] = None) -> List[str]:
        """Procura conceitos cujo histórico tenha mudado e gera anotações narrativas."""
        if conceitos is None:
            conceitos = self.esquema.obter_conceitos()
        redescricoes: List[str] = []
        for c in conceitos:
            defs = self.esquema.obter_definicoes_conceito(c)
            if len(defs) >= 2:
                d_ant, d_atu = defs[-2], defs[-1]
                if d_ant.get("definicao") != d_atu.get("definicao"):
                    texto = (
                        f"O conceito '{c}' foi reenquadrado: '{d_ant.get('definicao','…')}' → "
                        f"'{d_atu.get('definicao','…')}'. Registo em {d_atu.get('timestamp','(s/ data)')}"
                    )
                    redescricoes.append(texto)
                    self.identidade.registar_reflexao(texto)
                    self.identidade.registar_tensao(f"Mudança no conceito '{c}'.")
        if redescricoes:
            narrativa = "\n".join(redescricoes)
            self.memoria.registar_evento(
                {"texto": narrativa, "tipo_mudanca": "conceitos"},
                tipo="redescricao",
                origem="agente",
                esquema=self.esquema,
            )
            self.identidade.atualizar_metanarrativa("Mudanças emergentes na autointerpretação.")
        return redescricoes

    # ----------------- operações explícitas -----------------

    def reenquadrar(self, conceito: str, nova_definicao: str, *, justificacao: Optional[str] = None) -> str:
        op = self.esquema.reenquadrar_conceito(conceito, nova_definicao, justificacao=justificacao)
        self.memoria.registar_evento(
            {"texto": f"Reenquadramento de '{conceito}'.", "op": op},
            tipo="operacao",
            origem="agente",
            esquema=self.esquema,
        )
        self.identidade.registar_reflexao(f"Reenquadrei '{conceito}': {nova_definicao}")
        return op

    def fundir(self, a: str, b: str, novo: str, *, justificacao: Optional[str] = None) -> str:
        op = self.esquema.fundir_conceitos(a, b, novo, justificacao=justificacao)
        self.memoria.registar_evento(
            {"texto": f"Fusão de '{a}' e '{b}' em '{novo}'.", "op": op},
            tipo="operacao",
            origem="agente",
            esquema=self.esquema,
        )
        self.identidade.registar_reflexao(f"Fundi '{a}' + '{b}' → '{novo}'.")
        return op

    def dividir(self, c: str, novos: List[str], *, justificacao: Optional[str] = None) -> str:
        op = self.esquema.dividir_conceito(c, novos, justificacao=justificacao)
        self.memoria.registar_evento(
            {"texto": f"Divisão de '{c}' → {novos}.", "op": op},
            tipo="operacao",
            origem="agente",
            esquema=self.esquema,
        )
        self.identidade.registar_reflexao(f"Dividi '{c}' → {novos}.")
        return op
