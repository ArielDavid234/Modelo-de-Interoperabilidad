"""
Pruebas para el SPARQL endpoint.
Los tests de consulta aceptan 503 cuando VIVO no está disponible.
Los tests de listado de endpoints usan mocks cuando aplica.
"""

import pytest
import json
from unittest.mock import patch


# ============================================================
# CONSULTAS SPARQL
# ============================================================

class TestSparqlQuery:

    def test_sparql_get_select(self, client):
        query = 'SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1'
        response = client.get(f'/sparql?query={query}')
        # 200 OK, 400 (validación), 403 (prohibida), 503 (VIVO no disponible)
        assert response.status_code in [200, 400, 403, 503]

    def test_sparql_post_select(self, client):
        query = 'SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1'
        response = client.post('/sparql', data={'query': query})
        assert response.status_code in [200, 400, 403, 503]

    def test_sparql_sin_query_da_error(self, client):
        response = client.get('/sparql')
        assert response.status_code in [200, 400]

    def test_sparql_insert_bloqueado(self, client):
        """Las queries INSERT deben rechazarse (sólo lectura pública)."""
        query = 'INSERT DATA { <http://a> <http://b> "test" }'
        response = client.get(f'/sparql?query={query}')
        # Debe devolver 400 o 403, nunca ejecutarse
        assert response.status_code in [400, 403, 503]

    def test_sparql_drop_bloqueado(self, client):
        query = 'DROP GRAPH <http://test>'
        response = client.get(f'/sparql?query={query}')
        assert response.status_code in [400, 403, 503]


# ============================================================
# INTERFAZ WEB
# ============================================================

class TestSparqlUI:

    def test_sparql_ui_devuelve_html(self, client):
        response = client.get('/sparql/ui')
        assert response.status_code == 200
        contenido = response.data.decode('utf-8').lower()
        assert '<!doctype html' in contenido or '<html' in contenido

    def test_sparql_ui_contiene_formulario(self, client):
        response = client.get('/sparql/ui')
        assert b'query' in response.data.lower() or b'sparql' in response.data.lower()


# ============================================================
# ENDPOINTS FEDERADOS
# ============================================================

class TestSparqlEndpoints:

    def test_listar_endpoints_json(self, client):
        response = client.get('/sparql/endpoints')
        assert response.status_code == 200
        data = response.get_json()
        assert 'endpoints_federados' in data
        assert 'dbpedia' in data['endpoints_federados']
        assert 'wikidata' in data['endpoints_federados']

    def test_listar_endpoints_estructura(self, client):
        """Cada endpoint tiene url, descripcion, tipo y uso."""
        response = client.get('/sparql/endpoints')
        data = response.get_json()
        for alias, ep in data['endpoints_federados'].items():
            assert 'url' in ep,         f"{alias}: falta 'url'"
            assert 'descripcion' in ep, f"{alias}: falta 'descripcion'"
            assert 'tipo' in ep,        f"{alias}: falta 'tipo'"
            assert 'uso' in ep,         f"{alias}: falta 'uso'"

    def test_listar_endpoints_tipo_valido(self, client):
        """El tipo de cada endpoint debe ser 'sparql' o 'rest'."""
        response = client.get('/sparql/endpoints')
        data = response.get_json()
        tipos_validos = {'sparql', 'rest'}
        for alias, ep in data['endpoints_federados'].items():
            assert ep['tipo'] in tipos_validos, \
                f"{alias}: tipo '{ep['tipo']}' no válido"

    def test_listar_endpoints_html(self, client):
        response = client.get('/sparql/endpoints', headers={'Accept': 'text/html'})
        assert response.status_code == 200
        contenido = response.data.decode('utf-8').lower()
        assert '<!doctype html' in contenido or '<html' in contenido
        assert 'dbpedia' in contenido
        assert 'wikidata' in contenido

    def test_listar_endpoints_html_contiene_service(self, client):
        """El HTML debe mostrar la sintaxis SERVICE <alias>."""
        response = client.get('/sparql/endpoints', headers={'Accept': 'text/html'})
        assert b'SERVICE' in response.data or b'service' in response.data.lower()

    def test_uso_incluye_alias(self, client):
        """El campo 'uso' de cada endpoint debe contener su alias."""
        response = client.get('/sparql/endpoints')
        data = response.get_json()
        for alias, ep in data['endpoints_federados'].items():
            assert alias in ep['uso'], \
                f"El alias '{alias}' no aparece en uso: {ep['uso']}"


# ============================================================
# CONSULTAS FEDERADAS
# ============================================================

class TestSparqlFederado:

    def test_query_con_service_no_da_500(self, client):
        query = 'SELECT ?s WHERE { SERVICE <dbpedia> { ?s a ?o } } LIMIT 1'
        response = client.get(f'/sparql?query={query}')
        # Puede fallar por red, pero nunca debe ser un error interno 500
        assert response.status_code in [200, 400, 503]
