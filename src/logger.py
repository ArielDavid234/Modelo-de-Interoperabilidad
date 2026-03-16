import os
import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler

# Directorio para logs
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')

def setup_logger(nombre='interoperabilidad', nivel=logging.INFO):
    """
    Configura y retorna un logger con salida a archivo y consola.
    
    Args:
        nombre: Nombre del logger
        nivel: Nivel mínimo de logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Logger configurado
    """
    # Crear directorio de logs si no existe
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)
    
    # Crear logger
    logger = logging.getLogger(nombre)
    logger.setLevel(nivel)
    
    # Evitar duplicar handlers si ya existen
    if logger.handlers:
        return logger
    
    # Formato detallado para archivo
    formato_archivo = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(module)s:%(lineno)d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Formato simplificado para consola
    formato_consola = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # Handler para archivo principal (rotativo, máx 5MB, 5 backups)
    archivo_log = os.path.join(LOG_DIR, 'sincronizacion.log')
    handler_archivo = RotatingFileHandler(
        archivo_log,
        maxBytes=5*1024*1024,  # 5 MB
        backupCount=5,
        encoding='utf-8'
    )
    handler_archivo.setLevel(logging.DEBUG)
    handler_archivo.setFormatter(formato_archivo)
    
    # Handler para archivo de errores (solo errores)
    archivo_errores = os.path.join(LOG_DIR, 'errores.log')
    handler_errores = RotatingFileHandler(
        archivo_errores,
        maxBytes=2*1024*1024,  # 2 MB
        backupCount=3,
        encoding='utf-8'
    )
    handler_errores.setLevel(logging.ERROR)
    handler_errores.setFormatter(formato_archivo)
    
    # Handler para consola
    handler_consola = logging.StreamHandler()
    handler_consola.setLevel(logging.INFO)
    handler_consola.setFormatter(formato_consola)
    
    # Agregar handlers al logger
    logger.addHandler(handler_archivo)
    logger.addHandler(handler_errores)
    logger.addHandler(handler_consola)
    
    return logger


def get_logger(nombre='interoperabilidad'):
    """
    Obtiene un logger existente o crea uno nuevo.
    
    Args:
        nombre: Nombre del logger
    
    Returns:
        Logger
    """
    logger = logging.getLogger(nombre)
    if not logger.handlers:
        return setup_logger(nombre)
    return logger


class SincronizacionLogger:
    """
    Clase auxiliar para logging estructurado de sincronizaciones.
    """
    
    def __init__(self):
        self.logger = get_logger()
        self.ciclo_actual = 0
        self.stats = self._reset_stats()
    
    def _reset_stats(self):
        """Reinicia las estadísticas del ciclo."""
        return {
            'nuevos': 0,
            'duplicados': 0,
            'actualizados': 0,
            'errores': 0,
            'total': 0,
            'inicio': None,
            'fin': None
        }
    
    def inicio_aplicacion(self):
        """Registra el inicio de la aplicación."""
        self.logger.info("=" * 60)
        self.logger.info("MOTOR DE INTEROPERABILIDAD UCLV - INICIADO")
        self.logger.info("=" * 60)
    
    def fin_aplicacion(self):
        """Registra el fin de la aplicación."""
        self.logger.info("=" * 60)
        self.logger.info("MOTOR DE INTEROPERABILIDAD UCLV - DETENIDO")
        self.logger.info("=" * 60)
    
    def conexion_exitosa(self, sistema):
        """Registra una conexión exitosa."""
        self.logger.info(f"Conexión establecida con {sistema}")
    
    def conexion_fallida(self, sistema, error=None):
        """Registra una conexión fallida."""
        if error:
            self.logger.error(f"Fallo de conexión con {sistema}: {error}")
        else:
            self.logger.error(f"Fallo de conexión con {sistema}")
    
    def inicio_ciclo(self):
        """Registra el inicio de un ciclo de sincronización."""
        self.ciclo_actual += 1
        self.stats = self._reset_stats()
        self.stats['inicio'] = datetime.now()
        
        self.logger.info("-" * 60)
        self.logger.info(f"CICLO #{self.ciclo_actual} INICIADO")
        self.logger.info("-" * 60)
    
    def fin_ciclo(self):
        """Registra el fin de un ciclo con estadísticas."""
        self.stats['fin'] = datetime.now()
        duracion = self.stats['fin'] - self.stats['inicio']
        
        self.logger.info("-" * 40)
        self.logger.info(f"CICLO #{self.ciclo_actual} COMPLETADO")
        self.logger.info(f"  Duración: {duracion}")
        self.logger.info(f"  Nuevos:       {self.stats['nuevos']}")
        self.logger.info(f"  Duplicados:   {self.stats['duplicados']}")
        self.logger.info(f"  Actualizados: {self.stats['actualizados']}")
        self.logger.info(f"  Errores:      {self.stats['errores']}")
        self.logger.info(f"  Total:        {self.stats['total']}")
        self.logger.info("-" * 40)
    
    def items_encontrados(self, cantidad):
        """Registra la cantidad de items encontrados."""
        self.stats['total'] = cantidad
        self.logger.info(f"Items encontrados en DSpace: {cantidad}")
    
    def item_nuevo(self, titulo, autores=0):
        """Registra un item nuevo insertado."""
        self.stats['nuevos'] += 1
        self.logger.info(f"NUEVO: {titulo[:60]}... ({autores} autores)")
    
    def item_duplicado(self, titulo, metodo):
        """Registra un item duplicado omitido."""
        self.stats['duplicados'] += 1
        self.logger.debug(f"DUPLICADO ({metodo}): {titulo[:60]}...")
    
    def item_actualizado(self, titulo):
        """Registra un item actualizado."""
        self.stats['actualizados'] += 1
        self.logger.info(f"ACTUALIZADO: {titulo[:60]}...")
    
    def item_error(self, titulo, error=None):
        """Registra un error procesando un item."""
        self.stats['errores'] += 1
        if error:
            self.logger.error(f"ERROR en '{titulo[:40]}...': {error}")
        else:
            self.logger.error(f"ERROR procesando: {titulo[:60]}...")
    
    def advertencia(self, mensaje):
        """Registra una advertencia."""
        self.logger.warning(mensaje)
    
    def debug(self, mensaje):
        """Registra un mensaje de debug."""
        self.logger.debug(mensaje)
    
    def error(self, mensaje, excepcion=None):
        """Registra un error general."""
        if excepcion:
            self.logger.error(f"{mensaje}: {excepcion}", exc_info=True)
        else:
            self.logger.error(mensaje)
    
    def info(self, mensaje):
        """Registra un mensaje informativo."""
        self.logger.info(mensaje)