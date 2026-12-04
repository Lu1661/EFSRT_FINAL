import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash

from libreria.datos.inicializacion import CARPETA, cargar_datos_iniciales
from libreria.datos.modelos import Base, Producto, Usuario


@pytest.fixture
def vacio(mysql_engine):
    with mysql_engine.begin() as cn:
        for table in reversed(Base.metadata.sorted_tables):
            cn.execute(delete(table))
    return mysql_engine


def huellas(engine, *, sin_claves=False):
    out = {}
    with engine.connect() as cn:
        for name, table in Base.metadata.tables.items():
            rows = [dict(row) for row in cn.execute(select(table)).mappings()]
            if name == 'usuario' and sin_claves:
                for row in rows:
                    row['password_hash'] = 'GENERAR_CREDENCIAL_LOCAL'
            values = sorted(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str) for row in rows)
            out[name] = hashlib.sha256('\n'.join(values).encode()).hexdigest()
    return out


@pytest.mark.parametrize('crlf', [False, True])
def test_copia_completa_claves_locales_y_segundo_arranque(vacio, tmp_path, crlf):
    source = CARPETA / 'datos_iniciales.sql'
    manifest = json.loads(source.with_suffix('.json').read_text(encoding='utf-8'))
    if crlf:
        copy = tmp_path / 'copia.sql'
        copy.write_bytes(source.read_bytes().replace(b'\n', b'\r\n'))
        copy.with_suffix('.json').write_text(json.dumps(manifest), encoding='utf-8')
        source = copy
    folder = tmp_path / 'instance'
    assert cargar_datos_iniciales(vacio, folder=folder, source=source) is True
    assert huellas(vacio, sin_claves=True) == manifest['contenido_sha256']
    with vacio.connect() as cn:
        for name, table in Base.metadata.tables.items():
            assert cn.scalar(select(func.count()).select_from(table)) == manifest['filas'][name]
        accounts = re.findall(r'^(Administrador|Vendedor):\s*(\S+)\s*\|\s*(\S+)',
                              (folder / 'acceso_demo.txt').read_text(), re.M)
        assert {rol for rol, _, _ in accounts} == {'Administrador', 'Vendedor'}
        for rol, usuario, clave in accounts:
            row = cn.execute(select(Usuario.__table__).where(Usuario.usuario == usuario)).mappings().one()
            assert row['activo'] and row['rol'] == rol
            assert check_password_hash(row['password_hash'], clave)
    before = huellas(vacio)
    claves = (folder / 'acceso_demo.txt').read_bytes()
    assert cargar_datos_iniciales(vacio, folder=folder, source=source) is False
    assert huellas(vacio) == before
    assert (folder / 'acceso_demo.txt').read_bytes() == claves


def test_base_habitual_no_se_modifica_ni_cambia_accesos(app, tmp_path):
    engine = app.extensions['engine']
    folder = tmp_path / 'instance'
    folder.mkdir()
    acceso = folder / 'acceso_demo.txt'
    acceso.write_text('Accesos anteriores', encoding='utf-8')
    before = huellas(engine)
    assert cargar_datos_iniciales(engine, folder=folder) is False
    assert huellas(engine) == before
    assert acceso.read_text() == 'Accesos anteriores'


def test_base_parcial_sin_usuarios_tambien_se_conserva(vacio, tmp_path):
    with vacio.begin() as cn:
        cn.execute(Producto.__table__.insert().values(codigo='EXISTENTE', nombre='No reemplazar',
                   categoria='Libros', precio='1.00', stock=7, stock_minimo=5, temporada_escolar=False))
    before = huellas(vacio)
    assert cargar_datos_iniciales(vacio, folder=tmp_path) is False
    assert huellas(vacio) == before
    assert not (tmp_path / 'acceso_demo.txt').exists()


def test_copia_corrupta_se_rechaza_sin_datos_parciales(vacio, tmp_path):
    source = tmp_path / 'copia.sql'
    source.write_text((CARPETA / 'datos_iniciales.sql').read_text() + '\n-- alterada\n', encoding='utf-8')
    source.with_suffix('.json').write_bytes((CARPETA / 'datos_iniciales.json').read_bytes())
    before = huellas(vacio)
    with pytest.raises(ValueError, match='incompleta'):
        cargar_datos_iniciales(vacio, folder=tmp_path, source=source)
    assert huellas(vacio) == before
    assert not (tmp_path / 'acceso_demo.txt').exists()


def test_fallo_de_insercion_revierte_toda_la_copia(vacio, tmp_path):
    source = tmp_path / 'copia.sql'
    contenido = (CARPETA / 'datos_iniciales.sql').read_text() + (
        'INSERT INTO `detalle_venta` (`id`,`venta_id`,`producto_id`,`cantidad`,`precio_unitario`,`subtotal`) '
        'VALUES (2147483646,2147483646,2147483646,1,1,1);\n')
    source.write_text(contenido, encoding='utf-8')
    manifest = json.loads((CARPETA / 'datos_iniciales.json').read_text())
    manifest['sha256'] = hashlib.sha256(contenido.encode()).hexdigest()
    source.with_suffix('.json').write_text(json.dumps(manifest), encoding='utf-8')
    before = huellas(vacio)
    with pytest.raises(IntegrityError):
        cargar_datos_iniciales(vacio, folder=tmp_path, source=source)
    assert huellas(vacio) == before
    assert not (tmp_path / 'acceso_demo.txt').exists()


def test_fallo_al_guardar_claves_no_deja_datos_inaccesibles(vacio, tmp_path):
    folder = tmp_path / 'no_es_carpeta'
    folder.write_text('Archivo previo', encoding='utf-8')
    before = huellas(vacio)
    with pytest.raises(FileExistsError):
        cargar_datos_iniciales(vacio, folder=folder)
    assert huellas(vacio) == before
    assert folder.read_text() == 'Archivo previo'


def test_dos_arranques_simultaneos_cargan_una_sola_copia(vacio, tmp_path):
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: cargar_datos_iniciales(vacio, folder=tmp_path), range(2)))
    assert sorted(results) == [False, True]
    manifest = json.loads((CARPETA / 'datos_iniciales.json').read_text())
    assert huellas(vacio, sin_claves=True) == manifest['contenido_sha256']
