"""
Pruebas para la API REST.
Cada test es independiente: usa mocks para no depender de VIVO/DSpace.
"""

import pytest
import json
from unittest.mock import patch


# ============================================================
# DOCUMENTACIÓN
# ============================================================

class TestApiDocs:
    """Pruebas para el endpoint de documentación."""

    def test_docs_json(self, client):
        response = client.get('/api/v1/docs')
        assert response.status_code == 200
        data = response.get_json()
        assert 'endpoints' in data or 'version' in data

    def test_docs_html(self, client):
        response = client.get('/api/v1/docs', headers={'Accept': 'text/html'})
        assert response.status_code == 200
        assert b'<!DOCTYPE html' in response.data or b'<!doctype html' in response.data.lower()
        assert b'/api/v1' in response.data


# ============================================================
# PUBLICACIONES
# ============================================================

class TestApiPublicaciones:
    """Pruebas para el endpoint de publicaciones — datos mockeados."""

    def test_listar_publicaciones_estructura_json(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones')

        assert response.status_code == 200
        data = response.get_json()
        assert data['total'] == 2
        assert data['limit'] == 20
        assert data['offset'] == 0
        assert len(data['publicaciones']) == 2

    def test_listar_publicaciones_campos_correctos(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones')

        pub = response.get_json()['publicaciones'][0]
        assert pub['titulo'] == 'Redes Neuronales Aplicadas'
        assert pub['doi'] == '10.1234/rna.2024'
        assert pub['handle'] == '123456789/1'

    def test_listar_publicaciones_html(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        assert b'Redes Neuronales Aplicadas' in response.data
        assert b'10.1234/rna.2024' in response.data

    def test_listar_publicaciones_html_tipo_badge(self, client, sparql_pubs):
        """El tipo AcademicArticle debe mostrarse como 'Artículo' en HTML."""
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones',
                                  headers={'Accept': 'text/html'})

        contenido = response.data.decode('utf-8')
        assert 'Art' in contenido  # "Artículo" puede estar como entidad HTML

    def test_listar_publicaciones_vacia_json(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/publicaciones')

        data = response.get_json()
        assert data['total'] == 0
        assert data['publicaciones'] == []

    def test_listar_publicaciones_vacia_html(self, client, sparql_vacio):
        """Lista vacía en HTML muestra estado vacío, no error."""
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/publicaciones',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        contenido = response.data.decode('utf-8')
        # Debe mostrar mensaje de estado vacío
        assert 'No hay' in contenido or 'vac' in contenido.lower() or 'empty' in contenido.lower()

    def test_listar_publicaciones_paginacion(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones?limit=5&offset=10')

        data = response.get_json()
        assert data['limit'] == 5
        assert data['offset'] == 10

    def test_buscar_sin_q_da_400(self, client):
        """Buscar sin parámetro q debe devolver 400."""
        response = client.get('/api/v1/publicaciones/buscar')
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data

    def test_buscar_publicaciones_con_q(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones/buscar?q=redes')

        assert response.status_code == 200
        data = response.get_json()
        assert 'publicaciones' in data
        assert data['termino'] == 'redes'

    def test_publicacion_por_id_no_existe(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/publicaciones/id-inexistente-12345')

        assert response.status_code == 404

    def test_publicaciones_por_tipo_valido(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/publicaciones/tipo/tesis')

        assert response.status_code == 200
        data = response.get_json()
        assert data['tipo'] == 'tesis'

    def test_publicaciones_por_tipo_invalido_da_400(self, client):
        """Tipo no reconocido debe devolver 400 con lista de tipos válidos."""
        response = client.get('/api/v1/publicaciones/tipo/tipo_inventado')
        assert response.status_code == 400
        data = response.get_json()
        assert 'tipos_validos' in data


# ============================================================
# AUTORES
# ============================================================

class TestApiAutores:
    """Pruebas para el endpoint de autores — datos mockeados."""

    def test_listar_autores_estructura_json(self, client, sparql_autores):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_autores):
            response = client.get('/api/v1/autores')

        assert response.status_code == 200
        data = response.get_json()
        assert data['total'] == 2
        assert data['limit'] == 50
        assert data['offset'] == 0
        assert len(data['autores']) == 2

    def test_listar_autores_campos_correctos(self, client, sparql_autores):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_autores):
            response = client.get('/api/v1/autores')

        autor = response.get_json()['autores'][0]
        assert autor['nombre'] == 'García Pérez, Juan'
        assert autor['orcid'] == '0000-0001-2345-6789'

    def test_listar_autores_html(self, client, sparql_autores):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_autores):
            response = client.get('/api/v1/autores',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        assert b'orcid.org' in response.data
        assert 'García Pérez, Juan'.encode('utf-8') in response.data

    def test_listar_autores_vacia_json(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/autores')

        data = response.get_json()
        assert data['total'] == 0
        assert data['autores'] == []

    def test_listar_autores_vacia_html(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/autores',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        contenido = response.data.decode('utf-8')
        assert 'No hay' in contenido or 'vac' in contenido.lower()

    def test_autor_no_encontrado_da_404(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/autores/autor-inexistente')

        assert response.status_code == 404


# ============================================================
# ESTADÍSTICAS
# ============================================================

class TestApiEstadisticas:
    """Pruebas para el endpoint de estadísticas — datos mockeados."""

    def test_estadisticas_json_con_datos(self, client, sparql_count_pubs, sparql_count_autores):
        with patch('src.api.rest_api.ejecutar_sparql',
                   side_effect=[sparql_count_pubs, sparql_count_autores]):
            response = client.get('/api/v1/estadisticas')

        assert response.status_code == 200
        data = response.get_json()
        assert data['total_publicaciones'] == 42
        assert data['total_autores'] == 15
        assert 'ultima_actualizacion' in data

    def test_estadisticas_json_vacio(self, client, sparql_vacio):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/estadisticas')

        data = response.get_json()
        assert data['total_publicaciones'] == 0
        assert data['total_autores'] == 0

    def test_estadisticas_html_con_datos(self, client, sparql_count_pubs, sparql_count_autores):
        with patch('src.api.rest_api.ejecutar_sparql',
                   side_effect=[sparql_count_pubs, sparql_count_autores]):
            response = client.get('/api/v1/estadisticas',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        assert b'42' in response.data
        assert b'15' in response.data

    def test_estadisticas_html_vacio_muestra_aviso(self, client, sparql_vacio):
        """Con datos vacíos el HTML debe mostrar nota de advertencia."""
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_vacio):
            response = client.get('/api/v1/estadisticas',
                                  headers={'Accept': 'text/html'})

        assert response.status_code == 200
        contenido = response.data.decode('utf-8')
        # La página muestra el aviso de repositorio vacío
        assert 'Sincroniza' in contenido or 'sincroniza' in contenido or 'nota' in contenido.lower()


# ============================================================
# EXPORTACIÓN
# ============================================================

class TestApiExportar:
    """Pruebas para los endpoints de exportación."""

    def test_exportar_json(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/exportar/json')

        assert response.status_code == 200
        assert response.content_type == 'application/json'

    def test_exportar_csv(self, client, sparql_pubs):
        with patch('src.api.rest_api.ejecutar_sparql', return_value=sparql_pubs):
            response = client.get('/api/v1/exportar/csv')

        assert response.status_code == 200
        assert 'csv' in response.content_type or 'text' in response.content_type

    def test_exportar_formato_invalido(self, client):
        response = client.get('/api/v1/exportar/formato_raro')
        assert response.status_code in [400, 404]
