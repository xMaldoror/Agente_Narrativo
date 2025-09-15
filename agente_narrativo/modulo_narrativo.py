# modulo_narrativo.py
from __future__ import annotations

"""
Módulo Narrativo (versão intriga-configuradora)

Objetivo
--------
Gerar respostas narrativas a partir de uma *configuração da intriga* (mise en intrigue)
que articula identidade, memória e grafo conceitual numa totalidade coerente. Esta versão
elimina a etapa anterior de "plano JSON" e produz **um único prompt emergente** para o LLM.

Fluxo
-----
1) Regista a entrada na Memória.
2) Constrói um *snapshot* mínimo (eventos recentes, léxico e relações salientes, medidas).
3) Configura a *intriga* a partir do snapshot (tensão, linha temporal, conceitos, fios, conflitos).
4) Gera o **prompt emergente** (único) e chama o LLM (Ollama).
5) Valida levemente a saída (IDs e léxico) e regista a resposta.
6) Aciona redescrição (varredura de mudanças no esquema/identidade).

Dependências
------------
- Ollama (CLI) para invocação local do modelo (padrão: "mistral").
- networkx para medidas simples sobre o grafo conceitual.
"""

import re
import json
import subprocess
from datetime import datetime
from typing import List, Optional, Dict, Any

import networkx as nx

# Imports tolerantes a diferentes layouts
try:
    from agente_narrativo.modulo_memoria import MemoriaNarrativa
    from agente_narrativo.modulo_esquema import EsquemaConceitual
    from agente_narrativo.modulo_identidade import IdentidadeNarrativa
    from agente_narrativo.modulo_redescricao import ModuloRedescricao
except Exception:  # pragma: no cover
    from modulo_memoria import MemoriaNarrativa
    from modulo_esquema import EsquemaConceitual
    from modulo_identidade import IdentidadeNarrativa
    from modulo_redescricao import ModuloRedescricao


class ModuloNarrativo:
    """
    Gera respostas narrativas a partir de uma **intriga configuradora**,
    produzindo um **único prompt emergente** (sem plano JSON).

    A intriga organiza:
      - Tensão dominante (Identidade)
      - Linha temporal curta (Memória)
      - Conceitos salientes (Esquema/Grafo)
      - Fios explicativos (implica/justificado_por/participa_em)
      - Conflitos semânticos (contradiz; hipóteses concorrentes)
    """

    def __init__(
        self,
        memoria: MemoriaNarrativa,
        esquema: EsquemaConceitual,
        identidade: IdentidadeNarrativa,
        modelo_llm: str = "mistral",
    ) -> None:
        self.memoria = memoria
        self.esquema = esquema
        self.identidade = identidade
        self.modelo_llm = modelo_llm  # nome do modelo no Ollama
        self.redescricao = ModuloRedescricao(memoria, esquema, identidade)

    # ---------- Ciclo principal ----------

    def gerar_resposta(self, entrada_utilizador: str) -> str:
        # 0) Regista entrada
        ultimo_id = None
        if self.memoria.listar_eventos(ultimos=1):
            ultimo_id = self.memoria.listar_eventos(ultimos=1)[-1]["timestamp"]
        id_entrada = self.memoria.registar_evento(
            {"texto": entrada_utilizador},
            tipo="input",
            origem="utilizador",
            responde_a=ultimo_id,
            esquema=self.esquema,
        )

        # 1) Snapshot (memória + grafo + identidade)
        snap = self._construir_snapshot()

        # 2) Configura intriga funcionalista
        intriga = self._configurar_intriga(snap, entrada_utilizador)

        # 3) Gera prompt emergente único
        prompt = self.gerar_prompt_emergente(intriga, snap)

        # 4) Invoca LLM (Ollama)
        resposta = self._consultar_modelo(prompt)

        # 5) Verificação leve (IDs e léxico)
        resposta_ok = self._validar_resposta(resposta, snap)

        # 6) Regista saída
        self.memoria.registar_evento(
            {"texto": resposta_ok},
            tipo="output",
            origem="agente",
            responde_a=id_entrada,
            esquema=self.esquema,
        )

        # 7) Redescrição / Refiguração (varredura)
        self.redescricao.varrer_mudancas()

        return resposta_ok

    # ---------- Snapshot ----------

    def _construir_snapshot(self, janela: int = 20) -> Dict[str, Any]:
        """
        Recolhe uma janela de eventos e extrai:
          - léxico permitido (Conceitos) com mini-definições
          - relações de alto nível
          - medidas heurísticas (centralidade, intermediação, recência, drift, ressonância)
        """
        eventos = self.memoria.listar_eventos(ultimos=janela)
        ids = [e["timestamp"] for e in eventos]

        g = self.esquema.grafo.grafo  # networkx DiGraph

        # Léxico permitido: manter apenas 'Conceito' c/ mini-definição
        lexicon: Dict[str, str] = {}
        for n, d in g.nodes(data=True):
            if d.get("tipo") == "Conceito":
                mini = ""
                try:
                    mini = (d.get("historico", [{}])[-1].get("definicao") or "").strip()
                except Exception:
                    mini = (d.get("definicao") or "").strip()
                lexicon[n] = mini[:140]

        # Relações de alto nível para contexto da intriga
        rels = []
        for u, v, d in g.edges(data=True):
            t = d.get("tipo")
            if t in {"é_um", "parte_de", "contradiz", "implica", "justificado_por", "participa_em", "saliente_em"}:
                rels.append((u, t, v))

        medidas = self._medidas_heuristicas()

        return {
            "eventos": [{"id": f"Anotacao::{i}"} for i in ids],
            "lexicon": lexicon,
            "relacoes": rels,
            "medidas": medidas,
        }

    # ---------- Medidas ----------

    def _medidas_heuristicas(self) -> Dict[str, Dict[str, float]]:
        """
        Medidas simples para saliência: centralidade, intermediação,
        recência de definição, drift (mudança), ressonância (eco em identidade).
        """
        g = self.esquema.grafo.grafo
        if g.number_of_nodes() == 0:
            return {"centralidade": {}, "intermediacao": {}, "recencia": {}, "drift": {}, "resonancia": {}}

        deg = nx.degree_centrality(g)
        btw = nx.betweenness_centrality(g) if g.number_of_edges() > 1 else {n: 0.0 for n in g.nodes()}

        now = datetime.now()
        rec: Dict[str, float] = {}
        drift: Dict[str, float] = {}
        for n in g.nodes():
            try:
                defs = self.esquema.obter_definicoes_conceito(n)
            except Exception:
                defs = []

            # recência
            if defs:
                try:
                    dt = datetime.fromisoformat(defs[-1].get("timestamp", ""))
                except Exception:
                    dt = now
                rec[n] = max(0.0, (now - dt).total_seconds())
            else:
                rec[n] = float("inf")

            # drift (número de redefinições)
            drift[n] = float(len(defs) - 1) if defs else 0.0

        # ressonância: simples eco dos termos da identidade
        try:
            ident = self.identidade.obter_identidade_atual()
        except Exception:
            ident = {"metanarrativas": [], "tensoes": []}
        corpus = (
            " ".join([m.get("descricao", "") for m in ident.get("metanarrativas", [])])
            + " "
            + " ".join([t.get("descricao", "") for t in ident.get("tensoes", [])])
        ).lower()
        res = {n: sum(1 for s in n.lower().split() if s in corpus) for n in g.nodes()}

        return {
            "centralidade": {k: float(v) for k, v in deg.items()},
            "intermediacao": {k: float(v) for k, v in btw.items()},
            "recencia": rec,
            "drift": drift,
            "resonancia": res,
        }

    # ---------- Intriga: configuração ----------

    def _configurar_intriga(self, snap: Dict[str, Any], pedido: str) -> Dict[str, Any]:
        """
        Seleciona e estrutura os elementos da intriga:
        - Tensão dominante (identidade)
        - Linha temporal (últimos IDs)
        - Conceitos salientes (centralidade + recência + ressonância, invertendo recência)
        - Fios explicativos e Conflitos
        """
        try:
            ident = self.identidade.obter_identidade_atual()
        except Exception:
            ident = {}

        tensao = None
        try:
            if ident.get("tensoes"):
                tensao = ident["tensoes"][-1].get("descricao")
        except Exception:
            pass

        # Linha temporal (2–4 últimas anotações)
        eventos = snap.get("eventos", [])[-4:]
        linha_temporal = [e["id"] for e in eventos]

        # Conceitos salientes (centralidade + recência invertida + ressonância)
        m = snap.get("medidas", {})
        cent = m.get("centralidade", {})
        rec = m.get("recencia", {})
        res = m.get("resonancia", {})

        score: Dict[str, float] = {}
        for c in snap.get("lexicon", {}):
            s = cent.get(c, 0.0) + res.get(c, 0.0)
            # transformar recência (menor é melhor) para score positivo
            if rec.get(c) not in (None, float("inf")):
                try:
                    s += 1.0 / (1.0 + float(rec[c]))
                except Exception:
                    pass
            score[c] = s
        conceitos = sorted(score, key=score.get, reverse=True)[:6]

        # Fios e conflitos (subconjunto relevante)
        fios, conflitos = [], []
        for (u, t, v) in snap.get("relacoes", []):
            if u in conceitos or v in conceitos:
                if t in {"implica", "justificado_por", "participa_em"}:
                    fios.append((u, t, v))
                elif t == "contradiz":
                    conflitos.append((u, t, v))

        return {
            "tensao": tensao,
            "linha_temporal": linha_temporal,
            "conceitos": conceitos,
            "conflitos": conflitos[:4],
            "fios": fios[:6],
            "pedido": pedido,
        }

    # ---------- Prompt emergente ----------

    def gerar_prompt_emergente(self, intriga: Dict[str, Any], snap: Dict[str, Any]) -> str:
        lex = snap.get("lexicon", {})

        def mini(c: str) -> str:
            return (lex.get(c) or "")[:160]

        bloc_conceitos = "\n".join([f"- {c}: {mini(c)}" for c in intriga.get("conceitos", [])]) or "- (vazio)"
        bloc_fios = (
            "\n".join([f"- {u} —{t}→ {v}" for (u, t, v) in intriga.get("fios", [])]) or "- (nenhum fio explícito)"
        )
        bloc_conflitos = (
            "\n".join([f"- {u} ⟂ {v}" for (u, _, v) in intriga.get("conflitos", [])]) or "- (sem conflitos detectados)"
        )
        bloc_linha = " | ".join(intriga.get("linha_temporal", [])) or "(sem eventos recentes)"

        regras = (
            "REGRAS:\n"
            "1) Use apenas termos presentes no LÉXICO.\n"
            "2) Comece pela TENSÃO (se houver).\n"
            "3) Cite pelo menos 1 ID de evento entre colchetes [].\n"
            "4) Seja breve e coeso; foque na prática discursiva implícita no pedido.\n"
            "5) Se houver conflitos, explicite a opção por coerência e justifique com um FI(O).\n"
        )

        prompt = (
            "TAREFA: Produza uma resposta adequada à PRÁTICA DISCURSIVA pedida, "
            "configurando a intriga a partir dos elementos dados. "
            "Mantenha a resposta ancorada na memória (IDs) e no léxico permitido.\n\n"
            f"TENSÃO DOMINANTE: {intriga.get('tensao') or '(sem tensão explícita)'}\n"
            f"LINHA TEMPORAL: {bloc_linha}\n\n"
            f"LÉXICO (conceitos salientes):\n{bloc_conceitos}\n\n"
            f"FIOS EXPLICATIVOS:\n{bloc_fios}\n\n"
            f"CONFLITOS/COMPETIÇÕES DE SENTIDO:\n{bloc_conflitos}\n\n"
            f"PEDIDO DO UTILIZADOR:\n{intriga.get('pedido','')}\n\n"
            f"{regras}\n"
            "RESPOSTA:"
        )
        return prompt

    # ---------- Invocação robusta ao LLM ----------

    def _consultar_modelo(self, prompt: str) -> str:
        try:
            resultado = subprocess.run(
                ["ollama", "run", self.modelo_llm],
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            saida = (resultado.stdout or "").strip()
            if resultado.returncode != 0:
                erro = (resultado.stderr or "").strip()
                return f"[Erro LLM {resultado.returncode}] {erro if erro else 'Sem mensagem de erro.'}"
            return saida if saida else "[LLM sem saída]"
        except Exception as e:
            return f"[Erro ao invocar LLM: {e}]"

    # ---------- Verificação leve de saída ----------

    def _validar_resposta(self, texto: str, snap: Dict[str, Any]) -> str:
        ids_validos = {e["id"] for e in snap.get("eventos", [])}
        # garante pelo menos 1 citação de ID se existirem eventos
        if ids_validos and "[" not in texto:
            texto = f"[{sorted(ids_validos)[-1]}] " + texto

        # heurística: alerta se muitos termos capitalizados não estão no léxico
        lex = set(snap.get("lexicon", {}).keys())
        caps = set(re.findall(r"\b[A-ZÁÉÍÓÚÂÊÎÔÛÀÇ][a-zà-ú]{2,}\b", texto))
        fora = {w for w in caps if w not in lex}
        if len(fora) > 5:
            texto += "\n\n[nota: possíveis termos fora do léxico permitido]"
        return texto
