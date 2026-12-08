Plan de Pruebas Funcionales e Integración (MediFam)

Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica
Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42)
Docente: Patricio Araya Castro
Estudiante: Lesly Morales
Fase: Evaluación Sumativa 4 (Entrega Final)

1. Introducción y Alcance del Plan de Pruebas

El presente documento establece la estrategia formal de aseguramiento de calidad para la plataforma MediFam. El objetivo principal es verificar y certificar la correcta ejecución funcional, la coherencia de la interfaz de usuario adaptada (Senior Friendly), la seguridad de acceso a datos de salud y la integridad de las transacciones relacionales en la base de datos PostgreSQL.

1.1. Alcance de las Pruebas

Las pruebas abarcan la verificación de punta a punta de las siguientes funcionalidades del sistema:

1. Módulo de Autenticación y Perfiles de Salud: Inicio de sesión, registro de familiares y asignación de nivel de autonomía.
2. Módulo de Botiquín e Inventario: Registro de fármacos, foto del producto, dosis y descuento de inventario.
3. Módulo de Tomas e Integración PostgreSQL: Ejecución atómica del procedimiento almacenado descontar_stock_medicamento y consulta mediante obtener_historial_tomas_hogar.
4. Módulo de Documentos Clínicos (Docs): Carga de recetas médicas y validación de tipos de archivo / tamaño.
5. Módulo de Agenda y Citas Médicas: Registro de controles médicos y asignación condicional de acompañante.
6. Seguridad y Control de Acceso: Verificación de aislamiento de datos por hogar y matriz de roles.

2. Matriz de Trazabilidad de Historias de Usuario (HU)

La estrategia de pruebas se vincula directamente con los requerimientos del Product Backlog:

ID Historia de Usuario	Título de la Historia	Componentes Involucrados	Criterio Clave de Aceptación
HU-01	Confirmación de toma con foto	tomas/views.py, Template index.html	Botón táctil amplio, registro de hora y descuento de 1 unidad de stock.
HU-02	Control transaccional e inventario	Procedimiento SQL descontar_stock_medicamento	Descuento atómico en PostgreSQL sin condiciones de carrera.
HU-04	Repositorio de Documentos (Docs)	medicamentos/views.py, Media Storage	Validación de extensión (.pdf, .jpg), tamaño máximo 5 MB.
HU-07	Control de acceso y roles (RBAC)	Modelos MembresiaHogar, PerfilSalud	Bloqueo de accesos ajenos entre hogares.
HU-08	Interfaz Senior Friendly & App Shell	Templates base.html, Bootstrap 5	Marco de pantalla fijo con scroll interno y barra inferior al pulgar.

3. Escenarios de Prueba en Formato Gherkin

3.1. Escenario HU-01: Confirmación de toma de medicamento

* Dado que el usuario autenticado tiene programada la toma de "Losartán 50mg"
* Cuando el usuario pulsa el botón "Confirmar Toma" en la tarjeta de Inicio
* Entonces la toma cambia de estado a "REALIZADA" con la fecha y hora actual
* Y se invoca el procedimiento almacenado en PostgreSQL descontando 1 unidad del inventario.

3.2. Escenario HU-02: Descuento atómico de stock en PostgreSQL

* Dado que el medicamento "Paracetamol 500mg" registra un stock actual de 10 unidades
* Cuando la vista ejecuta CALL descontar_stock_medicamento(id_paracetamol, 1)
* Entonces la tabla medicamentos_medicamento actualiza el campo stock_actual a 9 unidades
* Y el valor en la pantalla del Botiquín refleja inmediatamente las 9 unidades restantes.

3.3. Escenario HU-07: Verificación de seguridad por Hogar

* Dado que el Usuario A pertenece al Hogar ID 1
* Cuando intenta acceder a un recurso perteneciente al Hogar ID 2
* Entonces el sistema intercepta la petición mediante la consulta filtrada por membresía
* Y retorna un bloqueo impidiendo la visualización o modificación del recurso.

4. Pirámide y Tipos de Pruebas

1. Pruebas Funcionales (Nivel 1): Validación de datos ingresados en formularios (campos requeridos, formato de horas, horas sugeridas por momento del día).
2. Pruebas Integrales (Nivel 2): Verificación del flujo de datos entre Vistas Django ➔ ORM / Cursor SQL ➔ Procedimientos Almacenados PostgreSQL.
3. Pruebas de Despliegue en Red Local (Nivel 3): Acceso concurrente desde smartphones en la red Wi-Fi local mediante binding 0.0.0.0:8000.
4. Pruebas de Usabilidad y UI (Nivel 4): Verificación de áreas táctiles amplias, visibilidad de fotos de pastillas y comportamiento del scroll interno en App Shell.
5. Pruebas de Seguridad y Permisos (Nivel 5): Auditar el aislamiento estricto de información clínica por hogar y la exclusión de secretos en archivo de entorno.

5. Diseño de los Casos de Prueba (TC-01 a TC-08)

ID Caso	Módulo / Requerimiento	Descripción de la Prueba	Entrada de Datos	Resultado Esperado
TC-01	Autenticación	Registro e inicio de sesión de usuario	Usuario y clave	Sesión iniciada y creación automática del hogar asignado.
TC-02	Botiquín / Medicamentos	Creación de medicamento con foto y stock	Nombre, dosis, foto, stock 10	Medicamento guardado en PostgreSQL y foto servida desde media/.
TC-03	Tomas / SQL	Confirmación de toma e invocación de procedimiento	Clic en "Confirmar Toma"	Ejecución de CALL descontar_stock_medicamento(id, 1) y stock baja a 9.
TC-04	Historial / SQL	Extracción de historial mediante función PL/pgSQL	Clic en vista de Historial	Invocación de SELECT * FROM obtener_historial_tomas_hogar(id_hogar).
TC-05	Docs / Archivos	Carga de receta médica en PDF	Archivo receta_medica.pdf (< 5 MB)	Documento guardado y disponible para descarga en sección Docs.
TC-06	Agenda / Citas	Cita médica para paciente autovalente	Título, centro, fecha, autonomía "AUTOVALENTE"	Cita guardada; campo Acompañante oculto en la interfaz.
TC-07	Seguridad	Intento de acceso a recurso ajeno	Modificación manual de ID en la URL	Bloqueo de acceso o redirección segura.
TC-08	Despliegue / Wi-Fi	Acceso desde smartphone a la IP local	IP de la PC en puerto 8000	Carga nítida de la app con App Shell adaptable sin deformaciones.
