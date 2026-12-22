"""
Testes da interface gráfica (GUI).

A GUI depende do tkinter e de um "display" gráfico. Em ambientes sem um dos
dois (por exemplo, um servidor sem tela), estes testes são PULADOS automaticamente
em vez de falharem — a CLI não depende de nada disso.

Para rodar a GUI de verdade num servidor Linux sem tela, use um display virtual:
    xvfb-run -a python -m unittest tests.test_gui
"""

import os
import tempfile
import unittest

try:
    import tkinter as tk

    TKINTER_DISPONIVEL = True
except ImportError:
    TKINTER_DISPONIVEL = False


def _criar_raiz():
    """Tenta criar uma janela Tk; devolve None se não houver display."""
    try:
        return tk.Tk()
    except tk.TclError:
        return None


@unittest.skipUnless(TKINTER_DISPONIVEL, "tkinter não está disponível")
class TestGui(unittest.TestCase):
    def setUp(self):
        self.raiz = _criar_raiz()
        if self.raiz is None:
            self.skipTest("sem display gráfico disponível")
        # Importa aqui para o arquivo ser importável mesmo sem tkinter.
        from bytecrack.gui import AplicativoByteCrack

        self.raiz.withdraw()  # não precisa aparecer na tela
        self.app = AplicativoByteCrack(self.raiz)

    def tearDown(self):
        if getattr(self, "raiz", None) is not None:
            self.raiz.destroy()

    def test_calcular_hash_mostra_md5_conhecido(self):
        self.app.entrada_texto_hash.insert(0, "123456")
        self.app.combo_algo_hash.set("md5")
        self.app._calcular_hash()
        self.assertEqual(
            self.app.saida_hash.get(), "e10adc3949ba59abbe56e057f20f883e"
        )

    def test_identificar_aponta_candidato(self):
        self.app.entrada_hash_id.insert(0, "e10adc3949ba59abbe56e057f20f883e")
        self.app._identificar()
        self.assertIn("md5", self.app.saida_id.cget("text"))

    def test_quebrar_detecta_e_encontra_a_senha(self):
        # Cria uma wordlist temporária e um alvo MD5 de "admin".
        arquivo = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        arquivo.write("admin\n123456\nsenha123\n")
        arquivo.close()
        self.addCleanup(os.unlink, arquivo.name)

        from bytecrack.hashing import calcular_hash

        alvo = calcular_hash("admin", "md5")
        self.app.entrada_hash.insert(0, alvo)
        self.app.entrada_wordlist.insert(0, arquivo.name)
        self.app.combo_algo.set("Detectar automaticamente")

        self.app._iniciar_quebra()

        # O ataque roda numa thread; esperamos ela terminar e processamos a fila.
        self.app.thread_ataque.join(timeout=10)
        self.assertFalse(self.app.thread_ataque.is_alive())
        # Esvazia a fila manualmente (sem depender do loop after()).
        self.app._processar_fila()

        conteudo = self.app.log.get("1.0", tk.END)
        self.assertIn("SENHA ENCONTRADA: admin", conteudo)
        self.assertIn("Algoritmo detectado: md5", conteudo)

    def _preparar_forca_bruta(self, senha, conjunto, maximo):
        from bytecrack.gui import ATAQUE_FORCA_BRUTA
        from bytecrack.hashing import calcular_hash

        self.app.entrada_hash.insert(0, calcular_hash(senha, "sha1"))
        self.app.combo_ataque.set(ATAQUE_FORCA_BRUTA)
        self.app._trocar_ataque()
        self.app.combo_conjunto.set(conjunto)
        self.app.entrada_maximo.set(maximo)

    def test_forca_bruta_encontra_a_senha(self):
        self._preparar_forca_bruta("407", "numeros", 3)
        self.app._iniciar_quebra()
        self.app.thread_ataque.join(timeout=10)
        self.app._processar_fila()

        conteudo = self.app.log.get("1.0", tk.END)
        self.assertIn("Espaço de busca: 1.110 combinações", conteudo)
        self.assertIn("SENHA ENCONTRADA: 407", conteudo)
        self.assertEqual(str(self.app.botao_parar.cget("state")), "disabled")

    def test_forca_bruta_com_tamanho_invalido_nao_inicia(self):
        self._preparar_forca_bruta("407", "numeros", 0)
        self.app._iniciar_quebra()
        self.assertIsNone(self.app.thread_ataque)
        self.assertIn("tamanho máximo", self.app.log.get("1.0", tk.END))

    def test_botao_parar_interrompe_o_ataque(self):
        # Espaço de busca enorme: sem o Parar, este teste levaria séculos.
        self._preparar_forca_bruta("NaoVaiAchar!", "tudo", 12)
        self.app._iniciar_quebra()
        self.app.botao_parar.invoke()
        self.app.thread_ataque.join(timeout=10)
        self.assertFalse(self.app.thread_ataque.is_alive())
        self.app._processar_fila()
        self.assertIn("interrompido", self.app.log.get("1.0", tk.END))


if __name__ == "__main__":
    unittest.main()
