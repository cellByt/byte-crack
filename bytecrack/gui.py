"""
gui.py — uma interface gráfica (GUI) para o ByteCrack.

Por que tkinter?
    O tkinter já vem junto com o Python (biblioteca padrão), então mantemos a
    promessa do projeto: NADA para instalar com pip. No Windows e no macOS ele
    vem de fábrica; em algumas distribuições Linux pode ser preciso instalar o
    pacote do sistema `python3-tk`.

O que esta tela faz?
    Expõe, de forma visual, os mesmos três comandos da linha de comando:

        Quebrar      -> ataque de dicionário ou de força bruta (com detecção
                        automática de algoritmo)
        Gerar hash   -> calcula o hash de um texto
        Identificar  -> adivinha o algoritmo pelo comprimento do hash

    A CLI continua funcionando exatamente como antes; a GUI é só outra "porta
    de entrada" para o mesmo motor (hashing.py, dictionary.py e bruteforce.py).

Sobre o visual:
    A cara é de um "console de segurança": fundo escuro de ardósia, um único
    acento âmbar (a cor do "calor" de um ataque em andamento) e a fonte
    monoespaçada reservada para os DADOS de verdade — os hashes e o log — que
    é onde ela significa alguma coisa. Os rótulos do formulário ficam numa
    fonte normal, para a tela não virar um bloco de monoespaçado.

Como a GUI não trava durante um ataque longo:
    O ataque pode demorar. Se rodássemos ele na mesma thread da
    interface, a janela "congelaria". Por isso o ataque roda numa thread
    separada e se comunica com a interface por uma fila (queue). A thread só
    coloca mensagens na fila; quem mexe nos widgets é sempre a thread principal.
"""

import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont, ttk

from .hashing import (
    ALGORITMOS_SUPORTADOS,
    algoritmos_candidatos,
    calcular_hash,
    identificar_por_comprimento,
)
from .bruteforce import (
    CONJUNTOS,
    ataque_de_forca_bruta,
    contar_combinacoes,
    formatar_numero,
    validar_tamanhos,
)
from .dictionary import ataque_de_dicionario_multi, contar_linhas

# Texto mostrado no seletor de algoritmo quando o usuário quer que o ByteCrack
# descubra o algoritmo sozinho.
OPCAO_AUTO = "Detectar automaticamente"

# Os dois ataques que a aba "Quebrar" oferece.
ATAQUE_DICIONARIO = "Dicionário (wordlist)"
ATAQUE_FORCA_BRUTA = "Força bruta (todas as combinações)"

# De quanto em quanto tempo a thread do ataque avisa a interface (segundos).
INTERVALO_DE_PROGRESSO = 0.05

AVISO = (
    "Uso educacional e autorizado — quebre apenas hashes seus ou que você "
    "tem permissão explícita para testar."
)

# ---------------------------------------------------------------------------
# Paleta — um "console de segurança" escuro, com um acento âmbar.
# Nomes em vez de hex espalhados pelo código, para ser fácil de ajustar.
# ---------------------------------------------------------------------------
COR_FUNDO = "#0f1620"      # ardósia bem escura (não é preto puro de propósito)
COR_PAINEL = "#1b2430"     # fundo dos campos e painéis
COR_CONSOLE = "#0b1119"    # fundo do log (um tom mais fundo que o resto)
COR_BORDA = "#2b3545"      # linhas e contornos discretos
COR_TEXTO = "#e6edf3"      # texto principal
COR_SUAVE = "#8b98a9"      # texto secundário / dicas
COR_ACENTO = "#f5a524"     # âmbar: botão principal, destaques
COR_ACENTO_TINTA = "#1a1205"  # texto escuro por cima do âmbar
COR_OK = "#3fb950"         # verde: senha encontrada
COR_ALERTA = "#f85149"     # vermelho: erros e aviso de uso


def _primeira_familia_disponivel(candidatas, reserva):
    """Devolve a primeira fonte instalada da lista (ou uma reserva segura)."""
    instaladas = set(tkfont.families())
    for familia in candidatas:
        if familia in instaladas:
            return familia
    return reserva


class AtaqueInterrompido(Exception):
    """Levantada dentro da thread do ataque quando o usuário clica em Parar."""


class AplicativoByteCrack:
    """Monta a janela e liga os botões ao motor do ByteCrack."""

    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("ByteCrack — quebrador de hash educacional")
        raiz.minsize(720, 700)
        raiz.configure(background=COR_FUNDO)

        self._preparar_fontes()
        self._preparar_estilo()

        # Fila usada pela thread do ataque para falar com a interface.
        self.fila = queue.Queue()
        self.thread_ataque = None
        # "Bandeira" que a interface levanta para pedir que o ataque pare.
        self.pedido_de_parada = threading.Event()

        self._montar_cabecalho(raiz)

        # O aviso entra ANTES das abas, preso embaixo: assim, numa tela pequena, o
        # que encolhe é o log, e o aviso de uso autorizado continua visível.
        ttk.Label(raiz, text=AVISO, style="Aviso.TLabel", wraplength=680).pack(
            side="bottom", fill="x", padx=18, pady=(0, 14)
        )

        caderno = ttk.Notebook(raiz)
        caderno.pack(fill="both", expand=True, padx=18, pady=(4, 8))

        self.aba_quebrar = ttk.Frame(caderno, padding=16)
        self.aba_hash = ttk.Frame(caderno, padding=16)
        self.aba_identificar = ttk.Frame(caderno, padding=16)
        caderno.add(self.aba_quebrar, text="  Quebrar  ")
        caderno.add(self.aba_hash, text="  Gerar hash  ")
        caderno.add(self.aba_identificar, text="  Identificar  ")

        self._montar_aba_quebrar(self.aba_quebrar)
        self._montar_aba_hash(self.aba_hash)
        self._montar_aba_identificar(self.aba_identificar)

        # Começa a checar a fila periodicamente (a cada 100 ms).
        self.raiz.after(100, self._processar_fila)

    # ------------------------------------------------------------------ #
    # Aparência (fontes + estilo ttk)
    # ------------------------------------------------------------------ #
    def _preparar_fontes(self):
        sans = _primeira_familia_disponivel(
            ["Segoe UI", "Helvetica Neue", "DejaVu Sans", "Arial"], "TkDefaultFont"
        )
        mono = _primeira_familia_disponivel(
            ["DejaVu Sans Mono", "Consolas", "Menlo", "Courier New"], "TkFixedFont"
        )
        self.fonte_titulo = tkfont.Font(family=sans, size=22, weight="bold")
        self.fonte_tag = tkfont.Font(family=mono, size=10)
        self.fonte_rotulo = tkfont.Font(family=sans, size=10)
        self.fonte_dica = tkfont.Font(family=sans, size=9, slant="italic")
        self.fonte_secao = tkfont.Font(family=sans, size=10, weight="bold")
        self.fonte_botao = tkfont.Font(family=sans, size=10, weight="bold")
        self.fonte_mono = tkfont.Font(family=mono, size=10)

    def _preparar_estilo(self):
        estilo = ttk.Style(self.raiz)
        # O tema 'clam' é o que melhor aceita cores customizadas.
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass

        estilo.configure(
            ".",
            background=COR_FUNDO,
            foreground=COR_TEXTO,
            fieldbackground=COR_PAINEL,
            bordercolor=COR_BORDA,
            font=self.fonte_rotulo,
        )
        estilo.configure("TFrame", background=COR_FUNDO)
        estilo.configure("TLabel", background=COR_FUNDO, foreground=COR_TEXTO)
        estilo.configure("Titulo.TLabel", font=self.fonte_titulo)
        estilo.configure("Marca.TLabel", foreground=COR_ACENTO, font=self.fonte_mono)
        estilo.configure("Tagline.TLabel", foreground=COR_SUAVE)
        estilo.configure(
            "Dica.TLabel", foreground=COR_SUAVE, font=self.fonte_dica
        )
        estilo.configure(
            "Aviso.TLabel", foreground=COR_ALERTA, font=self.fonte_dica
        )

        # Painéis agrupadores (ttk.Labelframe).
        estilo.configure(
            "TLabelframe", background=COR_FUNDO, bordercolor=COR_BORDA
        )
        estilo.configure(
            "TLabelframe.Label",
            background=COR_FUNDO,
            foreground=COR_SUAVE,
            font=self.fonte_secao,
        )

        # Campos de texto e combos.
        estilo.configure(
            "TEntry",
            fieldbackground=COR_PAINEL,
            foreground=COR_TEXTO,
            insertcolor=COR_TEXTO,
            bordercolor=COR_BORDA,
            padding=6,
        )
        estilo.map("TEntry", bordercolor=[("focus", COR_ACENTO)])
        estilo.configure(
            "TSpinbox",
            fieldbackground=COR_PAINEL,
            background=COR_PAINEL,
            foreground=COR_TEXTO,
            insertcolor=COR_TEXTO,
            arrowcolor=COR_TEXTO,
            bordercolor=COR_BORDA,
            padding=5,
        )
        estilo.map("TSpinbox", bordercolor=[("focus", COR_ACENTO)])
        estilo.configure(
            "TCombobox",
            fieldbackground=COR_PAINEL,
            background=COR_PAINEL,
            foreground=COR_TEXTO,
            arrowcolor=COR_TEXTO,
            bordercolor=COR_BORDA,
            padding=5,
        )
        estilo.map(
            "TCombobox",
            fieldbackground=[("readonly", COR_PAINEL)],
            bordercolor=[("focus", COR_ACENTO)],
        )
        # A listinha que abre no combo é um widget tk "clássico": estilizamos
        # pela base de opções do Tk.
        self.raiz.option_add("*TCombobox*Listbox.background", COR_PAINEL)
        self.raiz.option_add("*TCombobox*Listbox.foreground", COR_TEXTO)
        self.raiz.option_add("*TCombobox*Listbox.selectBackground", COR_ACENTO)
        self.raiz.option_add(
            "*TCombobox*Listbox.selectForeground", COR_ACENTO_TINTA
        )

        # Botões: o comum é discreto; o de ação principal é âmbar.
        estilo.configure(
            "TButton",
            background=COR_PAINEL,
            foreground=COR_TEXTO,
            bordercolor=COR_BORDA,
            focuscolor=COR_FUNDO,
            padding=(12, 7),
        )
        estilo.map(
            "TButton",
            background=[("active", COR_BORDA)],
            bordercolor=[("active", COR_ACENTO)],
        )
        estilo.configure(
            "Acento.TButton",
            background=COR_ACENTO,
            foreground=COR_ACENTO_TINTA,
            font=self.fonte_botao,
            padding=(16, 9),
        )
        estilo.map(
            "Acento.TButton",
            background=[("active", "#ffb93d"), ("disabled", COR_BORDA)],
            foreground=[("disabled", COR_SUAVE)],
        )

        # Abas.
        estilo.configure("TNotebook", background=COR_FUNDO, borderwidth=0)
        estilo.configure(
            "TNotebook.Tab",
            background=COR_FUNDO,
            foreground=COR_SUAVE,
            padding=(14, 8),
            borderwidth=0,
        )
        estilo.map(
            "TNotebook.Tab",
            background=[("selected", COR_PAINEL)],
            foreground=[("selected", COR_ACENTO)],
        )

        # Barra de progresso.
        estilo.configure(
            "TProgressbar",
            troughcolor=COR_PAINEL,
            background=COR_ACENTO,
            bordercolor=COR_BORDA,
            thickness=10,
        )

    def _montar_cabecalho(self, raiz):
        cabecalho = ttk.Frame(raiz, padding=(18, 16, 18, 8))
        cabecalho.pack(fill="x")
        ttk.Label(cabecalho, text="ByteCrack", style="Titulo.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            cabecalho,
            text="quebrador de hash educacional",
            style="Tagline.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            cabecalho,
            text="md5 · sha1 · sha256 · sha512",
            style="Marca.TLabel",
        ).pack(anchor="w", pady=(6, 0))

    def _rotulo(self, pai, texto, linha):
        rotulo = ttk.Label(pai, text=texto)
        rotulo.grid(row=linha, column=0, sticky="w", padx=(0, 10), pady=5)
        return rotulo

    # ------------------------------------------------------------------ #
    # Aba "Quebrar" (ataque de dicionário ou de força bruta)
    # ------------------------------------------------------------------ #
    def _montar_aba_quebrar(self, aba):
        grupo = ttk.Labelframe(aba, text="Alvo e opções", padding=14)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self._rotulo(grupo, "Hash alvo", 0)
        self.entrada_hash = ttk.Entry(grupo, font=self.fonte_mono)
        self.entrada_hash.grid(row=0, column=1, columnspan=2, sticky="we", pady=5)

        self._rotulo(grupo, "Algoritmo", 1)
        self.combo_algo = ttk.Combobox(
            grupo,
            state="readonly",
            values=[OPCAO_AUTO] + sorted(ALGORITMOS_SUPORTADOS),
        )
        self.combo_algo.current(0)
        self.combo_algo.grid(row=1, column=1, columnspan=2, sticky="we", pady=5)
        ttk.Label(
            grupo,
            text="No automático, descobrimos o algoritmo pelo tamanho do hash.",
            style="Dica.TLabel",
        ).grid(row=2, column=1, columnspan=2, sticky="w")

        self._rotulo(grupo, "Ataque", 3)
        self.combo_ataque = ttk.Combobox(
            grupo, state="readonly", values=[ATAQUE_DICIONARIO, ATAQUE_FORCA_BRUTA]
        )
        self.combo_ataque.current(0)
        self.combo_ataque.grid(row=3, column=1, columnspan=2, sticky="we", pady=5)
        self.combo_ataque.bind("<<ComboboxSelected>>", self._trocar_ataque)

        # Campos que só aparecem no ataque de dicionário.
        rotulo_wordlist = self._rotulo(grupo, "Wordlist", 4)
        self.entrada_wordlist = ttk.Entry(grupo)
        self.entrada_wordlist.grid(row=4, column=1, sticky="we", pady=5)
        botao_procurar = ttk.Button(
            grupo, text="Procurar…", command=self._escolher_wordlist
        )
        botao_procurar.grid(row=4, column=2, sticky="we", padx=(8, 0))
        self.campos_dicionario = [
            rotulo_wordlist,
            self.entrada_wordlist,
            botao_procurar,
        ]

        # Campos que só aparecem na força bruta.
        rotulo_conjunto = self._rotulo(grupo, "Caracteres", 4)
        self.combo_conjunto = ttk.Combobox(
            grupo, state="readonly", values=list(CONJUNTOS)
        )
        self.combo_conjunto.set("minusculas-numeros")
        self.combo_conjunto.grid(row=4, column=1, columnspan=2, sticky="we", pady=5)

        rotulo_tamanho = self._rotulo(grupo, "Tamanho", 5)
        linha_tamanho = ttk.Frame(grupo)
        linha_tamanho.grid(row=5, column=1, columnspan=2, sticky="we", pady=5)
        self.entrada_minimo = ttk.Spinbox(linha_tamanho, from_=1, to=16, width=4)
        self.entrada_minimo.set(1)
        self.entrada_minimo.pack(side="left")
        ttk.Label(linha_tamanho, text="até").pack(side="left", padx=8)
        self.entrada_maximo = ttk.Spinbox(linha_tamanho, from_=1, to=16, width=4)
        self.entrada_maximo.set(4)
        self.entrada_maximo.pack(side="left")
        ttk.Label(
            linha_tamanho,
            text="Cada caractere a mais multiplica o tempo.",
            style="Dica.TLabel",
        ).pack(side="left", padx=(12, 0))
        self.campos_forca_bruta = [
            rotulo_conjunto,
            self.combo_conjunto,
            rotulo_tamanho,
            linha_tamanho,
        ]

        self._rotulo(grupo, "Salt (opcional)", 6)
        self.entrada_salt = ttk.Entry(grupo)
        self.entrada_salt.grid(row=6, column=1, sticky="we", pady=5)
        # Onde o salt entra: sufixo = senha+salt, prefixo = salt+senha.
        self.combo_modo = ttk.Combobox(
            grupo, state="readonly", values=["sufixo", "prefixo"], width=12
        )
        self.combo_modo.current(0)
        self.combo_modo.grid(row=6, column=2, sticky="we", padx=(8, 0), pady=5)

        self._trocar_ataque()

        barra_acoes = ttk.Frame(aba)
        barra_acoes.pack(fill="x", pady=(14, 8))
        self.botao_quebrar = ttk.Button(
            barra_acoes,
            text="Quebrar hash",
            style="Acento.TButton",
            command=self._iniciar_quebra,
        )
        self.botao_quebrar.pack(side="left")
        self.botao_parar = ttk.Button(
            barra_acoes,
            text="Parar",
            state="disabled",
            command=self.pedido_de_parada.set,
        )
        self.botao_parar.pack(side="left", padx=(10, 0))

        self.progresso = ttk.Progressbar(aba, mode="determinate")
        self.progresso.pack(fill="x", pady=(0, 10))

        self.log = tk.Text(
            aba,
            height=9,
            wrap="word",
            state="disabled",
            background=COR_CONSOLE,
            foreground=COR_TEXTO,
            insertbackground=COR_TEXTO,
            font=self.fonte_mono,
            relief="flat",
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=COR_BORDA,
            highlightcolor=COR_BORDA,
        )
        self.log.pack(fill="both", expand=True)
        # Cores por tipo de mensagem no log.
        self.log.tag_configure("info", foreground=COR_SUAVE)
        self.log.tag_configure("destaque", foreground=COR_ACENTO)
        self.log.tag_configure("sucesso", foreground=COR_OK)
        self.log.tag_configure("erro", foreground=COR_ALERTA)

    def _trocar_ataque(self, _evento=None):
        """Mostra só os campos que fazem sentido para o ataque escolhido."""
        forca_bruta = self.combo_ataque.get() == ATAQUE_FORCA_BRUTA
        mostrar = self.campos_forca_bruta if forca_bruta else self.campos_dicionario
        esconder = self.campos_dicionario if forca_bruta else self.campos_forca_bruta
        for campo in esconder:
            campo.grid_remove()  # some da tela, mas lembra a posição
        for campo in mostrar:
            campo.grid()

    def _escolher_wordlist(self):
        caminho = filedialog.askopenfilename(
            title="Escolha a wordlist",
            filetypes=[("Arquivos de texto", "*.txt"), ("Todos", "*.*")],
        )
        if caminho:
            self.entrada_wordlist.delete(0, tk.END)
            self.entrada_wordlist.insert(0, caminho)

    def _escrever_log(self, texto, tag=None):
        """Acrescenta uma linha na área de log (que fica somente-leitura)."""
        self.log.configure(state="normal")
        self.log.insert(tk.END, texto + "\n", tag or ())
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
        forca_bruta = self.combo_ataque.get() == ATAQUE_FORCA_BRUTA
        escolha_algo = self.combo_algo.get()
        salt = self.entrada_salt.get()
        modo_salt = self.combo_modo.get()

        self._limpar_log()

        if not hash_alvo:
            self._escrever_log("[!] Informe o hash alvo.", "erro")
            return
        try:
            if forca_bruta:
                opcoes = self._ler_opcoes_forca_bruta()
            else:
                opcoes = self._ler_opcoes_dicionario()
        except ValueError as erro:
            self._escrever_log(f"[!] {erro}", "erro")
            return

        # "Detectar automaticamente" vira "sem algoritmo escolhido".
        algo_escolhido = None if escolha_algo == OPCAO_AUTO else escolha_algo
        try:
            algoritmos, auto = algoritmos_candidatos(hash_alvo, algo_escolhido)
        except ValueError as erro:
            self._escrever_log(f"[!] {erro}", "erro")
            return

        self._escrever_log(f"[*] Alvo:      {hash_alvo}", "info")
        if auto:
            self._escrever_log(
                f"[*] Algoritmo: detecção automática pelo comprimento "
                f"({len(hash_alvo)} caracteres)",
                "info",
            )
            self._escrever_log(
                f"[*] Candidatos: {', '.join(algoritmos)}", "destaque"
            )
        else:
            self._escrever_log(f"[*] Algoritmo: {algoritmos[0]}", "info")
        if salt:
            self._escrever_log(
                f"[*] Salt:      '{salt}' (modo: {modo_salt})", "info"
            )

        if forca_bruta:
            total = contar_combinacoes(**opcoes)
            self._escrever_log(
                f"[*] Espaço de busca: {formatar_numero(total)} combinações",
                "destaque",
            )

        self.pedido_de_parada.clear()
        self.botao_quebrar.configure(state="disabled")
        self.botao_parar.configure(state="normal")
        self.progresso.configure(value=0)

        # A thread NÃO mexe em widgets: só joga mensagens na fila.
        self.thread_ataque = threading.Thread(
            target=self._trabalho_de_quebra,
            args=(hash_alvo, forca_bruta, opcoes, algoritmos, salt, modo_salt, auto),
            daemon=True,
        )
        self.thread_ataque.start()

    def _ler_opcoes_dicionario(self):
        """Lê e valida os campos do dicionário. Levanta ValueError se faltar algo."""
        caminho = self.entrada_wordlist.get().strip()
        if not caminho:
            raise ValueError("Escolha uma wordlist.")
        if not os.path.isfile(caminho):
            raise ValueError(f"Wordlist não encontrada: {caminho}")
        return {"caminho_wordlist": caminho}

    def _ler_opcoes_forca_bruta(self):
        """Lê e valida os campos da força bruta. Levanta ValueError se errados."""
        try:
            minimo = int(self.entrada_minimo.get())
            maximo = int(self.entrada_maximo.get())
        except ValueError:
            raise ValueError("Os tamanhos precisam ser números inteiros.") from None
        validar_tamanhos(minimo, maximo)
        return {
            "caracteres": CONJUNTOS[self.combo_conjunto.get()],
            "minimo": minimo,
            "maximo": maximo,
        }

    def _criar_aviso_de_progresso(self):
        """
        Cria a função que o motor chama enquanto trabalha.

        Ela faz duas coisas: avisa a interface (só de tempos em tempos, senão a
        fila encheria com milhões de mensagens) e confere se o usuário clicou em
        Parar. Se clicou, levanta uma exceção, que encerra o laço do ataque.
        """
        ultimo_aviso = 0.0

        def ao_progredir(tentativas):
            nonlocal ultimo_aviso
            if self.pedido_de_parada.is_set():
                raise AtaqueInterrompido
            agora = time.monotonic()
            if agora - ultimo_aviso >= INTERVALO_DE_PROGRESSO:
                ultimo_aviso = agora
                self.fila.put(("progresso", tentativas))

        return ao_progredir

    def _trabalho_de_quebra(
        self, hash_alvo, forca_bruta, opcoes, algoritmos, salt, modo_salt, auto
    ):
        """Roda na thread separada. Toda comunicação é via self.fila."""
        try:
            if forca_bruta:
                atacar = ataque_de_forca_bruta
                total = contar_combinacoes(**opcoes)
            else:
                atacar = ataque_de_dicionario_multi
                total = contar_linhas(opcoes["caminho_wordlist"])
                if total == 0:
                    self.fila.put(("erro", "A wordlist está vazia."))
                    return
            self.fila.put(("total", total))

            inicio = time.time()
            resultado = atacar(
                hash_alvo=hash_alvo,
                **opcoes,
                algoritmos=algoritmos,
                salt=salt,
                modo_salt=modo_salt,
                ao_progredir=self._criar_aviso_de_progresso(),
            )
            resultado["decorrido"] = time.time() - inicio
            resultado["auto"] = auto
            resultado["forca_bruta"] = forca_bruta
            self.fila.put(("fim", resultado))
        except AtaqueInterrompido:
            self.fila.put(("erro", "Ataque interrompido por você."))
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
                    self._escrever_log(f"[!] {dado}", "erro")
                    self._liberar_botoes()
                elif tipo == "fim":
                    self._mostrar_resultado(dado)
                    self._liberar_botoes()
        except queue.Empty:
            pass
        # Reagenda a próxima checagem.
        self.raiz.after(100, self._processar_fila)

    def _liberar_botoes(self):
        """Volta os botões ao estado normal quando o ataque termina."""
        self.botao_quebrar.configure(state="normal")
        self.botao_parar.configure(state="disabled")

    def _mostrar_resultado(self, resultado):
        self.progresso.configure(value=self.progresso.cget("maximum"))
        self._escrever_log("")
        if resultado["encontrada"]:
            self._escrever_log(
                f"[+] SENHA ENCONTRADA: {resultado['senha']}", "sucesso"
            )
            if resultado.get("auto"):
                self._escrever_log(
                    f"[+] Algoritmo detectado: {resultado['algoritmo']}",
                    "sucesso",
                )
        else:
            if resultado["forca_bruta"]:
                mensagem = "[-] Nenhuma combinação bateu. Mude os caracteres ou o tamanho."
            else:
                mensagem = "[-] Senha não encontrada nesta wordlist."
            self._escrever_log(mensagem, "erro")
        decorrido = resultado.get("decorrido", 0)
        tentativas = resultado["tentativas"]
        if decorrido > 0:
            self._escrever_log(
                f"[*] {tentativas} tentativas em {decorrido:.2f}s "
                f"({tentativas / decorrido:.0f} hashes/s)",
                "info",
            )
        else:
            self._escrever_log(f"[*] {tentativas} tentativas", "info")

    # ------------------------------------------------------------------ #
    # Aba "Gerar hash"
    # ------------------------------------------------------------------ #
    def _montar_aba_hash(self, aba):
        grupo = ttk.Labelframe(aba, text="Texto e opções", padding=14)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self._rotulo(grupo, "Texto", 0)
        self.entrada_texto_hash = ttk.Entry(grupo)
        self.entrada_texto_hash.grid(row=0, column=1, sticky="we", pady=5)

        self._rotulo(grupo, "Algoritmo", 1)
        self.combo_algo_hash = ttk.Combobox(
            grupo, state="readonly", values=sorted(ALGORITMOS_SUPORTADOS), width=12
        )
        self.combo_algo_hash.current(0)
        self.combo_algo_hash.grid(row=1, column=1, sticky="w", pady=5)

        self._rotulo(grupo, "Salt (opcional)", 2)
        self.entrada_salt_hash = ttk.Entry(grupo)
        self.entrada_salt_hash.grid(row=2, column=1, sticky="we", pady=5)

        self._rotulo(grupo, "Modo do salt", 3)
        self.combo_modo_hash = ttk.Combobox(
            grupo, state="readonly", values=["sufixo", "prefixo"], width=12
        )
        self.combo_modo_hash.current(0)
        self.combo_modo_hash.grid(row=3, column=1, sticky="w", pady=5)

        ttk.Button(
            aba,
            text="Calcular hash",
            style="Acento.TButton",
            command=self._calcular_hash,
        ).pack(anchor="w", pady=(14, 10))

        grupo_saida = ttk.Labelframe(aba, text="Resultado", padding=14)
        grupo_saida.pack(fill="x")
        self.saida_hash = ttk.Entry(grupo_saida, font=self.fonte_mono)
        self.saida_hash.pack(fill="x")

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
        grupo = ttk.Labelframe(aba, text="Hash", padding=14)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self._rotulo(grupo, "Hash", 0)
        self.entrada_hash_id = ttk.Entry(grupo, font=self.fonte_mono)
        self.entrada_hash_id.grid(row=0, column=1, sticky="we", pady=5)

        ttk.Button(
            aba,
            text="Identificar",
            style="Acento.TButton",
            command=self._identificar,
        ).pack(anchor="w", pady=(14, 10))

        grupo_saida = ttk.Labelframe(aba, text="Palpite", padding=14)
        grupo_saida.pack(fill="x")
        self.saida_id = ttk.Label(
            grupo_saida,
            text="Cole um hash acima e clique em Identificar.",
            style="Dica.TLabel",
            wraplength=620,
            justify="left",
        )
        self.saida_id.pack(fill="x", anchor="w")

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
