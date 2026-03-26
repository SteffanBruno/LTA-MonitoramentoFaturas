import sys
import sqlite3
import webbrowser
import os
from datetime import datetime
from dateutil.relativedelta import relativedelta
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLineEdit, QDoubleSpinBox, QDateEdit, QSpinBox,
                             QComboBox, QCheckBox, QPushButton, 
                             QTableWidget, QTableWidgetItem, QTabWidget, 
                             QLabel, QMessageBox, QSystemTrayIcon, QMenu, QHeaderView,
                             QAbstractItemView, QTreeWidget, QTreeWidgetItem)
from PySide6.QtCore import Qt, QDate, QTimer
from PySide6.QtGui import QIcon, QColor, QPixmap

# Adicionado primeiro uma funçao para gerenciar o caminho dos arquivos para quando o script for transformado em .exe
def resource_path(relative_path):
    try:
        # Aqui fazemos com que PyInstaller crie uma pasta temporária e armazene o caminho em _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Criamos o banco de dados e a tabela caso ainda nao existam
def configurar_banco():
    nome_arquivo = 'faturas.db'
    conn = sqlite3.connect(nome_arquivo)
    cursor = conn.cursor()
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
    conn.commit()
    conn.close()

# importante para criar uma conexao com o banco de dados, facilitando o acesso dos dados poe nome de coluna (Row)
def conectar():
    conn = sqlite3.connect('faturas.db')
    conn.row_factory = sqlite3.Row
    return conn

# uma conversao simples ja que foi utilizade SQL lite é a conversao de padroes de data internacional para o brasileiro
def formatar_data_br(data_iso):
    try:
        dt = datetime.strptime(data_iso, '%Y-%m-%d')
        return dt.strftime('%d/%m/%Y')
    except:
        return data_iso

class JanelaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("LTA - Gestão de Faturas")
        self.resize(1250, 800)
        
        # Definimos o icone janela
        caminho_logo_ico = resource_path("logo.ico")
        self.setWindowIcon(QIcon(caminho_logo_ico))
        
        # configuraçao para adicionar o icone na bandeja do sistema
        self.setup_tray()
        
        # Aqui criamos as abas
        self.abas = QTabWidget()
        self.setCentralWidget(self.abas)
        
        self.aba_pendentes = QWidget()
        self.aba_cadastro = QWidget()
        self.aba_historico = QWidget()
        
        self.abas.addTab(self.aba_pendentes, "Controle de Impressão")
        self.abas.addTab(self.aba_cadastro, "Novo Lançamento")
        self.abas.addTab(self.aba_historico, "Histórico Agrupado")
        
        self.init_aba_cadastro()
        self.init_aba_pendentes()
        self.init_aba_historico()
        
        # Aplicaçao do CSS e dados visuais
        self.aplicar_estilos()
        self.atualizar_tabelas()

        # Configuração do Timer para notificações automáticas em segundo plano
        self.timer_notificacao = QTimer(self)
        self.timer_notificacao.timeout.connect(self.verificar_alertas_notificacao)
        self.timer_notificacao.start(3600000) # Verifica a cada 1 hora
        
        # Uma verificação inicial após 5 segundos da abertura
        QTimer.singleShot(5000, self.verificar_alertas_notificacao)

    # tTodo o designe dark mode do projeto
    def aplicar_estilos(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #121212; }
            QTabWidget::pane { border: 1px solid #333; background: rgba(30, 30, 30, 0.8); }
            QTabBar::tab { padding: 10px 20px; font-weight: bold; color: white; border-top-left-radius: 8px; border-top-right-radius: 8px; }
            QTabBar::tab:selected { background-color: #333; border-bottom: 2px solid #2980b9; }
            QTableWidget, QTreeWidget { background-color: transparent; color: #e0e0e0; gridline-color: #333; border: 1px solid #444; }
            QHeaderView::section { background-color: #2c3e50; color: white; padding: 5px; border: 1px solid #1a252f; }
            QLineEdit, QDoubleSpinBox, QSpinBox, QDateEdit, QComboBox { background-color: #2b2b2b; color: white; border: 1px solid #444; padding: 5px; }
            QLabel { color: #bbb; }
        """)

    # Padronizando as tabelas e colunas
    def configurar_tabela(self, tabela):
        tabela.setColumnCount(8)
        tabela.setHorizontalHeaderLabels(["ID", "Categoria", "Fornecedor", "Valor", "Vencimento", "Link/Obs", "Status/Prazo", "Ações"])
        tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tabela.cellClicked.connect(self.abrir_link_celula)

    # Elementos para as abas visualizaçao/Impressao
    def init_aba_pendentes(self):
        layout = QVBoxLayout()
        layout.addWidget(QLabel("<b><font color='#27ae60' size='4'>DOCUMENTOS PARA IMPRESSÃO (MÊS ATUAL)</font></b>"))
        self.tabela_pendente = QTableWidget()
        self.configurar_tabela(self.tabela_pendente)
        layout.addWidget(self.tabela_pendente)
        
        layout.addSpacing(10)
        
        # Adicionado um botao para esconder as faturas futuras para que nao haja mescla com as do mês atual
        self.btn_toggle_futuras = QPushButton("Exibir Faturas Aguardando Próximo Mês")
        self.btn_toggle_futuras.setCheckable(True)
        self.btn_toggle_futuras.setStyleSheet("background-color: #34495e; color: white; padding: 8px; border-radius: 4px;")
        self.btn_toggle_futuras.clicked.connect(self.toggle_futuras)
        layout.addWidget(self.btn_toggle_futuras)

        self.container_futuras = QWidget()
        layout_futuras = QVBoxLayout(self.container_futuras)
        layout_futuras.setContentsMargins(0, 5, 0, 0)
        
        layout_futuras.addWidget(QLabel("<b><font color='#f39c12' size='4'>⏭ AGUARDANDO PRÓXIMO MÊS</font></b>"))
        self.tabela_futuras = QTableWidget()
        self.configurar_tabela(self.tabela_futuras)
        layout_futuras.addWidget(self.tabela_futuras)
        
        self.container_futuras.setVisible(False) 
        layout.addWidget(self.container_futuras)
        
        self.aba_pendentes.setLayout(layout)

    # Lógica usada para mostrar e esconder as faturas futuras
    def toggle_futuras(self):
        visivel = self.btn_toggle_futuras.isChecked()
        self.container_futuras.setVisible(visivel)
        self.btn_toggle_futuras.setText("Ocultar Faturas Futuras" if visivel else " Exibir Faturas Aguardando Próximo Mês")

    # Esta é a segunda aba que é usada para a criação de formulario dos boletos
    def init_aba_cadastro(self):
        layout = QVBoxLayout()
        self.input_nome = QLineEdit()
        self.input_valor = QDoubleSpinBox()
        self.input_valor.setMaximum(999999.99)
        self.input_categoria = QComboBox()
        self.input_categoria.addItems(["Informática / Telefonia", "Aluguel de Equipamentos", "Compra de Produtos"])
        self.input_venc = QDateEdit(QDate.currentDate())
        self.input_venc.setCalendarPopup(True)
        self.input_venc.setDisplayFormat("dd/MM/yyyy") 
        self.input_alerta = QSpinBox()
        self.input_alerta.setRange(1, 30)
        self.input_alerta.setValue(7) 
        self.input_recorrente = QCheckBox("Gerar automaticamente para o próximo mês ao confirmar")
        self.input_comentario = QLineEdit()
        self.input_comentario.setPlaceholderText("Cole aqui o link do site ou observações...")

        btn = QPushButton("Cadastrar Documento")
        btn.setMinimumHeight(45) 
        btn.setStyleSheet("background-color: #2980b9; color: white; font-weight: bold; font-size: 14px; border-radius: 5px;")
        btn.clicked.connect(self.salvar_dados)
        
        layout.addWidget(QLabel("Fornecedor / Nome:"))
        layout.addWidget(self.input_nome)
        layout.addWidget(QLabel("Tipo de Fatura:"))
        layout.addWidget(self.input_categoria)
        layout.addWidget(QLabel("Valor (R$):"))
        layout.addWidget(self.input_valor)
        layout.addWidget(QLabel("Data de Vencimento:"))
        layout.addWidget(self.input_venc)
        layout.addWidget(QLabel("Link do Boleto / Comentário:"))
        layout.addWidget(self.input_comentario)
        layout.addWidget(QLabel("Notificar quantos dias antes (Regra de Impressão):"))
        layout.addWidget(self.input_alerta)
        layout.addWidget(self.input_recorrente)
        layout.addWidget(btn)
        layout.addStretch()
        self.aba_cadastro.setLayout(layout)

    # Aqui criamos a estrutura dos historicos que sao agrupadas por fornecedor para uma melhor visualização 
    def init_aba_historico(self):
        layout = QVBoxLayout()
        self.tabela_historico = QTreeWidget()
        self.tabela_historico.setColumnCount(6)
        self.tabela_historico.setHeaderLabels(["ID / Fatura", "Tipo", "Valor", "Vencimento", "Link/Obs", "Impresso em:"])
        self.tabela_historico.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela_historico.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela_historico.itemClicked.connect(self.abrir_link_arvore)
        layout.addWidget(self.tabela_historico)
        self.aba_historico.setLayout(layout)

    # Essencial para inserir as informaçoes do formulario no banco de dados 
    def salvar_dados(self):
        try:
            conn = conectar()
            cursor = conn.cursor()
            cursor.execute('''INSERT INTO faturas (nome, valor, vencimento, alerta_dias, categoria, recorrente, status, comentario) 
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', 
                           (self.input_nome.text(), self.input_valor.value(), 
                            self.input_venc.date().toString("yyyy-MM-dd"), # Salva em ISO para que a ordenação fique correta
                            self.input_alerta.value(), self.input_categoria.currentText(),
                            1 if self.input_recorrente.isChecked() else 0, 'Pendente', self.input_comentario.text()))
            conn.commit()
            conn.close()
            QMessageBox.information(self, "LTA", "Documento cadastrado!")
            self.input_nome.clear()
            self.input_comentario.clear()
            self.atualizar_tabelas() 
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao salvar: {e}")

    # Consultamos  o banco e distribuimos os dados entre as tabelas de Pendentes, Futuras e Histórico
    def atualizar_tabelas(self):
        conn = conectar()
        cursor = conn.cursor()
        
        hoje = datetime.now().date()
        ultimo_dia_mes = (datetime.now() + relativedelta(day=31)).date()
        
        cursor.execute("SELECT * FROM faturas WHERE status = 'Pendente' ORDER BY vencimento ASC")
        rows = cursor.fetchall()
        
        mes_atual = []
        futuras = []
        
        # Adicionado este filtro para as faturas que sao desse mes e as que sao do mes seguinte
        for r in rows:
            venc = datetime.strptime(r['vencimento'], '%Y-%m-%d').date()
            if venc <= ultimo_dia_mes:
                mes_atual.append(r)
            else:
                futuras.append(r)
        
        self.preencher_tabela(self.tabela_pendente, mes_atual, pendente=True)
        self.preencher_tabela(self.tabela_futuras, futuras, pendente=True)
        
        # Usamos isso para a busca do que ja foi impresso
        cursor.execute("SELECT * FROM faturas WHERE status = 'Impresso' ORDER BY nome ASC, vencimento DESC")
        rows_h = cursor.fetchall()
        self.preencher_tabela_historico(rows_h)
        conn.close()

    # Preenchemos a aba de historico no padrao  Pai/Filho
    def preencher_tabela_historico(self, rows):
        self.tabela_historico.clear()
        grupos = {}

        for row in rows:
            nome_fornecedor = row['nome']
            if nome_fornecedor not in grupos:
                item_pai = QTreeWidgetItem(self.tabela_historico)
                item_pai.setText(0, f"{nome_fornecedor}")
                item_pai.setBackground(0, QColor("#2c3e50"))
                f_pai = item_pai.font(0)
                f_pai.setBold(True)
                item_pai.setFont(0, f_pai)
                grupos[nome_fornecedor] = item_pai

            item_filho = QTreeWidgetItem(grupos[nome_fornecedor])
            item_filho.setText(0, f"ID: {row['id']}")
            item_filho.setText(1, row['categoria'])
            item_filho.setText(2, f"R$ {row['valor']:.2f}")
            item_filho.setText(3, formatar_data_br(row['vencimento']))
            
            texto_coment = str(row['comentario'] or "")
            item_filho.setText(4, texto_coment)
            if texto_coment.startswith("http"):
                item_filho.setForeground(4, QColor("#3498db"))
                f = item_filho.font(4)
                f.setUnderline(True)
                item_filho.setFont(4, f)
                
            item_filho.setText(5, row['data_impressao'] or "N/A")

    # Utilizado para ter notificaçao visual dos prasos, se esta atrasado ou perto do vencimento
    def preencher_tabela(self, tabela, rows, pendente):
        tabela.setRowCount(len(rows))
        hoje = datetime.now().date()
        for i, row in enumerate(rows):
            tabela.setItem(i, 0, QTableWidgetItem(str(row['id'])))
            tabela.setItem(i, 1, QTableWidgetItem(row['categoria']))
            tabela.setItem(i, 2, QTableWidgetItem(row['nome']))
            tabela.setItem(i, 3, QTableWidgetItem(f"R$ {row['valor']:.2f}"))
            tabela.setItem(i, 4, QTableWidgetItem(formatar_data_br(row['vencimento'])))
            
            texto_coment = str(row['comentario'] or "")
            item_coment = QTableWidgetItem(texto_coment)
            if texto_coment.startswith("http"):
                item_coment.setForeground(QColor("#3498db"))
                font = item_coment.font()
                font.setUnderline(True)
                item_coment.setFont(font)
            tabela.setItem(i, 5, item_coment)
            
            if pendente:
                venc = datetime.strptime(row['vencimento'], '%Y-%m-%d').date()
                dias_faltando = (venc - hoje).days
                alerta = row['alerta_dias']
                
                item_prazo = QTableWidgetItem(f"{dias_faltando} dias")
                if dias_faltando <= 0:
                    item_prazo.setBackground(QColor("#c0392b"))
                elif dias_faltando <= alerta:
                    item_prazo.setBackground(QColor("#d35400"))
                
                # Container de botoes dentro da celula tabela que utilizamos
                container = QWidget()
                layout_btn = QHBoxLayout(container)
                layout_btn.setContentsMargins(5, 2, 5, 2)
                layout_btn.setSpacing(5)

                btn_print = QPushButton("Confirmar")
                btn_cancel = QPushButton("Encerrar")
                
                btn_print.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold; padding: 5px;")
                btn_cancel.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 5px;")
                
                # Coloquei para desabilitar o botao caso ainda nao esteja no prazo de impressao, assim evita clicks acidentais
                if dias_faltando > alerta:
                    btn_print.setEnabled(False)
                    btn_print.setStyleSheet("background-color: #bdc3c7; color: white;")
                
                # Utilizei lambda para conectar os botoes
                btn_print.clicked.connect(lambda ch, id=row['id']: self.confirmar_impressao(id))
                btn_cancel.clicked.connect(lambda ch, id=row['id']: self.cancelar_recorrencia(id))
                
                layout_btn.addWidget(btn_print)
                layout_btn.addWidget(btn_cancel)
                
                tabela.setItem(i, 6, item_prazo)
                tabela.setCellWidget(i, 7, container)
                tabela.setRowHeight(i, 45)

    # Ativaçao do link externo, o ideal é que todas as faturas tenha um acesso por link
    def abrir_link_celula(self, row, column):
        if column == 5:
            tabela = self.sender()
            item = tabela.item(row, column)
            if item and item.text().startswith("http"):
                webbrowser.open(item.text())

    def abrir_link_arvore(self, item, column):
        if column == 4:
            texto = item.text(column)
            if texto.startswith("http"):
                webbrowser.open(texto)

    # utilizado para marcar a fatura como impressa e se for  recorrente ja é criado a do mês seguinte
    def confirmar_impressao(self, id_fatura):
        conn = conectar()
        cursor = conn.cursor()
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        fatura = cursor.execute("SELECT * FROM faturas WHERE id = ?", (id_fatura,)).fetchone()
        cursor.execute("UPDATE faturas SET status = 'Impresso', data_impressao = ? WHERE id = ?", (agora, id_fatura))
        
        # Lógica de recorrência é a de somar 1 mês partir à partir  data de vencimento atual
        if fatura['recorrente'] == 1:
            data_venc = datetime.strptime(fatura['vencimento'], '%Y-%m-%d').date()
            proxima = data_venc + relativedelta(months=1)
            cursor.execute('''INSERT INTO faturas (nome, valor, vencimento, alerta_dias, categoria, recorrente, status, comentario) 
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', 
                           (fatura['nome'], fatura['valor'], proxima.strftime('%Y-%m-%d'), 
                            fatura['alerta_dias'], fatura['categoria'], 1, 'Pendente', fatura['comentario']))
        conn.commit()
        conn.close()
        self.atualizar_tabelas()

    # Serve para cancelar a recorrencia do boleto
    def cancelar_recorrencia(self, id_fatura):
        msg = QMessageBox.question(self, "Encerrar Contrato", 
                                  "Deseja encerrar este boleto? Ele sairá da lista de pendentes.",
                                  QMessageBox.Yes | QMessageBox.No)
        if msg == QMessageBox.Yes:
            conn = conectar()
            cursor = conn.cursor()
            cursor.execute("UPDATE faturas SET status = 'Encerrado' WHERE id = ?", (id_fatura,))
            conn.commit()
            conn.close()
            self.atualizar_tabelas()

    # Função para verificar faturas e gerar notificações nativas do sistema
    def verificar_alertas_notificacao(self):
        try:
            conn = conectar()
            cursor = conn.cursor()
            hoje = datetime.now().date()
            
            cursor.execute("SELECT nome, vencimento, alerta_dias FROM faturas WHERE status = 'Pendente'")
            rows = cursor.fetchall()
            
            faturas_em_alerta = []
            for r in rows:
                venc = datetime.strptime(r['vencimento'], '%Y-%m-%d').date()
                dias_faltando = (venc - hoje).days
                if 0 <= dias_faltando <= r['alerta_dias']:
                    faturas_em_alerta.append(r['nome'])
            
            if faturas_em_alerta:
                msg = f"Você tem {len(faturas_em_alerta)} fatura(s) próximas do vencimento ou prontas para impressão!"
                self.tray_icon.showMessage(
                    "LTA - Alerta de Faturas",
                    msg,
                    QSystemTrayIcon.Information,
                    5000
                )
            conn.close()
        except Exception as e:
            print(f"Erro na verificação de notificações: {e}")

    # Criei aqui para ter o controle do comportamento do meu icone de bandeja
    def setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        caminho_logo_ico = resource_path("logo.ico")
        self.tray_icon.setIcon(QIcon(caminho_logo_ico))
        
        # Conecta o clique no ícone para restaurar a janela principal
        self.tray_icon.activated.connect(self.ao_clicar_no_tray)
        
        menu = QMenu()
        menu.addAction("Abrir").triggered.connect(self.showNormal)
        menu.addAction("Sair").triggered.connect(QApplication.instance().quit)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.show()

    def ao_clicar_no_tray(self, motivo):
        if motivo == QSystemTrayIcon.Trigger: # Clique simples
            if self.isVisible():
                self.hide()
            else:
                self.showNormal()
                self.activateWindow()

    def closeEvent(self, event):
        self.hide()
        event.ignore()

if __name__ == "__main__":
    configurar_banco()
    app = QApplication(sys.argv)
    
    # Finalizei colocando a opçao de minimizar no botao de fechar e manter o app em segundo plano
    app.setQuitOnLastWindowClosed(False) 
    window = JanelaPrincipal()
    window.show()
    sys.exit(app.exec())