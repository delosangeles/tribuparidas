import type { AnalyticsSummary, ModuleStatsResponse, MonthlyReport } from "~/types";

export const analyticsService = {
  track(path: string, sessionId: string) {
    return useApi().post("/analytics/pageview/", { path, session_id: sessionId });
  },
  monthlyReports() {
    return useApi().get<MonthlyReport[]>("/admin/reports/monthly/");
  },
  modules(year: number, month: number) {
    return useApi().get<ModuleStatsResponse>("/admin/analytics/modules/", { params: { year, month } });
  },
  summary() {
    return useApi().get<AnalyticsSummary>("/admin/analytics/summary/");
  },
};
