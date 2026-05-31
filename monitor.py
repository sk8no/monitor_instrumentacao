import sys
import time
import os
import shutil
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from sensor_esp32 import SensorESP32
from view_monitor_inst import ViewMonitor

# ==============================================================================
# VARIÁVEIS GLOBAIS DE MEMÓRIA
# ==============================================================================
fase = 'espera' # Estados: 'espera', 'monitorando', 'gravando'

# Variáveis de Gravação
FREQ_AMOSTRAGEM = 100.0 # Hz (Mantendo o padrão do Berry: 1 amostra a cada 0.01s)
tamanho_janela = int(10 * FREQ_AMOSTRAGEM) # segundos
dados_brutos = [0] * tamanho_janela

arquivo_log = None
contador_amostras = 0
tempo_inicio_gravacao = 0
duracao_segundos = 120

# ==============================================================================
# LÓGICA / CONTROLLER
# ==============================================================================
def receber_dado(valor):
    """Callback da porta Serial."""
    global dados_brutos, contador_amostras
    if fase in ['monitorando', 'gravando']:
        dados_brutos.append(valor)
        dados_brutos = dados_brutos[1:]
        
        # Lógica de gravação contínua no TXT
        if fase == 'gravando' and arquivo_log is not None:
            sub_tempo = contador_amostras / FREQ_AMOSTRAGEM
            arquivo_log.write(f"{sub_tempo:.3f} {valor}\n")
            contador_amostras += 1

def atualizar_tela():
    """Relógio do GUI (QTimer a cada 20ms)."""
    if fase in ['monitorando', 'gravando']:
        view.atualizar_graficos(dados_brutos)
        
    # Animação do botão e limite de tempo
    if fase == 'gravando':
        decorrido = time.time() - tempo_inicio_gravacao
        if decorrido >= duracao_segundos:
            finalizar_gravacao()
        else:
            view.atualizar_botao_gravar(f"{decorrido:.0f}s / {duracao_segundos:.0f}s", "#ff6666")

def finalizar_gravacao():
    global fase, arquivo_log
    if arquivo_log:
        arquivo_log.close()
        arquivo_log = None
    fase = 'monitorando'
    view.atualizar_botao_gravar("GRAVAR", "#33b5e5")
    print("[SISTEMA] Gravação finalizada! Salvo em 'sinal_bruto.txt'.")

# --- Callbacks dos Botões ---
def on_btn_iniciar():
    global fase
    fase = 'monitorando'
    view.btn_iniciar.setText("MONITORANDO")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; border: 1px solid black; color: white;")
    
    # Manda o ESP32 acordar e começar a enviar dados!
    sensor.enviar_comando('1')
    print("[SISTEMA] Monitorização Iniciada.")

def on_btn_gravar():
    global fase, arquivo_log, contador_amostras, tempo_inicio_gravacao, duracao_segundos
    
    # Só permite gravar se a placa já estiver rodando
    if fase == 'monitorando':
        try:
            # Busca o valor que o usuário digitou na tela
            minutos = float(view.inputs['minutos'].text())
        except ValueError:
            minutos = 2.0 # Fallback caso digitem letras
            
        duracao_segundos = minutos * 60.0
        tempo_inicio_gravacao = time.time()
        contador_amostras = 0
        
        # Inicia a "máquina fotográfica"
        arquivo_log = open("sinal_bruto.txt", "w")
        fase = 'gravando'
        
        view.atualizar_botao_gravar("GRAVANDO...", "orange")
        print(f"[SISTEMA] Gravando sinal bruto por {minutos} minuto(s)...")

def on_btn_salvar():
    """Pega o arquivo temporário, gera um número em sequência e move para a pasta segura."""
    if not os.path.exists("sinal_bruto.txt"):
        print("[ERRO] Nenhuma amostra temporária encontrada. Use o botão GUARDAR primeiro.")
        return
        
    pasta_destino = "saidas_salvas"
    os.makedirs(pasta_destino, exist_ok=True) # Cria a pasta se ela não existir
    
    # Procura qual é o próximo número disponível
    indice = 1
    while True:
        # Formata o nome para ficar bonito: saida_bruta_001.txt, saida_bruta_002.txt
        nome_arquivo = f"saida_bruta_{indice:03d}.txt" 
        caminho_completo = os.path.join(pasta_destino, nome_arquivo)
        
        if not os.path.exists(caminho_completo):
            break # Encontrou um nome livre!
        indice += 1
        
    # Move o arquivo e renomeia ao mesmo tempo
    shutil.move("sinal_bruto.txt", caminho_completo)
    print(f"[SUCESSO] Arquivo salvo permanentemente como: {caminho_completo}")

def on_btn_parar():
    global fase
    fase = 'espera'
    if arquivo_log:
        arquivo_log.close()
    # Manda o ESP32 calar-se antes de fechar o programa
    sensor.enviar_comando('0')
    sensor.parar()
    app.quit()

# ==============================================================================
# INICIALIZAÇÃO
# ==============================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # 1. Configura os callbacks que a View vai chamar
    callbacks = {
        'btn_iniciar': on_btn_iniciar,
        'btn_gravar': on_btn_gravar,
        'btn_salvar': on_btn_salvar,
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