import sys
import os
import numpy as np
import threading
import scipy.signal as signal
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from PyQt5 import QtCore
from sensor_esp32 import SensorESP32
from view_monitor_inst import ViewMonitor
from sensor import SensorBerry

# ==============================================================================
# VARIÁVEIS GLOBAIS DE MEMÓRIA
# ==============================================================================
# define porta COM3 serial ou COM5 Bluetooth (serial)
#PORTA = 'COM3' # Para cabo USB
PORTA = 'COM5'
ARQUIVO_FILTRO = "func_transf.txt"

fase = 'espera' # Estados: 'espera', 'monitorando', 'gravando'
mostrar_fir = False
mostrar_berry = False

# Variáveis de Gravação
FREQ_AMOSTRAGEM = 100.0 # Hz (Mantendo o padrão do Berry: 1 amostra a cada 0.01s)
tamanho_janela = int(10 * FREQ_AMOSTRAGEM) # segundos
dados_brutos = [0] * tamanho_janela
dados_filtro_hw = [0] * tamanho_janela

arquivo_log = None
contador_amostras = 0
duracao_segundos = 120

# Lógica de Simulação
modo_operacao = 'livre' # Pode ser 'livre' (ESP32) ou 'simulacao' (Arquivo)
buffer_simulacao = []
indice_simulacao = 0
timer_simulador = None

dados_berry = [1.5] * tamanho_janela

# Variáveis do Filtro Digital (O Clone do LTspice)
dados_simulados = [0.0] * tamanho_janela 
b_coeficientes = [1.0] 
a_coeficientes = [1.0]
estado_fir = None
filtro_ativo = False

def receber_dados_berry(valores_tensao):
    """Callback que recebe as rajadas de dados decodificados do sensor.py"""
    global dados_berry

    for valor in valores_tensao:
        # O Berry manda pacotes rápidos, nós os enfileiramos um a um
        dados_berry.append(valor)
            
    # Garante que a esteira não cresça infinitamente
    # Corta a lista para manter apenas as amostras mais recentes (tamanho da janela)
    dados_berry = dados_berry[-tamanho_janela:]

# ==============================================================================
# LÓGICA / CONTROLLER
# ==============================================================================
def receber_dado(linha_texto):
    """Callback que recebe a string bruta da porta Serial ou do Arquivo."""
    global dados_brutos, dados_filtro_hw, contador_amostras, estado_fir, dados_simulados

    if fase in ['monitorando', 'gravando']:
        try:
            partes = str(linha_texto).strip().split()
            if not partes: return
            
            valor_bruto = int(partes[0])
            # Se vier o segundo valor pela Serial, usa. Se não, copia o bruto (ou defina como 0)
            valor_filtro = int(partes[1]) if len(partes) > 1 else 0
            
        except ValueError:
            return # Ignora lixo da porta serial sem quebrar o programa

        ESCALA_ESP = 3.3

        # Supondo que 'dado_recebido' seja a string com o número entre 0 e 4095
        # =========================================================
        # ESCALA 1: ADC 12-bits para Voltagem (0 a 3.3V)
        # =========================================================
        # Trava de segurança para evitar picos bizarros fora do limite
        valor_adc_cru = max(0, min(valor_bruto, 4095)) 
        valor_bruto_escala = (valor_adc_cru / 4095.0) * ESCALA_ESP
    
        # A partir daqui, você salva 'tensao_v' na sua matriz v_sessao
        # em vez do valor cru.
        dados_brutos.append(valor_bruto_escala) # Enfileira o novo valor
        dados_brutos = dados_brutos[1:]

        # ESCALA 2: Atenuador de Hardware (0.55V...2.77V -> -5V...+5V)
        # =========================================================
        # Trava de segurança para evitar picos bizarros fora do limite
        valor_adc_filtro_cru = max(0, min(valor_filtro, 4095)) 
        valor_filtro_escala_aux = (valor_adc_filtro_cru / 4095.0) * ESCALA_ESP
        
        # atenuador teorico
        #valor_filtro_escala = (valor_filtro_escala_aux*9 - 15) / 2 
        # atenuador empirico
        # Mapeamento Direto (Calibração do Multímetro)
        # Mapeia de [1.58V ... 2.20V] (Lido pelo ESP) para [0.1V ... 2.68V] (Real do Sensor)
        min_adc_lido = 1.58
        max_adc_lido = 2.20
        min_real = 0.1
        max_real = 2.68
        valor_filtro_escala = ((valor_filtro_escala_aux - min_adc_lido) / (max_adc_lido - min_adc_lido)) * (max_real - min_real) + min_real
        
        dados_filtro_hw.append(valor_filtro_escala) # Enfileira o novo valor
        dados_filtro_hw = dados_filtro_hw[1:]

        # ==================================================================
        # 2. O NOVO MOTOR DIGITAL EM TEMPO REAL
        # ==================================================================
        if filtro_ativo:
            # Passa apenas o ÚNICO ponto novo. 
            # zi=estado_fir entrega o passado. E a função devolve o novo estado_fir para o futuro!
            resultado, estado_fir = signal.lfilter(b_coeficientes, a_coeficientes, [valor_bruto_escala], zi=estado_fir)
            dados_simulados.append(resultado[0])
        else:
            dados_simulados.append(np.nan)
            
        dados_simulados = dados_simulados[1:]
        # ==================================================================
        
        # Lógica de gravação contínua no TXT (Agora gravamos as duas colunas!)
        if fase == 'gravando' and arquivo_log is not None:
            tempo_sintetico = contador_amostras / 100.0
            # Grava as 3 colunas no temporário
            arquivo_log.write(f"{tempo_sintetico:.3f} {valor_bruto_escala} {valor_filtro_escala}\n")
            contador_amostras += 1

def atualizar_tela():
    """Relógio do GUI (QTimer a cada 20ms)."""
    # 1. PREPARA AS ESTEIRAS VISUAIS
    foto_bruto = list(dados_brutos)
    foto_filtro = list(dados_filtro_hw)
    foto_fir = list(dados_simulados) if mostrar_fir else None
    foto_berry = list(dados_berry) if mostrar_berry else None
    
    # 2. PINTA A TELA (Usando as fotografias protegidas)
    try:
        view.atualizar_graficos(foto_bruto, foto_filtro, foto_fir, foto_berry)
    except Exception as e:
        print(f"[ERRO VISUAL] O gráfico engasgou: {e}")

    if hasattr(sensor_berry, 'status_msg'):
        view.atualizar_botao_conexao_berry(sensor_berry.status_msg, sensor_berry.cor_status)
    
    # Animação do botão e limite de tempo (Restaurado!)
    if fase == 'gravando':
        # Calcula o tempo perfeitamente baseado nas amostras que chegaram
        decorrido_sintetico = contador_amostras / 100.0
        
        if decorrido_sintetico >= duracao_segundos:
            # O tempo estourou o limite do seu input! Salva e fecha tudo automaticamente.
            finalizar_gravacao()
            # (Ou chame a sua finalizar_gravacao() se tiver uma função separada para isso)
        else:
            # Continua a animação do botão usando a sua função original da View
            view.atualizar_botao_gravar(f"{decorrido_sintetico:.0f}s / {duracao_segundos:.0f}s", "#ff4444")

def inicializar_clone_digital():
    """Carrega o DNA do filtro do LTspice no momento em que o programa abre."""
    global b_coeficientes, a_coeficientes, estado_fir, filtro_ativo, ARQUIVO_FILTRO
        
    try:
        # O NumPy lê o arquivo ignorando os comentários (o cabeçalho com '#')
        b_coeficientes = np.loadtxt(ARQUIVO_FILTRO)
        
        # Verifica se carregou apenas um número por engano ou o array completo
        if b_coeficientes.ndim == 0:
            b_coeficientes = np.array([b_coeficientes])
            
        print(f"[SISTEMA] Filtro digital carregado com sucesso: {len(b_coeficientes)} multiplicadores.")
        filtro_ativo = True

    except Exception as e:
        print(f"[AVISO] Não foi possível carregar '{ARQUIVO_FILTRO}': {e}")
        print("[AVISO] O monitor rodará sem o clone digital do LTspice.")
        filtro_ativo = False
        b_coeficientes = [1.0] # Filtro "transparente" (multiplica por 1, não faz nada)

    # O "Cérebro" do filtro: Ele guarda a energia acumulada dos capacitores virtuais
    # Fazemos isso fora do try/except para garantir que o estado exista mesmo se falhar
    estado_fir = signal.lfilter_zi(b_coeficientes, a_coeficientes) * 0.0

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
    
    # 1. REABRE a porta Bluetooth (Aqui o Windows vai pensar por 1 ou 2 segundos)
    if not sensor.rodando:
        sensor.iniciar()
        import time
        time.sleep(0.5) # Dá um fôlego para o rádio estabilizar
        
    # 2. Acorda o ESP32
    sensor.enviar_comando('1')
    
    view.btn_iniciar.setText("MONITORANDO")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; border: 1px solid black; color: white;")
    
    view.btn_abrir.setText("ABRIR ARQUIVO")
    view.btn_abrir.setStyleSheet("background-color: #e1e1e1; font-weight: bold; border: 1px solid black;")
    
    sensor.enviar_comando('1')
    print("[SISTEMA] Monitoramento Iniciado (AO VIVO).")

def on_btn_gravar(): 
    global fase, arquivo_log, contador_amostras, duracao_segundos
    
    if fase == 'monitorando':
        fase = 'gravando'
        contador_amostras = 0 # Zera o relógio cravado
        
        try:
            texto_digitado = view.inputs['minutos'].text() 
            duracao_segundos = float(texto_digitado)*60
        except (ValueError, KeyError) as e:
            print(f"[AVISO] Erro ao ler o input de tempo ({e}). Usando o padrão de {duracao_segundos}s.")
            
        arquivo_log = open("sinal_bruto.txt", "w") 
        
        view.btn_gravar.setText("GRAVANDO...")
        view.btn_gravar.setStyleSheet("background-color: #ff4444; font-weight: bold; border: 1px solid black; color: white;")

def finalizar_gravacao():
    """Encerra a gravação no tempo exato, fecha o arquivo e aguarda o clique em SALVAR."""
    global fase, arquivo_log
    
    fase = 'monitorando' # O gráfico volta a correr livremente, mas a gravação para
    
    if arquivo_log:
        arquivo_log.close() # Descarrega os últimos milissegundos da RAM para o disco
        arquivo_log = None
        
    # Animação de sucesso no botão
    view.btn_gravar.setText("PRONTO! CLIQUE SALVAR")
    view.btn_gravar.setStyleSheet("background-color: #44aa44; font-weight: bold; border: 1px solid black; color: white;")
    
    print("[SISTEMA] Tempo da coleta atingido com precisão. Aguardando comando para salvar.")

def on_btn_salvar():
    """Lê o arquivo temporário, divide em bruto e filtro, e salva com numeração sequencial."""
    global arquivo_log, fase
    import os
    
    # 1. O SEGREDO QUE FALTAVA: Fechar o arquivo temporário para descarregar a memória RAM para o disco!
    if arquivo_log:
        arquivo_log.close()
        arquivo_log = None
        fase = 'espera' # Pára de gravar e volta para monitoramento

    if not os.path.exists("sinal_bruto.txt"):
        print("[ERRO] Nenhuma amostra temporária encontrada. Use o botão GUARDAR primeiro.")
        return
        
    pasta_destino = "saidas_salvas"
    os.makedirs(pasta_destino, exist_ok=True) 
    
    # Procura qual é o próximo número disponível
    indice = 1
    while True:
        # 2. DEVOLVI OS SEUS NOMES ORIGINAIS AQUI:
        nome_bruto = f"saida_bruta_{indice:03d}.txt"
        nome_filtro = f"saida_filtro_{indice:03d}.txt"
        
        caminho_bruto = os.path.join(pasta_destino, nome_bruto)
        caminho_filtro = os.path.join(pasta_destino, nome_filtro)
        
        if not os.path.exists(caminho_bruto) and not os.path.exists(caminho_filtro):
            break 
        indice += 1
        
    try:
        # Agora o arquivo já está fechado e pronto para ser lido com os dados reais
        with open("sinal_bruto.txt", "r") as f_temp:
            linhas = f_temp.readlines()
            
        with open(caminho_bruto, "w") as f_bruto, open(caminho_filtro, "w") as f_filtro:
            for linha in linhas:
                partes = linha.strip().split()
                if len(partes) >= 3:
                    tempo = partes[0]
                    bruto = partes[1]
                    filtro = partes[2]
                    
                    f_bruto.write(f"{tempo} {bruto}\n")
                    f_filtro.write(f"{tempo} {filtro}\n")
        
        # Limpa o arquivo temporário
        os.remove("sinal_bruto.txt")
        
        print(f"[SUCESSO] Sinais divididos e salvos permanentemente na pasta {pasta_destino}:")
        print(f" -> {nome_bruto}")
        print(f" -> {nome_filtro}")
        
    except Exception as e:
        print(f"[ERRO] Falha ao processar e separar os arquivos: {e}")

def on_btn_parar():
    """Botão Vermelho: Desliga tudo."""
    global fase
    fase = 'espera'
    
    if arquivo_log:
        arquivo_log.close()
        
    # 1. Manda o ESP32 parar de transmitir
    if sensor.conexao and sensor.conexao.is_open:
        sensor.enviar_comando('0')
        import time
        time.sleep(0.1) # Dá tempo do rádio entregar a mensagem antes de cortarmos a linha
        
    # 2. Fecha a porta COM e mata a Thread de leitura
    sensor.parar()

    if timer_simulador:
        timer_simulador.stop() # Pára o arquivo
    
    # Reseta o visual dos botões
    view.btn_iniciar.setText("INICIAR (Ao Vivo)")
    view.btn_iniciar.setStyleSheet("background-color: #338855; font-weight: bold; border: 1px solid black;")
    view.btn_abrir.setText("ABRIR ARQUIVO")
    view.btn_abrir.setStyleSheet("background-color: #e1e1e1; font-weight: bold; border: 1px solid black;")

def on_btn_conectar_berry():
    """Lança a Thread do Bluetooth ou desliga se já estiver rodando."""
    if not sensor_berry.rodando:
        # 1. Se estiver desligado: LIGA
        thread_berry = threading.Thread(target=sensor_berry.iniciar, daemon=True)
        thread_berry.start()
        print("[SISTEMA] Comando de INICIALIZAÇÃO do Bluetooth enviado.")
    else:
        # 2. Se já estiver ligado: DESLIGA
        sensor_berry.parar()
        
        # Forçamos a atualização visual imediata para a tela reagir
        sensor_berry.status_msg = "BERRY: DESCONECTADO"
        sensor_berry.cor_status = "#e1e1e1" # Retorna ao cinza claro original
        print("[SISTEMA] Comando de PARADA do Bluetooth enviado.")

def on_btn_toggle_berry():
    """Liga ou desliga a linha Magenta no gráfico inferior."""
    global mostrar_berry
    mostrar_berry = not mostrar_berry
    view.atualizar_botao_toggle_berry(mostrar_berry)

def on_btn_toggle_fir():
    """Botão/Checkbox: Liga ou desliga a plotagem da linha Verde (Python FIR)."""
    global mostrar_fir
    mostrar_fir = not mostrar_fir
    estado = "LIGADO" if mostrar_fir else "DESLIGADO"
    view.atualizar_botao_fir(mostrar_fir)

# ==============================================================================
# INICIALIZAÇÃO
# ==============================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    # 0. Prepara a matemática e os arquivos
    inicializar_clone_digital()
    
    # AGORA SIM! O relógio é criado com o motor do PyQt já a funcionar
    timer_simulador = QtCore.QTimer()
    timer_simulador.timeout.connect(rodar_simulacao)
    # 1. Configura os callbacks que a View vai chamar
    callbacks = {
        'btn_iniciar': on_btn_iniciar,
        'btn_abrir': on_btn_abrir,
        'btn_gravar': on_btn_gravar,
        'btn_salvar': on_btn_salvar,
        'btn_parar': on_btn_parar,
        'btn_conectar_berry': on_btn_conectar_berry, # <-- NOVO
        'btn_toggle_berry': on_btn_toggle_berry,
        'btn_toggle_fir': on_btn_toggle_fir
    }
    
    config_iniciais = {} # Usará os padrões definidos na View
    
    # 2. Instancia a View (Interface Gráfica)
    view = ViewMonitor(callbacks, config_iniciais)
    view.show()
    
    # 3. Instancia o Sensor e liga a escuta na porta COM3 serial ou COM5 Bluetooth (serial)
    sensor = SensorESP32(porta=PORTA)
    sensor.registrar_callback(receber_dado)
    sensor.iniciar()
    
    # ==========================================================
    # 3.1 Instancia o Sensor Berry (Bluetooth) em THREAD SEPARADA
    # ==========================================================
    sensor_berry = SensorBerry()
    sensor_berry.registrar_callback(receber_dados_berry)

    # 4. Liga o relógio interno (50 fps = 20ms)
    timer = QTimer()
    timer.timeout.connect(atualizar_tela)
    timer.start(20)
    
    # 5. Inicia o loop da aplicação
    execucao = app.exec_()
    sensor.parar()
    sys.exit(execucao)