#!/usr/bin/env python3
"""The Mac's job runner (#61): runs the Blender, Rhubarb and ffprobe jobs a sandbox writes into harness/blender-jobs/
of this repo folder (which the sandbox shares live), one at a time and in order, and writes each one's result beside it,
so nobody has to carry runs between the sandbox and the Mac. scripts/blender-runner/install.sh copies this file out of
the repo and has launchd keep it running; README.md beside it says what a job may do and why.
    python3 -I -B runner.py [--repo <the repo folder>] [--once | --check <folder>]
--repo is the folder the queue is in (install.sh gives it; else the folder this file is in, two up). --once runs what
is in the inbox, then exits (the tests); without it, it looks for a new job every second, for ever. --check says
whether a folder of the repo is the last commit's (install.sh, for scripts/blender-runner/), exit 0 or 1.

The sandbox can write anything in the repo folder, ignored files included, so nothing there may choose what runs:
  - the programs come from the runner's own environment, which install.sh fixed in the plist (BLENDER_BIN, RHUBARB_BIN,
    HARNESS_FFPROBE, PATH, HH_RUNNER_ASSETS); .env.local is never read here. A program, git and this Python must be
    outside the repo and the assets (with every link followed), and a program's file must carry its tool's name; an
    HH_RUNNER_ASSETS of / (or one that holds the home folder) is left out;
  - every file of the queue is opened through its folder, never through a link: new files are created exclusively
    (under a random name, then moved in), files are read only when they are regular files, and the queue's folders
    must be real folders (when they are not, it says so in its own log and waits);
  - a Blender script must be a .py file inside studio/tools/ (every link followed), and everything under studio/tools/
    must be the last commit's, byte for byte, with nothing else there (a __pycache__'s .pyc files aside: Blender keeps
    its own elsewhere, see blender_run.py), and nothing git is told to skip; git runs with the repo's .git named outright
    (a real folder, with no commondir file, which would send git to another repo), and with every setting off that could
    start a program (GIT_SET, and no fetching). The commit is read once, must be a commit, and is logged; it, its folders
    and its files are each hashed here against their ids, so nothing else in .git can change what they are. The script
    runs through studio/tools/previz/blender_run.py, started with python -I -B, never in its fast lane (its flags and
    build_location.py are refused);
  - ffprobe and Rhubarb take only the flags on their lists below (no output files, no forced formats, no lavfi), and
    ffprobe always gets -protocol_whitelist file and a -format_whitelist of the formats a film uses;
  - every file argument (any value of ffprobe and Rhubarb that is not a flag's word; for Blender, any value with a /, or
    starting with ~ or .) must, with every link followed, land inside the repo or inside HH_RUNNER_ASSETS (studio/assets'
    real place, when it is a link to another disk), and the program gets that real path; a URL or protocol
    (`name:...`) is refused;
  - a job from a git worktree (below) runs only when the worktree is a real folder <repo>/.claude/worktrees/<name>, reached
    through no link, that the repo's own .git knows (.git/worktrees/<name>, a real folder whose gitdir file names that
    place and whose commondir is that .git). The runner reads that record itself, with the worktree's branch, and git is
    only ever pointed at the repo's own .git: the worktree was made in the sandbox, so the paths git wrote are the
    sandbox's, and `git worktree list` here would call it gone. All of the rules above then hold for the worktree in the
    repo's place: studio/tools/ is its own last commit's, and its files stay inside it (or
    HH_RUNNER_ASSETS, when that neither holds the repo nor is inside it), never the main checkout or another worktree;
  - a job file is at most 256 KB, with at most 256 arguments of at most 4096 characters; more than 50 jobs waiting are
    refused from the 51st; done/ keeps the newest 200 jobs. A refusal names the rule, never the value.

The queue, under harness/blender-jobs/: a job is inbox/<id>.json; it moves to running/<id>/job.json while it runs, and
then, whole, to done/<id>/ with result.json, stdout.log and stderr.log. `heartbeat` is written every second (also while
a job runs). Each job adds one JSON line to harness/blender-runner.log: when, its id, tool and script, its arguments
(cut at 200 characters), its exit and seconds, and for a Blender job the commit it ran.

A job: {"id": "[a-z0-9-]{1,64}" (its file's name), "tool": "blender" | "rhubarb" | "ffprobe", "script": (Blender only),
"args": [strings], "timeout_s": 900 (at most 3600)}. From a git worktree the tool is "<tool>@<worktree>" (#120): a runner
from before that knows no such tool and refuses it, so it never runs the job on the main checkout instead; `"worktrees":
true` in the heartbeat says this runner takes them. Its log line also has "worktree", and its Blender runs share the main
checkout's render slots and memory check. Each job runs in the repo folder (or its worktree), in a process group of its own:
past timeout_s the group is stopped (TERM, then KILL 5 s later), and what is left of it when the job ends is killed too
(best effort: a process that starts a group of its own escapes). result.json: {exit, signal, started, finished, seconds,
commit?, refused?, timed_out?, stopped?, error?, stdout_tail, stderr_tail}; the tails are the last 8 KB of each log. A job left in
running/ by a runner that stopped is moved to done/ at the next start, marked "lost". Standard library only, Python 3.9+."""
import collections, fcntl, hashlib, json, os, re, shutil, signal, stat, subprocess, sys, time

ID = re.compile(r'[a-z0-9-]{1,64}')
TOOLS = ('blender', 'rhubarb', 'ffprobe')
TIMEOUT_S, MAX_TIMEOUT_S = 900, 3600
TAIL = 8192
MAX_JOB_BYTES, MAX_ARGS, MAX_ARG_LEN = 256 * 1024, 256, 4096
MAX_WAITING, KEEP_DONE = 50, 200
POLL_S, GRACE_S = 1.0, 5
SCHEME = re.compile(r'[a-z][a-z0-9+.-]*:', re.I)
FAST_FLAGS = ('--project', '--shots-file', '--build', '--facts')   # blender_run.py's fast lane: never a job's choice
FAST_SCRIPTS = ('build_location.py',)
MAC_BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'
SETUP_RHUBARB = os.path.expanduser('~/Library/Application Support/hitchcock-harness/rhubarb/rhubarb')
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK          # never through a link; a FIFO never blocks the open
NEW = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
PATH = 'path'                                               # a flag whose value is a file
LEVEL = re.compile(r'[a-z+]{1,40}')
NUM = re.compile(r'[0-9]{1,6}')
PYC = re.compile(r'\.pyc(\.[0-9]+)?\Z')                       # Python's compiled file, and its name while it is written
# before every git command, over whatever the repo's own config says: no program of its choosing (an fsmonitor, a hook, a
# credential helper, an askpass, ssh, gpg), and no commit-graph file in the place of the commits. install.sh's G() has the same
GIT_SET = ('core.fsmonitor=false', 'core.hooksPath=' + os.devnull, 'core.commitGraph=false', 'log.showSignature=false', 'credential.helper=',
           'core.askPass=', 'core.sshCommand=', 'gpg.program=')
FFPROBE_FLAGS = {f: None for f in ('-hide_banner', '-show_format', '-show_streams', '-show_frames', '-show_packets', '-show_chapters',
                                   '-show_programs', '-show_error', '-count_frames', '-count_packets', '-pretty', '-sexagesimal',
                                   '-unit', '-prefix', '-byte_binary_prefix')}
FFPROBE_FLAGS.update({'-v': LEVEL, '-loglevel': LEVEL, '-i': PATH, '-select_streams': re.compile(r'[a-z0-9:#.]{1,32}'),
                      '-show_entries': re.compile(r'[A-Za-z0-9_=,:]{1,512}'), '-read_intervals': re.compile(r'[0-9%+#.:,-]{1,128}'),
                      '-of': re.compile(r'[a-z]{1,16}(=[A-Za-z0-9_=:,.]{0,128})?'), '-print_format': re.compile(r'[a-z]{1,16}(=[A-Za-z0-9_=:,.]{0,128})?')})
# put before every ffprobe job's own args: local files only, and only the formats a film uses
FFPROBE_FIRST = ['-protocol_whitelist', 'file', '-format_whitelist', 'mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,mp3,aac,flac,ogg,mpegts']
RHUBARB_FLAGS = {f: None for f in ('-q', '--quiet', '--machineReadable', '--version', '--datUsePrestonBlair')}
RHUBARB_FLAGS.update({'-f': re.compile(r'tsv|xml|json|dat'), '--exportFormat': re.compile(r'tsv|xml|json|dat'),
                      '-r': re.compile(r'pocketSphinx|phonetic'), '--recognizer': re.compile(r'pocketSphinx|phonetic'),
                      '--extendedShapes': re.compile(r'[A-Z]{0,8}'), '-d': PATH, '--dialogFile': PATH, '--threads': NUM,
                      '--datFrameRate': NUM, '--consoleLevel': re.compile(r'trace|debug|info|warning|error|fatal')})
REPO = ROOTS = None                                         # set by configure()
WORKTREE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')   # one folder name, never . or .. or a path
WORKTREE_RULE = "a worktree's folder name may have only letters, digits and . _ - (first a letter or digit), at most 64 of them"
WORKTREES = os.path.join('.claude', 'worktrees')            # where a job's worktree may be (Claude Code makes them there)
# the checkout a job runs in: its folder, the git folder with its HEAD and index (a worktree's: its record in the repo's
# .git), the roots its files may be in, its name in a refusal
Checkout = collections.namedtuple('Checkout', 'root git_dir roots what')


class Refused(Exception):
    """a job that may not run, with the rule it broke (never the value)"""


class Broken(Exception):
    """the queue's folders are not real folders of the repo"""


class Stop(BaseException):
    """launchd (or a person) stops the runner: the running job's group is stopped with it"""


def configure(repo):
    """the repo and the roots a file argument may be in; a reason when HH_RUNNER_ASSETS is left out (/, or a folder that
    holds the home folder)"""
    global REPO, ROOTS
    REPO = os.path.realpath(repo)
    ROOTS = (REPO,)
    assets = os.path.realpath(os.environ['HH_RUNNER_ASSETS']) if os.environ.get('HH_RUNNER_ASSETS') else None
    if assets and (assets == os.sep or inside(os.path.realpath(os.path.expanduser('~')), assets)):
        return 'HH_RUNNER_ASSETS %r is / or holds the home folder: left out' % assets
    if assets: ROOTS += (assets,)
    return None


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def inside(path, root):
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def say(text):
    print('%s %s' % (now(), text), file=sys.stderr, flush=True)


# ---- the queue's files, always through their folder's descriptor

class Queue:
    """harness/, harness/blender-jobs/ and its inbox, running and done, each opened as a real folder (made when missing)"""
    def __init__(self):
        self.fds = []
        try:
            repo = self.open(REPO)
            self.harness = self.open('harness', repo)
            self.jobs = self.open('blender-jobs', self.harness)
            self.inbox, self.running, self.done = (self.open(n, self.jobs) for n in ('inbox', 'running', 'done'))
        except BaseException:
            self.close(); raise

    def open(self, name, parent=None):
        if parent is None:
            fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY)
        else:
            try: os.mkdir(name, 0o755, dir_fd=parent)
            except FileExistsError: pass
            except OSError as e: raise Broken('cannot make %r: %s' % (name, e.strerror))
            try: fd = os.open(name, DIR, dir_fd=parent)
            except OSError as e: raise Broken('%r is not a real folder (%s)' % (name, e.strerror))
        self.fds.append(fd)
        return fd

    def close(self):
        for fd in self.fds: os.close(fd)
        self.fds = []

    def __enter__(self): return self
    def __exit__(self, *_): self.close()


def read_file(name, dir_fd, limit=None, tail=False):
    """a regular file's bytes, opened without following a link (None when it is no regular file); `limit`: Refused when
    it is bigger; `tail`: only its last TAIL bytes"""
    try: fd = os.open(name, READ, dir_fd=dir_fd)
    except OSError: return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode): return None
        if limit is not None and st.st_size > limit: raise Refused('the job file is over %d KB' % (limit // 1024))
        if tail: os.lseek(fd, max(0, st.st_size - TAIL), os.SEEK_SET)
        chunks, left = [], TAIL if tail else st.st_size + 1
        while left > 0:
            b = os.read(fd, min(left, 65536))
            if not b: break
            chunks.append(b); left -= len(b)
        return b''.join(chunks)
    finally:
        os.close(fd)


def tail(name, dir_fd):
    b = read_file(name, dir_fd, tail=True)
    return b.decode('utf-8', 'replace') if b else ''


def write_new(name, dir_fd, data):
    """a file written under a random name beside it, then moved in (a link of that name is replaced, never followed)"""
    tmp = '.%s.%s.tmp' % (name, os.urandom(6).hex())
    fd = os.open(tmp, NEW, 0o644, dir_fd=dir_fd)
    try:
        try: os.write(fd, data)
        finally: os.close(fd)
        os.rename(tmp, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException:
        try: os.unlink(tmp, dir_fd=dir_fd)
        except OSError: pass
        raise


def append(name, dir_fd, line):
    """one line added to a regular file (made when missing), never through a link"""
    try: fd = os.open(name, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o644, dir_fd=dir_fd)
    except OSError as e:
        say('cannot write %r: %s' % (name, e.strerror)); return
    try:
        if stat.S_ISREG(os.fstat(fd).st_mode): os.write(fd, line.encode() + b'\n')
    finally:
        os.close(fd)


def is_dir(name, dir_fd):
    try: return stat.S_ISDIR(os.stat(name, dir_fd=dir_fd, follow_symlinks=False).st_mode)
    except OSError: return False


def exists(name, dir_fd):
    try: os.stat(name, dir_fd=dir_fd, follow_symlinks=False); return True
    except OSError: return False


def remove_tree(name, parent_fd):
    fd = os.open(name, DIR, dir_fd=parent_fd)
    try:
        with os.scandir(fd) as it: entries = [(e.name, e.is_dir(follow_symlinks=False)) for e in it]
        for n, d in entries:
            if d: remove_tree(n, fd)
            else: os.unlink(n, dir_fd=fd)
    finally:
        os.close(fd)
    os.rmdir(name, dir_fd=parent_fd)


def prune(q):
    """done/ down to its newest KEEP_DONE jobs"""
    with os.scandir(q.done) as it:
        dirs = [(e.stat(follow_symlinks=False).st_mtime_ns, e.name) for e in it if e.is_dir(follow_symlinks=False)]
    for _, name in sorted(dirs)[:max(0, len(dirs) - KEEP_DONE)]:
        try: remove_tree(name, q.done)
        except OSError as e: say('cannot remove done/%r: %s' % (name, e.strerror))


def beat(q, job_id):
    try: write_new('heartbeat', q.jobs, json.dumps(dict(at=now(), pid=os.getpid(), job=job_id, worktrees=True)).encode())
    except OSError: pass


# ---- what a job may run

def in_roots(path, roots=None):
    return any(inside(path, r) for r in roots or ROOTS)


def main_checkout():
    return Checkout(REPO, os.path.join(REPO, '.git'), ROOTS, 'repo')


def real_folder(path):
    """whether a path under REPO is a folder, with no link anywhere on the way"""
    return os.path.realpath(path) == path and os.path.isdir(path)


def record(git_dir, name):
    """a one-line file of the repo's record of a worktree, read whole (b'' when it is anything else: a link, too long, more
    lines, or with a NUL, where git would stop reading)"""
    try: data = read_file(os.path.join(git_dir, name), None, limit=MAX_ARG_LEN) or b''
    except Refused: return b''
    text = data[:-1] if data.endswith(b'\n') else data
    return b'' if re.search(rb'[\0\r\n]', text) else text


def worktree(name):
    """the git worktree a job names, or Refused. The paths in its .git file and in the repo's record of it are the
    sandbox's, so neither is ever followed: both folders are found by the name, and the record must be for that place."""
    if not WORKTREE.fullmatch(name): raise Refused(WORKTREE_RULE)
    root = os.path.join(REPO, WORKTREES, name)
    git_dir = os.path.join(REPO, '.git', 'worktrees', name)
    if not real_folder(root): raise Refused('no such worktree: it must be a real folder under .claude/worktrees/, with no link on the way')
    if read_file(os.path.join(root, '.git'), None, tail=True) is None: raise Refused("that folder is not a git worktree (its .git is not a plain file)")
    if not real_folder(git_dir): raise Refused("the repo's .git has no such worktree")
    if not record(git_dir, 'gitdir').endswith(os.fsencode(os.path.join(os.sep, WORKTREES, name, '.git'))):
        raise Refused("the repo's .git has that worktree in another place")
    if record(git_dir, 'commondir') != b'../..':   # as git writes it: the .git the record is in
        raise Refused("the repo's .git has that worktree's record wrong (its commondir)")
    shared = tuple(r for r in ROOTS[1:] if not inside(r, REPO) and not inside(REPO, r))   # the assets, when they are a place of their own
    return Checkout(root, git_dir, (root,) + shared, 'worktree')


def tool_of(tool):
    """(the program, the worktree's name or None) of a job's "tool" """
    what, at, name = tool.partition('@') if isinstance(tool, str) else (tool, '', '')
    return what, name if at else None


def outside_program(p):
    """a program's real path when it is an executable file outside the repo and the assets, else None"""
    real = os.path.realpath(p) if p else ''
    return real if real and not in_roots(real) and os.path.isfile(real) and os.access(real, os.X_OK) else None


def program(name):
    """the program a job's tool (or git) runs: from the runner's own environment and PATH, outside the repo; Refused when
    there is none"""
    if name == 'blender': found = os.environ.get('BLENDER_BIN') or MAC_BLENDER
    elif name == 'rhubarb': found = os.environ.get('RHUBARB_BIN') or (SETUP_RHUBARB if os.path.exists(SETUP_RHUBARB) else shutil.which('rhubarb'))
    elif name == 'ffprobe': found = os.environ.get('HARNESS_FFPROBE') or shutil.which('ffprobe')
    else: found = shutil.which(name)
    if not found: raise Refused('no %s on this Mac: see scripts/blender-runner/README.md' % name)
    real = outside_program(found)
    if real and name not in os.path.basename(real).lower(): raise Refused('the %s program is not named %s' % (name, name))
    if not real:
        raise Refused('the %s program is inside the repo or the assets: scripts/blender-runner/install.sh sets it' % name
                      if in_roots(os.path.realpath(found)) else 'no %s on this Mac: see scripts/blender-runner/README.md' % name)
    return real


def file_arg(v, i, co):
    """a file argument: its real path, which must be inside the job's checkout or the assets' real place"""
    if SCHEME.match(v): raise Refused('argument %d is a URL or protocol, not a file' % i)
    real = os.path.realpath(os.path.join(co.root, os.path.expanduser(v)))
    if not in_roots(real, co.roots): raise Refused('argument %d is a path outside the %s' % (i, co.what))
    return real


def flagged(args, flags, co):
    """ffprobe's or Rhubarb's arguments: only the listed flags, each value checked; the rest are files"""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a.startswith('-') and len(a) > 1:
            if a not in flags: raise Refused('argument %d is a flag this tool may not take' % (i + 1))
            out.append(a)
            rule = flags[a]
            if rule is not None:
                if i + 1 >= len(args): raise Refused('argument %d needs a value' % (i + 1))
                i += 1
                if rule is PATH: out.append(file_arg(args[i], i + 1, co))
                elif rule.fullmatch(args[i]): out.append(args[i])
                else: raise Refused('argument %d is not a value its flag takes' % (i + 1))
        else:
            out.append(file_arg(a, i + 1, co))
        i += 1
    return out


def blender_args(args, co):
    """a scene script's arguments: never a fast-lane flag; a value with a / (or starting with ~ or .) is a file"""
    out = []
    for i, a in enumerate(args, 1):
        flag, eq, v = a.partition('=') if a.startswith('-') and '=' in a else ('', '', a)
        if (flag or a) in FAST_FLAGS: raise Refused('argument %d asks for the fast lane, which a job may not choose' % i)
        if not a.startswith('-') or eq:
            if SCHEME.match(v) or v.startswith(('~', '.')) or '/' in v: v = file_arg(v, i, co)
        out.append(flag + eq + v)
    return out if out[:1] == ['--'] else ['--'] + out


def git(co, *args):
    """git's output for a checkout: always the repo's own .git, a real folder named outright, with the checkout's folder and
    index (a worktree's record is never git's folder, so git reads no path in it); no config of the system's or the
    user's, GIT_SET over the repo's, no fetching of a missing object (GIT_NO_LAZY_FETCH, and for a git before 2.45 no
    protocol to fetch with), and no replaced objects or grafts. Refused when it fails"""
    dot_git = os.path.join(REPO, '.git')
    if not stat.S_ISDIR(os.lstat(dot_git).st_mode if os.path.lexists(dot_git) else 0): raise Refused("the repo's .git is not a real folder")
    if os.path.lexists(os.path.join(dot_git, 'commondir')):
        raise Refused("the repo's .git has a commondir file, which only a worktree's record has")
    env = dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), HOME=os.environ.get('HOME', '/'), LC_ALL='C', GIT_OPTIONAL_LOCKS='0',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1',
               GIT_ALLOW_PROTOCOL='', GIT_NO_REPLACE_OBJECTS='1', GIT_GRAFT_FILE=os.devnull, GIT_DIR=dot_git, GIT_COMMON_DIR=dot_git,
               GIT_INDEX_FILE=os.path.join(co.git_dir, 'index'), GIT_WORK_TREE=co.root)
    try:
        r = subprocess.run([program('git')] + [x for s in GIT_SET for x in ('-c', s)] + list(args), cwd=co.root, env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        raise Refused('git could not read the repo')
    if r.returncode: raise Refused('git could not read the repo')
    return r.stdout


def last_commit(co):
    """the id of a checkout's last commit, read once: always a commit's (a tag's commit, never a tree). A worktree's HEAD is
    read here, and its branch looked up in the repo's own .git; with no branch checked out, the commit must be on a
    branch or tag there."""
    commit_of = lambda rev: git(co, 'rev-parse', '--verify', rev + '^{commit}').decode().strip()
    if co.what == 'repo': return commit_of('HEAD')
    head = record(co.git_dir, 'HEAD')
    if head.startswith(b'ref: refs/heads/'): return commit_of(git(co, 'show-ref', '--verify', '--hash', os.fsdecode(head[5:])).decode().strip())
    if not re.fullmatch(rb'[0-9a-f]{40}|[0-9a-f]{64}', head): raise Refused("the repo's .git has that worktree's record wrong (its HEAD)")
    commit = commit_of(head.decode())
    if not git(co, 'for-each-ref', '--count=1', '--contains', commit, 'refs/heads', 'refs/remotes', 'refs/tags'):
        raise Refused("the worktree's last commit is on no branch of the repo")
    return commit


def object_id(kind, data, like):
    """the id git gives an object, in the hash the id `like` is in"""
    return hashlib.new('sha1' if len(like) == 40 else 'sha256', b'%s %d\0' % (kind.encode(), len(data)) + data).hexdigest()


def committed(co, commit, folder):
    """{path: (mode, id)} of the files a commit has under a folder. The commit and each folder on the way are hashed here:
    git itself takes an object file that was rewritten under its old name."""
    def read(kind, oid):
        data = git(co, 'cat-file', kind, oid)
        if object_id(kind, data, oid) != oid: raise Refused("the repo's .git has an object that is not what its id says")
        return data
    def entries(oid):   # a tree's records: b'<mode> <name>\0<the id's bytes>'
        data, n = read('tree', oid), len(oid) // 2
        while data:
            meta, _, data = data.partition(b'\0')
            mode, _, name = meta.partition(b' ')
            yield mode, os.fsdecode(name), data[:n].hex()
            data = data[n:]
    def files(oid, at):
        for mode, name, entry in entries(oid):
            if mode == b'40000': yield from files(entry, os.path.join(at, name))
            else: yield os.path.join(at, name), (mode, entry)
    tree = read('commit', commit).split(b'\n', 1)[0][len(b'tree '):].decode()
    for part in folder.split(os.sep):
        tree = next((entry for mode, name, entry in entries(tree) if mode == b'40000' and name == part), None)
        if tree is None: return {}
    return dict(files(tree, folder))


def unchanged(folder, co):
    """the id of the checkout's last commit; Refused unless every file under the checkout's `folder` is that commit's, byte for
    byte, and nothing else is there (the .pyc files of a __pycache__ aside, which no job's Python reads): no file changed,
    added or missing, and none that git is told to skip (assume-unchanged, skip-worktree). Files are hashed here, so no
    filter of .gitattributes ever runs."""
    commit = last_commit(co)
    head = committed(co, commit, folder)
    if any(f[:1].islower() or f[:1] == b'S' for f in git(co, 'ls-files', '-v', '-z', '--', folder).split(b'\0') if f):
        raise Refused('git is told to skip changes under %s (assume-unchanged or skip-worktree)' % folder)
    seen = set()
    def unreadable(_):
        raise Refused('a folder under %s cannot be read' % folder)
    for d, dirs, files in os.walk(os.path.join(co.root, folder), onerror=unreadable):
        links = [x for x in dirs if os.path.islink(os.path.join(d, x))]
        dirs[:] = [x for x in dirs if x not in links]
        for name in files + links:
            if os.path.basename(d) == '__pycache__' and PYC.search(name): continue
            rel = os.path.relpath(os.path.join(d, name), co.root)
            mode, oid = head.get(rel, (None, None))
            if mode is None: raise Refused('%s has a file that is not in the last commit' % folder)
            path = os.path.join(co.root, rel)
            if mode == b'120000': data = os.fsencode(os.readlink(path)) if os.path.islink(path) else None
            else: data = read_file(path, None)
            if data is None or object_id('blob', data, oid) != oid:
                raise Refused('a file under %s differs from the last commit' % folder)
            seen.add(rel)
    if set(head) - seen: raise Refused('a file of the last commit is missing under %s' % folder)
    return commit


def plan(job, name):
    """(argv, the environment, timeout_s, the folder it runs in, the commit a Blender job runs) for a job, or Refused"""
    if not isinstance(job, dict): raise Refused('a job is a JSON object')
    if not isinstance(job.get('id'), str) or not ID.fullmatch(job['id']): raise Refused('id must be 1 to 64 of a-z, 0-9 and -')
    if job['id'] != name: raise Refused('the id is not the file name')
    tool, tree = tool_of(job.get('tool'))
    if tool not in TOOLS: raise Refused('unknown tool: blender, rhubarb or ffprobe')
    args = job.get('args', [])
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args): raise Refused('args must be a list of strings')
    if len(args) > MAX_ARGS: raise Refused('more than %d args' % MAX_ARGS)
    for i, a in enumerate(args, 1):
        if len(a) > MAX_ARG_LEN: raise Refused('argument %d is over %d characters' % (i, MAX_ARG_LEN))
        if '\0' in a: raise Refused('argument %d has a NUL byte' % i)
        if 'lavfi' in a.lower(): raise Refused('argument %d names lavfi' % i)
    t = job.get('timeout_s', TIMEOUT_S)
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= MAX_TIMEOUT_S:
        raise Refused('timeout_s must be a number of seconds above 0, at most %d' % MAX_TIMEOUT_S)
    co = main_checkout() if tree is None else worktree(tree)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    script = job.get('script')
    if tool != 'blender':
        if script is not None: raise Refused('only a blender job has a script')
        return [program(tool)] + (FFPROBE_FIRST if tool == 'ffprobe' else []) + flagged(args, RHUBARB_FLAGS if tool == 'rhubarb' else FFPROBE_FLAGS, co), env, t, co.root, None
    if not isinstance(script, str) or not script or '\0' in script or len(script) > MAX_ARG_LEN:
        raise Refused('a blender job needs its script (a .py under studio/tools/)')
    tools = os.path.join(co.root, 'studio', 'tools')
    wrapper = os.path.join(tools, 'previz', 'blender_run.py')
    if os.path.realpath(tools) != tools or os.path.realpath(wrapper) != wrapper: raise Refused('studio/tools/ or blender_run.py is a link')
    real = os.path.realpath(os.path.join(co.root, script))
    if not inside(real, tools) or not real.endswith('.py') or not os.path.isfile(real):
        raise Refused('the script must be a .py file inside studio/tools/ (links followed)')
    if os.path.basename(real) in FAST_SCRIPTS: raise Refused('the script runs in the fast lane, which a job may not choose')
    rest = blender_args(args, co)
    commit = unchanged(os.path.join('studio', 'tools'), co)   # the script, blender_run.py and every module they can import from there
    env['BLENDER_BIN'] = program('blender')
    if tree is not None:   # one line of render slots, one memory check and one log for every checkout: the main one's
        line = os.path.join(REPO, 'studio', 'scratch.nosync', 'previz-blender')
        env['BLENDER_RUN_PREFIX'] = env.get('BLENDER_RUN_PREFIX') or os.path.join(line, 'line')
        env['BLENDER_RUN_LOG'] = env.get('BLENDER_RUN_LOG') or os.path.join(line, 'blender-runs.log')
    return [sys.executable, '-I', '-B', wrapper, real] + rest, env, t, co.root, commit


# ---- running a job

def kill_group(pid, sig):
    try: os.killpg(pid, sig)
    except (ProcessLookupError, PermissionError): pass


def stop(p):
    """the job's whole group: TERM, then KILL GRACE_S later; its exit"""
    kill_group(p.pid, signal.SIGTERM)
    try: p.wait(GRACE_S)
    except subprocess.TimeoutExpired:
        kill_group(p.pid, signal.SIGKILL); p.wait()
    return p.returncode


def run(q, argv, env, timeout, cwd, job_fd, job_id):
    """(exit code, timed out): the job in its own process group, its output into the folder's two new logs"""
    out = os.open('stdout.log', NEW, 0o644, dir_fd=job_fd)
    try:
        err = os.open('stderr.log', NEW, 0o644, dir_fd=job_fd)
        try:
            p = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        except OSError as e:
            raise Refused('could not start the program: %s' % e.strerror)
        finally:
            os.close(err)
    finally:
        os.close(out)
    end = time.monotonic() + timeout
    try:
        while True:
            beat(q, job_id)
            try: return p.wait(POLL_S), False
            except subprocess.TimeoutExpired: pass
            if time.monotonic() > end: return stop(p), True
    except BaseException:
        stop(p); raise
    finally:
        kill_group(p.pid, signal.SIGKILL)   # what is left of the job once it is over


def log(q, job, folder_id, result):
    job = job if isinstance(job, dict) else {}
    args = job.get('args') if isinstance(job.get('args'), list) else []
    s = lambda v: v[:200] if isinstance(v, str) else None
    tool, tree = tool_of(job.get('tool'))
    line = dict(at=result['finished'], id=folder_id, tool=tool if tool in TOOLS else None, script=s(job.get('script')),
                args=' '.join(map(str, args[:MAX_ARGS]))[:200], exit=result['exit'], signal=result['signal'], seconds=result['seconds'])
    if tool in TOOLS and tree is not None and WORKTREE.fullmatch(tree): line['worktree'] = tree
    line.update({k: result[k] for k in ('commit', 'refused', 'timed_out', 'lost', 'stopped', 'error') if k in result})
    append('blender-runner.log', q.harness, json.dumps(line))


def finish(q, job_fd, folder_id, job, result):
    """result.json written, the folder moved whole to done/ (where submit.py waits for it), the log line, done/ pruned"""
    result.update(stdout_tail=tail('stdout.log', job_fd), stderr_tail=tail('stderr.log', job_fd))
    write_new('result.json', job_fd, json.dumps(result, indent=1).encode())
    os.rename(folder_id, folder_id, src_dir_fd=q.running, dst_dir_fd=q.done)
    log(q, job, folder_id, result)
    prune(q)


def folder_for(q, name):
    """the folder a job runs and lands in: its id, or, for a file named against the rules or an id already used, a new
    name (the job is refused then)"""
    base = name if ID.fullmatch(name) else 'bad-%s' % (re.sub(r'[^a-z0-9-]+', '-', name.lower()).strip('-')[:40] or 'job')
    folder, n = base, 1
    while exists(folder, q.running) or exists(folder, q.done):
        n += 1; folder = '%s-%d' % (base, n)
    return folder


def read_job(job_fd):
    data = read_file('job.json', job_fd, limit=MAX_JOB_BYTES)
    if data is None: raise Refused('the job is not a regular file')
    try: return json.loads(data.decode('utf-8'))
    except ValueError: raise Refused('not a JSON job')


def process(q, entry, refuse=None):
    name = entry[:-len('.json')]
    folder_id = folder_for(q, name)
    os.mkdir(folder_id, 0o755, dir_fd=q.running)
    job_fd = os.open(folder_id, DIR, dir_fd=q.running)
    try:
        try: os.rename(entry, 'job.json', src_dir_fd=q.inbox, dst_dir_fd=job_fd)
        except OSError:   # taken back by submit.py meanwhile
            os.rmdir(folder_id, dir_fd=q.running); raise
        t0, job = time.monotonic(), None
        result = dict(exit=None, signal=None, started=now())
        try:
            if refuse: raise Refused(refuse)
            job = read_job(job_fd)
            if folder_id != name: raise Refused('this id was already used' if ID.fullmatch(name) else 'the file name is not a job id')
            argv, env, timeout, cwd, commit = plan(job, name)
            if commit: result['commit'] = commit
            rc, timed_out = run(q, argv, env, timeout, cwd, job_fd, folder_id)
            result.update(exit=rc if rc >= 0 else None, signal=-rc if rc < 0 else None)
            if timed_out: result['timed_out'] = True
        except Refused as e:
            result['refused'] = str(e)
        except (Stop, KeyboardInterrupt):
            result['stopped'] = 'the runner was stopped while this job ran'
            raise
        except Exception as e:
            result['error'] = 'the runner failed on this job: %s' % type(e).__name__
        finally:
            result.update(finished=now(), seconds=round(time.monotonic() - t0, 1))
            finish(q, job_fd, folder_id, job, result)
    finally:
        os.close(job_fd)


def recover(q):
    """jobs a stopped runner left in running/ go to done/, marked lost; anything there that is no real folder is left"""
    with os.scandir(q.running) as it: names = sorted(e.name for e in it if e.is_dir(follow_symlinks=False))
    for folder_id in names:
        if exists(folder_id, q.done): continue
        try: job_fd = os.open(folder_id, DIR, dir_fd=q.running)
        except OSError: continue
        try:
            try: job = read_job(job_fd)
            except Refused: job = None
            finish(q, job_fd, folder_id, job, dict(exit=None, signal=None, started=None, finished=now(), seconds=0, lost='the runner stopped while this job ran'))
        except OSError as e:
            say('cannot recover running/%r: %s' % (folder_id, e.strerror))
        finally:
            os.close(job_fd)


def waiting(q):
    """the inbox's jobs, oldest first (written first; then by name); a name starting with . is a file still being written"""
    found = []
    with os.scandir(q.inbox) as it:
        for e in it:
            if e.name.startswith('.') or not e.name.endswith('.json'): continue
            try: found.append((e.stat(follow_symlinks=False).st_mtime_ns, e.name))
            except OSError: pass
    return [n for _, n in sorted(found)]


def take_lock(q):
    """runner.lock, held for the runner's life; False when another runner holds it"""
    fd = os.open('runner.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=q.jobs)
    if not stat.S_ISREG(os.fstat(fd).st_mode): os.close(fd); raise Broken('runner.lock is no regular file')
    try: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd); return None
    return fd


def on_term(*_):
    raise Stop()


def main(argv):
    if any(a in ('-h', '--help') for a in argv): print(__doc__); return 0
    once = '--once' in argv
    left_out = configure(argv[argv.index('--repo') + 1] if '--repo' in argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
    if '--check' in argv:   # install.sh: whether a folder is the last commit's
        try: unchanged(argv[argv.index('--check') + 1], main_checkout())
        except Refused as e: print(e); return 1
        return 0
    if left_out: say(left_out)
    if inside(os.path.realpath(sys.executable), REPO):
        say('refused: this Python is inside the repo (%r); run scripts/blender-runner/install.sh' % sys.executable); return 1
    signal.signal(signal.SIGTERM, on_term)
    lock, said, skip = None, None, set()
    try:
        while True:
            busy = False
            try:
                with Queue() as q:
                    if lock is None:
                        lock = take_lock(q)
                        if lock is None: say('another runner is already running for %r' % REPO); return 1
                        recover(q)
                    beat(q, None)
                    jobs = [n for n in waiting(q) if n not in skip]
                    for n in jobs[MAX_WAITING:]:
                        process(q, n, refuse='more than %d jobs were waiting' % MAX_WAITING)
                    if jobs:
                        busy = True
                        try: process(q, jobs[0])
                        except OSError as e:   # a job file that cannot be moved is not tried again
                            say('cannot take %r: %s' % (jobs[0], e.strerror)); skip.add(jobs[0])
                said = None
            except Exception as e:   # the queue's folders are wrong, or anything else: said once, then waited out
                text = str(e) if isinstance(e, Broken) else '%s: %s' % (type(e).__name__, e)
                if text != said: say('the queue cannot be used: %s' % text); said = text
                if once: return 1
            if not busy:
                if once: return 0
                time.sleep(POLL_S)
    except (Stop, KeyboardInterrupt):
        return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
