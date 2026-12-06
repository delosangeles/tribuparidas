import type { AdminModule } from "~/types";

/** `module`: las madrinas solo ven el enlace si tienen ese módulo. `access`: permisos propios (tesorería y préstamos) o solo Super Admin. */
export interface MenuLink {
  to: string;
  label: string;
  icon: string;
  module?: AdminModule;
  access?: "treasury" | "loans" | "superadmin";
}

export interface MenuGroup {
  key: string;
  label: string;
  icon: string;
  links: MenuLink[];
}

export const DASHBOARD: MenuLink = { to: "/admin", label: "Dashboard", icon: "chart" };

export const MENU_GROUPS: MenuGroup[] = [
  {
    key: "comunidad",
    label: "Comunidad",
    icon: "users",
    links: [
      { to: "/admin/users", label: "Usuarios", icon: "users", module: "usuarios" },
      { to: "/admin/duplicados", label: "Cuentas repetidas", icon: "users", access: "superadmin" },
      { to: "/admin/directorio", label: "Directorio de contactos", icon: "users", module: "directorio" },
      { to: "/admin/membresias", label: "Membresías", icon: "shield" },
      { to: "/admin/businesses", label: "Emprendimientos", icon: "briefcase" },
      { to: "/admin/duenas", label: "Portal de emprendimientos", icon: "briefcase" },
      { to: "/admin/categories", label: "Categorías", icon: "box" },
    ],
  },
  {
    key: "contenido",
    label: "Contenido",
    icon: "file-text",
    links: [
      { to: "/admin/blog", label: "Blog", icon: "file-text", module: "blog" },
      { to: "/admin/news", label: "Noticias", icon: "newspaper" },
      { to: "/admin/informacion", label: "Información de interés", icon: "newspaper", module: "informacion" },
      { to: "/admin/alimentacion", label: "Alimentación complementaria", icon: "leaf", module: "alimentacion" },
    ],
  },
  {
    key: "eventos",
    label: "Eventos y festejos",
    icon: "calendar",
    links: [
      { to: "/admin/eventos", label: "Eventos", icon: "calendar", module: "eventos" },
      { to: "/admin/festejos", label: "Festejos", icon: "gift", module: "festejos" },
    ],
  },
  {
    key: "dinero",
    label: "Dinero",
    icon: "wallet",
    links: [
      { to: "/admin/tesoreria", label: "Tesorería", icon: "wallet", access: "treasury" },
      { to: "/admin/prestamos", label: "Préstamos", icon: "wallet", access: "loans" },
    ],
  },
  {
    key: "sistema",
    label: "Sistema",
    icon: "settings",
    links: [
      { to: "/admin/madrinas", label: "Madrinas", icon: "shield", access: "superadmin" },
      { to: "/admin/launch", label: "Lanzamiento", icon: "star", access: "superadmin" },
      { to: "/admin/analytics", label: "Analítica", icon: "chart", access: "superadmin" },
      { to: "/admin/reportes", label: "Reportes mensuales", icon: "file-text", access: "superadmin" },
      { to: "/admin/activity", label: "Historial", icon: "clock" },
      { to: "/admin/ajustes", label: "Ajustes", icon: "settings" },
    ],
  },
];

export interface MenuViewer {
  isSuperAdmin: boolean;
  isAdmin: boolean;
  hasModule: (module: AdminModule) => boolean;
  treasury: boolean;
  loans: boolean;
}

/** Tesorería y préstamos solo para quien tiene acceso (sea administradora o no); lo de Super Admin, solo a ella. */
function allowed(link: MenuLink, viewer: MenuViewer): boolean {
  if (link.access === "superadmin") return viewer.isSuperAdmin;
  if (link.access === "treasury") return viewer.treasury;
  if (link.access === "loans") return viewer.loans;
  if (viewer.isAdmin) return true;
  return Boolean(link.module && viewer.hasModule(link.module)); // madrinas
}

/** Los grupos con los enlaces que esa persona puede usar; sin grupos vacíos. */
export function visibleMenu(viewer: MenuViewer): { dashboard: MenuLink | null; groups: MenuGroup[] } {
  const groups = MENU_GROUPS.map((group) => ({ ...group, links: group.links.filter((link) => allowed(link, viewer)) })).filter((group) => group.links.length);
  return { dashboard: viewer.isAdmin ? DASHBOARD : null, groups };
}

const clean = (path: string) => path.replace(/\/+$/, "") || "/";

/** ¿Estamos en esa página (o dentro de ella)? El inicio del panel solo coincide exacto. */
export function isActivePath(current: string, to: string): boolean {
  const page = clean(current);
  const target = clean(to);
  return target === "/admin" ? page === target : page === target || page.startsWith(`${target}/`);
}

export function groupOfPath(groups: MenuGroup[], current: string): string | null {
  return groups.find((group) => group.links.some((link) => isActivePath(current, link.to)))?.key ?? null;
}
