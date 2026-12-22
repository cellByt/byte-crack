"""
cli.py — a "linha de comando" do ByteCrack.

Aqui montamos os comandos que o usuário digita no terminal. Usamos o módulo
argparse (que já vem com o Python) para ler os argumentos.

Comandos disponíveis:

    crack     -> quebra um hash com uma wordlist (dicionário) ou testando todas
                 as combinações (força bruta, com --brute)
    estimate  -> mostra quanto tempo a força bruta levaria, por tamanho de senha
    hash      -> calcula o hash de um texto (útil para gerar alvos de teste)
    identify  -> adivinha o algoritmo de um hash pelo seu comprimento
    gui       -> abre a interface gráfica (janela) do ByteCrack
"""

import argparse
import sys
import time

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
    formatar_duracao,
    formatar_numero,
    medir_velocidade,
    validar_tamanhos,
)
from .dictionary import ataque_de_dicionario_multi, contar_linhas
from .progress import BarraDeProgresso


def _preparar_dicionario(args, algoritmos):
    """Devolve (total de senhas, função que roda o ataque de dicionário)."""
    # Contamos as linhas antes para a barra de progresso ter um total.
    try:
        total = contar_linhas(args.wordlist)
    except FileNotFoundError:
        raise ValueError(f"Wordlist não encontrada: {args.wordlist}") from None
    if total == 0:
        raise ValueError("A wordlist está vazia.")

    def atacar(ao_progredir):
        return ataque_de_dicionario_multi(
            hash_alvo=args.hash,
            caminho_wordlist=args.wordlist,
            algoritmos=algoritmos,
            salt=args.salt,
            modo_salt=args.salt_mode,
            ao_progredir=ao_progredir,
        )

    return total, atacar


def _preparar_forca_bruta(args, algoritmos):
    """Devolve (total de combinações, função que roda a força bruta)."""
    validar_tamanhos(args.min, args.max)
    caracteres = CONJUNTOS[args.charset]
    total = contar_combinacoes(caracteres, args.min, args.max)
    print(f"[*] Conjunto:  {args.charset} ({len(caracteres)} caracteres)")
    print(f"[*] Tamanho:   de {args.min} até {args.max}")
    print(f"[*] Espaço de busca: {formatar_numero(total)} combinações")

    def atacar(ao_progredir):
        return ataque_de_forca_bruta(
            hash_alvo=args.hash,
            caracteres=caracteres,
            minimo=args.min,
            maximo=args.max,
            algoritmos=algoritmos,
            salt=args.salt,
            modo_salt=args.salt_mode,
            ao_progredir=ao_progredir,
        )

    return total, atacar


def comando_crack(args):
    """Executa o ataque: de dicionário (--wordlist) ou de força bruta (--brute)."""
    # Detecção automática de algoritmo (Etapa 2):
    # Se o usuário NÃO passou --algo, descobrimos os candidatos pelo
    # comprimento do hash e testamos todos eles de uma vez. A mesma regra vale
    # para a interface gráfica (ver hashing.algoritmos_candidatos).
    try:
        algoritmos, auto = algoritmos_candidatos(args.hash, args.algo)
    except ValueError as erro:
        print(f"[!] {erro}", file=sys.stderr)
        return 1

    print(f"[*] Alvo:      {args.hash}")
    if auto:
        print(
            f"[*] Algoritmo: detecção automática pelo comprimento "
            f"({len(args.hash.strip())} caracteres)"
        )
        print(f"[*] Candidatos: {', '.join(algoritmos)}")
    else:
        print(f"[*] Algoritmo: {args.algo}")
    if args.brute:
        print("[*] Ataque:    força bruta")
    else:
        print(f"[*] Wordlist:  {args.wordlist}")
    if args.salt:
        print(f"[*] Salt:      '{args.salt}' (modo: {args.salt_mode})")

    # Cada ataque sabe calcular o seu total e devolve um resultado no MESMO
    # formato, então daqui para baixo o código serve para os dois.
    preparar = _preparar_forca_bruta if args.brute else _preparar_dicionario
    try:
        total, atacar = preparar(args, algoritmos)
    except ValueError as erro:
        print(f"[!] {erro}", file=sys.stderr)
        return 1
    print()

    barra = BarraDeProgresso(total=total)

    inicio = time.time()
    try:
        resultado = atacar(barra.atualizar)
    except KeyboardInterrupt:
        # Força bruta pode levar anos: Ctrl+C precisa ser uma saída limpa.
        barra.finalizar()
        print("\n[!] Ataque interrompido por você (Ctrl+C).", file=sys.stderr)
        return 130
    barra.atualizar(resultado["tentativas"], forcar=True)
    barra.finalizar()
    decorrido = time.time() - inicio

    print()
    if resultado["encontrada"]:
        print(f"[+] SENHA ENCONTRADA: {resultado['senha']}")
        # Em modo automático, avisa qual algoritmo acertou — é a lição da etapa:
        # o comprimento do hash entregou o algoritmo.
        if auto:
            print(f"[+] Algoritmo detectado: {resultado['algoritmo']}")
    else:
        if args.brute:
            print("[-] Nenhuma combinação bateu. Tente outro --charset ou --max maior.")
        else:
            print("[-] Senha não encontrada nesta wordlist.")
    print(
        f"[*] {resultado['tentativas']} tentativas em {decorrido:.2f}s "
        f"({resultado['tentativas'] / decorrido:.0f} hashes/s)"
        if decorrido > 0
        else f"[*] {resultado['tentativas']} tentativas"
    )
    # Código de saída 0 = achou, 1 = não achou. Útil para scripts.
    return 0 if resultado["encontrada"] else 1


def comando_estimate(args):
    """Mostra na prática por que a força bruta "explode" com o tamanho da senha."""
    try:
        validar_tamanhos(1, args.max)
    except ValueError as erro:
        print(f"[!] {erro}", file=sys.stderr)
        return 1

    caracteres = CONJUNTOS[args.charset]
    if args.speed:
        velocidade = args.speed
        origem = "informada por você"
    else:
        velocidade = medir_velocidade(args.algo)
        origem = "medida agora neste computador"

    print(f"[*] Conjunto:   {args.charset} ({len(caracteres)} caracteres)")
    print(f"[*] Velocidade: {formatar_numero(velocidade)} hashes/s ({origem})")
    print()
    print(f"{'Tamanho':>7}  {'Combinações':>32}  Tempo para testar todas")
    for tamanho in range(1, args.max + 1):
        total = contar_combinacoes(caracteres, tamanho, tamanho)
        print(
            f"{tamanho:>7}  {formatar_numero(total):>32}  "
            f"{formatar_duracao(total / velocidade)}"
        )
    print()
    print(f"[*] Cada caractere a mais multiplica o tempo por {len(caracteres)}.")
    return 0


def comando_hash(args):
    """Calcula o hash de um texto. Serve para criar alvos de teste."""
    resultado = calcular_hash(args.texto, args.algo, args.salt, args.salt_mode)
    print(resultado)
    return 0


def comando_gui(args):
    """Abre a interface gráfica (GUI) do ByteCrack."""
    # Importamos aqui dentro (e não no topo do arquivo) de propósito: assim,
    # se o tkinter não estiver disponível, apenas o comando `gui` falha — os
    # comandos de linha de comando (crack, hash, identify) continuam funcionando.
    try:
        from .gui import iniciar_gui
    except ImportError:
        print(
            "[!] Não foi possível carregar a interface gráfica: o módulo "
            "'tkinter' não está disponível nesta instalação do Python.",
            file=sys.stderr,
        )
        print(
            "[!] No Windows e no macOS ele já vem junto; em algumas "
            "distribuições Linux instale o pacote do sistema 'python3-tk'.",
            file=sys.stderr,
        )
        return 1
    iniciar_gui()
    return 0


def comando_identify(args):
    """Adivinha o algoritmo de um hash pelo comprimento."""
    candidatos = identificar_por_comprimento(args.hash)
    if candidatos:
        print(f"[*] Comprimento: {len(args.hash.strip())} caracteres")
        print(f"[*] Candidatos: {', '.join(candidatos)}")
    else:
        print(
            f"[-] Nenhum algoritmo conhecido tem esse comprimento "
            f"({len(args.hash.strip())} caracteres)."
        )
    return 0


def _velocidade(texto):
    """Lê o --speed e recusa zero, negativo, infinito ou texto que não é número."""
    valor = float(texto)
    if not 0 < valor < float("inf"):
        raise argparse.ArgumentTypeError("precisa ser um número maior que zero")
    return valor


def construir_parser():
    """Monta a estrutura de comandos e argumentos."""
    parser = argparse.ArgumentParser(
        prog="bytecrack",
        description="ByteCrack — quebrador de hash educacional (uso autorizado).",
    )
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    algos = sorted(ALGORITMOS_SUPORTADOS)

    # --- comando crack ---
    p_crack = subcomandos.add_parser(
        "crack", help="Quebra um hash com wordlist ou força bruta."
    )
    p_crack.add_argument("hash", help="O hash alvo (em hexadecimal).")
    # O usuário precisa escolher UM dos dois ataques, nunca os dois juntos.
    ataque = p_crack.add_mutually_exclusive_group(required=True)
    ataque.add_argument(
        "-w", "--wordlist", help="Ataque de dicionário: caminho da wordlist."
    )
    ataque.add_argument(
        "-b",
        "--brute",
        action="store_true",
        help="Ataque de força bruta: testa todas as combinações.",
    )
    p_crack.add_argument(
        "-c",
        "--charset",
        default="minusculas-numeros",
        choices=list(CONJUNTOS),
        help="Força bruta: conjunto de caracteres (padrão: %(default)s).",
    )
    p_crack.add_argument(
        "--min",
        type=int,
        default=1,
        help="Força bruta: tamanho mínimo da senha (padrão: %(default)s).",
    )
    p_crack.add_argument(
        "--max",
        type=int,
        default=4,
        help="Força bruta: tamanho máximo da senha (padrão: %(default)s).",
    )
    p_crack.add_argument(
        "-a",
        "--algo",
        choices=algos,
        help=(
            "Algoritmo do hash. Se omitido, o ByteCrack detecta "
            "automaticamente pelo comprimento do hash."
        ),
    )
    p_crack.add_argument("--salt", default="", help="Salt, se houver.")
    p_crack.add_argument(
        "--salt-mode",
        default="sufixo",
        choices=["sufixo", "prefixo"],
        help="Onde o salt entra: sufixo=senha+salt, prefixo=salt+senha.",
    )
    p_crack.set_defaults(funcao=comando_crack)

    # --- comando estimate ---
    p_est = subcomandos.add_parser(
        "estimate", help="Estima quanto tempo a força bruta levaria."
    )
    p_est.add_argument(
        "-c", "--charset", default="minusculas-numeros", choices=list(CONJUNTOS)
    )
    p_est.add_argument(
        "--max", type=int, default=10, help="Até que tamanho de senha mostrar."
    )
    p_est.add_argument("-a", "--algo", default="md5", choices=algos)
    p_est.add_argument(
        "--speed",
        type=_velocidade,
        help="Hashes por segundo (ex.: 1e9). Se omitido, mede este computador.",
    )
    p_est.set_defaults(funcao=comando_estimate)

    # --- comando hash ---
    p_hash = subcomandos.add_parser(
        "hash", help="Calcula o hash de um texto (para gerar alvos de teste)."
    )
    p_hash.add_argument("texto", help="O texto a ser transformado em hash.")
    p_hash.add_argument(
        "-a", "--algo", required=True, choices=algos, help="Algoritmo do hash."
    )
    p_hash.add_argument("--salt", default="", help="Salt, se houver.")
    p_hash.add_argument(
        "--salt-mode", default="sufixo", choices=["sufixo", "prefixo"]
    )
    p_hash.set_defaults(funcao=comando_hash)

    # --- comando identify ---
    p_id = subcomandos.add_parser(
        "identify", help="Adivinha o algoritmo de um hash pelo comprimento."
    )
    p_id.add_argument("hash", help="O hash a ser identificado.")
    p_id.set_defaults(funcao=comando_identify)

    # --- comando gui ---
    p_gui = subcomandos.add_parser(
        "gui", help="Abre a interface gráfica (janela) do ByteCrack."
    )
    p_gui.set_defaults(funcao=comando_gui)

    return parser


def main(argv=None):
    """Ponto de entrada. Lê os argumentos e chama o comando certo."""
    parser = construir_parser()
    args = parser.parse_args(argv)
    return args.funcao(args)
