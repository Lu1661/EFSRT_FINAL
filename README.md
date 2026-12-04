# Librería Popular

Aplicación para consultar productos, administrar el inventario y registrar ventas de una librería. Puedes probarla desde el navegador o instalarla en tu computadora.

## Opción 1: probar desde el navegador

No necesitas instalar el proyecto para utilizar esta opción:

- **Catálogo:** https://libreriapopular.zenpag.com/Catalogo
- **Programa:** https://libreriapopular.zenpag.com/login

Utiliza estos accesos en los enlaces anteriores:

| Rol | Usuario | Contraseña |
|---|---|---|
| Administrador | admin_demo | 6ZJwE4mS0KzyrolQxUs |
| Vendedor | vendedor_demo | o1lTBSwhmHQQAyzdxZU |

**Las ventas se registran únicamente con el usuario Vendedor (`vendedor_demo`).** El Administrador permite gestionar productos, stock, proveedores, usuarios y reportes; ambos roles pueden consultar clientes e historial de ventas.

## Opción 2: descargar y ejecutar en Windows

### 1. Requisitos

- Python 3.13 instalado y disponible mediante el comando `python`.
- MySQL 8 instalado y en ejecución.
- Conexión a Internet para instalar las dependencias del primer arranque.

Descarga el repositorio como ZIP y descomprímelo, o clónalo con Git.

### 2. Configurar MySQL

Dentro de la carpeta del proyecto crea la carpeta `credenciales` y, dentro de ella, el archivo `credenciales_mysql.txt` con este contenido:

```text
database: libreria_popular_evaluacion
usuario: TU_USUARIO_MYSQL
password: TU_CONTRASEÑA_MYSQL
host: 127.0.0.1
puerto: 3306
```

Sustituye el usuario y la contraseña por los de tu MySQL. Utiliza una base nueva; el usuario indicado debe tener permisos para crearla y crear sus tablas.

### 3. Arrancar y cargar los datos

Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

El comando instala las dependencias, crea la estructura e importa automáticamente los datos incluidos si la base está vacía. Mantén esa terminal abierta mientras utilizas el programa.

**El proyecto incluye una BBDD para probarlo con datos:**

- [Estructura de las ocho tablas](libreria/datos/modelo_libreria_popular.sql).
- [Datos iniciales para importar](libreria/datos/datos_iniciales.sql).

La carga automática incluye productos, clientes, proveedores, usuarios, ventas, detalles de venta y movimientos de stock. No necesitas importar los archivos manualmente. Si la base ya contiene registros, se conservan y no se repite la carga.

### 4. Abrir el programa e iniciar sesión

- **Catálogo local:** http://127.0.0.1:5062/Catalogo
- **Programa local:** http://127.0.0.1:5062/login

Los accesos de tu instalación se generan al cargar los datos. Ábrelos en `instance/acceso_demo.txt`; cada línea muestra `Rol: usuario | contraseña`. Utiliza esas contraseñas para entrar en local. La tabla de accesos de la opción 1 corresponde a la versión disponible por Internet.

**Para registrar una venta, inicia sesión con el rol Vendedor.**

Para volver a utilizar el programa, ejecuta el mismo comando de arranque. Si el puerto 5062 está ocupado, añade `-Puerto 5063` al comando y abre los enlaces locales con ese puerto.

## Pruebas automatizadas

Con la instalación terminada, abre otra PowerShell en la carpeta del proyecto y ejecuta:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_reglas.py
```

La carpeta `tests/` contiene las pruebas y `tests/postman/` las capturas de Postman. El archivo [TRAZABILIDAD.md](TRAZABILIDAD.md) relaciona los requisitos con las funciones del programa.
