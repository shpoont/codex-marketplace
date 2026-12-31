"""Run as a directory with python -IB comparison --help."""
import sys

if sys.version_info < (3, 11):
    sys.exit('Use the checked project Python 3.14 interpreter with -IB. This Python lacks tomllib.')

from campaign import main

if sys.argv[1:2] == ['_manifest']:
    from pathlib import Path
    from workspace import manifest
    from records import write
    _, _, root, target, readonly = sys.argv
    write(Path(target), manifest(Path(root), bool(int(readonly))), new=True)
else:
    sys.exit(main())
