import sys
import serial
import pyqtgraph as pg
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

# 1. Tenta abrir a conexão com o ESP32 (Garanta que a IDE do Arduino está fechada!)
try:
    porta = serial.Serial('COM3', 115200, timeout=0.1)
except Exception as e:
    print(f"Erro ao abrir a porta COM3: {e}")
    print("Verifique se o ESP32 está conectado e se a IDE do Arduino está fechada.")
    sys.exit()

# 2. Configura a Interface Gráfica
app = QApplication(sys.argv)
janela = pg.GraphicsLayoutWidget(show=True, title="Monitor de Instrumentação")
janela.resize(800, 600)

# 3. Configura o visual do Gráfico
grafico = janela.addPlot(title="Sinal Bruto do Sensor (Tempo Real)")
grafico.setYRange(0, 4095) # O limite máximo do ESP32 é 4095
grafico.showGrid(x=True, y=True)
grafico.setLabel('left', 'Amplitude', units='V (Bits)')
grafico.setLabel('bottom', 'Tempo', units='Amostras')

# Cria a linha que vai ser desenhada (cor amarela, espessura 2)
curva = grafico.plot(pen=pg.mkPen('y', width=2))

# 4. Variáveis para guardar os dados
tamanho_janela = 300 # Quantos pontos mostrar na tela ao mesmo tempo
dados_y = [0] * tamanho_janela

# 5. Função que corre em loop para ler o cabo USB e atualizar a linha
def atualizar_grafico():
    global dados_y
    try:
        # Se há dados na porta serial
        if porta.in_waiting > 0:
            # Lê a linha e converte para texto
            linha = porta.readline().decode('utf-8').strip()
            
            # Garante que é um número antes de tentar desenhar
            if linha.isdigit():
                valor = int(linha)
                
                # Adiciona o novo valor no final da lista e remove o mais antigo no início
                dados_y.append(valor)
                dados_y = dados_y[1:]
                
                # Atualiza o gráfico na tela
                curva.setData(dados_y)
    except Exception as e:
        pass # Ignora erros de leitura de lixo na serial

# 6. Cria um relógio interno que dispara a função de atualização a cada 20 milissegundos
timer = QTimer()
timer.timeout.connect(atualizar_grafico)
timer.start(20)

# 7. Inicia a aplicação e mantém a janela aberta
if __name__ == '__main__':
    sys.exit(app.exec_())