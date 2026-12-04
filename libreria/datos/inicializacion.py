"""Carga de la copia académica únicamente en una base completamente vacía."""
import hashlib
import json
import os
import secrets
import tempfile
from pathlib import Path

from sqlalchemy import func, select
from werkzeug.security import generate_password_hash

from ..config import INSTANCE
from .modelos import Base, Usuario

CARPETA = Path(__file__).parent


def cargar_datos_iniciales(engine, *, folder=None, source=None):
    folder = Path(folder or INSTANCE)
    source = Path(source or CARPETA / 'datos_iniciales.sql')
    temporal = None
    destino = folder / 'acceso_demo.txt'
    publicado = False
    anterior = None
    try:
        with engine.connect() as connection:
            lock = 'libreria-inicio-' + hashlib.sha256(engine.url.database.encode()).hexdigest()[:40]
            if connection.exec_driver_sql('SELECT GET_LOCK(%s, 15)', (lock,)).scalar() != 1:
                raise RuntimeError('Otra instalación está preparando esta base. Intenta nuevamente.')
            connection.commit()
            try:
                with connection.begin():
                    if any(connection.scalar(select(func.count()).select_from(table))
                           for table in Base.metadata.sorted_tables):
                        return False
                    manifest = json.loads(source.with_suffix('.json').read_text(encoding='utf-8'))
                    contenido = source.read_text(encoding='utf-8').encode('utf-8')
                    if (manifest.get('sha256') != hashlib.sha256(contenido).hexdigest()
                            or set(manifest.get('filas', {})) != set(Base.metadata.tables)):
                        raise ValueError('La copia inicial está incompleta o fue modificada.')
                    sql = '\n'.join(line for line in contenido.decode('utf-8').splitlines()
                                    if not line.startswith('--'))
                    for sentencia in sql.split(';'):
                        if sentencia.strip():
                            if not sentencia.lstrip().startswith('INSERT INTO `'):
                                raise ValueError('La copia inicial contiene una instrucción no permitida.')
                            connection.exec_driver_sql(sentencia)
                    for name, table in Base.metadata.tables.items():
                        if connection.scalar(select(func.count()).select_from(table)) != manifest['filas'][name]:
                            raise ValueError('La cantidad de registros no coincide con la copia inicial.')
                    accesos = []
                    usuarios = connection.execute(select(Usuario.__table__).order_by(Usuario.id)).mappings().all()
                    for usuario in usuarios:
                        clave = secrets.token_urlsafe(14)
                        connection.execute(Usuario.__table__.update().where(Usuario.id == usuario['id']).values(
                            password_hash=generate_password_hash(clave)))
                        if usuario['activo']:
                            accesos.append(f"{usuario['rol']}: {usuario['usuario']} | {clave}")
                    if not accesos:
                        raise ValueError('La copia inicial no contiene cuentas activas.')
                    folder.mkdir(parents=True, exist_ok=True)
                    fd, nombre = tempfile.mkstemp(prefix='acceso-inicial-', suffix='.tmp', dir=folder)
                    temporal = Path(nombre)
                    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                        handle.write('\n'.join(accesos) + '\n')
                    anterior = destino.read_bytes() if destino.is_file() else None
                    temporal.replace(destino)
                    temporal = None
                    publicado = True
                return True
            except Exception:
                if publicado:
                    if anterior is None:
                        destino.unlink(missing_ok=True)
                    else:
                        destino.write_bytes(anterior)
                raise
            finally:
                connection.exec_driver_sql('SELECT RELEASE_LOCK(%s)', (lock,))
                connection.commit()
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
