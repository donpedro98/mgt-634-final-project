"""Print aggregate checks behind the Step Q review. Run with python -I -X utf8."""
import argparse
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def simulation():
    sim = load("27a_poisson_iv_simcheck")
    rng = np.random.default_rng(634)
    estimates = []
    for _ in range(20):
        f = sim.simulate(rng, -3)
        # Match the real comparison, which requires positive counts throughout.
        keep = f.groupby(["stack", "appid"]).q_reviews.transform("min") > 0
        estimates.append([sim.p27.tsls_single(f[keep], "log", z)[0] for z in ("D+0", "D+1")])
    print("Balanced simulated 2SLS means (month zero, month one)", np.mean(estimates, axis=0))


def study(data):
    import sys
    if not sys.flags.utf8_mode:
        raise SystemExit("Use python -I -X utf8 for the study checks.")
    load("27_poisson_fix").check_dates(data)
    p = load("27_poisson")
    gm, spells, months, _ = p.load_data(data, "output/itad")
    if gm.duplicated(["appid", "month"]).any():
        raise ValueError("Expected unique game-months")
    dates = p.release_dates(data)
    pay = p.es.monthly_stacks(gm, spells, months, p.es.KM_PAY, 3, False)[0]
    iv = p.es.monthly_stacks(gm, spells, months, p.es.KM_ALPHA, 1, False)[0]
    pay["upper"] = pay.price_avg * pay.q_reviews
    pay["lower"] = pay.list_price * (1 - pay.max_depth / 100) * pay.q_reviews
    for f in (pay, iv):
        if f.duplicated(["stack", "appid", "k"]).any():
            raise ValueError("Expected unique game, stack and month")
        f["age"] = (pd.PeriodIndex(f.event_month, freq="M").start_time
                    - f.appid.map(dates)).dt.days / 30.4375
    treated = pay[pay.treated == 1]
    before = treated[treated.k == -1]
    for share in (0.01, 0.10):
        n = round(len(before) * share)
        print("Top events, total events, month -1 review share", n, len(before),
              before.q_reviews.nlargest(n).sum() / before.q_reviews.sum())
    for arm in (0, 1):
        rows = pay[(pay.treated == arm) & (pay.k == -1)]
        print("Treated flag, young share of reviews", arm,
              rows.loc[rows.age < 6, "q_reviews"].sum() / rows.q_reviews.sum())
    # Only an influence diagnostic. This ranking uses outcomes after the event.
    largest = treated.groupby("appid").q_reviews.sum().nlargest(10).index
    ks = [k for k in p.es.KM_PAY if k != -1]
    for age, known, omit in [(0, False, 0), (3, False, 0), (6, False, 0), (6, True, 0),
                             (9, False, 0), (12, False, 0), (0, False, 1), (0, False, 10),
                             (6, False, 10)]:
        def subset(f):
            keep = ~f.appid.isin(largest[:omit])
            if age:
                keep &= ~(f.age < age)
            if known:
                keep &= f.age.notna()
            out = f[keep].reset_index(drop=True)
            print("Rows before/after, treated events", len(f), len(out),
                  ((out.k == 0) & (out.treated == 1)).sum())
            return out

        print("Months, require known date, largest games omitted", age, known, omit)
        a = subset(pay)
        b, dropped = p.drop_allzero(subset(iv))
        print("All-zero IV units removed", dropped)
        for f in (p.drop_allzero(a)[0], b):
            units = f[f.k == 0]
            print("Effective units, treated, unknown date, stacks with only one arm",
                  len(units), int(units.treated.sum()), units.age.isna().sum(),
                  (units.groupby("stack").treated.nunique() < 2).sum())
        for y in ("upper", "lower"):
            beta, _, n = p.ppml_fit(a, y, vcov=False)
            print(y, "rows and payoff relative to month -1", n, p.np_from(beta, ks)[0])
        for instrument, starts in (("D+0", [-3]), ("D+1", [-6.416, 0, 5])):
            if instrument == "D+1" and (age != 6 or known or omit):
                continue
            arrays = p.iv_arrays(b, "log", instrument)
            for start in starts:
                theta, ok, norm = p.poisson_iv(*arrays, start=[start, 0, 0])
                print(instrument, "start, estimate, moment error", start,
                      theta[0] if ok else "failed", norm)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", help="Run private panel checks instead of the synthetic comparison")
    args = parser.parse_args()
    if args.data:
        study(args.data)
    else:
        simulation()
