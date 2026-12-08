Manual de Usuario Final: Plataforma MediFam
Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica
Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42)
Docente Evaluador: Patricio Araya Castro
Estudiante: Lesly Morales


1. Introducción a MediFam
La plataforma MediFam ha sido diseñada para facilitar la administración colaborativa de la salud en el hogar. Su objetivo principal es asegurar el seguimiento de las pautas familiares, prevenir omisiones e incoherencias en los horarios y mantener un control riguroso del botiquín del hogar.

El sistema cuenta con una interfaz adaptada a la usabilidad móvil (Senior Friendly), con botones táctiles de amplio tamaño, fuentes de alto contraste y un menú de navegación fijo que facilita su uso en teléfonos inteligentes por parte de adultos mayores, cuidadores y miembros del grupo familiar.

2.Requisitos de Acceso y Compatibilidad Móvil
Para acceder a MediFam no se requiere instalar aplicaciones desde tiendas externas. La plataforma funciona directamente desde el navegador web de cualquier teléfono móvil o computadora, disponible en línea sin depender de estar en la misma red local del hogar.

2.1. Dispositivos Compatibles
Teléfonos Inteligentes: Dispositivos Android o iPhone con navegador web actualizado.

Computadoras: Equipos de escritorio o portátiles con acceso a internet.

Navegadores Recomendados: Chrome, Safari, Firefox o Edge.

Conexión de Red: Acceso activo a internet (datos móviles o red Wi-Fi), desde cualquier ubicación o red doméstica.

2.2. Modo de Ingreso
Abre el navegador web en tu celular o computadora.

Ingresa la dirección web (URL) asignada a MediFam en la nube (por ejemplo, su dominio o URL pública del despliegue).

Ingresa tu usuario y clave en la pantalla de acceso.
3. Estructura de Navegación (App Shell)
MediFam utiliza una estructura de pantalla fija denominada App Shell, la cual mantiene las zonas de la pantalla organizadas para evitar deformaciones en dispositivos móviles.

┌──────────────────────────────────────────────────────────┐
│ CABECERA: Perfil Activo e Identificación del Hogar       │
├──────────────────────────────────────────────────────────┤
│ ZONA CENTRAL DE CONTENIDO                                │
│ (Scroll interno fluido para recorrer tarjetas)           │
├──────────────────────────────────────────────────────────┤
│ BARRA INFERIOR FIJA: [Inicio] [Botiquín] [Docs] [Citas]  │
└──────────────────────────────────────────────────────────┘
4. Guía Paso a Paso de Módulos Operativos
4.1. Módulo 1: Pantalla de Inicio y Confirmación de Tomas
La pantalla de Inicio presenta los recordatorios programados para la jornada actual.

Flujo para Confirmar una Toma:
En la pantalla principal, ubica la tarjeta correspondiente a la hora actual.
Revisa la fotografía de referencia para verificar la coincidencia del ítem.
Presiona el botón verde ✓ Confirmar Toma.
Efecto en el Sistema: El registro cambia a estado REALIZADA e invoca el procedimiento almacenado en la base de datos para descontar 1 unidad del inventario.
4.2. Módulo 2: Botiquín e Inventario de Salud
En la sección Botiquín se visualizan los insumos registrados en el hogar, el saldo de unidades disponibles y la opción de agregar nuevos ítems.

Flujo para Agregar un Nuevo Ítem:
Presiona la pestaña Botiquín en la barra inferior.
Selecciona + Agregar Medicamento.
Ingresa los datos solicitados: Nombre, Indicación, Fotografía, Stock Inicial y Momento del Día.
Presiona Guardar.
4.3. Módulo 3: Repositorio de Documentos (Docs)
La sección Docs permite resguardar órdenes y documentos del grupo familiar en formatos PDF e imagen (tamaño máximo: 5 MB).

Flujo para Cargar un Documento:
Ingresa a la sección Docs desde la barra de navegación.
Presiona + Subir Documento.
Adjunta el archivo desde tu dispositivo, asigna un título y el familiar asociado.
Presiona Guardar Documento.
4.4. Módulo 4: Agenda de Citas y Controles Médicos
Permite gestionar la programación de controles médicos y exámenes del grupo familiar. Y seleccionar el usuario para ver sus citas en el inicio.

Paciente Autovalente: Oculta automáticamente los campos de acompañante para simplificar la vista.
Paciente Dependiente: Despliega el nombre del acompañante asignado de forma clara.
4.5. Módulo 5: Roles y Permisos en el Hogar
Rol en el Hogar	Acciones Permitidas	Límite de Acceso
Administrador Hogar	Gestión total de usuarios, inventario y documentos.	Sin restricciones.
Cuidador Colaborador	Confirmación de tomas, carga de documentos y citas.	No administra roles globales.
Paciente Autónomo	Registro de tomas propias y consulta de su agenda.	Restringido a su perfil.
Cuidador Externo	Exclusivamente registro y confirmación de tomas.	Sin acceso a documentos clínicos.
Solo Lectura	Consulta de horarios y pautas activas.	Sin permisos de modificación.
5. Preguntas Frecuentes (FAQ)
¿Qué ocurre cuando confirmo una toma desde el celular?
El servidor procesa la confirmación e invoca automáticamente el procedimiento relacional en la base de datos que descuenta la unidad correspondiente del inventario.

¿Mis datos se comparten entre diferentes hogares?
No. La plataforma aplica controles de seguridad que garantizan el aislamiento absoluto de los registros por cada hogar.