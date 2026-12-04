# Módulo de Eventos (talleres y festivales) — plan

Estado al 2026-11-27: **solo la base está hecha** (ver «Ya existe»). El módulo completo
se decidió dejar para después del Festival de emprendimientos del 2026-11-28.

## Objetivo
Crear eventos (festival, taller, otro) con sus inscritos, publicaciones y fotos, y medir
qué pasó en cada uno (descuentos, visitas, registros nuevos) sin cruzar listas a mano.

## Ya existe (2026-11-27)
- **App `apps/events`**: `Event` (nombre, tipo, `short_label` para la etiqueta, fechas,
  lugar, descripción) y `EventParticipant` (marca/responsable/teléfono tal como vienen en
  la lista + enlace a `Business` y a `User` si se encontraron; tipo expositor/asistente).
- **Cruce automático** (`events/services.py::match_participant`): nombre normalizado
  (sin tildes ni signos) → nombre contenido → mismo WhatsApp (últimos 10 dígitos). La
  cuenta se busca por WhatsApp.
- **Comando** `manage.py importar_inscritos_evento <archivo.tsv> --evento "…" --fecha AAAA-MM-DD
  --etiqueta Fest [--fecha-fin] [--tipo] [--dry-run]`. Formato: MARCA, RESPONSABLE, CONTACTO
  separados por tabulador (copiar/pegar de Excel) o `;`. Idempotente y reintenta el cruce de
  los que faltaban.
- **Admin de Django** (`/admin/events/…`) para corregir a mano un enlace mal hecho o agregar inscritos.
- **API** `GET /api/admin/events/` (solo lectura, con `participants_count` y `linked_count`).
- **Lista de emprendimientos del admin**: etiqueta del evento (si terminó hace ≤ 30 días,
  `EVENT_TAG_DAYS_AFTER`), etiqueta «Sin dueña» y filtros `?event=<id>` / `?has_owner=false`.
- **Flag `events_module`** creado (apagado), para cuando exista la parte visible.

## Datos que ya se guardan para las estadísticas
| Dato | Dónde | Desde |
|---|---|---|
| Visitas a la tarjeta | `portal.CardVisit` | antes |
| Descuentos aplicados (usuaria y externo) con hora y % | `portal.DiscountRedemption`, `ExternalRedemption` | antes |
| Páginas vistas, búsquedas y filtros (la URL completa con `?search=`, `?category=`) | `core.PageView` | antes |
| **Clics de contacto** (WhatsApp, Instagram, Facebook, web) | `portal.ContactClick` | 2026-11-27 |
| **Origen del registro** (`?ref=` o `?utm_source=` del enlace/QR, first-touch) | `User.signup_source` | 2026-11-27 |

Para que el origen sirva en un evento, el QR/enlace del evento debe llevar `?ref=<codigo>`
(ej. `https://tribuparidas.com/directorio/?ref=fest-2026-11`).

## Estadísticas propuestas (por evento = filtrar por sus fechas y sus participantes)
- Ranking de emprendimientos: descuentos aplicados y visitas (hoy / por hora).
- Conversión: visitas a la tarjeta → clics de contacto → descuentos.
- Hora pico de descuentos y de visitas.
- Usuarias nuevas registradas durante el evento y las que llegaron por su QR (`signup_source`).
- Búsquedas y categorías más consultadas (de `PageView`).
- Ahorro total estimado = Σ % × valor de compra. **Falta el dato del valor de la compra**:
  agregar un campo opcional «valor de la compra» al aplicar el descuento (decisión pendiente,
  no se hizo antes del fest para no cambiar el flujo de escaneo).

## Pendiente para el módulo completo
1. CRUD de eventos e inscritos desde `/admin` (hoy: comando + admin de Django), con carga
   de lista pegada en un textarea y vista previa del cruce.
2. Página pública del evento (`/eventos/<slug>`): info, expositores (enlazan a su tarjeta),
   publicaciones y galería. Oculta tras `events_module` (ver CLAUDE.md).
3. Publicaciones del evento (reutilizar el editor del blog) y galería (reutilizar
   `ImageUploader` + `validate_image_file`).
4. Inscripción de asistentes desde la página (si se quiere) y de expositores desde el portal.
5. Pestaña de estadísticas por evento (lo de arriba) en el admin y en el portal de cada expositora.
6. Tests: lanzamiento (flag), permisos, cruce, estadísticas.

## Alcance acordado (2026-12-01): banner de noticias → formulario de inscripción

**Flujo:** la noticia (banner del carrusel) se vincula a un evento. Al hacer clic en el banner
se abre el formulario de inscripción del evento. Todo detrás de `events_module`.

### Noticias
- `News.event` (FK opcional a `Event`). Si la noticia tiene evento, el clic lleva a
  `/eventos/<slug>/inscripcion`; si no, sigue usando `link`. Fechas, orden y visibilidad
  siguen siendo los de la noticia.

### Formulario personalizable por evento (constructor en `/admin`)
- Modelo `EventField`: evento, etiqueta, tipo, opciones, obligatorio, texto de ayuda, orden, activo.
- Tipos: sí/no, elegir una opción (ej. sede Cali / Palmira), elegir varias, número (cantidad de
  personas), texto corto, texto largo, fecha, archivo/imagen.
- Campos fijos siempre presentes: nombre y WhatsApp (se autocompletan si hay sesión).
- Las respuestas se guardan como JSON por id de campo (cambiar una etiqueta no rompe lo ya enviado).

### Cuota y comprobante
- `Event.has_fee` (+ valor y datos para pagar: banco, Nequi, etc.).
- El campo «Sube tu comprobante de pago» **solo aparece si el evento tiene costo**. Es opcional
  al inscribirse y se puede subir después, porque la inscripción es editable.
- Pago revisado **a mano** por el admin (sin pasarela).

### Inscripciones (`EventRegistration`)
- Pueden inscribirse **usuarias registradas y visitantes** (sin cuenta piden nombre + WhatsApp).
- **Toda inscripción queda «pendiente» hasta que el admin la aprueba** (o rechaza). El admin
  puede enlazarla a una cuenta o emprendimiento con el cruce que ya existe (`EventParticipant`).
- **Editable** por la persona: con sesión, desde su cuenta; visitantes, con un enlace privado
  con token que se muestra al enviar y que va en el mensaje de WhatsApp. Se bloquea si el admin
  la rechaza.
- Estado de pago aparte: sin cuota / falta comprobante / comprobante subido / verificado / rechazado.
- Admin: tabla con filtros (estado, sede, pago), totales (inscritas, personas, por sede), ver
  el comprobante, aprobar/rechazar, descarga a Excel.

### WhatsApp (sin integración)
- Solo se **genera el mensaje**: botón en el admin que abre `https://wa.me/<tel>?text=<mensaje>`
  para que el equipo lo envíe a mano. Plantillas editables por evento (inscripción recibida,
  aprobada, falta comprobante, rechazada).

### Seguridad del formulario público
- Límite de envíos por IP, campo trampa anti-bots, `validate_image_file` (y PDF) en comprobantes,
  nunca exponer inscripciones de otras personas, token de edición largo y no adivinable.

### Orden de construcción
1. ✅ (2026-12-01) Modelos `EventField` / `EventRegistration` + constructor y bandeja de inscripciones en `/admin/eventos`.
2. ✅ (2026-12-03) Formulario público + edición + subida del comprobante.
3. ✅ (2026-12-03) Vínculo `News.event` y clic del banner.
4. Mensajes de WhatsApp y descarga a Excel.
5. Tests (flag, permisos, aprobación, comprobante solo con cuota) y entrada en `HISTORIAL.md`.

## Recuerdos (2026-12-04)
✅ Reseña y galería de los eventos realizados (`/eventos`), con envíos de usuarias moderados. Ver `HISTORIAL.md`.

## Festival del 2026-11-28
Lista de inscritos: `C:\Proyectos\Stephania\inscritos-fest-2026-11-28.tsv` (fuera del repo
porque tiene teléfonos). Cargar en producción, tras desplegar, con:

    manage.py importar_inscritos_evento /tmp/inscritos.tsv --evento "Festival de emprendimientos" \
        --fecha 2026-11-28 --etiqueta Fest
