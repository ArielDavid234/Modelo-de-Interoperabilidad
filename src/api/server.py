"""
Servidor principal que expone:
- OAI-PMH Endpoint (/oai)
- SPARQL Endpoint (/sparql)
- API REST (/api/v1)
"""

import os
from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv

from src.api.oai_pmh import oai_blueprint
from src.api.sparql_endpoint import sparql_blueprint
from src.api.rest_api import api_blueprint
from src.logger import get_logger

load_dotenv()

logger = get_logger()


def create_app():
    """Crea y configura la aplicación Flask."""
    
    app = Flask(__name__)
    
    # Configuración
    app.config['SECRET_KEY'] = os.getenv('API_SECRET_KEY', 'clave-secreta-cambiar')
    app.config['VIVO_SPARQL_QUERY'] = os.getenv('VIVO_ENDPOINT', '').replace('sparqlUpdate', 'sparqlQuery')
    app.config['BASE_URL'] = os.getenv('API_BASE_URL', 'http://localhost:5000')
    app.config['REPOSITORY_NAME'] = os.getenv('REPOSITORY_NAME', 'Repositorio UCLV')
    app.config['ADMIN_EMAIL'] = os.getenv('ADMIN_EMAIL', 'admin@uclv.edu.cu')
    
    # Habilitar CORS para permitir consultas desde otros dominios
    CORS(app)
    
    # Registrar blueprints
    app.register_blueprint(oai_blueprint, url_prefix='/oai')
    app.register_blueprint(sparql_blueprint, url_prefix='/sparql')
    app.register_blueprint(api_blueprint, url_prefix='/api/v1')
    
    # Ruta principal
    @app.route('/')
    def index():
        return {
            'nombre': 'Motor de Interoperabilidad UCLV',
            'version': '1.0.0',
            'endpoints': {
                'oai_pmh': f"{app.config['BASE_URL']}/oai",
                'sparql': f"{app.config['BASE_URL']}/sparql",
                'api_rest': f"{app.config['BASE_URL']}/api/v1"
            },
            'documentacion': {
                'oai_pmh': '/oai?verb=Identify',
                'sparql': '/sparql (POST con query parameter)',
                'api_rest': '/api/v1/docs'
            }
        }
    
    @app.route('/health')
    def health():
        """Endpoint de salud para monitoreo."""
        return {'status': 'ok', 'service': 'interoperabilidad-uclv'}
    
    logger.info("Servidor de interoperabilidad inicializado")
    
    return app


def run_server(host='0.0.0.0', port=5000, debug=False):
    """Ejecuta el servidor."""
    app = create_app()
    
    logger.info(f"Iniciando servidor en http://{host}:{port}")
    logger.info(f"  OAI-PMH:  http://{host}:{port}/oai")
    logger.info(f"  SPARQL:   http://{host}:{port}/sparql")
    logger.info(f"  API REST: http://{host}:{port}/api/v1")
    
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run_server(debug=True)
