#!/usr/bin/env python3
"""AeroDock S4.1 reference oracle — the responsive geometry cascade
(S4_RESEARCH_REPORT.md § 4.2.2 + the S4.1 task § 5 extensions),
parameterized for the REAL product constants.

2026-12-17 correction (S4.1, second oracle edition): the first oracle
edition (delivered with the 2026-12-15 blocked-stage report) hardcoded
M = 4 and S = 8 as "the S2 constants". The real repository
(panel/org.aerodock.panel/contents/ui/main.qml @ 885a134, verified
2026-12-17) does NOT use fixed constants:

    internalMargin     = Math.round(Kirigami.Units.smallSpacing) + 4
    placeholderSpacing = Math.round(Kirigami.Units.smallSpacing)

i.e. M = S + 4 with both derived from the theme's smallSpacing
(realistic S = 3..6 on stock Manjaro themes; the task gives the live
files priority over any assumption). This edition therefore verifies
the property set across the whole realistic (M, S) domain instead of
one pair — the ladder's guarantees are structural and must hold for
whatever the theme provides.

The cascade (unchanged from the verified first edition; horizontal
axes, vertical = transpose):

Level 1 (host / fit-mode request):
    tileEdge = clamp(thickness - 2*M, 8, 48)          # S2, unchanged
    avail    = screenLength - 2*EDGE_SAFETY
    (hostTile, hostSpacing) = LADDER(n, avail, tileEdge)
    request  = n*hostTile + (n-1)*hostSpacing + 2*M   # -> Layout.preferredWidth

Level 2 (adapt to the length Plasma provides):
    (effTile, effSpacing) = LADDER(n, provided, hostTile)
    # None -> startup/degenerate guard: keep the host sizes (no flash)
    delegate width/height = effTile;  Row.spacing = effSpacing
    tinyMode = effTile < 16   # SIGNAL ONLY — never blocks shrinking

LADDER(n, budget, tilePref) — uniform gaps, equal slots, never overflow:
    1. preferred tiles + S2 spacing fit  -> (tilePref, S)
    2. shrink tiles (SOFT 16 px: a signal only), spacing fixed
                                          -> (floor-fit, S)
    3. tiles at ABS_MIN, compress spacing uniformly (>= SPACING_FLOOR)
                                          -> (ABS_MIN, floor-fit)
    4. degenerate: tiles below ABS_MIN down to 1 px, spacing floor->0
                                          -> (>=1, >=0)

Empty state (S4.1 task § 6, decision D3 candidate):
    emptyLength = max(2*M + ABS_MIN, min(EMPTY_EDGE, avail))

The first oracle edition's brute-force run found a real hole in the
S4.0 formula (24,263 overflows at extreme n — the level-1 request
itself exceeded the screen; fixed by running the ladder at BOTH
levels and the degenerate rung 4). This edition re-proves the same
nine properties plus the empty-capsule properties over the
parameterized domain:

  P1  fit-mode idempotency  (provided == request -> unchanged)
  P2  never-overflow        (content <= provided; request <= avail)
  P3  soft 16 px floor      (tiles shrink below 16 whenever needed)
  P4  minimal-window fit    (at n*ABS_MIN+(n-1)*S+2M: content fills exactly)
  P5  uniform spacing       (one gap value; >= SPACING_FLOOR in regime 3;
                             never above S)
  P6  no negative sizes     (tile >= 1, spacing >= 0)
  P7  startup guard         (window below the degenerate minimum -> host
                             sizes; guard never fires above it)
  P8  floor-division slack  (< n in the shrink regimes)
  P9  host request never exceeds the screen (except the documented
                             degenerate-screen clamp)
  E1  empty capsule never exceeds the available length (same documented
                             degenerate exception as P9)
  E2  empty capsule never smaller than one minimal tile + both margins

Usage:
    python3 tests/s4.1/oracle_geometry.py            # full verification
    python3 tests/s4.1/oracle_geometry.py --emit-cases N   # JSON case set
                                                     # for the QML
                                                     # equality test
Exit code 0 = all properties hold.
"""

import json
import sys

# ---- constants (S4.0 § 4.2.2 + S4.1 task defaults; tuning candidates) ---------
ABS_MIN = 8          # validity floor, matches the S2 tileEdge clamp (8..48)
MIN_TILE = 16        # D2 soft floor: SIGNAL ONLY — never blocks shrinking
SPACING_FLOOR = 2    # uniform-compression floor for spacing (regime 3)
EDGE_SAFETY = 24     # screen-edge safety margin (per side)
EMPTY_EDGE = 128     # D3 candidate: empty-capsule length (~8*gridUnit)

# The REAL product relation (verified main.qml @ 885a134):
#   internalMargin = round(smallSpacing) + 4;  placeholderSpacing = round(...)
# Realistic domain covered below: every (M, S) with M = S + 4 and
# S in REALISTIC_S (depth sweep), plus the wider structural grid.
REALISTIC_S = (3, 4, 5, 6)
WIDE_M = range(5, 13)          # 5..12
WIDE_S = range(2, 9)           # 2..8


def solve(n, budget, tile_pref, margin, spacing):
    """Fit n equal tiles + (n-1) uniform gaps + 2*margin into `budget`.
    Returns (tile, spacing) or None when even 1-px tiles cannot fit
    (the callers fall back to the host sizes — the startup guard)."""
    assert n >= 1
    inner = budget - 2 * margin
    if inner < n:
        return None

    # 1. everything fits at preference
    if n * tile_pref + (n - 1) * spacing <= inner:
        return tile_pref, spacing

    # 2. shrink tiles, keep the S2 spacing (soft floor: may cross 16 and 8)
    if n * ABS_MIN + (n - 1) * spacing <= inner:
        return min(tile_pref, (inner - (n - 1) * spacing) // n), spacing

    # 3. tiles at ABS_MIN, compress spacing uniformly down to the floor
    if n * ABS_MIN + (n - 1) * SPACING_FLOOR <= inner:
        return ABS_MIN, min(spacing,
                            (inner - n * ABS_MIN) // (n - 1))

    # 4. degenerate: tiles below ABS_MIN (last resort), spacing floor->0
    s = max(0, min(SPACING_FLOOR, (inner - n) // (n - 1))) if n > 1 else 0
    return max(1, (inner - (n - 1) * s) // n), s


def host_cascade(n, thickness, screen_len, margin, spacing):
    """Level 1 — the fit-mode request. Inputs: model count, panel
    thickness, screen geometry (all Plasma/event-driven). Returns
    (hostTile, hostSpacing, request) with request <= screen_len -
    2*EDGE_SAFETY on every real screen (P9; the degenerate-screen
    clamp is the one documented exception)."""
    tile_edge = max(8, min(48, thickness - 2 * margin))
    avail = screen_len - 2 * EDGE_SAFETY
    if avail < 2 * margin + n:
        avail = 2 * margin + n        # degenerate-screen clamp (P9 note)
    t, s = solve(n, avail, tile_edge, margin, spacing)
    request = n * t + (n - 1) * s + 2 * margin
    return t, s, request


def eff_cascade(n, host_t, host_s, provided, margin, spacing):
    """Level 2 — adapt to the length the containing panel actually
    provides. Returns (effTile, effSpacing, tinyMode) or None when the
    window is not yet usable (startup guard: keep host sizes)."""
    r = solve(n, provided, host_t, margin, spacing)
    if r is None:
        return None
    t, s = r
    return t, s, t < MIN_TILE


def empty_length(budget, margin, empty_edge=EMPTY_EDGE):
    """The empty-capsule length (S4.1 § 6 / D3 candidate): at most
    empty_edge, never above the available length (E1, except the
    documented degenerate clamp), never below one minimal tile plus
    both margins (E2)."""
    return max(2 * margin + ABS_MIN, min(empty_edge, budget))


def content_width(n, t, s, margin):
    return n * t + (n - 1) * s + 2 * margin


# ---- brute-force property verification ---------------------------------------
THICKNESSES = (24, 32, 40, 48, 56, 64, 72, 96, 120)
SCREENS = (480, 640, 800, 1024, 1366, 1920, 2560, 3840)
PROVIDED_CASES = ("half", "third+", "request-33", "request", "request+50",
                  320, 200, 120, 90, "exact", "exact+5", "exact-1", "exact/2")


def _provided_iter(request, exact):
    for c in PROVIDED_CASES:
        if c == "half":
            yield request // 2
        elif c == "third+":
            yield max(100, request // 3 + 17)
        elif c == "request-33":
            yield max(0, request - 33)
        elif c == "request":
            yield request
        elif c == "request+50":
            yield request + 50
        elif c == "exact":
            yield exact
        elif c == "exact+5":
            yield exact + 5
        elif c == "exact-1":
            yield exact - 1
        elif c == "exact/2":
            yield exact // 2
        else:
            yield c


def _verify_pair(margin, spacing, n_max, thick_set, screen_set):
    fails = 0
    checks = 0
    detail = []

    def bad(msg):
        nonlocal fails
        fails += 1
        if len(detail) < 10:
            detail.append(f"[M={margin} S={spacing}] {msg}")

    for n in range(1, n_max + 1):
        exact = content_width(n, ABS_MIN, spacing, margin)
        for thickness in thick_set:
            for screen_len in screen_set:
                ht, hs, request = host_cascade(n, thickness, screen_len,
                                               margin, spacing)

                # P9: request never exceeds the available screen length
                checks += 1
                avail = screen_len - 2 * EDGE_SAFETY
                if request > avail and avail >= 2 * margin + n:
                    bad(f"P9 n={n} th={thickness} sw={screen_len}: "
                        f"req={request}")

                # P6: host sizes sane
                checks += 1
                if ht < 1 or hs < 0 or hs > spacing:
                    bad(f"P6h n={n} th={thickness} sw={screen_len}: "
                        f"t={ht} s={hs}")

                # E1/E2: the empty capsule
                el = empty_length(avail, margin)
                checks += 2
                if el > avail and avail >= 2 * margin + ABS_MIN:
                    bad(f"E1 sw={screen_len}: empty={el} > avail={avail}")
                if el < 2 * margin + ABS_MIN:
                    bad(f"E2 sw={screen_len}: empty={el}")

                # P1: fit-mode idempotency
                r = eff_cascade(n, ht, hs, request, margin, spacing)
                checks += 1
                if r is None or (r[0], r[1]) != (ht, hs):
                    bad(f"P1 n={n} th={thickness} sw={screen_len}: "
                        f"{r} != {(ht, hs)}")

                # P4: exact fit at the minimal window (non-degenerate
                # premise: the host cascade must have reached ABS_MIN)
                if ht >= ABS_MIN:
                    r = eff_cascade(n, ht, hs, exact, margin, spacing)
                    checks += 1
                    if r is None or \
                            content_width(n, r[0], r[1], margin) != exact:
                        bad(f"P4 n={n} M={margin} S={spacing}: {r}")

                for provided in _provided_iter(request, exact):
                    r = eff_cascade(n, ht, hs, provided, margin, spacing)
                    if r is None:
                        # P7: guard fires ONLY below the degenerate minimum
                        checks += 1
                        if provided >= 2 * margin + n:
                            bad(f"P7 n={n} prov={provided}: guard above "
                            f"minimum (2*{margin}+{n})")
                        continue
                    t, s, tiny = r
                    content = content_width(n, t, s, margin)
                    checks += 1
                    # P2 never-overflow
                    if content > provided:
                        bad(f"P2 n={n} prov={provided}: content={content}")
                    # P6 sizes
                    if t < 1 or s < 0 or s > spacing:
                        bad(f"P6 n={n} prov={provided}: t={t} s={s}")
                    # P5 spacing regime consistency
                    if s < SPACING_FLOOR and n * ABS_MIN + \
                            (n - 1) * SPACING_FLOOR <= provided - 2 * margin:
                        bad(f"P5 n={n} prov={provided}: s={s} below floor "
                            f"in regime 3")
                    # P8 slack only in shrink regimes
                    if provided < request and provided - content >= n:
                        bad(f"P8 n={n} prov={provided}: "
                            f"slack={provided - content}")
                    # P3: soft floor — shrinking below 16 is never blocked
                    if t >= MIN_TILE and \
                            n * MIN_TILE + (n - 1) * s + 2 * margin > provided:
                        bad(f"P3 n={n} prov={provided}: blocked at t={t}")

                # P7: guard fires below the degenerate minimum
                for bad_w in (0, 1, 2 * margin + n - 1):
                    checks += 1
                    if eff_cascade(n, ht, hs, bad_w, margin, spacing) \
                            is not None:
                        bad(f"P7g n={n} bad={bad_w}: guard did not fire")

                # P3 explicit: extreme n on a tiny screen MUST shrink
                ht2, _hs2, req2 = host_cascade(n, thickness, 480,
                                              margin, spacing)
                if n * MIN_TILE + (n - 1) * spacing + 2 * margin > \
                        480 - 2 * EDGE_SAFETY:
                    checks += 1
                    if ht2 >= MIN_TILE:
                        bad(f"P3x n={n} th={thickness}: t={ht2} "
                            f"not below 16")
                    if req2 > 480 - 2 * EDGE_SAFETY and \
                            480 - 2 * EDGE_SAFETY >= 2 * margin + n:
                        bad(f"P9x n={n}: req2={req2} overflows tiny screen")

    return checks, fails, detail


def main():
    total_checks = 0
    total_fails = 0
    all_details = []

    # Depth sweep: the realistic product pairs (M = S + 4), full grid.
    for s in REALISTIC_S:
        c, f, d = _verify_pair(s + 4, s, n_max=80, thick_set=THICKNESSES,
                               screen_set=SCREENS)
        total_checks += c
        total_fails += f
        all_details.extend(d)

    # Breadth sweep: every wider (M, S) pair, reduced dimensions.
    for m in WIDE_M:
        for s in WIDE_S:
            if m == s + 4 and s in REALISTIC_S:
                continue        # already covered in full
            c, f, d = _verify_pair(m, s, n_max=24,
                                   thick_set=(24, 48, 64, 96, 120),
                                   screen_set=(480, 1024, 1920, 3840))
            total_checks += c
            total_fails += f
            all_details.extend(d)

    print(f"checks={total_checks} fails={total_fails}")
    for d in all_details[:20]:
        print("  ", d)
    print("RESULT:", "PASS" if total_fails == 0 else "FAIL")
    return total_fails


def emit_cases(count):
    """Emit a JSON case set for the QML equality test
    (tests/s4.1/ladder-equality.mjs): tuples of (n, budget, tile_pref,
    margin, spacing) -> expected (tile, spacing or null)."""
    cases = []
    rng_n = [1, 2, 3, 5, 10, 16, 25, 40, 60, 80]
    budgets = [0, 1, 8, 26, 40, 90, 120, 200, 320, 480, 640, 1024, 1366,
               1872, 1920, 2560, 3840, 100, 123, 457]
    for m in range(5, 13):
        for s in range(2, 9):
            for n in rng_n:
                for budget in budgets:
                    for tile_pref in (8, 16, 24, 40, 48):
                        r = solve(n, budget, tile_pref, m, s)
                        cases.append({
                            "n": n, "budget": budget, "tilePref": tile_pref,
                            "margin": m, "spacing": s,
                            "tile": None if r is None else r[0],
                            "spacingOut": None if r is None else r[1],
                        })
    # keep the emitted set bounded but deterministic
    step = max(1, len(cases) // count)
    selected = cases[::step][:count]
    print(json.dumps({"ABS_MIN": ABS_MIN, "SPACING_FLOOR": SPACING_FLOOR,
                      "cases": selected}))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--emit-cases":
        emit_cases(int(sys.argv[2]))
    else:
        raise SystemExit(main())
