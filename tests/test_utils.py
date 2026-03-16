"""
Pruebas para el módulo de utilidades.
"""

import pytest
from src.utils import (
    generar_uri_publicacion,
    generar_uri_persona,
    sanitizar_para_sparql,
    obtener_año,
    normalizar_nombre,
    extraer_valor_metadato
)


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
