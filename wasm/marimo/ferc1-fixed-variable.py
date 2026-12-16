import marimo

__generated_with = "0.23.13"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Phase 1 Report: FERC Form 1 Non-Fuel O&M Fixed vs. Variable Cost Breakdown

    The FERC 1 plants table does not report total fixed and variable plant costs.
    It does, however, report 23 categorical cost values that can theoretically be allocated into fixed or variable cost categories using statistical analysis to determine the proper breakdown per plant.

    We say a cost or expense is "fixed" if its variation is unrelated to how much electricity is generated.

    We say a cost or expense is "variable" if its variation is proportional to, or anti-proportional to, how much electricity is generated.

    We expect that fixed-ness and variability are most easily observed by comparing measurements that all belong to the same plant.

    Goals:

    * Classify each of the 23 categorical cost columns in `out_ferc1__yearly_all_plants` as fixed, variable, or indeterminate, and provide numerical reasoning
    * Determine the relative usefulness of columns other than the 23 cost columns and `net_generation_mwh`, particularly `capacity_mw` and `plant_type`
    * Identify potential directions for a Phase 2 SOW

    Results:

    * Modeling costs across plants is not effective; any fixed/variable signal is swamped by differences in plant size.
    * Modeling costs within each plant is more effective, and we are able to identify differences in different cost columns' relationships with net generation.
    * There is substantial variation in fixed/variable behavior of a cost column between different plants.
    * **There are no annual FERC Form 1 non-fuel cost columns that consistently show a moderate to strong correlation with net generation.**
      * If we accept weak correlations (R2=0.2), we can count `opex_boiler`, `opex_steam`, and `opex_pumping` among the variable cost columns.
    * Plant type, capex columns (collected as balances), and EIA metadata are top candidates for exploration in Phase 2.
    """)


@app.cell
def _(mo):
    mo.md(
        "**Caution: Expect double-counting.**\n\nDue to the preponderance of inconsistently-marked subtotals in FERC1 data, we must consider all aggregated expenses and generation below to be overestimates."
    ).callout(kind="danger")


@app.cell
def _():
    import warnings

    import altair as alt
    import numpy as np
    import pandas as pd
    import pyarrow as pa

    import marimo as mo

    return alt, mo, np, pd, warnings


@app.cell
def _(pd):
    def pudl(name):
        return pd.read_parquet(
            f"https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.10.0/{name}.parquet"
        )

    return (pudl,)


@app.cell
def _(pudl):
    out_ferc1__yearly_all_plants = pudl("out_ferc1__yearly_all_plants").assign(
        installation_age=lambda x: x.report_year - x.installation_year,
        construction_age=lambda x: x.report_year - x.construction_year,
    )
    out_ferc1__yearly_all_plants.fillna({"plant_type": "null"}, inplace=True)
    None
    return (out_ferc1__yearly_all_plants,)


@app.cell
def _(out_ferc1__yearly_all_plants):
    opex_all = [
        c
        for c in out_ferc1__yearly_all_plants.columns
        if c.startswith("opex_")
        and not c.endswith("_per_mwh")
        and c != "opex_production_total"
        and c != "opex_production_before_pumping"
        and c != "opex_total_nonfuel"
    ]
    capex_all = [
        c
        for c in out_ferc1__yearly_all_plants.columns
        if c.startswith("capex_")
        and not "_per_kw" in c
        and not "_per_mw" in c
        and not c.endswith("total")
    ] + ["asset_retirement_cost"]
    return capex_all, opex_all


@app.cell
def _(capex_all, opex_all):
    """
    Encode subtotal mappings using XBRL documentation.

    Currently unused, but may become important in followups.
    """
    subtotals = {k: [] for k in (opex_all + capex_all)}
    subtotals["capex_total"] = [
        # 402 only
        "capex_land",
        "capex_structures",
        "capex_equipment",
        "asset_retirement_cost",
        # +406
        "capex_facilities",
        "capex_roads",
        # +408
        "capex_wheels_turbines_generators",
        "capex_equipment_electric",
        "capex_equipment_misc",
    ]
    subtotals["opex_production_total"] = [
        # 402 only
        "opex_operations",
        "opex_fuel",
        "opex_coolants",
        "opex_steam",
        "opex_steam_other",
        "opex_transfer",
        "opex_electric",
        "opex_misc_power",
        "opex_rents",
        "opex_allowances",
        "opex_engineering",
        "opex_structures",
        "opex_boiler",
        "opex_plant",
        "opex_misc_steam",
        # +406
        "opex_water_for_power",
        "opex_hydraulic",
        "opex_generation_misc",
        "opex_dams",
        "opex_misc_plant",
    ]
    subtotals["opex_production_before_pumping"] = [
        # 408
        "opex_operations",
        "opex_water_for_power",
        "opex_pumped_storage",
        "opex_electric",
        "opex_generation_misc",
        "opex_rents",
        "opex_engineering",
        "opex_structures",
        "opex_dams",
        "opex_plant",
        "opex_misc_plant",
    ]
    subtotals["opex_total"] = [
        # 408
        "opex_production_before_pumping",
        "opex_pumping",
    ]


@app.cell
def _(capex_all, mo, opex_all):
    correlate_selector = mo.ui.dropdown(
        label="expense column", options=opex_all + capex_all, value=opex_all[0]
    )
    variable_selector = mo.ui.dropdown(
        label="variable indicator",
        options=[
            "net_generation_mwh",
            "capacity_factor",
        ],
        value="net_generation_mwh",
    )
    fixed_selector = mo.ui.dropdown(
        label="fixed indicator",
        options=[
            "capacity_mw",
            "avg_num_employees",
            "installation_age",
            "construction_age",
            "report_year",
        ],
        value="capacity_mw",
    )
    additional_selector = mo.ui.dropdown(
        label="series indicator",
        options=[
            "plant_type",
            "capacity_mw",
            "avg_num_employees",
        ],
        value="plant_type",
    )
    return (
        additional_selector,
        correlate_selector,
        fixed_selector,
        variable_selector,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Across plants

    There are hundreds of plants that report the FERC Form 1. Given a choice between a within-plants model and one that works across plants, the across-plants model will be simpler, less prone to overfitting, and more durable, so we'll start there.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Exploratory Data Analysis

    First let's look at each expense column plotted against different indicators of variable and fixed expenditures.

    Variable:
    * `net_generation_mwh` - this is usually what is meant when someone says "how much electricity is generated"
    * `capacity_factor` - if plants running near maximum capacity display the same expense behaviors relative to plants running far below capacity regardless of how large or small the plant is, this could be a more stable indicator across plants of different sizes

    Fixed:
    * `capacity_mw` - if an expenditure more closely tracks capacity than net generation, it could indicate fixed overhead due to the size of the plant
    * `avg_num_employees` - same, but measuring size by staffing requirements
    * `installation_age` - some costs may be linked to aging equipment
    * `construction_age` - same
    * `report_year` - costs rise over time irrespective of generation

    Series:
    * `plant_type` - different generation technologies may display different fixed/variable cost behaviors
    * `capacity_mw` - different sizes of plant may display different fixed/variable cost behaviors
    * `avg_num_employees` - same, but measuring size by staffing requirements
    """)


@app.cell
def _(
    additional_selector,
    alt,
    clean__out_ferc1__yearly_all_plants,
    correlate_selector,
    fixed_selector,
    mo,
    np,
    variable_selector,
):
    def make_column_scatter_chart(base, color, trim=0.001):
        df = clean__out_ferc1__yearly_all_plants.dropna(
            subset=[base, correlate_selector.value, color]
        )
        df = df.loc[
            (df[base] > -np.inf)
            & (df[base] < np.inf)
            & (df[correlate_selector.value] > -np.inf)
            & (df[correlate_selector.value] < np.inf)
        ]
        base_range = df[base].quantile([trim, 1 - trim])
        correlate_range = df[correlate_selector.value].quantile([trim, 1 - trim])
        df = df.loc[
            df[base].between(base_range.iloc[0], base_range.iloc[1])
            & df[correlate_selector.value].between(
                correlate_range.iloc[0], correlate_range.iloc[1]
            )
        ]
        # df returned here for use in debugging
        return df, mo.ui.altair_chart(
            alt.Chart(
                df[[base, correlate_selector.value, color, "record_id"]],
                title=alt.Title(
                    f"{correlate_selector.value} vs {base}",
                    subtitle=f"{df.shape[0]} records",
                ),
            )
            .mark_point(size=5, opacity=0.8, strokeWidth=0.7)
            .encode(
                x=alt.X(base).scale(zero=False),
                y=correlate_selector.value,
                color=alt.Color(color),
                tooltip="record_id",
            )
        )

    column_scatter_chart_variable = make_column_scatter_chart(
        variable_selector.value, additional_selector.value
    )[1]
    column_scatter_chart_fixed = make_column_scatter_chart(
        fixed_selector.value, additional_selector.value
    )[1]
    return column_scatter_chart_fixed, column_scatter_chart_variable


@app.cell
def _(
    additional_selector,
    correlate_selector,
    fixed_selector,
    mo,
    variable_selector,
):
    mo.vstack(
        [
            correlate_selector,
            mo.hstack([variable_selector, fixed_selector]),
            additional_selector,
        ]
    )


@app.cell
def _(column_scatter_chart_fixed, column_scatter_chart_variable, mo):
    mo.hstack([column_scatter_chart_variable, column_scatter_chart_fixed])


@app.cell
def _(column_scatter_chart_fixed, column_scatter_chart_variable, mo):
    """Display additional information about selected points in plots above. Useful for outlier exploration."""
    mo.stop(
        column_scatter_chart_variable.value.empty
        and column_scatter_chart_fixed.value.empty
    )

    def display_selection(df):
        return mo.plain(
            df[
                ["record_id"]  # ,"utility_name_ferc1","avg_num_employees"]
            ]
            .reset_index(drop=True)
            .T,
        )

    mo.vstack(
        [
            mo.md("### Selections"),
            mo.hstack(
                [
                    display_selection(column_scatter_chart_variable.value),
                    display_selection(column_scatter_chart_fixed.value),
                ]
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Observations

    * Some columns have a visible overall relationship with fixed/variable indicators (netgen, capacity, etc.), but not all
    * Some columns have a visible relationship with fixed/variable indicators only within certain plant types
    * Some columns have a visible relationship with fixed/variable indicators across multiple plant types, but the exact relationship (slope) is different for different plant types
    * Missing plant type ("null") sometimes contains visible relationships; this is unexpected and unfortunate
    * Capacity is severely entangled with netgen
    * Capacity factor not a good variable-costs indicator
    * Installation and construction age not obviously useful here
    """)


@app.cell
def _(
    capex_all,
    clean__out_ferc1__yearly_all_plants,
    fixed_selector,
    opex_all,
    pd,
    variable_selector,
):
    def pearsons_by_planttype():
        dfs = []
        selections = [variable_selector.value, fixed_selector.value]
        for grp, df in clean__out_ferc1__yearly_all_plants.groupby("plant_type"):
            dfs.append(
                pd.DataFrame(
                    {x: df[opex_all + capex_all].corrwith(df[x]) for x in selections}
                    | {
                        "Plant type": [grp] * (len(opex_all) + len(capex_all)),
                    }
                ).reset_index()
            )
        df = pd.concat(dfs)
        centers = df[["index"] + selections].groupby("index").mean().reset_index()
        spreads = df[["index"] + selections].groupby("index").std()
        spreads = spreads.fillna(
            value={x: spreads[x].min() / 2 for x in selections}
        ).reset_index()

        return df, centers, spreads

    return (pearsons_by_planttype,)


@app.cell
def _(alt, fixed_selector, pearsons_by_planttype, variable_selector):
    def make_pt_corr_chart(selection):
        df = pearsons_by_planttype()[0]
        df = df.loc[df["index"] == selection]
        return (
            alt.Chart(
                df,
                title=alt.Title(
                    "Pearson's Correlation with fixed vs variable costs",
                    subtitle=f"{selection}; by plant type",
                ),
            )
            .mark_point()
            .encode(
                x=alt.X(variable_selector.value).scale(domain=[-1, 1]),
                y=alt.Y(fixed_selector.value).scale(domain=[-1, 1]),
                color="Plant type",
                tooltip="Plant type",
            )
            + alt.Chart()
            .mark_rule(strokeDash=[2, 2])
            .encode(
                x=alt.value(0),
                y=alt.value("height"),
                x2=alt.value("width"),
                y2=alt.value(0),
            )
            + alt.Chart()
            .mark_rule(strokeDash=[2, 2])
            .encode(
                x=alt.value("width"),
                y=alt.value("height"),
                x2=alt.value(0),
                y2=alt.value(0),
            )
        )

    return (make_pt_corr_chart,)


@app.cell
def _(
    alt,
    capex_all,
    clean__out_ferc1__yearly_all_plants,
    fixed_selector,
    mo,
    opex_all,
    pd,
    variable_selector,
):
    def make_corr_chart():
        df = pd.DataFrame(
            {
                x: clean__out_ferc1__yearly_all_plants[opex_all + capex_all].corrwith(
                    clean__out_ferc1__yearly_all_plants[x]
                )
                for x in [variable_selector.value, fixed_selector.value]
            }
            | {"prefix": ["opex"] * len(opex_all) + ["capex"] * len(capex_all)}
        ).reset_index()
        base = alt.Chart(
            df,
            title=alt.Title(
                "Pearson's Correlation with fixed vs variable costs",
                subtitle="All plant types together",
            ),
        )
        points = base.mark_point().encode(
            x=alt.X(variable_selector.value).scale(domain=[-1, 1]),
            y=alt.Y(fixed_selector.value).scale(domain=[-1, 1]),
            color="prefix",
            tooltip="index",
        )
        xey = alt.Chart().mark_rule(strokeDash=[2, 2]).encode(
            x=alt.value(0),
            y=alt.value("height"),
            x2=alt.value("width"),
            y2=alt.value(0),
        ) + alt.Chart().mark_rule(strokeDash=[2, 2]).encode(
            x=alt.value("width"),
            y=alt.value("height"),
            x2=alt.value(0),
            y2=alt.value(0),
        )
        return df, points + xey

    df, ch = make_corr_chart()
    corr_chart = mo.ui.altair_chart(ch)
    return corr_chart, df


@app.cell
def _(corr_chart, df, make_pt_corr_chart, mo, warnings):

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pt_corr_chart = mo.ui.altair_chart(
            make_pt_corr_chart(corr_chart.apply_selection(df)["index"].values[0])
        )
    return (pt_corr_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Correlation analysis

    Now let's quantify the rough relationships we observed in the EDA above.

    We want to be able to distinguish columns that track fixed costs from columns that track variable costs when we do not separate data by plant. If we compute the Pearson's correlation of an expense column with our variable-cost and fixed-cost indicators, and then plot those correlation coefficients against one another, we can see whether that column more closely tracks variable or fixed costs respectively.

    In the left plot below, each point represents an expense column, colored by whether the column name has prefix `opex` or `capex`. We expect blue points (capex columns) to lie in the north or south quadrant, showing they are more closely correlated to our fixed-cost indicator than to our variable-cost indicator. We expect orange points (opex columns) to lie in the east or west quadrant, showing they are more closely correlated to our variable-cost indicator than to our fixed-cost indicator.

    Since we see some blue points in the east quadrant, and some orange points in the north quadrant, it seems that some columns thought to measure fixed costs are more likely to actually measure variable costs, and vice versa.

    In the righthand plot we demonstrate that these correlations vary significantly by plant type. Click a point in the left plot to drill into that column in the righthand plot. Each point represents a plant type within that expense column. We expect most plant types to lie in the north or south quadrant for capex columns, and most plant types to lie in the east or west quadrant for opex columns. However, even columns which seem unambiguously correlated with our variable-cost indicator in the left plot have some plant types appearing in the north or south quadrant in the righthand plot.
    """)


@app.cell
def _(corr_chart, mo, pt_corr_chart):
    mo.hstack([corr_chart, pt_corr_chart], justify="start")


@app.cell(hide_code=True)
def _(out_ferc1__yearly_all_plants):
    """Label and remove outliers."""

    wtf_netgen_mwh = (-25_000, 40_000_000)
    wtf_capacity_mw = 50_000
    wtf_record_id = out_ferc1__yearly_all_plants.record_id.loc[
        (out_ferc1__yearly_all_plants.net_generation_mwh > wtf_netgen_mwh[1])
        | (out_ferc1__yearly_all_plants.net_generation_mwh < wtf_netgen_mwh[0])
        | (out_ferc1__yearly_all_plants.capacity_mw > wtf_capacity_mw)
    ].to_list() + ["f1_gnrt_plant_1997_12_181_0_4"]
    clean__out_ferc1__yearly_all_plants = out_ferc1__yearly_all_plants.loc[
        ~out_ferc1__yearly_all_plants.record_id.isin(set(wtf_record_id))
    ]
    return (clean__out_ferc1__yearly_all_plants,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Across plants conclusions

    * Plant type matters deeply
    * `capacity_mw` and `net_generation_mwh` are too entangled across plants; any signal about fixed-ness or variability is easily lost in the differences between large and small plants.
    * The correlation coefficients aren't that great across plants, for most expense columns.
    * It's worth looking at a within-plants model to see if that reveals a clearer relationship.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Within plants

    Let's see what happens if we compare only measurements that all belong to the same plant.
    """)


@app.cell
def _(
    capex_all,
    clean__out_ferc1__yearly_all_plants,
    mo,
    opex_all,
    withinplants_subset,
):
    agg_within_plants = (
        clean__out_ferc1__yearly_all_plants.loc[
            withinplants_subset, capex_all + opex_all + ["plant_id_pudl"]
        ]
        .melt(id_vars=["plant_id_pudl"], value_vars=capex_all + opex_all)
        .groupby(
            [
                "variable",
                "plant_id_pudl",
            ]
        )
        .agg(["mean", "var", "count"])  # NB this definitely double-counts subtotals
    )
    agg_within_plants.columns = agg_within_plants.columns.droplevel(0)
    agg_within_plants = agg_within_plants.loc[
        (agg_within_plants["count"] == 1) | (agg_within_plants["var"] > 0)
    ]

    select_withinplants_expense = mo.ui.dropdown(
        options=capex_all + opex_all, value=opex_all[0]
    )
    return agg_within_plants, select_withinplants_expense


@app.cell
def _(
    capex_all,
    clean__out_ferc1__yearly_all_plants,
    opex_all,
    pd,
    withinplants_subset,
):
    def compute_timeseries_filter():
        options = ["report_year", "installation_age", "construction_age"]
        timeseries_filter_linelevel = (
            clean__out_ferc1__yearly_all_plants.loc[
                withinplants_subset, options + capex_all + opex_all + ["plant_id_pudl"]
            ]
            .melt(id_vars=["plant_id_pudl"] + options, value_vars=capex_all + opex_all)
            .set_index("variable")
            .notna()
        )
        timeseries_filter = pd.DataFrame(index=capex_all + opex_all)
        for o in options:
            timeseries_filter[o] = (
                (timeseries_filter_linelevel[o] & timeseries_filter_linelevel.value)
                .groupby("variable")
                .sum()
            )
        return timeseries_filter

    timeseries_filter = compute_timeseries_filter()
    return (timeseries_filter,)


@app.cell
def _(mo, select_withinplants_expense, timeseries_filter):
    select_withinplants_timeseries = mo.ui.dropdown(
        options=timeseries_filter.columns[
            timeseries_filter.loc[select_withinplants_expense.value] > 0
        ],
        value="report_year",
    )
    return (select_withinplants_timeseries,)


@app.cell
def _(mo):
    select_withinplants_subset = mo.ui.dropdown(
        options=["full", "sample"], value="full"
    )
    return (select_withinplants_subset,)


@app.cell
def _(mo):
    select_withinplants_normalization = mo.ui.dropdown(
        options=["error", "normalized_error"], value="error"
    )
    return (select_withinplants_normalization,)


@app.cell
def _(clean__out_ferc1__yearly_all_plants):
    plant_facts_report_year = clean__out_ferc1__yearly_all_plants.groupby(
        "plant_id_pudl"
    ).report_year.agg(["min", "max", "count"])
    plant_facts_construction_year = clean__out_ferc1__yearly_all_plants.groupby(
        "plant_id_pudl"
    ).construction_year.agg(["min", "max", "count"])
    plant_facts_capacity = clean__out_ferc1__yearly_all_plants.groupby(
        "plant_id_pudl"
    ).capacity_mw.agg(["min", "max"])
    plant_facts_netgen = clean__out_ferc1__yearly_all_plants.groupby(
        "plant_id_pudl"
    ).net_generation_mwh.agg(["min", "max", "mean"])
    plant_facts_ty = (
        clean__out_ferc1__yearly_all_plants.loc[
            clean__out_ferc1__yearly_all_plants.plant_type != "null",
            ["plant_id_pudl", "plant_type"],
        ]
        .value_counts()
        .sort_index()
        .reset_index("plant_type")
    )
    return (
        plant_facts_capacity,
        plant_facts_construction_year,
        plant_facts_netgen,
        plant_facts_report_year,
        plant_facts_ty,
    )


@app.cell(hide_code=True)
def _(pd):
    """Utility for building a stratified random sample of entries."""

    random_state = {"seed": 314159}

    def keep_random_true(ser, n=10):
        random_state["seed"] += 1
        mask = ser.reset_index(drop=True).fillna(False)
        if mask.sum() < n:
            return ser
        kept = mask[mask].sample(n=n, random_state=random_state["seed"])

        result = pd.Series(False, index=ser.index, dtype=ser.dtype, name=ser.name)
        result.iloc[kept.index] = True
        return result

    return keep_random_true, random_state


@app.cell
def _(
    clean__out_ferc1__yearly_all_plants,
    keep_random_true,
    pd,
    plant_facts_ty,
):
    def each_plant_type():
        masks = []
        for p in clean__out_ferc1__yearly_all_plants.plant_type.unique():
            if p == "null":
                continue
            masks.append(keep_random_true(plant_facts_ty.plant_type == p))
        collected = collect_or(masks).groupby("plant_id_pudl").sum() > 0
        result = pd.Series(
            False, index=clean__out_ferc1__yearly_all_plants.plant_id_pudl.unique()
        )
        result.loc[collected[collected].index] = True
        return result

    return (each_plant_type,)


@app.function
def collect_or(masks):
    result = masks[0]
    for m in masks[1:]:
        result = result | m
    return result


@app.cell(hide_code=True)
def _(
    clean__out_ferc1__yearly_all_plants,
    each_plant_type,
    keep_random_true,
    plant_facts_capacity,
    plant_facts_construction_year,
    plant_facts_netgen,
    plant_facts_report_year,
    random_state,
    select_withinplants_subset,
):
    """Stratified sample.

    Not currently in active use but we may want to bring it back for prototyping nex phase."""

    withinplants_subset = clean__out_ferc1__yearly_all_plants.index
    if select_withinplants_subset.value == "sample":
        random_state["seed"] = 314159
        withinplants_subset = clean__out_ferc1__yearly_all_plants.plant_id_pudl.isin(
            plant_facts_report_year.index[
                collect_or(
                    [
                        # 5 early
                        keep_random_true(plant_facts_report_year["max"] < 2000),
                        # 5 late
                        keep_random_true(plant_facts_report_year["min"] > 2020),
                        # 5 big
                        keep_random_true(plant_facts_capacity["min"] > 100),
                        # 5 small
                        keep_random_true(plant_facts_capacity["max"] < 1.6),
                        # 5 heavily used
                        keep_random_true(plant_facts_netgen["min"] > 88_000),
                        # 5 lightly used
                        keep_random_true(plant_facts_netgen["max"] < 600),
                        # 5 new
                        keep_random_true(plant_facts_construction_year["min"] > 2015),
                        # 5 old
                        keep_random_true(plant_facts_construction_year["max"] < 1950),
                        # 5 from each plant type
                        each_plant_type(),
                    ]
                )
            ]
        )
    return (withinplants_subset,)


@app.cell
def _(
    clean__out_ferc1__yearly_all_plants,
    select_withinplants_expense,
    select_withinplants_timeseries,
    temp_eda_agg,
    withinplants_subset,
):
    timeseries_indices = {
        "installation_age": ["plant_id_pudl", "installation_year"],
        "construction_age": ["plant_id_pudl", "construction_year"],
        "report_year": ["plant_id_pudl"],
    }[select_withinplants_timeseries.value]

    temp_eda_ts = (
        clean__out_ferc1__yearly_all_plants.loc[
            withinplants_subset,
            timeseries_indices
            + [
                select_withinplants_expense.value,
                select_withinplants_timeseries.value,
                "net_generation_mwh",
            ],
        ]
        .merge(temp_eda_agg, on="plant_id_pudl")
        .assign(
            error=lambda x: x[select_withinplants_expense.value] - x["mean"],
            normalized_error=lambda x: x["error"] / x["var"],
        )
        .dropna(subset="error")
    )
    for t in timeseries_indices:
        if "series" not in temp_eda_ts.columns:
            temp_eda_ts["series"] = temp_eda_ts[t].astype("str")
        else:
            temp_eda_ts["series"] = temp_eda_ts["series"].str.cat(
                temp_eda_ts[t].astype("str"), sep="|"
            )
    temp_eda_ts = temp_eda_ts.sort_values(
        ["series", select_withinplants_timeseries.value]
    )
    return (temp_eda_ts,)


@app.cell
def _(
    select_withinplants_normalization,
    select_withinplants_timeseries,
    temp_eda_ts,
):
    temp_eda_ts_avg = (
        temp_eda_ts.groupby(select_withinplants_timeseries.value)[
            select_withinplants_normalization.value
        ]
        .agg(["mean", "var", "count"])
        .merge(
            temp_eda_ts.groupby(
                select_withinplants_timeseries.value
            ).net_generation_mwh.sum(),
            left_index=True,
            right_index=True,
        )
        .reset_index()
    )
    return (temp_eda_ts_avg,)


@app.cell
def _(agg_within_plants, select_withinplants_expense):
    temp_eda_agg = agg_within_plants.loc[
        select_withinplants_expense.value
    ].reset_index()
    return (temp_eda_agg,)


@app.cell
def _(select_withinplants_timeseries):
    def with_ts_col_as_str(df):
        return df.assign(
            **{
                select_withinplants_timeseries.value: df[
                    select_withinplants_timeseries.value
                ].astype("str")
            }
        )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Exploratory Data Analysis

    We naively expect fixed expenses to have a lower statistical variance than variable expenses. We will examine and compare typical statistical variance of presumed-fixed and presumed-variable expense categories.

    Each point below is one expense column for one plant.
    """)


@app.cell
def _(agg_within_plants, alt, capex_all, mo, opex_all):
    def all_vars_one_chart(df):
        df = df.dropna().loc[lambda x: x["mean"] > 0]
        return mo.ui.altair_chart(
            alt.Chart(
                df,
                title=alt.Title(
                    "Within-plants mean and variance", subtitle=f"n={df.shape[0]}"
                ),
                width=200,
            )
            .mark_point(size=0.5, opacity=0.8)
            .encode(
                x=alt.X("mean").scale(type="log", domain=(10, 1e10)),
                y=alt.Y("var", title="variance").scale(type="log", domain=(10, 1e19)),
                tooltip=["variable", "plant_id_pudl"],
                color="variable",
            )
        )

    def split_opex_capex():
        df = agg_within_plants.reset_index()
        return [
            all_vars_one_chart(df.loc[df.variable.isin(opex_all)]),
            all_vars_one_chart(df.loc[df.variable.isin(capex_all)]),
        ]

    mo.hstack(split_opex_capex())


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Result: mean and variance show minor differences only; there's not enough signal here to continue this line of inquiry.

    Next, we want to amplify fixed/variable patterns among plants of different sizes. If we subtract the average within each plant from each of its expenses, we can examine the error to the mean as a time series for each plant.
    """)


@app.cell
def _(
    alt,
    mo,
    select_withinplants_expense,
    select_withinplants_normalization,
    select_withinplants_timeseries,
    temp_eda_ts,
    temp_eda_ts_avg,
):
    mo.vstack(
        [
            mo.hstack(
                [
                    mo.md("Select expense column:"),
                    select_withinplants_expense,
                ],
                justify="start",
            ),
            mo.hstack(
                [
                    mo.md("Select whether to normalize errors to the same scale:"),
                    select_withinplants_normalization,
                ],
                justify="start",
            ),
            mo.hstack(
                [
                    mo.md("Select how time is measured:"),
                    select_withinplants_timeseries,
                ],
                justify="start",
            ),
            mo.hstack(
                [
                    mo.ui.altair_chart(
                        alt.Chart(
                            temp_eda_ts,
                            title=alt.Title(
                                "Error time series by plant",
                                subtitle=f"{select_withinplants_expense.value} over {select_withinplants_timeseries.value}",
                            ),
                        )
                        .mark_line(point=True, opacity=0.5)
                        .encode(
                            x=alt.X(select_withinplants_timeseries.value).scale(
                                zero=False
                            ),
                            y=select_withinplants_normalization.value,
                            color="series:N",
                        )
                    ),
                    mo.ui.altair_chart(
                        alt.Chart(
                            temp_eda_ts_avg,
                            title=alt.Title(
                                "Average error across plants over time",
                                subtitle=f"{select_withinplants_expense.value} over {select_withinplants_timeseries.value}",
                            ),
                        )
                        .mark_point()
                        .encode(
                            x=alt.X(select_withinplants_timeseries.value).scale(
                                zero=False
                            ),
                            y=alt.Y("mean", title="Average error"),
                        )
                    ),
                ]
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Result:
    * Some expense columns show time-dependent variation.
    * Some plants exhibit consistently unusual behavior:
      * in `opex_coolants` plants 161 and 77
      * in `opex_engineering` plant 616
      * in `opex_hydraulic` plant 8552
      * in `opex_misc_power` plant 161
      * in `opex_misc_steam` plant 161
      * in `opex_rents` plant 184
      * in `opex_transfer` plants 315 and 597
    * `capex_` columns are suspiciously consistent. It looks like these correspond to FERC form fields expressed as "balance" which is a cumulative amount, which we are not prepared to convert to an annual amount. We will exclude capex columns from the remainder of the analysis and give an option to revisit in a follow-up.

    If we divide the error to the mean by the standard deviation within each plant, we can examine whether a year with higher-than-average expenses also has higher-than-average generation, for each plant, irrespective of plant size. Strong diagonal patterns will indicate correlation between the expense and generation.
    """)


@app.cell
def _(clean__out_ferc1__yearly_all_plants, opex_all):
    agg_by_plant_year_var = (
        clean__out_ferc1__yearly_all_plants[
            ["plant_id_pudl", "plant_type", "report_year", "net_generation_mwh"]
            + opex_all
        ]
        .groupby(["plant_id_pudl", "plant_type", "report_year"])
        .sum()
        .melt(ignore_index=False)
        .dropna()
        .reset_index()
    )
    est_by_plant_var = (
        agg_by_plant_year_var.drop(columns="report_year")
        .groupby(["plant_id_pudl", "plant_type", "variable"])
        .agg(["mean", "std"])
        .rename(
            columns={("value", "mean"): "value_mean", ("value", "std"): "value_std"}
        )
    )
    est_by_plant_var.columns = ["mean", "std"]
    norm_ts = (
        agg_by_plant_year_var.merge(
            est_by_plant_var.reset_index(),
            on=["plant_id_pudl", "plant_type", "variable"],
        )
        .assign(value=lambda x: (x["value"] - x["mean"]) / x["std"])
        .drop(columns=["mean", "std"])
        .set_index(["plant_id_pudl", "variable", "plant_type", "report_year"])
    )
    return (norm_ts,)


@app.cell
def _(alt, mo, norm_ts, select_withinplants_expense):
    mo.vstack(
        [
            select_withinplants_expense,
            mo.ui.altair_chart(
                alt.Chart(
                    norm_ts.value.unstack(level="variable")[
                        ["net_generation_mwh", select_withinplants_expense.value]
                    ].reset_index()
                )
                .mark_point(opacity=0.5, size=0.5)
                .encode(
                    alt.X("net_generation_mwh"),
                    alt.Y(select_withinplants_expense.value),
                    alt.Color("plant_type:N"),
                    alt.Tooltip(["plant_id_pudl", "report_year"]),
                )
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Result: Almost no strong diagonals. `opex_fuel`, `opex_production_total` (which includes fuel), and possibly `opex_generation_misc` are the only contenders.
    """)


@app.cell(hide_code=True)
def _(mo, norm_ts):
    """Plant selector for scribble charts not used."""
    select_prolific_plants = mo.ui.dropdown(
        options=[
            int(x)
            for x in norm_ts.reset_index()
            .plant_id_pudl.value_counts()
            .head(10)
            .reset_index()
            .plant_id_pudl
        ],
        value=617,
    )
    return (select_prolific_plants,)


@app.cell(hide_code=True)
def _(alt, capex_all, mo, norm_ts, opex_all, select_prolific_plants):
    """Scribble charts not used."""
    mo.stop(True)

    def plant_scribble(df):
        return (
            df.drop("net_generation_mwh")
            .reset_index()
            .merge(
                df.loc["net_generation_mwh"].rename(
                    columns={
                        "value": "net_generation_mwh",
                    }
                ),
                on=["plant_type", "report_year"],
            )
            .dropna()
        )

    def netgen_and_isin(isin):
        return (
            norm_ts.loc[select_prolific_plants.value]
            .reset_index()
            .loc[lambda x: x.variable.isin(isin) | (x.variable == "net_generation_mwh")]
            .set_index("variable")
        )

    mo.vstack(
        [
            mo.hstack(
                [
                    mo.md("Select a plant ID:"),
                    select_prolific_plants,
                ],
                justify="start",
            ),
            mo.hstack(
                [
                    mo.ui.altair_chart(
                        alt.Chart(
                            plant_scribble(netgen_and_isin(opex_all)),
                            title=alt.Title(
                                "Normalized expenses vs net generation",
                                subtitle=f"Plant {select_prolific_plants.value}; opex columns",
                            ),
                        )
                        .mark_line(opacity=0.5)
                        .encode(
                            alt.X("net_generation_mwh"),
                            alt.Y("value"),
                            alt.Color("variable:N"),
                            alt.Tooltip(["variable", "report_year"]),
                            order="report_year",
                        )
                    ),
                    mo.ui.altair_chart(
                        alt.Chart(
                            plant_scribble(netgen_and_isin(capex_all)),
                            title=alt.Title(
                                "Normalized expenses vs net generation",
                                subtitle=f"Plant {select_prolific_plants.value}; capex columns",
                            ),
                        )
                        .mark_line(opacity=0.5)
                        .encode(
                            alt.X("net_generation_mwh"),
                            alt.Y("value"),
                            alt.Color("variable:N"),
                            alt.Tooltip(["variable", "report_year"]),
                            order="report_year",
                        )
                    ),
                ]
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Correlation analysis
    """)


@app.cell
def _(clean__out_ferc1__yearly_all_plants, opex_all):
    def make_withinplants_df():
        x1 = clean__out_ferc1__yearly_all_plants[
            ["report_year", "plant_id_pudl", "plant_type", "net_generation_mwh"]
            + opex_all
            # + capex_all
        ]
        return (
            x1.drop(columns="net_generation_mwh")
            .melt(
                id_vars=["report_year", "plant_id_pudl", "plant_type"],
                ignore_index=False,
                var_name="expense",
                value_name="expenditure",
            )
            .dropna(subset="expenditure")
            .merge(x1[["net_generation_mwh"]], left_index=True, right_index=True)
            .sort_index()
        )

    withinplants_df = make_withinplants_df()
    return (withinplants_df,)


@app.cell
def _(withinplants_df):
    def make_withinplants_corr(withinplants_df):
        df = (
            withinplants_df.groupby(["plant_id_pudl", "plant_type", "expense"])
            .corr()
            .reset_index()
            .set_index(["expense", "plant_id_pudl", "plant_type", "level_3"])
            .unstack()[
                [
                    ("expenditure", "net_generation_mwh"),
                    ("expenditure", "report_year"),
                    ("net_generation_mwh", "report_year"),
                ]
            ]
        )
        df.columns = ["expenditure x netgen", "expenditure x year", "netgen x year"]
        return df

    withinplants_corr = make_withinplants_corr(withinplants_df).merge(
        withinplants_df[["expense", "plant_id_pudl", "plant_type"]].value_counts(),
        left_index=True,
        right_index=True,
    )
    return (withinplants_corr,)


@app.cell
def _(withinplants_corr):
    withinplants_corr_valid = withinplants_corr.dropna()
    return (withinplants_corr_valid,)


@app.cell
def _(alt, mo, withinplants_corr_valid):
    def make_boxplot_chart():
        return mo.ui.altair_chart(
            alt.Chart(
                withinplants_corr_valid.reset_index(),
                title=alt.Title(
                    "Distribution of correlations between expense and net generation",
                    subtitle="Each datum is one plant; whiskers 1.5 IQR",
                ),
            )
            .mark_boxplot()
            .encode(x=alt.X("expenditure x netgen", title="correlation"), y="expense")
        )


@app.cell
def _(alt, mo, opex_all, withinplants_corr_valid):
    def make_violin_chart(combine=False, subset=opex_all, label=True, width=400):
        violin_data = withinplants_corr_valid.loc[subset]
        if combine:
            violin_data = abs(violin_data)
        violin_data = violin_data.reset_index()
        props = {}
        header = {"title": None}
        if label:
            props = {
                "title": alt.Title(
                    "Distribution of correlations between expenses and net generation",
                    subtitle="Density over plants",
                )
            }
            header = {}

        return mo.ui.altair_chart(
            (
                alt.Chart(violin_data, width=width)
                # compute distribution
                .transform_density(
                    "expenditure x netgen",
                    as_=["correlation", "density"],
                    groupby=["expense"],
                    extent=[0 if combine else -1, 1],
                )
                .mark_area()
                .encode(
                    # interpret as violin
                    alt.Y("density:Q").stack("center").impute(None).title(None),
                    alt.X("correlation:Q"),
                    alt.Color("expense:N", legend=None),
                )
                # re-center each violin vertically using mystery slop
                .transform_calculate(
                    upper="datum.density / 2", lower="-datum.density / 2"
                )
                .encode(
                    y=alt.Y(
                        "upper:Q",
                        stack=None,
                        title=None,
                        scale=alt.Scale(nice=False),
                        axis=alt.Axis(labels=False, values=[0], grid=False, ticks=True),
                    ),
                    y2=alt.Y2("lower"),
                )
                # add vertical rule at correlation zero
                + alt.Chart(violin_data)
                .mark_rule(color="black", strokeDash=[2, 2])
                .encode(x=alt.datum(0))
            )
            .properties(height=70)
            # one row per expense column, in alpha order
            .facet(
                row=alt.Row("expense:N").header(
                    orient="left",
                    labelPadding=0,
                    labelAngle=0,
                    labelAlign="left",
                    **header,
                ),
                spacing=-3,
            )
            .properties(**props)
            .configure_view(stroke=None)
        )

    return (make_violin_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    If, for each entry, we compute the correlation between an expense column and net generation, we can examine the results collectively.
    If most plants show high correlation (near 1 or -1) between an expense column and net generation, we will be confident that that expense column measures a variable cost.
    If most plants show low correlation (near 0), it suggests the column represents a fixed cost relative to the amount of electricity generated.

    The results are visualized in the violin plots below. What we find is that only half the expense columns show any clear pattern at all, and vanishingly few show a clear pattern of high correlation:
    """)


@app.cell
def _(mo):
    select_violin_collapse = mo.ui.checkbox(
        label="Use absolute correlation; i.e., collapse negative and positive correlations to a single scale",
        value=False,
    )
    return (select_violin_collapse,)


@app.cell
def _(make_violin_chart, mo, select_violin_collapse):
    mo.vstack([select_violin_collapse, make_violin_chart(select_violin_collapse.value)])


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    We can nevertheless group them roughly by eye, especially if we accept that decisions at the borders could easily go either way. For example, `opex_transfer` only appears high-ish correlated if we collapse positive and negative correlations to a single scale; many of the columns in the low-correlation list below might be considered ambiguous if their right tails were a little fatter (and vice versa); several of the columns in the ambiguous list appear high-ish correlated if you leave the positive and negative correlations on separate scales.
    """)


@app.cell
def _(make_violin_chart, mo, select_violin_collapse):
    _violin_width = 170
    mo.hstack(
        [
            mo.vstack(
                [
                    mo.md("**High correlation**"),
                    make_violin_chart(
                        select_violin_collapse.value,
                        [
                            "opex_fuel",
                            # "opex_production_total",
                            "opex_steam_other",
                            "opex_transfer",
                        ],
                        False,
                        _violin_width,
                    ),
                ]
            ),
            mo.vstack(
                [
                    mo.md("**Low correlation**"),
                    make_violin_chart(
                        select_violin_collapse.value,
                        [
                            "opex_dams",
                            "opex_generation_misc",
                            "opex_hydraulic",
                            "opex_misc_plant",
                            # "opex_production_before_pumping",
                            "opex_water_for_power",
                            "opex_allowances",
                            "opex_engineering",
                            "opex_maintenance",
                            "opex_misc_power",
                            "opex_misc_steam",
                            "opex_plant",
                            "opex_pumped_storage",
                            "opex_structures",
                            "opex_total",
                        ],
                        False,
                        _violin_width,
                    ),
                ]
            ),
            mo.vstack(
                [
                    mo.md("**Ambiguous**"),
                    make_violin_chart(
                        select_violin_collapse.value,
                        [
                            "opex_boiler",
                            "opex_coolants",
                            "opex_electric",
                            "opex_operations",
                            "opex_pumping",
                            "opex_rents",
                            "opex_steam",
                            # "opex_total_nonfuel",
                        ],
                        False,
                        _violin_width,
                    ),
                ]
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Categorization

    The above gives us a distribution and some eyeball vibes, but what we want is a full, repeatable, replicable categorization scheme. One way to do this is to construct a rule:

    * _For an expense column E, if at least X% of the plants show an absolute correlation to net generation of Y or above, we say that column E is a variable cost._

    We can evaluate the landscape of choices of X and Y by computing how much of the total expenses are covered by the rule.

    If we find that there's no good choice of X and Y that gives us the coverage we want without sticking us with too many of the undesirable distributions above, we can use a more complicated rule, evaluated the same way:

    * _For an expense column E, if at least X% of the plants show an absolute correlation to net generation of Y or above, and no more than P% of the plants show an absolute correlation to net generation of Q or below, we say that column E is a variable cost._
    """)


@app.cell
def _(withinplants_corr_valid, withinplants_df):
    coverage_base = (
        withinplants_corr_valid.loc[
            withinplants_corr_valid["count"] > 10  # 20
        ]
        .assign(**{"expenditure x netgen": lambda x: abs(x["expenditure x netgen"])})
        .merge(
            withinplants_df.groupby(
                [
                    "expense",
                    "plant_id_pudl",
                ]
            ).expenditure.sum(),
            right_index=True,
            left_index=True,
        )
        .reset_index()
        .sort_values(by=["expense", "expenditure x netgen"], ascending=False)
        .reset_index(drop=True)
    )
    return (coverage_base,)


@app.cell
def _(coverage_base, pd):
    expense_totals = coverage_base.groupby("expense").expenditure.sum()
    coverage_plotting_base = coverage_base.set_index("expense")[
        ["expenditure x netgen"]
    ]
    corrs = [0.2, 0.4, 0.6, 0.7, 0.8, 0.9]

    def compute_coverage(r2):
        return (
            coverage_plotting_base.gt(r2)
            .groupby("expense")
            .mean()
            .merge(expense_totals, left_index=True, right_index=True)
            .sort_values(by="expenditure x netgen", ascending=False)
            .assign(
                covered_expenditure=lambda x: x.expenditure.cumsum(),
                expenditure_m=lambda x: x.expenditure / 1e6,
            )
            .rename(columns={"expenditure x netgen": "fr_above"})
        )

    coverage_plotting = pd.concat(
        {r: compute_coverage(r) for r in corrs}, names=["R2", "expense"]
    )
    return corrs, coverage_plotting


@app.cell
def _(alt, coverage_plotting, mo):
    coverage_plot = mo.ui.altair_chart(
        alt.Chart(
            coverage_plotting.reset_index(),
            title=alt.Title(
                "Coverage of candidate categorizations",
                subtitle="Evaluated by total expenditure from expenses meeting the correlation threshold",
            ),
        )
        .mark_line(point=True, opacity=0.8)
        .encode(
            alt.X("fr_above", title="Fraction of plants meeting R2 threshold"),
            alt.Y("covered_expenditure", title="Expenditure covered"),
            alt.Color("R2:N", title="R2 threshold"),
            alt.Tooltip(["expense", "expenditure_m"]),
        )
        .configure_legend(orient="bottom")
    )
    return (coverage_plot,)


@app.cell
def _(corrs, coverage_plot, mo):
    select_R2 = mo.ui.dropdown(
        label="Select R2 threshold:",
        options=corrs,
        value=coverage_plot.selections.get("legend_selection_R2", {}).get(
            "R2", [max(corrs)]
        )[0],
    )
    return (select_R2,)


@app.cell
def _(coverage_plotting, select_R2):
    selected_R2_fr = (
        coverage_plotting.loc[select_R2.value]
        .sort_values("fr_above")[["fr_above", "expenditure"]]
        .rename(columns={"fr_above": "Fraction", "expenditure": "Expenditure"})
    )
    return (selected_R2_fr,)


@app.cell
def _(pd):
    def cluster(s, k=3, max_iter=500):
        """Wee k-means clustering.

        Fixed is closest to zero correlation with netgen.

        Variable is closest to perfect correlation with netgen.

        Indeterminate is in the middle.
        """
        s = s.dropna().astype(float)
        categories = ["fixed", "indeterminate", "variable"]
        centers = s.quantile([0, 0.5, 1])
        centers.index = categories

        for _ in range(max_iter):
            distances = pd.concat(
                [(s - c).abs() for c in centers], axis=1, ignore_index=True
            )
            distances.columns = categories
            labels = distances.idxmin(axis=1)
            updated = s.groupby(labels).mean().reindex(centers.index).fillna(centers)

            if updated.equals(centers):
                break
            centers = updated

        return labels

    return (cluster,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    In the plot below left, each line evaluates the categorization options for a particular threshold correlation value. Each point on the line is an expense column. The x coordinate shows what fraction of plants meet ("are compliant with") the threshold correlation for that expense column. The y coordinate shows the total expenditures covered by expense columns at that compliance level or higher. This lets us see where categorizaton decisions have the greatest impact: large vertical regions indicate that small changes to compliance behaviors will dramatically affect the total expenditures included in a category, while large horizontal regions indicate that plants would have to change their compliance behaviors by quite a bit to result in even modest changes to the total expenditures included in a category.

    A good categorization will explain as much of the total expenditures of plants as possible. We want the variable category boundary as high as possible, and the fixed category boundary as low as possible.

    A stable categorization will explain about the same amount of total expenditures as more data arrives in the future. We want category boundaries to avoid vertical areas of the chart.

    Clicking one of the R2 thresholds in the legend will select it and display a candidate categorization that automatically clusters expense columns into fixed, indeterminate, and variable cost categories. We use a clustering technique called K-means, which prioritizes placing category boundaries on the horizontal areas and away from the vertical areas of the chart. The expenditures covered by the variable category are unaffected by the choice of R2 threshold; the only expenses which are credibly correlated with net generation are those that include fuel. The expenditures covered by the fixed category depend on the choice of R2 threshold.
    """)


@app.cell
def _(cluster, coverage_plot, mo, pd, select_R2, selected_R2_fr):
    selected_R2_cat = pd.concat(
        [
            cluster(selected_R2_fr.iloc[:, 0]).rename("Category"),
            selected_R2_fr,
        ],
        axis=1,
    )
    decruft = {
        "selection": None,
        "show_column_summaries": False,
        "show_search": False,
        "show_data_types": False,
        "page_size": 30,
    }

    mo.hstack(
        [
            mo.vstack(
                [
                    coverage_plot,
                    mo.md("A rough guide to R2 values:"),
                    mo.plain(
                        pd.DataFrame(
                            {
                                "R2": ["0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8"],
                                "Interpretation": [
                                    "Very weak relationship",
                                    "Weak relationship",
                                    "Moderate relationship",
                                    "Strong relationship",
                                ],
                            },
                            # **decruft
                        ).set_index("R2")
                    ),
                ]
            ),
            mo.vstack(
                [
                    mo.md(
                        f"Select an R2 threshold to view categorization. Showing {select_R2.value}."
                    ),
                    mo.ui.table(
                        selected_R2_cat.groupby("Category")
                        .Expenditure.sum()
                        .reset_index(),
                        header_tooltip={
                            "Expenditure": "Total expenditure covered by this category",
                        },
                        **decruft,
                    ),
                    mo.md("Detailed categorization:"),
                    mo.ui.table(
                        selected_R2_cat.reset_index(),
                        format_mapping={"Fraction": "{:.4f}".format},
                        column_widths={
                            "Category": 70,
                            "Fraction": 70,
                        },
                        header_tooltip={
                            "Fraction": "Fraction of plants meeting threshold",
                            "Expenditure": "Total expenditure tracked for this expense column",
                        },
                        **decruft,
                    ),
                ]
            ),
        ]
    )
    return (selected_R2_cat,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Simulate fixed/variable cost ratios

    Within each entry for each plant, we can categorize using selected rules above, then compute the ratio between fixed and total O&M spending on a per-plant basis.

    The below shows a histogram of fixed cost ratios split out by plant type.
    """)


@app.cell
def _(mo):
    include_fuel = mo.ui.checkbox(label="Include fuel", value=True)
    select_indeterminate_as = mo.ui.radio(
        label="Count indeterminate columns as:",
        options=["Fixed", "Variable", "None"],
        value="None",
    )
    return include_fuel, select_indeterminate_as


@app.cell
def _(include_fuel, mo, select_indeterminate_as):
    mo.vstack([include_fuel, select_indeterminate_as])


@app.cell
def _(include_fuel, select_indeterminate_as, selected_R2_cat, withinplants_df):
    def make_selected_ratios():
        df = withinplants_df.reset_index().merge(
            selected_R2_cat.reset_index()[["expense", "Category"]]
        )
        if not include_fuel.value:
            df = df.loc[df.expense != "opex_fuel"]
        df = (
            df.groupby(
                ["index", "report_year", "plant_type", "plant_id_pudl", "Category"]
            )
            .expenditure.sum()
            .unstack()
            .dropna()
        )
        df["as_fixed"] = df["fixed"]
        if select_indeterminate_as.value == "Fixed":
            df["as_fixed"] += df["indeterminate"]
        df["as_total_om"] = df["fixed"]
        if "variable" in df.columns:
            df["as_total_om"] += df["variable"]
        if select_indeterminate_as.value != "None":
            df["as_total_om"] += df["indeterminate"]
        df["fv_ratio"] = df["as_fixed"] / df["as_total_om"]
        return df

    selected_R2_ratios_all = make_selected_ratios()
    selected_R2_ratios = selected_R2_ratios_all.loc[
        (selected_R2_ratios_all.as_fixed >= 0)
        & (selected_R2_ratios_all.as_total_om >= 0)
        & (selected_R2_ratios_all.as_fixed <= selected_R2_ratios_all.as_total_om)
    ]
    # selected_R2_ratios.shape[0] / selected_R2_ratios_all.shape[0]
    # selected_R2_ratios.groupby("plant_type").fv_ratio.describe()
    return (selected_R2_ratios,)


@app.cell
def _(alt, mo, selected_R2_ratios):
    mo.ui.altair_chart(
        alt.Chart(
            selected_R2_ratios.reset_index()[["plant_type", "fv_ratio"]], height=150
        )
        .mark_bar()
        .encode(
            alt.X("fv_ratio:Q", bin=True, title="Fixed cost ratio"),
            alt.Facet("plant_type:N", columns=3, title="Plant type"),
            y="count()",
        )
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Result:

    * If we include fuel, even by generously assigning indeterminate columns to fixed spending, the only plant type where fixed spending consistently accounts for more than half of annual costs is nuclear.
    * If we don't include fuel, we get nuclear, combustion turbine, combined cycle, and internal combustion.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Research

    ## S & L Report

    The [S&L Report](https://www.eia.gov/analysis/studies/powerplants/generationcost/) commissioned by the EIA in 2019 contains useful information on the statistical significance of the impact of (various factors but largely) age on capital expenditures, and to a lesser extent operations & maintenance costs. Unfortunately, most of the identified factors are only significant for specific prime movers, so incorporating them would require aggregating over the EIA-FERC1 plant parts association table.

    * ST, Coal: unit age (capex)
    * ST, Gas/oil: capacity (capex)
    * CC/CA/CS/CT, Gas/oil: cumulative operating hours (capex)
    * GT/CT, Gas/oil: cumulative starts (capex)
    * HY: unit age (capex & o&m)
    * PS: nothing
    * PV: nothing
    * ST, Geothermal: nothing
    * WS/WT: capacity (capex), age (o&m)
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## NEMS Validation

    NEMS estimates fixed and variable O&M cost rates for ~every generating unit at every plant in the USA in a file known only as [PLTF860](https://github.com/EIAgov/NEMS/blob/main/input/emm/emm_db/PLTF860_RDB.xlsx). If we use those rates to estimate the fixed fraction of O&M costs for each entry, then compare the distribution of fixed cost ratios over total O&M expenses to the distribution we get from our proposed categorization above, we can see how wildly off we are.
    """)


@app.cell
def _():
    from io import BytesIO

    import python_calamine as ca
    import requests

    return BytesIO, requests, ca


@app.cell
def _(BytesIO, pd, requests):
    pltf_resp = requests.get(
        "https://media.githubusercontent.com/media/EIAgov/NEMS/main/"
        "input/emm/emm_db/PLTF860_RDB.xlsx"
    )
    pltf_resp.raise_for_status()

    remap_pltf = {
        "T_FOM": "fixed_om_kw",
        "T_VOM": "variable_om_mwh",
        "T_CF": "capacity_factor",
        "TC_NP": "nameplate_capacity_mw",
        "EFDcd": "plant_type_efd",
    }
    pltf860 = pd.read_excel(
        BytesIO(pltf_resp.content),
        engine="calamine",
        sheet_name="V_EMM_PLTF860",
    ).rename(columns=remap_pltf)[list(remap_pltf.values())]

    pltf860["net_generation_mwh"] = (
        pltf860["capacity_factor"]  # ["Average Capacity Factor"]
        * pltf860[
            "nameplate_capacity_mw"
        ]  # ["Name Plate Capacity (shared if multiple owners) (MW)"]
        * 365
        * 24
    )
    pltf860["fixed_usd"] = (
        pltf860["fixed_om_kw"]  # ["fixed_om_kw_87"]
        * pltf860[
            "nameplate_capacity_mw"
        ]  # ["Name Plate Capacity (shared if multiple owners) (MW)"]
        * 1000
    )
    pltf860["variable_usd"] = (
        pltf860["variable_om_mwh"]  # ["variable_om_mwh_87"]
        * pltf860["net_generation_mwh"]
    )
    pltf860["total_om_usd"] = pltf860["fixed_usd"] + pltf860["variable_usd"]
    pltf860["fv_ratio"] = pltf860["fixed_usd"] / pltf860["total_om_usd"]
    return (pltf860,)


@app.cell
def _(alt, mo, pltf860):
    mo.accordion(
        {
            "Histogram by EFD plant type": (
                mo.ui.altair_chart(
                    alt.Chart(pltf860[["plant_type_efd", "fv_ratio"]], height=150)
                    .mark_bar()
                    .encode(
                        alt.X("fv_ratio:Q", bin=True),
                        alt.Facet(
                            "plant_type_efd:N", columns=3, title="EFD Plant Type Code"
                        ),
                        y="count()",
                    )
                )
            )
        }
    )


@app.function
def make_cdf_df(df, xvar, yvar):
    return df.sort_values(by=xvar).assign(
        cumulative_om=lambda x: x[yvar].cumsum(),
        cumulative_om_fr=lambda x: (x[yvar] / x[yvar].sum()).cumsum(),
    )


@app.cell
def _(
    alt,
    include_fuel,
    mo,
    pd,
    pltf860,
    select_R2,
    select_indeterminate_as,
    selected_R2_ratios,
):
    mo.hstack(
        [
            mo.ui.altair_chart(
                alt.Chart(
                    pd.concat(
                        [
                            make_cdf_df(selected_R2_ratios, "fv_ratio", "as_total_om")
                            .reset_index()[["fv_ratio", "cumulative_om_fr"]]
                            .assign(series="catalyst"),
                            make_cdf_df(pltf860, "fv_ratio", "total_om_usd")
                            .reset_index()[["fv_ratio", "cumulative_om_fr"]]
                            .assign(series="pltf860"),
                        ]
                    ),
                    title="CDF of fixed O&M fraction over total O&M spending",
                )
                .mark_line()
                .encode(
                    alt.X("fv_ratio", title="Fixed fraction of record-wise O&M"),
                    alt.Y("cumulative_om_fr", title="Total O&M"),
                    alt.Color("series", title="Categorization"),
                )
            ),
            mo.vstack(
                [
                    mo.md("Catalyst categorization settings:"),
                    select_R2,
                    include_fuel,
                    select_indeterminate_as,
                ]
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Conclusions

    * We find no annual FERC Form 1 non-fuel cost columns that consistently show a moderate to strong correlation with net generation.
    * We find a substantial number of annual non-fuel cost columns that consistently show poor correlation with net generation. It is possible that such columns contain fixed costs.
    * We find a substantial number of annual non-fuel cost columns show an inconsistent correlation with net generation, with some plants strongly correlated and others poorly correlated, without a clear majority/plurality.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Next steps / Future work

    * We know from the EDA that plant type matters deeply. Separate by plant type and re-evaluate correlations.
    * We know S&L found significant factors on capex for some prime movers. Join with EIA data, separate by prime mover and re-evaluate correlations.
    * We suspect some capex columns may include variable costs. However, many of the columns denoted `capex_` in PUDL are collected by FERC as balances, not expenses. What we would want to correlate with net generation is the change in balance, not the balance itself. Constructing a difference to the previous year is complicated by well-known challenges with FERC reporting consistency from year to year. This could be somewhat eased by summing all plant expenses by year, however this would intensify any double-counting effects.
    * Evaluate impact of double-counting; potentially attempt to eliminate.
    * Investigate divergent plants identified in the within-plants EDA.
    * Compute a proxy for operating hours by cumulatively summing `plant_hours_connected_while_generating` from install date onward. Swap this for net generation and re-evaluate correlations.
    """)


if __name__ == "__main__":
    app.run()
