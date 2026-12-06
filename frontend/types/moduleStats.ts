/** Estadísticas por módulo y despliegues (solo Super Admin). */

export interface StatMetric {
  label: string;
  value: number;
  format: "number" | "money";
}

export interface StatList {
  title: string;
  items: { label: string; value: number }[];
}

export interface ModuleBlock {
  key: string;
  label: string;
  /** Visitas a las páginas del módulo y personas distintas (0 en los módulos sin página pública). */
  views: number;
  visitors: number;
  metrics: StatMetric[];
  lists: StatList[];
}

export interface DeploymentItem {
  at: string;
  part: "backend" | "frontend";
  commit: string;
  summary: string;
  /** La fecha se tomó del historial: es aproximada. */
  backfilled: boolean;
}

export interface ModuleStatsResponse {
  year: number;
  month: number;
  modules: ModuleBlock[];
  deployments: DeploymentItem[];
}
