# 🧭 Passo a passo guiado (sua primeira quebra de hash)

Este é um laboratório completo para você rodar na própria máquina e **ver o
ataque de dicionário funcionando do começo ao fim**. Só precisa de Python 3.8+.

> Lembre: faça isso só com hashes **seus**. Aqui você mesmo vai criar os alvos.

---

## Passo 1 — Entre na pasta do projeto

```bash
cd byte-crack
```

## Passo 2 — Crie o "alvo": o hash de uma senha fraca

Vamos fingir que vazou o hash da senha de alguém. Primeiro geramos esse hash:

```bash
python -m bytecrack hash "iloveyou" --algo sha256
```

Você vai ver algo como:

```
e4ad93ca07acb8d908a3aa41e920ea4f4ef4f26e7f86cf8291c5db289780a5ae
```

Copie esse hash. É ele que um atacante teria em mãos — **sem saber a senha**.

## Passo 3 — Quebre o hash

Agora o papel do atacante: descobrir a senha a partir só do hash.

```bash
python -m bytecrack crack e4ad93ca07acb8d908a3aa41e920ea4f4ef4f26e7f86cf8291c5db289780a5ae \
    --algo sha256 \
    --wordlist wordlists/senhas-comuns.txt
```

Resultado:

```
[+] SENHA ENCONTRADA: iloveyou
```

🎉 Você acabou de quebrar seu primeiro hash. Como `iloveyou` é uma senha comum,
ela estava na wordlist e caiu na hora.

---

## Passo 4 — Agora veja uma senha FORTE resistir

Repita o processo, mas com uma senha longa e aleatória:

```bash
# cria o alvo
python -m bytecrack hash "7#qL!v9z@Rm2Xw" --algo sha256

# tenta quebrar
python -m bytecrack crack <hash-gerado-acima> \
    --algo sha256 \
    --wordlist wordlists/senhas-comuns.txt
```

Resultado:

```
[-] Senha não encontrada nesta wordlist.
```

**Essa é a lição mais importante do projeto:** a senha forte não está em
nenhuma wordlist, então o ataque de dicionário falha. É literalmente por isso
que senhas longas e aleatórias protegem você.

---

## Passo 5 — Veja o salt em ação

```bash
# mesmo "iloveyou", mas agora com um salt
python -m bytecrack hash "iloveyou" --algo sha256 --salt k7x2
```

Repare: o hash ficou **completamente diferente** do Passo 2, mesmo sendo a mesma
senha. Para quebrá-lo, o atacante precisa saber (ou descobrir) o salt:

```bash
python -m bytecrack crack <hash-com-salt> \
    --algo sha256 --salt k7x2 \
    --wordlist wordlists/senhas-comuns.txt
```

Sem o salt certo, não quebra. Com o salt certo, quebra. Esse é o motivo de o
salt existir.

---

## Passo 6 — Deixe o ByteCrack adivinhar o algoritmo sozinho

Até agora você sempre disse qual era o algoritmo (`--algo sha256`). Mas um
atacante real recebe só o hash — sem bula. A boa notícia (pra ele) é que o
**comprimento do hash entrega o algoritmo**: MD5 tem 32 caracteres, SHA-1 tem
40, SHA-256 tem 64 e SHA-512 tem 128.

Experimente **omitir** o `--algo`:

```bash
# cria o alvo (um MD5 de 32 caracteres)
python -m bytecrack hash "iloveyou" --algo md5

# quebra SEM dizer o algoritmo
python -m bytecrack crack <hash-gerado-acima> \
    --wordlist wordlists/senhas-comuns.txt
```

Resultado:

```
[*] Algoritmo: detecção automática pelo comprimento (32 caracteres)
[*] Candidatos: md5
...
[+] SENHA ENCONTRADA: iloveyou
[+] Algoritmo detectado: md5
```

O ByteCrack olhou o comprimento, deduziu que só podia ser MD5 e testou sozinho.
É exatamente o primeiro passo que o Hashcat faz.

---

## Passo 7 — Quando a wordlist não resolve: força bruta

Crie um alvo que não está em lista nenhuma e deixe o ByteCrack testar todas as
combinações:

```bash
python -m bytecrack hash "x9k2" --algo md5

python -m bytecrack crack <hash-gerado-acima> --brute --max 4
```

Ele cai em poucos segundos, porque só tem 4 caracteres. Agora veja o que
acontece com o tempo quando a senha cresce:

```bash
python -m bytecrack estimate --max 10
```

Cada caractere a mais multiplica o tempo por 36. É a **explosão exponencial**, e
é ela que protege as senhas longas.

---

## Próximo desafio

Abra o [ROADMAP.md](../ROADMAP.md) e escolha a **Etapa 4** para implementar.
Dica: muita gente "disfarça" uma senha fraca de um jeito previsível, como
`senha` → `S3nha123!`. Dá para gerar essas variações a partir da wordlist. 😉
