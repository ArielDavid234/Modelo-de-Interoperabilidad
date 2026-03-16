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
