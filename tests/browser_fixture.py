"""Temporary one-learner server owned and stopped by the browser test runner."""
import json
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from curriculum.course import TASK_STAGES
from curriculum.quality import witness
from web_game import BrowserGame, BrowserServer
from web_views import lesson_url


def main():
    with tempfile.TemporaryDirectory(prefix="tony-access-") as directory:
        game=BrowserGame(Path(directory)/"progress.json")
        cases={}
        for lesson in game.lessons.values():
            for stage in TASK_STAGES:
                task=lesson.task(stage)
                if task.kind in cases:
                    continue
                r=witness(task)
                cases[task.kind]={"url":lesson_url(lesson.id,stage,True,context=game.profile_context),"kind":task.kind,
                                  "entries":r.entries,"indices":r.indices,
                                  "cards":len(task.cards),"cells":[[x,y,c] for (x,y),c in r.cells.items()],
                                  "columns":r.columns,"rows":r.rows,"dynamic":task.dynamic_grid,
                                  "points":r.points,"positions":[str(p) for p in r.positions],
                                  "denominator":r.denominator,"partition":task.partition,
                                  "heights":r.heights,"sequence":r.sequence}
        server=BrowserServer(("127.0.0.1",0),game)
        if "--unconfigured" not in sys.argv:
            server.security.initialize("fixture teacher password", "123456")
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        print(json.dumps({"base":f"http://127.0.0.1:{server.server_port}",
                          "key":server.session_key,"cases":list(cases.values()),
                          "clock_url":lesson_url("1.MD.B.3","independent",True,context=game.profile_context),
                          "money_url":lesson_url("2.MD.C.8","independent",True,context=game.profile_context),
                          "ruler_url":lesson_url("2.MD.A.4","independent",True,context=game.profile_context),
                          "array_url":lesson_url("2.OA.C.4","independent",True,context=game.profile_context)}),flush=True)
        try:
            sys.stdin.readline()
        finally:
            server.shutdown()
            server.server_close()


if __name__=="__main__":
    main()
