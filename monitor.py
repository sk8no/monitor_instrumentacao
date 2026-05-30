import serial
import time

# 1. Abre o túnel com o ESP32 (ajuste para COM3 e a velocidade correta)
porta = serial.Serial('COM3', 115200)

# O ESP32 reinicia sempre que a porta serial é aberta pelo computador. 
# Damos 2 segundos para ele "acordar" antes de tentar ler algo.
time.sleep(2) 

print("Escutando a porta COM3... (Pressione Ctrl+C para parar)")

# 2. O Loop infinito de escuta
try:
    while True:
        # Se tiver algum dado esperando na fila da porta USB...
        if porta.in_waiting > 0:
            # Lê a linha, decodifica para texto normal e tira os espaços em branco
            linha = porta.readline().decode('utf-8').strip()
            print(f"Valor bruto do sensor: {linha}")
            
# 3. Fecha a porta com segurança se você apertar Ctrl+C
except KeyboardInterrupt:
    porta.close()
    print("\nConexão encerrada com segurança.")