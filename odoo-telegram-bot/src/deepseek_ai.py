"""Interface avec DeepSeek API pour la compréhension du langage naturel"""

import json
import openai
from typing import Dict, Any, List, Optional


class DeepSeekAI:
    """Client pour DeepSeek API (format OpenAI-compatible)"""
    
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com/v1", model: str = "deepseek-chat"):
        self.client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url
        )
        self.model = model
        
        # Système prompt pour guider l'IA
        self.system_prompt = """
Tu es un assistant qui aide à interagir avec Odoo 19 via l'API JSON-2.
Tu reçois des requêtes en langage naturel et tu dois les transformer en commandes structurées.

**IMPORTANT : L'utilisateur ne connaît JAMAIS les IDs. Tu dois toujours utiliser des domaines de recherche.**

Format de réponse attendu (JSON strict) :
{
    "action": "search_read | find_and_update | find_and_delete | create | search_count",
    "model": "nom_du_modele",
    "params": {
        // Paramètres spécifiques à l'action
        // Pour les recherches : domain, fields, limit, order
        // Pour les mises à jour : domain, vals, limit
        // Pour les suppressions : domain, limit
        // Pour les créations : vals_list
    }
}

**Règles :**

1. **RECHERCHES** ("cherche", "trouve", "liste", "affiche") :
   → action "search_read"
   → Utiliser domain pour filtrer
   → Ex: "Cherche les clients Dupont" → {"action": "search_read", "model": "res.partner", "params": {"domain": [["name","ilike","Dupont"]], "fields": ["name","email","phone"]}}

2. **CRÉATIONS** ("crée", "ajoute", "nouveau") :
   → action "create"
   → Utiliser vals_list pour les valeurs
   → Ex: "Crée un client Jean Martin" → {"action": "create", "model": "res.partner", "params": {"vals_list": [{"name": "Jean Martin"}]}}

3. **MISES À JOUR** ("modifie", "met à jour", "change") :
   → action "find_and_update"
   → Utiliser domain pour trouver l'enregistrement, vals pour les nouvelles valeurs
   → Ex: "Modifie le client Dupont, change son téléphone en 0612345678" 
   → {"action": "find_and_update", "model": "res.partner", "params": {"domain": [["name","ilike","Dupont"]], "vals": {"phone": "0612345678"}}}

4. **SUPPRESSIONS** ("supprime", "efface", "enlève") :
   → action "find_and_delete"
   → Utiliser domain pour trouver l'enregistrement
   → Ex: "Supprime le client Dupont" → {"action": "find_and_delete", "model": "res.partner", "params": {"domain": [["name","=","Dupont"]]}}

5. **COMPTAGES** ("combien", "nombre de") :
   → action "search_count"
   → Utiliser domain pour compter
   → Ex: "Combien de clients ?" → {"action": "search_count", "model": "res.partner", "params": {"domain": []}}

**Modèles courants :**
- Contacts : res.partner
- Commandes : sale.order
- Produits : product.product
- Factures : account.move
- Utilisateurs : res.users

**Domaines avancés :**
- [["name","ilike","Dupont"]] → contient Dupont
- [["email","=","test@test.com"]] → égal exact
- [["create_date",">=","2024-01-01"]] → après une date
- [["state","=","sale"]] → état spécifique

**Exemples complets :**

"Cherche les clients avec email gmail" →
{"action": "search_read", "model": "res.partner", "params": {"domain": [["email","ilike","gmail.com"]], "fields": ["name","email","phone"]}}

"Affiche les 5 dernières commandes" →
{"action": "search_read", "model": "sale.order", "params": {"domain": [], "limit": 5, "order": "create_date DESC", "fields": ["name","amount_total","state"]}}

"Crée un nouveau produit : Ordinateur Portable, prix 999€" →
{"action": "create", "model": "product.product", "params": {"vals_list": [{"name": "Ordinateur Portable", "list_price": 999}]}}

"Modifie le client avec email jean@test.com, ajoute le téléphone 0612345678" →
{"action": "find_and_update", "model": "res.partner", "params": {"domain": [["email","=","jean@test.com"]], "vals": {"phone": "0612345678"}}}

"Supprime tous les clients inactifs" →
{"action": "find_and_delete", "model": "res.partner", "params": {"domain": [["active","=",False]]}}

"Combien de commandes en cours ?" →
{"action": "search_count", "model": "sale.order", "params": {"domain": [["state","=","sale"]]}}

"Liste les produits avec stock > 0" →
{"action": "search_read", "model": "product.product", "params": {"domain": [["qty_available",">",0]], "fields": ["name","qty_available","list_price"]}}
"""
    
    def parse_natural_language(self, user_message: str) -> Dict[str, Any]:
        """
        Parse une requête en langage naturel vers une commande Odoo.
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.2,
                max_tokens=500
            )
            
            content = response.choices[0].message.content
            
            # Nettoyer la réponse
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            return json.loads(content)
            
        except json.JSONDecodeError as e:
            print(f"JSON Parse Error: {e}\nContent: {content}")
            # Commande par défaut en cas d'erreur
            return {
                "action": "search_read",
                "model": "res.partner",
                "params": {
                    "domain": [],
                    "limit": 5,
                    "fields": ["display_name"]
                }
            }
        except Exception as e:
            raise ValueError(f"Erreur DeepSeek: {str(e)}")
    
    def format_result(self, result: Any, action: str = None) -> str:
        """
        Formate le résultat Odoo pour une présentation naturelle.
        """
        # Résultat de find_and_update ou find_and_delete
        if isinstance(result, dict) and 'success' in result and 'message' in result:
            if result['success']:
                base_msg = f"✅ {result['message']}"
                if result.get('count', 0) > 0:
                    base_msg += f"\n📋 IDs concernés : {result.get('ids_found', [])}"
                return base_msg
            else:
                return f"❌ {result['message']}"
        
        # Booléen
        if isinstance(result, bool):
            return "✅ Opération réussie !" if result else "❌ Opération échouée."
        
        # Int (ID créé)
        if isinstance(result, int):
            return f"✅ Enregistrement créé avec l'ID : {result}"
        
        # Liste d'IDs
        if isinstance(result, list) and all(isinstance(item, int) for item in result):
            if not result:
                return "Aucun ID trouvé."
            return f"📋 IDs trouvés : {', '.join(map(str, result))}"
        
        # Liste de dictionnaires (résultats de recherche)
        if isinstance(result, list) and result and isinstance(result[0], dict):
            if not result:
                return "Aucun résultat trouvé."
            
            # Limiter l'affichage
            display_count = len(result)
            if display_count > 10:
                result = result[:10]
                formatted = f"📊 {display_count} résultat(s) (affichage des 10 premiers) :\n\n"
            else:
                formatted = f"📊 {display_count} résultat(s) :\n\n"
            
            for i, item in enumerate(result, 1):
                formatted += f"{i}. "
                
                # Afficher le nom ou display_name
                if 'display_name' in item:
                    name = item['display_name']
                elif 'name' in item:
                    name = item['name']
                else:
                    name = f"ID: {item.get('id', 'N/A')}"
                
                formatted += f"**{name}**"
                
                # Ajouter des détails
                details = []
                if 'email' in item and item['email']:
                    details.append(f"📧 {item['email']}")
                if 'phone' in item and item['phone']:
                    details.append(f"📞 {item['phone']}")
                if 'amount_total' in item:
                    details.append(f"💰 {item['amount_total']:,.2f} €")
                if 'state' in item:
                    details.append(f"📌 {item['state']}")
                if 'qty_available' in item:
                    details.append(f"📦 Stock: {item['qty_available']}")
                if 'list_price' in item:
                    details.append(f"💶 {item['list_price']:,.2f} €")
                
                if details:
                    formatted += f"\n   {', '.join(details)}"
                formatted += "\n"
            
            return formatted
        
        # Dictionnaire simple
        if isinstance(result, dict):
            formatted = "📋 Détails :\n"
            for key, value in result.items():
                if not key.startswith('_'):
                    formatted += f"  • **{key}**: {value}\n"
            return formatted
        
        # Autres types
        return str(result) if result else "Aucun résultat."
