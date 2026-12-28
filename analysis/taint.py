#!/usr/bin/env python3
"""
ctrl-v v0.1 — function-scoped taint triage for RISC-V ELF binaries.

Scope (deliberately small):
  * one function at a time, linear sweep
  * taint seeded at function arguments (--taint-args)
  * flags: variable-latency insns, secret-dependent branches,
           secret-dependent load/store base (only when pointer is derived)
  * intra-procedural; calls clear caller-saved taint (conservative)

Not a soundness claim. It is a triage filter whose hits you confirm by hand.
"""
import argparse, hashlib, json, re, sys
from capstone import Cs, CS_ARCH_RISCV, CS_MODE_RISCV64
from elftools.elf.elffile import ELFFile

STORE  = {"sb", "sh", "sw", "sd"}
LOAD   = {"lb", "lh", "lw", "ld", "lbu", "lhu", "lwu"}
BRANCH = {"beq", "bne", "blt", "bge", "bltu", "bgeu",
          "beqz", "bnez", "bltz", "bgez", "blez", "bgtz",
          "bgt", "ble", "bgtu", "bleu"}
DIV    = {"div", "divu", "rem", "remu", "divw", "divuw", "remw", "remuw"}
CALL   = {"call", "jal", "jalr"}

REG_RE = re.compile(
    r"\b(x(?:[0-9]|[12][0-9]|3[01])|a[0-7]|s(?:[0-9]|1[01])|t[0-6]"
    r"|sp|ra|gp|tp|fp|zero)\b"
)
MEM_RE = re.compile(r"(-?\d+)?\((\w+)\)")

def regs(asm):
    return REG_RE.findall(asm)

def memop(asm):
    m = MEM_RE.search(asm)
    if not m:
        return None
    return (m.group(2), int(m.group(1)) if m.group(1) else 0)

def find_func(path, name):
    with open(path, "rb") as f:
        elf = ELFFile(f)
        symtab = elf.get_section_by_name(".symtab")
        if symtab is None:
            sys.exit("no .symtab: compile with -g, do not strip")
        for s in symtab.iter_symbols():
            if (s.name == name and s["st_info"]["type"] == "STT_FUNC"
                    and s["st_size"] > 0):
                sec = elf.get_section(s["st_shndx"])
                off = s["st_value"] - sec["sh_addr"]
                return s["st_value"], sec.data()[off:off + s["st_size"]]
    sys.exit(f"function {name!r} not found in {path}")

def analyze(path, func, taint_args, ptr_args=()):
    base, code = find_func(path, func)
    md = Cs(CS_ARCH_RISCV, CS_MODE_RISCV64)
    taint = {a: "derived" for a in taint_args}
    taint.update({a: "ptr" for a in ptr_args})
    mem = {}
    out = []

    for insn in md.disasm(code, base):
        m   = insn.mnemonic
        asm = f"{m} {insn.op_str}"
        rs  = regs(asm)
        mo  = memop(insn.op_str)

        if m in STORE and mo and rs:
            b, d = mo
            data = rs[0]
            if b in taint and taint[b] == "derived":
                out.append(dict(kind="secret_dependent_address", insn=m,
                                pc=hex(insn.address), detail=f"store base {b}"))
            mem[(b, d)] = taint.get(data)
            continue

        if m in LOAD and mo and rs:
            b, d = mo
            dest = rs[0]
            if b in taint and taint[b] == "derived":
                out.append(dict(kind="secret_dependent_address", insn=m,
                                pc=hex(insn.address), detail=f"load base {b}"))
            if mem.get((b, d)):
                taint[dest] = mem[(b, d)]
            elif b in taint:
                taint[dest] = "derived"
            else:
                taint.pop(dest, None)
            continue

        if m in CALL:
            for r in [f"a{i}" for i in range(8)] + [f"t{i}" for i in range(7)] + ["ra"]:
                taint.pop(r, None)
            continue

        any_t = [r for r in rs if taint.get(r) == "derived"]
        if m in BRANCH and any_t:
            out.append(dict(kind="secret_dependent_branch", insn=m,
                            pc=hex(insn.address), detail=f"branch on {any_t}"))
        if m in BRANCH:
            continue
        if m in DIV and any_t:
            out.append(dict(kind="variable_latency_insn", insn=m,
                            pc=hex(insn.address), detail=f"div on {any_t}"))

        if rs:
            dest, srcs = rs[0], rs[1:]
            kinds = {taint[r] for r in srcs if r in taint}
            if kinds:
                taint[dest] = "derived" if "derived" in kinds else "ptr"
            elif dest in taint:
                taint.pop(dest, None)

    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True)
    ap.add_argument("--func", required=True)
    ap.add_argument("--taint-args", default="")
    ap.add_argument("--ptr-args", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    findings = analyze(a.elf, a.func,
                       [x.strip() for x in a.taint_args.split(",") if x.strip()],
                       [x.strip() for x in a.ptr_args.split(",") if x.strip()])
    sha = hashlib.sha256(open(a.elf, "rb").read()).hexdigest()
    report = dict(
        artifact=dict(elf=a.elf, sha256=sha, function=a.func,
                      taint_args=a.taint_args, ptr_args=a.ptr_args),
        findings=findings,
        hardware_validation=None,
        tool="ctrl-v v0.1 (function-scoped triage)",
    )
    with open(a.out, "w") as f:
        json.dump(report, f, indent=2)
    print(f"{len(findings)} findings -> {a.out}")
    for x in findings:
        print(f"  {x['kind']:26s} {x['pc']}  {x['insn']:6s}  {x['detail']}")

if __name__ == "__main__":
    main()
