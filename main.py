import os
import discord
from discord.ext import commands
import asyncio
from dotenv import load_dotenv  # <-- Importar la biblioteca dotenv

# --- 1. Cargar Variables de Entorno (.env) ---
load_dotenv() # Esto lee el archivo .env

# --- 2. Inicialización de DB y Token ---
from utils import setup_db, get_text 
setup_db() 

# 🛑 ¡AQUÍ ESTÁ LA PARTE SEGURA! 🛑
# Lee el token desde las variables de entorno cargadas.
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')

if DISCORD_TOKEN is None:
    print("ERROR CRÍTICO: La variable de entorno 'DISCORD_TOKEN' no está configurada o el archivo .env no se encontró.")
    exit()

# Importar los Cogs (Importante: Usa el nombre del archivo)
from cogs.events import EventCommands 
from cogs.tasks import EventTasks

# --- 3. Definición del Bot y Carga de Cogs ---
class ChronosBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True          
        intents.guilds = True           
        
        super().__init__(
            command_prefix='!', 
            intents=intents,
            help_command=None
        )

    async def on_ready(self):
        try:
            # Sincronizar comandos de barra
            synced = await self.tree.sync()
            print(f"Sincronizados {len(synced)} comandos.")
        except Exception as e:
            print(f"Fallo al sincronizar comandos: {e}")
        print(f'¡Chronos Bot está en línea! Conectado como {self.user}')

    async def setup_hook(self):
        # Cargar todos los módulos (Cogs)
        await self.add_cog(EventCommands(self))
        await self.add_cog(EventTasks(self))
        print("Todos los Cogs cargados.")


# --- 4. Ejecución ---
if __name__ == "__main__":
    bot = ChronosBot()
    # El bot se ejecuta usando el token que leyó de os.getenv()
    bot.run(DISCORD_TOKEN)