# silent-failure-benchmark

**What audit tools claim, and what survives inspection.** A reproducible dataset of silent
failures measured in the wild, with the receipts that produced it and a validator that refuses
to certify what it did not measure.

This is not a linter. It is the falsification layer: every number below comes from a file in
[`recibos/`](recibos/), and `tools/construir_dataset.py --check` rebuilds the published dataset
**bit for bit** from those receipts. If it diverges, the build fails.

```console
$ uvx --from git+https://github.com/alexisromtz-lab/silent-failure-benchmark@v0.1.0 \
    silent-failure-benchmark --self-test
AUTO-FALSACION: 16/16 casos disparan su codigo (RC 0)
```

## The headline number

**169 defects were published across 24 websites. On the 14 subjects that were adjudicated,
122 had been published and 50 survived. 41.0 %.**

The other 72 were not "less severe findings". They were:

| what happened | count | why it is not a defect |
|---|---:|---|
| false red on live phone numbers | 10 | the placeholder rule matches `:8000` inside `tel:8000033682` |
| unverifiable without JavaScript | 36 | `a[href="#"]` and `javascript:void(0)` — a handler may exist |
| the subject was not the declared subject | 26 | a suspended-hosting page, a gambling SEO farm, and a WAF honeypot served instead of the site |

An instrument that reports 169 and a human who reports 50 are not in disagreement about
severity. They measure different objects. This repository keeps both columns and names the
difference.

Two limits on that 41.0 %, stated because they cost us the number. Of the 50 kept, **2 rest on
the instrument alone** (`ANCLA_SIN_DESTINO` on a host that answers `403` to every non-browser
client), so the strictly confirmed count is **48 of 122 = 39.3 %**. And the rate is over the 14
adjudicated rows, not the 24 subjects: the other ten carry defects no human has read yet.

## Four laws, three measured here and one declared `NO_MEDIDO`

**1. Conservation of the denominator.** Absence of evidence is not evidence of a healthy
population. A measurement over 0 sources cannot be `RC 0`; it is `RC 2`. The dataset enforces
this on every row, and the receipts show why it matters: across three checkouts, **4 922 files
exist, 376 were measured, and 4 540 were omitted — 92.2 % of the tree was never looked at.**
A tool that prints `clean` after reading 7.8 % of a codebase is not lying about the 7.8 %; it is
lying about the denominator.

**2. Projection must be injective.** A key that collapses two distinct things into one row loses
data silently, and the loss is invisible in the output. In the 13 censused packages, **69
candidates were flagged, 14 admitted and 55 discarded (79.7 %)**; the rejects are published per
row as `CANDIDATO_DESCARTADO` rather than dropped, because a filter that removes four fifths of
its input without saying so is a different instrument from the one you ran. The 13 rows carry
116 published findings in total: those 55 rejects plus 61 column-inside-loop loci.

**3. Receipts compose.** A receipt is a claim with an address: `sujeto`, `instrumento`,
`version`, `commit`, `fecha`, `universo`, `hallazgos`, `rc`. Composition `r_BC ∘ r_AB` is
associative because the middle term is a closed boundary, not a pointer. `--verificar-integridad`
walks that graph, and `DUPLICADO` on `sujeto` is `RC 1`.

**4. Discrete capacity geometry.** Agenda occupancy, grid residues, price ladders. This dataset
carries **no rows** for it: the receipts live in a repository that is not this one, and copying
the table without the receipt would make the row unauditable. It is published as `NO_MEDIDO`.
The law is not claimed here.

## The dataset

40 rows, schema `benchmark/1`, one file:
[`src/silent_failure_benchmark/data/benchmark_2026.json`](src/silent_failure_benchmark/data/benchmark_2026.json).

| instrument | version | rows | measured | omitted | findings | RC |
|---|---|---:|---:|---:|---:|---|
| `web-surface-audit` | 0.1.3 | 24 | 43 | 10 | 169 | 2×0, 15×1, 7×2 |
| `fiber-ast-lint` | 0.7.0 | 13 | 1 176 | — | 116 | 4×0, 9×1 |
| `fiber-ast-lint` (denominator) | 0.7.0 | 3 | 376 | 4 540 | — | — |

Two row types, and the difference is the point:

- `medicion` — the instrument ran. `universo.medidos` is what it read; `universo.omitidos` is what
  it skipped, **by reason** (`FALLO_DNS`, `BLOQUEADO_WAF`, `FUERA_DE_TOPE`, `FORMULARIO_SIN_ACCION`).
  `hallazgos` is what it published. `adjudicacion` is what a human judged, **with a mandatory
  `causa`**.
- `denominador` — the population itself. `fuentes == medidos + omitidos + fallas` must close, and
  `traga` is recomputed from the universe rather than trusted.

The instrument and the judgement are separate columns on purpose. Merging them would hide the
only finding that matters: they disagree 55.7 % of the time.

## Reproduce it

```console
$ git clone https://github.com/alexisromtz-lab/silent-failure-benchmark && cd silent-failure-benchmark
$ uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e .
$ .venv/bin/python -m pytest -q                     # 28 passed
$ .venv/bin/python tools/construir_dataset.py --check
REPRODUCIBLE: 25784 B reconstruidos bit a bit desde recibos/ + adjudicaciones.json
```

CLI:

```
silent-failure-benchmark [--tabla-md] [--json] [--verificar-integridad] [--self-test] [--ruta PATH]
RC 0 integro · RC 1 inconsistencia · RC 2 dato faltante · RC 20 argumentos
```

`RC 0` means *the dataset is internally consistent with its receipts*. **It is not a
certification of the audited subject**, and two rows in this dataset say so explicitly: the
census reported 0 candidates in 15 and 23 files and still refused to certify absence
(`rc_certificado=2`). That refusal is published as an adjudication, not hidden in a footnote.

## Known limitations of the published instrument

These are the instrument's, not the dataset's, and they are why the adjudication column exists:

1. **`PLACEHOLDERS` matches substrings, not URLs.** `web-surface-audit@0.1.3`
   ([`reglas.py:34`](https://github.com/alexisromtz-lab/web-surface-audit/blob/2327a4fd6e3892f62745fecff62daf026a3a722a/src/web_surface_audit/reglas.py#L34))
   contains `":8000"`, so `tel:8000033682` is reported as an unreplaced dev-host marker. Every
   Mexican toll-free number trips it.
2. **`a[href="#"]` is reported as a dead control.** Statically it is unverifiable, not dead.
3. **A live HTTP 200 is not the declared subject.** A suspended-hosting placeholder and a
   hijacked domain both answer 200.
4. **`RC 0` is not a certification.** See above.

## Licence and citation

MIT. Cite via [`CITATION.cff`](CITATION.cff); a `v0.1.0` wheel with `SHA256SUMS.txt` is attached to
the GitHub Release. Zenodo metadata is in [`.zenodo.json`](.zenodo.json).

The dataset is evidence, not advice. If you are a maintainer and a row names your project: the
row is what the instrument printed, the receipt is the command, and the adjudication is a human's
reading of both. Disagree with the adjudication and the row gets corrected — that is what the
`causa` column is for.
