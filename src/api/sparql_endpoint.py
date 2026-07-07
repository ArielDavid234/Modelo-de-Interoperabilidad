"""
SPARQL Endpoint público para exponer Linked Open Data (LOD).
Soporta consultas federadas con SERVICE a múltiples endpoints.
"""

import os
import re
import requests
import concurrent.futures
from flask import Blueprint, request, Response, jsonify, current_app
from dotenv import load_dotenv

from src.logger import get_logger

load_dotenv()

sparql_blueprint = Blueprint('sparql', __name__)
logger = get_logger()

# ============================================================
# ENDPOINTS FEDERADOS DISPONIBLES
# ============================================================

ENDPOINTS_FEDERADOS = {
    # Datos abiertos generales
    'dbpedia': {
        'url': 'https://dbpedia.org/sparql',
        'descripcion': 'Wikipedia estructurada (DBpedia)',
        'ejemplo': 'SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 5'
    },
    'wikidata': {
        'url': 'https://query.wikidata.org/sparql',
        'descripcion': 'Base de conocimiento Wikidata',
        'ejemplo': 'SELECT ?item ?label WHERE { ?item wdt:P31 wd:Q5 . ?item rdfs:label ?label . FILTER(LANG(?label) = "es") } LIMIT 5'
    },
    
    # Vocabularios y ontologías
    'getty': {
        'url': 'http://vocab.getty.edu/sparql',
        'descripcion': 'Vocabularios Getty (arte, arquitectura)',
        'ejemplo': 'SELECT ?s ?label WHERE { ?s skos:prefLabel ?label } LIMIT 5'
    },
    
    # Patrimonio cultural
    'europeana': {
        'url': 'https://sparql.europeana.eu/',
        'descripcion': 'Patrimonio cultural europeo',
        'ejemplo': 'SELECT ?cho ?title WHERE { ?cho dc:title ?title } LIMIT 5'
    },
    
    # Datos bibliográficos
    'lobid': {
        'url': 'http://lobid.org/resources/search',
        'descripcion': 'Datos bibliográficos alemanes',
        'tipo': 'rest'
    },
    
    # Alias para VIVO local
    'local': {
        'url': 'VIVO_LOCAL',
        'descripcion': 'Endpoint VIVO local (por defecto)'
    },
    'vivo': {
        'url': 'VIVO_LOCAL',
        'descripcion': 'Alias para VIVO local'
    }
}

# Prefijos comunes para facilitar consultas
PREFIJOS_COMUNES = """
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX vivo: <http://vivoweb.org/ontology/core#>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX bibo: <http://purl.org/ontology/bibo/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX dc: <http://purl.org/dc/elements/1.1/>
PREFIX obo: <http://purl.obolibrary.org/obo/>
PREFIX vcard: <http://www.w3.org/2006/vcard/ns#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX dbo: <http://dbpedia.org/ontology/>
PREFIX dbr: <http://dbpedia.org/resource/>
"""

# Consultas no permitidas por seguridad (solo lectura)
OPERACIONES_PROHIBIDAS = ['INSERT', 'DELETE', 'DROP', 'CREATE', 'CLEAR', 'LOAD', 'COPY', 'MOVE', 'ADD']


# ============================================================
# FUNCIONES DE FEDERACIÓN
# ============================================================

def detectar_servicios(query):
    """
    Detecta cláusulas SERVICE en una consulta SPARQL.
    
    Returns:
        Lista de tuplas (endpoint_url, subquery)
    """
    # Patrón para encontrar SERVICE <url> { ... }
    pattern = r'SERVICE\s*<([^>]+)>\s*\{([^}]+(?:\{[^}]*\}[^}]*)*)\}'
    matches = re.findall(pattern, query, re.IGNORECASE | re.DOTALL)
    
    servicios = []
    for url, subquery in matches:
        url_resuelto = resolver_endpoint(url)
        servicios.append((url, url_resuelto, subquery.strip()))
    
    return servicios


def resolver_endpoint(url_o_alias):
    """
    Resuelve un alias de endpoint a su URL real.
    """
    alias = url_o_alias.lower().strip()
    
    if alias in ENDPOINTS_FEDERADOS:
        endpoint_info = ENDPOINTS_FEDERADOS[alias]
        if endpoint_info['url'] == 'VIVO_LOCAL':
            return current_app.config.get('VIVO_SPARQL_QUERY', '')
        return endpoint_info['url']
    
    if url_o_alias.startswith('http'):
        return url_o_alias
    
    return url_o_alias


def ejecutar_query_endpoint(endpoint_url, query, timeout=30):
    """
    Ejecuta una consulta SPARQL en un endpoint específico.
    """
    try:
        if 'PREFIX' not in query.upper():
            query = PREFIJOS_COMUNES + query
        
        response = requests.get(
            endpoint_url,
            params={'query': query},
            headers={
                'Accept': 'application/sparql-results+json',
                'User-Agent': 'UCLV-Interoperability-Engine/1.0'
            },
            timeout=timeout
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"Error en {endpoint_url}: HTTP {response.status_code}")
            return None
            
    except requests.exceptions.Timeout:
        logger.warning(f"Timeout en {endpoint_url}")
        return None
    except Exception as e:
        logger.error(f"Error consultando {endpoint_url}: {e}")
        return None


def ejecutar_consulta_federada(query, formato='application/sparql-results+json'):
    """
    Ejecuta una consulta que puede contener cláusulas SERVICE federadas.
    
    Estrategia:
    1. Detectar cláusulas SERVICE
    2. Ejecutar cada SERVICE en paralelo
    3. Combinar resultados
    """
    servicios = detectar_servicios(query)
    
    if not servicios:
        return ejecutar_query_vivo(query, formato)
    
    logger.info(f"Consulta federada detectada: {len(servicios)} SERVICE(s)")
    
    # Ejecutar cada SERVICE en paralelo
    resultados_servicios = {}
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = {}
        
        for alias, endpoint_url, subquery in servicios:
            service_query = f"SELECT * WHERE {{ {subquery} }}"
            future = executor.submit(ejecutar_query_endpoint, endpoint_url, service_query)
            futures[future] = alias
        
        for future in concurrent.futures.as_completed(futures, timeout=60):
            alias = futures[future]
            try:
                resultado = future.result()
                if resultado:
                    bindings = resultado.get('results', {}).get('bindings', [])
                    resultados_servicios[alias] = bindings
                    logger.debug(f"SERVICE <{alias}>: {len(bindings)} resultados")
            except Exception as e:
                logger.error(f"Error en SERVICE <{alias}>: {e}")
                resultados_servicios[alias] = {'error': str(e)}
    
    # Ejecutar parte local (sin los SERVICE)
    query_local = query
    for alias, endpoint_url, subquery in servicios:
        patron = rf'SERVICE\s*<{re.escape(alias)}>\s*\{{[^}}]+(?:\{{[^}}]*\}}[^}}]*)*\}}'
        query_local = re.sub(patron, '', query_local, flags=re.IGNORECASE | re.DOTALL)
    
    # Limpiar query local
    query_local = re.sub(r'\s+', ' ', query_local).strip()
    
    resultado_local = None
    if 'SELECT' in query_local.upper() or 'ASK' in query_local.upper():
        res, _, code = ejecutar_query_vivo(query_local, formato)
        if code == 200 and isinstance(res, bytes):
            import json
            try:
                resultado_local = json.loads(res.decode('utf-8'))
            except:
                resultado_local = None
    
    # Construir respuesta combinada
    respuesta = {
        'federacion': {
            'es_federada': True,
            'servicios_consultados': list(resultados_servicios.keys()),
            'total_servicios': len(resultados_servicios)
        },
        'resultados': {
            'local': resultado_local,
            'federados': resultados_servicios
        }
    }
    
    return (respuesta, 'application/json', 200)


def validar_query(query):
    """
    Valida que la query sea de solo lectura.
    """
    query_upper = query.upper()
    
    for op in OPERACIONES_PROHIBIDAS:
        if op in query_upper and 'SERVICE' not in query_upper:
            return (False, f'Operación no permitida: {op}. Este endpoint es de solo lectura.')
    
    operaciones_lectura = ['SELECT', 'ASK', 'DESCRIBE', 'CONSTRUCT']
    tiene_lectura = any(op in query_upper for op in operaciones_lectura)
    
    if not tiene_lectura:
        return (False, 'La consulta debe ser SELECT, ASK, DESCRIBE o CONSTRUCT')
    
    return (True, None)


def ejecutar_query_vivo(query, formato='application/sparql-results+json'):
    """
    Ejecuta una consulta SPARQL en VIVO.
    
    Args:
        query: Consulta SPARQL
        formato: Formato de respuesta deseado
    
    Returns:
        Tuple (respuesta, content_type, status_code)
    """
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    
    if not vivo_endpoint:
        return (
            {'error': 'SPARQL endpoint no configurado'},
            'application/json',
            503
        )
    
    try:
        # Agregar prefijos si no están presentes
        if 'PREFIX' not in query.upper():
            query = PREFIJOS_COMUNES + query
        
        response = requests.get(
            vivo_endpoint,
            params={'query': query},
            headers={'Accept': formato},
            timeout=60
        )
        
        if response.status_code == 200:
            content_type = response.headers.get('Content-Type', formato)
            return (response.content, content_type, 200)
        else:
            return (
                {'error': f'Error en VIVO: HTTP {response.status_code}', 
                 'detalle': response.text[:500]},
                'application/json',
                response.status_code
            )
            
    except requests.exceptions.Timeout:
        return (
            {'error': 'Timeout al consultar VIVO'},
            'application/json',
            504
        )
    except requests.exceptions.ConnectionError:
        return (
            {'error': 'No se puede conectar a VIVO'},
            'application/json',
            503
        )
    except Exception as e:
        logger.error(f"Error en SPARQL endpoint: {e}")
        return (
            {'error': str(e)},
            'application/json',
            500
        )


@sparql_blueprint.route('', methods=['GET', 'POST'])
def sparql_query():
    """
    Endpoint SPARQL público con soporte para consultas federadas.
    
    Soporta:
    - GET con parámetro 'query'
    - POST con query en el body o como parámetro
    - Consultas federadas con SERVICE <endpoint> { ... }
    
    Formatos de respuesta según Accept header:
    - application/sparql-results+json (default)
    - application/sparql-results+xml
    - text/csv
    """
    
    # Obtener query
    if request.method == 'GET':
        query = request.args.get('query')
    else:
        query = request.form.get('query') or request.data.decode('utf-8')
        if not query:
            query = request.args.get('query')
    
    if not query:
        return jsonify({
            'error': 'Se requiere el parámetro "query"',
            'ejemplo': '/sparql?query=SELECT * WHERE { ?s ?p ?o } LIMIT 10',
            'federacion': {
                'descripcion': 'Usa SERVICE <endpoint> { } para consultas federadas',
                'ejemplo': 'SELECT * WHERE { ?local vivo:title ?t . SERVICE <dbpedia> { ?s dbo:abstract ?abs } }',
                'endpoints_disponibles': '/sparql/endpoints'
            }
        }), 400
    
    # Validar query
    es_valida, mensaje_error = validar_query(query)
    if not es_valida:
        return jsonify({'error': mensaje_error}), 403
    
    logger.debug(f"SPARQL query: {query[:100]}...")
    
    # Determinar formato de respuesta
    accept = request.headers.get('Accept', 'application/sparql-results+json')
    
    if 'json' in accept:
        formato = 'application/sparql-results+json'
    elif 'xml' in accept:
        formato = 'application/sparql-results+xml'
    elif 'csv' in accept:
        formato = 'text/csv'
    else:
        formato = 'application/sparql-results+json'
    
    # Detectar si es consulta federada
    if 'SERVICE' in query.upper():
        logger.info("Ejecutando consulta federada...")
        resultado, content_type, status_code = ejecutar_consulta_federada(query, formato)
    else:
        resultado, content_type, status_code = ejecutar_query_vivo(query, formato)
    
    if isinstance(resultado, dict):
        return jsonify(resultado), status_code
    else:
        return Response(resultado, mimetype=content_type, status=status_code)


@sparql_blueprint.route('/endpoints', methods=['GET'])
def listar_endpoints():
    """Lista todos los endpoints federados disponibles."""

    endpoints = {}
    for alias, info in ENDPOINTS_FEDERADOS.items():
        endpoints[alias] = {
            'url': info['url'] if info['url'] != 'VIVO_LOCAL' else 'VIVO Local',
            'descripcion': info.get('descripcion', ''),
            'tipo': info.get('tipo', 'sparql'),
            'uso': f"SERVICE <{alias}> {{ ... }}"
        }

    if 'text/html' in request.headers.get('Accept', ''):
        icons = {
            'dbpedia':  '&#127758;',
            'wikidata': '&#128202;',
            'getty':    '&#127912;',
            'europeana':'&#127963;',
            'lobid':    '&#128218;',
            'local':    '&#128196;',
            'vivo':     '&#128196;',
        }
        type_colors = {'sparql': '#2e6da4', 'rest': '#27ae60'}

        cards = ''
        for alias, ep in endpoints.items():
            icon   = icons.get(alias, '&#127760;')
            tipo   = ep['tipo']
            tcolor = type_colors.get(tipo, '#888')
            url    = ep['url']
            url_html = (f'<a href="{url}" target="_blank" class="ep-url">{url}</a>'
                        if url.startswith('http') else f'<span class="ep-url-local">{url}</span>')
            cards += f"""
                <div class="ep-card">
                    <div class="ep-icon">{icon}</div>
                    <div class="ep-body">
                        <div class="ep-head">
                            <span class="ep-alias">{alias}</span>
                            <span class="ep-type" style="background:{tcolor}">{tipo.upper()}</span>
                        </div>
                        <p class="ep-desc">{ep['descripcion']}</p>
                        <div class="ep-row"><span class="ep-lbl">URL</span>{url_html}</div>
                        <div class="ep-row"><span class="ep-lbl">Uso</span><code class="ep-uso">{ep['uso']}</code></div>
                    </div>
                </div>"""

        ejemplo = (
            'SELECT ?titulo ?abstract\n'
            'WHERE {\n'
            '    ?pub vivo:title ?titulo .\n'
            '    SERVICE &lt;dbpedia&gt; {\n'
            '        ?recurso dbo:abstract ?abstract .\n'
            '        FILTER(LANG(?abstract) = "es")\n'
            '    }\n'
            '}\n'
            'LIMIT 10'
        )

        html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Endpoints Federados SPARQL &mdash; UCLV</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }}
        header {{ background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }}
        .top {{ display: flex; align-items: center; gap: 16px; }}
        header h1 {{ font-size: 1.5rem; }}
        header p {{ font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }}
        .badge {{ display: inline-block; background: rgba(255,255,255,0.2); border-radius: 20px; padding: 3px 12px; font-size: 0.75rem; margin-left: 8px; vertical-align: middle; }}
        .back-btn {{ background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); white-space: nowrap; }}
        .back-btn:hover {{ background: rgba(255,255,255,0.25); }}
        main {{ max-width: 900px; margin: 32px auto; padding: 0 20px; }}
        /* ---- info card ---- */
        .info-card {{ background: white; border-radius: 10px; padding: 20px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }}
        .info-card h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 10px; }}
        .info-card p {{ font-size: 0.88rem; color: #555; line-height: 1.6; }}
        /* ---- endpoint cards ---- */
        .section-title {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 14px; }}
        .ep-card {{ background: white; border-radius: 10px; padding: 20px 22px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 14px; display: flex; gap: 18px; align-items: flex-start; border-left: 4px solid #2e6da4; }}
        .ep-icon {{ font-size: 2rem; line-height: 1; padding-top: 2px; }}
        .ep-body {{ flex: 1; min-width: 0; }}
        .ep-head {{ display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }}
        .ep-alias {{ font-size: 1rem; font-weight: 700; color: #1a3a5c; }}
        .ep-type {{ color: white; font-size: 0.68rem; font-weight: 700; padding: 2px 9px; border-radius: 10px; letter-spacing: 0.5px; }}
        .ep-desc {{ font-size: 0.86rem; color: #555; margin-bottom: 10px; }}
        .ep-row {{ display: flex; align-items: baseline; gap: 8px; margin-bottom: 5px; font-size: 0.84rem; }}
        .ep-lbl {{ font-size: 0.72rem; font-weight: 700; color: #888; text-transform: uppercase; white-space: nowrap; min-width: 32px; }}
        .ep-url {{ color: #2e6da4; text-decoration: none; word-break: break-all; }}
        .ep-url:hover {{ text-decoration: underline; }}
        .ep-url-local {{ color: #27ae60; font-weight: 600; }}
        .ep-uso {{ background: #eef2f7; color: #1a3a5c; padding: 3px 8px; border-radius: 4px; font-size: 0.82rem; }}
        /* ---- ejemplo card ---- */
        .ejemplo-card {{ background: #1e2a3a; border-radius: 10px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.15); margin-bottom: 24px; }}
        .ejemplo-card .ej-header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }}
        .ejemplo-card h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #7a9cc0; }}
        pre {{ font-family: 'Consolas','Cascadia Code','Courier New',monospace; font-size: 0.87rem; line-height: 1.65; white-space: pre-wrap; color: #cdd9e5; }}
        .kw {{ color: #ff7b72; }}
        .var {{ color: #79b8ff; }}
        .svc {{ color: #ffab70; }}
        .cmt {{ color: #6a9955; }}
        .copy-btn {{ background: rgba(255,255,255,0.08); color: #7a9cc0; border: 1px solid rgba(255,255,255,0.15); padding: 5px 12px; border-radius: 5px; font-size: 0.78rem; cursor: pointer; }}
        .copy-btn:hover {{ background: rgba(255,255,255,0.18); color: white; }}
        footer {{ text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }}
    </style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#127760; Endpoints Federados <span class="badge">SPARQL</span></h1>
                <p>Endpoints disponibles para consultas federadas con SERVICE &mdash; Repositorio UCLV</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        <div class="info-card">
            <h2>&#128161; C&#243;mo usar</h2>
            <p>Incluye la cláusula <code><strong>SERVICE &lt;alias&gt; {{ subquery }}</strong></code> en tu consulta SPARQL
            para federar con cualquiera de los endpoints listados abajo.
            Envía tu consulta al endpoint principal: <code>/sparql?query=…</code></p>
        </div>

        <p class="section-title">&#128200; {len(endpoints)} endpoints disponibles</p>
        {cards}

        <div class="ejemplo-card">
            <div class="ej-header">
                <h2>&#128196; Ejemplo de consulta federada</h2>
                <button class="copy-btn" id="copy-ej" onclick="copyEj()">&#128203; Copiar</button>
            </div>
            <pre id="ej-code">{ejemplo}</pre>
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
    <script>
        (function() {{
            var pre = document.getElementById('ej-code');
            var h = pre.innerHTML;
            h = h.replace(/\\b(SELECT|WHERE|FILTER|LIMIT|SERVICE|OPTIONAL|UNION|GRAPH)\\b/g, '<span class="kw">$1</span>');
            h = h.replace(/(\\?[\\w]+)/g, '<span class="var">$1</span>');
            h = h.replace(/(&lt;[^&gt;]+&gt;)/g, '<span class="svc">$1</span>');
            h = h.replace(/(#[^\\n]*)/g, '<span class="cmt">$1</span>');
            pre.innerHTML = h;
        }})();
        function copyEj() {{
            var text = document.getElementById('ej-code').textContent;
            navigator.clipboard.writeText(text).then(function() {{
                var b = document.getElementById('copy-ej');
                b.textContent = '\\u2713 Copiado';
                setTimeout(function() {{ b.innerHTML = '&#128203; Copiar'; }}, 2000);
            }});
        }}
    </script>
</body>
</html>"""
        return Response(html, mimetype='text/html')

    return jsonify({
        'endpoints_federados': endpoints,
        'uso': 'Usa SERVICE <alias> { subquery } en tu consulta SPARQL',
        'ejemplo': (
            '\nSELECT ?titulo ?abstract\nWHERE {\n'
            '    ?pub vivo:title ?titulo .\n'
            '    SERVICE <dbpedia> {\n'
            '        ?recurso dbo:abstract ?abstract .\n'
            '        FILTER(LANG(?abstract) = "es")\n'
            '    }\n'
            '}\nLIMIT 10\n'
        )
    })


@sparql_blueprint.route('/ui', methods=['GET'])
def sparql_ui():
    """Interfaz web para probar consultas SPARQL con soporte de federación."""
    
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>SPARQL Endpoint Federado - UCLV</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            h1 { color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
            h3 { color: #555; margin-top: 25px; }
            textarea { width: 100%; height: 200px; font-family: 'Courier New', monospace; font-size: 14px; padding: 10px; border: 1px solid #ddd; border-radius: 4px; }
            button { padding: 12px 25px; background: #007bff; color: white; border: none; cursor: pointer; margin-top: 10px; border-radius: 4px; font-size: 16px; }
            button:hover { background: #0056b3; }
            button.secondary { background: #6c757d; margin-left: 10px; }
            pre { background: #f8f9fa; padding: 15px; overflow-x: auto; border-radius: 4px; border: 1px solid #e9ecef; max-height: 400px; overflow-y: auto; }
            .info { background: #e7f3ff; padding: 15px; border-radius: 5px; margin-bottom: 20px; border-left: 4px solid #007bff; }
            .federation-info { background: #fff3cd; padding: 15px; border-radius: 5px; margin: 20px 0; border-left: 4px solid #ffc107; }
            .endpoints { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 15px; margin: 20px 0; }
            .endpoint-card { background: #f8f9fa; padding: 15px; border-radius: 5px; border: 1px solid #dee2e6; }
            .endpoint-card h4 { margin: 0 0 10px 0; color: #007bff; }
            .endpoint-card code { background: #e9ecef; padding: 2px 6px; border-radius: 3px; font-size: 12px; }
            .examples { margin: 20px 0; }
            .example-btn { padding: 8px 15px; margin: 5px; background: #28a745; font-size: 14px; }
            .example-btn:hover { background: #218838; }
            .loading { display: none; color: #007bff; font-weight: bold; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔗 SPARQL Endpoint Federado - UCLV</h1>
            
            <div class="info">
                <strong>Endpoint URL:</strong> /sparql<br>
                <strong>Métodos:</strong> GET, POST<br>
                <strong>Formatos:</strong> JSON, XML, CSV<br>
                <strong>Federación:</strong> ✅ Soportada via SERVICE &lt;endpoint&gt; { }
            </div>
            
            <div class="federation-info">
                <strong>🌐 Consultas Federadas:</strong><br>
                Puedes consultar múltiples fuentes de datos usando <code>SERVICE &lt;endpoint&gt; { ... }</code><br>
                Endpoints disponibles: <strong>dbpedia, wikidata, getty, europeana, local</strong>
            </div>
            
            <h3>Endpoints Federados Disponibles</h3>
            <div class="endpoints">
                <div class="endpoint-card">
                    <h4>🌍 dbpedia</h4>
                    <p>Wikipedia estructurada</p>
                    <code>SERVICE &lt;dbpedia&gt; { ?s dbo:abstract ?o }</code>
                </div>
                <div class="endpoint-card">
                    <h4>📊 wikidata</h4>
                    <p>Base de conocimiento Wikidata</p>
                    <code>SERVICE &lt;wikidata&gt; { ?s wdt:P31 ?o }</code>
                </div>
                <div class="endpoint-card">
                    <h4>🎨 getty</h4>
                    <p>Vocabularios de arte</p>
                    <code>SERVICE &lt;getty&gt; { ?s skos:prefLabel ?o }</code>
                </div>
                <div class="endpoint-card">
                    <h4>🏛️ europeana</h4>
                    <p>Patrimonio cultural europeo</p>
                    <code>SERVICE &lt;europeana&gt; { ?s dc:title ?o }</code>
                </div>
            </div>
            
            <h3>Consulta SPARQL</h3>
            <textarea id="query">PREFIX vivo: <http://vivoweb.org/ontology/core#>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?publicacion ?titulo ?autor
WHERE {
    ?publicacion a vivo:AcademicArticle .
    ?publicacion rdfs:label ?titulo .
    OPTIONAL {
        ?publicacion vivo:relatedBy ?auth .
        ?auth vivo:relates ?persona .
        ?persona foaf:name ?autor .
    }
}
LIMIT 10</textarea>
            <br>
            <button onclick="ejecutar()">▶ Ejecutar</button>
            <button class="secondary" onclick="limpiar()">🗑 Limpiar</button>
            <span class="loading" id="loading">⏳ Ejecutando consulta...</span>
            
            <h3>Ejemplos de Consultas</h3>
            <div class="examples">
                <button class="example-btn" onclick="setQuery('local')">📚 Publicaciones locales</button>
                <button class="example-btn" onclick="setQuery('autores')">👥 Autores</button>
                <button class="example-btn" onclick="setQuery('federada_dbpedia')">🌐 DBpedia</button>
                <button class="example-btn" onclick="setQuery('federada_wikidata')">🌐 Wikidata</button>
            </div>
            
            <h3>Resultado</h3>
            <pre id="resultado">Los resultados aparecerán aquí...</pre>
        </div>
        
        <script>
            const ejemplos = {
                local: `PREFIX vivo: <http://vivoweb.org/ontology/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX bibo: <http://purl.org/ontology/bibo/>

SELECT ?pub ?titulo ?fecha
WHERE {
    ?pub a ?tipo .
    ?pub rdfs:label ?titulo .
    OPTIONAL { ?pub vivo:dateTimeValue ?fecha }
    FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book))
}
LIMIT 20`,

                autores: `PREFIX foaf: <http://xmlns.com/foaf/0.1/>

SELECT DISTINCT ?persona ?nombre
WHERE {
    ?persona a foaf:Person .
    ?persona foaf:name ?nombre .
}
LIMIT 20`,

                federada_dbpedia: `PREFIX dbo: <http://dbpedia.org/ontology/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Consulta federada a DBpedia
# Busca universidades en DBpedia
SELECT ?universidad ?nombre ?pais
WHERE {
    SERVICE <dbpedia> {
        ?universidad a dbo:University .
        ?universidad rdfs:label ?nombre .
        ?universidad dbo:country ?pais .
        FILTER(LANG(?nombre) = "es")
    }
}
LIMIT 10`,

                federada_wikidata: `PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Consulta federada a Wikidata
# Busca universidades de Cuba
SELECT ?uni ?nombre
WHERE {
    SERVICE <wikidata> {
        ?uni wdt:P31 wd:Q3918 .      # instancia de universidad
        ?uni wdt:P17 wd:Q241 .        # país: Cuba
        ?uni rdfs:label ?nombre .
        FILTER(LANG(?nombre) = "es")
    }
}
LIMIT 10`
            };
            
            function setQuery(nombre) {
                document.getElementById('query').value = ejemplos[nombre];
            }
            
            function limpiar() {
                document.getElementById('resultado').textContent = 'Los resultados aparecerán aquí...';
            }
            
            function ejecutar() {
                const query = document.getElementById('query').value;
                const resultado = document.getElementById('resultado');
                const loading = document.getElementById('loading');
                
                loading.style.display = 'inline';
                resultado.textContent = 'Ejecutando consulta...';
                
                fetch('/sparql?query=' + encodeURIComponent(query), {
                    headers: { 'Accept': 'application/sparql-results+json' }
                })
                .then(r => r.json())
                .then(data => {
                    loading.style.display = 'none';
                    resultado.textContent = JSON.stringify(data, null, 2);
                })
                .catch(err => {
                    loading.style.display = 'none';
                    resultado.textContent = 'Error: ' + err;
                });
            }
        </script>
    </body>
    </html>
    """
    
    return Response(html, mimetype='text/html')


@sparql_blueprint.route('/prefixes', methods=['GET'])
def get_prefixes():
    """Retorna los prefijos disponibles."""
    prefijos = {}
    for linea in PREFIJOS_COMUNES.strip().split('\n'):
        if linea.startswith('PREFIX'):
            partes = linea.replace('PREFIX ', '').split(': <')
            if len(partes) == 2:
                nombre = partes[0].strip()
                uri = partes[1].rstrip('>')
                prefijos[nombre] = uri
    
    return jsonify({
        'prefijos': prefijos,
        'uso': 'Estos prefijos se agregan automáticamente si no están en la consulta'
    })
