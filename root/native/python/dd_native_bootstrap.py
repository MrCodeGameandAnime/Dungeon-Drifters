"""Install only the portability adapters used by the packaged DD runtime."""

import collections
import re
import sys

from app.readonly_mapping import _ReadonlyMapping
from collections_abc_compat import install as install_collections
from re_compat import install as install_re
from dd_native_json import install as install_json
from dd_native_re import DigestRe

sys.modules["re"] = DigestRe(install_re(re))
install_json()
install_collections(collections, _ReadonlyMapping)
