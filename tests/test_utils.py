"""
Pruebas para el módulo de utilidades.
Cada test es independiente y usa datos inline (sin red ni BD).
"""

import pytest
from src.utils import (
    generar_uri_publicacion,
    generar_uri_persona,
    generar_uri_autoria,
    generar_uri_organizacion,
    sanitizar_para_sparql,
    sanitizar_para_uri,
    obtener_año,
    formatear_fecha_iso,
    normalizar_nombre,
    extraer_valor_metadato,
    extraer_todos_valores,
    extraer_handle,
)


# ============================================================
# generar_uri_publicacion
# ============================================================

class TestGenerarUriPublicacion:

    def test_con_handle(self):
        uri = generar_uri_publicacion(handle='123456789/1234')
        assert 'handle' in uri
        assert '123456789' in uri

    def test_con_uuid(self):
        uri = generar_uri_publicacion(uuid='abc-123-def')
        assert 'abc-123-def' in uri

    def test_con_titulo_determinista(self):
        """El mismo título siempre produce la misma URI."""
        uri1 = generar_uri_publicacion(titulo='Mi Título')
        uri2 = generar_uri_publicacion(titulo='Mi Título')
        assert uri1 == uri2

    def test_titulos_distintos_uris_distintas(self):
        uri1 = generar_uri_publicacion(titulo='Título A')
        uri2 = generar_uri_publicacion(titulo='Título B')
        assert uri1 != uri2

    def test_sin_parametros_genera_temporal(self):
        uri = generar_uri_publicacion()
        assert 'temp_' in uri

    def test_handle_tiene_prioridad_sobre_uuid(self):
        uri = generar_uri_publicacion(handle='123/1', uuid='uuid-xyz')
        assert 'handle' in uri
        assert 'uuid-xyz' not in uri

    def test_handle_con_slash_en_uri(self):
        """El slash del handle debe transformarse (no quedar crudo en la URI)."""
        uri = generar_uri_publicacion(handle='123456789/99')
        assert '/' not in uri.split('recurso/')[-1]


# ============================================================
# generar_uri_persona
# ============================================================

class TestGenerarUriPersona:

    def test_con_orcid(self):
        uri = generar_uri_persona(orcid='0000-0002-1234-5678')
        assert 'orcid' in uri
        assert '0000-0002-1234-5678' in uri

    def test_orcid_como_url_completa(self):
        uri = generar_uri_persona(orcid='https://orcid.org/0000-0002-1234-5678')
        assert 'https' not in uri  # La URL debe limpiarse
        assert '0000-0002-1234-5678' in uri

    def test_con_email(self):
        uri = generar_uri_persona(email='juan@uclv.edu.cu')
        assert 'juan' in uri

    def test_con_nombre_determinista(self):
        uri1 = generar_uri_persona(nombre='Juan García')
        uri2 = generar_uri_persona(nombre='Juan García')
        assert uri1 == uri2

    def test_sin_parametros_genera_temporal(self):
        uri = generar_uri_persona()
        assert 'temp_' in uri

    def test_orcid_tiene_prioridad_sobre_email(self):
        uri = generar_uri_persona(orcid='0000-0001-0000-0000', email='x@uclv.edu.cu')
        assert 'orcid' in uri


# ============================================================
# generar_uri_autoria
# ============================================================

class TestGenerarUriAutoria:

    def test_genera_uri_determinista(self):
        uri1 = generar_uri_autoria('http://pub/1', 'http://persona/1')
        uri2 = generar_uri_autoria('http://pub/1', 'http://persona/1')
        assert uri1 == uri2

    def test_pares_distintos_uris_distintas(self):
        uri1 = generar_uri_autoria('http://pub/1', 'http://persona/1')
        uri2 = generar_uri_autoria('http://pub/1', 'http://persona/2')
        assert uri1 != uri2

    def test_contiene_prefijo_authorship(self):
        uri = generar_uri_autoria('http://pub/1', 'http://persona/1')
        assert 'authorship' in uri


# ============================================================
# generar_uri_organizacion
# ============================================================

class TestGenerarUriOrganizacion:

    def test_con_nombre(self):
        uri = generar_uri_organizacion('Facultad de Ingeniería')
        assert 'organizacion' in uri
        assert uri  # No vacío

    def test_mismo_nombre_misma_uri(self):
        uri1 = generar_uri_organizacion('UCLV')
        uri2 = generar_uri_organizacion('UCLV')
        assert uri1 == uri2

    def test_sin_nombre_genera_temporal(self):
        uri = generar_uri_organizacion(None)
        assert 'temp_' in uri


# ============================================================
# sanitizar_para_sparql
# ============================================================

class TestSanitizarParaSparql:

    def test_texto_normal(self):
        resultado = sanitizar_para_sparql('Hola Mundo')
        assert resultado == 'Hola Mundo'

    def test_comillas_dobles_escapadas(self):
        resultado = sanitizar_para_sparql('Texto "entre comillas"')
        assert '\\"' in resultado

    def test_comillas_simples_escapadas(self):
        resultado = sanitizar_para_sparql("Texto 'con apóstrofe'")
        assert "\\'" in resultado

    def test_salto_de_linea_escapado(self):
        resultado = sanitizar_para_sparql('Línea 1\nLínea 2')
        assert '\\n' in resultado
        assert '\n' not in resultado

    def test_none_devuelve_cadena_vacia(self):
        assert sanitizar_para_sparql(None) == ''

    def test_backslash_escapado(self):
        resultado = sanitizar_para_sparql('ruta\\archivo')
        assert '\\\\' in resultado

    def test_inyeccion_sparql_escapada(self):
        """Intento de inyección SPARQL debe quedar neutralizado."""
        malicioso = '"; DROP GRAPH <x>; INSERT { <a> <b> "test'
        resultado = sanitizar_para_sparql(malicioso)
        # Las comillas deben estar escapadas
        assert '\\"' in resultado


# ============================================================
# sanitizar_para_uri
# ============================================================

class TestSanitizarParaUri:

    def test_minusculas(self):
        assert sanitizar_para_uri('UCLV') == 'uclv'

    def test_espacios_a_guion_bajo(self):
        resultado = sanitizar_para_uri('Facultad de Ingeniería')
        assert ' ' not in resultado

    def test_tildes_eliminadas(self):
        resultado = sanitizar_para_uri('Ángel')
        assert 'á' not in resultado
        assert 'a' in resultado

    def test_enie_a_n(self):
        assert sanitizar_para_uri('España') == 'espana'

    def test_guiones_multiples_colapsados(self):
        resultado = sanitizar_para_uri('a   b')
        assert '__' not in resultado


# ============================================================
# formatear_fecha_iso
# ============================================================

class TestFormatearFechaIso:

    def test_formato_iso(self):
        assert formatear_fecha_iso('2024-06-15') == '2024-06-15'

    def test_formato_datetime(self):
        assert formatear_fecha_iso('2024-06-15T10:30:00Z') == '2024-06-15'

    def test_formato_europeo(self):
        assert formatear_fecha_iso('15/06/2024') == '2024-06-15'

    def test_solo_año(self):
        resultado = formatear_fecha_iso('2024')
        assert resultado == '2024-01-01'

    def test_none_devuelve_none(self):
        assert formatear_fecha_iso(None) is None

    def test_cadena_vacia_devuelve_none(self):
        assert formatear_fecha_iso('') is None

    def test_formato_invalido_devuelve_none(self):
        assert formatear_fecha_iso('no-es-fecha') is None


# ============================================================
# obtener_año
# ============================================================

class TestObtenerAño:

    def test_formato_iso(self):
        assert obtener_año('2024-06-15') == '2024'

    def test_solo_año(self):
        assert obtener_año('2024') == '2024'

    def test_none_devuelve_none(self):
        assert obtener_año(None) is None

    def test_cadena_vacia_devuelve_none(self):
        assert obtener_año('') is None

    def test_año_de_datetime(self):
        assert obtener_año('2023-12-31T23:59:59Z') == '2023'


# ============================================================
# normalizar_nombre
# ============================================================

class TestNormalizarNombre:

    def test_convierte_a_minusculas(self):
        resultado = normalizar_nombre('JUAN GARCÍA')
        assert resultado == resultado.lower()

    def test_nombre_con_coma(self):
        resultado = normalizar_nombre('García Pérez, Juan Carlos')
        assert resultado is not None
        assert len(resultado) > 0

    def test_elimina_titulo_dr(self):
        resultado = normalizar_nombre('Dr. Juan García')
        assert 'dr.' not in resultado

    def test_elimina_titulo_ing(self):
        resultado = normalizar_nombre('Ing. María López')
        assert 'ing.' not in resultado

    def test_normaliza_espacios_multiples(self):
        resultado = normalizar_nombre('  Juan   García  ')
        assert '  ' not in resultado
        assert resultado == resultado.strip()

    def test_cadena_vacia(self):
        resultado = normalizar_nombre('')
        assert resultado == '' or resultado is None

    def test_none(self):
        resultado = normalizar_nombre(None)
        assert resultado == '' or resultado is None


# ============================================================
# extraer_valor_metadato
# ============================================================

class TestExtraerValorMetadato:

    def test_extrae_primer_valor(self):
        metadata = {'dc.title': [{'value': 'Mi Título'}]}
        assert extraer_valor_metadato(metadata, 'dc.title') == 'Mi Título'

    def test_extrae_por_indice(self):
        metadata = {'dc.contributor.author': [
            {'value': 'Autor Uno'},
            {'value': 'Autor Dos'},
        ]}
        assert extraer_valor_metadato(metadata, 'dc.contributor.author', 1) == 'Autor Dos'

    def test_campo_no_existe_devuelve_none(self):
        metadata = {'dc.title': [{'value': 'Título'}]}
        assert extraer_valor_metadato(metadata, 'dc.abstract') is None

    def test_metadata_vacio_devuelve_none(self):
        assert extraer_valor_metadato({}, 'dc.title') is None

    def test_metadata_none_devuelve_none(self):
        assert extraer_valor_metadato(None, 'dc.title') is None

    def test_indice_fuera_de_rango_devuelve_none(self):
        metadata = {'dc.title': [{'value': 'Único'}]}
        assert extraer_valor_metadato(metadata, 'dc.title', 5) is None


# ============================================================
# extraer_todos_valores
# ============================================================

class TestExtraerTodosValores:

    def test_extrae_lista_completa(self):
        metadata = {'dc.subject': [
            {'value': 'Tema 1'},
            {'value': 'Tema 2'},
            {'value': 'Tema 3'},
        ]}
        resultado = extraer_todos_valores(metadata, 'dc.subject')
        assert resultado == ['Tema 1', 'Tema 2', 'Tema 3']

    def test_campo_no_existe_devuelve_lista_vacia(self):
        metadata = {'dc.title': [{'value': 'T'}]}
        assert extraer_todos_valores(metadata, 'dc.subject') == []

    def test_metadata_vacio_devuelve_lista_vacia(self):
        assert extraer_todos_valores({}, 'dc.title') == []

    def test_metadata_none_devuelve_lista_vacia(self):
        assert extraer_todos_valores(None, 'dc.title') == []

    def test_filtra_valores_none(self):
        metadata = {'dc.subject': [{'value': 'Tema'}, {'value': None}, {'value': 'Otro'}]}
        resultado = extraer_todos_valores(metadata, 'dc.subject')
        assert None not in resultado


# ============================================================
# extraer_handle
# ============================================================

class TestExtraerHandle:

    def test_extrae_handle_de_uri_hdl(self):
        metadata = {'dc.identifier.uri': [
            {'value': 'http://hdl.handle.net/123456789/42'}
        ]}
        resultado = extraer_handle(metadata)
        assert resultado is not None
        assert '123456789' in resultado

    def test_sin_uri_devuelve_none_o_vacio(self):
        resultado = extraer_handle({})
        assert resultado is None or resultado == ''

    def test_metadata_none(self):
        resultado = extraer_handle(None)
        assert resultado is None or resultado == ''



class TestGenerarUriPublicacion:
    """Pruebas para generar_uri_publicacion()."""
    
    def test_generar_uri_con_handle(self):
        uri = generar_uri_publicacion(handle='123456789/1234')
        assert 'handle' in uri
        assert '123456789' in uri
    
    def test_generar_uri_con_uuid(self):
        uri = generar_uri_publicacion(uuid='abc-123-def')
        assert 'abc-123-def' in uri
    
    def test_generar_uri_con_titulo(self):
        uri1 = generar_uri_publicacion(titulo='Mi Título')
        uri2 = generar_uri_publicacion(titulo='Mi Título')
        # Mismo título genera misma URI
        assert uri1 == uri2
    
    def test_generar_uri_sin_parametros(self):
        import time
        uri1 = generar_uri_publicacion()
        time.sleep(0.001)  # Pausa para asegurar timestamp diferente
        uri2 = generar_uri_publicacion()
        # Sin parámetros genera URIs diferentes (timestamp)
        assert uri1 != uri2 or 'temp_' in uri1


class TestSanitizarParaSparql:
    """Pruebas para sanitizar_para_sparql()."""
    
    def test_sanitizar_texto_basico(self):
        resultado = sanitizar_para_sparql('  Hola   Mundo  ')
        assert 'Hola' in resultado
    
    def test_sanitizar_texto_comillas(self):
        resultado = sanitizar_para_sparql('Texto con "comillas"')
        assert resultado is not None
        # Las comillas deben estar escapadas
        assert '\\"' in resultado or '"' not in resultado
    
    def test_sanitizar_texto_none(self):
        resultado = sanitizar_para_sparql(None)
        assert resultado == ''
    
    def test_sanitizar_texto_saltos_linea(self):
        resultado = sanitizar_para_sparql('Línea 1\nLínea 2')
        assert resultado is not None


class TestObtenerAño:
    """Pruebas para obtener_año()."""
    
    def test_obtener_año_formato_iso(self):
        resultado = obtener_año('2024-06-15')
        assert resultado == '2024' or resultado == 2024 or '2024' in str(resultado)
    
    def test_obtener_año_solo_año(self):
        resultado = obtener_año('2024')
        assert '2024' in str(resultado)
    
    def test_obtener_año_none(self):
        resultado = obtener_año(None)
        assert resultado is None or resultado == ''


class TestNormalizarNombre:
    """Pruebas para normalizar_nombre()."""
    
    def test_normalizar_nombre_apellido_nombre(self):
        resultado = normalizar_nombre('García Pérez, Juan Carlos')
        assert resultado is not None
        assert len(resultado) > 0
    
    def test_normalizar_nombre_simple(self):
        resultado = normalizar_nombre('Juan García')
        # La función puede convertir a minúsculas
        assert 'juan' in resultado.lower() or 'garcía' in resultado.lower()
    
    def test_normalizar_nombre_vacio(self):
        resultado = normalizar_nombre('')
        assert resultado == '' or resultado is None
    
    def test_normalizar_nombre_none(self):
        resultado = normalizar_nombre(None)
        assert resultado == '' or resultado is None


class TestExtraerValorMetadato:
    """Pruebas para extraer_valor_metadato()."""
    
    def test_extraer_valor_simple(self):
        metadata = {'dc.title': [{'value': 'Mi Título'}]}
        resultado = extraer_valor_metadato(metadata, 'dc.title')
        assert resultado == 'Mi Título'
    
    def test_extraer_valor_multiple(self):
        metadata = {'dc.subject': [
            {'value': 'Tema 1'},
            {'value': 'Tema 2'}
        ]}
        resultado = extraer_valor_metadato(metadata, 'dc.subject')
        assert resultado == 'Tema 1'  # Retorna el primero
    
    def test_extraer_valor_no_existe(self):
        metadata = {'dc.title': [{'value': 'Título'}]}
        resultado = extraer_valor_metadato(metadata, 'dc.abstract')
        assert resultado is None
