"""
hashing.py — tudo que envolve CALCULAR e IDENTIFICAR hashes.

Conceito rápido:
    Um "hash" é o resultado de passar um texto (ex.: uma senha) por uma
    função matemática de mão única. Dá pra calcular o hash a partir da senha,
    mas (teoricamente) NÃO dá pra voltar do hash para a senha.

    Por isso sites sérios guardam o HASH da sua senha, nunca a senha em si.
    Quando você faz login, o site calcula o hash do que você digitou e
    compara com o que está guardado.

    "Quebrar" um hash, então, não é "desfazer" o hash. É tentar MUITAS senhas,
    calcular o hash de cada uma e ver qual bate com o hash alvo. É exatamente
    isso que o Hashcat e o John the Ripper fazem — e é o que vamos construir.
"""

import hashlib

# Algoritmos que o projeto entende hoje.
# A chave é o nome que o usuário digita; o valor é o nome que o módulo
# hashlib do Python usa internamente. Adicionar um novo algoritmo é só
# incluir uma linha aqui (desde que o hashlib suporte).
ALGORITMOS_SUPORTADOS = {
    "md5": "md5",
    "sha1": "sha1",
    "sha256": "sha256",
    "sha512": "sha512",
}

# O comprimento (em caracteres hexadecimais) de cada tipo de hash.
# Serve para ADIVINHAR o algoritmo olhando só para o hash — um hash MD5
# sempre tem 32 caracteres, SHA-1 tem 40, e assim por diante.
COMPRIMENTO_POR_ALGORITMO = {
    32: ["md5"],
    40: ["sha1"],
    64: ["sha256"],
    128: ["sha512"],
}


def aplicar_salt(senha, salt="", modo_salt="sufixo"):
    """
    Combina a senha com o "salt" antes de calcular o hash.

    O que é salt?
        Salt é um texto aleatório que o site adiciona à sua senha ANTES de
        calcular o hash. Duas pessoas com a senha "123456" terão hashes
        DIFERENTES se cada uma tiver um salt diferente. Isso impede que o
        atacante use tabelas prontas de hashes (as "rainbow tables") e o
        obriga a quebrar cada senha individualmente.

    modo_salt:
        "sufixo"  -> hash( senha + salt )   (padrão)
        "prefixo" -> hash( salt + senha )

    Nem todo sistema usa salt da mesma forma, por isso deixamos escolher.
    """
    if not salt:
        return senha
    if modo_salt == "prefixo":
        return salt + senha
    return senha + salt


def calcular_hash(senha, algoritmo, salt="", modo_salt="sufixo"):
    """
    Calcula o hash de uma senha e devolve o resultado em hexadecimal minúsculo.

    Exemplo:
        calcular_hash("123456", "md5")
        -> "e10adc3949ba59abbe56e057f20f883e"
    """
    algoritmo = algoritmo.lower()
    if algoritmo not in ALGORITMOS_SUPORTADOS:
        raise ValueError(
            f"Algoritmo '{algoritmo}' não suportado. "
            f"Opções: {', '.join(ALGORITMOS_SUPORTADOS)}"
        )

    texto = aplicar_salt(senha, salt, modo_salt)

    # hashlib trabalha com bytes, não com texto. Por isso usamos .encode()
    # para transformar o texto em bytes (usando codificação UTF-8).
    nome_interno = ALGORITMOS_SUPORTADOS[algoritmo]
    funcao_hash = hashlib.new(nome_interno)
    funcao_hash.update(texto.encode("utf-8"))

    # .hexdigest() devolve o hash como texto hexadecimal (0-9, a-f).
    return funcao_hash.hexdigest()


def identificar_por_comprimento(hash_alvo):
    """
    Tenta adivinhar o algoritmo apenas pelo comprimento do hash.

    Isso é só um palpite! Vários algoritmos diferentes podem gerar hashes
    do mesmo tamanho. Mas é um bom ponto de partida e é exatamente o primeiro
    passo que ferramentas profissionais fazem.

    Devolve uma lista de algoritmos candidatos (pode vir vazia).
    """
    comprimento = len(hash_alvo.strip())
    return COMPRIMENTO_POR_ALGORITMO.get(comprimento, [])
