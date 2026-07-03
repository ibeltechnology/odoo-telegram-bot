"""Point d'entrée FastAPI"""

import json
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Dict, Any
from pathlib import Path

from .odoo_client import Odoo19Client
from .deepseek_ai import DeepSeekAI
from .telegram_bot import OdooTelegramBot

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Chargement de la configuration
CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.json"
with open(CONFIG_PATH, 'r') as f:
    config = json.load(f)

# Initialisation des clients
odoo_client = Odoo19Client(
    base_url=config['odoo']['url'],
    api_key=config['odoo']['api_key'],
    database=config['odoo'].get('database'),
    debug=False
)

deepseek = DeepSeekAI(
    api_key=config['deepseek']['api_key'],
    base_url=config['deepseek'].get('base_url', 'https://api.deepseek.com/v1'),
    model=config['deepseek'].get('model', 'deepseek-chat')
)

# Initialisation du bot Telegram
telegram_bot = OdooTelegramBot(
    token=config['telegram']['token'],
    odoo_client=odoo_client,
    deepseek=deepseek
)

# Application FastAPI
app = FastAPI(
    title="Odoo Telegram Bot API",
    description="API pour interagir avec Odoo via Telegram et DeepSeek",
    version="1.0.0"
)


# === Modèles Pydantic ===
class NLQuery(BaseModel):
    """Requête en langage naturel"""
    query: str
    user_id: Optional[str] = None


class CommandResponse(BaseModel):
    """Réponse à une commande"""
    success: bool
    action: str
    model: str
    result: Any
    formatted: str
    error: Optional[str] = None


class BotStatus(BaseModel):
    """Statut du bot"""
    running: bool
    total_requests: int
    successful_requests: int
    failed_requests: int
    success_rate: float


# === Routes API ===

@app.get("/")
async def root():
    """Route racine"""
    return {
        "service": "Odoo Telegram Bot API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": [
            "/",
            "/health",
            "/chat",
            "/command",
            "/bot/status",
            "/bot/start",
            "/bot/stop"
        ]
    }


@app.get("/health")
async def health():
    """Vérification de santé"""
    return {
        "status": "healthy",
        "odoo_connected": True,  # À améliorer avec un vrai check
        "deepseek_available": True,
        "telegram_bot": "running" if telegram_bot.application else "stopped"
    }


@app.post("/chat", response_model=CommandResponse)
async def chat(query: NLQuery):
    """
    Interagit avec Odoo en langage naturel via DeepSeek.
    """
    try:
        # 1. Analyser la requête
        command = deepseek.parse_natural_language(query.query)
        
        # 2. Exécuter la commande
        action = command.get('action')
        model = command.get('model')
        params = command.get('params', {})
        
        if action == 'search_read':
            result = odoo_client.search_read(
                model,
                domain=params.get('domain', []),
                fields=params.get('fields'),
                limit=params.get('limit', 20)
            )
        elif action == 'create':
            result = odoo_client.create(
                model,
                vals_list=params.get('vals_list', [])
            )
        elif action == 'write':
            result = odoo_client.write(
                model,
                ids=params.get('ids', []),
                vals=params.get('vals', {})
            )
        elif action == 'unlink':
            result = odoo_client.unlink(
                model,
                ids=params.get('ids', [])
            )
        elif action == 'read':
            result = odoo_client.read(
                model,
                ids=params.get('ids', []),
                fields=params.get('fields')
            )
        elif action == 'search':
            result = odoo_client.search(
                model,
                domain=params.get('domain', [])
            )
        else:
            raise ValueError(f"Action non supportée: {action}")
        
        # 3. Formater le résultat
        formatted = deepseek.format_result(result)
        
        return CommandResponse(
            success=True,
            action=action,
            model=model,
            result=result,
            formatted=formatted
        )
        
    except Exception as e:
        logger.error(f"Erreur: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/command")
async def execute_command(command: Dict[str, Any]):
    """
    Exécute une commande Odoo structurée.
    
    Format attendu:
    {
        "action": "search_read",
        "model": "res.partner",
        "params": {
            "domain": [["name", "ilike", "Dupont"]],
            "fields": ["name", "email"],
            "limit": 10
        }
    }
    """
    try:
        action = command.get('action')
        model = command.get('model')
        params = command.get('params', {})
        
        if action == 'search_read':
            result = odoo_client.search_read(
                model,
                domain=params.get('domain', []),
                fields=params.get('fields'),
                limit=params.get('limit', 20)
            )
        elif action == 'create':
            result = odoo_client.create(
                model,
                vals_list=params.get('vals_list', [])
            )
        elif action == 'write':
            result = odoo_client.write(
                model,
                ids=params.get('ids', []),
                vals=params.get('vals', {})
            )
        elif action == 'unlink':
            result = odoo_client.unlink(
                model,
                ids=params.get('ids', [])
            )
        else:
            raise ValueError(f"Action non supportée: {action}")
        
        return {
            "success": True,
            "action": action,
            "model": model,
            "result": result
        }
        
    except Exception as e:
        logger.error(f"Erreur: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/bot/status", response_model=BotStatus)
async def bot_status():
    """Statut du bot Telegram"""
    return BotStatus(
        running=telegram_bot.application is not None and telegram_bot.application.running,
        total_requests=telegram_bot.stats['total_requests'],
        successful_requests=telegram_bot.stats['successful_requests'],
        failed_requests=telegram_bot.stats['failed_requests'],
        success_rate=telegram_bot._get_success_rate()
    )


@app.post("/bot/start")
async def start_bot(background_tasks: BackgroundTasks):
    """Démarre le bot Telegram en arrière-plan"""
    if telegram_bot.application and telegram_bot.application.running:
        return {"status": "already_running", "message": "Le bot est déjà en cours d'exécution"}
    
    background_tasks.add_task(telegram_bot.run)
    
    return {
        "status": "starting",
        "message": "Le bot Telegram a été démarré en arrière-plan"
    }


@app.post("/bot/stop")
async def stop_bot():
    """Arrête le bot Telegram"""
    if telegram_bot.application and telegram_bot.application.running:
        telegram_bot.application.stop()
        telegram_bot.application = None
        return {"status": "stopped", "message": "Le bot Telegram a été arrêté"}
    
    return {"status": "already_stopped", "message": "Le bot n'est pas en cours d'exécution"}


@app.on_event("startup")
async def startup_event():
    """Démarrage de l'application"""
    logger.info("🚀 Démarrage du service Odoo Telegram Bot")
    logger.info(f"📡 Odoo: {config['odoo']['url']}")
    logger.info(f"🤖 Telegram: {config['telegram']['token'][:10]}...")
    logger.info(f"🧠 DeepSeek: {config['deepseek']['model']}")
    
    # Démarrer automatiquement le bot
    import threading
    thread = threading.Thread(target=telegram_bot.run, daemon=True)
    thread.start()
    logger.info("✅ Bot Telegram démarré")


@app.on_event("shutdown")
async def shutdown_event():
    """Arrêt de l'application"""
    logger.info("🛑 Arrêt du service")
    if telegram_bot.application and telegram_bot.application.running:
        telegram_bot.application.stop()
