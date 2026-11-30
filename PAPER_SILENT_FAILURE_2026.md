# Silent failures in the wild

### A reproducible dataset of what audit tools claim, and what survives inspection

**Platino Labs** · `silent-failure-benchmark` v0.1.0 · dataset `benchmark/1` · 30 Nov 2026
Dataset DOI (pending) · code: <https://github.com/alexisromtz-lab/silent-failure-benchmark>

---

## Abstract

Audit tooling reports defects. It rarely reports the population it read, the population it
skipped, or whether the thing it measured was the thing it named. We publish 40 measurements
with their receipts: 24 web surfaces audited with `web-surface-audit 0.1.3`, 13 Python packages
censused with `fiber-ast-lint 0.7.0`, and three closed denominators covering 4 922 files of
which **4 540 were never measured (92.2 %)**. On the 14 subjects a human adjudicated,
**122 defects had been published and 54 survived: 44.3 %**. The remaining 68 were not lesser
findings: 10 were a false red on live telephone numbers, 36 were unverifiable without a
JavaScript engine, and 22 were defects of a subject that was not the declared one.

We formalise four laws the instrument is built to obey, prove each by counterexample from the
dataset, and state plainly which of the four this dataset cannot support.

---

## 1. The problem: an audit is a claim with a missing denominator

A tool that prints `0 defects` communicates one of two things and cannot distinguish them:

- it looked and found nothing, or
- it looked at nothing.

Both render as the same green check. Every downstream decision — merge, ship, invoice, sign an
SLA — is taken on the assumption that the first happened. The failure mode is silent by
construction because **the output alphabet has no symbol for "I did not look"**.

Formally, let a measurement be a map on a population, and let `⊥` denote *not measured*. The
forbidden morphism is

```
⊥  ↦  0_sano
```

A measurement over an empty population that prints `RC 0` has performed exactly this mapping.
The dataset's validator makes it a type error: `medidos == 0 ⇒ RC 2`, unconditionally, on every
row, with no override.

---

## 2. Law I — Conservation of the denominator

**Statement.** For any measurement `M` over population `P` with `P = P_measured ⊎ P_omitted ⊎ P_failed`,
a verdict `RC 0` requires `|P_measured| > 0` **and** `P_omitted` published with a reason per
segment. A verdict over `|P_measured| = 0` is `RC 2`, never `RC 0`.

**Why it is a conservation law and not a style rule.** The three segments are disjoint and their
union is the tree; `find` closes the equation with no remainder. Any report that omits one term
does not have a smaller denominator — it has an *unstated* one, and the ratio it prints is a
ratio to a number the author chose.

**Counterexample from the dataset** (`recibos/fiber/denominadores.json`, from
`fiber-ast-lint@v0.7.0:evidencia/oraculo_fiber_20261129.md#L73-L79`):

| checkout | `find` | measured | omitted | failed | swallowed | segment |
|---|---:|---:|---:|---:|---:|---|
| fiber-ast-lint | 536 | 60 | 476 | 0 | 88.8 % | `.venv` 466 · `build` 10 |
| free-claude-code | 3 890 | 295 | 3 589 | 6 | 92.3 % | `.venv` 3 589 · 6 uncompilable |
| frontera-runner | 496 | 21 | 475 | 0 | 95.8 % | `.venv` 466 · `build` 9 |
| **total** | **4 922** | **376** | **4 540** | **6** | **92.2 %** | — |

The third term is not cosmetic: `free-claude-code` has six modules that do not compile. Without
them the row sums to 3 884 against 3 890 in the tree, and the report agrees with itself while
disagreeing with the filesystem. **A sum that closes against its own arithmetic and not against
the world is the most expensive kind of correct.**

**Second counterexample, the empty funnel.** `https://www.ortolaser.com/` publishes zero action
links
(`recibos/negocios/recibo_ortolaser.mx_20261129.txt`). Its funnel report is therefore `0 of 0`.
Any tool that scored that as a perfect funnel would be certifying an absence it never had the
population to observe. Our row publishes `FUGA_EMBUDO 0` **and** the adjudication
`el embudo queda NO_MEDIDO porque el sitio no publica un solo enlace de accion (0 de 0)`.

**Inverted form, and the one that costs money.** `platformdirs 4.14.8` and `pyflakes 4.1.0`
were censused at 15 and 23 files with **0 candidates**. The census reported
`certifica=false, rc_certificado=2`: it refuses to certify absence from a small population. This
is a *stronger* rule than our own validator had, and the dataset publishes the refusal as an
adjudication rather than quietly returning `RC 0`. `RC 0` means *consistent with its receipts*;
it does not mean *the subject is clean*, and the dataset says so in two of its 40 rows.

---

## 3. Law II — Projection must be injective

**Statement.** If the instrument's internal representation maps two distinct source facts to the
same key, the row it emits is the image of a non-injective map, and the preimage size is
unrecoverable from the output. Therefore a filtered or merged count must publish its discard
channel or it is not a count of the input — it is a count of the output.

**Measured** (13 censused packages, `recibos/fiber/censo_20261129.json`):

```
files measured        1 176
candidates flagged       69
candidates admitted      14
candidates discarded     55   (79.7 % of the flagged population)
column-inside-loop loci  61   (an independent counter, not a subset of the 69)
```

The 55 are published per row as `CANDIDATO_DESCARTADO`. They are not "not findings": they are
findings the instrument chose not to promote, and a reader who disagrees with the promotion rule
must be able to see them. A tool that printed `14` would have published a projection and called
it a measurement.

Note that `column_loci` is **not** the admitted count. The dataset keeps three counters apart —
69 flagged, 14 admitted, 61 loci — because collapsing them is the very error this law names: it
took a reading of the census to establish that the three do not coincide, and a paper that had
assumed they did would have published an arithmetic artefact as a finding.

**Corollary.** `hallazgos` counts what the instrument published; `adjudicacion.hallazgos_adjudicados`
counts what a human kept. The validator rejects a row where the second exceeds the first
(`ADJUDICACION_INFLADA`, `RC 1`): a judgement cannot invent defects the receipt does not contain.
The gap between the two columns is the measurement that matters, and it is not small — see §6.

---

## 4. Law III — Receipts compose associatively

**Statement.** A receipt is a claim with an address:

```json
{"sujeto": "…", "instrumento": "…", "version": "…", "commit": "…",
 "fecha": "…", "universo": {...}, "hallazgos": {...}, "rc": 0|1|2}
```

Composition `r_BC ∘ r_AB` is associative **iff** the middle term is a closed boundary rather
than a live pointer: the output of `r_AB` must be a value with a digest and a version, not a
promise to look again. Then `(r_CD ∘ r_BC) ∘ r_AB = r_CD ∘ (r_BC ∘ r_AB)` because both sides
reduce to the same triple of closed receipts, and the composition survives being verified
offline — no network, no re-run, no author.

The validator enforces the two conditions that make this hold in practice: `commit` must be a hex
object id (`COMMIT_NO_HEX`) and `sujeto` must be unique (`DUPLICADO`). Both are `RC 1`, because a
receipt whose address is a branch name or whose subject collides is not a closed boundary, and a
composition of open boundaries is not associative — it is a chain of guesses.

---

## 5. Law IV — Discrete capacity geometry — `NO_MEDIDO` in this dataset

The fourth law concerns occupancy on discrete grids: agenda slots, price ladders, and the residue
of a capacity function `U(T)` under rounding. It is a real law of the corpus and it governs
several live products.

**This dataset carries no rows for it, and we do not claim it here.** The receipts exist, in a
repository that is not this one; transcribing the table without the receipt is exactly the
operation §2 forbids. A paper that cites a law it has no row for has performed `⊥ ↦ plausible`.

The row is absent on purpose. Its absence is the paper's clearest demonstration of its own rule.

---

## 6. The measurement: 44.3 %

Two instruments with published receipts, one adjudicator, one rule — *read the locus before
repeating the number*. Twenty-four web surfaces produced **169 published defects**. Fourteen rows
were adjudicated: **122 published, 54 kept**.

| failure mode | count | locus | why it is not the subject's defect |
|---|---:|---|---|
| false red on a live phone number | 10 | `reglas.py:34` — `PLACEHOLDERS` contains `":8000"`; `tel:8000033682` contains it | a real toll-free number reported as an unreplaced dev-host placeholder |
| unverifiable without JavaScript | 36 | `a[href="#"]`, `a[href="javascript:void(0);"]` | the destination may be attached by a handler; statically this is `NO_MEDIDO`, not dead |
| not the declared subject | 22 | a cPanel suspension page; a gambling SEO farm at a `shop=beauty` node | the receipt measured something; it was not the business |
| defects kept | 54 | vitrine and offer drift, read line by line | — |

Two caveats that the 44.3 % hides, both stated because they cost us the number:

- Of the 54 kept, **2 rest on the instrument alone**. They are `ANCLA_SIN_DESTINO`
  (`#registro`, `#suscripcion`) on `miconsultoriodental.com`, falsifiable in principle, but that
  subject closes the connection to every non-browser client — `HTTP 403` with 52 bytes,
  `PROTOCOL_ERROR` over HTTP/2, empty reply over HTTP/1.1. The strictly confirmed count is
  therefore **52 of 122 = 42.6 %**, and the honest resolution of those two rows is
  `MEDIDO_POR_INSTRUMENTO`, not `MEDIDO`.
- The 44.3 % is a rate over **the 14 rows a human adjudicated**, not over all 24 web subjects. The
  ten unadjudicated rows contribute defects that no one has read; they stay in the dataset with
  their receipts and are not silently promoted into or out of the numerator.

`web-surface-audit 0.1.3` is frozen at `2327a4f`. We did not patch the instrument to raise its
score. The correction is the `adjudicacion` column: version, commit, cause, and the count kept.
**An instrument with a published false-positive rate is worth more than one with a clean
dashboard**, because the second one taught nobody where to look.

---

## 7. Threats to validity

1. **The web sample is not random.** Subjects came from OpenStreetMap amenity nodes in two
   bounding boxes. Declared denominators, before probing
   (`~/lanzamiento-corpus/leads-web-surface/negocios-reales/PRERREGISTRO_MUESTREO.md`):
   `amenity=dentist` GDL/Zapopan → 23 nodes, 11 with a website, 5 own hosts, 4 probed, **3
   usable**; `shop=beauty` same box → 23 / 23 / 6 / 6 probed / **0 usable**. A pre-registered
   extension to CDMX (ascending OSM id, hard cap 4 probes) added **2 usable** subjects.
   Stratum B is 6/6 unusable: NXDOMAIN, HTTP 404, suspended hosting, hijacked domain. **A dead
   population source is a `NO_MEDIDO`, not a sample**, and it is published, not resampled away.
2. **One adjudicator.** The `causa` column makes each judgement falsifiable line by line; it does
   not make it independent. A second reader disagreeing with a `causa` changes the row.
3. **Instrument versions are pinned and frozen.** Every row names version and commit. Re-running
   today reproduces the receipt or it does not, and the difference is publishable.
4. **`RC 0` is not a certification.** Stated in the README, enforced in the validator, demonstrated
   by the two uncertified rows.

---

## 8. Reproduction

```console
$ uvx --from git+https://github.com/alexisromtz-lab/silent-failure-benchmark@v0.1.0 \
    silent-failure-benchmark --self-test        # 16/16 traps fire
$ uvx --from git+https://github.com/alexisromtz-lab/silent-failure-benchmark@v0.1.0 \
    silent-failure-benchmark --tabla-md         # the citable table
```

```console
$ git clone … && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e .
$ .venv/bin/python tools/construir_dataset.py --check
REPRODUCIBLE: 25784 B reconstruidos bit a bit desde recibos/ + adjudicaciones.json
```

No figure in this paper is typed by hand. Every one is either printed by the CLI from the
dataset, or read from a receipt in `recibos/` by `tools/desde_recibos.py`. `--self-test` runs 16
deliberately corrupted datasets; each must fail with its own code, or the validator is a
printout.

---

## Resumen en español

Publicamos 40 mediciones con sus recibos: 24 superficies web auditadas con
`web-surface-audit 0.1.3`, 13 paquetes de Python censados con `fiber-ast-lint 0.7.0`, y tres
denominadores cerrados que cubren 4 922 archivos de los cuales **4 540 nunca se miraron
(92,2 %)**. En los 14 sujetos que un humano adjudicó, **se habían publicado 122 defectos y
sobrevivieron 54: 44,3 %**. Los otros 68 no eran hallazgos menores: 10 eran falso rojo sobre
teléfonos reales, 36 eran inverificables sin motor de JavaScript, y 22 eran defectos de un sujeto
que no era el declarado.

Cuatro leyes, tres medidas aquí y la cuarta declarada `NO_MEDIDO` porque sus recibos viven en otro
repositorio y copiar la tabla sin el recibo es justo la operación que la ley I prohíbe:

1. **Conservación del denominador** — `⊥ ↦ 0_sano` prohibido; medir 0 fuentes es `RC 2`, nunca
   verde. El tercer sumando (`fallas`) no es cosmético: sin él la fila de `free-claude-code` suma
   3 884 contra 3 890 del árbol y el informe coincide consigo mismo mientras discrepa del disco.
2. **Proyección inyectiva** — 69 candidatos marcados, 14 admitidos, **55 descartados publicados
   por fila (79,7 %)**; y 61 loci de columna dentro de bucle, que es un contador distinto y no un
   subconjunto de los 69. Un filtro que borra cuatro quintos de su entrada sin decirlo es otro
   instrumento.
3. **Composición asociativa de recibos** — funciona porque el término medio es una frontera
   cerrada (digest + versión), no un puntero vivo.
4. **Geometría discreta de capacidad** — `NO_MEDIDO` aquí. Ausente a propósito.

El instrumento y el juicio son columnas separadas porque discrepan el 55,7 % de las veces. Un
instrumento con tasa de falso positivo publicada vale más que uno con panel limpio: el segundo no
enseñó a nadie dónde mirar.

---

*Dataset: `benchmark/1`, 40 rows, 25 784 B, `tools/construir_dataset.py --check` → `RC 0`.
Instrument versions pinned per row. Licence MIT.*
