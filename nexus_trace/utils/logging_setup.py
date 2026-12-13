import logging
import sys
from logging.handlers import RotatingFileHandler

from .. import paths


def setup_logging(verbose=False, to_console=False):
    root = logging.getLogger()
    if getattr(root, "_nexus_configured", False):
        return
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    try:
        fh = RotatingFileHandler(paths.log_path(), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt); root.addHandler(fh)
    except OSError:
        pass
    if to_console:
        ch = logging.StreamHandler(sys.stderr); ch.setFormatter(fmt); root.addHandler(ch)
    root._nexus_configured = True
