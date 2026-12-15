"""
progress.py — uma barra de progresso simples, sem bibliotecas externas.

Por que fazer na mão em vez de usar uma biblioteca pronta (como tqdm)?
    1) Zero dependências: o projeto roda em qualquer máquina com Python,
       sem precisar instalar nada.
    2) É um ótimo exercício para entender o que acontece "por baixo".

A barra é desenhada no stderr (o canal de erros/mensagens do terminal) para
não se misturar com o resultado final, que sai no stdout.
"""

import sys
import time


class BarraDeProgresso:
    """
    Mostra algo como:

        [#############.............]  52.3%  523/1000  1.2M/s  ETA 00:03

    Uso:
        barra = BarraDeProgresso(total=1000)
        for i in range(1000):
            ...  # faz o trabalho
            barra.atualizar(i + 1)
        barra.finalizar()
    """

    def __init__(self, total, largura=30, intervalo_s=0.1):
        self.total = total          # quantos itens no total
        self.largura = largura      # largura da barra em caracteres
        self.intervalo_s = intervalo_s  # a cada quantos segundos redesenhar
        self.inicio = time.time()
        self._ultimo_desenho = 0.0

    def atualizar(self, atual, forcar=False):
        """Redesenha a barra. Chame isso dentro do seu laço."""
        agora = time.time()
        # Para não deixar o programa lento, só redesenhamos de tempos em tempos.
        if not forcar and (agora - self._ultimo_desenho) < self.intervalo_s:
            return
        self._ultimo_desenho = agora

        fracao = atual / self.total if self.total else 1.0
        fracao = min(fracao, 1.0)

        preenchido = int(self.largura * fracao)
        barra = "#" * preenchido + "." * (self.largura - preenchido)

        decorrido = agora - self.inicio
        velocidade = atual / decorrido if decorrido > 0 else 0
        restantes = self.total - atual
        eta_s = restantes / velocidade if velocidade > 0 else 0

        linha = (
            f"\r[{barra}] {fracao * 100:5.1f}%  "
            f"{atual}/{self.total}  "
            f"{self._formatar_velocidade(velocidade)}  "
            f"ETA {self._formatar_tempo(eta_s)}"
        )
        # \r volta o cursor para o início da linha, então reescrevemos por cima.
        sys.stderr.write(linha)
        sys.stderr.flush()

    def finalizar(self):
        """Pula uma linha no final para não colar no próximo texto."""
        sys.stderr.write("\n")
        sys.stderr.flush()

    @staticmethod
    def _formatar_velocidade(v):
        """Transforma 1500000 em '1.5M/s', 2500 em '2.5K/s', etc."""
        if v >= 1_000_000:
            return f"{v / 1_000_000:.1f}M/s"
        if v >= 1_000:
            return f"{v / 1_000:.1f}K/s"
        return f"{v:.0f}/s"

    @staticmethod
    def _formatar_tempo(segundos):
        """Transforma 185 segundos em '03:05' (minutos:segundos)."""
        segundos = int(segundos)
        minutos, seg = divmod(segundos, 60)
        horas, minutos = divmod(minutos, 60)
        if horas:
            return f"{horas:02d}:{minutos:02d}:{seg:02d}"
        return f"{minutos:02d}:{seg:02d}"
