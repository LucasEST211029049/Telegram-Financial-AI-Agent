import sqlite3
import pandas as pd
from config import DB_NAME
from datetime import datetime


def get_connection():
    return sqlite3.connect(DB_NAME)

def inicializar_banco():
    conn = get_connection()
    cursor = conn.cursor()

    # Tabela de Transações (mantemos como estava)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            usuario TEXT,
            tipo TEXT,
            categoria TEXT,
            valor REAL,
            descricao_original TEXT
        )
    ''')

    # NOVA: Tabela de Categorias
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT UNIQUE,
            vigente INTEGER DEFAULT 1
        )
    ''')

    # Insere categorias padrão se a tabela estiver vazia
    cursor.execute("SELECT COUNT(*) FROM categorias")
    if cursor.fetchone()[0] == 0:
        categorias_iniciais = ['lazer', 'reserva', 'mercado', 'contas fixas']
        for cat in categorias_iniciais:
            cursor.execute("INSERT INTO categorias (nome) VALUES (?)", (cat,))

    conn.commit()
    conn.close()


def obter_categorias_ativas():
    """Retorna uma lista com os nomes das categorias vigentes."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT nome FROM categorias WHERE vigente = 1")
    categorias = [linha[0] for linha in cursor.fetchall()]
    conn.close()
    return categorias


def gerenciar_categoria(nome, acao):
    """Ação pode ser 'adicionar' ou 'desativar'."""
    conn = get_connection()
    cursor = conn.cursor()
    nome = nome.lower().strip()

    try:
        if acao == 'adicionar':
            # Tenta inserir. Se já existir, apenas garante que está vigente=1 (upsert)
            cursor.execute('''
                INSERT INTO categorias (nome, vigente) VALUES (?, 1)
                ON CONFLICT(nome) DO UPDATE SET vigente = 1
            ''', (nome,))
        elif acao == 'desativar':
            cursor.execute("UPDATE categorias SET vigente = 0 WHERE nome = ?", (nome,))

        conn.commit()
        sucesso = True
    except Exception as e:
        print(f"Erro no banco: {e}")
        sucesso = False
    finally:
        conn.close()

    return sucesso


def inserir_transacao(usuario, tipo, categoria, valor, descricao):
    """Insere um novo registro financeiro."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO transacoes (usuario, tipo, categoria, valor, descricao_original)
        VALUES (?, ?, ?, ?, ?)
    ''', (usuario, tipo, categoria, valor, descricao))
    conn.commit()
    conn.close()

def obter_resumo_geral():
    conn = get_connection()

    query = """
        SELECT t.tipo, t.categoria, t.valor
        FROM transacoes t
        JOIN categorias c ON t.categoria = c.nome
        WHERE c.vigente = 1
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return "Nenhum dado encontrado."

    entradas = df[df['tipo'] == 'entrada']['valor'].sum()
    saidas = df[df['tipo'] == 'saida']['valor'].sum()
    saldo_total = entradas - saidas

    por_categoria = df.groupby('categoria')['valor'].sum().to_dict()

    return {
        "saldo_total": saldo_total,
        "detalhe_categorias": por_categoria
    }
def obter_extrato_mes_atual():
    """Retorna os dados do mês atual apenas com categorias ATIVAS."""
    conn = get_connection()
    mes_atual = datetime.now().strftime('%Y-%m')

    query = f"""
        SELECT t.usuario, t.tipo, t.categoria, t.valor
        FROM transacoes t
        JOIN categorias c ON t.categoria = c.nome
        WHERE strftime('%Y-%m', t.data) = '{mes_atual}'
        AND c.vigente = 1
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    return df
