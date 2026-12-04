"""
Regras do veículo da versão 2.2 (funções puras, como validacao.py e
horarios.py: nada aqui lê o relógio, o banco ou a tela).

RN35 — pessoas autorizadas a retirar o veículo. O carro sai sem o dono e
SEM a senha do administrador quando quem leva:
  - está na lista de autorizados DAQUELA placa;
  - com a autorização ativa e dentro da validade (sem data = até alguém
    remover; com data, vale até o fim daquele dia);
  - está no campus, entrou a pé (a visita dela não tem placa) e sai agora;
  - não está desativada (RN12).
Nos demais casos continua valendo a RN32 (só com a senha). Quem cadastra:
o porteiro, só com o dono presente (visita aberta do dono no campus); o
administrador, a qualquer hora. Remover só diminui a permissão: qualquer
usuário remove (remoção lógica, com histórico).

RN40 — dois carros da mesma pessoa: uma pessoa dirige um carro de cada
vez. Quem já tem carro no estacionamento e entra com OUTRO recebe o aviso
"Carla já tem o BRA2E19 no estacionamento desde 08:20" (entrar, ficam os
dois; "o BRA2E19 já saiu", com a senha do administrador; cancelar). Até
MAXIMO_CARROS_POR_PESSOA carros abertos do mesmo CPF; o terceiro só com a
senha. Na saída, UMA pergunta ("Com qual carro Carla está saindo?") e sai
no máximo um carro com a pessoa; o que fica segue RN32, RN35 e RN36.

RN37 — lotação do estacionamento: com `vagas` > 0 (0 = sem controle, até
4 dígitos), o cabeçalho mostra "Estacionamento 47/50". A entrada de carro
com o estacionamento lotado AVISA e pede a confirmação do porteiro; com
"Bloquear quando lotado" ligado, só com a senha do administrador.
"""

from datetime import date, datetime

from .validacao import (MAXIMO_DATA, MAXIMO_NOME, checar_tamanho, cpf_valido,
                        mensagem_cpf,
                        nome_valido, placa_valida)

FORMATO_DIA = "%d/%m/%Y"
MAXIMO_VAGAS = 9999              # 4 dígitos (RN37)
MAXIMO_CARROS_POR_PESSOA = 2     # RN40: o terceiro só com a senha
DONO_PRECISA_ESTAR = ("O dono precisa estar no campus: o porteiro só cadastra "
                      "quem pode retirar o veículo com o dono presente.")
SEM_PRAZO = "sem prazo (até remover)"


def pode_cadastrar_autorizado(admin, dono_no_campus):
    """(ok, motivo): o administrador cadastra a qualquer hora; o porteiro,
    só com o dono no campus naquele momento."""
    if admin or dono_no_campus:
        return True, ""
    return False, DONO_PRECISA_ESTAR


def conferir_autorizado(placa, dono_cpf, cpf, nome, valido_ate, hoje):
    """
    (ok, motivo) dos dados já lidos (valido_ate: date ou None). Conferido
    na tela e de novo no banco.
    """
    if not placa_valida(placa or ""):
        return False, "O dono não tem veículo cadastrado (placa)."
    if not cpf_valido(cpf or ""):
        return False, mensagem_cpf(cpf)
    if cpf == dono_cpf:
        return False, "O dono já pode sair com o próprio veículo."
    ok, msg = checar_tamanho("Nome completo", nome or "", MAXIMO_NOME)
    if not ok:
        return False, msg
    if not nome_valido(nome or ""):
        return False, "Informe o nome completo de quem vai retirar (só letras)."
    if valido_ate is not None and valido_ate < hoje:
        return False, "A validade não pode ser antes de hoje."
    return True, ""


def conferir_autorizado_encomenda(dono_cpf, cpf, nome, valido_ate, hoje):
    """(ok, motivo) de quem vai poder retirar as encomendas de `dono_cpf`
    (3.6, como conferir_autorizado do carro)."""
    if not cpf_valido(cpf or ""):
        return False, mensagem_cpf(cpf)
    if cpf == dono_cpf:
        return False, "A própria pessoa já retira as encomendas dela."
    ok, msg = checar_tamanho("Nome completo", nome or "", MAXIMO_NOME)
    if not ok:
        return False, msg
    if not nome_valido(nome or ""):
        return False, "Informe o nome completo de quem vai retirar (só letras)."
    if valido_ate is not None and valido_ate < hoje:
        return False, "A validade não pode ser antes de hoje."
    return True, ""


def ler_validade(texto):
    """'' -> None (sem prazo); 'dd/mm/aaaa' -> date. (valor, erro)."""
    texto = (texto or "").strip()
    if not texto:
        return None, ""
    ok, msg = checar_tamanho("Válido até", texto, MAXIMO_DATA)
    if not ok:
        return None, msg
    try:
        return datetime.strptime(texto, FORMATO_DIA).date(), ""
    except ValueError:
        return None, "Válido até: data inválida. Use dd/mm/aaaa ou deixe vazio."


def validar_autorizado(dono, cpf, nome, validade, hoje):
    """
    Formulário "Quem pode retirar" da ficha da pessoa. `dono`: a pessoa da
    ficha (cpf, placa). Devolve (dados, "") com placa, dono_cpf, cpf, nome
    e valido_ate (date ou None), ou (None, motivo).
    """
    nome = " ".join((nome or "").split())
    valido_ate, erro = ler_validade(validade)
    if erro:
        return None, erro
    ok, msg = conferir_autorizado(dono.get("placa", ""), dono["cpf"], cpf,
                                  nome, valido_ate, hoje)
    if not ok:
        return None, msg
    return {"placa": dono["placa"], "dono_cpf": dono["cpf"], "cpf": cpf,
            "nome": nome, "valido_ate": valido_ate}, ""


def validar_nova_validade(texto, hoje):
    """
    RN45 (2.3): "Editar validade" de quem pode retirar o carro. Vazio =
    sem prazo (até alguém remover); com data, não pode ser antes de hoje.
    Devolve (valido_ate: date ou None, erro).
    """
    valido_ate, erro = ler_validade(texto)
    if erro:
        return None, erro
    if valido_ate is not None and valido_ate < hoje:
        return None, "A validade não pode ser antes de hoje."
    return valido_ate, ""


def autorizacao_vale(autorizado, dia):
    """Ativa e dentro da validade no dia `dia` (date)."""
    if not autorizado.get("ativo", True):
        return False
    fim = autorizado.get("valido_ate")
    return fim is None or dia <= fim


def pode_levar(autorizado, dia, visita_a_pe, cpf_desativado):
    """
    RN35: (ok, motivo) de quem sai do campus agora levar o carro da placa
    autorizada sem o dono e sem senha. `autorizado`: a linha da lista
    (ou None se a pessoa não está na lista daquela placa).
    """
    if autorizado is None:
        return False, "não está na lista de quem pode retirar este veículo"
    if not autorizado.get("ativo", True):
        return False, "a autorização foi removida"
    if not autorizacao_vale(autorizado, dia):
        return False, "a autorização venceu"
    if not visita_a_pe:
        return False, "entrou com outro veículo"
    if cpf_desativado:
        return False, "a pessoa está desativada"
    return True, ""


def descrever_validade(valido_ate):
    """None -> 'sem prazo (até remover)'; date -> 'até 31/12/2026'."""
    if valido_ate is None:
        return SEM_PRAZO
    return f"até {valido_ate:{FORMATO_DIA}}"


def dia_iso(valor):
    """date ou None -> 'AAAA-MM-DD' ou '' (como fica no banco)."""
    return valor.isoformat() if isinstance(valor, date) else ""


def dia_do_banco(texto):
    """'AAAA-MM-DD' ou '' -> date ou None."""
    return date.fromisoformat(texto) if texto else None


# ------------------------------------------------------------------
# Lotação do estacionamento (RN37)
# ------------------------------------------------------------------
def esta_lotado(ocupadas, vagas):
    """Com controle (vagas > 0), lotado quando os carros no estacionamento
    chegam ao número de vagas (50/50 já é lotado)."""
    return vagas > 0 and ocupadas >= vagas


def texto_lotacao(ocupadas, vagas):
    """'Estacionamento 47/50' para o cabeçalho; '' sem controle."""
    return f"Estacionamento {ocupadas}/{vagas}" if vagas > 0 else ""


def regra_lotado(ocupadas, vagas):
    """'Estacionamento lotado (50/50)'."""
    return f"Estacionamento lotado ({ocupadas}/{vagas})"


def ler_vagas(texto):
    """Campo "Vagas" de Configurações: (número, "") ou (None, erro)."""
    texto = (texto or "").strip()
    if not texto.isdigit() or len(texto) > len(str(MAXIMO_VAGAS)):
        return None, (f"Vagas do estacionamento: digite um número de 0 a "
                      f"{MAXIMO_VAGAS} (0 = sem controle).")
    return int(texto), ""


# ------------------------------------------------------------------
# Dois carros da mesma pessoa (RN40)
# ------------------------------------------------------------------
def precisa_senha_para_outro_carro(carros_no_estacionamento):
    """RN40: com MAXIMO_CARROS_POR_PESSOA carros dela já no
    estacionamento, mais um só entra com a senha do administrador."""
    return carros_no_estacionamento >= MAXIMO_CARROS_POR_PESSOA


def aviso_outro_carro(nome, carros):
    """Título do aviso da entrada com outro carro. `carros`: [(placa
    formatada, desde)] dos carros da pessoa no estacionamento."""
    primeiro = nome.split()[0] if nome.split() else "A pessoa"
    if len(carros) == 1:
        placa, desde = carros[0]
        return f"{primeiro} já tem o {placa} no estacionamento desde {desde}"
    return f"{primeiro} já tem {len(carros)} veículos no estacionamento"


def ordem_dos_carros(estadias, id_visita):
    """Na pergunta da saída, o carro desta visita vem primeiro (é o mais
    provável); depois os outros, do mais antigo ao mais novo."""
    return sorted(estadias, key=lambda e: (e.get("registro_id") != id_visita,
                                           e["entrada"][6:10], e["entrada"][3:5],
                                           e["entrada"][:2], e["entrada"][11:],
                                           e["id"]))
