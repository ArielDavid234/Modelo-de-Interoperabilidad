"""
Pruebas para la API REST.
"""

import pytest
import json


class TestApiDocs:
    """Pruebas para el endpoint de documentación."""
    
    def test_docs_endpoint(self, client):
        response = client.get('/api/v1/docs')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'endpoints' in data or 'api' in str(data).lower() or 'version' in data


class TestApiPublicaciones:
    """Pruebas para el endpoint de publicaciones."""
    
    def test_listar_publicaciones(self, client):
        response = client.get('/api/v1/publicaciones')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, (list, dict))
    
    def test_buscar_publicaciones(self, client):
        response = client.get('/api/v1/publicaciones/buscar?q=test')
        
        # 200 OK o 404 si no hay resultados
        assert response.status_code in [200, 404]
    
    def test_publicacion_por_id_no_existe(self, client):
        response = client.get('/api/v1/publicaciones/id-inexistente-12345')
        
        assert response.status_code == 404


class TestApiAutores:
    """Pruebas para el endpoint de autores."""
    
    def test_listar_autores(self, client):
        response = client.get('/api/v1/autores')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, (list, dict))


class TestApiEstadisticas:
    """Pruebas para el endpoint de estadísticas."""
    
    def test_estadisticas(self, client):
        response = client.get('/api/v1/estadisticas')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, dict)


class TestApiExportar:
    """Pruebas para los endpoints de exportación."""
    
    def test_exportar_json(self, client):
        response = client.get('/api/v1/exportar/json')
        
        assert response.status_code == 200
        assert response.content_type == 'application/json'
    
    def test_exportar_csv(self, client):
        response = client.get('/api/v1/exportar/csv')
        
        assert response.status_code == 200
        assert 'csv' in response.content_type or 'text' in response.content_type
    
    def test_exportar_formato_invalido(self, client):
        response = client.get('/api/v1/exportar/formato_raro')
        
        assert response.status_code in [400, 404]
