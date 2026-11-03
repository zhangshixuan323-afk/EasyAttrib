"""Run offline tests; inherit Windows ACLs for temporary directories."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'plugins/echo/src'),str(ROOT/'.tools')]
mkdir=os.mkdir
def inherited_mkdir(path,mode=0o777,*,dir_fd=None):
    return mkdir(path,0o777,dir_fd=dir_fd)

if __name__=='__main__':
    with patch('os.mkdir',inherited_mkdir):
        with tempfile.TemporaryDirectory(prefix='easyattrib-tests-',dir=ROOT) as folder:
            with patch.object(tempfile,'tempdir',folder),patch('socket.socket.connect',side_effect=AssertionError('Tests cannot use network')):
                result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(ROOT/'tests')))
    sys.exit(not result.wasSuccessful())

