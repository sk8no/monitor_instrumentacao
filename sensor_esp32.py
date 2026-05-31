import serial
import threading
import time

class SensorESP32:
    def __init__(self, porta='COM3', baudrate=115200):
        self.porta = porta
        self.baudrate = baudrate
        self.conexao = None
        self.rodando = False
        self.callback_dados = None
        self.arquivo_log = None # Preparação para gravar em TXT

    def registrar_callback(self, callback):
        """Define a função que vai receber o número limpo."""
        self.callback_dados = callback

    def iniciar(self):
        """Abre a porta e inicia a escuta em segundo plano (Thread)."""
        try:
            self.conexao = serial.Serial(self.porta, self.baudrate, timeout=0.1)
            self.rodando = True
            print(f"[SENSOR] Sucesso! Conectado à porta {self.porta}.")
            
            # Cria um "trabalhador" invisível que fica a ler o cabo USB sem travar o ecrã
            threading.Thread(target=self._loop_leitura, daemon=True).start()
        except Exception as e:
            print(f"[ERRO] Não foi possível abrir a porta {self.porta}: {e}")
            print("Verifique se o ESP32 está ligado e se não há outro programa a usar a porta.")

    def _loop_leitura(self):
        """O motor da Thread. Fica a escutar o ESP32 continuamente."""
        while self.rodando and self.conexao and self.conexao.is_open:
            try:
                if self.conexao.in_waiting > 0:
                    linha = self.conexao.readline().decode('utf-8').strip()
                    
                    if linha.isdigit() and self.callback_dados:
                        valor = int(linha)
                        
                        # Futuro Passo 1.1: Se a gravação estiver ativa, salva no txt aqui!
                        if self.arquivo_log:
                            pass # self.arquivo_log.write(f"{time.time()},{valor}\n")
                            
                        # Envia o valor limpo de volta para o Monitor
                        self.callback_dados(valor)
            except Exception:
                pass # Ignora eventuais lixos elétricos na leitura
            
            # Uma micro-pausa cirúrgica para não "fritar" o processador do computador
            time.sleep(0.001) 

    def parar(self):
        """Fecha a porta em segurança."""
        self.rodando = False
        if self.conexao and self.conexao.is_open:
            self.conexao.close()
            print("[SENSOR] Conexão serial encerrada.")

    def enviar_comando(self, comando):
        """Envia um texto/caractere para o ESP32 via USB."""
        if self.conexao and self.conexao.is_open:
            self.conexao.write(comando.encode('utf-8'))