"""
gui.py — uma interface gráfica (GUI) simples para o ByteCrack.

Por que tkinter?
    O tkinter já vem junto com o Python (biblioteca padrão), então mantemos a
    promessa do projeto: NADA para instalar com pip. No Windows e no macOS ele
    vem de fábrica; em algumas distribuições Linux pode ser preciso instalar o
    pacote do sistema `python3-tk`.

O que esta tela faz?
    Expõe, de forma visual, os mesmos três comandos da linha de comando:

        Quebrar      -> ataque de dicionário (com detecção automática de algoritmo)
        Gerar hash   -> calcula o hash de um texto
        Identificar  -> adivinha o algoritmo pelo comprimento do hash

    A CLI continua funcionando exatamente como antes; a GUI é só outra "porta
    de entrada" para o mesmo motor (os módulos hashing.py e dictionary.py).

Como a GUI não trava durante um ataque longo:
    O ataque de dicionário pode demorar. Se rodássemos ele na mesma thread da
    interface, a janela "congelaria". Por isso o ataque roda numa thread
    separada e se comunica com a interface por uma fila (queue). A thread só
    coloca mensagens na fila; quem mexe nos widgets é sempre a thread principal.
"""

import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from .hashing import (
    ALGORITMOS_SUPORTADOS,
    algoritmos_candidatos,
    calcular_hash,
    identificar_por_comprimento,
)
from .dictionary import ataque_de_dicionario_multi, contar_linhas

# Texto mostrado no seletor de algoritmo quando o usuário quer que o ByteCrack
# descubra o algoritmo sozinho.
OPCAO_AUTO = "Detectar automaticamente"

AVISO = (
    "Uso educacional e autorizado. Quebre apenas hashes seus ou que você "
    "tem permissão explícita para testar."
)


class AplicativoByteCrack:
    """Monta a janela e liga os botões ao motor do ByteCrack."""

    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("ByteCrack — quebrador de hash educacional")
        raiz.minsize(640, 520)

        # Fila usada pela thread do ataque para falar com a interface.
        self.fila = queue.Queue()
        self.thread_ataque = None

        caderno = ttk.Notebook(raiz)
        caderno.pack(fill="both", expand=True, padx=10, pady=10)

        self.aba_quebrar = ttk.Frame(caderno)
        self.aba_hash = ttk.Frame(caderno)
        self.aba_identificar = ttk.Frame(caderno)
        caderno.add(self.aba_quebrar, text="Quebrar")
        caderno.add(self.aba_hash, text="Gerar hash")
        caderno.add(self.aba_identificar, text="Identificar")

        self._montar_aba_quebrar(self.aba_quebrar)
        self._montar_aba_hash(self.aba_hash)
        self._montar_aba_identificar(self.aba_identificar)

        ttk.Label(raiz, text=AVISO, foreground="#a33", wraplength=620).pack(
            fill="x", padx=10, pady=(0, 10)
        )

        # Começa a checar a fila periodicamente (a cada 100 ms).
        self.raiz.after(100, self._processar_fila)

    # ------------------------------------------------------------------ #
    # Aba "Quebrar" (ataque de dicionário)
    # ------------------------------------------------------------------ #
    def _montar_aba_quebrar(self, aba):
        quadro = ttk.Frame(aba)
        quadro.pack(fill="x", padx=10, pady=10)

        ttk.Label(quadro, text="Hash alvo:").grid(row=0, column=0, sticky="w")
        self.entrada_hash = ttk.Entry(quadro, width=64)
        self.entrada_hash.grid(row=0, column=1, columnspan=2, sticky="we", pady=3)

        ttk.Label(quadro, text="Algoritmo:").grid(row=1, column=0, sticky="w")
        self.combo_algo = ttk.Combobox(
            quadro,
            state="readonly",
            values=[OPCAO_AUTO] + sorted(ALGORITMOS_SUPORTADOS),
        )
        self.combo_algo.current(0)
        self.combo_algo.grid(row=1, column=1, columnspan=2, sticky="we", pady=3)

        ttk.Label(quadro, text="Wordlist:").grid(row=2, column=0, sticky="w")
        self.entrada_wordlist = ttk.Entry(quadro, width=50)
        self.entrada_wordlist.grid(row=2, column=1, sticky="we", pady=3)
        ttk.Button(quadro, text="Procurar…", command=self._escolher_wordlist).grid(
            row=2, column=2, sticky="we", padx=(6, 0)
        )

        ttk.Label(quadro, text="Salt (opcional):").grid(row=3, column=0, sticky="w")
        self.entrada_salt = ttk.Entry(quadro, width=30)
        self.entrada_salt.grid(row=3, column=1, sticky="we", pady=3)

        ttk.Label(quadro, text="Modo do salt:").grid(row=4, column=0, sticky="w")
        self.combo_modo = ttk.Combobox(
            quadro, state="readonly", values=["sufixo", "prefixo"]
        )
        self.combo_modo.current(0)
        self.combo_modo.grid(row=4, column=1, sticky="w", pady=3)

        quadro.columnconfigure(1, weight=1)

        self.botao_quebrar = ttk.Button(
            aba, text="Quebrar", command=self._iniciar_quebra
        )
        self.botao_quebrar.pack(padx=10, pady=(0, 6), anchor="w")

        self.progresso = ttk.Progressbar(aba, mode="determinate")
        self.progresso.pack(fill="x", padx=10, pady=(0, 6))

        self.log = tk.Text(aba, height=12, wrap="word", state="disabled")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _escolher_wordlist(self):
        caminho = filedialog.askopenfilename(
            title="Escolha a wordlist",
            filetypes=[("Arquivos de texto", "*.txt"), ("Todos", "*.*")],
        )
        if caminho:
            self.entrada_wordlist.delete(0, tk.END)
            self.entrada_wordlist.insert(0, caminho)

    def _escrever_log(self, texto):
        """Acrescenta uma linha na área de log (que fica somente-leitura)."""
        self.log.configure(state="normal")
        self.log.insert(tk.END, texto + "\n")
        self.log.see(tk.END)
        self.log.configure(state="disabled")

    def _limpar_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", tk.END)
        self.log.configure(state="disabled")

    def _iniciar_quebra(self):
        """Valida os campos e dispara o ataque numa thread separada."""
        if self.thread_ataque and self.thread_ataque.is_alive():
            return  # já tem um ataque rodando

        hash_alvo = self.entrada_hash.get().strip()
        caminho_wordlist = self.entrada_wordlist.get().strip()
        escolha_algo = self.combo_algo.get()
        salt = self.entrada_salt.get()
        modo_salt = self.combo_modo.get()

        self._limpar_log()

        if not hash_alvo:
            self._escrever_log("[!] Informe o hash alvo.")
            return
        if not caminho_wordlist:
            self._escrever_log("[!] Escolha uma wordlist.")
            return
        if not os.path.isfile(caminho_wordlist):
            self._escrever_log(f"[!] Wordlist não encontrada: {caminho_wordlist}")
            return

        # "Detectar automaticamente" vira "sem algoritmo escolhido".
        algo_escolhido = None if escolha_algo == OPCAO_AUTO else escolha_algo
        try:
            algoritmos, auto = algoritmos_candidatos(hash_alvo, algo_escolhido)
        except ValueError as erro:
            self._escrever_log(f"[!] {erro}")
            return

        self._escrever_log(f"[*] Alvo:      {hash_alvo}")
        if auto:
            self._escrever_log(
                f"[*] Algoritmo: detecção automática pelo comprimento "
                f"({len(hash_alvo)} caracteres)"
            )
            self._escrever_log(f"[*] Candidatos: {', '.join(algoritmos)}")
        else:
            self._escrever_log(f"[*] Algoritmo: {algoritmos[0]}")
        if salt:
            self._escrever_log(f"[*] Salt:      '{salt}' (modo: {modo_salt})")

        self.botao_quebrar.configure(state="disabled")
        self.progresso.configure(value=0)

        # A thread NÃO mexe em widgets: só joga mensagens na fila.
        self.thread_ataque = threading.Thread(
            target=self._trabalho_de_quebra,
            args=(hash_alvo, caminho_wordlist, algoritmos, salt, modo_salt, auto),
            daemon=True,
        )
        self.thread_ataque.start()

    def _trabalho_de_quebra(
        self, hash_alvo, caminho_wordlist, algoritmos, salt, modo_salt, auto
    ):
        """Roda na thread separada. Toda comunicação é via self.fila."""
        try:
            total = contar_linhas(caminho_wordlist)
            if total == 0:
                self.fila.put(("erro", "A wordlist está vazia."))
                return
            self.fila.put(("total", total))

            inicio = time.time()
            resultado = ataque_de_dicionario_multi(
                hash_alvo=hash_alvo,
                caminho_wordlist=caminho_wordlist,
                algoritmos=algoritmos,
                salt=salt,
                modo_salt=modo_salt,
                ao_progredir=lambda n: self.fila.put(("progresso", n)),
            )
            resultado["decorrido"] = time.time() - inicio
            resultado["auto"] = auto
            self.fila.put(("fim", resultado))
        except Exception as erro:  # noqa: BLE001 — queremos mostrar qualquer falha na GUI
            self.fila.put(("erro", str(erro)))

    def _processar_fila(self):
        """Roda na thread principal: lê a fila e atualiza os widgets."""
        try:
            while True:
                tipo, dado = self.fila.get_nowait()
                if tipo == "total":
                    self.progresso.configure(maximum=dado)
                elif tipo == "progresso":
                    self.progresso.configure(value=dado)
                elif tipo == "erro":
                    self._escrever_log(f"[!] {dado}")
                    self.botao_quebrar.configure(state="normal")
                elif tipo == "fim":
                    self._mostrar_resultado(dado)
                    self.botao_quebrar.configure(state="normal")
        except queue.Empty:
            pass
        # Reagenda a próxima checagem.
        self.raiz.after(100, self._processar_fila)

    def _mostrar_resultado(self, resultado):
        self.progresso.configure(value=self.progresso.cget("maximum"))
        self._escrever_log("")
        if resultado["encontrada"]:
            self._escrever_log(f"[+] SENHA ENCONTRADA: {resultado['senha']}")
            if resultado.get("auto"):
                self._escrever_log(
                    f"[+] Algoritmo detectado: {resultado['algoritmo']}"
                )
        else:
            self._escrever_log("[-] Senha não encontrada nesta wordlist.")
        decorrido = resultado.get("decorrido", 0)
        tentativas = resultado["tentativas"]
        if decorrido > 0:
            self._escrever_log(
                f"[*] {tentativas} tentativas em {decorrido:.2f}s "
                f"({tentativas / decorrido:.0f} hashes/s)"
            )
        else:
            self._escrever_log(f"[*] {tentativas} tentativas")

    # ------------------------------------------------------------------ #
    # Aba "Gerar hash"
    # ------------------------------------------------------------------ #
    def _montar_aba_hash(self, aba):
        quadro = ttk.Frame(aba)
        quadro.pack(fill="x", padx=10, pady=10)

        ttk.Label(quadro, text="Texto:").grid(row=0, column=0, sticky="w")
        self.entrada_texto_hash = ttk.Entry(quadro, width=50)
        self.entrada_texto_hash.grid(row=0, column=1, sticky="we", pady=3)

        ttk.Label(quadro, text="Algoritmo:").grid(row=1, column=0, sticky="w")
        self.combo_algo_hash = ttk.Combobox(
            quadro, state="readonly", values=sorted(ALGORITMOS_SUPORTADOS)
        )
        self.combo_algo_hash.current(0)
        self.combo_algo_hash.grid(row=1, column=1, sticky="w", pady=3)

        ttk.Label(quadro, text="Salt (opcional):").grid(row=2, column=0, sticky="w")
        self.entrada_salt_hash = ttk.Entry(quadro, width=30)
        self.entrada_salt_hash.grid(row=2, column=1, sticky="w", pady=3)

        ttk.Label(quadro, text="Modo do salt:").grid(row=3, column=0, sticky="w")
        self.combo_modo_hash = ttk.Combobox(
            quadro, state="readonly", values=["sufixo", "prefixo"]
        )
        self.combo_modo_hash.current(0)
        self.combo_modo_hash.grid(row=3, column=1, sticky="w", pady=3)

        quadro.columnconfigure(1, weight=1)

        ttk.Button(aba, text="Calcular hash", command=self._calcular_hash).pack(
            padx=10, pady=(0, 6), anchor="w"
        )

        ttk.Label(aba, text="Resultado:").pack(padx=10, anchor="w")
        self.saida_hash = ttk.Entry(aba, width=80)
        self.saida_hash.pack(fill="x", padx=10, pady=(0, 10))

    def _calcular_hash(self):
        texto = self.entrada_texto_hash.get()
        algo = self.combo_algo_hash.get()
        salt = self.entrada_salt_hash.get()
        modo = self.combo_modo_hash.get()
        try:
            resultado = calcular_hash(texto, algo, salt, modo)
        except ValueError as erro:
            resultado = f"Erro: {erro}"
        self.saida_hash.delete(0, tk.END)
        self.saida_hash.insert(0, resultado)

    # ------------------------------------------------------------------ #
    # Aba "Identificar"
    # ------------------------------------------------------------------ #
    def _montar_aba_identificar(self, aba):
        quadro = ttk.Frame(aba)
        quadro.pack(fill="x", padx=10, pady=10)

        ttk.Label(quadro, text="Hash:").grid(row=0, column=0, sticky="w")
        self.entrada_hash_id = ttk.Entry(quadro, width=64)
        self.entrada_hash_id.grid(row=0, column=1, sticky="we", pady=3)
        quadro.columnconfigure(1, weight=1)

        ttk.Button(aba, text="Identificar", command=self._identificar).pack(
            padx=10, pady=(0, 6), anchor="w"
        )

        self.saida_id = ttk.Label(aba, text="", wraplength=600, justify="left")
        self.saida_id.pack(fill="x", padx=10, pady=(0, 10), anchor="w")

    def _identificar(self):
        hash_alvo = self.entrada_hash_id.get().strip()
        if not hash_alvo:
            self.saida_id.configure(text="[!] Informe um hash.")
            return
        candidatos = identificar_por_comprimento(hash_alvo)
        comprimento = len(hash_alvo)
        if candidatos:
            self.saida_id.configure(
                text=(
                    f"[*] Comprimento: {comprimento} caracteres\n"
                    f"[*] Candidatos: {', '.join(candidatos)}"
                )
            )
        else:
            self.saida_id.configure(
                text=(
                    f"[-] Nenhum algoritmo conhecido tem esse comprimento "
                    f"({comprimento} caracteres)."
                )
            )


def iniciar_gui():
    """Abre a janela do ByteCrack. Chamado pelo comando `bytecrack gui`."""
    raiz = tk.Tk()
    AplicativoByteCrack(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    iniciar_gui()
