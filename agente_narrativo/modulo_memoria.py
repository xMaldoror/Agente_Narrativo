# modulo_memoria.py
from __future__ import annotations

import json
from datetime import datetime
import os
from typing import List, Optional, Any, Dict

# Imports tolerantes a diferentes layouts de projeto
try:
    from agente_narrativo.modulo_esquema import EsquemaConceitual
except Exception:  # pragma: no cover
    from modulo_esquema import EsquemaConceitual  # fallback

CAMINHO_MEMORIA = os.path.join("base_dados", "memoria.json")


class MemoriaNarrativa:
    """
    Memória cronológica de eventos com metadados.
    - descricao: str ou dict (ex.: {"texto": "...", ...})
    - registar_evento devolve o timestamp (para encadeamento via responde_a)
    - (Opcional) integra com o EsquemaConceitual criando nós de 'Anotacao' e 'Acontecimento'.
    """

    def __init__(self, caminho: str = CAMINHO_MEMORIA, autossalvar: bool = True) -> None:
        self.caminho = caminho
        self.autossalvar = autossalvar
        self.eventos: List[Dict[str, Any]] = []
        self._carregar()

    # ---------------------------------------------------------
    # Persistência
    # ---------------------------------------------------------

    def _carregar(self) -> None:
        try:
            if os.path.exists(self.caminho):
                with open(self.caminho, "r", encoding="utf-8") as f:
                    self.eventos = json.load(f)
            else:
                os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)
                self.eventos = []
        except Exception:
            self.eventos = []

    def salvar(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)
            with open(self.caminho, "w", encoding="utf-8") as f:
                json.dump(self.eventos, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[MemoriaNarrativa] Erro a salvar: {e}")

    def limpar(self) -> None:
        self.eventos = []
        if self.autossalvar:
            self.salvar()

    def _auto(self) -> None:
        if self.autossalvar:
            self.salvar()

    # ---------------------------------------------------------
    # API
    # ---------------------------------------------------------

    def registar_evento(
        self,
        descricao: Any,
        *,
        tipo: str = "interacao",
        origem: str = "utilizador",
        responde_a: Optional[str] = None,
        pacote: Optional[Dict[str, Any]] = None,
        esquema: Optional[EsquemaConceitual] = None,
    ) -> str:
        """
        Regista um evento e (opcionalmente) espelha no grafo como Anotação+Acontecimento.
        Retorna o timestamp (ID prático para encadear 'responde_a').
        """
        ts = datetime.now().isoformat()
        evento = {
            "timestamp": ts,
            "tipo": tipo,
            "origem": origem,
            "descricao": descricao,
            "responde_a": responde_a,
            "pacote": pacote or {},
        }
        self.eventos.append(evento)
        self._auto()

        # --- espelhamento opcional no grafo ---
        if esquema is not None:
            try:
                # nós
                anot_id = f"Anotacao::{ts}"
                ev_id = f"Evento::{ts}"
                texto = self._renderizar_descricao(descricao)
                esquema.adicionar_conceito(
                    anot_id,
                    definicao=f"{tipo}/{origem}: {texto[:160]}",
                    tipo="Anotacao",
                    camada="discurso",
                    proveniencia={"fonte": origem, "timestamp": ts},
                )
                esquema.adicionar_conceito(
                    ev_id,
                    definicao=f"Acontecimento derivado de {anot_id}",
                    tipo="Acontecimento",
                    camada="acontecimentos",
                    proveniencia={"fonte": origem, "timestamp": ts},
                )
                # ligação da anotação ao acontecimento
                esquema.relacionar_conceitos(
                    anot_id,
                    ev_id,
                    tipo="anota",
                    justificacao="Evento registado na memória",
                    proveniencia={"timestamp": ts},
                )
                if responde_a:
                    esquema.relacionar_conceitos(
                        f"Anotacao::{responde_a}",
                        anot_id,
                        tipo="responde_a",
                        justificacao="Encadeamento de interação",
                        proveniencia={"timestamp": ts},
                    )
            except Exception as e:
                print(f"[MemoriaNarrativa] Aviso: falha ao espelhar no grafo: {e}")
        return ts

    def listar_eventos(self, ultimos: Optional[int] = None, incluir_tipos: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        eventos = self.eventos
        if incluir_tipos:
            eventos = [e for e in eventos if e.get("tipo") in incluir_tipos]
        if ultimos is not None:
            eventos = eventos[-ultimos:]
        return eventos

    def _renderizar_descricao(self, descricao: Any) -> str:
        if isinstance(descricao, dict):
            return descricao.get("texto") or json.dumps(descricao, ensure_ascii=False)
        return str(descricao)

    def como_texto(
        self,
        *,
        janela: Optional[int] = 15,
        incluir_tipos: Optional[List[str]] = None,
    ) -> str:
        eventos = self.listar_eventos(ultimos=janela, incluir_tipos=incluir_tipos)
        linhas = []
        for e in eventos:
            desc = self._renderizar_descricao(e.get("descricao"))
            linhas.append(f"[{e.get('timestamp')}] ({e.get('tipo')}/{e.get('origem')}) {desc}")
        return "\n".join(linhas)
