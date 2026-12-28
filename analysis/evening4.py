#!/usr/bin/env python3
"""Evening 4: record the hand cross-check in each report and build matrix.csv."""
import csv, json, pathlib, subprocess

# Filled in BY HAND after reading objdump and poly.c.
# (version, function, pc) -> (present_in_source, source location)
REVIEWED = {
    ("vuln", "poly_tomsg", "0x288"): (True, "kyber768/clean/poly.c:139"),
    ("vuln", "poly_compress", "0x48"): (True, "kyber768/clean/poly.c:28"),
}

ver = subprocess.run(["clang", "-dumpversion"], capture_output=True,
                     text=True, check=True).stdout.strip()
rows = []
for label in ("vuln", "patched"):
    for opt in ("O0", "O1", "O2", "O3", "Os", "Oz"):
        for func in ("poly_tomsg", "poly_compress", "poly_frommsg"):
            p = pathlib.Path(f"reports/{label}_{func}_clang_{opt}.json")
            rep = json.loads(p.read_text())
            common = ["clang", ver, label, opt, func]
            for x in rep["findings"]:
                key = (label, func, x["pc"])
                if key not in REVIEWED:
                    raise SystemExit(f"not reviewed yet: {key} in {p}")
                x["present_in_source"], x["source"] = REVIEWED[key]
                rows.append(common + [x["kind"], x["insn"], x["pc"],
                                      x["present_in_source"], x["source"]])
            if not rep["findings"]:
                rows.append(common + ["none", "", "", "", ""])
            p.write_text(json.dumps(rep, indent=2) + "\n")

with open("reports/matrix.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("compiler,version,target,opt,func,kind,insn,pc,present_in_source,source".split(","))
    w.writerows(rows)
hits = [r for r in rows if r[5] != "none"]
print(f"{len(rows)} rows, {len(hits)} findings -> reports/matrix.csv")
