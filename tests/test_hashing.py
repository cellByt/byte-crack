"""
Testes automatizados da Etapa 1.

Rode com:
    python -m unittest discover -s tests

Testes servem para garantir que, quando você mudar o código no futuro
(nas próximas etapas), nada que já funcionava quebrou sem você perceber.
"""

import os
import tempfile
import unittest

from bytecrack.hashing import calcular_hash, identificar_por_comprimento
from bytecrack.dictionary import ataque_de_dicionario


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


if __name__ == "__main__":
    unittest.main()
