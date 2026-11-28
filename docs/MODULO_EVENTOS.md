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

## Festival del 2026-11-28
Lista de inscritos: `C:\Proyectos\Stephania\inscritos-fest-2026-11-28.tsv` (fuera del repo
porque tiene teléfonos). Cargar en producción, tras desplegar, con:

    manage.py importar_inscritos_evento /tmp/inscritos.tsv --evento "Festival de emprendimientos" \
        --fecha 2026-11-28 --etiqueta Fest
