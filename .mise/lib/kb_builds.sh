#!/bin/bash
#
# Shared functions for the kb_builds mise tasks. Sourced, never executed.
# Bash 3.2 compatible: no readarray, no associative arrays.

#######################################
# Print a timestamped message to STDERR.
# Arguments:
#   Message words.
# Outputs:
#   Writes to STDERR.
#######################################
kb::err() {
  echo "[$(date +'%Y-%m-%dT%H:%M:%S%z')]: $*" >&2
}

#######################################
# Export a path of a git ref into a directory.
# Arguments:
#   Repo, ref, subpath inside the repo, destination dir.
# Outputs:
#   Writes an error to STDERR.
# Returns:
#   0 on success, 2 if the ref or the path does not exist.
#######################################
kb::export_ref() {
  local -r repo="$1" ref="$2" subpath="$3" dest="$4"
  mkdir -p "${dest}"
  if ! git -C "${repo}" archive "${ref}" -- "${subpath}" \
    | tar -x -C "${dest}"; then
    kb::err "ref ${ref} or path ${subpath} not found in ${repo}"
    return 2
  fi
}

#######################################
# Print the directory of the ceoloide footprints: the given one, or else
# the one mise installed for the http:ceoloide tool.
# Arguments:
#   Directory or "" for the mise-installed one.
# Outputs:
#   Writes the directory to STDOUT, errors to STDERR.
# Returns:
#   0 on success, 2 if there is no such directory.
#######################################
kb::resolve_ceoloide() {
  local dir="$1"
  if [[ -z "${dir}" ]] && ! dir="$(mise where http:ergogen-footprints)"; then
    kb::err "ergogen-footprints not installed; run mise install"
    return 2
  fi
  if [[ ! -d "${dir}" ]]; then
    kb::err "no ceoloide footprints dir ${dir}"
    return 2
  fi
  echo "${dir}"
}

#######################################
# Decide whether a config references kb_footprints footprints by nested
# (kb_footprints/ergogen/<name>) or flat (<name>) names.
# Arguments:
#   Config file, directory with the kb_footprints *.js files.
# Outputs:
#   Writes "nested" or "flat" to STDOUT, errors to STDERR.
# Returns:
#   0 on success, 2 if both kinds or neither kind occur.
#######################################
kb::detect_layout() {
  local -r config="$1" kb_src="$2"
  local -r re='^[[:space:]]*(-[[:space:]]+)?what:[[:space:]]*(.*)$'
  local -r top_re='^([a-zA-Z0-9_.-]+):'
  local line value
  local in_skip=0 nested=0 flat=0
  while IFS= read -r line || [[ -n "${line}" ]]; do
    if [[ "${line}" =~ ${top_re} ]]; then
      case "${BASH_REMATCH[1]}" in
        outlines | outlines.* | cases | cases.*) in_skip=1 ;;
        *) in_skip=0 ;;
      esac
      continue
    fi
    if ((in_skip)) || [[ ! "${line}" =~ ${re} ]]; then
      continue
    fi
    value="${BASH_REMATCH[2]}"
    value="${value%%#*}"
    value="${value%"${value##*[![:space:]]}"}"
    value="${value#[\"\']}"
    value="${value%[\"\']}"
    if [[ "${value}" == kb_footprints/ergogen/* ]]; then
      nested=1
    elif [[ -f "${kb_src}/${value}.js" ]]; then
      flat=1
    fi
  done <"${config}"
  if ((nested && flat)); then
    kb::err "mixed nested and flat kb_footprints names in ${config}"
    return 2
  fi
  if ((nested)); then
    echo nested
  elif ((flat)); then
    echo flat
  else
    kb::err "no kb_footprints footprint in ${config}"
    return 2
  fi
}

#######################################
# Print the absolute, symlink-resolved path of a file or directory.
# Arguments:
#   Path.
# Outputs:
#   Writes the path to STDOUT.
# Returns:
#   0 on success, 2 if the parent directory does not exist.
#######################################
kb::abspath() {
  local -r path="$1"
  if [[ -d "${path}" ]]; then
    (cd "${path}" && pwd -P) || return 2
  else
    echo "$(cd "$(dirname "${path}")" && pwd -P)/$(basename "${path}")"
  fi
}

#######################################
# Export the tree of a git ref, for the board dir ROOT, into a directory.
# Arguments:
#   Board root dir, ref, destination dir.
# Outputs:
#   Writes an error to STDERR.
# Returns:
#   0 on success, 2 if ROOT is not in a git repo or the ref has no such dir.
#######################################
kb::export_board() {
  local -r root="$1" ref="$2" dest="$3"
  local top prefix
  if ! top="$(git -C "${root}" rev-parse --show-toplevel)"; then
    return 2
  fi
  if ! prefix="$(git -C "${root}" rev-parse --show-prefix)"; then
    return 2
  fi
  mkdir -p "${dest}"
  if ! git -C "${top}" archive "${ref}:${prefix}" | tar -x -C "${dest}"; then
    kb::err "ref ${ref} has no ${prefix:-.} in ${top}"
    return 2
  fi
}

#######################################
# Read the config and assemble the Ergogen project. With a ref, the whole
# board dir is taken from that ref, not only the config.
# Arguments:
#   Config file, board root dir, ref ("" = working tree), kb_footprints
#   source dir, ceoloide footprints dir, scratch dir, project dir to create.
# Outputs:
#   Writes errors to STDERR.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::stage() {
  local -r config="$1" root="$2" ref="$3" kb_src="$4" ceoloide="$5"
  local -r work="$6" dest="$7"
  local src_root="${root}" src_config="${config}"
  local abs_config abs_root layout
  if [[ -n "${ref}" ]]; then
    abs_config="$(kb::abspath "${config}")" || return 2
    abs_root="$(kb::abspath "${root}")" || return 2
    if [[ "${abs_config}" != "${abs_root}"/* ]]; then
      kb::err "${config} is not inside ${root}"
      return 2
    fi
    src_root="${work}/ref_src"
    kb::export_board "${root}" "${ref}" "${src_root}" || return 2
    src_config="${src_root}/${abs_config#"${abs_root}"/}"
  fi
  printf '%s\n' "${src_config}" >"${work}/config.path" || return 2
  if ! cp "${src_config}" "${work}/config.in"; then
    kb::err "cannot read ${src_config}"
    return 2
  fi
  if ! layout="$(kb::detect_layout "${work}/config.in" "${kb_src}")"; then
    return 2
  fi
  kb::assemble "${src_root}" "${work}/config.in" "${kb_src}" "${ceoloide}" \
    "${layout}" "${dest}"
}

#######################################
# Assemble an Ergogen project directory.
# Arguments:
#   Board root dir, config file, kb_footprints source dir, ceoloide
#   footprints dir, layout (nested|flat), destination dir.
# Outputs:
#   Writes errors to STDERR.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::assemble() {
  local -r root="$1" config="$2" kb_src="$3" ceoloide="$4" layout="$5"
  local -r dest="$6"
  mkdir -p "${dest}/footprints/ceoloide"
  local shared_outlines="${MISE_PROJECT_ROOT}/outlines"
  if [[ -d "${shared_outlines}" ]]; then
    local f
    for f in "${shared_outlines}"/*.js "${shared_outlines}"/*.svg; do
      if [[ -e "${f}" ]]; then
        mkdir -p "${dest}/outlines"
        cp "${f}" "${dest}/outlines/" || return 2
      fi
    done
  fi
  local shared_templates="${MISE_PROJECT_ROOT}/templates"
  if [[ -d "${shared_templates}" ]]; then
    local t
    for t in "${shared_templates}"/*.js; do
      if [[ -e "${t}" ]]; then
        mkdir -p "${dest}/templates"
        cp "${t}" "${dest}/templates/" || return 2
      fi
    done
  fi
  tar -C "${root}" \
    --exclude=./footprints/kb_footprints --exclude=./footprints/ceoloide \
    --exclude=./node_modules --exclude=./output --exclude=./out \
    --exclude=.git -cf - . \
    | tar -C "${dest}" -xf - || return 2
  cp "${config}" "${dest}/config.yaml" || return 2
  tar -C "${ceoloide}" --exclude=.git -cf - . \
    | tar -C "${dest}/footprints/ceoloide" -xf - || return 2
  local kb_dest="${dest}/footprints"
  if [[ "${layout}" == nested ]]; then
    kb_dest="${kb_dest}/kb_footprints/ergogen"
  fi
  mkdir -p "${kb_dest}"
  if ! cp "${kb_src}"/*.js "${kb_dest}/"; then
    kb::err "no *.js footprints in ${kb_src}"
    return 2
  fi
}

#######################################
# Run Ergogen in an assembled directory.
# Arguments:
#   Project dir, absolute output dir.
# Outputs:
#   Writes errors to STDERR.
# Returns:
#   0 on success, 2 if Ergogen is missing, fails or writes no PCB.
#######################################
kb::run_ergogen() {
  local -r dest="$1" out="$2"
  local -r log="${dest}/ergogen.log"
  local -a cmd=(ergogen . -o "${out}" --clean --debug)
  if ! command -v ergogen >/dev/null; then
    kb::err "ergogen not on PATH; run mise install"
    return 2
  fi
  if ! (cd "${dest}" && "${cmd[@]}") >"${log}" 2>&1; then
    local line last=""
    while IFS= read -r line; do
      if [[ -n "${line}" ]]; then
        last="${line}"
      fi
      if [[ "${line}" == *Error* ]]; then
        break
      fi
    done <"${log}"
    kb::err "ergogen failed: ${last}"
    return 2
  fi
  local -a pcbs=("${out}"/pcbs/*.kicad_pcb)
  if [[ ! -e "${pcbs[0]}" ]]; then
    kb::err "ergogen wrote no PCB to ${out}/pcbs"
    return 2
  fi
}

#######################################
# Build a board's PCBs with Ergogen.
# Arguments:
#   Config file, board root dir, config ref ("" = working tree),
#   kb_footprints source dir, ceoloide footprints dir, output dir for
#   the PCBs.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::build() {
  local work
  local rc=0
  if ! work="$(mktemp -d)"; then
    return 2
  fi
  kb::build_in "${work}" "$@" || rc=$?
  rm -rf "${work}"
  return "${rc}"
}

#######################################
# Body of kb::build, split out so the caller can always remove the work dir.
# Arguments:
#   Work dir, then the arguments of kb::build.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::build_in() {
  local -r work="$1" config="$2" root="$3" ref="$4" kb_src="$5"
  local -r ceoloide="$6" out="$7"
  kb::stage "${config}" "${root}" "${ref}" "${kb_src}" "${ceoloide}" \
    "${work}" "${work}/proj" || return 2
  kb::run_ergogen "${work}/proj" "${work}/out" || return 2
  if [[ "${8:-}" == preview ]]; then
    uv run --script "${MISE_PROJECT_ROOT}/.mise/lib/tp_keycap.py" \
      "${work}/out/pcbs" --build "${work}/out" || return 2
  fi
  rm -rf "${out}"
  mkdir -p "${out}"
  local artifact
  for artifact in "${work}/out"/*; do
    mv "${artifact}" "${out}/"
  done
}

#######################################
# Run KiCad DRC on one PCB.
# Arguments:
#   PCB file, JSON report file.
# Outputs:
#   Writes errors to STDERR.
# Returns:
#   0 on success, 2 if kicad-cli fails or writes no report.
#######################################
kb::run_drc() {
  local -r pcb="$1" report="$2"
  local -a cmd=(kicad-cli pcb drc --format json --severity-all
    --all-track-errors -o "${report}" "${pcb}")
  if ! "${cmd[@]}" >/dev/null; then
    kb::err "kicad-cli drc failed on ${pcb}"
    return 2
  fi
  if [[ ! -s "${report}" ]]; then
    kb::err "kicad-cli wrote no report for ${pcb}"
    return 2
  fi
}

#######################################
# Run DRC on every PCB in a directory.
# Arguments:
#   PCB dir, report dir.
# Outputs:
#   Writes errors to STDERR.
# Returns:
#   0 on success, 2 on failure or when there is no PCB.
#######################################
kb::drc_dir() {
  local -r pcb_dir="$1" report_dir="$2"
  local pcb stem
  local -a pcbs=("${pcb_dir}"/pcbs/*.kicad_pcb)
  if [[ ! -e "${pcbs[0]}" ]]; then
    kb::err "no .kicad_pcb in ${pcb_dir}"
    return 2
  fi
  mkdir -p "${report_dir}"
  for pcb in "${pcbs[@]}"; do
    stem="$(basename "${pcb}" .kicad_pcb)"
    kb::run_drc "${pcb}" "${report_dir}/${stem}.json" || return 2
  done
}
