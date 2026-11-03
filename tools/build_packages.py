"""Build both local wheels using the installed setuptools, without network."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
mkdir=os.mkdir
def inherited(path,mode=0o777,*,dir_fd=None):return mkdir(path,0o777,dir_fd=dir_fd)

if __name__=='__main__':
    from setuptools.build_meta import build_wheel
    dist=ROOT/'dist';dist.mkdir(exist_ok=True)
    with patch('os.mkdir',inherited):
        # Each project gets a separate backend process so package discovery/config
        # state from the core build cannot leak into the plugin build.
        if '--echo' in sys.argv:
            os.chdir(ROOT/'plugins/echo')
            print(build_wheel(str(dist)))
        else:
            os.chdir(ROOT);print(build_wheel(str(dist)))
            import subprocess
            subprocess.run([sys.executable,'-B',str(ROOT/'tools/build_packages.py'),'--echo'],check=True)

