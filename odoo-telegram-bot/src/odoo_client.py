"""Client Odoo 19 avec API JSON-2 et recherche automatique"""

import requests
import json
from typing import Any, Dict, List, Optional, Union
from datetime import datetime, timedelta


class Odoo19Client:
    """Client pour l'API External JSON-2 d'Odoo 19.0"""
    
    def __init__(self, base_url: str, api_key: str, database: Optional[str] = None, debug: bool = False):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.database = database
        self.debug = debug
        
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        }
        
        if database:
            self.headers["X-Odoo-Database"] = database
    
    def call(self, model: str, method: str, **kwargs) -> Any:
        """Appelle une méthode Odoo via l'API JSON-2."""
        url = f"{self.base_url}/json/2/{model}/{method}"
        body = kwargs.copy()
        
        if self.debug:
            print(f"🔍 URL: {url}")
            print(f"🔍 Body: {json.dumps(body, indent=2)}")
        
        try:
            response = requests.post(url, headers=self.headers, json=body)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_data = response.json()
                error_detail = json.dumps(error_data, indent=2)
            except:
                error_detail = response.text
            raise ValueError(f"Erreur HTTP {response.status_code}: {error_detail}")
    
    # === Méthodes de recherche ===
    
    def search(self, model: str, domain: List[List], offset: Optional[int] = None,
               limit: Optional[int] = None, order: Optional[str] = None) -> List[int]:
        """Recherche et retourne les IDs."""
        params = {"domain": domain}
        if offset:
            params["offset"] = offset
        if limit:
            params["limit"] = limit
        if order:
            params["order"] = order
        return self.call(model, "search", **params)
    
    def search_read(self, model: str, domain: List[List], fields: Optional[List[str]] = None,
                    limit: Optional[int] = None, offset: Optional[int] = None,
                    order: Optional[str] = None) -> List[Dict]:
        """Recherche et lit des enregistrements."""
        params = {"domain": domain}
        if fields:
            params["fields"] = fields
        if limit:
            params["limit"] = limit
        if offset:
            params["offset"] = offset
        if order:
            params["order"] = order
        return self.call(model, "search_read", **params)
    
    def search_count(self, model: str, domain: List[List]) -> int:
        """Compte le nombre d'enregistrements."""
        return self.call(model, "search_count", {"domain": domain})
    
    # === Méthodes CRUD ===
    
    def read(self, model: str, ids: List[int], fields: Optional[List[str]] = None) -> List[Dict]:
        """Lit des enregistrements par leurs IDs."""
        params = {"ids": ids}
        if fields:
            params["fields"] = fields
        return self.call(model, "read", **params)
    
    def create(self, model: str, vals_list: List[Dict]) -> List[int]:
        """Crée un ou plusieurs enregistrements."""
        return self.call(model, "create", {"vals_list": vals_list})
    
    def write(self, model: str, ids: List[int], vals: Dict) -> bool:
        """Met à jour des enregistrements."""
        return self.call(model, "write", {"ids": ids, "vals": vals})
    
    def unlink(self, model: str, ids: List[int]) -> bool:
        """Supprime des enregistrements."""
        return self.call(model, "unlink", {"ids": ids})
    
    # === Méthodes avec recherche automatique (pour l'IA) ===
    
    def find_and_read(self, model: str, domain: List[List], fields: Optional[List[str]] = None,
                     limit: Optional[int] = None) -> List[Dict]:
        """Recherche et lit (alias de search_read)."""
        return self.search_read(model, domain, fields, limit)
    
    def find_and_update(self, model: str, domain: List[List], vals: Dict,
                       limit: Optional[int] = None) -> Dict[str, Any]:
        """
        Recherche des enregistrements et les met à jour automatiquement.
        """
        # 1. Recherche des IDs
        ids = self.search(model, domain, limit=limit)
        
        if not ids:
            return {
                "success": False,
                "message": "Aucun enregistrement trouvé",
                "ids_found": [],
                "ids_updated": [],
                "count": 0
            }
        
        # 2. Mise à jour
        result = self.write(model, ids, vals)
        
        return {
            "success": result,
            "message": f"{len(ids)} enregistrement(s) mis à jour" if result else "Échec de la mise à jour",
            "ids_found": ids,
            "ids_updated": ids if result else [],
            "count": len(ids)
        }
    
    def find_and_delete(self, model: str, domain: List[List],
                       limit: Optional[int] = None) -> Dict[str, Any]:
        """
        Recherche des enregistrements et les supprime automatiquement.
        """
        # 1. Recherche des IDs
        ids = self.search(model, domain, limit=limit)
        
        if not ids:
            return {
                "success": False,
                "message": "Aucun enregistrement trouvé",
                "ids_found": [],
                "ids_deleted": [],
                "count": 0
            }
        
        # 2. Suppression
        result = self.unlink(model, ids)
        
        return {
            "success": result,
            "message": f"{len(ids)} enregistrement(s) supprimé(s)" if result else "Échec de la suppression",
            "ids_found": ids,
            "ids_deleted": ids if result else [],
            "count": len(ids)
        }
    
    def find_one_and_update(self, model: str, domain: List[List], vals: Dict) -> Dict[str, Any]:
        """Trouve le premier enregistrement et le met à jour."""
        result = self.find_and_update(model, domain, vals, limit=1)
        if result['success'] and result['count'] == 0:
            result['message'] = "Aucun enregistrement trouvé pour la mise à jour"
        return result
    
    def find_one_and_delete(self, model: str, domain: List[List]) -> Dict[str, Any]:
        """Trouve le premier enregistrement et le supprime."""
        result = self.find_and_delete(model, domain, limit=1)
        if result['success'] and result['count'] == 0:
            result['message'] = "Aucun enregistrement trouvé pour la suppression"
        return result
    
    # === Méthodes utilitaires ===
    
    def get_model_info(self, model: str) -> Dict:
        """Récupère les informations d'un modèle."""
        return self.call(model, "fields_get", {"fields": []})
    
    def get_models_list(self, limit: int = 20) -> List[str]:
        """Récupère la liste des modèles disponibles."""
        try:
            result = self.search_read('ir.model', [], ['model', 'name'], limit=limit)
            return [item['model'] for item in result]
        except:
            return ['res.partner', 'sale.order', 'product.product', 'account.move']
