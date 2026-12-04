"""
Testes da versão 3.6.2: "carro" vira "veículo" em todo texto do sistema
(pedido do aluno: no Movimento › Veículos aparecia "duplo clique registra a
saída do carro").

- nenhum texto que aparece na tela fala em "carro" (os nomes internos do
  código e o nome antigo de um evento do histórico ficam);
- a linguagem de comandos: "a pé" é "sem veiculo" (ou "sem veículo"); o
  "sem carro" de antes continua valendo, como sinônimo;
- o evento "Terceiro carro da mesma pessoa liberado", gravado até a 3.6.1
  no histórico encadeado (que não se reescreve), continua sendo a exceção
  "Terceiro veículo"; os novos se gravam com "veículo".
"""

import ast
import io
import os
import re
import tokenize
import unittest

import tkinter as tk

from portaria import dados, excecoes
from portaria.componentes import Aviso
from portaria.dados_modulos import cpf_ficticio
from portaria.linguagem.lexico import PALAVRAS_CHAVE, PALAVRA_CHAVE, tokenizar
from portaria.tela_controle import LISTAS

from .test_interface import BaseInterface
from .test_linguagem import CARLA, BaseBanco

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARRO = re.compile(r"carro", re.I)
# o que pode continuar com "carro": chaves e valores internos (não aparecem
# na tela) e o nome do evento gravado até a 3.6.1
PERMITIDOS = {
    '"carro"', '"carros"', '"carro_ficou"', '"carro_ja_saiu"',
    '"so_carro"', '"outro_carro"', '"autorizacao_carros"',
    '"carro_sem_dono"', '"saida_carro"',
    '"Terceiro carro da mesma pessoa liberado"',
}


def _docstrings(fonte):
    linhas = set()
    for no in ast.walk(ast.parse(fonte)):
        if isinstance(no, (ast.Module, ast.FunctionDef, ast.ClassDef,
                           ast.AsyncFunctionDef)) and no.body:
            p = no.body[0]
            if (isinstance(p, ast.Expr) and isinstance(p.value, ast.Constant)
                    and isinstance(p.value.value, str)):
                linhas.update(range(p.lineno, p.end_lineno + 1))
    return linhas


def textos_com_carro():
    """[(arquivo:linha, texto)] das strings do pacote com "carro" (sem as
    docstrings, os comentários e o SQL das tabelas)."""
    achados = []
    for raiz, _, arquivos in os.walk(os.path.join(RAIZ, "portaria")):
        for nome in arquivos:
            if not nome.endswith(".py"):
                continue
            caminho = os.path.join(raiz, nome)
            with open(caminho, encoding="utf-8") as arquivo:
                fonte = arquivo.read()
            docs = _docstrings(fonte)
            for tok in tokenize.generate_tokens(io.StringIO(fonte).readline):
                if tok.type not in (tokenize.STRING, tokenize.FSTRING_MIDDLE):
                    continue
                if (tok.start[0] in docs or "CREATE " in tok.string
                        or not CARRO.search(tok.string)
                        or tok.string in PERMITIDOS):
                    continue
                achados.append((f"{nome}:{tok.start[0]}", tok.string))
    return achados


class TestNenhumCarroNaTela(unittest.TestCase):
    def test_nenhum_texto_fala_em_carro(self):
        self.assertEqual(textos_com_carro(), [])

    def test_a_varredura_acha_um_texto_com_carro(self):
        """O teste acima não passa por não olhar nada: a varredura acha o
        texto antigo, se ele voltar."""
        fonte = 'x = "duplo clique registra a saída do carro"\n'
        toks = [t for t in tokenize.generate_tokens(io.StringIO(fonte).readline)
                if t.type == tokenize.STRING]
        self.assertTrue(CARRO.search(toks[0].string))
        self.assertNotIn(toks[0].string, PERMITIDOS)


class TestMovimentoVeiculos(BaseInterface):
    def test_status_da_lista_de_veiculos(self):
        """O texto do vídeo do aluno: a lista Veículos do Movimento."""
        tela = self.app.tela_cadastro
        self.app.ir_para(self.app.aba_controle)
        tela.seletor_lista.selecionar(LISTAS[1])
        texto = tela.lbl_status.cget("text")
        self.assertIn("duplo clique registra a saída do veículo", texto)
        self.assertNotIn("carro", texto.lower())


class TestPalavraVeiculoNaLinguagem(BaseBanco):
    def test_veiculo_e_carro_sao_a_mesma_palavra(self):
        for texto in ("sem veiculo", "sem veículo", "sem Veículo",
                      "sem carro"):
            with self.subTest(texto=texto):
                tokens, _ = tokenizar(texto)
                self.assertEqual((tokens[1].tipo, tokens[1].valor),
                                 (PALAVRA_CHAVE, "veiculo"))
                self.assertEqual(tokens[1].lexema, texto.split()[1])

    def test_palavras_da_linguagem(self):
        self.assertIn("veiculo", PALAVRAS_CHAVE)      # o Tab completa
        self.assertNotIn("carro", PALAVRAS_CHAVE)

    def test_saida_a_pe_nas_tres_formas_da_o_mesmo_plano(self):
        planos = set()
        for forma in ("sem veiculo", "sem veículo", "sem carro"):
            a = self.analisar(f"saida {CARLA} {forma}")
            self.assertIsNone(a.erro, forma)
            planos.add(repr(a.plano))
            self.assertTrue(any(c.descricao == "Sai a pé"
                                for c in a.checagens), forma)
        self.assertEqual(len(planos), 1)

    def test_sem_sem_a_palavra_explica_com_veiculo(self):
        a = self.analisar(f"saida {CARLA} sem")
        self.assertIsNotNone(a.erro)
        self.assertIn('"veiculo"', a.erro.mensagem)
        self.assertIn("sem veículo", a.erro.dica)

    def test_placa_e_sem_veiculo_juntos_sao_recusados(self):
        a = self.analisar(f"saida {CARLA} placa ABC1D23 sem veículo")
        self.assertIsNotNone(a.erro)


class TestTerceiroVeiculoNasExcecoes(unittest.TestCase):
    def test_o_evento_novo_fala_em_veiculo(self):
        self.assertEqual(dados.OUTRO_CARRO_LIBERADO,
                         "Terceiro veículo da mesma pessoa liberado")

    def test_o_nome_antigo_continua_sendo_a_mesma_excecao(self):
        for acao in (dados.OUTRO_CARRO_LIBERADO,
                     dados.OUTRO_CARRO_LIBERADO_ATE_361):
            with self.subTest(acao=acao):
                self.assertIn(acao, dados.ACOES_DE_EXCECAO)
                self.assertEqual(excecoes.tipos_do_evento(acao, ""),
                                 ["Terceiro veículo"])

    def test_filtro_tipo_sem_carro(self):
        self.assertIn("Terceiro veículo", excecoes.TIPOS)
        self.assertIn("Veículo que já tinha saído", excecoes.TIPOS)
        self.assertFalse([t for t in excecoes.TIPOS if "carro" in t.lower()])

    def test_evento_antigo_no_relatorio_de_excecoes(self):
        linha = excecoes.ler_excecao({
            "acao": dados.OUTRO_CARRO_LIBERADO_ATE_361,
            "detalhe": "Carla Souza: entrou com o carro XYZ1A23. "
                       "Justificativa: Visita do pai. Operador: paulo.",
            "momento": "2026-11-20 10:00:00", "usuario": "ana",
            "nome": "Carla Souza", "cpf": CARLA})
        self.assertEqual(linha["tipos"], ["Terceiro veículo"])
        self.assertEqual(excecoes.filtrar([linha], "Terceiro veículo"),
                         [linha])


class TestTextosMaioresCabem(BaseInterface):
    """"veículo" é mais comprido que "carro": os textos que ficam numa
    linha ao lado de um link continuam inteiros (achado nos prints da
    3.6.2: "Quem pode retirar o veículo NE…" e "fechamento às 23:0")."""

    def test_quem_pode_retirar_cabe_ao_lado_de_desativar_placa(self):
        otavio = cpf_ficticio(862883667)
        self.banco.cadastrar_pessoa(otavio, "Otávio Reis", "31987654321",
                                    ["NEY4829", "QWE1E34"], "Visitante",
                                    "ana.admin", empresa="")
        self.app.ir_para(self.app.aba_pessoas)
        aba = self.app.tela_pessoas
        aba.atualizar()
        for linha in aba.tabela.get_children():
            if aba.tabela.set(linha, "nome") == "Otávio Reis":
                aba.tabela.selection_set(linha)
                aba.ao_selecionar()
        aba.seletor_ficha.selecionar("Veículo")
        self.janela.deiconify()
        for geometria in ("1475x1100", "1280x800", "1100x600"):
            with self.subTest(geometria=geometria):
                self.janela.geometry(geometria)
                self.janela.update()
                lbl = aba.lbl_veiculo
                self.assertEqual(lbl.cget("text"), "Quem pode retirar NEY-4829")
                self.assertLessEqual(lbl.winfo_reqwidth(), lbl.winfo_width())

    def test_faixa_com_link_nao_corta_o_fim_do_texto(self):
        self.janela.deiconify()
        caixa = tk.Frame(self.janela, height=200)
        caixa.place(x=0, y=0)
        aviso = Aviso(caixa)
        aviso.pack(fill="x")
        caixa.pack_propagate(False)
        for largura in range(300, 561, 20):
            with self.subTest(largura=largura):
                caixa.configure(width=largura)
                aviso.mostrar("alerta", "1 veículo com o dono fora do campus "
                              "— fechamento às 23:00", acao="Ver veículos",
                              comando=lambda: None)
                self.janela.update()
                self.assertLessEqual(aviso.lbl.winfo_reqwidth(),
                                     aviso.lbl.winfo_width())


if __name__ == "__main__":
    unittest.main()
