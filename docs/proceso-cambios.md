Protocolo de Gestión de Solicitudes de Cambio (Change Management): MediFam
Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica
Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42)
Docente Evaluador: Patricio Araya Castro
Estudiante: Lesly Morales


1. Propósito y Alcance del Proceso de Cambios
El presente protocolo establece el procedimiento formal para solicitar, evaluar, aprobar e implementar cualquier modificación, mejora o nueva funcionalidad en la plataforma MediFam posterior a su entrega inicial.

El objetivo es prevenir modificaciones descontroladas en el código fuente o en la estructura de la base de datos, garantizando que todo cambio mantenga la estabilidad del sistema, el cumplimiento de los estándares de seguridad y la trazabilidad del proyecto.

2. Flujo de Trabajo para Solicitudes de Cambio (Change Request Workflow)
┌────────────────┐      ┌────────────────┐      ┌────────────────┐      ┌────────────────┐
│ 1. Solicitud   │ ───► │ 2. Evaluación  │ ───► │ 3. Decisión    │ ───► │ 4. Desarrollo  │
│ (Formulario CR)│      │ de Impacto     │      │ (Aprobado/Rech)│      │ y Pruebas QA   │
└────────────────┘      └────────────────┘      └────────────────┘      └────────────────┘
Recepción de la Solicitud: El cliente o usuario completa la plantilla de Solicitud de Cambio (Change Request - CR) detallando la necesidad.
Análisis de Impacto Técnico y Operativo: El equipo de desarrollo evalúa el impacto en la arquitectura de software, la base de datos PostgreSQL, la seguridad y el tiempo estimado de implementación.
Revisión y Decisión del Comité (CCB): Se aprueba, rechaza o pospone la solicitud justificando la decisión.
Implementación y Despliegue: Se desarrolla el cambio en una rama secundaria de Git (feature/nombre-cambio), se ejecutan las pruebas de integración en /tests/ y se fusiona al código principal tras aprobación.
3. Criterios de Evaluación del Impacto
Nivel de Impacto	Descripción del Cambio	Criterios de Evaluación	Tiempo Estimado
Menor (Bajo)	Ajustes estéticos en la interfaz, corrección de textos o reordenamiento de botones.	No altera tablas de base de datos ni lógica de negocio crítica.	1 a 2 días.
Moderado (Medio)	Incorporación de un nuevo reporte, nuevos filtros en el Botiquín o ajuste en permisos.	Requiere modificaciones secundarias en vistas Django y consultas SQL.	3 a 5 días.
Mayor (Alto)	Alteración del modelo relacional, integración con nuevos servicios o cambio en la arquitectura.	Requiere migraciones en PostgreSQL, actualización de seguridad y batería completa de pruebas.	1 a 2 semanas.
4. Plantilla Oficial de Solicitud de Cambio (Change Request Form)
================================================================================
                    FORMULARIO DE SOLICITUD DE CAMBIO (CR)
================================================================================
Código de Solicitud: CR-MEDIFAM-2026-001
Fecha de Solicitud: DD / MM / AAAA
Solicitado por: [Nombre del Cliente / Usuario del Hogar]
Rol del Solicitante: [Administrador / Cuidador / Evaluador]

--------------------------------------------------------------------------------
1. DESCRIPCIÓN DEL CAMBIO SOLICITADO
--------------------------------------------------------------------------------
Título del Cambio: [Ej: Agregar exportación en PDF del historial mensual de tomas]
Descripción Detallada: [Explicar en qué consiste la nueva función o modificación]
Justificación / Necesidad: [Explicar el beneficio para la gestión del hogar]

--------------------------------------------------------------------------------
2. EVALUACIÓN DE IMPACTO TÉCNICO (A rellenar por el Equipo de Desarrollo)
--------------------------------------------------------------------------------
Módulos Afectados: [Ej: Módulo de Tomas / Vistas Django / PostgreSQL]
Nivel de Impacto: [ ] Menor  [ ] Moderado  [ ] Mayor
Tiempo Estimado de Desarrollo: [X] horas / días.
Riesgos Asociados: [Riesgos potenciales durante la implementación]

--------------------------------------------------------------------------------
3. RESOLUCIÓN DEL COMITÉ DE CAMBIOS (CCB)
--------------------------------------------------------------------------------
Estado de la Solicitud: [ ] APROBADO   [ ] RECHAZADO   [ ] POSPUESTO
Fecha de Decisión: DD / MM / AAAA
Firma / Aprobado por: [Nombre del Lider Técnico / Evaluador]
Notas de la Resolución: [Comentarios o condiciones para el despliegue]
===============================================================