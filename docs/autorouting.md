# Autorouting

The `route` task builds a board into a new retained directory. It runs local
Freerouting and checks the candidate with KiCad. It never overwrites a previous
run or a gate output. The `mise run all` task still runs only the footprint
gate.

## Set up

You need Podman, KiCad with its bundled `pcbnew` Python bindings, and the tools
from `mise install`. Start your Podman machine. Then pull the pinned
Freerouting **2.5.0** image explicitly:

```sh
podman machine start
podman pull ghcr.io/freerouting/freerouting@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e
```

The image manifest includes Linux ARM64. The `route` task never pulls images.
It never starts a VM and never changes the VM memory. It never uploads a board
and never enables the API server of the image.

Each container runs once and has no network. The container mounts only the DSN
input, read-only. It also mounts an isolated output directory, writable. Each
run has a limit of 600 seconds. The task does not import the output of a
timeout.

## Run

Set both paths when automatic discovery cannot find a matching installation:

```sh
export KICAD_CLI="/path/to/KiCad.app/Contents/MacOS/kicad-cli"
export KICAD_PYTHON="/path/to/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
mise run route kb_jacked_rufous/ergogen/config.yaml
mise run -c route-all
mise run route kb_jacked_berryline/ergogen/config_tp.yaml --rules-dir /path/to/rules
```

The KiCad CLI and the bindings must report the same major.minor.patch version.
For example, an 8.0.9 application cannot supply bindings for a 10.0.8 CLI. The
discovery step does not substitute an unverified system Python. It does not
assume that a container has `pcbnew`.

The `route` task accepts the same `--root`, `--ref`, `--footprints` and
`--ceoloide` flags as `build`. The `--rules-dir` flag defaults to the directory
of the config. Put `<board-stem>.kicad_pro` in that directory. When it applies,
also put `<board-stem>.kicad_dru` there.

These cases are input errors:

- An explicit directory is missing.
- Custom rules have no matching project file.

The task records missing rule files and does not create them. The Ergogen
defaults are not a confirmed manufacturer specification.

## Check before you route

Before you evaluate a router, check that each real input survives the KiCad
save, reload and zone-refill procedure:

```sh
mise run route kb_jacked_rufous/ergogen/config.yaml --check-only
mise run route kb_jacked_berryline/ergogen/config_tp.yaml --check-only
mise run route kb_jacked_berryline/ergogen/config_tb.yaml --check-only
```

The `--check-only` mode builds the board and checks the preservation. It keeps
the diagnostic DRC. It does not start a router. It does not need a Podman image
or VM.

- Exit 0 means that the feasibility check passed. It does not mean that a
  routed board is complete.
- Exit 2 means that the check failed.
- A successful summary includes `check_only` and `feasibility_verified`.
- The summary has no routed candidate.

## Precision policy

The precision policy is **exact semantic geometry preservation**. It uses the
integer coordinate units of KiCad. The task allows these changes:

- New UUIDs.
- Changes to the zone fill cache.

The task does not allow a change of 1 nm to protected geometry. The task
applies no tolerance. A different precision budget needs a deliberate change of
the contract and new acceptance tests. A passing DRC alone cannot authorize it.

KiCad 10.0.8 moves some rotated-footprint geometry by 1 nm when it saves and
reloads Rufous and Berryline TP. Exact preservation rejects these inputs before
routing.

## Output

Each run prints its output directory:
`out/routes/<config-path-with-slashes-replaced>/<run-id>/`. The directory keeps
these items:

- `generated/`
- `input/`, `work/`, `candidates/`, `reports/` and `logs/` for each board
- `metadata.json`

The metadata records the source revisions and dirty states. It also records the
hashes, tools, image, arguments and outcomes. The task records the tool
versions and the independent probe failures before it builds. This includes
builds that end in an error.

Dirty sources and external ceoloide overrides do not make a run reproducible.
The selected image must match the supported release pin. It must also match
the manifest identity that the task inspected locally. To change the image,
update both `mise.toml` and the supported release in `route.py`. An arbitrary
digest cannot inherit the version label.

## Preservation and DRC

The matching KiCad bindings refill the baseline zones and the candidate zones.
They check these items:

- Existing tracks, arcs and vias
- The original lock states
- Footprints and pads
- Nets
- The outline
- Zones and keepouts
- Settings

A preservation failure is an error. The original generated PCB stays
unchanged. The DRC comparison uses occurrence multisets. These include the
coordinates and all reported severities. They do not use only the violation
counts. A changed coordinate or an extra occurrence counts as a new violation.

## Outcomes

| Outcome      | Exit | Meaning                                                                                                 |
| ------------ | ---- | ------------------------------------------------------------------------------------------------------- |
| `complete`   | 0    | All boards preserve data, verify rule coverage, have valid outlines, no opens and no new DRC instances. |
| `incomplete` | 1    | A preserved candidate exists, but opens, outline/DRC problems or unverified rules remain.               |
| `error`      | 2    | Inputs, tooling, router, exchange, preservation or report comparison failed.                            |

An error takes precedence over the other outcomes. After a failure on one
board, the task continues with the other boards. An invalid outline prevents
the `complete` outcome. It does not stop the DRC reports.

## Rule coverage

The DSN/SES exchange does **not** establish arbitrary `.kicad_pro` and
`.kicad_dru` fidelity. The `complete` outcome needs explicit rule-coverage
evidence for the supported default-rule subset. It also needs preservation and
the DRC of the original project.

Custom or unrecognized constraints stay unverified drafts. Missing rules never
become verified implicitly. These labels show the result of the checks on the
routes. They are not a manufacturing approval. Review the power, USB,
connectors and reversible footprints by hand.

The verified subset is narrow. It includes only these items:

- The default two-layer through-via width, clearance and dimensions of KiCad
  10.0.8
- Round through-hole pads
- An explicitly default-only project
- An explicitly neutral `(version 1)` custom-rule file

The DSN values must match the audited exporter defaults. These items cannot
enter `complete` through this proof:

- SMD pads
- Zones and keepouts
- Nondefault netclasses
- Local overrides
- Unknown safety settings
- Nonneutral custom rules

The DRC of the original project still checks the other built-in manufacturing
rules. The coverage evidence does not claim that DSN encodes all of their
semantics.

## Router choice

Freerouting is the default router because its DSN/SES workflow runs unattended.
The ORP exporter of OrthoRoute v1.0.0 omits the existing copper and the actual
outlines. It also omits the zones, keepouts and full rule information. It
cannot satisfy preservation for these boards. This is a limit of the exchange.
It is not a ranking of the quality of the routes.
