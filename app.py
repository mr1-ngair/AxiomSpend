import html
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from optimizer import OptimizationError, solve_bundle
from prompt_parser import parse_prompt
from theme import (
    apply_executive_theme,
    material_icon_for_step,
    render_icon,
    render_footer,
    render_hero_header,
    style_plotly_figure,
)


st.set_page_config(
    page_title="AxiomSpend | Enterprise Procurement Optimization",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_executive_theme()
render_hero_header()


@st.cache_data
def load_catalog(csv_path: str) -> pd.DataFrame:
    return pd.read_csv(csv_path)


def get_optional_api_key():
    try:
        return os.getenv("LLM_API_KEY") or st.secrets.get("LLM_API_KEY", None)
    except Exception:
        return os.getenv("LLM_API_KEY")


def pending_pipeline():
    return [
        {"name": "Prompt Parsing", "icon": "⚪", "status": "Pending", "details": "Waiting for a prompt."},
        {"name": "Catalog Filtering", "icon": "⚪", "status": "Pending", "details": "Waiting for catalog data."},
        {"name": "PuLP Model Formulation", "icon": "⚪", "status": "Pending", "details": "Waiting for formulation."},
        {"name": "Solver Execution", "icon": "⚪", "status": "Pending", "details": "Waiting for solver."},
        {"name": "Verification & Summary", "icon": "⚪", "status": "Pending", "details": "Waiting for verification."},
    ]


def render_pipeline():
    st.sidebar.markdown("#### Optimizer Pipeline")
    progress = st.session_state.get("pipeline_progress", 0)
    st.sidebar.progress(progress, text=f"{progress}% complete")
    for step in st.session_state.get("pipeline", pending_pipeline()):
        with st.sidebar.expander(
            f"{step['name']} — {step['status']}",
            icon=material_icon_for_step(step["name"], step["status"]),
        ):
            stage_icons = {
                "Prompt Parsing": "prompt",
                "Catalog Filtering": "filter",
                "PuLP Model Formulation": "model",
                "Solver Execution": "solver",
                "Verification & Summary": "shield",
            }
            st.markdown(
                f'<div class="axiom-pipeline-detail">'
                f'{render_icon(stage_icons[step["name"]], "#38BDF8", 16)}'
                f'<span>{html.escape(step["details"])}</span></div>',
                unsafe_allow_html=True,
            )


def render_section_heading(label: str, icon: str = "catalog", color: str = "#38BDF8"):
    st.markdown(
        f'<div class="axiom-section">{render_icon(icon, color, 20)}<span>{label}</span></div>',
        unsafe_allow_html=True,
    )


def render_plot(result):
    fig = go.Figure()
    fig.add_bar(
        x=["Naive baseline spend", "Optimized capital", "Verified discount savings"],
        y=[result.naive_cost, result.total_cost, result.savings],
        marker_color=["#64748B", "#10B981", "#D4AF37"],
        hovertemplate="%{x}<br>EUR %{y:,.2f}<extra></extra>",
    )
    fig.update_layout(
        height=360,
        margin=dict(t=40, b=30, l=20, r=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        font=dict(color="#F1F5F9"),
        yaxis=dict(title="EUR", gridcolor="#1E2D33", zerolinecolor="#1E2D33"),
        xaxis=dict(color="#F1F5F9"),
    )
    style_plotly_figure(fig, height=360)
    st.plotly_chart(fig, width="stretch")


def run_optimization(prompt: str, catalog: pd.DataFrame) -> None:
    pipeline = pending_pipeline()
    st.session_state["pipeline"] = pipeline
    st.session_state["pipeline_progress"] = 0
    st.session_state["optimization_result"] = None
    st.session_state["active_constraints"] = None
    st.session_state["run_error"] = None

    try:
        constraints = parse_prompt(prompt, categories)
    except ValueError as exc:
        pipeline[0] = {"name": "Prompt Parsing", "icon": "❌", "status": "Error", "details": str(exc)}
        for step in pipeline[1:]:
            step.update(icon="⚠️", status="Skipped", details="Not run because the prompt was invalid.")
        st.session_state["pipeline_progress"] = 100
        st.session_state["run_error"] = str(exc)
        return

    reliability_note = (
        "Reliability not specified; default 80% applied."
        if constraints.reliability_defaulted
        else f"Minimum reliability: {constraints.min_reliability:.1%}."
    )
    missing_fields = constraints.missing_fields
    pipeline[0] = {
        "name": "Prompt Parsing",
        "icon": "⚠️" if missing_fields else "✅",
        "status": "Missing required fields" if missing_fields else "Done",
        "details": (
            f"Budget: {f'EUR {constraints.max_budget:,.0f}' if constraints.max_budget is not None else 'Missing'} | "
            f"Capacity: {f'{constraints.min_tech_capacity:.0f} units' if constraints.min_tech_capacity is not None else 'Missing'} | "
            f"{reliability_note} | Categories: {', '.join(constraints.categories) or 'All'}"
        ),
    }
    if missing_fields:
        for step in pipeline[1:]:
            step.update(icon="⚠️", status="Skipped", details="Not run until required constraints are supplied.")
        st.session_state["pipeline_progress"] = 100
        st.session_state["run_error"] = f"Missing required fields: {', '.join(missing_fields)}."
        return

    st.session_state["active_constraints"] = constraints.model_dump()
    st.session_state["run_error"] = None
    st.session_state["pipeline_progress"] = 20

    try:
        result = solve_bundle(catalog, constraints)
    except OptimizationError as exc:
        pipeline[1] = {
            "name": "Catalog Filtering",
            "icon": "✅",
            "status": "Done",
            "details": f"{exc.catalog_total_rows} loaded | {exc.catalog_eligible_rows} eligible",
        }
        pipeline[2] = {
            "name": "PuLP Model Formulation",
            "icon": "✅",
            "status": "Done",
            "details": f"{exc.decision_variables} variables | {exc.objective_direction} | {exc.hard_constraint_count} constraints",
        }
        pipeline[3] = {
            "name": "Solver Execution",
            "icon": "⚠️",
            "status": "Infeasible",
            "details": f"Status: {exc.status} | Runtime: {exc.solve_time_ms:.2f} ms | No portfolio selected",
        }
        pipeline[4] = {
            "name": "Verification & Summary",
            "icon": "⚠️",
            "status": "Unavailable",
            "details": "No feasible portfolio to verify. Review budget, capacity and reliability requirements.",
        }
        st.session_state["run_error"] = (
            "No feasible portfolio satisfies all constraints. Consider increasing the budget "
            "or adjusting the minimum capacity or reliability."
        )
        st.session_state["pipeline_progress"] = 100
        return
    except ValueError as exc:
        pipeline[1] = {
            "name": "Catalog Filtering",
            "icon": "⚠️",
            "status": "No matches",
            "details": f"{len(catalog)} rows loaded | {str(exc)}",
        }
        pipeline[2]["icon"] = "⚪"
        pipeline[2].update(status="Skipped", details="No eligible offers to formulate.")
        pipeline[3].update(icon="⚠️", status="Skipped", details="Solver not run.")
        pipeline[4].update(icon="⚠️", status="Skipped", details="No portfolio to verify.")
        st.session_state["run_error"] = (
            "No catalog offers match the requested categories. Use Cloud and/or Cyber "
            "as listed in the market catalog."
        )
        st.session_state["pipeline_progress"] = 100
        return
    except Exception:
        pipeline[1] = {"name": "Catalog Filtering", "icon": "❌", "status": "Error", "details": "Catalog or solver processing failed."}
        pipeline[2].update(icon="⚠️", status="Skipped", details="Formulation not completed.")
        pipeline[3].update(icon="⚠️", status="Skipped", details="Solver not completed.")
        pipeline[4].update(icon="⚠️", status="Skipped", details="No portfolio to verify.")
        st.session_state["run_error"] = (
            "Optimization could not complete. Check that the market catalog is valid and "
            "the installed PuLP solver is available."
        )
        st.session_state["pipeline_progress"] = 100
        return

    pipeline[1] = {
        "name": "Catalog Filtering",
        "icon": "✅",
        "status": "Done",
        "details": f"{result.catalog_total_rows} loaded | {result.catalog_eligible_rows} eligible",
    }
    pipeline[2] = {
        "name": "PuLP Model Formulation",
        "icon": "✅",
        "status": "Done",
        "details": f"{result.decision_variables} variables | {result.objective_direction} | {result.hard_constraint_count} constraints",
    }
    pipeline[3] = {
        "name": "Solver Execution",
        "icon": "✅",
        "status": "Optimal",
        "details": f"Status: {result.solver_status} | Runtime: {result.solve_time_ms:.2f} ms | {len(result.selected)} offers selected",
    }
    budget_ok = result.total_cost <= constraints.max_budget
    capacity_ok = result.total_capacity >= constraints.min_tech_capacity
    pipeline[4] = {
        "name": "Verification & Summary",
        "icon": "✅" if budget_ok and capacity_ok else "⚠️",
        "status": "Verified" if budget_ok and capacity_ok else "Warning",
        "details": (
            f"Budget: {'PASS' if budget_ok else 'FAIL'} | "
            f"Capacity: {'PASS' if capacity_ok else 'FAIL'} | "
            f"Savings: EUR {result.savings:,.0f} | Deals: {result.special_offer_count}"
        ),
    }
    st.session_state["optimization_result"] = result
    st.session_state["pipeline_progress"] = 100


if "pipeline" not in st.session_state:
    st.session_state["pipeline"] = pending_pipeline()
    st.session_state["pipeline_progress"] = 0
if "prompt_text" not in st.session_state:
    st.session_state["prompt_text"] = (
        "Allocate max 8,500 EUR across Cloud & Cybersecurity; cut procurement spend, "
        "capture special offers, need >= 140 tech units and >= 85% reliability."
    )

catalog_path = Path(__file__).parent / "data" / "market_offers.csv"
try:
    catalog = load_catalog(str(catalog_path))
except (OSError, pd.errors.ParserError):
    st.error("The market catalog could not be loaded. Confirm data/market_offers.csv is present and valid.")
    st.stop()

categories = sorted(catalog["category"].dropna().astype(str).unique())
special_offer_column = "flash_deal" if "flash_deal" in catalog.columns else None
api_key = get_optional_api_key()

with st.sidebar:
    st.markdown("## AXIOM CAPITAL")
    st.markdown("**COMMERCIAL PROCUREMENT**")
    st.caption("PROFIT-MARGIN TERMINAL")
    st.divider()
    st.caption("Cloud-ready · No API key required for optimization")

executive_tab, portfolio_tab, catalog_tab, audit_tab = st.tabs(
    ["Executive Brief", "Recommended Portfolio", "Market Catalog", "Audit & Export"]
)

with executive_tab:
    render_section_heading("Executive procurement position", "capital")
    examples = [
        "Allocate max 8,500 EUR across Cloud & Cybersecurity; need >= 140 tech units and >= 85% reliability.",
        "Use max 6,500 EUR for Cloud; capture special offers and deliver >= 100 tech units at >= 88% reliability.",
        "Allocate max 7,000 EUR for Cyber; reduce spend while delivering >= 90 tech units at >= 87% reliability.",
    ]
    example_columns = st.columns(3)
    for index, column in enumerate(example_columns):
        if column.button(
            f"Example {index + 1}",
            key=f"example_{index}",
            icon=":material/tune:",
            width="stretch",
        ):
            st.session_state["prompt_text"] = examples[index]

    with st.form("procurement_brief_form"):
        st.text_area("Procurement brief", key="prompt_text", height=90)
        submitted = st.form_submit_button(
            "Optimize portfolio",
            type="primary",
            icon=":material/auto_awesome:",
            width="stretch",
        )
    if submitted:
        run_optimization(st.session_state["prompt_text"], catalog)

    result = st.session_state.get("optimization_result")
    constraints_data = st.session_state.get("active_constraints")
    error_message = st.session_state.get("run_error")
    if constraints_data:
        summary_columns = st.columns(4)
        summary_columns[0].caption(f"Budget · EUR {constraints_data['max_budget']:,.0f}")
        summary_columns[1].caption(f"Minimum capacity · {constraints_data['min_tech_capacity']:,.0f} units")
        summary_columns[2].caption(f"Minimum reliability · {constraints_data['min_reliability']:.1%}")
        summary_columns[3].caption(f"Categories · {', '.join(constraints_data['categories']) or 'All'}")
        if constraints_data.get("reliability_defaulted"):
            st.caption("No reliability threshold was specified; the parser applied its 80% default.")

    if error_message:
        st.warning(error_message)
    elif result is None:
        st.info("Submit a procurement brief to run the exact MILP optimizer and review the recommended portfolio.")
    else:
        constraints_data = st.session_state["active_constraints"]
        budget = constraints_data["max_budget"]
        unused_capital = budget - result.total_cost
        business_value_available = result.business_value_available
        value_columns = st.columns(4)
        with value_columns[0]:
            st.markdown(f'<div class="axiom-kpi-label">{render_icon("capital", "#38BDF8", 15)}Capital Deployed</div>', unsafe_allow_html=True)
            st.metric(
                "Capital Deployed",
                f"EUR {result.total_cost:,.0f}",
                delta=f"EUR {unused_capital:,.0f} remaining vs. budget",
                border=True,
                label_visibility="collapsed",
            )
        if business_value_available:
            net_value = result.total_business_value - result.total_cost
            with value_columns[1]:
                st.markdown(f'<div class="axiom-kpi-label">{render_icon("margin", size=15)}Net Value / Margin</div>', unsafe_allow_html=True)
                st.metric("Net Value / Margin", f"EUR {net_value:,.0f}", border=True, label_visibility="collapsed")
            roi = net_value / result.total_cost * 100 if result.total_cost > 0 else None
            with value_columns[2]:
                st.markdown(f'<div class="axiom-kpi-label">{render_icon("roi", "#38BDF8", 15)}Estimated ROI</div>', unsafe_allow_html=True)
                st.metric("Estimated ROI", f"{roi:.1f}%" if roi is not None else "—", border=True, label_visibility="collapsed")
        else:
            with value_columns[1]:
                st.markdown(f'<div class="axiom-kpi-label">{render_icon("margin", size=15)}Net Value / Margin</div>', unsafe_allow_html=True)
                st.metric("Net Value / Margin", "Not in catalog", border=True, label_visibility="collapsed")
            with value_columns[2]:
                st.markdown(f'<div class="axiom-kpi-label">{render_icon("roi", "#38BDF8", 15)}Estimated ROI</div>', unsafe_allow_html=True)
                st.metric("Estimated ROI", "Not available", border=True, label_visibility="collapsed")
        with value_columns[3]:
            st.markdown(f'<div class="axiom-kpi-label">{render_icon("flash", "#FBBF24", 15)}Flash Deals / Savings</div>', unsafe_allow_html=True)
            st.metric(
                "Flash Deals / Savings",
                f"{result.special_offer_count} deals",
                delta=f"EUR {result.savings:,.0f} baseline savings",
                border=True,
                label_visibility="collapsed",
            )

        render_section_heading("Executive rationale", "shield", "#10B981")
        rationale = (
            f"The optimizer selected {len(result.selected)} offers for EUR {result.total_cost:,.0f}, "
            f"delivering {result.total_capacity:,.0f} tech units at {result.reliability:.1%} weighted "
            f"reliability. The portfolio is EUR {unused_capital:,.0f} below the budget and captures "
            f"EUR {result.savings:,.0f} against listed prices."
        )
        st.success(rationale)
        render_section_heading("Spend and value comparison", "margin")
        render_plot(result)

with portfolio_tab:
    render_section_heading("Recommended portfolio", "catalog")
    result = st.session_state.get("optimization_result")
    constraints_data = st.session_state.get("active_constraints")
    if result is None:
        st.info("Run an optimization from Executive Brief to see the selected and excluded offers.")
    else:
        portfolio = result.selected.copy()
        portfolio["special_offer"] = (
            portfolio[special_offer_column].astype(str).str.strip().str.lower().isin(("yes", "true", "1"))
            if special_offer_column
            else False
        )
        show_columns = ["offer_name", "category", "price", "tech_capacity", "reliability", "special_offer"]
        st.dataframe(
            portfolio[show_columns],
            width="stretch",
            hide_index=True,
            column_config={
                "offer_name": st.column_config.TextColumn("Supplier offer"),
                "category": st.column_config.TextColumn("Category"),
                "price": st.column_config.NumberColumn("Price (EUR)", format="€%.2f"),
                "tech_capacity": st.column_config.NumberColumn("Tech units", format="%d"),
                "reliability": st.column_config.ProgressColumn("Reliability", min_value=0, max_value=1, format="%.0%%"),
                "special_offer": st.column_config.CheckboxColumn("Special offer"),
            },
        )

        selected_names = set(result.selected["offer_name"].astype(str))
        category_set = {value.lower() for value in constraints_data["categories"]}
        in_scope = catalog[
            catalog["category"].astype(str).str.lower().isin(category_set)
            if category_set
            else catalog.index == catalog.index
        ]
        rejected = in_scope[~in_scope["offer_name"].astype(str).isin(selected_names)].copy()
        rejected["exclusion_reason"] = (
            "Not selected in the optimal feasible portfolio; the solver maximized total listed-price savings "
            "subject to the brief's combined budget, capacity, and reliability constraints."
        )
        out_of_scope = catalog[
            ~catalog["category"].astype(str).str.lower().isin(category_set)
        ].copy() if category_set else catalog.iloc[0:0].copy()
        if not out_of_scope.empty:
            out_of_scope["exclusion_reason"] = "Category is outside the submitted procurement brief."
        excluded = pd.concat([rejected, out_of_scope], ignore_index=True)

        left, right = st.columns(2)
        with left:
            render_section_heading("Selected portfolio", "shield", "#10B981")
            st.caption(f"{len(result.selected)} offers · EUR {result.total_cost:,.0f} committed")
        with right:
            render_section_heading("Filtered / not selected", "filter", "#64748B")
            if excluded.empty:
                st.info("All in-scope catalog offers are included in the selected portfolio.")
            else:
                st.dataframe(
                    excluded[["offer_name", "category", "price", "exclusion_reason"]],
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "offer_name": st.column_config.TextColumn("Supplier offer"),
                        "category": st.column_config.TextColumn("Category"),
                        "price": st.column_config.NumberColumn("Price (EUR)", format="€%.2f"),
                        "exclusion_reason": st.column_config.TextColumn("Decision context", width="large"),
                    },
                )

with catalog_tab:
    render_section_heading("Market catalog", "catalog")
    st.caption("Audit the source offers and refine the view. Filters affect this catalog view, not the optimization result.")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        selected_categories = st.multiselect("Category", categories, default=categories, key="catalog_categories")
        include_special_only = st.toggle("Special offers only", value=False)
        min_reliability = st.slider("Minimum reliability", 0.0, 1.0, 0.0, 0.01, format="%.0%%")

    catalog_view = catalog[catalog["category"].isin(selected_categories)].copy()
    if include_special_only and special_offer_column:
        catalog_view = catalog_view[
            catalog_view[special_offer_column].astype(str).str.strip().str.lower().isin(("yes", "true", "1"))
        ]
    catalog_view = catalog_view[pd.to_numeric(catalog_view["reliability"], errors="coerce") >= min_reliability]
    st.caption(f"Showing {len(catalog_view)} of {len(catalog)} source offers.")
    st.dataframe(
        catalog_view,
        width="stretch",
        hide_index=True,
        column_config={
            "price": st.column_config.NumberColumn("Price (EUR)", format="€%.2f"),
            "list_price": st.column_config.NumberColumn("List price (EUR)", format="€%.2f"),
            "reliability": st.column_config.ProgressColumn("Reliability", min_value=0, max_value=1, format="%.0%%"),
        },
    )

with audit_tab:
    render_section_heading("Audit & export", "export")
    result = st.session_state.get("optimization_result")
    constraints_data = st.session_state.get("active_constraints")
    if result is None or constraints_data is None:
        st.info("Complete an optimization to generate an auditable summary and export files.")
    else:
        audit_left, audit_right = st.columns(2)
        with audit_left:
            render_section_heading("Active constraints", "model", "#38BDF8")
            st.json({
                "maximum_budget_eur": constraints_data["max_budget"],
                "minimum_tech_capacity": constraints_data["min_tech_capacity"],
                "minimum_reliability": constraints_data["min_reliability"],
                "target_categories": constraints_data["categories"],
                "actual_cost_eur": result.total_cost,
                "actual_capacity": result.total_capacity,
                "actual_reliability": result.reliability,
                "baseline_savings_eur": result.savings,
                "special_offers_captured": result.special_offer_count,
            })
        with audit_right:
            render_section_heading("Solver telemetry", "solver", "#38BDF8")
            st.json({
                "status": result.solver_status,
                "decision_variables": result.decision_variables,
                "hard_constraint_count": result.hard_constraint_count,
                "runtime_ms": round(result.solve_time_ms, 2),
                "catalog_rows_loaded": result.catalog_total_rows,
                "eligible_offers": result.catalog_eligible_rows,
                "objective_direction": result.objective_direction,
            })

        export_columns = [column for column in result.selected.columns if not column.startswith("_")]
        portfolio_csv = result.selected[export_columns].to_csv(index=False).encode("utf-8")
        memo = "\n".join([
            "# AxiomSpend Executive Decision Memo",
            "",
            f"**Submitted brief:** {st.session_state['prompt_text']}",
            "",
            "## Constraints and outcome",
            f"- Budget ceiling: EUR {constraints_data['max_budget']:,.2f}",
            f"- Minimum tech capacity: {constraints_data['min_tech_capacity']:,.0f} units",
            f"- Minimum reliability: {constraints_data['min_reliability']:.1%}",
            f"- Categories: {', '.join(constraints_data['categories']) or 'All catalog categories'}",
            f"- Selected spend: EUR {result.total_cost:,.2f}",
            f"- Baseline savings: EUR {result.savings:,.2f}",
            f"- Special offers captured: {result.special_offer_count}",
            "",
            "## Selected offers",
            *[
                f"- {row['offer_name']} ({row['category']}): EUR {row['price']:,.2f}"
                for _, row in result.selected.iterrows()
            ],
            "",
            f"Solver status: {result.solver_status} · Runtime: {result.solve_time_ms:.2f} ms",
        ])
        download_columns = st.columns(2)
        download_columns[0].download_button(
            "Download selected portfolio CSV",
            data=portfolio_csv,
            file_name="axiomspend_portfolio.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
        download_columns[1].download_button(
            "Download executive decision memo",
            data=memo,
            file_name="axiomspend_executive_memo.md",
            mime="text/markdown",
            icon=":material/description:",
            width="stretch",
        )

render_footer()
render_pipeline()
