# 🔨 ByteCrack

> Um **quebrador de hash** educacional, escrito do zero em Python — no estilo do
> [Hashcat](https://hashcat.net/) e do [John the Ripper](https://www.openwall.com/john/).
>
> Projeto de portfólio para estudo de cibersegurança. **Uso estritamente
> educacional e autorizado.** (O nome *ByteCrack* é provisório — dá pra trocar
> depois sem problema.)

---

## ⚠️ Aviso de uso responsável

Esta ferramenta serve para **aprender como funcionam senhas e hashes** e para
testar a segurança de senhas **que são suas** ou que você tem **autorização
explícita por escrito** para testar (ex.: um pentest contratado, um laboratório,
um CTF).

Usar para quebrar senhas de outras pessoas sem autorização é **crime** na maioria
dos países. A responsabilidade pelo uso é inteiramente de quem usa.

---

## 🧠 Primeiro, os conceitos (leia isto!)

Se você está começando, entender *o que* a ferramenta faz é mais importante do
que o código em si.

### O que é um hash?

Um **hash** é o resultado de passar um texto por uma função matemática de
**mão única**. Exemplo real (MD5 da palavra `123456`):

```
123456  ->  e10adc3949ba59abbe56e057f20f883e
```

Duas propriedades importantes:

1. **É determinístico:** o mesmo texto gera *sempre* o mesmo hash.
2. **É de mão única:** a partir do hash você **não consegue** calcular o texto
   de volta. (Por isso dizemos "função de mão única".)

### Então como sites guardam senhas?

Sites sérios **nunca guardam a sua senha**. Eles guardam o **hash** dela.
Quando você faz login, o site calcula o hash do que você digitou e compara com
o hash guardado. Se baterem, você entra. Assim, mesmo que o banco de dados
vaze, o atacante vê só os hashes — não as senhas.

### Mas então... como "quebrar" um hash?

Como não dá pra "desfazer" o hash, o truque é outro: **adivinhar**.

1. Pego um palpite de senha (ex.: `123456`).
2. Calculo o hash dele.
3. Comparo com o hash alvo.
4. Se bater, descobri a senha. Se não, tento o próximo palpite.

Repetindo isso **milhões de vezes** com uma lista de senhas comuns, descobrimos
um número assustador de senhas na vida real. Isso se chama **ataque de
dicionário** — e é o que a Etapa 1 do ByteCrack faz.

### Por que senha fraca "cai" e senha forte não?

Senhas fracas (`123456`, `senha`, `admin`, o nome do cachorro...) estão nas
**wordlists** — listas de senhas comuns que circulam na internet, montadas a
partir de vazamentos reais. O ataque de dicionário testa exatamente essas.

Uma senha **forte** (longa, aleatória, tipo `7#qL!v9z@Rm2`) **não está em
nenhuma wordlist**. Então o ataque de dicionário simplesmente falha com ela.
Essa é, na prática, a lição de segurança do projeto inteiro.

### E o "salt"?

**Salt** é um texto aleatório que o site junta à sua senha **antes** de
calcular o hash:

```
hash( "123456" + "x9f2" )   ->  um hash totalmente diferente
```

Com salt, duas pessoas que usam a senha `123456` acabam com hashes diferentes.
Isso impede o atacante de usar tabelas de hashes já prontas (as *rainbow
tables*) e o obriga a quebrar cada senha individualmente. O ByteCrack já suporta
salt (veja abaixo).

---

## 🚀 Como usar

**Requisitos:** só Python 3.8 ou mais novo. **Nada para instalar** (a Etapa 1 usa
apenas a biblioteca padrão).

```bash
# 1) Clone o repositório
git clone https://github.com/cellByt/byte-crack.git
cd byte-crack
```

### Gerar um hash (para ter um alvo de teste)

```bash
python -m bytecrack hash "123456" --algo md5
# -> e10adc3949ba59abbe56e057f20f883e
```

### Quebrar um hash com uma wordlist

```bash
python -m bytecrack crack e10adc3949ba59abbe56e057f20f883e \
    --algo md5 \
    --wordlist wordlists/senhas-comuns.txt
```

Saída:

```
[*] Alvo:      e10adc3949ba59abbe56e057f20f883e
[*] Algoritmo: md5
[*] Wordlist:  wordlists/senhas-comuns.txt

[##############################] 100.0%  1/227  9.4K/s  ETA 00:00

[+] SENHA ENCONTRADA: 123456
[*] 1 tentativas em 0.00s
```

### Quebrar um hash com salt

```bash
# gerar o alvo com salt "x9f2"
python -m bytecrack hash "admin" --algo sha256 --salt x9f2

# quebrar informando o mesmo salt
python -m bytecrack crack <hash-gerado> \
    --algo sha256 --salt x9f2 \
    --wordlist wordlists/senhas-comuns.txt
```

Por padrão o salt entra como **sufixo** (`senha+salt`). Para usar como
**prefixo** (`salt+senha`), acrescente `--salt-mode prefixo`.

### Quebrar sem saber o algoritmo (detecção automática)

Se você **não** passar `--algo`, o ByteCrack adivinha o algoritmo pelo
**comprimento do hash** (um MD5 sempre tem 32 caracteres, um SHA-256 tem 64,
etc.) e testa os candidatos automaticamente:

```bash
python -m bytecrack crack e10adc3949ba59abbe56e057f20f883e \
    --wordlist wordlists/senhas-comuns.txt
```

Saída:

```
[*] Alvo:      e10adc3949ba59abbe56e057f20f883e
[*] Algoritmo: detecção automática pelo comprimento (32 caracteres)
[*] Candidatos: md5
[*] Wordlist:  wordlists/senhas-comuns.txt

[##############################] 100.0%  1/227  9.4K/s  ETA 00:00

[+] SENHA ENCONTRADA: 123456
[+] Algoritmo detectado: md5
[*] 1 tentativas em 0.00s
```

Se o comprimento não bater com nenhum algoritmo conhecido, o ByteCrack avisa e
pede que você informe o algoritmo com `--algo`.

> **Por que isso funciona?** O comprimento do hash praticamente entrega o
> algoritmo — é o primeiro passo que ferramentas profissionais (como o
> Hashcat) fazem. Passar `--algo` manualmente continua valendo e é um pouco
> mais rápido quando você já sabe o algoritmo.

### Descobrir o algoritmo de um hash

```bash
python -m bytecrack identify e10adc3949ba59abbe56e057f20f883e
# -> Candidatos: md5
```

### Abrir a interface gráfica (GUI)

Prefere clicar a digitar? O ByteCrack tem uma janela com os mesmos recursos:

```bash
python -m bytecrack gui
```

A janela tem três abas — **Quebrar**, **Gerar hash** e **Identificar** — com
barra de progresso e detecção automática de algoritmo. O ataque roda numa
thread separada, então a janela **não congela** enquanto trabalha.

**Aba Quebrar** (ataque de dicionário com detecção automática de algoritmo):

![Aba Quebrar da GUI do ByteCrack](docs/img/gui-quebrar.png)

**Aba Gerar hash** e **aba Identificar:**

![Aba Gerar hash da GUI do ByteCrack](docs/img/gui-gerar-hash.png)

![Aba Identificar da GUI do ByteCrack](docs/img/gui-identificar.png)

> A GUI usa o `tkinter`, que faz parte da biblioteca padrão do Python. No
> Windows e no macOS ele já vem junto. Em algumas distribuições Linux é preciso
> instalar o pacote do sistema `python3-tk` (ex.: `sudo apt install python3-tk`).
> A linha de comando continua funcionando mesmo sem o tkinter.

### Algoritmos suportados

`md5`, `sha1`, `sha256`, `sha512`.

---

## 🗂️ Estrutura do projeto

```
bytecrack/
├── bytecrack/              # o código da ferramenta (um "pacote" Python)
│   ├── __main__.py         # permite rodar com  python -m bytecrack
│   ├── cli.py              # os comandos do terminal (crack, hash, identify)
│   ├── hashing.py          # calcular e identificar hashes (+ salt)
│   ├── dictionary.py       # o ataque de dicionário em si
│   ├── gui.py              # a interface gráfica (janela tkinter)
│   └── progress.py         # a barra de progresso (feita na mão, sem libs)
├── wordlists/
│   └── senhas-comuns.txt   # lista de exemplo com senhas fracas conhecidas
├── tests/
│   └── test_hashing.py     # testes automatizados
├── examples/
│   └── exemplo.md          # um passo a passo guiado
├── README.md               # este arquivo
├── ROADMAP.md              # o plano de evolução por etapas
├── requirements.txt
└── LICENSE
```

**Sugestão de leitura do código** (nesta ordem): `hashing.py` → `dictionary.py`
→ `progress.py` → `cli.py` → `gui.py`. Todos os arquivos são bem comentados em
português.

---

## 🧪 Rodando os testes

```bash
python -m unittest discover -s tests -v
```

Os testes garantem que, ao mexer no código nas próximas etapas, nada que já
funcionava quebrou sem você perceber.

Os testes da GUI são **pulados automaticamente** quando não há `tkinter` ou
tela gráfica disponível (num servidor, por exemplo). Para rodá-los num Linux
sem tela, use um display virtual: `xvfb-run -a python -m unittest tests.test_gui`.

---

## 🗺️ Para onde o projeto vai

Este repositório já concluiu a **Etapa 1** (ataque de dicionário), a
**Etapa 2** (detecção automática de algoritmo) e ganhou uma **interface gráfica
(GUI)**. As próximas etapas (brute-force, regras de transformação, performance
com múltiplos núcleos, etc.) estão descritas no **[ROADMAP.md](ROADMAP.md)**.

---

## 📚 Para aprender mais

- Como senhas devem ser guardadas de verdade (bcrypt/argon2):
  [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- O Hashcat de verdade: https://hashcat.net/wiki/
- O John the Ripper: https://www.openwall.com/john/
