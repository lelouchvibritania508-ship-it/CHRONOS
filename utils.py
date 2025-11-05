import sqlite3
import datetime as dt
import pytz
from typing import List, Optional

DB_NAME = 'chronos_bot.db'

# --- 1. Mapeo y Traducciones ---

SPANISH_TO_PYTHON_WEEKDAY = {
    'LUNES': 0, 'MARTES': 1, 'MIERCOLES': 2, 'JUEVES': 3, 
    'VIERNES': 4, 'SABADO': 5, 'DOMINGO': 6
}
SUPPORTED_LANGS = ['es', 'en'] # Simplificado

TRANSLATIONS = {
    'es': {
        'CONFIG_SUCCESS': "✅ Configuración de idioma y roles guardada. Idioma: Español.",
        'ERROR_LANG_UNSUPPORTED': "❌ Idioma no soportado: '{lang}'. Idiomas disponibles: {supported_langs}.",
        'ERROR_NO_PERMISSION': "❌ No tienes un rol autorizado para usar este comando.",
        'CMD_CALENDAR_TITLE': "📅 Tu Calendario Personal de Chronos Bot",
        'ATTENDANCE_YES': "Asistiré", 'ATTENDANCE_NO': "No Asistiré", 'ATTENDANCE_TENTATIVE': "Tentativo",
        'ERROR_DATE_INVALID': "Formato de fecha inválido. Use YYYY-MM-DD.",
        'ERROR_TIME_INVALID': "Formato de hora inválido. Use HH:MM (ej. 15:30).",
        'ERROR_TZ_INVALID': "Zona horaria inválida: '{tz}'. Use el formato IANA (ej. 'America/Santiago').",
        'ERROR_END_BEFORE_START': "La fecha final no puede ser anterior a la fecha de inicio.",
        # ... (Agregar todas las demás claves de texto) ...
    },
    'en': {
        'CONFIG_SUCCESS': "✅ Language and role configuration saved. Language: English.",
        'ERROR_LANG_UNSUPPORTED': "❌ Unsupported language: '{lang}'. Available languages: {supported_langs}.",
        'ERROR_NO_PERMISSION': "❌ You do not have an authorized role to use this command.",
        'CMD_CALENDAR_TITLE': "📅 Your Personal Chronos Bot Calendar",
        'ATTENDANCE_YES': "Attending", 'ATTENDANCE_NO': "Not Attending", 'ATTENDANCE_TENTATIVE': "Tentative",
        'ERROR_DATE_INVALID': "Invalid date format. Use YYYY-MM-DD.",
        'ERROR_TIME_INVALID': "Invalid time format. Use HH:MM (e.g., 15:30).",
        'ERROR_TZ_INVALID': "Invalid timezone: '{tz}'. Use the IANA format (e.g., 'America/Santiago').",
        'ERROR_END_BEFORE_START': "End date cannot be before the start date."
        # ... (Agregar todas las demás claves de texto) ...
    }
}

async def get_guild_language(guild_id: int) -> str:
    """Obtiene el idioma configurado para el servidor."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT bot_language FROM configuracion WHERE guild_id = ?", (guild_id,))
    result = cursor.fetchone()
    conn.close()
    lang = result[0] if result else 'es'
    return lang if lang in SUPPORTED_LANGS else 'es'


async def get_text(guild_id: int, key: str, **kwargs) -> str:
    """Busca y formatea la cadena de texto traducida."""
    lang_code = await get_guild_language(guild_id)
    text = TRANSLATIONS.get(lang_code, TRANSLATIONS['es']).get(key, f"[ERROR: Key '{key}' not found]")
    try:
        return text.format(**kwargs)
    except KeyError:
        return text 

# --- 2. Inicialización de la DB ---

def setup_db():
    """Inicializa la base de datos con todas las tablas."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Tabla 1: Asistencia (Ahora con 'TENTATIVO')
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS asistencia (
        event_message_id INTEGER,
        user_id INTEGER,
        status TEXT, -- ASISTIRE, NO_ASISTIRE, TENTATIVO
        timestamp TEXT,
        PRIMARY KEY (event_message_id, user_id)
    )
    """)
    
    # Tabla 2: Configuración (Ahora con 'bot_language')
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS configuracion (
        guild_id INTEGER PRIMARY KEY,
        authorized_roles TEXT,
        bot_language TEXT DEFAULT 'es'
    )
    """)

    # Tabla 3: Eventos Maestros Recurrentes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS event_masters (
        master_id INTEGER PRIMARY KEY,
        guild_id INTEGER, creator_id INTEGER, title TEXT, description TEXT,
        start_date TEXT, end_date TEXT, time_utc TEXT, timezone TEXT,
        recurrence_type TEXT, days_of_week TEXT, channel_id INTEGER
    )
    """)

    # Tabla 4: Eventos Programados (Ocurrencias enviadas)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS scheduled_events (
        master_id INTEGER,
        event_message_id INTEGER PRIMARY KEY,
        occurrence_date TEXT,
        FOREIGN KEY(master_id) REFERENCES event_masters(master_id)
    )
    """)

    conn.commit()
    conn.close()

# --- 3. Validación y Lógica de Recurrencia ---

def validate_event_inputs(start_date_str, end_date_str, time_utc_str, timezone_str):
    """Valida formato y lógica de fechas/horas. Retorna lista de claves de error."""
    errors = []
    
    # Validation requires getting the language for error keys, which is done in the calling function.
    # For simplicity here, we return the key only.

    try:
        pytz.timezone(timezone_str)
    except pytz.UnknownTimeZoneError:
        errors.append('ERROR_TZ_INVALID')

    start_date = None
    try:
        start_date = dt.datetime.strptime(start_date_str, '%Y-%m-%d').date()
    except ValueError:
        errors.append('ERROR_DATE_INVALID')

    if end_date_str:
        try:
            end_date = dt.datetime.strptime(end_date_str, '%Y-%m-%d').date()
            if start_date and end_date < start_date:
                 errors.append('ERROR_END_BEFORE_START')
        except ValueError:
            errors.append('ERROR_DATE_INVALID')

    try:
        dt.datetime.strptime(time_utc_str, '%H:%M').time()
    except ValueError:
        errors.append('ERROR_TIME_INVALID')

    return errors

def calculate_future_occurrences(
    start_date_str: str, 
    end_date_str: Optional[str], 
    days_of_week_str: str
) -> List[dt.date]:
    """Calcula las fechas de las ocurrencias entre start_date y end_date."""
    try:
        start_date = dt.datetime.strptime(start_date_str, '%Y-%m-%d').date()
        if end_date_str:
            end_date = dt.datetime.strptime(end_date_str, '%Y-%m-%d').date()
        else:
            end_date = start_date + dt.timedelta(days=365 * 10) # Límite de 10 años
            
    except ValueError:
        return []

    target_days = {
        SPANISH_TO_PYTHON_WEEKDAY[day.strip().upper()]
        for day in days_of_week_str.split(',')
        if day.strip().upper() in SPANISH_TO_PYTHON_WEEKDAY
    }

    current_date = start_date
    occurrences = []
    total_days = (end_date - start_date).days
    day_count = 0

    while current_date <= end_date and day_count <= total_days:
        if current_date.weekday() in target_days:
            occurrences.append(current_date)
            
        current_date += dt.timedelta(days=1)
        day_count += 1
        
    return occurrences

async def check_permissions(interaction: discord.Interaction) -> bool:
    """Verifica si el usuario tiene un rol autorizado en la DB."""
    if interaction.user.guild_permissions.administrator:
        return True # El administrador siempre puede
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT authorized_roles FROM configuracion WHERE guild_id = ?", (interaction.guild_id,))
    result = cursor.fetchone()
    conn.close()

    if not result or not result[0]:
        return False

    authorized_role_ids = [int(r.strip()) for r in result[0].split(',') if r.strip().isdigit()]
    
    return any(role.id in authorized_role_ids for role in interaction.user.roles)