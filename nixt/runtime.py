# This file is placed in the Public Domain.


"runtime"


import inspect
import os
import sys
import time
import tracemalloc


from argparse import SUPPRESS, ArgumentParser, RawTextHelpFormatter


from .defines import Boot, Client, Command, Commands, Disk, JSON, Log, Main, MD5
from .defines import Methods, Mods, Paths, Utils, Watcher, Workdir


logger = Log(__name__)


class Arguments:

    "comamnd line arguments"

    @classmethod
    def getargs(cls):
        "parse commandline arguments."
        Main.name = Main.name or Methods.pkgname(Main)
        theparser = cls.getparser()
        group = theparser.add_mutually_exclusive_group()
        group.add_argument("-c", "--console", action="store_true", help="start a console.")
        group.add_argument("-d", "--daemon", action="store_true", help="run as background daemon.")
        group.add_argument("-s", "--service", action="store_true", help="run as service.")
        parser = theparser.add_argument_group()
        parser.add_argument("-a", "--all", action="store_true", help="load all modules.")
        parser.add_argument("-l", "--level", default="info", help='set loglevel.', metavar="level")
        parser.add_argument("-n", "--nrcpu", default=3, help='number of cores to use.')
        parser.add_argument("-v", "--verbose", action='store_true', help='enable verbose.')
        parser.add_argument("-w", "--wait", action='store_true', help='wait for services to start.')
        optionparser = theparser.add_argument_group()
        optionparser.add_argument("-m", "--mods", default="", help='modules to load.', metavar="m1,m2")
        optionparser.add_argument("-p", "--path", default='', help='path to modules directory.', metavar="path")
        optparser = theparser.add_argument_group()
        optparser.add_argument("--admin", action="store_true", help="enable admin mode.")
        optparser.add_argument("--channel", default="", help=SUPPRESS)
        optparser.add_argument("--debug", action='store_true', help=SUPPRESS)
        optparser.add_argument("--nochdir", action="store_true", help=SUPPRESS)
        optparser.add_argument("--scanner", action="store_true", help=SUPPRESS)
        optparser.add_argument("--wdr", default="", help="set modules directory.")
        args, arguments = theparser.parse_known_args()
        Methods.update(Main, vars(args))
        Main.otxt = " ".join(arguments)
        if Main.debug:
            Main.level = "debug"
            tracemalloc.start()

    @classmethod
    def getparser(cls):
        "create parser."
        return ArgumentParser(
            prog=Main.name,
            description=f'{Main.name.upper()}',
            epilog='use "%(prog)s cmd" for a list of commands.',
            formatter_class=RawTextHelpFormatter,
            usage="%(prog)s [options] [cmd] [key=val] [key==val] [key-=val] [arguments]"
        )


class Cmd:

    "basic commands"

    @staticmethod
    def cmd(msg):
        "show commands."
        check = len(Commands.cmds) > len(Commands.names)
        msg.reply(",".join(sorted((check and Commands.cmds) or Commands.names)))

    @staticmethod
    def ver(msg):
        "show verson."
        msg.reply(f"{Main.name.upper()} {MD5.coremd5}")

    @staticmethod
    def srv(msg):
        "generate systemd service file."
        import getpass
        name = getpass.getuser()
        msg.reply(SYSTEMD % (
            Main.name.upper(),
            name,
            name,
            name,
            Main.name
        ))

    @staticmethod
    def tbl(msg):
        "create table."
        core = {}
        md5s = {}
        Commands.names = {}
        if Main.mods:
            for name in Utils.spl(Main.mods):
                module = Mods.get(name, True)
                if not module:
                    continue
                if not module.__file__:
                    continue
                md5s[name] = MD5.md5(module.__file__)
                for cmd in Commands.scan(module):
                    if cmd == "tbl":
                        continue
                    Commands.names[Methods.getname(cmd)] = cmd.__module__.split(".")[-1]
        corepath = Paths.d(str(inspect.getsourcefile(Mods)))
        MD5.createmd5(corepath, core)
        msg.reply("# This file is placed in the Public Domain.")
        msg.reply("\n")
        msg.reply('"tables"')
        msg.reply("\n")
        msg.reply(f"CORE = {JSON.dumps(core, indent=4, sort_keys=True)}")
        msg.reply("\n")
        msg.reply(f"MODULES = {JSON.dumps(md5s, indent=4, sort_keys=True)}")
        msg.reply("\n")
        msg.reply(f"NAMES = {JSON.dumps(Commands.names, indent=4, sort_keys=True)}")
        msg.reply("\n")
        msg.reply("def __dir__():")
        msg.reply("    return (")
        msg.reply("        'CORE',")
        msg.reply("        'MODULES',")
        msg.reply("        'NAMES'")
        msg.reply("    )")


class Daemon:

    "detach from console"

    @classmethod
    def daemon(cls):
        "run in the background."
        pid = os.fork()
        if pid != 0:
            os._exit(0)
        os.setsid()
        pid2 = os.fork()
        if pid2 != 0:
            os._exit(0)
        if not Main.verbose:
            cls.null(sys.stdin)
            cls.null(sys.stdout)
            cls.null(sys.stderr)
        os.umask(0o077)
        if not Main.nochdir:
            os.chdir("/")
        os.nice(10)

    @classmethod
    def null(cls, iostream):
        "route to /dev/null."
        with open('/dev/null', encoding="utf-8") as sis:
            os.dup2(sis.fileno(), iostream.fileno())

    @classmethod
    def pid(cls):
        "return pid path."
        return Workdir.pid(Main.name)

    @classmethod
    def privileges(cls):
        "drop privileges."
        import getpass
        import pwd
        pwnam2 = pwd.getpwnam(getpass.getuser())
        os.setgid(pwnam2.pw_gid)
        os.setuid(pwnam2.pw_uid)


class Kernel(Boot, Daemon):

    "init/shutdown"

    @classmethod
    def banner(cls, force=True):
        "hello."
        if not force and not Main.verbose:
            return
        tmr = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        print(f"{Main.name.upper()} {MD5.coremd5} {tmr} {Main.level.upper() or 'INFO'} #{Main.nrcpu} {Methods.uppers(Main)}")
        sys.stdout.flush()

    @classmethod
    def boot(cls, **kwargs):
        "start the kernel."
        if Main.readline:
            import readline
            readline.redisplay()
        cls.configure()
        if Main.verbose:
            cls.banner()
        if Main.all:
            Main.mods = ",".join(Mods.list())
        cls.table()
        Commands.table()
        Mods.table()
        if Main.scanner:
            Commands.scanner()
        Commands.add(Cmd.cmd)
        if Main.admin:
            Commands.add(Cmd.srv, Cmd.tbl)
        Watcher.add("config/main", Disk.update)
        Watcher.start()
        if Main.debug:
            logger.debug("debug enabled")

    @classmethod
    def command(cls, text):
        "run text as a command."
        for txt in Commands.cmd(text):
            print(txt)

    @classmethod
    def create(cls, clz, **kwargs):
        "create a class and call start."
        obj = clz()
        if kwargs:
            Methods.update(obj, kwargs)
        obj.start()
        return obj

    @classmethod
    def wrap(cls, func, *args, dofinal=None):
        "restore console."
        import termios
        try:
            old = termios.tcgetattr(sys.stdin.fileno())
        except termios.error:
            old = None
        try:
            cls.wrapped(func, *args)
        except (KeyboardInterrupt, EOFError):
            pass
        if old and old[0]:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old)
        if dofinal:
            dofinal()


class Console(Client):

    "prompt"

    def __init__(self):
        super().__init__()
        self.register("command", Commands.command)
        self.silent = True

    def handle(self, msg):
        "wait for result."
        super().handle(msg)
        msg.wait()

    def poll(self):
        "return msg."
        msg = Command()
        msg.text = input("> ")
        self.put(msg)
        return msg

    def raw(self, text):
        "write to console."
        print(text.encode('utf-8', 'replace').decode("utf-8"))
        sys.stdout.flush()


class Scripts:

    "actual runtime"

    @staticmethod
    def background():
        "background script."
        Main.all = True
        Kernel.boot()
        Kernel.daemon()
        Kernel.privileges()
        Kernel.pid()
        Kernel.init()
        Kernel.forever()

    @staticmethod
    def console():
        "console script."
        Main.readline = True
        Kernel.boot()
        Kernel.init()
        Kernel.create(Console)
        Kernel.forever()

    @staticmethod
    def control():
        "cli script."
        Kernel.boot()
        Kernel.command(Main.otxt)

    @staticmethod
    def service():
        "service script."
        Main.all = True
        Kernel.boot()
        Kernel.privileges()
        Kernel.pid()
        Kernel.banner()
        Kernel.init()
        Kernel.forever()


def dispatch():
    "dispatch to runtime."
    Arguments.getargs()
    if Main.console:
        Scripts.console()
    elif Main.service:
        Scripts.service()
    elif Main.daemon:
        Scripts.background()
    else:
        Scripts.control()


def main():
    "run hook."
    Kernel.wrap(dispatch)
    if Main.debug:
        snapshot = tracemalloc.take_snapshot()
        top_stats = snapshot.statistics('lineno')
        for stat in top_stats[:10]:
            logger.debug(stat)


SYSTEMD = """[Unit]
Description=%s
After=multi-user.target

[Service]
Type=simple
User=%s
Group=%s
ExecStart=/home/%s/.local/bin/%s -s

[Install]
WantedBy=multi-user.target"""


# if __name__ == "__main__":
#     main()
