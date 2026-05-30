import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from sensor_esp32 import SensorESP32
from view_monitor_inst import ViewMonitor

# ==============================================================================
# VARIÁVEIS GLOBAIS DE MEMÓRIA
# ==============================================================================
tamanho_janela = 300
dados_brutos = [0] * tamanho_janela
rodando = False

# ==============================================================================
# LÓGICA / CONTROLLER
# ==============================================================================
def receber_dado(valor):
    """Callback do Sensor: Adiciona o número limpo à memória se o botão INICIAR foi pressionado."""
    global dados_brutos
    if rodando:
        dados_brutos.append(valor)
        dados_brutos = dados_brutos[1:]

def atualizar_tela():
    """Relógio do GUI: Pede à View para se desenhar com a memória atual."""
    if rodando:
        view.atualizar_graficos(dados_brutos)

# --- Callbacks dos Botões ---
def on_btn_iniciar():
    global rodando
    rodando = True
    view.btn_iniciar.setText("MONITORANDO")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; color: white;")
    print("[SISTEMA] Monitoramento Iniciado.")

def on_btn_parar():
    global rodando
    rodando = False
    print("[SISTEMA] Parando monitoramento...")
    sensor.parar()
    app.quit() # Fecha a janela em segurança

# ==============================================================================
# INICIALIZAÇÃO
# ==============================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # 1. Configura os callbacks que a View vai chamar
    callbacks = {
        'btn_iniciar': on_btn_iniciar,
        'btn_parar': on_btn_parar
    }
    
    config_iniciais = {} # Usará os padrões definidos na View
    
    # 2. Instancia a View (Interface Gráfica)
    view = ViewMonitor(callbacks, config_iniciais)
    view.show()
    
    # 3. Instancia o Sensor e liga a escuta na porta COM3
    sensor = SensorESP32(porta='COM3')
    sensor.registrar_callback(receber_dado)
    sensor.iniciar()
    
    # 4. Liga o relógio interno (50 fps = 20ms)
    timer = QTimer()
    timer.timeout.connect(atualizar_tela)
    timer.start(20)
    
    # 5. Inicia o loop da aplicação
    execucao = app.exec_()
    sensor.parar()
    sys.exit(execucao)