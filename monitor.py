import sys
import pyqtgraph as pg
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from sensor_esp32 import SensorESP32

# ==============================================================================
# CONFIGURAÇÃO VISUAL (PyQtGraph)
# ==============================================================================
app = QApplication(sys.argv)
janela = pg.GraphicsLayoutWidget(show=True, title="Monitor de Instrumentação")
janela.resize(800, 600)

grafico = janela.addPlot(title="Sinal Bruto do Sensor (Tempo Real)")
grafico.setYRange(0, 4095) 
grafico.showGrid(x=True, y=True)
grafico.setLabel('left', 'Amplitude', units='V (Bits)')
grafico.setLabel('bottom', 'Tempo', units='Amostras')

curva = grafico.plot(pen=pg.mkPen('y', width=2))

# ==============================================================================
# MEMÓRIA E COMUNICAÇÃO
# ==============================================================================
tamanho_janela = 300
dados_y = [0] * tamanho_janela

def receber_dado(valor):
    """Callback: Esta função é chamada pela Thread do Sensor sempre que chega um número."""
    global dados_y
    dados_y.append(valor)
    dados_y = dados_y[1:]

def desenhar_tela():
    """Relógio da GUI: Apenas pega na memória atualizada e desenha na tela."""
    curva.setData(dados_y)

# ==============================================================================
# INICIALIZAÇÃO DO SISTEMA
# ==============================================================================
# 1. Instancia e liga o hardware
sensor = SensorESP32(porta='COM3')
sensor.registrar_callback(receber_dado)
sensor.iniciar()

# Se o sensor não ligou, não faz sentido abrir o gráfico
if not sensor.rodando:
    sys.exit()

# 2. Liga o relógio de desenho (50 FPS = 20 milissegundos)
timer = QTimer()
timer.timeout.connect(desenhar_tela)
timer.start(20)

# 3. Mantém a janela aberta e garante que o sensor desliga ao fechar no 'X'
if __name__ == '__main__':
    execucao = app.exec_()
    sensor.parar()
    sys.exit(execucao)