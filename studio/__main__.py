"""python -m studio serve | once [channel] | selftest [agent ...] | demo"""
import os
import sys
from pathlib import Path


def load_env():
    if Path(".env").exists():
        for l in Path(".env").read_text(encoding="utf-8").splitlines():
            if "=" in l and not l.lstrip().startswith("#"):
                k, v = l.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip())
    from .web import load_keys
    load_keys()


def main():
    load_env()
    from .pipeline import Studio, channels
    from .providers import Toolbox
    from .store import Store
    cmd, arg = (sys.argv[1:] + ["", ""])[:2]
    store = Store()
    studio = Studio(store, Toolbox(store))
    if cmd == "serve":
        from .web import serve
        return serve(store, studio)
    if cmd == "selftest":
        from .selftest import run
        return int(any(r["status"] == "failed" for r in run(store, sys.argv[2:] or None)))
    if cmd == "once":
        return studio.once(arg or None)
    if cmd == "demo":
        from examples.dancing_plague import script
        from .agents import script_text
        ch = channels(store)["history"]
        vid = store.run("insert into videos(channel,title,topic,format,mood,takeaway,text,status,created) values(?,?,?,?,?,?,?,'working',datetime())",
                        "history", script.title, "Dancing plague", ch["formats"][0], script.mood, script.takeaway, script_text(script))
        print(studio.produce(ch, script, vid, review=False))
        return store.update(vid, status="ready", stage="Ready")
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
