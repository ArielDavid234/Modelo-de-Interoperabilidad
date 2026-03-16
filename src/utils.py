import re
import hashlib
from datetime import datetime
from urllib.parse import quote

# ============================================================
# GENERACIÓN DE URIs ÚNICAS
# ============================================================

BASE_URI_RECURSO = "http://uclv.edu.cu/recurso/"
BASE_URI_PERSONA = "http://uclv.edu.cu/investigador/"
BASE_URI_ORGANIZACION = "http://uclv.edu.cu/organizacion/"

def generar_uri_publicacion(handle=None, uuid=None, titulo=None):
    """
    Genera una URI única para una publicación.
    
    Prioridad:
    1. Handle de DSpace (ej: 123456789/1234)
    2. UUID del item
    3. Hash del título (último recurso)
    
    Args:
        handle: Handle de DSpace (ej: "123456789/1234")
        uuid: UUID del item en DSpace
        titulo: Título de la publicación
    
    Returns:
        URI única para la publicación
    """
    if handle:
        # Convertir handle a formato URI seguro
        handle_limpio = handle.replace("/", "_")
        return f"{BASE_URI_RECURSO}handle_{handle_limpio}"
    
    if uuid:
        return f"{BASE_URI_RECURSO}{uuid}"
    
    if titulo:
        # Generar hash del título como último recurso
        hash_titulo = hashlib.md5(titulo.encode('utf-8')).hexdigest()[:12]
        return f"{BASE_URI_RECURSO}pub_{hash_titulo}"
    
    # Si no hay identificador, generar uno temporal con timestamp
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return f"{BASE_URI_RECURSO}temp_{timestamp}"


def generar_uri_persona(orcid=None, nombre=None, email=None):
    """
    Genera una URI única para una persona/investigador.
    
    Prioridad:
    1. ORCID (identificador internacional)
    2. Email institucional
    3. Hash del nombre
    
    Args:
        orcid: ORCID del investigador (ej: "0000-0002-1234-5678")
        nombre: Nombre completo del investigador
        email: Email del investigador
    
    Returns:
        URI única para la persona
    """
    if orcid:
        # Limpiar ORCID (quitar URL si viene completa)
        orcid_limpio = orcid.replace("https://orcid.org/", "").replace("http://orcid.org/", "")
        return f"{BASE_URI_PERSONA}orcid_{orcid_limpio}"
    
    if email:
        # Usar parte local del email
        email_local = email.split("@")[0]
        email_limpio = sanitizar_para_uri(email_local)
        return f"{BASE_URI_PERSONA}{email_limpio}"
    
    if nombre:
        # Generar hash del nombre normalizado
        nombre_normalizado = normalizar_nombre(nombre)
        hash_nombre = hashlib.md5(nombre_normalizado.encode('utf-8')).hexdigest()[:12]
        return f"{BASE_URI_PERSONA}person_{hash_nombre}"
    
    # Último recurso: timestamp
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return f"{BASE_URI_PERSONA}temp_{timestamp}"


def generar_uri_organizacion(nombre):
    """
    Genera una URI única para una organización/facultad.
    
    Args:
        nombre: Nombre de la organización
    
    Returns:
        URI única para la organización
    """
    if nombre:
        nombre_limpio = sanitizar_para_uri(nombre)
        return f"{BASE_URI_ORGANIZACION}{nombre_limpio}"
    
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return f"{BASE_URI_ORGANIZACION}temp_{timestamp}"


def generar_uri_autoria(uri_publicacion, uri_persona):
    """
    Genera una URI única para la relación de autoría.
    
    Args:
        uri_publicacion: URI de la publicación
        uri_persona: URI del autor
    
    Returns:
        URI única para la relación de autoría
    """
    # Crear hash combinando ambas URIs
    combinacion = f"{uri_publicacion}|{uri_persona}"
    hash_autoria = hashlib.md5(combinacion.encode('utf-8')).hexdigest()[:12]
    return f"{BASE_URI_RECURSO}authorship_{hash_autoria}"


# ============================================================
# SANITIZACIÓN Y LIMPIEZA DE DATOS
# ============================================================

def sanitizar_para_sparql(texto):
    """
    Sanitiza un texto para uso seguro en queries SPARQL.
    Previene inyección SPARQL.
    
    Args:
        texto: Texto a sanitizar
    
    Returns:
        Texto sanitizado
    """
    if texto is None:
        return ""
    
    texto = str(texto)
    
    # Escapar caracteres especiales para SPARQL strings
    texto = texto.replace("\\", "\\\\")  # Backslash primero
    texto = texto.replace('"', '\\"')     # Comillas dobles
    texto = texto.replace("'", "\\'")     # Comillas simples
    texto = texto.replace("\n", "\\n")    # Saltos de línea
    texto = texto.replace("\r", "\\r")    # Retorno de carro
    texto = texto.replace("\t", "\\t")    # Tabuladores
    
    return texto


def sanitizar_para_uri(texto):
    """
    Sanitiza un texto para uso en URIs.
    
    Args:
        texto: Texto a convertir en parte de URI
    
    Returns:
        Texto válido para URI
    """
    if texto is None:
        return ""
    
    texto = str(texto).lower()
    
    # Reemplazar caracteres acentuados
    reemplazos = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
        'ñ': 'n', 'ü': 'u',
        'Á': 'a', 'É': 'e', 'Í': 'i', 'Ó': 'o', 'Ú': 'u',
        'Ñ': 'n', 'Ü': 'u'
    }
    for original, reemplazo in reemplazos.items():
        texto = texto.replace(original, reemplazo)
    
    # Reemplazar espacios y caracteres no válidos
    texto = re.sub(r'[^a-z0-9]', '_', texto)
    
    # Eliminar guiones bajos múltiples
    texto = re.sub(r'_+', '_', texto)
    
    # Eliminar guiones bajos al inicio y final
    texto = texto.strip('_')
    
    return texto


def normalizar_nombre(nombre):
    """
    Normaliza un nombre de persona para comparaciones consistentes.
    
    Args:
        nombre: Nombre a normalizar
    
    Returns:
        Nombre normalizado
    """
    if nombre is None:
        return ""
    
    nombre = str(nombre).strip()
    
    # Convertir a minúsculas
    nombre = nombre.lower()
    
    # Eliminar títulos comunes
    titulos = ['dr.', 'dra.', 'ing.', 'lic.', 'msc.', 'phd.', 'prof.']
    for titulo in titulos:
        nombre = nombre.replace(titulo, '')
    
    # Normalizar espacios
    nombre = ' '.join(nombre.split())
    
    return nombre


# ============================================================
# FORMATEO DE FECHAS
# ============================================================

def formatear_fecha_iso(fecha_str):
    """
    Convierte una fecha a formato ISO 8601.
    
    Args:
        fecha_str: Fecha en varios formatos posibles
    
    Returns:
        Fecha en formato ISO (YYYY-MM-DD) o None si no se puede parsear
    """
    if not fecha_str:
        return None
    
    fecha_str = str(fecha_str).strip()
    
    # Formatos comunes a intentar
    formatos = [
        "%Y-%m-%d",           # 2024-01-15
        "%Y-%m-%dT%H:%M:%SZ", # 2024-01-15T10:30:00Z
        "%Y-%m-%dT%H:%M:%S",  # 2024-01-15T10:30:00
        "%d/%m/%Y",           # 15/01/2024
        "%d-%m-%Y",           # 15-01-2024
        "%Y/%m/%d",           # 2024/01/15
        "%Y",                 # 2024 (solo año)
        "%B %d, %Y",          # January 15, 2024
        "%d %B %Y",           # 15 January 2024
    ]
    
    for formato in formatos:
        try:
            fecha = datetime.strptime(fecha_str, formato)
            return fecha.strftime("%Y-%m-%d")
        except ValueError:
            continue
    
    # Si solo es un año (4 dígitos)
    if re.match(r'^\d{4}$', fecha_str):
        return f"{fecha_str}-01-01"
    
    return None


def obtener_año(fecha_str):
    """
    Extrae el año de una fecha.
    
    Args:
        fecha_str: Fecha en cualquier formato
    
    Returns:
        Año como string (ej: "2024") o None
    """
    fecha_iso = formatear_fecha_iso(fecha_str)
    if fecha_iso:
        return fecha_iso[:4]
    return None


# ============================================================
# EXTRACCIÓN DE METADATOS DE DSPACE
# ============================================================

def extraer_valor_metadato(metadata, campo, indice=0):
    """
    Extrae un valor de metadato de la estructura de DSpace 7+.
    
    Args:
        metadata: Diccionario de metadatos de DSpace
        campo: Nombre del campo (ej: "dc.title")
        indice: Índice del valor (por defecto 0, el primero)
    
    Returns:
        Valor del metadato o None si no existe
    """
    if not metadata or campo not in metadata:
        return None
    
    valores = metadata.get(campo, [])
    
    if isinstance(valores, list) and len(valores) > indice:
        valor = valores[indice]
        if isinstance(valor, dict):
            return valor.get('value')
        return valor
    
    return None


def extraer_todos_valores(metadata, campo):
    """
    Extrae todos los valores de un campo de metadato.
    
    Args:
        metadata: Diccionario de metadatos de DSpace
        campo: Nombre del campo (ej: "dc.contributor.author")
    
    Returns:
        Lista de valores
    """
    if not metadata or campo not in metadata:
        return []
    
    valores = metadata.get(campo, [])
    
    if isinstance(valores, list):
        resultado = []
        for valor in valores:
            if isinstance(valor, dict):
                resultado.append(valor.get('value'))
            else:
                resultado.append(valor)
        return [v for v in resultado if v]  # Filtrar None
    
    return []


def extraer_handle(metadata):
    """
    Extrae el handle de un item de DSpace.
    
    Args:
        metadata: Diccionario de metadatos
    
    Returns:
        Handle o None
    """
    uri = extraer_valor_metadato(metadata, 'dc.identifier.uri')
    if uri and 'handle' in uri:
        # Extraer handle de la URI (ej: http://hdl.handle.net/123456789/1234)
        match = re.search(r'(\d+/\d+)$', uri)
        if match:
            return match.group(1)
    return None


# ============================================================
# VALIDACIÓN
# ============================================================

def es_orcid_valido(orcid):
    """
    Valida el formato de un ORCID.
    
    Args:
        orcid: String con ORCID
    
    Returns:
        True si el formato es válido
    """
    if not orcid:
        return False
    
    # Limpiar URL si viene completa
    orcid = orcid.replace("https://orcid.org/", "").replace("http://orcid.org/", "")
    
    # Formato: 0000-0000-0000-000X (X puede ser número o X)
    patron = r'^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$'
    return bool(re.match(patron, orcid))


def es_email_valido(email):
    """
    Valida el formato básico de un email.
    
    Args:
        email: String con email
    
    Returns:
        True si el formato es válido
    """
    if not email:
        return False
    
    patron = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(patron, email))


def es_doi_valido(doi):
    """
    Valida el formato de un DOI.
    
    Args:
        doi: String con DOI
    
    Returns:
        True si el formato es válido
    """
    if not doi:
        return False
    
    # Formato: 10.XXXX/... 
    patron = r'^10\.\d{4,}/\S+$'
    return bool(re.match(patron, doi))