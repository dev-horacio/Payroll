# Feature Specification: App de Liquidación de Sueldos

**Feature Branch**: `001-payroll-liquidation`

**Created**: 2026-05-21

**Status**: Draft

**Input**: User description: "Estoy construyendo una app de Liquidación de sueldos. Querio que se vea con estilo, ingresar los datos de los empleados como nombre, rut, fecha de nacimiento, mail, etc. Ingresar los valores de sueldo base, imposiciones, gratificacion, etc. Luego tener una opcion para descargar la liquidación y enviarla por mail, el envio puede ser individual o masivo. Considerar una barra lateral para seleccionar las funcionalidad."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Gestión de Empleados (Priority: P1)

El administrador de RRHH puede registrar, editar, ver y eliminar empleados con todos sus datos personales y laborales desde una interfaz con barra lateral de navegación.

**Why this priority**: Sin empleados registrados no existe ninguna otra funcionalidad. Es el punto de entrada al sistema.

**Independent Test**: Se puede probar completamente creando un empleado con nombre, RUT, fecha de nacimiento y email, editando sus datos, y verificando que aparece en el listado.

**Acceptance Scenarios**:

1. **Given** el administrador está en la sección "Empleados", **When** completa el formulario con Nombre, RUT, fecha de nacimiento, cargo, email y guarda, **Then** el empleado aparece en el listado con todos sus datos.
2. **Given** existe un empleado en el sistema, **When** el administrador edita su cargo, **Then** el cambio se refleja inmediatamente en el perfil del empleado.
3. **Given** existe un empleado en el sistema, **When** el administrador lo elimina, **Then** el empleado desaparece del listado activo, sus liquidaciones históricas permanecen consultables, y el empleado puede visualizarse activando el filtro "Mostrar eliminados".
3b. **Given** el administrador activa el filtro "Mostrar eliminados", **When** visualiza el listado, **Then** aparecen los empleados eliminados marcados visualmente como inactivos, con acceso de solo lectura a su historial.
3c. **Given** un empleado está en estado inactivo, **When** el administrador hace clic en "Reactivar", **Then** el empleado vuelve al listado activo con todo su historial de liquidaciones intacto.
4. **Given** el administrador ingresa un RUT con formato inválido, **When** intenta guardar, **Then** el sistema muestra un error de validación indicando el formato correcto.

---

### User Story 2 - Cálculo y Registro de Liquidación (Priority: P2)

El administrador puede crear una liquidación mensual para un empleado ingresando el sueldo base, gratificación y otros componentes; el sistema calcula automáticamente las imposiciones legales y el sueldo neto.

**Why this priority**: El cálculo correcto del sueldo es el propósito central de la aplicación.

**Independent Test**: Se puede probar creando una liquidación para un empleado existente (cuyos datos de perfil ya incluyen jornada, centro de costo, días trabajados, forma de pago, etc.), ingresando sueldo base y gratificación para el período, y verificando que el sistema calcula correctamente AFP (Fondo de Pensiones), ISAPRE/Fonasa (Fondo de Salud), Seguro de Cesantía e Impuesto a la Renta y muestra el sueldo neto.
Haberes Imponible: Sueldo Base, Gratificación, Aguinaldo, Bono
Haberes No Imponible: Colación, Movilización, Otros no imponible.
Descuentos: Fondo de Pensiones (AFP), Fondo de Salud (ISAPRE/Fonasa), Adicional Isapre,Seguro de Cesantía, Impuesto a la Renta, Anticipo, Otros descuentos

**Acceptance Scenarios**:

1. **Given** existe un empleado registrado con 2 días de ausencia en su perfil y sueldo base $800.000, **When** el administrador crea la liquidación de Mayo 2026, **Then** el sistema aplica el descuento proporcional por ausencias, calcula el bruto ajustado y muestra los descuentos (Fondo de Pensiones ~10%, Fondo de Salud ~7%, Seguro de Cesantía 0.6%, Impuesto a la Renta según tabla) y el sueldo neto resultante.
2. **Given** existe una liquidación calculada, **When** el administrador modifica el sueldo base, **Then** todos los descuentos y el neto se recalculan automáticamente.
3. **Given** el administrador no ingresa sueldo base, **When** intenta guardar la liquidación, **Then** el sistema muestra un error de validación.
4. **Given** existe una liquidación guardada, **When** el administrador la visualiza, **Then** ve el desglose completo: sueldo bruto, cada descuento identificado, y el sueldo neto.

---

### User Story 3 - Descarga de Liquidación en PDF (Priority: P3)

El administrador puede descargar la liquidación de un empleado como archivo PDF con el formato oficial de liquidación de sueldo.

**Why this priority**: La liquidación en PDF es el documento legal que el empleador debe entregar al trabajador.

**Independent Test**: Se puede probar descargando la liquidación de un empleado con liquidación calculada y verificando que el PDF contiene todos los datos requeridos.

**Acceptance Scenarios**:

1. **Given** existe una liquidación calculada para un empleado, **When** el administrador hace clic en "Descargar PDF", **Then** se descarga un archivo PDF con el nombre del empleado, período, sueldo bruto, detalle de descuentos y sueldo neto.
2. **Given** se descarga el PDF, **When** el administrador lo abre, **Then** el documento es legible, tiene el período de liquidación visible y los montos coinciden con los valores mostrados en pantalla.

---

### User Story 4 - Envío Individual de Liquidación por Email (Priority: P4)

El administrador puede enviar la liquidación de un empleado específico directamente a su correo registrado con un clic desde la pantalla de liquidación.

**Why this priority**: Automatiza la entrega individual de liquidaciones, eliminando el proceso manual de descargar y adjuntar el PDF.

**Independent Test**: Se puede probar enviando la liquidación a un empleado con email registrado y verificando que recibe el correo con el PDF adjunto.

**Acceptance Scenarios**:

1. **Given** existe una liquidación calculada y el empleado tiene email registrado, **When** el administrador hace clic en "Enviar por email", **Then** el sistema envía un email al empleado con la liquidación en PDF adjunta y muestra confirmación de envío exitoso.
2. **Given** el empleado no tiene email registrado, **When** el administrador intenta enviar la liquidación, **Then** el sistema muestra un mensaje indicando que el empleado no tiene email configurado.
3. **Given** ocurre un error de envío, **When** el sistema no puede entregar el email, **Then** se muestra un mensaje de error claro, la liquidación permanece en estado Borrador y el administrador puede reintentar.
4. **Given** una liquidación fue enviada exitosamente, **When** el administrador intenta editarla, **Then** el sistema muestra que está en estado Enviada y bloquea la edición.

---

### User Story 5 - Envío Masivo de Liquidaciones (Priority: P5)

El administrador puede enviar las liquidaciones de todos los empleados de un período determinado con una sola acción, recibiendo un reporte de los envíos exitosos y fallidos.

**Why this priority**: Reduce significativamente el tiempo operativo al eliminar el envío uno a uno en nóminas con múltiples empleados.

**Independent Test**: Se puede probar seleccionando un período con al menos dos empleados con liquidaciones calculadas, iniciando el envío masivo y verificando que ambos reciben el email.

**Acceptance Scenarios**:

1. **Given** existen múltiples empleados con liquidaciones en estado Borrador para Mayo 2026, **When** el administrador selecciona el período y hace clic en "Enviar masivamente", **Then** el sistema muestra una pantalla de confirmación con la lista de destinatarios y el número de liquidaciones omitidas (ya Enviadas), y solo procede al envío tras confirmación explícita.
1b. **Given** el administrador confirma el envío masivo, **When** el proceso completa, **Then** muestra un resumen con enviados exitosos, fallidos y omitidos.
2. **Given** algunos empleados no tienen email registrado, **When** se ejecuta el envío masivo, **Then** el sistema omite esos empleados, los lista en el reporte de fallidos con la razón, y envía correctamente al resto.
3. **Given** el administrador inicia el envío masivo, **When** el proceso está en curso, **Then** el sistema muestra el progreso en tiempo real (X de Y emails enviados).

---

### Edge Cases

- ¿Qué sucede si se intenta crear una liquidación para un empleado que ya tiene liquidación del mismo período? El sistema alerta y permite editar la existente o cancelar.
- ¿Cómo maneja el sistema un RUT duplicado? Debe rechazar el registro con mensaje de error.
- ¿Qué pasa si el servidor de email está caído durante un envío masivo? El sistema reporta los fallidos y permite reintentar solo los no enviados.
- ¿Qué ocurre si el sueldo base es inferior al sueldo mínimo legal? El sistema muestra una advertencia (no bloquea, ya que puede ser trabajo part-time).
- ¿Cómo se gestiona un empleado con más de una liquidación generada en el mismo mes? El sistema no permite duplicados por empleado/período.
- ¿Qué pasa si el administrador quiere corregir una liquidación ya enviada? Debe crear una nueva liquidación del mismo período (el sistema alerta que ya existe una Enviada y solicita confirmación).
- ¿Qué ocurre cuando la base imponible supera el tope imponible legal? El sistema aplica el tope automáticamente y muestra en el desglose la base imponible real vs. la base tope usada para AFP e ISAPRE.

## Clarifications

### Session 2026-05-24

- Q: ¿Los campos como días ausencia, días licencia y horas atrasos son fijos del perfil o ajustables por liquidación? → A: Se definen en el perfil del empleado como valores por defecto, pero días ausencia, días licencia y horas atrasos pueden ajustarse al crear cada liquidación mensual.
- Q: ¿El envío masivo incluye liquidaciones en estado Enviada o solo Borrador? → A: Solo procesa liquidaciones en estado Borrador; las ya Enviadas se omiten automáticamente.
- Q: ¿Qué política de contraseñas aplica el sistema? → A: Mínimo 8 caracteres, al menos una letra y un número.
- Q: ¿El sistema muestra confirmación previa antes del envío masivo? → A: Sí — muestra resumen con número de liquidaciones a enviar y lista de empleados destinatarios; el administrador confirma antes de proceder.
- Q: ¿El sistema tiene una pantalla de inicio o dashboard con métricas resumen? → A: Sí — dashboard simple con total empleados activos, liquidaciones del período actual (Borrador vs Enviadas) y accesos rápidos a secciones principales.

### Session 2026-05-23

- Q: ¿Las imposiciones (AFP, ISAPRE, Seguro Cesantía) se calculan solo sobre la suma de haberes imponibles, excluyendo los no imponibles? → A: Sí — imposiciones se calculan solo sobre la base imponible; los haberes no imponibles se suman al neto directamente.
- Q: ¿El sistema aplica el tope imponible legal al calcular AFP e ISAPRE para sueldos altos? → A: Sí — AFP e ISAPRE se calculan sobre el menor valor entre la base imponible real y el tope imponible de 90 UF convertido a CLP al valor UF del período.
- Q: ¿Cómo se maneja el Adicional ISAPRE? → A: El valor del plan ISAPRE se almacena en el perfil del empleado en UF; al generar la liquidación se convierte a CLP usando el valor UF del período. El tope imponible de ISAPRE es 90 UF.
- Q: ¿Cómo se ingresan "Otros no imponibles" y "Otros descuentos"? → A: Múltiples líneas por categoría, cada una con nombre de concepto y monto (tabla editable de ítems).
- Q: ¿Cómo se obtiene el valor UF para cada período de liquidación? → A: El administrador lo ingresa manualmente; se comparte una vez por período para todas las liquidaciones del mismo mes/año.
- Q: ¿El sistema registra la AFP del empleado y su % de comisión para el cálculo? → A: Sí — el perfil del empleado incluye nombre de AFP y % de comisión; ambos se usan en el cálculo AFP = (10% + comisión%) × base afecta.
- Q: ¿Cómo se maneja la gratificación en la liquidación? → A: El sistema calcula automáticamente la gratificación legal: 25% del sueldo base ajustado, con tope de 4,75 IMM mensual.
- Q: ¿Qué ocurre al eliminar un empleado con liquidaciones? → A: Borrado lógico (soft delete): el empleado se marca como inactivo y desaparece del listado activo, pero sus liquidaciones históricas son consultables. El listado de empleados incluye opción para mostrar/ocultar empleados eliminados.
- Q: ¿Dónde se actualizan los valores legales cambiantes (IMM, tabla tramos impuesto a la renta)? → A: En la pantalla de Configuración del sistema, junto a datos del empleador y SMTP.
- Q: ¿Un empleado marcado como eliminado puede ser reactivado? → A: Sí — desde la vista de eliminados el administrador puede reactivarlo, volviendo a estado activo con todo su historial intacto.

### Session 2026-05-22

- Q: ¿Los campos fecha ingreso, afecto leyes sociales, centro de costo, jornada, afecto seguro cesantía, días trabajados, días ausencia, días licencia, horas atrasos, afecto impuesto único, cargo y forma de pago pertenecen al perfil del empleado o a la liquidación mensual? → A: Todos son campos del perfil del empleado (se ingresan una vez).
- Q: ¿El sistema requiere autenticación para acceder? → A: Sí, login con múltiples cuentas de usuario (varios administradores posibles).
- Q: ¿Cómo se gestionan los datos de la empresa empleadora (razón social, RUT, dirección) que aparecen en el PDF? → A: Se configuran una sola vez en una pantalla de ajustes del sistema.
- Q: ¿Los días de ausencia, días de licencia y horas de atrasos reducen el sueldo base proporcionalmente en la liquidación? → A: Sí, el sueldo base se descuenta en forma proporcional antes de calcular las imposiciones.
- Q: ¿Una liquidación puede editarse libremente o tiene un ciclo de estados? → A: Dos estados — Borrador (editable) → Enviada (solo lectura); el envío por email la marca como Enviada automáticamente.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema DEBE permitir crear, editar, visualizar y eliminar (soft delete) empleados con los campos: nombre completo, RUT, fecha de nacimiento, cargo, email, teléfono (opcional), fecha de ingreso, afecto leyes sociales, centro de costo, jornada (full/part-time), AFP (nombre de la institución), comisión AFP (% con decimales), afecto a seguro de cesantía, días trabajados (contractuales), días de ausencia, días de licencia, horas de atrasos, afecto impuesto único, forma de pago, valor plan ISAPRE en UF (opcional; 0 si es Fonasa) y estado (activo/inactivo).
- **FR-022**: El listado de empleados DEBE incluir un filtro "Mostrar eliminados" que, al activarse, presenta los empleados inactivos marcados visualmente como tales, con acceso de solo lectura a su perfil e historial de liquidaciones.
- **FR-023**: El sistema DEBE permitir reactivar un empleado inactivo desde la vista de eliminados, restaurándolo a estado activo con todo su historial de liquidaciones intacto.
- **FR-002**: El sistema DEBE validar el formato y dígito verificador del RUT chileno al crear o editar un empleado.
- **FR-003**: El sistema DEBE garantizar unicidad del RUT; no puede existir dos empleados con el mismo RUT.
- **FR-004**: El sistema DEBE permitir crear una liquidación mensual para un empleado especificando: período (mes/año), valor UF del período (en pesos, obligatorio). Campos pre-poblados desde el perfil del empleado y ajustables: días ausencia, días de licencia, horas de atrasos (editables por el administrador antes de guardar). Haberes Imponibles: Sueldo Base (obligatorio, en pesos); Gratificación Legal (calculada automáticamente como 25% del sueldo base ajustado con tope 4,75 IMM, solo lectura); Aguinaldo, Bono (opcionales, en pesos). Haberes No Imponibles: Colación, Movilización (opcionales, en pesos); Otros no imponibles: tabla editable de líneas concepto+monto. Descuentos adicionales ingresables: Anticipo (en pesos); Otros descuentos: tabla editable de líneas concepto+monto. Los descuentos legales (AFP, Fondo de Salud, Adicional ISAPRE, Seguro Cesantía, Impuesto Renta) son calculados automáticamente y no se ingresan manualmente.
- **FR-005**: El sistema DEBE calcular automáticamente, en este orden: (1) descuento proporcional del sueldo base por días de ausencia, días de licencia y horas de atrasos; (2) gratificación legal = mínimo(25% × sueldo base ajustado, 4,75 × IMM mensual vigente); (3) base imponible = sueldo base ajustado + gratificación legal + aguinaldo + bono; (3) tope en pesos = 90 UF × valor UF del período; base afecta AFP/ISAPRE = mínimo(base imponible, tope en pesos); (4) Fondo de Pensiones/AFP = (10% + comisión AFP%) × base afecta; (5) Fondo de Salud = 7% × base afecta; Adicional ISAPRE = (valor plan ISAPRE empleado en UF × valor UF período) − Fondo de Salud (si resultado > 0, si el empleado tiene plan ISAPRE); (6) Seguro de Cesantía = 0.6% × base imponible completa; (7) Impuesto a la Renta de segunda categoría sobre base imponible completa según tabla UTM vigente del SII; (8) total bruto = base imponible + haberes no imponibles; (9) sueldo líquido = total bruto − (AFP + Fondo Salud + Adicional ISAPRE + Seguro Cesantía + Impuesto Renta + Anticipo + Otros descuentos).
- **FR-006**: El sistema DEBE mostrar el desglose completo de la liquidación: sueldo bruto, cada descuento identificado con su nombre y monto, y el sueldo neto a pagar.
- **FR-007**: El sistema DEBE impedir crear más de una liquidación por empleado por período (mes/año).
- **FR-008**: El sistema DEBE generar y permitir descargar la liquidación de sueldo como archivo PDF con el formato estándar de liquidación chilena.
- **FR-009**: El sistema DEBE permitir enviar la liquidación en PDF al email del empleado registrado (envío individual).
- **FR-010**: El sistema DEBE permitir enviar masivamente todas las liquidaciones en estado Borrador de un período seleccionado. Antes de ejecutar, DEBE mostrar una pantalla de confirmación con: número de liquidaciones a enviar, lista de empleados destinatarios y número de omitidas (ya Enviadas). El envío procede solo tras confirmación explícita del administrador. Las liquidaciones en estado Enviada se omiten automáticamente.
- **FR-011**: El sistema DEBE mostrar un reporte de resultados del envío masivo indicando: enviados exitosamente, fallidos y motivo de falla.
- **FR-012**: El sistema DEBE disponer de una barra lateral de navegación persistente con acceso a las secciones: Dashboard (inicio), Empleados, Liquidaciones, Envío de Liquidaciones y Configuración.
- **FR-024**: El sistema DEBE mostrar un dashboard como pantalla de inicio tras el login, con: total de empleados activos, conteo de liquidaciones del período actual por estado (Borrador / Enviadas), y accesos rápidos a Empleados, Liquidaciones y Envío de Liquidaciones.
- **FR-013**: El sistema DEBE mostrar el progreso del envío masivo en tiempo real mientras el proceso está en curso.
- **FR-014**: El sistema DEBE requerir autenticación con usuario y contraseña para acceder a cualquier funcionalidad.
- **FR-015**: El sistema DEBE permitir gestionar múltiples cuentas de administrador (crear, desactivar, cambiar contraseña). Las contraseñas DEBEN cumplir: mínimo 8 caracteres, al menos una letra y un número. El sistema DEBE validar esta política en el momento de crear o cambiar la contraseña.
- **FR-016**: El sistema DEBE cerrar la sesión del usuario tras un período de inactividad configurable.
- **FR-017**: El sistema DEBE disponer de una pantalla de Configuración que centralice: (a) datos del empleador (razón social, RUT empresa, dirección, giro, teléfono); (b) configuración SMTP para envío de email; (c) parámetros legales actualizables: IMM vigente (en pesos, para tope gratificación), tabla de tramos de impuesto a la renta de segunda categoría (UTM vigente), y tope imponible AFP/ISAPRE (en UF, actualmente 90 UF).
- **FR-018**: El sistema DEBE incluir los datos del empleador configurados en FR-017 en el encabezado de cada PDF de liquidación generado.
- **FR-021**: El sistema DEBE gestionar un registro de valor UF por período (mes/año): el administrador lo ingresa una vez y se aplica automáticamente a todas las liquidaciones de ese período. Si no existe valor UF para el período, el sistema lo solicita antes de permitir crear la primera liquidación del mes.
- **FR-019**: Las liquidaciones tienen dos estados: Borrador (editable) y Enviada (solo lectura). El envío exitoso por email cambia el estado automáticamente a Enviada.
- **FR-020**: El sistema DEBE impedir editar o eliminar una liquidación en estado Enviada; solo permite visualizarla y reenviarla.

### Key Entities

- **Empleado**: Persona registrada en el sistema. Atributos clave: nombre completo, RUT (único), fecha de nacimiento, cargo, email, teléfono (opcional), fecha de ingreso, centro de costo, jornada, AFP, comisión AFP (%), afecto leyes sociales, afecto seguro cesantía, afecto impuesto único, forma de pago, valor plan ISAPRE en UF (0 si Fonasa), días trabajados contractuales (default), días ausencia (default), días licencia (default), horas atrasos (default), estado (activo/inactivo), fecha de eliminación (null si activo).
- **Liquidación**: Documento de pago mensual de un empleado. Atributos clave: empleado asociado, período (mes/año), valor UF del período, días ausencia (ajustado para este período), días licencia (ajustado), horas atrasos (ajustado), haberes imponibles (sueldo base, gratificación legal calculada, aguinaldo, bono), haberes no imponibles (colación, movilización, líneas de otros no imponibles), descuentos calculados (AFP, Fondo de Salud, Adicional ISAPRE, Seguro Cesantía, Impuesto Renta), descuentos adicionales (anticipo, líneas de otros descuentos), sueldo líquido, estado (Borrador/Enviada), fecha de creación, fecha de envío.
- **EnvíoEmail**: Registro de un envío de liquidación. Atributos clave: liquidación asociada, fecha de envío, estado (exitoso/fallido), motivo de falla si aplica.
- **UsuarioAdmin**: Cuenta de acceso al sistema. Atributos clave: nombre, email, contraseña (almacenada con hash), estado (activo/inactivo), fecha de último acceso.
- **ConfiguracionEmpresa**: Datos del empleador usados en el PDF. Atributos clave: razón social, RUT empresa, dirección, giro, teléfono de contacto. Registro único en el sistema.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El administrador puede registrar un nuevo empleado en menos de 2 minutos.
- **SC-002**: El sistema calcula el sueldo neto de una liquidación en menos de 3 segundos tras ingresar el sueldo base.
- **SC-003**: El PDF de liquidación se genera y está disponible para descarga en menos de 5 segundos.
- **SC-004**: El envío individual de una liquidación por email se completa en menos de 10 segundos.
- **SC-005**: El envío masivo de hasta 50 liquidaciones se completa en menos de 2 minutos.
- **SC-006**: El 100% de las liquidaciones enviadas contienen los datos correctos (nombre, período, montos) verificables contra los valores ingresados.
- **SC-007**: Las validaciones de RUT (formato y dígito verificador) tienen 0% de falsos positivos en un conjunto de prueba de 100 RUTs válidos e inválidos.

## Assumptions

- El sistema permite múltiples cuentas de administrador; todos los administradores tienen los mismos permisos (no hay roles diferenciados en esta versión). No hay portal de autoservicio para empleados.
- El período de liquidación es mensual (no quincenal ni semanal).
- Los porcentajes de descuento de AFP (10%), ISAPRE (7%) y seguro de cesantía (0.6%) son los valores legales estándar chilenos; el sistema no permite configurarlos por empleado en esta versión (todos usan los mismos porcentajes base).
- El cálculo del impuesto a la renta de segunda categoría sigue la tabla UTM vigente; el sistema usa la tabla actualizada y no requiere configuración manual.
- El IMM, la tabla de tramos de impuesto a la renta y el tope imponible se actualizan manualmente en la pantalla de Configuración cuando el gobierno los reajusta (generalmente una vez al año). El sistema no actualiza estos valores automáticamente.
- El tope imponible para AFP e ISAPRE es 90 UF mensuales. El valor UF del período se ingresa manualmente una vez por mes y se comparte entre todas las liquidaciones de ese período.
- El Adicional ISAPRE solo aplica a empleados con plan ISAPRE (valor plan UF > 0); empleados con Fonasa no generan Adicional ISAPRE.
- El email de envío de liquidaciones se configura a nivel de sistema (cuenta SMTP) y no varía por liquidación.
- La app es de uso interno, por lo que no se requiere autenticación multi-factor ni gestión de múltiples empresas en esta versión.
- El PDF generado tiene un formato fijo estándar; no se requiere personalización de plantillas en esta versión.
- La app opera sobre una base de datos local; no se contempla integración con sistemas externos de RRHH o contabilidad en esta versión.
