# large_files

Files over 90 MB are kept out of git (see `.gitignore`) and stored here as
multi-part zip archives, 50 MiB per part, so that every part stays under
GitHub's 100 MB file limit.

## Contents

| Archive | Restores | Size | SHA-256 of restored file |
| --- | --- | --- | --- |
| `Emergent_Misalignment_and_AI_Psychology_v2.{z01,z02,zip}` | `Emergent_Misalignment_and_AI_Psychology_v2.mp4` | 105,823,014 bytes | `cc58e38dd41c906ca6940422a794bd0256f58ec573f983f45533edac6090688d` |

Stored uncompressed (`zip -0`): the payload is already-compressed video, so
deflating it buys nothing and only costs time.

## Restoring

All parts (`.z01`, `.z02`, `.zip`) must sit in the same directory. Extract with
7-Zip, which handles multi-volume zips correctly:

```sh
7zz x large_files/Emergent_Misalignment_and_AI_Psychology_v2.zip
shasum -a 256 Emergent_Misalignment_and_AI_Psychology_v2.mp4   # compare to table above
```

Most GUI tools (Keka, The Unarchiver, WinRAR, Windows Explorer) also read these
directly — point them at the final `.zip`, not at a `.z01`.

**Do not** use `zip -s 0 archive.zip --out joined.zip` on macOS to reassemble.
Apple's Info-ZIP 3.0 build produces a joined file that fails its own CRC check
even when the parts are intact; 7-Zip verifies the same parts as valid and
extracts them byte-identically to the original.

## Regenerating

```sh
zip -s 50m -0 large_files/<name>.zip <file>
```
