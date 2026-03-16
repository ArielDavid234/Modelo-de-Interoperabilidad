import os
import sys
import time
import argparse
from dotenv import load_dotenv

from src.dspace_client import DSpaceClient
from src.mapper import SemanticMapper
from src.vivo_client import VivoClient
from src.utils import obtener_año
from src.logger import SincronizacionLogger

# Cargar variables de entorno
load_dotenv()

# Inicializar logger
log = SincronizacionLogger()


def obtener_configuracion():
    """
    Obtiene la configuración desde variables de entorno.
    Valida que las variables requeridas existan.
    
    Returns:
        dict con la configuración o None si hay error
    """
    config = {
        'dspace_url': os.getenv("DSPACE_API_URL"),
        'dspace_user': os.getenv("DSPACE_USER"),
        'dspace_password': os.getenv("DSPACE_PASSWORD"),
        'vivo_endpoint': os.getenv("VIVO_ENDPOINT"),
        'vivo_user': os.getenv("VIVO_USER"),
        'vivo_password': os.getenv("VIVO_PASSWORD"),
        'modo_actualizacion': os.getenv("MODO_ACTUALIZACION", "false").lower() == "true",
        'intervalo_horas': int(os.getenv("INTERVALO_HORAS", "1")),
        'limite_items': int(os.getenv("LIMITE_ITEMS", "20")),
    }
    
    # Validar variables requeridas
    requeridas = ['dspace_url', 'vivo_endpoint']
    faltantes = [var for var in requeridas if not config.get(var)]
    
    if faltantes:
        log.error(f"Variables de entorno faltantes: {', '.join(faltantes)}")
        log.info("Verifica tu archivo .env")
        return None
    
    return config


def parsear_argumentos():
    """
    Parsea los argumentos de línea de comandos.
    
    Returns:
        Namespace con los argumentos
    """
    parser = argparse.ArgumentParser(
        description='Motor de Interoperabilidad UCLV - DSpace a VIVO',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python main.py                    # Ejecutar normalmente (ciclo continuo)
  python main.py --una-vez          # Ejecutar solo un ciclo
  python main.py --dry-run          # Simular sin hacer cambios en VIVO
  python main.py --limite 50        # Procesar hasta 50 items
  python main.py --actualizar       # Actualizar items existentes
        """
    )
    
    parser.add_argument(
        '--dry-run', '-d',
        action='store_true',
        help='Modo simulación: no hace cambios reales en VIVO'
    )
    
    parser.add_argument(
        '--una-vez', '-1',
        action='store_true',
        help='Ejecutar solo un ciclo de sincronización y salir'
    )
    
    parser.add_argument(
        '--actualizar', '-u',
        action='store_true',
        help='Actualizar publicaciones existentes (por defecto solo inserta nuevas)'
    )
    
    parser.add_argument(
        '--limite', '-l',
        type=int,
        default=None,
        help='Límite de items a procesar por ciclo'
    )
    
    parser.add_argument(
        '--intervalo', '-i',
        type=int,
        default=None,
        help='Intervalo en horas entre ciclos'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Mostrar información detallada (debug)'
    )
    
    return parser.parse_args()


def procesar_item(item, cliente_vivo, modo_actualizacion=False, dry_run=False):
    """
    Procesa un item individual: verifica duplicados y sincroniza.
    
    Args:
        item: Item de DSpace
        cliente_vivo: Cliente de VIVO
        modo_actualizacion: Si True, actualiza items existentes
        dry_run: Si True, solo simula sin hacer cambios
    
    Returns:
        Tuple (resultado: str, info: dict)
    """
    # Extraer información para verificación
    datos = SemanticMapper.extraer_metadatos_item(item)
    info = SemanticMapper.obtener_info_mapeo(item)
    
    handle = datos.get('handle')
    doi = datos.get('doi')
    titulo = datos.get('titulo', 'Sin título')
    año = obtener_año(datos.get('fecha'))
    num_autores = len(datos.get('autores', []))
    
    try:
        # En modo dry-run, no verificamos en VIVO real
        if dry_run:
            log.info(f"[DRY-RUN] Procesaría: {titulo[:50]}... ({num_autores} autores)")
            return ('simulado', info)
        
        # Verificar si ya existe
        existe, metodo = cliente_vivo.verificar_publicacion_existe(
            handle=handle,
            doi=doi,
            titulo=titulo,
            año=año
        )
        
        if existe:
            if modo_actualizacion:
                uri_existente = cliente_vivo.obtener_uri_publicacion_existente(
                    handle=handle,
                    doi=doi
                )
                
                if uri_existente:
                    update_query = SemanticMapper.mapear_a_vivo(item)
                    exito = cliente_vivo.actualizar_publicacion(uri_existente, update_query)
                    
                    if exito:
                        log.item_actualizado(titulo)
                        return ('actualizado', info)
                    else:
                        log.item_error(titulo, "Fallo al actualizar")
                        return ('error', info)
                else:
                    log.item_error(titulo, "No se encontró URI existente")
                    return ('error', info)
            else:
                log.item_duplicado(titulo, metodo)
                return ('duplicado', info)
        
        # Es nuevo, insertar
        update_query = SemanticMapper.mapear_a_vivo(item)
        exito = cliente_vivo.actualizar_perfil(update_query)
        
        if exito:
            log.item_nuevo(titulo, num_autores)
            return ('nuevo', info)
        else:
            log.item_error(titulo, "Fallo al insertar")
            return ('error', info)
            
    except Exception as e:
        log.item_error(titulo, str(e))
        return ('error', info)


def ejecutar_ciclo(cliente_dspace, cliente_vivo, config, args):
    """
    Ejecuta un ciclo de sincronización.
    
    Args:
        cliente_dspace: Cliente de DSpace
        cliente_vivo: Cliente de VIVO
        config: Configuración del sistema
        args: Argumentos de línea de comandos
    
    Returns:
        dict con estadísticas del ciclo
    """
    log.inicio_ciclo()
    
    stats = {
        'nuevos': 0,
        'duplicados': 0,
        'actualizados': 0,
        'errores': 0,
        'simulados': 0,
        'total': 0
    }
    
    try:
        # Determinar límite de items
        limite = args.limite if args.limite else config['limite_items']
        
        # Obtener items de DSpace
        items = cliente_dspace.obtener_items_recientes(limite=limite)
        stats['total'] = len(items)
        log.items_encontrados(len(items))
        
        if not items:
            log.info("No hay items para procesar en este ciclo.")
        else:
            # Determinar modo de actualización
            modo_actualizacion = args.actualizar or config['modo_actualizacion']
            
            for item in items:
                resultado, info = procesar_item(
                    item, 
                    cliente_vivo, 
                    modo_actualizacion=modo_actualizacion,
                    dry_run=args.dry_run
                )
                
                # Actualizar estadísticas
                if resultado == 'nuevo':
                    stats['nuevos'] += 1
                elif resultado == 'duplicado':
                    stats['duplicados'] += 1
                elif resultado == 'actualizado':
                    stats['actualizados'] += 1
                elif resultado == 'simulado':
                    stats['simulados'] += 1
                else:
                    stats['errores'] += 1
        
    except Exception as e:
        log.error("Error durante el ciclo de sincronización", e)
    
    log.fin_ciclo()
    return stats


def mostrar_configuracion(config, args):
    """Muestra la configuración actual."""
    log.info("Configuración:")
    log.info(f"  DSpace URL: {config['dspace_url']}")
    log.info(f"  VIVO Endpoint: {config['vivo_endpoint']}")
    log.info(f"  Modo: {'Actualización' if (args.actualizar or config['modo_actualizacion']) else 'Solo nuevos'}")
    log.info(f"  Límite items: {args.limite or config['limite_items']}")
    log.info(f"  Intervalo: {args.intervalo or config['intervalo_horas']} hora(s)")
    
    if args.dry_run:
        log.info("  ⚠️  MODO DRY-RUN: No se harán cambios reales")
    if args.una_vez:
        log.info("  ⚠️  Modo una vez: Se ejecutará solo un ciclo")


def ejecutar_sincronizacion():
    """Función principal de sincronización."""
    
    # Parsear argumentos
    args = parsear_argumentos()
    
    # Obtener configuración
    config = obtener_configuracion()
    if not config:
        sys.exit(1)
    
    # Iniciar aplicación
    log.inicio_aplicacion()
    mostrar_configuracion(config, args)
    
    # Inicializar clientes
    cliente_dspace = DSpaceClient(config['dspace_url'])
    cliente_vivo = VivoClient(config['vivo_endpoint'])
    
    # Conectar a DSpace
    log.info("Conectando a DSpace...")
    if not cliente_dspace.login():
        log.conexion_fallida("DSpace")
        log.fin_aplicacion()
        sys.exit(1)
    log.conexion_exitosa("DSpace")
    
    # Conectar a VIVO (omitir en dry-run si no hay credenciales)
    if not args.dry_run:
        log.info("Conectando a VIVO...")
        if not cliente_vivo.verificar_conexion():
            log.conexion_fallida("VIVO")
            cliente_dspace.logout()
            log.fin_aplicacion()
            sys.exit(1)
        log.conexion_exitosa("VIVO")
    else:
        log.info("Modo DRY-RUN: Omitiendo conexión a VIVO")
    
    # Determinar intervalo
    intervalo_horas = args.intervalo if args.intervalo else config['intervalo_horas']
    
    try:
        if args.una_vez:
            # Ejecutar solo un ciclo
            ejecutar_ciclo(cliente_dspace, cliente_vivo, config, args)
        else:
            # Ciclo continuo
            while True:
                ejecutar_ciclo(cliente_dspace, cliente_vivo, config, args)
                
                log.info(f"Próxima sincronización en {intervalo_horas} hora(s)...")
                log.info("Presiona Ctrl+C para detener")
                time.sleep(intervalo_horas * 3600)
            
    except KeyboardInterrupt:
        log.info("Interrupción solicitada por el usuario")
    finally:
        cliente_dspace.logout()
        log.fin_aplicacion()


if __name__ == "__main__":
    ejecutar_sincronizacion()