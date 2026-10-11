#!/bin/bash
# gitmine.sh <owner/repo> — pull author emails out of public commit history
r="$1"
slug=$(echo "$r" | tr '/' '_')
out="git/${slug}.txt"
[ -s "$out" ] && exit 0
d=$(mktemp -d /tmp/gm.XXXXXX)
if git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=60 clone --bare --filter=blob:none --quiet \
     "https://github.com/${r}.git" "$d/r" 2>/dev/null; then
  ( cd "$d/r" && git log --all --format='%ae|%an' 2>/dev/null ) | sort -u | sed "s|\$|\|${r}|" > "$out"
fi
rm -rf "$d"
