"""
Pruebas para el SPARQL endpoint.
"""

import pytest
import json


class TestSparqlQuery:
    """Pruebas para consultas SPARQL."""
    
    def test_sparql_get(self, client):
        # Query SPARQL básica SELECT (permitida)
        query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1"
        response = client.get(f'/sparql?query={query}')
        
        # 200 OK, 400, 403 (validación), o 503 (servicio no disponible)
        assert response.status_code in [200, 400, 403, 503]
    
    def test_sparql_post(self, client):
        query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1"
        response = client.post('/sparql', data={'query': query})
        
        # 200 OK, 400, 403, o 503 (servicio no disponible)
        assert response.status_code in [200, 400, 403, 503]
    
    def test_sparql_sin_query(self, client):
        response = client.get('/sparql')
        
        # Debe retornar error o formulario
        assert response.status_code in [200, 400]


class TestSparqlUI:
    """Pruebas para la interfaz web del SPARQL."""
    
    def test_sparql_ui(self, client):
        response = client.get('/sparql/ui')
        
        assert response.status_code == 200
        assert b'html' in response.data.lower() or b'<!DOCTYPE' in response.data


class TestSparqlEndpoints:
    """Pruebas para el listado de endpoints federados."""
    
    def test_listar_endpoints(self, client):
        response = client.get('/sparql/endpoints')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, (list, dict))


class TestSparqlFederado:
    """Pruebas para consultas federadas."""
    
    def test_query_con_service(self, client):
        # Query con SERVICE (federada)
        query = """
        SELECT ?s WHERE {
            SERVICE <dbpedia> {
                ?s a ?o .
            }
        } LIMIT 1
        """
        response = client.get(f'/sparql?query={query}')
        
        # Puede fallar si no hay conexión, pero no debe dar error 500
        assert response.status_code in [200, 400, 503]
