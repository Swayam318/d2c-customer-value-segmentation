from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "shopping_trends.csv"
DB = ROOT / "data" / "customers.sqlite"
RESULTS, FIGURES, REPORTS = ROOT / "results", ROOT / "results" / "figures", ROOT / "reports"
SEED = 0

# Orders a year implied by each answer to "frequency of purchases". Two pairs of answers mean the
# same thing, so they are merged.
ORDERS_A_YEAR = {
    "Weekly": 52,
    "Fortnightly": 26,
    "Bi-Weekly": 26,
    "Monthly": 12,
    "Quarterly": 4,
    "Every 3 Months": 4,
    "Annually": 1,
}
CADENCE_NAME = {52: "Weekly", 26: "Every two weeks", 12: "Monthly", 4: "Quarterly", 1: "Yearly"}

SATISFIED, UNHAPPY = 4.0, 3.0  # review rating at or above / at or below
DEEP_HISTORY = 38  # previous purchases: the top quarter of customers
TIERS = [("Top", 0.20), ("High", 0.30), ("Middle", 0.30), ("Low", 0.20)]  # by value score, best first

# US Census regions, so that groups are large enough to compare.
REGION = {
    "Northeast": "Connecticut Maine Massachusetts New_Hampshire Rhode_Island Vermont New_Jersey New_York Pennsylvania",
    "Midwest": "Illinois Indiana Michigan Ohio Wisconsin Iowa Kansas Minnesota Missouri Nebraska North_Dakota South_Dakota",
    "South": "Delaware Florida Georgia Maryland North_Carolina South_Carolina Virginia West_Virginia Alabama Kentucky "
    "Mississippi Tennessee Arkansas Louisiana Oklahoma Texas",
    "West": "Arizona Colorado Idaho Montana Nevada New_Mexico Utah Wyoming Alaska California Hawaii Oregon Washington",
}
REGION_OF = {s.replace("_", " "): r for r, states in REGION.items() for s in states.split()}
