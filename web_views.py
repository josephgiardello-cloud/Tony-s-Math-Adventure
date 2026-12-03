"""Server-rendered controls: mathematical work does not require JavaScript or dragging."""
from __future__ import annotations

from html import escape as e
from fractions import Fraction
import math
from typing import TYPE_CHECKING
from urllib.parse import urlencode
import time

from accessible_math import describe_visual, math_markup as m
from curriculum.assessments import binding_for, PARAMETER_STAGES
from curriculum.course import STAGES, TASK_STAGES
from course_progress import CourseProgress
from diagnostics import ARRAY_SKILL, PATTERN_INSTRUCTION, STATUS_TEXT, diagnostic_text, transfer_summary
from expeditions import LOCATIONS
from learner_intelligence import LearnerIntelligence
from learning import CATALOG, LearnerProfile, skill_label
import math_adventure as ma
from representations import clock_hands, clock_point, number_axis_labels
from storage import SaveError

if TYPE_CHECKING:
    from web_game import BrowserGame, CourseWorkspace, Fields

STAGE_NAMES = {"discover":"Discover", "teaching":"Learn step by step", "worked":"Worked example",
               "guided":"Guided practice", "independent":"Independent practice", "application":"Apply it",
               "retention":"Revisit later"}


def hidden(name: str, val: object) -> str:
    return f'<input type="hidden" name="{e(name)}" value="{e(str(val),quote=True)}">'


def button(label: str, action: str) -> str:
    no_validation = ' formnovalidate' if action in ("course_hint","course_steps","course_reset","course_new","course_authored") else ''
    return f'<button name="action" value="{e(action)}"{no_validation}>{e(label)}</button>'


def form(game: BrowserGame, action: str, label: str, **fields: object) -> str:
    return ('<form method="post" action="/action">' + hidden("profile_context", game.profile_context)
            + "".join(hidden(k,v) for k,v in fields.items()) + button(label,action) + "</form>")


def input_field(name: str, label: str, val: object = "", kind: str = "text", extra: str = "") -> str:
    return f'<label for="{e(name)}">{e(label)}</label><input id="{e(name)}" name="{e(name)}" type="{kind}" value="{e(str(val),quote=True)}" {extra}>'


def grade_name(grade: int) -> str:
    return "Kindergarten" if grade == 0 else "Algebra I" if grade == 9 else f"Grade {grade}"


def lesson_url(key: str, stage: str = "discover", authored: bool = False, *, context: str) -> str:
    return "/lesson?" + urlencode({"id":key,"stage":stage,"authored":int(authored),"profile_context":context})


def error_page(message: str, back: str = "/", *, security: bool = False) -> str:
    guidance = ("Review the message and return to the relevant access screen." if security else
                "Your previous answer has not been graded by this rejected action.")
    label = "Return to access screen" if security else "Return to the game"
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>Action needs attention - Tony\'s Math Adventure</title><link rel="stylesheet" href="/web.css"><link rel="stylesheet" href="/preferences.css"><script defer src="/web.js"></script></head>'
            f'<body><main><h1>Action needs attention</h1><p role="alert">{e(message)}</p>'
            f'<p>{guidance}</p><a href="{e(back,quote=True)}">{label}</a></main></body></html>')


def render_page(game: BrowserGame, path: str, fields: Fields) -> str:
    from web_game import number, value
    title = "Choose your adventure"
    if path == "/":
        content = home(game)
    elif path == "/settings":
        title, content = "Accessibility preferences", settings(game)
    elif path == "/help":
        title, content = "Access and help", help_page()
    elif path == "/academy":
        title, content = "Academy", catalog(game,number(fields,"grade",0,9,"0"))
    elif path == "/lesson":
        key, stage = value(fields,"id"), value(fields,"stage","discover")
        authored = value(fields,"authored","0") == "1"
        ws = game.workspace
        if ws is None or (ws.lesson.id,ws.stage,ws.authored) != (key,stage,authored):
            ws = game.open_course(key,stage,authored)
        title, content = f"{ws.lesson.title} - {STAGE_NAMES[stage]}", lesson(game,ws)
    elif path == "/story":
        title, content = "Story adventure", story(game)
    elif path == "/tools":
        title, content = "Explore the mathematics", workshop(game)
    elif path == "/expeditions":
        title, content = "Optional expeditions", expeditions(game)
    elif path == "/parent":
        title, content = "Learning report", parent(game,number(fields,"grade",0,9,"0"))
    elif path == "/profiles":
        title, content = "Learners and classroom overview", profiles(game, number(fields,"grade",0,9,"0"))
    else:
        raise ValueError("This page does not exist")
    if game.story is not None:
        if path == "/story" and not game.story.solved:
            game.story.resume_timing()
        else:
            game.story.pause_timing()
    prefs = game.settings
    classes = " ".join(name for enabled,name in ((prefs.high_contrast,"contrast"),(prefs.reduce_motion,"reduce-motion"),
                        (prefs.simple_layout,"simple"),(prefs.readable_font,"readable")) if enabled)
    nav = "".join(f'<a href="{url}"'+(' aria-current="page"' if path==url else '')+f'>{label}</a>'
                  for url,label in (("/","Worlds"),("/story","Current story"),("/academy","Academy"),
                                    ("/expeditions","Expeditions"),("/parent","Learning report"),("/profiles","Learners"),("/settings","Accessibility"),("/help","Help")))
    notice = f'<aside role="alert" class="warning"><h2>Save notice</h2><p>{e(game.notice)}</p></aside>' if game.notice else ""
    feedback = (f'<section id="feedback" tabindex="-1" class="feedback" role="{"alert" if game.error else "status"}" aria-atomic="true">'
                f'<h2>{"Needs attention" if game.error else "Update"}</h2><p>{m(game.message)}</p></section>') if game.message else ""
    speech = ('<section aria-label="Optional local read-aloud" class="speech"><button type="button" id="read-aloud">Read this page aloud</button>'
              '<button type="button" id="stop-reading">Stop reading</button><p id="speech-status" role="status" aria-live="polite"></p>'
              + ('<div role="region" aria-label="Read-aloud transcript"><p id="captions"></p></div>' if prefs.captions_enabled else '')+'</section>') if prefs.narration_enabled else ""
    speech_data = f'data-speech-volume="{prefs.speech_volume}" data-speech-rate="{prefs.speech_rate}"'
    question_data = f'data-question="{e(game.story.question_id)}"' if path=="/story" and game.story is not None else ""
    document = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(title)} - Tony\'s Math Adventure</title><link rel="stylesheet" href="/web.css"><link rel="stylesheet" href="/preferences.css">'
            '<script defer src="/web.js"></script></head>'
            f'<body class="{classes}" {speech_data} {question_data} data-profile-context="{e(game.profile_context,quote=True)}"><a class="skip" href="#main">Skip to activity</a>'
            f'<header><p class="brand">Tony\'s Math Adventure</p><p>Current learner: {e(game.profile_name)}</p><nav aria-label="Main navigation">{nav}</nav>'
            '<form method="post" action="/security"><button name="action" value="learner_logout">Lock learner</button></form></header>'
            f'<main id="main" tabindex="-1"><h1>{e(title)}</h1>{notice}{feedback}{speech}<div id="activity">{content}</div></main>'
            '<footer><p>No response deadlines. Take your time; mistakes are opportunities to learn. '
            'Progress stays on the computer running this server.</p></footer></body></html>')
    game.message, game.error = "", False
    return document


def home(game: BrowserGame) -> str:
    cards: list[str] = []
    missions = game.saved.get("station_missions", {})
    if not isinstance(missions, dict):
        raise ValueError("Invalid Station Delivery checkpoints")
    for w in ma.WORLDS:
        mission = ""
        if w["grade"] == 2:
            mission = ('<p>Station Delivery: the train starts with 28 packages. Choose how many more to load; '
                       'your choice changes the cargo and the later festival pickup. The bakery needs 19 packages '
                       'and the library needs 18. Each route has its own saved mission; restarting replaces only that route.</p>')
            for route in ("bakery", "library"):
                if route in missions:
                    mission += form(game, "station_resume", f"Resume Station Delivery: {route} first", mission_route=route)
                label = (f"Restart Station Delivery: {route} first" if route in missions
                         else f"Station Delivery: {route} first")
                load_id = f"station-load-{route}"
                mission += ('<form method="post" action="/action">'
                            + hidden("profile_context", game.profile_context) + hidden("grade", 2)
                            + hidden("mission_route", route)
                            + f'<label for="{load_id}">Starting load for {route} first</label>'
                            + f'<select id="{load_id}" name="mission_load">'
                              '<option value="16">Load 16 packages</option><option value="12">Load 12 packages</option></select>'
                            + button(label, "story_start") + '</form>')
        cards.append(f'<section class="world"><img class="world-art" src="/world/{w["id"]}.jpg" alt="" width="480" height="270">'
                     f'<div><h2>{grade_name(w["grade"])}: {e(w["name"])}</h2><p>{e(w["tagline"])}</p>'
                     + form(game,"story_start",f'Start {grade_name(w["grade"])} story',grade=w["grade"])
                     + form(game,"recommend",f'Recommended next step for {grade_name(w["grade"])}',grade=w["grade"])
                     + f'<a href="{e("/academy?"+urlencode({"grade":w["grade"]}))}">Browse {grade_name(w["grade"])} Academy</a>'
                     + mission + '</div></section>')
    return ('<p class="intro">Help Tony and his friends rebuild their worlds with mathematics. Choose any grade; '
            'curriculum access never depends on stars or rewards.</p><p><a href="/settings">Set up reading, contrast and motion preferences</a></p>'
            '<div class="worlds">'+"".join(cards)+'</div><p><a href="/academy?grade=9">Explore Algebra I</a></p>')


def settings(game: BrowserGame) -> str:
    p = game.settings
    output = '<p>These preferences apply to every page in this browser interface and are saved with this learner. Native Pygame screens do not yet apply them.</p>'
    output += '<form method="post" action="/action">'+hidden("profile_context",game.profile_context)+'<fieldset><legend>Reading and display</legend>'
    output += '<label for="text_scale">Text size</label><select name="text_scale" id="text_scale">'
    output += "".join(f'<option value="{size}"'+(' selected' if p.text_scale==size else '')+f'>{int(size*100)}%</option>' for size in (1,1.25,1.5,1.75,2))
    output += '</select><p>Browser zoom is also supported. No full-screen mode is required.</p>'
    for key,label in (("high_contrast","High contrast"),("reduce_motion","Reduce motion"),("simple_layout","Simpler layout: hide decorative world pictures"),
                      ("readable_font","Use a readable sans-serif font")):
        output += f'<label class="check"><input type="checkbox" name="{key}"'+(" checked" if getattr(p,key) else "")+f'> {label}</label>'
    output += '</fieldset><fieldset><legend>Optional local read-aloud</legend><p>Nothing speaks automatically. '
    output += 'Read aloud uses only voices the browser reports as local; if none is available, a visible message explains why. '
    output += 'Your screen reader works independently. There is no music or sound-effect track in this interface.</p>'
    for key,label in (("narration_enabled","Show Read aloud and Stop controls"),("captions_enabled","Show the read-aloud transcript (activity text always stays visible)")):
        output += f'<label class="check"><input type="checkbox" name="{key}"'+(" checked" if getattr(p,key) else "")+f'> {label}</label>'
    output += input_field("speech_volume","Read-aloud volume (0 is silent, 1 is full)",p.speech_volume,"number",'min="0" max="1" step="0.1" required')
    output += input_field("speech_rate","Read-aloud rate (0.5 slow to 1.5 fast)",p.speech_rate,"number",'min="0.5" max="1.5" step="0.1" required')
    return output + '</fieldset>'+button("Save preferences","settings")+'</form>'


def grade_filter(grade: int, path: str) -> str:
    return (f'<form method="get" action="{path}"><label for="grade">Grade or course</label><select id="grade" name="grade">'
            +"".join(f'<option value="{g}"'+(' selected' if g==grade else '')+f'>{grade_name(g)}</option>' for g in range(10))
            +'</select><button>Show grade</button></form>')


def catalog(game: BrowserGame, grade: int) -> str:
    output = grade_filter(grade,"/academy")
    output += '<p>All lessons are open. Stages follow a predictable path from discovery to delayed revisiting. '
    output += 'Coverage is still incomplete: this is not a complete grade curriculum.</p>'
    output += form(game,"recommend",f"Choose a recommended {grade_name(grade)} activity",grade=grade)
    for track,label in (("core","Grade expectations"),("enrichment","Enrichment investigation"),("algebra","Algebra I")):
        lessons = [l for l in game.lessons.values() if l.grade==grade and l.track==track]
        if lessons:
            output += f'<section><h2>{label}</h2><ul class="lesson-list">'
            for l in lessons:
                status = game.course.status(l)
                fresh = binding_for(l) is not None
                output += f'<li><a href="{e(lesson_url(l.id,context=game.profile_context),quote=True)}">{e(l.title)}</a> <span>{e(", ".join(l.standards))} · {e(status)} · {"Fresh assessment pilot" if fresh else "Fixed authored examples"}</span></li>'
            output += '</ul></section>'
    return output


def lesson(game: BrowserGame, ws: CourseWorkspace) -> str:
    l = ws.lesson
    output = f'<p>{grade_name(l.grade)} · {e(", ".join(l.standards))}</p><nav aria-label="Lesson stages"><ol class="stages">'
    for stage in STAGES:
        output += f'<li><a href="{e(lesson_url(l.id,stage,ws.authored,context=game.profile_context),quote=True)}"'+(' aria-current="step"' if stage==ws.stage else '')+f'>{STAGE_NAMES[stage]}</a></li>'
    output += '</ol></nav>'
    if ws.stage == "discover":
        output += f'<h2>Discover</h2><p>{m(l.discover)}</p>'
    elif ws.stage == "teaching":
        output += '<h2>Learn step by step</h2>'
        episode = game.course.operation_episode(l)
        if episode is not None and episode.status == "instruction":
            output += f'<p>{e(diagnostic_text(episode))}</p><p>{e(PATTERN_INSTRUCTION[episode.pattern])}</p>'
        if game.settings.simple_layout:
            output += '<p>Open one step at a time with Enter or Space on its heading.</p>'
            for i,step in enumerate(l.teaching):
                output += f'<details name="teaching-steps"'+(' open' if i==0 else '')+f'><summary>Step {i+1} of {len(l.teaching)}</summary><p>{m(step)}</p></details>'
        else:
            output += '<ol>'+"".join(f'<li>{m(step)}</li>' for step in l.teaching)+'</ol>'
    elif ws.stage == "worked":
        output += f'<h2>Worked example</h2><p>{m(l.worked)}</p>'
    else:
        output += f'<h2>{STAGE_NAMES[ws.stage]}</h2><p class="question">{m(ws.task.prompt)}</p>'
        if ws.assessment is not None:
            a = ws.assessment
            output += f'<p>Fresh pilot form: {e(a.id)}. New mathematics is finite; reset never changes this form.</p>'
            state = game.course.forms[a.id]
            if state.attempts:
                output += f'<p>Repeated mathematics: this form has {state.attempts} recorded responses. It cannot provide another new-form first response.</p>'
            if state.pending_help:
                output += '<p>Help has already been used on this pending form; reset does not remove that history.</p>'
        else:
            output += '<p>Fixed authored example: reopening this example is repeated practice, not a new problem.</p>'
        if ws.stage == "retention" and not game.course.retention_due(l):
            output += '<p class="warning">Delayed revisit is not due. You may practice now; it will not establish delayed retention.</p>'
        output += '<form method="post" action="/action" id="response-form">'+hidden("profile_context",game.profile_context)+hidden("workspace",ws.token)
        output += response_controls(ws)
        output += '<div class="actions">'+button("Check my response","course_check")+button("Update construction without grading","course_preview")
        output += button("Give me a hint (counts as help)","course_hint")+button("Reset this same problem","course_reset")
        if ws.assessment is not None and ws.assessment.certificate is not None:
            output += button("Show solution steps (reveals answer; counts as help)", "course_steps")
        if binding_for(l) is not None and ws.stage in PARAMETER_STAGES:
            output += button("New problem","course_new")+button("Use fresh pilot" if ws.authored else "Use fixed authored example","course_authored")
        output += '</div></form>'
        if ws.solution_steps:
            output += ('<section aria-labelledby="solution-steps"><h3 id="solution-steps">Verified solution steps</h3>'
                       '<p>The answer has been revealed. This counts as assistance, not an unaided check.</p><ol>'
                       + "".join(f'<li>{m(step.statement)}</li>' for step in ws.solution_steps)
                       + '</ol></section>')
        if ws.stage == "guided":
            output += f'<p>Guided support: {m(l.support_note)}</p>'
    index = STAGES.index(ws.stage)
    if index < len(STAGES)-1:
        stage = STAGES[index+1]
        output += f'<p><a class="next" href="{e(lesson_url(l.id,stage,ws.authored,context=game.profile_context),quote=True)}">Next stage: {STAGE_NAMES[stage]}</a></p>'
    output += '<p><a href="/academy?grade='+str(l.grade)+'">Return to this grade\'s lessons</a></p>'
    return output


def response_controls(ws: CourseWorkspace) -> str:
    t,r = ws.task,ws.response
    output = '<fieldset><legend>Your mathematical response</legend>'
    if t.kind == "entry":
        if t.show_array:
            rows, columns = t.row_equation
            output += ('<p>The array can be scrolled sideways if it does not fit on screen.</p>'
                       '<div class="spatial" role="region" aria-label="Scrollable array" tabindex="0">'
                       '<table class="collection"><caption>Each dot is one object. Rows run from left to right.</caption><tbody>')
            for _ in range(rows):
                output += '<tr>' + ('<td><span aria-hidden="true">&#9679;</span><span class="sr-only">object</span></td>' * columns) + '</tr>'
            output += '</tbody></table></div>'
        if t.ruler:
            unit, a, b = t.ruler
            description = (f"Ruler marked 0 through 12 {unit}. Strip A starts at 0 and ends at {a}. "
                           f"Strip B starts at 0 and ends at {b}.")
            output += ('<p>The ruler can be scrolled sideways if it does not fit on screen.</p>'
                       '<div class="spatial" role="region" aria-label="Scrollable ruler" tabindex="0">'
                       f'<svg role="img" aria-label="{e(description,quote=True)}" viewBox="0 0 720 180" '
                       'width="720" height="180" class="ruler">')
            for tick in range(13):
                x = 60 + tick * 50
                output += f'<path d="M {x} 18 V 112" stroke="#cdd3e2" stroke-width="1"/>'
            for name, length, y, color in (("A", a, 25, "#1767bd"), ("B", b, 65, "#f5c542")):
                output += (f'<text class="strip-label" x="12" y="{y+16}">{name}</text>'
                           f'<rect x="60" y="{y}" width="{length*50}" height="20" fill="{color}" stroke="#2e2458" stroke-width="2"/>')
            output += '<path d="M 60 112 H 660" stroke="#2e2458" stroke-width="2"/>'
            for tick in range(13):
                x = 60 + tick * 50
                output += (f'<path d="M {x} 105 V 119" stroke="#2e2458" stroke-width="2"/>'
                           f'<text x="{x}" y="155" text-anchor="middle">{tick}</text>')
            output += f'</svg></div><p>Ruler unit: {e(unit)}. Both strips start at zero.</p>'
        if t.clock:
            center, radius = (120, 120), 108
            short, long = clock_hands(t.clock[0], t.clock[1], radius, center)
            description = describe_visual(("clock", *t.clock))
            output += (f'<svg role="img" aria-label="{e(description,quote=True)}" viewBox="0 0 240 240" '
                       'width="240" height="240" style="max-width:100%;height:auto">'
                       '<circle cx="120" cy="120" r="108" fill="white" stroke="#2e2458" stroke-width="3"/>')
            for number in range(1, 13):
                x, y = clock_point(number, radius * .78, center)
                output += f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" dominant-baseline="central" font-size="16" fill="#2e2458">{number}</text>'
            output += (f'<line x1="120" y1="120" x2="{long[0]:.2f}" y2="{long[1]:.2f}" stroke="#1767bd" stroke-width="4" stroke-linecap="round"/>'
                       f'<line x1="120" y1="120" x2="{short[0]:.2f}" y2="{short[1]:.2f}" stroke="#2e2458" stroke-width="7" stroke-linecap="round"/>'
                       '<circle cx="120" cy="120" r="5" fill="#2e2458"/></svg>'
                       '<p>Short dark hand: hour. Long blue hand: minutes.</p>')
        if t.collection:
            caption = ("Each dot is one object. Group A is the first two rows; Group B is the last two rows. Blank cells are empty."
                       if t.collection_groups else "Each dot is one object. Blank cells are empty.")
            region = "Scrollable groups of dots" if t.collection_groups else "Scrollable collection of dots"
            output += f'<div class="spatial" role="region" aria-label="{region}" tabindex="0">'
            output += f'<table class="collection"><caption>{caption}</caption><tbody>'
            for index, row in enumerate(t.collection):
                row_name = f'Group {"A" if index < 2 else "B"}, row {index % 2 + 1}'
                output += f'<tr><th scope="row">{row_name}</th>' if t.collection_groups else '<tr>'
                for cell in row:
                    output += ('<td><span aria-hidden="true">&#9679;</span><span class="sr-only">object</span></td>'
                               if cell == "x" else '<td><span class="sr-only">empty</span></td>')
                output += '</tr>'
            output += '</tbody></table>'
            output += '</div>'
        for i,label in enumerate(t.labels):
            if t.one_to_one:
                output += '<span aria-hidden="true">&#9679;</span>'
            output += input_field(f"entry{i}",label,r.entries[i],"text",'maxlength="120" autocomplete="off" spellcheck="false"')
        output += '<p>Equivalent forms are accepted unless a question requires a particular notation.</p>'
        if "numeral" in t.answer_formats:
            output += '<p>For a numeral, enter whole-number digits, such as 0 or 5.</p>'
        if "dollars" in t.answer_formats:
            output += '<p>For dollars, write two digits after the decimal point, such as 1.05. The dollar sign is optional.</p>'
        if t.row_equation:
            output += '<p>Write one addend for each row and the total on either side of =.</p>'
        if t.decomposition_total is not None:
            output += '<p>Each pair must make the whole. For this challenge, switching the order of the same two parts does not make a different pair.</p>'
        if t.one_to_one:
            output += '<p>Each dot represents the object named by the following field. Enter each count once; you may count the objects in any order.</p>'
    elif t.kind in ("order","select"):
        output += '<p>Choose all that apply.</p>' if t.kind=="select" else '<p>Enter an order position for each card: 1 first, 2 second, and so on. Use 0 for an unused card.</p>'
        for i,card in enumerate(t.cards):
            if t.kind == "select":
                output += f'<label class="check"><input type="checkbox" name="selected" value="{i}"'+(" checked" if i in r.indices else "")+f'> {m(card)}</label>'
            else:
                output += input_field(f"rank{i}",f"Order position for card: {card}",r.indices.index(i)+1 if i in r.indices else 0,
                                      "number",f'min="0" max="{len(t.cards)}" step="1"')
    elif t.kind == "tiles":
        circle = t.layout == "circle"
        if t.dynamic_grid:
            output += input_field("columns","Equal parts per whole" if circle else "Number of columns",r.columns,"number",'min="1" max="12"')
            output += input_field("rows","Number of wholes" if circle else "Number of rows",r.rows,"number",'min="1" max="10"')+button("Set grid size and clear paint","course_partition")
        if circle:
            output += '<p>Each table row is one circle whole; each column is one equal sector. The preview updates without grading.</p>'+circle_preview(ws)
        names = ("Empty","Blue / pattern 1","Gold / pattern 2","Green / pattern 3")
        if t.cell_targets:
            names = ("Not in event", "In event")
        if t.strip_partitions:
            output += ('<p>Each row is one same-sized whole. Choose a pattern for each entire equal part, '
                       'starting at the left. Update the construction without grading to refresh the preview.</p>')
            output += fraction_strip_preview(ws)
            output += '<div class="spatial" role="region" aria-label="Fraction strip construction" tabindex="0"><table><caption>Two same-sized fraction strips</caption><tbody>'
            for y, parts in enumerate(t.strip_partitions):
                width = t.columns // parts
                output += f'<tr><th scope="row">Strip {"AB"[y]}: {parts} equal parts</th>'
                for part in range(parts):
                    x = part * width
                    name = f"cell{x}_{y}"
                    output += f'<td colspan="{width}"><label class="sr-only" for="{name}">Strip {"AB"[y]}, part {part+1} of {parts}</label><select id="{name}" name="{name}">'
                    output += "".join(f'<option value="{c}"'+(" selected" if r.cells.get((x,y),0)==c else "")+f'>{names[c]}</option>' for c in range(len(t.counts)+1))
                    output += '</select></td>'
                output += '</tr>'
        else:
            output += '<p>Choose a named pattern for each cell. Pattern numbers do not depend on seeing colors. The table scrolls horizontally only when necessary.</p>'
            if t.fraction_area_model:
                output += '<p>The preview is a square whole. Update the construction without grading to refresh it.</p>'+fraction_area_preview(ws)
            output += '<div class="spatial" role="region" aria-label="Tile construction" tabindex="0"><table><caption>Your tile grid</caption><thead><tr><th scope="col">Row</th>'
            output += "".join(f'<th scope="col">{e(t.column_labels[x]) if t.column_labels else f"Column {x+1}"}</th>'
                              for x in range(r.columns))+'</tr></thead><tbody>'
            for y in range(r.rows):
                row_name = t.row_labels[y] if t.row_labels else str(y+1)
                output += f'<tr><th scope="row">{e(row_name)}</th>'
                for x in range(r.columns):
                    name = f"cell{x}_{y}"
                    column_name = t.column_labels[x] if t.column_labels else str(x+1)
                    output += f'<td><label class="sr-only" for="{name}">Row {e(row_name)}, column {e(column_name)}</label><select id="{name}" name="{name}">'
                    output += "".join(f'<option value="{c}"'+(" selected" if r.cells.get((x,y),0)==c else "")+f'>{names[c]}</option>' for c in range(len(t.counts)+1))
                    output += '</select></td>'
                output += '</tr>'
        output += '</tbody></table></div>'
    elif t.kind == "plot":
        output += f'<p>Coordinate grid: x from {t.bounds[0]} to {t.bounds[1]}; y from {t.bounds[2]} to {t.bounds[3]}. '
        output += 'Add integer-coordinate points. Point order defines connected paths where required; editing coordinates replaces dragging.</p>'
        if t.reference_points:
            output += '<p>Given figure (gray outline): '+e("; ".join(
                f'{"ABCDEFGH"[i]} = ({x}, {y})' for i, (x, y) in enumerate(t.reference_points)))+'. Your image uses numbered points.</p>'
        if t.geometry:
            g=t.geometry
            output += f'<p>Construction requirements: {g.vertices} vertices, {e(g.shape)}'
            output += (f', area {g.area}' if g.area else '')+(f', perimeter {g.perimeter}' if g.perimeter else '')+'.</p>'
        output += plot_preview(ws)
        for i,(x,y) in enumerate(r.points):
            output += f'<fieldset><legend>Point {i+1}</legend>'+input_field(f"x{i}",f"Point {i+1} x",x,"number",f'min="{t.bounds[0]}" max="{t.bounds[1]}"')
            output += input_field(f"y{i}",f"Point {i+1} y",y,"number",f'min="{t.bounds[2]}" max="{t.bounds[3]}"')+'</fieldset>'
        output += input_field("new_x","New point x",max(t.bounds[0],min(0,t.bounds[1])),"number",f'min="{t.bounds[0]}" max="{t.bounds[1]}"')
        output += input_field("new_y","New point y",max(t.bounds[2],min(0,t.bounds[3])),"number",f'min="{t.bounds[2]}" max="{t.bounds[3]}"')+button("Add point","course_add")
        output += remove_control(len(r.points))
        if t.curve:
            output += '<p>Curve construction uses your point coordinates; this preview shows points, not a fitted curve.</p>'
    elif t.kind in ("number_line","dot_plot","box_plot"):
        output += f'<p>Number line: {t.minimum} to {t.maximum}; {r.denominator} equal intervals per unit. Enter exact fractions such as -3/4.</p>'
        if t.partition:
            output += input_field("parts","Intervals per unit",r.denominator,"number",'min="1" max="12"')+button("Set intervals and clear markers","course_partition")
        output += line_preview(ws)
        if t.solution_relation:
            output += '<p>Construct one boundary and a ray. Its arrow continues over all real values in that direction, beyond the displayed window. Open excludes the boundary; closed includes it.</p>'
            for name, label, choices, selected in (
                ("ray_direction", "Ray direction", ("left", "right"), r.entries[0]),
                ("ray_endpoint", "Endpoint type", ("open", "closed"), r.entries[1]),
            ):
                output += f'<label for="{name}">{label}</label><select id="{name}" name="{name}"><option value="">Choose</option>'
                for choice in choices:
                    output += f'<option value="{choice}"'+(' selected' if choice == selected else '')+f'>{choice.capitalize()}</option>'
                output += '</select>'
        labels = ("Minimum","Lower quartile (Q1)","Median","Upper quartile (Q3)","Maximum")
        for i,p in enumerate(r.positions):
            output += input_field(f"position{i}",labels[i] if t.kind=="box_plot" else f"Marker {i+1}",str(p),"text",'maxlength="120"')
        if t.kind != "box_plot":
            output += input_field("new_position","New marker position",t.minimum,"text",'maxlength="120"')+button("Add marker","course_add")
            output += remove_control(len(r.positions))
        if t.kind=="dot_plot":
            output += '<p>Repeated positions add repeated observations; they are not discarded.</p>'
    elif t.kind == "bars":
        if not t.histogram:
            output += '<p>Given source data: '+e("; ".join(f"{label}: {height}" for label,height in zip(t.labels,t.heights)))+'.</p>'
        output += f'<p>Set each bar height from 0 to {t.maximum}.</p>'
        output += bar_preview(ws)
        for i,label in enumerate(t.labels):
            output += input_field(f"height{i}",label,r.heights[i],"number",f'min="0" max="{t.maximum}"')
    elif t.kind == "sequence":
        output += f'<p>Start: {t.start}. Stop: {t.stop}. Step: {t.step}. Enter each term, separated by commas or spaces.</p>'
        output += input_field("sequence","Your sequence",", ".join(str(x) for x in r.sequence),"text",'maxlength="6000"')
    else:
        raise ValueError(f"No accessible controls for {t.kind}")
    return output+'</fieldset>'


def fraction_area_preview(ws: CourseWorkspace) -> str:
    task, response = ws.task, ws.response
    out = ('<svg class="graph" aria-hidden="true" focusable="false" viewBox="0 0 420 420">'
           '<defs><pattern id="paint1" width="8" height="8" patternUnits="userSpaceOnUse">'
           '<path class="gridline" d="M 0 8 L 8 0"/></pattern>'
           '<pattern id="paint2" width="8" height="8" patternUnits="userSpaceOnUse">'
           '<path class="gridline" d="M 0 4 H 8"/></pattern>'
           '<pattern id="paint3" width="8" height="8" patternUnits="userSpaceOnUse">'
           '<path class="gridline" d="M 0 4 H 8 M 4 0 V 8"/></pattern></defs>')
    for y in range(task.rows):
        for x in range(task.columns):
            color = response.cells.get((x, y), 0)
            out += (f'<rect class="sector pattern{color}" x="{10 + 400*x/task.columns}" '
                    f'y="{10 + 400*y/task.rows}" width="{400/task.columns}" height="{400/task.rows}"/>')
    return out + '</svg>'


def fraction_strip_preview(ws: CourseWorkspace) -> str:
    task, response = ws.task, ws.response
    out = ('<svg class="graph" aria-hidden="true" focusable="false" viewBox="0 0 640 160">'
           '<defs><pattern id="paint1" width="8" height="8" patternUnits="userSpaceOnUse">'
           '<path class="gridline" d="M 0 8 L 8 0"/></pattern></defs>')
    for y, parts in enumerate(task.strip_partitions):
        width = 600 / parts
        out += f'<text x="2" y="{45 + y*70}">{"AB"[y]}</text>'
        for part in range(parts):
            color = response.cells.get((part * task.columns // parts, y), 0)
            out += (f'<rect class="sector pattern{color}" x="{30 + part*width}" y="{20 + y*70}" '
                    f'width="{width}" height="50"/>')
    return out + '</svg>'


def circle_preview(ws: CourseWorkspace) -> str:
    r=ws.response
    out=f'<svg class="graph" aria-hidden="true" focusable="false" viewBox="0 0 160 {160*r.rows}">'
    out+='<defs><pattern id="paint1" width="8" height="8" patternUnits="userSpaceOnUse"><path class="gridline" d="M 0 8 L 8 0"/></pattern>'
    out+='<pattern id="paint2" width="8" height="8" patternUnits="userSpaceOnUse"><path class="gridline" d="M 0 4 H 8"/></pattern>'
    out+='<pattern id="paint3" width="8" height="8" patternUnits="userSpaceOnUse"><path class="gridline" d="M 0 4 H 8 M 4 0 V 8"/></pattern></defs>'
    for y in range(r.rows):
        cy=80+160*y
        for x in range(r.columns):
            a,b=math.tau*x/r.columns-math.pi/2,math.tau*(x+1)/r.columns-math.pi/2
            color=r.cells.get((x,y),0)
            if r.columns==1:
                out+=f'<circle class="sector pattern{color}" cx="80" cy="{cy}" r="65"/>'
            else:
                out+=f'<path class="sector pattern{color}" d="M 80 {cy} L {80+65*math.cos(a)} {cy+65*math.sin(a)} A 65 65 0 {int(b-a>math.pi)} 1 {80+65*math.cos(b)} {cy+65*math.sin(b)} Z"/>'
    return out+'</svg>'


def bar_preview(ws: CourseWorkspace) -> str:
    t,r=ws.task,ws.response
    width=500/len(t.labels)
    out='<svg class="graph" aria-hidden="true" focusable="false" viewBox="0 0 600 260">'
    out+='<path class="math-line" d="M 50 20 V 220 H 560"/>'
    out+=f'<text x="30" y="220">0</text><text x="30" y="25">{t.maximum}</text>'
    for i,height in enumerate(r.heights):
        x=50+i*width
        h=200*height/t.maximum
        out+=f'<rect class="marker" x="{x}" y="{220-h}" width="{width if t.histogram else width*.8}" height="{h}"/>'
        out+=f'<text x="{x+width/2}" y="245" text-anchor="middle">{i+1}</text>'
    return out+'</svg><p>Preview bars are numbered left to right in the same order as the labeled fields below.</p>'


def remove_control(count: int) -> str:
    if not count:
        return ""
    return ('<label for="remove">Point or marker to remove</label><select id="remove" name="remove">'
            +"".join(f'<option value="{i}">{i+1}</option>' for i in range(count))+'</select>'+button("Remove selected point or marker","course_remove"))


def plot_preview(ws: CourseWorkspace) -> str:
    t,r = ws.task,ws.response
    xmin,xmax,ymin,ymax = t.bounds
    def coords(x: int,y: int) -> tuple[float,float]:
        return 40+(x-xmin)*320/(xmax-xmin), 360-(y-ymin)*320/(ymax-ymin)
    output = '<svg class="graph" aria-hidden="true" focusable="false" viewBox="0 0 400 400">'
    for x in range(xmin,xmax+1):
        cx,_=coords(x,0)
        output += f'<path class="gridline" d="M {cx} 40 V 360"/><text x="{cx}" y="385" text-anchor="middle">{x}</text>'
    for y in range(ymin,ymax+1):
        _,cy=coords(0,y)
        output += f'<path class="gridline" d="M 40 {cy} H 360"/><text x="28" y="{cy}" text-anchor="end">{y}</text>'
    if t.reference_points:
        source = (*t.reference_points, t.reference_points[0]) if len(t.reference_points) > 2 else t.reference_points
        output += '<polyline fill="none" stroke="#667085" stroke-dasharray="6 4" stroke-width="2" points="'+\
                  " ".join(f"{coords(x,y)[0]},{coords(x,y)[1]}" for x,y in source)+'"/>'
        for i, (x, y) in enumerate(t.reference_points):
            cx,cy=coords(x,y)
            output += f'<circle fill="#667085" cx="{cx}" cy="{cy}" r="3"/><text x="{cx+6}" y="{cy+15}">{"ABCDEFGH"[i]}</text>'
    if (t.ordered or t.geometry) and not t.curve:
        points = list(r.points)
        if (t.closed or t.geometry) and points:
            points.append(points[0])
        output += '<polyline class="math-line" points="'+" ".join(f"{coords(x,y)[0]},{coords(x,y)[1]}" for x,y in points)+'"/>'
    for i,(x,y) in enumerate(r.points):
        cx,cy=coords(x,y)
        output += f'<circle class="marker" cx="{cx}" cy="{cy}" r="5"/><text x="{cx+6}" y="{cy-7}">{i+1}</text>'
    return output+'</svg><p>The labeled coordinate fields below are the text equivalent of this preview.</p>'


def line_preview(ws: CourseWorkspace) -> str:
    t,r=ws.task,ws.response
    def x(p: Fraction | int | float) -> float:
        return 20+(float(p)-t.minimum)*560/(t.maximum-t.minimum)
    out = '<svg class="number-line" aria-hidden="true" focusable="false" viewBox="0 0 600 130"><path class="math-line" d="M 20 85 H 580"/>'
    for n in range(t.minimum*r.denominator,t.maximum*r.denominator+1):
        pos=n/r.denominator
        out+=f'<path class="gridline" d="M {x(pos)} 78 V 92"/>'
    for label in number_axis_labels(t.minimum,t.maximum):
        anchor = "start" if label == t.minimum else "end" if label == t.maximum else "middle"
        out+=f'<text x="{x(label)}" y="115" text-anchor="{anchor}">{label}</text>'
    if t.kind=="box_plot" and len(r.positions)==5 and r.positions==sorted(r.positions):
        lo,q1,median,q3,hi=(x(p) for p in r.positions)
        out+=f'<path class="math-line" d="M {lo} 45 V 75 M {lo} 60 H {q1} M {q3} 60 H {hi} M {hi} 45 V 75 M {median} 45 V 75"/>'
        out+=f'<rect class="math-line" x="{q1}" y="45" width="{q3-q1}" height="30"/>'
    for i,p in enumerate(r.positions):
        if t.solution_relation:
            direction, endpoint = r.entries
            if direction in ("left", "right"):
                edge, inward = (20, 10) if direction == "left" else (580, -10)
                out += f'<path class="math-line solution-ray" d="M {x(p)} 85 H {edge} M {edge+inward} 77 L {edge} 85 L {edge+inward} 93"/>'
            if endpoint in ("open", "closed"):
                out += f'<circle class="ray-endpoint {endpoint}" cx="{x(p)}" cy="85" r="7"/>'
            else:
                out += f'<path class="math-line" stroke-dasharray="3 2" d="M {x(p)} 75 V 95"/>'
            continue
        cy = 66-12*sum(other==p for other in r.positions[:i]) if t.kind=="dot_plot" else 60
        out+=f'<circle class="marker" cx="{x(p)}" cy="{cy}" r="5"/><text x="{x(p)}" y="32" text-anchor="middle">{i+1}</text>'
    description = ('Your ray: ' + e(", ".join(r.entries)) + "; boundary positions: " + e(", ".join(map(str, r.positions))) + "."
                   if t.solution_relation else "Marker fields below list every position in this preview.")
    return out+'</svg><p>'+description+'</p>'


def story(game: BrowserGame) -> str:
    s=game.story
    if s is None:
        return '<p>No story is active. <a href="/">Choose a grade and world</a>.</p>'
    q=s.question
    out=f'<h2>{grade_name(s.grade)}: {e(s.title)}</h2><p>{e(s.story_line)}</p>'
    selection = ("This mission practices Grade 2 one-step word problems; it does not select skills adaptively."
                 if s.mission is not None else "Skills are chosen from your story and Academy evidence.")
    out+=f'<p>Chapter progress: {s.story_progress} of {s.chapter_length}. {selection}</p>'
    if s.mission_evidence_unavailable and not s.solved:
        out+='<p>Your earlier attempt is no longer available for a retry record. You can finish this step, but this response will not count as learning evidence.</p>'
    elif s.mission_answer_exposed and not s.solved:
        out+='<p>This step counts as assisted practice because its answer was explained earlier. A correct retry earns one star, not first-try credit.</p>'
    elif s.mission is not None and s.assisted and not s.solved:
        out+='<p>This step counts as assisted practice because help or an earlier saved attempt was used.</p>'
    out+=f'<p>Skill: {e(skill_label(q.grade, q.skill))}. Standard: {e(q.standard)}. Authored difficulty: {q.difficulty}.</p>'
    out+=f'<p>Practice selection: {e(s.selection_reason)}.</p>'
    if s.chapter_complete:
        out+=f'<h3>Chapter completed</h3><p>{e(s.world["finale"])}</p>'
    out+=f'<h3>Help the story move forward</h3><p class="question">{m(q.prompt)}</p>'
    if q.visual:
        try:
            description=describe_visual(q.visual)
            out+=f'<figure><img class="diagram" src="/diagram.png" alt="" width="1000" height="400"><figcaption>{m(description)}</figcaption></figure>'
        except ValueError as error:
            out+=f'<p role="alert">Diagram access limitation: {e(str(error))}. Please choose related Academy instruction with an educator.</p>'
    out+='<form method="post" action="/action">'+hidden("profile_context",game.profile_context)+hidden("question",s.question_id)
    out+='<fieldset><legend>Choose your answer</legend>'
    for choice in q.choices:
        out+=f'<label class="check"><input type="radio" name="answer" value="{e(choice,quote=True)}"'+(' disabled' if s.solved or choice in s.wrong_choices else '')+f'> {m(choice)}</label>'
    out+='</fieldset><div class="actions">'
    if not s.solved:
        out+=button("Check answer","story_answer")+button("Hint (counts as help)","story_hint")+button("Learn this concept (counts as help)","story_learn")
        if s.mission is None:
            out+=button("Try a different problem (no story penalty)","story_skip")
        if q.interaction or q.fraction_interaction:
            out+=button("Explore a math model (counts as help)","story_tools")
    else:
        out+=f'<p>Solution: {m(q.answer)}. {m(q.explanation)}</p>'+button("Start next chapter" if s.chapter_complete else "Continue story","story_next")
    out+='</div></form>'
    progress = game.learner.skills.get(ARRAY_SKILL)
    if s.grade == 2 and progress is not None and progress.diagnostics and progress.diagnostics[-1].status == "instruction":
        out+=form(game,"recommend","Open recommended equal-row practice",grade=2)
    return out


def workshop(game: BrowserGame) -> str:
    if game.story is None:
        return '<p>Open a model from its story question first.</p>'
    qid=game.story.question_id
    out='<p>Use number fields and buttons instead of dragging. This exploration is marked as assisted; it does not submit a story answer.</p>'
    if game.blocks:
        b=game.blocks
        out+=f'<h2>Base-ten construction</h2><p>Total value: {b.total}. Mat limit: {b.spec.maximum}.</p>'
        out+='<img class="diagram" src="/model.png" alt="" width="1000" height="400"><p>The labeled count fields below describe every block in the model.</p>'
        for unit in b.units:
            label={1:"ones",10:"tens",100:"hundreds"}[unit]
            out+='<form method="post" action="/action">'+hidden("profile_context",game.profile_context)+hidden("question",qid)+hidden("unit",unit)
            out+=input_field("count"+str(unit),f"Number of {label}",b.count(unit),"number",f'min="0" max="{b.spec.maximum}"')
            # Each independent form needs the common field name, but a unique label ID.
            out=out.replace(f'name="count{unit}"', 'name="count"')
            out+=button(f"Set {label} count","tool_count")
            if unit<max(b.units):
                out+=button(f"Group ten {label}","tool_group")
            if unit>1:
                out+=button(f"Split one of the {label}","tool_split")
            out+='</form>'
    elif game.strips:
        b=game.strips
        out+=f'<h2>Fraction strips</h2><p>Strip A {e(b.relation)} strip B.</p>'
        for row in (0,1):
            strip=b.strip(row)
            out+=f'<section><h3>Strip {"AB"[row]}: {m(strip.label)}</h3><p>'+", ".join("filled" if i<strip.numerator else "empty" for i in range(strip.denominator))+'.</p>'
            out+='<svg class="number-line" aria-hidden="true" focusable="false" viewBox="0 0 640 100">'
            for i in range(strip.denominator):
                out+=f'<rect class="{"marker" if i<strip.numerator else "math-line"}" x="{20+i*600/strip.denominator}" y="15" width="{600/strip.denominator}" height="60"/>'
            out+='</svg>'
            out+='<form method="post" action="/action">'+hidden("profile_context",game.profile_context)+hidden("question",qid)+hidden("row",row)
            out+=input_field(f"numerator{row}","Filled pieces",strip.numerator,"number",f'min="0" max="{strip.denominator}"')
            out=out.replace(f'name="numerator{row}"','name="numerator"')
            out+=button("Set filled pieces","tool_count")+f'<label for="denominator{row}">Equal parts in this strip</label><select id="denominator{row}" name="denominator">'
            out+="".join(f'<option value="{d}"'+(' selected' if d==strip.denominator else '')+f'>{d}</option>' for d in b.spec.denominators)
            out+='</select>'+button("Repartition without changing the amount","tool_parts")+'</form></section>'
    else:
        out+='<p>No exploration mat is active.</p>'
    return out+'<p><a href="/story">Return to the unchanged story question</a></p>'


def expeditions(game: BrowserGame) -> str:
    out='<p>Optional locations and collectibles celebrate demonstrated independent understanding and application. All ordinary lessons stay open.</p>'
    for location in LOCATIONS:
        unlocked=game.expeditions.unlocked(location)
        out+=f'<section><h2>{grade_name(location.grade)}: {e(location.name)}</h2><p>{e(location.intro)}</p>'
        out+=f'<p>Collectible: {e(location.collectible)}. Status: {"unlocked" if unlocked else "not yet unlocked"}.</p>'
        out+=form(game,"story_start",f"Visit {location.name}",grade=location.grade,location=location.key) if unlocked else f'<p>Demonstrate independent understanding in {location.required} skills in this grade to unlock this optional location.</p>'
        out+='</section>'
    return out


def profiles(game: BrowserGame, grade: int) -> str:
    from web_access import teacher_controls
    learners = game.classroom.profiles()
    out = ('<p>One learner is active at a time for all tabs. Saved progress and accessibility preferences stay separate. '
           'Use nicknames rather than full names. Local files are not encrypted; desktop player selection does not require a PIN.</p>'
           '<h2>Local learners</h2><ul>')
    for learner in learners:
        out += f'<li>{e(learner.name)}'
        if learner.error:
            out += f': could not load ({e(learner.error)}).'
        if learner.notice:
            out += f' <strong>{e(learner.notice)}</strong>'
        out += '</li>'
    out += '</ul>' + teacher_controls(game.profile_context, learners)
    out += '<h2>Teacher overview of saved evidence</h2>' + grade_filter(grade, "/profiles")
    out += ('<p>Numbers are saved observations for the selected grade, not grades or certified mastery. '
            'Story questions and Academy attempts have different denominators. For details, select a learner and open Learning report.</p>'
            '<div class="spatial" role="region" aria-label="Classroom evidence table" tabindex="0"><table><caption>Saved learner evidence for ' + grade_name(grade) + '</caption>'
            '<thead><tr><th scope="col">Learner</th><th scope="col">Story questions</th>'
            '<th scope="col">Story unaided first successes</th><th scope="col">Academy attempts</th>'
            '<th scope="col">Lessons with current independent evidence</th>'
            '<th scope="col">Lessons with current application evidence</th></tr></thead><tbody>')
    for learner in learners:
        try:
            if learner.error:
                raise ValueError(learner.error)
            store, data, _ = game.classroom.load(learner.identifier)
            story = LearnerProfile.from_data(data["learning"])
            course = CourseProgress.from_data(data["course"])
            engine = LearnerIntelligence(story, course, tuple(game.lessons.values()))
            attempts, independent, application = engine.course_summary(grade)
            skills = [progress for key, progress in story.skills.items() if CATALOG[key].grade == grade]
            questions = sum(progress.questions for progress in skills)
            unaided = sum(progress.independent_correct for progress in skills)
            notice = f' ({e(store.notice)})' if store.notice else ""
            out += (f'<tr><th scope="row">{e(learner.name)}{notice}</th><td>{questions}</td><td>{unaided}</td>'
                    f'<td>{attempts}</td><td>{independent}</td><td>{application}</td></tr>')
        except (SaveError, ValueError, KeyError) as error:
            out += f'<tr><th scope="row">{e(learner.name)}</th><td colspan="5">Unable to load saved evidence: {e(str(error))}</td></tr>'
    return out + '</tbody></table></div>'


def parent(game: BrowserGame, grade: int) -> str:
    engine=game.intelligence()
    plan=engine.next_action(grade,time.time())
    attempts,independent,application=engine.course_summary(grade)
    fresh,first,unaided=engine.fresh_summary(grade)
    out=grade_filter(grade,"/parent")+f'<h2>{grade_name(grade)} evidence</h2><p>Recommended next step: {e(plan.reason)}</p>'
    out+=form(game,"recommend","Open recommended activity",grade=grade)
    out+=f'<dl><dt>Academy recorded attempts</dt><dd>{attempts}</dd><dt>Lessons with current independent evidence</dt><dd>{independent}</dd><dt>Lessons with current application evidence</dt><dd>{application}</dd>'
    out+=f'<dt>Fresh-form first responses</dt><dd>{fresh}</dd><dt>Fresh-form first correct responses</dt><dd>{first}</dd><dt>Fresh-form first correct without help</dt><dd>{unaided}</dd></dl>'
    reports=game.learner.report(grade,time.time()) if grade<9 else []
    out+='<h3>Story skill evidence</h3>'
    for report in reports:
        p=report["progress"]
        if not p.attempts:
            continue
        out+=f'<details><summary>{e(report["spec"].label)}: {e(report["status"])}</summary><p>{p.attempts} attempts. First-attempt correct: {p.first_correct}/{p.questions}. '
        readiness=f'{report["readiness"]:.0%}' if report["readiness"] is not None else "not estimated"
        out+=f'Unaided first successes: {p.independent_correct}/{p.questions}. Active response time: {p.seconds:.0f} seconds. This is descriptive, not a speed score.</p>'
        out+=f'<p>Authored difficulty: {p.level}/{report["spec"].max_difficulty}. Readiness estimate: {readiness}. '
        out+=f'Delayed retention: {p.retention_passes}/{p.retention_checks} passed. Recommendation: {e(report["recommendation"])}</p>'
        evaluation=p.evaluate_evidence()
        out+=f'<p>Practice selection uses {evaluation.recent_independent}/{evaluation.recent_distinct} recent and {evaluation.earlier_independent}/{evaluation.earlier_distinct} earlier distinct examples answered independently. '
        out+=f'Sample weight: {evaluation.confidence:.0%}; this is not a probability of mastery. {evaluation.unretained_questions} older questions lack retained details.</p>'
        if report["trend"] is not None:
            out+=f'<p>Recent first-attempt accuracy change: {report["trend"]:+d} percentage points. This is descriptive, not a controlled learning-outcome evaluation.</p>'
        if p.errors:
            out+='<p>Recorded misconception tags: '+e("; ".join(f"{key}: {count}" for key,count in p.errors.items()))+'.</p>'
        if p.diagnostics:
            out+='<p>Array follow-up: '+e(STATUS_TEXT[p.diagnostics[-1].status])+' This is not a diagnosis or proof of improvement.</p>'
        for evidence in [item for item in p.recent if any(not response.correct for response in item.responses)][-3:]:
            out+=f'<p>Recent mistake: {m(evidence.prompt)}. Responses: '+m("; ".join(response.answer for response in evidence.responses if not response.correct))
            out+=f'. Solution: {m(evidence.solution)}. {m(evidence.explanation)}</p>'
        out+='</details>'
    out+='<h3>Academy activity and recent mistakes</h3>'
    for l in game.lessons.values():
        if l.grade!=grade:
            continue
        records=[(s,game.course.evidence(l,s)) for s in TASK_STAGES]
        episode = game.course.operation_episode(l)
        if not any(r for _,r in records) and episode is None:
            continue
        out+=f'<details><summary>{e(l.title)}: {e(game.course.status(l))}</summary><ul>'
        for stage,record in records:
            if record:
                out+=f'<li>{STAGE_NAMES[stage]}: {record.successes}/{record.attempts} correct; {record.assisted_attempts} assisted. '
                if record.last_mistake:
                    out+=f'Recent mistaken response: {e(record.last_mistake)}. '
                out+='</li>'
        out+='</ul>'
        if episode is not None:
            out+='<p>Academy follow-up: '+e(diagnostic_text(episode))+'</p>'
            if episode.transfers:
                out+='<p>'+e(transfer_summary(episode))+'</p>'
        out+=f'<a href="{e(lesson_url(l.id,context=game.profile_context),quote=True)}">Review this concept</a></details>'
    return out+'<p>Story accuracy and Academy-form evidence have different denominators. These are local observations, not a diagnosis or externally validated mastery certificate.</p>'


def help_page() -> str:
    return ('<h2>Keyboard, touch and pointer</h2><ul><li>Tab and Shift+Tab move between controls in reading order. '
            'The focus outline shows your position.</li><li>Enter activates links and buttons. Space activates buttons and checkboxes; arrow keys change native radio buttons and selects.</li>'
            '<li>There are no precision-drag or rapid-click requirements. Numeric fields edit constructions directly.</li>'
            '<li>Escape closes an open explanation disclosure when focus is inside it; it never exits your lesson.</li>'
            '<li>All essential activity controls work without JavaScript. JavaScript improves feedback focus, optional read-aloud, and visible-time estimates.</li></ul>'
            '<h2>Taking your time</h2><p>No timed answers, penalties for slow responses, lives, flashing celebrations, or autoplay speech. '
            'Navigation, hints and mistakes follow predictable routines. Hints count as assistance, never a punishment.</p>'
            '<p>If a representation is not usable, choose Try a different problem without an added answer attempt, reward or loss of story progress. '
            'You can also open related Academy instruction; ordinary lessons are never locked.</p>'
            '<h2>Screen readers and mathematics</h2><p>Questions, labeled answer groups, feedback headings and native forms have document semantics. '
            'Numeric fractions use MathML. Diagrams include textual givens; model constructions use labeled fields and tables. '
            'Exact angle measurement still needs an adapted measuring tool. Nonvisual mathematical equivalence needs educator review.</p>'
            '<h2>Standards and remaining testing</h2><p>WCAG 2.2 AA is a design target, not a claim of certified compliance. '
            'Real NVDA, Narrator, ChromeVox, switch access and learner testing remain required. '
            'This interface does not replace individualized school accommodations. The legacy Pygame interface is not screen-reader accessible.</p>'
            '<h2>Privacy and devices</h2><p>This interface makes no external resource or speech-service requests. Optional read-aloud selects only browser-reported local voices. '
            'Windows can run the Python server offline. Chromebook access requires an allowed Linux environment or a trusted-network host; '
            'a managed Chromebook may not support Linux. Local files are not encrypted, and desktop player selection does not require a PIN.</p>')
