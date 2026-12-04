# Sistema de Portaria da Universidade

Projeto da disciplina **Teoria da Computação e Compiladores** (8º período — UNA).
Controle de entrada e saída de pessoas no campus, feito em Python com Tkinter, e
relacionado com as fases de um compilador (léxica, sintática e semântica).

**Versão atual: 3.6.2** (projeto final, Atividade A3, com todos os desafios extras) — veja [Versões](#versões). Download (instalador ou `.exe` portátil) na página de [Releases](https://github.com/Kauhan33/sistema-portaria/releases).

![Tela Controle de acesso](docs/design/final/v34_controle_claro.png)

O sistema atende, item por item, ao **enunciado da Atividade A3**: login,
cadastro e controle de entrada e saída em telas próprias, mais os **oito
desafios extras** — veículos e placas, prestadores de serviços, ocorrências
e, desde a 3.2, visitantes autorizados, encomendas, funcionários, chaves e a
emissão de autorização de entrada. O mapa de cada item
pedido, com o teste que o comprova, está em
[`docs/ENUNCIADO_A3.md`](docs/ENUNCIADO_A3.md).

Desde a 2.4 o sistema tem também uma **linguagem de comandos** com analisador
léxico, sintático e semântico de verdade — veja
[Linguagem de comandos](#linguagem-de-comandos-compiladores).

## Como executar

Requisitos para usar: **Windows 10 ou 11 de 64 bits**. Não precisa instalar
Python nem nada além do programa.

**Com instalador (recomendado):** baixe o `Instalar_Portaria_<versão>.exe` na
página de [Releases](https://github.com/Kauhan33/sistema-portaria/releases) e
siga o assistente (pede a permissão de administrador do Windows uma vez).

- O programa vai para `C:\Arquivos de Programas\Portaria`, com atalho no Menu
  Iniciar (e na Área de Trabalho, se marcar) e desinstalador em "Aplicativos
  instalados".
- Os dados (banco, backups e log) ficam em **`C:\ProgramData\Portaria`**, uma
  pasta que todos os usuários do Windows daquele computador conseguem gravar
  (a pasta Arquivos de Programas é protegida pelo Windows). **Desinstalar não
  apaga os dados.**

**Sem instalar (portátil):** baixe o `Portaria.exe`, coloque numa pasta onde
você pode gravar (ex.: Documentos ou um pendrive) e abra. O banco, os backups e
o log são criados ao lado do `.exe`.

**Aviso "O Windows protegeu o computador":** aparece porque o programa não tem
assinatura digital (um certificado pago). Clique em **Mais informações →
Executar assim mesmo**. Se o antivírus apagar o arquivo baixado, é um falso
positivo comum em programas gerados com o PyInstaller: restaure o arquivo na
quarentena do antivírus ou use o instalador.

**Pelo código-fonte:** requer o Python 3 instalado (Tkinter já vem na instalação
padrão do Windows). Baixar o código pelo botão "Code" e dar dois cliques no
`.py` não funciona num computador sem Python.

```bash
python portaria_universidade.py
```

### Gerar o executável

```bash
pip install pyinstaller
python build_exe.py
```

Gera `dist/Portaria.exe` (arquivo único, sem janela de console, com o ícone da
cancela). O PyInstaller só é necessário para gerar o `.exe`; o programa continua
usando apenas a biblioteca padrão. O ícone fica em `assets/portaria.ico`
(`assets/gerar_icone.py` refaz o ícone, se o símbolo mudar).

### Gerar o instalador

```bash
winget install JRSoftware.InnoSetup
python build_instalador.py
```

Gera o `.exe` e, em seguida, `dist/Instalar_Portaria_<versão>.exe` com o
**Inno Setup 6** (gratuito), a partir de `instalador/portaria.iss`. A versão
vem de `portaria/__init__.py` (`VERSAO`). O instalador grava, ao lado do
programa, um `instalado.ini` dizendo onde ficam os dados
(`C:\ProgramData\Portaria`); sem esse arquivo (o `.exe` portátil ou o
código-fonte), os dados ficam ao lado do programa — veja `portaria/caminhos.py`.

Os registros ficam no banco SQLite `portaria.db` (módulo `sqlite3`, já incluso
no Python), criado na pasta de dados (instalado: `C:\ProgramData\Portaria`;
portátil ou pelo código: ao lado do programa). Se houver um `registros_portaria.json` da
versão 1 na mesma pasta, ele é importado na primeira execução e renomeado para
`registros_portaria.json.migrado`, que fica como backup.

### Primeiro acesso e login

Na primeira vez o sistema pede para **criar o administrador** (não existe senha
padrão) e mostra, uma única vez, os **8 códigos de recuperação** dele (RN38):
"Imprimir" abre uma página no navegador e só dá para continuar marcando
"Guardei os códigos em lugar seguro". Depois disso abre sempre na tela de
login, que tem a caixa **Mostrar senha** e o botão **Limpar**.

- **Defina sua senha** (RN39): quem o administrador cria, ou cuja senha ele
  redefine, entra com uma senha provisória e escolhe a dele antes de
  qualquer outra tela (diferente da provisória e do login). O banco recusa
  qualquer operação de quem ainda não trocou.
- **Esqueci a senha** (RN38): no login, usuário + um código de recuperação +
  a senha nova. O código é queimado (não vale de novo) e o uso vai para o
  histórico, sem o código; código errado conta no mesmo bloqueio progressivo
  do login. "Gerar novos códigos de recuperação" (menu da conta do
  administrador, com a senha atual) invalida os antigos. Com só 1
  administrador ativo, o Painel mostra "Só existe 1 administrador ativo.
  Crie um segundo."
- **Ausentar** (B4): o cadeado no rodapé da barra lateral, ou **Ctrl+L**,
  cobre a janela com o login ("Guarita travada por Paulo às 14:32"),
  guardando o que estava digitado no Cadastro e a página aberta. A
  mesma senha destrava e devolve tudo; outro usuário entrando é troca de
  turno (o rascunho é descartado). As janelas abertas fecham, como na sessão
  que expira.

| Perfil | Pode |
|---|---|
| Porteiro | Registrar entradas e saídas, corrigir registros com entrada nas últimas 24 horas, buscar no histórico, cadastrar pessoas sem entrada ("Nova pessoa") e editar o cadastro delas, ver as pessoas e os veículos desativados e o Painel, trocar a própria senha. Nas tabelas, na ficha da pessoa e na janela Corrigir, vê o CPF mascarado (`***.982.247-**`); ver a exceção em [Segurança e LGPD](#segurança-e-lgpd) |
| Administrador | Tudo do porteiro, com o CPF completo + corrigir registros de qualquer data + **excluir registros** + **desativar e reativar** pessoas e veículos + **excluir pessoa** sem visitas + **exportar CSV** + página **Usuários** (criar, editar nome e perfil, ativar/desativar, redefinir senha, ver a atividade do sistema) + **autorizar exceções de horário** + **Encerrar o dia** + página **Configurações** (horários de acesso) |

Depois de 5 senhas erradas seguidas o login fica bloqueado por 30 s (o tempo
dobra a cada novo bloqueio, até 15 min). As tentativas ficam no banco: fechar e
abrir o programa não zera o bloqueio (o administrador libera o login ao
redefinir a senha). Senhas erradas no diálogo **Autorização do administrador**
(conferidas também pelo banco, que recalcula o hash: V0) contam à parte, por
computador: depois de 5, só o diálogo fica travado naquela
estação (mesma espera crescente); o login do administrador não é afetado. Sem teclado ou mouse por 10 minutos, a sessão se encerra
sozinha e o sistema volta ao login; uma confirmação que ficou aberta nesse
meio-tempo (ex.: "Excluir registro?") não faz mais nada: aparece "A sessão foi
encerrada. Entre novamente." e o banco também recusa a ação sem um usuário
logado e ativo.

## Testes automatizados

```bash
python -m unittest -v
```

1631 testes (biblioteca padrão `unittest`) cobrindo o **enunciado da
Atividade A3 item por item** (`tests/test_enunciado_a3.py`: as três telas, os
requisitos técnicos e os desafios extras, além de um teste de que usar as telas
não consome os recursos do Windows), os **módulos da 3.2**
(`tests/test_modulos.py`, as regras no banco, e `tests/test_livros.py`, as
telas: chaves, encomendas, autorizações, funcionários, os campos de cada
tipo de acesso, recado de turno, relatório, dados de demonstração,
anonimização, histórico encadeado, tamanho da letra, o olho do campo de
senha, o entregador que só deixa a encomenda pelo Cadastro e a página
Aparência), a **linguagem de
comandos** (uma classe por fase: léxico, gramática LL(1), sintático,
semântico e a execução comparada com o formulário, além do campo, do console
e do modo didático), validações, regras de
negócio, login, senhas, permissões, cadastro de pessoas e preenchimento
automático, saída rápida e desfazer, correção de registros, **desativação de
pessoa e de veículo**, **Nova pessoa, Editar e Excluir pessoa**, os
**vários veículos de uma pessoa** e a migração do banco v11 para o v12, editar
usuário, feriado, evento e a validade de quem pode retirar o veículo, o
desenho da **placa antiga** e o layout do Movimento,
**regras de horário** (cada categoria dentro e fora da janela, ninguém entra
depois de fechar, feriados, eventos, 24 h, lançamento retroativo nos três
casos, tolerância, tempo excedido, saída pendente, autorização do
administrador com e sem senha, encerrar o dia, Configurações, evento que
soma ao dia, saída com o campus fechado, prazo da categoria), **estadia de
veículo** (sair a pé, voltar, sair com o veículo, saída pela placa, veículo
pendente, dois veículos, exclusão que mantém o veículo), **o veículo só sai com o
dono** (senha do administrador, inclusive logado; senha errada; outra pessoa
com o veículo; desfazer, correção, exclusão e importação que não burlam), a
pergunta **"com o veículo ou a pé?"** na entrada, o **tamanho máximo de todos os
campos** (digitação, colagem, validação e banco), a **versão 2.2** (senha do
administrador conferida pelo banco, troca de senha obrigatória, códigos de
recuperação, quem pode retirar o veículo, veículo esquecido, lotação,
"Ausentar", o relatório de exceções e os dois veículos da mesma pessoa, inclusive ataques direto ao banco sem
passar pela tela e a migração de um banco v10 com dados), duas estações ao mesmo
tempo (correção com a linha desatualizada, saídas e Encerrar o dia em
paralelo), histórico de visitas e ordenação na página Pessoas, o
**calendário e o relógio** dos campos de data, o **modo noturno** (contraste
WCAG AA de todos os pares de cor dos dois temas e das 18 combinações de
cor da página Aparência, tema de cada usuário,
"Seguir o Windows" com o registro simulado, troca sem fechar o programa
mantendo sessão, página e formulário), banco de dados, histórico,
migrações, busca, backup, exportação, Painel e a própria tela (preenche campos
e clica nos botões com a janela oculta), inclusive a sessão que expira com uma
confirmação ou a autorização aberta e o tamanho de um notebook 1366×768 a 125%.
Um teste a mais confere a migração numa **cópia** de um banco real da versão 7
(só roda com `PORTARIA_BANCO_V7=<caminho da cópia>`).
Os testes de tela usam um **relógio fixo** (uma quarta-feira às 10:00): o
resultado não depende da hora em que eles rodam.

**Casos de teste documentados** (os da seção "Testes" do documento Word):

```bash
python -m tests.relatorio [pasta de saída] [--sem-suite]
```

Roda os testes automáticos ligados a cada caso (CT-01 a CT-146, positivos e
negativos, cada um com o RF/RN, a entrada, o resultado esperado e o teste
que o comprova; os casos da linguagem ficam na seção **"Linguagem de comandos"**,
com a fase do analisador, os CT-90 a CT-107 são os do enunciado do A3, os
CT-110 a CT-113, os do visual da 3.1, os CT-114 a CT-131, os da 3.2, e os seguintes, os da 3.3 em diante), marca **PASSOU** ou **FALHOU** e grava
`relatorio_testes.html`, `.csv` e `.json` (com a matriz de rastreabilidade
requisito × caso e o resultado da suíte completa `python -m unittest`, como
evidência) numa pasta temporária ou na pasta pedida — nunca dentro do
repositório. `--sem-suite` pula a suíte completa (mais rápido).

## Galeria

As telas `v36_*` mostram as novidades da versão atual (3.6); as `v35_*`, as
da 3.5; as `v34_*`, as outras telas, em claro e escuro, no tamanho normal
e num notebook 1366×768 a 125% (`_1366x670`). Dados fictícios (os das páginas da 3.2 são
os próprios **dados de demonstração** do programa).

| | |
|---|---|
| ![Sugestões pelo nome](docs/design/final/v36_cadastro_sugestoes_nome.png) | ![Sugestões pelo CPF](docs/design/final/v36_cadastro_sugestoes_cpf.png) |
| **Sugestões** (3.6) — a partir de 3 letras, até 3 pessoas; quem está na unidade vem marcado | **Pelo CPF** — 3 números já bastam; a escolha preenche o CPF e o nome |
| ![Saída de quem está com a chave](docs/design/final/v36_saida_com_chave.png) | ![Transferir chave](docs/design/final/v36_chave_transferir.png) |
| **Saída com a chave** (3.6) — devolver ou transferir antes de sair | **Transferir** — para outra pessoa que está na unidade, com as sugestões |
| ![Nova encomenda](docs/design/final/v36_encomenda_nova.png) | ![Ficha › Encomendas](docs/design/final/v36_pessoas_encomendas.png) |
| **Nova encomenda** (3.6) — o destinatário é uma pessoa do cadastro | **Ficha › Encomendas** — quem pode retirar, com validade, e o que aguarda retirada |
| ![Retirada da encomenda](docs/design/final/v36_encomenda_retirada.png) | ![CPF que não é do cadastro](docs/design/final/v36_ocorrencia_cpf_nao_cadastrado.png) |
| **Retirada** (3.6) — só quem está na unidade (o destinatário ou um autorizado) | **Ocorrência** — o CPF precisa ser de uma pessoa cadastrada |
| ![Painel › Veículos](docs/design/final/v36_painel1_veiculos_claro.png) | ![Painel › Entregas](docs/design/final/v36_painel2_entregas_escuro.png) |
| **Painel › Veículos** (3.6) — estacionamento, pendentes e saídas com autorizado | **Painel › Entregas** — aguardando, espera média e quem mais recebe |
| ![Painel › Chaves](docs/design/final/v36_painel3_chaves_claro.png) | ![Painel › Ocorrências](docs/design/final/v36_painel4_ocorrencias_escuro.png) |
| **Painel › Chaves** — emprestadas agora e as mais usadas | **Painel › Ocorrências** — abertas, tempo até resolver e por categoria |
| ![Painel › Funcionários](docs/design/final/v36_painel5_funcionarios_claro.png) | ![Painel no notebook](docs/design/final/v36_painel3_chaves_claro_1366x670.png) |
| **Painel › Funcionários** — dentro agora, permanência e por setor | **No notebook** (1366×768 a 125%) — tudo cabe |
| ![Cadastro do entregador](docs/design/final/v35_cadastro_entregador.png) | ![Entregador que vai entrar](docs/design/final/v35_cadastro_entregador_vai_entrar.png) |
| **Entregador** (3.5) — só a entrega: o formulário vira o da encomenda | **Vai entrar na unidade** — o cadastro da pessoa volta |
| ![Aparência](docs/design/final/v35_aparencia.png) | ![Barra lateral vermelha](docs/design/final/v35_aparencia_vermelha.png) |
| **Aparência** (3.5) — barra lateral, botões, tema e letra, cada opção com prévia | **Barra lateral vermelha** |
| ![Barra branca e botões azuis](docs/design/final/v35_cadastro_branca_azul.png) | ![Tema escuro, barra vermelha e botões azuis](docs/design/final/v35_aparencia_escuro_vermelha_azul.png) |
| **Barra branca e botões azuis**, no Cadastro | **Tema escuro** com a barra vermelha e os botões azuis |
| ![Botões brancos](docs/design/final/v35_cadastro_botao_branco.png) | ![Histórico com o veículo](docs/design/final/v35_pessoas_historico_carro.png) |
| **Botões brancos**, com contorno escuro no tema claro | **Pessoas › Visitas** (3.5) — como entrou e saiu; aqui, com o veículo de outra pessoa |
| ![Símbolo na barra lateral](docs/design/final/v35_simbolo_laterais.png) | ![Ícone e logo](docs/design/final/v35_simbolo_icone.png) |
| **Símbolo novo** (3.5) — a cancela suave na barra grafite, vermelha e branca, no claro e no escuro | **Ícone e logo** — o `.ico` de 256 a 16 px e o logo do login |
| ![Login](docs/design/final/v34_login_claro.png) | ![Mostrar senha](docs/design/final/v34_login_olho_aberto_claro.png) |
| **Login** — usuário, senha, logo, Entrar e Limpar | **Mostrar senha** — o olho no campo e o Checkbutton, juntos (3.3) |
| ![Campos vazios](docs/design/final/v34_login_campos_vazios_claro.png) | ![Senha errada](docs/design/final/v34_login_senha_errada_escuro.png) |
| **Campos vazios** são recusados | **Dados incorretos** — a mesma mensagem para usuário ou senha |
| ![Cadastro do aluno](docs/design/final/v34_cadastro_aluno_claro.png) | ![Cadastro do visitante](docs/design/final/v34_cadastro_preenchido_claro.png) |
| **Cadastro do aluno** (3.3) — só os campos comuns | **Cadastro do visitante** — mais o motivo e quem procura |
| ![Cadastro do prestador](docs/design/final/v34_cadastro_prestador_escuro.png) | ![Confirmação](docs/design/final/v34_cadastro_confirmacao_claro.png) |
| **Cadastro do prestador de serviço** — mais a empresa | **Confirmação** — com o código de identificação |
| ![Controle de acesso](docs/design/final/v34_controle_claro.png) | ![Prestadores](docs/design/final/v34_controle_prestadores_claro.png) |
| **Controle de acesso** — pesquisa, filtro, Código, Situação e as ações | **Prestadores de serviços** — o filtro mostra a empresa e o motivo |
| ![Pesquisa](docs/design/final/v34_controle_pesquisa_claro.png) | ![Filtro Dentro](docs/design/final/v34_controle_dentro_escuro.png) |
| **Pesquisa** — no histórico inteiro; achar pelo código também | **Filtro "Dentro"**, no tema escuro |
| ![Ocorrências](docs/design/final/v34_ocorrencias_selecionada_claro.png) | ![Nova ocorrência](docs/design/final/v34_nova_ocorrencia_claro.png) |
| **Ocorrências** — o livro da portaria | **Nova ocorrência** — categoria, descrição, CPF e placa opcionais |
| ![Corrigir](docs/design/final/v34_corrigir_claro.png) | ![Nova pessoa](docs/design/final/v34_nova_pessoa_claro.png) |
| **Corrigir registro** — agora com a empresa e o motivo | **Nova pessoa** — com a empresa |
| ![Cadastro no notebook](docs/design/final/v34_cadastro_preenchido_escuro_1366x670.png) | ![Controle no notebook](docs/design/final/v34_controle_claro_1366x670.png) |
| **Notebook 1366×768**: o Cadastro cabe inteiro (tema escuro) | **Notebook 1366×768**: o Controle de acesso |
| ![Visitante autorizado](docs/design/final/v34_cadastro_autorizado_claro.png) | ![Autorizações](docs/design/final/v34_autorizacoes_claro.png) |
| **Visitante autorizado** (3.2) — o CPF traz a autorização, com o motivo e quem procura | **Autorizações** — criar, emitir para imprimir e cancelar |
| ![Nova autorização](docs/design/final/v34_nova_autorizacao_claro.png) | ![Recado de turno](docs/design/final/v34_controle_dentro_recado_escuro.png) |
| **Nova autorização de entrada** | **Recado de turno** no Controle de acesso, com o filtro Dentro |
| ![Chaves](docs/design/final/v34_chaves_escuro.png) | ![Histórico das chaves](docs/design/final/v34_historico_chaves_claro.png) |
| **Chaves** — entregues e devolvidas | **Histórico das chaves** |
| ![Encomendas](docs/design/final/v34_encomendas_claro.png) | ![Retirar encomenda](docs/design/final/v34_retirar_encomenda_claro.png) |
| **Encomendas** — o que chegou e para quem | **Registrar retirada** — quem levou |
| ![Funcionários](docs/design/final/v34_funcionarios_claro.png) | ![Novo funcionário](docs/design/final/v34_novo_funcionario_escuro.png) |
| **Funcionários** — matrícula, setor, cargo e o ponto de hoje | **Novo funcionário** |
| ![Painel: horário de pico](docs/design/final/v34_painel_pico_escuro.png) | ![Relatório para imprimir](docs/design/final/v34_relatorio_claro.png) |
| **Painel** — entradas por hora, com o pico em destaque | **Relatório para imprimir** |
| ![Dados e privacidade](docs/design/final/v34_config_dados_escuro.png) | ![Letra maior](docs/design/final/v34_letra_maior_claro.png) |
| **Dados e privacidade** — demonstração, histórico protegido e LGPD | **Letra Maior** (página Aparência), para quem prefere ler de longe |

<details>
<summary><b>Telas das versões anteriores</b> (recursos que continuam iguais)</summary>

Nestes prints a antiga página **Entrada e saída** ainda não foi dividida em
Cadastro e Controle de acesso, e a situação ainda diz "No campus" em vez de
"Dentro". Nos anteriores à 2.4 aparece a "Saída rápida", que virou o campo
Comando, e nos anteriores à 2.3, a página Bloqueios.

| | |
|---|---|
| ![Ficha com dois veículos](docs/design/final/v25_ficha_carros_claro.png) | ![Editar com várias placas](docs/design/final/v25_editar_placas_claro.png) |
| **Ficha › Veículo (2.5)** — a linha **Veículo** escolhe de qual veículo se fala | **Editar pessoa** — o campo **Placas**: Enter ou "Adicionar" põe mais uma, o × tira |
| ![Vai entrar com o veículo? com dois veículos](docs/design/final/v25_entrada_dois_carros_claro.png) | ![Veículo desativado na ficha](docs/design/final/v25_ficha_carro_desativado_escuro.png) |
| **"Vai entrar com o veículo?"** — um botão por veículo do cadastro | O veículo **desativado** em vermelho na linha Veículo (tema escuro) |
| ![Pessoas desativadas](docs/design/final/v25_pessoas_desativadas_claro_1366x670.png) | ![Comandos com vários veículos](docs/design/final/v25_comando_placas_escuro.png) |
| A subaba **Pessoas desativadas** (antes "Desativadas") | `cadastrar ... placa A placa B`, `situacao` e `editar ... sem placa` |
| ![Comando com sucesso](docs/design/final/v24_comando_sucesso_claro.png) | ![Realce e Tab](docs/design/final/v24_realce_autocompletar_claro.png) |
| **Campo Comando (2.4)** — a resposta numa linha e o console com as últimas | **Realce e Tab** — cada token com a sua cor; o nome vira o CPF; "15:0" em vermelho |
| ![Erro léxico](docs/design/final/v24_erro_lexico_claro_1366x670.png) | ![Erro sintático](docs/design/final/v24_erro_sintatico_claro_1366x670.png) |
| **[Léxico]** "AB12345" não é uma placa, com o ^ na coluna 13 | **[Sintático]** comando desconhecido — "Você quis dizer entrada?" |
| ![Erro semântico](docs/design/final/v24_erro_semantico_escuro_1366x670.png) | ![Abre o mesmo diálogo](docs/design/final/v24_comando_dialogo_claro_1366x670.png) |
| **[Semântico]** a pessoa já está no campus (RN05), no tema escuro | O comando **abre o mesmo diálogo** do formulário ("Vai entrar com o veículo?") |
| ![Modo didático: tokens](docs/design/final/v24_didatico_tokens_claro_1366x670.png) | ![Modo didático: árvore](docs/design/final/v24_didatico_arvore_claro_1366x670.png) |
| **Modo didático › Tokens** — lexema, token, valor (o caminho do autômato da placa) e coluna | **Modo didático › Árvore** — o nó com erro em vermelho (placa desativada, RN12) |
| ![Modo didático: símbolos](docs/design/final/v24_didatico_simbolos_escuro_1366x670.png) | ![Modo didático: checagens](docs/design/final/v24_didatico_checagens_claro_1366x670.png) |
| **Modo didático › Símbolos** — as linhas da tabela de símbolos consultadas | **Modo didático › Checagens** — na ordem, com a RN; "Parou aqui" |
| ![Porteiro: CPF mascarado](docs/design/final/v24_porteiro_mascarado_claro_1366x670.png) | ![Porteiro no modo didático](docs/design/final/v24_porteiro_didatico_escuro_1366x670.png) |
| **Porteiro** — o Tab escreve o CPF mascarado; console e respostas também | **Porteiro no modo didático** — tabela de símbolos com o CPF mascarado |
| ![Entrada e saída 2.3](docs/design/final/v23_entrada_admin_claro.png) | ![Placa antiga no tema escuro](docs/design/final/v23_entrada_porteiro_escuro.png) |
| **Entrada e saída (2.3)** — o Movimento sobe, com as subabas embaixo do título | **Placa antiga** (NEY-4829) no tema escuro, visão do porteiro |
| ![Pessoas: ativas](docs/design/final/v23_pessoas_ativas_claro.png) | ![Pessoas: desativadas](docs/design/final/v23_pessoas_desativadas_claro.png) |
| **Pessoas › Ativas** — ficha com Editar, Desativar e Excluir | **Pessoas › Pessoas desativadas** — motivo, quando e quem; "(sem cadastro)" |
| ![Veículos desativados](docs/design/final/v23_pessoas_veiculos_desativados_claro.png) | ![Nova pessoa](docs/design/final/v23_nova_pessoa_claro.png) |
| **Pessoas › Veículos desativados** — placas que não entram | **Nova pessoa** — cadastro sem entrada |
| ![Editar usuário](docs/design/final/v23_usuarios_editar_claro.png) | ![Editar feriado](docs/design/final/v23_config_feriados_claro_1366x670.png) |
| **Usuários › Editar** — nome e perfil (RN43) | **Configurações** — editar feriado e evento (RN44) |
| ![Registro cadastrado com sucesso](docs/design/final/v23_entrada_admin_escuro.png) | ![Movimento perto do fechamento](docs/design/final/v23_movimento_admin_claro.png) |
| **Tema escuro** — "Registro cadastrado com sucesso! Entrada de Júlia às 15:20." | **Movimento** — tempo excedido, saída pendente e os avisos do fechamento |
| ![Login](docs/design/final/login.png) | ![Primeiro acesso](docs/design/final/primeiro_acesso.png) |
| **Login** — painel da guarita com relógio | **Primeiro acesso** — cria o administrador (sem senha padrão) |
| ![Pessoa já cadastrada](docs/design/final/cadastro_ok.png) | ![Pessoa desativada](docs/design/final/v23_entrada_desativada_claro.png) |
| **Entrada e saída** — quem já veio tem os dados preenchidos | **Pessoa desativada** — a entrada é recusada |
| ![Visão do porteiro](docs/design/final/cadastro_porteiro.png) | ![Layout compacto](docs/design/final/cadastro_compacto.png) |
| **Visão do porteiro** — CPF mascarado, sem Excluir | **Notebook 1366×768** — layout compacto |
| ![Painel](docs/design/final/v23_painel_claro.png) | ![Exportar CSV](docs/design/final/exportar_csv.png) |
| **Painel** — números do dia e gráficos | **Exportar CSV** — só administrador |
| ![Usuários](docs/design/final/v23_usuarios_claro.png) | ![Corrigir registro](docs/design/final/corrigir.png) |
| **Usuários** — contas e atividade do sistema | **Corrigir registro** — com o histórico do registro |
| ![Saída pendente e aviso de fechamento](docs/design/final/horarios_movimento_admin.png) | ![Autorização do administrador](docs/design/final/horarios_autorizacao_porteiro.png) |
| **Regras de horário** — saída pendente, tempo excedido e "fecha em 20 min" | **Autorização do administrador** — exceção pedida pelo porteiro |
| ![Configurações](docs/design/final/r2_config_categorias.png) | ![Painel](docs/design/final/r2_painel.png) |
| **Configurações** — janela, permanência e tolerância de cada categoria | **Painel** — veículos no estacionamento e tempo excedido |
| ![Calendário](docs/design/final/r2_calendario.png) | ![Relógio](docs/design/final/r2_relogio_horas.png) |
| **Calendário** — clique no campo de data | **Relógio** — horas em dois anéis, depois os minutos |
| ![Saiu com o veículo?](docs/design/final/r2_saiu_com_o_veiculo.png) | ![Veículos no estacionamento](docs/design/final/v23_movimento_veiculos_claro.png) |
| **Saiu com o veículo?** — sair com o veículo ou a pé | **Movimento › Veículos** — os veículos no estacionamento |
| ![Veículo no estacionamento](docs/design/final/r2_carro_no_estacionamento_1366x670.png) | ![Histórico de visitas](docs/design/final/r2_pessoas_historico.png) |
| **De volta, a pé** — o veículo dela continua no estacionamento | **Pessoas** — histórico de visitas na ficha |
| ![Lista ordenada](docs/design/final/r2_pessoas_ordenada.png) | ![Senha no retroativo](docs/design/final/r2_autorizacao_senha_admin.png) |
| **Pessoas** — ordenada pelo cabeçalho (▲ ▼) | **Dia que já fechou** — só com a senha, mesmo para o administrador |
| ![Pendências com veículo](docs/design/final/r2_pendencias_com_veiculo.png) | ![Funcionamento](docs/design/final/r2_config_funcionamento_1366x670.png) |
| **Pendências** — saídas e veículo depois do fechamento | **Configurações** — lançamento retroativo de 3 h (notebook 1366×670) |
| ![Entrada e saída no tema escuro](docs/design/final/escuro_entrada_ficha.png) | ![Painel no tema escuro](docs/design/final/escuro_barra_de_titulo.png) |
| **Modo noturno** — Entrada e saída no tema escuro | **Modo noturno** — Painel, com a barra de título escura |
| ![Login no tema escuro](docs/design/final/escuro_login.png) | ![Menu da conta](docs/design/final/escuro_menu_tema.png) |
| **Modo noturno** — o login segue o tema do Windows | **Menu da conta** — Claro, Escuro ou Seguir o Windows |
| ![Vai levar o veículo?](docs/design/final/v22_vai_levar_o_carro_claro.png) | ![Quem pode retirar](docs/design/final/v23_pessoas_veiculo_claro.png) |
| **Vai levar o veículo?** — quem está na lista leva o veículo sem senha (RN35) | **Pessoas › Veículo** — quem pode retirar o veículo |
| ![Veículo esquecido](docs/design/final/v22_carro_esquecido_claro.png) | ![Exceções](docs/design/final/v23_excecoes_claro.png) |
| **Veículo esquecido** e **Estacionamento 3/50** antes do fechamento (RN36, RN37) | **Usuários › Exceções** — tudo o que passou por cima da regra |
| ![Códigos de recuperação](docs/design/final/v22_codigos_de_recuperacao_claro.png) | ![Esqueci a senha](docs/design/final/v22_login_esqueci_a_senha_claro.png) |
| **Códigos de recuperação** — aparecem uma vez (RN38) | **Esqueci a senha** — com um código de uso único |
| ![Dois veículos: entrada](docs/design/final/v23_dois_carros_entrada_claro.png) | ![Dois veículos: saída](docs/design/final/v23_dois_carros_saida_claro.png) |
| **Dois veículos** — o aviso na entrada com outro veículo (RN40) | **Com qual veículo está saindo?** — uma pergunta só (ABC-1234 é placa antiga) |
| ![Guarita travada](docs/design/final/v22_guarita_travada_escuro.png) | ![Vagas](docs/design/final/v22_config_vagas_claro_1366x670.png) |
| **Ausentar** — guarita travada, o rascunho fica guardado | **Configurações** — vagas e "Bloquear quando lotado" (notebook 1366×670) |
| ![O veículo só sai com o dono](docs/design/final/r5_veiculo_so_sai_com_o_dono_claro.png) | ![Senha do administrador](docs/design/final/r5_senha_do_administrador_claro.png) |
| **O veículo só sai com o dono** — o dono está fora do campus | **Senha do administrador** — libera o veículo, com justificativa (contador 68/200) |
| ![Dono fora do campus](docs/design/final/r5_veiculos_dono_fora_escuro_1366x670.png) | ![Com o veículo ou a pé?](docs/design/final/r5_entrada_de_carro_ou_a_pe_claro.png) |
| **Movimento › Veículos** — "Dono fora do campus" (notebook, tema escuro) | **Com o veículo ou a pé?** — na entrada de quem tem placa cadastrada |

**Antes × depois** (a mesma tela na versão 1 e na 2.0):

| Versão 1 | Versão 2.0 |
|---|---|
| ![Antes](docs/design/antes/2_cadastro.png) | ![Depois](docs/design/final/cadastro_campus.png) |

Todos os prints usam dados fictícios. Mais telas em `docs/design/final/`.

</details>

## Telas e funcionalidades

O visual segue o sistema de design **Guarita** (`docs/design/PROPOSTA_DESIGN.md`),
repaginado na 3.1: o **menu lateral é grafite**, separando a navegação do
trabalho; o conteúdo é claro e calmo; e cada tela tem **um só botão principal**,
no vermelho da UNA (desde a 3.5, cada usuário pode trocar essa cor e a do menu
na página Aparência). As outras ações são discretas (contorno ou só texto), e o
que apaga fica afastado. Verde é dentro, âmbar é atenção, vermelho em texto é
erro. Tudo em Tkinter puro: cartões, placa e gráficos são desenhados no
`Canvas`, os ícones são da fonte Segoe Fluent Icons e o texto fica nítido em
telas com escala de 125% ou 150% (DPI). As três telas do enunciado usam
`tk.Button` e `tk.Checkbutton` de verdade: o fundo arredondado do botão e a
caixa de seleção são imagens geradas pelo próprio programa, sem nenhuma
biblioteca externa.
Num notebook 1366×768 a 125% o Cadastro cabe inteiro e o Controle de acesso
usa linhas mais baixas para mostrar mais visitas. Prints em
`docs/design/final/`.

- **Login**: painel grafite com o logo (uma imagem, `assets/logo_portaria.png`),
  o braço listrado da cancela e o relógio da guarita; à direita, usuário, senha
  (com o **olho** no canto direito do campo, 3.3: mostra e esconde, e vira olho
  cortado), a caixa **Mostrar senha** (ligada ao olho), **Entrar** e **Limpar**. Campos vazios e dados incorretos dão mensagem de erro.
  No primeiro uso, o mesmo layout cria o administrador.
- **Modo noturno**: cada usuário escolhe o tema na página **Aparência** (3.5;
  até a 3.4 era no menu da conta): **Claro**, **Escuro** ou **Do Windows** (lê
  no Windows se os aplicativos estão no modo escuro). A troca acontece na hora, **sem fechar o programa**: a sessão
  continua, a página aberta também, e o que estava digitado no Cadastro
  volta para o lugar (janelas abertas, como Corrigir, são fechadas). A
  escolha fica gravada no usuário e vale nos próximos logins dele; a tela de
  login segue sempre o tema do Windows. O tema escuro ("Guarita à noite") tem
  paleta própria, com contraste WCAG AA conferido por teste, placa Mercosul
  branca (e a antiga, cinza) sem recorte claro nos cantos e barra de título
  escura no Windows 10/11
  (`docs/design/PROPOSTA_DESIGN.md`, seção 10). As caixas de mensagem
  nativas do Windows seguem o tema do próprio Windows.
- **Aparência** (3.5; último item do menu lateral, para todos os perfis, e
  também no menu da conta, "Aparência (cores, tema e letra)"): cada usuário
  deixa o sistema do seu jeito. São quatro escolhas, e cada opção é um cartão
  com uma prévia desenhada: a **barra lateral** (grafite — a de sempre —,
  vermelha ou branca), os **botões principais** (vermelhos — os de sempre —,
  azuis ou brancos), o **tema** (claro, escuro ou do Windows) e o **tamanho da
  letra** (normal, grande ou maior, RF46). Um clique aplica na hora e fica
  gravado no usuário: vale nos próximos logins, em qualquer computador.
  **Restaurar o padrão** volta tudo (grafite, vermelho, tema do Windows e letra
  normal). A tela de login continua com as cores de sempre, porque é da
  estação, não de um usuário. As 18 combinações (2 temas × 3 barras × 3
  botões) passam no contraste WCAG AA. O botão branco ganha contorno escuro no
  tema claro, para não sumir no cartão; com os botões azuis, a caixa marcada e
  o dia escolhido no calendário também ficam azuis.
- **Barra lateral**, em três grupos separados por um fio (3.4): o dia a dia
  (Cadastro, Controle de acesso, Pessoas), os livros da portaria
  (Funcionários, Autorizações, Encomendas, Chaves, Ocorrências) e a gestão
  (Painel e, só para o administrador, Usuários e Configurações) e, por
  último, a **Aparência** (3.5, de todos), com o número de pessoas
  cadastradas. Em tela baixa (notebook 1366×768) os itens ficam um pouco mais
  baixos (30 px em vez de 35), e as doze páginas do administrador cabem. (Até a 2.2 havia a página Bloqueios: na 2.3 ela virou
  a desativação, dentro de Pessoas.) No
  rodapé, quem está logado, o menu da conta (**Trocar minha senha**, **Gerar
  novos códigos de recuperação** para o administrador, **Aparência (cores,
  tema e letra)** — na 3.5 esse item substituiu os seis de tema e de letra —,
  o **Recado para o próximo turno** (3.4) e Sair),
  o **cadeado** ("Ausentar", Ctrl+L) e o botão sair.
- **Cadastro** (tela 2 do enunciado; **Enter** ou **Cadastrar** registra a
  entrada), em dois blocos, na ordem em que o porteiro pergunta. **Pessoa**:
  CPF, nome, telefone e tipo de acesso. **Visita**: **data** (com o
  calendário), **horário** (com o relógio), placa (opcional) e saída
  (opcional, para lançamento retroativo). **Só aparecem os campos que o tipo de
  acesso usa** (RN48, desde a 3.3):

  | Tipo de acesso | Campos a mais |
  |---|---|
  | Aluno, Professor, Funcionário | nenhum |
  | Visitante, Entregador (o que vai entrar, 3.5) | **motivo da visita** (obrigatório) e **Quem procura** (opcional) |
  | Prestador de serviço | **empresa** (obrigatória), motivo e Quem procura |

  O motivo é um `tk.Text`, com contador de até 200 caracteres. Trocar o tipo
  esconde ou mostra os campos na hora; o que foi digitado volta se o tipo
  voltar, e o campo escondido não vai para o banco. Quem tem uma
  **autorização de entrada** válida hoje já vem com o nome, a empresa, o motivo
  e quem procura, e a faixa verde diz quem autorizou. O Tab segue essa ordem e
  pula o que está escondido. Os obrigatórios têm `*`. **Limpar** esvazia o formulário;
  **Cancelar** descarta e vai ao Controle de acesso. A confirmação aparece na
  faixa verde, com o **código de identificação** ("Código 007", RN48). Quem já
  veio traz a empresa do cadastro e o motivo da última visita (se o tipo dele
  usa), para conferir ou trocar.

  **Entregador** (3.5): quase sempre ele só deixa a entrega. Com esse tipo, o
  formulário vira o da **encomenda** — **destinatário**, **remetente**,
  **bloco ou setor** (opcional) e **descrição** — e o botão vira **Registrar
  encomenda**: ela vai para o livro de Encomendas, aguardando retirada, sem
  cadastrar a pessoa. Se ele precisar entrar na unidade, o porteiro marca
  **Vai entrar na unidade** e o cadastro normal volta (CPF, nome, telefone,
  motivo e quem procura). Quem chega pelo CPF, pela ficha de Pessoas ou por
  uma autorização já vem com a marca ligada.
- **Controle de acesso** (tela 3 do enunciado; é onde fica o campo **Comando**):
  a **pesquisa** (nome, CPF, telefone, placa, tipo, empresa ou código), o **filtro**
  (Todos, Dentro, Saiu ou um tipo de acesso), a tabela (Situação "Dentro" ou
  "Saiu", Código, Nome, CPF, Placa, Tipo de acesso, Entrada e Saída) e, no pé,
  **Registrar entrada** (na pessoa selecionada, com o horário de agora),
  **Registrar saída**, **Corrigir**, **Excluir** (administrador), **Atualizar**
  (relê o banco, inclusive o que outra estação gravou) e **Voltar** (ao
  Cadastro). Desde a 3.4 os botões seguem a linha escolhida: para quem está
  dentro, "Registrar entrada" fica apagado; para quem já saiu, "Registrar
  saída"; com várias linhas, "Corrigir". Sem nada escolhido, o clique explica
  o que fazer. Filtrando por **Prestador de serviço**, a
  tabela mostra a empresa e o motivo no lugar da placa e do tipo.
- **Funcionários** (desafio extra, RF38): quem é do tipo Funcionário, com a
  **matrícula** (não se repete), o setor, o cargo e o **ponto de hoje**
  (entrada, saída e se está dentro). **Novo funcionário** cadastra a pessoa;
  **Registrar entrada** registra direto, com o horário de agora (3.4: o
  funcionário não informa motivo nem empresa, então não precisa passar pelo
  Cadastro).
- **Autorizações** (desafios extras "visitantes autorizados" e "emissão de
  autorização de entrada", RF39): um setor avisa quem vai receber — CPF, nome,
  **tipo de acesso** (visitante, entregador ou prestador de serviço; a
  **empresa** aparece só para o prestador, 3.4), motivo, quem autoriza e a
  validade (até 90 dias). Na chegada, o Cadastro reconhece o CPF e já vem com o
  tipo e os campos dele. **Emitir autorização** abre no navegador uma página
  pronta para imprimir ou salvar em PDF; **Cancelar** vale só para as que ainda
  não venceram. Cada entrada conta como uso, e tudo fica no histórico. A
  autorização não passa por cima da desativação (RN12). Desde a 3.6, um CPF
  tem no máximo uma autorização em vigor (válida ou futura).
- **Encomendas** (desafio extra, RF40): o que chegou (destinatário, bloco ou
  setor, remetente e descrição; a coluna se chama **Bloco** desde a 3.5), com
  as que aguardam retirada primeiro; **Registrar retirada** guarda quem levou;
  só o administrador exclui. Desde a 3.5 o porteiro também registra a
  encomenda pelo **Cadastro**, com o tipo Entregador. Desde a 3.6 o
  destinatário é uma pessoa do cadastro (escolhida nas sugestões) e a
  retirada é feita por quem está na unidade: o destinatário ou alguém da
  lista dele de quem pode retirar as encomendas (Pessoas › ficha ›
  Encomendas).
- **Chaves** (desafio extra, RF41): o administrador cadastra as chaves da
  portaria; qualquer usuário **entrega** a uma pessoa do cadastro que está
  na unidade (3.6: CPF e nome obrigatórios, um puxa o outro),
  **transfere** para outra pessoa que está na unidade (3.6) e **registra a
  devolução**. A mesma chave não sai duas vezes — o próprio banco trava — e
  **Ver histórico** mostra as entregas e as transferências. Quem vai sair
  com uma chave devolve ou transfere antes (a saída pergunta; 3.6).
- **Ocorrências** (desafio extra, RN49): o livro da portaria. O botão **Recado
  de turno** (RF42) deixa um aviso para quem assume: ele aparece numa faixa do
  Controle de acesso até alguém marcar como lido. **Nova ocorrência**
  com categoria, descrição (`tk.Text`, de 5 a 500 caracteres) e, se houver, CPF e
  placa; a lista com pesquisa, filtro por categoria e **Só abertas**; **Marcar
  como resolvida** (qualquer usuário) e **Excluir** (administrador). Tudo fica no
  histórico, e CPF digitado na descrição vai mascarado.
- **Cadastro e Controle de acesso, em detalhe:**
  - ao completar o CPF, a faixa de situação diz se a pessoa é nova, já
    cadastrada (nome, celular, placa e tipo se preenchem sozinhos, só nos campos
    vazios), está no campus (com o atalho "Registrar saída") ou está
    **desativada** (a entrada será recusada; atalho "Ver desativação", que
    abre Pessoas › Pessoas desativadas);
  - à direita, a **placa desenhada** acompanha a digitação — Mercosul
    (branca, faixa azul "BRASIL") ou **antiga** (cinza, moldura escura,
    NEY-4829) — e fica vermelha se o veículo estiver desativado; embaixo, o
    histórico da pessoa (visitas, última vinda, tipo);
  - o campo **Entrada** acompanha o relógio enquanto ninguém mexe nele, e o
    registro usa o "agora" exato do clique; editado, vale o que foi digitado;
  - clicar num campo de data (ou no ícone dele) abre o **calendário** e depois
    o **relógio** (horas em dois anéis, 00–11 e 12–23; minutos de 5 em 5 com
    ajuste fino), desenhados no estilo Guarita. Digitar continua valendo; Esc
    fecha. Campos só de data (feriados, eventos, exportar) abrem só o
    calendário; os só de hora (Configurações), só o relógio;
  - campo **Comando** no topo (atalhos **F2** e **Ctrl+K**, no lugar da
    antiga Saída rápida): aceita a [linguagem de
    comandos](#linguagem-de-comandos-compiladores) e, como antes, **só o CPF
    ou só a placa** + Enter dão a saída. Pela placa sai o veículo: se o dono
    (o responsável) está no campus, a pergunta se ele saiu junto (sai os
    dois, sem senha); placa de veículo que não está no estacionamento é
    recusada, nunca dá a saída da pessoa;
  - cartão **Movimento**, no Controle de acesso: o título numa linha
    própria (com o status ao lado: "6 entradas hoje · 5 no campus"), as
    subabas **Pessoas | Veículos** embaixo, à esquerda, a pesquisa e o filtro
    à direita, e os botões no pé. Em Pessoas: as
    entradas e saídas de hoje e todo mundo que ainda está no campus; com texto
    na busca, procura no **histórico inteiro** (nome, CPF, celular, placa ou
    tipo; o porteiro acha um CPF só pelos 11 dígitos, porque ele vê o CPF
    mascarado). A busca espera uma pausa de 300 ms na digitação. A situação
    de cada visita: dentro, saiu, **Tempo excedido**
    (âmbar) ou **Saída pendente** (vermelho, em destaque), recalculada a cada
    30 s junto com as faixas. Duplo clique ou "Registrar saída" dão a saída
    (aceita várias linhas); o aviso com **Desfazer** fica 10 segundos ao
    lado do título. Em Veículos: placa, responsável, desde quando, situação (**No
    estacionamento**, **Dono fora do campus** ou **Veículo pendente**) e se
    o responsável está no campus ou fora;
  - **veículo com estadia própria**: quem entra com placa abre a estadia do
    veículo; a mesma placa não entra de novo enquanto ele estiver lá. Na saída
    de quem tem veículo no estacionamento, a pergunta **"Saiu com o veículo
    ABC-1234?"** — *Saiu com o veículo* ou *Saiu a pé — o veículo fica*. Quem volta
    vê a faixa **"O veículo ABC-1234 está no estacionamento desde 08:00"**
    (ele é o dono e pode sair com o veículo) e entra a pé; na próxima saída, a
    pergunta de novo;
  - **dois veículos da mesma pessoa** (RN40): quem já tem veículo no
    estacionamento e entra com outro vê **"Carla já tem o BRA2E19 no
    estacionamento desde 08:20"** — *Entrar — ficam os dois*, *O BRA2E19 já
    saiu* (corrige o esquecimento da guarita com a senha do administrador)
    ou Cancelar; até 2 veículos por pessoa, o terceiro só com a senha. Na
    saída, uma pergunta só: **"Com qual veículo Carla está saindo?"**, com um
    botão por placa (e o horário de entrada) e *A pé — os veículos ficam*; sai
    um veículo com a pessoa e o outro segue as regras do veículo que fica;
  - **o veículo só sai com o dono** (RN32): sem o dono — ele está fora do
    campus, fica no campus ("Só o veículo saiu") ou é outra pessoa que sai com
    o veículo — aparece **"O veículo só sai com o dono"** (com o nome e o CPF
    do dono, mascarado para o porteiro) e, se o porteiro chamar um
    administrador, o diálogo pede a **senha** dele e a justificativa (o
    administrador logado também redigita a própria senha). Fica no histórico
    como **"Veículo saiu sem o dono"**. O banco confere de novo: nenhum
    caminho (saída, placa, correção, exclusão, desfazer, importação,
    Encerrar o dia) tira um veículo sem o dono sem essa autorização;
  - **quem pode retirar o veículo** (RN35): quem está na lista da placa de
    um veículo no estacionamento, no campus a pé e não desativado, ouve na saída
    (pelo CPF, pelo Movimento ou pela placa do veículo) **"Vai levar o veículo
    BRA2E19 de Carla?"** — *Sim, leva o veículo* (sai sem senha, "Veículo saiu
    com autorizado" no histórico) ou *Não*. O Desfazer devolve a pessoa e o
    veículo. A lista Veículos tem a coluna **Pode retirar**;
  - **lotação** (RN37): com vagas definidas em Configurações, o cabeçalho
    mostra **"Estacionamento 47/50"**; a entrada de veículo com ele lotado
    avisa e pede confirmação ou, com "Bloquear quando lotado", a senha do
    administrador;
  - **com o veículo ou a pé?** (RN34): na entrada de quem tem placa cadastrada (o
    CPF preenche a placa e ninguém mexe nela), a pergunta **"Fulano vai
    entrar com o veículo?"** com a placa desenhada — *Com o veículo — ABC-1234* (abre a
    estadia), *A pé* (sem placa) ou *Com outro veículo* (volta ao campo Placa).
    O Enter escolhe *Com o veículo* se a última visita foi com veículo, senão *A pé*.
    Quem tem **mais de um veículo** (RN47) vê um botão *Com o veículo* para cada
    placa do cadastro (os que já estão no estacionamento não aparecem), e o
    campo Placa avisa "2 veículos no cadastro". Vir com um veículo que não estava
    no cadastro guarda a placa nele.
    Não pergunta se a placa foi digitada ou apagada à mão, se o veículo já está
    no estacionamento ou se a pessoa não tem placa cadastrada. Vale também
    para quem vem da página Pessoas ("Registrar entrada");
  - **tamanho máximo** em todos os campos (RN33): a digitação para no
    máximo e a colagem corta no máximo (nome 80, login 20, senha 64,
    justificativa e motivo 200 com o contador "123/200", descrição 80,
    buscas 60, linha de comando 200, data e hora 16, data 10, hora 5, CPF
    e celular 11, placa 7). A validação e o banco recusam o que passar;
  - faixas no topo, só quando importam: **saídas pendentes** e **veículos
    pendentes** depois do fechamento (o administrador tem o atalho **Encerrar
    o dia**) e, nos últimos 30 minutos antes de fechar, **"Campus fecha às
    23:00 (em 20 min) · 5 no campus"** (sem caixa de diálogo, não atrapalha o
    uso) e, na mesma janela, **"2 veículos com o dono fora do campus —
    fechamento às 23:00"** com o link "Ver veículos" (RN36);
  - "Corrigir" abre a janela **Corrigir registro** (mesmas validações do
    cadastro; o histórico guarda o que mudou e quem mudou). Se outra estação
    mudou a visita enquanto a janela estava aberta (ex.: deu a saída), a
    correção é recusada sem gravar nada. "Excluir" só aparece para o
    administrador (RN02); o veículo que a visita trouxe e que ainda está no
    estacionamento **continua lá** (a confirmação avisa; ele sai pela placa).
- **Pessoas**, com três subabas:
  - **Ativas**: lista com busca e situação (no campus, fora), **ordenada
    pela coluna clicada** no cabeçalho (1º clique crescente, 2º decrescente,
    com ▲ ou ▼; datas e números na ordem certa; abre ordenada pela situação
    e depois pelo nome);
  - **Pessoas desativadas**: as pessoas (CPFs) que não entram, com o motivo, quando
    e quem desativou — também o CPF desativado que nunca foi cadastrado,
    como "(sem cadastro)"; **Mostrar reativadas** traz as que já voltaram;
  - **Veículos desativados**: as placas que não entram, com o dono, o
    motivo, quando e quem desativou.
  Só o **administrador** desativa (com motivo de 5 a 200 caracteres: pela
  lista, "Desativar CPF" / "Desativar placa", ou pela ficha) e **reativa**;
  o porteiro vê as listas (CPF mascarado). Reativar não apaga: guarda quem
  reativou e quando. **Nova pessoa** (no cabeçalho) cadastra CPF, nome,
  celular, **placas** (opcionais, até 5: Enter ou "Adicionar" põe mais uma
  e o × tira; a 1ª é a principal) e tipo **sem registrar entrada**, com a mesma
  validação da entrada; CPF já cadastrado é recusado e abre a ficha; CPF
  desativado avisa. A **ficha** da pessoa escolhida mostra nome, CPF,
  celular e tipo, a placa, as visitas e a situação (na lista, a coluna
  Placa mostra a principal e quantas mais: "ABC1D23 +1"); no pé, **Registrar
  entrada** (abre o Cadastro já preenchido), **Editar** (o mesmo
  diálogo da Nova pessoa, com o CPF fixo) e, para o administrador,
  **Desativar** / Reativar e **Excluir** (só quem nunca teve visita; com
  histórico, o botão explica que é preciso desativar); e duas seções —
  **Visitas** (o histórico dela, da mais recente para a mais antiga:
  entrada, saída, duração, tipo e situação, com o nome e o celular da
  época quando eram outros; desde a 3.5, também **como entrou e saiu**:
  "Entrou com o veículo (BRA2E19) · saiu com o veículo", "Entrou com o veículo (BRA2E19) ·
  saiu a pé, o veículo ficou no estacionamento", "Entrou a pé · saiu a pé" ou,
  para quem levou o veículo de outra pessoa (RN35), "Entrou a pé · saiu com o
  veículo RIO3F45, de Carla Souza") e **Veículo** ("Quem pode retirar" o veículo da
  placa dela, com validade opcional; Adicionar e Validade — o porteiro só
  com o dono no campus — e Remover; e, para o administrador, "Desativar
  placa"). Quem tem mais de um veículo (RN47) tem a linha **Veículo**, um botão
  por placa: a placa desenhada, a lista de quem pode retirar e o Desativar
  placa passam a falar do veículo escolhido (o desativado fica em vermelho).
  Desde a 3.6, a seção **Encomendas**: "Quem pode retirar as encomendas"
  da pessoa (como a do veículo, com validade; o porteiro só cadastra com a
  pessoa na unidade) e as encomendas dela que aguardam retirada.
- **Painel**: no campus agora, entradas de hoje, permanência média,
  **veículos no estacionamento** (com os pendentes, ou o total de visitas com
  veículo, logo abaixo) e **tempo excedido** (com as saídas pendentes logo
  abaixo); gráficos de pessoas por tipo e das **entradas por dia ou por hora**
  (o **horário de pico** em destaque), nos últimos **7 ou 30 dias** (RF44). O
  administrador **exporta para CSV** (Excel) os registros de um período e emite
  o **Relatório para imprimir** (RF43): o resumo e as visitas do período numa
  página que o navegador imprime ou salva em PDF.
  Desde a 3.6, o Painel tem **abas**: **Visão geral** (o que está acima),
  **Veículos** (no estacionamento, entradas e saídas de hoje, pendentes, o
  veículo há mais tempo, saídas com autorizado; veículos por tipo e entradas
  por dia ou por hora), **Entregas** (aguardando, recebidas e retiradas
  hoje, espera média; quem mais recebe e encomendas por dia), **Chaves**
  (emprestadas agora, empréstimos e devoluções de hoje, a que está fora há
  mais tempo, tempo médio fora; as mais usadas e empréstimos por dia),
  **Ocorrências** (abertas, de hoje, no período, tempo médio até resolver,
  a mais antiga aberta; por categoria e por dia) e **Funcionários** (dentro
  agora, vieram hoje, permanência média, cadastrados; por setor e presença
  por dia). Cada aba tem 7 ou 30 dias; nenhuma mostra CPF.
- **Usuários** (administrador): **Contas** (criar em diálogo, **editar** o
  nome e o perfil, ativar/desativar, redefinir senha) com a atividade do sistema e filtro, e
  **Exceções** (V4): tudo o que passou por cima de uma regra no período —
  horário, retroativo, mais de 24 h, veículo sem o dono, veículo com
  autorizado, lotação com senha, veículo que já tinha saído, terceiro veículo,
  saídas automáticas e código de recuperação
  usado — com os filtros período, tipo e quem autorizou, a pessoa com o CPF
  mascarado e **Exportar CSV** (registrado no histórico).
- **CRUD em todas as abas**: a matriz de cada página × Criar, Ler,
  Atualizar e Excluir (como, quem pode e o botão) está em `docs/CRUD.md`. O
  Painel é só leitura (é um relatório) e as Exceções são leitura e
  exportação (auditoria não se edita).
- **Configurações › Dados e privacidade** (administrador): **dados de
  demonstração** (RF45: pessoas, visitas, chaves, encomendas, autorizações e
  ocorrências fictícias, para apresentar ou treinar; repetir não duplica),
  **Conferir** o histórico (RN56) e a **privacidade**: anonimizar uma pessoa
  pelo CPF, com justificativa, e anonimizar quem passou do **prazo de guarda**
  (RF47, RN55).
- **Configurações** (administrador): os horários de acesso, em três seções —
  **Funcionamento** (abre e fecha de cada dia da semana, minutos do aviso
  antes de fechar, o limite do lançamento retroativo, 3 h, e as **vagas do
  estacionamento** com "Bloquear quando lotado"), **Categorias**
  (janela de entrada, permanência máxima e **tolerância** depois do
  fechamento de cada tipo de acesso) e **Feriados e eventos**
  (adicionar, **editar** e remover). Tudo é validado (hh:mm válido, fechamento depois da
  abertura, números nos limites) e cada mudança fica no histórico. O erro ou o
  "Salvo" aparece junto do botão, no lugar da nota de ajuda (visível também
  no notebook 1366×670).

### Regras de horário de acesso

Padrão do campus (tudo editável em Configurações): **segunda a sexta 06:30–23:00,
sábado 07:00–14:00, domingo fechado**. Um **feriado** fecha o campus no dia. Um
**evento** **soma** uma janela ao dia: num sábado normal 07:00–14:00 com
formatura 18:00–23:00, o campus abre nas duas janelas; num domingo ou feriado o
evento é a única janela. O fechamento do dia (saída pendente, Encerrar o dia,
"até fechar") é o fim da última janela.

| Categoria | Pode entrar | Permanência máxima | Tolerância depois de fechar |
|---|---|---|---|
| Aluno | no funcionamento, até 30 min antes de fechar | até o fechamento | — |
| Professor | de 30 min antes de abrir até o fechamento | até o fechamento | 30 min |
| Funcionário | de 1 h antes de abrir até o fechamento | 12 h | 30 min |
| Visitante | 08:00–18:00, só dentro de uma janela aberta | 4 h | — |
| Entregador | 07:00–17:00, só dentro de uma janela aberta | 1 h | — |
| Prestador de serviço | 07:00–19:00, só dentro de uma janela aberta | 10 h | — |

Aluno, professor e funcionário entram em cada janela do dia (no sábado com
formatura: de manhã e à noite). As janelas fixas valem só com o campus aberto:
um visitante às 08:00 num domingo com evento 18:00–23:00 é exceção.

- **Ninguém entra depois do fechamento** sem autorização: toda janela termina,
  no máximo, no fechamento do dia (um visitante às 16:00 de sábado, com o
  campus fechando às 14:00, é exceção). Em Configurações, "Até" só aceita 0
  ou negativo.
- **Exceções** (pedem a autorização do administrador): entrada com o campus
  fechado ou fora da janela da categoria, **lançamento retroativo** antigo e
  qualquer visita com mais de **24 h**. Vale ao registrar a entrada, dar a
  saída (botão, duplo clique ou campo Comando) e corrigir um registro (só o que
  mudou é conferido de novo).
- **Lançamento retroativo** (data/hora de entrada ou de saída no passado, no
  cadastro e na correção): (a) até **3 h** atrás, num horário em que a
  categoria podia estar no campus e antes do prazo do dia — normal; (b) mais
  de 3 h, ou uma **saída num horário com o campus fechado** (madrugada,
  domingo sem evento, entre duas janelas), mesmo recente — exceção com
  autorização; (c) depois do **prazo da categoria** naquele dia (fechamento +
  tolerância: 23:10 lançando 22:00 de um aluno, ou lançando ontem) — só com a
  **senha** de um administrador, inclusive quando o próprio administrador está
  logado (ele redigita a senha). A saída real às 23:00 de uma funcionária
  (tolerância até 23:30), lançada às 23:10, é normal. Até 5 min no passado
  ainda conta como "agora"; os segundos do relógio não contam. O limite de
  3 h muda em Configurações.
- **Autorização do administrador**: um diálogo lista as regras violadas e pede
  a **justificativa** (obrigatória). Com o porteiro logado, um administrador
  digita o login e a senha dele (senha oculta; errar conta num contador da
  estação, que trava só o diálogo, nunca o login do administrador). Com o administrador logado, basta confirmar com a justificativa
  (menos no caso (c), em que a senha é obrigatória). O
  histórico grava a **"Exceção autorizada"** com quem autorizou, quem operava,
  as regras e o porquê, ligada à visita. Se a sessão expirar com o diálogo
  aberto, nada é gravado. O banco confere de novo: visita acima de 24 h sem a
  autorização de um administrador ativo é recusada.
- **Tempo excedido**: visita aberta acima da permanência máxima da categoria
  (âmbar no Movimento e um número no Painel). É só um alerta.
- **Saída pendente**: a visita aberta vira pendente no **fechamento do dia da
  entrada** (23:00 de segunda a sexta, ou o fim do evento), para todas as
  categorias; só professor e funcionário têm a **tolerância** de 30 min
  (configurável por categoria). Quem entrou depois desse prazo (só com
  autorização) já nasce pendente: o dia dela acabou. É calculada com o
  relógio, não depende de o programa estar aberto às 23:00.
- **Encerrar o dia** (administrador): dá a saída de todas as pendentes, de uma
  vez, no prazo de cada uma (fechamento + tolerância), depois de confirmar;
  cada uma fica no histórico como "Saída automática (encerramento)". Os
  **veículos não saem** com o Encerrar o dia: o veículo está fisicamente lá.
- **Veículo pendente**: o veículo ainda no estacionamento depois do prazo do
  responsável (fechamento + tolerância da categoria dele) aparece na faixa de
  pendências e na lista de veículos; sai só pela placa (saída rápida ou
  lista de veículos). Toda saída de veículo fica no histórico.

Regras e segurança:

- Validações no padrão brasileiro: CPF com dígitos verificadores, celular com
  DDD válido e 9, placa antiga (ABC1234) ou Mercosul (ABC1D23); nome completo só
  com letras. CPF, celular e placa só aceitam o que cabe no formato, em todas as
  telas.
- Entrada e saída não podem estar no futuro nem antes de 2000 ("Confira o
  ano"); hora com um dígito ("9:5") vira "09:05"; a saída não pode ser
  anterior à entrada; o mesmo CPF não pode estar no campus duas vezes ao mesmo tempo
  (conferido com todas as visitas daquele CPF no banco).
- O banco também barra CPF incompleto, saída anterior à entrada e duas visitas
  abertas do mesmo CPF; cada operação é uma transação. Duas estações ao mesmo
  tempo: a saída e o Encerrar o dia só gravam a visita ainda aberta, e a
  correção só grava se a visita estiver como a janela a leu.
- O `registros_portaria.json` da versão 1 é importado com as mesmas regras do
  cadastro: o que não passa é ignorado, com os motivos no aviso, e a
  importação fica no histórico.
- A versão do banco fica também na tabela `meta` (banco v12): se um programa
  antigo abrir o banco e rebaixar a versão, o programa novo atualiza de novo
  (com backup) e avisa o administrador; um banco de versão mais nova é
  recusado. O programa antigo já distribuído (versões 5 e 6) não confere a
  versão e não há como protegê-lo: não use versões antigas no mesmo banco.
- Senha guardada só como hash PBKDF2-SHA256 com sal (RNF02); histórico de ações
  com CPFs mascarados. Os códigos de recuperação também ficam só como hash.
- O banco confere sozinho a senha do administrador nas exceções (V0): recalcula
  o hash, conta as senhas erradas da estação e ignora uma marca "com senha"
  vinda de fora; a autorização de outro usuário sem a senha dele é recusada.
- Ao abrir, o programa faz o **backup do dia** (pasta `backups`, guarda os 30
  mais recentes). Avisos da atualização do banco ou de backup que falhou
  aparecem ao administrador. Erros técnicos vão para `portaria.log`; o usuário
  vê só uma mensagem simples.

## Linguagem de comandos (Compiladores)

A 2.4 transformou a relação com Compiladores em funcionalidade: o campo
**Comando** (F2 ou Ctrl+K, no Controle de acesso) entende uma pequena
linguagem, analisada pelas fases de um compilador, em `portaria/linguagem/`.
A gramática (EBNF, aprovada pelo aluno) está em
[`docs/GRAMATICA_DA_LINGUAGEM.md`](docs/GRAMATICA_DA_LINGUAGEM.md); um teste
confere que ela é a mesma do código e que é **LL(1)**.

```
entrada 529.982.247-25 aluno placa ABC1D23
saida 52998224725 sem veiculo
ABC1D23                                         (só a placa = saída do veículo)
cadastrar 111.444.777-35 visitante nome "Bruno Almeida" cel 31987651234 empresa "Alfa Ltda"
entrada 390.533.447-05 professor nome "Carla Nogueira" cel 31987654321 empresa "UNA" motivo "Aula"
desativar placa ABC1D23 motivo "furto no estacionamento"
buscar maria visitante semana
```

| Comando | Exemplo | Faz | Quem |
|---|---|---|---|
| `entrada` | `entrada 529.982.247-25 aluno placa ABC1D23` | Registra a entrada | todos |
| `saida` | `saida 52998224725` · `saida placa ABC1D23` · `saida 52998224725 sem veiculo` | Saída da pessoa ou do veículo (`placa X`: com qual veículo; `as 14:05`: horário de hoje que já passou) | todos |
| *(implícito)* | `52998224725` · `ABC1D23` | Só o CPF ou só a placa = `saida` (a antiga Saída rápida) | todos |
| `cadastrar` | `cadastrar 111.444.777-35 visitante nome "Bruno Almeida" cel 31987651234 empresa "Alfa Ltda" [placa ABC1D23 placa NEY4829]` | Nova pessoa, sem entrada (RN41); um `placa` por veículo (RN47) | todos |
| `editar` | `editar 11144477735 cel 31999990000 tipo professor` · `editar 11144477735 placa NEY4829 sem placa ABC1D23` | Muda nome, celular ou tipo; `placa X` inclui um veículo e `sem placa X` tira (RN47) | todos |
| `excluir` | `excluir 11144477735` | Exclui quem nunca teve visita (RN42) | admin |
| `desativar` | `desativar 11144477735 motivo "agressão ao porteiro"` | Pessoa ou veículo não entra (RN12) | admin |
| `reativar` | `reativar placa ABC1D23` | Encerra a desativação | admin |
| `situacao` | `situacao 52998224725` | Dentro ou fora, desde quando, veículo, desativado | todos |
| `dentro` | `dentro visitante` | Quem está no campus agora | todos |
| `buscar` | `buscar ABC1D23 de 01/10/2026 ate 15/10/2026` | Procura no histórico (tipo e período opcionais) | todos |
| `pendentes` | `pendentes` | Saídas pendentes, tempo excedido, veículo com o dono fora | todos |
| `ajuda` | `ajuda entrada` | Mostra a regra da gramática e os exemplos | todos |

Maiúsculas e acentos tanto faz (`SAÍDA`, `situação`, `até`) e os tipos
aceitam o plural (`visitantes`).

- **Léxico** (`lexico.py`): tokens COMANDO, PALAVRA_CHAVE, TIPO, PERIODO,
  CPF, NUMERO, PLACA (um **autômato finito** reconhece a placa antiga e a
  Mercosul), DATA, HORA, TEXTO, PALAVRA e FIM, cada um com a coluna. O
  campo pinta cada token a cada tecla; o erro fica vermelho e sublinhado.
- **Sintático** (`sintatico.py`): descida recursiva, um método por regra;
  a saída é uma árvore de `dataclasses`. Comando desconhecido recebe o
  "Você quis dizer…?" e o **Tab** corrige.
- **Semântico** (`simbolos.py`, `semantico.py`): a tabela de símbolos
  consulta pessoas, veículos, desativações, o usuário logado e os horários
  do dia; as checagens rodam na ordem, cada uma com a RN, e param no
  primeiro erro. Tipo diferente do cadastro é um **aviso** (pergunta antes).
- **Execução** (`executor.py`): o comando é **só outra porta** (RN46). Ele
  monta o mesmo registro do formulário e passa pelas mesmas funções e pelo
  mesmo `Banco`; quando falta o que o formulário perguntaria ("Vai entrar de
  veículo?", "Com qual veículo está saindo?", a senha do administrador), abre o
  **mesmo diálogo**. Um teste compara o banco do comando com o do
  formulário.
- **Erros por fase**, no console (recolhível, com as últimas respostas):

```
› saida placa AB12345
              ^^^^^^^
[Léxico] coluna 13: "AB12345" não é uma placa.
Dica: Formatos ABC1234 (antiga) ou ABC1D23 (Mercosul).
```

- **Modo didático** (atalho **Ctrl+Shift+D**, listado em Configurações ›
  Atalhos; desde a 2.5.3 não há botão na tela, porque o modo é da
  apresentação e não da guarita): a faixa Léxico ✓ →
  Sintático ✓ → Semântico ✗ → Execução — e as abas **Tokens**, **Árvore**
  (desenhada no Canvas, o nó com erro em vermelho), **Símbolos** e
  **Checagens**. Abre por cima da tabela e cabe no notebook 1366×670.
- **Tab** completa o comando, a palavra e o tipo, e troca um pedaço do nome
  pelo CPF da pessoa.
- **Privacidade:** para o porteiro, as respostas, o console e o modo
  didático mostram o CPF mascarado (`***.982.247-**`), mesmo digitado
  inteiro; o Tab escreve o CPF mascarado (o campo guarda o número só na
  memória). O texto dos comandos **não** é gravado no log nem no banco.
  Os comandos do administrador são recusados ao porteiro já na fase
  semântica (e o banco também recusa). A linha tem no máximo 200
  caracteres.

## Segurança e LGPD

O sistema guarda dados pessoais (nome, CPF, celular, placa e horários de
entrada e saída). Tudo fica no próprio computador, na **pasta de dados**:
`C:\ProgramData\Portaria` quando instalado; ao lado do programa no `.exe`
portátil ou rodando pelo código:

| Arquivo | O que tem |
|---|---|
| `portaria.db` (e, com o programa aberto, `portaria.db-wal` e `portaria.db-shm`) | O banco: pessoas, visitas, usuários (senha só como hash), histórico de ações, desativações (tabela `bloqueios`) e tentativas de login |
| `backups/portaria-AAAA-MM-DD.db` | Cópia do banco feita ao abrir o programa, uma por dia; ficam as 30 mais recentes |
| `backups/portaria-antes-vX-de-vN-....db` | Cópia feita antes de atualizar o banco para uma versão nova. **Não é apagada sozinha**: apague à mão quando a atualização estiver conferida |
| `portaria.log` (e `.1` a `.3`) | Só erros técnicos (até 3 × 1 MB). Não guarda CPF, celular nem senha |
| CSV exportado | Fica onde o administrador escolher no "Salvar como". Leva **CPF e celular completos** e a exportação fica no histórico |
| `registros_portaria.json.migrado` | Só se havia a versão 1: os registros antigos, em texto |

**Os backups têm tudo o que o banco tem**, inclusive os hashes de senha e os
registros que já foram excluídos no programa (um registro excluído hoje
continua nos backups diários por até 30 dias, e nos `portaria-antes-...` até
alguém apagá-los). Trate a pasta de backups com o mesmo cuidado do banco.

**Quem deve ter acesso** (recomendação para instalar na portaria):

- a pasta de dados e a pasta `backups` só com acesso da conta do Windows
  usada na portaria e do administrador (Propriedades → Segurança no
  Explorador de Arquivos); o porteiro não deve ser administrador do Windows;
- disco com **BitLocker** ligado, para os dados não serem lidos se o
  computador ou o disco for levado;
- de tempos em tempos, uma cópia da pasta `backups` em outro disco (pendrive
  ou HD externo guardado com o administrador): backup no mesmo disco não
  protege contra a falha do disco;
- CSV exportado: guardar em pasta restrita e apagar quando não for mais útil.

**Anonimizar e prazo de guarda (3.2):** em Configurações › Dados e
privacidade, o administrador anonimiza uma pessoa (pedido do titular) ou todas
as que não vêm há mais de N meses. O nome vira "Pessoa anonimizada", o CPF vira
um código que nunca é um CPF de verdade, e o telefone, a placa, a empresa e o
motivo das visitas dela são apagados; as visitas continuam contando no Painel.
Quem está dentro ou desativado não é anonimizado, e nada devolve os dados
depois (desfazer a saída e corrigir a visita são recusados).

**Privacidade na tela:** o porteiro vê o CPF mascarado (`***.982.247-**`) nas
tabelas, na ficha da página Pessoas e na janela Corrigir (o lápis do campo
deixa digitar um CPF novo, sem mostrar o antigo). **Exceção:** em Pessoas →
"Registrar entrada", o CPF completo vai para o campo CPF do Cadastro,
porque é o dado necessário para registrar a entrada. O celular aparece
completo na ficha da pessoa (é o campo para corrigi-lo). O histórico de ações
grava os CPFs mascarados (o celular aparece completo quando uma correção o
altera).

**Como restaurar um backup** (ex.: o programa avisa que o banco está
danificado):

1. Feche o programa em todos os computadores que usam esse banco.
2. Na pasta de dados, renomeie `portaria.db` para
   `portaria-danificado.db` (não apague: pode ser útil depois). Se existirem
   `portaria.db-wal` e `portaria.db-shm`, renomeie também (ex.:
   `portaria-danificado.db-wal`), para não serem misturados com a cópia.
3. Abra a pasta `backups` e escolha o backup mais recente que estava bom
   (o nome tem a data: `portaria-2026-10-20.db`).
4. Copie esse arquivo para a pasta de dados e renomeie a cópia para
   `portaria.db`.
5. Abra o programa e confira os registros. O que foi feito depois da data do
   backup não está nele e precisa ser lançado de novo.

**Limitações conhecidas** (registradas para as próximas versões):

- O banco e os backups não são criptografados pelo programa: quem consegue
  abrir a pasta lê os dados. A proteção depende das permissões do Windows e
  do BitLocker (item S02 da auditoria de segurança).
- O histórico de ações é **encadeado** desde a 3.2 (RN56): mudar ou apagar
  uma linha do meio com outra ferramenta é denunciado por **Conferir**. Não é
  uma trava absoluta: quem domina o formato consegue refazer a corrente
  inteira, e apagar as últimas linhas não é percebido. Um backup guardado
  fora do computador continua sendo a comparação segura (S10).
- A anonimização (3.2) troca os dados no banco em uso; os **backups antigos**
  ainda têm os dados originais até serem apagados (os diários, em 30 dias).
- A página impressa (autorização e relatório) é um arquivo temporário aberto no
  navegador; o programa apaga os antigos ao abrir, mas o papel e o PDF salvo
  ficam por conta de quem imprimiu.

## Estrutura da pasta

| Caminho | Conteúdo |
|---|---|
| `portaria_universidade.py` | Ponto de entrada (é o arquivo que se executa) e a relação com Compiladores |
| `portaria/validacao.py` | Regras de CPF, celular, placa, nome, datas e verificações semânticas |
| `portaria/horarios.py` | Regras de horário de acesso (funções puras): funcionamento, feriados, eventos, categorias, exceções, situação da visita |
| `portaria/dados.py` | Banco SQLite (pessoas, visitas, usuários, histórico, desativações) e migrações |
| `portaria/dados_modulos.py` | Banco dos módulos da 3.2: chaves, encomendas, autorizações, funcionários, recados, anonimização, histórico encadeado e dados de demonstração; e a aparência de cada usuário (3.5) |
| `portaria/base_dados.py` | O erro e os formatos de data que os dois arquivos do banco dividem |
| `portaria/impressao.py` | Páginas para imprimir (autorização de entrada e relatório), abertas no navegador |
| `portaria/consultas.py` | Busca e números do Painel (versão em Python, usada nos testes) |
| `portaria/dados_painel.py` | Números das abas do Painel (3.6): veículos, entregas, chaves, ocorrências e funcionários |
| `portaria/usuarios.py` | Perfis, permissões, login, troca de senha e códigos de recuperação |
| `portaria/senhas.py` | Hash das senhas (PBKDF2), bloqueio progressivo e códigos de recuperação (sem importar o banco) |
| `portaria/veiculos.py` | Quem pode retirar o veículo (RN35) e lotação do estacionamento (RN37) — funções puras |
| `portaria/excecoes.py` | Relatório de exceções: tipo, pessoa, quem autorizou e quem operava (funções puras) |
| `portaria/backup.py` | Backup do banco e exportação para CSV |
| `portaria/estilo.py` | Tokens do design: cores dos temas claro e escuro e das opções da Aparência (3.5), fontes, ícones, medidas, escala (DPI), estilos ttk e contraste |
| `portaria/componentes.py` | Peças de tela: cartão, botões, campo, faixa de aviso, placa, tabela, diálogo |
| `portaria/mensagens.py` | Caixas de mensagem e "Salvar como" |
| `portaria/interface.py` | Janela principal, barra lateral, sessão e o contrato que as telas usam |
| `portaria/tela_login.py` | Login, primeiro acesso, "Defina sua senha", "Esqueci a senha" e a guarita travada |
| `portaria/tela_recuperacao.py` | Códigos de recuperação (mostrar uma vez, imprimir, gerar novos) |
| `portaria/tela_cadastro.py` | Cadastro: o formulário (tela 2 do enunciado) |
| `portaria/tela_controle.py` | Controle de acesso: o Movimento, a pesquisa, as saídas e as faixas (tela 3 do enunciado) |
| `portaria/tela_livros.py` | Chaves, Encomendas, Autorizações e Funcionários (uma base comum de página com lista) |
| `portaria/tela_chave_saida.py` | Pergunta da saída de quem está com uma chave: devolver ou transferir (3.6) |
| `portaria/sugestoes.py` | Sugestões de preenchimento de CPF e nome, até 3 pessoas a partir de 3 caracteres (3.6) |
| `portaria/tela_ocorrencias.py` | Ocorrências: o livro da portaria (RN49) e o recado de turno |
| `portaria/tela_comando.py` | Campo Comando: realce, Tab, console e modo didático (2.4) |
| `portaria/linguagem/` | A linguagem de comandos: `lexico.py`, `gramatica.py`, `sintatico.py`, `simbolos.py`, `semantico.py`, `executor.py`, `interpretador.py`, `erros.py` |
| `docs/GRAMATICA_DA_LINGUAGEM.md` | A gramática da linguagem (tokens, EBNF, checagens, erros por fase) |
| `portaria/tela_pessoas.py` | Pessoas: Ativas, Pessoas desativadas e Veículos desativados, ficha, Nova pessoa e Editar |
| `portaria/tela_dashboard.py` | Painel e exportação; `graficos.py` desenha as barras |
| `portaria/tela_usuarios.py` | Usuários, atividade e o relatório de exceções (só administrador) |
| `portaria/tela_edicao.py` | Janela "Corrigir registro" com o histórico do registro |
| `portaria/tela_autorizacao.py` | Diálogo "Autorização do administrador" (exceções de horário) |
| `portaria/tela_configuracoes.py` | Configurações dos horários de acesso e Dados e privacidade (só administrador) |
| `portaria/tela_veiculo.py` | Perguntas "Saiu com o veículo?", "Saiu junto?" e "Vai levar o veículo?" |
| `portaria/seletor_data.py` | Calendário e relógio dos campos de data e hora (Canvas) |
| `portaria/tela_senha.py` | Janela "Trocar minha senha" |
| `portaria/tela_aparencia.py` | Página Aparência (3.5): cor da barra lateral e dos botões, tema e letra, cada opção com prévia |
| `docs/design/` | Proposta de design, protótipo e prints (antes, protótipo e final) |
| `docs/ENUNCIADO_A3.md` | O enunciado da Atividade A3, item por item, com o teste de cada um |
| `docs/CRUD.md` | Matriz CRUD: cada página e aba × Criar, Ler, Atualizar e Excluir |
| `docs/revisao/` | Relatórios das revisões de segurança, código e backend (antes e depois da reforma) |
| `docs/qa/` | Relatórios dos dois testes de QA, a situação de cada achado (`CORRECOES.md`) e prints antes/depois |
| `build_exe.py` | Gera o `dist/Portaria.exe` com o PyInstaller |
| `build_instalador.py` e `instalador/portaria.iss` | Geram o instalador com o Inno Setup |
| `portaria/caminhos.py` | Escolhe a pasta de dados (instalado × portátil) |
| `assets/` | Ícone do programa (`portaria.ico`), logo do login (`logo_portaria.png`) e o script que os gera |
| `tests/` | Testes automatizados |
| `IDEIAS_E_MELHORIAS.md` | Análise do código, falhas encontradas e roteiro de melhorias |
| `docs/IDEIAS_NOVAS.md` | Sugestões de novas funcionalidades e o esboço da linha de comando (Compiladores) |
| `docs/qa/` | Relatórios dos testes de QA e a lista de correções |
| `versoes/v1_original/` | Cópia da versão feita no Claude gratuito, para comparar antes × depois |
| `material_aula/` | Slides da disciplina (enunciado do exercício e guia de documentação) — local, fora do git |
| `entrega/` | O que vai para a faculdade (Word com capa, prints, .exe) — local, fora do git |

## Versões

**3.6.2** (04/12/2026) — **"veículo" no lugar de "carro"** (pedido
do aluno, a partir do Movimento › Veículos, que dizia "duplo clique registra a
saída do carro"): todo texto do programa passou a falar em veículo — perguntas
("Vai entrar com o veículo?", "Saiu com o veículo", "Com qual veículo está
saindo?"), faixas, mensagens, a ficha da pessoa, o Painel, o relatório de
exceções e a linguagem de comandos. Nela, "a pé" é `sem veiculo` (ou `sem
veículo`); o `sem carro` de antes continua valendo, como sinônimo. O evento
"Terceiro carro da mesma pessoa liberado", gravado até a 3.6.1, continua no
histórico como estava (o histórico encadeado não se reescreve) e aparece nas
exceções como "Terceiro veículo"; os novos já se gravam com "veículo". Um
teste varre todos os textos do programa e falha se "carro" voltar (CT-164).
Os prints refeitos mostraram dois textos cortados, corrigidos e travados por
teste: "Quem pode retirar o veículo NEY-4829" (na ficha, ao lado de
"Desativar placa"; agora "Quem pode retirar NEY-4829") e o fim da segunda
linha das faixas com link ("fechamento às 23:0"), que já acontecia antes em
algumas larguras de janela. Sem mudança no banco.

**3.6.1** (30/11/2026) — **correção**: no Controle de acesso, o
link **Console** (embaixo do campo Comando) abria o console na página
Cadastro, escondida, e ele só aparecia ao ir ao Cadastro (achado do
aluno). Agora o console abre na própria página do campo, logo abaixo
dele, pelo clique, pela ajuda ou por um erro. Os testes antigos só
conferiam que o console estava "aberto"; os novos conferem em que
página ele aparece (CT-163). Sem mudança no banco.

**3.6** (18/11/2026) — **encomendas e chaves ligadas às pessoas, sugestões de
preenchimento e painéis** (pedidos do aluno; banco v17, migrado sozinho, com
backup antes):

- **encomenda de uma pessoa do cadastro**: o destinatário é escolhido entre
  as pessoas cadastradas (nas sugestões, ou pelo nome, se só uma pessoa tiver
  esse nome; basta o primeiro nome se ele for único). A **retirada** só é
  feita por quem está **na unidade** e é o destinatário ou alguém da lista
  **"Quem pode retirar as encomendas"** dele, com validade, como no carro
  (Pessoas › ficha › Encomendas; o porteiro só cadastra com a pessoa na
  unidade). A encomenda de antes da 3.6 sai para quem tem o mesmo primeiro
  nome do destinatário. O cadastro de quem tem encomenda aguardando
  retirada não pode ser excluído;
- **chave ligada à pessoa**: só é entregue a quem está na unidade, com CPF e
  nome obrigatórios (o CPF puxa o nome e o nome, escolhido nas sugestões,
  puxa o CPF). **Transferir** passa a chave para outra pessoa que está na
  unidade (fica no histórico). **Quem vai sair com uma chave** devolve ou
  transfere antes: a saída pergunta, e o banco recusa a saída (e a correção
  ou exclusão da visita aberta) de quem ainda está com ela. O **Encerrar o
  dia** não dá saída automática a quem está com uma chave (avisa quem é);
- **mensagens de CPF**: com menos de 11 números, "Digite os 11 números";
  com os 11, mas dígitos verificadores errados, "CPF inválido. Digite um CPF
  existente". Na ocorrência, na chave e na encomenda o CPF também precisa
  ser de uma pessoa cadastrada. Corrigido em todas as telas e na linguagem
  de comandos;
- **autorização de entrada única por CPF**: um CPF que já tem autorização
  válida ou futura não ganha outra (para mudar o período, cancela a
  anterior);
- **sugestões de preenchimento**: em todo campo de CPF ou de nome, a partir
  de 3 letras ou números aparecem até 3 pessoas do cadastro, cada vez mais
  precisas conforme se digita (setas, Enter, Tab ou clique escolhem; Esc
  fecha). Quem está na unidade vem primeiro; o porteiro vê o CPF mascarado;
- **painéis**: a página Painel ganhou abas — Visão geral (a de sempre),
  Veículos, Entregas, Chaves, Ocorrências e Funcionários, cada uma com os
  números do dia e dois gráficos (ranking e por dia, em 7 ou 30 dias). Só
  leitura, para os dois perfis, sem CPF;
- **testes**: 1611 testes automatizados e 162 casos de teste; testes de
  ataque (sequências aleatórias que conferem que ninguém fora da unidade
  fica com chave, fuzz da linguagem, roteiro e macaco na janela de
  verdade, que também responde à pergunta da chave) sem falhas.

**3.5** (17/11/2026) — **entregador, histórico do carro e Aparência** (pedidos
do aluno; banco v16, migrado sozinho, com backup antes):

- **entregador integrado às Encomendas**: no Cadastro, com o tipo
  "Entregador", o formulário vira o da encomenda (destinatário, remetente,
  bloco opcional e descrição) e o botão vira **Registrar encomenda**. Ela vai
  para o livro de Encomendas, aguardando retirada, sem cadastrar a pessoa
  (quase sempre o entregador só deixa a entrega). Só se ele precisar entrar
  na unidade o porteiro marca **Vai entrar na unidade**, e o cadastro normal
  volta. Na página Encomendas, "Setor" virou "Bloco ou setor" (a coluna,
  "Bloco");
- **histórico da pessoa com o carro**: em Pessoas › ficha › Visitas, cada
  visita diz como a pessoa entrou e saiu ("Entrou de carro (BRA2E19) · saiu a
  pé, o carro ficou no estacionamento"); quem saiu com o carro de outra pessoa
  (RN35) mostra a placa e o dono. Sem mudança no banco: vem da estadia do
  carro;
- **página Aparência** (no fim do menu lateral, para todos os perfis, e no
  menu da conta): a cor da barra lateral (grafite, vermelha ou branca), a dos
  botões principais (vermelhos, azuis ou brancos), o tema e o tamanho da
  letra, cada opção com uma prévia desenhada. Um clique aplica na hora e fica
  gravado no usuário (colunas novas `usuarios.lateral` e `usuarios.botoes`);
  "Restaurar o padrão" volta tudo. A tela de login continua com as cores de
  sempre. As 18 combinações passam no contraste WCAG AA;
- **menu que cabe**: com a Aparência, o administrador tem doze páginas; em
  tela baixa (notebook 1366×768) os itens ficam um pouco mais baixos;
- **símbolo novo, a "cancela suave"**: o ícone do programa, o logo do login
  e o símbolo da barra lateral foram redesenhados com curvas e bordas suaves
  (poste, eixo redondo e o braço com listras inclinadas), no lugar dos blocos
  que pareciam pixels. A barra lateral desenha o símbolo na cor escolhida na
  Aparência, só com a biblioteca padrão;
- **testes**: 1373 testes automatizados e 146 casos de teste.

**3.4** (17/11/2026) — **revisão geral de uso** (o que não fazia sentido foi
corrigido e os caminhos do dia a dia ficaram mais curtos; banco v15, migrado
sozinho, com backup antes):

- **o sistema não oferece o que daria erro**: no Controle de acesso,
  "Registrar entrada" fica apagado para quem está dentro e "Registrar saída"
  para quem já saiu (e "Corrigir" com várias linhas); na ficha de Pessoas, o
  botão de quem está no campus vira **Registrar saída** e dá a saída ali;
- **caminhos mais curtos**: o funcionário entra direto pela página
  Funcionários (sem passar pelo Cadastro); o **Recado para o próximo turno**
  também está no menu da conta;
- **autorização de entrada com o tipo de acesso** (visitante, entregador ou
  prestador): a empresa aparece só para o prestador, como no Cadastro, e o
  Cadastro já vem com o tipo; a autorização antiga que tinha empresa virou de
  prestador na atualização do banco;
- **mais claro**: o menu lateral em três grupos; o subtítulo do Cadastro diz
  o que a tela faz ("Registre aqui a entrada de quem chega à portaria"); os
  dados de demonstração trazem os funcionários com matrícula, setor e cargo;
- **testes**: 1257 testes automatizados e 135 casos de teste (CT-133 a
  CT-135 são os da revisão); campanha de ataque de novo, sem falhas.

**3.3** (16/11/2026) — **cada tipo de acesso com os seus campos** (pedido do
aluno; sem mudança no esquema do banco):

- **campos por tipo de acesso** (RN48): o Cadastro mostra só o que o tipo usa.
  Aluno, professor e funcionário: só os campos comuns. Visitante e
  entregador: mais o motivo (obrigatório) e Quem procura. Prestador de
  serviço: mais a **empresa** (obrigatória). A regra fica numa tabela só
  (`validacao.CAMPOS_DO_TIPO`) e vale também em Corrigir registro, Nova
  pessoa e Editar, Novo funcionário (sem empresa), Registrar entrada do
  Controle de acesso, na linguagem de comandos (o `cadastrar` passou a ter a
  empresa opcional na gramática) e no banco, que recusa o campo que o tipo não
  usa;
- **crachá removido**: o campo, a coluna do filtro Dentro e o "Recolha o
  crachá" saíram (a coluna continua no banco, sem uso);
- **olho no campo de senha**: no login, um olho no canto direito mostra e
  esconde a senha (vira olho cortado), junto com a caixa "Mostrar senha", que
  o enunciado pede;
- **testes**: 1248 testes automatizados e 132 casos de teste (CT-123 e
  CT-124 passaram a ser os dos campos por tipo; CT-132 é o olho); campanha de
  ataque de novo, sem falhas.

**3.2** (12/11/2026) — **todos os desafios extras do enunciado e melhorias
gerais** (banco v14; o banco da 3.1 é migrado sozinho, com backup antes):

- **desafios extras que faltavam**: **visitantes autorizados** e **emissão de
  autorização de entrada** (página Autorizações, RF39), **entrega de
  encomendas** (RF40), **chaves entregues e devolvidas** (RF41) e **controle
  de funcionários** (RF38). Com veículos e placas, prestadores e ocorrências,
  os **oito** desafios do enunciado estão atendidos;
- **Cadastro**: **Quem procura** e **Crachá** (o crachá saiu na 3.3); o CPF
  de quem tem autorização válida já traz os dados dela;
- **recado de turno** (RF42): quem sai deixa um aviso, que aparece no Controle
  de acesso até alguém marcar como lido;
- **Painel**: entradas por dia ou **por hora** (o horário de pico), em 7 ou 30
  dias, e o **Relatório para imprimir** (RF43, RF44);
- **dados de demonstração** (RF45): enche o sistema com dados fictícios para
  apresentar ou treinar — **só o administrador**, conferido de novo no banco;
- **LGPD** (RF47, RN55): **anonimizar pessoa** e **prazo de guarda**;
- **histórico encadeado** (RN56): cada ação leva um código que depende da
  anterior, e **Conferir** aponta o que foi alterado por fora do programa;
- **tamanho da letra** (RF46): Normal, Grande ou Maior, de cada usuário; a
  ficha da pessoa mostra o **código** dela (P012);
- **código**: `tela_cadastro.py` foi dividido (o Controle de acesso foi para
  `tela_controle.py`) e os módulos novos ficam em arquivos próprios;
- **testes**: 1240 testes automatizados (os novos estão em
  `tests/test_modulos.py` e `tests/test_livros.py`), casos CT-114 a CT-131.
  Campanha de ataque da 3.2: 48 mil operações aleatórias no banco (agora
  também nos módulos novos), 20 mil linhas de fuzz na linguagem, 15 mil ações
  do macaco e 1.936 passos de roteiro na janela de verdade, migração conferida
  em cópias de um banco real e de um banco de 146 mil visitas. As sequências
  aleatórias acharam e fecharam dois furos: desfazer a saída e corrigir a
  visita de uma pessoa já anonimizada devolviam dados a ela.

**3.1** (11/11/2026) — **visual repaginado** (sem mudança no banco nem nas
regras):

- **menu lateral grafite**, conteúdo claro e **um botão principal por tela**,
  no vermelho da UNA; ações secundárias com contorno ou só texto, e Excluir
  afastado das ações do dia a dia;
- os botões das telas do enunciado continuam sendo `tk.Button` e ficaram
  arredondados como os demais (o fundo é uma imagem gerada pelo programa); a
  caixa "Mostrar senha" continua sendo `tk.Checkbutton`, com a caixa desenhada;
- **Cadastro em blocos** (Pessoa e Visita), com o Tab na ordem da tela;
- **Controle de acesso** com a etiqueta do estacionamento e os contadores
  dizendo "dentro"; campos com contorno inteiro e foco azul;
- **login** com o painel grafite e o braço da cancela;
- 1127 testes automatizados (os novos estão em `tests/test_visual.py`) e
  casos CT-110 a CT-113; roteiro visível de 1.208 passos e macaco na janela
  de verdade, sem falhas.

**3.0** (06/11/2026) — **projeto final, Atividade A3** (banco v13; o banco antigo
é migrado sozinho, com backup antes):

- **Login**: `tk.Checkbutton` Mostrar senha, botão Limpar, logo em imagem e
  `tk.Button`;
- **Cadastro** e **Controle de acesso** em páginas separadas (a Entrada e saída
  foi dividida). Cadastro: empresa e motivo (`tk.Text`) obrigatórios, data e horário
  separados, Cadastrar, Limpar e Cancelar, código de identificação na confirmação
  (RN48). Controle: filtro (Combobox), coluna Código, situação "Dentro" ou "Saiu",
  Registrar entrada na pessoa selecionada, Atualizar e Voltar; a pesquisa também
  acha pela empresa e pelo código;
- **desafios extras**: veículos e placas (já existia), **prestadores de serviços**
  (o filtro mostra a empresa e o motivo) e **ocorrências** (página nova, RN49);
- a **linguagem** ganhou `empresa` e `motivo`, com as mesmas regras do formulário;
  Corrigir, Nova pessoa, Editar, a ficha da pessoa e o CSV também;
- "celular" virou **telefone** nas telas e mensagens;
- **testes**: `tests/test_enunciado_a3.py` confere o enunciado item por item;
  casos CT-90 a CT-109; 1099 testes automatizados. Campanha de ataque da
  3.0: 48 mil operações aleatórias no banco, 20 mil linhas de fuzz na linguagem,
  macaco na janela de verdade e smoke visível nos dois temas e dois tamanhos.
  Um teste novo mede os objetos gráficos do Windows durante o uso. O mapa está em
  [`docs/ENUNCIADO_A3.md`](docs/ENUNCIADO_A3.md).

**2.5.3** (30/10/2026) — o modo didático saiu da tela (pedido do aluno): o
interruptor "Didático" ao lado do campo Comando não aparece mais; o modo
abre e fecha com **Ctrl+Shift+D**, e Configurações ganhou a subaba
**Atalhos**, com todas as teclas do programa; 1012 testes.

**2.5.2** (30/10/2026) — correção (sem mudança no banco): na ficha de uma
pessoa desativada (subaba Pessoas desativadas), a seção Veículo saía
espremida e os botões Adicionar, Validade e Remover ficavam cortados, sem
como rolar até eles. Agora os botões ficam inteiros no pé da seção e a
lista de quem pode retirar, que tem rolagem, é quem encolhe; 1011 testes.

**2.5.1** (30/10/2026) — revisão geral com testes por ataque (sem mudança
no banco):

- **testes novos**: sequências aleatórias de operações no banco conferindo as
  regras depois de cada uma (na revisão, 48 mil operações), fuzz da
  linguagem (20 mil linhas, admin e porteiro), duas estações gravando ao
  mesmo tempo, textos estranhos em todas as validações, um "macaco" que
  clicou e digitou 30 mil vezes na janela de verdade e a medição de
  cobertura (todos os módulos entre 83% e 100% das linhas);
- **corrigido**: desfazer a saída depois de corrigir a placa da visita
  voltava o carro da placa antiga ao estacionamento; o porteiro via o CPF
  inteiro na linha repetida pelo console depois de umas aspas sem
  fechamento; `buscar ... de DATA ate DATA` respondia "Nada encontrado"
  quando o termo tinha mais de 200 visitas mais novas; o filtro da
  Atividade só olhava os 200 eventos mais recentes; com mais de 3 carros
  a linha Carro da ficha não cabia (agora é uma lista); "Vai entrar de
  carro?" contava errado os carros;
- **corrigir a placa** digitada errado numa visita tira a placa antiga dos
  carros da pessoa, se nenhuma outra visita dela usou essa placa (antes
  ela ficava no cadastro e aparecia em "Vai entrar de carro?");
- **mais rápido**: a lista de Pessoas num banco de 2 anos (20 mil pessoas)
  caiu de 0,3 s para 12 ms;
- a exportação CSV também protege textos que começam com TAB ou retorno de
  carro (fórmula do Excel);
- casos de teste CT-01 a CT-89 e 1010 testes automatizados.

**2.5** (30/10/2026) — pessoas com mais de um carro (banco v12, com backup
antes; nada se perde):

- **várias placas por pessoa** (RF33, RN47): até 5 no cadastro; a 1ª é a
  principal (a que o CPF preenche na entrada). A atualização do banco traz
  a placa do cadastro e as placas com que cada pessoa já veio;
- **Nova pessoa e Editar**: o campo **Placas** (Enter ou "Adicionar" põe
  mais uma, o × tira); tirar um carro tira também quem podia retirá-lo;
- **ficha**: a linha **Carro** escolhe de qual carro se fala ("Quem pode
  retirar" e "Desativar placa" seguem a escolha); a lista mostra "ABC1D23 +1";
- **entrada**: "Vai entrar de carro?" tem um botão por carro; vir com um
  carro novo guarda a placa no cadastro;
- **linguagem**: `cadastrar ... placa A placa B` e `editar CPF placa X sem
  placa Y` (a gramática continua LL(1)); `situacao` lista os carros;
- a subaba **Desativadas** passou a se chamar **Pessoas desativadas**;
- **correção**: abrir essa subaba (ou Veículos desativados) fechava o
  programa com "maximum recursion depth exceeded" — o ajuste das colunas
  comparava a opção `show` da tabela (uma tupla no Tk) com um texto e se
  chamava sem parar. Um erro inesperado numa tela também não derruba mais o
  programa, e os testes de tela agora falham quando um callback do Tk dá
  erro (antes o Tk só imprimia e o teste passava);
- casos de teste CT-01 a CT-78 e 974 testes automatizados; prints
  `docs/design/final/v25_*`.

**2.4** (29/10/2026) — Compiladores: a linguagem de comandos (sem mudança
no banco):

- a **Saída rápida** virou o campo **Comando** (F2 ou Ctrl+K), no mesmo
  lugar; só o CPF ou só a placa continuam dando a saída;
- 13 comandos, inclusive o **CRUD de pessoas** (cadastrar, editar,
  excluir, desativar, reativar), com léxico, gramática **LL(1)**,
  sintático por descida recursiva, tabela de símbolos e semântico com a RN
  de cada checagem (`portaria/linguagem/`);
- o comando é só outra porta (**RN46**): as mesmas regras e gravações do
  formulário e os mesmos diálogos quando falta algo;
- **modo didático** (RF32) com as fases, tokens, árvore, símbolos e
  checagens; realce, **Tab** e "você quis dizer…?";
- CPF mascarado para o porteiro em tudo o que a linguagem mostra; o texto
  dos comandos não é gravado;
- casos de teste CT-01 a CT-68 (seção "Linguagem de comandos") e 920 testes
  automatizados; prints `docs/design/final/v24_*`.

**2.3** (29/10/2026) — pessoas, desativação e CRUD (sem mudança no banco: a
desativação usa a tabela de bloqueios que já existia, e nada se perde):

- **Entrada e saída**: o Movimento sobe; o título fica numa linha própria
  (com o status ao lado) e as subabas **Pessoas | Veículos** logo embaixo,
  com a busca e os botões à direita (4 linhas visíveis no notebook);
- **placa**: sem o recorte branco nos cantos no tema escuro (o fundo segue o
  cartão e a troca de tema) e o desenho da **placa antiga** (cinza, NEY-4829);
- **desativação** (RN12): a página Bloqueios virou as subabas
  **Desativadas** e **Veículos desativados** de Pessoas; pessoa ou veículo
  desativado não entra (o banco confere de novo); só o administrador
  desativa e reativa;
- **Nova pessoa** (RN41), **Editar** e **Excluir pessoa** (RN42: só o
  administrador, só sem visitas);
- **CRUD em todas as abas** (`docs/CRUD.md`): editar usuário (RN43),
  feriado e evento (RN44) e a validade de quem pode retirar o carro (RN45);
- casos de teste CT-01 a CT-53 e 834 testes automatizados; prints
  `docs/design/final/v23_*`.

**2.2.1** (22/10/2026) — ajustes para a entrega da disciplina (sem mudança no banco):

- a confirmação da entrada usa o texto do enunciado do exercício, na faixa
  verde do rodapé (sem caixa para fechar): **"Registro cadastrado com
  sucesso! Entrada de Ana às 14:30."** (com "(exceção autorizada por …)"
  quando houve autorização do administrador);
- **casos de teste documentados** CT-01 a CT-47 (`python -m tests.relatorio`,
  veja [Testes automatizados](#testes-automatizados)), com dois testes de tela
  novos (nome e CPF vazios, CPF inválido);
- prints novos da versão atual (`docs/design/final/v221_*`).

**2.2** (21/10/2026) — veículo e acesso do administrador (banco na versão 11,
numa migração só, com backup antes):

- **V0**: o banco confere a senha do administrador sozinho (hash em
  `portaria/senhas.py`, contador da estação);
- **S07 / RN39**: troca de senha obrigatória no primeiro login e senha nunca
  igual ao login, também na redefinição pelo administrador;
- **B3 / RN38**: códigos de recuperação do administrador, "Esqueci a senha",
  "Gerar novos códigos" e o aviso de um administrador só;
- **V1 / RN35**: quem pode retirar o veículo sem o dono e sem senha;
- **V2 / RN36**: alerta de carro esquecido antes do fechamento;
- **V3 / RN37**: lotação do estacionamento (vagas, aviso ou bloqueio);
- **B4**: "Ausentar" (cadeado ou Ctrl+L), com troca de turno;
- **V4**: relatório de exceções com filtros e CSV;
- **V5 / RN40**: dois carros da mesma pessoa (aviso na entrada, limite de 2,
  "Com qual carro está saindo?");
- 782 testes automatizados.

**2.1** (21/10/2026) — regras de horário de acesso, veículos, modo noturno e instalador:

- funcionamento por dia da semana, feriados e eventos; janela de entrada e
  permanência máxima por categoria; limite geral de 24 h;
- exceções com **autorização do administrador** (login e senha, justificativa,
  histórico "Exceção autorizada"), conferidas também no banco;
- situação **Tempo excedido** e **Saída pendente**, faixas de alerta, aviso
  antes de fechar, **Encerrar o dia** e o número novo no Painel;
- página **Configurações**; banco na versão 7 (migração com backup antes);
- correção: a visita com entrada em outro dia e saída hoje sumia do Movimento;
- rodada 2 (depois dos testes do aluno): pendência no fechamento com
  **tolerância** só para professor e funcionário; ninguém entra depois de
  fechar; **lançamento retroativo** de 3 h, e de dia já fechado só com senha;
  campo Entrada que acompanha o relógio; **veículo com estadia própria**
  (sair a pé, voltar, sair de carro, lista de veículos, veículo pendente);
  histórico de visitas e ordenação na página Pessoas; **calendário e
  relógio** nos campos de data; banco na versão 8;
- rodada 3: **modo noturno** (Claro, Escuro ou Seguir o Windows, escolhido
  por usuário no menu da conta e trocado sem fechar o programa); banco na
  versão 9;
- rodada 4: correções dos dois testes de QA (`docs/qa/CORRECOES.md`): evento
  soma ao dia, retroativo com o campus fechado, prazo da categoria; placa só
  tira o carro, dois carros, exclusão que mantém o carro; corridas entre
  estações; busca do CPF para o porteiro; importação validada; diálogo de
  autorização que não trava o login; telas no notebook 1366×670; banco na
  versão 10;
- rodada 5: **o veículo só sai com o dono** (sem ele, só com a senha de um
  administrador, registrada como "Veículo saiu sem o dono", conferida também
  no banco); pergunta **"de carro ou a pé?"** na entrada de quem tem placa
  cadastrada; **tamanho máximo em todos os campos** (digitação, colagem,
  validação e banco); "Redefinir senha" num diálogo no estilo Guarita;
- **instalador do Windows** (Inno Setup): programa em Arquivos de Programas,
  dados em `C:\ProgramData\Portaria`, atalhos e desinstalador; o `.exe`
  portátil continua disponível;
- 649 testes automatizados.

**2.0** (20/10/2026) — reforma completa, feita com um time de agentes de IA
(design, segurança, código, backend) e revisada antes de publicar:

- visual novo "Guarita" (barra lateral, login com relógio, texto nítido em
  telas com escala, layout compacto para notebook);
- tela principal rápida mesmo com anos de dados (só o movimento do dia + quem
  está no campus; a busca procura no histórico inteiro);
- regras garantidas também no banco (uma entrada aberta por CPF, permissões),
  migrações seguras com backup antes;
- backup diário automático, exportação para CSV e log de erros;
- login mais seguro (tentativas gravadas, espera crescente, senha mínima de 8,
  troca da própria senha, sessão que expira por inatividade);
- privacidade: CPF mascarado para o porteiro e no histórico;
- correções achadas na revisão final (ação após a sessão expirar, notebook
  1366×768, saída em linha desatualizada, falha de backup);
- executável `Portaria.exe` e 359 testes automatizados.

Relatórios e decisões: `docs/revisao/` e `docs/design/PROPOSTA_DESIGN.md`.

**1.x** (16 a 17/10/2026) — organização da versão feita no Claude gratuito:
módulos e testes, SQLite, login, cadastro de pessoas, saída rápida, correção de
registro e lista de bloqueio. A versão original, de um arquivo só, está em
`versoes/v1_original/`.
