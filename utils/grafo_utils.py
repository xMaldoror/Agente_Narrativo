# grafo_utils.py
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

try:
    import networkx as nx
    from networkx.readwrite import json_graph
except Exception as e:  # pragma: no cover
    raise RuntimeError("Este módulo requer 'networkx'. Instale com: pip install networkx") from e


Timestamp = Union[str, datetime]


def _iso(dt: Optional[Timestamp] = None) -> str:
    if dt is None:
        return datetime.now().isoformat()
    if isinstance(dt, datetime):
        return dt.isoformat()
    return dt


def _append(lst: Optional[List[Dict[str, Any]]], item: Dict[str, Any]) -> List[Dict[str, Any]]:
    if lst is None:
        return [item]
    lst.append(item)
    return lst


class GrafoConceitual:
    """
    Grafo dirigido de conceitos/acontecimentos/enunciações com histórico, proveniência e arestas tipificadas.

    Conceitos-chave:
      - Nós têm: 'tipo', 'camada', 'historico' (lista de definições/mutações), 'proveniencia' (lista de eventos),
                 timestamps 'criado_em'/'atualizado_em'.
      - Arestas têm: 'tipo', 'estado' ('corrente'|'alternativa'), 'peso', 'confianca',
                     'justificacao', 'proveniencia', 'timestamp'.
      - Operações de redescrição (fundir/dividir/reenquadrar) são nós do tipo 'OperacaoRedescricao'.

    Persistência: exporta/importa em JSON (formato node-link do NetworkX), com versão de esquema.
    """

    VERSAO_ESQUEMA = "2.0"

    def __init__(self) -> None:
        self.grafo: nx.DiGraph = nx.DiGraph()
        # metadados do grafo
        self.grafo.graph["versao_esquema"] = self.VERSAO_ESQUEMA
        self.grafo.graph.setdefault("criado_em", _iso())
        self.grafo.graph["atualizado_em"] = _iso()

    # ---------------------------------------------------------------------
    # Utilidades internas
    # ---------------------------------------------------------------------

    def _touch(self) -> None:
        self.grafo.graph["atualizado_em"] = _iso()

    def _ensure_node(
        self,
        nome: str,
        tipo: str = "Conceito",
        camada: Optional[str] = None,
        definicao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> None:
        if nome not in self.grafo:
            self.grafo.add_node(
                nome,
                tipo=tipo,
                camada=camada or ("acontecimentos" if tipo == "Acontecimento" else "ontologia"),
                historico=[],
                proveniencia=[],
                criado_em=_iso(),
                atualizado_em=_iso(),
            )
        # se for redefinição de tipo/camada, preserva histórico mas atualiza meta
        node = self.grafo.nodes[nome]
        if tipo and node.get("tipo") != tipo:
            node["tipo"] = tipo
        if camada and node.get("camada") != camada:
            node["camada"] = camada
        if definicao:
            self._registrar_definicao(nome, definicao, proveniencia)
        if proveniencia:
            node["proveniencia"] = _append(node.get("proveniencia"), {**proveniencia, "timestamp": _iso()})
        node["atualizado_em"] = _iso()
        self._touch()

    def _registrar_definicao(
        self,
        nome: str,
        definicao: str,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> None:
        self._ensure_node(nome)  # garante existência
        hist = self.grafo.nodes[nome].setdefault("historico", [])
        hist.append(
            {
                "definicao": definicao,
                "timestamp": _iso(),
                "proveniencia": proveniencia or {},
            }
        )
        self.grafo.nodes[nome]["atualizado_em"] = _iso()
        self._touch()

    def _add_edge(
        self,
        origem: str,
        destino: str,
        tipo: str,
        estado: str = "corrente",
        peso: float = 1.0,
        confianca: Optional[float] = None,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
        **attrs: Any,
    ) -> None:
        if origem == destino:
            return
        self._ensure_node(origem)
        self._ensure_node(destino)
        data = {
            "tipo": tipo,
            "estado": estado,
            "peso": float(peso),
            "confianca": None if confianca is None else float(confianca),
            "justificacao": justificacao,
            "proveniencia": proveniencia or {},
            "timestamp": _iso(),
        }
        data.update(attrs or {})
        # Pode haver múltiplas arestas de mesmo tipo? Em DiGraph normal não há paralelas.
        # Estratégia: agregamos por última escrita; se quiser histórico de aresta, guarda 'anotacoes'
        existing = self.grafo.get_edge_data(origem, destino, default=None)
        if existing:
            # preserva um pequeno histórico
            historico = existing.get("historico", [])
            historico.append({k: existing.get(k) for k in data.keys()})
            data["historico"] = historico[-20:]  # evita crescimento infinito
        self.grafo.add_edge(origem, destino, **data)
        self._touch()

    # ---------------------------------------------------------------------
    # API pública - Nós
    # ---------------------------------------------------------------------

    def adicionar_conceito(
        self,
        nome: str,
        definicao: Optional[str] = None,
        *,
        tipo: str = "Conceito",
        camada: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Adiciona (ou garante) um nó. Se 'definicao' for passada, entra no histórico.
        """
        self._ensure_node(nome, tipo=tipo, camada=camada, definicao=definicao, proveniencia=proveniencia)

    def atualizar_definicao(
        self, nome: str, definicao: str, *, proveniencia: Optional[Dict[str, Any]] = None
    ) -> None:
        self._registrar_definicao(nome, definicao, proveniencia=proveniencia)

    # ---------------------------------------------------------------------
    # API pública - Arestas/Relacionamentos
    # ---------------------------------------------------------------------

    def relacionar(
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
        """
        Cria/atualiza relação tipificada entre 'origem' -> 'destino'.
        """
        self._add_edge(
            origem,
            destino,
            tipo=tipo,
            estado=estado,
            peso=peso,
            confianca=confianca,
            justificacao=justificacao,
            proveniencia=proveniencia,
            **attrs,
        )

    # ---------------------------------------------------------------------
    # Operações de redescrição
    # ---------------------------------------------------------------------

    def _registrar_operacao(
        self,
        op_tipo: str,
        descricao: str,
        envolvido: Iterable[str],
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        op_id = f"op::{op_tipo}::{_iso()}"
        self._ensure_node(
            op_id,
            tipo="OperacaoRedescricao",
            camada="operacoes",
            definicao=descricao,
            proveniencia=proveniencia,
        )
        for n in envolvido:
            if n in self.grafo:
                self._add_edge(op_id, n, tipo="incide_sobre", justificacao=justificacao, proveniencia=proveniencia)
        return op_id

    def fundir_conceitos(
        self,
        a: str,
        b: str,
        novo: str,
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Funde dois conceitos em um novo. Nó 'novo' herda arestas de 'a' e 'b'.
        Marca nós antigos com atributo 'estado'='fundido' e cria arestas 'funde' e 'substituido_por'.
        Retorna o ID da operação registrada.
        """
        self._ensure_node(a)
        self._ensure_node(b)
        self._ensure_node(novo)

        op_id = self._registrar_operacao(
            "fundir", f"Fusão de '{a}' + '{b}' -> '{novo}'", [a, b, novo], justificacao, proveniencia
        )

        # herdar arestas de entrada/saída
        for u, _, data in list(self.grafo.in_edges(a, data=True)):
            self._add_edge(u, novo, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})
        for _, v, data in list(self.grafo.out_edges(a, data=True)):
            self._add_edge(novo, v, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})
        for u, _, data in list(self.grafo.in_edges(b, data=True)):
            self._add_edge(u, novo, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})
        for _, v, data in list(self.grafo.out_edges(b, data=True)):
            self._add_edge(novo, v, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})

        # marca nós antigos
        self.grafo.nodes[a]["estado"] = "fundido"
        self.grafo.nodes[b]["estado"] = "fundido"
        self._add_edge(a, novo, tipo="substituido_por", justificacao=justificacao, proveniencia=proveniencia)
        self._add_edge(b, novo, tipo="substituido_por", justificacao=justificacao, proveniencia=proveniencia)
        self._add_edge(novo, a, tipo="funde", justificacao=justificacao, proveniencia=proveniencia)
        self._add_edge(novo, b, tipo="funde", justificacao=justificacao, proveniencia=proveniencia)
        return op_id

    def dividir_conceito(
        self,
        c: str,
        novos: List[str],
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Divide um conceito 'c' em conceitos listados em 'novos'. Arestas de 'c' são copiadas para cada novo.
        Marca 'c' com 'estado'='dividido'. Retorna o ID da operação.
        """
        self._ensure_node(c)
        for n in novos:
            self._ensure_node(n)

        op_id = self._registrar_operacao(
            "dividir", f"Divisão de '{c}' -> {novos}", [c] + list(novos), justificacao, proveniencia
        )

        in_edges = list(self.grafo.in_edges(c, data=True))
        out_edges = list(self.grafo.out_edges(c, data=True))
        for n in novos:
            for u, _, data in in_edges:
                self._add_edge(u, n, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})
            for _, v, data in out_edges:
                self._add_edge(n, v, data.get("tipo", "relaciona"), **{k: v for k, v in data.items() if k not in ('historico','tipo')})
            self._add_edge(n, c, tipo="divide", justificacao=justificacao, proveniencia=proveniencia)

        self.grafo.nodes[c]["estado"] = "dividido"
        for n in novos:
            self._add_edge(c, n, tipo="substituido_por", justificacao=justificacao, proveniencia=proveniencia)
        return op_id

    def reenquadrar_conceito(
        self,
        c: str,
        nova_definicao: str,
        *,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Atualiza a definição de 'c' e registra operação de redescrição ('reenquadrar').
        """
        self._ensure_node(c)
        self._registrar_definicao(c, nova_definicao, proveniencia)
        op_id = self._registrar_operacao(
            "reenquadrar", f"Reenquadramento de '{c}'", [c], justificacao, proveniencia
        )
        self._add_edge(op_id, c, tipo="reenquadra", justificacao=justificacao, proveniencia=proveniencia)
        return op_id

    # ---------------------------------------------------------------------
    # Hipóteses (concorrentes)
    # ---------------------------------------------------------------------

    def registrar_hipotese(
        self,
        anotacao_id: str,
        conceitos: Iterable[str],
        *,
        confianca: Optional[float] = None,
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Cria um nó 'Hipotese::<anotacao_id>::<t>' ligado à anotação e aos conceitos propostos.
        """
        hip_id = f"Hipotese::{anotacao_id}::{_iso()}"
        self._ensure_node(hip_id, tipo="Hipotese", camada="discurso", definicao=f"Hipótese para {anotacao_id}")
        self._ensure_node(anotacao_id, tipo="Anotacao", camada="discurso")
        self._add_edge(hip_id, anotacao_id, tipo="hipotetiza_sobre", justificacao=justificacao, proveniencia=proveniencia)
        for c in conceitos:
            self._ensure_node(c)
            self._add_edge(
                hip_id, c, tipo="propõe", confianca=confianca, justificacao=justificacao, proveniencia=proveniencia
            )
        return hip_id

    def escolher_hipotese_corrente(
        self,
        anotacao_id: str,
        hip_id: Optional[str] = None,
        *,
        regra: str = "caridade",
        justificacao: Optional[str] = None,
        proveniencia: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Marca uma única hipótese (entre as que incidem sobre 'anotacao_id') como 'corrente'.
        Se hip_id for None, escolhe por regra ('caridade' = maior confianca/maior grau de apoio).
        """
        # Desmarca as atuais
        candidatos = []
        for u, v, data in self.grafo.in_edges(anotacao_id, data=True):
            if data.get("tipo") == "hipotetiza_sobre":
                candidatos.append(u)
        if not candidatos:
            return None

        if hip_id is None:
            # heurística simples: maior média de confiança nas arestas 'propõe'
            best = None
            best_score = -1.0
            for h in candidatos:
                props = [d for _, __, d in self.grafo.out_edges(h, data=True) if d.get("tipo") == "propõe"]
                if not props:
                    continue
                score = sum([p.get("confianca") or 0.0 for p in props]) / len(props)
                if score > best_score:
                    best_score = score
                    best = h
            hip_id = best or candidatos[0]

        # Atualiza estados
        for h in candidatos:
            self.grafo.nodes[h]["estado"] = "alternativa"
        self.grafo.nodes[hip_id]["estado"] = "corrente"
        self._add_edge(
            hip_id,
            anotacao_id,
            tipo="escolhida_por",
            justificacao=justificacao or f"Regra: {regra}",
            proveniencia=proveniencia,
        )
        return hip_id

    # ---------------------------------------------------------------------
    # Persistência
    # ---------------------------------------------------------------------

    def exportar_para_json(self, caminho: str) -> None:
        """
        Exporta o grafo para JSON (node-link), incluindo metadados e versão do esquema.
        """
        os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
        self.grafo.graph["atualizado_em"] = _iso()
        data = json_graph.node_link_data(self.grafo)
        data["_meta"] = {"versao_esquema": self.VERSAO_ESQUEMA, "exportado_em": _iso()}
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def carregar_de_json(self, caminho: str) -> None:
        """
        Carrega de arquivo JSON. Em caso de erro, mantém grafo vazio.
        """
        try:
            if os.path.exists(caminho):
                with open(caminho, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.grafo = json_graph.node_link_graph(data, directed=True, multigraph=False)
                # normaliza metadados
                self.grafo.graph.setdefault("versao_esquema", data.get("_meta", {}).get("versao_esquema", "1.x"))
                self._touch()
            else:
                self.grafo = nx.DiGraph()
                self.grafo.graph["versao_esquema"] = self.VERSAO_ESQUEMA
                self._touch()
        except Exception as e:
            print(f"[GrafoConceitual] Erro ao carregar '{caminho}': {e}")
            self.grafo = nx.DiGraph()
            self.grafo.graph["versao_esquema"] = self.VERSAO_ESQUEMA
            self._touch()

    # ---------------------------------------------------------------------
    # Consultas auxiliares
    # ---------------------------------------------------------------------

    def obter_conceitos(self, tipo: Optional[str] = None) -> List[str]:
        if tipo is None:
            return list(self.grafo.nodes)
        return [n for n, d in self.grafo.nodes(data=True) if d.get("tipo") == tipo]

    def obter_relacoes(self, tipo: Optional[str] = None) -> List[Tuple[str, str, Dict[str, Any]]]:
        if tipo is None:
            return list(self.grafo.edges(data=True))
        return [(u, v, d) for u, v, d in self.grafo.edges(data=True) if d.get("tipo") == tipo]

    def obter_definicoes(self, nome: str) -> List[Dict[str, Any]]:
        if nome in self.grafo.nodes:
            return list(self.grafo.nodes[nome].get("historico", []))
        return []

    def grau(self, nome: str) -> int:
        if nome not in self.grafo:
            return 0
        return self.grafo.degree(nome)

    def existe(self, nome: str) -> bool:
        return nome in self.grafo

    # ---------------------------------------------------------------------
    # Exportações utilitárias (p/ depuração)
    # ---------------------------------------------------------------------

    def como_dict(self) -> Dict[str, Any]:
        """
        Retorna uma visão simplificada do grafo (para logs/testes).
        """
        return {
            "meta": dict(self.grafo.graph),
            "nodes": {n: dict(d) for n, d in self.grafo.nodes(data=True)},
            "edges": [(u, v, dict(d)) for u, v, d in self.grafo.edges(data=True)],
        }
