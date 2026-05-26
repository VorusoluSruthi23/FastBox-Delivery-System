"""
FastBox Delivery System Simulator
==================================
Simulates one day of logistics operations:
  - Assigns each package to the nearest available agent (by Euclidean distance
    from agent's current location to the package's warehouse).
  - Simulates pick-up and delivery, accumulating distance per agent.
  - Produces a JSON report with packages delivered, total distance, efficiency
    (distance per package), and the best (most efficient) agent.

Supports both input formats found in the test suite:
  • Dict format  : {"warehouses": {"W1": [x, y], ...}, "agents": {"A1": [x, y], ...}}
  • List format  : {"warehouses": [{"id": "W1", "location": [x, y]}, ...], ...}
Package warehouse key may be "warehouse" or "warehouse_id".

BONUS features:
  1. Random delivery delays
  2. ASCII route visualisation
  3. New agent joining mid-day
  4. Export top performer to CSV
"""

import json
import math
import sys
import csv
import random


# ---------------------------------------------------------------------------
# 1. Euclidean distance helper
# ---------------------------------------------------------------------------
def euclidean(point_a, point_b):
    """Return the straight-line distance between two 2-D points."""
    return math.sqrt((point_a[0] - point_b[0]) ** 2 + (point_a[1] - point_b[1]) ** 2)


# ---------------------------------------------------------------------------
# 2. JSON parsing – normalises both input formats into plain dicts
# ---------------------------------------------------------------------------
def load_data(filepath):
    """
    Read and parse the JSON file at *filepath*.
    Returns:
        warehouses : dict  { id -> [x, y] }
        agents     : dict  { id -> [x, y] }
        packages   : list  [ {"id": ..., "warehouse": ..., "destination": [...]} ]
    """
    with open(filepath, "r") as fh:
        raw = json.load(fh)

    # --- warehouses ---
    raw_wh = raw["warehouses"]
    if isinstance(raw_wh, dict):
        warehouses = {k: list(v) for k, v in raw_wh.items()}
    else:
        warehouses = {item["id"]: list(item["location"]) for item in raw_wh}

    # --- agents ---
    raw_ag = raw["agents"]
    if isinstance(raw_ag, dict):
        agents = {k: list(v) for k, v in raw_ag.items()}
    else:
        agents = {item["id"]: list(item["location"]) for item in raw_ag}

    # --- packages (normalise warehouse key) ---
    packages = []
    for pkg in raw["packages"]:
        wh_key = pkg.get("warehouse") or pkg.get("warehouse_id")
        packages.append({
            "id": pkg["id"],
            "warehouse": wh_key,
            "destination": list(pkg["destination"]),
        })

    return warehouses, agents, packages


# ---------------------------------------------------------------------------
# 3. Agent-package assignment – nearest agent to each package's warehouse
# ---------------------------------------------------------------------------
def assign_packages(warehouses, agents, packages):
    """
    For every package, find the agent whose current position is closest
    to the package's warehouse and assign the package to that agent.

    Returns:
        assignments : dict  { agent_id -> [pkg, ...] }
    """
    assignments = {agent_id: [] for agent_id in agents}

    for pkg in packages:
        warehouse_loc = warehouses[pkg["warehouse"]]

        # Find nearest agent (Euclidean distance from agent to warehouse)
        nearest_agent = min(
            agents.keys(),
            key=lambda aid: euclidean(agents[aid], warehouse_loc)
        )
        assignments[nearest_agent].append(pkg)

    return assignments


# ---------------------------------------------------------------------------
# 4. Simulation – compute distance each agent travels
# ---------------------------------------------------------------------------
def simulate_deliveries(warehouses, agents, assignments):
    """
    Each agent travels from their starting location to each package's warehouse
    and then to the delivery destination, one package at a time (sequential).
    The agent's position updates after each delivery.

    Returns:
        results : dict
            { agent_id -> {"packages_delivered": int,
                           "total_distance": float,
                           "efficiency": float,
                           "route": list of str} }
    """
    results = {}

    for agent_id, pkgs in assignments.items():
        current_pos = list(agents[agent_id])  # copy – we'll mutate it
        total_dist = 0.0
        route = [f"Start@{current_pos}"]

        for pkg in pkgs:
            # Bonus: random delay (cosmetic, does not affect distance)
            delay = random.randint(0, 10)

            warehouse_loc = warehouses[pkg["warehouse"]]
            dest_loc = pkg["destination"]

            # Leg 1: agent → warehouse (pick-up)
            d1 = euclidean(current_pos, warehouse_loc)
            total_dist += d1
            route.append(
                f"→ {pkg['warehouse']}@{warehouse_loc} "
                f"(pick {pkg['id']}, +{d1:.2f}, delay={delay}min)"
            )

            # Leg 2: warehouse → destination (delivery)
            d2 = euclidean(warehouse_loc, dest_loc)
            total_dist += d2
            route.append(f"→ Deliver {pkg['id']}@{dest_loc} (+{d2:.2f})")

            current_pos = dest_loc  # agent ends at the delivery point

        n_delivered = len(pkgs)
        efficiency = round(total_dist / n_delivered, 2) if n_delivered > 0 else 0.0

        results[agent_id] = {
            "packages_delivered": n_delivered,
            "total_distance": round(total_dist, 2),
            "efficiency": efficiency,
            "route": route,
            "current_pos": current_pos,  # final position (used for mid-day agent)
        }

    return results


# ---------------------------------------------------------------------------
# BONUS 3 – New agent joining mid-day
# ---------------------------------------------------------------------------
def add_midday_agent(new_agent_id, new_agent_location, undelivered_packages,
                     warehouses, results):
    """
    Simulates a new agent joining mid-day and taking over any packages
    that were not yet assigned or left undelivered.

    Parameters:
        new_agent_id       : str   e.g. "A_NEW"
        new_agent_location : list  [x, y]
        undelivered_packages: list of package dicts (same format as main packages)
        warehouses         : dict  { id -> [x, y] }
        results            : dict  existing results (will be updated in-place)

    The new agent picks up every undelivered package (nearest-first order)
    and their stats are added to results.
    """
    if not undelivered_packages:
        print(f"\n[Mid-day] No undelivered packages for {new_agent_id} to handle.")
        return

    print(f"\n[Mid-day] Agent {new_agent_id} joins at location {new_agent_location}!")
    print(f"[Mid-day] Taking over {len(undelivered_packages)} undelivered package(s): "
          f"{[p['id'] for p in undelivered_packages]}")

    current_pos = list(new_agent_location)
    total_dist = 0.0
    route = [f"Joined mid-day@{current_pos}"]

    # Sort undelivered packages by distance from new agent's location to warehouse
    sorted_pkgs = sorted(
        undelivered_packages,
        key=lambda p: euclidean(current_pos, warehouses[p["warehouse"]])
    )

    for pkg in sorted_pkgs:
        delay = random.randint(0, 10)
        warehouse_loc = warehouses[pkg["warehouse"]]
        dest_loc = pkg["destination"]

        # Leg 1: current position → warehouse
        d1 = euclidean(current_pos, warehouse_loc)
        total_dist += d1
        route.append(
            f"→ {pkg['warehouse']}@{warehouse_loc} "
            f"(pick {pkg['id']}, +{d1:.2f}, delay={delay}min)"
        )

        # Leg 2: warehouse → destination
        d2 = euclidean(warehouse_loc, dest_loc)
        total_dist += d2
        route.append(f"→ Deliver {pkg['id']}@{dest_loc} (+{d2:.2f})")

        current_pos = dest_loc

    n_delivered = len(sorted_pkgs)
    efficiency = round(total_dist / n_delivered, 2) if n_delivered > 0 else 0.0

    results[new_agent_id] = {
        "packages_delivered": n_delivered,
        "total_distance": round(total_dist, 2),
        "efficiency": efficiency,
        "route": route,
        "current_pos": current_pos,
    }

    print(f"[Mid-day] {new_agent_id} delivered {n_delivered} package(s), "
          f"total distance: {round(total_dist, 2)}, efficiency: {efficiency}")


# ---------------------------------------------------------------------------
# 5. Report generation
# ---------------------------------------------------------------------------
def build_report(results):
    """
    Compute the best agent (lowest efficiency = least distance per package)
    and assemble the final report dict.
    """
    eligible = {aid: r for aid, r in results.items() if r["packages_delivered"] > 0}

    best_agent = min(eligible, key=lambda aid: eligible[aid]["efficiency"]) if eligible else None

    report = {}
    for agent_id, r in results.items():
        report[agent_id] = {
            "packages_delivered": r["packages_delivered"],
            "total_distance": r["total_distance"],
            "efficiency": r["efficiency"],
        }
    report["best_agent"] = best_agent
    return report


# ---------------------------------------------------------------------------
# 6. ASCII route visualisation (Bonus)
# ---------------------------------------------------------------------------
def ascii_routes(warehouses, agents, assignments, new_agent_id=None, new_agent_loc=None):
    """
    Print a simple ASCII grid:
      W = Warehouse, A = Agent start, D = Destination, N = New mid-day agent
    """
    all_points = list(warehouses.values()) + list(agents.values())
    if new_agent_loc:
        all_points.append(new_agent_loc)

    max_x = max(p[0] for p in all_points)
    max_y = max(p[1] for p in all_points)

    COLS = min(max_x + 5, 80)
    ROWS = min(max_y + 5, 30)
    scale_x = COLS / (max_x + 1) if max_x > 0 else 1
    scale_y = ROWS / (max_y + 1) if max_y > 0 else 1

    grid = [["." for _ in range(COLS)] for _ in range(ROWS)]

    def plot(x, y, ch):
        gx = min(int(x * scale_x), COLS - 1)
        gy = min(int(y * scale_y), ROWS - 1)
        grid[ROWS - 1 - gy][gx] = ch

    for loc in warehouses.values():
        plot(loc[0], loc[1], "W")
    for loc in agents.values():
        plot(loc[0], loc[1], "A")
    for pkgs in assignments.values():
        for pkg in pkgs:
            plot(pkg["destination"][0], pkg["destination"][1], "D")
    if new_agent_loc:
        plot(new_agent_loc[0], new_agent_loc[1], "N")

    legend = "W=Warehouse  A=Agent  D=Destination"
    if new_agent_loc:
        legend += "  N=New mid-day agent"

    print(f"\n=== ASCII Route Map ({legend}) ===")
    for row in grid:
        print("".join(row))
    print()


# ---------------------------------------------------------------------------
# 7. Export top performer to CSV (Bonus)
# ---------------------------------------------------------------------------
def export_top_performer_csv(report, output_path="top_performer.csv"):
    """Write the best agent's stats to a CSV file."""
    best = report.get("best_agent")
    if not best:
        return
    stats = report[best]
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["agent", "packages_delivered",
                                               "total_distance", "efficiency"])
        writer.writeheader()
        writer.writerow({
            "agent": best,
            "packages_delivered": stats["packages_delivered"],
            "total_distance": stats["total_distance"],
            "efficiency": stats["efficiency"],
        })
    print(f"[CSV] Top performer exported → {output_path}")


# ---------------------------------------------------------------------------
# 8. Main entry point
# ---------------------------------------------------------------------------
def run(input_path, output_path="report.json", verbose=True):
    """
    Full pipeline: load → assign → simulate → (mid-day agent) → report → save.
    """
    # Step 1 – parse JSON
    warehouses, agents, packages = load_data(input_path)
    if verbose:
        print(f"Loaded {len(warehouses)} warehouses, {len(agents)} agents, "
              f"{len(packages)} packages from '{input_path}'")

    # Step 2 – assign packages to nearest agents
    assignments = assign_packages(warehouses, agents, packages)
    if verbose:
        for aid, pkgs in assignments.items():
            print(f"  Agent {aid} → packages {[p['id'] for p in pkgs]}")

    # Step 3 – simulate deliveries
    results = simulate_deliveries(warehouses, agents, assignments)

    # -----------------------------------------------------------------------
    # BONUS 3 – Simulate a new agent joining mid-day
    # The new agent takes over any packages whose assigned agent delivered 0
    # (i.e. agents with empty assignment). If all packages were covered,
    # the new agent is still announced but has nothing to do.
    # -----------------------------------------------------------------------
    # New agent spawns at the centre of all warehouse locations
    mid_x = int(sum(loc[0] for loc in warehouses.values()) / len(warehouses))
    mid_y = int(sum(loc[1] for loc in warehouses.values()) / len(warehouses))
    new_agent_id = "A_NEW"
    new_agent_loc = [mid_x, mid_y]

    # Collect undelivered packages (those assigned to agents with 0 packages)
    undelivered = []
    for aid, pkgs in assignments.items():
        if results[aid]["packages_delivered"] == 0 and pkgs:
            undelivered.extend(pkgs)

    add_midday_agent(new_agent_id, new_agent_loc, undelivered, warehouses, results)

    # Step 4 – build report (includes new agent if they delivered anything)
    report = build_report(results)

    # Step 5 – save report
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
    if verbose:
        print(f"\n=== Delivery Report ===")
        print(json.dumps(report, indent=2))
        print(f"\nReport saved → {output_path}")

    # Bonus: ASCII visualisation (mark new agent with N)
    if verbose:
        ascii_routes(warehouses, agents, assignments, new_agent_id, new_agent_loc)

    # Bonus: route trace per agent
    if verbose:
        print("=== Route Details ===")
        for aid, r in results.items():
            print(f"\n{aid}:")
            for step in r["route"]:
                print(f"   {step}")

    # Bonus: export top performer CSV
    csv_out = output_path.replace(".json", "_top.csv")
    export_top_performer_csv(report, csv_out)

    return report


# ---------------------------------------------------------------------------
# CLI usage
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python delivery_system.py <input.json> [output_report.json]")
        print("       python delivery_system.py base_case.json")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else "report.json"
    run(input_file, output_file)
