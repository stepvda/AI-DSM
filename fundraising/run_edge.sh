#!/bin/zsh
# Launch Edge on the cloned profile with a CDP endpoint.
#
# Two things matter here:
#   * Playwright must NOT be the one launching, because its launcher forces
#     --use-mock-keychain on macOS, which makes the real cookie key unreachable
#     and silently empties the signed-in session.
#   * Occlusion throttling must be off. Edge sits behind other windows while
#     this runs, and the default heuristics slow keyboard input in a background
#     renderer by an order of magnitude.
set -e

CLONE="/var/folders/dj/pq8btnnx2sv0bckzvrzzn54m0000gn/T/kilo/edge-clone-aidsm"
exec "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" \
  --user-data-dir="$CLONE" \
  --remote-debugging-port=9222 \
  --remote-allow-origins='*' \
  --no-first-run \
  --no-default-browser-check \
  --profile-directory=Default \
  --disable-features=CalculateNativeWinOcclusion,msEdgeWelcomePage,msEdgeSidebarV2 \
  --disable-backgrounding-occluded-windows \
  --disable-renderer-backgrounding \
  --disable-background-timer-throttling \
  --window-size=1440,1000 \
  --window-position=40,40
