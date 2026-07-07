"""
API REST para consultas de otros sistemas.
Provee endpoints JSON para:
- Publicaciones
- Autores/Investigadores
- Estadísticas
- Búsqueda
"""

import os
import requests
from flask import Blueprint, request, jsonify, current_app, Response
from dotenv import load_dotenv

from src.logger import get_logger

load_dotenv()

api_blueprint = Blueprint('api', __name__)
logger = get_logger()


def ejecutar_sparql(query):
    """Ejecuta una consulta SPARQL en VIVO y retorna los resultados."""
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    
    if not vivo_endpoint:
        return None
    
    prefijos = """
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX vivo: <http://vivoweb.org/ontology/core#>
    PREFIX foaf: <http://xmlns.com/foaf/0.1/>
    PREFIX bibo: <http://purl.org/ontology/bibo/>
    PREFIX dcterms: <http://purl.org/dc/terms/>
    """
    
    try:
        response = requests.get(
            vivo_endpoint,
            params={'query': prefijos + query},
            headers={'Accept': 'application/sparql-results+json'},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json().get('results', {}).get('bindings', [])
    except Exception as e:
        logger.error(f"Error en consulta SPARQL: {e}")
    
    return []


def binding_to_value(binding, key):
    """Extrae el valor de un binding SPARQL."""
    return binding.get(key, {}).get('value')


# ============================================================
# DOCUMENTACIÓN
# ============================================================

@api_blueprint.route('/docs', methods=['GET'])
def api_docs():
    """Documentación de la API."""
    base_url = current_app.config.get('BASE_URL', 'http://localhost:5000')
    b = f'{base_url}/api/v1'

    accept = request.headers.get('Accept', '')
    if 'text/html' not in accept:
        return jsonify({
            'nombre': 'API REST - Motor de Interoperabilidad UCLV',
            'version': '1.0.0',
            'base_url': b,
            'endpoints': {
                'publicaciones': {
                    'listar': 'GET /publicaciones',
                    'obtener': 'GET /publicaciones/<id>',
                    'buscar': 'GET /publicaciones/buscar?q=<termino>',
                    'por_tipo': 'GET /publicaciones/tipo/<tipo>',
                    'por_year': 'GET /publicaciones/year/<year>'
                },
                'autores': {
                    'listar': 'GET /autores',
                    'obtener': 'GET /autores/<id>',
                    'publicaciones': 'GET /autores/<id>/publicaciones'
                },
                'estadisticas': {
                    'general': 'GET /estadisticas',
                    'por_tipo': 'GET /estadisticas/tipos',
                    'por_año': 'GET /estadisticas/años'
                }
            },
            'formatos': ['application/json'],
            'paginacion': {
                'parametros': ['limit', 'offset'],
                'defaults': {'limit': 20, 'offset': 0}
            }
        })

    sections = [
        {
            'icon': '&#128196;',
            'title': 'Publicaciones',
            'desc': 'Acceso a publicaciones acad&#233;micas del repositorio.',
            'endpoints': [
                ('GET', '/publicaciones',                  'Listar todas las publicaciones',       f'{b}/publicaciones'),
                ('GET', '/publicaciones/buscar?q=&lt;q&gt;', 'Buscar por t&#233;rmino',           f'{b}/publicaciones/buscar?q=tesis'),
                ('GET', '/publicaciones/tipo/&lt;tipo&gt;', 'Filtrar por tipo',                    f'{b}/publicaciones/tipo/article'),
                ('GET', '/publicaciones/year/&lt;year&gt;', 'Filtrar por a&#241;o',               f'{b}/publicaciones/year/2024'),
                ('GET', '/publicaciones/&lt;id&gt;',        'Obtener una publicaci&#243;n por ID', None),
            ]
        },
        {
            'icon': '&#128100;',
            'title': 'Autores',
            'desc': 'Investigadores y su producci&#243;n cient&#237;fica.',
            'endpoints': [
                ('GET', '/autores',                          'Listar todos los autores',                      f'{b}/autores'),
                ('GET', '/autores/&lt;id&gt;',               'Obtener un autor por ID',                       None),
                ('GET', '/autores/&lt;id&gt;/publicaciones', 'Publicaciones de un autor espec&#237;fico',     None),
            ]
        },
        {
            'icon': '&#128202;',
            'title': 'Estad&#237;sticas',
            'desc': 'M&#233;tricas agregadas sobre el repositorio.',
            'endpoints': [
                ('GET', '/estadisticas',       'Resumen general del repositorio', f'{b}/estadisticas'),
                ('GET', '/estadisticas/tipos', 'Distribuci&#243;n por tipo',      f'{b}/estadisticas/tipos'),
            ]
        },
        {
            'icon': '&#128228;',
            'title': 'Exportaci&#243;n',
            'desc': 'Descarga de datos en distintos formatos.',
            'endpoints': [
                ('GET', '/exportar/json', 'Exportar todo en JSON', f'{b}/exportar/json'),
                ('GET', '/exportar/csv',  'Exportar todo en CSV',  f'{b}/exportar/csv'),
            ]
        },
    ]

    cards_html = ''
    for sec in sections:
        rows = ''
        for method, path, desc, link in sec['endpoints']:
            if link:
                path_html = f'<a href="{link}" class="ep-link">{path}</a>'
            else:
                path_html = f'<span class="ep-path">{path}</span>'
            rows += f'''
            <tr>
                <td><span class="badge-get">{method}</span></td>
                <td class="ep-cell">{path_html}</td>
                <td class="ep-desc">{desc}</td>
            </tr>'''
        cards_html += f'''
        <div class="card">
            <div class="card-head">
                <span class="icon">{sec["icon"]}</span>
                <div>
                    <h3>{sec["title"]}</h3>
                    <p>{sec["desc"]}</p>
                </div>
            </div>
            <table class="ep-table">
                <tbody>{rows}
                </tbody>
            </table>
        </div>'''

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API REST &mdash; Documentaci&#243;n</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }}
        header {{ background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }}
        .top {{ display: flex; align-items: center; gap: 16px; }}
        header h1 {{ font-size: 1.5rem; }}
        header p {{ font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }}
        .badge-ver {{ display: inline-block; background: rgba(255,255,255,0.2); border-radius: 20px; padding: 3px 12px; font-size: 0.75rem; margin-left: 8px; vertical-align: middle; }}
        .back-btn {{ background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); transition: background 0.15s; white-space: nowrap; }}
        .back-btn:hover {{ background: rgba(255,255,255,0.25); }}
        main {{ max-width: 960px; margin: 32px auto; padding: 0 20px; }}
        .info-bar {{ background: white; border-radius: 10px; padding: 16px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; display: flex; flex-wrap: wrap; gap: 20px; align-items: center; }}
        .info-bar code {{ background: #eef2f7; color: #1a3a5c; padding: 4px 10px; border-radius: 5px; font-size: 0.88rem; font-family: 'Consolas', monospace; }}
        .info-item {{ font-size: 0.85rem; color: #555; }}
        .info-item strong {{ color: #1a3a5c; }}
        h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 16px; }}
        .grid {{ display: flex; flex-direction: column; gap: 20px; margin-bottom: 40px; }}
        .card {{ background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); border-top: 4px solid #2e6da4; }}
        .card-head {{ display: flex; align-items: flex-start; gap: 14px; margin-bottom: 16px; }}
        .icon {{ font-size: 1.8rem; line-height: 1; margin-top: 2px; }}
        .card-head h3 {{ font-size: 1rem; color: #1a3a5c; margin-bottom: 4px; }}
        .card-head p {{ font-size: 0.84rem; color: #666; }}
        .ep-table {{ width: 100%; border-collapse: collapse; }}
        .ep-table tr {{ border-top: 1px solid #f0f2f5; }}
        .ep-table tr:first-child {{ border-top: none; }}
        .ep-table td {{ padding: 9px 8px; vertical-align: middle; font-size: 0.85rem; }}
        .badge-get {{ background: #2e6da4; color: white; padding: 3px 9px; border-radius: 4px; font-size: 0.75rem; font-weight: 700; font-family: monospace; }}
        .ep-cell {{ width: 45%; }}
        .ep-path {{ font-family: 'Consolas', monospace; color: #444; }}
        .ep-link {{ font-family: 'Consolas', monospace; color: #2e6da4; text-decoration: none; }}
        .ep-link:hover {{ text-decoration: underline; }}
        .ep-desc {{ color: #666; }}
        .note {{ background: #eef2f7; border-radius: 8px; padding: 14px 18px; font-size: 0.84rem; color: #555; margin-bottom: 16px; }}
        .note strong {{ color: #1a3a5c; }}
        footer {{ text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }}
    </style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#9881; API REST <span class="badge-ver">v1.0.0</span></h1>
                <p>Motor de Interoperabilidad UCLV &mdash; Documentaci&#243;n de endpoints</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        <div class="info-bar">
            <div class="info-item"><strong>Base URL</strong><br><code>{b}</code></div>
            <div class="info-item"><strong>Formato</strong><br>application/json</div>
            <div class="info-item"><strong>Paginaci&#243;n</strong><br><code>?limit=20&amp;offset=0</code></div>
            <div class="info-item" style="margin-left:auto">
                <a href="{b}/publicaciones" style="background:#2e6da4;color:white;padding:8px 16px;border-radius:6px;text-decoration:none;font-size:0.85rem;font-weight:500;">Probar API &#8594;</a>
            </div>
        </div>

        <div class="note">
            Los endpoints marcados con enlace son accesibles directamente. Los que contienen <code>&lt;id&gt;</code> requieren un identificador v&#225;lido.
        </div>

        <h2>Endpoints disponibles</h2>
        <div class="grid">
            {cards_html}
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
</body>
</html>"""
    return Response(html, mimetype='text/html')


# ============================================================
# PUBLICACIONES
# ============================================================

@api_blueprint.route('/publicaciones', methods=['GET'])
def listar_publicaciones():
    """Lista todas las publicaciones."""
    
    limit = request.args.get('limit', 20, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    query = f"""
    SELECT DISTINCT ?uri ?titulo ?tipo ?fecha ?handle ?doi
    WHERE {{
        ?uri a ?tipo .
        ?uri rdfs:label ?titulo .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Document))
        OPTIONAL {{ ?uri bibo:handle ?handle }}
        OPTIONAL {{ ?uri bibo:doi ?doi }}
        OPTIONAL {{ ?uri vivo:dateTimeValue ?fecha }}
    }}
    ORDER BY DESC(?fecha)
    LIMIT {limit}
    OFFSET {offset}
    """
    
    resultados = ejecutar_sparql(query)
    
    publicaciones = []
    for r in resultados:
        pub = {
            'uri': binding_to_value(r, 'uri'),
            'titulo': binding_to_value(r, 'titulo'),
            'tipo': binding_to_value(r, 'tipo'),
            'fecha': binding_to_value(r, 'fecha'),
            'handle': binding_to_value(r, 'handle'),
            'doi': binding_to_value(r, 'doi')
        }
        publicaciones.append(pub)

    if 'text/html' in request.headers.get('Accept', ''):
        def _tipo(uri):
            m = {
                'AcademicArticle': ('Art\u00edculo',  '#2e6da4'),
                'Thesis':          ('Tesis',           '#8e44ad'),
                'Book':            ('Libro',           '#27ae60'),
                'ConferencePaper': ('Conferencia',     '#e67e22'),
                'Document':        ('Documento',       '#7f8c8d'),
            }
            for k, v in m.items():
                if k in (uri or ''):
                    return v
            return (uri or '').split('#')[-1] or '?', '#888'

        rows = ''
        for p in publicaciones:
            lbl, col = _tipo(p.get('tipo'))
            doi    = p.get('doi') or ''
            handle = p.get('handle') or ''
            fecha  = (p.get('fecha') or '')[:10]
            if doi:
                id_html = f'<a href="https://doi.org/{doi}" target="_blank" class="tlink">{doi}</a>'
            elif handle:
                id_html = f'<code class="tcode">{handle}</code>'
            else:
                id_html = '&mdash;'
            rows += (f'<tr><td class="t-title">{p.get("titulo") or "&mdash;"}</td>'
                     f'<td><span class="tbadge" style="background:{col}">{lbl}</span></td>'
                     f'<td class="t-date">{fecha}</td>'
                     f'<td class="t-id">{id_html}</td></tr>')

        b      = current_app.config.get('BASE_URL', 'http://localhost:5000') + '/api/v1'
        prev_u = f'{b}/publicaciones?limit={limit}&offset={max(0, offset - limit)}' if offset > 0 else ''
        next_u = f'{b}/publicaciones?limit={limit}&offset={offset + limit}' if len(publicaciones) == limit else ''
        pag    = ''
        if prev_u or next_u:
            pag = ('<div class="pag-row">'
                   + (f'<a href="{prev_u}" class="btn">&#8592; Anterior</a>' if prev_u else '')
                   + (f'<a href="{next_u}" class="btn">Siguiente &#8594;</a>' if next_u else '')
                   + '</div>')
        if publicaciones:
            body = (f'<table class="ptable"><thead><tr>'
                    f'<th>T&#237;tulo</th><th>Tipo</th><th>Fecha</th><th>Identificador</th>'
                    f'</tr></thead><tbody>{rows}</tbody></table>{pag}')
        else:
            body = ('<div class="empty-state"><div class="eicon">&#128196;</div>'
                    '<p>No hay publicaciones disponibles.</p>'
                    '<p class="ehint">Sincroniza DSpace con VIVO para ver datos aqu&#237;.</p>'
                    '</div>')

        _css = """
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }
        header { background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }
        .top { display: flex; align-items: center; gap: 16px; }
        header h1 { font-size: 1.5rem; }
        header p { font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }
        .hbadge { background: rgba(255,255,255,0.2); border-radius: 20px; padding: 3px 12px; font-size: 0.75rem; margin-left: 8px; vertical-align: middle; }
        .back-btn { background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); white-space: nowrap; }
        .back-btn:hover { background: rgba(255,255,255,0.25); }
        main { max-width: 1000px; margin: 32px auto; padding: 0 20px; }
        .meta-bar { background: white; border-radius: 10px; padding: 16px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; display: flex; flex-wrap: wrap; gap: 20px; align-items: center; }
        .mi { font-size: 0.85rem; color: #555; }
        .mi strong { color: #1a3a5c; display: block; margin-bottom: 2px; }
        .mi a { color: #2e6da4; text-decoration: none; }
        .mi a:hover { text-decoration: underline; }
        .sc { background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }
        .sc h3 { font-size: 1rem; color: #1a3a5c; margin-bottom: 16px; }
        .ptable { width: 100%; border-collapse: collapse; }
        .ptable thead tr { background: #eef2f7; }
        .ptable th { padding: 9px 12px; text-align: left; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.5px; color: #555; white-space: nowrap; }
        .ptable td { padding: 10px 12px; border-top: 1px solid #f0f2f5; vertical-align: middle; font-size: 0.87rem; }
        .t-title { color: #1a3a5c; font-weight: 500; }
        .t-date { color: #888; white-space: nowrap; font-size: 0.82rem; }
        .t-id { font-size: 0.8rem; }
        .tlink { color: #2e6da4; text-decoration: none; }
        .tlink:hover { text-decoration: underline; }
        .tcode { background: #f0f2f5; color: #555; padding: 2px 5px; border-radius: 3px; font-size: 0.78rem; }
        .tbadge { color: white; padding: 2px 9px; border-radius: 10px; font-size: 0.72rem; font-weight: 700; white-space: nowrap; }
        .empty-state { text-align: center; padding: 48px 20px; }
        .eicon { font-size: 3rem; margin-bottom: 14px; opacity: 0.35; }
        .empty-state p { color: #666; font-size: 0.9rem; margin-bottom: 6px; }
        .ehint { color: #aaa !important; font-size: 0.82rem !important; }
        .pag-row { display: flex; gap: 10px; margin-top: 18px; padding-top: 14px; border-top: 1px solid #eef2f7; }
        .btn { background: #eef2f7; color: #2e6da4; padding: 7px 14px; border-radius: 6px; font-size: 0.82rem; text-decoration: none; font-weight: 500; }
        .btn:hover { background: #dce6f0; }
        footer { text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }"""
        html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Publicaciones &mdash; API REST</title>
    <style>{_css}</style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#128196; Publicaciones <span class="hbadge">{len(publicaciones)}</span></h1>
                <p>Producci&#243;n cient&#237;fica del repositorio UCLV</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        <div class="meta-bar">
            <div class="mi"><strong>Mostrando</strong>{len(publicaciones)} publicaci&#243;n(es)</div>
            <div class="mi"><strong>P&#225;gina</strong>offset {offset} &mdash; limit {limit}</div>
            <div class="mi"><strong>Buscar</strong><a href="{b}/publicaciones/buscar?q=">&#128269; B&#250;squeda libre</a></div>
            <div class="mi"><strong>Por tipo</strong><a href="{b}/publicaciones/tipo/tesis">&#127891; Tesis</a></div>
        </div>
        <div class="sc">
            <h3>&#128202; Lista de publicaciones</h3>
            {body}
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
</body>
</html>"""
        return Response(html, mimetype='text/html')

    return jsonify({
        'total': len(publicaciones),
        'limit': limit,
        'offset': offset,
        'publicaciones': publicaciones
    })


@api_blueprint.route('/publicaciones/<path:pub_id>', methods=['GET'])
def obtener_publicacion(pub_id):
    """Obtiene una publicación específica por URI o handle."""
    
    # Determinar si es URI o handle
    if pub_id.startswith('http'):
        filtro = f'BIND(<{pub_id}> AS ?uri)'
    else:
        filtro = f'?uri bibo:handle "{pub_id}"'
    
    query = f"""
    SELECT ?uri ?titulo ?tipo ?fecha ?handle ?doi ?resumen
    WHERE {{
        {filtro}
        ?uri a ?tipo .
        ?uri rdfs:label ?titulo .
        OPTIONAL {{ ?uri bibo:handle ?handle }}
        OPTIONAL {{ ?uri bibo:doi ?doi }}
        OPTIONAL {{ ?uri bibo:abstract ?resumen }}
        OPTIONAL {{ ?uri vivo:dateTimeValue ?fecha }}
    }}
    LIMIT 1
    """
    
    resultados = ejecutar_sparql(query)
    
    if not resultados:
        return jsonify({'error': 'Publicación no encontrada'}), 404
    
    r = resultados[0]
    uri = binding_to_value(r, 'uri')
    
    # Obtener autores
    query_autores = f"""
    SELECT ?autor ?nombre
    WHERE {{
        <{uri}> vivo:relatedBy ?auth .
        ?auth a vivo:Authorship .
        ?auth vivo:relates ?autor .
        ?autor a foaf:Person .
        ?autor foaf:name ?nombre .
    }}
    """
    autores_result = ejecutar_sparql(query_autores)
    autores = [{'uri': binding_to_value(a, 'autor'), 'nombre': binding_to_value(a, 'nombre')} 
               for a in autores_result]
    
    # Obtener palabras clave
    query_keywords = f"""
    SELECT ?keyword
    WHERE {{
        <{uri}> vivo:freetextKeyword ?keyword .
    }}
    """
    keywords_result = ejecutar_sparql(query_keywords)
    keywords = [binding_to_value(k, 'keyword') for k in keywords_result]
    
    return jsonify({
        'uri': uri,
        'titulo': binding_to_value(r, 'titulo'),
        'tipo': binding_to_value(r, 'tipo'),
        'fecha': binding_to_value(r, 'fecha'),
        'handle': binding_to_value(r, 'handle'),
        'doi': binding_to_value(r, 'doi'),
        'resumen': binding_to_value(r, 'resumen'),
        'autores': autores,
        'palabras_clave': keywords
    })


@api_blueprint.route('/publicaciones/buscar', methods=['GET'])
def buscar_publicaciones():
    """Busca publicaciones por término."""
    
    termino = request.args.get('q', '')
    limit = request.args.get('limit', 20, type=int)
    
    if not termino:
        return jsonify({'error': 'Se requiere el parámetro "q"'}), 400
    
    # Escapar comillas
    termino_escapado = termino.replace('"', '\\"').lower()
    
    query = f"""
    SELECT DISTINCT ?uri ?titulo ?tipo ?fecha
    WHERE {{
        ?uri a ?tipo .
        ?uri rdfs:label ?titulo .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper))
        FILTER(CONTAINS(LCASE(?titulo), "{termino_escapado}"))
        OPTIONAL {{ ?uri vivo:dateTimeValue ?fecha }}
    }}
    LIMIT {limit}
    """
    
    resultados = ejecutar_sparql(query)
    
    publicaciones = [{
        'uri': binding_to_value(r, 'uri'),
        'titulo': binding_to_value(r, 'titulo'),
        'tipo': binding_to_value(r, 'tipo'),
        'fecha': binding_to_value(r, 'fecha')
    } for r in resultados]
    
    return jsonify({
        'termino': termino,
        'total': len(publicaciones),
        'publicaciones': publicaciones
    })


@api_blueprint.route('/publicaciones/tipo/<tipo>', methods=['GET'])
def publicaciones_por_tipo(tipo):
    """Lista publicaciones filtradas por tipo."""
    
    limit = request.args.get('limit', 20, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    # Mapear tipo a clase VIVO
    tipos_map = {
        'articulo': 'vivo:AcademicArticle',
        'tesis': 'bibo:Thesis',
        'libro': 'bibo:Book',
        'conferencia': 'vivo:ConferencePaper',
        'reporte': 'bibo:Report'
    }
    
    clase_vivo = tipos_map.get(tipo.lower())
    if not clase_vivo:
        return jsonify({
            'error': f'Tipo no válido: {tipo}',
            'tipos_validos': list(tipos_map.keys())
        }), 400
    
    query = f"""
    SELECT ?uri ?titulo ?fecha ?handle
    WHERE {{
        ?uri a {clase_vivo} .
        ?uri rdfs:label ?titulo .
        OPTIONAL {{ ?uri vivo:dateTimeValue ?fecha }}
        OPTIONAL {{ ?uri bibo:handle ?handle }}
    }}
    ORDER BY DESC(?fecha)
    LIMIT {limit}
    OFFSET {offset}
    """
    
    resultados = ejecutar_sparql(query)
    
    publicaciones = [{
        'uri': binding_to_value(r, 'uri'),
        'titulo': binding_to_value(r, 'titulo'),
        'fecha': binding_to_value(r, 'fecha'),
        'handle': binding_to_value(r, 'handle')
    } for r in resultados]
    
    return jsonify({
        'tipo': tipo,
        'clase_vivo': clase_vivo,
        'total': len(publicaciones),
        'publicaciones': publicaciones
    })


@api_blueprint.route('/publicaciones/year/<int:year>', methods=['GET'])
def publicaciones_por_year(year):
    """Lista publicaciones de un año específico."""
    
    limit = request.args.get('limit', 50, type=int)
    
    query = f"""
    SELECT ?uri ?titulo ?tipo ?fecha
    WHERE {{
        ?uri a ?tipo .
        ?uri rdfs:label ?titulo .
        ?uri vivo:year "{year}"^^<http://www.w3.org/2001/XMLSchema#gYear> .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper))
        OPTIONAL {{ ?uri vivo:dateTimeValue ?fecha }}
    }}
    LIMIT {limit}
    """
    
    resultados = ejecutar_sparql(query)
    
    publicaciones = [{
        'uri': binding_to_value(r, 'uri'),
        'titulo': binding_to_value(r, 'titulo'),
        'tipo': binding_to_value(r, 'tipo'),
        'fecha': binding_to_value(r, 'fecha')
    } for r in resultados]
    
    return jsonify({
        'year': year,
        'total': len(publicaciones),
        'publicaciones': publicaciones
    })


# ============================================================
# AUTORES
# ============================================================

@api_blueprint.route('/autores', methods=['GET'])
def listar_autores():
    """Lista todos los autores/investigadores."""
    
    limit = request.args.get('limit', 50, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    query = f"""
    SELECT DISTINCT ?uri ?nombre ?apellido ?orcid
    WHERE {{
        ?uri a foaf:Person .
        ?uri foaf:name ?nombre .
        OPTIONAL {{ ?uri foaf:familyName ?apellido }}
        OPTIONAL {{ ?uri vivo:orcidId ?orcid }}
    }}
    ORDER BY ?nombre
    LIMIT {limit}
    OFFSET {offset}
    """
    
    resultados = ejecutar_sparql(query)
    
    autores = [{
        'uri': binding_to_value(r, 'uri'),
        'nombre': binding_to_value(r, 'nombre'),
        'apellido': binding_to_value(r, 'apellido'),
        'orcid': binding_to_value(r, 'orcid')
    } for r in resultados]

    if 'text/html' in request.headers.get('Accept', ''):
        rows = ''
        for a in autores:
            nombre   = a.get('nombre') or '&mdash;'
            apellido = a.get('apellido') or '&mdash;'
            orcid    = a.get('orcid') or ''
            if orcid:
                orcid_html = (f'<a href="https://orcid.org/{orcid}" target="_blank" class="orcid-link">'
                              f'<span class="orcid-badge">iD</span> {orcid}</a>')
            else:
                orcid_html = '&mdash;'
            rows += (f'<tr><td class="t-title">{nombre}</td>'
                     f'<td class="t-apl">{apellido}</td>'
                     f'<td class="t-orcid">{orcid_html}</td></tr>')

        b      = current_app.config.get('BASE_URL', 'http://localhost:5000') + '/api/v1'
        prev_u = f'{b}/autores?limit={limit}&offset={max(0, offset - limit)}' if offset > 0 else ''
        next_u = f'{b}/autores?limit={limit}&offset={offset + limit}' if len(autores) == limit else ''
        pag    = ''
        if prev_u or next_u:
            pag = ('<div class="pag-row">'
                   + (f'<a href="{prev_u}" class="btn">&#8592; Anterior</a>' if prev_u else '')
                   + (f'<a href="{next_u}" class="btn">Siguiente &#8594;</a>' if next_u else '')
                   + '</div>')
        if autores:
            body = (f'<table class="ptable"><thead><tr>'
                    f'<th>Nombre completo</th><th>Apellido</th><th>ORCID</th>'
                    f'</tr></thead><tbody>{rows}</tbody></table>{pag}')
        else:
            body = ('<div class="empty-state"><div class="eicon">&#128100;</div>'
                    '<p>No hay autores registrados.</p>'
                    '<p class="ehint">Sincroniza DSpace con VIVO para ver investigadores aqu&#237;.</p>'
                    '</div>')

        _css = """
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }
        header { background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }
        .top { display: flex; align-items: center; gap: 16px; }
        header h1 { font-size: 1.5rem; }
        header p { font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }
        .hbadge { background: rgba(255,255,255,0.2); border-radius: 20px; padding: 3px 12px; font-size: 0.75rem; margin-left: 8px; vertical-align: middle; }
        .back-btn { background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); white-space: nowrap; }
        .back-btn:hover { background: rgba(255,255,255,0.25); }
        main { max-width: 900px; margin: 32px auto; padding: 0 20px; }
        .meta-bar { background: white; border-radius: 10px; padding: 16px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; display: flex; flex-wrap: wrap; gap: 20px; align-items: center; }
        .mi { font-size: 0.85rem; color: #555; }
        .mi strong { color: #1a3a5c; display: block; margin-bottom: 2px; }
        .mi a { color: #2e6da4; text-decoration: none; }
        .mi a:hover { text-decoration: underline; }
        .sc { background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }
        .sc h3 { font-size: 1rem; color: #1a3a5c; margin-bottom: 16px; }
        .ptable { width: 100%; border-collapse: collapse; }
        .ptable thead tr { background: #eef2f7; }
        .ptable th { padding: 9px 12px; text-align: left; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.5px; color: #555; white-space: nowrap; }
        .ptable td { padding: 10px 12px; border-top: 1px solid #f0f2f5; vertical-align: middle; font-size: 0.87rem; }
        .t-title { color: #1a3a5c; font-weight: 600; }
        .t-apl { color: #555; }
        .t-orcid { font-size: 0.82rem; }
        .orcid-link { color: #a6ce39; text-decoration: none; display: inline-flex; align-items: center; gap: 5px; }
        .orcid-link:hover { text-decoration: underline; }
        .orcid-badge { background: #a6ce39; color: white; font-weight: 700; font-size: 0.7rem; padding: 1px 5px; border-radius: 3px; }
        .empty-state { text-align: center; padding: 48px 20px; }
        .eicon { font-size: 3rem; margin-bottom: 14px; opacity: 0.35; }
        .empty-state p { color: #666; font-size: 0.9rem; margin-bottom: 6px; }
        .ehint { color: #aaa !important; font-size: 0.82rem !important; }
        .pag-row { display: flex; gap: 10px; margin-top: 18px; padding-top: 14px; border-top: 1px solid #eef2f7; }
        .btn { background: #eef2f7; color: #2e6da4; padding: 7px 14px; border-radius: 6px; font-size: 0.82rem; text-decoration: none; font-weight: 500; }
        .btn:hover { background: #dce6f0; }
        footer { text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }"""
        html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Autores &mdash; API REST</title>
    <style>{_css}</style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#128100; Autores <span class="hbadge">{len(autores)}</span></h1>
                <p>Investigadores registrados en el repositorio UCLV</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        <div class="meta-bar">
            <div class="mi"><strong>Mostrando</strong>{len(autores)} autor(es)</div>
            <div class="mi"><strong>P&#225;gina</strong>offset {offset} &mdash; limit {limit}</div>
            <div class="mi"><strong>Publicaciones</strong><a href="{b}/publicaciones">&#128196; Ver publicaciones</a></div>
            <div class="mi"><strong>Estad&#237;sticas</strong><a href="{b}/estadisticas">&#128202; Ver estad&#237;sticas</a></div>
        </div>
        <div class="sc">
            <h3>&#128101; Lista de investigadores</h3>
            {body}
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
</body>
</html>"""
        return Response(html, mimetype='text/html')

    return jsonify({
        'total': len(autores),
        'limit': limit,
        'offset': offset,
        'autores': autores
    })


@api_blueprint.route('/autores/<path:autor_id>', methods=['GET'])
def obtener_autor(autor_id):
    """Obtiene información de un autor específico."""
    
    if autor_id.startswith('http'):
        filtro = f'BIND(<{autor_id}> AS ?uri)'
    else:
        # Buscar por nombre
        filtro = f'FILTER(CONTAINS(LCASE(?nombre), "{autor_id.lower()}"))'
    
    query = f"""
    SELECT ?uri ?nombre ?apellido ?nombre_pila ?orcid
    WHERE {{
        ?uri a foaf:Person .
        ?uri foaf:name ?nombre .
        {filtro}
        OPTIONAL {{ ?uri foaf:familyName ?apellido }}
        OPTIONAL {{ ?uri foaf:givenName ?nombre_pila }}
        OPTIONAL {{ ?uri vivo:orcidId ?orcid }}
    }}
    LIMIT 1
    """
    
    resultados = ejecutar_sparql(query)
    
    if not resultados:
        return jsonify({'error': 'Autor no encontrado'}), 404
    
    r = resultados[0]
    uri = binding_to_value(r, 'uri')
    
    # Contar publicaciones
    query_count = f"""
    SELECT (COUNT(DISTINCT ?pub) as ?total)
    WHERE {{
        ?pub vivo:relatedBy ?auth .
        ?auth a vivo:Authorship .
        ?auth vivo:relates <{uri}> .
    }}
    """
    count_result = ejecutar_sparql(query_count)
    total_pubs = int(binding_to_value(count_result[0], 'total') or 0) if count_result else 0
    
    return jsonify({
        'uri': uri,
        'nombre_completo': binding_to_value(r, 'nombre'),
        'apellido': binding_to_value(r, 'apellido'),
        'nombre_pila': binding_to_value(r, 'nombre_pila'),
        'orcid': binding_to_value(r, 'orcid'),
        'total_publicaciones': total_pubs
    })


@api_blueprint.route('/autores/<path:autor_id>/publicaciones', methods=['GET'])
def publicaciones_autor(autor_id):
    """Lista las publicaciones de un autor."""
    
    limit = request.args.get('limit', 50, type=int)
    
    if autor_id.startswith('http'):
        uri_autor = autor_id
    else:
        # Primero buscar el autor
        query_autor = f"""
        SELECT ?uri WHERE {{
            ?uri a foaf:Person .
            ?uri foaf:name ?nombre .
            FILTER(CONTAINS(LCASE(?nombre), "{autor_id.lower()}"))
        }} LIMIT 1
        """
        result = ejecutar_sparql(query_autor)
        if not result:
            return jsonify({'error': 'Autor no encontrado'}), 404
        uri_autor = binding_to_value(result[0], 'uri')
    
    query = f"""
    SELECT ?pub ?titulo ?tipo ?fecha
    WHERE {{
        ?pub vivo:relatedBy ?auth .
        ?auth a vivo:Authorship .
        ?auth vivo:relates <{uri_autor}> .
        ?pub rdfs:label ?titulo .
        ?pub a ?tipo .
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Document))
    }}
    ORDER BY DESC(?fecha)
    LIMIT {limit}
    """
    
    resultados = ejecutar_sparql(query)
    
    publicaciones = [{
        'uri': binding_to_value(r, 'pub'),
        'titulo': binding_to_value(r, 'titulo'),
        'tipo': binding_to_value(r, 'tipo'),
        'fecha': binding_to_value(r, 'fecha')
    } for r in resultados]
    
    return jsonify({
        'autor_uri': uri_autor,
        'total': len(publicaciones),
        'publicaciones': publicaciones
    })


# ============================================================
# ESTADÍSTICAS
# ============================================================

@api_blueprint.route('/estadisticas', methods=['GET'])
def estadisticas_generales():
    """Estadísticas generales del repositorio."""
    
    # Total publicaciones
    query_pubs = """
    SELECT (COUNT(DISTINCT ?pub) as ?total)
    WHERE {
        ?pub a ?tipo .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Document))
    }
    """
    
    # Total autores
    query_autores = """
    SELECT (COUNT(DISTINCT ?autor) as ?total)
    WHERE {
        ?autor a foaf:Person .
    }
    """
    
    pubs_result = ejecutar_sparql(query_pubs)
    autores_result = ejecutar_sparql(query_autores)
    
    total_pubs = int(binding_to_value(pubs_result[0], 'total') or 0) if pubs_result else 0
    total_autores = int(binding_to_value(autores_result[0], 'total') or 0) if autores_result else 0

    if 'text/html' in request.headers.get('Accept', ''):
        b    = current_app.config.get('BASE_URL', 'http://localhost:5000') + '/api/v1'
        zero = total_pubs == 0 and total_autores == 0
        note = (''
                if not zero else
                '<div class="note">&#9888; El repositorio a&#250;n no tiene datos. '
                'Ejecuta la sincronizaci&#243;n DSpace &#8594; VIVO para poblar el &#237;ndice.</div>')
        nc_p = ' stat-zero' if total_pubs    == 0 else ''
        nc_a = ' stat-zero' if total_autores == 0 else ''
        _css = """
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }
        header { background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }
        .top { display: flex; align-items: center; gap: 16px; }
        header h1 { font-size: 1.5rem; }
        header p { font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }
        .back-btn { background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); white-space: nowrap; }
        .back-btn:hover { background: rgba(255,255,255,0.25); }
        main { max-width: 800px; margin: 32px auto; padding: 0 20px; }
        .stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }
        @media (max-width: 500px) { .stat-grid { grid-template-columns: 1fr; } }
        .stat-card { background: white; border-radius: 10px; padding: 32px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); border-top: 4px solid #2e6da4; text-align: center; }
        .stat-icon { font-size: 2.4rem; margin-bottom: 14px; }
        .stat-num { font-size: 3.2rem; font-weight: 700; color: #1a3a5c; line-height: 1; }
        .stat-zero { color: #ccc; }
        .stat-lbl { font-size: 0.9rem; color: #888; margin-top: 10px; }
        .links-card { background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }
        .links-card h3 { font-size: 1rem; color: #1a3a5c; margin-bottom: 14px; }
        .link-row { display: flex; flex-wrap: wrap; gap: 10px; }
        .lbtn { background: #eef2f7; color: #2e6da4; padding: 9px 18px; border-radius: 6px; font-size: 0.85rem; text-decoration: none; font-weight: 500; }
        .lbtn:hover { background: #dce6f0; }
        .note { background: #fff9e6; border: 1px solid #ffe082; border-radius: 8px; padding: 12px 18px; font-size: 0.84rem; color: #7d6400; margin-bottom: 24px; }
        footer { text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }"""
        html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Estad&#237;sticas &mdash; API REST</title>
    <style>{_css}</style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#128202; Estad&#237;sticas del repositorio</h1>
                <p>M&#233;tricas agregadas &mdash; UCLV</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        {note}
        <div class="stat-grid">
            <div class="stat-card">
                <div class="stat-icon">&#128196;</div>
                <div class="stat-num{nc_p}">{total_pubs}</div>
                <div class="stat-lbl">Publicaciones</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">&#128100;</div>
                <div class="stat-num{nc_a}">{total_autores}</div>
                <div class="stat-lbl">Autores / Investigadores</div>
            </div>
        </div>
        <div class="links-card">
            <h3>&#128279; Explorar</h3>
            <div class="link-row">
                <a href="{b}/publicaciones" class="lbtn">&#128196; Publicaciones</a>
                <a href="{b}/autores" class="lbtn">&#128100; Autores</a>
                <a href="{b}/estadisticas/tipos" class="lbtn">&#128202; Desglose por tipo</a>
                <a href="{b}/exportar/json" class="lbtn">&#128229; Exportar JSON</a>
            </div>
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
</body>
</html>"""
        return Response(html, mimetype='text/html')

    return jsonify({
        'total_publicaciones': total_pubs,
        'total_autores': total_autores,
        'ultima_actualizacion': 'Consultar /api/v1/estadisticas/tipos para desglose'
    })


@api_blueprint.route('/estadisticas/tipos', methods=['GET'])
def estadisticas_por_tipo():
    """Estadísticas desglosadas por tipo de publicación."""
    
    query = """
    SELECT ?tipo (COUNT(?pub) as ?cantidad)
    WHERE {
        ?pub a ?tipo .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Report))
    }
    GROUP BY ?tipo
    ORDER BY DESC(?cantidad)
    """
    
    resultados = ejecutar_sparql(query)
    
    # Mapear URIs a nombres legibles
    nombres_tipos = {
        'http://vivoweb.org/ontology/core#AcademicArticle': 'Artículos',
        'http://purl.org/ontology/bibo/Thesis': 'Tesis',
        'http://purl.org/ontology/bibo/Book': 'Libros',
        'http://vivoweb.org/ontology/core#ConferencePaper': 'Conferencias',
        'http://purl.org/ontology/bibo/Report': 'Reportes'
    }
    
    estadisticas = []
    total = 0
    for r in resultados:
        tipo_uri = binding_to_value(r, 'tipo')
        cantidad = int(binding_to_value(r, 'cantidad') or 0)
        total += cantidad
        
        estadisticas.append({
            'tipo': nombres_tipos.get(tipo_uri, tipo_uri),
            'tipo_uri': tipo_uri,
            'cantidad': cantidad
        })
    
    return jsonify({
        'total': total,
        'por_tipo': estadisticas
    })


@api_blueprint.route('/estadisticas/años', methods=['GET'])
def estadisticas_por_año():
    """Estadísticas de publicaciones por año."""
    
    query = """
    SELECT ?año (COUNT(?pub) as ?cantidad)
    WHERE {
        ?pub a ?tipo .
        ?pub vivo:year ?año .
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper))
    }
    GROUP BY ?año
    ORDER BY DESC(?año)
    LIMIT 20
    """
    
    resultados = ejecutar_sparql(query)
    
    estadisticas = [{
        'año': binding_to_value(r, 'año'),
        'cantidad': int(binding_to_value(r, 'cantidad') or 0)
    } for r in resultados]
    
    return jsonify({
        'años': estadisticas
    })


# ============================================================
# EXPORTACIÓN
# ============================================================

@api_blueprint.route('/exportar/<formato>', methods=['GET'])
def exportar_datos(formato):
    """Exporta datos en diferentes formatos."""
    
    formatos_validos = ['json', 'csv', 'bibtex']
    
    if formato not in formatos_validos:
        return jsonify({
            'error': f'Formato no válido: {formato}',
            'formatos_validos': formatos_validos
        }), 400
    
    limit = request.args.get('limit', 100, type=int)
    tipo = request.args.get('tipo')
    
    # Construir filtro de tipo
    filtro_tipo = ""
    if tipo:
        tipos_map = {
            'articulo': 'vivo:AcademicArticle',
            'tesis': 'bibo:Thesis',
            'libro': 'bibo:Book'
        }
        if tipo in tipos_map:
            filtro_tipo = f"?pub a {tipos_map[tipo]} ."
    
    query = f"""
    SELECT ?pub ?titulo ?autor ?fecha ?doi ?handle
    WHERE {{
        ?pub a ?tipo .
        ?pub rdfs:label ?titulo .
        {filtro_tipo}
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper))
        OPTIONAL {{
            ?pub vivo:relatedBy ?auth .
            ?auth vivo:relates ?persona .
            ?persona foaf:name ?autor .
        }}
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
        OPTIONAL {{ ?pub bibo:doi ?doi }}
        OPTIONAL {{ ?pub bibo:handle ?handle }}
    }}
    LIMIT {limit}
    """
    
    resultados = ejecutar_sparql(query)
    
    if formato == 'json':
        datos = [{
            'titulo': binding_to_value(r, 'titulo'),
            'autor': binding_to_value(r, 'autor'),
            'fecha': binding_to_value(r, 'fecha'),
            'doi': binding_to_value(r, 'doi'),
            'handle': binding_to_value(r, 'handle')
        } for r in resultados]
        return jsonify({'publicaciones': datos})
    
    elif formato == 'csv':
        import io
        import csv
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['titulo', 'autor', 'fecha', 'doi', 'handle'])
        
        for r in resultados:
            writer.writerow([
                binding_to_value(r, 'titulo'),
                binding_to_value(r, 'autor'),
                binding_to_value(r, 'fecha'),
                binding_to_value(r, 'doi'),
                binding_to_value(r, 'handle')
            ])
        
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment; filename=publicaciones.csv'}
        )
    
    elif formato == 'bibtex':
        bibtex = ""
        for i, r in enumerate(resultados):
            titulo = binding_to_value(r, 'titulo') or ''
            autor = binding_to_value(r, 'autor') or ''
            fecha = binding_to_value(r, 'fecha') or ''
            año = fecha[:4] if fecha else ''
            doi = binding_to_value(r, 'doi') or ''
            
            # Generar key
            key = f"pub{i+1}"
            if autor:
                key = autor.split()[0].lower() + año
            
            bibtex += f"""@article{{{key},
  title = {{{titulo}}},
  author = {{{autor}}},
  year = {{{año}}},
  doi = {{{doi}}}
}}

"""
        
        from flask import Response
        return Response(
            bibtex,
            mimetype='text/plain',
            headers={'Content-Disposition': 'attachment; filename=publicaciones.bib'}
        )
