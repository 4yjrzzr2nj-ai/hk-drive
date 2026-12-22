import sys; sys.path.insert(0, 'bake')
from common import *
import traceback, importlib
os.makedirs(OUT, exist_ok=True)
for step in sys.argv[1:]:
    log('=== step', step)
    try: importlib.import_module('step_' + step).run()
    except Exception: traceback.print_exc()
log('done')
