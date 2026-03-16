"""
Implementación del protocolo OAI-PMH 2.0
Para cosecha por LA Referencia, OpenAIRE, etc.

Verbos implementados:
- Identify
- ListMetadataFormats
- ListSets
- ListIdentifiers
- ListRecords
- GetRecord
"""

from datetime import datetime
from flask import Blueprint, request, Response, current_app
import xml.etree.ElementTree as ET

from src.vivo_client import VivoClient
from src.logger import get_logger

oai_blueprint = Blueprint('oai', __name__)
logger = get_logger()

# Namespace OAI-PMH
OAI_NS = "http://www.openarchives.org/OAI/2.0/"
DC_NS = "http://purl.org/dc/elements/1.1/"
OAI_DC_NS = "http://www.openarchives.org/OAI/2.0/oai_dc/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"


def crear_respuesta_oai(verb, content_func):
    """Crea una respuesta OAI-PMH con estructura XML correcta."""
    
    # Root element
    root = ET.Element('OAI-PMH')
    root.set('xmlns', OAI_NS)
    root.set('xmlns:xsi', XSI_NS)
    root.set('xsi:schemaLocation', 
             f'{OAI_NS} http://www.openarchives.org/OAI/2.0/OAI-PMH.xsd')
    
    # Response date
    response_date = ET.SubElement(root, 'responseDate')
    response_date.text = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    
    # Request element
    req = ET.SubElement(root, 'request')
    req.set('verb', verb)
    req.text = f"{current_app.config['BASE_URL']}/oai"
    
    # Add content
    content_func(root)
    
    # Generate XML
    xml_str = ET.tostring(root, encoding='unicode', method='xml')
    xml_str = '<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str
    
    return Response(xml_str, mimetype='application/xml')


def add_identify(root):
    """Agrega contenido del verbo Identify."""
    identify = ET.SubElement(root, 'Identify')
    
    ET.SubElement(identify, 'repositoryName').text = current_app.config['REPOSITORY_NAME']
    ET.SubElement(identify, 'baseURL').text = f"{current_app.config['BASE_URL']}/oai"
    ET.SubElement(identify, 'protocolVersion').text = '2.0'
    ET.SubElement(identify, 'adminEmail').text = current_app.config['ADMIN_EMAIL']
    ET.SubElement(identify, 'earliestDatestamp').text = '2020-01-01T00:00:00Z'
    ET.SubElement(identify, 'deletedRecord').text = 'no'
    ET.SubElement(identify, 'granularity').text = 'YYYY-MM-DDThh:mm:ssZ'
    
    # Description
    desc = ET.SubElement(identify, 'description')
    oai_id = ET.SubElement(desc, 'oai-identifier')
    oai_id.set('xmlns', 'http://www.openarchives.org/OAI/2.0/oai-identifier')
    ET.SubElement(oai_id, 'scheme').text = 'oai'
    ET.SubElement(oai_id, 'repositoryIdentifier').text = 'uclv.edu.cu'
    ET.SubElement(oai_id, 'delimiter').text = ':'
    ET.SubElement(oai_id, 'sampleIdentifier').text = 'oai:uclv.edu.cu:123456789/1'


def add_list_metadata_formats(root):
    """Agrega contenido del verbo ListMetadataFormats."""
    list_formats = ET.SubElement(root, 'ListMetadataFormats')
    
    # Dublin Core (obligatorio)
    format_dc = ET.SubElement(list_formats, 'metadataFormat')
    ET.SubElement(format_dc, 'metadataPrefix').text = 'oai_dc'
    ET.SubElement(format_dc, 'schema').text = 'http://www.openarchives.org/OAI/2.0/oai_dc.xsd'
    ET.SubElement(format_dc, 'metadataNamespace').text = OAI_DC_NS


def add_list_sets(root):
    """Agrega contenido del verbo ListSets."""
    list_sets = ET.SubElement(root, 'ListSets')
    
    # Sets predefinidos
    sets = [
        ('publications', 'Publicaciones'),
        ('theses', 'Tesis'),
        ('articles', 'Artículos'),
        ('books', 'Libros'),
        ('conferences', 'Conferencias'),
    ]
    
    for set_spec, set_name in sets:
        set_elem = ET.SubElement(list_sets, 'set')
        ET.SubElement(set_elem, 'setSpec').text = set_spec
        ET.SubElement(set_elem, 'setName').text = set_name


def obtener_publicaciones_vivo(desde=None, hasta=None, set_spec=None, limit=100):
    """Consulta VIVO para obtener publicaciones."""
    
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    if not vivo_endpoint:
        return []
    
    # Construir filtros
    filtros = []
    if desde:
        filtros.append(f'FILTER(?fecha >= "{desde}"^^xsd:date)')
    if hasta:
        filtros.append(f'FILTER(?fecha <= "{hasta}"^^xsd:date)')
    
    # Mapeo de sets a tipos VIVO
    tipo_filtro = ""
    if set_spec == 'theses':
        tipo_filtro = "?pub a bibo:Thesis ."
    elif set_spec == 'articles':
        tipo_filtro = "?pub a vivo:AcademicArticle ."
    elif set_spec == 'books':
        tipo_filtro = "?pub a bibo:Book ."
    elif set_spec == 'conferences':
        tipo_filtro = "?pub a vivo:ConferencePaper ."
    
    query = f"""
    PREFIX vivo: <http://vivoweb.org/ontology/core#>
    PREFIX bibo: <http://purl.org/ontology/bibo/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX foaf: <http://xmlns.com/foaf/0.1/>
    PREFIX dcterms: <http://purl.org/dc/terms/>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
    
    SELECT DISTINCT ?pub ?titulo ?autor ?fecha ?resumen ?tipo ?handle
    WHERE {{
        ?pub a ?tipo .
        ?pub rdfs:label ?titulo .
        {tipo_filtro}
        OPTIONAL {{ ?pub bibo:abstract ?resumen }}
        OPTIONAL {{ ?pub bibo:handle ?handle }}
        OPTIONAL {{ 
            ?pub vivo:relatedBy ?auth .
            ?auth a vivo:Authorship .
            ?auth vivo:relates ?persona .
            ?persona a foaf:Person .
            ?persona foaf:name ?autor .
        }}
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
        {' '.join(filtros)}
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Document))
    }}
    LIMIT {limit}
    """
    
    try:
        import requests
        response = requests.get(
            vivo_endpoint,
            params={'query': query},
            headers={'Accept': 'application/sparql-results+json'},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get('results', {}).get('bindings', [])
    except Exception as e:
        logger.error(f"Error consultando VIVO: {e}")
    
    return []


def crear_record_dc(pub_data):
    """Crea un registro Dublin Core desde datos de VIVO."""
    record = ET.Element('record')
    
    # Header
    header = ET.SubElement(record, 'header')
    
    # Identificador
    handle = pub_data.get('handle', {}).get('value', '')
    if handle:
        identifier = f"oai:uclv.edu.cu:{handle}"
    else:
        identifier = f"oai:uclv.edu.cu:{hash(pub_data.get('pub', {}).get('value', ''))}"
    
    ET.SubElement(header, 'identifier').text = identifier
    
    # Datestamp
    fecha = pub_data.get('fecha', {}).get('value', datetime.utcnow().strftime('%Y-%m-%d'))
    ET.SubElement(header, 'datestamp').text = fecha
    
    # Set spec
    tipo = pub_data.get('tipo', {}).get('value', '')
    if 'Thesis' in tipo:
        ET.SubElement(header, 'setSpec').text = 'theses'
    elif 'Article' in tipo:
        ET.SubElement(header, 'setSpec').text = 'articles'
    elif 'Book' in tipo:
        ET.SubElement(header, 'setSpec').text = 'books'
    else:
        ET.SubElement(header, 'setSpec').text = 'publications'
    
    # Metadata
    metadata = ET.SubElement(record, 'metadata')
    oai_dc = ET.SubElement(metadata, 'oai_dc:dc')
    oai_dc.set('xmlns:oai_dc', OAI_DC_NS)
    oai_dc.set('xmlns:dc', DC_NS)
    oai_dc.set('xmlns:xsi', XSI_NS)
    oai_dc.set('xsi:schemaLocation', 
               f'{OAI_DC_NS} http://www.openarchives.org/OAI/2.0/oai_dc.xsd')
    
    # DC elements
    titulo = pub_data.get('titulo', {}).get('value', 'Sin título')
    ET.SubElement(oai_dc, 'dc:title').text = titulo
    
    autor = pub_data.get('autor', {}).get('value')
    if autor:
        ET.SubElement(oai_dc, 'dc:creator').text = autor
    
    resumen = pub_data.get('resumen', {}).get('value')
    if resumen:
        ET.SubElement(oai_dc, 'dc:description').text = resumen
    
    if fecha:
        ET.SubElement(oai_dc, 'dc:date').text = fecha
    
    # Tipo
    if 'Thesis' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'thesis'
    elif 'Article' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'article'
    elif 'Book' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'book'
    else:
        ET.SubElement(oai_dc, 'dc:type').text = 'text'
    
    # Identificador
    if handle:
        ET.SubElement(oai_dc, 'dc:identifier').text = f"http://dspace.uclv.edu.cu/handle/{handle}"
    
    # Rights (acceso abierto)
    ET.SubElement(oai_dc, 'dc:rights').text = 'open access'
    
    return record


def add_list_records(root, desde=None, hasta=None, set_spec=None, metadata_prefix='oai_dc'):
    """Agrega contenido del verbo ListRecords."""
    
    publicaciones = obtener_publicaciones_vivo(desde, hasta, set_spec)
    
    if not publicaciones:
        # No records match
        error = ET.SubElement(root, 'error')
        error.set('code', 'noRecordsMatch')
        error.text = 'No hay registros que coincidan con los criterios'
        return
    
    list_records = ET.SubElement(root, 'ListRecords')
    
    for pub in publicaciones:
        record = crear_record_dc(pub)
        list_records.append(record)


def add_list_identifiers(root, desde=None, hasta=None, set_spec=None):
    """Agrega contenido del verbo ListIdentifiers."""
    
    publicaciones = obtener_publicaciones_vivo(desde, hasta, set_spec)
    
    if not publicaciones:
        error = ET.SubElement(root, 'error')
        error.set('code', 'noRecordsMatch')
        error.text = 'No hay registros que coincidan con los criterios'
        return
    
    list_ids = ET.SubElement(root, 'ListIdentifiers')
    
    for pub in publicaciones:
        header = ET.SubElement(list_ids, 'header')
        
        handle = pub.get('handle', {}).get('value', '')
        if handle:
            identifier = f"oai:uclv.edu.cu:{handle}"
        else:
            identifier = f"oai:uclv.edu.cu:{hash(pub.get('pub', {}).get('value', ''))}"
        
        ET.SubElement(header, 'identifier').text = identifier
        
        fecha = pub.get('fecha', {}).get('value', datetime.utcnow().strftime('%Y-%m-%d'))
        ET.SubElement(header, 'datestamp').text = fecha


def add_get_record(root, identifier, metadata_prefix='oai_dc'):
    """Agrega contenido del verbo GetRecord."""
    
    # Extraer handle del identificador
    if identifier.startswith('oai:uclv.edu.cu:'):
        handle = identifier.replace('oai:uclv.edu.cu:', '')
    else:
        handle = identifier
    
    # Buscar en VIVO
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    
    query = f"""
    PREFIX vivo: <http://vivoweb.org/ontology/core#>
    PREFIX bibo: <http://purl.org/ontology/bibo/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX foaf: <http://xmlns.com/foaf/0.1/>
    
    SELECT ?pub ?titulo ?autor ?fecha ?resumen ?tipo ?handle
    WHERE {{
        ?pub bibo:handle "{handle}" .
        ?pub a ?tipo .
        ?pub rdfs:label ?titulo .
        OPTIONAL {{ ?pub bibo:abstract ?resumen }}
        OPTIONAL {{ ?pub bibo:handle ?handle }}
        OPTIONAL {{ 
            ?pub vivo:relatedBy ?auth .
            ?auth vivo:relates ?persona .
            ?persona foaf:name ?autor .
        }}
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
    }}
    LIMIT 1
    """
    
    try:
        import requests
        response = requests.get(
            vivo_endpoint,
            params={'query': query},
            headers={'Accept': 'application/sparql-results+json'},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            bindings = data.get('results', {}).get('bindings', [])
            
            if bindings:
                get_record = ET.SubElement(root, 'GetRecord')
                record = crear_record_dc(bindings[0])
                get_record.append(record)
                return
    except Exception as e:
        logger.error(f"Error en GetRecord: {e}")
    
    # Error: id does not exist
    error = ET.SubElement(root, 'error')
    error.set('code', 'idDoesNotExist')
    error.text = f'El identificador "{identifier}" no existe'


@oai_blueprint.route('', methods=['GET', 'POST'])
def oai_endpoint():
    """Endpoint principal OAI-PMH."""
    
    # Obtener parámetros
    verb = request.args.get('verb') or request.form.get('verb')
    
    if not verb:
        return crear_respuesta_oai('error', lambda root: 
            ET.SubElement(root, 'error').set('code', 'badVerb'))
    
    logger.debug(f"OAI-PMH request: verb={verb}")
    
    # Procesar según el verbo
    if verb == 'Identify':
        return crear_respuesta_oai(verb, add_identify)
    
    elif verb == 'ListMetadataFormats':
        return crear_respuesta_oai(verb, add_list_metadata_formats)
    
    elif verb == 'ListSets':
        return crear_respuesta_oai(verb, add_list_sets)
    
    elif verb == 'ListRecords':
        desde = request.args.get('from')
        hasta = request.args.get('until')
        set_spec = request.args.get('set')
        metadata_prefix = request.args.get('metadataPrefix', 'oai_dc')
        
        return crear_respuesta_oai(verb, lambda root: 
            add_list_records(root, desde, hasta, set_spec, metadata_prefix))
    
    elif verb == 'ListIdentifiers':
        desde = request.args.get('from')
        hasta = request.args.get('until')
        set_spec = request.args.get('set')
        
        return crear_respuesta_oai(verb, lambda root: 
            add_list_identifiers(root, desde, hasta, set_spec))
    
    elif verb == 'GetRecord':
        identifier = request.args.get('identifier')
        metadata_prefix = request.args.get('metadataPrefix', 'oai_dc')
        
        if not identifier:
            return crear_respuesta_oai(verb, lambda root:
                ET.SubElement(root, 'error').set('code', 'badArgument'))
        
        return crear_respuesta_oai(verb, lambda root: 
            add_get_record(root, identifier, metadata_prefix))
    
    else:
        # Verbo no reconocido
        def add_error(root):
            error = ET.SubElement(root, 'error')
            error.set('code', 'badVerb')
            error.text = f'Verbo ilegal: {verb}'
        
        return crear_respuesta_oai('error', add_error)
