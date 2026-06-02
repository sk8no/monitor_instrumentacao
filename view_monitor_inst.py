#view_monitor_inst.py
import os
import pyqtgraph as pg
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, 
                             QPushButton, QLabel, QLineEdit, QProgressBar, 
                             QFrame, QFileDialog)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

class ViewMonitor(QWidget):
    def __init__(self, callbacks, config_iniciais):
        super().__init__()
        self.callbacks = callbacks
        self.config = config_iniciais
        self.inputs = {}
        
        self.setWindowTitle("Monitor Live - Instrumentação")
        self.resize(1300, 750) 
        self.setStyleSheet("background-color: white;")
        
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(30, 30, 30, 20) 
        
        # ==============================================================================
        # PARTE SUPERIOR (Barra, Gráficos, HUD)
        # ==============================================================================
        layout_sup = QHBoxLayout()
        layout_sup.setSpacing(15)
                
        # 2. Gráficos (Independentes e Customizáveis)
        layout_graficos = QVBoxLayout() 
        layout_graficos.setContentsMargins(20, 10, 30, 10) # Margens da área inteira de gráficos
        layout_graficos.setSpacing(25) # Distância vertical ENTRE o gráfico de cima e o de baixo

        # --- CONTAINER DO GRÁFICO SUPERIOR (PPG) ---
        container_ppg = QVBoxLayout()
        container_ppg.setContentsMargins(0, 0, 0, 0) # Ajuste fino: Margens exclusivas do PPG
        
        self.ax_ppg = pg.PlotWidget(title="PPG") # PlotWidget cria um gráfico solto
        self.ax_ppg.showGrid(x=True, y=True, alpha=0.3)
        self.ax_ppg.setYRange(0, 4095)
        self.curva_bruta = self.ax_ppg.plot(pen=pg.mkPen('y', width=2))
        self.curva_filtro = self.ax_ppg.plot(pen=pg.mkPen('g', width=2))
        self.curva_simulada = self.ax_ppg.plot(pen=pg.mkPen('c', width=2), name="Clone Digital (Python FIR)")

        container_ppg.addWidget(self.ax_ppg)

        # --- CONTAINER DO GRÁFICO INFERIOR (RR / Validação) ---
        container_rr = QVBoxLayout()
        container_rr.setContentsMargins(0, 0, 0, 0) # Ajuste fino: Margens exclusivas do RR
        
        self.ax_rr = pg.PlotWidget(title="Intervalo RR, Amplitude do PPG")
        self.ax_rr.showGrid(x=True, y=True, alpha=0.3)
        self.curva_rr = self.ax_rr.plot(pen=pg.mkPen('m', width=2))
        
        container_rr.addWidget(self.ax_rr)

        # Empilha os dois containers no layout central
        layout_graficos.addLayout(container_ppg)
        layout_graficos.addLayout(container_rr)
        
        layout_sup.addLayout(layout_graficos, stretch=5)
        
        # 3. HUD Lateral (Tamanho travado e alinhado ao centro)
        hud_layout = QVBoxLayout()
        hud_layout.setAlignment(Qt.AlignVCenter) # Impede de inchar até ao teto/chão
        hud_layout.setSpacing(40) # Espaço generoso entre as duas caixas
        
        largura_max_hud = 220 # Trava a largura para não ficar gigante
        
        # --- HUD Cima (BPM / RPM / MODO) ---
        self.frame_bpm = QFrame()
        self.frame_bpm.setMaximumWidth(largura_max_hud)
        self.frame_bpm.setMinimumHeight(180)
        self.frame_bpm.setStyleSheet("background-color: gray;")
        v_bpm = QVBoxLayout(self.frame_bpm)
        v_bpm.setContentsMargins(15, 15, 15, 15)
        
        r1_bpm = QHBoxLayout()
        lbl_bpm_t = QLabel("A"); lbl_bpm_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_rpm_t = QLabel("B"); lbl_rpm_t.setFont(QFont("Arial", 9, QFont.Bold))
        r1_bpm.addWidget(lbl_bpm_t); r1_bpm.addStretch(); r1_bpm.addWidget(lbl_rpm_t)
        
        r2_bpm = QHBoxLayout()
        self.lbl_bpm = QLabel("a"); self.lbl_bpm.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_rpm = QLabel("b"); self.lbl_rpm.setFont(QFont("Arial", 12, QFont.Bold))
        r2_bpm.addWidget(self.lbl_bpm); r2_bpm.addStretch(); r2_bpm.addWidget(self.lbl_rpm)
        
        r3_bpm = QHBoxLayout()
        lbl_modo_t = QLabel("C"); lbl_modo_t.setFont(QFont("Arial", 9, QFont.Bold))
        r3_bpm.addWidget(lbl_modo_t); r3_bpm.addStretch()
        
        r4_bpm = QHBoxLayout()
        self.lbl_modo = QLabel("D"); self.lbl_modo.setFont(QFont("Arial", 11, QFont.Bold))
        r4_bpm.addWidget(self.lbl_modo); r4_bpm.addStretch()
        
        v_bpm.addLayout(r1_bpm)
        v_bpm.addLayout(r2_bpm)
        v_bpm.addSpacing(20)    # Cria um respiro fixo entre as duas informações
        v_bpm.addLayout(r3_bpm)
        v_bpm.addLayout(r4_bpm)
        v_bpm.addStretch()      # A mola no final empurra os 4 elementos para o topo
        
        # --- HUD Baixo (RR / AMP / DFA) ---
        self.frame_rr = QFrame()
        self.frame_rr.setMaximumWidth(largura_max_hud)
        self.frame_rr.setMinimumHeight(180)
        self.frame_rr.setStyleSheet("background-color: gray;")
        v_rr = QVBoxLayout(self.frame_rr)
        v_rr.setContentsMargins(15, 15, 15, 15)
        
        r1_rr = QHBoxLayout()
        lbl_rr_t = QLabel("E"); lbl_rr_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_amp_t = QLabel("F:"); lbl_amp_t.setFont(QFont("Arial", 9, QFont.Bold))
        r1_rr.addWidget(lbl_rr_t); r1_rr.addStretch(); r1_rr.addWidget(lbl_amp_t)
        
        r2_rr = QHBoxLayout()
        self.lbl_rr = QLabel("e"); self.lbl_rr.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_amp = QLabel("f"); self.lbl_amp.setFont(QFont("Arial", 12, QFont.Bold))
        r2_rr.addWidget(self.lbl_rr); r2_rr.addStretch(); r2_rr.addWidget(self.lbl_amp)
        
        r3_rr = QHBoxLayout()
        lbl_dfa_t = QLabel("G"); lbl_dfa_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_med_t = QLabel("H"); lbl_med_t.setFont(QFont("Arial", 9, QFont.Bold))
        r3_rr.addWidget(lbl_dfa_t); r3_rr.addStretch(); r3_rr.addWidget(lbl_med_t)
        
        r4_rr = QHBoxLayout()
        self.lbl_dfa = QLabel("g"); self.lbl_dfa.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_med = QLabel("h"); self.lbl_med.setFont(QFont("Arial", 12, QFont.Bold))
        r4_rr.addWidget(self.lbl_dfa); r4_rr.addStretch(); r4_rr.addWidget(self.lbl_med)
        
        v_rr.addLayout(r1_rr)
        v_rr.addLayout(r2_rr)
        v_rr.addSpacing(20)     # Cria um respiro fixo
        v_rr.addLayout(r3_rr)
        v_rr.addLayout(r4_rr)
        v_rr.addStretch()       # A mola no final empurra os 4 elementos para o topo
        
        hud_layout.addWidget(self.frame_bpm)
        hud_layout.addWidget(self.frame_rr)
        
        layout_sup.addLayout(hud_layout)
        layout_principal.addLayout(layout_sup)
        layout_principal.addSpacing(15)
        
        # ==============================================================================
        # PARTE INFERIOR (Botões e Inputs agrupados)
        # ==============================================================================
        layout_inf = QHBoxLayout()
        layout_inf.setSpacing(10)
        
        layout_inf.addSpacing(20) 
        
        self.btn_iniciar = self._criar_botao("INICIAR", "#338855", self.callbacks.get('btn_iniciar')) 
        self.btn_abrir = self._criar_botao("ABRIR", "#e1e1e1", self.callbacks.get('btn_abrir'))
        layout_inf.addWidget(self.btn_iniciar, stretch=2)
        layout_inf.addWidget(self.btn_abrir, stretch=2)
        
        layout_inf.addSpacing(20) 
        
        layout_inf.addLayout(self._criar_input("Minutos", self.config.get('duracao', '2.0'),'minutos'), stretch=1)
        
        self.btn_gravar = self._criar_botao("GRAVAR", "#33b5e5", self.callbacks.get('btn_gravar'))
        self.btn_salvar = self._criar_botao("SALVAR", "#ffff66", self.callbacks.get('btn_salvar'))
        self.btn_parar = self._criar_botao("PARAR", "#ff3333", self.callbacks.get('btn_parar'))
        
        layout_inf.addWidget(self.btn_gravar, stretch=2)
        layout_inf.addWidget(self.btn_salvar, stretch=2)
        layout_inf.addWidget(self.btn_parar, stretch=2)
        
        layout_principal.addLayout(layout_inf)

        # ==============================================================================
        # BARRA INFERIOR 2 (Controles de Visualização e Ferramentas)
        # ==============================================================================
        layout_inf_2 = QHBoxLayout()
        layout_inf_2.setSpacing(10)
        
        # Adiciona um pequeno recuo inicial para alinhar com a barra de cima
        layout_inf_2.addSpacing(20) 
        
        # Cria o botão e liga ao callback do monitor.py
        self.btn_toggle_fir = self._criar_botao("LIGAR / DESLIGAR FIR", "#2ca02c", self.callbacks.get('btn_toggle_fir'))
        # Um pequeno ajuste visual para manter o texto legível com o fundo verde
        self.btn_toggle_fir.setStyleSheet("background-color: #2ca02c; font-weight: bold; border: 1px solid black; color: white;")
        
        # Adiciona o botão com um peso pequeno
        layout_inf_2.addWidget(self.btn_toggle_fir, stretch=2)
        
        # O PULO DO GATO: Como temos apenas um botão por enquanto, adicionamos uma mola (Stretch) gigante 
        # no final. Isso empurra o nosso botão para a esquerda, mantendo o tamanho dele igual aos de cima, 
        # e deixa o espaço da direita livre e preparado para os futuros botões!
        layout_inf_2.addStretch(9) 
        
        # Empilha a segunda barra no layout principal da janela
        layout_principal.addLayout(layout_inf_2)

    def _criar_input(self, titulo, valor_inicial, chave):
        layout = QVBoxLayout()
        lbl = QLabel(f"<b>{titulo}</b>"); lbl.setAlignment(Qt.AlignCenter)
        caixa = QLineEdit(valor_inicial); caixa.setAlignment(Qt.AlignCenter)
        caixa.setFixedWidth(55)
        layout.addWidget(lbl); layout.addWidget(caixa)
        self.inputs[chave] = caixa
        return layout

    def _criar_botao(self, texto, cor, callback):
        btn = QPushButton(texto)
        btn.setMinimumHeight(40)
        btn.setStyleSheet(f"background-color: {cor}; font-weight: bold; border: 1px solid black;")
        if callback: btn.clicked.connect(callback)
        return btn
    
    def atualizar_botao_gravar(self, texto, cor):
        self.btn_gravar.setText(texto)
        self.btn_gravar.setStyleSheet(f"background-color: {cor}; font-weight: bold; border: 1px solid black;")

    def atualizar_botao_fir(self, ligado):
        if ligado:
            self.btn_toggle_fir.setText("FIR LIGADO")
            self.btn_toggle_fir.setStyleSheet("background-color: #2ca02c; font-weight: bold; border: 1px solid black; color: white;")
        else:
            self.btn_toggle_fir.setText("FIR DESLIGADO")
            self.btn_toggle_fir.setStyleSheet("background-color: #999999; font-weight: bold; border: 1px solid black; color: white;")

    def atualizar_graficos(self, dados_y_brutos, dados_y_filtro=None, dados_y_simulado=None):
        self.curva_bruta.setData(dados_y_brutos)
        
        # Se receber os dados do filtro de hardware, desenha a linha verde
        if dados_y_filtro is not None:
            self.curva_filtro.setData(dados_y_filtro)

        # 3. Atualiza ou apaga o clone digital (Verde)
        if dados_y_simulado is not None:
            self.curva_simulada.setData(dados_y_simulado)
        else:
            self.curva_simulada.setData([])

    def abrir_dialogo_arquivo(self):
        """Abre a janela do sistema para escolher um arquivo .txt."""
        pasta_padrao = os.path.join(os.getcwd(), "saidas_salvas")
        os.makedirs(pasta_padrao, exist_ok=True) # Garante que a pasta existe para não dar erro
        
        caminho, _ = QFileDialog.getOpenFileName(
            self, 
            "Abrir Sinal Salvo", 
            pasta_padrao, 
            "Arquivos de Texto (*.txt)"
        )
        return caminho