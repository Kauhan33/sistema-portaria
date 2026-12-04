"""Testa a tela de verdade: preenche campos e clica nos botões (janela oculta)."""

import json
import os
import shutil
import sqlite3
import tempfile
import tkinter as tk
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from portaria import dados, estilo
from portaria.componentes import Botao, BotaoTk
from portaria.interface import AppPortaria
from portaria.tela_autorizacao import JanelaAutorizacao
from portaria.tela_recuperacao import JanelaCodigos
from portaria.tela_veiculo import JanelaVeiculo
from portaria.usuarios import (LIMITE_TENTATIVAS, MINUTOS_INATIVIDADE,
                               autenticar, gerar_hash)
from portaria.validacao import FORMATO, converter_data

VISITA_ANTIGA = {"nome": "Beto Rocha", "cpf": "11144477735",
                 "celular": "31933334444", "placa": "QWE1234",
                 "tipo": "Professor", "entrada": "15/10/2026 07:00",
                 "saida": "15/10/2026 12:00", "empresa": "",
                 "motivo": ""}


# Relógio fixo do app nos testes: uma quarta-feira às 10:00, com o campus
# aberto e todas as categorias dentro do horário (as regras de horário não
# dependem da hora em que os testes rodam).
AGORA = datetime(2026, 10, 21, 10, 0)


def ha_uma_hora():
    return (AGORA - timedelta(hours=1)).strftime(FORMATO)


def agora_menos(minutos):
    """Momento de hoje (não vira ontem perto da meia-noite)."""
    momento = max(AGORA - timedelta(minutes=minutos),
                  AGORA.replace(hour=0, minute=0))
    return momento.strftime(FORMATO)


def agora_texto():
    return AGORA.strftime(FORMATO)


def criar_usuario(banco, nome, login, perfil, senha, autor=None,
                  trocar_senha=False):
    """Sem autor só cria o primeiro usuário (primeiro acesso). O usuário
    criado já definiu a senha dele (trocar_senha=True: ainda não, RN39)."""
    id_ = banco.criar_usuario(nome, login, perfil, gerar_hash(senha), autor,
                              trocar_senha=trocar_senha)
    return {"id": id_, "login": login, "nome": nome, "perfil": perfil}


class BaseInterface(unittest.TestCase):
    """
    Uma janela Tk (oculta) por classe de teste: criar e destruir um tk.Tk()
    custa caro. Cada teste monta o app numa janela Toplevel nova, filha dela.
    """
    entrar_como = "admin"      # "admin", "porteiro" ou None (abre no login)
    com_usuarios = True        # False = banco vazio (primeiro acesso)

    @classmethod
    def setUpClass(cls):
        try:
            cls.raiz = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("sem tela disponível para o Tkinter")
        cls.raiz.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.raiz.destroy()

    def _sem_erro_no_tk(self):
        if self.erros_tk:
            self.fail(f"erro num callback do Tk: {self.erros_tk[0]!r} "
                      f"({len(self.erros_tk)} no total)")

    def nova_janela(self):
        janela = tk.Toplevel(self.raiz)
        janela.withdraw()
        return janela

    def setUp(self):
        # erro dentro de um callback do Tk (clique, <Configure>, after...):
        # o Tk só imprime e segue, e o teste passaria assim mesmo. Aqui ele
        # é guardado e o teste falha no fim (foi assim que um RecursionError
        # ao abrir Pessoas › Pessoas desativadas passou despercebido na 2.3 e 2.4)
        self.erros_tk = []
        self.raiz.report_callback_exception = (
            lambda tipo, erro, rastro: self.erros_tk.append(erro))
        self.addCleanup(self._sem_erro_no_tk)
        self.janela = self.nova_janela()
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho_db = os.path.join(self.pasta.name, "portaria.db")
        self.caminho_json = os.path.join(self.pasta.name, "registros_portaria.json")

        # caixas de mensagem e de diálogo viram "falsas" para o teste não travar
        self.msg = mock.MagicMock()
        self.msg.askyesno.return_value = True
        self.arquivo = mock.MagicMock()           # "Salvar como"
        # todas as telas usam portaria.mensagens: um patch só cobre tudo
        patcher = mock.patch.multiple("portaria.mensagens", messagebox=self.msg,
                                      filedialog=self.arquivo)
        patcher.start()
        self.addCleanup(patcher.stop)
        # o diálogo de autorização não trava o teste: cada teste diz como
        # "responder" (responder_autorizacao); sem resposta = Cancelar
        self.autorizacoes = []
        self.responder_autorizacao = None

        def esperar(dialogo):
            self.autorizacoes.append(dialogo)
            if self.responder_autorizacao:
                self.responder_autorizacao(dialogo)

        patcher = mock.patch.object(JanelaAutorizacao, "esperar", esperar)
        patcher.start()
        self.addCleanup(patcher.stop)
        # a pergunta do carro ("Saiu com o veículo?") também: sem resposta
        # definida, escolhe o botão destacado, o do Enter (saiu de carro /
        # saiu junto / liberar com a senha / de carro, se a última visita
        # foi de carro); responder_veiculo = valor escolhido, None = Cancelar
        self.perguntas_veiculo = []
        self.responder_veiculo = "principal"

        def esperar_veiculo(dialogo):
            self.perguntas_veiculo.append(dialogo.janela.title())
            if callable(self.responder_veiculo):
                self.responder_veiculo(dialogo)
            elif self.responder_veiculo == "principal":
                dialogo.escolher(dialogo.padrao)
            elif self.responder_veiculo is not None:
                dialogo.escolher(self.responder_veiculo)

        patcher = mock.patch.object(JanelaVeiculo, "esperar", esperar_veiculo)
        patcher.start()
        self.addCleanup(patcher.stop)
        # os códigos de recuperação (RN38): o teste guarda o que apareceu e,
        # sem outra resposta, marca "Guardei" e continua
        self.codigos_mostrados = []
        self.responder_codigos = "guardei"

        def esperar_codigos(janela):
            self.codigos_mostrados.append(list(janela.codigos))
            if callable(self.responder_codigos):
                self.responder_codigos(janela)
            elif self.responder_codigos == "guardei":
                janela.alternador.alternar()
                janela.continuar()

        patcher = mock.patch.object(JanelaCodigos, "esperar", esperar_codigos)
        patcher.start()
        self.addCleanup(patcher.stop)
        # "Imprimir" não abre o navegador de verdade
        self.navegador = mock.MagicMock()
        patcher = mock.patch("portaria.tela_recuperacao.webbrowser",
                             self.navegador)
        patcher.start()
        self.addCleanup(patcher.stop)
        # (nem o da autorização de entrada e do relatório)
        patcher = mock.patch("portaria.impressao.webbrowser", self.navegador)
        patcher.start()
        self.addCleanup(patcher.stop)

        # "Seguir o Windows" lê o registro: nos testes o Windows está sempre
        # no claro (o resultado não depende do tema do computador) e cada
        # teste termina com o tema claro de volta
        patcher = mock.patch("portaria.estilo.windows_usa_tema_escuro",
                             return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(estilo.usar_tema, "claro")
        # o ícone o Tk carrega a cada janela nova e não devolve os objetos
        # gráficos: com mil testes no mesmo processo estoura o limite do
        # Windows (o programa de verdade carrega uma vez só)
        patcher = mock.patch.object(AppPortaria, "_aplicar_icone")
        patcher.start()
        self.addCleanup(patcher.stop)

        self.agora = AGORA
        self.banco = dados.Banco(self.caminho_db)
        if self.com_usuarios:
            self.admin = criar_usuario(self.banco, "Ana Admin", "ana.admin",
                                       "admin", "senha123")
            self.porteiro = criar_usuario(self.banco, "Paulo Porteiro", "paulo",
                                          "porteiro", "senha456", "ana.admin")
        usuario = {"admin": getattr(self, "admin", None),
                   "porteiro": getattr(self, "porteiro", None)}.get(self.entrar_como)
        self.app = AppPortaria(self.caminho_db, self.janela,
                               json_antigo=self.caminho_json, usuario=usuario,
                               relogio=lambda: self.agora)

    def tearDown(self):
        # cancela os temporizadores (ex.: o aviso que some em 10 s) para não
        # dispararem no teste seguinte, que usa a mesma janela Tk
        for ident in self.raiz.tk.splitlist(self.raiz.tk.call("after", "info")):
            self.raiz.tk.call("after", "cancel", ident)
        self.app.janela.destroy()
        self.pasta.cleanup()

    def no_banco(self):
        return self.banco.listar()

    def autorizar_com_senha(self, login="ana.admin", senha="senha123",
                            justificativa="Dono ligou e autorizou a retirada"):
        """O administrador digita login e senha no diálogo de autorização
        (vale também para o administrador logado, que redigita a sua)."""
        def responder(dialogo):
            if dialogo.pede_senha:
                dialogo.login.delete(0, tk.END)
                dialogo.login.insert(0, login)
                dialogo.senha.insert(0, senha)
            dialogo.justificativa.insert(0, justificativa)
            dialogo.confirmar()
        self.responder_autorizacao = responder

    def respostas_veiculo(self, *valores):
        """Responde as perguntas do carro em ordem (None = Cancelar)."""
        fila = list(valores)

        def responder(dialogo):
            valor = fila.pop(0)
            if valor is not None:
                dialogo.escolher(valor)
        self.responder_veiculo = responder

    def acoes(self):
        return [(e["usuario"], e["acao"]) for e in self.banco.listar_eventos()]

    def preencher(self, nome="Ana Silva", cpf="52998224725",
                  celular="31987654321", placa="", tipo="Visitante"):
        self.app.nome.insert(0, nome)
        self.app.cpf.insert(0, cpf)
        self.app.celular.insert(0, celular)
        self.app.var_placa.set(placa)
        self.app.tipo.set(tipo)
        self.app.empresa.delete(0, tk.END)
        self.app.empresa.insert(0, "Empresa Teste")
        self.app.motivo.delete(0, tk.END)
        self.app.motivo.insert(0, "Reunião")

    def cadastrar_um(self):
        self.preencher()
        self.app.cadastrar()
        return self.app.tabela.get_children()[0]

    def botoes(self, widget):
        """Textos de todos os botões desenhados (Botao) dentro de `widget`."""
        achados = []
        for filho in widget.winfo_children():
            if isinstance(filho, (Botao, BotaoTk)):
                achados.append(filho.cget("text"))
            achados.extend(self.botoes(filho))
        return achados

    def buscar(self, texto):
        """Digita na busca do Movimento (procura no histórico inteiro)."""
        self.app.busca.delete(0, tk.END)
        self.app.busca.insert(0, texto)
        self.app.tela_cadastro.atualizar_tabela()

    def textos(self, widget):
        """Texto de todos os widgets dentro de `widget` que têm a opção text."""
        textos = []
        for filho in widget.winfo_children():
            if "text" in filho.keys():
                textos.append(str(filho.cget("text")))
            textos.extend(self.textos(filho))
        return textos


class TestCadastroComoAdmin(BaseInterface):
    def test_cadastrar_salva_no_banco_e_limpa_o_formulario(self):
        self.preencher(placa="abc1d23")
        self.app.cadastrar()
        # sem caixinha para fechar: o aviso aparece no rodapé do Movimento
        self.msg.showinfo.assert_not_called()
        aviso = self.app.lbl_aviso.cget("text")
        self.assertTrue(aviso.startswith("Registro cadastrado com sucesso! "
                                         "Entrada de Ana às "), aviso)
        self.assertTrue(aviso.endswith("."), aviso)
        salvos = self.no_banco()
        self.assertEqual(len(salvos), 1)
        self.assertEqual(salvos[0]["placa"], "ABC1D23")
        self.assertEqual(self.app.nome.get(), "")
        self.assertEqual(self.app.tabela.get_children(), (str(salvos[0]["id"]),))
        self.assertIn(("ana.admin", "Cadastro de entrada"), self.acoes())

    def test_cadastro_invalido_mostra_erro_e_nao_salva(self):
        self.preencher(nome="123 456")
        self.app.cadastrar()
        self.msg.showerror.assert_called_once()
        self.assertEqual(self.no_banco(), [])

    def test_nome_e_cpf_vazios_nao_salvam_e_avisam(self):
        """CT-03 | RN01 | negativo | o exemplo do guia: nome e CPF vazios,
        clicar em Registrar entrada -> não salva e avisa o obrigatório."""
        self.preencher(nome="", cpf="")
        self.app.cadastrar()
        self.msg.showerror.assert_called_once()
        titulo, texto = self.msg.showerror.call_args[0][:2]
        self.assertEqual(titulo, "Dados inválidos")
        self.assertIn("obrigatório", texto)
        self.assertEqual(self.no_banco(), [])
        self.assertNotIn(("ana.admin", "Cadastro de entrada"), self.acoes())

    def test_cpf_invalido_nao_salva(self):
        """CT-04 | RN06 | negativo | CPF com o dígito verificador errado."""
        self.preencher(cpf="12345678900")
        self.app.cadastrar()
        titulo, texto = self.msg.showerror.call_args[0][:2]
        self.assertEqual(titulo, "Dados inválidos")
        self.assertIn("CPF inválido", texto)
        self.assertEqual(self.no_banco(), [])

    def test_registrar_saida_e_excluir(self):
        linha = self.cadastrar_um()
        self.app.tabela.selection_set(linha)
        self.app.registrar_saida()
        self.assertIsNotNone(converter_data(self.no_banco()[0]["saida"]))
        self.assertEqual(self.app.tabela.item(linha)["text"], "Saiu")
        self.assertNotEqual(self.app.tabela.set(linha, "Saida"), "—")

        self.app.tabela.selection_set(linha)
        self.app.excluir_selecionado()
        self.assertEqual(self.no_banco(), [])
        self.assertEqual(self.app.tabela.get_children(), ())
        exclusao = self.banco.listar_eventos()[0]
        self.assertEqual((exclusao["usuario"], exclusao["acao"]),
                         ("ana.admin", "Exclusão de registro"))
        self.assertIn("Ana Silva", exclusao["detalhe"])

    def test_admin_ve_botao_excluir_e_aba_usuarios(self):
        self.assertIsNotNone(self.app.btn_excluir)
        self.assertIn("Excluir", self.botoes(self.app.aba_controle))
        self.assertIsNotNone(self.app.aba_usuarios)
        self.assertEqual(self.app.lbl_usuario.cget("text"), "Ana Admin")
        self.assertEqual(self.app.lbl_perfil.cget("text"), "Administrador")

    def test_rotulo_mostra_formato_legivel(self):  # falha F4 da v1
        textos = self.textos(self.app.aba_cad)
        self.assertTrue(any("dd/mm/aaaa" in t for t in textos))
        self.assertTrue(any("hh:mm" in t for t in textos))
        self.assertFalse(any("%d" in t for t in textos))

    def test_enter_cadastra_na_aba_cadastro(self):
        self.preencher()
        self.app.cadastrar(event=mock.Mock())          # como se fosse o Enter
        self.assertEqual(len(self.no_banco()), 1)

    def test_enter_fora_da_aba_cadastro_nao_cadastra(self):
        self.preencher()
        for aba in (self.app.aba_pessoas, self.app.aba_dash,
                    self.app.aba_usuarios):
            with self.subTest(aba=str(aba)):
                self.app.abas.select(aba)
                self.app.cadastrar(event=mock.Mock())
                self.assertEqual(self.no_banco(), [])
        self.msg.showerror.assert_not_called()
        self.msg.showinfo.assert_not_called()


class TestPlacaNoFormulario(BaseInterface):
    """2.3: o desenho acompanha o modelo da placa digitada."""

    def test_placa_antiga_e_mercosul_desenhadas_no_formulario(self):
        desenho = self.app.tela_cadastro.desenho_placa
        self.app.var_placa.set("ney4829")
        self.assertTrue(desenho.antiga)
        textos = [desenho.itemcget(i, "text") for i in desenho.find_all()
                  if desenho.type(i) == "text"]
        self.assertIn("NEY-4829", textos)
        self.assertNotIn("BRASIL", textos)
        self.app.var_placa.set("BRA2E19")
        self.assertFalse(desenho.antiga)
        textos = [desenho.itemcget(i, "text") for i in desenho.find_all()
                  if desenho.type(i) == "text"]
        self.assertIn("BRASIL", textos)


class TestLinhaDesatualizada(BaseInterface):
    """B3: outra estação já deu a saída (ou excluiu) e esta tela não sabe."""

    def setUp(self):
        super().setUp()
        self.preencher()
        self.app.cadastrar()
        self.preencher(nome="Beto Rocha", cpf="11144477735")
        self.app.cadastrar()
        self.ana, self.beto = sorted(r["id"] for r in self.no_banco())

    def test_saida_ja_dada_em_outra_estacao(self):
        self.banco.registrar_saida(self.ana, agora_texto(), autor="paulo")
        tela = self.app.tela_cadastro
        tela.avisar("")
        tela.registrar_saida_da_linha(str(self.ana))
        self.assertIn("já tinha saída ou foi excluída em outra estação",
                      self.msg.showwarning.call_args[0][1])
        self.assertNotIn("registrada", self.app.lbl_aviso.cget("text"))
        self.assertIsNone(tela._para_desfazer)
        self.assertEqual(self.app.tabela.item(str(self.ana))["text"], "Saiu")

    def test_registro_excluido_em_outra_estacao(self):
        self.banco.excluir([self.ana], autor="ana.admin")
        self.app.tela_cadastro.registrar_saida_da_linha(str(self.ana))
        self.assertIn("foi excluída em outra estação",
                      self.msg.showwarning.call_args[0][1])
        self.assertFalse(self.app.tabela.exists(str(self.ana)))

    def test_desfazer_so_o_que_esta_estacao_gravou(self):
        saida_da_outra = agora_texto()
        self.banco.registrar_saida(self.ana, saida_da_outra, autor="paulo")
        self.app.tabela.selection_set([str(self.ana), str(self.beto)])
        tela = self.app.tela_cadastro
        tela.registrar_saida()
        self.assertIn("Saída de Beto registrada", self.app.lbl_aviso.cget("text"))
        self.assertEqual(tela._para_desfazer, [self.beto])
        tela.desfazer_saida()
        self.assertEqual(self.banco.buscar(self.ana)["saida"], saida_da_outra)
        self.assertEqual(self.banco.buscar(self.beto)["saida"], "")

    def test_correcao_aberta_antes_da_saida_de_outra_estacao(self):
        """QA2 A1: corrigir só o nome reabria a visita que outra estação
        tinha fechado (a saída sumia sem rastro)."""
        self.app.tabela.selection_set(str(self.ana))
        self.app.editar_selecionado()
        janela = self.app.janela_edicao
        saida_da_outra = agora_texto()
        self.banco.registrar_saida(self.ana, saida_da_outra, autor="paulo")
        janela.nome.delete(0, tk.END)
        janela.nome.insert(0, "Ana Silva Souza")
        janela.salvar()
        self.assertIn("alterado em outra estação",
                      self.msg.showerror.call_args[0][1])
        registro = self.banco.buscar(self.ana)
        self.assertEqual((registro["nome"], registro["saida"]),
                         ("Ana Silva", saida_da_outra))

    def test_enter_com_o_foco_na_tabela_nao_cadastra(self):
        # a tecla vai para quem tem o foco: a janela precisa estar visível
        self.app.ir_para(self.app.aba_controle)
        self.app.janela.deiconify()
        self.app.janela.update()
        self.app.tabela.focus_force()
        self.app.janela.update()
        self.app.tabela.event_generate("<Return>")
        self.app.janela.withdraw()
        self.msg.showerror.assert_not_called()
        self.assertEqual(len(self.no_banco()), 2)


class TestTelaPequena(BaseInterface):
    """
    B2: notebook 1366x768 com escala 125%: a área útil da janela maximizada
    tem ~1366x670 px reais = 1093x536 px lógicos (os testes rodam com
    escala 1, então o tamanho lógico é o que vale aqui).
    """
    PEQUENA, GRANDE = "1093x536", "1180x760"

    def setUp(self):
        super().setUp()
        for i, cpf in enumerate(("52998224725", "11144477735", "39053344705",
                                 "15350946056", "71428793860")):
            self.banco.inserir(dict(VISITA_ANTIGA, cpf=cpf, saida="", placa="",
                                    entrada=agora_menos(10 * i + 5)))
        self.app.atualizar_tabela()
        self.app.ir_para(self.app.aba_controle)
        self.janela.deiconify()

    def tamanho(self, geometria):
        self.janela.geometry(geometria)
        self.janela.update()

    def linhas_visiveis(self):
        tabela = self.app.tabela
        return sum(1 for i in tabela.get_children() if tabela.bbox(i))

    def test_minimo_da_janela_cabe_na_tela_pequena(self):
        largura, altura = self.janela.minsize()
        self.assertLessEqual(largura, 1093)
        self.assertLessEqual(altura, 536)

    def test_movimento_mostra_ao_menos_4_linhas(self):
        self.tamanho(self.PEQUENA)
        self.assertTrue(self.app.tela_cadastro.compacta)
        self.assertGreaterEqual(self.linhas_visiveis(), 4)
        for botao in (self.app.tela_cadastro.btn_entrada_controle,
                      self.app.tela_cadastro.btn_voltar):
            self.assertTrue(botao.winfo_ismapped())
            self.assertLessEqual(botao.winfo_rooty() + botao.winfo_height(),
                                 self.janela.winfo_rooty() + 536)

    def test_cadastro_cabe_inteiro_na_tela_pequena(self):
        """Enunciado do A3: todos os campos e botões à vista em 1366x768."""
        tela = self.app.tela_cadastro
        self.app.ir_para(self.app.aba_cad)
        # o prestador de serviço é o tipo com mais campos (RN48)
        tela.tipo.set("Prestador de serviço")
        self.tamanho(self.PEQUENA)
        self.janela.update()
        base = self.janela.winfo_rooty() + 536
        for campo in (tela.cpf, tela.nome, tela.celular, tela.tipo, tela.empresa,
                      tela.motivo, tela.anfitriao, tela.saida, tela.btn_cadastrar,
                      tela.btn_limpar, tela.btn_cancelar):
            self.assertTrue(campo.winfo_ismapped(), campo)
            self.assertLessEqual(campo.winfo_rooty() + campo.winfo_height(),
                                 base, campo)

    def test_tela_grande_volta_ao_layout_normal(self):
        if self.janela.winfo_screenheight() < 760:
            # o Windows não deixa a janela passar da altura do monitor
            self.skipTest("monitor mais baixo que a janela GRANDE (760 px)")
        self.tamanho(self.PEQUENA)
        self.tamanho(self.GRANDE)
        tela = self.app.tela_cadastro
        self.assertFalse(tela.compacta)
        self.assertGreaterEqual(self.linhas_visiveis(), 4)

    def _conferir_cabecalho_do_movimento(self):
        """O título "Movimento" numa linha própria, no canto de cima; as
        subabas logo embaixo, à esquerda; a pesquisa e o filtro à direita, na
        linha das subabas; os botões no pé da tabela; o status ao lado do
        título."""
        tela = self.app.tela_cadastro
        self.janela.update()
        titulo, seletor = tela.titulo_mov, tela.seletor_lista
        botoes = [b for b in (tela.btn_entrada_controle, tela.btn_saida,
                              tela.btn_corrigir, tela.btn_excluir,
                              tela.btn_atualizar, tela.btn_voltar)
                  if b is not None]
        for w in (titulo, seletor, tela.campo_busca, tela.campo_filtro, *botoes):
            self.assertTrue(w.winfo_ismapped(), w)
        for b in botoes:
            self.assertGreaterEqual(b.winfo_rooty(), tela.tabela.winfo_rooty()
                                    + tela.tabela.winfo_height())
        base_titulo = titulo.winfo_rooty() + titulo.winfo_height()
        self.assertLessEqual(base_titulo, seletor.winfo_rooty())
        self.assertLessEqual(abs(titulo.winfo_rootx() - seletor.winfo_rootx()),
                             2)
        for b in [tela.campo_busca, tela.campo_filtro]:
            self.assertGreater(b.winfo_rootx(), seletor.winfo_rootx()
                               + seletor.winfo_width())
            self.assertGreaterEqual(b.winfo_rooty(), base_titulo)
        self.assertEqual(tela.lbl_status.master.master, tela.barra_titulo_mov)
        self.assertGreaterEqual(self.linhas_visiveis(), 4)

    def test_cabecalho_do_movimento_na_tela_pequena(self):
        self.tamanho(self.PEQUENA)
        self.assertTrue(self.app.tela_cadastro.compacta)
        self._conferir_cabecalho_do_movimento()

    def test_cabecalho_do_movimento_na_tela_grande(self):
        if self.janela.winfo_screenheight() < 900:
            self.skipTest("monitor mais baixo que a janela de 900 px")
        self.tamanho("1400x900")
        self.assertFalse(self.app.tela_cadastro.compacta)
        self._conferir_cabecalho_do_movimento()

    def test_janela_corrigir_cabe_com_os_botoes(self):
        self.tamanho(self.PEQUENA)
        self.app.tabela.selection_set(self.app.tabela.get_children()[0])
        self.app.editar_selecionado()
        dialogo = self.app.tela_cadastro.janela_edicao.janela
        dialogo.update()
        self.assertLessEqual(dialogo.winfo_reqheight(), 536 - 30)  # - barra
        self.assertLessEqual(dialogo.winfo_reqwidth(), 1093)

    def dentro_da_janela(self, widget):
        widget.update()
        return (widget.winfo_ismapped() and
                widget.winfo_rooty() + widget.winfo_height()
                <= self.janela.winfo_rooty() + self.janela.winfo_height())

    def test_configuracoes_botao_e_mensagens_sempre_visiveis(self):
        """QA1 A2/A3/B13: no notebook o erro empurrava "Salvar
        funcionamento" para fora da tela, e o erro/"Salvo" de Categorias
        ficava abaixo do cartão; o erro antigo não sumia ao reler."""
        self.tamanho(self.PEQUENA)
        self.app.ir_para(self.app.aba_configuracoes)
        tela = self.app.tela_configuracoes
        tela.horas_retroativo.delete(0, tk.END)
        tela.horas_retroativo.insert(0, "0")
        tela.salvar_funcionamento()
        self.assertEqual(tela.faixa_funcionamento.tipo, "erro")
        faixa = tela.faixa_funcionamento               # o texto aparece
        self.assertLess(faixa.lbl.winfo_rooty() + faixa.lbl.winfo_height(),
                        self.janela.winfo_rooty() + self.janela.winfo_height())
        self.assertTrue(self.dentro_da_janela(tela.btn_salvar_funcionamento))
        tela.atualizar()                            # reler a página
        self.assertEqual(tela.faixa_funcionamento.tipo, "neutro")
        self.assertTrue(self.dentro_da_janela(tela.btn_salvar_funcionamento))
        tela.seletor.selecionar("Categorias")
        tela.categorias["Aluno"]["ate"].delete(0, tk.END)
        tela.categorias["Aluno"]["ate"].insert(0, "30")
        tela.salvar_regras()
        self.assertEqual(tela.faixa_categorias.tipo, "erro")
        self.assertTrue(self.dentro_da_janela(tela.faixa_categorias))
        tela.categorias["Aluno"]["ate"].delete(0, tk.END)
        tela.categorias["Aluno"]["ate"].insert(0, "-30")
        tela.salvar_regras()
        self.assertEqual(tela.faixa_categorias.tipo, "sucesso")
        self.assertTrue(self.dentro_da_janela(tela.faixa_categorias))

    def test_aviso_com_desfazer_cabe_e_movimento_com_pendencias(self):
        """QA1 M5: com a faixa de pendências o Movimento mostrava 1 a 2
        linhas, e o aviso com Desfazer era cortado e encostava no status."""
        self.agora = AGORA.replace(hour=23, minute=45)
        self.app.atualizar_tabela()
        self.tamanho(self.PEQUENA)
        tela = self.app.tela_cadastro
        self.assertTrue(tela.faixa_pendentes.winfo_ismapped())
        self.assertGreaterEqual(self.linhas_visiveis(), 4)
        tela.avisar("Saída de Bruno registrada às 23:10 (a pé; o veículo "
                    "QWE-1D23 fica no estacionamento).", desfazer=[1])
        self.janela.update()
        self.assertFalse(tela.lbl_status.winfo_ismapped())  # não disputa
        aviso, rodape = tela.quadro_aviso, tela.status_mov
        self.assertLessEqual(aviso.winfo_rootx() + aviso.winfo_width(),
                             rodape.winfo_rootx() + rodape.winfo_width())
        self.assertTrue(tela.btn_desfazer.winfo_ismapped())
        tela._esconder_aviso()
        self.janela.update()
        self.assertTrue(tela.lbl_status.winfo_ismapped())

    def test_colunas_do_movimento_cabem_na_largura(self):
        self.tamanho(self.PEQUENA)
        tabela = self.app.tabela
        colunas = ["#0", *tabela["displaycolumns"]]
        soma = sum(int(tabela.column(c, "width")) for c in colunas)
        self.assertLessEqual(soma, tabela.winfo_width())


class TestMovimento(BaseInterface):
    """A tabela mostra o dia (hoje + quem está no campus); a busca vai ao
    histórico inteiro."""
    entrar_como = "porteiro"

    def setUp(self):
        super().setUp()
        self.antiga = self.banco.inserir(dict(VISITA_ANTIGA))         # já saiu
        self.aberta = self.banco.inserir(dict(                           # dias dentro
            VISITA_ANTIGA, nome="Duda Reis", cpf="39053344705",
            entrada="15/10/2026 08:00", saida=""))
        self.hoje = self.banco.inserir({
            "nome": "Ana Silva", "cpf": "52998224725", "celular": "31987654321",
            "placa": "", "tipo": "Visitante", "entrada": agora_menos(minutos=2),
            "saida": agora_menos(minutos=1)})
        self.app.atualizar_tabela()

    def linhas(self):
        return set(self.app.tabela.get_children())

    def test_tabela_tem_so_o_movimento_do_dia(self):
        self.assertEqual(self.linhas(), {str(self.aberta), str(self.hoje)})
        # B9: "hoje" conta só as entradas de hoje (a aberta é de 15/10)
        self.assertIn("1 entrada hoje", self.app.lbl_status.cget("text"))

    def test_busca_acha_registro_antigo(self):
        self.buscar("beto")
        self.assertEqual(self.linhas(), {str(self.antiga)})
        self.assertIn("1 registro encontrado", self.app.lbl_status.cget("text"))
        self.buscar("")
        self.assertEqual(self.linhas(), {str(self.aberta), str(self.hoje)})

    def test_validar_confere_sobreposicao_com_visita_fora_da_tabela(self):
        # a visita antiga (15/10 07:00-12:00) não está na tabela, mas conta
        self.preencher(nome="Beto Rocha", cpf="11144477735")
        for campo, valor in [(self.app.entrada, "15/10/2026 08:00"),
                             (self.app.saida, "15/10/2026 09:00")]:
            campo.delete(0, tk.END)
            campo.insert(0, valor)
        self.app.cadastrar()
        self.assertIn("já tem um registro nesse período",
                      self.msg.showerror.call_args[0][1])
        self.assertEqual(len(self.no_banco()), 3)

    def test_porteiro_ve_o_cpf_mascarado(self):  # privacidade
        cpf = self.app.tabela.item(str(self.hoje))["values"][1]
        self.assertEqual(cpf, "***.982.247-**")

    def test_no_formulario_o_cpf_digitado_continua_visivel(self):
        self.app.cpf.insert(0, "52998224725")
        self.assertEqual(self.app.cpf.get(), "52998224725")


class TestMovimentoAdmin(BaseInterface):
    def test_admin_ve_o_cpf_completo(self):
        self.banco.inserir({"nome": "Ana Silva", "cpf": "52998224725",
                            "celular": "31987654321", "placa": "",
                            "tipo": "Visitante", "entrada": ha_uma_hora(),
                            "saida": ""})
        self.app.atualizar_tabela()
        linha = self.app.tabela.get_children()[0]
        self.assertEqual(self.app.tabela.item(linha)["values"][1], "529.982.247-25")


class TestDashboard(BaseInterface):
    def valor(self, chave):
        return self.app.cards[chave][0].cget("text")

    def apoio(self, chave):
        return self.app.cards[chave][1].cget("text")

    def test_sem_registros_mostra_zeros(self):
        self.assertEqual(set(self.app.cards),
                         {"dentro", "hoje", "permanencia", "estacionamento",
                          "excedido"})
        self.assertEqual(self.valor("estacionamento"), "0")
        self.assertEqual(self.valor("excedido"), "0")
        self.assertEqual(self.valor("dentro"), "0")
        self.assertEqual(self.valor("hoje"), "0")
        self.assertEqual(self.valor("permanencia"), "—")
        self.assertEqual(self.apoio("permanencia"), "sem saídas registradas")
        self.assertIn("0 registros desde o início",
                      self.app.tela_dashboard.lbl_subtitulo.cget("text"))

    def test_numeros_acompanham_os_registros(self):
        self.banco.inserir(dict(VISITA_ANTIGA))                  # 5 h, com placa
        self.banco.inserir({"nome": "Ana Silva", "cpf": "52998224725",
                            "celular": "31987654321", "placa": "",
                            "tipo": "Visitante", "entrada": agora_menos(1),
                            "saida": ""})
        self.app.atualizar_tabela()
        self.assertEqual(self.valor("dentro"), "1")
        self.assertEqual(self.valor("hoje"), "1")
        # o carro da visita antiga já saiu com ela: o estacionamento está vazio
        self.assertEqual(self.valor("estacionamento"), "0")
        self.assertEqual(self.apoio("estacionamento"), "1 visita com veículo")
        self.assertEqual(self.valor("permanencia"), "5h 00min")
        self.assertEqual(self.apoio("permanencia"), "em 1 visita")
        self.assertIn("2 registros desde o início",
                      self.app.tela_dashboard.lbl_subtitulo.cget("text"))
        # os seis cartões por tipo viraram o gráfico "Pessoas por tipo"
        tipos = {rotulo: (total, extra) for rotulo, total, extra
                 in self.app.tela_dashboard.dados["tipos"]}
        self.assertEqual(tipos["Visitantes"], (1, "1 dentro"))
        self.assertEqual(tipos["Professores"], (1, "0 dentro"))
        self.assertEqual(tipos["Alunos"], (0, "0 dentro"))
        dias = self.app.tela_dashboard.dados["dias"]
        self.assertEqual(len(dias), 7)
        self.assertEqual(dias[-1][1], 1)                         # hoje

    def test_exportar_csv(self):
        self.banco.inserir(dict(VISITA_ANTIGA))
        caminho = os.path.join(self.pasta.name, "saida.csv")
        self.arquivo.asksaveasfilename.return_value = caminho
        dialogo = self.app.tela_dashboard.abrir_exportacao()
        dialogo.janela.withdraw()
        dialogo.periodo(date(2026, 10, 1), date(2026, 10, 31))
        dialogo.exportar()
        with open(caminho, encoding="utf-8-sig") as f:
            linhas = f.read().splitlines()
        self.assertEqual(len(linhas), 2)                 # cabeçalho + 1 visita
        self.assertIn("111.444.777-35", linhas[1])
        self.assertIn("1 registro exportado", self.msg.showinfo.call_args[0][1])
        self.assertIn(("ana.admin", "Exportação de registros"), self.acoes())

    def test_exportar_com_data_invalida_nao_pede_arquivo(self):
        dialogo = self.app.tela_dashboard.abrir_exportacao()
        dialogo.janela.withdraw()
        dialogo.desde.delete(0, tk.END)
        dialogo.desde.insert(0, "31/02/2026")
        dialogo.exportar()
        self.assertIn("Data inválida", dialogo.lbl_erro.cget("text"))
        self.arquivo.asksaveasfilename.assert_not_called()


class TestPorteiro(BaseInterface):
    entrar_como = "porteiro"

    def test_porteiro_cadastra_e_registra_saida(self):
        linha = self.cadastrar_um()
        self.app.tabela.selection_set(linha)
        self.app.registrar_saida()
        self.assertTrue(self.no_banco()[0]["saida"])
        self.assertIn(("paulo", "Saída registrada"), self.acoes())

    def test_porteiro_nao_ve_botao_excluir_nem_aba_usuarios(self):  # RN02
        self.assertIsNone(self.app.btn_excluir)
        botoes = self.botoes(self.app.aba_controle)
        self.assertIn("Corrigir", botoes)          # (a busca enxerga Botao)
        self.assertNotIn("Excluir", botoes)
        self.assertIsNone(self.app.aba_usuarios)
        self.assertIsNone(self.app.tela_usuarios)

    def test_porteiro_nao_exporta_csv(self):
        self.assertIsNone(self.app.tela_dashboard.btn_exportar)
        self.assertNotIn("Exportar CSV", self.botoes(self.app.aba_dash))
        self.assertIsNone(self.app.tela_dashboard.abrir_exportacao())
        self.assertIn("Somente o administrador", self.msg.showerror.call_args[0][1])
        self.arquivo.asksaveasfilename.assert_not_called()

    def test_porteiro_ve_a_aba_pessoas(self):
        self.assertIsNotNone(self.app.tela_pessoas)

    def test_busca_do_porteiro_nao_revela_digitos_do_cpf(self):
        """QA2 M2: '982247' (os dígitos visíveis) e pedaços maiores não
        acham ninguém; o CPF completo acha."""
        self.cadastrar_um()
        self.buscar("5982247")
        self.assertEqual(self.app.tabela.get_children(), ())
        self.buscar("52998224725")
        self.assertEqual(len(self.app.tabela.get_children()), 1)
        pessoas = self.app.tela_pessoas
        pessoas.busca.insert(0, "2998224")
        pessoas.atualizar()
        self.assertEqual(pessoas.tabela.get_children(), ())

    def test_porteiro_nao_consegue_excluir(self):  # RN02
        linha = self.cadastrar_um()
        self.app.tabela.selection_set(linha)
        self.app.excluir_selecionado()
        self.msg.showerror.assert_called_with(
            "Acesso negado", "Somente o administrador pode excluir registros.")
        self.assertEqual(len(self.no_banco()), 1)


class TestLogin(BaseInterface):
    entrar_como = None

    def tentar_login(self, login, senha):
        tela = self.app.tela_login
        tela.campo_login.delete(0, tk.END)
        tela.campo_login.insert(0, login)
        tela.campo_senha.delete(0, tk.END)
        tela.campo_senha.insert(0, senha)
        tela.entrar()

    def test_abre_na_tela_de_login_com_senha_oculta(self):  # RNF02
        self.assertIsNone(self.app.usuario)
        self.assertFalse(self.app.tela_login.primeiro_acesso)
        self.assertEqual(self.app.tela_login.campo_senha.cget("show"), "•")
        self.assertFalse(self.app.sessao.winfo_ismapped())

    def test_login_certo_entra_no_sistema(self):
        self.tentar_login(" Ana.Admin ", "senha123")
        self.assertEqual(self.app.usuario["login"], "ana.admin")
        self.assertTrue(hasattr(self.app, "aba_cad"))
        self.assertIn(("ana.admin", "Entrou no sistema"), self.acoes())

    def test_senha_errada_nao_entra(self):
        self.tentar_login("ana.admin", "errada")
        self.assertIsNone(self.app.usuario)
        self.assertIn("incorretos", self.app.tela_login.lbl_erro.cget("text"))
        self.assertEqual(self.app.tela_login.campo_senha.get(), "")
        self.assertIn(("ana.admin", "Login recusado"), self.acoes())

    def test_enter_em_qualquer_campo_confirma(self):  # Q13
        tela = self.app.tela_login
        self.assertEqual(tela.campos, [tela.campo_login, tela.campo_senha])
        # vale mesmo com cada campo dentro do seu próprio Frame
        for caixa in tela.campos:
            self.assertIsNot(caixa.master, tela.miolo)
            self.assertTrue(caixa.bind("<Return>"))
            self.assertTrue(caixa.bind("<KP_Enter>"))

    def test_usuario_desativado_nao_entra(self):
        self.banco.definir_ativo(self.porteiro["id"], False, "ana.admin")
        self.tentar_login("paulo", "senha456")
        self.assertIsNone(self.app.usuario)

    def test_bloqueio_depois_de_muitas_tentativas(self):
        agora = [datetime(2026, 10, 19, 19, 0)]
        self.app.relogio = lambda: agora[0]
        for _ in range(LIMITE_TENTATIVAS):
            self.tentar_login("ana.admin", "errada")
        self.tentar_login("ana.admin", "senha123")      # certa, mas bloqueado
        self.assertIsNone(self.app.usuario)
        self.assertIn("Aguarde", self.app.tela_login.lbl_erro.cget("text"))
        agora[0] += timedelta(seconds=31)
        self.tentar_login("ana.admin", "senha123")
        self.assertEqual(self.app.usuario["login"], "ana.admin")

    def test_bloqueio_continua_ao_abrir_o_programa_de_novo(self):
        agora = datetime.now()
        self.app.relogio = lambda: agora
        for _ in range(LIMITE_TENTATIVAS):
            self.tentar_login("paulo", "errada")
        self.app.janela.destroy()                       # fechou o programa
        self.janela = self.nova_janela()
        self.app = AppPortaria(self.caminho_db, self.janela,
                               relogio=lambda: agora + timedelta(seconds=5))
        self.tentar_login("paulo", "senha456")
        self.assertIsNone(self.app.usuario)
        self.assertIn("Aguarde 25 s", self.app.tela_login.lbl_erro.cget("text"))

    def test_faixa_de_erro_so_aparece_com_erro(self):
        tela = self.app.tela_login
        self.assertEqual(tela.faixa.winfo_manager(), "")
        self.tentar_login("", "")
        self.assertEqual(tela.faixa.winfo_manager(), "pack")
        self.assertIn("Informe o usuário", tela.lbl_erro.cget("text"))

    def test_sair_volta_para_o_login(self):
        self.tentar_login("paulo", "senha456")
        self.app.sair()
        self.assertIsNone(self.app.usuario)
        self.assertEqual(self.janela.bind("<Return>"), "")
        self.assertEqual(self.janela.bind("<F2>"), "")
        self.assertIn(("paulo", "Saiu do sistema"), self.acoes())
        self.tentar_login("ana.admin", "senha123")      # outro usuário entra
        self.assertEqual(self.app.usuario["perfil"], "admin")


class TestPrimeiroAcesso(BaseInterface):
    entrar_como = None
    com_usuarios = False

    def preencher_admin(self, senha="segredo1", confirmacao="segredo1"):
        tela = self.app.tela_login
        tela.campo_nome.insert(0, "Carla Dias")
        tela.campo_login.insert(0, "carla")
        tela.campo_senha.insert(0, senha)
        tela.campo_confirmacao.insert(0, confirmacao)
        tela.criar_administrador()

    def test_banco_vazio_pede_para_criar_o_administrador(self):
        tela = self.app.tela_login
        self.assertTrue(tela.primeiro_acesso)
        self.assertEqual(tela.campos, [tela.campo_nome, tela.campo_login,
                                       tela.campo_senha, tela.campo_confirmacao])
        self.assertTrue(all(c.bind("<Return>") for c in tela.campos))

    def test_senha_curta_e_recusada(self):
        self.preencher_admin(senha="123", confirmacao="123")
        self.assertIn("pelo menos", self.app.tela_login.lbl_erro.cget("text"))
        self.assertFalse(self.banco.tem_usuarios())

    def test_cria_administrador_e_entra(self):
        self.preencher_admin()
        self.assertEqual(self.app.usuario["perfil"], "admin")
        self.assertIsNotNone(autenticar(self.banco, "carla", "segredo1"))

    def test_importa_o_json_da_v1_mesmo_antes_do_login(self):
        self.app.janela.destroy()
        with open(self.caminho_json, "w", encoding="utf-8") as f:
            json.dump([{"nome": "Ana Silva", "cpf": "52998224725",
                        "celular": "31987654321", "placa": "", "tipo": "Aluno",
                        "entrada": "15/10/2026 08:00", "saida": ""}], f)
        self.janela = self.nova_janela()
        self.app = AppPortaria(self.caminho_db, self.janela,
                               json_antigo=self.caminho_json)
        self.assertIn("1 registro(s)", self.msg.showinfo.call_args[0][1])
        self.preencher_admin()
        self.assertEqual(len(self.app.tabela.get_children()), 1)


class TestBuscaEViradaDoDia(BaseInterface):
    def test_busca_espera_a_pausa_na_digitacao(self):
        """QA2 M5: cada tecla buscava no histórico (1,6 s de tela travada
        para digitar um CPF)."""
        tela = self.app.tela_cadastro
        chamadas = []
        tela.espera_busca.acao = lambda: chamadas.append(tela.busca.get())
        # a tecla vai para quem tem o foco: a janela precisa estar visível
        self.app.ir_para(self.app.aba_controle)
        self.app.janela.deiconify()
        self.app.janela.update()
        tela.busca.focus_force()
        self.app.janela.update()
        for digito in "52998224725":
            tela.busca.insert(tk.END, digito)
            tela.busca.event_generate("<KeyRelease>")
        tela.busca.event_generate("<KeyRelease>")       # Shift: nada muda
        self.raiz.update()
        self.assertEqual(chamadas, [])                   # ainda digitando
        self.raiz.after(400)
        self.raiz.update()
        self.app.janela.withdraw()
        self.assertEqual(chamadas, ["52998224725"])      # uma busca só

    def test_virada_da_meia_noite_rele_o_dia(self):
        """QA1 B4 / QA2 B9: às 00:05 o cabeçalho e a contagem continuavam
        de ontem."""
        self.cadastrar_um()
        tela = self.app.tela_cadastro
        self.agora = AGORA.replace(hour=23, minute=50)
        tela.ao_passar_o_tempo()
        self.agora = AGORA.replace(hour=0, minute=5) + timedelta(days=1)
        tela.ao_passar_o_tempo()
        self.assertIn("22 de outubro", tela.cabecalho.subtitulo.cget("text"))
        self.assertIn("0 entradas hoje", self.app.lbl_status.cget("text"))


class TestDataAbsurdaNoBanco(BaseInterface):
    def test_visita_do_ano_9999_nao_derruba_o_login_nem_o_painel(self):
        """QA2 M3: uma linha de 31/12/9999 (importada sem validação nas
        versões anteriores) levantava OverflowError no login e no Painel."""
        con = sqlite3.connect(self.caminho_db)
        with con:
            con.execute("INSERT INTO registros (nome, cpf, celular, placa, "
                        "tipo, entrada) VALUES ('Ana Silva', '52998224725', "
                        "'31987654321', '', 'Aluno', '9999-12-31 23:00')")
        con.close()
        self.app.sair()
        self.app.entrar(self.admin)
        self.assertEqual(self.app.tabela.item(self.app.tabela.get_children()[0])
                         ["text"], "Dentro")
        self.app.ir_para(self.app.aba_dash)
        self.app.atualizar_tabela()


class TestSessao(BaseInterface):
    entrar_como = "porteiro"

    def test_menu_lateral_tem_as_paginas_do_perfil(self):
        textos = [i.cget("text") for i in self.app.itens_menu.values()]
        self.assertEqual(textos, ["Cadastro", "Controle de acesso", "Pessoas", "Funcionários",
                                  "Autorizações",
                                  "Encomendas", "Chaves", "Ocorrências",
                                  "Painel", "Aparência"])  # porteiro: sem Usuários
        self.assertTrue(self.app.itens_menu[str(self.app.aba_cad)].ativo)

    def test_ir_para_acende_o_item_do_menu(self):
        self.app.ir_para(self.app.aba_dash)
        self.assertEqual(self.app.abas.select(), str(self.app.aba_dash))
        ativos = [i.cget("text") for i in self.app.itens_menu.values() if i.ativo]
        self.assertEqual(ativos, ["Painel"])

    def test_contadores_da_barra_lateral(self):
        self.banco.inserir(dict(VISITA_ANTIGA))
        self.banco.desativar("placa", "ABC1234", "Motivo válido", "ana.admin")
        self.app.atualizar_tabela()
        self.assertEqual(self.app.itens_menu[str(self.app.aba_pessoas)].contador, "1")
        self.assertFalse(hasattr(self.app, "aba_bloqueios"))   # 2.3: não há
        self.app.ir_para(self.app.aba_pessoas)
        self.assertEqual(self.app.tela_pessoas.seletor.itens[
            "Veículos desativados"][0].cget("text"), "Veículos desativados (1)")

    def test_paginas_montadas_na_primeira_visita(self):
        def montadas():
            return {n for n in ("tela_pessoas", "tela_dashboard")
                    if n in vars(self.app)}

        self.assertEqual(montadas(), set())         # só o Cadastro e o Controle
        self.app.ir_para(self.app.aba_pessoas)
        self.assertEqual(montadas(), {"tela_pessoas"})
        self.assertEqual(len(self.app.aba_pessoas.winfo_children()), 3)
        self.app.ir_para(self.app.aba_cad)
        self.app.ir_para(self.app.aba_pessoas)      # não monta de novo
        self.assertEqual(len(self.app.aba_pessoas.winfo_children()), 3)
        self.app.sair()
        self.app.entrar(self.porteiro)              # nova sessão: começa do zero
        self.assertEqual(montadas(), set())

    def test_f2_de_outra_pagina_volta_para_a_entrada_e_saida(self):
        self.app.ir_para(self.app.aba_dash)
        self.app.ir_para_saida_rapida()
        self.assertEqual(self.app.abas.select(), str(self.app.aba_controle))

    def test_trocar_minha_senha(self):
        menu = self.app.menu_usuario
        self.assertEqual(menu.entrycget(0, "label"), "Trocar minha senha")
        menu.invoke(0)
        dialogo = self.app.janela_senha
        dialogo.janela.withdraw()
        dialogo.atual.insert(0, "senha456")
        dialogo.nova.insert(0, "outrasenha9")
        dialogo.confirmacao.insert(0, "outrasenha9")
        dialogo.salvar()
        self.assertFalse(dialogo.janela.winfo_exists())
        self.assertIsNotNone(autenticar(self.banco, "paulo", "outrasenha9"))
        self.assertIn(("paulo", "Senha alterada"), self.acoes())

    def test_trocar_senha_com_a_atual_errada(self):
        dialogo = self.app.trocar_senha()
        dialogo.janela.withdraw()
        dialogo.atual.insert(0, "errada")
        dialogo.nova.insert(0, "outrasenha9")
        dialogo.confirmacao.insert(0, "outrasenha9")
        dialogo.salvar()
        self.assertIn("atual não confere", dialogo.lbl_erro.cget("text"))
        self.assertTrue(dialogo.janela.winfo_exists())
        self.assertIsNotNone(autenticar(self.banco, "paulo", "senha456"))

    def test_sai_sozinho_depois_de_um_tempo_sem_uso(self):
        agora = [datetime(2026, 10, 19, 19, 0)]
        self.app.relogio = lambda: agora[0]
        self.app.registrar_uso()                 # tecla ou mouse
        agora[0] += timedelta(minutes=MINUTOS_INATIVIDADE - 1)
        self.assertFalse(self.app.conferir_inatividade())
        self.app.registrar_uso()                 # usou de novo: zera
        agora[0] += timedelta(minutes=MINUTOS_INATIVIDADE - 1)
        self.assertFalse(self.app.conferir_inatividade())
        self.assertEqual(self.app.usuario["login"], "paulo")
        agora[0] += timedelta(minutes=1)
        self.assertTrue(self.app.conferir_inatividade())
        self.assertIsNone(self.app.usuario)
        self.assertIn("sem uso", self.app.tela_login.lbl_erro.cget("text"))
        self.assertIn(("paulo", "Sessão encerrada por inatividade"), self.acoes())

    def test_inatividade_fecha_as_janelas_abertas(self):
        dialogo = self.app.trocar_senha()
        self.agora = AGORA + timedelta(hours=1)     # relógio do app
        self.app.conferir_inatividade()
        self.assertFalse(dialogo.janela.winfo_exists())

    def test_teclado_e_mouse_contam_como_uso(self):
        self.assertTrue(self.janela.bind("<KeyPress>"))
        self.assertTrue(self.janela.bind("<Motion>"))


class TestSessaoExpiraComCaixaAberta(BaseInterface):
    """
    B1/N01: o tempo de inatividade corre enquanto uma caixa nativa (Sim/Não,
    "Salvar como", senha) está aberta. Aqui a caixa falsa encerra a sessão
    (como o temporizador faria) e só então responde. Nada pode ser gravado.
    """

    def expirar_e_responder(self, resposta):
        def caixa(*args, **kwargs):
            self.app.sair(inatividade=True)
            return resposta
        return caixa

    def assert_sessao_encerrada_avisada(self):
        self.assertIsNone(self.app.usuario)
        self.assertIn(mock.call("Sessão encerrada",
                                "A sessão foi encerrada. Entre novamente."),
                      self.msg.showwarning.call_args_list)

    def test_excluir(self):
        linha = self.cadastrar_um()
        self.app.tabela.selection_set(linha)
        tela = self.app.tela_cadastro
        self.msg.askyesno.side_effect = self.expirar_e_responder(True)
        tela.excluir_selecionado()
        self.assertEqual(len(self.no_banco()), 1)
        self.assertNotIn("Exclusão de registro", [a for _, a in self.acoes()])
        self.assert_sessao_encerrada_avisada()

    def test_desativar_usuario(self):
        aba = self.app.tela_usuarios
        aba.tabela.selection_set(str(self.porteiro["id"]))
        self.msg.askyesno.side_effect = self.expirar_e_responder(True)
        aba.alternar_ativo()
        self.assertTrue(self.banco.buscar_usuario("paulo")["ativo"])
        self.assert_sessao_encerrada_avisada()

    def test_redefinir_senha(self):
        aba = self.app.tela_usuarios
        aba.tabela.selection_set(str(self.porteiro["id"]))
        dialogo = aba.redefinir_senha()
        dialogo.senha.insert(0, "novasenha9")
        dialogo.confirmacao.insert(0, "novasenha9")
        self.app.sair(inatividade=True)          # sessão acabou com ele aberto
        self.assertFalse(dialogo.janela.winfo_exists())   # fechou junto
        self.assertIsNone(self.app.usuario)
        self.assertIsNotNone(autenticar(self.banco, "paulo", "senha456"))

    def test_reativar_com_a_sessao_expirada(self):
        self.banco.desativar("placa", "ABC1234", "Motivo válido", "ana.admin")
        aba = self.app.tela_pessoas
        aba.seletor.selecionar("Veículos desativados")
        lista = aba.veiculos_desativados
        lista.tabela.selection_set(lista.tabela.get_children()[0])
        self.msg.askyesno.side_effect = self.expirar_e_responder(True)
        lista.reativar()
        self.assertEqual(len(self.banco.listar_desativacoes()), 1)
        self.assert_sessao_encerrada_avisada()

    def test_desativar_com_a_sessao_expirada(self):
        aba = self.app.tela_pessoas
        aba.seletor.selecionar("Veículos desativados")
        dialogo = aba.veiculos_desativados.desativar()
        dialogo.valor.insert(0, "ABC1234")
        dialogo.motivo.insert(0, "Motivo válido")
        self.app.sair(inatividade=True)          # a sessão acabou
        self.assertFalse(dialogo.janela.winfo_exists())   # fechou junto
        self.assertEqual(self.banco.listar_desativacoes(), [])

    def test_exportar_csv(self):
        self.banco.inserir(dict(VISITA_ANTIGA))
        caminho = os.path.join(self.pasta.name, "saida.csv")
        self.arquivo.asksaveasfilename.side_effect = self.expirar_e_responder(
            caminho)
        dialogo = self.app.tela_dashboard.abrir_exportacao()
        dialogo.periodo(date(2026, 10, 1), date(2026, 10, 31))
        dialogo.exportar()
        self.assertFalse(os.path.exists(caminho))
        self.assertNotIn("Exportação de registros", [a for _, a in self.acoes()])
        self.assert_sessao_encerrada_avisada()

    def test_saida_rapida_com_a_pergunta_do_carro(self):
        # uma placa não entra duas vezes: a caixa aberta agora é a do carro
        self.preencher(cpf="52998224725", placa="ABC1234")
        self.app.cadastrar()
        tela = self.app.tela_cadastro
        tela.campo_saida_rapida.insert(0, "52998224725")

        def expira(dialogo):
            dialogo.escolher(dialogo.opcoes[0][1])       # "Saiu de carro"...
            self.app.sair(inatividade=True)              # ...tarde demais
        self.responder_veiculo = expira
        tela.saida_rapida()
        self.assertTrue(all(not r["saida"] for r in self.no_banco()))
        self.assertIsNotNone(self.banco.estadia_aberta(placa="ABC1234"))
        self.assert_sessao_encerrada_avisada()

    def test_inatividade_fecha_janelas_dentro_das_paginas(self):
        # uma janela filha da página (não da janela principal) também fecha
        aba = self.app.tela_usuarios
        filha = tk.Toplevel(aba.aba)
        self.app.sair(inatividade=True)
        self.assertFalse(filha.winfo_exists())

    def test_sem_sessao_nada_vai_ao_banco(self):
        self.app.sair()
        self.assertFalse(self.app.gravar(self.banco.inserir, dict(VISITA_ANTIGA)))
        ok, _ = self.app.tentar(self.banco.excluir, [1], autor=None)
        self.assertFalse(ok)
        self.assertEqual(self.no_banco(), [])
        self.assert_sessao_encerrada_avisada()


class TestAbertura(BaseInterface):
    """Backup diário, avisos para o administrador e log de erros."""
    entrar_como = None

    def test_backup_diario_criado_na_abertura(self):
        nome = f"portaria-{date.today():%Y-%m-%d}.db"
        self.assertTrue(os.path.exists(
            os.path.join(self.pasta.name, "backups", nome)))

    def test_banco_v5_sem_backup_possivel_nao_derruba_o_programa(self):  # B4
        self.app.janela.destroy()
        dados.Banco(self.caminho_db)
        con = sqlite3.connect(self.caminho_db)
        con.executescript("DROP TABLE tentativas_login; PRAGMA user_version = 5;")
        con.close()
        shutil.rmtree(os.path.join(self.pasta.name, "backups"))
        with open(os.path.join(self.pasta.name, "backups"), "w") as f:
            f.write("não é pasta")
        self.app = AppPortaria(self.caminho_db, self.nova_janela())
        self.assertIsNone(self.app.banco)
        self.assertIn("cópia de segurança", self.msg.showerror.call_args[0][1])

    def test_backup_diario_que_falha_so_avisa_o_admin(self):  # B4
        self.app.janela.destroy()
        shutil.rmtree(os.path.join(self.pasta.name, "backups"))
        with open(os.path.join(self.pasta.name, "backups"), "w") as f:
            f.write("não é pasta")
        self.app = AppPortaria(self.caminho_db, self.nova_janela(),
                               usuario=self.admin)
        self.assertIsNotNone(self.app.banco)
        aviso = self.msg.showwarning.call_args[0][1]
        self.assertIn("backup diário", aviso)
        self.assertNotRegex(aviso, "Errno|WinError")   # sem o erro técnico

    def entrar(self, login, senha):
        tela = self.app.tela_login
        tela.campo_login.insert(0, login)
        tela.campo_senha.insert(0, senha)
        tela.entrar()

    def test_avisos_da_migracao_aparecem_so_para_o_admin(self):
        self.app.avisos_admin = ["2 visita(s) receberam saída automática."]
        self.entrar("paulo", "senha456")
        self.msg.showwarning.assert_not_called()
        self.app.sair()
        self.entrar("ana.admin", "senha123")
        self.assertIn("saída automática", self.msg.showwarning.call_args[0][1])
        self.app.sair()
        self.msg.showwarning.reset_mock()
        self.entrar("ana.admin", "senha123")            # só uma vez
        self.msg.showwarning.assert_not_called()

    def test_erro_do_banco_mostra_o_simples_e_loga_o_detalhe(self):
        def falha():
            raise dados.ErroDados("Erro no banco de dados.", detalhe="disk I/O error")
        self.app.entrar(self.admin)
        with self.assertLogs("portaria.dados", "WARNING") as log:
            ok, _ = self.app.tentar(falha)
        self.assertFalse(ok)
        self.msg.showerror.assert_called_with("Erro", "Erro no banco de dados.")
        self.assertIn("disk I/O error", "\n".join(log.output))

    def test_erro_inesperado_na_tela_vai_para_o_log(self):
        try:
            raise ZeroDivisionError("divisão por zero")
        except ZeroDivisionError as e:
            erro = e
        with self.assertLogs("portaria.dados", "ERROR") as log:
            self.janela.report_callback_exception(ZeroDivisionError, erro,
                                                  erro.__traceback__)
        titulo, texto = self.msg.showerror.call_args[0]
        self.assertEqual(titulo, "Erro inesperado")
        self.assertNotIn("ZeroDivision", texto)
        self.assertIn("ZeroDivisionError", "\n".join(log.output))

    def test_erro_inesperado_com_a_pilha_cheia_nao_derruba(self):
        """Se nem o log consegue rodar (RecursionError com a pilha quase
        cheia), o aviso fica para depois, com a pilha vazia; o programa
        não fecha."""
        erro = RecursionError("maximum recursion depth exceeded")
        with mock.patch("portaria.dados.log.error",
                        side_effect=[RecursionError(), None]) as registrar:
            self.janela.report_callback_exception(RecursionError, erro, None)
            self.msg.showerror.assert_not_called()
            self.janela.update()
        self.assertEqual(registrar.call_count, 2)
        self.assertEqual(self.msg.showerror.call_args[0][0], "Erro inesperado")


class TestAbaUsuarios(BaseInterface):
    def setUp(self):
        super().setUp()
        self.aba = self.app.tela_usuarios

    def linha_de(self, login):
        return next(i for i in self.aba.tabela.get_children()
                    if self.aba.tabela.item(i)["values"][0] == login)

    def test_lista_os_usuarios(self):
        logins = [self.aba.tabela.item(i)["values"][0]
                  for i in self.aba.tabela.get_children()]
        self.assertEqual(logins, ["ana.admin", "paulo"])

    def novo(self, nome, login, senha="segredo1"):
        """Botão "Novo usuário": preenche o diálogo e cria."""
        dialogo = self.aba.novo_usuario()
        dialogo.janela.withdraw()
        dialogo.nome.insert(0, nome)
        dialogo.login.insert(0, login)
        dialogo.senha.insert(0, senha)
        dialogo.confirmacao.insert(0, senha)
        dialogo.criar()
        return dialogo

    def test_criar_porteiro(self):
        dialogo = self.novo("Maria Souza", "Maria.Souza")
        novo = autenticar(self.banco, "maria.souza", "segredo1")
        self.assertEqual(novo["perfil"], "porteiro")
        self.linha_de("maria.souza")      # aparece na lista
        self.assertFalse(dialogo.janela.winfo_exists())     # o diálogo fechou
        self.assertIn(("ana.admin", "Usuário criado"), self.acoes())

    def test_login_repetido_e_recusado(self):
        dialogo = self.novo("Outro Paulo", "paulo")
        self.assertIn("Já existe", dialogo.lbl_erro.cget("text"))
        self.assertTrue(dialogo.janela.winfo_exists())      # continua aberto

    def test_botao_diz_desativar_ou_ativar(self):
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        self.aba._ao_selecionar()
        self.assertEqual(self.aba.btn_ativo.cget("text"), "Desativar")
        self.aba.alternar_ativo()
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        self.aba._ao_selecionar()
        self.assertEqual(self.aba.btn_ativo.cget("text"), "Ativar")

    def test_filtro_da_atividade(self):
        self.cadastrar_um()
        self.aba.atualizar()
        self.aba.busca.insert(0, "cadastro de")
        self.aba.atualizar_eventos()
        acoes = {self.aba.historico.item(i)["values"][2]
                 for i in self.aba.historico.get_children()}
        self.assertEqual(acoes, {"Cadastro de entrada"})

    def test_filtro_da_atividade_acha_evento_antigo(self):
        """Revisão 2.5.1: o filtro olhava só os 200 eventos mais recentes;
        com mais que isso depois, um evento antigo nunca aparecia."""
        self.cadastrar_um()
        for i in range(210):
            self.banco.registrar_evento("ana.admin", "Teste de volume", f"#{i}")
        self.aba.atualizar()
        self.aba.busca.insert(0, "cadastro de")
        self.aba.atualizar_eventos()
        acoes = [self.aba.historico.item(i)["values"][2]
                 for i in self.aba.historico.get_children()]
        self.assertEqual(acoes, ["Cadastro de entrada"])
        # e a busca roda depois da pausa na digitação (EsperaDigitacao)
        self.assertIs(self.aba.espera_busca.entrada, self.aba.busca)

    def test_admin_nao_desativa_a_si_mesmo(self):
        self.aba.tabela.selection_set(self.linha_de("ana.admin"))
        self.aba.alternar_ativo()
        self.assertIn("próprio", self.msg.showerror.call_args[0][1])

    def test_desativar_e_reativar_porteiro(self):
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        self.aba.alternar_ativo()
        self.assertIsNone(autenticar(self.banco, "paulo", "senha456"))
        linha = self.aba.tabela.item(self.linha_de("paulo"))
        self.assertEqual((linha["values"][3], linha["text"]),
                         ("Desativado", "Desativado"))
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        self.aba.alternar_ativo()
        self.assertIsNotNone(autenticar(self.banco, "paulo", "senha456"))

    def test_redefinir_senha(self):
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        dialogo = self.aba.redefinir_senha()
        dialogo.senha.insert(0, "novasenha")
        dialogo.confirmacao.insert(0, "novasenha")
        dialogo.salvar()
        self.assertIsNone(autenticar(self.banco, "paulo", "senha456"))
        self.assertIsNotNone(autenticar(self.banco, "paulo", "novasenha"))
        self.assertIn(("ana.admin", "Senha redefinida"), self.acoes())
        self.assertFalse(dialogo.janela.winfo_exists())

    def test_redefinir_senha_confirmacao_diferente_nao_grava(self):
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        dialogo = self.aba.redefinir_senha()
        dialogo.senha.insert(0, "novasenha")
        dialogo.confirmacao.insert(0, "outrasenha")
        dialogo.salvar()
        self.assertIsNotNone(autenticar(self.banco, "paulo", "senha456"))
        self.assertIn("confirmação", dialogo.faixa.lbl.cget("text"))
        dialogo.fechar()

    def test_caixas_de_senha_do_redefinir_param_em_64(self):
        self.aba.tabela.selection_set(self.linha_de("paulo"))
        dialogo = self.aba.redefinir_senha()
        for caixa in (dialogo.senha, dialogo.confirmacao):
            for letra in "s" * 70:
                caixa.insert(tk.END, letra)
            self.assertEqual(len(caixa.get()), 64)
        dialogo.fechar()

    def test_historico_mostra_as_acoes(self):
        self.cadastrar_um()
        self.aba.atualizar()
        acoes = [self.aba.historico.item(i)["values"][2]
                 for i in self.aba.historico.get_children()]
        self.assertEqual(acoes[0], "Cadastro de entrada")


class TestEditarUsuario(BaseInterface):  # RN43
    def setUp(self):
        super().setUp()
        self.aba = self.app.tela_usuarios
        self.aba.atualizar()

    def editar(self, login):
        alvo = next(u for u in self.aba.usuarios if u["login"] == login)
        self.aba.tabela.selection_set(str(alvo["id"]))
        return self.aba.editar_usuario()

    def test_admin_edita_nome_e_perfil(self):
        dialogo = self.editar("paulo")
        self.assertEqual(dialogo.nome.get(), "Paulo Porteiro")
        self.assertEqual(dialogo.perfil.get(), "Porteiro")
        dialogo.nome.delete(0, tk.END)
        dialogo.nome.insert(0, "Paulo Souza")
        dialogo.perfil.set("Administrador")
        self.assertTrue(dialogo.salvar())
        paulo = self.banco.buscar_usuario("paulo")
        self.assertEqual((paulo["nome"], paulo["perfil"]),
                         ("Paulo Souza", "admin"))
        self.assertIn(("ana.admin", "Usuário alterado"), self.acoes())

    def test_nao_muda_o_proprio_perfil_mas_muda_o_nome(self):
        dialogo = self.editar("ana.admin")
        dialogo.perfil.set("Porteiro")
        self.assertFalse(dialogo.salvar())
        self.assertIn("próprio perfil", dialogo.faixa.lbl.cget("text"))
        dialogo.perfil.set("Administrador")
        dialogo.nome.delete(0, tk.END)
        dialogo.nome.insert(0, "Ana Lima")
        self.assertTrue(dialogo.salvar())
        self.assertEqual(self.app.lbl_usuario.cget("text"), "Ana Lima")

    def test_sem_selecao_avisa(self):
        self.aba.tabela.selection_set(())
        self.assertIsNone(self.aba.editar_usuario())
        self.assertIn("Selecione", self.msg.showwarning.call_args[0][1])


class TestPreenchimentoAutomatico(BaseInterface):
    entrar_como = "porteiro"

    def setUp(self):
        super().setUp()
        self.banco.inserir(dict(VISITA_ANTIGA))

    def digitar_cpf(self, cpf):
        self.app.cpf.delete(0, tk.END)
        self.app.cpf.insert(0, cpf)

    def campos(self):
        a = self.app
        return (a.nome.get(), a.celular.get(), a.var_placa.get(), a.tipo.get())

    def dica(self):
        return self.app.lbl_pessoa.cget("text")

    def test_cpf_de_quem_ja_veio_preenche_os_dados(self):
        self.digitar_cpf("11144477735")
        self.assertEqual(self.campos(),
                         ("Beto Rocha", "31933334444", "QWE1234", "Professor"))
        self.assertIn("Já cadastrado", self.dica())
        cad = self.app.tela_cadastro              # ficha ao lado do formulário
        self.assertEqual(cad.lbl_visitas.cget("text"), "1")
        self.assertEqual(cad.lbl_ultima.cget("text"), "15/10")
        self.assertEqual(cad.lbl_tipo.cget("text"), "Professor")
        self.assertEqual(cad.desenho_placa.texto, "QWE1234")
        self.assertEqual(cad.aviso_pessoa.tipo, "sucesso")

    def test_basta_o_cpf_para_cadastrar_a_entrada(self):
        self.digitar_cpf("11144477735")
        self.app.cadastrar()
        self.assertEqual(len(self.no_banco()), 2)
        self.assertEqual(self.banco.buscar_pessoa("11144477735")["visitas"], 2)

    def test_cpf_novo_nao_preenche_nada(self):
        self.digitar_cpf("52998224725")
        self.assertEqual(self.campos(), ("", "", "", ""))
        self.assertIn("Pessoa nova", self.dica())

    def test_cpf_invalido_avisa_na_hora(self):
        self.digitar_cpf("12345678900")
        self.assertIn("CPF inválido", self.dica())

    def test_nao_apaga_o_que_ja_foi_digitado(self):
        self.app.nome.insert(0, "Roberto Rocha")
        self.digitar_cpf("11144477735")
        self.assertEqual(self.app.nome.get(), "Roberto Rocha")
        self.assertEqual(self.app.celular.get(), "31933334444")

    def test_trocar_o_cpf_desfaz_so_o_que_foi_preenchido_sozinho(self):
        self.digitar_cpf("11144477735")
        self.app.celular.delete(0, tk.END)
        self.app.celular.insert(0, "31900001111")      # porteiro corrigiu
        self.app.cpf.delete(10, tk.END)                 # apagou um dígito
        self.assertEqual(self.campos(), ("", "31900001111", "", ""))

    def test_avisa_quando_a_pessoa_ja_esta_no_campus(self):
        self.banco.inserir(dict(VISITA_ANTIGA, entrada=ha_uma_hora(), saida=""))
        self.digitar_cpf("11144477735")
        self.assertIn("está no campus desde", self.dica())
        self.assertEqual(self.app.tela_cadastro.aviso_pessoa.tipo, "alerta")

    def test_link_da_faixa_registra_a_saida(self):
        self.banco.inserir(dict(VISITA_ANTIGA, entrada=ha_uma_hora(), saida=""))
        self.digitar_cpf("11144477735")
        aviso = self.app.tela_cadastro.aviso_pessoa
        self.assertEqual(aviso.acao.cget("text"), "Registrar saída")
        self.app.tela_cadastro._saida_de("11144477735")    # clique no link
        self.assertTrue(all(r["saida"] for r in self.no_banco()))
        self.assertIn("Já cadastrado", self.dica())       # pode entrar de novo

    def test_limpar_volta_ao_inicio(self):
        self.digitar_cpf("11144477735")
        self.app.limpar()
        self.assertEqual(self.campos(), ("", "", "", ""))
        self.assertIn("Digite o CPF primeiro", self.dica())


class TestAbaPessoas(BaseInterface):
    def setUp(self):
        super().setUp()
        self.banco.inserir(dict(VISITA_ANTIGA))
        self.banco.inserir({"nome": "Ana Silva", "cpf": "52998224725",
                            "celular": "31987654321", "placa": "",
                            "tipo": "Visitante", "entrada": ha_uma_hora(),
                            "saida": ""})
        self.aba = self.app.tela_pessoas
        self.aba.atualizar()
        self.beto = self.banco.buscar_pessoa("11144477735")["id"]
        self.ana = self.banco.buscar_pessoa("52998224725")["id"]

    def selecionar(self, id_pessoa):
        self.aba.tabela.selection_set(str(id_pessoa))
        self.aba.ao_selecionar()

    def valores(self, id_pessoa):
        return self.aba.tabela.item(str(id_pessoa))["values"]

    def test_lista_pessoas_com_visitas_e_situacao(self):
        self.assertEqual(self.aba.tabela.get_children(),
                         (str(self.ana), str(self.beto)))   # ordem alfabética
        self.assertEqual(self.valores(self.ana)[-1], "Dentro")
        self.assertEqual(self.valores(self.beto)[5:], [1, "15/10/2026 07:00", "—"])
        self.assertIn("1 dentro agora", self.aba.lbl_total.cget("text"))
        self.assertEqual(self.aba.tabela.item(str(self.ana))["text"], "Dentro")

    def test_busca(self):
        self.aba.busca.insert(0, "beto")
        self.aba.atualizar()
        self.assertEqual(self.aba.tabela.get_children(), (str(self.beto),))

    def test_selecionar_mostra_a_ficha(self):
        self.assertEqual(self.aba.vazio.winfo_manager(), "place")  # ficha vazia
        self.selecionar(self.beto)
        self.assertEqual(self.aba.vazio.winfo_manager(), "")
        self.assertEqual(self.aba.lbl_titulo.cget("text"), "Beto Rocha")
        self.assertIn("111.444.777-35", self.aba.lbl_cpf.cget("text"))
        self.assertEqual(self.aba.lbl_visitas.cget("text"), "1")
        self.assertEqual(self.aba.desenho_placa.texto, "QWE1234")
        self.assertEqual(self.aba.lbl_contato.cget("text"),
                         "(31) 93333-4444  ·  Professor")

    def test_editar_abre_o_dialogo_preenchido_com_o_cpf_fixo(self):
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        self.assertEqual(dialogo.nome.get(), "Beto Rocha")
        self.assertEqual(dialogo.placas, ["QWE1234"])     # RN47: na lista
        self.assertEqual(dialogo.caixa_placa.get(), "")    # livre para outra
        self.assertEqual(dialogo.cpf.cget("state"), "disabled")
        self.assertEqual(dialogo.cpf.get(), "111.444.777-35")
        self.assertEqual(dialogo.janela.title(), "Editar pessoa")
        dialogo.fechar()

    def test_placa_e_celular_so_aceitam_o_formato(self):  # Q04
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        for caixa, digitado, esperado in [
                (dialogo.celular, "31a9-8", "3198"),
                (dialogo.caixa_placa, "abc-1d234", "ABC1D23")]:
            caixa.delete(0, tk.END)
            for letra in digitado:
                caixa.insert(tk.END, letra)
            self.assertEqual(caixa.get(), esperado)
        dialogo.fechar()

    def test_salvar_alteracoes(self):
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        dialogo.celular.delete(0, tk.END)
        dialogo.celular.insert(0, "31955556666")
        dialogo.empresa.insert(0, "Alfa")
        self.assertTrue(dialogo.salvar())
        self.assertEqual(self.banco.buscar_pessoa("11144477735")["celular"],
                         "31955556666")
        self.assertIn(("ana.admin", "Dados de pessoa alterados"), self.acoes())
        self.assertIn("(31) 95555-6666", self.aba.lbl_contato.cget("text"))
        self.assertEqual(self.aba.faixa.lbl.cget("text"), "Alterações salvas.")

    def test_salvar_dados_invalidos_e_recusado(self):
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        dialogo.nome.delete(0, tk.END)
        dialogo.nome.insert(0, "Beto")
        self.assertFalse(dialogo.salvar())
        self.assertIn("nome completo", dialogo.faixa.lbl.cget("text"))
        self.assertEqual(self.banco.buscar_pessoa("11144477735")["nome"],
                         "Beto Rocha")
        dialogo.fechar()

    def test_registrar_entrada_abre_o_cadastro_preenchido(self):
        self.selecionar(self.beto)
        self.aba.registrar_entrada()
        self.assertEqual(self.app.abas.select(), str(self.app.aba_cad))
        self.assertEqual(self.app.cpf.get(), "11144477735")
        self.assertEqual(self.app.nome.get(), "Beto Rocha")

    def test_quem_esta_no_campus_nao_ganha_outra_entrada(self):
        """3.4: para quem está no campus, o botão da ficha é a saída."""
        self.selecionar(self.ana)
        self.assertEqual(self.aba.btn_entrada.texto, "Registrar saída")
        self.aba.registrar_entrada()
        self.assertEqual(self.app.cpf.get(), "")          # não foi ao Cadastro
        self.assertEqual([r for r in self.banco.listar_por_cpf("52998224725")
                          if not r["saida"]], [])         # saiu
        self.assertEqual(self.aba.btn_entrada.texto, "Registrar entrada")

    def test_acao_sem_selecao_avisa(self):
        self.assertIsNone(self.aba.editar())
        self.assertIn("Selecione", self.msg.showwarning.call_args[0][1])


class TestVariasPlacas(TestAbaPessoas):
    """RN47 (2.5): Nova pessoa e Editar com mais de uma placa; a ficha
    mostra os carros e a lista de quem pode retirar segue o escolhido."""

    def editar_com(self, *placas):
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        for placa in placas:
            dialogo.caixa_placa.insert(0, placa)
            dialogo.adicionar_placa()
        return dialogo

    def test_enter_no_campo_adiciona_e_o_x_tira(self):
        dialogo = self.editar_com("NEY4829", "abc1d23")
        self.assertEqual(dialogo.placas, ["QWE1234", "NEY4829", "ABC1D23"])
        # o Enter do campo adiciona (não salva o diálogo)
        self.assertIn("adicionar_placa", dialogo.caixa_placa.bind("<Return>"))
        self.assertEqual(dialogo.caixa_placa.get(), "")
        self.assertTrue(dialogo.janela.winfo_exists())      # Enter não salvou
        dialogo.tirar_placa("QWE1234")
        self.assertEqual(dialogo.placas, ["NEY4829", "ABC1D23"])
        self.assertTrue(dialogo.salvar())
        p = self.banco.buscar_pessoa("11144477735")
        self.assertEqual(p["placas"], ["NEY4829", "ABC1D23"])
        self.assertEqual(p["placa"], "NEY4829")              # a 1ª é a principal

    def test_placa_invalida_ou_repetida(self):
        dialogo = self.editar_com("QWE1234")                 # repetida: ignora
        self.assertEqual(dialogo.placas, ["QWE1234"])
        dialogo.caixa_placa.insert(0, "AB12")
        dialogo.adicionar_placa()
        self.assertIn("Placa inválida", dialogo.faixa.lbl.cget("text"))
        self.assertEqual(dialogo.placas, ["QWE1234"])
        dialogo.fechar()

    def test_placa_digitada_sem_enter_tambem_entra_ao_salvar(self):
        self.selecionar(self.beto)
        dialogo = self.aba.editar()
        dialogo.caixa_placa.insert(0, "NEY4829")
        self.assertTrue(dialogo.salvar())
        self.assertEqual(self.banco.buscar_pessoa("11144477735")["placas"],
                         ["QWE1234", "NEY4829"])

    def test_nova_pessoa_com_duas_placas(self):
        dialogo = self.aba.nova_pessoa()
        dialogo.cpf.insert(0, "39053344705")
        dialogo.nome.insert(0, "Carla Nogueira")
        dialogo.celular.insert(0, "31988887777")
        dialogo.empresa.insert(0, "Alfa")
        dialogo.tipo.set("Professor")
        for placa in ("BRA2E19", "NEY4829"):
            dialogo.caixa_placa.insert(0, placa)
            dialogo.adicionar_placa()
        self.assertTrue(dialogo.salvar())
        self.assertEqual(self.banco.buscar_pessoa("39053344705")["placas"],
                         ["BRA2E19", "NEY4829"])

    def test_ficha_lista_e_escolha_do_carro(self):
        self.editar_com("NEY4829").salvar()
        self.aba.atualizar()
        self.assertEqual(self.valores(self.beto)[3], "QWE-1234 +1")
        self.selecionar(self.beto)
        self.assertEqual(list(self.aba.chips_carros), ["QWE1234", "NEY4829"])
        self.assertTrue(self.aba.linha_carros.winfo_manager())
        self.assertEqual(self.aba.desenho_placa.texto, "QWE1234")
        self.aba.escolher_carro("NEY4829")
        self.assertEqual(self.aba.desenho_placa.texto, "NEY4829")
        self.assertIn("NEY-4829", self.aba.lbl_veiculo.cget("text"))
        # quem pode retirar: vale para o carro escolhido
        dialogo = self.aba.adicionar_autorizado()
        dialogo.cpf.insert(0, "52998224725")
        dialogo.salvar()
        self.assertEqual(len(self.banco.listar_autorizados("NEY4829")), 1)
        self.assertEqual(self.banco.listar_autorizados("QWE1234"), [])
        # outra pessoa e de volta: abre de novo na principal
        self.selecionar(self.ana)
        self.assertFalse(self.aba.linha_carros.winfo_manager())  # a pé
        self.selecionar(self.beto)
        self.assertEqual(self.aba.desenho_placa.texto, "QWE1234")

    def test_cinco_carros_viram_uma_lista(self):
        """Revisão 2.5.1: com 5 carros os botões não cabiam na ficha (o 4º
        saía cortado e o 5º sumia); com mais de 3, a linha Carro é uma
        lista, e o carro desativado aparece marcado nela."""
        self.banco.desativar("placa", "NEY4829", "Furto informado", "ana.admin")
        self.editar_com("NEY4829", "ABC1D23", "BRA2E19", "JKL9D88").salvar()
        self.aba.atualizar()
        self.selecionar(self.beto)
        self.assertEqual(self.aba.chips_carros, {})
        lista = self.aba.lista_carros
        self.assertEqual(list(lista.entrada["values"]),
                         ["QWE-1234", "ABC1D23", "BRA2E19", "JKL9D88",
                          "NEY-4829 (desativado)"])   # a principal primeiro
        self.assertEqual(lista.var.get(), "QWE-1234")
        lista.var.set("JKL9D88")
        lista.entrada.event_generate("<<ComboboxSelected>>")
        self.assertEqual(self.aba.desenho_placa.texto, "JKL9D88")
        self.assertIn("JKL9D88", self.aba.lbl_veiculo.cget("text"))
        self.assertEqual(self.aba.lista_carros.var.get(), "JKL9D88")
        # outra pessoa com dois carros volta aos botões
        self.selecionar(self.ana)
        self.assertIsNone(self.aba.lista_carros)

    def test_botoes_do_veiculo_nao_ficam_espremidos(self):
        """2.5.2: com a faixa de pessoa desativada, os botões Adicionar,
        Validade e Remover saíam espremidos e sem rolagem. Agora eles vêm
        antes da lista na ordem do pack (no pé da seção) e é a lista, que
        tem rolagem, quem encolhe."""
        self.selecionar(self.beto)
        self.aba.seletor_ficha.selecionar("Veículo")
        ordem = self.aba.botoes_veiculo.master.pack_slaves()
        self.assertLess(ordem.index(self.aba.botoes_veiculo),
                        ordem.index(self.aba.quadro_autorizados))
        self.assertEqual(self.aba.botoes_veiculo.pack_info()["side"], "bottom")
        self.assertEqual(self.aba.quadro_autorizados.pack_info()["expand"], 1)

    def test_desativar_o_carro_escolhido(self):
        self.editar_com("NEY4829").salvar()
        self.selecionar(self.beto)
        self.aba.escolher_carro("NEY4829")
        dialogo = self.aba.desativar_veiculo()
        self.assertEqual(dialogo.valor_fixo, "NEY4829")
        dialogo.motivo.insert(0, "Veículo vendido, não é mais dela")
        dialogo.salvar()
        self.assertEqual([d["valor"] for d in self.banco.listar_desativacoes()],
                         ["NEY4829"])
        self.assertEqual(self.aba.chips_carros["NEY4829"].cget("fg"),
                         estilo.COR["erro"])           # em vermelho na ficha


class TestExcluirPessoa(BaseInterface):
    """RN42: só o administrador, e só quem nunca teve visita."""

    def setUp(self):
        super().setUp()
        self.aba = self.app.tela_pessoas
        self.banco.cadastrar_pessoa("52998224725", "Fernanda Souza",
                                    "31987654321", "", "Visitante", "ana.admin")
        self.banco.inserir(dict(VISITA_ANTIGA))               # Beto: 1 visita
        self.aba.atualizar()

    def abrir(self, cpf):
        pessoa = self.banco.buscar_pessoa(cpf)
        self.aba.tabela.selection_set(str(pessoa["id"]))
        self.aba.ao_selecionar()
        return pessoa

    def test_admin_exclui_quem_nunca_teve_visita(self):
        pessoa = self.abrir("52998224725")
        self.assertTrue(self.aba.excluir_selecionada())
        self.assertIn("Excluir o cadastro de Fernanda Souza",
                      self.msg.askyesno.call_args[0][1])
        self.assertIsNone(self.banco.buscar_pessoa("52998224725"))
        self.assertFalse(self.aba.tabela.exists(str(pessoa["id"])))
        self.assertIsNone(self.aba.selecionada)
        self.assertIn(("ana.admin", "Pessoa excluída"), self.acoes())

    def test_com_visita_o_botao_explica_que_e_preciso_desativar(self):
        self.abrir("11144477735")
        self.assertFalse(self.aba.excluir_selecionada())
        titulo, texto = self.msg.showwarning.call_args[0]
        self.assertEqual(titulo, "Excluir pessoa")
        self.assertIn("1 visita no histórico", texto)
        self.assertIn("Desativar", texto)
        self.msg.askyesno.assert_not_called()
        self.assertIsNotNone(self.banco.buscar_pessoa("11144477735"))

    def test_cancelar_nao_exclui(self):
        self.abrir("52998224725")
        self.msg.askyesno.return_value = False
        self.assertFalse(self.aba.excluir_selecionada())
        self.assertIsNotNone(self.banco.buscar_pessoa("52998224725"))

    def test_banco_recusa_porteiro_e_pessoa_com_visita(self):
        fernanda = self.banco.buscar_pessoa("52998224725")["id"]
        beto = self.banco.buscar_pessoa("11144477735")["id"]
        with self.assertRaises(dados.ErroDados) as erro:
            self.banco.excluir_pessoa(fernanda, "paulo")
        self.assertIn("Somente o administrador", str(erro.exception))
        with self.assertRaises(dados.ErroDados) as erro:
            self.banco.excluir_pessoa(beto, "ana.admin")
        self.assertIn("Desativar", str(erro.exception))
        with self.assertRaises(dados.ErroDados):                # sem sessão
            self.banco.excluir_pessoa(fernanda, None)
        self.assertEqual(len(self.banco.listar_pessoas()), 2)


class TestExcluirPessoaPorteiro(BaseInterface):
    entrar_como = "porteiro"

    def test_porteiro_nao_ve_o_botao_nem_exclui(self):
        self.banco.cadastrar_pessoa("52998224725", "Fernanda Souza",
                                    "31987654321", "", "Visitante", "paulo")
        aba = self.app.tela_pessoas
        aba.atualizar()
        aba.tabela.selection_set(aba.tabela.get_children()[0])
        aba.ao_selecionar()
        self.assertIsNone(aba.btn_excluir)
        self.assertFalse(aba.excluir_selecionada())
        self.assertIn("Somente o administrador",
                      self.msg.showerror.call_args[0][1])
        self.assertIsNotNone(self.banco.buscar_pessoa("52998224725"))


class TestNovaPessoa(BaseInterface):
    """2.3: "Nova pessoa" cadastra sem registrar entrada."""
    entrar_como = "porteiro"         # o porteiro também cadastra

    def setUp(self):
        super().setUp()
        self.aba = self.app.tela_pessoas

    def preencher(self, cpf="52998224725", nome="Fernanda Souza",
                  celular="31987654321", placa="NEY4829", tipo="Visitante"):
        dialogo = self.aba.nova_pessoa()
        dialogo.cpf.insert(0, cpf)
        dialogo.nome.insert(0, nome)
        dialogo.celular.insert(0, celular)
        dialogo.empresa.insert(0, "Alfa")
        dialogo.caixa_placa.insert(0, placa)
        dialogo.tipo.set(tipo)
        return dialogo

    def test_cadastra_sem_registrar_entrada_e_abre_a_ficha(self):
        dialogo = self.preencher()
        self.assertTrue(dialogo.salvar())
        pessoa = self.banco.buscar_pessoa("52998224725")
        self.assertEqual((pessoa["nome"], pessoa["placa"], pessoa["visitas"]),
                         ("Fernanda Souza", "NEY4829", 0))
        self.assertEqual(self.no_banco(), [])                 # sem entrada
        self.assertEqual(self.aba.selecionada["cpf"], "52998224725")
        self.assertTrue(self.aba.desenho_placa.antiga)        # NEY-4829
        self.assertIn("A entrada não foi registrada",
                      self.aba.faixa.lbl.cget("text"))
        self.assertIn(("paulo", "Pessoa cadastrada"), self.acoes())
        self.assertEqual(self.app.itens_menu[str(self.app.aba_pessoas)].contador,
                         "1")

    def test_mesma_validacao_da_entrada(self):
        casos = [({"nome": "Fernanda"}, "nome completo"),
                 ({"cpf": "12345678900"}, "CPF inválido"),
                 ({"celular": "3198765432"}, "Telefone inválido"),
                 ({"placa": "AB12"}, "Placa inválida"),
                 ({"tipo": ""}, "tipo de acesso")]
        for mudanca, trecho in casos:
            with self.subTest(mudanca):
                dialogo = self.preencher(**mudanca)
                self.assertFalse(dialogo.salvar())
                self.assertIn(trecho, dialogo.faixa.lbl.cget("text"))
                dialogo.fechar()
        self.assertIsNone(self.banco.buscar_pessoa("52998224725"))

    def test_limites_de_tamanho_dos_campos(self):
        dialogo = self.aba.nova_pessoa()
        for caixa, maximo in ((dialogo.cpf, 11), (dialogo.nome, 80),
                              (dialogo.celular, 11), (dialogo.caixa_placa, 7)):
            with self.subTest(maximo=maximo):
                self.assertEqual(caixa.master.maximo, maximo)
        dialogo.fechar()

    def test_cpf_ja_cadastrado_e_recusado_e_abre_a_ficha(self):
        self.banco.inserir(dict(VISITA_ANTIGA))                # Beto Rocha
        dialogo = self.preencher(cpf="11144477735", nome="Outro Nome")
        self.assertIn("Já cadastrado: Beto Rocha",
                      dialogo.faixa.lbl.cget("text"))          # na digitação
        self.assertFalse(dialogo.salvar())
        self.assertFalse(dialogo.janela.winfo_exists())
        self.assertIn("nada foi cadastrado",
                      self.msg.showwarning.call_args[0][1])
        self.assertEqual(self.aba.selecionada["nome"], "Beto Rocha")
        self.assertEqual(self.banco.buscar_pessoa("11144477735")["nome"],
                         "Beto Rocha")
        self.assertNotIn(("paulo", "Pessoa cadastrada"), self.acoes())

    def test_cpf_desativado_avisa_e_pede_confirmacao(self):
        self.banco.desativar("cpf", "52998224725", "Ameaçou um aluno",
                             "ana.admin")
        dialogo = self.preencher()
        self.assertIn("CPF desativado: Ameaçou um aluno",
                      dialogo.faixa.lbl.cget("text"))
        self.msg.askyesno.return_value = False                 # não cadastra
        self.assertFalse(dialogo.salvar())
        self.assertIsNone(self.banco.buscar_pessoa("52998224725"))
        self.msg.askyesno.return_value = True
        self.assertTrue(dialogo.salvar())
        self.assertIsNotNone(self.banco.buscar_pessoa("52998224725"))
        self.assertEqual(self.aba.seletor.ativa, "Pessoas desativadas")   # continua
        self.assertEqual(self.aba.faixa.tipo, "sucesso")

    def test_banco_recusa_cpf_repetido_e_dado_invalido(self):
        self.banco.cadastrar_pessoa("52998224725", "Fernanda Souza",
                                    "31987654321", "", "Visitante", "paulo")
        with self.assertRaises(dados.ErroDados) as erro:
            self.banco.cadastrar_pessoa("52998224725", "Outra Pessoa",
                                        "31987654321", "", "Visitante", "paulo")
        self.assertIn("já está cadastrado", str(erro.exception))
        with self.assertRaises(dados.ErroDados):
            self.banco.cadastrar_pessoa("11144477735", "Beto", "31987654321",
                                        "", "Aluno", "paulo")
        with self.assertRaises(dados.ErroDados):                # sem sessão
            self.banco.cadastrar_pessoa("11144477735", "Beto Rocha",
                                        "31987654321", "", "Aluno", None)



class TestHistoricoEOrdemNaPaginaPessoas(BaseInterface):
    """Item 6 (histórico de visitas na ficha) e 7 (ordenar pelo cabeçalho)."""

    def setUp(self):
        super().setUp()
        self.banco.inserir(dict(VISITA_ANTIGA))                  # 15/10, de carro
        self.banco.inserir(dict(VISITA_ANTIGA, celular="31900001111", placa="",
                                tipo="Visitante", motivo="Reunião",
                                entrada="16/10/2026 09:00",
                                saida="17/10/2026 08:00"))
        self.banco.inserir(dict(VISITA_ANTIGA, placa="", tipo="Professor",
                                entrada=ha_uma_hora(), saida=""))
        pessoas = [("Ana Silva", "52998224725", "30/09/2026 08:00", 1),
                   ("Zeca Alves", "39053344705", "02/10/2026 08:00", 1),
                   ("Érico Lima", "15350946056", "01/10/2026 08:00", 10)]
        for nome, cpf, entrada, vezes in pessoas:
            for dia in range(vezes):
                inicio = datetime.strptime(entrada, FORMATO) - timedelta(days=dia)
                self.banco.inserir({"nome": nome, "cpf": cpf,
                                    "celular": "31987654321", "placa": "",
                                    "tipo": "Aluno",
                                    "entrada": inicio.strftime(FORMATO),
                                    "saida": (inicio + timedelta(hours=1))
                                    .strftime(FORMATO)})
        self.aba = self.app.tela_pessoas
        self.aba.atualizar()
        self.ids = {p["nome"].split()[0]: str(p["id"]) for p in self.aba.pessoas}

    def ordem(self):
        nomes = {v: k for k, v in self.ids.items()}
        return [nomes[i] for i in self.aba.tabela.get_children()]

    def titulo(self, coluna):
        return self.aba.tabela.heading(coluna)["text"]

    def test_abre_ordenada_pela_situacao_e_depois_pelo_nome(self):
        self.assertEqual(self.ordem(), ["Beto", "Ana", "Érico", "Zeca"])
        self.banco.desativar("cpf", "39053344705", "Motivo válido", "ana.admin")
        self.aba.atualizar()                        # desativada sai de Ativas
        self.assertEqual(self.ordem(), ["Beto", "Ana", "Érico"])
        self.assertEqual(self.titulo("#0"), "Situação " + chr(0x25B2))
        self.assertEqual(self.titulo("nome"), "Nome")

    def test_primeiro_clique_crescente_segundo_decrescente(self):
        self.aba.ordenacao.clicar("nome")
        self.assertEqual(self.ordem(), ["Ana", "Beto", "Érico", "Zeca"])  # Érico
        self.assertEqual(self.titulo("nome"), "Nome " + chr(0x25B2))
        self.assertEqual(self.titulo("#0"), "Situação")
        self.aba.ordenacao.clicar("nome")
        self.assertEqual(self.ordem(), ["Zeca", "Érico", "Beto", "Ana"])
        self.assertEqual(self.titulo("nome"), "Nome " + chr(0x25BC))

    def test_numeros_e_datas_na_ordem_certa(self):
        self.aba.ordenacao.clicar("visitas")         # 1, 1, 3, 10 (não "10" < "3")
        self.assertEqual(self.ordem(), ["Ana", "Zeca", "Beto", "Érico"])
        self.aba.ordenacao.clicar("ultima")          # 30/09 < 02/10 < 21/10
        self.assertEqual(self.ordem(), ["Ana", "Érico", "Zeca", "Beto"])
        self.aba.ordenacao.clicar("ultima")
        self.assertEqual(self.ordem(), ["Beto", "Zeca", "Érico", "Ana"])

    def test_ordem_continua_depois_de_atualizar(self):
        self.aba.ordenacao.clicar("visitas")
        self.aba.ordenacao.clicar("visitas")
        self.aba.atualizar()
        self.assertEqual(self.ordem()[0], "Érico")

    def test_ficha_com_mais_visitas_que_o_limite_mostra_o_total_real(self):
        """QA2 B8: 503 visitas apareciam como 'Visitas (200)'."""
        from portaria import tela_pessoas
        with unittest.mock.patch.object(tela_pessoas, "LIMITE_VISITAS", 4):
            self.aba.tabela.selection_set(self.ids["Érico"])
            self.aba.ao_selecionar()
        self.assertEqual(self.aba.seletor_ficha.itens["Visitas"][0].cget("text"),
                         "Visitas (10)")
        self.assertEqual(len(self.aba.visitas), 4)
        self.assertIn("Mostrando as 4 mais recentes de 10 visitas",
                      self.aba.lista_visitas.get("1.0", "end"))

    def test_ficha_mostra_o_historico_de_visitas(self):
        self.aba.tabela.selection_set(self.ids["Beto"])
        self.aba.ao_selecionar()
        self.assertEqual(self.aba.seletor_ficha.itens["Visitas"][0].cget("text"),
                         "Visitas (3)")
        hoje, dia_16, dia_15 = self.aba.visitas           # mais recente primeiro
        self.assertEqual((hoje["situacao"], hoje["saida"], hoje["duracao"]),
                         ("Dentro", "sem saída", "1 h até agora"))
        self.assertEqual((dia_16["saida"], dia_16["duracao"], dia_16["tipo"],
                          dia_16["placa"], dia_16["como"]),
                         ("17/10/2026 08:00", "23 h", "Visitante", "",
                          "(31) 90000-1111"))
        self.assertEqual((dia_15["entrada"], dia_15["saida"], dia_15["duracao"],
                          dia_15["placa"], dia_15["situacao"]),
                         ("15/10/2026 07:00", "12:00", "5 h", "QWE-1234", "Saiu"))
        self.aba.seletor_ficha.selecionar("Visitas")
        self.assertTrue(self.aba.secoes["Visitas"].winfo_manager())
        self.assertFalse(self.aba.secoes["Veículo"].winfo_manager())
        texto = self.aba.lista_visitas.get("1.0", tk.END)
        self.assertIn("15/10/2026 07:00  " + chr(0x2192) + "  12:00", texto)
        self.assertIn("Registrado como (31) 90000-1111", texto)
        self.assertIn("Visitante\nEntrou a pé · saiu a pé", texto)   # 3.5


class TestFichaDoPorteiro(BaseInterface):
    entrar_como = "porteiro"

    def test_ficha_com_cpf_mascarado(self):
        self.banco.inserir(dict(VISITA_ANTIGA))
        aba = self.app.tela_pessoas
        aba.atualizar()
        aba.tabela.selection_set(aba.tabela.get_children()[0])
        aba.ao_selecionar()
        self.assertEqual(aba.lbl_cpf.cget("text"), "CPF ***.444.777-**")
        self.assertEqual(len(aba.visitas), 1)


class TestSaidaRapida(BaseInterface):
    entrar_como = "porteiro"

    def setUp(self):
        super().setUp()
        entrada = ha_uma_hora()
        pessoas = [("Beto Rocha", "11144477735", "QWE1234"),
                   ("Ana Silva", "52998224725", ""),     # carona: a pé
                   ("Duda Reis", "39053344705", "")]
        self.ids = {}
        for nome, cpf, placa in pessoas:
            self.ids[nome.split()[0]] = self.banco.inserir(
                {"nome": nome, "cpf": cpf, "celular": "31987654321",
                 "placa": placa, "tipo": "Visitante", "entrada": entrada,
                 "saida": ""})
        self.app.registros = self.banco.listar()
        self.app.atualizar_tabela()

    def saida(self, nome):
        return next(r["saida"] for r in self.no_banco()
                    if r["id"] == self.ids[nome])

    def digitar(self, texto):
        self.app.campo_saida_rapida.delete(0, tk.END)
        self.app.campo_saida_rapida.insert(0, texto)
        return self.app.saida_rapida()

    def aviso(self):
        return self.app.lbl_aviso.cget("text")

    def resposta(self):
        """A linha de resposta do campo Comando (2.4: o erro da saída
        rápida aparece ali e no console, sem caixa que trava a tela)."""
        return self.app.tela_cadastro.comando.texto_resposta

    def desfazer_visivel(self):
        return self.app.btn_desfazer.winfo_manager() != ""   # está no layout

    def test_saida_pelo_cpf_formatado(self):
        resultado = self.digitar("111.444.777-35")
        self.assertEqual(resultado, "break")       # Enter não cadastra nada
        self.assertTrue(self.saida("Beto"))
        self.assertEqual(self.saida("Ana"), "")
        self.assertEqual(self.app.campo_saida_rapida.get(), "")
        self.assertIn("Saída de Beto registrada", self.aviso())
        self.assertTrue(self.desfazer_visivel())
        self.msg.showinfo.assert_not_called()      # não trava com caixinha
        self.assertIn(("paulo", "Saída registrada"), self.acoes())

    def test_placa_tira_o_carro_e_pergunta_pelo_responsavel(self):
        self.responder_veiculo = None                  # Cancelar
        self.digitar("qwe-1234")
        self.assertEqual(self.perguntas_veiculo[0],
                         "Beto saiu junto com o veículo?")
        self.assertIsNotNone(self.banco.estadia_aberta(placa="QWE1234"))
        self.responder_veiculo = "principal"           # "Saiu junto"
        self.digitar("qwe-1234")
        self.assertTrue(self.saida("Beto"))
        self.assertIsNone(self.banco.estadia_aberta(placa="QWE1234"))
        self.assertIn("Saída de Beto registrada", self.aviso())

    def test_cpf_ou_placa_sem_ninguem_dentro(self):
        self.digitar("12345678909")
        self.assertIn("ninguém no campus nem veículo no estacionamento",
                      self.resposta())
        self.assertIn("RN03", self.resposta())
        self.assertIn("***.456.789-**", self.resposta())   # porteiro
        self.digitar("111444777")                  # 9 números: não é CPF
        self.assertIn("um CPF tem 11 números", self.resposta())
        self.digitar("ZZZ9999")
        self.assertIn("ZZZ-9999 não está no estacionamento", self.resposta())
        self.assertTrue(all(not r["saida"] for r in self.no_banco()))
        self.msg.showerror.assert_not_called()     # não trava com caixinha

    def test_placa_de_carro_que_ja_saiu_nao_da_saida_na_pessoa(self):
        """QA1 A1: 'Só o carro saiu' e a placa de novo davam a saída do
        Beto, que continuava no campus."""
        self.respostas_veiculo("so_carro", "liberar")    # e a senha (RN32)
        self.autorizar_com_senha()
        self.digitar("QWE1234")
        self.assertIsNone(self.banco.estadia_aberta(placa="QWE1234"))
        self.assertEqual(self.saida("Beto"), "")
        self.digitar("QWE1234")                       # segunda leitura
        self.assertEqual(self.saida("Beto"), "")      # continua no campus
        self.assertIn("não está no estacionamento", self.resposta())

    def test_quem_ja_saiu_nao_e_encontrado_de_novo(self):
        self.digitar("39053344705")
        self.digitar("39053344705")
        self.assertIn("Duda Reis não está no campus (saiu hoje às 10:00)",
                      self.resposta())
        self.assertIn("RN03", self.resposta())

    def test_campo_vazio_avisa(self):
        self.digitar("  ")
        self.assertIn("Digite o CPF", self.resposta())

    def test_duplo_clique_na_linha(self):
        self.assertTrue(self.app.tabela.bind("<Double-1>"))
        self.app.registrar_saida_da_linha(str(self.ids["Duda"]))
        self.assertTrue(self.saida("Duda"))
        self.assertIn("Saída de Duda", self.aviso())

    def test_duplo_clique_em_quem_ja_saiu(self):
        self.app.registrar_saida_da_linha(str(self.ids["Duda"]))
        self.app.registrar_saida_da_linha(str(self.ids["Duda"]))
        self.assertIn("já tem a saída", self.msg.showinfo.call_args[0][1])

    def test_botao_com_varias_linhas_selecionadas(self):
        self.app.tabela.selection_set([str(self.ids["Beto"]), str(self.ids["Duda"])])
        self.app.registrar_saida()
        self.assertTrue(self.saida("Beto") and self.saida("Duda"))
        self.assertEqual(self.saida("Ana"), "")

    def test_desfazer_volta_a_pessoa_para_dentro(self):
        self.digitar("11144477735")
        self.app.desfazer_saida()
        self.assertEqual(self.saida("Beto"), "")
        self.assertIn("Saída desfeita", self.aviso())
        self.assertFalse(self.desfazer_visivel())
        self.assertIn(("paulo", "Saída desfeita"), self.acoes())
        linha = self.app.tabela.item(str(self.ids["Beto"]))
        self.assertEqual((linha["text"], linha["values"][6]), ("Dentro", "—"))

    def test_f2_vai_para_a_saida_rapida(self):
        self.assertTrue(self.janela.bind("<F2>"))


class TestEstadiaDeVeiculo(BaseInterface):
    """Saída parcial: o carro tem entrada e saída próprias."""
    entrar_como = "porteiro"
    CPF = "52998224725"

    def setUp(self):
        super().setUp()
        self.preencher(cpf=self.CPF, placa="ABC1234", tipo="Professor")
        self.app.cadastrar()
        self.visita = self.no_banco()[0]["id"]
        self.tela = self.app.tela_cadastro

    def estadia(self):
        return self.banco.estadia_aberta(placa="ABC1234")

    def sair_pelo_cpf(self, resposta):
        from portaria.tela_veiculo import A_PE, COM_CARRO
        self.responder_veiculo = {"carro": COM_CARRO, "a_pe": A_PE}[resposta]
        self.tela.campo_saida_rapida.insert(0, self.CPF)
        self.tela.saida_rapida()

    def test_entrada_com_placa_abre_a_estadia_do_carro(self):
        estadia = self.estadia()
        self.assertEqual((estadia["cpf"], estadia["registro_id"], estadia["entrada"]),
                         (self.CPF, self.visita, agora_texto()))
        self.assertEqual(self.tela.tabela_veiculos.get_children(),
                         (str(estadia["id"]),))
        self.assertEqual(self.tela.seletor_lista.itens["Veículos"][0].cget("text"),
                         "Veículos (1)")

    def test_placa_que_ja_esta_no_estacionamento_nao_entra_de_novo(self):
        self.app.limpar()
        self.preencher(cpf="11144477735", nome="Beto Rocha", placa="ABC1234")
        self.assertIn("estacionamento", self.tela.lbl_placa_status.cget("text"))
        self.app.cadastrar()
        titulo, texto = self.msg.showerror.call_args[0]
        self.assertEqual(titulo, "Veículo no estacionamento")
        self.assertIn("O veículo ABC-1234 já está no estacionamento desde 10:00",
                      texto)
        self.assertEqual(len(self.no_banco()), 1)

    def test_saiu_de_carro_fecha_visita_e_estadia(self):
        self.sair_pelo_cpf("carro")
        self.assertEqual(self.perguntas_veiculo[0],
                         "Saiu com o veículo ABC-1234?")
        self.assertTrue(self.banco.buscar(self.visita)["saida"])
        self.assertIsNone(self.estadia())
        self.assertIn("(saiu com o veículo)", self.app.lbl_aviso.cget("text"))
        self.assertIn(("paulo", "Saída de veículo"), self.acoes())

    def test_saiu_a_pe_volta_a_pe_e_sai_de_carro(self):
        self.sair_pelo_cpf("a_pe")
        self.assertTrue(self.banco.buscar(self.visita)["saida"])
        self.assertIsNotNone(self.estadia())                 # o carro fica
        self.assertIn("a pé; o veículo ABC-1234 fica", self.app.lbl_aviso.cget("text"))
        linha = self.tela.tabela_veiculos.item(str(self.estadia()["id"]))
        self.assertEqual(linha["values"][-1], "Saiu")
        # volta (só o CPF): faixa do carro e entrada a pé
        self.agora = AGORA + timedelta(hours=1)
        self.app.limpar()
        self.app.cpf.insert(0, self.CPF)
        self.assertIn("O veículo ABC-1234 está no estacionamento desde 10:00",
                      self.app.lbl_pessoa.cget("text"))
        self.assertEqual(self.app.var_placa.get(), "")       # não preencheu
        self.app.cadastrar()
        volta = max(r["id"] for r in self.no_banco())
        self.assertEqual(self.banco.buscar(volta)["placa"], "")
        # na saída seguinte, a pergunta de novo: agora sai de carro
        self.tela.campo_saida_rapida.delete(0, tk.END)
        self.sair_pelo_cpf("carro")
        self.assertTrue(self.banco.buscar(volta)["saida"])
        self.assertIsNone(self.estadia())
        self.assertEqual(len(self.perguntas_veiculo), 2)

    def sair_pela_placa(self, placa="abc-1234"):
        self.tela.campo_saida_rapida.delete(0, tk.END)
        self.tela.campo_saida_rapida.insert(0, placa)
        self.tela.saida_rapida()

    def test_placa_com_o_dono_fora_pede_a_senha_do_administrador(self):
        """RN32 (porteiro logado): o dono saiu a pé; o carro só sai com a
        senha de um administrador, e o Desfazer devolve o carro."""
        self.sair_pelo_cpf("a_pe")
        self.responder_veiculo = "principal"         # chamar o administrador
        self.autorizar_com_senha()
        self.sair_pela_placa()
        self.assertEqual(self.perguntas_veiculo[1:],
                         ["O veículo só sai com o dono"])
        dialogo = self.autorizacoes[0]
        self.assertTrue(dialogo.pede_senha)
        self.assertIn("Veículo saiu sem o dono: ABC-1234", dialogo.regras[0])
        self.assertIsNone(self.estadia())
        self.assertIn("Saída do veículo ABC-1234", self.app.lbl_aviso.cget("text"))
        self.assertIn("liberada por ana.admin", self.app.lbl_aviso.cget("text"))
        self.assertIn(("ana.admin", "Veículo saiu sem o dono"), self.acoes())
        self.app.desfazer_saida()                            # Desfazer
        self.assertIsNotNone(self.estadia())

    def test_mensagem_do_dono_fora_com_o_cpf_mascarado(self):
        self.sair_pelo_cpf("a_pe")
        textos = []

        def ver(dialogo):
            textos.append(dialogo.lbl_subtitulo.cget("text"))
        self.responder_veiculo = ver                         # Cancelar
        self.sair_pela_placa()
        self.assertEqual(textos, [
            "O dono do veículo ABC-1234 (Ana Silva, CPF ***.982.247-**) não "
            "está no campus. O veículo só sai com o dono; para liberar, um "
            "administrador precisa digitar a senha."])
        self.assertEqual(self.autorizacoes, [])              # nem pediu senha
        self.assertIsNotNone(self.estadia())

    def test_senha_errada_nao_tira_o_carro(self):
        self.sair_pelo_cpf("a_pe")
        self.responder_veiculo = "principal"
        self.autorizar_com_senha(senha="senha-errada")
        self.sair_pela_placa()
        self.assertIn("senha", self.autorizacoes[0].erro.lower())
        self.assertIsNotNone(self.estadia())
        self.assertNotIn("Veículo saiu sem o dono", [a for _, a in self.acoes()])

    def test_porteiro_nao_libera_com_a_propria_senha(self):
        self.sair_pelo_cpf("a_pe")
        self.responder_veiculo = "principal"
        self.autorizar_com_senha(login="paulo", senha="senha456")
        self.sair_pela_placa()
        self.assertIn("administrador", self.autorizacoes[0].erro)
        self.assertIsNotNone(self.estadia())

    def test_cpf_de_quem_deixou_o_carro_tambem_pede_a_senha(self):
        self.sair_pelo_cpf("a_pe")
        self.responder_veiculo = "principal"
        self.tela.campo_saida_rapida.delete(0, tk.END)
        self.tela.campo_saida_rapida.insert(0, self.CPF)
        self.tela.saida_rapida()                             # sem senha: cancela
        self.assertEqual(self.perguntas_veiculo[-1], "O veículo só sai com o dono")
        self.assertIsNotNone(self.estadia())

    def test_so_o_carro_sai_pela_placa_com_o_dono_no_campus(self):
        """O carro sairia sem o dono, que fica no campus: senha também."""
        from portaria.tela_veiculo import LIBERAR, SO_CARRO
        self.respostas_veiculo(SO_CARRO, None)               # sem senha
        self.sair_pela_placa("ABC1234")
        self.assertIsNotNone(self.estadia())
        self.respostas_veiculo(SO_CARRO, LIBERAR)
        self.autorizar_com_senha()
        self.sair_pela_placa("ABC1234")
        self.assertIsNone(self.estadia())
        self.assertEqual(self.banco.buscar(self.visita)["saida"], "")
        evento = next(e for e in self.banco.listar_eventos()
                      if e["acao"] == "Veículo saiu sem o dono")
        self.assertIn("continua no campus", evento["detalhe"])

    def test_dono_no_campus_saindo_junto_nao_pede_senha(self):
        self.responder_veiculo = "principal"                 # saiu junto
        self.sair_pela_placa("ABC1234")
        self.assertEqual(self.perguntas_veiculo, ["Ana saiu junto com o veículo?"])
        self.assertEqual(self.autorizacoes, [])
        self.assertIsNone(self.estadia())
        self.assertTrue(self.banco.buscar(self.visita)["saida"])

    def test_lista_de_veiculos_no_movimento(self):
        self.tela.seletor_lista.selecionar("Veículos")
        self.assertTrue(self.tela.quadro_veiculos.winfo_manager())
        self.assertFalse(self.tela.quadro_pessoas.winfo_manager())
        self.assertFalse(self.tela.campo_busca.winfo_manager())
        iid = self.tela.tabela_veiculos.get_children()[0]
        linha = self.tela.tabela_veiculos.item(iid)
        self.assertEqual(linha["text"], "No estacionamento")
        self.assertEqual(linha["values"][:2], ["ABC-1234", "Ana Silva"])
        self.assertEqual(linha["values"][-1], "Dentro")
        self.tela.tabela_veiculos.selection_set(iid)
        self.responder_veiculo = "principal"                 # saiu junto
        self.app.registrar_saida()
        self.assertIsNone(self.estadia())
        self.assertTrue(self.banco.buscar(self.visita)["saida"])

    def test_lista_mostra_dono_fora_do_campus(self):
        self.sair_pelo_cpf("a_pe")
        iid = self.tela.tabela_veiculos.get_children()[0]
        linha = self.tela.tabela_veiculos.item(iid)
        self.assertEqual(linha["text"], "Dono fora do campus")
        self.assertEqual(linha["values"][-1], "Saiu")

    def test_faixa_do_carro_diz_que_o_dono_pode_sair_com_ele(self):
        self.sair_pelo_cpf("a_pe")
        self.app.limpar()
        self.app.cpf.insert(0, self.CPF)
        self.assertIn("Na saída, Ana pode sair com ele (\"Saiu com o veículo\")",
                      self.app.lbl_pessoa.cget("text"))

    def test_veiculo_pendente_depois_do_fechamento(self):
        self.sair_pelo_cpf("a_pe")
        self.agora = AGORA.replace(hour=23, minute=31)       # tolerância: 23:30
        self.tela.ao_passar_o_tempo()
        iid = self.tela.tabela_veiculos.get_children()[0]
        self.assertEqual(self.tela.tabela_veiculos.item(iid)["text"],
                         "Veículo pendente")
        faixa = self.tela.faixa_pendentes
        self.assertIn("1 veículo pendente depois do fechamento",
                      faixa.lbl.cget("text"))
        self.assertEqual(faixa.acao.cget("text"), "Ver veículos")

    def voltar_com_outro_carro(self):
        """Ana sai a pé (ABC1234 fica) e volta com XYZ9A87."""
        self.sair_pelo_cpf("a_pe")
        self.agora = AGORA + timedelta(hours=1)
        self.app.limpar()
        self.preencher(cpf=self.CPF, placa="XYZ9A87", tipo="Professor")
        self.responder_veiculo = "principal"     # RN40: entrar, ficam os dois
        self.app.cadastrar()
        self.tela.campo_saida_rapida.delete(0, tk.END)
        return max(r["id"] for r in self.no_banco())

    def test_dois_carros_pergunta_primeiro_pelo_da_visita(self):
        """QA1 M3: perguntava pelo ABC-1234 e fechava o carro errado.
        RN40: uma pergunta só, com o carro desta visita no Enter."""
        volta = self.voltar_com_outro_carro()
        self.responder_veiculo = "principal"
        self.tela.campo_saida_rapida.insert(0, self.CPF)
        self.tela.saida_rapida()
        self.assertEqual(self.perguntas_veiculo[-1],
                         "Com qual veículo Ana está saindo?")
        self.assertTrue(self.banco.buscar(volta)["saida"])
        self.assertIsNone(self.banco.estadia_aberta(placa="XYZ9A87"))
        self.assertIsNotNone(self.estadia())               # ABC-1234 fica

    def test_dois_carros_escolher_o_primeiro_deixa_o_da_visita(self):
        """RN40: a pergunta oferece os dois carros (antes, com "Saiu de
        carro" no da visita, o outro nunca era oferecido)."""
        self.voltar_com_outro_carro()
        antigo = self.estadia()["id"]
        self.responder_veiculo = antigo
        self.tela.campo_saida_rapida.insert(0, self.CPF)
        self.tela.saida_rapida()
        self.assertEqual(self.perguntas_veiculo[-1],
                         "Com qual veículo Ana está saindo?")
        self.assertIsNone(self.estadia())                  # saiu com o ABC
        self.assertIsNotNone(self.banco.estadia_aberta(placa="XYZ9A87"))

    def test_placa_do_segundo_carro_saiu_junto_fecha_esse_carro(self):
        """QA2 M1: pela placa KLM, "saiu junto" fechava o carro mais antigo."""
        self.voltar_com_outro_carro()
        self.responder_veiculo = "principal"               # saiu junto
        self.tela.campo_saida_rapida.insert(0, "XYZ9A87")
        self.tela.saida_rapida()
        self.assertIsNone(self.banco.estadia_aberta(placa="XYZ9A87"))
        self.assertIsNotNone(self.estadia())


class TestExcluirVisitaComCarro(BaseInterface):
    entrar_como = "admin"

    def test_confirmacao_avisa_e_o_carro_continua(self):
        """QA1 M1: excluir a visita que trouxe o carro tirava o carro do
        estacionamento sem avisar."""
        self.preencher(cpf="52998224725", placa="ABC1234")
        self.app.cadastrar()
        visita = self.no_banco()[0]["id"]
        self.app.tabela.selection_set(str(visita))
        self.app.excluir_selecionado()
        texto = self.msg.askyesno.call_args[0][1]
        self.assertIn("O veículo ABC-1234 dessa visita continua no "
                      "estacionamento", texto)
        self.assertEqual(self.no_banco(), [])
        self.assertIsNotNone(self.banco.estadia_aberta(placa="ABC1234"))
        self.assertIn("ABC-1234 continua(m) no estacionamento",
                      self.app.lbl_aviso.cget("text"))


class TestVeiculoNoEncerramento(BaseInterface):
    entrar_como = "admin"

    def test_encerrar_o_dia_nao_tira_o_carro(self):
        self.preencher(cpf="52998224725", placa="ABC1234", tipo="Aluno")
        self.app.cadastrar()
        self.agora = AGORA.replace(hour=23, minute=5)
        self.app.atualizar_tabela()
        faixa = self.app.tela_cadastro.faixa_pendentes
        self.assertIn("1 saída pendente e 1 veículo pendente",
                      faixa.lbl.cget("text"))
        faixa.comando()                                      # Encerrar o dia
        self.assertIn("o veículo está lá", self.msg.askyesno.call_args[0][1])
        self.assertTrue(self.no_banco()[0]["saida"])
        self.assertIsNotNone(self.banco.estadia_aberta(placa="ABC1234"))
        self.app.ir_para(self.app.aba_dash)
        valor, apoio = self.app.cards["estacionamento"]
        self.assertEqual((valor.cget("text"), apoio.cget("text")),
                         ("1", "1 veículo pendente"))


class CasosCorrigir:
    """Testes da janela Corrigir que valem para porteiro e administrador."""

    def setUp(self):
        super().setUp()
        self.hoje = self.banco.inserir(dict(VISITA_ANTIGA, entrada=ha_uma_hora(),
                                            saida=""), autor="paulo")
        self.antigo = self.banco.inserir(dict(VISITA_ANTIGA, nome="Ana Silva",
                                              cpf="52998224725"))
        self.app.registros = self.banco.listar()
        self.app.atualizar_tabela()

    def abrir(self, id_):
        if not self.app.tabela.exists(str(id_)):
            self.buscar("Ana Silva")     # registro antigo: só aparece buscando
        self.app.tabela.selection_set(str(id_))
        self.app.editar_selecionado()
        janela = getattr(self.app, "janela_edicao", None)
        if janela:
            janela.janela.withdraw()
        return janela

    def trocar(self, campo, valor):
        campo.delete(0, tk.END)
        campo.insert(0, valor)

    def test_corrige_registro_de_hoje(self):
        edicao = self.abrir(self.hoje)
        self.assertEqual(edicao.nome.get(), "Beto Rocha")
        self.trocar(edicao.nome, "Roberto Rocha")
        edicao.salvar()
        self.assertEqual(self.banco.buscar(self.hoje)["nome"], "Roberto Rocha")
        self.assertFalse(edicao.janela.winfo_exists())
        self.assertIn("corrigido", self.app.lbl_aviso.cget("text"))
        evento = self.banco.eventos_do_registro(self.hoje)[-1]
        self.assertEqual((evento["usuario"], evento["acao"]),
                         (self.app.usuario["login"], "Registro corrigido"))
        self.assertIn("Nome: Beto Rocha → Roberto Rocha", evento["detalhe"])
        linha = self.app.tabela.item(str(self.hoje))["values"]
        self.assertEqual(linha[0], "Roberto Rocha")

    def test_janela_mostra_o_historico_do_registro(self):
        edicao = self.abrir(self.hoje)
        acoes = [edicao.historico.item(i)["values"][2]
                 for i in edicao.historico.get_children()]
        self.assertEqual(acoes, ["Cadastro de entrada"])
        edicao.historico.selection_set(edicao.historico.get_children()[0])
        edicao.mostrar_detalhe()
        self.assertIn("Cadastro de entrada por paulo",
                      edicao.lbl_detalhe.cget("text"))

    def test_cpf_celular_e_placa_so_aceitam_o_formato(self):  # Q04
        edicao = self.abrir(self.hoje)
        edicao.liberar_cpf()                 # porteiro: clica no lápis
        for campo, digitado, esperado in [
                (edicao.cpf, "1a1.4", "114"), (edicao.celular, "31x9", "319")]:
            campo.delete(0, tk.END)
            for letra in digitado:
                campo.insert(tk.END, letra)
            self.assertEqual(campo.get(), esperado)
        edicao.caixa_placa.delete(0, tk.END)
        for letra in "qwe-1e34x":
            edicao.caixa_placa.insert(tk.END, letra)
        self.assertEqual(edicao.var_placa.get(), "QWE1E34")

    def test_sem_alteracao_avisa(self):
        edicao = self.abrir(self.hoje)
        edicao.salvar()
        self.assertEqual(self.msg.showinfo.call_args[0][1], "Nada foi alterado.")

    def test_correcao_passa_pelas_mesmas_validacoes(self):
        edicao = self.abrir(self.hoje)
        self.trocar(edicao.nome, "Beto 123")
        edicao.salvar()
        self.assertIn("apenas letras", self.msg.showerror.call_args[0][1])
        self.assertEqual(self.banco.buscar(self.hoje)["nome"], "Beto Rocha")

    def test_nao_pode_colocar_saida_antes_da_entrada(self):
        edicao = self.abrir(self.hoje)
        self.trocar(edicao.saida, "01/01/2026 00:00")
        edicao.salvar()
        self.assertIn("anterior à entrada", self.msg.showerror.call_args[0][1])

    def test_nao_burla_a_desativacao_pela_correcao(self):  # S01 da revisão
        self.banco.desativar("cpf", "39053344705", "Ameaçou um aluno", "ana.admin")
        edicao = self.abrir(self.hoje)
        edicao.liberar_cpf()
        self.trocar(edicao.cpf, "39053344705")
        edicao.salvar()
        titulo, msg = self.msg.showerror.call_args[0]
        self.assertEqual(titulo, "Acesso negado")
        self.assertIn("Ameaçou um aluno", msg)
        self.assertEqual(self.banco.buscar(self.hoje)["cpf"], "11144477735")

    def test_selecionar_varios_avisa(self):
        self.buscar("Professor")          # os dois aparecem na busca
        self.app.tabela.selection_set([str(self.hoje), str(self.antigo)])
        self.app.editar_selecionado()
        self.assertIn("um registro só", self.msg.showwarning.call_args[0][1])


class TestCorrigirComoPorteiro(CasosCorrigir, BaseInterface):
    entrar_como = "porteiro"

    def test_porteiro_ve_o_cpf_mascarado_e_somente_leitura(self):  # N02
        edicao = self.abrir(self.hoje)
        self.assertEqual(edicao.cpf.get(), "***.444.777-**")
        self.assertEqual(str(edicao.cpf.cget("state")), "readonly")
        self.trocar(edicao.nome, "Roberto Rocha")     # CPF fica como estava
        edicao.salvar()
        self.assertEqual(self.banco.buscar(self.hoje)["cpf"], "11144477735")
        self.assertEqual(self.banco.buscar(self.hoje)["nome"], "Roberto Rocha")

    def test_porteiro_corrige_o_cpf_pelo_lapis(self):  # N02
        edicao = self.abrir(self.hoje)
        edicao.liberar_cpf()
        self.assertEqual(edicao.cpf.get(), "")
        self.trocar(edicao.cpf, "39053344705")
        edicao.salvar()
        self.assertEqual(self.banco.buscar(self.hoje)["cpf"], "39053344705")

    def test_porteiro_nao_corrige_registro_antigo(self):  # RN11
        self.assertIsNone(self.abrir(self.antigo))
        self.assertIn("últimas 24 horas",
                      self.msg.showerror.call_args[0][1])

    def test_porteiro_nao_move_registro_para_outro_dia(self):
        edicao = self.abrir(self.hoje)
        self.trocar(edicao.entrada, "10/10/2026 08:00")
        edicao.salvar()
        self.assertIn("últimas 24 horas", self.msg.showerror.call_args[0][1])
        self.assertTrue(edicao.janela.winfo_exists())


class TestCorrigirComoAdmin(CasosCorrigir, BaseInterface):
    entrar_como = "admin"

    def test_admin_corrige_registro_antigo_e_cpf(self):
        edicao = self.abrir(self.antigo)
        self.trocar(edicao.cpf, "39053344705")
        edicao.salvar()
        self.assertEqual(self.banco.buscar(self.antigo)["cpf"], "39053344705")
        self.assertIsNone(self.banco.buscar_pessoa("52998224725"))


class TestDesativacaoNoCadastro(BaseInterface):
    entrar_como = "porteiro"

    def setUp(self):
        super().setUp()
        self.banco.inserir(dict(VISITA_ANTIGA))
        self.banco.desativar("cpf", "11144477735", "Ameaçou um aluno",
                             "ana.admin")
        self.banco.desativar("placa", "XYZ9A87", "Veículo furtado", "ana.admin")

    def test_alerta_ao_digitar_cpf_desativado(self):
        self.app.cpf.insert(0, "11144477735")
        dica = self.app.lbl_pessoa.cget("text")
        self.assertIn("Pessoa desativada: Ameaçou um aluno", dica)
        self.assertEqual(self.app.tela_cadastro.aviso_pessoa.tipo, "erro")
        self.assertEqual(self.app.nome.get(), "Beto Rocha")   # ainda preenche
        aviso = self.app.tela_cadastro.aviso_pessoa
        self.assertEqual(aviso.acao.cget("text"), "Ver desativação")

    def test_link_ver_desativacao_abre_pessoas_desativadas(self):
        self.app.cpf.insert(0, "11144477735")
        self.app.tela_cadastro.aviso_pessoa.comando()     # clique no link
        pessoas = self.app.tela_pessoas
        self.assertEqual(self.app.abas.select(), str(self.app.aba_pessoas))
        self.assertEqual(pessoas.seletor.ativa, "Pessoas desativadas")
        selecao = pessoas.desativadas.tabela.selection()
        self.assertEqual(len(selecao), 1)
        self.assertEqual(pessoas.selecionada["cpf"], "11144477735")

    def test_alerta_ao_digitar_placa_desativada(self):
        self.app.var_placa.set("xyz9a87")
        self.assertEqual(self.app.lbl_dica_placa.cget("text"), "desativado")
        self.assertIn("Veículo desativado: Veículo furtado",
                      self.app.lbl_placa_status.cget("text"))
        self.assertTrue(self.app.tela_cadastro.desenho_placa.bloqueada)
        self.app.var_placa.set("XYZ9A8")                       # apagou um
        self.assertEqual(self.app.lbl_dica_placa.cget("text"), "opcional")
        self.assertEqual(self.app.lbl_placa_status.cget("text"), "")
        self.assertFalse(self.app.tela_cadastro.desenho_placa.bloqueada)

    def test_cadastro_de_pessoa_desativada_e_recusado_e_registrado(self):  # RN12
        self.app.cpf.insert(0, "11144477735")
        self.app.cadastrar()
        titulo, msg = self.msg.showerror.call_args[0]
        self.assertEqual(titulo, "Acesso negado")
        self.assertIn("Ameaçou um aluno", msg)
        self.assertIn("Pessoa desativada", msg)
        self.assertEqual(len(self.no_banco()), 1)             # só a visita antiga
        self.assertIn(("paulo", "Entrada recusada (desativação)"), self.acoes())

    def test_desativacao_vem_antes_das_outras_validacoes(self):
        self.app.var_placa.set("XYZ9A87")                      # só a placa
        self.app.cadastrar()
        self.assertEqual(self.msg.showerror.call_args[0][0], "Acesso negado")

    def test_pessoa_desativada_sai_de_ativas_e_aparece_em_desativadas(self):
        pessoas = self.app.tela_pessoas
        pessoas.atualizar()
        id_ = str(self.banco.buscar_pessoa("11144477735")["id"])
        self.assertFalse(pessoas.tabela.exists(id_))
        pessoas.seletor.selecionar("Pessoas desativadas")
        lista = pessoas.desativadas
        linha = lista.tabela.item(lista.tabela.get_children()[0])
        self.assertEqual(linha["text"], "Desativada")
        self.assertEqual(linha["values"][:3],
                         ["Beto Rocha", "***.444.777-**", "Ameaçou um aluno"])
        self.assertEqual(pessoas.seletor.itens["Pessoas desativadas"][0].cget("text"),
                         "Pessoas desativadas (1)")

    def test_porteiro_ve_as_listas_mas_nao_desativa_nem_reativa(self):
        pessoas = self.app.tela_pessoas
        for lista, aba in ((pessoas.desativadas, "Pessoas desativadas"),
                           (pessoas.veiculos_desativados,
                            "Veículos desativados")):
            with self.subTest(aba=aba):
                pessoas.seletor.selecionar(aba)
                self.assertIsNone(lista.btn_desativar)
                self.assertIsNone(lista.btn_reativar)
                self.assertEqual(len(lista.tabela.get_children()), 1)
        valores = [pessoas.desativadas.tabela.item(i)["values"][1]
                   for i in pessoas.desativadas.tabela.get_children()]
        self.assertEqual(valores, ["***.444.777-**"])        # CPF mascarado
        self.assertIsNone(pessoas.desativadas.desativar())
        self.assertIn("Somente o administrador",
                      self.msg.showerror.call_args[0][1])
        pessoas.desativadas.tabela.selection_set(
            pessoas.desativadas.tabela.get_children()[0])
        self.assertFalse(pessoas.desativadas.reativar())    # reativar: negado
        self.assertEqual(len(self.banco.listar_desativacoes()), 2)
        self.assertIsNone(pessoas.btn_desativar)            # ficha: sem botão

    def test_porteiro_pela_ficha_tambem_nao_reativa(self):
        pessoas = self.app.tela_pessoas
        pessoas.seletor.selecionar("Pessoas desativadas")
        desativacao = self.banco.listar_desativacoes(tipo="cpf")[0]
        self.assertFalse(pessoas.reativar(desativacao))
        self.assertIn("Somente o administrador",
                      self.msg.showerror.call_args[0][1])
        self.assertTrue(self.banco.listar_desativacoes(tipo="cpf")[0]["ativo"])


class TestAbaDesativadas(BaseInterface):
    def setUp(self):
        super().setUp()
        self.aba = self.app.tela_pessoas

    def lista(self, tipo):
        return (self.aba.desativadas if tipo == "cpf"
                else self.aba.veiculos_desativados)

    def preencher(self, tipo, valor, motivo):
        """Desativar CPF / Desativar placa, pela lista."""
        self.aba.seletor.selecionar("Pessoas desativadas" if tipo == "cpf"
                                    else "Veículos desativados")
        dialogo = self.lista(tipo).desativar()
        dialogo.valor.insert(0, valor)
        dialogo.motivo.insert(0, motivo)
        ok = dialogo.salvar()
        if not ok:
            texto = dialogo.faixa.lbl.cget("text")
            dialogo.fechar()
            return texto
        return ""

    def test_abrir_a_aba_nao_entra_em_recursao(self):
        """Regressão (2.4): clicar em Pessoas desativadas ou Veículos desativados
        derrubava o programa (RecursionError). O Tk devolve "show" como
        tupla, a comparação com o texto nunca batia e cada ajuste gerava
        outro <Configure>. Agora o segundo ajuste não muda nada."""
        for tipo in ("cpf", "placa"):
            for reativadas in (False, True):
                with self.subTest(tipo=tipo, reativadas=reativadas):
                    lista = self.lista(tipo)
                    lista.ver_reativadas.set(reativadas)
                    self.aba.seletor.selecionar(
                        "Pessoas desativadas" if tipo == "cpf"
                        else "Veículos desativados")
                    lista.atualizar()
                    lista.tabela.event_generate("<Configure>")
                    with mock.patch.object(lista.tabela, "configure",
                                           wraps=lista.tabela.configure) as c:
                        lista._ajustar_colunas()
                        lista.tabela.event_generate("<Configure>")
                    c.assert_not_called()

    def test_admin_desativa_cpf_sem_cadastro(self):
        self.assertEqual(self.preencher("cpf", "11144477735",
                                        "Ameaçou um aluno"), "")
        d = self.banco.listar_desativacoes()[0]
        self.assertEqual((d["valor"], d["criado_por"]), ("11144477735",
                                                         "ana.admin"))
        lista = self.aba.desativadas
        linha = lista.tabela.item(lista.tabela.get_children()[0])
        self.assertEqual(linha["values"][:2], ["(sem cadastro)",
                                               "111.444.777-35"])  # admin: completo
        # a ficha mostra o CPF sem cadastro, com a desativação e o Reativar
        self.assertTrue(self.aba.sem_cadastro.winfo_manager())
        self.assertIn("ana.admin", self.aba.faixa_sem_cadastro.lbl.cget("text"))
        self.assertIn(("ana.admin", "Pessoa desativada"), self.acoes())

    def test_cpf_sem_cadastro_reativa_pela_ficha(self):
        self.preencher("cpf", "11144477735", "Ameaçou um aluno")
        self.aba._reativar_da_ficha()
        self.assertEqual(self.banco.listar_desativacoes(), [])
        self.assertIn(("ana.admin", "Pessoa reativada"), self.acoes())

    def test_dados_invalidos(self):
        self.assertIn("motivo", self.preencher("cpf", "11144477735", "ab"))
        self.assertIn("Placa inválida",
                      self.preencher("placa", "AB1", "Motivo válido"))
        self.assertEqual(self.banco.listar_desativacoes(), [])

    def test_desativacao_repetida(self):
        self.preencher("placa", "ABC1234", "Motivo válido")
        self.assertIn("Este veículo já está desativado",
                      self.preencher("placa", "abc1234", "Outro motivo"))

    def test_avisa_se_a_pessoa_desativada_esta_no_campus(self):
        self.banco.inserir(dict(VISITA_ANTIGA, entrada=ha_uma_hora(), saida=""))
        self.preencher("cpf", "11144477735", "Ameaçou um aluno")
        self.assertIn("Dentro agora: Beto Rocha",
                      self.msg.showinfo.call_args[0][1])

    def test_desativar_pela_ficha_e_reativar(self):
        self.banco.inserir(dict(VISITA_ANTIGA))
        self.aba.atualizar()
        id_ = str(self.banco.buscar_pessoa("11144477735")["id"])
        self.aba.tabela.selection_set(id_)
        self.aba.ao_selecionar()
        self.assertEqual(self.aba.btn_desativar.cget("text"), "Desativar")
        dialogo = self.aba.desativar_selecionada()
        self.assertIn("Beto Rocha", dialogo.lbl_subtitulo.cget("text"))
        self.assertIsNone(dialogo.valor)           # o CPF vem da ficha
        dialogo.motivo.insert(0, "Ameaçou um aluno")
        self.assertTrue(dialogo.salvar())
        # foi para Pessoas desativadas, com a ficha dela e o Reativar
        self.assertEqual(self.aba.seletor.ativa, "Pessoas desativadas")
        self.assertEqual(self.aba.selecionada["cpf"], "11144477735")
        self.assertEqual(self.aba.faixa.tipo, "erro")
        self.assertEqual(self.aba.btn_desativar.cget("text"), "Reativar")
        self.assertEqual(self.aba.btn_entrada.cget("state"), "disabled")
        self.aba.desativar_selecionada()                    # = Reativar
        self.assertIn("Reativar Beto Rocha", self.msg.askyesno.call_args[0][1])
        self.assertEqual(self.banco.listar_desativacoes(), [])
        self.aba.seletor.selecionar("Ativas")
        self.assertTrue(self.aba.tabela.exists(id_))

    def test_reativar_pela_lista_e_mostrar_reativadas(self):
        self.preencher("cpf", "11144477735", "Ameaçou um aluno")
        lista = self.aba.desativadas
        id_ = lista.tabela.get_children()[0]
        lista.tabela.selection_set(id_)
        lista._ao_selecionar()
        self.assertEqual(lista.btn_reativar.cget("state"), "normal")
        lista.reativar()
        self.assertEqual(lista.tabela.get_children(), ())
        lista.ver_reativadas.set(True)
        lista.atualizar()
        linha = lista.tabela.item(id_)
        self.assertEqual(linha["text"], "Reativada")
        self.assertIn("por ana.admin", linha["values"][-1])
        self.assertIn(("ana.admin", "Pessoa reativada"), self.acoes())

    def test_reativar_so_com_desativacao_em_vigor_selecionada(self):
        self.preencher("placa", "ABC1234", "Motivo válido")
        lista = self.aba.veiculos_desativados
        lista.tabela.selection_set(())
        lista._ao_selecionar()
        self.assertEqual(lista.btn_reativar.cget("state"), "disabled")
        lista.tabela.selection_set(lista.tabela.get_children()[0])
        lista._ao_selecionar()
        self.assertEqual(lista.btn_reativar.cget("state"), "normal")

    def test_veiculo_desativado_mostra_o_dono(self):
        self.banco.inserir(dict(VISITA_ANTIGA))               # placa QWE1234
        self.preencher("placa", "QWE1234", "Veículo furtado")
        lista = self.aba.veiculos_desativados
        linha = lista.tabela.item(lista.tabela.get_children()[0])
        self.assertEqual(linha["values"][:3], ["QWE-1234", "Beto Rocha",
                                               "Veículo furtado"])
        self.assertIn(("ana.admin", "Veículo desativado"), self.acoes())

    def test_desativar_veiculo_pela_ficha(self):
        self.banco.inserir(dict(VISITA_ANTIGA))               # placa QWE1234
        self.aba.atualizar()
        self.aba.tabela.selection_set(
            str(self.banco.buscar_pessoa("11144477735")["id"]))
        self.aba.ao_selecionar()
        self.aba.seletor_ficha.selecionar("Veículo")
        dialogo = self.aba.desativar_veiculo()
        dialogo.motivo.insert(0, "Veículo furtado")
        dialogo.salvar()
        self.assertEqual(self.aba.seletor.ativa, "Ativas")    # fica na ficha
        self.assertTrue(self.aba.desenho_placa.bloqueada)
        self.assertIn("Veículo desativado: Veículo furtado",
                      self.aba.lbl_veiculo_desativado.cget("text"))
        self.assertEqual(self.aba.btn_desativar_veiculo.cget("text"),
                         "Reativar placa")
        self.aba.desativar_veiculo()                          # = Reativar
        self.assertEqual(self.banco.listar_desativacoes(), [])

    def test_depois_de_reativar_a_entrada_volta_a_ser_aceita(self):
        self.preencher("cpf", "52998224725", "Motivo válido")
        lista = self.aba.desativadas
        lista.tabela.selection_set(lista.tabela.get_children()[0])
        lista.reativar()
        self.app.cpf.insert(0, "52998224725")
        self.app.nome.insert(0, "Ana Silva")
        self.app.celular.insert(0, "31987654321")
        self.app.tipo.set("Visitante")
        self.app.empresa.insert(0, "Empresa Teste")
        self.app.motivo.insert(0, "Reunião")
        self.app.cadastrar()
        self.assertEqual(len(self.no_banco()), 1)

    def test_banco_recusa_a_entrada_de_desativado_mesmo_sem_a_tela(self):
        self.preencher("cpf", "52998224725", "Motivo válido")
        with self.assertRaises(dados.ErroDados) as erro:
            self.banco.inserir({"nome": "Ana Silva", "cpf": "52998224725",
                                "celular": "31987654321", "placa": "",
                                "tipo": "Visitante", "entrada": ha_uma_hora(),
                                "saida": ""}, autor="ana.admin")
        self.assertIn("Pessoa desativada", str(erro.exception))


class TestContratoDoApp(BaseInterface):
    def test_nomes_antigos_apontam_para_a_aba_cadastro(self):
        cadastro = self.app.tela_cadastro
        self.assertIs(self.app.cpf, cadastro.cpf)
        self.assertIs(self.app.tabela, cadastro.tabela)
        self.assertEqual(self.app.cadastrar, cadastro.cadastrar)
        self.assertIs(self.app.cards, self.app.tela_dashboard.cards)
        with self.assertRaises(AttributeError):
            self.app.nao_existe

    def test_telas_nao_usam_nada_privado_do_app(self):  # Q10
        pasta = os.path.dirname(dados.__file__)
        for arquivo in os.listdir(pasta):
            if arquivo.startswith("tela_"):
                with self.subTest(arquivo=arquivo):
                    with open(os.path.join(pasta, arquivo), encoding="utf-8") as f:
                        self.assertNotRegex(f.read(), r"app\._")


if __name__ == "__main__":
    unittest.main()
