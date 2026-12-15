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

## Próximo desafio

Abra o [ROADMAP.md](../ROADMAP.md) e escolha a **Etapa 2** para implementar.
Dica: comece fazendo o comando `crack` adivinhar o algoritmo sozinho quando o
`--algo` não for informado. 😉
