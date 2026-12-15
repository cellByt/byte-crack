"""
Testes automatizados da Etapa 1.

Rode com:
    python -m unittest discover -s tests

Testes servem para garantir que, quando você mudar o código no futuro
(nas próximas etapas), nada que já funcionava quebrou sem você perceber.
"""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from bytecrack.hashing import (
    algoritmos_candidatos,
    calcular_hash,
    identificar_por_comprimento,
)
from bytecrack.dictionary import (
    ataque_de_dicionario,
    ataque_de_dicionario_multi,
    contar_linhas,
)
from bytecrack.cli import main


class TestHashing(unittest.TestCase):
    def test_md5_valor_conhecido(self):
        # Hash MD5 oficial de "123456" (dá para conferir em qualquer site).
        self.assertEqual(
            calcular_hash("123456", "md5"),
            "e10adc3949ba59abbe56e057f20f883e",
        )

    def test_sha256_valor_conhecido(self):
        self.assertEqual(
            calcular_hash("password", "sha256"),
            "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8",
        )

    def test_salt_muda_o_hash(self):
        sem_salt = calcular_hash("123456", "sha256")
        com_salt = calcular_hash("123456", "sha256", salt="xyz")
        self.assertNotEqual(sem_salt, com_salt)

    def test_modo_salt_importa(self):
        sufixo = calcular_hash("abc", "md5", salt="123", modo_salt="sufixo")
        prefixo = calcular_hash("abc", "md5", salt="123", modo_salt="prefixo")
        self.assertNotEqual(sufixo, prefixo)

    def test_algoritmo_invalido(self):
        with self.assertRaises(ValueError):
            calcular_hash("teste", "algoritmo-que-nao-existe")

    def test_identificar_por_comprimento(self):
        md5 = calcular_hash("teste", "md5")
        self.assertIn("md5", identificar_por_comprimento(md5))


class TestAtaqueDeDicionario(unittest.TestCase):
    def setUp(self):
        # Cria uma wordlist temporária só para o teste.
        self.arquivo = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        self.arquivo.write("admin\n123456\nsenha123\n")
        self.arquivo.close()

    def tearDown(self):
        os.unlink(self.arquivo.name)

    def test_encontra_senha_na_lista(self):
        alvo = calcular_hash("senha123", "sha256")
        resultado = ataque_de_dicionario(alvo, self.arquivo.name, "sha256")
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "senha123")

    def test_nao_encontra_senha_forte(self):
        alvo = calcular_hash("S3nh@-Mu1t0-F0rt3!", "sha256")
        resultado = ataque_de_dicionario(alvo, self.arquivo.name, "sha256")
        self.assertFalse(resultado["encontrada"])

    def test_funciona_com_salt(self):
        alvo = calcular_hash("admin", "md5", salt="abc")
        resultado = ataque_de_dicionario(
            alvo, self.arquivo.name, "md5", salt="abc"
        )
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "admin")


class TestContarLinhas(unittest.TestCase):
    """A contagem precisa bater com o nº real de senhas lidas no ataque."""

    def _wordlist(self, conteudo):
        arquivo = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        arquivo.write(conteudo)
        arquivo.close()
        self.addCleanup(os.unlink, arquivo.name)
        return arquivo.name

    def test_com_quebra_de_linha_final(self):
        self.assertEqual(contar_linhas(self._wordlist("a\nb\nc\n")), 3)

    def test_ultima_linha_sem_quebra(self):
        # Antes isto contava 2 e perdia a última senha.
        self.assertEqual(contar_linhas(self._wordlist("a\nb\nc")), 3)

    def test_uma_linha_sem_quebra(self):
        # Caso que fazia a CLI dizer "wordlist vazia" por engano.
        self.assertEqual(contar_linhas(self._wordlist("senha123")), 1)

    def test_arquivo_vazio(self):
        self.assertEqual(contar_linhas(self._wordlist("")), 0)

    def test_ataque_acha_senha_na_ultima_linha_sem_quebra(self):
        caminho = self._wordlist("admin\n123456\nsenha123")  # sem \n no fim
        alvo = calcular_hash("senha123", "md5")
        resultado = ataque_de_dicionario(alvo, caminho, "md5")
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "senha123")


class TestAlgoritmosCandidatos(unittest.TestCase):
    """Regra compartilhada entre a CLI e a GUI para escolher os algoritmos."""

    def test_algoritmo_escolhido_usa_so_ele(self):
        algoritmos, auto = algoritmos_candidatos("qualquer-coisa", "sha256")
        self.assertEqual(algoritmos, ["sha256"])
        self.assertFalse(auto)

    def test_sem_escolha_detecta_pelo_comprimento(self):
        md5 = calcular_hash("teste", "md5")  # 32 caracteres
        algoritmos, auto = algoritmos_candidatos(md5)
        self.assertEqual(algoritmos, ["md5"])
        self.assertTrue(auto)

    def test_comprimento_desconhecido_levanta_erro(self):
        with self.assertRaises(ValueError):
            algoritmos_candidatos("abc")


class TestAtaqueDeDicionarioMulti(unittest.TestCase):
    """Testa o motor da detecção automática (Etapa 2)."""

    def setUp(self):
        self.arquivo = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        self.arquivo.write("admin\n123456\nsenha123\n")
        self.arquivo.close()

    def tearDown(self):
        os.unlink(self.arquivo.name)

    def test_encontra_e_informa_o_algoritmo(self):
        alvo = calcular_hash("senha123", "sha256")
        resultado = ataque_de_dicionario_multi(
            alvo, self.arquivo.name, ["sha256"]
        )
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "senha123")
        self.assertEqual(resultado["algoritmo"], "sha256")

    def test_descobre_o_algoritmo_certo_entre_candidatos(self):
        # Mesmo passando vários candidatos, deve apontar o que realmente bate.
        alvo = calcular_hash("admin", "sha512")
        resultado = ataque_de_dicionario_multi(
            alvo, self.arquivo.name, ["sha512", "sha256", "md5"]
        )
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["senha"], "admin")
        self.assertEqual(resultado["algoritmo"], "sha512")

    def test_nao_encontra_senha_forte(self):
        alvo = calcular_hash("S3nh@-Mu1t0-F0rt3!", "md5")
        resultado = ataque_de_dicionario_multi(
            alvo, self.arquivo.name, ["md5"]
        )
        self.assertFalse(resultado["encontrada"])
        self.assertIsNone(resultado["algoritmo"])

    def test_funciona_com_salt(self):
        alvo = calcular_hash("admin", "md5", salt="abc")
        resultado = ataque_de_dicionario_multi(
            alvo, self.arquivo.name, ["md5"], salt="abc"
        )
        self.assertTrue(resultado["encontrada"])
        self.assertEqual(resultado["algoritmo"], "md5")


class TestCrackDeteccaoAutomatica(unittest.TestCase):
    """Testa o comando `crack` sem --algo (detecção automática pela CLI)."""

    def setUp(self):
        self.arquivo = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        self.arquivo.write("admin\n123456\nsenha123\n")
        self.arquivo.close()

    def tearDown(self):
        os.unlink(self.arquivo.name)

    def _rodar_crack(self, argv):
        """Roda main() capturando o stdout, devolve (codigo, saida)."""
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            codigo = main(argv)
        return codigo, buffer.getvalue()

    def test_detecta_md5_sem_algo(self):
        alvo = calcular_hash("123456", "md5")  # 32 caracteres -> md5
        codigo, saida = self._rodar_crack(
            ["crack", alvo, "-w", self.arquivo.name]
        )
        self.assertEqual(codigo, 0)
        self.assertIn("SENHA ENCONTRADA: 123456", saida)
        self.assertIn("Algoritmo detectado: md5", saida)

    def test_detecta_sha256_sem_algo(self):
        alvo = calcular_hash("senha123", "sha256")  # 64 caracteres -> sha256
        codigo, saida = self._rodar_crack(
            ["crack", alvo, "-w", self.arquivo.name]
        )
        self.assertEqual(codigo, 0)
        self.assertIn("Algoritmo detectado: sha256", saida)

    def test_algo_explicito_continua_funcionando(self):
        alvo = calcular_hash("admin", "md5")
        codigo, saida = self._rodar_crack(
            ["crack", alvo, "-w", self.arquivo.name, "--algo", "md5"]
        )
        self.assertEqual(codigo, 0)
        self.assertIn("SENHA ENCONTRADA: admin", saida)
        # Com --algo explícito não mostramos a linha de detecção.
        self.assertNotIn("Algoritmo detectado:", saida)

    def test_comprimento_desconhecido_pede_algo(self):
        # Um hash com comprimento que não casa com nenhum algoritmo conhecido.
        codigo, saida = self._rodar_crack(
            ["crack", "abc123", "-w", self.arquivo.name]
        )
        self.assertEqual(codigo, 1)


if __name__ == "__main__":
    unittest.main()
