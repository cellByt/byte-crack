"""
Testes da Etapa 3 (ataque de força bruta).

Rode com:
    python -m unittest discover -s tests
"""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from bytecrack.bruteforce import (
    CONJUNTOS,
    INTERVALO_DE_AVISO,
    ataque_de_forca_bruta,
    contar_combinacoes,
    formatar_duracao,
    formatar_numero,
    gerar_combinacoes,
)
from bytecrack.cli import main
from bytecrack.hashing import calcular_hash


def rodar_cli(*argumentos):
    """Roda a CLI e devolve (código de saída, stdout, stderr)."""
    saida, erros = io.StringIO(), io.StringIO()
    with redirect_stdout(saida), redirect_stderr(erros):
        codigo = main(list(argumentos))
    return codigo, saida.getvalue(), erros.getvalue()


class TestCombinacoes(unittest.TestCase):
    def test_gera_todas_na_ordem_das_curtas_para_as_longas(self):
        self.assertEqual(
            list(gerar_combinacoes("ab", 1, 2)), ["a", "b", "aa", "ab", "ba", "bb"]
        )

    def test_a_conta_bate_com_o_que_e_gerado(self):
        geradas = list(gerar_combinacoes("abc", 2, 4))
        self.assertEqual(len(geradas), contar_combinacoes("abc", 2, 4))
        self.assertEqual(len(set(geradas)), len(geradas))

    def test_conjuntos_nao_tem_caractere_repetido(self):
        for nome, caracteres in CONJUNTOS.items():
            with self.subTest(conjunto=nome):
                self.assertEqual(len(set(caracteres)), len(caracteres))


class TestAtaqueDeForcaBruta(unittest.TestCase):
    def test_encontra_senha_que_nao_esta_em_wordlist(self):
        alvo = calcular_hash("x9k", "sha256")
        resultado = ataque_de_forca_bruta(
            alvo, CONJUNTOS["minusculas-numeros"], 1, 3, ["sha256"]
        )
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "x9k")
        self.assertEqual(resultado["algoritmo"], "sha256")

    def test_nao_encontra_se_a_senha_e_maior_que_o_maximo(self):
        alvo = calcular_hash("1234", "md5")
        resultado = ataque_de_forca_bruta(alvo, CONJUNTOS["numeros"], 1, 3, ["md5"])
        self.assertFalse(resultado["encontrada"])
        self.assertEqual(resultado["tentativas"], 1110)

    def test_funciona_com_salt_e_hash_em_maiusculas(self):
        alvo = calcular_hash("42", "md5", salt="x9f2", modo_salt="prefixo").upper()
        resultado = ataque_de_forca_bruta(
            alvo, "0123456789", 1, 2, ["md5"], salt="x9f2", modo_salt="prefixo"
        )
        self.assertEqual(resultado["senha"], "42")

    def test_avisa_o_progresso_so_de_vez_em_quando(self):
        avisos = []
        ataque_de_forca_bruta(
            "0" * 32, "0123456789", 4, 4, ["md5"], ao_progredir=avisos.append
        )
        self.assertEqual(
            avisos, list(range(INTERVALO_DE_AVISO, 10_001, INTERVALO_DE_AVISO))
        )

    def test_tamanhos_invalidos(self):
        for minimo, maximo in [(0, 3), (4, 2)]:
            with self.subTest(minimo=minimo, maximo=maximo):
                with self.assertRaises(ValueError):
                    ataque_de_forca_bruta("0" * 32, "abc", minimo, maximo, ["md5"])


class TestFormatacao(unittest.TestCase):
    def test_numero_com_ponto_de_milhar(self):
        self.assertEqual(formatar_numero(1234567), "1.234.567")

    def test_duracao(self):
        self.assertEqual(formatar_duracao(0.2), "menos de 1 segundo")
        self.assertEqual(formatar_duracao(60), "1 minuto")
        self.assertEqual(formatar_duracao(2 * 86400), "2 dias")
        self.assertEqual(formatar_duracao(3 * 365 * 86400), "3 anos")


class TestCliForcaBruta(unittest.TestCase):
    def test_crack_brute_encontra(self):
        alvo = calcular_hash("407", "md5")
        codigo, saida, _ = rodar_cli(
            "crack", alvo, "--brute", "--charset", "numeros", "--max", "3"
        )
        self.assertEqual(codigo, 0)
        self.assertIn("1.110 combinações", saida)
        self.assertIn("SENHA ENCONTRADA: 407", saida)
        self.assertIn("Algoritmo detectado: md5", saida)

    def test_crack_brute_sem_sucesso_devolve_1(self):
        codigo, saida, _ = rodar_cli(
            "crack", "0" * 32, "--brute", "--charset", "numeros", "--max", "2"
        )
        self.assertEqual(codigo, 1)
        self.assertIn("Nenhuma combinação bateu", saida)

    def test_tamanho_invalido_mostra_erro_amigavel(self):
        codigo, _, erros = rodar_cli("crack", "0" * 32, "--brute", "--max", "0")
        self.assertEqual(codigo, 1)
        self.assertIn("tamanho máximo", erros)

    def test_precisa_escolher_exatamente_um_ataque(self):
        for extras in ([], ["--brute", "--wordlist", "lista.txt"]):
            with self.subTest(extras=extras), self.assertRaises(SystemExit):
                rodar_cli("crack", "0" * 32, *extras)

    def test_ctrl_c_sai_sem_traceback(self):
        with mock.patch(
            "bytecrack.cli.ataque_de_forca_bruta", side_effect=KeyboardInterrupt
        ):
            codigo, _, erros = rodar_cli("crack", "0" * 32, "--brute")
        self.assertEqual(codigo, 130)
        self.assertIn("interrompido", erros)

    def test_estimate_mostra_a_explosao(self):
        codigo, saida, _ = rodar_cli(
            "estimate", "--charset", "numeros", "--max", "6", "--speed", "1000"
        )
        self.assertEqual(codigo, 0)
        self.assertIn("1.000.000", saida)
        self.assertIn("16 minutos", saida)

    def test_estimate_recusa_velocidade_invalida(self):
        for valor in ("0", "-5", "inf", "nan", "abc"):
            with self.subTest(valor=valor), self.assertRaises(SystemExit):
                rodar_cli("estimate", f"--speed={valor}")


if __name__ == "__main__":
    unittest.main()
