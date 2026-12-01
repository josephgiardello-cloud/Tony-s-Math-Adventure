# Tony's Math Adventure

A story-driven K–8 math game and the math counterpart to Tony's Typing Tutor. This repository is intentionally independent: it does not import from or write to the typing tutor project.

## What's in the game

- **Nine illustrated worlds, one per grade**, each with its own full-HD background and character companion:

  | Grade | World | Companion | Common Core domains practised |
  |---|---|---|---|
  | K | Dino Valley | Dot the triceratops | Counting & Cardinality, Operations & Algebraic Thinking, Number & Operations in Base Ten, Measurement & Data, Geometry |
  | 1 | Safari Sunrise | Leo the lion cub | OA (within 20, the equal sign), NBT (to 120, tens & ones), MD (length, time, data), Geometry |
  | 2 | Busy Town | Rosie the raccoon | OA (word problems, odd/even, arrays), NBT (to 1000), MD (length, time, money, graphs), Geometry |
  | 3 | Pirate Cove | Captain Polly the macaw | OA (multiply/divide), NBT, Fractions (NF), MD (time, graphs, area, perimeter), Geometry |
  | 4 | Robot Workshop | Bolt the robot | OA (factors, patterns), NBT (to 1,000,000), NF (equivalence, decimals), MD (conversions, angles), Geometry |
  | 5 | Dragon Castle | Ember the dragon | OA (expressions), NBT (decimals), NF (all operations), MD (volume), Geometry (coordinate plane) |
  | 6 | Deep Sea Lab | Dr. Inkwell the octopus | Ratios & Proportions, Number System, Expressions & Equations, Geometry, Statistics |
  | 7 | Volcano Temple | Juniper the fox | Ratios & Proportions, rational numbers, equations & inequalities, Geometry, Statistics & Probability |
  | 8 | Star Voyage | Captain Nova | Irrationals, exponents & scientific notation, linear equations & systems, Functions, Geometry, Statistics |

- **Standards-aligned questions.** Each grade has its own module in `curriculum/` with 21–35 skills (233 in total). Every skill is tagged with its Common Core State Standards for Mathematics (CCSS-M) code, and the code appears on the question card. Every cluster in each grade has at least one skill, and the tests enforce this along with grade-level rules: no negative numbers before grade 6, no fraction notation before grade 3, and number sizes that fit each grade.

- **Math Academy.** A separate, openly accessible course has **356 authored lessons**: one for each of the **287 K–8 CCSS-M leaf expectations**, nine enrichment investigations, and 60 Algebra I targets organized into the original Appendix A's five units. Every lesson has discovery, instruction, a worked example, and four in-game assessment tasks. This is an instructional expansion, **not proof of a complete curriculum**; the audit records remaining scope limits.

- **Adaptive practice.** Persistent evidence replaces the shuffled skill deck. The scheduler balances new skills, concepts needing support, and due reviews, and avoids the last three selected skills. It samples fresh examples to avoid recent identical questions and, where available, alternate question structures. The card explains the selection and shows the authored difficulty level.

- **Unified next steps.** Story and Academy evidence now jointly select instruction, guided support, unaided checks, application, review or varied story practice. **Next learning step** launches the recommendation; ordinary story scheduling also responds to related Academy difficulties and due reviews. Source scores remain separate rather than becoming an invented combined mastery percentage.

- **Adaptive arithmetic foundations.** Nine K–2 addition/subtraction skills now have three authored levels, picture/block and equation representations, prerequisite links and targeted retry clues. Difficulty changes the mathematics, including missing parts, crossing ten and regrouping, rather than only changing the random numbers.

- **Interactive base-ten blocks.** The K–2 adaptive place-value pilot includes a **Blocks** workmat. Add, remove, drag, split and regroup ones, tens and hundreds, with keyboard alternatives. Trading preserves the number; building is capped at 19, 99 or 999 for the question's grade. Opening the workmat counts as guided help, not unaided evidence.

- **Interactive fraction strips.** Five Grade 3–4 skills offer a **Fractions** workshop. Build amounts from zero to one whole, compare aligned strips, and repartition to show equivalence. Amounts and comparisons use exact rational arithmetic; opening the workshop counts as guided help.

- **Optional guided lessons.** The K–2 place-value pilot and matching Grade 1–2 arithmetic questions have a **Learn** button: watch a worked delivery example, build the steps yourself, then try a fresh independent problem. Arithmetic covers making ten, subtracting through ten, and regrouping to add/subtract. Lessons can be read aloud, paused and replayed; they never award mastery or stars just for clicking through.

- **Story chapters.** Every correct answer moves the story forward one beat. Six beats finish a chapter, which ends with a finale and a 1–3 star rating.
- **Optional expeditions and collectibles.** Each world has three named mission locations, unlocked after 1, 2 and 3 learning marks in that grade. New marks require understanding **and application**, not stars or chapter completion; existing marks remain permanent. Each unlocked route includes a collectible souvenir and a new six-beat story using the world's existing illustrated scenery. All grades and ordinary lessons stay available.
- **Kid-friendly play.** Big multiple-choice buttons and two tries per question, with no timers or lives. Picture visuals cover counting, ten frames, base-ten blocks, coins, clocks, rulers, fractions, number lines, graphs, angles, shapes and coordinate grids. You earn 3 stars on the first try and 1 on the second. A friendly explanation appears when an answer is revealed.
- **Hints and read-aloud.** The hint button asks the companion for a clue. Kindergarten and Grade 1 questions are read aloud automatically, and the speaker button reads any question on demand. The narrator is a natural-sounding neural female voice (Microsoft "Ava", via [edge-tts](https://github.com/rany2/edge-tts)), and math is spoken in words, so "3/4" is read as "3 fourths" and "x²" as "x squared".
  - The neural voice needs an internet connection the first time each line is spoken. The question text is sent to Microsoft's online speech service, and the audio is then cached in `~/.cache/tonys_math_adventure/tts/` so repeats play offline.
  - Without a connection, the game falls back to the computer's built-in female voice (Windows Zira, macOS Samantha).
  - To choose a different neural voice, set the `TONY_TTS_VOICE` environment variable, for example `en-US-JennyNeural` or `en-GB-SoniaNeural`.
- **Parent report.** Click **Parent report** on the world-selection screen (or press **P**). Browse each grade and skill for first-attempt accuracy, unaided success, attempts, response time, readiness estimates, retention checks, recent mistakes with explanations, and recommended practice. No results are invented for unpractised skills.
- World ratings and learning evidence are saved locally to `~/.tonys_math_adventure.json`.
- The game renders at 1920×1080 and scales to any window size; **F11** toggles fullscreen.

## Run

Python 3.10 or newer is recommended.

```bash
python -m pip install -r requirements.txt
python math_adventure.py
```

On Windows, use `py` if `python` is not on your PATH.

## Controls

Everything can be played with the mouse or a touchscreen. Keyboard shortcuts:

- **Arrow keys + Enter**: pick a world
- **1–4**: choose an answer
- **Enter / Space**: next question or continue
- **H**: hint · **R**: read the question aloud · **M**: mute
- **B**: open Blocks when available on an unanswered place-value question
- **L**: open Learn when available on an unanswered place-value or arithmetic question
- **F**: open Fractions when available on an unanswered fraction question
- **F11**: fullscreen · **Esc**: go back or quit
- **P** on world selection: parent report. In the report, **Up/Down** selects a skill, **Left/Right** changes pages, and **Page Up/Page Down** changes grades.
- **E** on world selection: expeditions and the souvenir collection. **Left/Right** selects a location, **Page Up/Page Down** changes grades, **Enter** visits, **P** starts ordinary practice in that grade, and **Esc** returns to worlds. Mouse buttons provide the same actions.
- **C** on world selection: Math Academy. It is also available from the parent report.
- **N** on world selection or the parent report: launch the next learning step for that grade. In the parent report, **S** launches the selected story skill's next step. The Academy catalog also has a **Next learning step** button, respecting its selected core, enrichment or Algebra I route.

### Inside Math Academy

Choose **Core course**, **Enrichment**, or **Algebra I**. All grades, lessons and advanced routes are open; stars and readiness never lock them. Algebra I has five browsable units, with shared standards using the same local lesson evidence.

- Catalog: **Up/Down** selects a lesson; **Left/Right** changes routes; **Page Up/Page Down** changes grades; **Home/End** changes Algebra units; **Enter** starts.
- Lessons: **F5/F6** changes instructional stages, **F2** gives a hint, **F3** checks, **F4** toggles evidence, and **Esc** returns to the catalog. After a successful check, **Enter** continues. Reading pages scroll with the wheel or **Up/Down**.
- Entry tasks accept typed responses or the on-screen number, alphabet and symbol keyboards. **Tab** changes fields. Numeric equivalence is exact, including fractions; symbolic expressions require the requested form rather than unrestricted algebraic equivalence.
- Paint tiles or equal circle sectors; drag to paint, or use **Arrows**, **Enter**, and **Tab** for position, painting and color. On partition tasks, **+/-** changes columns/sectors and **Page Up/Page Down** changes rows/wholes. Changing a partition clears its paint.
- On graphs and number lines, click/drag, or move with **Arrows**, place with **Enter**, and remove with **Backspace**. Some number-line tasks require choosing partitions with **+/-**. Geometric constraints accept alternative valid integer-grid constructions. Linear/quadratic graphs accept sufficient points on the same function and draw the continuous curve.
- Data tasks include repeated-observation dot/line plots, contiguous histograms and five-marker box plots. Box-plot **Up/Down** selects a marker and **Left/Right** moves it. Bar charts use **Left/Right** to select a bar and **Up/Down** to change its height.
- Reasoning cards use mouse selection or **1–8**. Order tasks require the complete argument in order; selection tasks require every correct claim and no incorrect ones. Counting tasks require every term, including the displayed start and endpoint.

The **1,424 assessment tasks are fixed authored examples**, with different tasks across the four assessment stages; reopening does not generate a fresh question. Hints, checks, first-check unaided success, recent mistakes and delayed checks are saved separately from story readiness. A hint survives closing/restarting before submission, and retries cannot manufacture first-attempt success. **Evidence** displays those records and the lesson's scope note; unpracticed results are never invented.

A delayed check requires unaided independent and application success, then at least a day since the latest lesson study, hint or task attempt. An early check is practice and resets that delay. Passing an example never certifies a standard or awards story stars. Combined independent/application evidence can earn a permanent expedition mark under the rules below. Unsubmitted constructions are not saved. Course response duration and separate learning-time totals are not currently measured.

Academy tasks and responses stay local and do not invoke online narration. They work offline once the game dependencies are installed. Existing story narration still has the network behavior disclosed above.

### Inside the Blocks workmat

- Click **Add** or drag from it into the matching column to create a block.
- Drag an existing block into the neighboring larger place to trade ten smaller blocks for one larger block. Drag into the neighboring smaller place to split one into ten. The mat explains unavailable trades without changing the number.
- Drag to **Remove a block** to remove that block, or click the button to remove one from the selected column.
- **Left/Right / Tab**: select a place · **Enter / Space**: add · **G**: group ten · **S**: split one · **Delete / Backspace**: remove one.
- **R**: reset the starting blocks · **C**: clear · **Page Up/Page Down** or the column's arrow buttons: page through large decompositions.
- **Esc** or **Back to puzzle** closes only the workmat. Puzzle-answer shortcuts are blocked while it is open. The mat is retained if reopened on the same question, but discarded for a new question or a new game session. Unfinished drags are cancelled on focus loss, resizing or fullscreen changes.

The starting blocks represent the full number in the question, even when the question asks for just one digit's value. This is a separate exploration mat: its displayed total is not an answer submission, it does not change the question, and manipulating it does not award stars or learning evidence. Because the mat provides help, opening it before the first answer marks that answer as assisted; focused time exploring it is included in response time. Star/story rules are unchanged.

### Guided lessons

Click **Learn** or press **L** on the authored K/Grade 1 **Tens and Ones** or Grade 2 **Place Value to 1000** questions. Lessons are optional; they do not automatically interrupt the story.

1. **Discover:** the companion needs help bundling supplies for a delivery.
2. **Demonstrate:** advance through two worked steps showing that regrouping preserves value. Grade 1 explains tens' digit values; Grade 2 explains hundreds, tens and ones.
3. **Guided practice:** use the same draggable workmat to build the requested grouping. The correct total alone is insufficient: each place must contain the requested number of blocks. **Check my blocks** gives help until the grouping is correct.
4. **Independent practice:** **Try on my own** replaces the pending puzzle with a new problem on the same skill at its current adaptive difficulty. Its represented number differs from both lesson examples and the pending question. Normal hints, stars and story rules then apply.

**Arithmetic lessons** use this same flow with two or three checked guided steps:

- **Make ten / subtract through ten:** Grade 1 **Word Problems Add**, **Word Problems Subtract**, and **Add and Subtract 20** at level 3; Grade 2 **Add and Subtract 20** at level 2. Learn appears on result-unknown questions that cross ten, not on easier facts or missing-part questions.
- **Regroup to add / subtract:** Grade 2 **Add Within 100** and **Subtract Within 100** at level 3. Children add tens and ones separately and trade ten ones, or split a ten before removing ones and tens.

Each arithmetic lesson uses fixed worked and guided examples; these can coincide with a pending question, which is marked assisted when Learn opens. Every guided step checks the exact block counts, so the final total alone cannot skip an earlier step. The fresh arithmetic check keeps the skill, current difficulty, operation and strategy, but excludes both taught facts (including swapped addends), the pending fact, and all displayed lesson-mat totals and the pending result. If no suitable fresh problem can be generated, the lesson stays open with explicit retry feedback; it does not reuse an example as assessment. Arithmetic lessons do not add a free Blocks workshop to arithmetic questions.

**N** checks/continues; **Read / V** reads the current step using the existing narrator; **Replay / Home** restarts the lesson; **Pause lesson / Esc** returns to the pending puzzle. During guided work, use the Blocks controls above; **Enter** adds a block, rather than skipping the task. Before guided work and after checking, Enter continues instead.

Lessons preserve their current stage and mat if reopened on the same question. They reset for a new question, leaving the world or restarting the app; lesson completion is not saved or treated as mastery. Opening a lesson marks the pending question assisted if subsequently answered, but the fresh post-lesson problem starts unaided. Already-recorded mistakes are retained. The immediate post-lesson problem is not a delayed-retention check; normal adaptive review scheduling still applies.

Lesson time is excluded from question response time and is not separately recorded in the parent report. Lesson actions never create assessment evidence, change difficulty or advance the main story. Read-aloud uses the same optional online speech service and caching described above; muting prevents lesson speech.

### Inside the Fractions workshop

Available on Grade 3 **Unit Fractions**, **Equivalent Fractions** and **Compare Fractions**, and Grade 4 **Equivalent Fractions** and **Compare Fractions**.

- Both strips represent the same-sized whole, aligned with the whole reference bar. Click or drag along either strip to build an amount; release on that strip to commit it. An unfinished or cancelled drag does not change the stored amount.
- **Equal parts** buttons split or combine the parts **without changing the amount**. For example, `1/2` becomes `2/4` when choosing four parts. An impossible exact repartition, such as thirds for `1/2`, gives an explanation instead of rounding or changing the value. Grey buttons still explain why a trade is unavailable.
- To build a different fraction, select its strip, **Clear** it, choose its denominator, then shade the desired amount. The comparison updates immediately.
- **Check my match** checks for equal lengths with different denominators. It is guided feedback, not an assessment submission, and awards no stars or mastery.
- **Up/Down / Tab**: select strip A or B · **Left/Right**: remove/add one shaded part · **[ / ]**: choose the previous/next exact partition.
- **Enter / Space**: check equivalence · **C / Delete / Backspace**: clear the selected strip · **R**: restore both starting strips · **Esc**: close only the workshop.

The question supplies explicit fraction metadata, not values guessed from its wording. Comparison questions initialize both operands; equivalence questions initialize the source and an empty target strip. Grade 3 offers partitions into 1, 2, 3, 4, 6 or 8 parts. Grade 4 also offers the partitions needed by its authored equivalence targets, up to 32. Not every denominator is selectable.

The mat is retained on reopening the same question and discarded for a new question, leaving the world or restarting. Focus loss, resizing and fullscreen changes cancel pending drags. Opening the workshop marks the pending question assisted, so its answer cannot count as unaided success; normal answer stars and story rules are unchanged. Like the free Blocks workmat, focused exploration time is included in question response time. No workshop activity alone creates assessment evidence. This milestone does not add fraction lessons, arithmetic, mixed numbers or improper fractions.

## How adaptive learning works

- **Evidence, not stars:** each answered question records its first response, any retry, hint use before answering, difficulty, representation, prompt, correct solution, explanation and response time. A first miss is saved even if the player leaves before retrying. Changing grades or restarting does not erase the learner profile.
- **Readiness is an estimate, not certified mastery:** the displayed percentage is `(1 + unaided first-response successes) / (2 + questions)` over the latest 24 questions for that skill. Unpractised skills display `--`. Hint-, workmat- or lesson-assisted answers and successful retries are not counted as independent success. Lifetime first-attempt accuracy remains separate and can include assisted answers.
- **Demonstrated readiness** needs at least eight questions, an estimate of at least 80%, four independent successes at the highest authored level, and three recent independent successes. This is a transparent heuristic, not a standardized test or a calibrated probability of mastering a standard.
- **Delayed retention:** an independent success initially schedules a review after one day; a miss or assisted result schedules a revisit after ten minutes. A retention check requires demonstrated readiness and at least a day since the previous answered question. Successful delayed checks space reviews to 3, 7, 14 and then 30 days; a failed check resets that spacing. Nothing waits on screen or penalizes the child for taking time.
- **Authored adaptive pilot:** Kindergarten **Tens and Ones**, Grade 1 **Tens and Ones**, and Grade 2 **Place Value to 1000** have three real difficulty levels and alternating blocks/word representations. After five independent successes in the last six questions at a level, including the last three, the next problem can step up. Two recent questions without independent success step the level down. Kindergarten progresses through teen numbers; Grade 1 expands from smaller two-digit numbers to digit values; Grade 2 expands hundreds and then tests digit values.
- **Prerequisites and error tags are explicit:** that pilot links Grade 2 place value to Grade 1 tens/ones, then Kindergarten tens/ones and making ten. Struggling players can practise a lower-grade foundation without leaving their chosen story world. Specific authored wrong choices tag reversed tens/ones, omitted tens, or place-value confusion. Other errors stay unclassified; the engine does not infer a misconception from every wrong answer.
- **Arithmetic expansion:** the nine skills below use the same promotion, step-down, assistance and delayed-review rules. They alternate authored pictures (or starting-number blocks) with equations, with explicit structure tags for available formats. Prior saved evidence is preserved; higher authored levels still need new evidence before readiness can be demonstrated.

  | Skills | Level 1 | Level 2 | Level 3 |
  |---|---|---|---|
  | K Add Within 10; Subtract Within 10 | Results/starting wholes within 5 | Within 10 | Missing change/part within 10 |
  | K Fluency Within 5 | Within 3 | Within 5 | Missing change/part within 5 |
  | Grade 1 Word Problems Add; Word Problems Subtract; Add and Subtract 20 | Within 10 | Teen-number facts without crossing ten | Facts crossing ten, within 20 |
  | Grade 2 Add and Subtract 20 | Within 10 | Facts crossing ten | Missing facts crossing ten |
  | Grade 2 Add Within 100; Subtract Within 100 | Multiples of ten | Two-digit calculations without regrouping | Carry or trade a ten |

  Zero facts are included in the K progressions; an empty ten frame represents an empty whole rather than a blank diagram. Arithmetic block diagrams show only the starting operand, not the result. Matching Grade 1–2 strategy questions offer the optional Learn lessons described above, but not a free Blocks workshop.

  Explicit foundations connect counting to K operations, K operations/making ten to Grade 1 practice, and Grade 1 arithmetic/place value to Grade 2 practice. Foundations are revisited when recent answers indicate support is needed; they are not hard locks on unexplored skills. Tagged distractors can give specific retry clues about the operation, unchanged starting amounts, missing parts or regrouping. These are possible strategy signals, not diagnoses: correct answers, filler distractors and values matching conflicting error categories do not receive an arithmetic error tag. Repeated tags appear in the existing parent report.

- **Other skills** still have persistent readiness and review scheduling, but remain single-level generators without an authored prerequisite graph or misconception taxonomy. The parent report says so. Legacy template detection is best-effort; genuinely different representations cannot be invented safely when a skill has only one format.
- **Time is descriptive only:** recorded response time counts focused problem time before submitted answers, including reading/thinking and retry clues. Intros, lessons, completed-answer feedback and unfocused windows are excluded; time before an unanswered attempt is not saved. It does not measure attention or affect difficulty or readiness. Improvement compares the latest four unaided first responses with the preceding four, when eight exist.

There is one shared local learner profile, not separate student accounts. Lifetime totals are retained, alongside the latest 24 answered questions per skill; the report shows the two most recent wrong responses. Learning evidence is not uploaded. The existing neural narration still sends spoken question text to Microsoft as disclosed above; explicit offline speech controls are not part of this milestone.

### Combining sources without inflating results

The orchestration layer uses the audit's explicit **related-practice links**, not a blanket assumption that a parent standard tag fulfills every child expectation. Recent story support needs lead to authored foundations or guided instruction. Current failed, hinted or assisted Academy checks lead to guidance and then a retry; due delayed checks are revisited, and unaided independent checks lead to application. Completed fixed checks can lead back to varied story examples. Algebra I recommendations begin in the first Appendix A unit, not alphabetical standard-code order.

The parent report shows story accuracy/readiness and Academy attempt, independent-check and application-check totals separately, including Academy-only expectations in grade totals. Its selected-skill panel explains the related evidence and actionable recommendation. Advanced Academy records remain available through its Evidence view. A fixed-task retry is never added to story accuracy or described as a new independent example. There is no calibrated cross-source mastery score, automatic misconception diagnosis, or new prerequisite graph for all 356 lessons.

### Shared visual mathematics

Blocks, fraction strips and Academy construction/graph workspaces now share display-independent representation adapters and exact rational axis/grid transforms. Number-line snapping, fraction partitions, cell placement and Cartesian input use the same coordinate machinery across lessons and grades. Existing grade limits, value-preserving trades and keyboard alternatives remain in force. This refactoring does not introduce freehand drawing, unrestricted geometric constructions or additional question formats.

## Save reliability

The version-5 save schema preserves existing stars, world ratings, learning evidence, Academy records and permanent expedition marks. Version-1 through version-4 saves migrate without inventing answered questions, marks or course results. Existing marks are grandfathered; story readiness alone no longer creates new ones. Academy records now explicitly retain whether the latest response was assisted. Older records with any assisted attempts are conservatively treated as needing a new unaided check for current decisions, because the old format did not retain that flag. Their attempt/history totals are preserved.

Saves are written after answers and recorded course activity using a temporary file in the same directory, flushed and atomically replaced. The previous valid save is kept at `~/.tonys_math_adventure.json.bak`. Changed course tasks invalidate only the evidence tied to their old content fingerprints, not already-earned rewards.

If the main save is damaged, the game can recover the backup and shows a warning. If neither copy is valid, practice can continue in memory but saving is disabled so the damaged files are not silently replaced. Saves from a newer schema are also protected from overwrite. Write failures are logged and shown on screen; they are not reported as success.

## Expeditions and the collection

Click **Expeditions** on world selection or press **E**. Browse all nine grades, preview each mission and souvenir, and visit any unlocked location. **Play this grade** always starts ordinary practice, even with no marks. Locked routes explain how many more marks are needed.

- A new mark represents a distinct **core leaf target** with an unaided Academy application check **and either** demonstrated readiness in explicitly related story practice **or** an unaided Academy independent check. Academy-only targets can therefore earn marks without a legacy generator. Story readiness retains its highest-authored-level requirements.
- Because Academy examples are fixed, reward checks must be unaided on their first attempt, or recovered through a genuine unaided delayed-retention check after successful independent and application practice. Immediate retries, revealed help and early reviews cannot manufacture eligibility. Current failed, pending-help or assisted nonguided checks require support before a new mark.
- New marks count in the **target's grade**. Multiple story skills related to the same target cannot farm it. Already-earned legacy skill marks remain permanent, and their tagged standards/children cannot also earn duplicate target marks. A later mistake or failed retention check does not revoke any earned mark, location or souvenir. Normal review scheduling continues.
- The first, second and third distinct marks in a grade unlock that world's three locations and their souvenirs. Each souvenir is earned once at the unlock milestone, not for entering or replaying a mission. Stars, retries, assisted answers, lesson clicks and completed chapters alone cannot earn a mark.
- Visiting starts a separate optional six-step story with normal adaptive questions, hints, stars and chapter-rating rules. The selected location appears in its introduction, play header and finale; completing it returns to the route browser. These are authored narrative missions, not new free-roaming environments or 27 new backgrounds.
- Unlocks and the collection are saved locally with the learner profile. The active mission's position is not checkpointed, like ordinary in-progress chapters; re-entering starts that mission again. Existing world stars and ratings still include completed mission chapters. Save warnings also apply to expedition progress: if saving fails, new rewards remain temporary until a write succeeds.

## Full standards audit and advanced-program scope

See [the full curriculum audit](CURRICULUM_AUDIT.md) for all **229 numbered CCSS-M K–8 standards, expanded into 287 leaf expectations**, plus all eight Mathematical Practices in every grade. The independent standards inventory is not generated from question tags. Each leaf distinguishes legacy practice mappings/gaps from Academy response modes and current scope limits. Lesson counts and partial-practice counts are **not curriculum-completion percentages**; no grade currently constitutes a full curriculum.

The report defines grade-specific enrichment targets and the original CCSSI Appendix A's five-unit Algebra I scope, including course restrictions. Both now have playable introductory lessons, with explicit limitations; they are not complete gifted programs or accredited courses. Advanced access is open to everyone, without gifted identification. NAGC programming guidance informs the design; it is not a separate national gifted-math syllabus or certification. All 72 grade/Mathematical-Practice performance-rubric pairs still need comprehensive assessment.

Regenerate and validate the report from the repository root:

```bash
python -m curriculum.audit --output CURRICULUM_AUDIT.md
python -m unittest discover -s tests -p test_curriculum_audit.py
```

The audit rejects missing/duplicate/unknown leaf IDs, wrong-grade or nonexistent skill mappings, empty expectations or gaps, and stale source-symbol references. It also loads the exact Academy inventory and validates task schemas and authored geometry/curve exemplars. Tests construct and check responses for every task and exercise the workspaces. These checks do not establish mathematical correctness of every authored answer, expert curriculum approval, or student learning outcomes.

### Automated lesson-quality checks

Run `python -m curriculum.quality` or `python -m curriculum.quality --json`. The CLI checks the independent inventory, response modes and constructible accepted exemplars, missing hints/misconception text, repeated prompts/constructions, possible literal hint-answer leaks and a bounded exact-arithmetic grammar. Definite errors produce a nonzero exit; warnings and explicit human-review findings do not masquerade as proof.

Currently all **1,424** assessment exemplars are constructible and accepted; **61** numeric `Compute` tasks have independently checked arithmetic. The other **1,363 tasks' mathematics** and all instructional prose remain unchecked by that arithmetic verifier. Human review is still required for standards-clause coverage, instructional correctness, hint usefulness, misconception handling, independent transfer, application/retention distinctness and Mathematical Practice rubrics. A successful CLI run is not curriculum certification.

## Project layout

- `math_adventure.py`: game content and rules (worlds, story, `MathSession`). It has no display side effects, so it can be tested headlessly.
- `curriculum/`: the standards-aligned question generators, one module per grade (`grade_k.py` … `grade_8.py`). `core.py` holds the shared helpers and documents the visual vocabulary.
- `curriculum/place_value.py`: explicitly authored adaptive place-value variants.
- `curriculum/arithmetic.py`: K–2 arithmetic levels, representations, prerequisites and conservative distractor tags.
- `learning.py`: per-skill evidence, readiness, prerequisite metadata, difficulty and review scheduling.
- `learner_intelligence.py`: source-aware decisions, audited related-practice links and combined reward eligibility.
- `expeditions.py`: grandfathered skill marks, qualified target marks and 27 optional collectible stories.
- `storage.py`: schema validation, legacy migration, atomic saves and backup recovery.
- `manipulatives.py`: display-independent block models and value-preserving trades.
- `representations.py`: shared exact block/fraction adapters and axis, Cartesian and construction transforms.
- `interaction_ui.py`: reusable modal-tool input contract and base-ten workmat.
- `fraction_ui.py`: draggable, keyboard-accessible same-whole fraction workshop.
- `lessons.py`: authored K–2 place-value and Grade 1–2 arithmetic frames and exact guided construction goals.
- `lesson_ui.py`: replayable discover/demonstrate/guided lesson flow using the shared workmat.
- `curriculum/course.py` and `course_*.json`: strict lesson/task definitions and the authored K–8, enrichment and Algebra I course.
- `course_ui.py`: Academy catalog, instructional stages and constructed-response tools.
- `course_progress.py`: separate local course evidence, content fingerprints and delayed checks.
- `curriculum/quality.py`: bounded automated quality checks and explicit human-review findings.
- `game_ui.py`: the Pygame front end (screens, animations, sound, speech).
- `visuals.py`: draws the math diagrams (number lines, clocks, graphs, angles, and so on).
- `assets/`: backgrounds, character cutouts and the Fredoka font.
- `tools/prepare_assets.py`: a developer-only script that crops source art to 1920×1080 backgrounds and cuts out the characters. It needs Pillow and NumPy, which the game itself does not.

The stable identifiers (`UNIVERSE_ID`, `GAME_ID`), the `MathQuestion` data model and the `MathSession` state object are seams for a future shared game-universe layer. No cross-game save format is claimed yet.

## Credits

- Background and character art is original and AI-generated for this project.
- The [Fredoka](https://fonts.google.com/specimen/Fredoka) font (SemiBold instance) is licensed under the SIL Open Font License; see `assets/fonts/OFL.txt`.

## Known limitations

The game remains supplementary, not a complete or certified curriculum. Academy instruction and independent constructions extend beyond the earlier block lessons, but finite tasks do not fulfill every standard clause. Freehand numeral formation, spoken counting, unrestricted proofs, arbitrary models, full ruler/protractor interactions and some graph types remain unsupported; per-lesson notes disclose the narrower evidence. Exact text checks are not general mathematical-expression or free-prose graders. Mathematical Practices still lack comprehensive grade-specific performance rubrics.

The Academy still uses fixed examples. Its evidence now influences recommendations, story selection and new expedition rewards, but it does not inflate story readiness. Most legacy skills still need authored difficulty levels, prerequisites, alternate representations and misconception tags. Expeditions add stories and souvenirs, not character customization, boss assessments or free movement. Global offline speech controls and broader accessibility options remain future work.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
