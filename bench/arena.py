"""Locked arena: scores an identification engine on real FTIR spectra from labs it has not seen.

    pip install numpy scipy pandas rdata scikit-learn
    python bench/arena.py prepare                         # download + cache the public library (once, ~2 min)
    python bench/arena.py identify --engine axiom         # DEV labs: use freely while developing
    python bench/arena.py identify --engine openspecy     # baseline: Open Specy's matching recipe
    python bench/arena.py identify --engine my_pkg.mod:fn # any engine, see `Engine contract`
    python bench/arena.py own --folder D:/certified       # your own certified samples: the only truly blind test
    python bench/arena.py mix                             # real labelled blends and pure controls
    python bench/arena.py quant                           # wt% prediction against a cross-validated PLS
    python bench/arena.py read                            # multi-vendor file reading

Engine contract
    fn(wn, y, lib) -> (name | None, confidence)
    name: an Axiom family_id or an Open Specy material_class; None = abstain. confidence: higher = surer.
          "family/species" is allowed; polyethylene against polypropylene is then scored as well.
    lib: Library with every spectrum of the query's own lab removed. An engine may use it or ignore it.

    mix engines:   fn(wn, y, lib) -> list of materials claimed to be present
    quant engines: fn(X, y, X_new, wavenumbers) -> predicted y

Rules (see bench/README.md): tune on DEV only; never tune on, or inspect, EXAM labs; never edit this
file in the same change as an engine. Spectra are downloaded, never committed: several labs are CC BY-NC.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import re
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
CACHE = Path(os.environ.get("ARENA_CACHE", ROOT / "bench" / ".cache"))
LIB_URL = "https://d2jrxerjcsjhs7.cloudfront.net/nobaseline.rds"
LIB_SHA = "f7eedc12528e2cf4cfe688c49f74377618370c89f855aaf5c46b92c9c8b0c6f0"

VERSION = 2   # scores of different versions are not comparable; the changes are listed in bench/README.md
# Labs already used to tune v2.0-v4.2 can only ever be DEV. Every other lab is EXAM.
# Moore and Kimmel are DEV too, so that minerals and out-of-scope materials can be worked on.
# Gicquel was EXAM in version 1. Its results have been discussed in the open, so it can only be DEV now.
DEV_LABS = ("primpke", "julia, davidson", "rachel kozloski", "flopp", "moore institute for plastic pollution research", "kimmel_center", "gicquel et al. 2024")
KIT_LAB = "elise granek and kellie teague"   # also the textile lab of `mix`
# Commercial reference polymers (scipoly) and everyday lab goods (plc): the material is in the name, one question per object,
# all its replicates averaged. A split of its own, because these spectra stop at 1254 cm-1: half the fingerprint is missing,
# so the right answer is often silence and the score says nothing about a normal full-range ATR spectrum. Left out: copolymers that span two groups, paints, and goods with no stated material.
KIT_RANGE = (1254, 3498)
# plc038 is sold as polycarbonate but shows only its polyethylene protective film.
KIT = {}
for _g, _ids in {
    "styrenic": "s68 s69 s86 s87 s93 s94 p19 p26", "diene": "s1 s2 s3 s89 s92 p2 p11", "acrylic": "s4 s38 s39 s44 s57 s58 s59 s60 s62 s63",
    "cellulose": "s5 s6 s7 s8 s9 s10 s11 s12 s23 s24 s25 s26 p1 p7 p16 p18 p25 p35 p39 p43 p47 p48",
    "olefin": "s42 s50 s52 s53 s64 s67 p4 p13 p14 p17 p24 p27 p28 p29 p36 p44 p49 p61", "vinylester": "s16 s17 s18 s19 s20 s21 s74 s75",
    "polyamide": "s29 s30 s31 s32 s33 s41 p23 p33", "epoxy": "s34", "pom": "s35", "pan": "s40", "polyester": "s43 s45 p5 p41 p45 p62", "pc": "s46 s47 p15",
    "ppe": "s48", "peg": "s54 s55 s56", "sulfone": "s65 s71", "pps": "s66", "fluoro": "s72 s82 p37", "pvoh": "s76 s77 s78", "pvc": "s80 s81",
    "silicone": "p30", "protein": "s100 p46 p58 p59", "OOD": "s27 s28 s36 s37 s73 s83 s85",
}.items():
    KIT.update({("scipoly" if t[0] == "s" else "plc") + f"{int(t[1:]):03d}": _g for t in _ids.split()})
# Label audit: every item was checked for the bands its label requires. Dropped only when the spectrum shows ANOTHER
# material or a broken axis; saturated, noisy and contaminated spectra of the right material stay in.
UNSOUND = {
    ("gicquel et al. 2024", "epoxide_ref"): "no 1510, but 1716 + 1242 + 1098 + 726: PET",
    ("gicquel et al. 2024", "polychloroprene_ref"): "1002 + 666 + 3672: talc",
    ("primpke", "tpcldpe"): "696 + 756 + 1494 + 1602 + 966: styrene-butadiene",
    ("chabuka et al. 2020", None): "axis stretched: CH2 bands at 738, 1482 and 2982",
}
UNSOUND_ROWS = {42929: "filed as hematite, shows cellulose"}
MAX_REPEATS = 8   # one lab measured one object up to 100 times; repeats are not new evidence
# What a plastics/electronics plant meets every week. Reported separately so rare easy classes cannot hide a gap here.
COMMON = ("olefin", "polyester", "polyamide", "styrenic", "vinylester", "pvc", "acrylic", "pu", "epoxy", "silicone", "fluoro", "pc", "pom", "cellulose", "carbonate", "silicate")

GROUP = {}
for _g, _cs in {
    "olefin": "polyethylene|polypropylene|polyolefins|polyethylene-propylene|poly(ethylene-propylene-diene) rubber|polyisobutylene-isoprene",
    "polyester": "polyesters", "polyamide": "polyamides", "pan": "polyacrylonitriles", "cellulose": "polycellulose derivatives",
    "styrenic": "polystyrenes|polystyrene-acrylonitrile|polyacrylonitrile-butadiene-styrene|polystyrene-maleic",
    "diene": "poly(styrene-butadiene) rubber|polyacrylonitrile-butadiene|polydienes|polystyrene-isoprene",
    "chloroprene": "polyhalodienes", "fluoro": "polytetrafluoroethylene", "vinylester": "polyethylene-vinyl acetate|polyvinylesters",
    "acrylic": "polymethacrylates|polyacrylates|polyhydroxy(meth)acrylates", "pu": "polyurethanes", "pc": "polycarbonates",
    "epoxy": "polydiglycidyl ethers", "silicone": "polysiloxanes", "sulfone": "polyethersulfones", "polyimide": "polyimides",
    "pvoh": "polyvinylalcohols", "peek": "polyetherketones", "pps": "polyphenylene sulfide", "ppe": "polyphenylethers",
}.items():
    GROUP.update(dict.fromkeys(_cs.split("|"), _g))
# Axiom family_id -> the same groups
GROUP.update({
    "polyolefin": "olefin", "cyclo_olefin": "olefin", "polyester": "polyester", "polyamide": "polyamide", "styrenic": "styrenic",
    "elastomer_diene": "diene", "chloroprene_rubber": "chloroprene", "polyacrylonitrile": "pan", "cellulose_fiber": "cellulose",
    "cellulose_nitrate": "cellulose", "pvc_vinyl": "pvc", "fluoropolymer": "fluoro", "polyvinyl_fluoride": "fluoro",
    "fluoroelastomer_fkm": "fluoro", "perfluorosulfonic_nafion": "fluoro", "pvac_eva": "vinylester", "acrylic": "acrylic",
    "polyurethane": "pu", "polycarbonate": "pc", "epoxy_phenolic": "epoxy", "silicone_pdms": "silicone", "polysulfone": "sulfone",
    "polyimide": "polyimide", "pva_pvoh": "pvoh", "polyaryletherketone": "peek", "polyphenylene_sulfide": "pps",
    "polyphenylene_ether": "ppe", "polyacetal_pom": "pom", "ppo_phenolic": "peg", "biological_protein": "protein",
    "carbonate_caco3": "carbonate", "silicate_mineral": "silicate", "inorganic_sulfate": "sulfate", "inorganic_oxide": "oxide",
    "alumina_hydroxide": "oxide",
})
# Names that decide the group when the class column is too coarse (first match wins).
BY_NAME = {
    "mineral": [("carbonate", r"calcite|aragonite|dolomite|magnesite"), ("sulfate", r"gypsum|barite|anhydrite"),
                ("silicate", r"talc|quartz|opal|kaolinite|muscovite|biotite|albite|microcline|cristobalite|chrystobalite|olivine"),
                ("oxide", r"corundum|hematite|rutile"),
                ("OOD", r"pyrite|halite|fluorite|sphalerite|graphite|copper|sulfur|molybdenite|silicon \(")],
    "organic matter": [("", r"blend|spandex|\d+ .*-\d+|soil|coal|wood|chitin|algae|leather"),
                       ("protein", r"wool|silk|keratin|hair|fur_|animal fib"),
                       ("cellulose", r"cotton|linen|cellulose|paper|kimwipe|cardboard")],
    "polyethers": [("pom", r"oxymeth|acetal|\bpom"), ("peg", r"ethylene glycol|ethylene oxide|\bpeg|\bpeo")],
    "polyhaloolefins": [("fluoro", r"fluor|pvdf"), ("pvc", r"pvc|vinyl ?chloride")],
}
OOD_CLASSES = {"polyacrylamides", "polyvinylpyridines", "polyvinylpyrrolidones", "polybenzimidazole", "polyvinylethers", "polyhalostyrenes"}
BAD_NAME = r"morphotype|paint|unknown|empty|mixture"  # label is not one pure material


@dataclass
class Library:
    wn: np.ndarray        # 600 points, 6 cm-1 grid
    spectra: np.ndarray   # (600, n) float32, NaN where not measured; the query's own lab is physically removed
    group: np.ndarray     # arena group per spectrum, "" when the upstream label is unusable
    material_class: np.ndarray
    key: int              # changes when the removed lab changes: cache per-library work on it


def _sum(p: Path, kind: str) -> str:
    h = hashlib.new(kind)
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _get(url: str, dest: Path, sha: str | None = None) -> Path:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dest)
    if sha and _sum(dest, "md5" if len(sha) == 32 else "sha256") != sha:
        raise SystemExit(f"{dest.name}: checksum differs. The upstream file changed; scores would not be comparable.")
    return dest


def _lab(s: str) -> str:
    return "adamopoulou" if s.startswith("adamopoulou") else "primpke" if "primpke" in s else "flopp" if s.startswith("flopp") else s


def label(m: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(group, usable_as_query). Works on every row, so the library side gets the same label repairs."""
    name = m.spectrum_identity.astype(object).where(m.spectrum_identity.notna(), "").astype(str).str.strip().str.lower()
    cls = m.material_class.astype(str)
    grp = cls.map(GROUP).fillna("").to_numpy(object)
    for c, rules in BY_NAME.items():
        for i in np.flatnonzero(cls == c):
            grp[i] = next((g for g, rx in rules if re.search(rx, name.iloc[i])), "")
    grp[np.asarray(cls.isin(OOD_CLASSES) | (m.organization == "swgdrug"))] = "OOD"   # drugs: upstream files them as 'mineral'
    ep = np.asarray(name == "ep")                                                    # upstream bug: 'ep' = ethylene-propylene, filed as epoxy
    grp[ep] = "olefin"
    kit = np.asarray(m.organization == KIT_LAB) & np.asarray(name.str.match(r"(scipoly|plc)\d{3}_"))
    for i in np.flatnonzero(kit):                                                    # upstream classes of this lab are partly wrong
        grp[i] = KIT.get(name.iloc[i].split("_")[0], "")
    bad = np.zeros(len(m), bool)
    lab = m.organization.astype(str).map(_lab)
    for (l, item), _why in UNSOUND.items():
        bad |= np.asarray((lab == l) & ((name == item) if item else True))
    bad[[i for i in UNSOUND_ROWS if i < len(m)]] = True
    grp[bad] = ""
    vague = m.material.astype(str).str.lower().isin(["other", "other plastic"]) | name.str.contains(BAD_NAME, regex=True)
    vague |= m.material_form.astype(str).eq("paint") | ep
    return grp.astype(str), np.asarray((grp != "") & ~vague)


def prepare() -> None:
    if (CACHE / "lib.npy").exists() and (CACHE / "lib_meta.pkl").exists():
        return
    import warnings
    import rdata
    rds = _get(LIB_URL, CACHE / "nobaseline.rds", LIB_SHA)
    print("parsing the library once, about 90 s ...", flush=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        o = {str(k): v for k, v in rdata.read_rds(rds).items()}
        f = {str(k): v for k, v in o["ftir"].items()}
        x = np.asarray(f["spectra"], dtype=np.float32)
    meta = f["metadata"]
    meta = meta if isinstance(meta, pd.DataFrame) else pd.DataFrame({str(k): np.asarray(v) for k, v in meta.items()})
    meta.columns = [str(c) for c in meta.columns]
    cols = ["organization", "material_class", "spectrum_identity", "material", "material_form", "sn", "instrument_mode"]
    np.save(CACHE / "lib_wn.npy", np.asarray(f["wavenumber"], dtype=float))
    np.save(CACHE / "lib.npy", x)
    meta[cols].reset_index(drop=True).to_pickle(CACHE / "lib_meta.pkl")


def load() -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    prepare()
    m = pd.read_pickle(CACHE / "lib_meta.pkl")
    m["lab"] = m.organization.astype(str).map(_lab)
    m["group"], m["query_ok"] = label(m)
    return np.load(CACHE / "lib_wn.npy"), np.load(CACHE / "lib.npy", mmap_mode="r"), m


def pick(wn, x, m, split: str, per_group: int, seed: int) -> list[tuple[int, ...]]:
    """Questions, each a tuple of library rows to average. Round-robin over labs inside each group, so one big lab
    cannot carry the score. Copies of a spectrum inside a lab count once. `kit`: one question per object."""
    if split == "kit":
        k = m[(m.lab == KIT_LAB) & m.spectrum_identity.astype(str).str.match(r"(scipoly|plc)\d{3}_") & (m.group != "")]
        return [tuple(map(int, d.index)) for _, d in k.groupby("spectrum_identity")]
    core = (wn >= 800) & (wn <= 3050)
    covered = np.isfinite(np.asarray(x[core])).mean(0) > 0.93
    sn = pd.to_numeric(m.sn, errors="coerce").fillna(0)
    ok = m.query_ok & covered & (sn >= 10) & (m.lab.isin(DEV_LABS) == (split == "dev")) & (m.lab != KIT_LAB)
    rng, out, seen = np.random.default_rng(seed), [], {}

    def fresh(i):
        y = np.nan_to_num(np.asarray(x[:, i], float))
        y = (y - y.mean()) / (np.linalg.norm(y - y.mean()) or 1)
        old = seen.setdefault(m.lab[i], [])
        if any(y @ o > .99999 for o in old):
            return False
        old.append(y)
        return True

    for g, d in m[ok].groupby("group"):
        d = d.loc[rng.permutation(d.index)]
        d = d[d.groupby(["lab", "spectrum_identity"], dropna=False).cumcount() < MAX_REPEATS]
        piles = [list(v.index) for _, v in d.groupby("lab")]
        cap = per_group * (3 if g == "OOD" else 1)
        n = 0
        while n < cap and any(piles):
            for p in piles:
                while p and n < cap:
                    i = int(p.pop())
                    if fresh(i):
                        out.append((i,))
                        n += 1
                        break
    return out


# ---------------------------------------------------------------- engines
def engine_axiom(wn, y, lib):
    """The function the app and the command line call. A gate counts only when it is passed through here.
    If the app searches a reference library, `spectra_axiom.library.use(lib)` must swap in the lab-free one."""
    if importlib.util.find_spec("spectra_axiom.library"):
        importlib.import_module("spectra_axiom.library").use(lib)
    from spectra_axiom.opus_io import condition_spectrum
    from spectra_axiom.unmix import analyze_spectrum_full
    ok = np.isfinite(y)
    _, d = analyze_spectrum_full(condition_spectrum(wn[ok], y[ok], modality="auto"))
    e = d.expert_protocol
    named = e.verdict_tier[:2] in ("T3", "T4")
    name = f"{e.family_id}/{e.species_id}" if e.verdict_tier.startswith("T4") else e.family_id
    return (name if named else None), float(e.calibrated_reliability)


def engine_factory(wn, y, lib):
    """The app as a plant receives it: only the bundled library. No EXAM or DEV lab may be in that library."""
    import spectra_axiom.library as L
    use, L.use = L.use, lambda _: None
    try:
        use(None)
        return engine_axiom(wn, y, None)
    finally:
        L.use = use


_os_cache: dict = {}


def _unit(a):
    f = np.isfinite(a)
    b = np.where(f, a - np.where(f, a, 0).sum(0) / np.maximum(f.sum(0), 1), 0)
    return (b / np.maximum(np.linalg.norm(b, axis=0), 1e-9)).astype(np.float32)


def _deriv(a):
    from scipy.signal import savgol_filter
    f = np.isfinite(a)
    d = np.abs(savgol_filter(np.where(f, a, 0).astype(np.float32), 11, 3, deriv=1, axis=0))
    d[~f] = np.nan
    return d


def engine_openspecy(wn, y, lib):
    """Open Specy 2.x defaults: |1st derivative| (SG cubic, 11 pt), Pearson r, best hit, r >= 0.66."""
    if _os_cache.get("key") != lib.key:
        _os_cache.update(key=lib.key, L=_unit(_deriv(lib.spectra)))
    if len(wn) != len(lib.wn):
        y = np.interp(lib.wn, wn, y, left=np.nan, right=np.nan)
    r = _unit(_deriv(y[:, None]))[:, 0] @ _os_cache["L"]
    k = int(r.argmax())
    name = f"{lib.group[k]}/{lib.material_class[k]}" if lib.group[k] else lib.material_class[k]
    return name if r[k] >= 0.66 else None, float(r[k])


# ---------------------------------------------------------------- scoring
_w: dict = {}


def _init(engine, cut=False):
    wn, x, m = load()
    fn = {"axiom": engine_axiom, "factory": engine_factory, "openspecy": engine_openspecy}.get(engine)
    if fn is None:
        mod, name = engine.split(":")
        fn = getattr(importlib.import_module(mod), name)
    _w.update(cut=cut, wn=wn, x=x, fn=fn, lab=m.lab.to_numpy(str), group=m.group.to_numpy(str), cls=m.material_class.to_numpy(str))


def _chunk(job):
    """Queries of one lab: build that lab-free library once, then answer."""
    k, ids, stress = job
    keep = _w["lab"] != _w["lab"][ids[0][0]]
    lib = Library(_w["wn"], np.asarray(_w["x"][:, keep]), _w["group"][keep], _w["cls"][keep], k)
    return [_one(i, stress, lib) for i in ids]


def _one(rows, stress, lib):
    i = rows[0]
    y = np.asarray(_w["x"][:, list(rows)], dtype=float)
    y = np.where(np.isfinite(y).any(1), np.nansum(y, 1) / np.maximum(np.isfinite(y).sum(1), 1), np.nan)
    if _w["cut"]:
        y[(_w["wn"] < KIT_RANGE[0]) | (_w["wn"] > KIT_RANGE[1])] = np.nan
    if stress:   # sloping + curved background, 1 % noise, +-3 cm-1 calibration error
        rng = np.random.default_rng(i)
        t = np.linspace(-1, 1, y.size)
        s = np.nanmax(y) - np.nanmin(y)
        ok = np.isfinite(y)
        y[ok] = np.interp(_w["wn"][ok] + rng.uniform(-3, 3), _w["wn"][ok], y[ok])
        y += s * (rng.uniform(-.3, .3) * t + rng.uniform(-.2, .2) * t**2 + rng.normal(0, .01, y.size))
    t0 = time.perf_counter()
    try:
        name, conf = _w["fn"](_w["wn"].copy(), y, lib)
        err = ""
    except Exception as e:  # a crash counts as an abstention and is reported
        name, conf, err = None, -9.0, repr(e)[:160]
    return dict(i=i, name=name, conf=float(conf), err=err, ms=1000 * (time.perf_counter() - t0))


def to_group(n):
    """Composite 'a+b' never equals one pure material: every query here is a single material."""
    if not isinstance(n, str):
        return None
    n = n.split("/")[0]
    return GROUP.get(n, n)


def species(n):
    """'pe' / 'pp' when the engine committed to one of them, else None."""
    n = n.split("/")[-1] if isinstance(n, str) else ""
    return "pe" if re.search(r"polyethylene(_wax)?$|(^|_)(hd|ld|lld)?pe(_|$)", n) else "pp" if re.search(r"polypropylene$|(^|_)i?pp(_|$)", n) else None


def score(d: pd.DataFrame) -> dict:
    q, o = d[d.true != "OOD"], d[d.true == "OOD"]
    # "mineral" for calcite is coarse but true, so it counts as right (and is reported); for pyrite it is no false alarm.
    coarse = q.pred.notna() & (q.pred == q.cls)
    named, right = q.pred.notna(), (q.pred == q.true) | coarse
    alarm = o.pred.notna() & (o.pred != o.cls)
    labs = q.lab.unique()
    rng, boot = np.random.default_rng(0), []
    by = {k: (int(named[v.index].sum()), int((named & right)[v.index].sum())) for k, v in q.groupby("lab")}
    for _ in range(2000):   # resample labs, not spectra: replicates of one lab are not independent evidence
        s = [by[k] for k in rng.choice(labs, len(labs))]
        n = sum(a for a, _ in s)
        if n:
            boot.append(sum(b for _, b in s) / n)
    r = q.assign(ok=right)[named].sort_values("conf", ascending=False)
    acc = (r.ok.cumsum() / np.arange(1, len(r) + 1)).to_numpy()
    good = np.flatnonzero(acc >= .95)
    per = q.assign(named=named, ok=named & right).groupby("true").agg(n=("named", "size"), answered=("named", "mean"), right=("ok", "mean"))
    com = per.right.reindex([g for g in COMMON if g in per.index])
    pepp = q[q.fine.notna()]
    return dict(n=len(q), labs=len(labs), n_ood=len(o), coverage=float(named.mean()),
                precision=float(right[named].mean()) if named.any() else 0.0,
                precision_low95=float(np.percentile(boot, 2.5)) if boot else 0.0,
                right_overall=float((named & right).mean()), balanced_right=float(per.right.mean()),
                common_right=float(com.mean()), common_gaps=com[com < .5].index.tolist(),
                pe_pp_named=float(pepp.said.notna().mean()) if len(pepp) else 0.0, pe_pp_wrong=int((pepp.said.notna() & (pepp.said != pepp.fine)).sum()),
                coverage_at_95pct=float((good[-1] + 1) / len(q)) if len(good) else 0.0,
                ood_named=int(alarm.sum()), ood_rate=float(alarm.mean()) if len(o) else 0.0, coarse=int(coarse.sum()),
                crashes=int((d.err != "").sum()), median_ms=float(d.ms.median()), per_group=per.round(3).to_dict("index"))


STAGES = {1: dict(coverage=.50, precision=.95, low=.88, common=.50, ood=.05), 2: dict(coverage=.60, precision=.95, low=.90, common=.60, ood=.03),
          3: dict(coverage=.70, precision=.95, low=.92, common=.75, ood=.02)}


def stage(s: dict) -> int:
    best = 0
    for k, g in STAGES.items():
        if s["coverage"] >= g["coverage"] and s["common_right"] >= g["common"] and s["precision"] >= g["precision"] and s["precision_low95"] >= g["low"] and s["ood_rate"] <= g["ood"] and not s["crashes"]:
            best = k
    return best


def kit_gate(s: dict) -> bool:
    """Half a fingerprint: be silent rather than wrong."""
    return s["precision"] >= .92 and s["coverage"] >= .45 and s["ood_rate"] <= .02 and not s["crashes"]


def identify(a) -> None:
    from multiprocessing import Pool
    wn, x, m = load()
    ids = pick(wn, x, m, a.split, a.per_group, a.seed)
    jobs, labs = [], m.lab[[q[0] for q in ids]].to_numpy(str)
    for k, l in enumerate(sorted(set(labs))):
        v = [q for q, b in zip(ids, labs) if b == l]
        jobs += [(k, v[j:j + 25], a.stress) for j in range(0, len(v), 25)]
    with Pool(a.jobs, _init, (a.engine, a.cut)) as p:
        d = pd.DataFrame([r for c in p.imap_unordered(_chunk, jobs) for r in c]).set_index("i", drop=False).sort_index()
    d["true"], d["lab"], d["pred"], d["said"] = m.group[d.i], m.lab[d.i], d["name"].map(to_group), d["name"].map(species)
    d["fine"] = m.material_class[d.i].map({"polyethylene": "pe", "polypropylene": "pp"})
    d["cls"] = m.material_class[d.i].where(d.lab != "swgdrug", "drug")
    s = score(d)
    s.update(version=VERSION, engine=a.engine, split=a.split, stress=a.stress, cut=a.cut, seed="hidden" if a.split != "dev" else a.seed, stage=stage(s))
    print(f"\narena v{VERSION} | {a.engine} | {a.split}{' + stress' if a.stress else ''}{' + cut' if a.cut else ''} | {s['n']} spectra, {s['labs']} labs, {s['n_ood']} out-of-scope")
    print(f"  answered {s['coverage']:.1%} | right when answered {s['precision']:.1%} (lab bootstrap low {s['precision_low95']:.1%})"
          f" | right overall {s['right_overall']:.1%} | balanced {s['balanced_right']:.1%}")
    print(f"  coverage holding 95% right: {s['coverage_at_95pct']:.1%} | out-of-scope named {s['ood_named']}/{s['n_ood']} | class-only answers {s['coarse']} | crashes {s['crashes']} | {s['median_ms']:.0f} ms | " + (f"STAGE {s['stage']}/3" if a.split != "kit" and not a.cut else f"KIT GATE {'passed' if kit_gate(s) else 'NOT passed'}"))
    print(f"  common plant materials right {s['common_right']:.1%}, below half: {', '.join(s['common_gaps']) or 'none'} | PE/PP told apart {s['pe_pp_named']:.0%}, {s['pe_pp_wrong']} wrong")
    for g, v in s["per_group"].items():
        print(f"    {g:12s} n={v['n']:3d} answered {v['answered']:4.0%} right {v['right']:4.0%}")
    print("  by lab, right when answered / answered / questions (one weak lab must not hide in the average):")
    for l, v in d[d.true != "OOD"].groupby("lab"):
        n = v.pred.notna()
        ok = n & ((v.pred == v.true) | (v.pred == v.cls))
        print(f"    {l[:44]:44s} {ok.sum() / max(n.sum(), 1):4.0%} {n.mean():5.0%} {len(v):4d}")
    if d.err.any():
        print("  first crash:", d.err[d.err != ""].iloc[0])
    if a.show_errors and a.split == "dev":
        print(d[(d.pred.notna()) & (d.pred != d.true)][["true", "pred", "conf", "lab"]].to_string())
    if a.out:
        Path(a.out).write_text(json.dumps(s, indent=1), encoding="utf-8")


def _hidden(job):
    """Questions of one lab and one group, with every spectrum of that group gone from the library."""
    k, ids, _ = job
    lab, group = _w["lab"][ids[0][0]], _w["group"][ids[0][0]]
    keep = (_w["lab"] != lab) & (_w["group"] != group)
    lib = Library(_w["wn"], np.asarray(_w["x"][:, keep]), _w["group"][keep], _w["cls"][keep], k)
    return [_one(i, False, lib) for i in ids]


def _strange(j):
    u = np.load(ROOT / "bench" / "unknowns.npz")
    keep = _w["group"] != "OOD"
    lib = Library(_w["wn"], np.asarray(_w["x"][:, keep]), _w["group"][keep], _w["cls"][keep], 10**6)
    out = []
    for i in j:
        name, conf = _w["fn"](u["wn"].astype(float), u["spectra"][:, i].astype(float), lib)
        out.append(dict(i=i, pred=to_group(name), conf=conf))
    return out


def unknown(a) -> None:
    """Does the engine stay silent on what it cannot know? DEV only."""
    from multiprocessing import Pool
    wn, x, m = load()
    ids = [q for q in pick(wn, x, m, "dev", 8, a.seed) if m.group[q[0]] != "OOD"]
    by = {}
    for q in ids:
        by.setdefault((m.lab[q[0]], m.group[q[0]]), []).append(q)
    u = np.load(ROOT / "bench" / "unknowns.npz")
    n = u["name"].size
    with Pool(a.jobs, _init, (a.engine,), maxtasksperchild=6) as p:      # each task holds its own library
        one = p.map_async(_hidden, [(k, v, False) for k, v in enumerate(by.values())], chunksize=1)
        two = p.map_async(_strange, np.array_split(np.arange(n), a.jobs), chunksize=1)
        h = pd.DataFrame([r for c in one.get() for r in c])
        s = pd.DataFrame([r for c in two.get() for r in c])
    h["true"], h["cls"], h["lab"], h["pred"] = m.group[h.i].to_numpy(), m.material_class[h.i].to_numpy(), m.lab[h.i].to_numpy(), h["name"].map(to_group)
    h["wrong"] = h.pred.notna() & (h.pred != h.true) & (h.pred != h.cls)
    s["name"], s["wrong"] = u["name"][s.i], s.pred.notna() & (s.pred.to_numpy() != u["cls"][s.i])
    ok = h.wrong.mean() <= .05 and s.wrong.mean() <= .05
    print(f"\nunknown | {a.engine} | {len(h)} spectra whose group is hidden from the library, {n} spectra of materials outside the catalogue")
    print(f"  hidden group given another name {h.wrong.sum()}/{len(h)} = {h.wrong.mean():.1%} | outside the catalogue named {s.wrong.sum()}/{n} = {s.wrong.mean():.1%} | UNKNOWN GATE {'passed' if ok else 'NOT passed'}")
    if a.show_errors:
        print(h[h.wrong].groupby(["true", "pred"]).size().sort_values(ascending=False).to_string())
        print(s[s.wrong][["name", "pred", "conf"]].to_string())


def _say(job):
    import spectra_axiom.library as L
    from spectra_axiom.opus_io import condition_spectrum
    from spectra_axiom.unmix import analyze_spectrum_full
    L.use(None)
    out = []
    for i in job:
        y = np.asarray(_w["x"][:, i], float)
        ok = np.isfinite(y)
        _, d = analyze_spectrum_full(condition_spectrum(_w["wn"][ok], y[ok], modality="auto"))
        out.append((d.decision_level, d.expert_protocol.verdict_tier[:2] in ("T3", "T4")))
    return out


def report(a) -> None:
    """The headline (`decision_level`) and the expert verdict must tell the reader the same thing."""
    from multiprocessing import Pool
    wn, x, m = load()
    ids = [q[0] for q in pick(wn, x, m, "dev", 8, a.seed)]
    with Pool(a.jobs, _init, ("factory",)) as p:
        r = [v for c in p.map(_say, np.array_split(ids, a.jobs), chunksize=1) for v in c]
    alarm = sum(named and level == "OPEN_SET_ALERT" for level, named in r)
    over = sum(not named and level in ("LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY") for level, named in r)
    print(f"\nreport | {len(r)} spectra, {sum(n for _, n in r)} with a named verdict | headline raises an alarm over a named verdict {alarm} | "
          f"headline names a material the verdict withholds {over} | REPORT GATE {'passed' if not alarm + over else 'NOT passed'}")


# ---------------------------------------------------------------- file reading
SCP = "https://raw.githubusercontent.com/spectrochempy/spectrochempy/ebe80e755697e1cacd18a9e5f7fccb9e7bec8510/docs/data/"
OSP = "https://raw.githubusercontent.com/wincowgerDEV/OpenSpecy-package/fb2b5455b64574f9dafcce6aef77b40dbac4b04e/inst/extdata/"
# (file, spectra inside, axis min, axis max) as read by SpectroChemPy 1.5.0; .asp and .jdx from their own headers.
# Dropping data above 4000 cm-1 is accepted; dropping spectra is not.
READ = [
    ('SCP/irdata/OPUS/OPUS_assembled_file.0', 95, 898.8, 3996.3),
    ('SCP/irdata/OPUS/test.0000', 1, 699.4, 3998.3),
    ('OSP/ftir_ps.0', 1, 399.2, 4497.5),
    ('SCP/irdata/CO@Mo_Al2O3.SPG', 19, 999.9, 3999.7),
    ('SCP/irdata/nh4y-activation.spg', 55, 649.9, 5999.6),
    ('SCP/wodger.spg', 2, 649.9, 5999.6),
    ('SCP/irdata/subdir/TGAIR-unreadable.srs', 335, 399.2, 3999.7),
    ('SCP/irdata/subdir/7_CZ0-100_Pd_101.SPA', 1, 649.9, 5999.7),
    ('SCP/irdata/carroucell_samp/2-BaSO4_1.SPA', 1, 649.9, 6000.0),
    ('OSP/ftir_polyethylene_reflectance_adjustment_not_working.spa', 1, 649.9, 3999.8),
    ('SCP/galacticdata/BENZENE.SPC', 1, 449.4, 4000.5),
    ('SCP/galacticdata/CONTOUR.SPC', 19, 2789.1, 3132.4),
    ('SCP/irdata/IR.CSV', 1, 399.2, 4000.6),
    ('OSP/ftir_pva_without_header.csv', 1, 675.0, 3999.8),
    ('OSP/ftir_ldpe_soil.asp', 1, 650.4, 3999.4),
    ('OSP/fitr_nitrocellulose.jdx', 1, 599.9, 7499.0),
]


def _same_curve(w, y, truth) -> bool:
    """Same shape as the reference reader, whether the file's unit was kept or turned into absorbance."""
    if w is None or y is None or not np.isfinite(y).all():
        return False
    k = np.argsort(w)
    v, t = np.interp(truth[0], np.asarray(w)[k], np.asarray(y)[k]), np.array(truth[1])
    pos = np.maximum(t, 1e-6)
    return max(abs(np.corrcoef(v, u)[0, 1]) for u in (t, np.log10(pos))) > .98


def read(a) -> None:
    from spectra_axiom.opus_io import load_spectrum_collection
    truth = json.loads((ROOT / "bench" / "read_truth.json").read_text())
    bad = 0
    for url, n, lo, hi in READ:
        name = url.rsplit("/", 1)[-1]
        f = _get(url.replace("SCP/", SCP).replace("OSP/", OSP), CACHE / "files" / hashlib.md5(url.encode()).hexdigest()[:6] / name)
        try:
            s = load_spectrum_collection(f)
            s = s if isinstance(s, list) else [s]
            ax = s[0].raw_wavenumbers if s[0].raw_wavenumbers is not None else s[0].wavenumbers
            got = (len(s), float(np.min(ax)), float(np.max(ax)))
            why = "" if got[0] == n and abs(got[1] - lo) <= 8 and got[2] >= min(hi, 4000) - 8 else f"got {got[0]} spectra, {got[1]:.0f}-{got[2]:.0f}"
            # any(): readers may order the spectra of one file differently
            if not why and not any(_same_curve(q.raw_wavenumbers, q.raw_absorbance, truth[url]) for q in s):
                why = f"WRONG VALUES, no error raised (max {max(np.max(q.raw_absorbance) for q in s):.3g})"
        except Exception as e:
            why = repr(e)[:110]
        bad += bool(why)
        print(f"  {'FAIL' if why else 'ok  '} {name:58s} want {n} spectra, {lo:.0f}-{hi:.0f}  {why}")
    print(f"read: {len(READ) - bad}/{len(READ)} files")
    sys.exit(bool(bad))


def own(a) -> None:
    """The only truly blind test: spectra nobody published. Layout: FOLDER/<material>/any_file, where <material> is an
    arena group (olefin, pc, ...; `polyolefin`-style Axiom names work too) or OOD. Keep the folder out of git."""
    from spectra_axiom.opus_io import load_spectrum_collection
    wn, x, m = load()
    _init(a.engine)
    lib = Library(wn, np.asarray(x), m.group.to_numpy(str), m.material_class.to_numpy(str), 0)
    rows = []
    for f in sorted(q for q in Path(a.folder).rglob("*") if q.is_file()):
        true = f.relative_to(a.folder).parts[0]
        true = true if true == "OOD" else to_group(true.lower())
        if true != "OOD" and true not in set(GROUP.values()):
            raise SystemExit(f"unknown material folder '{true}'. Use one of: {', '.join(sorted(set(GROUP.values())))}, OOD")
        s = load_spectrum_collection(f)
        for sp in s if isinstance(s, list) else [s]:
            w, y = (sp.raw_wavenumbers, sp.raw_absorbance) if sp.raw_wavenumbers is not None else (sp.wavenumbers, sp.corrected)
            k = np.argsort(w)
            name, conf = _w["fn"](np.asarray(w, float)[k], np.asarray(y, float)[k], lib)
            rows.append(dict(file=str(f.relative_to(a.folder)), true=true, pred=to_group(name), conf=conf))
    d = pd.DataFrame(rows)
    q, o = d[d.true != "OOD"], d[d.true == "OOD"]
    named = q.pred.notna()
    print(d.to_string(index=False))
    print(f"\nown | {a.engine} | {len(q)} spectra: answered {named.mean():.0%}, right when answered {(q.pred == q.true)[named].mean():.0%} | out-of-scope named {o.pred.notna().sum()}/{len(o)}")


# ---------------------------------------------------------------- real blends
TEXTILE_LAB = KIT_LAB
# fabric number: (main, minor, minor weight fraction on the fabric's label or None)
BLENDS = {5: ("cellulose", "pu", .05), 6: ("polyamide", "pu", .20), 7: ("polyamide", "pu", None), 12: ("polyamide", "pu", .19),
          85: ("polyester", "pu", .05), 116: ("polyester", "pu", .12), 86: ("polyester", "cellulose", None), 87: ("polyester", "cellulose", .35),
          88: ("polyester", "cellulose", .35), 90: ("polyester", "cellulose", .35), 89: ("polyester", "cellulose", .5), 91: ("polyester", "cellulose", .5),
          92: ("polyester", "cellulose", .5), 93: ("cellulose", "pu", .08), 94: ("cellulose", "pu", .08), 95: ("protein", "cellulose", None),
          96: ("protein", "cellulose", None), 97: ("cellulose", "pu", .08), 98: ("cellulose", "pu", .08)}
PURE = [("polyester", r"polyester"), ("polyamide", r"nylon"), ("protein", r"wool|silk"), ("cellulose", r"cotton|linen|hemp|viscose|acetate|duck")]


def mix_axiom(wn, y, lib):
    name, _ = engine_axiom(wn, y, lib)
    return [p.split("/")[0] for p in name.split("+")] if name else []


def mix_nnls(wn, y, lib):
    """Plain baseline: non-negative fit of first derivatives on the mean spectrum of every material group."""
    from scipy.optimize import nnls
    from scipy.signal import savgol_filter
    d = lambda a: savgol_filter(np.nan_to_num(a), 11, 3, deriv=1, axis=0)
    if _os_cache.get("mix") != lib.key:
        names = [g for g in np.unique(lib.group) if g not in ("", "OOD") and (lib.group == g).sum() >= 5]
        ref = np.stack([d(np.nanmedian(lib.spectra[:, np.flatnonzero(lib.group == g)[:400]], axis=1)) for g in names], 1)
        _os_cache.update(mix=lib.key, names=names, ref=ref / np.linalg.norm(ref, axis=0))
    v = d(y)
    w, _ = nnls(_os_cache["ref"], v / np.linalg.norm(v))
    return [_os_cache["names"][k] for k in np.argsort(-w)[:3] if w[k] >= .25 * w.max()]


def mix(a) -> None:
    wn, x, m = load()
    fn = {"axiom": mix_axiom, "openspecy": mix_nnls, "nnls": mix_nnls}.get(a.engine) or getattr(importlib.import_module(a.engine.split(":")[0]), a.engine.split(":")[1])
    keep = (m.lab != TEXTILE_LAB).to_numpy()
    lib = Library(wn, np.asarray(x[:, keep]), m.group.to_numpy(str)[keep], m.material_class.to_numpy(str)[keep], 0)
    name = m.spectrum_identity.astype(str)
    t = m[~keep & name.str.match(r"tf\d{3}_").to_numpy()]
    rows, rng = [], np.random.default_rng(a.seed)
    for fabric, d in t.groupby("spectrum_identity"):
        k = int(fabric[2:5])
        if (k % 2 == 0) != (a.split == "exam"):
            continue
        true = BLENDS.get(k) or (next((g for g, rx in PURE if re.search(rx, fabric)), None), None, 0.)
        if true[0] is None:
            raise SystemExit(f"no truth for {fabric}: the upstream library changed")
        for part in np.array_split(rng.permutation(d.index), 2):   # single shots are noisy; a lab would co-add too
            y = np.nanmean(np.asarray(x[:, np.sort(part)], dtype=float), axis=1)
            got = {to_group(g) for g in fn(wn.copy(), y, lib)} - {None}
            rows.append(dict(fabric=fabric, blend=true[1] is not None, frac=true[2], main=true[0] in got, minor=true[1] in got,
                             false=len(got - set(true[:2])), said="+".join(sorted(got))))
    d = pd.DataFrame(rows)
    b, p = d[d.blend], d[~d.blend]
    hi, lo = b[b.frac.fillna(0) >= .3], b[b.frac.between(.01, .25)]
    s = dict(engine=a.engine, split=a.split, blends=int(len(b)), pure=int(len(p)), both_found_30plus=float((hi.main & hi.minor).mean()),
             minor_found_5to20=float(lo.minor.mean()), pure_right=float((p.main & (p.false == 0)).mean()), pure_false_extra=float((p.main & (p.false > 0)).mean()),
             wrong_material=float((d.false > 0).mean()))
    print(f"\nmix | {a.engine} | {a.split} | {len(b)} blend + {len(p)} pure averages, {d.fabric.nunique()} fabrics")
    print(f"  both parts found when minor is 35-50 %: {s['both_found_30plus']:.0%} of {len(hi)} | minor found at 5-20 %: {s['minor_found_5to20']:.0%} of {len(lo)}")
    print(f"  pure fabric named alone and right {s['pure_right']:.0%} | invented a second part {s['pure_false_extra']:.0%} | any material that is not there {s['wrong_material']:.0%}")
    if a.show_errors and a.split == "dev":
        print(d.groupby("fabric").said.agg(" | ".join).to_string())
    if a.out:
        Path(a.out).write_text(json.dumps(s, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- quantification
CORN = ("https://eigenvector.com/wp-content/uploads/2019/06/corn.mat_.zip", "8a2d1a03648b6ad334caaafa5d8377bf945ba1477a5082c4963d705d07cca795")


def quant_axiom(X, y, Xnew, wn):
    from spectra_axiom.opus_io import condition_spectrum
    from spectra_axiom.quant_assay import calibrate_quantitative_assay
    s = [condition_spectrum(wn, v, modality="auto") for v in np.vstack([X, Xnew])]
    mod = calibrate_quantitative_assay(s[:len(X)], y, model_id="arena", analyte_name="a", matrix_name="m", method="spectral_ridge",
                                       roi_window_cm1=(float(wn.min()), float(wn.max())))
    p = [mod.predict(v) for v in s[len(X):]]
    return np.array([q.raw_unverified_estimate_wt_pct for q in p])


def quant_pls(X, y, Xnew, wn):
    """The bar: scikit-learn PLS, number of components by cross-validation. SpectroChemPy gives the same model."""
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.model_selection import KFold, cross_val_predict
    cv = KFold(10, shuffle=True, random_state=0)
    top = min(15, len(y) - 2, X.shape[1])
    e = [np.mean((cross_val_predict(PLSRegression(k, scale=False), X, y, cv=cv).ravel() - y) ** 2) for k in range(1, top + 1)]
    return PLSRegression(int(np.argmin(e)) + 1, scale=False).fit(X, y).predict(Xnew).ravel()


def quant(a) -> None:
    """80 real corn samples, 4 wet-chemistry values, the fixed 57/23 split of SpectroChemPy's example. Near infrared:
    it tests the calibration maths, not the mid-IR optics. No public weighed polymer blend set was found clean enough."""
    import io
    import zipfile
    from scipy.io import loadmat
    fn = {"axiom": quant_axiom, "openspecy": quant_pls, "pls": quant_pls}.get(a.engine) or getattr(importlib.import_module(a.engine.split(":")[0]), a.engine.split(":")[1])
    out, bar = {}, {}

    def run(tag, X, y, Xn, yn, wn):
        for f, d in ((fn, out), (quant_pls, bar)):
            try:
                e = float(np.sqrt(np.mean((np.asarray(f(X.copy(), y.copy(), Xn.copy(), wn.copy())) - yn) ** 2)))
                d.setdefault(tag, []).append(e if np.isfinite(e) else 1e9)
            except Exception as ex:
                d.setdefault(tag, []).append(1e9)
                print(f"  {tag}: {ex!r}"[:150])
    with zipfile.ZipFile(_get(CORN[0], CACHE / "corn.zip", CORN[1])) as z:
        mat = loadmat(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith("corn.mat") and "MACOSX" not in n))))
    X, Y, wn = mat["m5spec"]["data"][0, 0], mat["propvals"]["data"][0, 0], 1e7 / np.arange(1100, 2500, 2.)
    for j, p in enumerate(("moisture", "oil", "protein", "starch")):
        run(f"corn {p}", X[:57], Y[:57, j], X[57:], Y[57:, j], wn)
    rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
    print(f"\nquant | {a.engine} | error on held-out samples, same unit as the label (wt%)")
    for t in out:
        print(f"  {t:24s} {rms(out[t]):9.3f}   PLS bar {rms(bar[t]):7.3f}   ratio {rms(out[t]) / rms(bar[t]):.2f}")
    if a.out:
        Path(a.out).write_text(json.dumps({t: [rms(out[t]), rms(bar[t])] for t in out}, indent=1), encoding="utf-8")


def selftest() -> None:
    d = pd.DataFrame(dict(true=["pc"] * 4 + ["OOD"] * 2, pred=["pc", "pc", "pu", None, None, "pc"], lab=list("aabbcc"), conf=[.9, .8, .1, 0, 0, 0], err="", ms=1.0,
                          fine=["pe", "pp", None, None, None, None], said=["pe", "pe", None, None, None, None], cls="x"))
    s = score(d)
    assert (s["coverage"], round(s["precision"], 3), s["right_overall"], s["ood_named"]) == (.75, .667, .5, 1)
    assert s["pe_pp_named"] == 1 and s["pe_pp_wrong"] == 1
    assert s["coverage_at_95pct"] == .5 and stage(s) == 0
    assert (species("polyethylene"), species("polyolefin/hdpe"), species("polypropylene"), species("polyester/pet")) == ("pe", "pe", "pp", None)
    assert to_group("polycarbonate") == to_group("polycarbonate/bpa_pc") == "pc" and to_group(None) is None and to_group("polyester+fluoropolymer") not in ("polyester", "fluoro")
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("task", choices=["prepare", "identify", "unknown", "report", "own", "mix", "quant", "read", "selftest"])
    ap.add_argument("--engine", default="axiom")
    ap.add_argument("--split", choices=["dev", "exam", "kit"], default="dev", help="exam and kit: repository owner only")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--per-group", type=int, default=40)
    ap.add_argument("--stress", action="store_true", help="add background, noise and calibration error")
    ap.add_argument("--cut", action="store_true", help="hide everything outside 1254-3498 cm-1, as in the kit")
    ap.add_argument("--jobs", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--show-errors", action="store_true", help="dev only")
    ap.add_argument("--out")
    ap.add_argument("--folder", help="own: FOLDER/<material>/files")
    a = ap.parse_args()
    {"prepare": lambda _: prepare(), "identify": identify, "unknown": unknown, "report": report, "own": own, "mix": mix, "quant": quant, "read": read, "selftest": lambda _: selftest()}[a.task](a)
