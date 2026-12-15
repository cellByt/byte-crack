"""
Permite rodar o projeto com:  python -m bytecrack <comando> ...

Exemplo:
    python -m bytecrack crack e10adc3949ba59abbe56e057f20f883e \\
        --algo md5 --wordlist wordlists/top-1000-senhas.txt
"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
