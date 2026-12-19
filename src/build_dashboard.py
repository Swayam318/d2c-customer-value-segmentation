"""Step 3. Write the four-panel founder dashboard as a Power BI project (PBIP) in dashboard/.

    python src/build_dashboard.py                      path to results/dashboard on this machine
    python src/build_dashboard.py --data-folder PATH   another folder holding the four CSV files

It reads the small summary tables in results/dashboard/ (made by src/analyse.py). Power BI needs
an absolute path to them; it is kept in one parameter, DataFolder, which Power BI Desktop lets
you change under Transform data > Edit parameters. The published copy holds a placeholder."""

import argparse
import json
import shutil
import uuid
from pathlib import Path

from d2c.config import RESULTS, ROOT

NAME = "d2c_founder_dashboard"
CAVEAT = (
    "Practice dataset, almost certainly synthetic: order sizes and purchase counts look evenly random and unrelated. "
    "The pages show the method; they are not evidence about a real brand."
)
PLACEHOLDER = "C:\\path\\to\\d2c-customer-value-segmentation\\results\\dashboard\\"
THEME = "CY26SU05"
NAVY, BLUE, ORANGE, GREY = "#1F3A5F", "#257de0", "#f47230", "#b4b4b4"

# table: [(column, type, summarize, extra)] ; extra holds sortByColumn / dataCategory / format
TABLES = {
    "tiers": [
        ("value_tier", "string", "none", {"sortByColumn": "tier_order"}),
        ("customers", "int64", "sum", {"formatString": "#,0"}),
        ("order_value", "double", "sum", {"formatString": "\\$#,0"}),
        ("pct_of_order_value", "double", "sum", {"formatString": "0.0"}),
        ("avg_order", "double", "average", {"formatString": "\\$#,0.00"}),
        ("avg_previous_purchases", "double", "average", {}),
        ("avg_orders_a_year", "double", "average", {}),
        ("pct_discounted", "double", "average", {"formatString": "0.0"}),
        ("pct_subscribers", "double", "average", {}),
        ("avg_age", "double", "average", {}),
        ("pct_satisfied", "double", "average", {}),
        ("tier_order", "int64", "none", {}),
        ("pct_loyal", "double", "average", {"formatString": "0.0"}),
    ],
    "segments": [
        ("value_tier", "string", "none", {}),
        ("group", "string", "none", {}),
        ("customers", "int64", "sum", {"formatString": "#,0"}),
        ("segment", "string", "none", {"sortByColumn": "tier_order"}),
        ("tier_order", "int64", "none", {}),
        ("promo_dependency_pct", "double", "sum", {"formatString": "0.0"}),
        ("loyal_pct", "double", "sum", {"formatString": "0.0"}),
        ("loyal_low_pct", "double", "sum", {}),
        ("loyal_high_pct", "double", "sum", {}),
    ],
    "states": [
        ("state", "string", "none", {"dataCategory": "StateOrProvince"}),
        ("region", "string", "none", {}),
        ("customers", "int64", "sum", {"formatString": "#,0"}),
        ("avg_order", "double", "average", {"formatString": "\\$#,0.00"}),
        ("avg_order_after_chance", "double", "average", {"formatString": "\\$#,0.00"}),
        ("men_discounted_pct", "double", "average", {"formatString": "0.0"}),
        ("men_discounted_after_chance_pct", "double", "average", {"formatString": "0.0"}),
        ("outside_chance_range", "string", "none", {}),
        ("discount_use_outside_chance_range", "string", "none", {}),
    ],
    "category_history": [
        ("category", "string", "none", {}),
        ("history", "string", "none", {"sortByColumn": "band_order"}),
        ("customers", "int64", "sum", {"formatString": "#,0"}),
        ("pct", "double", "sum", {}),
        ("band_order", "int64", "none", {}),
    ],
}
M_TYPE = {"string": "type text", "int64": "Int64.Type", "double": "type number"}


def tag(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "d2c/" + "/".join(parts)))


def table_tmdl(name, columns):
    lines = [f"table {name}", f"\tlineageTag: {tag(name)}", ""]
    for col, typ, summarize, extra in columns:
        lines += [f"\tcolumn {col}", f"\t\tdataType: {typ}"]
        for k, v in extra.items():
            lines.append(f"\t\t{k}: {v}")
        lines += [
            f"\t\tlineageTag: {tag(name, col)}",
            f"\t\tsummarizeBy: {summarize}",
            f"\t\tsourceColumn: {col}",
            "",
        ]
        lines += ["\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t, _, _ in columns)
    lines += [
        f"\tpartition {name} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "{name}.csv"), [Delimiter=",", Columns={len(columns)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '\t\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'\t\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{types}}})',
        "\t\t\t\tin",
        '\t\t\t\t    #"Changed Type"',
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


def column(table, col):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def field(table, col, how=None, name=None):
    """A projection: a plain column, or an aggregation (0 sum, 1 average)."""
    if how is None:
        f, ref = column(table, col), f"{table}.{col}"
    else:
        f = {"Aggregation": {"Expression": column(table, col), "Function": how}}
        ref = f"{['Sum', 'Avg'][how]}({table}.{col})"
    out = {"field": f, "queryRef": ref, "displayName": name or col}
    if how is None:
        out["active"] = True
    return out


def plain(projection):
    """A projection for a table, which takes no 'active' flag."""
    return {k: v for k, v in projection.items() if k != "active"}


def colour_of(table, col, value, colour):
    """Fill every data point whose column equals value with one colour."""
    match = {
        "Comparison": {
            "ComparisonKind": 0,
            "Left": column(table, col),
            "Right": {"Literal": {"Value": f"'{value}'"}},
        }
    }
    return {
        "properties": {"fill": {"solid": {"color": literal(f"'{colour}'")}}},
        "selector": {"data": [{"scopeId": match}]},
    }


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def title(text):
    return {
        "title": [
            {
                "properties": {
                    "show": literal("true"),
                    "text": literal(f"'{text}'"),
                    "fontSize": literal("12D"),
                }
            }
        ]
    }


def visual(vid, kind, pos, roles=None, objects=None, container=None, sort=None):
    v = {"visualType": kind}
    if roles:
        v["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = sort
    if objects:
        v["objects"] = objects
    if container:
        v["visualContainerObjects"] = container
    x, y, w, h = pos
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.10.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
        "visual": v,
    }


def textbox(vid, pos, text, size="11pt", bold=False, color="#191919"):
    style = {"fontSize": size, "color": color, "fontFamily": "Segoe UI"}
    if bold:
        style["fontWeight"] = "bold"
    runs = [{"textRuns": [{"value": line, "textStyle": style}]} for line in text.split("\n")]
    return visual(vid, "textbox", pos, objects={"general": [{"properties": {"paragraphs": runs}}]})


def header(page, text):
    band = visual(
        f"{page}hd",
        "shape",
        (0, 0, 1280, 56),
        objects={"fill": [{"properties": {"fillColor": {"solid": {"color": literal(f"'{NAVY}'")}}}}]},
    )
    band["visual"]["objects"]["shape"] = [{"properties": {"tileShape": literal("'rectangle'")}}]
    words = textbox(f"{page}tt", (16, 8, 1248, 40), text, "16pt", True, "#FFFFFF")
    words["position"]["z"] = 1000  # above the band
    words["visual"]["visualContainerObjects"] = {"background": [{"properties": {"show": literal("false")}}]}
    caveat = textbox(f"{page}cv", (16, 688, 1248, 28), CAVEAT, "9pt", color="#666666")
    return [band, words, caveat]


def card(vid, pos, table, col, how, name):
    return visual(vid, "card", pos, {"Values": [field(table, col, how, name)]})


def pages(m):
    g, promo = m["geography"], m["promo"]
    tiers_note = (
        "Tiers rank customers by order amount and previous purchases, so Top customers spend more by construction.\n"
        f"Discount use is about the same in every tier ({min(t['pct_discounted'] for t in m['value_tiers']):.0f}% to "
        f"{max(t['pct_discounted'] for t in m['value_tiers']):.0f}%), so discounts are not concentrated on the best customers."
    )
    p1 = [
        *header("p1", "1. Customer pyramid: how value is spread across customers"),
        card("p1c1", (16, 70, 300, 90), "tiers", "customers", 0, "Customers"),
        card("p1c2", (330, 70, 300, 90), "tiers", "order_value", 0, "Value of latest orders"),
        textbox(
            "p1c3",
            (650, 70, 610, 90),
            f"{promo['discounted_share']:.0%} of the latest orders' value came with a discount: the same as the "
            f"{promo['share_of_customers_discounted']:.0%} of customers discounted, as order sizes do not differ.\n"
            "One latest order per customer: a snapshot, not revenue over a period. Women never received a discount.",
            "12pt",
        ),
        visual(
            "p1v1",
            "clusteredBarChart",
            (16, 175, 620, 420),
            {
                "Category": [field("tiers", "value_tier", name="Value tier")],
                "Y": [field("tiers", "pct_of_order_value", 0, "Share of order value (%)")],
            },
            objects={
                "dataPoint": [{"properties": {"fill": {"solid": {"color": literal(f"'{BLUE}'")}}}}],
                "labels": [{"properties": {"show": literal("true")}}],
            },
            container=title("Share of the value of latest orders, by tier (%)"),
        ),
        visual(
            "p1v2",
            "clusteredColumnChart",
            (650, 175, 610, 420),
            {
                "Category": [field("tiers", "value_tier", name="Value tier")],
                "Y": [field("tiers", "pct_discounted", 1, "Discounted on latest order (%)")],
            },
            objects={
                "dataPoint": [{"properties": {"fill": {"solid": {"color": literal(f"'{ORANGE}'")}}}}],
                "labels": [{"properties": {"show": literal("true")}}],
            },
            container=title("Promo dependency by tier (%)"),
        ),
        textbox("p1n", (16, 605, 1244, 75), tiers_note, "10pt"),
    ]
    p2 = [
        *header("p2", "2. Promo dependency against loyalty, by segment"),
        visual(
            "p2v1",
            "scatterChart",
            (16, 70, 760, 560),
            {
                "Category": [field("segments", "segment")],
                "X": [field("segments", "promo_dependency_pct", 0, "Promo dependency (%)")],
                "Y": [field("segments", "loyal_pct", 0, "Loyal: 38+ purchases (%)")],
            },
            objects={
                "categoryLabels": [{"properties": {"show": literal("true")}}],
                "categoryAxis": [{"properties": {"start": literal("0D"), "end": literal("110D")}}],
                "valueAxis": [{"properties": {"start": literal("0D"), "end": literal("70D")}}],
                "dataPoint": [{"properties": {"fill": {"solid": {"color": literal(f"'{BLUE}'")}}}}],
            },
            container=title("Each dot is a segment: value tier and subscription"),
        ),
        visual(
            "p2v2",
            "tableEx",
            (790, 70, 470, 330),
            {
                "Values": [
                    plain(field("segments", "segment", name="Segment")),
                    field("segments", "customers", 0, "Customers"),
                    field("segments", "promo_dependency_pct", 0, "Promo %"),
                    field("segments", "loyal_pct", 0, "Loyal %"),
                ]
            },
            objects={
                "total": [{"properties": {"totals": literal("false")}}]
            },  # summed percentages mean nothing
            container=title("Segments"),
        ),
        textbox(
            "p2n",
            (790, 410, 470, 230),
            "Every subscriber got a discount, and other customers about one time in five.\n"
            "Loyalty does not change with promo dependency: in each tier, subscribers and others are equally loyal.\n"
            "So discounts are not buying loyalty, and loyal customers do not avoid them. "
            "Whether loyal customers would keep buying without a discount can only be learned by testing (see the playbook).",
            "10pt",
        ),
    ]
    p3 = [
        *header("p3", "3. Geographic opportunity: spend against discount use, by state"),
        visual(
            "p3v1",
            "filledMap",
            (16, 70, 620, 420),
            {
                "Category": [field("states", "state", name="State")],
                "Series": [field("states", "outside_chance_range", name="Outside chance range")],
                "Tooltips": [field("states", "avg_order", 1, "Average order ($)")],
            },
            objects={
                "dataPoint": [
                    colour_of("states", "outside_chance_range", v, c)
                    for v, c in (("Yes", ORANGE), ("No", GREY))
                ]
            },
            container=title("Orange: average order outside the 95% chance range"),
        ),
        visual(
            "p3v2",
            "scatterChart",
            (650, 70, 610, 420),
            {
                "Category": [field("states", "state")],
                "X": [field("states", "men_discounted_pct", 1, "Men discounted (%)")],
                "Y": [field("states", "avg_order", 1, "Average order ($)")],
            },
            objects={"categoryAxis": [{"properties": {"start": literal("40D"), "end": literal("80D")}}]},
            container=title("High spend, low discounting: top left would mean brand pull"),
        ),
        textbox(
            "p3n",
            (16, 505, 1244, 175),
            f"Each state has {g['customers_per_state'][0]} to {g['customers_per_state'][1]} customers, so averages swing by chance. "
            f"{len(g['states_outside_chance_range_avg_order'])} of 50 states lie outside the 95% chance range for average order "
            f"({', '.join(g['states_outside_chance_range_avg_order'])}), against about {g['states_expected_outside_by_luck']:.1f} expected by luck; "
            f"{len(g['states_outside_chance_range_men_discounted'])} ({', '.join(g['states_outside_chance_range_men_discounted'])}) for discount use, not coloured on the map. "
            f"Allowing for chance, state averages shrink to ${g['shrunk_range_avg_order'][0]:.0f}-${g['shrunk_range_avg_order'][1]:.0f}. "
            f"A typical state would need to differ by roughly ${g['detectable_gap_avg_order_one_state']:.0f} an order to be detected reliably, "
            "so smaller real differences could go unseen.\n"
            "No state shows brand pull that chance cannot explain. Treat any state as a test market, not a proven one.",
            "10pt",
        ),
    ]
    p4 = [
        *header("p4", "4. Category funnel: entry-point and retention categories"),
        visual(
            "p4v1",
            "hundredPercentStackedBarChart",
            (16, 70, 820, 470),
            {
                "Category": [field("category_history", "category", name="Category")],
                "Series": [field("category_history", "history", name="Previous purchases")],
                "Y": [field("category_history", "customers", 0, "Customers")],
            },
            objects={"labels": [{"properties": {"show": literal("true")}}]},
            container=title("Previous purchases of each category's customers"),
        ),
        textbox(
            "p4n",
            (850, 70, 410, 470),
            "Short history (12 or fewer purchases) would mark an entry-point category; 38 or more, a retention category.\n"
            "All four categories have about the same mix: 24-28% short, 24-28% loyal. "
            "The differences are within chance, so no category works as an entry point or a retention lever in this data.",
            "10pt",
        ),
    ]
    return [
        ("p1", "Customer pyramid", p1),
        ("p2", "Promo vs loyalty", p2),
        ("p3", "Geographic opportunity", p3),
        ("p4", "Category funnel", p4),
    ]


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        content if isinstance(content, str) else json.dumps(content, indent=2), encoding="utf-8", newline="\n"
    )


def build(out, data_folder, metrics, active="p1"):
    if out.exists():
        shutil.rmtree(out)
    sm, rp = out / f"{NAME}.SemanticModel", out / f"{NAME}.Report"
    write(
        out / f"{NAME}.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    platform = "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json"
    write(
        sm / ".platform",
        {
            "$schema": platform,
            "metadata": {"type": "SemanticModel", "displayName": NAME},
            "config": {"version": "2.0", "logicalId": tag("model")},
        },
    )
    write(sm / "definition.pbism", {"version": "4.2", "settings": {}})
    write(sm / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n\n")
    refs = "\n".join(f"ref table {t}" for t in TABLES)
    write(
        sm / "definition" / "model.tmdl",
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        f'annotation PBI_QueryOrder = {json.dumps(["DataFolder", *TABLES])}\n\nannotation PBI_ProTooling = ["DevMode"]\n\n{refs}\n',
    )
    folder = str(data_folder).replace('"', "")
    write(
        sm / "definition" / "expressions.tmdl",
        f'expression DataFolder = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {tag('DataFolder')}\n\n\tannotation PBI_ResultType = Text\n\n",
    )
    for name, cols in TABLES.items():
        write(sm / "definition" / "tables" / f"{name}.tmdl", table_tmdl(name, cols))
    write(
        rp / ".platform",
        {
            "$schema": platform,
            "metadata": {"type": "Report", "displayName": NAME},
            "config": {"version": "2.0", "logicalId": tag("report")},
        },
    )
    write(
        rp / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}},
    )
    d = rp / "definition"
    write(
        d / "report.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
            "themeCollection": {
                "baseTheme": {
                    "name": THEME,
                    "reportVersionAtImport": {"visual": "2.9.0", "report": "3.3.0", "page": "2.3.1"},
                    "type": "SharedResources",
                }
            },
            "resourcePackages": [
                {
                    "name": "SharedResources",
                    "type": "SharedResources",
                    "items": [{"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}],
                }
            ],
            "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True},
        },
    )
    write(
        d / "version.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )
    shutil.copy(
        ROOT / "dashboard_theme" / f"{THEME}.json",
        (rp / "StaticResources" / "SharedResources" / "BaseThemes").mkdir(parents=True, exist_ok=True)
        or rp / "StaticResources" / "SharedResources" / "BaseThemes" / f"{THEME}.json",
    )
    all_pages = pages(metrics)
    write(
        d / "pages" / "pages.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
            "pageOrder": [p for p, _, _ in all_pages],
            "activePageName": active,
        },
    )
    for pid, display, visuals in all_pages:
        write(
            d / "pages" / pid / "page.json",
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
                "name": pid,
                "displayName": display,
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
            },
        )
        for i, v in enumerate(visuals):
            v["position"]["tabOrder"] = i
            write(d / "pages" / pid / "visuals" / v["name"] / "visual.json", v)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data-folder", default=str(RESULTS / "dashboard") + "\\")
    a.add_argument("--out", type=Path, default=ROOT / "dashboard")
    a.add_argument(
        "--placeholder", action="store_true", help="write the placeholder path (for the published copy)"
    )
    a.add_argument("--active-page", default="p1")
    a = a.parse_args()
    metrics = json.load(open(RESULTS / "metrics.json"))
    build(a.out, PLACEHOLDER if a.placeholder else a.data_folder, metrics, a.active_page)
    print("wrote", a.out / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
