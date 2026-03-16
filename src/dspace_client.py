import os
import requests
from dotenv import load_dotenv
from src.logger import get_logger

load_dotenv()

# Logger para este módulo
logger = get_logger()


class DSpaceClient:
    def __init__(self, api_url):
        self.api_url = api_url
        self.token = None
        self.csrf_token = None
        self.session = requests.Session()
        
        self.usuario = os.getenv("DSPACE_USER")
        self.password = os.getenv("DSPACE_PASSWORD")
    
    def login(self):
        """Autentica con DSpace 7+ y obtiene token JWT."""
        try:
            # Obtener CSRF token
            csrf_url = f"{self.api_url}/security/csrf"
            csrf_response = self.session.get(csrf_url)
            
            if csrf_response.status_code == 200:
                self.csrf_token = csrf_response.headers.get("DSPACE-XSRF-TOKEN")
            
            # Login
            login_url = f"{self.api_url}/authn/login"
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "X-XSRF-TOKEN": self.csrf_token
            }
            data = {
                "user": self.usuario,
                "password": self.password
            }
            
            response = self.session.post(login_url, headers=headers, data=data)
            
            if response.status_code == 200:
                self.token = response.headers.get("Authorization")
                logger.debug("Autenticación con DSpace exitosa")
                return True
            else:
                logger.error(f"Error de autenticación DSpace: HTTP {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error conectando a DSpace: {e}")
            return False
    
    def _get_headers(self):
        """Retorna headers con autenticación."""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if self.token:
            headers["Authorization"] = self.token
        if self.csrf_token:
            headers["X-XSRF-TOKEN"] = self.csrf_token
        return headers
    
    def verificar_sesion(self):
        """Verifica si la sesión actual es válida."""
        try:
            status_url = f"{self.api_url}/authn/status"
            response = self.session.get(status_url, headers=self._get_headers())
            
            if response.status_code == 200:
                data = response.json()
                return data.get("authenticated", False)
            return False
        except Exception:
            return False
    
    def refresh_token(self):
        """Renueva el token si expiró."""
        if not self.verificar_sesion():
            logger.debug("Sesión expirada, re-autenticando...")
            return self.login()
        return True
    
    def logout(self):
        """Cierra la sesión en DSpace."""
        try:
            logout_url = f"{self.api_url}/authn/logout"
            response = self.session.post(logout_url, headers=self._get_headers())
            
            if response.status_code == 204:
                self.token = None
                logger.debug("Sesión de DSpace cerrada")
                return True
            return False
        except Exception as e:
            logger.error(f"Error cerrando sesión DSpace: {e}")
            return False
    
    def obtener_items_recientes(self, limite=20):
        """Obtiene los items más recientes de DSpace."""
        if not self.token:
            if not self.login():
                return []
        
        self.refresh_token()
        
        try:
            endpoint = f"{self.api_url}/discover/search/objects"
            params = {
                "sort": "dc.date.accessioned,DESC",
                "size": limite,
                "dsoType": "ITEM"
            }
            
            response = self.session.get(
                endpoint, 
                headers=self._get_headers(),
                params=params
            )
            
            if response.status_code == 200:
                data = response.json()
                items = data.get('_embedded', {}).get('searchResult', {}).get('_embedded', {}).get('objects', [])
                logger.debug(f"Obtenidos {len(items)} items de DSpace")
                return items
            else:
                logger.error(f"Error obteniendo items: HTTP {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error extrayendo de DSpace: {e}")
            return []
    
    def obtener_item_por_uuid(self, uuid):
        """Obtiene un item específico por UUID."""
        if not self.token:
            if not self.login():
                return None
        
        try:
            endpoint = f"{self.api_url}/core/items/{uuid}"
            response = self.session.get(endpoint, headers=self._get_headers())
            
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.error(f"Error obteniendo item {uuid}: {e}")
            return None
    
    def obtener_metadatos_item(self, uuid):
        """Obtiene los metadatos completos de un item."""
        item = self.obtener_item_por_uuid(uuid)
        if item:
            return item.get('metadata', {})
        return {}