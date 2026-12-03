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


def case_data(task, url):
    r = witness(task)
    return {"url": url, "kind": task.kind, "entries": r.entries, "indices": r.indices,
            "cards": len(task.cards), "cells": [[x, y, c] for (x, y), c in r.cells.items()],
            "columns": r.columns, "rows": r.rows, "dynamic": task.dynamic_grid,
            "points": r.points, "positions": [str(p) for p in r.positions],
            "denominator": r.denominator, "partition": task.partition,
            "heights": r.heights, "sequence": r.sequence,
            "event_grid": bool(task.cell_targets), "reference": bool(task.reference_points),
            "solution_ray": bool(task.solution_relation)}


def main():
    with tempfile.TemporaryDirectory(prefix="tony-access-") as directory:
        game=BrowserGame(Path(directory)/"progress.json")
        cases={}
        for lesson in game.lessons.values():
            for stage in TASK_STAGES:
                task=lesson.task(stage)
                if task.kind in cases:
                    continue
                cases[task.kind]=case_data(task,lesson_url(lesson.id,stage,True,context=game.profile_context))
        for key, stage in (("7.SP.C.8a", "independent"), ("8.G.A.4", "independent"),
                           ("6.SP.B.4", "application"), ("6.SP.B.4", "retention"),
                           ("4.MD.A.1", "application"), ("5.MD.A.1", "independent"),
                           ("6.RP.A.3a", "independent"), ("7.RP.A.1", "application"),
                           ("7.RP.A.2a", "application"), ("7.RP.A.2d", "independent"),
                           ("7.RP.A.2d", "application"), ("7.RP.A.3", "application"),
                           ("6.EE.B.8", "independent"), ("7.EE.B.4b", "application"),
                           ("8.EE.A.2", "independent"), ("8.EE.A.2", "application"),
                           ("8.NS.A.2", "independent"), ("8.NS.A.2", "application")):
            ws = game.open_course(key, stage)
            cases[key+stage] = case_data(ws.task, lesson_url(key,stage,False,context=game.profile_context))
        ray = game.open_course("7.EE.B.4b", "retention")
        no_js_ray = case_data(ray.task, lesson_url(ray.lesson.id, ray.stage, False, context=game.profile_context))
        server=BrowserServer(("127.0.0.1",0),game)
        if "--unconfigured" not in sys.argv:
            server.security.initialize("fixture teacher password", "123456")
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        print(json.dumps({"base":f"http://127.0.0.1:{server.server_port}",
                          "key":server.session_key,"cases":list(cases.values()),
                          "no_js_ray":no_js_ray,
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
