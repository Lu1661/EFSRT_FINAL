"""Verificacion de permisos, presentacion y cierre de avisos con MySQL aislado."""
import json
import os
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import func, select
from werkzeug.serving import make_server

from libreria.datos.modelos import Cliente, Producto, Proveedor, Venta
from libreria.negocio.demostracion import PRODUCTOS
from libreria.negocio.servicios import registrar_venta
from test_mysql import login, token_csrf
from test_navegador import entrar


ADMINISTRACION = (
    '/administrador', '/administrador/productos/1', '/administrador/importar',
    '/administrador/plantilla.csv', '/administrador/ajuste', '/administrador/alertas',
    '/administrador/alertas?exportar=1', '/administrador/proveedores',
    '/administrador/usuarios', '/administrador/usuarios/1',
    '/administrador/reportes', '/administrador/reportes?exportar=1',
)


@pytest.mark.parametrize('usuario', [None, 'admin', 'vendedor'], ids=['publico', 'administrador', 'vendedor'])
def test_matriz_de_permisos_en_rutas_y_operaciones(app, usuario):
    client = app.test_client()
    if usuario:
        assert login(client, usuario).status_code == 200
    for path in ADMINISTRACION:
        expected = 302 if usuario is None else 200 if usuario == 'admin' else 403
        response = client.get(path)
        assert response.status_code == expected, (usuario, path, response.status_code)
    for path in ('/clientes', '/ventas'):
        assert client.get(path).status_code == (200 if usuario else 302), (usuario, path)
    assert client.get('/vendedor').status_code == (302 if usuario is None else 200 if usuario == 'vendedor' else 403)
    assert client.get('/api/personal/productos').status_code == (401 if usuario is None else 200 if usuario == 'vendedor' else 403)
    assert client.get('/Catalogo').status_code == 200
    public = client.get('/api/catalogo/productos').json
    assert public['productos'] and all('stock' not in row and 'id' not in row for row in public['productos'])
    if usuario != 'admin':
        csrf = token_csrf(client, '/vendedor' if usuario else '/login')
        for path in ('/administrador', '/administrador/usuarios', '/administrador/ajuste', '/administrador/proveedores'):
            response = client.post(path, data={'csrf_token': csrf})
            assert response.status_code == (403 if usuario else 302), (usuario, path, response.status_code)


@pytest.fixture
def revision_browser(app):
    server = make_server('127.0.0.1', 0, app, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with sync_playwright() as tool:
            browser = tool.chromium.launch(channel=os.environ.get('LIBRERIA_QA_NAVEGADOR', 'chrome'))
            try:
                yield browser, f'http://127.0.0.1:{server.server_port}'
            finally:
                browser.close()
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def botones_legibles(page):
    bad = page.locator('button, a.btn, a.header-link, a.login-catalog, .pill, .actions-cell a').evaluate_all('''nodes => nodes.filter(node => node.getClientRects().length).flatMap(node => {
      const style = getComputedStyle(node);
      const rgb = style.backgroundColor.match(/[\\d.]+/g)?.map(Number) || [];
      const linear = rgb.slice(0, 3).map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
      const luminance = .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2];
      const contrast = 1.05 / (luminance + .05);
      const opaque = rgb.length === 3 || rgb[3] === 1;
      return style.color === 'rgb(255, 255, 255)' && opaque && contrast >= 4.5
        ? [] : [{text: node.textContent.trim(), color: style.color, background: style.backgroundColor, contrast}];
    })''')
    assert not bad, (page.url, bad)


def test_todas_las_pantallas_responsive_y_botones_con_fondo(app, revision_browser):
    with app.extensions['db_sessions'].begin() as db:
        db.add(Cliente(id=1, nombre='Cliente de prueba', tipo='Mayorista', telefono='999999999'))
        db.add(Proveedor(id=1, nombre='Proveedor de prueba', contacto='Contacto de prueba'))
        for codigo, nombre, categoria, precio, stock, minimo, temporada in PRODUCTOS:
            db.add(Producto(codigo=codigo, nombre=nombre, categoria=categoria, precio=precio,
                            stock=stock, stock_minimo=minimo, temporada_escolar=temporada))
        db.flush()
        sale, _ = registrar_venta(db, [{'id': 1, 'cantidad': 1}], 1, 2)
        sale_id = sale.id
    browser, origin = revision_browser
    admin, seller, public = (browser.new_page(reduced_motion='reduce') for _ in range(3))
    errors, failed, checks = [], [], []
    for page in (admin, seller, public):
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: failed.append((response.status, response.url)) if response.status >= 500 else None)
    entrar(admin, origin, 'admin')
    entrar(seller, origin, 'vendedor')
    routes = [
        (public, '/login', 'login'), (public, '/Catalogo', 'catalogo'),
        (admin, '/administrador', 'inventario'), (admin, '/administrador/productos/1#form-producto', 'editar-producto'),
        (admin, '/administrador/ajuste', 'ajuste'), (admin, '/administrador/alertas', 'alertas'),
        (admin, '/administrador/usuarios', 'usuarios'), (admin, '/administrador/usuarios/2#form-usuario', 'editar-usuario'),
        (admin, '/administrador/proveedores', 'proveedores'), (admin, '/administrador/proveedores/1#form-proveedor', 'editar-proveedor'),
        (admin, '/administrador/importar', 'importar'), (admin, '/administrador/reportes', 'reportes'),
        (admin, '/ventas', 'historial'), (admin, '/clientes', 'clientes'),
        (admin, '/clientes/1', 'ficha-cliente'), (admin, f'/ventas/{sale_id}', 'detalle-venta'),
        (seller, '/vendedor', 'venta'), (seller, '/clientes', 'clientes-vendedor'),
    ]
    capture_dir = Path(os.environ['LIBRERIA_QA_CAPTURAS']) if os.environ.get('LIBRERIA_QA_CAPTURAS') else None
    if capture_dir:
        capture_dir.mkdir(parents=True, exist_ok=True)
    for width in (1440, 768, 390, 320):
        for page, path, label in routes:
            page.set_viewport_size({'width': width, 'height': 900 if width > 690 else 844})
            assert page.goto(origin + path).ok, path
            expect(page.locator('h1')).to_be_visible()
            if path == '/Catalogo':
                expect(page.get_by_role('heading', name='Matemática del colegio')).to_be_visible()
            assert page.evaluate('() => document.documentElement.scrollWidth <= window.innerWidth'), (width, path)
            botones_legibles(page)
            if path == '/login':
                background = page.locator('body').evaluate('el => ({image: getComputedStyle(el).backgroundImage, opacity: getComputedStyle(el).opacity, filter: getComputedStyle(el).filter})')
                assert 'libreria-login.jpg' in background['image']
                assert background['opacity'] == '1' and background['filter'] == 'none'
                assert page.request.get(origin + '/static/img/libreria-login.jpg').ok
            if path == '/administrador/reportes':
                expect(page.locator('canvas')).to_be_visible()
                assert page.evaluate("() => !!window.Chart?.getChart(document.querySelector('canvas'))")
            if width in (1440, 390) and capture_dir:
                page.evaluate('() => document.fonts.ready')
                if label.startswith('editar-'):
                    page.evaluate("() => window.scrollTo({top: 0, behavior: 'instant'})")
                page.screenshot(path=capture_dir / f'{label}-{width}.png', full_page=label.startswith('editar-'), animations='disabled')
            checks.append({'ancho': width, 'ruta': path, 'estado': 'OK'})
    assert not errors, errors
    assert not failed, failed
    if capture_dir:
        (capture_dir / 'pantallas-verificadas.json').write_text(json.dumps(checks, indent=2), encoding='utf-8')
    print(f'{len(checks)} comprobaciones de pantalla: 18 vistas en 1440, 768, 390 y 320 px; sin desbordamiento ni errores JS.')


def test_cerrar_avisos_y_confirmacion_sin_registrar_venta(app, revision_browser):
    browser, origin = revision_browser
    page = browser.new_page(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    entrar(page, origin, 'vendedor')
    page.get_by_label('Producto', exact=True).fill('L-TEST')
    page.get_by_role('button', name='Matemática del colegio', exact=False).click()
    page.get_by_label('Cantidad', exact=True).fill('99')
    page.get_by_role('button', name='Agregar', exact=True).click()
    message = page.locator('[data-error]')
    expect(message).to_contain_text('Stock insuficiente')
    message.get_by_role('button', name='Cerrar mensaje').click()
    expect(message).to_be_hidden()
    page.get_by_role('button', name='Agregar', exact=True).click()
    expect(message).to_be_visible()
    page.get_by_label('Cantidad', exact=True).fill('1')
    page.get_by_role('button', name='Agregar', exact=True).click()
    expect(message).to_be_hidden()
    page.get_by_role('button', name='Confirmar venta', exact=True).click()
    close = page.locator('.swal2-close')
    expect(close).to_be_visible()
    expect(page.locator('.swal2-popup')).to_have_css('opacity', '1')
    botones_legibles(page)
    if folder := os.environ.get('LIBRERIA_QA_CAPTURAS'):
        page.screenshot(path=Path(folder) / 'confirmacion-con-cierre-390.png', animations='disabled')
    close.click()
    expect(page.locator('.swal2-popup')).to_be_hidden()
    with app.extensions['db_sessions']() as db:
        assert db.scalar(select(func.count(Venta.id))) == 0
        assert db.get(Producto, 1).stock == 6
    page.get_by_role('button', name='Quitar Matemática del colegio').click()
    expect(page.get_by_role('button', name='Confirmar venta', exact=True)).to_be_disabled()
    page.goto(origin + '/clientes')
    page.get_by_label('Nombre', exact=True).fill('Cliente para cerrar aviso')
    page.get_by_label('Teléfono / WhatsApp', exact=True).fill('telefono-invalido')
    page.get_by_role('button', name='Guardar cliente').click()
    error = page.locator('#nuevo-cliente .message.danger')
    expect(error).to_be_visible()
    error.get_by_role('button', name='Cerrar mensaje').click()
    expect(error).to_be_hidden()
    page.get_by_label('Teléfono / WhatsApp', exact=True).fill('999999999')
    page.get_by_role('button', name='Guardar cliente').click()
    success = page.locator('.message.success')
    expect(success).to_contain_text('Cliente registrado')
    success.get_by_role('button', name='Cerrar mensaje').click()
    expect(success).to_be_hidden()
    assert not errors, errors
