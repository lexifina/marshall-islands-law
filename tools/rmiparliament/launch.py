"""Start a script detached with no console window. Usage: launch.py <logfile> <script> [args...]"""
import subprocess, sys
CREATE_NO_WINDOW = 0x08000000
DETACHED = 0x00000008
NEWGROUP = 0x00000200
log = open(sys.argv[1], 'ab')
p = subprocess.Popen([sys.executable, '-I'] + sys.argv[2:], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     creationflags=CREATE_NO_WINDOW | DETACHED | NEWGROUP, close_fds=True)
print(p.pid)
