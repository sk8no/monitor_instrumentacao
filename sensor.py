# sensor.py
import asyncio
from bleak import BleakClient

class SensorBerry:
    def __init__(self, endereco="00:A0:50:AE:AE:B8", uuid_notify="49535343-1e4d-4bd9-ba61-23c647249616"):
        self.endereco = endereco
        self.uuid_notify = uuid_notify
        self.rodando = False
        self.callback_dados = None
        self.status_msg = "Iniciando rádio Bluetooth..."
        self.cor_status = "gray"

    def registrar_callback(self, callback):
        """
        Define a função do Controller que vai receber os dados limpos.
        O Controller não precisa saber de bytes, apenas recebe a tensão calculada.
        """
        self.callback_dados = callback

    async def _rodar_cliente(self):
        tentativas = 0
        while self.rodando and tentativas < 4:
            try:
                # Atualiza a mensagem visual e o terminal
                self.status_msg = f"[BLUETOOTH] Buscando sensor berry... (Tentativa {tentativas + 1})"
                self.cor_status = "orange"
                print(self.status_msg)
                
                async with BleakClient(self.endereco, timeout=5.0) as client:
                    if client.is_connected:
                        self.status_msg = "[BLUETOOTH] Conectado com sucesso ao sensor berry!"
                        self.cor_status = "lime"
                        print(self.status_msg)
                        
                        await client.start_notify(self.uuid_notify, self._tratar_notificacao)
                        
                        while self.rodando:
                            await asyncio.sleep(0.5)
                            
                        await client.stop_notify(self.uuid_notify)
                        break 
            except Exception as e:
                tentativas += 1
                self.status_msg = "[BLUETOOTH] Falha na conexão. Retentando em 1/2s..."
                self.cor_status = "red"
                print(self.status_msg)
                await asyncio.sleep(0.5)
                
        if tentativas >= 4:
            self.status_msg = "[ERRO] Sensor não encontrado. Verifique se está ligado."
            self.cor_status = "red"
            print(self.status_msg)
            self.rodando = False

    def _tratar_notificacao(self, sender, data: bytearray):
        """
        Decodifica o protocolo de bytes e envia apenas uma lista de 
        valores de tensão puros para o Monitor.
        """
        if not self.rodando or not self.callback_dados: 
            return
            
        lista_bytes = list(data)
        valores_extraidos = []
        
        for i in range(0, len(lista_bytes), 5):
            if i + 1 < len(lista_bytes):
                valor_ppg = lista_bytes[i + 1]
                valor_tensao = valor_ppg / 50.0  
                valores_extraidos.append(valor_tensao)
                
        if valores_extraidos:
            self.callback_dados(valores_extraidos)

    def iniciar(self):
        """Ponto de entrada que o Controller usa para ligar o sensor na Thread."""
        self.rodando = True
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(self._rodar_cliente())

    def parar(self):
        self.rodando = False