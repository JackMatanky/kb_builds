#!/usr/bin/env bash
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
# Returns:
#   0 on success, 2 if the ref or the path does not exist.
#######################################
kb::export_ref() {
  local -r repo="$1" ref="$2" subpath="$3" dest="$4"
  mkdir -p "${dest}"
  if ! git -C "${repo}" archive "${ref}" -- "${subpath}" |
    tar -x -C "${dest}"; then
    kb::err "ref ${ref} or path ${subpath} not found in ${repo}"
    return 2
  fi
}

#######################################
# Decide whether a config references kb_footprints footprints by nested
# (kb_footprints/ergogen/<name>) or flat (<name>) names.
# Arguments:
#   Config file, directory with the kb_footprints *.js files.
# Outputs:
#   Writes "nested" or "flat" to STDOUT.
# Returns:
#   0 on success, 2 if both kinds or neither kind occur.
#######################################
kb::detect_layout() {
  local -r config="$1" kb_src="$2"
  local -r re='^[[:space:]]*(-[[:space:]]+)?what:[[:space:]]*(.*)$'
  local line value
  local nested=0 flat=0
  while IFS= read -r line || [[ -n "${line}" ]]; do
    [[ "${line}" =~ ${re} ]] || continue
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
# Write a board config to a file, from the working tree or from a git ref.
# Globals:
#   KB_ROOT
# Arguments:
#   Ergogen dir relative to KB_ROOT, config name, ref ("" = working tree),
#   output file.
# Returns:
#   0 on success, 2 if the config cannot be read.
#######################################
kb::config_text() {
  local -r repo="$1" config="$2" ref="$3" out="$4"
  if [[ -z "${ref}" ]]; then
    if ! cp "${KB_ROOT}/${repo}/${config}" "${out}"; then
      kb::err "cannot read ${KB_ROOT}/${repo}/${config}"
      return 2
    fi
    return 0
  fi
  local top prefix
  top="$(git -C "${KB_ROOT}/${repo}" rev-parse --show-toplevel)" || return 2
  prefix="$(git -C "${KB_ROOT}/${repo}" rev-parse --show-prefix)" || return 2
  if ! git -C "${top}" show "${ref}:${prefix}${config}" >"${out}"; then
    kb::err "ref ${ref} has no ${prefix}${config} in ${top}"
    return 2
  fi
}

#######################################
# Assemble an Ergogen project directory.
# Globals:
#   MISE_PROJECT_ROOT, CEOLOIDE_REV
# Arguments:
#   Board ergogen dir (absolute), config file, kb_footprints source dir,
#   layout (nested|flat), destination dir.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::assemble() {
  local -r repo_ergogen="$1" config="$2" kb_src="$3" layout="$4" dest="$5"
  local -r pin="${MISE_PROJECT_ROOT}/.cache/ceoloide-${CEOLOIDE_REV}"
  if [[ ! -d "${pin}" ]]; then
    kb::err "missing ${pin}; run mise run fetch"
    return 2
  fi
  mkdir -p "${dest}/footprints/ceoloide"
  tar -C "${repo_ergogen}" \
    --exclude=./footprints/kb_footprints --exclude=./footprints/ceoloide \
    --exclude=./node_modules --exclude=./output --exclude=./out \
    --exclude=.git -cf - . | tar -C "${dest}" -xf - || return 2
  cp "${config}" "${dest}/config.yaml" || return 2
  tar -C "${pin}" --exclude=.git -cf - . |
    tar -C "${dest}/footprints/ceoloide" -xf - || return 2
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
# Globals:
#   ERGOGEN_SPEC
# Arguments:
#   Project dir, absolute output dir.
# Returns:
#   0 on success, 2 if Ergogen fails or writes no PCB.
#######################################
kb::run_ergogen() {
  local -r dest="$1" out="$2"
  local -r log="${dest}/ergogen.log"
  local -a cmd=(npx --yes "${ERGOGEN_SPEC}" . -o "${out}" --clean)
  if ! (cd "${dest}" && "${cmd[@]}") >"${log}" 2>&1; then
    local line last=""
    while IFS= read -r line; do
      [[ -n "${line}" ]] && last="${line}"
      if [[ "${line}" == *Error* ]]; then
        last="${line}"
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
# Globals:
#   KB_ROOT
# Arguments:
#   Ergogen dir relative to KB_ROOT, config name, kb_footprints source dir,
#   config ref ("" = working tree), output dir for the PCBs.
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::build() {
  local -r repo="$1" config="$2" kb_src="$3" ref="$4" out="$5"
  local work rc=0
  work="$(mktemp -d)" || return 2
  kb::build_in "${work}" "${repo}" "${config}" "${kb_src}" "${ref}" \
    "${out}" || rc=$?
  rm -rf "${work}"
  return "${rc}"
}

#######################################
# Body of kb::build, split out so the caller can always remove the work dir.
# Arguments:
#   Same as kb::build, preceded by the work dir.
#######################################
kb::build_in() {
  local -r work="$1" repo="$2" config="$3" kb_src="$4" ref="$5" out="$6"
  local layout
  kb::config_text "${repo}" "${config}" "${ref}" "${work}/config.in" || return 2
  layout="$(kb::detect_layout "${work}/config.in" "${kb_src}")" || return 2
  kb::assemble "${KB_ROOT}/${repo}" "${work}/config.in" "${kb_src}" \
    "${layout}" "${work}/proj" || return 2
  kb::run_ergogen "${work}/proj" "${work}/out" || return 2
  rm -rf "${out}"
  mkdir -p "$(dirname "${out}")"
  mv "${work}/out/pcbs" "${out}"
}

#######################################
# Run KiCad DRC on one PCB.
# Arguments:
#   PCB file, JSON report file.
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
# Returns:
#   0 on success, 2 on failure or when there is no PCB.
#######################################
kb::drc_dir() {
  local -r pcb_dir="$1" report_dir="$2"
  local pcb
  local -a pcbs=("${pcb_dir}"/*.kicad_pcb)
  if [[ ! -e "${pcbs[0]}" ]]; then
    kb::err "no .kicad_pcb in ${pcb_dir}"
    return 2
  fi
  mkdir -p "${report_dir}"
  for pcb in "${pcbs[@]}"; do
    kb::run_drc "${pcb}" "${report_dir}/$(basename "${pcb}" .kicad_pcb).json" ||
      return 2
  done
}

#######################################
# Fetch the pinned ceoloide footprints into a directory.
# Arguments:
#   Git URL, full commit SHA, destination dir (must exist and be empty).
# Returns:
#   0 on success, 2 on failure.
#######################################
kb::fetch_pin() {
  local -r url="$1" rev="$2" dest="$3"
  local head
  git -C "${dest}" init -q || return 2
  git -C "${dest}" fetch -q --depth 1 "${url}" "${rev}" || return 2
  git -C "${dest}" checkout -q FETCH_HEAD || return 2
  head="$(git -C "${dest}" rev-parse HEAD)" || return 2
  if [[ "${head}" != "${rev}" ]]; then
    kb::err "fetched ${head}, expected ${rev}"
    return 2
  fi
}
