from src.utils import (
    generar_uri_publicacion,
    generar_uri_persona,
    generar_uri_autoria,
    generar_uri_organizacion,
    sanitizar_para_sparql,
    extraer_valor_metadato,
    extraer_todos_valores,
    extraer_handle,
    formatear_fecha_iso,
    obtener_año
)

# Grafo por defecto de VIVO
GRAFO_VIVO = "http://vitro.mannlib.cornell.edu/default/vitro-kb-2"

# Mapeo de tipos de documento DSpace a clases VIVO
TIPOS_DOCUMENTO = {
    "article": "vivo:AcademicArticle",
    "thesis": "bibo:Thesis",
    "book": "bibo:Book",
    "bookchapter": "bibo:BookSection",
    "book chapter": "bibo:BookSection",
    "conference paper": "vivo:ConferencePaper",
    "conferencepaper": "vivo:ConferencePaper",
    "report": "bibo:Report",
    "technical report": "bibo:Report",
    "dataset": "vivo:Dataset",
    "presentation": "vivo:Presentation",
    "patent": "bibo:Patent",
    "working paper": "vivo:WorkingPaper",
    "preprint": "bibo:Article",
    "other": "bibo:Document",
    "default": "bibo:Document"
}


class SemanticMapper:
    """
    Mapea metadatos de DSpace a ontologías semánticas (VIVO-ISF, FOAF, BIBO).
    """
    
    @staticmethod
    def obtener_prefijos():
        """Retorna los prefijos SPARQL necesarios."""
        return """
        PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
        PREFIX vivo: <http://vivoweb.org/ontology/core#>
        PREFIX foaf: <http://xmlns.com/foaf/0.1/>
        PREFIX bibo: <http://purl.org/ontology/bibo/>
        PREFIX dcterms: <http://purl.org/dc/terms/>
        PREFIX obo: <http://purl.obolibrary.org/obo/>
        PREFIX vcard: <http://www.w3.org/2006/vcard/ns#>
        """
    
    @staticmethod
    def extraer_metadatos_item(item_dspace):
        """
        Extrae los metadatos de la estructura de respuesta de DSpace 7+.
        
        Args:
            item_dspace: Objeto item de la API de DSpace
        
        Returns:
            Diccionario con metadatos extraídos
        """
        # Navegar la estructura de DSpace 7+
        if '_embedded' in item_dspace:
            indexable = item_dspace.get('_embedded', {}).get('indexableObject', {})
        else:
            indexable = item_dspace
        
        metadata = indexable.get('metadata', {})
        uuid = indexable.get('uuid', '')
        
        # Extraer campos principales
        datos = {
            'uuid': uuid,
            'handle': extraer_handle(metadata) or extraer_valor_metadato(metadata, 'dc.identifier.uri'),
            'titulo': extraer_valor_metadato(metadata, 'dc.title'),
            'autores': extraer_todos_valores(metadata, 'dc.contributor.author'),
            'fecha': extraer_valor_metadato(metadata, 'dc.date.issued'),
            'resumen': extraer_valor_metadato(metadata, 'dc.description.abstract'),
            'tipo': extraer_valor_metadato(metadata, 'dc.type'),
            'idioma': extraer_valor_metadato(metadata, 'dc.language.iso'),
            'editorial': extraer_valor_metadato(metadata, 'dc.publisher'),
            'revista': extraer_valor_metadato(metadata, 'dc.relation.ispartof'),
            'doi': extraer_valor_metadato(metadata, 'dc.identifier.doi'),
            'issn': extraer_valor_metadato(metadata, 'dc.identifier.issn'),
            'isbn': extraer_valor_metadato(metadata, 'dc.identifier.isbn'),
            'palabras_clave': extraer_todos_valores(metadata, 'dc.subject'),
            'afiliacion': extraer_valor_metadato(metadata, 'dc.contributor.affiliation'),
            'volumen': extraer_valor_metadato(metadata, 'dc.bibliographicCitation.volume'),
            'numero': extraer_valor_metadato(metadata, 'dc.bibliographicCitation.issue'),
            'pagina_inicio': extraer_valor_metadato(metadata, 'dc.bibliographicCitation.startPage'),
            'pagina_fin': extraer_valor_metadato(metadata, 'dc.bibliographicCitation.endPage'),
            'financiamiento': extraer_valor_metadato(metadata, 'dc.description.sponsorship'),
            'derechos': extraer_valor_metadato(metadata, 'dc.rights'),
        }
        
        return datos
    
    @staticmethod
    def obtener_tipo_vivo(tipo_dspace):
        """
        Mapea el tipo de documento de DSpace a la clase VIVO correspondiente.
        
        Args:
            tipo_dspace: Tipo de documento en DSpace
        
        Returns:
            Clase VIVO correspondiente
        """
        if not tipo_dspace:
            return TIPOS_DOCUMENTO['default']
        
        tipo_lower = tipo_dspace.lower().strip()
        return TIPOS_DOCUMENTO.get(tipo_lower, TIPOS_DOCUMENTO['default'])
    
    @staticmethod
    def generar_triples_publicacion(datos, uri_publicacion):
        """
        Genera los triples RDF para una publicación.
        
        Args:
            datos: Diccionario con metadatos extraídos
            uri_publicacion: URI de la publicación
        
        Returns:
            Lista de triples SPARQL
        """
        triples = []
        
        # Tipo de documento
        tipo_vivo = SemanticMapper.obtener_tipo_vivo(datos.get('tipo'))
        triples.append(f'<{uri_publicacion}> rdf:type {tipo_vivo} .')
        
        # Título
        if datos.get('titulo'):
            titulo = sanitizar_para_sparql(datos['titulo'])
            triples.append(f'<{uri_publicacion}> rdfs:label "{titulo}" .')
            triples.append(f'<{uri_publicacion}> vivo:title "{titulo}" .')
        
        # Resumen/Abstract
        if datos.get('resumen'):
            resumen = sanitizar_para_sparql(datos['resumen'])
            triples.append(f'<{uri_publicacion}> bibo:abstract "{resumen}" .')
        
        # Fecha de publicación
        if datos.get('fecha'):
            fecha_iso = formatear_fecha_iso(datos['fecha'])
            if fecha_iso:
                triples.append(f'<{uri_publicacion}> vivo:dateTimeValue "{fecha_iso}"^^xsd:date .')
            
            año = obtener_año(datos['fecha'])
            if año:
                triples.append(f'<{uri_publicacion}> vivo:year "{año}"^^xsd:gYear .')
        
        # DOI
        if datos.get('doi'):
            doi = sanitizar_para_sparql(datos['doi'])
            triples.append(f'<{uri_publicacion}> bibo:doi "{doi}" .')
        
        # Handle/URI de DSpace
        if datos.get('handle'):
            handle = sanitizar_para_sparql(datos['handle'])
            triples.append(f'<{uri_publicacion}> bibo:handle "{handle}" .')
        
        # ISSN
        if datos.get('issn'):
            issn = sanitizar_para_sparql(datos['issn'])
            triples.append(f'<{uri_publicacion}> bibo:issn "{issn}" .')
        
        # ISBN
        if datos.get('isbn'):
            isbn = sanitizar_para_sparql(datos['isbn'])
            triples.append(f'<{uri_publicacion}> bibo:isbn "{isbn}" .')
        
        # Idioma
        if datos.get('idioma'):
            idioma = sanitizar_para_sparql(datos['idioma'])
            triples.append(f'<{uri_publicacion}> dcterms:language "{idioma}" .')
        
        # Volumen
        if datos.get('volumen'):
            volumen = sanitizar_para_sparql(datos['volumen'])
            triples.append(f'<{uri_publicacion}> bibo:volume "{volumen}" .')
        
        # Número
        if datos.get('numero'):
            numero = sanitizar_para_sparql(datos['numero'])
            triples.append(f'<{uri_publicacion}> bibo:issue "{numero}" .')
        
        # Páginas
        if datos.get('pagina_inicio'):
            pagina = sanitizar_para_sparql(datos['pagina_inicio'])
            triples.append(f'<{uri_publicacion}> bibo:pageStart "{pagina}" .')
        
        if datos.get('pagina_fin'):
            pagina = sanitizar_para_sparql(datos['pagina_fin'])
            triples.append(f'<{uri_publicacion}> bibo:pageEnd "{pagina}" .')
        
        # Palabras clave
        for palabra in datos.get('palabras_clave', []):
            if palabra:
                palabra_limpia = sanitizar_para_sparql(palabra)
                triples.append(f'<{uri_publicacion}> vivo:freetextKeyword "{palabra_limpia}" .')
        
        return triples
    
    @staticmethod
    def generar_triples_persona(nombre, uri_persona):
        """
        Genera los triples RDF para una persona/autor.
        
        Args:
            nombre: Nombre completo del autor
            uri_persona: URI de la persona
        
        Returns:
            Lista de triples SPARQL
        """
        triples = []
        nombre_limpio = sanitizar_para_sparql(nombre)
        
        # Tipo: Person
        triples.append(f'<{uri_persona}> rdf:type foaf:Person .')
        
        # Nombre completo
        triples.append(f'<{uri_persona}> rdfs:label "{nombre_limpio}" .')
        triples.append(f'<{uri_persona}> foaf:name "{nombre_limpio}" .')
        
        # Intentar separar nombre y apellido
        partes = nombre.split(',')
        if len(partes) == 2:
            # Formato: "Apellido, Nombre"
            apellido = sanitizar_para_sparql(partes[0].strip())
            nombre_pila = sanitizar_para_sparql(partes[1].strip())
            triples.append(f'<{uri_persona}> foaf:familyName "{apellido}" .')
            triples.append(f'<{uri_persona}> foaf:givenName "{nombre_pila}" .')
        else:
            partes = nombre.split()
            if len(partes) >= 2:
                # Formato: "Nombre Apellido"
                nombre_pila = sanitizar_para_sparql(partes[0])
                apellido = sanitizar_para_sparql(' '.join(partes[1:]))
                triples.append(f'<{uri_persona}> foaf:givenName "{nombre_pila}" .')
                triples.append(f'<{uri_persona}> foaf:familyName "{apellido}" .')
        
        return triples
    
    @staticmethod
    def generar_triples_autoria(uri_publicacion, uri_persona, uri_autoria, posicion=1):
        """
        Genera los triples RDF para la relación de autoría.
        
        Args:
            uri_publicacion: URI de la publicación
            uri_persona: URI del autor
            uri_autoria: URI de la relación de autoría
            posicion: Posición del autor (1, 2, 3...)
        
        Returns:
            Lista de triples SPARQL
        """
        triples = []
        
        # Crear nodo de autoría (Authorship)
        triples.append(f'<{uri_autoria}> rdf:type vivo:Authorship .')
        triples.append(f'<{uri_autoria}> vivo:rank "{posicion}"^^xsd:int .')
        
        # Relacionar publicación con autoría
        triples.append(f'<{uri_publicacion}> vivo:relatedBy <{uri_autoria}> .')
        
        # Relacionar persona con autoría
        triples.append(f'<{uri_persona}> vivo:relatedBy <{uri_autoria}> .')
        
        # Relacionar autoría con publicación y persona
        triples.append(f'<{uri_autoria}> vivo:relates <{uri_publicacion}> .')
        triples.append(f'<{uri_autoria}> vivo:relates <{uri_persona}> .')
        
        return triples
    
    @staticmethod
    def mapear_a_vivo(item_dspace):
        """
        Mapea un item completo de DSpace a una query SPARQL INSERT para VIVO.
        
        Args:
            item_dspace: Objeto item de la API de DSpace
        
        Returns:
            Query SPARQL INSERT DATA completa
        """
        # Extraer metadatos
        datos = SemanticMapper.extraer_metadatos_item(item_dspace)
        
        # Generar URI única para la publicación
        uri_publicacion = generar_uri_publicacion(
            handle=datos.get('handle'),
            uuid=datos.get('uuid'),
            titulo=datos.get('titulo')
        )
        
        # Recolectar todos los triples
        todos_triples = []
        
        # 1. Triples de la publicación
        triples_pub = SemanticMapper.generar_triples_publicacion(datos, uri_publicacion)
        todos_triples.extend(triples_pub)
        
        # 2. Triples de autores y relaciones de autoría
        for posicion, nombre_autor in enumerate(datos.get('autores', []), start=1):
            if not nombre_autor:
                continue
            
            # Generar URI para el autor
            uri_persona = generar_uri_persona(nombre=nombre_autor)
            
            # Generar URI para la relación de autoría
            uri_autoria = generar_uri_autoria(uri_publicacion, uri_persona)
            
            # Triples de la persona
            triples_persona = SemanticMapper.generar_triples_persona(nombre_autor, uri_persona)
            todos_triples.extend(triples_persona)
            
            # Triples de la relación de autoría
            triples_autoria = SemanticMapper.generar_triples_autoria(
                uri_publicacion, uri_persona, uri_autoria, posicion
            )
            todos_triples.extend(triples_autoria)
        
        # Construir query SPARQL completa
        prefijos = SemanticMapper.obtener_prefijos()
        triples_str = "\n            ".join(todos_triples)
        
        sparql_query = f"""
        {prefijos}
        
        INSERT DATA {{
            GRAPH <{GRAFO_VIVO}> {{
                {triples_str}
            }}
        }}
        """
        
        return sparql_query
    
    @staticmethod
    def generar_query_verificar_existencia(handle=None, uuid=None, doi=None):
        """
        Genera una query SPARQL para verificar si una publicación ya existe.
        
        Args:
            handle: Handle de DSpace
            uuid: UUID del item
            doi: DOI de la publicación
        
        Returns:
            Query SPARQL ASK
        """
        prefijos = SemanticMapper.obtener_prefijos()
        
        condiciones = []
        if handle:
            condiciones.append(f'{{ ?pub bibo:handle "{sanitizar_para_sparql(handle)}" }}')
        if doi:
            condiciones.append(f'{{ ?pub bibo:doi "{sanitizar_para_sparql(doi)}" }}')
        if uuid:
            uri = generar_uri_publicacion(uuid=uuid)
            condiciones.append(f'{{ BIND(<{uri}> AS ?pub) . ?pub ?p ?o }}')
        
        if not condiciones:
            return None
        
        union = " UNION ".join(condiciones)
        
        query = f"""
        {prefijos}
        
        ASK {{
            {union}
        }}
        """
        
        return query
    
    @staticmethod
    def obtener_info_mapeo(item_dspace):
        """
        Retorna información del mapeo para logging/debugging.
        
        Args:
            item_dspace: Objeto item de la API de DSpace
        
        Returns:
            Diccionario con información resumida
        """
        datos = SemanticMapper.extraer_metadatos_item(item_dspace)
        
        return {
            'titulo': datos.get('titulo', 'Sin título')[:50] + '...' if datos.get('titulo') and len(datos.get('titulo', '')) > 50 else datos.get('titulo', 'Sin título'),
            'autores': len(datos.get('autores', [])),
            'tipo': datos.get('tipo', 'No especificado'),
            'fecha': datos.get('fecha', 'No especificada'),
            'tiene_doi': bool(datos.get('doi')),
            'tiene_resumen': bool(datos.get('resumen')),
            'palabras_clave': len(datos.get('palabras_clave', []))
        }