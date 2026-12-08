Manual de Instalación y Despliegue (Local y Nube): Sistema MediFam
Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica
Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42)
Docente Evaluador: Patricio Araya Castro
Estudiante: Lesly Morales


1. Requisitos del Sistema
Para la correcta ejecución e instalación de la plataforma MediFam, el entorno de desarrollo y despliegue debe cumplir con los siguientes requerimientos mínimos:

1.1. Requisitos de Hardware
Procesador (CPU): Intel Core i3 / AMD Ryzen 3 o superior (1.8 GHz+).
Memoria RAM: 4 GB mínimo (8 GB recomendado).
Almacenamiento: 2 GB de espacio disponible en disco duro o SSD.
Red: Conexión a Internet para despliegue en la nube y adaptador Wi-Fi para pruebas locales.
1.2. Requisitos de Software y Servicios Cloud
Sistema Operativo: Windows 10/11, macOS o Linux.
Lenguaje de Programación: Python 3.10 o superior (Python 3.12 recomendado).
Motor de Base de Datos: PostgreSQL 14 o superior (Local o PostgreSQL Cloud Administrado).
Herramientas: Git, pgAdmin 4 y navegador web moderno (Chrome, Safari, Firefox, Edge).
Plataforma de Despliegue Nube: Cuenta en Render, Railway, Vercel o PythonAnywhere.
2. Paso 1: Clonar el Repositorio e Inicializar Git
Abre la consola de comandos en la ubicación deseada y ejecutar

# Inicializar repositorio Git si no está configurado
git init
3. Paso 2: Crear y Activar el Entorno Virtual (venv)
Es fundamental aislar las dependencias del proyecto.

En Windows (CMD / PowerShell):
python -m venv venv
venv\Scripts\activate
En Linux / macOS:
python3 -m venv venv
source venv/bin/activate
4. Paso 3: Instalar Dependencias del Proyecto
Con el entorno virtual activo (venv), instala las librerías necesarias para ejecución local y servidor de producción:

pip install -r requirements.txt
Principales dependencias incluidas:
Django 5.x: Framework principal MVT/REST.
psycopg2-binary: Driver de conexión a PostgreSQL.
python-dotenv: Lectura de variables de entorno.
gunicorn: Servidor HTTP WSGI para producción en la nube.
dj-database-url: Parseador de URL de conexión a bases de datos PostgreSQL Cloud.
5. Paso 4: Configurar Variables de Entorno (.env)
Crea un archivo llamado .env en la raíz de la carpeta del proyecto.

Contenido de ejemplo para .env:
DEBUG=True
SECRET_KEY=clave_secreta_django
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,.onrender.com,.railway.app
DB_NAME=medifam_db
DB_USER=postgres
DB_PASSWORD=contraseña_postgres
DB_HOST=localhost
DB_PORT=5432
6. Paso 5: Configuración de la Base de Datos PostgreSQL (Local)
Abre pgAdmin 4 (o la consola psql).
Conéctate a tu servidor local de PostgreSQL.
Crea la base de datos relacional con el nombre: medifam_db.
7. Paso 6: Migraciones de Django y Procedimientos SQL
7.1. Ejecutar Migraciones
En la terminal con el entorno virtual activo, ejecuta:

python manage.py makemigrations
python manage.py migrate
7.2. Cargar Procedimientos Almacenados PL/pgSQL
Abre pgAdmin 4 sobre la base de datos medifam_db y ejecuta el script en db/procedimientos.sql:

-- 1. Procedimiento almacenado para DESCONTAR STOCK
CREATE OR REPLACE PROCEDURE descontar_stock_medicamento(
    p_medicamento_id INT,
    p_cantidad INT DEFAULT 1
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE medicamentos_medicamento
    SET stock_actual = GREATEST(0, stock_actual - p_cantidad)
    WHERE id = p_medicamento_id;
END;
$$;

-- 2. Función almacenada para EXTRAER HISTORIAL DE TOMAS POR HOGAR
CREATE OR REPLACE FUNCTION obtener_historial_tomas_hogar(p_hogar_id INT)
RETURNS TABLE (
    id INT,
    paciente VARCHAR,
    medicamento VARCHAR,
    momento VARCHAR,
    hora_programada TIMESTAMP WITH TIME ZONE,
    estado VARCHAR
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        t.id,
        p.nombre_completo AS paciente,
        m.nombre_comercial AS medicamento,
        t.momento,
        t.hora_programada,
        t.estado
    FROM tomas_registrotoma t
    INNER JOIN usuarios_perfilsalud p ON t.perfil_salud_id = p.id
    INNER JOIN medicamentos_medicamento m ON t.medicamento_id = m.id
    WHERE p.hogar_id = p_hogar_id
    ORDER BY t.hora_programada DESC;
END;
$$;
8. Paso 7: Despliegue Local en Red Wi-Fi (Pruebas Móviles)
Permite el puerto 8000 en el Firewall de tu computador.
Obtén la dirección IPv4 local mediante el comando ipconfig (ejemplo: 192.168.1.15).
Inicia el servidor escuchando en la red local:
python manage.py runserver 0.0.0.0:8000
Accede desde el celular conectado a la red Wi-Fi ingresando a http://IP_DE_TU_PC:8000.
9. Paso 8: Despliegue en la Nube (Paso 04 - Evaluación Sumativa 4)
Para cumplir con el Paso 04 de la Evaluación Sumativa 4 (Despliegue en la Nube) y obtener una URL pública funcional para entregar en el aula virtual de INACAP, sigue estos pasos utilizando Render o Railway:

9.1. Crear la Base de Datos PostgreSQL en la Nube
Inicia sesión en la plataforma de despliegue en la nube (Render / Railway).
Crea una nueva base de datos PostgreSQL Administrada (ejemplo: medifam-db-cloud).
Copia la URL de conexión interna y externa (Database URL).
9.2. Subir el Código a GitHub
Asegúrate de tener el archivo .gitignore configurado para ignorar .env y venv/.
Sube los cambios a tu repositorio público de GitHub:
git add .
git commit -m "Preparando despliegue cloud para ES4"
git push origin main
9.3. Crear el Servicio Web en la Nube (Web Service)
En el panel de la plataforma cloud, crea un nuevo Web Service conectado a tu repositorio de GitHub.
Configura los parámetros del servicio:
Environment / Runtime: Python 3.12.
Build Command: pip install -r requirements.txt && python manage.py migrate
Start Command: gunicorn medifam_core.wsgi:application
Configura las Variables de Entorno en el panel de la plataforma:
SECRET_KEY: Tu clave secreta de Django.
DEBUG: False (o True para etapa de evaluación).
ALLOWED_HOSTS: * o la dirección asignada por la plataforma.
DATABASE_URL: La URL de la base de datos PostgreSQL creada en el paso 9.1.
9.4. Cargar Procedimientos Almacenados en PostgreSQL Cloud
Conéctate desde pgAdmin 4 en tu PC a la base de datos de la nube utilizando la URL de la base de datos externa.
Ejecuta el archivo db/procedimientos.sql para crear los procedimientos descontar_stock_medicamento y obtener_historial_tomas_hogar en el servidor cloud.
9.5. Verificación de la URL Pública
Abre tu navegador e ingresa a la dirección asignada por la plataforma cloud.
Verifica el inicio de sesión, registro de tomas y funcionamiento general en modo de incógnito.
Copia esta URL pública para anotarla en tu README.md y en el formulario de entrega del ambiente de aprendizaje.
🛠️ Diagnóstico y Solución de Errores Comunes
Síntoma / Error	Causa Probable	Solución Técnica
fatal: not a git repository	La carpeta no se ha inicializado en Git.	Ejecuta git init antes de agregar .gitignore.
ERR_CONNECTION_TIMED_OUT	Firewall local bloqueando el puerto o IP errónea.	Permite el puerto 8000 en el firewall del sistema y verifica la IP local.
Invalid HTTP_HOST header	El dominio cloud no está en ALLOWED_HOSTS.	Agrega .onrender.com o * a ALLOWED_HOSTS en settings.py o .env.
relation does not exist	No se han ejecutado las migraciones en la base de datos cloud.	Ejecuta python manage.py migrate en el Build Command o consola de la nube.
