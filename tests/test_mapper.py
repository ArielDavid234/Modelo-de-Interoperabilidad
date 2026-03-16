"""
Pruebas para el mapeador semántico DSpace -> VIVO.
"""

import pytest
from src.mapper import SemanticMapper


class TestExtraerMetadatos:
    """Pruebas para extraer_metadatos_item()."""
    
    def test_extraer_metadatos_completo(self, sample_item_dspace):
        datos = SemanticMapper.extraer_metadatos_item(sample_item_dspace)
        
        assert datos['titulo'] == 'Análisis de Redes Neuronales Artificiales'
        assert datos['handle'] == '123456789/1234'
        assert datos['doi'] == '10.1234/ejemplo.2024'
        assert len(datos['autores']) == 2
        assert 'García Pérez, Juan' in datos['autores']
    
    def test_extraer_metadatos_minimal(self, sample_item_minimal):
        datos = SemanticMapper.extraer_metadatos_item(sample_item_minimal)
        
        assert datos['titulo'] == 'Título Mínimo de Prueba'
        assert datos['handle'] == '123456789/9999'
        assert datos.get('doi') is None or datos.get('doi') == ''
    
    def test_extraer_metadatos_item_vacio(self):
        datos = SemanticMapper.extraer_metadatos_item({})
        
        assert datos.get('titulo') is None or datos.get('titulo') == ''


class TestObtenerInfoMapeo:
    """Pruebas para obtener_info_mapeo()."""
    
    def test_obtener_info_mapeo(self, sample_item_dspace):
        info = SemanticMapper.obtener_info_mapeo(sample_item_dspace)
        
        assert 'titulo' in info
        assert 'autores' in info
        assert 'tipo' in info
        assert info['autores'] == 2


class TestMapearAVivo:
    """Pruebas para mapear_a_vivo()."""
    
    def test_mapear_genera_sparql(self, sample_item_dspace):
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        
        # Debe ser una query SPARQL INSERT
        assert 'INSERT' in query or 'PREFIX' in query
        assert 'vivo:' in query or 'bibo:' in query
    
    def test_mapear_incluye_titulo(self, sample_item_dspace):
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        
        assert 'Análisis de Redes Neuronales' in query or 'Redes Neuronales' in query
    
    def test_mapear_incluye_autores(self, sample_item_dspace):
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        
        # Debe incluir información de autoría
        assert 'Authorship' in query or 'author' in query.lower() or 'García' in query
    
    def test_mapear_incluye_doi(self, sample_item_dspace):
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        
        assert '10.1234/ejemplo.2024' in query or 'doi' in query.lower()
    
    def test_mapear_item_minimal(self, sample_item_minimal):
        query = SemanticMapper.mapear_a_vivo(sample_item_minimal)
        
        # Debe generar query válida incluso con datos mínimos
        assert 'INSERT' in query or 'PREFIX' in query
        assert 'Título Mínimo' in query or 'Mínimo' in query


class TestDeterminarTipoPublicacion:
    """Pruebas para obtener_tipo_vivo()."""
    
    def test_tipo_article(self):
        tipo = SemanticMapper.obtener_tipo_vivo('article')
        assert 'Article' in tipo or 'article' in tipo.lower()
    
    def test_tipo_thesis(self):
        tipo = SemanticMapper.obtener_tipo_vivo('thesis')
        assert 'Thesis' in tipo or 'thesis' in tipo.lower()
    
    def test_tipo_book(self):
        tipo = SemanticMapper.obtener_tipo_vivo('book')
        assert 'Book' in tipo or 'book' in tipo.lower()
    
    def test_tipo_desconocido(self):
        tipo = SemanticMapper.obtener_tipo_vivo('tipo_raro')
        # Debe retornar un tipo por defecto
        assert tipo is not None
