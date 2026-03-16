import os
import time
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
from src.logger import get_logger

load_dotenv()

# Logger para este módulo
logger = get_logger()


class VivoClient:
    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.session = requests.Session()
        
        self.usuario = os.getenv("VIVO_USER")
        self.password = os.getenv("VIVO_PASSWORD")
        
        self.max_reintentos = 3
        self.tiempo_espera = 5
        
        self.query_endpoint = self.endpoint.replace("sparqlUpdate", "sparqlQuery")
    
    def _get_auth(self):
        return HTTPBasicAuth(self.usuario, self.password)
    
    def _get_headers_update(self):
        return {
            'Content-Type': 'application/sparql-update',
            'Accept': 'application/json'
        }
    
    def _get_headers_query(self):
        return {'Accept': 'application/sparql-results+json'}
    
    def verificar_conexion(self):
        """Verifica la conexión con VIVO."""
        try:
            test_query = "ASK { ?s ?p ?o }"
            
            response = self.session.get(
                self.query_endpoint,
                params={"query": test_query},
                auth=self._get_auth(),
                headers=self._get_headers_query(),
                timeout=10
            )
            
            if response.status_code == 200:
                logger.debug("Conexión con VIVO verificada")
                return True
            elif response.status_code == 401:
                logger.error("Credenciales de VIVO inválidas")
                return False
            elif response.status_code == 403:
                logger.error("Sin permisos suficientes en VIVO")
                return False
            else:
                logger.error(f"Error conectando a VIVO: HTTP {response.status_code}")
                return False
                
        except requests.exceptions.Timeout:
            logger.error("Timeout conectando a VIVO")
            return False
        except requests.exceptions.ConnectionError:
            logger.error("VIVO no disponible")
            return False
        except Exception as e:
            logger.error(f"Error verificando conexión VIVO: {e}")
            return False
    
    def ejecutar_consulta(self, sparql_query):
        """Ejecuta una consulta SPARQL SELECT/ASK."""
        try:
            response = self.session.get(
                self.query_endpoint,
                params={"query": sparql_query},
                auth=self._get_auth(),
                headers=self._get_headers_query(),
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.debug(f"Error en consulta SPARQL: HTTP {response.status_code}")
                return None
                
        except Exception as e:
            logger.debug(f"Error ejecutando consulta: {e}")
            return None
    
    def ejecutar_ask(self, sparql_query):
        """Ejecuta una consulta SPARQL ASK."""
        resultado = self.ejecutar_consulta(sparql_query)
        if resultado is not None:
            return resultado.get('boolean', False)
        return None
    
    def existe_recurso(self, uri):
        """Verifica si un recurso existe por URI."""
        query = f"ASK {{ <{uri}> ?p ?o . }}"
        resultado = self.ejecutar_ask(query)
        return resultado if resultado is not None else False
    
    def existe_publicacion_por_handle(self, handle):
        """Verifica si existe una publicación por handle."""
        if not handle:
            return False
        
        query = f"""
        PREFIX bibo: <http://purl.org/ontology/bibo/>
        ASK {{ ?pub bibo:handle "{handle}" . }}
        """
        resultado = self.ejecutar_ask(query)
        return resultado if resultado is not None else False
    
    def existe_publicacion_por_doi(self, doi):
        """Verifica si existe una publicación por DOI."""
        if not doi:
            return False
        
        query = f"""
        PREFIX bibo: <http://purl.org/ontology/bibo/>
        ASK {{ ?pub bibo:doi "{doi}" . }}
        """
        resultado = self.ejecutar_ask(query)
        return resultado if resultado is not None else False
    
    def existe_publicacion_por_titulo_y_año(self, titulo, año):
        """Verifica si existe una publicación por título y año."""
        if not titulo:
            return False
        
        titulo_escapado = titulo.replace('"', '\\"')
        
        query = f"""
        PREFIX vivo: <http://vivoweb.org/ontology/core#>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        ASK {{
            ?pub rdfs:label "{titulo_escapado}" .
            {f'?pub vivo:year "{año}"^^<http://www.w3.org/2001/XMLSchema#gYear> .' if año else ''}
        }}
        """
        resultado = self.ejecutar_ask(query)
        return resultado if resultado is not None else False
    
    def verificar_publicacion_existe(self, handle=None, doi=None, titulo=None, año=None):
        """Verifica si una publicación existe usando múltiples identificadores."""
        if doi and self.existe_publicacion_por_doi(doi):
            return (True, "DOI")
        
        if handle and self.existe_publicacion_por_handle(handle):
            return (True, "Handle")
        
        if titulo and self.existe_publicacion_por_titulo_y_año(titulo, año):
            return (True, "Título")
        
        return (False, None)
    
    def obtener_uri_publicacion_existente(self, handle=None, doi=None):
        """Obtiene la URI de una publicación existente."""
        query = None
        
        if doi:
            query = f"""
            PREFIX bibo: <http://purl.org/ontology/bibo/>
            SELECT ?pub WHERE {{ ?pub bibo:doi "{doi}" . }} LIMIT 1
            """
        elif handle:
            query = f"""
            PREFIX bibo: <http://purl.org/ontology/bibo/>
            SELECT ?pub WHERE {{ ?pub bibo:handle "{handle}" . }} LIMIT 1
            """
        
        if not query:
            return None
        
        resultado = self.ejecutar_consulta(query)
        if resultado:
            bindings = resultado.get('results', {}).get('bindings', [])
            if bindings:
                return bindings[0].get('pub', {}).get('value')
        
        return None
    
    def actualizar_perfil(self, query_sparql):
        """Ejecuta una actualización SPARQL con reintentos."""
        for intento in range(1, self.max_reintentos + 1):
            try:
                response = self.session.post(
                    self.endpoint,
                    data=query_sparql.encode('utf-8'),
                    auth=self._get_auth(),
                    headers=self._get_headers_update(),
                    timeout=30
                )
                
                if response.status_code in [200, 204]:
                    return True
                elif response.status_code == 401:
                    logger.error("Error de autenticación con VIVO")
                    return False
                elif response.status_code == 400:
                    logger.error(f"Error SPARQL: {response.text[:200]}")
                    return False
                else:
                    logger.warning(f"Intento {intento}/{self.max_reintentos}: HTTP {response.status_code}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"Intento {intento}/{self.max_reintentos}: Timeout")
            except requests.exceptions.ConnectionError:
                logger.warning(f"Intento {intento}/{self.max_reintentos}: Error de conexión")
            except Exception as e:
                logger.warning(f"Intento {intento}/{self.max_reintentos}: {e}")
            
            if intento < self.max_reintentos:
                time.sleep(self.tiempo_espera)
        
        logger.error(f"Fallo después de {self.max_reintentos} intentos")
        return False
    
    def eliminar_publicacion(self, uri):
        """Elimina una publicación y sus autorías."""
        query_autorias = f"""
        PREFIX vivo: <http://vivoweb.org/ontology/core#>
        DELETE {{
            ?authorship ?p ?o .
        }}
        WHERE {{
            <{uri}> vivo:relatedBy ?authorship .
            ?authorship a vivo:Authorship .
            ?authorship ?p ?o .
        }}
        """
        self.actualizar_perfil(query_autorias)
        
        query_pub = f"DELETE WHERE {{ <{uri}> ?p ?o . }}"
        return self.actualizar_perfil(query_pub)
    
    def actualizar_publicacion(self, uri_existente, nueva_query):
        """Actualiza una publicación existente."""
        logger.debug(f"Actualizando publicación: {uri_existente}")
        if self.eliminar_publicacion(uri_existente):
            return self.actualizar_perfil(nueva_query)
        return False