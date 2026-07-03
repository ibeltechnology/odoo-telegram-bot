"""Bot Telegram pour interagir avec Odoo en langage naturel - Sans IDs"""

import logging
from typing import Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

from .odoo_client import Odoo19Client
from .deepseek_ai import DeepSeekAI


logger = logging.getLogger(__name__)


class OdooTelegramBot:
    """Bot Telegram pour Odoo - Interface sans IDs"""
    
    def __init__(self, token: str, odoo_client: Odoo19Client, deepseek: DeepSeekAI):
        self.token = token
        self.odoo = odoo_client
        self.deepseek = deepseek
        self.application = None
        
        self.stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'actions': {}
        }
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Commande /start"""
        welcome_message = """
🤖 *Bienvenue sur le Bot Odoo !*

Je peux vous aider à interagir avec Odoo 19 en langage naturel.
**Vous n'avez besoin d'aucun ID technique !**

*Exemples de commandes :*
🔍 *Rechercher*
• "Cherche les clients qui s'appellent Dupont"
• "Affiche les 5 dernières commandes"
• "Liste les produits en stock"

➕ *Créer*
• "Crée un nouveau client : Jean Dupont, email jean@email.com"
• "Ajoute un produit appelé Ordinateur Portable à 999€"

✏️ *Modifier*
• "Modifie le client Dupont, change son téléphone en 0612345678"
• "Met à jour le prix du produit Ordinateur à 899€"

🗑️ *Supprimer*
• "Supprime le client avec email test@test.com"
• "Enlève tous les produits inactifs"

📊 *Compter*
• "Combien de clients avons-nous ?"
• "Nombre de commandes en cours"

*Commandes disponibles :*
/start - Afficher ce message
/help - Aide détaillée
/stats - Voir les statistiques
/models - Liste des modèles disponibles
/cancel - Annuler l'opération en cours
        """
        await update.message.reply_text(welcome_message, parse_mode='Markdown')
    
    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Commande /help"""
        help_text = """
📚 *Aide du Bot Odoo - Interface Naturelle*

*Comment utiliser ce bot :*
Envoyez-moi simplement une requête en langage naturel.
**Pas besoin d'IDs !** Je trouve les enregistrements par leurs caractéristiques.

*Exemples détaillés :*

🔍 *Rechercher des enregistrements*
• "Cherche les clients avec email gmail.com"
• "Affiche les commandes du mois dernier"
• "Liste les produits avec un prix > 100€"
• "Trouve les factures non payées"

➕ *Créer des enregistrements*
• "Crée un client : Marie Martin, email marie@test.com, téléphone 0612345678"
• "Ajoute un produit : Ordinateur Portable, prix 999€, catégorie Électronique"
• "Nouvelle commande pour le client Dupont"

✏️ *Modifier des enregistrements*
• "Modifie le client Dupont, change son email en dupont@new.com"
• "Met à jour le prix du produit 'Ordinateur' à 899€"
• "Change le statut de la commande 0001 en 'confirmé'"
• "Ajoute le téléphone 0698765432 au client avec email jean@test.com"

🗑️ *Supprimer des enregistrements*
• "Supprime le client avec l'email test@test.com"
• "Enlève tous les produits de la catégorie 'Démo'"
• "Efface les commandes de janvier 2023"

📊 *Compter et statistiques*
• "Combien de clients actifs ?"
• "Nombre de commandes en cours"
• "Compte les produits en rupture de stock"

💡 *Astuces :*
• Soyez précis dans vos descriptions
• Utilisez des mots-clés comme "avec", "qui", "où"
• Pour les dates : "janvier 2024", "le mois dernier"
• Pour les montants : "plus de 100€", "entre 50€ et 200€"

*Modèles disponibles :*
• `res.partner` - Clients et contacts
• `sale.order` - Commandes
• `product.product` - Produits
• `account.move` - Factures
• `res.users` - Utilisateurs
        """
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Commande /stats"""
        # Actions les plus utilisées
        actions_text = ""
        if self.stats['actions']:
            sorted_actions = sorted(self.stats['actions'].items(), key=lambda x: x[1], reverse=True)[:5]
            actions_text = "\n\n*Actions les plus utilisées :*\n"
            for action, count in sorted_actions:
                actions_text += f"• {action}: {count}\n"
        
        stats_text = f"""
📊 *Statistiques du Bot*

• Total des requêtes : {self.stats['total_requests']}
• ✅ Réussies : {self.stats['successful_requests']}
• ❌ Échouées : {self.stats['failed_requests']}
• 📈 Taux de succès : {self._get_success_rate()}%
{actions_text}
        """
        await update.message.reply_text(stats_text, parse_mode='Markdown')
    
    async def models(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Commande /models - Liste des modèles disponibles"""
        try:
            models = self.odoo.get_models_list(limit=30)
            if models:
                models_list = "📋 *Modèles disponibles :*\n\n"
                models_list += "Voici quelques modèles que vous pouvez utiliser :\n\n"
                for model in models[:20]:
                    # Ajouter des émojis pour les modèles courants
                    emoji = "👤" if "partner" in model else "📦" if "product" in model else "📄" if "sale" in model else "💰" if "account" in model else "📌"
                    models_list += f"{emoji} `{model}`\n"
                if len(models) > 20:
                    models_list += f"\n... et {len(models) - 20} autres modèles"
                await update.message.reply_text(models_list, parse_mode='Markdown')
            else:
                await update.message.reply_text("❌ Impossible de récupérer la liste des modèles.")
        except Exception as e:
            await update.message.reply_text(f"❌ Erreur: {str(e)}")
    
    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Commande /cancel"""
        context.user_data.clear()
        await update.message.reply_text("✅ Opération annulée.")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Gère les messages utilisateur"""
        self.stats['total_requests'] += 1
        
        user_message = update.message.text
        
        # Indicateur de chargement
        await update.message.reply_chat_action("typing")
        
        try:
            # 1. Analyser la requête avec DeepSeek
            command = self.deepseek.parse_natural_language(user_message)
            
            action = command.get('action')
            model = command.get('model')
            params = command.get('params', {})
            
            # Enregistrer l'action pour les stats
            self.stats['actions'][action] = self.stats['actions'].get(action, 0) + 1
            
            # 2. Exécuter la commande sur Odoo
            result = await self.execute_command(action, model, params)
            
            # 3. Formater le résultat
            formatted_result = self.deepseek.format_result(result, action)
            
            # 4. Envoyer la réponse
            response = f"✅ *Commande exécutée :*\n\n{formatted_result}"
            
            # Ajouter des informations supplémentaires
            if action in ['find_and_update', 'find_and_delete']:
                if isinstance(result, dict):
                    if result.get('count', 0) == 0:
                        response = f"❌ *Aucun enregistrement trouvé*\n\n{result.get('message', 'Vérifiez vos critères de recherche.')}"
            
            await update.message.reply_text(response, parse_mode='Markdown')
            
            self.stats['successful_requests'] += 1
            
        except Exception as e:
            self.stats['failed_requests'] += 1
            error_msg = str(e)
            
            # Messages d'erreur plus conviviaux
            if "Aucun enregistrement" in error_msg:
                error_msg = "Aucun enregistrement ne correspond à votre recherche. Vérifiez les critères."
            elif "not found" in error_msg.lower():
                error_msg = "Modèle ou champ non trouvé. Vérifiez le nom du modèle."
            
            await update.message.reply_text(
                f"❌ *Erreur :*\n{error_msg}\n\n*Astuce :* Essayez de reformuler votre demande ou utilisez /help pour voir des exemples.",
                parse_mode='Markdown'
            )
    
    async def execute_command(self, action: str, model: str, params: Dict) -> Any:
        """Exécute une commande Odoo sans IDs"""
        if not action or not model:
            raise ValueError("Commande incomplète: action ou modèle manquant")
        
        # Exécution selon l'action
        if action == 'search_read':
            domain = params.get('domain', [])
            fields = params.get('fields')
            limit = params.get('limit', 20)
            order = params.get('order')
            return self.odoo.search_read(model, domain, fields, limit, order=order)
        
        elif action == 'search':
            domain = params.get('domain', [])
            return self.odoo.search(model, domain)
        
        elif action == 'search_count':
            domain = params.get('domain', [])
            return self.odoo.search_count(model, domain)
        
        elif action == 'read':
            # Ne devrait pas être utilisé directement - l'IA devrait utiliser search_read
            ids = params.get('ids', [])
            if not ids:
                raise ValueError("IDs requis pour la lecture")
            fields = params.get('fields')
            return self.odoo.read(model, ids, fields)
        
        elif action == 'create':
            vals_list = params.get('vals_list', [])
            if not vals_list:
                raise ValueError("Données de création manquantes")
            return self.odoo.create(model, vals_list)
        
        elif action == 'find_and_update':
            domain = params.get('domain', [])
            vals = params.get('vals', {})
            if not domain:
                raise ValueError("Domaine de recherche requis pour la mise à jour")
            if not vals:
                raise ValueError("Valeurs de mise à jour manquantes")
            limit = params.get('limit')
            return self.odoo.find_and_update(model, domain, vals, limit)
        
        elif action == 'find_and_delete':
            domain = params.get('domain', [])
            if not domain:
                raise ValueError("Domaine de recherche requis pour la suppression")
            limit = params.get('limit')
            return self.odoo.find_and_delete(model, domain, limit)
        
        elif action == 'write':
            # Pour compatibilité, mais on utilise find_and_update de préférence
            ids = params.get('ids', [])
            vals = params.get('vals', {})
            if not ids:
                # Essayer de trouver les IDs
                domain = params.get('domain', [])
                if domain:
                    ids = self.odoo.search(model, domain)
                    if not ids:
                        return {
                            "success": False,
                            "message": "Aucun enregistrement trouvé pour la mise à jour"
                        }
                else:
                    raise ValueError("IDs ou domaine requis pour la mise à jour")
            return self.odoo.write(model, ids, vals)
        
        elif action == 'unlink':
            # Pour compatibilité, mais on utilise find_and_delete de préférence
            ids = params.get('ids', [])
            if not ids:
                domain = params.get('domain', [])
                if domain:
                    ids = self.odoo.search(model, domain)
                    if not ids:
                        return {
                            "success": False,
                            "message": "Aucun enregistrement trouvé pour la suppression"
                        }
                else:
                    raise ValueError("IDs ou domaine requis pour la suppression")
            return self.odoo.unlink(model, ids)
        
        else:
            raise ValueError(f"Action non supportée: {action}")
    
    def _get_success_rate(self) -> float:
        """Calcule le taux de succès"""
        if self.stats['total_requests'] == 0:
            return 0.0
        return round((self.stats['successful_requests'] / self.stats['total_requests']) * 100, 1)
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Gère les erreurs"""
        logger.error(f"Erreur: {context.error}")
        if update and update.effective_message:
            await update.effective_message.reply_text(
                "❌ Une erreur inattendue s'est produite.\n\n"
                "💡 *Conseil :* Essayez de reformuler votre demande plus simplement.\n"
                "Exemple : 'Cherche les clients' au lieu d'une requête complexe.",
                parse_mode='Markdown'
            )
    
    def run(self):
        """Démarre le bot"""
        self.application = Application.builder().token(self.token).build()
        
        # Commandes
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CommandHandler("help", self.help))
        self.application.add_handler(CommandHandler("stats", self.stats))
        self.application.add_handler(CommandHandler("models", self.models))
        self.application.add_handler(CommandHandler("cancel", self.cancel))
        
        # Messages
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        
        # Erreurs
        self.application.add_error_handler(self.error_handler)
        
        # Démarrer
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)
