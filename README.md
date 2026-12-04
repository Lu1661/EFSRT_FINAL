# Librería Popular

Sistema académico de inventario y ventas de mostrador, con catálogo público. Desarrollado con Flask, MySQL y tres capas: vista, negocio y datos.

## Arrancar en Windows

Necesitas **Python 3.13**, **MySQL 8 en ejecución** y conexión a Internet para descargar las dependencias del primer arranque.

1. Descarga y descomprime el proyecto, o clona este repositorio.
2. Dentro de la carpeta del proyecto crea la carpeta `credenciales` y el archivo `credenciales_mysql.txt`. Escribe tus datos de **MySQL local**, sustituyendo usuario y contraseña:

```text
database: libreria_popular_evaluacion
usuario: TU_USUARIO_MYSQL
password: TU_CONTRASEÑA_MYSQL
host: 127.0.0.1
puerto: 3306
```

Tu usuario MySQL debe poder crear esa base y sus tablas. Utiliza una base nueva y exclusiva para este proyecto.

3. Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

Mantén esa terminal abierta. El script crea el entorno Python, instala dependencias, prepara las ocho tablas y, **si todas están vacías**, carga automáticamente la copia de datos incluida. No necesitas importar el SQL manualmente.

4. Abre los enlaces:

- **Catálogo:** http://127.0.0.1:5062/Catalogo
- **Programa:** http://127.0.0.1:5062/login

5. Consulta los usuarios y sus **contraseñas locales** en `instance/acceso_demo.txt`, generado durante la primera carga. Cada línea tiene `Rol: usuario | contraseña`. El Administrador gestiona la tienda; el Vendedor registra ventas.

Para los siguientes arranques ejecuta el mismo comando. **Los datos existentes se conservan:** no se reemplazan ni duplican. Si el puerto está ocupado, puedes añadir `-Puerto 5063` al comando y usar ese puerto en los enlaces.

## Datos incluidos

La carpeta `libreria/datos/` contiene:

- `modelo_libreria_popular.sql`: estructura de las ocho tablas.
- `datos_iniciales.sql`: copia de los datos de la aplicación publicada, tomada el **3 de diciembre de 2026**.
- `datos_iniciales.json`: fecha, cantidades y comprobación de integridad de la copia.

Incluye productos, clientes, proveedores y sus asociaciones, usuarios, ventas, detalles y movimientos de stock. Se conservan sus identificadores, relaciones y valores de negocio. **Las contraseñas de la nube no se incluyen:** se generan claves nuevas únicamente en la instalación local.

La copia es del momento de la exportación; no se sincroniza después con la nube. La instalación usa tu MySQL y no necesita credenciales ni acceso al servidor publicado. Si alguna tabla ya contiene registros, la carga inicial se omite por completo para conservarlos; no se mezclan bases.

## Ver la versión publicada

- [Catálogo](https://libreriapopular.zenpag.com/Catalogo)
- [Ingreso del personal](https://libreriapopular.zenpag.com/login)

Las cuentas generadas en tu instalación local corresponden a tu copia, no a la versión publicada.

## Pruebas y código

Con el programa ya instalado, abre otra PowerShell en la carpeta del proyecto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_reglas.py
```

Las pruebas de integración requieren **otro MySQL de pruebas**, con `LIBRERIA_QA_PORT` y, si corresponde, `LIBRERIA_QA_PASSWORD`. No ejecutar la suite de integración sobre la base habitual. Las de navegador utilizan Chrome o Edge (`LIBRERIA_QA_NAVEGADOR=msedge`).

- `libreria/vista/`: pantallas, rutas y recursos visuales.
- `libreria/negocio/`: reglas y validaciones.
- `libreria/datos/`: modelo, consultas y carga inicial.
- `tests/`: pruebas; `tests/postman/`: capturas de Postman.
- `TRAZABILIDAD.md`: relación de requisitos con el programa.

El catálogo se actualiza aproximadamente cada cuatro segundos mientras está visible. No incluye pasarela de pagos ni facturación electrónica. Credenciales de conexión, claves de sesión y archivos privados de despliegue están excluidos de Git.
