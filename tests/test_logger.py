"""
Pruebas para el sistema de logging.
"""

import pytest
import os
from src.logger import setup_logger, get_logger, SincronizacionLogger


class TestSetupLogger:
    """Pruebas para la configuración del logger."""
    
    def test_crear_logger(self):
        logger = setup_logger('test_logger')
        
        assert logger is not None
        assert logger.name == 'test_logger'
    
    def test_logger_tiene_handlers(self):
        logger = setup_logger('test_handlers')
        
        # Debe tener al menos un handler
        assert len(logger.handlers) >= 1


class TestGetLogger:
    """Pruebas para obtener logger."""
    
    def test_get_logger_existente(self):
        # Crear primero
        logger1 = setup_logger('test_get')
        # Obtener el mismo
        logger2 = get_logger('test_get')
        
        assert logger1.name == logger2.name


class TestSincronizacionLogger:
    """Pruebas para el logger de sincronización."""
    
    def test_crear_sincronizacion_logger(self):
        log = SincronizacionLogger()
        
        assert log is not None
        assert log.ciclo_actual == 0
    
    def test_inicio_ciclo(self):
        log = SincronizacionLogger()
        log.inicio_ciclo()
        
        assert log.ciclo_actual == 1
        assert log.stats['inicio'] is not None
    
    def test_estadisticas_ciclo(self):
        log = SincronizacionLogger()
        log.inicio_ciclo()
        
        # Simular items
        log.item_nuevo('Título 1', 2)
        log.item_nuevo('Título 2', 1)
        log.item_duplicado('Título 3', 'DOI')
        log.item_error('Título 4')
        
        assert log.stats['nuevos'] == 2
        assert log.stats['duplicados'] == 1
        assert log.stats['errores'] == 1
    
    def test_reset_stats(self):
        log = SincronizacionLogger()
        
        log.inicio_ciclo()
        log.item_nuevo('Título', 1)
        assert log.stats['nuevos'] == 1
        
        # Nuevo ciclo debe resetear
        log.inicio_ciclo()
        assert log.stats['nuevos'] == 0
