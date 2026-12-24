# This file is placed in the Public Domain.


"show path to website"


from nixt.defines import Mods, Paths


def pth(msg):
    "create and show path to website."
    path = Paths.j(Paths.a(Mods.moddir("neurons")), "index.html")
    if Paths.e(path):
        msg.reply(f"file://{path}")
    else:
        msg.reply("no index.html")
