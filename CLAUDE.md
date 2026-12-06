# Tribu Paridas — guía para Claude

## Módulos nuevos: siempre con lanzamiento programado
Cada vez que se cree un **módulo nuevo** (app de backend + sección visible en el frontend), debe poder activarse desde `/admin/lanzamiento`:

1. **Backend:** migración en `apps/core/migrations/` que cree su `FeatureFlag` con `get_or_create` (`activate_at=None`, `is_forced_active=False`). Modelo a seguir: `0004_seed_blog_module_flag.py` y `0006_seed_festejos_module_flag.py`. Clave con formato `<modulo>_module`.
2. **API:** `is_<modulo>_module_live()` como en `apps/blog/views.py` / `apps/festejos/views.py` (si el flag no existe, se comporta como activo). Quien no es staff no ve nada ni se genera nada antes del lanzamiento; el equipo admin siempre lo ve.
3. **Frontend:** computed `is<Modulo>Live` en `stores/featureFlags.ts`; ocultar enlaces del menú (escritorio y móvil) con `|| authStore.isAdmin`, y redirigir la página si no es admin y el módulo no está lanzado.
4. **Tests:** fixture autouse que activa el flag (los demás tests asumen "ya lanzado") y tests de que antes del lanzamiento un usuario normal no ve nada y el admin sí.
5. Módulos existentes con flag: `blog_module`, `festejos_module`, `portal_module` (portal de emprendimientos y Mi tarjeta; `apps/portal`, `is_portal_module_live()` en `apps/portal/services.py`, permiso `PortalModuleLive`).
   - `alimentacion_module` (Alimentación Complementaria; `apps/alimentacion`, `is_alimentacion_module_live()` en `services.py`, permiso `AlimentacionModuleLive`, `isAlimentacionLive` en el store, middleware `alimentacion.ts`). Con el flag apagado la API responde 404 (salvo al equipo del módulo) y el menú muestra «¡Próximamente!».
   - `events_module` (Eventos: talleres y festivales; `apps/events`, `is_events_module_live()` en `services.py`). Admin en `/admin/eventos` (con madrinas por evento, módulo `eventos`); formulario público `/eventos/<slug>/inscripcion` (API en `public_views.py`, abierta a visitantes, cuentas sin aprobar y «solo portal»); el banner de noticias lo abre si la noticia tiene `event`. Con el flag apagado solo lo ven el equipo y la madrina del evento. Plan en `docs/MODULO_EVENTOS.md`.
   - `tesoreria_module` (Tesorería; `apps/tesoreria`, permisos en `services.py`). Es la excepción a «el equipo admin siempre lo ve»: solo el Super Admin y quien esté en `TesoreriaAccess` (con el flag apagado, solo el Super Admin). En el frontend se usa `authStore.treasury` (lo calcula el servidor). Los movimientos no se borran, se anulan; los comprobantes van en `PRIVATE_MEDIA_ROOT`, nunca en `/media`.
   - `prestamos_module` (Préstamos; `apps/prestamos`). Mismo criterio que Tesorería pero con lista propia (`PrestamosAccess`) e independiente de sus saldos; `authStore.loans` administra y `authStore.hasLoans` muestra «Mis préstamos» (`/dashboard/prestamos`). Quien recibe un préstamo solo accede por `/api/me/…` a lo suyo.
   - `informacion_module` (Información de interés; `apps/informacion`, `is_informacion_module_live()` y `InformacionModuleLive` en `services.py`, `isInformacionLive` en el store, middleware `informacion.ts`). Módulo de madrina `informacion`. Solo usuarias con sesión y aprobadas (`/informacion` es ruta privada); antes del lanzamiento la API responde 404 salvo al equipo.
   - `directorio_module` (Directorio de contactos; `apps/directorio`, `is_directorio_module_live()` y `DirectorioModuleLive` en `services.py`, `isDirectorioLive` en el store, middleware `directorio.ts`). Módulo de madrina `directorio`. Mismo criterio que `informacion_module`; el teléfono único por contacto lo garantiza la base de datos.
6. Si el módulo no debe ocultarse, dejarlo explícito en `docs/HISTORIAL.md`.
7. Si lo administran madrinas, sumar su clave a `ModuleAccess.Module`, a `AdminModule` (frontend), a `MODULES` de `pages/admin/madrinas.vue`, a `MODULE_ROUTES` de `middleware/admin.ts` y al `AdminSidebar`.

## Alimentación Complementaria (contenido de salud)
- **No inventar** cantidades, edades ni recomendaciones médicas. El contenido real lo carga el equipo tras la revisión de un profesional; lo de ejemplo (`manage.py seed_alimentacion_demo`) va titulado «BORRADOR DE PRUEBA» y nunca publicado. No correrlo en producción.
- Todo se crea como borrador (`status` = `draft|published`, listo para sumar «en revisión»). Publicar/ocultar es la acción «aprobar» de `apps/access`. La sección de Seguridad no se publica sin contenido y nombre del profesional.
- El aviso «Esta información es orientativa…» (`MedicalDisclaimer.vue`) va en todas las vistas públicas del módulo.
- Las imágenes se suben aparte (`POST /api/alimentacion/admin/<recursos>/<id>/image/`) con `ImageUploader` (compresión en el cliente) y `validate_image_file` en el servidor.

## Portal y cuentas "solo portal"
- `User.account_type` = `member` | `portal`. Las cuentas `portal` solo usan `/api/portal/…`, `/api/me/…` y `/api/auth/…` (lo impone `apps/portal/authentication.py`; si agregas un prefijo de API que deban usar, súmalo ahí). En los tests usa un cliente con JWT real: `force_authenticate` se salta esa clase.
- Todo endpoint del portal debe usar `PortalBusinessMixin` (propiedad verificada en el servidor) y filtrar siempre por `self.business`. Cada cambio de la dueña se anota con `log_change(...)`.
- Los `<img>` de `public/` van con `useAssetUrl()`; el QR se dibuja en el cliente y el token solo lo genera/verifica el backend.

## Historial
Todo lo que se haga con Claude se registra en `docs/HISTORIAL.md` (entrada nueva al terminar cada tarea: qué se hizo, archivos clave, pendientes).

## Pruebas
- Backend: pytest con Postgres (Docker). Sin Docker se puede probar con un settings de SQLite temporal fuera del repo.
- Frontend: `npx vitest run` desde `frontend/`.
