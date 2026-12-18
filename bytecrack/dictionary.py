"""
dictionary.py — o coração da Etapa 1: o ATAQUE DE DICIONÁRIO.

Ideia do ataque de dicionário:
    Em vez de testar TODAS as combinações possíveis de caracteres (o que
    demora uma eternidade), pegamos uma lista de senhas comuns — uma
    "wordlist" — e testamos uma por uma. Como muita gente usa senhas fracas
    ("123456", "senha", "admin"...), esse ataque simples descobre um número
    assustador de senhas na vida real.

    É por isso que senha fraca é perigosa: ela está na lista. Senha forte
    (longa e aleatória) NÃO está em nenhuma wordlist, então esse ataque falha.
"""

from .hashing import calcular_hash


def contar_linhas(caminho_wordlist):
    """
    Conta quantas linhas tem a wordlist, para a barra de progresso saber
    o total. Lemos o arquivo em blocos para funcionar mesmo com listas
    gigantes (milhões de senhas) sem estourar a memória.
    """
    total = 0
    ultimo_byte = b""
    with open(caminho_wordlist, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            total += bloco.count(b"\n")
            ultimo_byte = bloco[-1:]
    # A última linha pode não terminar em "\n" (muitos editores salvam assim).
    # Nesse caso ela não foi contada acima, mas o laço do ataque ainda vai
    # lê-la — então somamos 1 para o total bater com o nº real de senhas.
    if ultimo_byte and ultimo_byte != b"\n":
        total += 1
    return total


def ataque_de_dicionario(
    hash_alvo,
    caminho_wordlist,
    algoritmo,
    salt="",
    modo_salt="sufixo",
    ao_progredir=None,
):
    """
    Tenta descobrir qual senha da wordlist gera o hash alvo.

    Parâmetros:
        hash_alvo        : o hash que queremos quebrar (texto hexadecimal)
        caminho_wordlist : caminho do arquivo com uma senha por linha
        algoritmo        : "md5", "sha1", "sha256"...
        salt / modo_salt : ver hashing.aplicar_salt()
        ao_progredir     : função opcional chamada a cada tentativa, recebendo
                           o número de tentativas feitas até agora. Usada para
                           atualizar a barra de progresso.

    Devolve um dicionário com o resultado:
        {"encontrada": True,  "senha": "123456", "tentativas": 42}
        {"encontrada": False, "senha": None,     "tentativas": 1000}
    """
    # Normalizamos o hash alvo para minúsculo para evitar falhar por causa
    # de maiúsculas/minúsculas na hora de comparar.
    hash_alvo = hash_alvo.strip().lower()

    tentativas = 0

    # errors="ignore" evita que o programa quebre se a wordlist tiver algum
    # caractere estranho. Wordlists reais costumam ter bytes "sujos".
    with open(caminho_wordlist, "r", encoding="utf-8", errors="ignore") as arquivo:
        for linha in arquivo:
            # Cada linha é uma senha candidata. Removemos a quebra de linha
            # do final, mas NÃO removemos espaços internos (podem fazer parte
            # da senha).
            senha = linha.rstrip("\n").rstrip("\r")
            tentativas += 1

            hash_candidato = calcular_hash(senha, algoritmo, salt, modo_salt)

            if ao_progredir is not None:
                ao_progredir(tentativas)

            if hash_candidato == hash_alvo:
                return {
                    "encontrada": True,
                    "senha": senha,
                    "tentativas": tentativas,
                }

    # Se chegou aqui, testou a wordlist inteira e não achou.
    return {
        "encontrada": False,
        "senha": None,
        "tentativas": tentativas,
    }


def ataque_de_dicionario_multi(
    hash_alvo,
    caminho_wordlist,
    algoritmos,
    salt="",
    modo_salt="sufixo",
    ao_progredir=None,
):
    """
    Igual ao ataque_de_dicionario, mas testa VÁRIOS algoritmos de uma vez.

    Para que serve?
        É o motor da detecção automática (Etapa 2). Quando o usuário NÃO diz
        qual é o algoritmo, o ByteCrack descobre os candidatos pelo comprimento
        do hash (ex.: 32 caracteres -> md5) e passa a lista para cá.

    Como funciona?
        Lemos a wordlist UMA única vez. Para cada senha candidata, calculamos o
        hash dela em CADA algoritmo da lista e comparamos com o alvo. Assim não
        precisamos reler o arquivo uma vez por algoritmo — o que importa quando
        a wordlist tem milhões de linhas.

    Parâmetros:
        algoritmos : lista de algoritmos a testar (ex.: ["md5"] ou
                     ["sha256", "sha512"]). Os demais parâmetros são iguais aos
                     de ataque_de_dicionario().

    Devolve um dicionário parecido, mas com o algoritmo que acertou:
        {"encontrada": True,  "senha": "123456", "algoritmo": "md5", "tentativas": 42}
        {"encontrada": False, "senha": None,     "algoritmo": None,  "tentativas": 1000}
    """
    hash_alvo = hash_alvo.strip().lower()

    tentativas = 0

    with open(caminho_wordlist, "r", encoding="utf-8", errors="ignore") as arquivo:
        for linha in arquivo:
            senha = linha.rstrip("\n").rstrip("\r")
            tentativas += 1

            # Testa a mesma senha em todos os algoritmos candidatos.
            for algoritmo in algoritmos:
                hash_candidato = calcular_hash(senha, algoritmo, salt, modo_salt)
                if hash_candidato == hash_alvo:
                    if ao_progredir is not None:
                        ao_progredir(tentativas)
                    return {
                        "encontrada": True,
                        "senha": senha,
                        "algoritmo": algoritmo,
                        "tentativas": tentativas,
                    }

            if ao_progredir is not None:
                ao_progredir(tentativas)

    return {
        "encontrada": False,
        "senha": None,
        "algoritmo": None,
        "tentativas": tentativas,
    }
