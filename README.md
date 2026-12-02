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

- **Adaptive arithmetic foundations.** Nine K–2 addition/subtraction skills have three authored levels, picture/block and equation representations, prerequisite links and targeted retry clues. Promotion and readiness require unaided successes on distinct facts in both representations; the three combined-operation skills also require addition and subtraction successes at the highest level for readiness. Existing progress is preserved, but readiness is recalculated. Difficulty changes the mathematics, including missing parts, crossing ten and regrouping, rather than only changing the random numbers.

- **Adaptive group comparison.** Kindergarten story practice progresses from comparing nonempty groups through five, to more/fewer through ten, to equal and empty groups. Promotion requires unaided successes on distinct pairs in both pictures and written quantities; readiness at the highest level also requires equal and unequal groups and both more and fewer prompts. Existing progress is preserved, but readiness is recalculated under these rules. When learners struggle, counting is a suggested foundation. Opposite-group responses prompt a possible comparison or counting mix-up, not a diagnosis. Reversed groups and alternate formats of the same pair are counted as one recent mathematical fact; older saved responses without fact identities can only be matched by exact question form. This multiple-choice practice does not observe physical matching.

- **More adaptive K–2 foundations.** Kindergarten decomposition, Grade 1 equality, and Grade 2 arrays and one-step word problems each have three levels, two representations and prerequisite suggestions. The questions progress to zero parts and unknown positions, expressions on both sides, missing array row sizes, or unknown starts and changes respectively. Promotion requires unaided evidence across representations; final readiness also requires the relevant alternative structures or equal and unequal cases. Part-whole, balance and array identities prevent reordered facts counting as new recent evidence. The story questions remain multiple-choice: pictures are not learner-built models. The narrow array follow-up described below is not a diagnosis.

- **Adaptive equal-group division.** Grade 3's Divide Pearls story skill practices equal sharing with fewer and then more shells per group, followed by finding the number of groups. It alternates shell arrays and written stories and can recommend Grade 2 arrays as a foundation. A subtraction-shaped answer triggers a possible mix-up clue, not a diagnosis. The same factor pair, including reversed factors, counts as one recent fact across these forms; older responses without fact identities retain exact-form matching only. The array can be counted as a visual aid and does not show whether a learner constructed equal groups.

- **Interactive base-ten blocks.** The K–2 adaptive place-value pilot includes a **Blocks** workmat. Add, remove, drag, split and regroup ones, tens and hundreds, with keyboard alternatives. Trading preserves the number; building is capped at 19, 99 or 999 for the question's grade. Opening the workmat counts as guided help, not unaided evidence.

- **Interactive fraction strips.** Five Grade 3–4 skills offer a **Fractions** workshop. Build amounts from zero to one whole, compare aligned strips, and repartition to show equivalence. Amounts and comparisons use exact rational arithmetic; opening the workshop counts as guided help.

- **Optional guided lessons.** The K–2 place-value pilot and matching Grade 1–2 arithmetic questions have a **Learn** button: watch a worked delivery example, build the steps yourself, then try a fresh independent problem. Arithmetic covers making ten, subtracting through ten, and regrouping to add/subtract. Lessons can be read aloud, paused and replayed; they never award mastery or stars just for clicking through.

- **Story chapters.** Every correct answer moves the story forward one beat. Six beats finish a chapter, which ends with a finale and a 1–3 star rating.
- **Optional expeditions and collectibles.** Each world has three named mission locations, unlocked after 1, 2 and 3 learning marks in that grade. New marks require understanding **and application**, not stars or chapter completion; existing marks remain permanent. Each unlocked route includes a collectible souvenir and a new ten-beat story using the world's existing illustrated scenery. All grades and ordinary lessons stay available.
- **Kid-friendly play.** Big multiple-choice buttons and two tries per question, with no timers or lives. Picture visuals cover counting, ten frames, base-ten blocks, coins, clocks, rulers, fractions, number lines, graphs, angles, shapes and coordinate grids. You earn 3 stars on the first try and 1 on the second. A friendly explanation appears when an answer is revealed.
- **Native Pygame hints and read-aloud.** The hint button asks the companion for a clue. Kindergarten and Grade 1 questions are read aloud automatically, and the speaker button reads any question on demand. The narrator is a natural-sounding neural female voice (Microsoft "Ava", via [edge-tts](https://github.com/rany2/edge-tts)), and math is spoken in words, so "3/4" is read as "3 fourths" and "x²" as "x squared". **These legacy audio behaviors do not apply to the browser interface**, which has no autoplay or online speech provider.
  - The neural voice needs an internet connection the first time each line is spoken. The question text is sent to Microsoft's online speech service, and the audio is then cached in `~/.cache/tonys_math_adventure/tts/` so repeats play offline.
  - Without a connection, the game falls back to the computer's built-in female voice (Windows Zira, macOS Samantha).
  - To choose a different neural voice, set the `TONY_TTS_VOICE` environment variable, for example `en-US-JennyNeural` or `en-GB-SoniaNeural`.
- **Parent report.** Click **Parent report** on the world-selection screen (or press **P**). Browse each grade and skill for first-attempt accuracy, unaided success, attempts, response time, readiness estimates, retention checks, recent mistakes with explanations, and recommended practice. No results are invented for unpractised skills.
- World ratings and learning evidence are saved separately for each local player. The desktop **Players** screen and browser classroom share profiles.
- The game renders at 1920×1080 and scales to any window size; **F11** toggles fullscreen.

## Run

Python 3.10 or newer is recommended.

```bash
python -m pip install -r requirements.txt
python math_adventure.py
```

On Windows, use `py` if `python` is not on your PATH.

### Accessible browser interface (Windows and Chromebook access)

For semantic controls, keyboard navigation, scalable text and an offline speech policy, run:

```powershell
py web_game.py
```

Open the **launch link printed in the terminal**. Keep the terminal open; Ctrl+C stops the server. It binds to this computer only by default. Everything needed at runtime is served locally; npm and internet access are not required to play once the Python dependencies are installed. This is a local server, not a hosted website or an installable Chromebook offline/PWA package.

The browser route includes world/grade selection, story chapters, all Academy lessons and ten response modes, optional expeditions, the learning report, help and accessibility preferences. It uses the **same graders, learner evidence, fresh-form history, rewards and local save** as Pygame. Close Pygame first. Save writes are locked and revision-checked across both interfaces: stale instances display a warning rather than overwrite newer evidence. A failed save means new results are temporary. Restart after a conflict; automatic merging is not implemented. Active story chapters and unsent workspace edits are not restored after restarting.

On the first browser launch, set a shared admin password (7–128 characters, not all spaces) and a six-digit PIN for the existing **Default learner**, unless admin access was already set up in the desktop app. A longer, unique password is safer; short or predictable passwords are easier to guess. Save the displayed recovery code somewhere private: it is shown once and can be used once to replace the password, producing a new code. A signed-in teacher can also replace a lost recovery code; this invalidates the previous one. If both password and recovery code are lost, there is no built-in recovery. The **Learners** link requires admin sign-in and opens a grade-filtered overview, learner creation, PIN resets and result clearing. Existing additional profiles need an admin to set their PIN before they can be opened in the browser.

Choose a learner and enter its PIN to play. Use **Lock learner** when finished; teacher access expires after 15 minutes, and teachers should also sign out. One learner is active across all tabs; switching closes the story and unsubmitted construction, and stale tabs cannot submit or open a lesson for the newly selected learner. Changing the active learner's PIN locks that session. If saving fails, switching and access changes are blocked to protect unsaved progress. Five failed sign-in attempts temporarily block further attempts in that category for one minute; the limit is in memory and resets when the server restarts.

Each learner has separate progress, assessment history, rewards and accessibility preferences. The existing `~/.tonys_math_adventure.json` remains the **Default learner**; additional saves and backups are in `.tonys_math_adventure.json.profiles`. The adjacent `.tonys_math_adventure.json.security` holds salted password/PIN hashes and a recovery-code hash, not plaintext credentials. Back up all three locations securely. Restoring an older security file also restores its old credentials and recovery code.

These are **local access controls**, not encrypted storage or a secure student-records system. Someone with access to the computer or files can bypass or alter them; short PINs can be guessed offline from stolen hashes. Desktop player selection does not require a PIN and starts with the default learner each time. Profile names appear on the browser learner chooser to anyone with the launch link. Use nicknames, restrict device and file access, and do not share the link. There is no synchronization, profile deletion or export. The overview reports descriptive evidence, not grades or certified mastery.

### Players and clearing results

On the desktop world screen, select **Players** (or press **U**) to choose or create a player. Use **Admin setup / sign in** or choose **Create player** or **Clear selected results**; the requested action opens after setup or sign-in. Setup asks for a shared admin password and a browser PIN for the default player, then displays a one-time recovery code; store that code safely. Admin access lasts at most 15 minutes, ends when Players closes or the credentials change, and can be signed out explicitly. New players receive their own browser PIN. To recover a forgotten admin password, use the browser's recovery page.

To clear results, select the player, sign in as admin and type `RESET`; in the browser, sign in as teacher and use **Learners → Clear learner results** with the same confirmation. This clears stars, world ratings, expedition rewards, story learning history and Academy evidence for that player, but keeps their name, PIN and accessibility preferences. It closes the active story and unsent work if that player is active. The browser locks an active learner after a reset. Close other game windows first; stale writes are rejected, but unsaved work in another window cannot be merged. Reset is not secure erasure: the previous save may remain in a backup until a later save replaces it, and other copies may exist. Player profiles themselves are not deleted.

**Chromebooks:** run the server in a permitted ChromeOS Linux environment using `python3 web_game.py`, or connect to a Windows host on a **trusted private network**:

```powershell
py web_game.py --host 0.0.0.0 --allow-insecure-lan
```

Replace the launch link's host with the Windows computer's private LAN address. Non-loopback binding requires the explicit `--allow-insecure-lan` flag. **HTTP exposes passwords, PINs, recovery codes and learner data to the network.** Prefer local-only use; if LAN access is essential, use only a trusted private network, never public Wi-Fi, port forwarding or the internet. The launch token provides access to the sign-in and initial setup pages, not an authenticated learner; do not share it publicly or use it for simultaneous learners. Managed Chromebooks may prohibit Linux or LAN access; respect school device policies. Actual Chromebook/ChromeVox device testing remains pending.

### Browser accessibility features and limits

One persisted preference set applies across the browser's worlds, story, Academy, models, expeditions, report, settings and help:

| Area | Implemented in browser |
|---|---|
| Visual | 100-200% text sizing, browser zoom, responsive layouts, optional high contrast, readable font, spacing and text feedback rather than correctness by color alone |
| Keyboard | Native links/buttons/fields, logical document order, skip link, visible focus, Enter/Space as appropriate, native arrow-key choices, Escape to close an open disclosure without leaving the lesson |
| Assistive-technology structure | Headings, landmarks, labeled questions and grouped answers, semantic tables, focused status/error feedback, MathML numeric fractions and spoken alternatives for common mathematical symbols |
| Mathematical construction | Labeled coordinate/marker/height fields, cell-pattern selectors, ordering positions and sequence entry; no mandatory dragging, precise pointer placement or rapid repeated clicks |
| Shared exploration | Base-ten count/group/split controls and exact fraction-strip repartitioning use the existing mathematical models; opening them still counts as assistance |
| Cognitive access | No answer deadlines, speed-based rewards, lives, flashing celebrations or automatic page advancement; simpler layout with one teaching step open at a time, reduced-motion preference (also honors the OS preference), and a different-problem option without added answer attempts or loss of story progress |
| Audio | Nothing speaks automatically. Optional Read/Stop, volume/rate and visible transcript use **only voices the browser reports as local**. Missing local voices produce a visible message, not an online fallback |
| Non-audio access | Spoken content is already visible as text. No essential sound-only cues, music/effects tracks or prerecorded instructional media; independent music/effects sliders and prerecorded-media captions are therefore not applicable to this interface |

Use **Update construction without grading** to refresh a model preview, **Check my response** to submit, and **Reset this same problem** to clear work without rerolling or removing help history. Fixed examples and previously attempted fresh forms are identified. Construction remains exact: a coordinate task is not replaced with a multiple-choice answer. Spatial tile tables can scroll within their labeled region without forcing the entire page to scroll horizontally.

This is **not yet full accessibility or certified WCAG conformance**:

- The **legacy Pygame UI does not apply browser preferences** and still lacks a native screen-reader control tree, global logical Tab navigation and true text reflow. Use the browser route for these features.
- Diagram descriptions expose diagram givens, not the question's answer field. A hidden number-line value is described by tick position, not revealed numerically. Nevertheless, nonvisual representations can change cognitive demand; an educator and learners must review equivalence, especially shape identification, graph interpretation and measurement.
- Exact angle measurement still requires an adapted measuring tool. Some curve previews show entered points rather than the fitted continuous curve. These are disclosed limitations, not claims of complete nonvisual mathematics coverage.
- Native screen readers are independent of optional read-aloud. **NVDA, Narrator, ChromeVox, switch access, touch devices and actual learner usability have not yet been manually validated.** Browser semantics and automated tests are not substitutes.

**Standards scope:** [WCAG 2.2 Level AA](https://www.w3.org/TR/WCAG22/) is the design target, including contrast (1.4.3/1.4.11), resize/reflow (1.4.4/1.4.10), keyboard/no trap (2.1.1/2.1.2), visible/unobscured focus (2.4.7/2.4.11), non-drag alternatives (2.5.7), target size (2.5.8), and names/status messages (4.1.2/4.1.3). Most controls/activation labels are at least 44 CSS pixels high; the AA target-size criterion itself is 24 CSS pixels with exceptions, not universally 44.

[WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/) provides informative desktop guidance. [Section 508](https://www.access-board.gov/ict/) applies to covered federal ICT and includes platform/AT interoperability requirements. The [ADA Title II web/mobile rule](https://www.ada.gov/resources/2024-03-08-web-rule/) uses **WCAG 2.1 AA** for covered public entities, including public-school contexts; choosing 2.2 as a newer design target is not a legal certification. [Education technology equal-access obligations](https://www.ed.gov/laws-and-policy/civil-rights-laws/disability-discrimination/disability-discrimination-key-issues/disability-discrimination-technology-accessibility) and individualized accommodations remain separate from any product checklist.

## Native Pygame controls

Everything can be played with the mouse or a touchscreen. Keyboard shortcuts:

- **Arrow keys + Enter**: pick a world
- **1–4**: choose an answer
- **Enter / Space**: next question or continue
- **H**: hint · **R**: read the question aloud · **M**: mute
- **B**: open Blocks when available on an unanswered place-value question
- **L**: open Learn when available on an unanswered place-value or arithmetic question
- **F**: open Fractions when available on an unanswered fraction question
- **F11**: fullscreen · **Esc**: go back or quit
- **U** on world selection: Players. In Players, **Up/Down** selects, **Left/Right** changes pages, **Enter** plays, **N** creates and **R** resets. Use **Tab** or **Enter** to move between input fields; **Enter** submits from the last field.
- **P** on world selection: parent report. In the report, **Up/Down** selects a skill, **Left/Right** changes pages, and **Page Up/Page Down** changes grades.
- **E** on world selection: expeditions and the souvenir collection. **Left/Right** selects a location, **Page Up/Page Down** changes grades, **Enter** visits, **P** starts ordinary practice in that grade, and **Esc** returns to worlds. Mouse buttons provide the same actions.
- **C** on world selection: Math Academy. It is also available from the parent report.
- **N** on world selection or the parent report: launch the next learning step for that grade. In the parent report, **S** launches the selected story skill's next step. The Academy catalog also has a **Next learning step** button, respecting its selected core, enrichment or Algebra I route.

### Inside Math Academy

Choose **Core course**, **Enrichment**, or **Algebra I**. All grades, lessons and advanced routes are open; stars and readiness never lock them. Algebra I has five browsable units, with shared standards using the same local lesson evidence.

- Catalog: **Up/Down** selects a lesson; **Left/Right** changes routes; **Page Up/Page Down** changes grades; **Home/End** changes Algebra units; **Enter** starts.
- Lessons: **F5/F6** changes instructional stages, **F2** gives a hint, **F3** checks, **F4** toggles evidence, and **Esc** returns to the catalog. After a successful check, **Enter** continues. Reading pages scroll with the wheel or **Up/Down**.
- Supported assessment stages: **F7 / New problem** requests different mathematics; **F8** switches between fresh problems and the original **Authored example**. **Reset** clears only the construction, never the problem or its hint history.
- Entry tasks accept typed responses or the on-screen number, alphabet and symbol keyboards. **Tab** changes fields. Numeric equivalence is exact, including fractions, except where a task requires a particular notation; numeral-writing tasks require whole-number digits. Symbolic expressions require the requested form rather than unrestricted algebraic equivalence. Two expression-writing tasks also accept equivalent operand order and symbolic multiplication while preserving the requested operation structure and grouping.
- Some Kindergarten counting tasks show collections of dots; each dot is one object. The browser provides the same collection as a table with object and empty-cell text for screen readers. These tasks do not observe spoken counting or physical pointing.
- Kindergarten's fixed K.CC.B.4a tasks show labeled objects and accept any assignment of consecutive counting numerals with one numeral per object. They check the finished assignment, not the order of entry, spoken counting or physical pointing; previous evidence for the revised stages is invalidated.
- Kindergarten's fixed K.OA.A.3 checks accept two learner-created pairs that each make the stated whole, including a zero part. For these challenges, reversing the same pair does not count as a second pair. They check numeral entries, not manipulation of objects or drawings; the revised assessment stages invalidate earlier evidence for those stages.
- Kindergarten's fixed K.MD.B.3 checks ask learners to count categories in mixed written lists, order groups by their counts, and identify a largest group and its count. The tasks do not observe physical sorting; prior evidence for the three revised assessment stages is invalidated.
- Grade 2 length comparison displays two strips aligned at zero on a ruler. In the browser, the ruler is keyboard-scrollable on narrow screens and has a screen-reader description of its endpoints.
- Grade 2 array tasks require a complete repeated-addition equation with one addend per row. Parentheses and either equation orientation are accepted; a total or column equation alone does not answer the row-specific prompt.
- Paint tiles or equal circle sectors; drag to paint, or use **Arrows**, **Enter**, and **Tab** for position, painting and color. On partition tasks, **+/-** changes columns/sectors and **Page Up/Page Down** changes rows/wholes. Changing a partition clears its paint.
- On graphs and number lines, click/drag, or move with **Arrows**, place with **Enter**, and remove with **Backspace**. Some number-line tasks require choosing partitions with **+/-**. Geometric constraints accept alternative valid integer-grid constructions. Linear/quadratic graphs accept sufficient points on the same function and draw the continuous curve.
- Data tasks include repeated-observation dot/line plots, contiguous histograms and five-marker box plots. Box-plot **Up/Down** selects a marker and **Left/Right** moves it. Bar charts use **Left/Right** to select a bar and **Up/Down** to change its height.
- Reasoning cards use mouse selection or **1–8**. Order tasks require the complete argument in order; selection tasks require every correct claim and no incorrect ones. Counting tasks require every term, including the displayed start and endpoint.
- An incorrect Academy submission identifies incorrect entry fields when possible and shows the task's hint. Selected clock and ruler responses also receive a targeted check; these suggestions do not diagnose the learner's reasoning. The hint is recorded as help on the next attempt.

The **1,424 assessment tasks remain available as fixed authored examples**. A **56-lesson fresh-assessment pilot** now supplies parameterized independent, application and retention problems; instruction and guided practice stay authored. The other **300 lessons remain authored-only**. The header explicitly identifies fixed examples, fresh first responses, hint-assisted forms and repeats.

| Grade/route | Fresh lesson IDs |
|---|---|
| K | K.CC.A.2, B.4b, B.4c, B.5, C.6, C.7; K.OA.A.2, A.5; K.NBT.A.1; K.MD.B.3 |
| 1 | 1.OA.A.1, B.3, C.6, D.7; 1.NBT.C.4, C.5, C.6; 1.MD.B.3 |
| 2 | 2.OA.A.1, B.2, C.4; 2.NBT.A.4, B.5, B.7; 2.MD.A.4, B.6, C.8 |
| 3 | 3.OA.A.1, A.2, A.3, A.4; 3.NF.A.1, A.3d; 3.MD.C.7b |
| 4 | 4.NBT.B.4, B.5; 4.NF.A.1, A.2, B.3a; 4.MD.A.3 |
| 5 | 5.NBT.B.7; 5.NF.A.1, B.4a, B.4b; 5.MD.C.5b |
| 6 | 6.RP.A.3b; 6.NS.A.1; 6.EE.B.7 |
| 7 | 7.NS.A.1d, A.2c; 7.EE.B.4a |
| 8 | 8.EE.A.1, C.7b; 8.F.B.4 |
| Algebra I | A.REI.3; F.BF.2 |

Grade 1 equality adds 208 fresh pairs of different equal-sum decompositions, excluding the lesson's taught and authored addition facts. Independent work checks true and false equations, application selects an explanation, and retention constructs a missing addend. Reversing sides or addends does not create a new identity. These tasks do not assess unrestricted explanations or subtraction equations.

Kindergarten sorting adds 20 fresh distinct group-count combinations. Learners count mixed lists, order animal groups, and identify a largest token group; a group can have zero items. Rearranging counts or changing categories does not make the mathematics fresh, and physical sorting is not observed.

Grade 1 addition strategies add 33 fresh two- and three-addend facts, excluding reviewed taught and authored facts. Learners split an addend, select a total-preserving strategy, use a related subtraction, identify a pair that makes ten, and order regrouping steps. Reordered addends share one identity across stages. The pool is finite; it does not assess physical counters, unrestricted explanations, or every addition strategy.

Kindergarten cardinality adds 14 fresh quantities. Learners count a displayed collection, interpret a last count after the same objects are moved, and construct a set matching a final count. The tasks do not observe spoken counting, physical pointing, or an unrestricted explanation. The finite quantity pool is shared across this lesson's stages, not across other lessons.

These are narrow families, **not complete standards**: grade 1 word-problem generation samples joining, separating and comparing stories with selected unknown starts, changes and differences within 20; grade 2 two-step generation uses all four addition/subtraction orders with unknown starts or final totals within 100. Neither covers every story structure or assesses independently constructed equations. Grade 2 array generation has only six unseen factor pairs shared across stages after exclusions; its retention task gives the total and row count rather than the number in each row. It does not assess physical arrangements or unrestricted explanations. The revised array assessment stages invalidate previous evidence. Grade 2 length comparison uses aligned on-screen rulers in whole centimeters or inches and a missing-length retrieval; it does not assess positioning a tool or measuring actual objects. The revised authored independent task invalidates its previous evidence. Grade 2 money generation counts described coin collections, subtracts a purchase and writes dollar amounts; it does not assess choosing coins to make change or every bill and coin combination. Dollar fields require two digits after the decimal, with the dollar sign optional; cent fields require whole-number digits. Prior evidence for the revised money entry tasks is invalidated. Grade 2 number-line generation uses moves of one through twelve units within 100 and checks endpoints or distances, not drawn jumps. Fraction comparison generates unequal proper fractions with a shared numerator or denominator in grade 3; grade 4 uses different numerators and denominators up to 12 with supported common units or a half benchmark. Fractional-area generation checks counts and areas of described square tiles in proper-fraction rectangles; learners cannot construct the tiles. Decimal generation covers addition/subtraction only; area/volume use single rectangles/prisms; Algebra generation covers equations and arithmetic sequences, not inequalities or geometric sequences. These tasks do not assess unrestricted explanations. Authored examples remain accessible. Generation is explicitly bound to reviewed source content, not arbitrary substitution into lesson prose. Source changes disable the binding and produce a quality-audit error until re-reviewed.

Finite domains supply **32,184 per-lesson mathematical forms**, summed across the pilot's lessons, not globally unique questions. Stage labels or story wording do not create novelty. Within a lesson, all three stages share exposure history, including abandoned forms; commutative/equivalent-operand expressions are canonicalized. Grade 2 three-digit comparison has **632** sampled unordered pairs after excluding taught and authored examples. Learners compare written numerals, compare described hundreds/tens/ones in a story, and identify the first deciding place or equality. The sample includes zero digits, equal numbers and differences in each place; it does not assess physical bundles or unrestricted explanations. Kindergarten within-ten stories have **30** unseen unordered part pairs after excluding taught and authored facts. They include joining and separating with unknown starts, changes or results, using grouped dots, stories and equations. Related addition and subtraction forms share an identity; they do not assess constructed equations, physical objects or explanations. Kindergarten numeral comparison has **56** unseen unordered pairs from zero through ten after excluding the lesson's taught and authored pairs. It checks comparison symbols, a marker story and selection of a true statement; reversing a pair does not make it fresh. It does not assess physical matching, spoken explanations or placement on a count path. Kindergarten one-more practice has **10** unseen starting quantities after excluding the taught and authored examples: 0–2 and 10–16. It uses labeled dots, two-color construction and a written successor question. It checks the completed construction, not the order of painting, spoken counting, physical addition or an explanation. Kindergarten counting and construction has **15** distinct quantities after excluding taught and authored examples; tasks count organized dots through 20, count scattered dots through 10, and construct a requested set. Correct answers cannot establish whether a child recognized a pattern instantly, counted aloud, or pointed to each object. Kindergarten group comparison has **58** distinct pairs: independent and retention tasks show two labeled groups of dots, while application uses a shell story. The learner types more, fewer or equal; the game does not observe physical matching or explanations. Grade 3 lessons 3.OA.A.3 and 3.OA.A.4 also share generated-fact exposure and taught-example exclusions across both lessons. Each has 49 factor pairs before shared exposure; their tasks cover filled arrays, multiplication, equal sharing and grouping stories, and missing-number multiplication and division equations. They do not assess unrestricted drawings or explanations. Reviewed taught/example facts are excluded. This does not claim global novelty across all other lessons or outside the app. Grade 1 story problems have **94** distinct arithmetic facts and Grade 2 two-step stories have **618** forms after exclusions; Grade 1 clock reading has **17** fresh times, and Kindergarten teen practice has only **five** remaining fresh totals. Grade 3 fraction comparison has **31**, and grade 5 fractional area has **38**. Clock practice displays analog hands with an accessible description and separate hour and minute fields; it does not assess setting hands. Teen practice includes a full-ten construction, a shell story and a missing-addend retrieval; it does not assess physical bundling or an explanation. Exhaustion is explicit: reuse is labeled repeated, or authored practice is offered with a notice; no new identity disguises old mathematics.

For Kindergarten within-ten stories, application checks now require a two-color tile model of the story's parts. They check color counts, not spatial arrangement, physical manipulation or an explanation. Earlier generated application evidence is invalidated when this model is introduced, while prior form exposures and other-stage evidence are retained.

Unfinished generated forms and their hints survive closing/restarting; completed forms reopen with different mathematics when available. Evidence retains all attempts separately from generated-form first responses, correct first responses and unaided first-response successes. A retry or reset never adds another fresh-form result. **Evidence** and the parent report show these distinctions; Academy results never enter story accuracy. Workspace constructions themselves are not saved.

A delayed check requires unaided independent and application success, then at least a day since the latest lesson study, hint, new early form or task attempt. A generated retention form must also have been issued after that delay and answered correctly on its first response without help. Seeing it early and simply waiting with it open cannot turn it into delayed evidence. Fixed delayed reviews remain limited recall evidence. Passing any form never certifies a standard or awards story stars. Combined independent/application evidence can earn a permanent expedition mark under the rules below. Course response duration and separate learning-time totals are not currently measured.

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

- **Learning architecture:** lesson targets form a validated graph with explicitly audited, partial story-practice links and authored skill and selected concept prerequisites. The graph rejects missing links, wrong grades and prerequisite cycles. When an Academy objective and an authored foundation both have current support needs, recommendations can revisit that foundation; these links do not lock lessons or establish full standards coverage. A source-aware learner-evidence view retains individual recent story questions and separate Academy stage aggregates, including the latest form when known; it does not blend their scores or reconstruct missing legacy form identities.
- **Kindergarten counting pathway:** story practice counts sets of 0–6, 7–12 and 13–20 across three levels, using objects and ten frames. Promotion and readiness require unaided evidence in both representations. The same quantity shares one identity across formats for distinct-question counts; an unaided repeat can show a format was used, but is not counted as new mathematics. Existing answers without a quantity identity are preserved but cannot be retroactively matched across formats. Selecting an answer does not establish one-to-one pointing, oral counting, or independent construction.
- **Array follow-up pilot:** an unaided first response matching the authored rows-plus-columns distractor offers a fresh, different array question. A repeated matching response suggests—not confirms—a possible difficulty; a correct response does not corroborate it, and an assisted response is inconclusive. The recommendation offers the equal-row Academy lesson and guided construction. After documented study and a successful guided construction, the story offers a new unaided check, excluding recent story facts, the episode's trigger and issued follow-ups, reviewed lesson examples and issued Academy array forms. Earlier ordinary story exposures outside the recent window are not tracked. If random samples miss a fresh fact, the game searches all authored dimensions at the current level; if no eligible fact remains or the reviewed lesson binding is unavailable, it labels ordinary practice rather than treating it as a diagnostic. The latest 20 episodes per skill persist across restarts. A single post-practice result is not proof of improvement, mastery, or a clinical diagnosis. This pilot applies only to the Grade 2 array distractor; other error tags are not diagnostic sequences.
- **Evidence, not stars:** each answered question records its first response, any retry, hint use before answering, difficulty, representation, prompt, correct solution, explanation and response time. A first miss is saved even if the player leaves before retrying. Changing grades or restarting does not erase the learner profile.
- **Readiness is an estimate, not certified mastery:** the displayed percentage is `(1 + unaided first-response successes) / (2 + distinct questions)` within the latest 24 questions for that skill. Exact repeats count once; K–2 adaptive arithmetic also groups the same fact across pictures and equations. A miss or assisted response on a repeated fact prevents it from counting as an independent success. Unpractised skills display `--`. Hint-, workmat- or lesson-assisted answers and successful retries are not counted as independent success. Lifetime first-attempt accuracy remains separate and can include assisted answers.
- **Demonstrated readiness** needs at least eight distinct questions, an estimate of at least 80%, four independent successes on distinct questions at the highest authored level, and three recent independent successes. This is a transparent heuristic, not a standardized test or a calibrated probability of mastering a standard.
- **Delayed retention:** an independent success initially schedules a review after one day; a miss or assisted result schedules a revisit after ten minutes. A retention check requires demonstrated readiness, at least a day since the previous answered question, and a question not seen in the recent evidence window. A repeated correct practice question is not a passed review and schedules another check after a day. Successful delayed checks space reviews to 3, 7, 14 and then 30 days; a failed check resets that spacing. Nothing waits on screen or penalizes the child for taking time.
- **Authored adaptive pilot:** Kindergarten **Tens and Ones**, Grade 1 **Tens and Ones**, and Grade 2 **Place Value to 1000** have three real difficulty levels and alternating blocks/word representations. After five independent successes in the last six distinct questions at a level, including the last three, the next problem can step up. Two recent questions without independent success step the level down. Kindergarten progresses through teen numbers; Grade 1 expands from smaller two-digit numbers to digit values; Grade 2 expands hundreds and then tests digit values.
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

- **Grade 2 three-digit comparison:** story practice alternates written numerals with described hundreds, tens and ones. Its three levels compare different hundreds, matching hundreds with different tens, and matching hundreds/tens with different ones or equal numbers. Promotion also requires unaided success in both representations; demonstrated readiness additionally requires unaided level-three evidence for both ones differences and equality. After repeated difficulty, the scheduler first offers Grade 2 place value, then Grade 1 two-digit comparison if those foundations lack demonstrated evidence; this is a fixed prerequisite order, not a diagnosis. An opposite-symbol choice receives a possible error tag and a place-value/symbol-direction clue, not a confirmed misconception. Earlier legacy responses remain in the history and readiness estimate but do not count toward promotion in this revised progression.

- **Other skills** still have persistent readiness and review scheduling, but remain single-level generators without an authored prerequisite graph or misconception taxonomy. The parent report says so. Legacy template detection is best-effort; genuinely different representations cannot be invented safely when a skill has only one format.
- **Time is descriptive only:** recorded response time counts focused problem time before submitted answers, including reading/thinking and retry clues. Intros, lessons, completed-answer feedback and unfocused windows are excluded; time before an unanswered attempt is not saved. It does not measure attention or affect difficulty or readiness. Improvement compares the latest four unaided first responses with the preceding four, when eight exist.

Lifetime totals are retained per local learner, alongside the latest 24 answered questions per skill; the report shows the two most recent wrong responses. Repeat detection is limited to that window and to the same skill. K–2 adaptive arithmetic identifies the same operation and operands across formats (including swapped addends for result-unknown addition); missing-change questions retain their distinct unknown position. Kindergarten group comparison, Grade 2 three-digit comparison, and Grade 3 equal-group division also group their respective pairs across representations. Other skills compare prompt and visual, so equivalent mathematics in different wording may still count separately. Older answers without a recorded identity retain exact-form matching; identities are not guessed. Learning evidence is not uploaded. Pygame's neural narration can send spoken question text to Microsoft as disclosed above; the browser's optional speech uses local voices only.

### Combining sources without inflating results

The orchestration layer uses the audit's explicit **related-practice links**, not a blanket assumption that a parent standard tag fulfills every child expectation. Recent story support needs lead to authored foundations or guided instruction. Current failed, hinted or assisted Academy checks lead to guidance and then a retry; due delayed checks are revisited, and unaided independent checks lead to application. Completed fixed checks can lead back to varied story examples. Algebra I recommendations begin in the first Appendix A unit, not alphabetical standard-code order.

The parent report shows story accuracy/readiness and Academy attempt, independent-check and application-check totals separately, including Academy-only expectations in grade totals. It also distinguishes generated-form first responses, first-response correctness and unaided first successes, both grade-wide and for the selected skill's related lessons. After a generated-form retry, recommendations seek new-form confirmation rather than treating the repeat as fresh success. Advanced Academy records remain available through its Evidence view. A fixed-task retry is never added to story accuracy or described as a new independent example. There is no calibrated cross-source mastery score, automatic misconception diagnosis, or new prerequisite graph for all 356 lessons.

### Shared visual mathematics

Blocks, fraction strips and Academy construction/graph workspaces now share display-independent representation adapters and exact rational axis/grid transforms. Number-line snapping, fraction partitions, cell placement and Cartesian input use the same coordinate machinery across lessons and grades. Existing grade limits, value-preserving trades and keyboard alternatives remain in force. This refactoring does not introduce freehand drawing, unrestricted geometric constructions or additional question formats.

## Save reliability

The version-8 save schema preserves existing progress and records arithmetic fact identities for new story responses. Version-1 through version-7 saves migrate without inventing answered questions, fact identities, marks or fresh-form results; older saves receive conservative display preferences and no autoplay narration. Generated parameters, identities, exposure history, pending hints and retention eligibility at issue time are persisted. Historical fixed-task counts stay fixed history, with zero invented fresh successes. Existing marks remain permanent; new reward decisions require current qualifying evidence. Records predating version 5 retain conservative assistance migration.

Saves are written after answers and recorded course activity using a temporary file in the same directory, flushed and atomically replaced. The previous valid save is kept at `~/.tonys_math_adventure.json.bak`. Changed course tasks or generator definitions invalidate their current evidence, not already-earned rewards; old form exposures remain recorded.

If the main save is damaged, the game can recover the backup and shows a warning. If neither copy is valid, practice can continue in memory but saving is disabled so the damaged files are not silently replaced. Saves from a newer schema are also protected from overwrite. Write failures are logged and shown on screen; they are not reported as success.

## Expeditions and the collection

Click **Expeditions** on world selection or press **E**. Browse all nine grades, preview each mission and souvenir, and visit any unlocked location. **Play this grade** always starts ordinary practice, even with no marks. Locked routes explain how many more marks are needed.

- A new mark represents a distinct **core leaf target** with an unaided Academy application check **and either** demonstrated readiness in explicitly related story practice **or** an unaided Academy independent check. Academy-only targets can therefore earn marks without a legacy generator. Story readiness retains its highest-authored-level requirements.
- Reward checks must have a current unaided first response on their form, or be recovered through a genuine unaided delayed-retention check after successful independent and application practice. Different generated mathematics can therefore establish first-response success after a previous miss; repeating the same mathematics cannot. Immediate retries, revealed help and early reviews cannot manufacture eligibility. Current failed, pending-help or assisted nonguided checks require support before a new mark.
- New marks count in the **target's grade**. Multiple story skills related to the same target cannot farm it. Already-earned legacy skill marks remain permanent, and their tagged standards/children cannot also earn duplicate target marks. A later mistake or failed retention check does not revoke any earned mark, location or souvenir. Normal review scheduling continues.
- The first, second and third distinct marks in a grade unlock that world's three locations and their souvenirs. Each souvenir is earned once at the unlock milestone, not for entering or replaying a mission. Stars, retries, assisted answers, lesson clicks and completed chapters alone cannot earn a mark.
- Visiting starts a separate optional ten-step story with normal adaptive questions, hints, stars and proportional chapter-rating rules. The selected location appears in its introduction, play header and finale; completing it returns to the route browser. These are authored narrative missions, not new free-roaming environments or 27 new backgrounds.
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

Currently all **1,424** assessment exemplars are constructible and accepted. Independent mathematical checks cover **1,424 distinct authored tasks**: the original 61 numeric `Compute` tasks and 1,363 additional recognized tasks. The latter include selected counting and place-value questions, missing-number equations, equation truth, arithmetic and measurement stories, clock times and elapsed time, money and measurement-list questions, signed-number contexts and quadrants, fraction arithmetic, contextual fraction sharing and division, scaling and part-whole questions, required fraction and decimal forms, a multiple-of-four counterexample, quotient and remainder, exact powers, exponential comparisons and scientific notation, exact roots and selected irrational-root bounds and comparisons, rounding and measurement precision, factors, paired sequences and common differences and factors, number lines, numeric and measurement ordering, selection tasks including clock facts, arithmetic strategies, coin values and equal shares, counters, filled rectangles and equal-share constructions, coordinate and Pythagorean distances and linear relationships, ratio tables, whole-count selections and proportional relationships, unit rates and conversions, percentages and growth or decay rates, supply constraints, unit cubes and prism volumes, observed and expected frequencies, means, medians, ranges, modes, mean absolute deviation, selected interquartile ranges and exact population standard deviations, fitted predictions and residuals, arithmetic expression labels and structure, rational comparisons and equivalence, function evaluation and transformations, contextual domains, inverse functions, function relations and average rates, linear equations and word problems, solution counts, systems and intersections, selected inequality boundaries and choices, polynomial coefficients, completing the square, quadratic roots, discriminants, vertices and intersections, selected composite areas, angle measures and relationships, triangle existence and congruence classifications, selected symmetry and geometric definitions, circle and solid measurements and selected cross-sections, coordinate and rigid transformations, dilations, quadrilateral and triangle constructions, linear and quadratic graphs, selected coordinate-pattern descriptions, paired-sequence, sampled-function and residual plots, probability and outcome counting, category summaries and bar charts, dot plots, box plots and histograms. The oracle derives results from supported prompt givens instead of the grader's stored answer; it checks construction constraints and exemplar geometry as well as accepted alternatives in focused tests. Irrational root, standard deviation and distance results outside the supported exact grammar remain unchecked.

The current inventory has **0 authored tasks unchecked** by both oracles. `authored_math_checked` and `authored_math_unchecked` are nonoverlapping task counts; future unsupported tasks receive an `authored_math_unchecked` review finding with their lesson ID and stage. `authored_oracle_*` counts describe the newer oracle alone and are subsets, not additional tasks to add to the combined totals. The checks intentionally refuse ambiguous or unsupported wording (for example, an odd-sized box plot without an explicit quartile convention). A recognized answer check does **not** verify every accepted alternative, the wording's educational appropriateness, or instructional prose. Six authored questions now explicitly require the denominator specified in their prompts, including an unsimplified product, and fifteen require fraction or decimal notation; other numeric tasks continue to accept equivalent values. The counterexample question now accepts any integer multiple of four, not just its authored exemplar. Ambiguous proportional-point, ordering, symmetry, quadrilateral-classification, partition, supply, sequence, elapsed-time, rate, exponential-factor, probability, quartile, ratio-count and equal-sharing prompts have been clarified, category data and bar counts are stated explicitly, a fraction-equation question now asks for the missing numerator, an interpretation question displays the division sign, and an exponential population-model formula now matches its intended answer. An exponential-model question now specifies at least three nonzero values to exclude ambiguous constant or two-point patterns. The slope-triangle argument now excludes horizontal lines, and a length comparison distinguishes what follows from lengths from what cannot be inferred about weight. Two distribution questions now define the gap identifying the highest value; a third uses explicit cluster and gap criteria. Place-value reasoning now states how the tens are combined and how subtraction is checked. Correlation-strength questions state their exercise-specific convention rather than implying universal thresholds. Incorrect coin-value, equal-sharing, category-selection, function-product, sequence-evaluation and exponential-comparison answers have been corrected. The equal-width array task now checks two side-by-side colored rectangles instead of merely counting colors. Two place-value constructions require full blue rows for tens, with gold cells for any extra ones. Six ordered arguments now accept alternative orders for independent premises while requiring conclusions to follow their prerequisites. Six sampled-function and residual plots and two paired-sequence plots now accept the requested points in any order and display unconnected points, not a continuous curve. The final revisions state benchmark and sampling assumptions, use explicit data for scatter and residual patterns, and replace two exact-phrase expression interpretations with structured selections. Sample comparisons and stated causal models illustrate concepts; they do not prove general representativeness or real-world causation. These response and wording changes invalidate earlier evidence for the affected stages; the reviewed fresh-generator binding changes also invalidate earlier fresh-form evidence for the 3.NF.A.1, K.CC.A.2, 1.NBT.C.4, 1.NBT.C.5, 1.NBT.C.6, 3.OA.A.2 and 6.EE.B.7 lessons, while prior exposure history is retained. Human review is still required for standards-clause coverage, instructional correctness, hint usefulness, misconception handling, independent transfer, application/retention distinctness and Mathematical Practice rubrics. A successful CLI run is not curriculum certification.

The Algebra I rational-number application and retention hints now guide learners to simplify the expression rather than incorrectly suggesting that an irrational term must be isolated. Earlier evidence for those two stages is invalidated.

The CLI also exhaustively constructs the pilot's **96,552 stage renderings** (three renderings per per-lesson mathematical form) and independently checks their answers using inverse operations, cross multiplication, substitution or other exact properties. All have accepted, bounded-workspace exemplars. These are **not 96,552 distinct unseen problems**; exposure is shared across stages. Generator answer validation is separate from the course grader and does not prove that the prose, contexts, hints or assessment design are instructionally sound.

## Project layout

- `math_adventure.py`: game content and rules (worlds, story, `MathSession`). It has no display side effects, so it can be tested headlessly.
- `curriculum/`: the standards-aligned question generators, one module per grade (`grade_k.py` … `grade_8.py`). `core.py` holds the shared helpers and documents the visual vocabulary.
- `curriculum/place_value.py`: explicitly authored adaptive place-value variants.
- `curriculum/arithmetic.py`: K–2 arithmetic levels, representations, prerequisites and conservative distractor tags.
- `learning.py`: per-skill evidence, readiness, prerequisite metadata, difficulty and review scheduling.
- `learner_intelligence.py`: source-aware decisions, audited related-practice links and combined reward eligibility.
- `expeditions.py`: grandfathered skill marks, qualified target marks and 27 optional collectible stories.
- `storage.py`: schema validation, legacy migration, atomic saves, backup recovery and cross-interface conflict protection.
- `accessibility.py`: validated local browser-access preferences (save schema 7).
- `web_game.py`, `web_views.py`, `web/`: local semantic interface, shared-engine actions, native HTML mathematical controls, styles and optional local read-aloud.
- `accessible_math.py`: diagram-given descriptions, shared spoken math formatting and browser mathematical text.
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
- `curriculum/authored_validation.py`: independent, bounded exact-answer and construction checks for recognized authored tasks; unsupported tasks remain explicitly unverified.
- `game_ui.py`: the Pygame front end (screens, animations, sound, speech).
- `visuals.py`: draws the math diagrams (number lines, clocks, graphs, angles, and so on).
- `assets/`: backgrounds, character cutouts and the Fredoka font.
- `tools/prepare_assets.py`: a developer-only script that crops source art to 1920×1080 backgrounds and cuts out the characters. It needs Pillow and NumPy, which the game itself does not.

The stable identifiers (`UNIVERSE_ID`, `GAME_ID`), the `MathQuestion` data model and the `MathSession` state object are seams for a future shared game-universe layer. No cross-game save format is claimed yet.

## Credits

- Background and character art is original and AI-generated for this project.
- The [Fredoka](https://fonts.google.com/specimen/Fredoka) font (SemiBold instance) is licensed under the SIL Open Font License; see `assets/fonts/OFL.txt`.

## Known limitations

The game remains supplementary, not a complete or certified curriculum. Academy instruction and independent constructions extend beyond the earlier block lessons, but finite tasks do not fulfill every standard clause. Freehand numeral formation, spoken counting, unrestricted proofs, arbitrary models, full ruler/protractor interactions and some graph types remain unsupported; per-lesson notes disclose the narrower evidence. Most text checks and the bounded expression-format checks are not general mathematical-expression or free-prose graders. Mathematical Practices still lack comprehensive grade-specific performance rubrics.

The Academy has fresh assessment families for 56 lessons, not its full 356-lesson inventory; its other lessons and guided examples remain fixed. Its evidence influences recommendations, story selection and new expedition rewards, but does not inflate story readiness. Most legacy skills still need authored difficulty levels, prerequisites, alternate representations and misconception tags. Full Mathematical Practices coverage, external instructional/outcome validation, accessibility validation and classroom infrastructure remain unfinished. Expeditions add stories and souvenirs, not character customization, boss assessments or free movement. The browser has an explicit local-only speech path; global offline speech controls for native Pygame remain future work.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Browser development checks (Node is needed for testing only):

```powershell
npm ci
npx playwright install chromium
npm run test:accessibility
```

The browser runner starts and cleans up a temporary learner/server, scans pages with axe, submits all ten response modes using keyboard-operable controls, and checks focused feedback, 200% text/high contrast, 320 CSS-pixel reflow, no-JavaScript grading, local-only opt-in speech and absence of external runtime requests. Python tests cover schema migration, exact shared grading, stale forms, fresh/help evidence and conflicting saves. These are bounded automated checks in Chromium on Windows, **not an accessibility conformance report or AT/user study**.
