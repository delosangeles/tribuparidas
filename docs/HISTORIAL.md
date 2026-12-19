# Historial de cambios (sesiones con Claude)

Bitácora de lo que se hace en el proyecto, de lo más reciente a lo más antiguo.
**Regla:** al terminar cada tarea se agrega aquí una entrada nueva (fecha, qué se hizo, archivos clave, pendientes).

---

## 2026-12-19

### Eventos: nombre y WhatsApp de una inscrita con cuenta no se editan a mano
- En «Resumen y mensajes» → «Editar», si la inscripción está enlazada a una cuenta de la página, nombre y WhatsApp salen en solo lectura y el servidor los toma de la cuenta (`edit_person`); las respuestas del formulario sí se editan. Sin cuenta se editan como antes. Además, un WhatsApp ya guardado no se revalida si no cambia.
- Se agregaron 27 personas al evento «Capacitación de la Tribu – Ventas por WhatsApp» (id 4) con nombre y WhatsApp de su cuenta; quedaron fuera Cris Sandoval, Jessica Cardona, Lesly y Dayana Gonzalez por no tener cuenta clara.

### Historial de cambios: filtro «Solo descuentos aplicados»
- `/admin/activity` tiene un selector «Todas las acciones / Solo descuentos aplicados» (suma los descuentos a usuarias y a clientes externos) que se combina con el buscador; API `GET /api/admin/activity-log/?group=descuentos` (`ActivityLogViewSet.ACTION_GROUPS`). Las dos acciones ahora tienen nombre legible en la tabla. Prueba en `apps/core/tests.py`. Pendiente: desplegar (solo código, sin migraciones).

### Eventos: asistencia fija (Sí, obvio / No puedo / Aún no sé), filtros y estadísticas
- **Pregunta de asistencia:** nuevo tipo de campo `attendance` en el formulario del evento, con opciones fijas iguales en todos los eventos (`ATTENDANCE_OPTIONS` en `apps/events/models.py`); una por evento. Migración `events/0007_asistencia_fija`: cambia el tipo y, **en los datos existentes**, convierte las preguntas de opciones que parecen «Sí… / No… / Aún no sé» (p. ej. «Asistirán?» del Cierre de año) a la fija y pasa sus respuestas a «Sí, obvio» / «No puedo» / «Aún no sé».
- **Resumen y mensajes:** si el evento tiene la pregunta, la lista y los mensajes salen solo de quienes dijeron «Sí, obvio» (se puede cambiar el filtro) y arriba hay un bloque «Asistencia» (van, no van, aún no saben, sin responder, y las personas que suman las que van).
- **Inscripciones:** cada inscripción muestra su etiqueta de asistencia (Va a asistir / No va / Aún no sabe) y hay un filtro «Asistencia» (incluye «Sin responder»). API: `?attendance=yes|no|maybe|none` y campo `attendance` en la lista.
- **Estadísticas:** grupo «Asistencia» en la pestaña Estadísticas. Pruebas: `apps/events` 42.
- **Pendiente:** desplegar (incluye migración con conversión de datos; respaldar antes).

### Eventos: agregar personas desde las usuarias de la página
- «Agregar persona» ahora busca entre las usuarias activas (nombre, correo o WhatsApp, sin tildes) con `GET /api/admin/events/<id>/find-members/`; al elegir una, el servidor toma de su cuenta el nombre y el WhatsApp (no lo que mande el navegador) y enlaza la inscripción a su usuaria. No permite repetirla en el mismo evento. Si no está en la página, «Escribirla a mano» conserva el modo anterior. Las respuestas del formulario siguen siendo manuales. Pendiente: desplegar (sin migraciones).

### Mi tarjeta: QR y código del día, y descuento directo al escanear
- **QR y código diarios:** el QR (`issue_token`, firma sin hora + fecha de Bogotá) y el código de 6 dígitos son los mismos todo el día y cambian a la medianoche de Bogotá; los de ayer responden «vencido». `expires_in` ahora son los segundos hasta medianoche. En `/mi-tarjeta` se quitó la barra y la renovación cada 90 s (solo se vuelve a pedir al cambiar el día).
- **Descuento directo:** nuevo `POST /api/portal/businesses/<id>/redeem/` (`RedeemView`) con `{token | code}`: valida y registra el canje en un paso. `/portal/escanear` ya no muestra la previsualización: al leer el QR o pulsar «Aplicar descuento» con el código se aplica y sale «¡Descuento aplicado!». Se mantiene «una vez al día por emprendimiento» (restricción de base de datos). Los endpoints `redeem/preview/` y `redeem/confirm/` siguen existiendo en el servidor (sin uso en la página) por compatibilidad.
- **Pruebas:** `apps/portal` 85 (nuevas: mismo QR/código todo el día y cambio al siguiente; canje directo). Frontend sin cambios de pruebas.
- **Pendiente:** desplegar. Al desplegar, los QR/códigos vigentes se reemplazan por los del día en cuanto cada usuaria abre su tarjeta. Sin migraciones.

### Eventos: pestaña «Resumen y mensajes» (listas por sede para WhatsApp)
Pedido a partir del evento «Cierre de año – Abrazo de Tribu» (listas de asistentes de Cali y de Palmira).
- **Qué hace** (`/admin/eventos` → evento → «Resumen y mensajes»): se elige por qué campo de opciones separar (ej. «En qué sede»), qué respuestas cuentan (ej. «Asistirán?» = «Sí») y qué campo numérico cuenta personas. Muestra totales por campo numérico (general y por grupo), genera un mensaje de WhatsApp por grupo (editable, «Copiar» y «Abrir en WhatsApp») y lista aparte a quienes quedaron fuera («Aún no sé», «No»). Las rechazadas nunca cuentan; opción de contar solo aprobadas.
- **Backend:** `apps/events/summary.py` y acción `GET /api/admin/events/<id>/summary/` (mismo permiso «ver» de eventos; solo lee). Pruebas en `apps/events/test_summary.py`.
- **Frontend:** `components/events/EventSummary.vue`, `utils/eventSummary.ts` (arma el texto) con `tests/utils/eventSummary.test.ts`, `eventsService.summary`.
- **Agregar y corregir personas a mano** (misma pestaña, sección «Personas»): «Agregar persona» crea una inscripción aprobada sin formulario (WhatsApp opcional, nota «Agregada por el equipo»); «Editar» cambia nombre, WhatsApp y respuestas (p. ej. poner «No» en «Asistirán?» para quien ya no va, o pasar a «Sí» a quien estaba en «Aún no sé») y el resumen se recalcula; «Eliminar» solo con permiso de borrar. Endpoints `POST /api/admin/events/<id>/add-person/` y `POST /api/admin/event-registrations/<id>/edit-person/` (permiso «editar» de eventos; `clean_team_entry` en `registration.py`). Solo campos de Sí/No, opciones, número y texto; archivos y opciones del sistema no se editan a mano.
- **Pendiente:** desplegar (backend y frontend). Sin migraciones.

---

## 2026-12-06

### Estadísticas por módulo en la analítica y los reportes mensuales, con control de despliegues
- **Qué se ve** (`/admin/analytics` → «Estadísticas por módulo», con flechas de mes; solo Super Admin): por módulo, visitas y personas (de la analítica de páginas), lo que hacen las usuarias dentro y lo que gestiona el equipo. Blog, Noticias, Festejos, Alimentación, Eventos, Portal, Información de interés, Directorio, Cuentas repetidas, Tesorería (entradas y salidas del mes) y Préstamos (prestado, recibido, en mora). Código en `apps/core/module_stats.py`.
- **Datos nuevos que empiezan a guardarse al desplegar:** `core.UsageEvent` (toques en WhatsApp, Llamar, Compartir y Copiar del directorio, toques en WhatsApp o enlace de información de interés, felicitaciones de festejos compartidas; no guarda quién) vía `POST /api/analytics/event/` con lista cerrada de acciones, y `directorio.SearchMiss` (lo que se buscó en el directorio sin resultados, sin quién ni números de teléfono). Antes del despliegue esos contadores salen en 0.
- **Reportes mensuales:** los reportes nuevos guardan `modules` y `deployments` y suman un párrafo por módulo y uno de «Despliegues» (fecha y hora de Colombia, servidor o página, qué cambió). Los reportes ya generados no se recalculan: al abrirlos se muestran las estadísticas por módulo con los datos de ese mes.
- **Control de despliegues:** `core.Deployment` + comando `registrar_despliegue`; `deploy-backend.sh` y `deploy-frontend.sh` lo llaman solos al terminar (el resumen es el último cambio que no empiece por «Historial»). La migración `core/0016` carga los despliegues desde el 3 de noviembre con la hora aproximada (marcados con «≈»); antes de esa fecha no hay registro.
- **Privacidad:** la analítica de páginas ya no guarda lo que sigue al «?» en `/directorio` ni `/informacion`.
- **Desplegado 2026-12-06 ~14:38 UTC** (`4317c35`, servidor y página); migraciones access 0006, core 0014–0016 y directorio 0001–0003. Respaldos: `/root/backup-pre-directorio-estadisticas-20261206-1438.sql` y `/root/backup-frontend-pre-directorio-estadisticas-20261206-1438.tar.gz`. El `deploy-backend.sh` del servidor se reemplazó por el del repo (el anterior quedó en `/root/deploy-backend.sh.antes-20261206-1438`). Este fue el primer despliegue anotado automáticamente. `directorio_module` quedó apagado.
- **Pendiente:** activar `directorio_module` en `/admin/lanzamiento` (conviene antes cargar contactos con «Cargar una lista»).

### Directorio de contactos (domiciliarios, sillas y mesas, motocarros...)
Decidido con la usuaria: cualquier usuaria aprobada agrega contactos con revisión del equipo; hay «yo también lo recomiendo»; solo lo ven usuarias aprobadas.
- **Backend (`apps/directorio`, migraciones `directorio.0001/0002`, `access.0006`, `core.0014` con el flag `directorio_module`):** `ContactCategory` (sembradas: Domicilios y mensajería, Transporte y motocarros, Alquiler de sillas y mesas, Fiestas y decoración, Comida y repostería, Fotografía y video, Cuidado de niños, Salud y bienestar, Hogar y reparaciones, Otros), `Contact` (nombre, teléfono normalizado a +57…, qué ofrece, ciudad, notas, estado) y `Recommendation`. Un mismo número no puede estar dos veces (salvo rechazados): restricción de base de datos y aviso claro.
- **Buscador:** sin tildes y por partes de palabra («domicil» encuentra «domiciliario»), todas las palabras deben aparecer en nombre, servicio, ciudad, notas o categoría; un número (con o sin espacios) busca por teléfono. Filtros por categoría y ciudad, orden (más recomendados, A–Z, recientes) y 12/24/48 por página; las categorías muestran cuántos contactos tiene cada una para la búsqueda actual. Todo queda en la dirección (se puede compartir y recargar).
- **Pegar desde WhatsApp:** `utils/sharedContact.ts` lee «Nombre
+57 300…», «*Nombre* 300-111-2233», tarjetas vCard y chats exportados, y rellena el formulario. El equipo puede **cargar una lista** pegada (`/admin/directorio` → «Cargar una lista»): se revisa y se publica de una vez; repetidos y números inválidos se saltan y se explican.
- **Compartir por WhatsApp:** cada tarjeta tiene «Compartir» (abre WhatsApp para elegir a quién enviárselo) y «Copiar el mensaje»; el texto (`contactShareMessage` en `utils/sharedContact.ts`) dice «Desde la página de Tribu Paridas te recomiendo a *Nombre*, qué ofrece (ciudad), puedes escribirle al +57… y cuántas mamás lo recomiendan» (sin enlace: WhatsApp ya vuelve tocable el número). Ojo: al compartir, el teléfono sale de la tribu.
- **Analítica sin búsquedas:** la analítica guardaba la dirección completa; en `/directorio` y `/informacion` lo que sigue al «?» es lo que la persona busca (nombres, teléfonos), así que ahora solo se guarda la página (`utils/analyticsPath.ts` y `strip_private_params` en el servidor).
- **Reglas:** quien envía lo recomienda; máx. 10 pendientes y 15 envíos/h; editar un contacto ya revisado lo devuelve a revisión; rechazar exige motivo; antes del lanzamiento la API responde 404 salvo al equipo; la fusión de cuentas mueve contactos y recomendaciones.
- **Frontend:** `/directorio`, `/admin/directorio` (revisión, lista y categorías), módulo de madrina «Directorio de contactos», enlace en el menú y en «Comunidad» del panel.
- **Pruebas:** 23 del módulo y frontend 97; recorrido en navegador (celular y escritorio) con 34 contactos de ejemplo sin errores de consola.
- **Al desplegar:** respaldo; `migrate`; dar el módulo a las madrinas que lo administren; activar `directorio_module` en `/admin/lanzamiento`.

### Menú del panel admin por categorías
- `components/layout/AdminSidebar.vue` ahora agrupa los 20 enlaces en desplegables: **Comunidad** (Usuarios, Cuentas repetidas, Membresías, Emprendimientos, Portal de emprendimientos, Categorías), **Contenido** (Blog, Noticias, Información de interés, Alimentación complementaria), **Eventos y festejos**, **Dinero** (Tesorería, Préstamos) y **Sistema** (Madrinas, Lanzamiento, Analítica, Reportes, Historial, Ajustes). El Dashboard queda suelto arriba.
- Quien no tiene acceso a nada de un grupo no lo ve (madrinas, tesorería, préstamos y lo del Super Admin siguen igual). Se abre solo el grupo de la página actual; los demás se recuerdan en el navegador. Cerrado, el grupo muestra la suma de pendientes (usuarios por revisar, blogs en revisión, publicaciones de interés por revisar).
- La definición vive en `utils/adminMenu.ts` (con tests): para sumar una página al panel, agregarla ahí.
- Pruebas: frontend 87; recorrido en navegador (escritorio y celular) sin errores de consola. Solo frontend.
- **Desplegado 2026-12-06** (solo frontend). Respaldo previo en el droplet: `/root/backup-frontend-pre-menu-*.tar.gz`.

### Módulo «Información de interés» (empleo, alquileres, colegios, TV para niños) 
Decidido con la usuaria: publican el equipo y las usuarias (estas con aprobación) y solo lo ven usuarias aprobadas.
- **Backend (`apps/informacion`, migraciones `informacion.0001/0002`, `access.0005`, `core.0013` con el flag `informacion_module`):** `InfoCategory` (sembradas: Ofertas de trabajo, Inmuebles en alquiler, Colegios y jardines, TV y contenido para niños, Otros; el equipo crea más), `InfoPost` (título, descripción, ciudad/barrio, valor en texto libre, contacto, enlace, vence el, estado por revisar/publicada/rechazada) e `InfoImage` (hasta 5 fotos con nombre aleatorio). API `/api/info/` (usuarias) y `/api/admin/info/` (equipo, módulo de madrina `informacion`).
- **Reglas:** el equipo con «agregar» publica directo; las usuarias quedan «por revisar» (máx. 5 pendientes, 10 envíos/h); editar algo ya revisado lo devuelve a revisión; rechazar exige motivo (lo ve la autora); lo vencido deja de verse; la fusión de cuentas mueve las publicaciones. Antes del lanzamiento la API responde 404 salvo al equipo.
- **Frontend:** `/informacion` (lista con categorías y búsqueda, «Publicar», «Mis publicaciones»), `/informacion/<id>` (fotos, WhatsApp, enlace; la autora edita o elimina) y `/admin/informacion` (revisión y categorías). Enlace «Información de interés» en el menú (solo con sesión y lanzado).
- **Pruebas:** backend `informacion`, `users`, `access`: pasan en SQLite; frontend 81; recorrido en navegador (celular y panel) sin errores de consola.
- **Desplegado 2026-12-06 ~12:40 UTC** (`aeecdc7`, backend y frontend); migraciones access 0005, core 0013, informacion 0001/0002. Respaldos: `/root/backup-pre-informacion-20261206-1239.sql` y `/root/backup-frontend-pre-informacion-20261206-1239.tar.gz`. `informacion_module` quedó apagado.
- **Pendiente:** dar el módulo a las madrinas que lo administren (`/admin/madrinas`) y activarlo en `/admin/lanzamiento`.
- No incluye: avisos al equipo cuando llega una publicación (se ven en el contador «Por revisar» del panel), comentarios ni «me interesa».

## 2026-12-05

### Festejos en calendario y fusión de cuentas repetidas
- **Calendario:** `/festejos` suma «Calendario» (mes y año, solo aprobados) y `/admin/festejos` suma «Año» y la cuadrícula del mes (tocar un día filtra la lista). `components/festejos/FestejosCalendar.vue` y `FestejosOverview.vue`, `utils/festejosCalendar.ts`. API: `scope=year` (solo genera el año actual y los vecinos; no se aprueba un año entero). `generator.py` ahora crea en bloque.
- **Cuentas repetidas** (`/admin/duplicados`, solo Super Admin; decidido: revisión una por una, la sobrante se desactiva): sugiere por WhatsApp, nombre completo o cédula; comparación lado a lado, elección por dato (incluido el correo para entrar) y «no son la misma persona». `apps/users/duplicates.py`, migración `users/0012_fusion_de_cuentas` (`User.merged_into`, `UserMerge`, `DuplicateDismissal`). No borra nada: lo que choca con algo único se queda en la cuenta retirada; `UserMerge.details` guarda lo anterior. No hay «deshacer» en pantalla.
- **Al sumar un módulo que apunte a usuarias:** clasificar la relación en `MOVES` / `HISTORY` (hay un test que falla si falta).
- **Conteo en producción antes de fusionar:** 297 cuentas; 34 parejas con el mismo WhatsApp y 27 con el mismo nombre; 5 hijos repetidos dentro de una cuenta (la fusión no revisa duplicados dentro de una misma cuenta).
- **Pruebas:** backend completo en Postgres 16: 450 pasan (antes del último ajuste de nombres de hijos); frontend 78. Recorrido en navegador sin errores de consola.
- **Desplegado 2026-12-05 ~16:00 UTC** (`dff502c`, backend y frontend); migración users 0012. Respaldos: `/root/backup-pre-calendario-fusion-20261205-1600.sql` y `/root/backup-frontend-pre-calendario-fusion-20261205-1600.tar.gz`. Al desplegar había 39 parejas sugeridas (22 con dos o más coincidencias) y ninguna fusión hecha.

### Corrección: el visor de recetarios no mostraba el PDF — desplegado (`5d78684`)
La usuaria vio «No pudimos mostrar el recetario aquí» en el celular. Reproducido en producción.
- **Causa 1:** nginx entrega el worker `.mjs` de pdf.js como `application/octet-stream` y el navegador no lo ejecuta (fallaba para todos). Ahora se importa con `?worker&url` y se publica como `.js` (`vite.worker.format = "es"`).
- **Causa 2 (a quien entra por `www.`):** la API entrega la URL del PDF sin `www` y `/media/` no manda CORS. `utils/sameSiteUrl.ts` pide el archivo en el dominio de la página (visor, «Abrir» y «Descargar»).
- **Pruebas:** frontend 76 pasan; frontend nuevo contra la API y el PDF reales, con y sin `www`, perfil de celular: el recetario de 60 páginas se dibuja sin errores.
- Solo requiere desplegar el frontend (sin cambios en backend ni nginx).

### Módulo de Préstamos (créditos)
Pedido por la usuaria: monto, cuotas, interés total repartido por cuota, días de pago, detalle en la cuenta de quien recibe con subida de comprobantes, y acceso solo Super Admin y designados. Decidido: **separado de la Tesorería** (no mueve sus saldos) y con **lista de acceso propia**.
- **Backend (`apps/prestamos`, migraciones `prestamos.0001` y `core.0012` con el flag `prestamos_module`):** `Loan`, `Installment` (capital e interés en pesos enteros; el sobrante va en la última), `Payment` (por revisar / aprobado / rechazado / anulado) y `PrestamosAccess` (ver + crear, aprobar, editar, anular). Lo pagado por cuota se calcula aplicando los pagos aprobados en orden. Con pagos ya no cambia el plan, solo las fechas. Nada se borra.
- **API:** `/api/admin/loans/` (administración) y `/api/me/loans/` (solo lo propio; hasta 3 comprobantes por revisar por préstamo, 20 envíos/h). Comprobantes en `PRIVATE_MEDIA_ROOT`.
- **Flag:** apagado = solo el Super Admin (quien recibe el préstamo tampoco lo ve); activado = designados y deudoras.
- **Frontend:** `/admin/prestamos` (`components/prestamos/`) y `/dashboard/prestamos` («Mis préstamos» en el menú de la cuenta de quien tiene uno).
- **Pruebas:** Postgres 16, `prestamos`, `tesoreria`, `events`, `core`, `users`, `access` y `portal`: 268 pasan. Frontend: 74 pasan. Recorrido en navegador (Edge) con base temporal, incluido celular, sin errores de consola.
- **Desplegado 2026-12-05 ~15:01 UTC** (`3d1002d`, backend y frontend); migraciones core 0012 y prestamos 0001. Respaldos en el droplet: `/root/backup-pre-prestamos-20261205-1501.sql`, `/root/backup-frontend-pre-prestamos-20261205-1501.tar.gz` y `/root/backup-private-pre-prestamos-20261205-1501.tar.gz` (comprobantes). `prestamos_module` quedó apagado; `tesoreria_module` ya estaba activado.
- **Pendiente:** dar accesos a préstamos y activar `prestamos_module` en `/admin/lanzamiento`.
- No incluye: intereses de mora, avisos automáticos de cuotas ni descarga a Excel.

### Módulo de Tesorería (dinero de la tribu)
Decidido con la usuaria: solo entra el Super Admin y quien se autorice (ser administradora no basta); los pagos de eventos entran al verificarlos; primera versión con comprobantes, Excel, balance por evento y confirmación de saldos.
- **Backend (`apps/tesoreria`, migraciones `tesoreria.0001` y `core.0011` con el flag `tesoreria_module`):** `Account` (quién lo tiene, entidad, saldo inicial), `Movement` (entrada, salida, traslado; no se borra, se anula con motivo), `BalanceConfirmation` y `TesoreriaAccess` (ver + registrar / editar / anular). API en `/api/admin/treasury/`. No se registra en el admin de Django.
- **Flag:** apagado = solo el Super Admin; activado = también las personas autorizadas. No hay nada público.
- **Comprobantes privados:** se guardan en `backend/private/` (`PRIVATE_MEDIA_ROOT`), fuera de `/media`, y se descargan por la API con permiso.
- **Eventos:** «Verificar pago» pregunta a qué cuenta llegó (a quien puede registrar); si no, el pago queda en Tesorería → Eventos «por registrar» (incluye los verificados antes). Rechazar el comprobante anula la entrada.
- **Frontend:** `/admin/tesoreria` (`components/tesoreria/`, middleware `tesoreria.ts`, `authStore.treasury`).
- **Corregido (ya pasaba antes):** en el panel, la campana de avisos (solo admin) daba 403 a quien no es administradora y mostraba la página de error al entrar directo; ahora solo se carga para admins.
- **Pruebas:** backend en SQLite 429 pasan y falla la de `analytics` ya conocida; en Postgres 16, `tesoreria`, `events`, `core`, `users` y `access`: 172 pasan. Frontend: 72 pasan. Recorrido en navegador (Edge) con base temporal sin errores de consola.
- **Desplegado 2026-12-05 ~14:07 UTC** (`a0225e5`, backend y frontend); migraciones core 0011 y tesoreria 0001. Respaldos: `/root/backup-pre-tesoreria-20261205-1407.sql` y `/root/backup-frontend-pre-tesoreria-20261205-1407.tar.gz`. Carpeta `backend/private/` creada (solo el usuario del servicio) y probada la escritura.
- **Pendiente:** crear las cuentas, dar accesos y activar `tesoreria_module` en `/admin/lanzamiento` (quedó apagado). En el servidor no hay respaldos automáticos: al respaldar a mano hay que incluir `backend/private/` (`pg_dump` no incluye archivos).

## 2026-11-17

### Alimentación Complementaria: «Recetarios PDF» y categoría «Familia / adultos»
Para subir recetarios que no siguen el formato de receta (cada PDF con diseño distinto): se sube el archivo y se muestra en un visor dentro de la página. Sigue tras el flag `alimentacion_module` (no cambia el lanzamiento). Sin desplegar; requiere `migrate`.
- **Backend:** modelo `Cookbook` (título, descripción, `pdf`, portada opcional, categoría de edad opcional, `status`), migraciones `0003_cookbook` y `0004_seed_family_age` (crea la edad «Familia / adultos», slug `familia-adultos`, con `get_or_create`). `validate_pdf_file` en `core/validators.py` (máx. `MAX_PDF_UPLOAD_SIZE_MB` = 10, igual que nginx `client_max_body_size 10M`; revisa extensión y firma `%PDF-`). API pública `/api/alimentacion/recetarios/` y admin `/api/alimentacion/admin/recetarios/` (+ `pdf/` POST/DELETE, `publish`, `reorder`, `image`). No se puede publicar sin PDF; quitar el PDF devuelve a borrador. Acciones en `ActivityLog` (`alimentacion_cookbook_*`).
- **Frontend:** pestaña «Recetarios PDF» en `/admin/alimentacion` (`CookbooksAdmin.vue`), pestaña «Recetarios» en `/alimentacion-complementaria` y visor `/alimentacion-complementaria/recetarios/[slug]` (iframe + botones «Abrir en pantalla completa» y «Descargar»; en celulares el iframe puede no mostrarse, por eso los botones).
- Tests: 368 backend (SQLite temporal) y 65 frontend en verde.
- Pendiente: subir los 20 PDF desde el admin y revisar el visor en producción (los PDF los sirve nginx en `/media/`; si se cambia el límite de 10MB, cambiar también nginx).

---

## 2026-11-08

### Módulo Alimentación Complementaria (oculto tras `alimentacion_module`)
Guía y recetas para mamás que inician la alimentación de su bebé. **Desplegar oculto**: el flag nace sin fecha, se programa en `/admin/lanzamiento`. Sin desplegar todavía (requiere `migrate`; sacar respaldo antes).

**Backend (`apps/alimentacion`, migraciones `0001` modelos + `0002` catálogos iniciales, `core/0009` flag, `access/0003`)**
- Modelos: `AgeRange`, `Allergen`, `MealType` (catálogos editables), `GuideArticle`, `Recipe`, `RecipeIngredient`, `RecipeStep`, `FoodItem`, `SafetyContent` (un solo registro), `FavoriteRecipe`. Todos con `created_at/updated_at`; los de contenido con `status` `draft|published`.
- Siembra: solo edades (6-8, 9-11, 12+ meses) y tipos (puré, trozos/BLW, desayuno, almuerzo, snack). **Alérgenos sin sembrar.**
- API pública `/api/alimentacion/{recetas,guias,alimentos,seguridad,catalogos}/` (lectura abierta, solo publicado; `?preview=1` muestra borradores al equipo del módulo) y con sesión `favoritos/` y `recetas/<slug>/favorito/`. Filtros `q` (sin tildes, incluye ingredientes), `edad`, `tipo`, `sin_alergeno` (excluye recetas con esos alérgenos).
- Admin `/api/alimentacion/admin/{recetas,guias,alimentos,edades,alergenos,tipos}/` + `seguridad/`: CRUD, `publish`/`unpublish`, `reorder`, `image`. Permisos con el esquema de madrinas: nuevo módulo `alimentacion` en `ModuleAccess`; publicar = «aprobar» (una madrina sin ese permiso solo guarda borradores). Todo cambio en `ActivityLog` (`alimentacion_<recurso>_<verbo>`). Contenido HTML sanitizado con `blog/sanitize.py`.
- Flag apagado → la API responde 404 a visitantes y usuarias; administradoras y madrinas del módulo la ven. Cuentas sin aprobar o «solo portal» no pueden usar favoritos (`/api/alimentacion/` se sumó a las lecturas públicas en `portal/authentication.py`).
- `python manage.py seed_alimentacion_demo`: 4 registros «BORRADOR DE PRUEBA» sin contenido médico. **No correr en producción.**

**Frontend**
- Rutas: `/alimentacion-complementaria` (pestañas Recetas con buscador en tiempo real sin tildes y filtros edad/tipo/«sin alérgeno», Guía, Alimentos, Seguridad), `/alimentacion-complementaria/[slug]` (receta), `/guias/[slug]`, `/favoritos` (privada). SEO propio con `usePageSeo` (title, description, canonical, Open Graph), compartir por WhatsApp, favoritos con corazón, aviso médico fijo (`MedicalDisclaimer`).
- Panel `/admin/alimentacion` (pestañas Recetas, Guías, Alimentos, Seguridad, Catálogos): crear/editar, ocultar/publicar, ordenar con ↑↓, vista previa y eliminar; imagen con compresión en el cliente. Enlace en `AdminSidebar` y módulo en `/admin/madrinas`.
- Menú: ítem nuevo «Alimentación Complementaria» junto a Noticias (escritorio y móvil). Con el flag apagado muestra «¡Próximamente!» y no navega; el equipo del módulo entra con la etiqueta «Oculto al público». **Nota:** el badge no existía en el código previo; el enlace antiguo del submenú Blog (`/blog?category=alimentacion`) se conserva (son artículos del blog).
- `featureFlags.ts` suma `isAlimentacionLive`; `middleware/alimentacion.ts` redirige a `/` si no está lanzado.

**Pruebas:** backend `apps/alimentacion` 37 pasan (flag apagado/encendido/programado, borradores y vista previa, búsqueda sin tildes, filtros, favoritos y su privacidad, cuentas sin aprobar/portal, permisos de escritura y de publicar, ActivityLog, validación de imagen, catálogos protegidos); suite completa con SQLite: solo falla `test_analytics_summary_aggregates_data` (intermitente conocido). Frontend: 65 pasan (`--pool=threads`; el pool por defecto da `spawn EPERM` en este entorno) y `nuxi build` compila (`MSYS_NO_PATHCONV=1`). No se probó con Postgres/Docker ni se recorrió en navegador.

**Pendiente / a decidir**
- Contenido real y la sección de Seguridad: los carga el equipo tras revisión de un profesional (el flag no debe activarse antes).
- SEO en SPA: las vistas previas de WhatsApp/Facebook no leen las meta (etapa posterior: prerender o nginx).
- Plan semanal (fase 2) no implementado. Las imágenes subidas y luego reemplazadas se borran, pero no hay limpieza de huérfanos si se elimina un registro.
- Recorrido en navegador (móvil 390 px) y prueba de subida de imagen real con HEIC.

---

## 2026-10-27

### Activar ≠ aprobar: usuarias del Excel activas y registro abierto con aprobación
Antes `is_active` hacía de "aprobada" (una cuenta inactiva ni siquiera podía iniciar sesión). Ahora son dos cosas (`User.is_approved`, migración `users/0009`):
- **Activa** = puede iniciar sesión. **Aprobada** = un admin confirmó que pertenece al grupo de WhatsApp.
- **Usuarias del Excel (`pending_registration`)**: quedan **activas y aprobadas** (el importador `importar_excel` ya las crea así) pero siguen sin contraseña: deben registrarse con su correo para activarla. Así sus festejos (cumpleaños de mamás y bebés) ya se generan y se ven. La migración convirtió a todas las que existían (92 en desarrollo).
- **Registro nuevo**: la cuenta nace **activa pero sin aprobar**. Al iniciar sesión solo ve `/acceso-pendiente` ("debes pertenecer al grupo de WhatsApp…") con el botón *Avisar al equipo que quiero entrar* (`POST /api/me/request-access/`, notificación `access_request` para los admin), un enlace a WhatsApp (si se configura `NUXT_PUBLIC_ACCESS_WHATSAPP`) y "Ya me aprobaron, entrar". Durante la ventana de lanzamiento de registro abierto sigue quedando aprobada de una vez.
- **Se impone en el servidor** (`apps/portal/authentication.py`): una cuenta sin aprobar solo usa `/api/auth|me|feature-flags|analytics` y lee lo público como visitante (no ve noticias privadas); todo lo demás responde 403 `not_approved`. El frontend la redirige a `/acceso-pendiente` desde cualquier ruta (`middleware/auth.global.ts`).
- **Admin**: en `/admin/users` el botón es ahora **Aprobar / Quitar aprobación** (aprobar también activa la cuenta, p. ej. las del portal); filtros "Por aprobar" y "Aprobados"; las madrinas con permiso "aprobar" siguen pudiendo. Queda en `ActivityLog` (`user_approved`/`user_unapproved`). Festejos, reportes, tarjeta/QR y membresías usan `is_approved`.
- **Migración de datos**: Excel pendientes → activas+aprobadas; cuentas de usuarias que esperaban aprobación (estaban inactivas) → activas pero **sin aprobar** (verán el aviso); cuentas de portal inactivas y admins no cambian. Ojo: una cuenta que un admin había desactivado a propósito queda igual que una que esperaba (activa, sin aprobar).
- Pruebas: backend **completo en verde**; recorrido en Chrome (registro → aviso → solicitar acceso → admin aprueba → entra; Excel sin contraseña no entra hasta registrarse y luego entra directo). Capturas en `Stephania/recorrido-aprobacion-2026-10-27/`.
- **Ajustes generales** (`SiteSetting`, migración `core/0008`, `/admin/ajustes`): cualquier admin cambia el **WhatsApp para solicitar el acceso** (con código de país, validado; vacío = se oculta el botón) sin desplegar. `GET /api/site-settings/` es público (lo lee la pantalla de acceso pendiente, también las cuentas sin aprobar); `PATCH` solo `is_staff` y queda en el historial (`site_setting_changed`). Reemplaza la variable de entorno que había planeado. Para sumar otro ajuste general basta agregarlo a `SITE_SETTING_KEYS` en `apps/core/models.py`.
- **Pendiente:** cargar el número en `/admin/ajustes` tras desplegar; al desplegar a producción hay que correr `migrate` (afecta a todas las cuentas) y sacar respaldo antes.

### Portal de emprendimientos + Mi tarjeta (descuento por QR)
Módulo nuevo `portal_module` (FeatureFlag: migración `core/0007`, API con `PortalModuleLive`, `isPortalLive` en `stores/featureFlags.ts`, enlaces del menú y páginas con redirección; el equipo admin lo ve siempre). Programable en `/admin/lanzamiento`.

**Cuentas y roles**
- `User.account_type`: `member` (usuaria de la página, las existentes) o `portal` (solo `/portal`). Se enforza en el servidor: `apps/portal/authentication.py` (`PortalAwareJWTAuthentication`) deja a una cuenta portal usar solo `/api/auth|me|portal|feature-flags|analytics` y leer `businesses|categories`. Registro en `/portal/registro` (`POST /api/auth/register-portal/`): queda inactiva hasta que un admin la apruebe. La cuenta pide el cambio con `POST /api/me/request-member-conversion/` (notificación al admin) y un admin la pasa con `POST /api/admin/users/<id>/convert_to_member/` (botón en `/admin/users`).
- `BusinessOwner(usuaria, emprendimiento, rol)`: varias personas por emprendimiento aprobado; **dueña** (gestiona todo) y **vendedora** (escanea y ve estadísticas). La migración `portal/0002` da acceso de dueña a los `Business.owner` actuales no-admin. Se asigna desde `/admin/duenas` (`/api/admin/business-owners/`), solo `is_staff`. Los permisos de los roles existentes no cambian.
- Aislamiento: toda vista cuelga de `/api/portal/businesses/<id>/…` y `PortalBusinessMixin` exige una fila `BusinessOwner` de ESE emprendimiento (si no, 404). Los hijos (FAQ, imágenes, opiniones, preguntas) se buscan siempre filtrando por el emprendimiento propio.

**Secciones del portal** (`/portal/*`): resumen, mi emprendimiento (edición libre, sin volver a "pending"; cada cambio queda en `BusinessChangeLog` con valor anterior y nuevo, visible en `/portal/historial`), imágenes (máx. 4, orden, principal = la primera, compresión en el navegador `utils/compressImage.ts` + validación del servidor), opiniones (solo lectura + respuesta pública `ReviewReply`), preguntas (responder), FAQ (crear/editar/ordenar/eliminar), Beneficio Tribu, estadísticas, usuarias y escanear.
- Beneficio (`BusinessBenefit`): porcentaje 1–100, condiciones, vigencia opcional. **Todo cambio vuelve a "pendiente"** y un admin lo aprueba en `/admin/duenas` (pestaña Beneficios); solo el aprobado y vigente se publica (`portal_benefit` en el detalle público) y se puede canjear. Queda en `ActivityLog` y en el historial del emprendimiento. Convive con los campos antiguos `benefit_*` de `Business` (no se tocaron).
- Opiniones: se quitó el `unique_together`; ahora **una por usuaria y emprendimiento por día** (día de Bogotá, validado en el servidor). `reviews/0003`.
- Usuarias (`/portal/usuarias`): nombre, teléfono y correo de quienes abrieron la tarjeta o canjearon **y aceptaron compartir datos**. Nunca la cédula, solo lectura, con búsqueda y paginación.

**Tarjeta y QR**
- `/mi-tarjeta`: QR dinámico (token firmado con `django.core.signing`, 90 s, sin datos personales; se dibuja en el cliente con `qrcode`) y código de respaldo de 6 dígitos (`CardCode`). Se renueva solo. Requiere: cuenta activa, membresía activa, **cédula registrada** y consentimiento (`DataSharingConsent`, versión y fecha, Ley 1581). Muestra nombre, estado y los beneficios de cada emprendimiento. Avisos a la usuaria (`MemberNotice`) cuando se le aplica un descuento.
- Escáner (`/portal/escanear`, `QrScanner.vue`: `BarcodeDetector` o `jsqr`; requiere HTTPS) o escribir el código. `redeem/preview` valida firma/vencimiento, cuenta, membresía, consentimiento, beneficio vigente y que no haya canje hoy; devuelve un `ticket` firmado (3 min) y `redeem/confirm` crea `DiscountRedemption`. Mensajes: "Código vencido", "Cuenta inactiva", "Descuento ya usado hoy", etc. Una vez al día por usuaria y emprendimiento (día de Bogotá), garantizado por restricción única en la base. Limitado a 30/min (`ScopedRateThrottle`). Cada canje queda en `ActivityLog` y en la tabla de canjes.
- Visitas: `POST /api/businesses/<id>/card-visit/` al abrir la tarjeta pública (deduplicada 30 min; no cuentan las del propio equipo ni se generan antes del lanzamiento).
- **Membresías** (`/admin/membresias`): todas las cuentas aprobadas son activas por defecto (sin fila = activa); un admin puede suspender o reactivar.

**Pruebas:** backend en Docker **282 pasan** (55 nuevas en `apps/portal/tests.py`: permisos, aislamiento cambiando el ID, vendedora vs. dueña, token vencido/alterado/de otro emprendimiento, canje duplicado, membresía, consentimiento, bloqueo de cuentas portal con JWT real, flag antes/después del lanzamiento). Frontend: ver abajo.
- Archivos clave: `backend/apps/portal/*`, `core/migrations/0007`, `users/migrations/0008`, `reviews/migrations/0003`, `frontend/pages/portal/*`, `pages/mi-tarjeta.vue`, `pages/admin/{duenas,membresias}.vue`, `stores/portal.ts`, `middleware/{portal,member-card}.ts`, `layouts/portal.vue`.
- **Recorrido en Chrome (Playwright, 28 pasos con capturas en `Stephania/recorrido-portal-2026-10-27/`):** registro portal → cuenta inactiva no entra → admin aprueba y asigna → dueña en `/portal` (beneficio 150% bloqueado, beneficio pendiente, edición, 2 FAQ, imagen principal, historial) → admin aprueba beneficio → usuaria acepta consentimiento y ve QR + código + beneficio → detalle público con beneficio y FAQ → en móvil la dueña valida por código, aplica el descuento y el segundo intento del día se bloquea ("Descuento ya usado hoy"), código inválido → la usuaria ve el aviso → lista de usuarias sin cédula → una usuaria sin acceso no entra a `/portal`. Todo OK.
- **Bug encontrado y corregido en el recorrido:** `usePortalBusiness` cargaba datos durante `setup` y las páginas usaban variables declaradas después (error de inicialización → pantalla 500 en `/portal/escanear` y cargas vacías en otras). Ahora la primera carga va en `onMounted`. Aviso: en dev, la primera visita a una página con dependencias nuevas (`qrcode`, `jsqr`) recarga Vite una vez.
- No se probó: lectura de QR con cámara real (se validó el flujo por código), HTTPS ni producción. Datos de prueba (`qa.*`, "QA Negocio") eliminados y el interruptor `portal_module` quedó sin forzar.
- **Pendiente / a decidir:** el texto legal del consentimiento lo debe aprobar la usuaria del proyecto; el throttle usa la caché local (con 2 workers de Gunicorn el límite efectivo es el doble); no se recorrió en navegador ni se probó la cámara real (necesita HTTPS); no está desplegado a producción; la lista de usuarias del portal no muestra la cédula por decisión (solo el QR identifica); nada que ver con una app `products` (no existe).

---

## 2026-10-12

### Categorías del blog en el menú principal
- Migración `blog/0008_seed_menu_categories`: crea Encuentros, Fit, Lecturas, 12-24+, Iniciativas Sociales, Las Encendidas y Embarazo (no toca ni renombra las existentes).
- `AppNavbar.vue`: `BLOG_SUBMENU` con las 11 categorías en orden (escritorio y móvil), cada una enlaza a `/blog?category=<slug>`. "Alimentación Complementaria" usa `alimentacion` y "Vacunas" usa `salud-y-vacunas`; "Embarazo" pasó de filtrar por **etapa** a filtrar por **categoría** (posts solo con la etapa Embarazo ya no salen en ese enlace).

### Festejos: panel en el administrador
- Nueva página `/admin/festejos` (aprobar, editar, eliminar, agregar, con filtros de semana/mes, estado y tipo). La página pública `/festejos` quedó **solo de lectura** y siempre pide `?approved=1` (incluso para admins).
- `Festejo.photo` (migración `festejos/0002`): imagen opcional al crear/editar un festejo manual (campo de escritura `image`, multipart). La tarjeta usa esa imagen, luego la del hijo/a y luego la foto de la mamá.

### Usuarios: filtros rápidos
- `GET /api/admin/users/summary/` (conteos) y filtro `has_excel_data` (`users/filters.py`; la marca es `member_profile.form_submitted_at`, que solo llena la importación).
- Chips en `/admin/users`: Todos, Inactivos / por aprobar, Activos, Sin registrarse, Datos del Excel.

### Panel de la usuaria
- `DashboardSidebar.vue` ahora tiene "Volver al inicio" (se quitó el enlace suelto de `dashboard/settings.vue`).
- Iconos nuevos en `AppIcon.vue` (`file-text`, `newspaper`, `gift`, `calendar`, `shield`, `upload`); antes Blog y Noticias mostraban un punto porque sus iconos no existían.

### Madrinas (accesos por módulo)
- App `apps/access`: `ModuleAccess` (usuaria + módulo `blog|usuarios|festejos` + agregar/aprobar/editar/eliminar; en el blog, categorías). Las **administradoras (`is_staff`) conservan acceso total sin filas**; una madrina solo tiene lo asignado.
- Gestión solo Super Admin: `/admin/madrinas` (frontend) y `GET /api/admin/madrinas/`, `PUT|DELETE /api/admin/madrinas/<user_id>/`. No se puede asignar a administradoras.
- Aplicado en: **blog** (ver/aprobar/rechazar/editar/eliminar solo en sus categorías; con "agregar" publica sin revisión en ellas; elimina comentarios de sus categorías; `BlogComment.can_delete` lo calcula el servidor), **festejos** y **usuarios** (activar = aprobar, datos = editar; nunca cuentas de administradoras; crear cuentas y cambiar roles siguen siendo del Super Admin).
- Frontend: `auth.ts` (`isMadrina`, `hasModule`, `can`), middleware `admin.ts` por `meta.module`, `AdminSidebar.vue` filtra enlaces, `AppNavbar.vue` muestra "Mi panel".
- No se agregó interruptor de lanzamiento: es una herramienta del Super Admin, no un módulo visible para las usuarias (excepción a la regla de módulos nuevos).
- Pendiente: conectar **emprendimientos** y **noticias** (aún solo `IsAdminUser`); el caché de acceso es por petición (cada request trae una usuaria nueva); notificaciones del admin siguen solo para administradoras.

### Pruebas
- Backend en Docker: **226 pasan** (17 nuevas en `apps/access/tests.py`, más las de festejos con imagen, filtros de usuarios y categorías del menú). Frontend: 15 pasan y `nuxt build` compila. No se recorrió en navegador.
- Commit `a025ad3` subido a `main` y **desplegado a producción el 2026-10-12** (backend con `migrate`: blog 0008, festejos 0002, access 0001; frontend con `deploy-frontend.sh`). Antes se sacó un respaldo de la base de producción. Verificado: sitio y API responden, 18 categorías de blog activas, endpoints nuevos exigen sesión.
- Detalle conocido (anterior a este cambio): en producción nginx manda `/admin/` a Django, así que abrir o recargar por URL cualquier página `/admin/...` del panel cae en el login de Django; funciona entrando desde el menú "Panel admin" (navegación interna).

---

## 2026-10-10 (madrugada)

### Aviso "tenemos información nueva para ti" (datos precargados del Excel)
- Nuevo `User.needs_data_confirmation` (+ `data_confirmed_at`). La migración `users/0007` marcó a las **154 cuentas** que ya traen datos del Excel (incluida `arboledastephania@gmail.com`); el importador (`importar_excel`) marca a quien cree o complete y no vuelve a preguntar a quien ya confirmó.
- Al ingresar sale un modal cálido ("¡Hola, {nombre}! 💛 Estamos organizando la tribu…") con 4 pestañas ya rellenas (datos, ubicación —muestra lo que escribió en el Excel—, festejos con hijos/embarazo, "Cuéntanos de ti"). Puede corregir y **Confirmar mis datos** (`PATCH /api/me/` con `confirm_data: true`), o **Más tarde** (se oculta esa sesión y vuelve a salir al próximo ingreso). Se confirma una sola vez; no se puede apagar por otro medio.
- Archivos: `components/profile/ProfileConfirmModal.vue` (montado en `app.vue`), `users/serializers.py`, `users/migrations/0007`.

### Comentarios del blog: responder, reaccionar, fotos, editar y eliminar
- **Responder** (un nivel; responder a una respuesta cuelga del comentario principal), **me gusta** (uno por persona, alterna), **foto** opcional (JPG/PNG/WEBP ≤5MB, nombre de archivo aleatorio; un comentario puede ser solo foto), **editar** solo la autora (texto y foto; queda "· editado"), **eliminar** la autora o un admin (se van también sus respuestas). Un admin **no** puede editar comentarios ajenos; su eliminación queda en el historial (`blog_comment_deleted`).
- API: `GET/POST /api/blog/<slug>/comments/` (principales con `replies`, `like_count`, `liked_by_me`, `image`), `PATCH/DELETE …/comments/<id>/`, `POST …/comments/<id>/like/`. Leer sigue siendo público; escribir/reaccionar exige sesión. Migración `blog/0005`.
- Frontend: `BlogCommentItem.vue` (reescrito), `CommentComposer.vue`, `pages/blog/[slug].vue`.

### Categoría "Desahogos"
- Nueva categoría de blog `desahogos` (migración `blog/0006`), la **única** donde cualquier persona registrada publica **sin aprobación**: queda `PUBLISHED` con fecha de hoy y se registra en el historial (`blog_post_published_open`). En las demás categorías sigue "en revisión". El servidor decide el estado (no se puede forzar desde el cliente) y los no-admin ya no pueden marcar `featured`.
- El formulario de "Nuevo blog" avisa qué pasa según la categoría elegida, y el mensaje final dice si quedó publicado o en revisión. Constante `OPEN_CATEGORY_SLUG` en `blog/models.py`.

### Pruebas
- Backend en Docker (Postgres): **182 tests pasan**. Frontend: 15 pasan y `nuxi build` compila.
- Recorrido en Chrome: modal (aparece, precarga, "Más tarde", confirmar, no reaparece), comentario con foto, respuesta, like, edición, eliminación por admin y formulario con Desahogos. Capturas 40–62 en `Stephania/recorrido-2026-10-10/`. Datos de prueba eliminados.
- Pendiente: notificar a la autora cuando alguien responde o reacciona; listado de moderación de comentarios en el admin (hoy se elimina desde el propio artículo); publicar un desahogo completo desde la interfaz no se probó en el navegador (sí por API).

---

## 2026-10-10 (noche)

### Registro y perfil con más datos, fotos y ficha de admin
- **Obligatorios al registrarse:** nombre, apellido, **cédula**, teléfono (el mismo WhatsApp de siempre), correo y contraseña. El cumpleaños dejó de ser obligatorio.
- **Opcionales, en pestañas:** Ubicación (departamento, ciudad, dirección), Festejos (cumpleaños, hijos, embarazo) y "Cuéntanos de ti" (las preguntas abiertas del Excel, ahora editables por la usuaria).
- **Cédula:** única (se normaliza: `1.234.567-8` = `12345678`), solo la ven la usuaria y el equipo admin, nunca aparece en endpoints públicos. Una vez guardada solo la cambia un admin. Las cuentas precargadas del Excel pueden reclamarla al registrarse.
- **Fotos:** foto de la madre (`POST/DELETE /api/me/photo/`) y una por hijo (`/api/me/children/<id>/photo/`), con nombres de archivo aleatorios. Se ven en: comentarios del blog (la de la madre, pública), festejos (la del hijo/a en sus festejos, la de la madre en su cumpleaños), menú de usuario y ficha admin. Se suben desde "Mi perfil" (en el registro no, porque la cuenta aún no tiene sesión).
- **Admin de usuarios:** la tabla muestra avatar, teléfono, cédula y ciudad; "Ver ficha" abre un modal con pestañas en tres columnas y las preguntas abiertas en solo lectura (con contador de respuestas). La búsqueda incluye cédula, teléfono y ciudad.
- **Migración:** `users/0006_profile_contact_and_photos`. Las cuentas existentes quedan con los campos nuevos vacíos.
- Archivos clave: `users/{models,serializers,views,urls}.py`, `composables/useProfileQuestions.ts`, `components/profile/*`, `components/ui/UserAvatar.vue`, `pages/login.vue`, `pages/dashboard/settings.vue`, `pages/admin/users.vue`.
- Tests: backend 149 pasan (nuevos de cédula, obligatorios, fotos, permisos, comentarios y festejos); frontend 15 pasan y `nuxi build` compila. No se probó en un navegador.
- Pendientes: las fotos se sirven desde `/media/` (URL aleatoria pero no autenticada: la de los hijos no es realmente privada si alguien tiene el enlace); mostrar la foto también en preguntas/opiniones de emprendimientos; decidir si el admin puede subir fotos por otra persona; las opciones de "¿Cómo estás?" son texto libre.

### Cédula "medio obligatoria" y prueba en Docker (misma noche)
- La **cédula pasó a opcional** en el registro, con el aviso: *si quieres acceder a descuentos y promociones exclusivas para la tribu, debes registrar tu cédula*. Obligatorios quedan: nombre, apellido, teléfono, correo y contraseña. El aviso también sale en "Mi perfil" mientras no tenga cédula, y en la ficha admin el campo dice "Sin cédula (sin acceso a descuentos)". Sigue siendo única cuando se escribe; varias cuentas pueden quedar sin cédula.
- **Prueba en Docker (Postgres 16):** migraciones `news/0002` y `users/0006` aplicadas sobre la base real (3 noticias → privadas; 208 cuentas con cédula vacía); `makemigrations --check` sin cambios; 152 tests pasan.
- **Recorrido en Chrome (Playwright, 20 pasos, todos OK):** visitante (inicio, noticias públicas, emprendimientos, blog, "Inicia sesión" para preguntar/opinar/comentar, festejos/admin/perfil privados), registro con pestañas (desktop y celular), perfil con fotos, comentario con foto, festejos con fotos, ficha admin y formulario de noticias con visibilidad. Capturas en `Stephania/recorrido-2026-10-10/`.
- **Bugs encontrados y corregidos:** (1) el comentario recién publicado devolvía la foto con URL relativa (se veía rota) → ahora absoluta, con test; (2) en "Mi perfil" el botón de borrar hijo quedaba debajo de la foto → reordenado.
- Nota del entorno: el servidor de desarrollo del contenedor `frontend` no detecta archivos/componentes nuevos; hay que reiniciarlo (`docker compose restart frontend`) después de crear componentes.
- Datos de prueba (cuentas `qa.*`, noticia y blog "QA …", 2 festejos generados) fueron eliminados y el interruptor de festejos quedó oculto como estaba.
- Pendiente: en celular la pestaña "Cuéntanos de ti" queda fuera de la vista hasta deslizar; las imágenes de los blogs existentes no cargan en el entorno de desarrollo (faltan archivos en `media`).

---

## 2026-10-10 (tarde)

### Sitio abierto: lectura pública, escritura con sesión
Antes todo el sitio exigía sesión. Ahora:

| Sección | Sin sesión | Con sesión |
|---|---|---|
| Inicio `/` | Público (noticias públicas) | Noticias públicas + privadas |
| Emprendimientos (listado y detalle, contacto incluido) | Lee todo | Pregunta, opina, favoritos, crea emprendimiento |
| Blog (listado, detalle, imagen, comentarios) | Lee todo | Comenta y envía blogs (quedan en revisión) |
| Preguntas y opiniones de un emprendimiento | Solo lectura | Escribir |
| Noticias | Solo públicas, activas y vigentes | Públicas y privadas |
| Festejos | Nada | Con sesión y con el interruptor de lanzamiento |
| `/dashboard`, `/admin`, `/registro` | Nada | Según rol |

- Backend: emprendimientos, categorías, blog (posts, categorías, etapas, comentarios), preguntas y opiniones pasan a lectura abierta. `IsAdminOrCreateOnly` ahora exige sesión para crear (antes dejaba pasar cualquier POST). `/api/feature-flags/` se puede leer sin sesión para que los visitantes sepan si el blog ya está lanzado.
- Frontend: `middleware/auth.global.ts` pasa de "todo cerrado salvo /login" a una lista de prefijos privados (`/dashboard`, `/admin`, `/festejos`, `/registro`). El home ya no redirige al login, el menú se muestra a visitantes, y en el detalle del emprendimiento las preguntas y opiniones muestran "Inicia sesión para…" con regreso a la misma página.
- Sin cambios: crear emprendimientos sigue exigiendo sesión; el registro sigue quedando inactivo hasta que un admin apruebe.
- Tests: se actualizaron los que exigían 401 en lecturas y se agregaron los de lectura anónima y escritura bloqueada. Backend 124 pasan; falla `test_analytics_summary_aggregates_data` de forma intermitente por empates de `created_at` en Windows (ya existía). Frontend: 15 pasan y `nuxi build` compila.
- Pendientes: SSR para buscadores y vistas previas (hoy es SPA); revisar que `/media/` se sirva sin sesión en producción; el menú de visitantes solo tiene "Iniciar sesión" (no hay botón directo de registro).

---

## 2026-10-10 (mañana)

### Noticias: campo obligatorio de visibilidad (público / privado)
- Nuevo campo `News.visibility` (`public` | `private`), **obligatorio** y sin valor por defecto: quien crea la noticia debe elegir.
- Migración `news/0002_news_visibility`: las noticias que ya existían quedan **privadas**.
- Significado: **pública** = la ve cualquiera, incluso sin iniciar sesión; **privada** = solo con sesión iniciada.
- API (`apps/news/views.py`): `list`, `retrieve` y `active` son de lectura abierta. Sin sesión solo devuelve noticias públicas, activas y vigentes; con sesión, todas (como antes). Escribir sigue siendo solo del equipo admin.
- Frontend: selector obligatorio "Visibilidad" en `NewsForm.vue`, etiqueta Pública/Privada en `admin/news.vue`, tipo `NewsVisibility`, y `/noticias` pasa a ser ruta pública en `middleware/auth.global.ts`.
- Tests nuevos en `apps/news/tests.py`.
- Pendiente: revisar que las imágenes de `/media/` se sirvan sin sesión en producción; decidir si el carrusel de la portada (`/`) también debe abrirse al público (hoy `/` exige sesión).

### Festejos dentro de la función de lanzamiento
- Nuevo interruptor `festejos_module` (migración `core/0006_seed_festejos_module_flag`), programable en `/admin/lanzamiento`.
- Antes del lanzamiento: la API devuelve lista vacía y no genera festejos para usuarias; el enlace del menú, la página `/festejos` y el banner de datos faltantes quedan ocultos. El equipo admin los ve siempre.
- Tests en `apps/festejos/tests.py` y `tests/stores/featureFlags.test.ts`.
- Pendiente: el formulario de datos (cumpleaños, hijos) sigue visible en registro y ajustes; su texto menciona "festejos".

### Commits creados
- `a79bbea` Módulo de festejos y datos de perfil de las usuarias
- `7711f07` Importador del Excel de inscripción
- `d58fb82` Reportes mensuales de la plataforma
- Los cambios de lanzamiento de festejos y de visibilidad de noticias siguen **sin commitear**.

### Revisión y análisis
- Cómo se generan los festejos: `logic.py` calcula fechas (mesversarios 1–11, cumpleaños, semana lunes–domingo) y `generator.py` crea registros de forma idempotente al consultar o con `calcular_festejos`. Quedan **pendientes de aprobar** por un admin.
- Pendientes detectados: cron para `calcular_festejos` y `reporte_mensual`, revisar `TIME_ZONE`, correr tests con Postgres (Docker estaba apagado; se probó con SQLite), documentar festejos/importador/reportes en el README.

### Editor de texto enriquecido en el Blog
- Nuevo `components/ui/RichTextEditor.vue` (sin dependencias, `contenteditable`): negrita, cursiva, subrayado, título/subtítulo, viñetas, lista numerada, cita, enlace, imagen y quitar formato. Se usa en `BlogForm.vue` en lugar del textarea.
- El contenido ahora se guarda como HTML. Backend: `apps/blog/sanitize.py` (lista cerrada de etiquetas) aplicado en `BlogPostWriteSerializer.validate_content`; nuevo endpoint `POST /api/blog/upload-image/` (autenticado) que guarda en `media/blog/content/`.
- Vista del artículo (`pages/blog/[slug].vue`) renderiza con `contentToHtml` (`utils/richText.ts`); los artículos antiguos en texto plano se siguen viendo bien. Estilos `.rich-content` en `main.css`.
- Tests: `apps/blog/tests.py` (68 en verde, SQLite) y `tests/utils/richText.test.ts`.
- Pendiente: las imágenes subidas y luego borradas del editor quedan huérfanas en `media/`; probar el editor en navegador (no se pudo en esta sesión) y en móvil.

### Conversión automática de HEIC (fotos de iPhone)
- `utils/compressImage.ts`: `isHeic`, `convertHeicToJpeg` (librería `heic2any`, carga diferida) y `ACCEPT_IMAGES`. `compressImage` convierte HEIC→JPEG y luego reduce/comprime (WEBP, lado mayor 1600 px), así el peso final queda bajo el límite de 5 MB del servidor.
- Ahora pasan por `compressImage`: `ImageUploader`, `CommentComposer`, foto de perfil (`dashboard/settings`), foto de hijos (`FestejosDataForm`), editor del blog y galería del portal. Todos los inputs aceptan `.heic/.heif`.
- Tests en `tests/utils/compressImage.test.ts`. Pendiente: probar con una foto HEIC real en navegador (Chrome/Firefox y Safari); el backend sigue sin aceptar HEIC (la conversión es solo en el cliente).

---

## 2026-11-02

### Blog: "me gusta" del artículo y contador de lecturas (visibles en el admin)
- **Me gusta:** modelo `BlogPostLike` (una por persona, con sesión) y `POST /api/blog/{slug}/like/` (pone/quita). Botón con corazón en `pages/blog/[slug].vue`; sin sesión lleva al login.
- **Lecturas:** modelo `BlogPostRead` (una por persona). `POST /api/blog/{slug}/read/` se llama al abrir el artículo y otra vez tras **60 s con la pestaña visible**; **el servidor mide el tiempo** desde la primera llamada (`READ_MIN_SECONDS`), así que no se puede inflar llamando varias veces. Solo cuentan personas con sesión, una vez cada una; quien solo abrió y salió queda registrado pero no suma.
- API: `likes_count` y `reads_count` en lista y detalle; `liked_by_me` en detalle. En la lista se usan `Count(..., distinct=True)` para que no se multipliquen con los comentarios.
- Se ve en el blog ("N personas lo han leído") y en el panel `/admin/blog` (columnas **Me gusta** y **Leídos**). En el admin de Django: columnas en Publicaciones y listados de quién dio me gusta / quién abrió y quién leyó.
- Migración `blog/0009_post_likes_and_reads`. Tests en `apps/blog/tests.py` (73 en verde con SQLite).
- No es un módulo nuevo: usa el flag `blog_module` existente (el gate pasa por `blog_post_for`), no se creó otro.
- Pendiente: las visitas sin sesión (blogs públicos) no cuentan como lectura; si se quiere, habría que identificarlas con un id anónimo en el navegador. Probar el temporizador en navegador real.

### Festejos: fotos grandes y imagen de felicitación para compartir
- `FestejoCard.vue`: en las tarjetas de la semana la foto ahora ocupa todo el ancho de la tarjeta (cuadrada); en las compactas (cumpleaños del mes) pasa de 40 a 64 px. Sin foto se muestra el ícono grande.
- Botón **Compartir felicitación**: `utils/festejoCard.ts` dibuja con `<canvas>` una imagen 1080×1350 (fondo vainilla/nude, marco dorado, logo, "¡Feliz cumpleaños!" / "¡Feliz mesversario!", foto circular grande, nombre, edad o meses y fecha — sin fecha de nacimiento). En celular abre la hoja de compartir con la imagen (WhatsApp, Instagram…); si el dispositivo no puede compartir archivos, la descarga como PNG.
- La foto se baja con `fetch` (blob) para no contaminar el canvas; si falla, la imagen sale con la inicial del nombre.
- Se quitó una propiedad `photo` duplicada en el tipo `Festejo`. Tests: `tests/utils/festejoCard.test.ts`.
- No cambia el flag `festejos_module` (es una mejora de un módulo existente).
- Pendiente: probar en navegador/celular real (el dibujo del canvas, fuentes y la hoja de compartir no se pudieron ver aquí); confirmar que `/media/` responde con cabeceras CORS cuando front y API están en orígenes distintos.

### Revisión de vista móvil (390 px) y ajustes de menús
- Se revisaron en un navegador a 390 px 17 páginas (inicio, blog, festejos, noticias, emprendimientos, login, panel admin, mi cuenta). Se detectó desborde horizontal en `/admin/users` (la fila de filtros ensanchaba toda la página a 652 px) y `/admin/businesses` (botón del encabezado).
- **Menú del panel admin y de "Mi cuenta" en celular:** ahora va plegado con botón de hamburguesa (como el del portal y el de la página de inicio) y queda fijo arriba; antes la lista completa ocupaba casi toda la primera pantalla. `AdminSidebar.vue`, `DashboardSidebar.vue`. En escritorio no cambia.
- **Menú de la página (celular):** "Blog" ahora es un botón que despliega "Todos los blogs" y las categorías al tocarlo; antes la lista de "Blog por categoría" estaba siempre abierta debajo. `AppNavbar.vue`. En escritorio ya era un desplegable al hacer clic.
- Encabezados de admin (blog, emprendimientos, categorías, noticias) y filtros de usuarios pasan a varias líneas en vez de apretarse; `min-w-0` en los layouts admin y mi cuenta.
- `/admin/blog` en celular: cada blog es una tarjeta (título, estado, ♥ / lecturas / comentarios y botones); en escritorio las columnas Me gusta, Leídos y Comentarios se unieron en "Actividad" para que no empujen los botones fuera de la tabla.
- Festejos: la foto grande usa proporción 4:3 en celular (cuadrada desde `sm`); fechas con solo la primera letra en mayúscula ("Jueves, 5 de noviembre").
- Pendiente: otras tablas del admin (usuarios, noticias, emprendimientos, membresías) siguen con scroll horizontal dentro de su tarjeta en celular; revisar con datos reales.

### Registro abierto: todas entran activas y quedan "pendientes de revisar"; eliminar usuarios
- **Registro:** quien se registra por su cuenta queda **activa y aprobada** (inicia sesión y usa toda la página, sin esperar), y marcada `User.needs_review = True` → en el panel admin aparece como **"Pendiente de revisar"**. Migración `users/0010_user_needs_review`. Se retiró la "ventana de lanzamiento" de 24 h (`is_open_registration_window`), ya innecesaria.
- Cuentas precargadas del Excel que no estaban aprobadas también entran activas y pendientes de revisar al registrarse; las que ya estaban aprobadas no cambian.
- **Panel `/admin/users`:** nuevo filtro **Pendientes de revisar** (con contador; el contador del menú lateral ahora cuenta estas), etiqueta en la columna Estado y botón **Marcar revisada** (queda en el historial como `user_reviewed`). Aprobar o "Quitar aprobación" también cierra la revisión. "Quitar aprobación" sigue funcionando como freno (la persona ve el aviso de `/acceso-pendiente`) para quien no esté en el grupo de WhatsApp.
- **Eliminar usuarios:** `DELETE /api/admin/users/{id}/` + botón **Eliminar** con confirmación. Borra la cuenta y lo suyo en cascada (comentarios, favoritos, hijos...). No se puede con la propia cuenta ni con administradoras/superadmin (hay que quitarles el rol antes); si tiene contenido protegido (p. ej. blogs que escribió) responde 409 con el aviso "desactívala o quítale la aprobación". Permiso del módulo `usuarios`, acción "eliminar" (administradoras, o madrinas con ese permiso). Queda registrado como `user_deleted`.
- Textos: mensaje de registro y aviso de fotos en `login.vue` ya no hablan de esperar aprobación.
- Tests en `apps/users/tests.py`. Los de "cuenta sin aprobar" se conservan simulando que un admin quitó la aprobación.
- Pendiente: las usuarias que ya estaban registradas "por aprobar" siguen así (no se migraron); se pueden aprobar desde el filtro "Por aprobar". En celular la tabla de usuarios sigue con scroll horizontal, así que los botones quedan a la derecha.

## 2026-11-02 (noche)

### Portal de emprendedores: los beneficios ya registrados no se veían en la tarjeta
Se hicieron dos recorridos completos en un navegador (entorno local aparte, con datos de prueba): **A) creo mi emprendimiento desde cero** (registro → Emprendimientos → "Crear emprendimiento" con beneficio tribu → aprobación del admin → acceso al portal) y **B) ya tengo mi emprendimiento** (dueña con beneficio registrado → portal → Beneficio Tribu → aprobación → usuaria ve su tarjeta → canje por código). Capturas en `C:\Proyectos\Stephania\recorrido-beneficios-2026-11-02`.

**Causa:** existen dos beneficios distintos. El *registrado* (campos `tribe_benefit`, `benefit_type`, `benefit_detail` del perfil) y el *Beneficio Tribu del portal* (`BusinessBenefit`, con % y aprobación del admin). Mi tarjeta y el portal solo conocían el segundo; el listado solo el primero.

**Corregido:**
- **Mi tarjeta → "Tus beneficios":** ahora lista también los beneficios registrados (emprendimientos aprobados con `tribe_benefit`) con su tipo ("Envío gratis", "Descuento"...) y detalle, sin repetir los que ya tienen descuento del portal. Los del portal siguen mostrando su % (se aplican con el QR); `GET /api/me/card/` devuelve `kind: "discount" | "registered"`. Texto aclaratorio bajo el título.
- **Tarjeta del listado:** `BusinessListSerializer.portal_benefit_percentage` (solo si está aprobado, vigente y el portal ya fue lanzado; `select_related("benefit")` evita consultas extra). La insignia queda "Beneficio Tribu · 15%".
- **Portal → Beneficio Tribu:** la dueña ve el beneficio que ya tenía registrado y el formulario parte de él (si el texto trae "10%" se sugiere ese %). El portal devuelve `tribe_benefit/benefit_type/benefit_detail` en solo lectura. `utils/benefit.ts`.
- Tests: `apps/portal/tests.py` (4 nuevos; portal + emprendimientos: 68 en verde con SQLite) y `tests/utils/benefit.test.ts`.

**Verificado en el recorrido (sin cambios):** registro (mensaje "tu cuenta ya está activa"), creación con modal, aprobación y asignación de dueña, escaneo/código → vista previa → "¡Descuento aplicado!" → aviso en Mi tarjeta, y vista de celular.

**Pendiente / a considerar:**
- Los beneficios registrados no se pueden canjear con QR (no tienen %); la dueña debe enviarlos a revisión como Beneficio Tribu del portal. Se podría preguntarles por WhatsApp o migrarlos automáticamente cuando el texto trae un %.
- Los beneficios registrados que aún no están aprobados como Beneficio Tribu del portal se siguen mostrando en el detalle del emprendimiento como antes.
- Sin desplegar.

### Migración automática de beneficios registrados al portal
- Nuevo comando `python manage.py migrar_beneficios_registrados [--dry-run]` (`apps/portal/management/commands/`). Convierte en **Beneficio Tribu del portal aprobado** el beneficio registrado de los emprendimientos aprobados cuyo tipo es **Descuento** y cuyo detalle trae **un único porcentaje** (`services.percentage_from_text`); las condiciones quedan con el texto original. Así salen con su % en el listado y en Mi tarjeta y se pueden aplicar con QR/código.
- No toca: emprendimientos que ya tienen beneficio del portal (sin importar su estado), los que no son "Descuento" (envío gratis, precio especial...), los de texto sin % o con varios % distintos (ambiguo), ni los no aprobados. Es idempotente y deja una entrada `benefits_migrated` en el historial. Los que se quedan fuera siguen visibles como "beneficio registrado".
- Tests en `apps/portal/tests.py`.

### Registro del portal en dos pasos (`/portal/registro`): cuenta activa + emprendimiento en espera
Cambio de diseño pedido: quien entra directo a `/portal/registro` ya no queda esperando a que un admin active su cuenta; se registra y publica su emprendimiento en un solo flujo.
- **Paso 1 "Tus datos"** (nombre, apellido, correo, WhatsApp, contraseña, con validación) → **Siguiente** → **Paso 2 "Tu emprendimiento"**: `BusinessForm` con `minimal-required` (obligatorios: nombre, logo, descripción, categoría, departamento, ciudad y WhatsApp; el resto opcional). Si algo falla en la cuenta (ej. correo repetido) vuelve al paso 1 con el aviso.
- **Backend** `POST /api/auth/register-portal/` (multipart, datos del negocio con prefijo `business_`): crea en una transacción la cuenta (**activa y aprobada**, tipo portal, `needs_review=True` → aparece "Pendiente de revisar" en Usuarios), el emprendimiento (**en espera**, `owner`=ella) y su acceso de **dueña**. Devuelve tokens: entra de una vez, sin pasar por el login. Aviso a los admin ("creó el emprendimiento «X»: pendiente de aprobar"). `tribe_recommended` no lo puede fijar quien se registra. Límite 10 registros/hora (`portal_register`).
- **Pantalla final:** "¡Listo! «X» quedó en espera. Será revisado en 1 o 2 días hábiles" + botón **WhatsApp** al número de Admin → Ajustes con mensaje predeterminado ("Hola, acabo de crear mi emprendimiento «X» por el portal… ¿me ayudas a aprobarlo, por favor?", con su nombre y correo) + "Entrar a mi portal". `utils/whatsapp.ts`.
- **Portal con emprendimiento en espera:** `portal_membership`, `/portal/me` (ahora con `status`) y `has_portal_access` aceptan emprendimientos aprobados **y pendientes** (los rechazados no). Banner fijo "en espera de aprobación (1 a 2 días hábiles)" con el botón de WhatsApp (`PortalPendingBanner.vue`); sin enlace a la página pública mientras esté en espera; no se pueden aplicar descuentos hasta que se apruebe (`business_not_approved`).
- **Cuenta de portal = acceso a lo público, no a lo privado:** puede navegar inicio, emprendimientos, blog y noticias como un visitante (el servidor las trata como visitante en esas lecturas y deja leer `/api/site-settings/`); festejos, Mi tarjeta, comentar, favoritos, etc. siguen cerrados. Quitada la redirección que las mandaba siempre a `/portal`.
- Corregido: `authStore.setSession` no se exponía en la tienda (el registro lo necesita). El login ahora dice "Regístralo en el portal".
- Tests: portal (registro, mínimos obligatorios, acceso público/privado, pendiente vs rechazado, descuentos bloqueados), tienda de sesión. Recorrido completo en navegador con capturas en `C:\Proyectos\Stephania\recorrido-portal-registro-2026-11-03`.
- Pendiente: quien ya tiene cuenta de usuaria y quiere registrar un emprendimiento sigue usando "Crear emprendimiento" en Emprendimientos (y el admin le da acceso al portal); el formulario de ese modal todavía muestra "¿Recomendado por la tribu?" a cualquier usuaria (se puede ocultar igual que aquí).

### Corrección en producción: `/portal/registro` mandaba al login
- En producción nginx agrega la barra final (`/portal/registro/`) y la regla de "ruta pública" solo reconocía `/portal/registro`, así que quien entraba por el enlace caía en el login (en local no se veía). `utils/routePath.ts` (`normalizePath`, `isPrivatePath`) ahora compara las rutas sin barra final; el middleware `auth.global.ts` la usa también para `/acceso-pendiente`, `/login` y el área de portal. Tests en `tests/utils/routePath.test.ts` (con y sin barra, lo privado sigue privado).
- Lección: probar enlaces de producción con barra final; el recorrido local no detecta este tipo de fallo.

### Blog: madrinas cambian estado y autor; "Aprobar" visible en borradores
- **Estado:** el formulario de edición del blog solo mostraba Estado/Autor a administradoras. Ahora las madrinas con **Editar** ven el selector de Estado ("Publicado" solo si además tienen **Aprobar**; el servidor ya lo exigía en `perform_update`).
- **Nuevo permiso "Cambiar autor"** (solo módulo Blog) en Admin → Madrinas: campo `ModuleAccess.can_change_author` (migración `access/0002`), `can_change_blog_author()` en `access/services.py` (respeta categorías), expuesto como `module_access.blog.change_author`. `BlogPostWriteSerializer` ya no descarta el autor para esas madrinas (al editar y al crear). Nuevo `GET /api/blog/authors/` (admin o madrina con ese permiso) para llenar el selector sin depender del módulo Usuarios.
- **Listado `/admin/blog`:** el botón **Aprobar** aparece en posts en **borrador o en revisión** (Rechazar sigue solo en revisión).
- Tests en `apps/access/tests.py` (sin ejecutar: no hay Django/Docker activo en esta sesión; correr pytest antes de desplegar). Sin desplegar; requiere `migrate`.

### Portal: la dueña gestiona su equipo de vendedoras (`/portal/equipo`)
- La dueña agrega como **vendedora** a una persona **ya registrada** (por correo) y puede fijar una **duración en días**; vacío = sin vencimiento. Puede cambiar la duración, renovar un acceso vencido o quitar a la vendedora.
- **Backend:** `BusinessOwner.expires_at` (migración `portal/0003`). Al vencer, el acceso deja de valer (`services.active_access`, usado en `portal_membership`, `/portal/me` y `has_portal_access`): se aplica en cada petición, sin tarea programada. La cuenta de la persona no se desactiva, solo su acceso a ese emprendimiento. Endpoints `GET/POST /portal/businesses/<id>/team/` y `PATCH/DELETE …/team/<pk>/` (solo dueña, con `PortalBusinessMixin`); queda en el registro de actividad. Solo crea vendedoras, nunca dueñas; el admin sigue asignando dueñas.
- **Frontend:** `pages/portal/equipo.vue`, "Mi equipo" en `PortalSidebar`, `portalService.team/addSeller/updateSeller/removeSeller`.
- Sin FeatureFlag propio: amplía el portal ya lanzado. Tests nuevos en `apps/portal/tests.py` (171 pasan en `portal` + `users`). Requiere `migrate` al desplegar. Sin desplegar.

### Lector de QR: «Aplicar descuento a cliente externo» (activable desde Admin → Ajustes)
- **Admin → Ajustes generales:** interruptor «Descuento a cliente externo» (ajuste `external_discount_enabled`, guardado como "1"/"0" en `SiteSetting`; queda en el historial de actividad). **Apagado por defecto**: hay que activarlo para que aparezca.
- **Portal → Escanear:** con el ajuste activo aparece el botón «Aplicar descuento a cliente externo», que pide solo nombre y apellido y aplica el beneficio vigente del emprendimiento. Lo pueden usar dueñas y vendedoras.
- **Backend:** modelo `ExternalRedemption` (migración `portal/0004`), `POST /portal/businesses/<id>/redeem/external/` (`RedeemExternalView`, con `PortalBusinessMixin`). Responde 403 `external_disabled` si el ajuste está apagado y exige emprendimiento aprobado y beneficio vigente. Sin tope diario (no hay cuenta que identificar). Queda en el registro de actividad (`external_discount_redeemed`) y se cuenta aparte en Estadísticas (`external_redemptions`).
- Sin FeatureFlag propio: no es un módulo nuevo, es un ajuste del portal ya lanzado. Requiere `migrate`. Sin desplegar.

## 2026-11-27

### Portal: la dueña puede cambiar el logo de su emprendimiento
- `/portal/emprendimiento` no tenía campo de logo (se podía editar todo menos el logo). Se agregó `ImageUploader` circular que sube el logo apenas se elige (PATCH multipart a `/portal/businesses/<id>/`, que ya aceptaba `logo`); queda en el historial (`log_change`) como cualquier cambio.
- Archivos: `frontend/pages/portal/emprendimiento.vue`; test `test_owner_can_change_logo_from_portal` en `apps/portal/tests.py` (83 pasan en `portal`, SQLite).

### Login: «¿Olvidaste tu contraseña?» ofrece escribir por WhatsApp
- Tras avisar al equipo, aparece el botón «Escribir por WhatsApp» al número de **Admin → Ajustes** (`access_whatsapp`), con el mensaje ya redactado: quiere cambiar la contraseña + su correo. Sin número configurado, no aparece.
- Archivos: `frontend/utils/whatsapp.ts` (`passwordResetWhatsappMessage/Url`), `frontend/pages/login.vue`, test `frontend/tests/utils/whatsapp.test.ts`.
- Sin desplegar (solo frontend + test backend).

### Admin: eliminar emprendimientos y gestionar beneficios
- **Emprendimientos** (`/admin/businesses`): botón **Eliminar** con confirmación. Es un borrado definitivo, que se lleva imágenes, beneficio, accesos al portal, visitas, descuentos, reseñas y preguntas. Queda en el registro de actividad (`business_deleted_by_admin`). Para solo ocultarlo, se usa «Rechazar».
- **Beneficios** (`/admin/duenas` → Beneficios): **Nuevo beneficio** (buscar emprendimiento), **Editar** y **Eliminar**, además de **buscador** y **paginador** (20 por página). El contador de pendientes cuenta el total, no solo la página. Lo que crea o edita el admin queda **aprobado** de una vez. Un emprendimiento tiene un solo beneficio, así que si ya tiene uno se edita o se elimina. Eliminarlo no borra los descuentos ya aplicados. Todo queda en el historial del emprendimiento y en actividad.
- Backend: `AdminBenefitViewSet` pasa a `ModelViewSet` y `AdminBenefitSerializer` acepta `business` solo al crear. Se agregó `delete` en `AdminBusinessViewSet`. Tests: `test_admin_creates_edits_and_deletes_benefit` y `test_admin_can_delete_business_and_it_is_logged`.

### Base del módulo de Eventos + etiquetas en la lista de emprendimientos + datos para estadísticas
- Nueva app **`apps/events`** (`Event`, `EventParticipant`, migración `events/0001`), comando **`importar_inscritos_evento`** (cruce por nombre y WhatsApp, idempotente, `--dry-run`), `GET /api/admin/events/` y flag **`events_module`** (`core/0010`, apagado: todavía no hay nada visible para usuarias). Plan completo en `docs/MODULO_EVENTOS.md`.
- **Lista de emprendimientos del admin:** etiqueta del evento (ej. «Fest»), etiqueta **«Sin dueña»** (enlaza a `/admin/duenas`), filtro «Sin dueña» y selector de evento (`?has_owner=false`, `?event=<id>`).
- **Datos nuevos para estadísticas:** `portal.ContactClick` (clics en WhatsApp/Instagram/Facebook/web de la tarjeta pública, `POST /api/businesses/<id>/contact-click/`, migración `portal/0005`) y `User.signup_source` (origen `?ref=`/`?utm_source=` al registrarse, first-touch en `localStorage`; `plugins/signup-source.client.ts`, `utils/signupSource.ts`; migración `users/0011`).
- Tests: `apps/events/tests.py`, `frontend/tests/utils/signupSource.test.ts`.
- **Al desplegar:** `migrate` (core 0010, events 0001, portal 0005, users 0011) y luego cargar la lista del fest (ver `docs/MODULO_EVENTOS.md`).
- Nota de pruebas: `apps/core/tests.py::…analytics…` falla en SQLite también sin estos cambios (ordenamiento de `last_pages`). Hay que verificarlo en Postgres.
- **Desplegado 2026-11-28 ~04:00 UTC** (`063b814`, backend y frontend). Respaldo previo en el droplet: `/root/backup-pre-eventos-20261128-0403.sql`. Lista del fest cargada como evento «Festival de emprendimientos» (2026-11-28, etiqueta «Fest»): 34 inscritos, 23 enlazados. Monastika se desenlazó a mano porque el cruce la unió a «Odin artesanal» por el WhatsApp compartido de la responsable; lo explica la nota del inscrito. **Ojo:** si se vuelve a correr el comando, la enlazará de nuevo. 47 emprendimientos aprobados siguen sin dueña.

### Módulo de Eventos: alcance definido (solo planificación, sin código)
- Se acordó con la usuaria el flujo **banner de noticias → formulario de inscripción personalizable por evento** (campos creados desde `/admin`, comprobante de pago solo si el evento tiene cuota, inscripción de usuarias y visitantes con aprobación del admin, editable, pago revisado a mano, mensajes de WhatsApp solo como enlace `wa.me`). Detalle y orden de construcción en `docs/MODULO_EVENTOS.md` («Alcance acordado (2026-12-01)»).
- Pendiente: implementar (modelos `EventField`/`EventRegistration`, `News.event`, admin, formulario público, tests, flag `events_module`).

### Módulo de Eventos — paso 1: admin de eventos, constructor del formulario y bandeja de inscripciones
- **Backend (`apps/events`, migración `0002_inscripciones`):** `Event` suma `slug` (único; la migración rellena los eventos existentes), `registration_open`, `has_fee`, `fee_amount`, `payment_info` y `whatsapp_templates`. Modelos nuevos: `EventField` (campos del formulario: sí/no, elegir una, elegir varias, número, texto corto/largo, fecha, archivo), `EventRegistration` (usuaria o visitante, siempre nace «pendiente», `answers` por id de campo, `payment_status`, `payment_proof`, `edit_token` para que el visitante edite) y `EventRegistrationFile`.
- **API (solo equipo admin):** `/api/admin/events/` ahora es CRUD completo (con `registrations_count` y `pending_count`) y `POST …/<id>/fields/reorder/`; `/api/admin/event-fields/?event=<id>`; `/api/admin/event-registrations/` con filtros (`event`, `status`, `payment_status`, `search` por nombre o dígitos del WhatsApp) y acciones `approve`, `reject`, `verify-payment`, `reject-payment` (el pago solo se revisa si el evento tiene cuota y hay comprobante). El PATCH de una inscripción solo guarda `admin_notes`.
- **WhatsApp sin integración:** `services.whatsapp_messages()` arma los mensajes (plantilla del evento o la predeterminada, con `{nombre}`, `{evento}`, `{enlace}`); el admin los abre como enlace `wa.me` y el equipo los envía a mano. `is_events_module_live()` ya existe en `services.py` (aún sin uso: no hay nada público).
- **Frontend:** página `/admin/eventos` (`pages/admin/eventos.vue`) con pestañas Datos / Formulario / Inscripciones; componentes `components/events/` (`EventDetailsForm`, `EventFormBuilder`, `EventRegistrations`), `services/events.service.ts`, `types/events.ts` y enlace «Eventos» en `AdminSidebar`.
- **Tests:** `apps/events/tests.py` (CRUD y slug, validación y orden de campos, aprobación y flujo de pago, filtros y permisos, mensajes de WhatsApp, flag). Con SQLite temporal pasan los 10 de `events`; `apps/core/tests.py::…analytics…` sigue fallando en SQLite como antes.
- **Pendiente:** paso 2 (formulario público `/eventos/<slug>/inscripcion`, edición con token, subida del comprobante, límite de envíos y campo trampa anti-bots, flag en API y frontend), paso 3 (`News.event` y clic del banner), paso 4 (descarga a Excel) y el campo opcional «valor de la compra».
- **Al desplegar:** `migrate` (events 0002); respaldar la base antes. Sin cambios para usuarias: no hay nada público todavía.

### Módulo de Eventos — madrinas por evento
- Nuevo módulo de madrina **«Eventos»** (`ModuleAccess.Module.EVENTOS`, migración `access/0004_modulo_eventos`) con campo `events` (vacío = todos los eventos). Las acciones (agregar, aprobar, editar, eliminar) se marcan en `/admin/madrinas`.
- La API de eventos (`/api/admin/events/`, `event-fields`, `event-registrations`) pasó de `IsAdminUser` a permisos por módulo (`module_permission("eventos", …)`) y filtra por los eventos asignados (`events_scope`). Una madrina limitada a ciertos eventos no ve los demás (404) ni crea eventos nuevos; «aprobar» cubre aprobar/rechazar inscripciones y verificar pagos.
- Frontend: `AdminModule` suma `eventos`, `authStore.can(..., eventId)` y `canCreateEvents()`, enlace del menú y `MODULE_ROUTES` con `eventos`; `/admin/eventos` oculta botones según permiso.
- Tests: 4 nuevos en `apps/events/tests.py`. Backend (`events`, `access`, `alimentacion`, `festejos`): 100 pasan con SQLite temporal. `nuxt build` compila.
- **Al desplegar:** `migrate` (access 0004, events 0002) con respaldo previo.

### Módulo de Eventos — formulario público de inscripción y banner de noticias
- **API pública** (`apps/events/public_views.py`, validación en `registration.py`): `GET/POST /api/events/<slug>/registration/` y `GET/PATCH /api/events/registrations/<token>/`. Inscriben visitantes y cuentas (también sin aprobar y «solo portal»: se sumó `/api/events/` en `apps/portal/authentication.py`); una por cuenta; todo nace «pendiente» y cambiar los datos vuelve a «pendiente». Subir solo el comprobante (se puede con inscripciones cerradas) no quita la aprobación; verificado no se reemplaza; rechazada no se edita.
- **Seguridad:** límite de envíos (`event_register` 20/h, `event_edit` 60/h), campo trampa, archivos validados por contenido (imagen real o PDF) y guardados con nombre aleatorio. Los archivos quedan en `/media` (protegidos solo por el nombre no adivinable).
- **Noticias:** `News.event` (migración `news/0003`); `event_slug` solo se entrega si el formulario se puede abrir. Selector de evento en `NewsForm`; `components/news/NewsLink.vue` en la portada y `/noticias`.
- **Frontend:** `pages/eventos/[slug]/inscripcion.vue` (el campo del comprobante solo aparece con cuota), `isEventsLive` en el store y excepción de `/eventos/` en `auth.global.ts` para cuentas sin aprobar.
- **Corregido:** en `/admin/eventos`, aprobar una inscripción cerraba el detalle (la página volvía a mostrar el indicador de carga).
- **Tests:** `apps/events/test_public.py`. Recorrido en navegador (Edge) con base temporal: banner → inscripción → comprobante → aprobar y verificar pago en admin, sin errores de consola.
- **Pendiente:** descarga a Excel, estadísticas por evento, publicaciones/galería, valor de la compra.
- **Al desplegar:** respaldo; `migrate` (events 0002, access 0004, news 0003); revisar que `FRONTEND_URL` en producción incluya `/directorio` (de ahí salen los enlaces de WhatsApp); `events_module` sigue apagado hasta lanzarlo en `/admin/lanzamiento`.

### Módulo de Eventos — datos de la cuenta y campos con datos del sistema
- El formulario público toma nombre y WhatsApp de la cuenta con sesión (`prefill` en la API); a visitantes nunca se les devuelven datos.
- Tipos de campo nuevos (`apps/events/sources.py`, migración `events/0003`): **«Mi emprendimiento»** (solo los aprobados donde la persona es dueña: `Business.owner` o `BusinessOwner` con rol dueña; exige sesión), **«Emprendimiento del directorio»** y **«Categoría»**. Se guarda `{id, name}` y el servidor valida que la opción sea permitida.
- **Corregido antes de desplegar:** la migración `events/0002` fallaba en Postgres (índice `_like` del `slug` duplicado); SQLite no lo detectaba. Probada en Postgres 16 con eventos existentes.
- **Al desplegar:** `migrate` (events 0002 y 0003, access 0004, news 0003).
- Producción no definía `FRONTEND_URL` (los enlaces saldrían a `localhost`): `config/settings/prod.py` ahora usa `https://tribuparidas.com` por defecto.
- **Desplegado 2026-12-04 ~02:55 UTC** (`62635c0`, backend y frontend). Migraciones events 0002/0003, access 0004 y news 0003 aplicadas. Respaldos en el droplet: `/root/backup-pre-inscripciones-20261204-0252.sql` y `/root/backup-frontend-pre-inscripciones-20261204-0252.tar.gz`. `events_module` apagado: el formulario público responde 404 a visitantes.
- Nota (ya ocurría antes): entrar directo o recargar una URL `/admin/…` abre el login de Django, porque nginx manda `/admin/` al backend; hay que navegar desde el menú del sitio.

### Módulo de Eventos — «Recuerdos» (reseña y galería de eventos realizados)
- Decidido con la usuaria: publican el equipo/madrina y las usuarias con sesión (con aprobación); la sección se llama **Recuerdos**.
- **Backend** (`apps/events`, migración `events/0004_recuerdos`): `Event.show_memories` y `recap`; `EventMemory` (reseña de usuaria, nace pendiente) y `EventPhoto`. API en `memory_views.py`: `GET /api/events/memories/`, `GET/POST /api/events/<slug>/memories/` (máx. 6 fotos por envío, 3 envíos pendientes, `event_memory` 20/h), `/api/admin/event-photos/` y `/api/admin/event-memories/` (approve/reject). Las fotos se regeneran sin EXIF/ubicación (`photos.py`) y con nombre aleatorio. En público la autora sale como «Nombre I.».
- **Frontend:** `/eventos` y `/eventos/<slug>/recuerdos`, pestaña «Recuerdos» en `/admin/eventos` (`EventMemories.vue`), enlace «Eventos» en el menú (solo con el flag lanzado o para quien lo administra).
- **Tests:** `apps/events/test_memories.py`; recorrido en navegador (galería, envío, publicación, vista pública y campos con datos del sistema) sin errores.
- **Pendiente:** desplegar (respaldo + `migrate` events 0004).

### Recuerdos: me gusta, visibilidad y estadísticas; campos opcionales y ver contraseña
- **Recuerdos:** `Event.memories_visibility` (`public`/`private`, por defecto privado; privado = misma regla que las noticias privadas: aprobadas con cuenta de la página, equipo y madrina), `EventLike` y `POST/DELETE /api/events/<slug>/like/` (migración `events/0005`).
- **Estadísticas:** pestaña por evento en `/admin/eventos` (`GET /api/admin/events/<id>/stats/`, `apps/events/stats.py`): visitas al formulario y al recuerdo, inscripciones y pagos, resumen de respuestas, me gusta, reseñas, fotos y ranking de expositores en las fechas del evento.
- **Corregido (estaba en producción):** la analítica guardaba `?token=` de las inscripciones. Ahora se quita en el navegador y en el servidor, y `events/0006` limpia lo guardado.
- **Emprendimientos:** Instagram, Facebook, sitio web y horario ya no son obligatorios al crear (`BusinessForm.vue`).
- **Contraseñas:** componente `ui/PasswordInput.vue` con botón para mostrarla (login, registro, portal y cambio de contraseña).
- **Pendiente:** desplegar (respaldo + `migrate` events 0004–0006).
- **Desplegado 2026-12-04 ~12:38 UTC** (`752ddd7`, backend y frontend); migraciones events 0004–0006. Respaldos: `/root/backup-pre-recuerdos-20261204-1238.sql` y `/root/backup-frontend-pre-recuerdos-20261204-1238.tar.gz`. `events_module` ya estaba **activado** (desde 2026-12-03 22:09 hora Colombia), así que Recuerdos y los formularios quedaron visibles. Sin enlaces con token en la analítica tras la limpieza.

### Directorio de contactos: la página pasa a `/directorio-contactos`
- Cambia solo la dirección pública (antes `/directorio`). `/admin/directorio`, la API, el flag `directorio_module` y el módulo de madrina siguen igual.
- Archivos: `pages/directorio-contactos/`, enlaces del menú y del panel, `utils/routePath.ts`, `utils/analyticsPath.ts`, `apps/core/serializers.py` y `module_stats.py` (con sus tests).
- **Desplegado 2026-12-12.** En el servidor se quitó de nginx `rewrite ^/directorio/?(.*)$ /$1 permanent;` (atrapaba toda ruta que empieza por `/directorio`; copia en `/root/nginx-tribuparidas-20261212-1305.bak`). Los enlaces viejos `/directorio/...` del antiguo base path ya no redirigen a la raíz.

### Información de interés y Directorio: lectura pública hasta el 14 de diciembre de 2026
- Hasta `MODULES_PUBLIC_UNTIL` (por defecto `2026-12-14T00:00:00-05:00`) cualquiera puede **leer** `/informacion` y `/directorio-contactos` sin sesión (también cuentas sin aprobar o solo portal). Publicar, agregar, recomendar y «lo mío» siguen pidiendo sesión. Desde esa fecha vuelven solas a ser de usuarias aprobadas, sin desplegar.
- Backend: `apps/core/public_window.py`, `is_public` en `/api/feature-flags/`, `portal/authentication.py`. Frontend: `utils/routePath.ts`, `middleware/auth.global.ts`, `composables/useCanContribute.ts`, menú y las dos páginas (con `noindex`).
- Se activaron en producción `directorio_module` e `informacion_module` (siguen activos después del 14, ya en privado).
