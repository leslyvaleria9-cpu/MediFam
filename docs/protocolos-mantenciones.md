Protocolo de Mantenciones de Software: Plataforma MediFam
Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica
Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42)
Docente Evaluador: Patricio Araya Castro
Estudiante: Lesly Morales


1. Introducción y Estrategia de Mantención
El presente documento define la política y el protocolo operativo de mantenimiento continuo para la plataforma MediFam. El objetivo es garantizar la alta disponibilidad del servidor, la integridad transaccional de los datos de salud almacenados en PostgreSQL, la seguridad ante accesos no autorizados y la optimización constante de la interfaz móvil adaptada.

La estrategia se alinea con los estándares de ingeniería de software para asegurar que el sistema se mantenga operativo, seguro y actualizado ante la evolución de requerimientos técnicos o normativos.

2. Clasificación de los Cuatro Tipos de Mantenimiento
2.1. Mantenimiento Correctivo
Orientado a la resolución inmediata de fallas, errores en tiempo de ejecución o interrupciones imprevistas del servicio.

Ejemplos de Aplicación:
Corrección de errores de conexión con PostgreSQL debido a caídas del servicio o fallas de credenciales.
Solución a fallas de renderizado en navegadores móviles específicos.
Corrección de excepciones HTTP 500 al subir archivos PDF pesados en el módulo Docs.
2.2. Mantenimiento Preventivo
Acciones planificadas periódicamente para prevenir la aparición de fallas, optimizar el rendimiento y resguardar la información.

Ejemplos de Aplicación:
Ejecución de tareas de optimización de la base de datos PostgreSQL (VACUUM FULL y REINDEX).
Generación de respaldos (backups) automatizados diarios de la base de datos medifam_db.
Depuración periódica de archivos de registro (logs) y caché temporal del servidor Django.
2.3. Mantenimiento Adaptativo
Modificaciones necesarias para ajustar el sistema a cambios en el entorno operativo, tecnológico o regulatorio.

Ejemplos de Aplicación:
Actualización de librerías en requirements.txt ante nuevas versiones de Python o Django.
Adecuación del sistema ante modificaciones en la Ley 19.628 de Protección de Datos Personales en Chile.
Compatibilidad con nuevas versiones de sistemas operativos móviles (Android / iOS).
2.4. Mantenimiento Perfectivo
Incorporación de mejoras de usabilidad, rendimiento y nuevas características solicitadas por los usuarios.

Ejemplos de Aplicación:
Reducción del tiempo de carga de las imágenes de insumos mediante compresión automática en servidor.
Optimización del contraste y tamaño de fuente en componentes de la interfaz Senior-Friendly.
Implementación de nuevos reportes visuales de adherencia mensual para el grupo familiar.
3. Matriz Comparativa de Protocolos de Mantención
Tipo de Mantención	Frecuencia de Ejecución	Responsable Asignado	Indicador de Éxito (KPI)
Correctiva	Reactiva (Atención en < 2 horas ante fallas críticas).	Equipo de Soporte / Desarrollador Backend.	Tiempo medio de reparación (MTTR) < 4 horas.
Preventiva	Semanal / Mensual.	Administrador de Base de Datos / SysAdmin.	100% de backups válidos y latencia SQL < 50ms.
Adaptativa	Trimestral / Semestral.	Arquitecto de Software.	Zero vulnerabilidades conocidas en dependencias.
Perfectiva	Por ciclo de Sprint o versión menor.	Diseñador UX / Desarrollador Frontend.	Incremento en la tasa de satisfacción de usuarios.
4. Mantenimiento en Base de Datos PostgreSQL
Para asegurar el rendimiento y la integridad relacional de medifam_db, se han definido procedimientos almacenados PL/pgSQL específicos para la mantención de tablas e inventario:

-- 1. Rutina de mantenimiento preventivo: Reindexación y limpieza de espacio en tablas de inventario
CREATE OR REPLACE PROCEDURE realizar_mantenimiento_preventivo_db()
LANGUAGE plpgsql
AS $$
BEGIN
    -- Limpieza de registros huérfanos o temporales
    DELETE FROM tomas_registrotoma
    WHERE estado = 'CANCELADA' AND hora_programada < NOW() - INTERVAL '90 days';

    RAISE NOTICE 'Mantenimiento preventivo de tablas completado exitosamente.';
END;
$$;
5. Protocolo de Gestión de Incidentes
Detección y Registro: El error es detectado por alertas del servidor o reportado por un usuario del hogar.
Clasificación de Severidad:
Alta (Bloqueante): Caída total del servidor o imposibilidad de confirmar tomas.
Media: Falla al subir documentos en Docs o lentitud en reportes.
Baja: Detalles estéticos menores en la interfaz.
Resolución y Despliegue: Aplicación del parche en entorno de prueba, ejecución de tests de regresión y despliegue a producción.