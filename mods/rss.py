# This file is placed in the Public Domain.


"rich site syndicate"


import gc
import html
import http
import logging.handlers
import os
import pathlib
import random
import re
import time
import urllib.parse


from urllib.error   import HTTPError, URLError
from urllib.parse   import unquote, urlparse, urlunparse
from urllib.request import Request, urlopen


from http.client import RemoteDisconnected
from ssl         import SSLError
from threading   import RLock


from nixt.defines import Cfg, Data, Dicts, Disk, Fleet, Format, JSON, JSONL
from nixt.defines import Locater, Log, Logging, MD5, Main, Methods
from nixt.defines import Paths, Repeater, State, Utils, Watcher
from nixt.defines import Workdir, Worker, Workers
from nixt.utility import Event


logger = Log(__name__)


def init():
    "initialize rss module."
    nrs = Locater.count("rss")
    txt = f"{nrs} feeds"
    if nrs == 1:
        txt = txt[:-1]
    logger.info(txt)
    Watcher.add("config/rss", Config)
    Run.start()


def shutdown():
    "shutdown rss module."
    Run.stop()


class Config(Cfg):

    "configuration"

    nrcpu = 1
    sleep = 60
    save = False


class Error(Data):

    "error and it's type"


class Feed(Data):

    "feed data"


class Index(State):

    "rss state"

    index = 0


class Modified(State, Data):

    "modification times"


class Rss(Data):

    "feed meta data"

    def __init__(self, *args, **kwargs):
        Data.__init__(self, *args, **kwargs)
        self.__deleted__ = False
        self._seen = []
        self.display_list = "title,link,author"
        self.error = ""
        self.feed = ""
        self.insertid = ""
        self.name = ""
        self.rss  = ""
        self.size = 0
        self.skip = False
        self.status = 600


class Locks:

    "locking"

    importlock = RLock()


class Run:

    "runtime"

    path = ""
    file = None
    lock = RLock()
    index = Index()
    indexed = 0
    running = Event()
    runs = 0

    @classmethod
    def callback(cls, path):
        "monitor log file."
        if cls.file is None:
            return
        with cls.lock:
            cls.file.seek(cls.index.index, 0)
            while True:
                line = cls.file.readline()
                if not line:
                    break
                feed = Feed()
                Methods.update(feed, JSONL.loads(line.strip()))
                txt = cls.display(vars(feed))
                if not Util.has(txt, feed):
                    Fleet.announce(txt)
            cls.index.index = cls.file.tell()

    @classmethod
    def clear(cls):
        "retry all failed feeds."
        skipped = [(fnm, fed) for fnm, fed in Locater.find("rss") if fed.get("skip", False)]
        if not skipped:
            return
        counter = 0
        for _x in range(10):
            fnm, fed = random.choice(skipped)
            logger.debug("clear %s", fed.get("rss"))
            fed["error"] = ""
            fed["skip"] = False
            Disk.write(fed, fnm)
            counter += 1
        return counter

    @classmethod
    def display(cls, dct):
        "display feed."
        displaylist = ""
        if Dicts.exists(dct, 'name'):
            result = f"[{dct['name']}] "
        else:
            result = ""
        try:
            displaylist = dct.get("display_list", "title,link")
        except AttributeError:
            displaylist = "title,link,author"
        for key in displaylist.split(","):
            if not key:
                continue
            data = dct.get(key, None)
            if not data:
                continue
            stripped = Fetching.striphtml(data.replace("\n", " ").rstrip())
            result += Fetching.unescape(stripped)
            result += " - "
        return result[:-2].rstrip()

    @classmethod
    def garbage(cls):
        "see if there is garbage left."
        result = ""
        for obj in gc.garbage:
            result += str(obj) + ","
        logger.debug("throw %s", result or "none")
        return result

    @classmethod
    def run(cls, silent=False):
        "do a fetch run of all feeds."
        if Workers.busy():
            logger.debug("next!")
            return 0
        noreach = gc.collect(0)
        logger.debug("reach %s", noreach)
        cls.runs += 1
        nrs = 0
        logger.debug("start %s", time.ctime())
        with cls.lock:
            for fnm, fed in Locater.find("rss"):
                if fed.get("skip", False):
                    continue
                Workers.put(Fetcher, fnm, fed, silent)
                nrs += 1
        return nrs

    @classmethod
    def start(cls, once=False):
        "initialise module."
        path = Workdir.cfgdir("rss")
        if Paths.e(path):
            Methods.update(Config, Disk.read(path))
        if Config.save:
            cls.path = Paths.j(Workdir.logdir("rss"), 'rss.log')
            Disk.cdir(cls.path)
            pathlib.Path(cls.path).touch()
            with open(cls.path, "a+", encoding="utf-8") as file:
                cls.file = file
            Util.enable(cls.path)
            Watcher.add(cls.path, cls.callback)
            Watcher.start(name="Watcher")
        cls.index.load()
        Fetching.modified.load()
        if not once:
            Repeater.add(60, Workers.clean)
            Repeater.add(Config.sleep+30, Fetching.modified.dump)
            Repeater.add(Config.sleep, cls.run)
            Repeater.add(120, cls.clear)
            Repeater.add(Config.sleep+40, cls.garbage)
            Repeater.start()
            cls.running.set()

    @classmethod
    def stop(cls):
        "shutdown."
        cls.running.clear()

    @classmethod
    def sync(cls):
        "sync state to disk."
        if cls.indexed > cls.index.index:
            cls.index.index = cls.indexed
            cls.index.dump()


class Fetcher(Worker):

    "teh fetcher"

    def fetch(self, fnm, feed):
        "fetch a feed."
        if not feed.get("rss") or not feed.get("rss", "").startswith("http"):
            return
        try:
            return Fetching.geturl(feed.get("rss"))
        except (
            ConnectionResetError,
            RemoteDisconnected,
            TimeoutError,
            SSLError,
            HTTPError,
            URLError
        ) as ex:
            error = Error()
            Methods.update(error, Methods.skip(ex))
            if error.code == 304:
                logger.debug("skips %s %s", feed["rss"], error.code)
                return
            feed["status"] = error.code or error.errno or error.status
            feed["error"] = str(error.msg or error.reason or "")
            if Util.doskip(error):
                feed["skip"] = True
                Disk.write(feed, fnm)
            logger.debug(
                "error %s %s %s %s",
                feed.get("rss"),
                feed.get("status"),
                feed.get("error"),
                (feed.get("skip") and "SKIP") or ""
            )

    def getfeed(self, fnm, feed):
        "fetch a feed."
        return RSS.parse(self.fetch(fnm, feed) or "",
                         (feed.get("rss", "").endswith("atom") and "entry") or "item",
                         feed.get("display_list", "title,link")
                        ) or []

    def run(self, *args, **kwargs):
        "poll all feeds."
        fnm, feed, silent = args
        counter = 0
        gotcha = 0
        for dct in self.getfeed(fnm, feed):
            if not dct:
                continue
            if Dicts.isempty(dct):
                continue
            dct.update(feed)
            counter += 1
            if Config.save:
                Util.log(JSON.dumps(dct))
            if silent:
                continue
            txt = Run.display(dct)
            if not Util.has(txt, feed):
                Fleet.announce(txt)
                gotcha += 1
        if gotcha:
            logger.debug("fleet %s %s", feed.get("rss"), gotcha)
            feed["_seen"] = feed["_seen"][:counter]
            Disk.write(feed, fnm)
        return counter


class Fetching:

    "fetch urls"

    modified = Modified()

    @classmethod
    def cdata(cls, line):
        "scrape CDATA block."
        if "CDATA" in line:
            lne = line.replace("![CDATA[", "")
            lne = lne.replace("]]", "")
            lne = lne[1:-1]
            return lne
        return line

    @classmethod
    def geturl(cls, uri):
        "fetch an url."
        url = parse(url)
        rurl = url.netloc + "/" + url.path
        headers = {}
        headers["User-Agent"] = cls.useragent(f"{Main.name.upper()} {MD5.coremd5}")
        since = getattr(cls.modified, url, "")
        if since:
            headers["If-Modified-Since"] = since
        if url.scheme == "http":
            conn = http.client.HTTPConnection(rurl)
        else:
            conn = http.client.HTTPSConnection(rurl)
        with conn:
            conn.request("GET", "", headers=headers)
            response = conn.getresponse()
            modi = response.headers.get('Last-Modified', "")
            if modi:
                setattr(cls.modified, response.url, modi)
            logger.debug("fetch %s %s %s", response.url, response.code, response.reason)
            return str(response.read(), "utf-8", errors='ignore')
    
    @classmethod
    def striphtml(cls, text):
        "strip html."
        clean = re.compile("<.*?>")
        return re.sub(clean, "", text)

    @classmethod
    def unescape(cls, text):
        "unescape html."
        txt = re.sub(r"\s+", " ", text)
        return html.unescape(txt)

    @classmethod
    def unquote(cls, url):
        "unquote an url."
        return unquote(url, errors='ignore')

    @classmethod
    def useragent(cls, text):
        "produce useragent string."
        return "Mozilla/5.0 (X11; Linux x86_64) " + text


class Util:

    "rss utilities"

    nameskip = (
        'blog',
        'feeds',
        'planet',
        'rss',
        'www'
    )

    retry = (408, 429, 502, 503, 504)

    skiptype = (
        'TimeoutError',
        'RemoteDisconnected'
    )

    skiptxt = (
        'not known',
        'not valid',
        'Connection refused',
        'No address associated',
        'has expired',
        'self-signed',
        'internal error',
        'violation of protocol'
    )

    @classmethod
    def doretry(cls, err):
        "check for retry."
        return err in cls.retry

    @classmethod
    def doskip(cls, err):
        "check whether to skip feed."
        if cls.doretry(err):
            return False
        if int(err.code or 0) >= 400:
            return True
        for typ in cls.skiptype:
            if typ in err.type:
                return True
        reason = str(err.reason)
        return any(txt in reason for txt in cls.skiptxt)

    @classmethod
    def enable(cls, path):
        "enabke module logger."
        formatter = Format(Logging.formats, Logging.datefmt)
        filehandler = logging.handlers.TimedRotatingFileHandler(path, 'midnight')
        filehandler.setFormatter(formatter)
        if logger.handlers:
            for handler in logger.handlers:
                logger.removeHandler(handler)
        logger.addHandler(filehandler)
        logger.propagate = False
        logger.setLevel("DEBUG")

    @classmethod
    def feedname(cls, uri):
        "determine the feed name." 
        netloc = str(uri.netloc)
        for name in cls.nameskip:
            if netloc.startswith(name):
                return netloc.split(".", maxsplit=2)[1]
        return netloc.split(".", maxsplit=1)[0]

    @classmethod
    def has(cls, text, feed):
        "verify whether text has already been seen."
        md5 = MD5.source(text)[:7]
        if md5 in feed.get("_seen", []):
            return True
        if not feed.get("_seen", False):
            feed["_seen"] = []
        feed.get("_seen").insert(0, md5)
        return False

    @classmethod
    def log(cls, text):
        "log to file."
        logger.debug(text)
        return text


class OPML:

    "opml parser"

    @classmethod
    def getnames(cls, line):
        "get names from line."
        return [x.split('="')[0] for x in line.split()]

    @classmethod
    def getvalue(cls, line, attr):
        "get value from line."
        lne = ""
        index1 = line.find(f'{attr}="')
        if index1 == -1:
            return lne
        index1 += len(attr) + 2
        index2 = line.find('"', index1)
        if index2 == -1:
            index2 = line.find("/>", index1)
        if index2 == -1:
            return lne
        return Fetching.cdata(line[index1:index2])

    @classmethod
    def getattrs(cls, line, token):
        "get attributes from line."
        index = 0
        result = []
        stop = False
        while not stop:
            index1 = line.find(f"<{token} ", index)
            if index1 == -1:
                return result
            index1 += len(token) + 2
            index2 = line.find("/>", index1)
            if index2 == -1:
                return result
            result.append(line[index1:index2])
            index = index2
        return result

    @classmethod
    def parse(cls, txt, toke="outline", itemz=None):
        "parse opml from text."
        if itemz is None:
            itemz = ",".join(cls.getnames(txt))
        for attrz in cls.getattrs(txt, toke):
            if not attrz:
                continue
            obj = {}
            for itm in Utils.spl(itemz):
                if itm == "link":
                    itm = "href"
                obj[itm] = cls.getvalue(attrz, itm)
            yield obj

    @classmethod
    def parsefile(cls, fnm, insertid):
        "parse an opml file."
        with open(fnm, encoding="utf-8") as file:
            txt = file.read()
        nrs = 0
        has = [x.get("rss") for x in Locater.objects("rss")]
        for feed in cls.parse(txt, "outline", "name,xmlUrl"):
            url = feed.get("xmlUrl", None)
            if url in has:
                continue
            has.append(url)
            nrs += 1
            feed["rss"] = feed["xmlUrl"]
            uri = urllib.parse.urlparse(url)
            feed["name"] = Util.feedname(uri)
            feed["insertid"] = insertid
            Disk.write(feed, Disk.ident(Rss))
        return nrs


class RSS:

    "RSS parser"

    @classmethod
    def getitem(cls, line, item):
        "return item from line."
        lne = ""
        index1 = line.find(f"<{item}>")
        if index1 == -1:
            return lne
        index1 += len(item) + 2
        index2 = line.find(f"</{item}>", index1)
        if index2 == -1:
            return lne
        return Fetching.cdata(line[index1:index2]).strip()

    @classmethod
    def getitems(cls, text, token, nrs=0):
        "get items from text."
        index = 0
        end = len(text)
        stop = False
        nrx = -1
        while not stop:
            nrx += 1
            if nrs and nrx >= nrs:
                break
            index1 = text.rfind(f"<{token}", index, end)
            if index1 == -1:
                break
            end = index1
            index1 += len(token) + 2
            index2 = text.rfind(f"</{token}>", index1)
            if index2 == -1:
                break
            yield text[index1:index2]

    @classmethod
    def parse(cls, txt, toke="item", items="title,link"):
        "parse feed."
        for line in cls.getitems(txt, toke):
            line = line.strip()
            feed = {}
            for itm in Utils.spl(items):
                val = cls.getitem(line, itm)
                if val:
                    escaped = Fetching.unescape(val.strip())
                    feed[itm] = Fetching.striphtml(escaped).replace("\n", "")
            yield feed


def atr(msg):
    "show attributes of a feed."
    if not msg.rest:
        msg.iface("<stringinurl>")
        return
    for feed in Locater.objects("rss", {'rss': msg.rest}):
        url = feed.get("rss", None)
        if not url:
            continue
        data = Fetching.geturl(url)
        if not data:
            continue
        result = list(RSS.getitems(
                                   data,
                                   (feed.get("rss", "").endswith("atom") and "entry") or "item",
                                   1
                                  ))
        resulting = []
        for x in re.findall('<.*?>', result[0]):
            if x[1] == '/' and len(x) > 4:
                resulting.append(x[2:-1])
        msg.reply(','.join(resulting))


def dpl(msg):
    "set feed items to display."
    if len(msg.args) < 1:
        msg.iface("<stringinurl> [<item1,item2>]")
        return
    if len(msg.args) == 2:
        setter = {"display_list": msg.args[1]}
    else:
        setter = None
    for fnm, feed in Locater.find("rss", {"rss": msg.args[0]}):
        if feed:
            if setter is None:
                msg.reply(feed.get("display_list", "none"))
                return
            feed.update(setter)
            Disk.write(feed, fnm)
    msg.ok()


def exp(msg):
    "export opml."
    with Locks.importlock:
        msg.reply(TEMPLATE)
        for nrs, dct in enumerate(Locater.objects("rss")):
            name = f"url{nrs}"
            dipl = dct.get("display_list", "title,link")
            url = dct["rss"]
            txt = f'<outline name="{name}" display_list="{dipl}" xmlUrl="{url}"/>'
            msg.reply(" " * 12 + txt)
        msg.reply(" " * 8 + "</outline>")
        msg.reply("    <body>")
        msg.reply("</opml>")


def imp(msg):
    "import opml."
    if not msg.args or not Paths.e(msg.args[0]):
        msg.iface("<directory>")
        return
    path = msg.args[0]
    nrs = 0
    with Locks.importlock:
        shortid = Utils.shortid()
        if Paths.i(path):
            paths = os.listdir(path)
            isdir = True
        else:
            isdir = False
            paths = [path,]
        for pth in paths:
            if isdir:
                pth = Paths.j(path, pth)
            if not pth.endswith("opml"):
                continue
            logger.debug("importing %s", pth)
            nrs += OPML.parsefile(pth, shortid)
    if nrs:
        msg.reply(f"added {nrs} urls.")


def nme(msg):
    "set name of a feed."
    if len(msg.args) == 1:
        name = ""
    elif len(msg.args) == 2:
        name = msg.args[1]
    else:
        msg.iface("<stringinurl> <name>")
        return
    for fnm, fed in Locater.find(
                                "rss",
                                {"rss": msg.args[0]},
                               ):
        fed["name"] = name
        Disk.write(fed, fnm)
    msg.ok()


def rem(msg):
    "remove a feed."
    if len(msg.args) != 1:
        msg.iface("<stringinurl>")
        return
    for fnm, fed in Locater.find("rss"):
        if msg.args[0] not in fed.get("rss", ""):
            continue
        fed["__deleted__"] = True
        Disk.write(fed, fnm)
        msg.ok()
        break


def res(msg):
    "restore a feed."
    if len(msg.args) != 1:
        msg.iface("<stringinurl>")
        return
    nrs = 0
    for fnm, fed in Locater.find(
                                "rss",
                                removed=True
                               ):
        if msg.args and msg.args[0] not in fed.get("rss", ""):
            continue
        nrs += 1
        fed["__deleted__"] = False
        fed['error'] = ""
        fed["skip"] = False
        Disk.write(fed, fnm)
    txt = f"{nrs} feeds"
    if nrs == 1:
        txt = txt[:-1]
    msg.reply(f"{txt} restored.")


def rss(msg):
    "add a feed."
    if not msg.rest:
        msg.iface("<url>")
        return
    url = msg.args[0]
    if "http://" not in url and "https://" not in url:
        msg.reply("i need an url")
        return
    for result in Locater.objects("rss", {"rss": url}):
        if result:
            msg.reply(f"{url} is known")
            return
    data = Rss()
    data.rss = msg.args[0]
    Disk.write(vars(data), Disk.ident(Rss))
    msg.ok()


def syn(msg):
    "synchronize a feed."
    if Main.debug:
        return
    nrs = Run.run(True)
    cleared = Run.clear()
    msg.reply(f"{nrs} feeds synced {cleared} cleared")


TEMPLATE = """<opml version="1.0">
    <head>
        <title>OPML</title>
    </head>
    <body>
        <outline title="opml" text="rss feeds">"""
