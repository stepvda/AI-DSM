#!/bin/zsh
# Rebuild the isolated clone of the local Edge profile.
# Copies only the state needed to carry authenticated sessions; the live
# profile at ~/Library/Application Support/Microsoft Edge is never written to
# and stays usable while Edge is open.
set -e

SRC="$HOME/Library/Application Support/Microsoft Edge"
DST="/var/folders/dj/pq8btnnx2sv0bckzvrzzn54m0000gn/T/kilo/edge-clone-aidsm"

if pgrep -f "Microsoft Edge.*--user-data-dir=$DST" >/dev/null 2>&1; then
  echo "clone is in use by a running Edge instance; quit it first" >&2
  exit 1
fi

rm -rf "$DST"
mkdir -p "$DST/Default"

cp "$SRC/Local State" "$DST/Local State"

for f in Cookies Cookies-wal Cookies-shm Preferences "Secure Preferences" \
         "Login Data" "Login Data-journal" "Web Data" "Web Data-journal" \
         History Favicons "Affiliation Database"; do
  [[ -e "$SRC/Default/$f" ]] && cp "$SRC/Default/$f" "$DST/Default/$f"
done

for d in Network "Local Storage" "Session Storage" IndexedDB \
         "Local Extension Settings" "Sync Data" "Sync Extension Settings"; do
  [[ -d "$SRC/Default/$d" ]] && cp -R "$SRC/Default/$d" "$DST/Default/$d"
done

# A stale lock would make Edge think the clone is already open.
rm -f "$DST/SingletonLock" "$DST/SingletonSocket" "$DST/SingletonCookie"
rm -f "$DST/Default/SingletonLock" "$DST/Default/SingletonSocket" \
      "$DST/Default/SingletonCookie"

echo "clone rebuilt at $DST"
du -sh "$DST"
