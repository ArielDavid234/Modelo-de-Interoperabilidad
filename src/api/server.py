"""
Servidor principal que expone:
- OAI-PMH Endpoint (/oai)
- SPARQL Endpoint (/sparql)
- API REST (/api/v1)
"""

import os
from flask import Flask, Response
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
        repo = app.config['REPOSITORY_NAME']
        html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Motor de Interoperabilidad UCLV</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }}
        header {{ background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 40px 30px; text-align: center; }}
        header h1 {{ font-size: 2rem; margin-bottom: 8px; }}
        header p {{ font-size: 1rem; opacity: 0.85; }}
        .badge {{ display: inline-block; background: rgba(255,255,255,0.2); border-radius: 20px; padding: 4px 14px; font-size: 0.8rem; margin-top: 10px; }}
        main {{ max-width: 960px; margin: 40px auto; padding: 0 20px; }}
        h2 {{ font-size: 0.85rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 20px; }}
        .status-bar {{ background: white; border-radius: 10px; padding: 16px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); display: flex; align-items: center; gap: 10px; margin-bottom: 36px; }}
        .dot {{ width: 10px; height: 10px; border-radius: 50%; background: #28a745; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; margin-bottom: 40px; }}
        .card {{ background: white; border-radius: 10px; padding: 26px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); border-top: 4px solid #2e6da4; transition: transform 0.15s, box-shadow 0.15s; }}
        .card:hover {{ transform: translateY(-3px); box-shadow: 0 8px 20px rgba(0,0,0,0.11); }}
        .icon {{ font-size: 2rem; margin-bottom: 12px; }}
        .card h3 {{ font-size: 1.05rem; margin-bottom: 8px; color: #1a3a5c; }}
        .card p {{ font-size: 0.87rem; color: #666; margin-bottom: 18px; line-height: 1.6; }}
        .links {{ display: flex; flex-direction: column; gap: 8px; }}
        .btn {{ display: block; padding: 9px 14px; border-radius: 6px; font-size: 0.85rem; text-decoration: none; font-weight: 500; transition: background 0.15s; }}
        .btn-primary {{ background: #2e6da4; color: white; text-align: center; }}
        .btn-primary:hover {{ background: #1a3a5c; }}
        .btn-secondary {{ background: #eef2f7; color: #2e6da4; }}
        .btn-secondary:hover {{ background: #dce6f0; }}
        footer {{ text-align: center; color: #aaa; font-size: 0.8rem; padding: 30px 20px; }}
    </style>
</head>
<body>
    <header>
        <h1>&#9881; Motor de Interoperabilidad UCLV</h1>
        <p>Integraci&#243;n sem&#225;ntica entre DSpace y VIVO</p>
        <span class="badge">v1.0.0</span>
    </header>
    <main>
        <div class="status-bar">
            <span class="dot"></span>
            <span>Servidor activo &mdash; todos los endpoints operativos</span>
            <a href="/health" class="btn btn-secondary" style="margin-left:auto; padding:6px 16px;">Verificar estado</a>
        </div>
        <h2>Interfaces disponibles</h2>
        <div class="grid">
            <div class="card">
                <div class="icon">&#128196;</div>
                <h3>OAI-PMH 2.0</h3>
                <p>Protocolo de cosecha de metadatos para agregadores como LA Referencia y OpenAIRE.</p>
                <div class="links">
                    <a href="/oai?verb=Identify" class="btn btn-primary">Identify</a>
                    <a href="/oai?verb=ListMetadataFormats" class="btn btn-secondary">ListMetadataFormats</a>
                    <a href="/oai?verb=ListRecords&amp;metadataPrefix=oai_dc" class="btn btn-secondary">ListRecords</a>
                    <a href="/oai?verb=ListSets" class="btn btn-secondary">ListSets</a>
                </div>
            </div>
            <div class="card">
                <div class="icon">&#128269;</div>
                <h3>SPARQL 1.1</h3>
                <p>Consultas sobre el grafo RDF con soporte de federaci&#243;n hacia DBpedia, Wikidata y Getty.</p>
                <div class="links">
                    <a href="/sparql/ui" class="btn btn-primary">Interfaz de consultas</a>
                    <a href="/sparql/endpoints" class="btn btn-secondary">Endpoints federados</a>
                </div>
            </div>
            <div class="card">
                <div class="icon">&#128202;</div>
                <h3>API REST</h3>
                <p>Acceso JSON a publicaciones, autores y estad&#237;sticas para sistemas institucionales.</p>
                <div class="links">
                    <a href="/api/v1/docs" class="btn btn-primary">Documentaci&#243;n</a>
                    <a href="/api/v1/publicaciones" class="btn btn-secondary">Publicaciones</a>
                    <a href="/api/v1/autores" class="btn btn-secondary">Autores</a>
                    <a href="/api/v1/estadisticas" class="btn btn-secondary">Estad&#237;sticas</a>
                </div>
            </div>
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas &mdash; {repo}</footer>
</body>
</html>"""
        return Response(html, mimetype='text/html')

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
