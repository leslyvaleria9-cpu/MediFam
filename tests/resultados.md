Informe de Resultados de Pruebas y Evidencias de Ejecución (MediFam)
Proyecto: MediFam - Sistema de Gestión de Salud Familiar y Adherencia Terapéutica Asignatura: Taller de Diseño y Desarrollo de Soluciones (Sección TIHI42) Docente: Patricio Araya Castro Estudiante: Lesly Morales Fase: Evaluación Sumativa 4 (Entrega Final)
1. Resumen Ejecutivo del Estado de Pruebas
Se ejecutó la batería completa de pruebas funcionales, de integración con PostgreSQL, de usabilidad móvil (Senior Friendly) y de seguridad en la plataforma MediFam.
Total de Casos de Prueba Diseñados: 8
Casos Ejecutados Exitosamente (OK): 8 (100%)
Casos Fallidos (FALLA): 0 (0%)
Porcentaje de Cobertura y Conformidad: 100%
2. Matriz de Resultados de Ejecución (TC-01 a TC-08)
ID Caso|Módulo Evaluado| Entrada de Datos / Acción             | Criterio de Aceptación                        |Estado| Observaciones y Evidencia
TC-01  | Autenticación |Registro de usuario e inicio de sesión |Inicio de sesión correcto y asignación de hogar| OK   |Redirección a Inicio y guardado en  tabla usuarios_membresiahogar.
TC-02  |Botiquín / Foto|Carga de "Losartán 50mg" con foto y stock 10|Registro en PostgreSQL y foto guardada en media/|OK|Imagen servida correctamente en pantalla con botón táctil accesible.
TC-03  |Tomas / SQL|Clic en "Confirmar Toma" en Inicio|Invocación de CALL descontar_stock_medicamento|OK|Estado cambia a REALIZADA y stock de Losartán baja a 9 en tiempo real.
TC-04  |Historial / SQL|Clic en la vista de Historial de Tomas|Ejecución de SELECT * FROM obtener_historial_tomas_hogar|OK|Renderizado de tabla con historial de todas las tomas del hogar.
TC-05  |Docs / PDF|Subida de receta médica receta.pdf (< 5 MB)|Archivo validado y resguardado en servidor|OK|Registro en la sección Docs con enlace directo a visualización en PDF.
TC-06  |Agenda / Citas|Control médico con autonomía "AUTOVALENTE"|Cita agendada correctamente|OK|Cita creada; se oculta automáticamente el campo Acompañante.
TC-07  |Seguridad|Intento de editar recurso de otro hogar vía URL|Bloqueo por filtro de membresía de hogar|OK|Sistema responde con error 404 / 403 impidiendo fuga de información.
TC-08  |Despliegue Wi-Fi|Ingreso desde smartphone a la IP local|Carga de la app en navegador del celular|OK|Interfaz adaptada con App Shell, scroll interno y footer accesible.

3. Registro Detallado de Pruebas y Evidencias de Integración
### 3.1. Prueba TC-03: Ejecución de Procedimiento Almacenado en PostgreSQL
* **Acción:** El usuario presiona el botón **"Confirmar Toma"** en la pantalla de Inicio desde su smartphone para el medicamento **Escitalopram 10 mg** (accediendo vía red local Wi-Fi).
* **Consulta SQL Ejecutada en Backend:**
  ```sql
  CALL descontar_stock_medicamento('<uuid_medicamento>', 1);
Resultado Obtenido: El estado de la toma cambió a confirmada y el stock del medicamento Escitalopram 10 mg disminuyó de 60 a 59 unidades en la base de datos y en la pantalla del Botiquín.Estado: PASSED (OK).
Evidencias del flujo y validación:
-Antes de confirmar toma (Stock en 60): ![Antes de confirmar toma](img/antesdeconfirmar.jpeg)
-Después de confirmar toma (Stock en 59): ![Después de confirmar toma](img/despuesconfirmartoma.jpeg)
-Prueba TC-07 Seguridad / Bloqueo de acceso en ruta se coloca /medicamento/editar/id : ![Prueba de seguridad](img/pruebadeseguridad.jpeg)
-Base de datos en PostgreSQL: ![Consulta en base de datos](img/descuentoBD.png)   

### 3.2. Prueba TC-04: Extracción de Historial mediante Función PL/pgSQL
* **Acción:** Se consulta el historial de tomas del hogar mediante la función `obtener_historial_tomas_hogar` tras confirmar una toma.
* **Consulta SQL Ejecutada en Backend:**
  ```sql
  SELECT * FROM obtener_historial_tomas_hogar('c57a425a-a33f-4d03-8752-37851ebbc72f');
Evidencia:
-Consulta en BD: ![Function](img/functionstomahogar.png)

3.3. Prueba TC-06: Lógica Condicional en Citas Médicas
Acción: Se agendó un examen para un paciente registrado como "AUTOVALENTE".Y otra agenda para un paciente registrado como "DEPENDIENTE".
Resultado Obtenido: La tarjeta de la cita mostró el título, centro médico y hora, omitiendo completamente la etiqueta "Acompañante asignado" por no ser necesaria.Mientras que el del paciente "DEPENDIENTE" muestra el nombre del "Acompañante asignado"
Estado: PASSED (OK).
Evidencia:
-Agenda de cita médica para "AUTOVALENTE": ![Autovalente](img/autovalente.jpeg)
-Agenda cita médica para "DEPENDIENTE": ![Dependiente](img/dependiente.jpeg)


4. Conclusión del Aseguramiento de Calidad
La fase de pruebas de integración certifica que MediFam se encuentra listo para su despliegue final y uso continuo en el hogar. Todas las Historias de Usuario críticas han sido validadas, la base de datos relacional PostgreSQL responde con total integridad transaccional y la interfaz responde óptimamente en dispositivos móviles.