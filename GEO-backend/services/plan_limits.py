"""Plan limits shared by user and admin APIs."""

PLAN_LIMITS = {
    "free": {"max_projects": 1, "max_prompts_per_project": 5, "max_competitors": 10},
    "lite plan": {"max_projects": 10, "max_prompts_per_project": 30, "max_competitors": 10},
    "growth plan": {"max_projects": 10, "max_prompts_per_project": 30, "max_competitors": 10},
    "custom plan": {"max_projects": 20, "max_prompts_per_project": 50, "max_competitors": 10},
    "pro plan": {"max_projects": 10, "max_prompts_per_project": 50, "max_competitors": 10},
    "enterprise": {"max_projects": 100, "max_prompts_per_project": 100, "max_competitors": 10},
    "lite": {"max_projects": 10, "max_prompts_per_project": 30, "max_competitors": 10},
    "growth": {"max_projects": 10, "max_prompts_per_project": 30, "max_competitors": 10},
    "custom": {"max_projects": 20, "max_prompts_per_project": 50, "max_competitors": 10},
    "pro": {"max_projects": 10, "max_prompts_per_project": 50, "max_competitors": 10}
}


CUSTOM_PLANS = {"custom", "custom plan"}
DEFAULT_CUSTOM_PROJECT_LIMIT = PLAN_LIMITS["custom"]["max_projects"]


def custom_project_quota(plan, is_active, override):
    """Return the effective project quota for a stored Custom plan."""
    if (plan or "").lower() not in CUSTOM_PLANS:
        return None
    if not is_active:
        return PLAN_LIMITS["free"]["max_projects"]
    return override if override is not None else DEFAULT_CUSTOM_PROJECT_LIMIT
