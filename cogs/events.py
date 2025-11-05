import discord
from discord.ext import commands
from discord.ui import Select, View, SelectOption
import sqlite3
import datetime as dt
import pytz
import re
from typing import Optional
# Importar desde utils.py
from utils import DB_NAME, check_permissions, get_text, validate_event_inputs, calculate_future_occurrences 

# --- Vistas y Componentes ---

class EventView(discord.ui.View):
    # Nota: Los 'labels' de los botones DEBEN ser definidos dinámicamente antes de enviar el mensaje,
    # ya que dependen del idioma del servidor. Aquí se usa una estructura simplificada.
    def __init__(self, original_creator_id: int):
        super().__init__(timeout=None)
        self.creator_id = original_creator_id
        # Los botones de asistencia se inicializarían aquí con los labels traducidos
        
    async def _update_attendance(self, interaction: discord.Interaction, status: str):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        try:
            timestamp = dt.datetime.now(pytz.utc).isoformat()
            cursor.execute("REPLACE INTO asistencia (event_message_id, user_id, status, timestamp) VALUES (?, ?, ?, ?)",
                           (interaction.message.id, interaction.user.id, status, timestamp))
            conn.commit()
            # (Aquí iría la lógica para re-generar el embed y el resumen visual)
            await interaction.response.edit_message(content=f"Tu asistencia ha sido marcada como {status}.", view=self)
        except sqlite3.Error as e:
            await interaction.response.send_message(f"Error de DB: {e}", ephemeral=True)
        finally:
            conn.close()

    @discord.ui.button(label="Asistiré", style=discord.ButtonStyle.green, emoji="✅")
    async def yes_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_attendance(interaction, 'ASISTIRE')

    @discord.ui.button(label="No Asistiré", style=discord.ButtonStyle.red, emoji="❌")
    async def no_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_attendance(interaction, 'NO_ASISTIRE')

    @discord.ui.button(label="Tentativo", style=discord.ButtonStyle.secondary, emoji="🟡")
    async def tentative_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_attendance(interaction, 'TENTATIVO')
        
    @discord.ui.button(label="👁️ Exportar (PRO)", style=discord.ButtonStyle.blurple, row=1)
    async def export_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        # (Aquí iría la lógica del Modal y la verificación Premium para la exportación a CSV)
        await interaction.response.send_message("Lógica PRO: Exportar a CSV/Modal de justificación.", ephemeral=True)


class DaySelectView(View):
    # ... (Se mantiene la lógica del Select Menu para días) ...
    pass
    
# --- Comandos del Bot ---

class EventCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # --- Lógica central para la creación final ---
    async def final_event_creator(self, original_interaction: discord.Interaction, selected_days: str, **kwargs):
        # 1. Aplicar validación de input (mitigación de riesgo)
        errors = validate_event_inputs(
            kwargs['fecha_inicio'], kwargs['finaliza_en'], kwargs['hora_utc'], kwargs['zona_horaria']
        )
        if errors:
            error_msg = [await get_text(original_interaction.guild_id, key, tz=kwargs['zona_horaria']) for key in errors]
            await original_interaction.followup.send("❌ **Error de Validación:**\n" + "\n".join(error_msg), ephemeral=True)
            return

        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        if kwargs['tipo_evento'] == 'CONTINUO' or kwargs['recurrencia'] == 'NO':
            # --- Lógica de Evento Único / Continuo (Envío Inmediato) ---
            # 1. Crear timestamp, embed y enviar el mensaje
            
            # 2. Registrar la asistencia inicial (solo el mensaje.id)
            pass
        
        elif kwargs['tipo_evento'] == 'PUNTUAL' and kwargs['recurrencia'] != 'NO':
            # --- Lógica de Evento PUNTUAL Recurrente (Guardar Configuración Maestra) ---
            cursor.execute("""
            INSERT INTO event_masters (guild_id, creator_id, title, description, start_date, end_date, time_utc, timezone, recurrence_type, days_of_week, channel_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                original_interaction.guild_id, original_interaction.user.id, kwargs['titulo'], kwargs['descripcion'], kwargs['fecha_inicio'], kwargs['finaliza_en'], kwargs['hora_utc'], kwargs['zona_horaria'], kwargs['recurrencia'], selected_days, original_interaction.channel_id
            ))
            conn.commit()
            
            # Respuesta traducida (ejemplo)
            response_msg = await get_text(original_interaction.guild_id, 'CONFIG_RECURRING_SAVED', days=selected_days)
            await original_interaction.followup.send(response_msg, ephemeral=True)

        conn.close()

    # --- Comando /crear_evento (Paso 1: Captura de datos y Select Menu) ---
    @discord.app_commands.command(name="crear_evento", description="Programa un evento multi-zona con recurrencia.")
    @discord.app_commands.checks.has_permissions(administrator=True) # Se usa el check_permissions en el código real
    async def crear_evento_step1(self, interaction: discord.Interaction, 
        # ... (Argumentos del comando) ...
        ):
        
        if not await check_permissions(interaction):
            error_msg = await get_text(interaction.guild_id, 'ERROR_NO_PERMISSION')
            await interaction.response.send_message(error_msg, ephemeral=True)
            return
            
        # ... (Lógica para determinar si se necesita el Select Menu o ir directo) ...
        # (Si se necesita Select Menu)
        # view = DaySelectView(...)
        # await interaction.response.send_message("...", view=view, ephemeral=True)
        # (Si va directo)
        # await self.final_event_creator(...)
        pass 

    # --- Comando /editar_evento (Implementación de Flexibilidad) ---
    # ... (La implementación del comando /editar_evento va aquí, usando la validación de utils) ...
    pass
    
    # --- Comando /mi_calendario (Implementación de Utilidad) ---
    # ... (La implementación del comando /mi_calendario va aquí, usando get_text para el título) ...
    pass