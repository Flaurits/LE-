#!/usr/bin/env bash
# Installerer plugins fra plugins.txt i Claude Code (Mac/Linux). Kan køres igen.
set -u
cd "$(dirname "$0")" || exit 1
command -v claude >/dev/null || { echo "Claude Code (claude) blev ikke fundet. Installer det først."; exit 1; }
command -v git >/dev/null || { echo "Git blev ikke fundet. Installer det først."; exit 1; }

failed=()
added=" "
while read -r status plugin repo <&3; do
  case "$status" in on|off) ;; *) continue ;; esac
  echo "==> $plugin ($status)"
  if [[ "$added" != *" $repo "* ]]; then
    claude plugin marketplace add "$repo" </dev/null
    added+="$repo "
  fi
  if ! claude plugin install "$plugin" --scope user </dev/null; then
    failed+=("$plugin")
  elif [ "$status" = off ]; then
    claude plugin disable "$plugin" --scope user </dev/null || failed+=("$plugin (kunne ikke slås fra)")
  fi
done 3< <(tr -d '\r' < plugins.txt)

echo
for tool in node uv bun; do
  command -v "$tool" >/dev/null || echo "Mangler: $tool (se README.md for hvilke plugins der bruger det)"
done
if [ "${#failed[@]}" -gt 0 ]; then
  echo "Fejlede:"; printf '  %s\n' "${failed[@]}"; exit 1
fi
echo "Færdig. Genstart Claude Code."
