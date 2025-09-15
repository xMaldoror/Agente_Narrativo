import tkinter as tk
from tkinter import scrolledtext, messagebox
from tkinter import ttk

# --- imports opcionais (no-ops se módulos não existirem) ---
try:
    from analise_dados.modulo_analise_dados import registar_interacao  # logging externo
except Exception:
    def registar_interacao(*args, **kwargs):
        pass

try:
    from interface.reset_agente import executar_reset  # reset externo
except Exception:
    def executar_reset():
        return

# núcleo do agente
from agente_narrativo.modulo_narrativo import AgenteNarrativo


class PacoteDialog(tk.Toplevel):
    """Popup simples para recolher título (opcional) e texto do pacote."""
    def __init__(self, master):
        super().__init__(master)
        self.title("Introduzir Pacote")
        self.geometry("600x400")
        self.resizable(True, True)
        self.resultado = None

        frm = ttk.Frame(self, padding=10)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="Título (opcional):").pack(anchor="w")
        self.ent_titulo = ttk.Entry(frm)
        self.ent_titulo.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(frm, text="Texto do pacote:").pack(anchor="w")
        self.txt = tk.Text(frm, wrap=tk.WORD, height=15)
        self.txt.pack(fill=tk.BOTH, expand=True)

        btns = ttk.Frame(frm)
        btns.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(btns, text="Cancelar", command=self._cancelar).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btns, text="Introduzir", command=self._ok).pack(side=tk.RIGHT)

        self.bind("<Escape>", lambda e: self._cancelar())
        self.transient(master)
        self.grab_set()
        self.ent_titulo.focus_set()

    def _ok(self):
        titulo = self.ent_titulo.get().strip() or None
        texto = self.txt.get("1.0", tk.END).strip()
        if not texto:
            messagebox.showwarning("Atenção", "O texto do pacote está vazio.")
            return
        self.resultado = {"titulo": titulo, "texto": texto}
        self.destroy()

    def _cancelar(self):
        self.resultado = None
        self.destroy()


class InterfaceTkinter:
    def __init__(self):
        self.agente = AgenteNarrativo()
        self.root = tk.Tk()
        self.root.title("Agente Narrativo com Ética Emergente")
        self.root.geometry("820x640")

        # --- área de conversa ---
        self.texto_display = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, height=26, font=("Arial", 11))
        self.texto_display.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        # --- linha de entrada + botões ---
        linha = ttk.Frame(self.root)
        linha.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.entrada = ttk.Entry(linha)
        self.entrada.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entrada.bind("<Return>", self.enviar_input)

        ttk.Button(linha, text="Enviar", command=self.enviar_input).pack(side=tk.LEFT, padx=6)
        ttk.Button(linha, text="Introduzir Pacote", command=self.introduzir_pacote).pack(side=tk.LEFT)
        ttk.Button(linha, text="Estado", command=self.mostrar_estado).pack(side=tk.LEFT, padx=6)
        ttk.Button(linha, text="Reiniciar", command=self.reiniciar).pack(side=tk.LEFT)

        self._append(f"Agente iniciado. Pode começar a interagir.\n")

    # --- helpers UI ---
    def _append(self, texto: str):
        self.texto_display.insert(tk.END, texto + ("\n" if not texto.endswith("\n") else ""))
        self.texto_display.see(tk.END)

    # --- ações ---
    def enviar_input(self, event=None):
        entrada = self.entrada.get().strip()
        if not entrada:
            return
        self._append(f"Você: {entrada}\n")
        resposta = self.agente.interagir(entrada)
        self._append(f"Agente: {resposta}\n")
        self.entrada.delete(0, tk.END)
        registar_interacao(entrada, resposta)

    def introduzir_pacote(self):
        dlg = PacoteDialog(self.root)
        self.root.wait_window(dlg)
        if not dlg.resultado:
            return
        titulo = dlg.resultado["titulo"]
        texto = dlg.resultado["texto"]

        try:
            impacto = self.agente.processar_pacote(texto, titulo=titulo)
            titulo_txt = impacto.get("titulo") or "pacote_textual"
            novos_conceitos = impacto.get("novos_conceitos", [])
            relacoes = impacto.get("relacoes_propostas", [])
            redescricoes = impacto.get("redescricoes", [])

            self._append(f"[Pacote] {titulo_txt}\n"
                         f"- Novos conceitos: {', '.join(sorted(novos_conceitos)) or '—'}\n"
                         f"- Relações propostas: {', '.join([f'{o} {t} {d}' for o,t,d in relacoes]) or '—'}\n"
                         f"- Redescrições: {len(redescricoes)}\n")
        except Exception as e:
            messagebox.showerror("Erro ao processar pacote", str(e))

    def mostrar_estado(self):
        ident = self.agente.identidade_atual()
        metas = ident.get("metanarrativas", [])
        tens = ident.get("tensoes", [])
        msg = []
        if metas:
            msg.append("Metanarrativas recentes:")
            for m in metas:
                msg.append(f" • {m.get('descricao','')} ({m.get('timestamp','')})")
        if tens:
            msg.append("\nPontos de tensão recentes:")
            for t in tens:
                msg.append(f" • {t.get('descricao','')} ({t.get('timestamp','')})")
        if not msg:
            msg = ["Sem registos identitários recentes."]
        messagebox.showinfo("Identidade atual", "\n".join(msg))

    def reiniciar(self):
        resposta = messagebox.askyesno("Reiniciar", "Deseja apagar a memória e reiniciar o agente?")
        if not resposta:
            return
        try:
            executar_reset()
            self.agente = AgenteNarrativo()
            self.texto_display.delete(1.0, tk.END)
            self._append("Agente reiniciado. Memória e cache apagadas.\n")
        except Exception as e:
            erro = f"[Erro ao reiniciar: {str(e)}]\n"
            self._append(erro)
            messagebox.showerror("Erro", "Ocorreu um problema ao reiniciar o agente.\n\n" + str(e))

    def executar(self):
        self.root.mainloop()

