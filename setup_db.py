import sqlite3

def configurar_banco():
    nome_arquivo = 'faturas.db'
    
    conn = sqlite3.connect(nome_arquivo)
    cursor = conn.cursor()
    
    # 1. Cria a tabela base (caso ela ainda não exista)
    # Note que adicionei 'comentario TEXT' ao final
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS faturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            valor REAL NOT NULL,
            vencimento TEXT NOT NULL,
            alerta_dias INTEGER DEFAULT 7,
            categoria TEXT NOT NULL,
            recorrente INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Pendente',
            data_impressao TEXT,
            comentario TEXT
        )
    ''')
    
    # 2. SEGURANÇA: Se o banco já existia antes, a coluna 'comentario' pode estar faltando.
    # Este comando tenta adicioná-la sem apagar seus dados antigos.
    try:
        cursor.execute('ALTER TABLE faturas ADD COLUMN comentario TEXT')
        print("ℹ️ Coluna 'comentario' adicionada com sucesso.")
    except sqlite3.OperationalError:
        # Se cair aqui, é porque a coluna já existe, então não fazemos nada.
        print("ℹ️ A coluna 'comentario' já existe, nada a alterar.")
    
    conn.commit()
    conn.close()
    print("✅ Banco 'faturas.db' atualizado e pronto para links clicáveis!")

if __name__ == "__main__":
    configurar_banco()