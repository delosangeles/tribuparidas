import { describe, expect, it } from "vitest";
import { MENU_GROUPS, groupOfPath, isActivePath, visibleMenu, type MenuViewer } from "../../utils/adminMenu";

const viewer = (overrides: Partial<MenuViewer> = {}): MenuViewer => ({
  isSuperAdmin: false,
  isAdmin: false,
  hasModule: () => false,
  treasury: false,
  loans: false,
  ...overrides,
});
const paths = (v: MenuViewer) => visibleMenu(v).groups.flatMap((g) => g.links.map((l) => l.to));

describe("menú del panel", () => {
  it("agrupa todo y no repite enlaces", () => {
    const all = MENU_GROUPS.flatMap((g) => g.links.map((l) => l.to));
    expect(new Set(all).size).toBe(all.length);
    expect(all).toHaveLength(21); // los 20 de antes (sin el Dashboard) más el directorio, sin perder ninguno
  });

  it("la administradora ve todo menos lo del Super Admin, tesorería y préstamos", () => {
    const list = paths(viewer({ isAdmin: true }));
    expect(list).toContain("/admin/users");
    expect(list).toContain("/admin/ajustes");
    expect(list).not.toContain("/admin/madrinas");
    expect(list).not.toContain("/admin/duplicados");
    expect(list).not.toContain("/admin/tesoreria");
    expect(visibleMenu(viewer({ isAdmin: true })).dashboard).not.toBeNull();
  });

  it("el Super Admin ve todo lo que tenga permiso", () => {
    expect(paths(viewer({ isAdmin: true, isSuperAdmin: true, treasury: true, loans: true }))).toHaveLength(21);
  });

  it("una madrina solo ve sus módulos y los grupos que no quedan vacíos", () => {
    const menu = visibleMenu(viewer({ hasModule: (m) => m === "blog" || m === "informacion" }));
    expect(menu.dashboard).toBeNull();
    expect(menu.groups.map((g) => g.key)).toEqual(["contenido"]);
    expect(menu.groups[0].links.map((l) => l.to)).toEqual(["/admin/blog", "/admin/informacion"]);
  });

  it("quien solo tiene tesorería ve solo «Dinero»", () => {
    const menu = visibleMenu(viewer({ treasury: true }));
    expect(menu.groups.map((g) => g.key)).toEqual(["dinero"]);
    expect(menu.groups[0].links.map((l) => l.to)).toEqual(["/admin/tesoreria"]);
  });

  it("encuentra la página activa y su grupo", () => {
    expect(isActivePath("/admin/", "/admin")).toBe(true);
    expect(isActivePath("/admin/blog", "/admin")).toBe(false);
    expect(isActivePath("/admin/users/", "/admin/users")).toBe(true);
    expect(isActivePath("/admin/usersx", "/admin/users")).toBe(false);
    expect(groupOfPath(MENU_GROUPS, "/admin/festejos/")).toBe("eventos");
    expect(groupOfPath(MENU_GROUPS, "/admin")).toBeNull();
  });
});
