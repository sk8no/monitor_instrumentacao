import sys
import time
import os
import shutil
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from PyQt5 import QtCore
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
dados_filtro_hw = [0] * tamanho_janela

arquivo_log = None
tempo_inicio_gravacao = 0
duracao_segundos = 120

# Lógica de Simulação
modo_operacao = 'livre' # Pode ser 'livre' (ESP32) ou 'simulacao' (Arquivo)
buffer_simulacao = []
indice_simulacao = 0
timer_simulador = None

# ==============================================================================
# LÓGICA / CONTROLLER
# ==============================================================================
def receber_dado(linha_texto):
    """Callback que recebe a string bruta da porta Serial ou do Arquivo."""
    global dados_brutos, dados_filtro_hw

    if fase in ['monitorando', 'gravando']:
        try:
            partes = str(linha_texto).strip().split()
            if not partes: return
            
            valor_bruto = float(partes[0])
            # Se vier o segundo valor pela Serial, usa. Se não, copia o bruto (ou defina como 0)
            valor_filtro = float(partes[1]) if len(partes) > 1 else valor_bruto
            
        except ValueError:
            return # Ignora lixo da porta serial sem quebrar o programa

        dados_brutos.append(valor_bruto)
        dados_brutos = dados_brutos[1:]
        
        dados_filtro_hw.append(valor_filtro)
        dados_filtro_hw = dados_filtro_hw[1:]
        
        # Lógica de gravação contínua no TXT (Agora gravamos as duas colunas!)
        if fase == 'gravando' and arquivo_log is not None:
            tempo_decorrido = time.time() - tempo_inicio_gravacao
            arquivo_log.write(f"{tempo_decorrido:.3f} {valor_bruto} {valor_filtro}\n")

def atualizar_tela():
    """Relógio do GUI (QTimer a cada 20ms)."""
    if fase in ['monitorando', 'gravando']:
        view.atualizar_graficos(dados_brutos, dados_filtro_hw)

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
def rodar_simulacao():
    """Ejeta 1 ponto do arquivo a cada 10ms."""
    global indice_simulacao
    # Continua ejetando dados tanto se estiver só olhando ou gravando um trecho
    if fase in ['monitorando', 'gravando'] and modo_operacao == 'simulacao':
        if indice_simulacao < len(buffer_simulacao):
            receber_dado(buffer_simulacao[indice_simulacao])
            indice_simulacao += 1
        else:
            on_btn_parar()
            print("[SISTEMA] Fim do arquivo atingido.")

def on_btn_abrir():
    """Botão Direito (Cinza): Escolhe o arquivo e JÁ COMEÇA a tocar."""
    global modo_operacao, buffer_simulacao, indice_simulacao, fase
    
    on_btn_parar() # Pára o ESP32 caso estivesse ligado
    
    caminho = view.abrir_dialogo_arquivo()
    if caminho:
        try:
            with open(caminho, 'r') as f:
                buffer_simulacao = []
                for linha in f:
                    partes = linha.strip().split()
                    if len(partes) >= 2:
                        # Se o arquivo foi gravado com a nova lógica (Tempo, Bruto, Filtro)
                        if len(partes) >= 3:
                            buffer_simulacao.append(f"{partes[1]} {partes[2]}")
                        else:
                            # Se for o arquivo antigo (só Tempo e Bruto)
                            buffer_simulacao.append(f"{partes[1]}")
            
            modo_operacao = 'simulacao'
            indice_simulacao = 0
            fase = 'monitorando' # Já entra no estado de rodar os gráficos!
            
            # Animação dos botões
            nome_arquivo = os.path.basename(caminho)
            view.btn_abrir.setText(f"LENDO:\n{nome_arquivo[:10]}")
            view.btn_abrir.setStyleSheet("background-color: #d8bfd8; font-weight: bold; border: 1px solid black;")
            
            view.btn_iniciar.setText("INICIAR (Ao Vivo)")
            view.btn_iniciar.setStyleSheet("background-color: #e1e1e1; font-weight: bold; border: 1px solid black;")
            
            # Dispara o play imediatamente
            timer_simulador.start(10)
            print(f"[SISTEMA] Simulando arquivo: {nome_arquivo} ({len(buffer_simulacao)} amostras).")
        except Exception as e:
            print(f"[ERRO] Falha ao ler arquivo: {e}")

def on_btn_iniciar():
    """Botão Esquerdo (Verde): Liga a placa ESP32 ao vivo."""
    global fase, modo_operacao
    
    on_btn_parar() # Pára o arquivo caso estivesse a tocar
    
    modo_operacao = 'livre'
    fase = 'monitorando'
    
    view.btn_iniciar.setText("MONITORANDO")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; border: 1px solid black; color: white;")
    
    view.btn_abrir.setText("ABRIR ARQUIVO")
    view.btn_abrir.setStyleSheet("background-color: #e1e1e1; font-weight: bold; border: 1px solid black;")
    
    sensor.enviar_comando('1')
    print("[SISTEMA] Monitoramento Iniciado (AO VIVO).")

def on_btn_gravar():
    global fase, arquivo_log, tempo_inicio_gravacao, duracao_segundos
    
    # Só permite gravar se a placa já estiver rodando
    if fase == 'monitorando':
        try:
            # Busca o valor que o usuário digitou na tela
            minutos = float(view.inputs['minutos'].text())
        except ValueError:
            minutos = 2.0 # Fallback caso digitem letras
            
        duracao_segundos = minutos * 60.0
        tempo_inicio_gravacao = time.time()
        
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
    """Botão Vermelho: Desliga tudo."""
    global fase
    fase = 'espera'
    
    if arquivo_log:
        arquivo_log.close()
        
    sensor.enviar_comando('0') # Manda o ESP calar-se
    
    if timer_simulador:
        timer_simulador.stop() # Pára o arquivo
    
    # Reseta o visual dos botões
    view.btn_iniciar.setText("INICIAR (Ao Vivo)")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; border: 1px solid black;")
    view.btn_abrir.setText("ABRIR ARQUIVO")
    view.btn_abrir.setStyleSheet("background-color: #e1e1e1; font-weight: bold; border: 1px solid black;")

# ==============================================================================
# INICIALIZAÇÃO
# ==============================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # AGORA SIM! O relógio é criado com o motor do PyQt já a funcionar
    timer_simulador = QtCore.QTimer()
    timer_simulador.timeout.connect(rodar_simulacao)
    # 1. Configura os callbacks que a View vai chamar
    callbacks = {
        'btn_iniciar': on_btn_iniciar,
        'btn_abrir': on_btn_abrir,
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