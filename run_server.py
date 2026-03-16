"""
Script para iniciar el servidor de interoperabilidad.
Ejecutar: python run_server.py
"""

import os
from dotenv import load_dotenv

load_dotenv()

from src.api.server import run_server

if __name__ == '__main__':
    host = os.getenv('API_HOST', '0.0.0.0')
    port = int(os.getenv('API_PORT', 5000))
    debug = os.getenv('DEBUG', 'false').lower() == 'true'
    
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║     SERVIDOR DE INTEROPERABILIDAD UCLV                   ║
    ╠══════════════════════════════════════════════════════════╣
    ║  Endpoints disponibles:                                  ║
    ║                                                          ║
    ║  • OAI-PMH:     /oai?verb=Identify                       ║
    ║  • SPARQL:      /sparql                                  ║
    ║  • SPARQL UI:   /sparql/ui                               ║
    ║  • API REST:    /api/v1/docs                             ║
    ║  • Health:      /health                                  ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    run_server(host=host, port=port, debug=debug)
