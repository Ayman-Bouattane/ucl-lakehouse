"""Superset dashboards as code.

Builds a Superset import bundle (database + datasets + charts + dashboards, the same YAML
format as Superset's own "export") from the definitions below, so the dashboards live in
git and can be rebuilt on any machine:

    make dashboards        # runs this script in the superset container, then imports it

UUIDs are derived from names, so re-importing overwrites the same objects instead of
creating copies. (`superset import-directory --overwrite` is used rather than
`import-dashboards`, which updates dashboards but keeps the old charts and datasets.) Datasets are virtual (SQL over the read-only serving snapshot that the
Airflow DAG publishes); their column lists are read from the snapshot when the bundle is
built, so the snapshot must exist first (run the ucl_medallion DAG once).
"""

from __future__ import annotations

import io
import json
import sys
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone

import duckdb
import yaml

SNAPSHOT = "/app/data/warehouse/ucl_serving.duckdb"
DATABASE_NAME = "UCL 2024-25 gold (DuckDB serving snapshot)"
NAMESPACE = uuid.UUID("5d1f6c1e-2b8a-4c55-9a51-0c1d2025e5a0")
STATSBOMB_LOGO = "https://raw.githubusercontent.com/statsbomb/open-data/master/img/SB%20-%20Icon%20Lockup%20-%20Colour%20positive.png"


def uid(kind: str, name: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{kind}:{name}"))


def metric(sql: str, label: str) -> dict:
    return {"expressionType": "SQL", "sqlExpression": sql, "label": label, "hasCustomLabel": True, "optionName": f"metric_{uid('m', sql + label)[:8]}"}


def where(sql: str) -> dict:
    return {"expressionType": "SQL", "clause": "WHERE", "sqlExpression": sql, "subject": None, "operator": None, "comparator": None}


# ---------------------------------------------------------------------------------------
# Datasets: SQL over ucl_gold in the serving snapshot
# ---------------------------------------------------------------------------------------

SNAPSHOT_LABEL = """case {col}
        when 'pre_season' then '1 Pre-season'
        when 'after_league_phase' then '2 After league'
        when 'before_round_of_16' then '3 Before R16'
        when 'before_quarterfinals' then '4 Before QF'
        when 'before_semifinals' then '5 Before SF'
        when 'before_final' then '6 Before final' end"""

STAGE_LABEL = "s.stage_order || ' ' || s.stage_name"

DATASETS: dict[str, tuple[str, str]] = {
    "sim_round_probabilities": (
        "Monte Carlo probabilities per team at each snapshot of the season, with the Dixon-Coles ratings used for it",
        f"""
select {SNAPSHOT_LABEL.format(col="p.snapshot")} as snapshot_label,
       p.snapshot_order, t.team_name, t.pot,
       p.p_top8, p.p_knockout, p.exp_league_points, p.mean_league_rank,
       p.p_reach_r16, p.p_reach_qf, p.p_reach_sf, p.p_reach_final, p.p_champion,
       max(p.p_champion) over (partition by p.team_key) as max_p_champion,
       r.model as rating_model, r.attack, r.defence, r.overall, p.n_sims
from ucl_gold.ml_sim__round_probabilities p
join ucl_gold.dim_team t on t.team_key = p.team_key
left join ucl_gold.ml_sim__team_ratings r on r.team_key = p.team_key and r.snapshot = p.snapshot
""",
    ),
    "sim_evaluation": (
        "Walk-forward evaluation of the match models (each match predicted only from earlier results)",
        """
select case evaluation_window
           when 'league_md2_8' then 'League MD2-8'
           when 'knockout_holdout' then 'Knockouts (held out)' end as evaluation_window,
       model, model_family, ridge, is_selected, n_matches, log_loss, rps, brier
from ucl_gold.ml_sim__evaluation
""",
    ),
    "sim_match_predictions": (
        "Pre-match probabilities from the selected model next to the 90-minute result",
        f"""
select m.match_date, {STAGE_LABEL} as stage, h.team_name as home_team, a.team_name as away_team,
       p.p_home, p.p_draw, p.p_away, p.exp_home_goals, p.exp_away_goals,
       m.home_score_90 || '-' || m.away_score_90 as score_90,
       case p.actual_result_90 when 'H' then 'Home win' when 'D' then 'Draw' when 'A' then 'Away win'
            else p.actual_result_90 end as result_90,
       p.log_loss, p.rps
from ucl_gold.ml_sim__match_predictions p
join ucl_gold.fct_match m on m.match_id = p.match_id
join ucl_gold.dim_stage s on s.stage_slug = m.stage_slug
join ucl_gold.dim_team h on h.team_key = p.home_team_key
join ucl_gold.dim_team a on a.team_key = p.away_team_key
where p.is_selected
""",
    ),
    "xg_shots": (
        "Every UCL 2024/25 shot with a location, scored by the selected xG model",
        f"""
select x.shot_id, m.match_date, {STAGE_LABEL} as stage, t.team_name, o.team_name as opponent_name,
       x.player_name, x.minute, x.situation, x.body_part, x.is_penalty, x.outcome,
       case when x.is_goal then 'Goal' else 'No goal' end as result,
       cast(x.is_goal as integer) as goals, x.x_m, x.y_m, x.distance_m, x.xg
from ucl_gold.ml_xg__shot_predictions x
join ucl_gold.fct_match m on m.match_id = x.match_id
join ucl_gold.dim_stage s on s.stage_slug = m.stage_slug
join ucl_gold.dim_team t on t.team_key = x.team_key
join ucl_gold.dim_team o on o.team_key = x.opponent_team_key
""",
    ),
    "xg_team_match": (
        "xG for and against per team per match (matches without shot locations left out)",
        f"""
select x.match_id, m.match_date, {STAGE_LABEL} as stage, t.team_name, o.team_name as opponent_name,
       x.goals_for, x.goals_against, x.xg, x.xg_against, x.np_xg, x.np_xg_against, x.shots_with_xg
from ucl_gold.ml_xg__team_match x
join ucl_gold.fct_match m on m.match_id = x.match_id
join ucl_gold.dim_stage s on s.stage_slug = m.stage_slug
join ucl_gold.dim_team t on t.team_key = x.team_key
join ucl_gold.dim_team o on o.team_key = x.opponent_team_key
where x.has_shot_data
""",
    ),
    "xg_player_season": (
        "Season totals per player: non-penalty goals against non-penalty xG",
        """
select p.player_name, t.team_name, p.last_position, p.appearances, p.shots, p.goals, p.np_goals,
       p.penalties, p.xg, p.np_xg, p.np_goals_minus_np_xg, p.np_xg_per_shot
from ucl_gold.ml_xg__player_season p
join ucl_gold.dim_team t on t.team_key = p.team_key
""",
    ),
    "xg_pitch_grid": (
        "Model xG on a 1 m grid over the attacking half (no defenders or keeper: location only)",
        """
select cast(floor(105 - x_m) as integer) as metres_from_goal_line,
       cast(floor(y_m) - 34 as integer) as metres_from_centre,
       case when is_header then 'Header' else 'Foot' end as body_part, xg
from ucl_gold.ml_xg__pitch_grid
""",
    ),
    "xg_calibration": (
        "Calibration of the selected xG model: mean predicted xG against the observed goal rate, per bin",
        """
select case c.dataset when 'statsbomb_cv' then 'StatsBomb (5-fold CV)'
                      when 'wyscout_transfer' then 'Wyscout 2017/18 (transfer)'
                      when 'ucl_2024_25' then 'UCL 2024/25' end as dataset,
       c.dataset || '-' || c.bin as bin_id, c.n_shots, c.mean_xg, c.goal_rate
from ucl_gold.ml_xg__calibration c
join ucl_gold.ml_xg__evaluation e on e.model = c.model and e.dataset = c.dataset
where e.is_selected
union all
select 'Perfect calibration', 'diag-' || i, 1, i / 40.0, i / 40.0 from range(0, 33) t(i)
""",
    ),
    "xg_evaluation": (
        "xG model scores: StatsBomb cross-validation, Wyscout transfer test and UCL 2024/25",
        """
select case dataset when 'statsbomb_cv' then '1 StatsBomb (5-fold CV)'
                    when 'wyscout_transfer' then '2 Wyscout 2017/18 (transfer)'
                    when 'ucl_2024_25' then '3 UCL 2024/25' end as dataset,
       case model when 'gbm' then 'Gradient boosting (selected)' when 'gbm_full' then 'Gradient boosting + situation (ablation)'
                  when 'logistic' then 'Logistic regression' when 'base_rate' then 'Base rate'
                  when 'statsbomb_provider' then 'StatsBomb''s own xG (reference)' else model end as model,
       is_selected, n_shots, goals, sum_xg, xg_goal_ratio, log_loss, brier, roc_auc, ece
from ucl_gold.ml_xg__evaluation
""",
    ),
    "season_league_table": (
        "League-phase table. Order: points, goal difference, goals, away goals, wins, away wins (UEFA's first tie-breakers)",
        """
with t as (
    select team_key, count(*) as played,
           sum(case when result = 'W' then 1 else 0 end) as won,
           sum(case when result = 'D' then 1 else 0 end) as drawn,
           sum(case when result = 'L' then 1 else 0 end) as lost,
           sum(goals_for) as goals_for, sum(goals_against) as goals_against,
           sum(goal_difference) as goal_difference, sum(points) as points,
           sum(case when not is_home then goals_for else 0 end) as away_goals,
           sum(case when not is_home and result = 'W' then 1 else 0 end) as away_wins
    from ucl_gold.fct_team_match where stage_slug = 'league-phase' group by team_key
), ranked as (
    select row_number() over (order by points desc, goal_difference desc, goals_for desc,
                                       away_goals desc, won desc, away_wins desc) as position, t.*
    from t
)
select r.position, d.team_name, r.played, r.won, r.drawn, r.lost, r.goals_for, r.goals_against,
       r.goal_difference, r.points,
       case when r.position <= 8 then 'Round of 16' when r.position <= 24 then 'Knockout play-offs'
            else 'Eliminated' end as qualification
from ranked r join ucl_gold.dim_team d on d.team_key = r.team_key
""",
    ),
    "season_matches": (
        "All 189 matches of the season",
        f"""
select m.match_id, m.match_date, {STAGE_LABEL} as stage, h.team_name as home_team, a.team_name as away_team,
       m.home_score, m.away_score, m.total_goals, m.decided_by, m.attendance, m.venue_city
from ucl_gold.fct_match m
join ucl_gold.dim_stage s on s.stage_slug = m.stage_slug
join ucl_gold.dim_team h on h.team_key = m.home_team_key
join ucl_gold.dim_team a on a.team_key = m.away_team_key
""",
    ),
    "season_player_totals": (
        "Season totals per player and team (ESPN box scores)",
        """
select d.player_name, t.team_name, sum(p.goals) as goals, sum(p.assists) as assists,
       sum(p.shots) as shots, sum(case when p.appeared then 1 else 0 end) as appearances
from ucl_gold.fct_player_match p
join ucl_gold.dim_player d on d.player_id = p.player_id
join ucl_gold.dim_team t on t.team_key = p.team_key
group by d.player_name, t.team_name
""",
    ),
    "season_knockout_ties": (
        "Knockout ties with aggregate scores",
        """
select s.stage_order || ' ' || s.stage_name as stage, a.team_name as team_a, b.team_name as team_b,
       k.team_a_aggregate || '-' || k.team_b_aggregate as aggregate, k.n_legs, replace(k.decided_by, '_', ' ') as decided_by,
       case when k.team_a_shootout is not null then k.team_a_shootout || '-' || k.team_b_shootout end as shootout,
       w.team_name as winner
from ucl_gold.fct_knockout_tie k
join ucl_gold.dim_stage s on s.stage_slug = k.stage_slug
join ucl_gold.dim_team a on a.team_key = k.team_a_key
join ucl_gold.dim_team b on b.team_key = k.team_b_key
join ucl_gold.dim_team w on w.team_key = k.winner_team_key
""",
    ),
}


# ---------------------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------------------


@dataclass
class Chart:
    key: str
    title: str
    viz_type: str
    dataset: str
    params: dict
    width: int = 6
    height: int = 50
    description: str | None = None


@dataclass
class Markdown:
    key: str
    text: str
    width: int = 12
    height: int = 20


@dataclass
class Column:
    """Charts stacked vertically inside one row."""

    key: str
    width: int
    items: list[Chart | Markdown]


@dataclass
class Dashboard:
    slug: str
    title: str
    rows: list[list[Chart | Markdown | Column]]
    filters: list[dict] = field(default_factory=list)
    label_colors: dict[str, str] = field(default_factory=dict)


def table_raw(columns, order_by, formats=None, page_length=0, row_limit=1000, bars=True, filters=()):
    return {
        "query_mode": "raw",
        "all_columns": columns,
        "order_by_cols": [json.dumps([c, asc]) for c, asc in order_by],
        "row_limit": row_limit,
        "server_pagination": False,
        "page_length": page_length,
        "include_search": False,
        "show_cell_bars": bars,
        "color_pn": True,
        "allow_rearrange_columns": False,
        "table_timestamp_format": "%Y-%m-%d",
        "column_config": {c: {"d3NumberFormat": f} for c, f in (formats or {}).items()},
        "adhoc_filters": list(filters),
    }


def big_number(m: dict, fmt: str, subheader: str = "") -> dict:
    return {"metric": m, "adhoc_filters": [], "subheader": subheader, "y_axis_format": fmt, "header_font_size": 0.4, "subheader_font_size": 0.15}


def bubble(entity, x, y, size, x_label, y_label, series=None, filters=(), x_bounds=(None, None), y_bounds=(None, None), max_size="25", x_fmt="SMART_NUMBER", y_fmt="SMART_NUMBER"):
    return {
        "entity": entity, "series": series, "x": x, "y": y, "size": size,
        "adhoc_filters": list(filters), "row_limit": 10000, "order_desc": True,
        "color_scheme": "supersetColors", "show_legend": series is not None, "legendType": "scroll", "legendOrientation": "top",
        "max_bubble_size": max_size, "opacity": 0.6, "tooltipSizeFormat": "SMART_NUMBER",
        "x_axis_label": x_label, "y_axis_label": y_label, "x_axis_title_margin": 30, "y_axis_title_margin": 40,
        "xAxisFormat": x_fmt, "y_axis_format": y_fmt, "logXAxis": False, "logYAxis": False,
        "truncateXAxis": True, "truncateYAxis": True, "xAxisBounds": list(x_bounds), "y_axis_bounds": list(y_bounds),
    }


def series_chart(x_axis, metrics, groupby=(), filters=(), y_fmt="SMART_NUMBER", stack=None, orientation="vertical", legend=True, x_title="", y_title=""):
    return {
        "x_axis": x_axis, "time_grain_sqla": None, "x_axis_sort_asc": True, "metrics": metrics, "groupby": list(groupby),
        "adhoc_filters": list(filters), "row_limit": 10000, "order_desc": True, "truncate_metric": True,
        "show_empty_columns": True, "comparison_type": "values", "annotation_layers": [], "color_scheme": "supersetColors",
        "seriesType": "line", "markerEnabled": True, "markerSize": 6, "show_value": False, "stack": stack,
        "orientation": orientation, "show_legend": legend, "legendType": "scroll", "legendOrientation": "right",
        "rich_tooltip": True, "y_axis_format": y_fmt, "y_axis_bounds": [None, None], "truncateYAxis": False,
        "x_axis_title": x_title, "y_axis_title": y_title, "x_axis_title_margin": 30, "y_axis_title_margin": 50,
        "y_axis_title_position": "Left", "sort_series_type": "sum", "extra_form_data": {},
    }


PCT = ".1%"

# -- Tournament simulator ---------------------------------------------------------------

SIM_INTRO = Markdown(
    "sim_intro",
    """## Tournament simulator

**Dixon-Coles** match model (attack and defence ratings, low-score correction), fitted on UCL 2024/25
results only, with ridge shrinkage toward the 2024 **UEFA club coefficients**. At each snapshot the rest of
the competition is played out **10,000 times** (league phase, play-off draw, bracket, extra time and penalties).
Every probability below uses only results known at that snapshot.

Use the **Snapshot** filter to step through the season.""",
    height=26,
)

SIM_CHAMPION = Chart(
    "sim_champion_through_season", "Chance of winning the Champions League, through the season", "echarts_timeseries_line",
    "sim_round_probabilities",
    series_chart("snapshot_label", [metric("MAX(p_champion)", "P(champion)")], groupby=["team_name"],
                 filters=[where("max_p_champion >= 0.05")], y_fmt=".0%", y_title="P(champion)"),
    width=12, height=55,
    description="Teams that reached at least a 5% title chance at some point. PSG beat Inter 5-0 in the final.",
)
SIM_TABLE = Chart(
    "sim_stage_probabilities", "How far each team gets (selected snapshot)", "table", "sim_round_probabilities",
    table_raw(
        ["team_name", "pot", "p_top8", "p_knockout", "p_reach_r16", "p_reach_qf", "p_reach_sf", "p_reach_final", "p_champion"],
        [("p_champion", False), ("p_reach_final", False), ("p_reach_qf", False)],
        {c: PCT for c in ["p_top8", "p_knockout", "p_reach_r16", "p_reach_qf", "p_reach_sf", "p_reach_final", "p_champion"]},
        page_length=12,
    ),
    width=7, height=70,
)
SIM_RATINGS = Chart(
    "sim_team_strength", "Team strength at the selected snapshot (bubble size = title chance)", "bubble_v2", "sim_round_probabilities",
    bubble("team_name", metric("MAX(attack)", "Attack"), metric("MAX(defence)", "Defence"), metric("MAX(p_champion) + 0.002", "P(champion)"),
           "Attack rating (higher scores more)", "Defence rating (higher concedes less)", max_size="40"),
    width=5, height=70,
    description="Pre-season uses the coefficient prior only; later snapshots use Dixon-Coles fitted on results so far.",
)
SIM_EVAL = Chart(
    "sim_model_evaluation", "Walk-forward evaluation (lower is better)", "table", "sim_evaluation",
    table_raw(["evaluation_window", "model", "n_matches", "log_loss", "rps"],
              [("evaluation_window", False), ("log_loss", True)], {"log_loss": ".4f", "rps": ".4f"}, bars=False),
    width=5, height=62,
    description="Selected: dc_coef_prior_ridge4. Ridge = pull toward the coefficient prior; chosen on the league phase, knockouts held out.",
)
SIM_MATCHES = Chart(
    "sim_match_predictions", "Pre-match probabilities vs 90-minute results", "table", "sim_match_predictions",
    table_raw(["match_date", "stage", "home_team", "away_team", "p_home", "p_draw", "p_away", "score_90", "result_90"],
              [("match_date", False)], {"p_home": ".0%", "p_draw": ".0%", "p_away": ".0%"}, page_length=12),
    width=7, height=62,
)

SNAPSHOT_FILTER = {
    "key": "snapshot", "name": "Snapshot", "dataset": "sim_round_probabilities", "column": "snapshot_label",
    "default": "2 After league", "multi": False, "excluded": ["sim_champion_through_season", "sim_model_evaluation", "sim_match_predictions"],
}

# -- Expected goals -------------------------------------------------------------------------

XG_INTRO = Markdown(
    "xg_intro",
    f"""## Expected goals (xG)

Gradient-boosted model on **distance, angle, header and penalty**, trained on 66,578 shots from
[StatsBomb Open Data](https://github.com/statsbomb/open-data), tested on 45,869 Wyscout shots
([Pappalardo et al. 2019](https://doi.org/10.6084/m9.figshare.c.4415000), CC BY 4.0), then applied to the 4,571
UCL 2024/25 shots with a location (parsed from ESPN match commentary). The model knows where the shot was
taken from, not where the goalkeeper or defenders were.

<img src="{STATSBOMB_LOGO}" alt="StatsBomb" height="36">""",
    height=30,
)

XG_TOTAL = Chart("xg_total", "Total xG", "big_number_total", "xg_shots", big_number(metric("SUM(xg)", "xG"), ",.1f", "UCL 2024/25, shots with a location"), width=3, height=22)
XG_GOALS = Chart("xg_goals", "Goals from those shots", "big_number_total", "xg_shots", big_number(metric("SUM(goals)", "Goals"), ",.0f", "Own goals not included"), width=3, height=22)
XG_RATIO = Chart("xg_ratio", "xG / goals", "big_number_total", "xg_shots", big_number(metric("SUM(xg) / SUM(goals)", "xG / goals"), ".2f", "1.00 = calibrated in total"), width=3, height=22)
XG_PER_SHOT = Chart("xg_per_shot", "Average xG per shot", "big_number_total", "xg_shots", big_number(metric("AVG(xg)", "xG per shot"), ".3f", "Penalties included"), width=3, height=22)

XG_SURFACE = Chart(
    "xg_surface", "Model xG by shot location (foot, non-penalty)", "heatmap_v2", "xg_pitch_grid",
    {
        "x_axis": "metres_from_centre", "groupby": "metres_from_goal_line", "metric": metric("MAX(xg)", "xG"),
        "adhoc_filters": [where("body_part = 'Foot'"), where("metres_from_goal_line <= 30")], "row_limit": 10000,
        "sort_x_axis": "alpha_asc", "sort_y_axis": "alpha_asc", "normalize_across": "heatmap", "legend_type": "continuous",
        "linear_color_scheme": "schemeYlOrRd", "xscale_interval": 4, "yscale_interval": 2, "left_margin": "auto", "bottom_margin": "auto",
        "value_bounds": [None, None], "y_axis_format": ".2f", "show_legend": True, "show_percentage": False, "show_values": False,
        "normalized": False, "time_format": "smart_date",
    },
    width=6, height=70,
    description="Rows: metres out from the goal line. Columns: metres left/right of the centre of the goal (posts at +/-3.66 m).",
)
XG_SHOT_MAP = Chart(
    "xg_shot_map", "Shot map (bubble size = xG)", "bubble_v2", "xg_shots",
    bubble("shot_id", metric("MAX(y_m) - 34", "Metres from centre"), metric("105 - MAX(x_m)", "Metres from goal line"), metric("MAX(xg)", "xG"),
           "Metres left/right of centre", "Metres from goal line", series="result",
           filters=[where("not is_penalty")], x_bounds=(-34, 34), y_bounds=(0, 40), max_size="18"),
    width=6, height=70,
    description="Filtered by the Team filter. Penalties and shots without a location are not drawn.",
)
XG_TEAMS = Chart(
    "xg_team_season", "xG for and against per match, by team (bubble size = goals scored)", "bubble_v2", "xg_team_match",
    bubble("team_name", metric("SUM(xg) / COUNT(*)", "xG per match"), metric("SUM(xg_against) / COUNT(*)", "xG against per match"),
           metric("SUM(goals_for)", "Goals"), "xG per match", "xG against per match (lower is better)", max_size="30",
           x_fmt=".2f", y_fmt=".2f"),
    width=6, height=70,
)
XG_PLAYERS = Chart(
    "xg_players", "Players: non-penalty goals minus non-penalty xG", "table", "xg_player_season",
    table_raw(["player_name", "team_name", "shots", "np_goals", "np_xg", "np_goals_minus_np_xg"],
              [("np_goals_minus_np_xg", False)], {"np_xg": ".2f", "np_goals_minus_np_xg": "+.2f"},
              page_length=15, filters=[where("shots >= 5")]),
    width=6, height=70,
    description="Players with at least 5 shots with a location.",
)
XG_MATCHES = Chart(
    "xg_matches", "Matches: goals and xG", "table", "xg_team_match",
    table_raw(["match_date", "stage", "team_name", "opponent_name", "goals_for", "goals_against", "xg", "xg_against"],
              [("match_date", False)], {"xg": ".2f", "xg_against": ".2f"}, page_length=12),
    width=12, height=55,
)
XG_CALIBRATION = Chart(
    "xg_calibration", "Calibration: predicted xG vs actual goal rate", "bubble_v2", "xg_calibration",
    bubble("bin_id", metric("MAX(mean_xg)", "Mean xG"), metric("MAX(goal_rate)", "Goal rate"),
           metric("MAX(CASE WHEN dataset = 'Perfect calibration' THEN 1 ELSE 3 END)", "Point"),
           "Mean predicted xG in bin", "Observed goal rate", series="dataset", max_size="12", x_fmt=".2f", y_fmt=".2f",
           x_bounds=(0, 0.8), y_bounds=(0, 0.8)),
    width=5, height=65,
    description="Ten equal-count bins per dataset. Points on the diagonal are perfectly calibrated.",
)
XG_EVAL = Chart(
    "xg_evaluation", "Model scores (log loss: lower is better; AUC: higher is better)", "table", "xg_evaluation",
    table_raw(["dataset", "model", "n_shots", "xg_goal_ratio", "log_loss", "roc_auc", "ece"],
              [("dataset", True), ("log_loss", True)],
              {"xg_goal_ratio": ".2f", "log_loss": ".4f", "roc_auc": ".3f", "ece": ".4f"}, bars=False),
    width=7, height=65,
)

TEAM_FILTER = {
    "key": "team", "name": "Team", "dataset": "xg_shots", "column": "team_name", "default": "Paris Saint-Germain", "multi": True,
    "excluded": ["xg_surface", "xg_team_season", "xg_calibration", "xg_evaluation", "xg_total", "xg_goals", "xg_ratio", "xg_per_shot"],
}

# -- Season overview ------------------------------------------------------------------------

SEASON_INTRO = Markdown(
    "season_intro",
    """## UEFA Champions League 2024/25

First season of the 36-team league phase: 144 league matches, 16 play-off matches, 29 knockout
matches. Paris Saint-Germain beat Inter 5-0 in the final in Munich on 31 May 2025.
Results, line-ups and box scores from ESPN, cross-checked against openfootball and UEFA's official totals.""",
    height=18,
)
SEASON_MATCHES = Chart("season_n_matches", "Matches", "big_number_total", "season_matches", big_number(metric("COUNT(*)", "Matches"), ",.0f"), width=3, height=20)
SEASON_GOALS = Chart("season_goals", "Goals", "big_number_total", "season_matches", big_number(metric("SUM(total_goals)", "Goals"), ",.0f", "Shoot-outs not included"), width=3, height=20)
SEASON_GPM = Chart("season_goals_per_match", "Goals per match", "big_number_total", "season_matches", big_number(metric("AVG(total_goals)", "Goals per match"), ".2f"), width=3, height=20)
SEASON_CROWD = Chart("season_attendance", "Total attendance", "big_number_total", "season_matches", big_number(metric("SUM(attendance)", "Attendance"), ".3s"), width=3, height=20)
SEASON_TABLE = Chart(
    "season_league_table", "League phase table", "table", "season_league_table",
    table_raw(["position", "team_name", "played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_difference", "points", "qualification"],
              [("position", True)], {"goal_difference": "+d"}, bars=False),
    width=7, height=110,
    description="Top 8 to the round of 16, 9-24 to the knockout play-offs.",
)
SEASON_BY_STAGE = Chart(
    "season_goals_by_stage", "Goals per match by stage", "echarts_timeseries_bar", "season_matches",
    {**series_chart("stage", [metric("AVG(total_goals)", "Goals per match")], y_fmt=".2f", legend=False), "xAxisLabelRotation": 45},
    width=5, height=45,
)
SEASON_SCORERS = Chart(
    "season_top_scorers", "Top scorers (5+ goals)", "table", "season_player_totals",
    table_raw(["player_name", "team_name", "goals", "assists", "appearances"],
              [("goals", False), ("assists", False)], filters=[where("goals >= 5")]),
    width=5, height=63,
)
SEASON_TIES = Chart(
    "season_knockout_ties", "Knockout ties", "table", "season_knockout_ties",
    table_raw(["stage", "team_a", "team_b", "aggregate", "decided_by", "shootout", "winner"], [("stage", True)], bars=False, page_length=0),
    width=12, height=75,
)

DASHBOARDS = [
    Dashboard(
        "ucl-season", "UCL 2024/25 · Season overview",
        [[SEASON_INTRO], [SEASON_MATCHES, SEASON_GOALS, SEASON_GPM, SEASON_CROWD],
         [SEASON_TABLE, Column("season_right", 5, [SEASON_BY_STAGE, SEASON_SCORERS])], [SEASON_TIES]],
    ),
    Dashboard(
        "ucl-simulator", "UCL 2024/25 · Tournament simulator",
        [[SIM_INTRO], [SIM_CHAMPION], [SIM_TABLE, SIM_RATINGS], [SIM_MATCHES, SIM_EVAL]],
        filters=[SNAPSHOT_FILTER],
        # One distinct colour per contender (the default palette repeats greys on the dark theme)
        label_colors={
            "Paris Saint-Germain": "#4C9AFF", "Inter": "#A78BFA", "Arsenal": "#EF4444", "Barcelona": "#F97316",
            "Liverpool": "#10B981", "Bayern Munich": "#EC4899", "Real Madrid": "#E5E7EB",
            "Borussia Dortmund": "#FACC15", "Manchester City": "#67E8F9", "Atalanta": "#94A3B8",
        },
    ),
    Dashboard(
        "ucl-xg", "UCL 2024/25 · Expected goals",
        [[XG_INTRO], [XG_TOTAL, XG_GOALS, XG_RATIO, XG_PER_SHOT], [XG_SURFACE, XG_SHOT_MAP], [XG_TEAMS, XG_PLAYERS],
         [XG_MATCHES], [XG_CALIBRATION, XG_EVAL]],
        filters=[TEAM_FILTER],
    ),
]


# Column headers shown in tables and filters (shared by every dataset).
LABELS = {
    "team_name": "Team", "opponent_name": "Opponent", "player_name": "Player", "pot": "Pot",
    "snapshot_label": "Snapshot", "p_top8": "Top 8", "p_knockout": "Top 24", "p_reach_r16": "R16",
    "p_reach_qf": "QF", "p_reach_sf": "SF", "p_reach_final": "Final", "p_champion": "Champion",
    "evaluation_window": "Evaluation window", "model": "Model", "n_matches": "Matches", "log_loss": "Log loss",
    "rps": "RPS", "brier": "Brier", "is_selected": "Selected", "match_date": "Date", "stage": "Stage",
    "home_team": "Home", "away_team": "Away", "p_home": "Home win", "p_draw": "Draw", "p_away": "Away win",
    "score_90": "Score (90')", "result_90": "Result (90')", "goals_for": "GF", "goals_against": "GA",
    "xg": "xG", "xg_against": "xGA", "shots": "Shots", "np_goals": "NP goals", "np_xg": "NP xG",
    "np_goals_minus_np_xg": "NP goals - NP xG", "dataset": "Dataset", "n_shots": "Shots", "goals": "Goals",
    "assists": "Assists", "appearances": "Apps", "xg_goal_ratio": "xG / goals", "roc_auc": "AUC", "ece": "ECE",
    "position": "#", "played": "P", "won": "W", "drawn": "D", "lost": "L", "goal_difference": "GD",
    "points": "Pts", "qualification": "Next", "team_a": "Team A", "team_b": "Team B", "aggregate": "Agg.",
    "decided_by": "Decided by", "shootout": "Pens", "winner": "Winner", "result": "Result",
}

# ---------------------------------------------------------------------------------------
# Bundle writer
# ---------------------------------------------------------------------------------------


def _columns(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cols = []
    for name, dtype, *_ in con.execute(f"describe ({sql})").fetchall():
        is_dttm = dtype.startswith(("DATE", "TIMESTAMP"))
        cols.append({
            "column_name": name, "verbose_name": LABELS.get(name), "is_dttm": is_dttm, "is_active": True, "type": dtype,
            "advanced_data_type": None, "groupby": True, "filterable": True, "expression": None,
            "description": None, "python_date_format": None, "extra": {},
        })
    return cols


def _position(dash: Dashboard, chart_ids: dict[str, int]) -> dict:
    pos = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": dash.title}},
    }
    for i, row in enumerate(dash.rows):
        row_id = f"ROW-{dash.slug}-{i}"
        pos["GRID_ID"]["children"].append(row_id)
        pos[row_id] = {"type": "ROW", "id": row_id, "children": [], "parents": ["ROOT_ID", "GRID_ID"],
                       "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for item in row:
            parents = ["ROOT_ID", "GRID_ID", row_id]
            if isinstance(item, Column):
                col_id = f"COLUMN-{item.key}"
                pos[col_id] = {"type": "COLUMN", "id": col_id, "children": [], "parents": parents,
                               "meta": {"width": item.width, "background": "BACKGROUND_TRANSPARENT"}}
                for child in item.items:
                    pos[col_id]["children"].append(_component(pos, child, parents + [col_id], chart_ids))
                pos[row_id]["children"].append(col_id)
            else:
                pos[row_id]["children"].append(_component(pos, item, parents, chart_ids))
    return pos


def _component(pos: dict, item: Chart | Markdown, parents: list[str], chart_ids: dict[str, int]) -> str:
    if isinstance(item, Markdown):
        cid = f"MARKDOWN-{item.key}"
        pos[cid] = {"type": "MARKDOWN", "id": cid, "children": [], "parents": parents,
                    "meta": {"width": item.width, "height": item.height, "code": item.text}}
    else:
        cid = f"CHART-{item.key}"
        pos[cid] = {"type": "CHART", "id": cid, "children": [], "parents": parents,
                    "meta": {"width": item.width, "height": item.height, "chartId": chart_ids[item.key],
                             "uuid": uid("chart", item.key), "sliceName": item.title}}
    return cid


def _charts(dash: Dashboard) -> list[Chart]:
    items = [i for row in dash.rows for i in row]
    flat = [c for i in items for c in (i.items if isinstance(i, Column) else [i])]
    return [c for c in flat if isinstance(c, Chart)]


def _native_filter(f: dict, chart_ids: dict[str, int], dash_charts: list[str]) -> dict:
    default = [f["default"]] if f.get("default") else []
    return {
        "id": f"NATIVE_FILTER-{f['key']}", "name": f["name"], "filterType": "filter_select", "type": "NATIVE_FILTER",
        "targets": [{"datasetUuid": uid("dataset", f["dataset"]), "column": {"name": f["column"]}}],
        "controlValues": {"enableEmptyFilter": not f["multi"], "defaultToFirstItem": False, "multiSelect": f["multi"],
                          "searchAllOptions": False, "inverseSelection": False},
        "defaultDataMask": {
            "extraFormData": {"filters": [{"col": f["column"], "op": "IN", "val": default}]} if default else {},
            "filterState": {"value": default or None, "label": ", ".join(default)},
            "ownState": {},
        },
        "cascadeParentIds": [], "description": "",
        "scope": {"rootPath": ["ROOT_ID"], "excluded": [chart_ids[k] for k in f["excluded"]]},
        "chartsInScope": [chart_ids[k] for k in dash_charts if k not in f["excluded"]],
        "tabsInScope": [],
    }


def build(path: str) -> None:
    con = duckdb.connect(SNAPSHOT, read_only=True)
    db_uuid = uid("database", DATABASE_NAME)
    files: dict[str, dict] = {}
    files["metadata.yaml"] = {"version": "1.0.0", "type": "Dashboard", "timestamp": datetime.now(timezone.utc).isoformat()}
    files["databases/ucl_serving.yaml"] = {
        "database_name": DATABASE_NAME,
        "sqlalchemy_uri": f"duckdb:///{SNAPSHOT}",
        "cache_timeout": None, "expose_in_sqllab": True, "allow_run_async": False, "allow_ctas": False,
        "allow_cvas": False, "allow_dml": False, "allow_file_upload": False,
        "extra": {"allows_virtual_table_explore": True, "engine_params": {"connect_args": {"read_only": True}}},
        "uuid": db_uuid, "version": "1.0.0",
    }
    for name, (description, sql) in DATASETS.items():
        files[f"datasets/ucl_serving/{name}.yaml"] = {
            "table_name": name, "main_dttm_col": None, "description": description, "default_endpoint": None,
            "offset": 0, "cache_timeout": None, "catalog": None, "schema": "ucl_gold", "sql": sql.strip(), "params": None,
            "template_params": None, "filter_select_enabled": True, "fetch_values_predicate": None, "extra": None,
            "normalize_columns": False, "always_filter_main_dttm": False, "uuid": uid("dataset", name),
            "metrics": [{"metric_name": "count", "verbose_name": "Rows", "metric_type": "count", "expression": "COUNT(*)",
                         "description": None, "d3format": None, "currency": None, "extra": {}, "warning_text": None}],
            "columns": _columns(con, sql), "version": "1.0.0", "database_uuid": db_uuid,
        }

    chart_ids: dict[str, int] = {}
    for dash in DASHBOARDS:
        for item in _charts(dash):
            chart_ids[item.key] = len(chart_ids) + 1
            files[f"charts/{item.key}.yaml"] = {
                "slice_name": item.title, "description": item.description, "certified_by": None,
                "certification_details": None, "viz_type": item.viz_type,
                "params": {"viz_type": item.viz_type, **item.params}, "query_context": None, "cache_timeout": None,
                "uuid": uid("chart", item.key), "version": "1.0.0", "dataset_uuid": uid("dataset", item.dataset),
            }
    for dash in DASHBOARDS:
        dash_charts = [c.key for c in _charts(dash)]
        files[f"dashboards/{dash.slug}.yaml"] = {
            "dashboard_title": dash.title, "description": None, "css": "", "slug": dash.slug, "certified_by": None,
            "certification_details": None, "published": True, "uuid": uid("dashboard", dash.slug),
            "position": _position(dash, chart_ids),
            "metadata": {
                "color_scheme": "supersetColors", "refresh_frequency": 0, "expanded_slices": {},
                "label_colors": {"Goal": "#FFB000", "No goal": "#5B8DB8", "Perfect calibration": "#888888",
                                 "UCL 2024/25": "#E04355", "StatsBomb (5-fold CV)": "#1FA8C9",
                                 "Wyscout 2017/18 (transfer)": "#5AC189", **dash.label_colors},
                "shared_label_colors": [], "color_scheme_domain": [], "timed_refresh_immune_slices": [],
                "cross_filters_enabled": False, "chart_configuration": {}, "global_chart_configuration": {},
                "native_filter_configuration": [_native_filter(f, chart_ids, dash_charts) for f in dash.filters],
            },
            "version": "1.0.0",
        }
    con.close()

    root = "ucl_dashboards"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(f"{root}/{name}", yaml.safe_dump(content, sort_keys=False, allow_unicode=True))
    with open(path, "wb") as fh:
        fh.write(buf.getvalue())
    print(f"wrote {path}: {len(DATASETS)} datasets, {len(chart_ids)} charts, {len(DASHBOARDS)} dashboards")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ucl_dashboards.zip")
