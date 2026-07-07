"""
Configuración compartida para las pruebas.
Fixtures reutilizables en todos los tests.
"""

import os
import sys
import pytest

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.api.server import create_app
from src.dspace_client import DSpaceClient
from src.vivo_client import VivoClient
from src.mapper import SemanticMapper


@pytest.fixture
def app():
    """Crea una instancia de la aplicación para pruebas."""
    app = create_app()
    app.config['TESTING'] = True
    return app


@pytest.fixture
def client(app):
    """Cliente de prueba para la API."""
    return app.test_client()


@pytest.fixture
def sample_item_dspace():
    """Item de ejemplo de DSpace para pruebas."""
    return {
        'uuid': 'test-uuid-12345',
        'handle': '123456789/1234',
        'metadata': {
            'dc.title': [{'value': 'Análisis de Redes Neuronales Artificiales'}],
            'dc.contributor.author': [
                {'value': 'García Pérez, Juan'},
                {'value': 'Rodríguez López, María'}
            ],
            'dc.date.issued': [{'value': '2024-06-15'}],
            'dc.description.abstract': [{'value': 'Este artículo presenta un análisis completo de redes neuronales.'}],
            'dc.identifier.doi': [{'value': '10.1234/ejemplo.2024'}],
            'dc.identifier.uri': [{'value': 'http://hdl.handle.net/123456789/1234'}],
            'dc.subject': [
                {'value': 'Redes neuronales'},
                {'value': 'Inteligencia artificial'},
                {'value': 'Machine learning'}
            ],
            'dc.type': [{'value': 'article'}],
            'dc.language.iso': [{'value': 'es'}]
        },
        '_embedded': {
            'indexableObject': {
                'uuid': 'test-uuid-12345',
                'handle': '123456789/1234',
                'metadata': {
                    'dc.title': [{'value': 'Análisis de Redes Neuronales Artificiales'}],
                    'dc.contributor.author': [
                        {'value': 'García Pérez, Juan'},
                        {'value': 'Rodríguez López, María'}
                    ],
                    'dc.date.issued': [{'value': '2024-06-15'}],
                    'dc.description.abstract': [{'value': 'Este artículo presenta un análisis completo de redes neuronales.'}],
                    'dc.identifier.doi': [{'value': '10.1234/ejemplo.2024'}],
                    'dc.identifier.uri': [{'value': 'http://hdl.handle.net/123456789/1234'}],
                    'dc.subject': [
                        {'value': 'Redes neuronales'},
                        {'value': 'Inteligencia artificial'},
                        {'value': 'Machine learning'}
                    ],
                    'dc.type': [{'value': 'article'}],
                    'dc.language.iso': [{'value': 'es'}]
                }
            }
        }
    }


@pytest.fixture
def sample_item_minimal():
    """Item mínimo de DSpace (solo campos obligatorios)."""
    return {
        'uuid': 'minimal-uuid',
        'handle': '123456789/9999',
        'metadata': {
            'dc.title': [{'value': 'Título Mínimo de Prueba'}],
            'dc.identifier.uri': [{'value': 'http://hdl.handle.net/123456789/9999'}]
        },
        '_embedded': {
            'indexableObject': {
                'uuid': 'minimal-uuid',
                'handle': '123456789/9999',
                'metadata': {
                    'dc.title': [{'value': 'Título Mínimo de Prueba'}],
                    'dc.identifier.uri': [{'value': 'http://hdl.handle.net/123456789/9999'}]
                }
            }
        }
    }


@pytest.fixture
def sample_sparql_response():
    """Respuesta de ejemplo de SPARQL."""
    return {
        'results': {
            'bindings': [
                {
                    'pub': {'type': 'uri', 'value': 'http://vivo.uclv.edu.cu/individual/pub1'},
                    'titulo': {'type': 'literal', 'value': 'Artículo de Prueba'}
                }
            ]
        }
    }


# ============================================================
# FIXTURES: BINDINGS SPARQL SIMULADOS (sin red)
# ============================================================

@pytest.fixture
def sparql_pubs():
    """Bindings SPARQL simulados para publicaciones."""
    return [
        {
            'uri':    {'value': 'http://uclv.edu.cu/recurso/handle_123456789_1'},
            'titulo': {'value': 'Redes Neuronales Aplicadas'},
            'tipo':   {'value': 'http://vivoweb.org/ontology/core#AcademicArticle'},
            'fecha':  {'value': '2024-03-15'},
            'handle': {'value': '123456789/1'},
            'doi':    {'value': '10.1234/rna.2024'},
        },
        {
            'uri':    {'value': 'http://uclv.edu.cu/recurso/handle_123456789_2'},
            'titulo': {'value': 'Tesis sobre Ontologías Semánticas'},
            'tipo':   {'value': 'http://purl.org/ontology/bibo/Thesis'},
            'fecha':  {'value': '2023-07-01'},
            'handle': {'value': '123456789/2'},
            'doi':    {'value': ''},
        },
    ]


@pytest.fixture
def sparql_autores():
    """Bindings SPARQL simulados para autores."""
    return [
        {
            'uri':      {'value': 'http://uclv.edu.cu/investigador/orcid_0000-0001'},
            'nombre':   {'value': 'García Pérez, Juan'},
            'apellido': {'value': 'García Pérez'},
            'orcid':    {'value': '0000-0001-2345-6789'},
        },
        {
            'uri':      {'value': 'http://uclv.edu.cu/investigador/orcid_0000-0002'},
            'nombre':   {'value': 'Rodríguez López, María'},
            'apellido': {'value': 'Rodríguez López'},
            'orcid':    {'value': ''},
        },
    ]


@pytest.fixture
def sparql_count_pubs():
    """Binding SPARQL con conteo de publicaciones."""
    return [{'total': {'value': '42'}}]


@pytest.fixture
def sparql_count_autores():
    """Binding SPARQL con conteo de autores."""
    return [{'total': {'value': '15'}}]


@pytest.fixture
def sparql_vacio():
    """Binding SPARQL vacío (sin resultados)."""
    return []
