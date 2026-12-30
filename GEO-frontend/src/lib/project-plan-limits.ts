export const FRONTEND_PLAN_LIMITS: Record<string, { max_projects: number }> = {
    "free": { max_projects: 1 },
    "lite plan": { max_projects: 3 },
    "growth plan": { max_projects: 5 },
    "custom plan": { max_projects: 10 },
    "pro plan": { max_projects: 10 },
};

export function getFrontendProjectLimit(plan: string | null | undefined): number {
  const raw = plan?.toLowerCase() || "free";
  const name = ["lite", "growth", "custom", "pro"].includes(raw) ? `${raw} plan` : raw;
  return (FRONTEND_PLAN_LIMITS[name] || FRONTEND_PLAN_LIMITS.free).max_projects;
}
