# modulo_identidade.py
from __future__ import annotations

import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

CAMINHO_IDENTIDADE = os.path.join("base_dados", "identidade.json")


class IdentidadeNarrativa:
    """
    Identidade narrativa leve: metanarrativas, tensões e reflexões.
    Guarda também métricas simples de saliência (opcional).
    """

    def __init__(self, caminho: str = CAMINHO_IDENTIDADE, autossalvar: bool = True) -> None:
        self.caminho = caminho
        self.autossalvar = autossalvar
        self.perfil: Dict[str, Any] = {
            "metanarrativas": [],   # [{descricao, timestamp}]
            "tensoes": [],          # [{descricao, timestamp}]
            "historico_identidade": [],  # [{texto, timestamp}]
            "saliencias": {},       # {conceito: score}
        }
        self._carregar()

    # ---------------- Persistência ----------------

    def _carregar(self) -> None:
        try:
            if os.path.exists(self.caminho):
                with open(self.caminho, "r", encoding="utf-8") as f:
                    self.perfil = json.load(f)
            else:
                os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)
        except Exception:
            pass

    def salvar(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)
            with open(self.caminho, "w", encoding="utf-8") as f:
                json.dump(self.perfil, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[IdentidadeNarrativa] Erro a salvar: {e}")

    def _auto(self) -> None:
        if self.autossalvar:
            self.salvar()

    # ---------------- API narrativa ----------------

    def registar_reflexao(self, texto: str) -> None:
        self.perfil.setdefault("historico_identidade", []).append({
            "texto": texto,
            "timestamp": datetime.now().isoformat(),
        })
        self._auto()

    def registar_tensao(self, descricao: str) -> None:
        self.perfil.setdefault("tensoes", []).append({
            "descricao": descricao,
            "timestamp": datetime.now().isoformat(),
        })
        self._auto()

    def atualizar_metanarrativa(self, descricao: str) -> None:
        self.perfil.setdefault("metanarrativas", []).append({
            "descricao": descricao,
            "timestamp": datetime.now().isoformat(),
        })
        self._auto()

    def atualizar_saliencias(self, saliencias: Dict[str, float]) -> None:
        self.perfil["saliencias"] = saliencias
        self._auto()

    # ---------------- Leitura ----------------

    def obter_identidade_atual(self) -> Dict[str, Any]:
        return self.perfil

    def limpar(self) -> None:
        self.perfil = {
            "metanarrativas": [],
            "tensoes": [],
            "historico_identidade": [],
            "saliencias": {},
        }
        self._auto()
