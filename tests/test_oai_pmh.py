"""
Pruebas para el endpoint OAI-PMH.
"""

import pytest


class TestOaiIdentify:
    """Pruebas para el verbo Identify."""
    
    def test_identify(self, client):
        response = client.get('/oai?verb=Identify')
        
        assert response.status_code == 200
        assert b'Identify' in response.data or b'repositoryName' in response.data
    
    def test_identify_contenido_xml(self, client):
        response = client.get('/oai?verb=Identify')
        
        # Debe ser XML
        assert response.content_type.startswith('text/xml') or \
               response.content_type.startswith('application/xml') or \
               b'<?xml' in response.data


class TestOaiListMetadataFormats:
    """Pruebas para el verbo ListMetadataFormats."""
    
    def test_list_metadata_formats(self, client):
        response = client.get('/oai?verb=ListMetadataFormats')
        
        assert response.status_code == 200
        assert b'oai_dc' in response.data  # Dublin Core debe estar disponible


class TestOaiListRecords:
    """Pruebas para el verbo ListRecords."""
    
    def test_list_records_dc(self, client):
        response = client.get('/oai?verb=ListRecords&metadataPrefix=oai_dc')
        
        assert response.status_code == 200
    
    def test_list_records_sin_prefix(self, client):
        response = client.get('/oai?verb=ListRecords')
        
        # Debe retornar error badArgument
        assert response.status_code == 200  # OAI-PMH retorna 200 con error en XML
        assert b'error' in response.data.lower() or b'badArgument' in response.data


class TestOaiGetRecord:
    """Pruebas para el verbo GetRecord."""
    
    def test_get_record_sin_identifier(self, client):
        response = client.get('/oai?verb=GetRecord&metadataPrefix=oai_dc')
        
        # Debe retornar error
        assert b'error' in response.data.lower() or b'badArgument' in response.data


class TestOaiListSets:
    """Pruebas para el verbo ListSets."""
    
    def test_list_sets(self, client):
        response = client.get('/oai?verb=ListSets')
        
        assert response.status_code == 200


class TestOaiErrores:
    """Pruebas para manejo de errores OAI-PMH."""
    
    def test_verbo_invalido(self, client):
        response = client.get('/oai?verb=VerboInvalido')
        
        assert response.status_code == 200  # OAI-PMH usa 200 con error en XML
        assert b'error' in response.data.lower() or b'badVerb' in response.data
    
    def test_sin_verbo(self, client):
        response = client.get('/oai')
        
        assert b'error' in response.data.lower() or b'badVerb' in response.data
