"""Training objectives of EXPERIMENT_SPEC.md section 5, as team scores plus team-relative GRPO advantages.

A training group is K teams of N agents on the SAME maze (same graph, room ids and exits). Scores per team:
  team  max_i R_i                                   standard cooperative MARL (collective pass@N)
  poly  mean_i R_i * D                              polychromic: D = unique terminal (or root-branch) coverage, successful or not
  div   (1 - lam) * max_i R_i + lam * C             successful strategy coverage: C = distinct strategies completed / min(N, S)
Advantage of every token of every member of team k: (f_k - mean f) / (std f + eps) over the K teams (the s^3 paper's team GRPO).
  ind   individual reward: A_i = (R_i - mean R) / (std R + eps) over all N*K agents of the group (no team term at all)."""
import numpy as np

OBJECTIVES = ("ind", "team", "poly", "div")


def team_score(tm, objective, lam=0.5, poly_d="terminal"):
    """tm = graph_env.team_metrics(...) of one team."""
    if objective == "team":
        return tm["team_success"]
    if objective == "poly":
        return tm["mean_success"] * (tm["term_cov"] if poly_d == "terminal" else tm["branch_cov"])
    if objective == "div":
        return (1 - lam) * tm["team_success"] + lam * tm["coverage"]
    if objective == "ind":
        return tm["mean_success"]
    raise ValueError(objective)


def _z(x, eps=1e-8):
    x = np.asarray(x, dtype=np.float64)
    if len(x) < 2:
        return np.zeros_like(x)
    return (x - x.mean()) / (x.std(ddof=1) + eps)


def group_advantages(team_metrics_list, agent_success, objective, lam=0.5, poly_d="terminal"):
    """team_metrics_list: K dicts; agent_success: K lists of N 0/1. Returns (K x N advantages, K team scores)."""
    f = [team_score(tm, objective, lam, poly_d) for tm in team_metrics_list]
    K, N = len(agent_success), len(agent_success[0])
    if objective == "ind":
        return _z(np.asarray(agent_success, dtype=np.float64).ravel()).reshape(K, N), f
    return np.repeat(_z(f)[:, None], N, axis=1), f
