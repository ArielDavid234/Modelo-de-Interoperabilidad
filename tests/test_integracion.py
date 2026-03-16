"""
Pruebas de integración del sistema completo.
Estas pruebas verifican el flujo completo de sincronización.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from src.mapper import SemanticMapper
from src.vivo_client import VivoClient


class TestFlujoCompleto:
    """Pruebas del flujo completo de sincronización."""
    
    def test_flujo_extraccion_mapeo(self, sample_item_dspace):
        """Prueba el flujo: DSpace item -> Metadatos -> SPARQL Query"""
        
        # 1. Extraer metadatos
        datos = SemanticMapper.extraer_metadatos_item(sample_item_dspace)
        assert datos['titulo'] is not None
        
        # 2. Obtener info de mapeo
        info = SemanticMapper.obtener_info_mapeo(sample_item_dspace)
        assert info['autores'] > 0
        
        # 3. Generar query SPARQL
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        assert 'INSERT' in query
        assert datos['titulo'] in query or 'Redes Neuronales' in query
    
    @patch.object(VivoClient, 'verificar_conexion')
    @patch.object(VivoClient, 'actualizar_perfil')
    def test_flujo_con_vivo_mock(self, mock_actualizar, mock_conexion, sample_item_dspace):
        """Prueba el flujo completo con VIVO mockeado."""
        
        # Configurar mocks
        mock_conexion.return_value = True
        mock_actualizar.return_value = True
        
        # Crear cliente
        cliente = VivoClient('http://test.endpoint/sparql')
        
        # Verificar conexión
        assert cliente.verificar_conexion() == True
        
        # Generar y ejecutar query
        query = SemanticMapper.mapear_a_vivo(sample_item_dspace)
        resultado = cliente.actualizar_perfil(query)
        
        assert resultado == True
        mock_actualizar.assert_called_once()
    
    @patch.object(VivoClient, 'ejecutar_ask')
    def test_verificar_por_doi(self, mock_ask):
        """Prueba verificación de duplicados por DOI."""
        mock_ask.return_value = True
        
        cliente = VivoClient('http://test.endpoint/sparql')
        existe = cliente.existe_publicacion_por_doi('10.1234/test')
        
        assert existe == True
        mock_ask.assert_called_once()
    
    @patch.object(VivoClient, 'ejecutar_ask')
    def test_verificar_por_handle(self, mock_ask):
        """Prueba verificación de duplicados por Handle."""
        mock_ask.return_value = True
        
        cliente = VivoClient('http://test.endpoint/sparql')
        existe = cliente.existe_publicacion_por_handle('123456789/1')
        
        assert existe == True


class TestServerCompleto:
    """Pruebas del servidor completo."""
    
    def test_todos_los_endpoints_accesibles(self, client):
        """Verifica que todos los endpoints principales estén accesibles."""
        
        endpoints = [
            '/',
            '/health',
            '/oai?verb=Identify',
            '/sparql/ui',
            '/sparql/endpoints',
            '/api/v1/docs'
        ]
        
        for endpoint in endpoints:
            response = client.get(endpoint)
            assert response.status_code == 200, f"Fallo en {endpoint}"
    
    def test_health_check(self, client):
        """Verifica el endpoint de salud."""
        response = client.get('/health')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'ok'
    
    def test_index_tiene_endpoints_info(self, client):
        """Verifica que el index tenga información de endpoints."""
        response = client.get('/')
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'endpoints' in data
        assert 'oai_pmh' in data['endpoints']
        assert 'sparql' in data['endpoints']
        assert 'api_rest' in data['endpoints']
