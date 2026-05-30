import pyqtgraph as pg
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, 
                             QPushButton, QLabel, QLineEdit, QProgressBar, 
                             QFrame)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

class ViewMonitor(QWidget):
    def __init__(self, callbacks, config_iniciais):
        super().__init__()
        self.callbacks = callbacks
        self.config = config_iniciais
        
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
        
        # 1. Barra Respiratória (Estreita e com margem)
        container_barra = QVBoxLayout()
        container_barra.setContentsMargins(0, 30, 0, 30) # Encolhe um pouco verticalmente
        self.barra_resp = QProgressBar()
        self.barra_resp.setOrientation(Qt.Vertical)
        self.barra_resp.setValue(0)
        self.barra_resp.setTextVisible(False)
        self.barra_resp.setFixedWidth(25) # Tranca a largura
        self.barra_resp.setStyleSheet("QProgressBar { background-color: #222222; border: none; } QProgressBar::chunk { background-color: #338855; }")
        
        lbl_100 = QLabel("100%"); lbl_100.setAlignment(Qt.AlignCenter)
        lbl_0 = QLabel("0%"); lbl_0.setAlignment(Qt.AlignCenter)
        container_barra.addWidget(lbl_100)
        container_barra.addWidget(self.barra_resp, alignment=Qt.AlignHCenter)
        container_barra.addWidget(lbl_0)
        layout_sup.addLayout(container_barra) 
        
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
        self.frame_bpm.setStyleSheet("background-color: gray; border: 1px solid black;")
        v_bpm = QVBoxLayout(self.frame_bpm)
        v_bpm.setContentsMargins(15, 15, 15, 15)
        
        r1_bpm = QHBoxLayout()
        lbl_bpm_t = QLabel("BPM:"); lbl_bpm_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_rpm_t = QLabel("RPM (s):"); lbl_rpm_t.setFont(QFont("Arial", 9, QFont.Bold))
        r1_bpm.addWidget(lbl_bpm_t); r1_bpm.addStretch(); r1_bpm.addWidget(lbl_rpm_t)
        
        r2_bpm = QHBoxLayout()
        self.lbl_bpm = QLabel("59"); self.lbl_bpm.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_rpm = QLabel("8.333"); self.lbl_rpm.setFont(QFont("Arial", 12, QFont.Bold))
        r2_bpm.addWidget(self.lbl_bpm); r2_bpm.addStretch(); r2_bpm.addWidget(self.lbl_rpm)
        
        r3_bpm = QHBoxLayout()
        lbl_modo_t = QLabel("MODO:"); lbl_modo_t.setFont(QFont("Arial", 9, QFont.Bold))
        r3_bpm.addWidget(lbl_modo_t); r3_bpm.addStretch()
        
        r4_bpm = QHBoxLayout()
        self.lbl_modo = QLabel("LIVRE"); self.lbl_modo.setFont(QFont("Arial", 11, QFont.Bold))
        r4_bpm.addWidget(self.lbl_modo); r4_bpm.addStretch()
        
        v_bpm.addLayout(r1_bpm); v_bpm.addLayout(r2_bpm)
        v_bpm.addStretch() 
        v_bpm.addLayout(r3_bpm); v_bpm.addLayout(r4_bpm)
        
        # --- HUD Baixo (RR / AMP / DFA) ---
        self.frame_rr = QFrame()
        self.frame_rr.setMaximumWidth(largura_max_hud)
        self.frame_rr.setMinimumHeight(180)
        self.frame_rr.setStyleSheet("background-color: gray; border: 1px solid black;")
        v_rr = QVBoxLayout(self.frame_rr)
        v_rr.setContentsMargins(15, 15, 15, 15)
        
        r1_rr = QHBoxLayout()
        lbl_rr_t = QLabel("RR (s):"); lbl_rr_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_amp_t = QLabel("AMP (V):"); lbl_amp_t.setFont(QFont("Arial", 9, QFont.Bold))
        r1_rr.addWidget(lbl_rr_t); r1_rr.addStretch(); r1_rr.addWidget(lbl_amp_t)
        
        r2_rr = QHBoxLayout()
        self.lbl_rr = QLabel("1.010"); self.lbl_rr.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_amp = QLabel("1.260"); self.lbl_amp.setFont(QFont("Arial", 12, QFont.Bold))
        r2_rr.addWidget(self.lbl_rr); r2_rr.addStretch(); r2_rr.addWidget(self.lbl_amp)
        
        r3_rr = QHBoxLayout()
        lbl_dfa_t = QLabel("DFA a1:"); lbl_dfa_t.setFont(QFont("Arial", 9, QFont.Bold))
        lbl_med_t = QLabel("MED (V):"); lbl_med_t.setFont(QFont("Arial", 9, QFont.Bold))
        r3_rr.addWidget(lbl_dfa_t); r3_rr.addStretch(); r3_rr.addWidget(lbl_med_t)
        
        r4_rr = QHBoxLayout()
        self.lbl_dfa = QLabel("0.90"); self.lbl_dfa.setFont(QFont("Arial", 12, QFont.Bold))
        self.lbl_med = QLabel("1.601"); self.lbl_med.setFont(QFont("Arial", 12, QFont.Bold))
        r4_rr.addWidget(self.lbl_dfa); r4_rr.addStretch(); r4_rr.addWidget(self.lbl_med)
        
        v_rr.addLayout(r1_rr); v_rr.addLayout(r2_rr)
        v_rr.addStretch()
        v_rr.addLayout(r3_rr); v_rr.addLayout(r4_rr)
        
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
        
        layout_inf.addLayout(self._criar_input("Tempo (s)", self.config.get('tempo', '10.0')))
        layout_inf.addLayout(self._criar_input("Pausa:", self.config.get('pausa', '1.0')))
        layout_inf.addLayout(self._criar_input("Ciclos", self.config.get('ciclos', '5')))
        
        layout_inf.addSpacing(20) 
        
        self.btn_iniciar = self._criar_botao("INICIAR", "#338855", self.callbacks.get('btn_iniciar')) 
        self.btn_modo = self._criar_botao("Modo: Livre", "#e1e1e1", None)
        layout_inf.addWidget(self.btn_iniciar, stretch=2)
        layout_inf.addWidget(self.btn_modo, stretch=2)
        
        layout_inf.addSpacing(20) 
        
        layout_inf.addLayout(self._criar_input("Minutos", self.config.get('duracao', '2.0')))
        
        self.btn_salvar = self._criar_botao("GRAVAR", "#33b5e5", None)
        self.btn_report = self._criar_botao("REPORT", "#ffff66", None)
        self.btn_parar = self._criar_botao("PARAR", "#ff3333", self.callbacks.get('btn_parar'))
        
        layout_inf.addWidget(self.btn_salvar, stretch=2)
        layout_inf.addWidget(self.btn_report, stretch=2)
        layout_inf.addWidget(self.btn_parar, stretch=2)
        
        layout_principal.addLayout(layout_inf)

    def _criar_input(self, titulo, valor_inicial):
        layout = QVBoxLayout()
        lbl = QLabel(f"<b>{titulo}</b>"); lbl.setAlignment(Qt.AlignCenter)
        caixa = QLineEdit(valor_inicial); caixa.setAlignment(Qt.AlignCenter)
        caixa.setFixedWidth(55)
        layout.addWidget(lbl); layout.addWidget(caixa)
        return layout

    def _criar_botao(self, texto, cor, callback):
        btn = QPushButton(texto)
        btn.setMinimumHeight(40)
        btn.setStyleSheet(f"background-color: {cor}; font-weight: bold; border: 1px solid black;")
        if callback: btn.clicked.connect(callback)
        return btn

    def atualizar_graficos(self, dados_y_brutos):
        self.curva_bruta.setData(dados_y_brutos)