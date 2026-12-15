"""
cli.py — a "linha de comando" do ByteCrack.

Aqui montamos os comandos que o usuário digita no terminal. Usamos o módulo
argparse (que já vem com o Python) para ler os argumentos.

Comandos disponíveis na Etapa 1:

    crack     -> quebra um hash usando uma wordlist (o ataque de dicionário)
    hash      -> calcula o hash de um texto (útil para gerar alvos de teste)
    identify  -> adivinha o algoritmo de um hash pelo seu comprimento
"""

import argparse
import sys
import time

from .hashing import (
    ALGORITMOS_SUPORTADOS,
    calcular_hash,
    identificar_por_comprimento,
)
from .dictionary import ataque_de_dicionario, contar_linhas
from .progress import BarraDeProgresso


def comando_crack(args):
    """Executa o ataque de dicionário."""
    print(f"[*] Alvo:      {args.hash}")
    print(f"[*] Algoritmo: {args.algo}")
    print(f"[*] Wordlist:  {args.wordlist}")
    if args.salt:
        print(f"[*] Salt:      '{args.salt}' (modo: {args.salt_mode})")
    print()

    # Primeiro contamos as linhas para a barra de progresso ter um total.
    try:
        total = contar_linhas(args.wordlist)
    except FileNotFoundError:
        print(f"[!] Wordlist não encontrada: {args.wordlist}", file=sys.stderr)
        return 1

    if total == 0:
        print("[!] A wordlist está vazia.", file=sys.stderr)
        return 1

    barra = BarraDeProgresso(total=total)

    inicio = time.time()
    resultado = ataque_de_dicionario(
        hash_alvo=args.hash,
        caminho_wordlist=args.wordlist,
        algoritmo=args.algo,
        salt=args.salt,
        modo_salt=args.salt_mode,
        ao_progredir=barra.atualizar,
    )
    barra.atualizar(resultado["tentativas"], forcar=True)
    barra.finalizar()
    decorrido = time.time() - inicio

    print()
    if resultado["encontrada"]:
        print(f"[+] SENHA ENCONTRADA: {resultado['senha']}")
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


def comando_hash(args):
    """Calcula o hash de um texto. Serve para criar alvos de teste."""
    resultado = calcular_hash(args.texto, args.algo, args.salt, args.salt_mode)
    print(resultado)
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


def construir_parser():
    """Monta a estrutura de comandos e argumentos."""
    parser = argparse.ArgumentParser(
        prog="bytecrack",
        description="ByteCrack — quebrador de hash educacional (uso autorizado).",
    )
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    algos = sorted(ALGORITMOS_SUPORTADOS)

    # --- comando crack ---
    p_crack = subcomandos.add_parser("crack", help="Quebra um hash com wordlist.")
    p_crack.add_argument("hash", help="O hash alvo (em hexadecimal).")
    p_crack.add_argument(
        "-w", "--wordlist", required=True, help="Caminho da wordlist."
    )
    p_crack.add_argument(
        "-a", "--algo", required=True, choices=algos, help="Algoritmo do hash."
    )
    p_crack.add_argument("--salt", default="", help="Salt, se houver.")
    p_crack.add_argument(
        "--salt-mode",
        default="sufixo",
        choices=["sufixo", "prefixo"],
        help="Onde o salt entra: sufixo=senha+salt, prefixo=salt+senha.",
    )
    p_crack.set_defaults(funcao=comando_crack)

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

    return parser


def main(argv=None):
    """Ponto de entrada. Lê os argumentos e chama o comando certo."""
    parser = construir_parser()
    args = parser.parse_args(argv)
    return args.funcao(args)
