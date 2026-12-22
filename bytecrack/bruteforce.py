"""
bruteforce.py — a Etapa 3: o ATAQUE DE FORÇA BRUTA (brute-force).

Ideia do ataque de força bruta:
    O ataque de dicionário só acha senhas que estão na wordlist. Quando a senha
    NÃO está em lista nenhuma, a única saída é testar TODAS as combinações
    possíveis: a, b, c ... z, aa, ab, ac ... e assim por diante.

    Ele sempre funciona — em teoria. O problema é o TEMPO: cada caractere a
    mais na senha MULTIPLICA o número de combinações. Com letras minúsculas:

        4 caracteres  ->  26^4 =         456.976 combinações
        8 caracteres  ->  26^8 = 208.827.064.576 combinações

    É por isso que "senha longa" vence "senha curta e complicada".
"""

import itertools
import string
import time

from .hashing import calcular_hash

# Os conjuntos de caracteres que o usuário pode escolher pelo nome.
# O módulo string do Python já traz as letras, os números e os símbolos prontos.
CONJUNTOS = {
    "numeros": string.digits,
    "minusculas": string.ascii_lowercase,
    "maiusculas": string.ascii_uppercase,
    "letras": string.ascii_letters,
    "minusculas-numeros": string.ascii_lowercase + string.digits,
    "letras-numeros": string.ascii_letters + string.digits,
    "tudo": string.ascii_letters + string.digits + string.punctuation,
}

# De quantas em quantas tentativas avisamos a barra de progresso. Avisar em
# TODAS deixaria o ataque mais lento, porque são milhões de tentativas.
INTERVALO_DE_AVISO = 2000


def validar_tamanhos(minimo, maximo):
    """Levanta ValueError (com mensagem amigável) se os tamanhos não fazem sentido."""
    if minimo < 1:
        raise ValueError("O tamanho mínimo precisa ser pelo menos 1.")
    if maximo < minimo:
        raise ValueError(
            f"O tamanho máximo ({maximo}) não pode ser menor que o "
            f"mínimo ({minimo})."
        )


def contar_combinacoes(caracteres, minimo, maximo):
    """
    Calcula o tamanho do ESPAÇO DE BUSCA: quantas senhas existem para testar.

    Para cada tamanho n, são (quantidade de caracteres) elevado a n. Com os 10
    números e tamanho de 1 a 3: 10 + 100 + 1000 = 1110 combinações.
    """
    base = len(caracteres)
    return sum(base**tamanho for tamanho in range(minimo, maximo + 1))


def gerar_combinacoes(caracteres, minimo, maximo):
    """
    Gera todas as senhas possíveis, das mais curtas para as mais longas.

    Repare no "yield": esta função é um GERADOR. Em vez de montar uma lista
    gigante na memória, ela entrega uma senha por vez, só quando pedimos.
    Uma lista com 208 bilhões de senhas não caberia em computador nenhum.
    """
    for tamanho in range(minimo, maximo + 1):
        # itertools.product faz o papel de vários "for" um dentro do outro:
        # product("ab", repeat=2) -> ('a','a') ('a','b') ('b','a') ('b','b')
        for letras in itertools.product(caracteres, repeat=tamanho):
            yield "".join(letras)


def ataque_de_forca_bruta(
    hash_alvo,
    caracteres,
    minimo,
    maximo,
    algoritmos,
    salt="",
    modo_salt="sufixo",
    ao_progredir=None,
):
    """
    Tenta descobrir a senha testando todas as combinações de caracteres.

    Parâmetros:
        caracteres      : texto com os caracteres permitidos (ver CONJUNTOS)
        minimo / maximo : tamanho das senhas que serão testadas
        Os demais são iguais aos de dictionary.ataque_de_dicionario_multi().

    Devolve o mesmo dicionário do ataque de dicionário. Assim, quem chama (a
    CLI ou a GUI) mostra o resultado do mesmo jeito para os dois ataques.
    """
    validar_tamanhos(minimo, maximo)
    hash_alvo = hash_alvo.strip().lower()

    tentativas = 0
    for senha in gerar_combinacoes(caracteres, minimo, maximo):
        tentativas += 1

        for algoritmo in algoritmos:
            if calcular_hash(senha, algoritmo, salt, modo_salt) == hash_alvo:
                return {
                    "encontrada": True,
                    "senha": senha,
                    "algoritmo": algoritmo,
                    "tentativas": tentativas,
                }

        if ao_progredir is not None and tentativas % INTERVALO_DE_AVISO == 0:
            ao_progredir(tentativas)

    return {
        "encontrada": False,
        "senha": None,
        "algoritmo": None,
        "tentativas": tentativas,
    }


def medir_velocidade(algoritmo, duracao_s=0.3):
    """Mede quantos hashes por segundo ESTE computador faz com o ByteCrack."""
    feitos = 0
    inicio = time.perf_counter()
    while True:
        for _ in range(1000):
            calcular_hash("senha-de-teste", algoritmo)
        feitos += 1000
        decorrido = time.perf_counter() - inicio
        if decorrido >= duracao_s:
            return feitos / decorrido


def formatar_numero(numero):
    """Transforma 1234567 em '1.234.567' (com o ponto de milhar brasileiro)."""
    return f"{numero:,.0f}".replace(",", ".")


def formatar_duracao(segundos):
    """Transforma segundos em algo que dá para sentir: '3 minutos', '7 anos'..."""
    if segundos < 1:
        return "menos de 1 segundo"
    unidades = [
        (365 * 24 * 3600, "ano", "anos"),
        (24 * 3600, "dia", "dias"),
        (3600, "hora", "horas"),
        (60, "minuto", "minutos"),
        (1, "segundo", "segundos"),
    ]
    for tamanho, singular, plural in unidades:
        if segundos >= tamanho:
            quantidade = int(segundos // tamanho)
            nome = singular if quantidade == 1 else plural
            return f"{formatar_numero(quantidade)} {nome}"
