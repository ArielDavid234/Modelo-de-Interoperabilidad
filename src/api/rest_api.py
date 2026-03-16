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
from flask import Blueprint, request, jsonify, current_app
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
    base_url = current_app.config.get('BASE_URL', '')
    
    return jsonify({
        'nombre': 'API REST - Motor de Interoperabilidad UCLV',
        'version': '1.0.0',
        'base_url': f'{base_url}/api/v1',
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
