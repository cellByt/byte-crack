# 🗺️ Roadmap do ByteCrack

O projeto foi pensado para crescer **em etapas**, cada uma ensinando um
conceito novo de cibersegurança e um pouco mais de Python. A ideia é nunca
morder mais do que dá pra mastigar: cada etapa entrega algo que **funciona de
verdade** antes de partir para a próxima.

Legenda: ✅ pronto · 🔜 próxima · 💡 ideia futura

---

## ✅ Etapa 1 — Ataque de dicionário (feito)

O coração do projeto já funcionando.

- [x] Calcular hashes MD5, SHA-1, SHA-256 e SHA-512
- [x] Suporte a **salt** (prefixo ou sufixo)
- [x] Ataque de dicionário lendo uma wordlist
- [x] Barra de progresso (velocidade + tempo estimado), feita sem bibliotecas
- [x] CLI com os comandos `crack`, `hash` e `identify`
- [x] Testes automatizados
- [x] Wordlist de exemplo com senhas fracas conhecidas

**Conceitos aprendidos:** o que é hash, por que é de mão única, por que senha
fraca cai, o que é salt.

---

## ✅ Etapa 2 — Detecção automática de algoritmo (feito)

Hoje o `identify` só olha o comprimento. Agora o `crack` também usa isso.

- [x] No comando `crack`, se o usuário **não** passar `--algo`, tentar todos os
      algoritmos candidatos automaticamente
- [x] Mensagens explicando qual algoritmo acertou

**Conceito:** por que o comprimento do hash entrega o algoritmo.

---

## ✅ Etapa 3 — Ataque de força bruta (feito)

Quando a senha **não** está em nenhuma wordlist, a única saída é testar todas as
combinações possíveis de caracteres.

- [x] Gerar combinações até um comprimento N (ex.: `a`, `b`, ... `aa`, `ab`, ...)
- [x] Deixar o usuário escolher o conjunto de caracteres (só números,
      letras+números, com símbolos...)
- [x] Mostrar na prática **por que brute-force explode**: cada caractere a mais
      multiplica o tempo. Essa é a lição central sobre comprimento de senha. (Comando `estimate`.)
- [x] Força bruta também na GUI, com botão **Parar**

**Conceito:** espaço de busca, complexidade exponencial, por que "senha longa"
vence "senha complicada e curta".

---

## 🔜 Etapa 4 — Regras de transformação (mangling rules)

É o que torna o Hashcat tão poderoso: pegar uma wordlist e **transformar** cada
palavra automaticamente.

- [ ] `senha` → `senha123`, `Senha`, `s3nha`, `senha!`, `senha2024`...
- [ ] Leetspeak (trocar `a`→`4`, `e`→`3`, `o`→`0`, `s`→`5`)
- [ ] Permitir combinar regras

**Conceito:** como as pessoas "disfarçam" senhas fracas de um jeito previsível —
e por que isso não ajuda tanto quanto parece.

---

## 🔜 Etapa 5 — Arquivos com vários hashes

Casos reais têm **listas** de hashes (um vazamento inteiro), às vezes no formato
`usuario:hash`.

- [ ] Ler um arquivo com vários hashes de uma vez
- [ ] Suportar o formato `usuario:hash`
- [ ] Relatório final: quantos foram quebrados, quais resistiram

**Conceito:** como é um vazamento de verdade e o que o atacante vê.

---

## 🔜 Etapa 6 — Performance com múltiplos núcleos

Deixar o quebrador **rápido** usando todos os núcleos do processador.

- [ ] Usar `multiprocessing` para dividir a wordlist entre vários processos
- [ ] Comparar a velocidade (hashes/s) com a da Etapa 1

**Conceito:** paralelismo, por que GPUs tornam o cracking tão mais rápido, e por
que hashes "lentos de propósito" (bcrypt/argon2) existem.

---

## ✅ Interface gráfica (GUI) — feito

Além da linha de comando, o ByteCrack agora tem uma **janela** (GUI) feita com
`tkinter` (biblioteca padrão do Python — nada para instalar no Windows/macOS;
no Linux pode precisar do pacote `python3-tk`).

- [x] Janela com três abas espelhando a CLI: **Quebrar**, **Gerar hash** e
      **Identificar**
- [x] Barra de progresso e ataque rodando em thread separada (a janela não
      congela)
- [x] Detecção automática de algoritmo também na GUI
- [x] A **CLI continua funcionando** igual: a GUI é só outra porta de entrada
      para o mesmo motor

Como abrir: `python -m bytecrack gui`.

**Conceito:** separar o "motor" (lógica) da "interface" (CLI ou GUI), e por que
uma tarefa demorada precisa rodar fora da thread da interface.

---

## 💡 Etapa 7 — O extra "próprio" (escolher 1)

Ideias para dar uma cara pessoal ao projeto e fechar o portfólio:

- [ ] **Auditor de senhas:** em vez de quebrar, avaliar quão forte é uma senha
      (está em wordlist? quanto tempo o brute-force levaria?) e dar nota
- [ ] **Suporte a bcrypt/argon2:** mostrar na prática por que esses hashes
      "lentos" são tão mais seguros — o cracking fica absurdamente mais devagar
- [ ] **Interface web simples** (Flask) para demonstrar em entrevista
- [ ] **Benchmark** comparando a velocidade do ByteCrack com o Hashcat real

---

## Observações

- Nome **provisório**: `ByteCrack`. Trocar depois é fácil (nome da pasta, do
  repositório e as menções no README).
- Cada etapa deve manter os **testes passando** e ganhar sua própria seção no
  README quando concluída.
