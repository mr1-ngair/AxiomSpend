import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pulp

from prompt_parser import ProcurementConstraints


@dataclass
class OptimizationResult:
    selected: pd.DataFrame
    total_cost: float
    total_capacity: float
    reliability: float
    savings: float
    naive_cost: float
    solve_time_ms: float
    decision_variables: int = 0
    objective_direction: str = "Maximize"
    hard_constraint_count: int = 0
    catalog_total_rows: int = 0
    catalog_eligible_rows: int = 0
    solver_status: str = "Not Run"
    total_business_value: float = 0.0
    business_value_available: bool = False
    special_offer_count: int = 0


class OptimizationError(RuntimeError):
    def __init__(self, status: str, solve_time_ms: float, catalog_total_rows: int,
                 catalog_eligible_rows: int, decision_variables: int,
                 objective_direction: str, hard_constraint_count: int):
        super().__init__(f"No feasible optimal bundle: {status}")
        self.status = status
        self.solve_time_ms = solve_time_ms
        self.catalog_total_rows = catalog_total_rows
        self.catalog_eligible_rows = catalog_eligible_rows
        self.decision_variables = decision_variables
        self.objective_direction = objective_direction
        self.hard_constraint_count = hard_constraint_count


def _column(frame: pd.DataFrame, candidates: tuple[str, ...]) -> str:
    for candidate in candidates:
        if candidate in frame.columns:
            return candidate
    raise ValueError(f"Missing required column. Expected one of: {', '.join(candidates)}")


def solve_bundle(
    market_offers: pd.DataFrame | str | Path,
    constraints: ProcurementConstraints,
) -> OptimizationResult:
    start = time.perf_counter()
    if constraints.max_budget is None or constraints.min_tech_capacity is None:
        raise ValueError("Both max_budget and min_tech_capacity are required to solve.")
    frame = pd.read_csv(market_offers) if isinstance(market_offers, (str, Path)) else market_offers.copy()
    catalog_total_rows = len(frame)

    category_col = _column(frame, ("category", "Category"))
    name_col = _column(frame, ("offer_name", "name", "Name", "offer"))
    cost_col = _column(frame, ("price", "cost", "discounted_price", "deal_price"))
    capacity_col = _column(frame, ("tech_capacity", "tech_units", "capacity", "units"))
    reliability_col = _column(frame, ("reliability", "Reliability"))
    list_col = next((c for c in ("list_price", "original_price", "msrp") if c in frame.columns), None)
    business_value_col = next((c for c in ("business_value_eur", "business_value", "net_value") if c in frame.columns), None)
    special_offer_col = next((c for c in ("special_offer", "special_deal", "flash_deal") if c in frame.columns), None)

    frame = frame[
        frame[category_col].astype(str).str.lower().isin(
            {c.lower() for c in constraints.categories}
        )
        if constraints.categories
        else True
    ].copy()
    if frame.empty:
        raise ValueError("No offers match the requested categories.")

    frame["_cost"] = pd.to_numeric(frame[cost_col], errors="coerce")
    frame["_capacity"] = pd.to_numeric(frame[capacity_col], errors="coerce")
    frame["_reliability"] = pd.to_numeric(frame[reliability_col], errors="coerce")
    frame["_list"] = pd.to_numeric(frame[list_col], errors="coerce") if list_col else frame["_cost"]
    frame["_business_value"] = (
        pd.to_numeric(frame[business_value_col], errors="coerce")
        if business_value_col
        else 0.0
    )
    frame["_reliability"] = frame["_reliability"].where(frame["_reliability"] <= 1, frame["_reliability"] / 100)
    frame = frame.dropna(subset=["_cost", "_capacity", "_reliability"])
    catalog_eligible_rows = len(frame)

    model = pulp.LpProblem("Cloud_Cybersecurity_Bundle", pulp.LpMaximize)
    names = list(frame.index)
    selected = pulp.LpVariable.dicts("offer", names, cat="Binary")
    decision_variables = len(selected)
    hard_constraint_count = 3

    model += pulp.lpSum(selected[i] * (frame.at[i, "_list"] - frame.at[i, "_cost"]) for i in names)
    model += pulp.lpSum(selected[i] * frame.at[i, "_cost"] for i in names) <= constraints.max_budget
    model += pulp.lpSum(selected[i] * frame.at[i, "_capacity"] for i in names) >= constraints.min_tech_capacity
    model += (
        pulp.lpSum(
            selected[i] * frame.at[i, "_capacity"] * frame.at[i, "_reliability"]
            for i in names
        )
        >= constraints.min_reliability
        * pulp.lpSum(selected[i] * frame.at[i, "_capacity"] for i in names)
    )

    solver = pulp.PULP_CBC_CMD(msg=False)
    status = model.solve(solver)
    solve_time_ms = (time.perf_counter() - start) * 1000
    solver_status = pulp.LpStatus[status]
    if solver_status != "Optimal":
        raise OptimizationError(
            solver_status,
            solve_time_ms,
            catalog_total_rows,
            catalog_eligible_rows,
            decision_variables,
            "Maximize",
            hard_constraint_count,
        )

    chosen = [i for i in names if selected[i].value() is not None and selected[i].value() > 0.5]
    result = frame.loc[chosen].copy()
    total_cost = float(result["_cost"].sum())
    total_capacity = float(result["_capacity"].sum())
    reliability = float(
        (result["_capacity"] * result["_reliability"]).sum() / total_capacity
        if total_capacity
        else 0
    )
    savings = float((result["_list"] - result["_cost"]).sum())
    total_business_value = float(result["_business_value"].sum()) if business_value_col else 0.0
    special_offer_count = 0
    if special_offer_col:
        special_offer_count = int(
            result[special_offer_col].astype(str).str.strip().str.lower().isin(
                ("yes", "true", "1", "special", "flash")
            ).sum()
        )

    remaining = constraints.max_budget
    naive_cost = 0.0
    for _, row in frame.sort_values("_cost", ascending=False).iterrows():
        if row["_cost"] <= remaining:
            naive_cost += float(row["_cost"])
            remaining -= float(row["_cost"])

    return OptimizationResult(
        selected=result.rename(columns={name_col: "offer_name", cost_col: "price", capacity_col: "tech_capacity", reliability_col: "reliability"}),
        total_cost=total_cost,
        total_capacity=total_capacity,
        reliability=reliability,
        savings=savings,
        naive_cost=naive_cost,
        solve_time_ms=solve_time_ms,
        decision_variables=decision_variables,
        objective_direction="Maximize",
        hard_constraint_count=hard_constraint_count,
        catalog_total_rows=catalog_total_rows,
        catalog_eligible_rows=catalog_eligible_rows,
        solver_status=solver_status,
        total_business_value=total_business_value,
        business_value_available=business_value_col is not None,
        special_offer_count=special_offer_count,
    )
