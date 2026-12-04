# Tony's Math Adventure: technical reference

For installation and a shorter introduction, see [README.md](README.md).

A story-driven K–8 math game and the math counterpart to Tony's Typing Tutor. This repository is intentionally independent: it does not import from or write to the typing tutor project.

## Windows desktop alpha installer

[**Download the Windows x64 installer**](https://github.com/josephgiardello-cloud/Tony-s-Math-Adventure/raw/refs/heads/main/releases/0.5.0-alpha.1/TonysMathAdventure-0.5.0-alpha.1-windows-x64-setup.exe)

The private **0.5.0-alpha.1** build targets 64-bit Windows 10 (1809+) and Windows
11. Download and run the setup executable as an administrator, follow the installer
prompts, then launch **Tony's Math Adventure Alpha** from Start.
Python and game assets are bundled; Python is not required on the test computer.
The installer is unsigned: verify the [SHA-256 checksum](releases/0.5.0-alpha.1/SHA256SUMS.txt) and the build's origin, and
do not disable Windows security protections to install it.

The installer was replaced to fix a crash when opening a story world. If you
downloaded **0.5.0-alpha.1** before this fix, download it again and verify its
checksum; the filename and version are unchanged. Back up learner data before
running the replacement installer.

The alpha deliberately uses separate per-Windows-user data in
`%LOCALAPPDATA%\TonysMathAdventureAlpha`, including learner profiles and voice
cache. It does not import or overwrite development/browser progress. Uninstall
through Windows Settings; learner data is preserved. Startup error details are
written to `startup-error.log` in that data folder. Back up data before upgrades.
See [alpha notes](packaging/windows/ALPHA-NOTES.txt) for a testing checklist and
known curriculum/accessibility limits.

To rebuild on 64-bit Windows with Python 3.13 and an installed Inno Setup compiler:

```powershell
py -3.13 -m pip install -r requirements-build.txt
.\packaging\windows\build.ps1 -ISCCPath "C:\Program Files (x86)\Inno Setup 7\ISCC.exe"
```

Pass `-OutputRoot` to use a different build-output directory.

The build first exercises the frozen game, including opening all nine story worlds,
with disposable learner data from a different working directory, then compiles the
admin-required installer. Outputs include a SHA-256 checksum, smoke report and
build metadata identifying the source commit and whether uncommitted changes were
included. This is a private testing build, not a signed production release or
proof of complete curriculum coverage.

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
- Grade 1 and 2 combined addition/subtraction practice can now sample every within-ten fact family, including zero and equal parts. Addition reversals share a fact identity. Practice remains untimed and multiple-choice; sampling does not systematically assess recall or establish automaticity. It is not yet a dedicated fluency station or complete within-20 coverage.
- When one of those skills is selected again, an unaided first miss in the retained recent questions can prompt one labeled assisted repeat of that fact at the same difficulty. The repeat is not an independent success or a delayed review; revealed answers and retries do not become fresh evidence. Existing question history without a fact identity cannot trigger this follow-up. This is a practice aid, not a diagnosis of a weak fact.

- **Adaptive group comparison.** Kindergarten story practice progresses from comparing nonempty groups through five, to more/fewer through ten, to equal and empty groups. Promotion requires unaided successes on distinct pairs in both pictures and written quantities; readiness at the highest level also requires equal and unequal groups and both more and fewer prompts. Existing progress is preserved, but readiness is recalculated under these rules. When learners struggle, counting is a suggested foundation. Opposite-group responses prompt a possible comparison or counting mix-up, not a diagnosis. Reversed groups and alternate formats of the same pair are counted as one recent mathematical fact; older saved responses without fact identities can only be matched by exact question form. This multiple-choice practice does not observe physical matching.

- **More adaptive K–2 foundations.** Kindergarten decomposition, Grade 1 equality, and Grade 2 arrays and one-step word problems each have three levels, two representations and prerequisite suggestions. The questions progress to zero parts and unknown positions, expressions on both sides, missing array row sizes, or unknown starts and changes respectively. Promotion requires unaided evidence across representations; final readiness also requires the relevant alternative structures or equal and unequal cases. Part-whole, balance and array identities prevent reordered facts counting as new recent evidence. The story questions remain multiple-choice: pictures are not learner-built models. The narrow array follow-up described below is not a diagnosis.
- Grade 2 one-step stories include comparisons with an unknown difference, larger amount or smaller amount. Readiness now also requires unaided examples of all three comparison unknowns; prior observations remain saved, but readiness is recalculated. The generator samples “more than” letter-delivery contexts, not every comparison wording or learner-written equation.
- **Grade 1 standards checks.** Story addition within 100 now uses a two-digit number plus a one-digit number or a multiple of ten; its picture shows the starting blocks. Tens subtraction includes subtracting ten and equal multiples. Length tasks select a complete ordering of three tracks or use a stated intermediary; graph tasks ask category counts, totals and differences; equal-share tasks include halves, fourths, quarters and comparison of same-size wholes. These are bounded multiple-choice checks, not physical measurements, independently built models or full standards coverage. Historical story results remain saved, but Grade 1 addition readiness now uses only the revised question structures and requires both addend types; older observations remain visible in historical counts and can still influence scheduling. Readiness for the other revised skills does not require evidence across their new question types and can include earlier results.
- **Kindergarten mapping checks.** Compare Lengths is tagged `K.MD.A.2`; the two-object story comparisons are not mapped as evidence for describing a single object's measurable attributes under `K.MD.A.1`. Unknown Addend now samples starting amounts 1–9 with a target of ten, matching `K.OA.A.4`. Its readiness excludes older question structures, though their saved counts and scheduling influence remain. Count by Tens and Count Forward provide partial practice, not a complete count to 100; selecting counts does not verify one-to-one counting or conservation. `K.CC.B.4c` concerns the next counting word and one additional object, not a separate +2 requirement.
- **Grade 2 scope checks.** Compare Unit Sizes adds `2.MD.A.2` story practice: learners count equal-sized blocks against a centimeter ruler or compare supplied counts for the same ribbon. Add and Subtract to 1000 adds `2.NBT.B.7` story practice with three-digit operands, both operations, and examples with and without regrouping, including some across-zero subtraction. Each new skill's readiness requires independent examples of its different question types; the earlier Add Hundreds skill and its history remain separate. The Academy already offers lessons for both standards. Neither story activity assesses physical measuring, constructed algorithms, or unrestricted explanations, and these additions do not establish full standards compliance.
- **Grade 3 scope checks.** Story practice now separates clock work from volume/mass and scaled bars from fractional line plots; the original saved identifiers remain, displayed as **Time to the Minute** and **Scaled Bar Graphs**. Old mixed results remain saved and may affect scheduling, but do not establish revised readiness. New skills sample equal-group word problems, division-to-factor equations, half- and quarter-inch plots, unit-square concepts and counting square units. The unit-square recognition question is fixed and cannot by itself establish readiness. Perimeter practice now includes missing widths and fixed examples of both area/perimeter relationships; its revised readiness requires the new structures. Fraction comparisons use a shared numerator or denominator; equivalent-fraction story practice selects either a full fraction or a missing numerator, rather than freely generating or explaining one. These activities and existing Academy lessons are partial: measurement with physical tools, plot construction in story practice, student-created equations and unrestricted explanations remain unassessed.
- **Grade 4 scope checks.** New story activities select multiplicative-comparison equations, tenfold place values, tenths-to-hundredths equivalents and sums, and measurement answers across five bounded contexts. Readiness for the latter two requires independent examples of both fraction forms or all five measurement contexts, respectively. A pre-aligned protractor supports reading angles in five-degree increments, with a matching text description, but not independent alignment, one-degree measurement or sketching. Separate geometry activities identify line vocabulary and classify three triangle drawings; their limited fixed questions cannot establish readiness. The previous mixed geometry identifier is retained as **Symmetry Lines**; old mixed evidence remains saved and may affect scheduling but does not establish revised readiness. Four-digit-by-one-digit multiplication was already sampled. Written algorithms, mixed-number fraction operations, physical measuring, student-created diagrams and explanations remain incomplete; neither story tags nor Academy lessons establish full standards coverage.
- **Grade 5 scope checks.** Story practice adds adjacent decimal-place shifts, selected expanded decimal forms, fraction stories and half-benchmark critiques, mixed-number multiplication contexts, unit-cube and layer-counting diagrams, contextual coordinate reading and shape-group classifications. Decimal operations now include limited decimal factors and divisors; unlike-fraction calculations include mixed numbers; prism tasks include base-area and missing-height cases. Readiness for the revised and multi-structure skills requires their new question types. Older results for the three revised skills remain saved and may affect scheduling but do not establish revised readiness. Cube counts with the same total share an evidence identity across units; fixed unit-cube and shape-group questions cannot establish readiness. Powers already included division and fraction division already used unit fractions. Physical packing, plotted points, independently constructed models, written methods and explanations remain unassessed in these story activities; these additions do not establish complete standards coverage.
- **Grade 6 scope checks.** Story practice adds unit pricing and finding a whole from a percent; coordinate reflections and temperature ordering versus magnitude; expression vocabulary, equivalence, substitution-based solution sets and contextual expressions; distribution shape, histogram and box-plot reading, observation counts, measurement attributes, mean absolute deviation and summary selection. A triangular-prism net shows five pre-labeled face areas for surface-area practice. Multi-structure skills require evidence across their question types for readiness; the fixed measured-attribute and summary-selection questions cannot establish readiness. Story plots and nets are pre-rendered, not learner-built; MAD uses symmetric five-value lists, and broader data interpretation, freely written reasoning and varied rational values remain incomplete. The Academy also has separate plot-construction tasks. These activities do not establish full standards coverage.
- **Grade 7 scope checks.** New story questions cover proportional tables, rate equations and the unit-rate point; commission and percent error; percent expressions; signed rational journeys and estimates; composite rectangular area and volume; sample estimates, variation, center-to-MAD comparisons and cautious population inferences; probability models, sample-space completion and simulation design/results. Table readiness requires both proportional and nonproportional cases. The two fixed percent-expression skills have only seven prompts each and cannot establish readiness. Learners select answers rather than constructing graphs, models or simulations, and broader rational arithmetic, composite surface area, uncertainty and independent explanations remain incomplete. Existing story-skill histories are unchanged; these activities do not establish full standards coverage.
- **Grade 8 scope checks.** Story practice adds eventually repeating decimal conversions and square-root classification; similar-triangle slope ratios, system contexts and intersections, function graphs and cross-form comparisons; contextual linear equations and interpretations; four coordinate transformations of triangles; AA similarity, ladder and cargo-box diagonals; and selecting or judging fit lines and interpreting plant-height models. Readiness for classification, graph functions, reflections, rotations and similarity requires both cases. The ladder and two fit-line skills each have only six examples and cannot establish readiness. Plots and triangles are supplied, not learner-constructed; proof, noisy-data fit drawing, broader transformations and independently written reasoning remain incomplete. The older Pythagorean skill's saved identifier and tag are unchanged, but calculation does not assess the proof standard. These additions do not establish full standards coverage.

- **Grade 2 ten- and hundred-shift practice.** Story questions sample starting numbers from 100 through 900, including changes across hundreds; hints explain exchanging a hundred and ten tens when needed. The fixed Academy lesson includes a guided subtraction across a hundred. Prior guided-task evidence is no longer current for that revised task; other task evidence remains separate. These checks do not observe mental strategies and do not establish full standards mastery.

- **Adaptive equal-group division.** Grade 3's Divide Pearls story skill practices equal sharing with fewer and then more shells per group, followed by finding the number of groups. It alternates shell arrays and written stories and can recommend Grade 2 arrays as a foundation. A subtraction-shaped answer triggers a possible mix-up clue, not a diagnosis. The same factor pair, including reversed factors, counts as one recent fact across these forms; older responses without fact identities retain exact-form matching only. The array can be counted as a visual aid and does not show whether a learner constructed equal groups.

- **Interactive base-ten blocks.** The K–2 adaptive place-value pilot includes a **Blocks** workmat. Add, remove, drag, split and regroup ones, tens and hundreds, with keyboard alternatives. Trading preserves the number; building is capped at 19, 99 or 999 for the question's grade. Opening the workmat counts as guided help, not unaided evidence.

- **Interactive fraction strips.** Five Grade 3–4 skills offer a **Fractions** workshop. Build amounts from zero to one whole, compare aligned strips, and repartition to show equivalence. Amounts and comparisons use exact rational arithmetic; opening the workshop counts as guided help.
- The Fraction Workshop is a reusable visual manipulative and not, by itself, a complete Academy sequence. Grade 3–5 and Grade 6 fraction lessons also use the existing discovery, teaching, worked, guided, independent, application and retention stages; completion is not claimed from workshop availability alone.

- **Optional guided lessons.** The K–2 place-value pilot and matching Grade 1–2 arithmetic questions have a **Learn** button: watch a worked delivery example, build the steps yourself, then try a fresh independent problem. Arithmetic covers making ten, subtracting through ten, and regrouping to add/subtract. Lessons can be read aloud, paused and replayed; they never award mastery or stars just for clicking through.

- **Story chapters.** Every correct answer moves the story forward one beat. Six beats finish a chapter, which ends with a finale and a 1–3 star rating.
- **Station Delivery mission.** Choose the bakery or library first and an initial load of 12 or 16 packages. The train starts with 28; the bakery needs 19 and the library 18. Your route and load change intermediate cargo, and your load changes the later festival pickup. Each correct calculation changes the package count for the next stop, and six linked problems finish at the festival. Both choices reach the same ending: this is fixed one-step word-problem practice, not adaptive selection or a full simulation. Mistakes do not change the cargo; after two misses the same step remains, with the answer explained, and the repeat is recorded as assisted. A correct retry after an answer reveal earns one star rather than first-try credit, including when that revealed step is encountered again later. Each player can resume one unfinished mission per route across desktop and browser with the chosen load; restarting replaces only that route's checkpoint, and completing a route clears it. Question state, cargo, attempts and earned stars are saved together as play progresses; mission stars are saved on each correct answer without recording an ordinary world chapter. If extensive intervening practice removes an earlier attempt from the recent evidence, the resumed step can still be finished, but its retry is not recorded as learning evidence.
- **Optional expeditions and collectibles.** Each world has three named mission locations, unlocked after 1, 2 and 3 learning marks in that grade. New marks require understanding **and application**, not stars or chapter completion; existing marks remain permanent. Each unlocked route includes a collectible souvenir and a new ten-beat story using the world's existing illustrated scenery. All grades and ordinary lessons stay available.
- **Kid-friendly play.** Big multiple-choice buttons and two tries per question, with no timers or lives. Picture visuals cover counting, ten frames, base-ten blocks, coins, clocks, rulers, fractions, number lines, graphs, angles, shapes and coordinate grids. You earn 3 stars on the first try and 1 on the second. A friendly explanation appears when an answer is revealed.
- **Native Pygame hints and read-aloud.** Kindergarten through Grade 4 questions are read aloud automatically, and the speaker button reads questions on demand in all grades. Math is spoken in words, such as "3 fourths" for `3/4`. The desktop defaults to the local system voice; it uses Windows speech or macOS Samantha where available, and may be silent on other systems. Speech failures are shown and logged. The browser has separate, local-only, opt-in narration.
  - On world selection, choose **Voice privacy** or press **O**. Each player can explicitly allow the optional Microsoft neural voice or return to local-only speech. Choosing the online voice sends uncached spoken text to Microsoft's service; audio is cached in `~/.cache/tonys_math_adventure/tts/`. Internet is needed for new clips; failures fall back to local speech.
  - Switching to local-only stops queued speech, but a request already sent may finish; previously cached audio is not deleted. The game makes no online voice requests in local-only mode; the system voice itself is supplied by the operating system or installed voice software. Save failures are shown and can prevent the choice from persisting. The setting does not change browser narration.
  - For the optional online voice, set `TONY_TTS_VOICE` to choose another voice, for example `en-US-JennyNeural` or `en-GB-SoniaNeural`.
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

The browser route includes world/grade selection, story chapters, all Academy lessons and ten response modes, optional expeditions, the learning report, help and accessibility preferences. It uses the **same graders, learner evidence, fresh-form history, rewards and local save** as Pygame. Close Pygame first. Save writes are locked and revision-checked across both interfaces: stale instances display a warning rather than overwrite newer evidence. A failed save means new results are temporary. Restart after a conflict; automatic merging is not implemented. Apart from Station Delivery checkpoints, active story chapters and unsent workspace edits are not restored after restarting.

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
- **O** on world selection: Voice privacy. Choose **1** for local voice or **2** to allow the online voice; **Esc** returns to worlds.
- **P** on world selection: parent report. In the report, **Up/Down** selects a skill, **Left/Right** changes pages, and **Page Up/Page Down** changes grades.
- **E** on world selection: expeditions and the souvenir collection. **Left/Right** selects a location, **Page Up/Page Down** changes grades, **Enter** visits, **P** starts ordinary practice in that grade, and **Esc** returns to worlds. Mouse buttons provide the same actions.
- **Q / V** on world selection: start or resume Station Delivery with the bakery / library first. If that route has a checkpoint, **J / K** restarts it instead.
- On the Station Delivery planning screen, **1 / 2** choose a load of 12 / 16; **Enter** starts the route. Going back without starting keeps the existing checkpoint.
- **C** on world selection: Math Academy. It is also available from the parent report.
- **N** on world selection or the parent report: launch the next learning step for that grade. In the parent report, **S** launches the selected story skill's next step. The Academy catalog also has a **Next learning step** button, respecting its selected core, enrichment or Algebra I route.

### Inside Math Academy

Choose **Core course**, **Enrichment**, or **Algebra I**. All grades, lessons and advanced routes are open; stars and readiness never lock them. Algebra I has five browsable units, with shared standards using the same local lesson evidence.

- Catalog: **Up/Down** selects a lesson; **Left/Right** changes routes; **Page Up/Page Down** changes grades; **Home/End** changes Algebra units; **Enter** starts.
- Lessons: **F5/F6** changes instructional stages, **F2** gives a hint, **F3** checks, **F4** toggles evidence, and **Esc** returns to the catalog. After a successful check, **Enter** continues. Reading pages scroll with the wheel or **Up/Down**.
- Supported assessment stages: **F7 / New problem** requests different mathematics; **F8** switches between fresh problems and the original **Authored example**. **Reset** clears only the construction, never the problem or its hint history.
- Certified fresh forms also offer **Solution steps (F9)**. This explicitly reveals the answer
  and counts as help, separately from the ordinary hint. F9 returns to the construction;
  scroll or use Up/Down to read the solution. The browser has the equivalent
  **Show solution steps (reveals answer; counts as help)** button.
- Entry tasks accept typed responses or the on-screen number, alphabet and symbol keyboards. **Tab** changes fields. Numeric equivalence is exact, including fractions, except where a task requires a particular notation; numeral-writing tasks require whole-number digits. Symbolic expressions require the requested form rather than unrestricted algebraic equivalence. Two expression-writing tasks also accept equivalent operand order and symbolic multiplication while preserving the requested operation structure and grouping.
- Some Kindergarten counting tasks show collections of dots; each dot is one object. The browser provides the same collection as a table with object and empty-cell text for screen readers. These tasks do not observe spoken counting or physical pointing.
- Kindergarten's fixed K.CC.B.4a tasks show labeled objects and accept any assignment of consecutive counting numerals with one numeral per object. They check the finished assignment, not the order of entry, spoken counting or physical pointing; previous evidence for the revised stages is invalidated.
- Kindergarten's fixed K.OA.A.3 checks accept two learner-created pairs that each make the stated whole, including a zero part. For these challenges, reversing the same pair does not count as a second pair. They check numeral entries, not manipulation of objects or drawings; the revised assessment stages invalidate earlier evidence for those stages.
- Kindergarten's fixed K.MD.B.3 checks ask learners to count categories in mixed written lists, order groups by their counts, and identify a largest group and its count. The tasks do not observe physical sorting; prior evidence for the three revised assessment stages is invalidated.
- Grade 2 length comparison displays two strips aligned at zero on a ruler. In the browser, the ruler is keyboard-scrollable on narrow screens and has a screen-reader description of its endpoints.
- Grade 2 array tasks require a complete repeated-addition equation with one addend per row. Parentheses and either equation orientation are accepted; a total or column equation alone does not answer the row-specific prompt.
- Paint tiles or equal circle sectors; drag to paint, or use **Arrows**, **Enter**, and **Tab** for position, painting and color. On partition tasks, **+/-** changes columns/sectors and **Page Up/Page Down** changes rows/wholes. Changing a partition clears its paint.
- In the Grade 3 and 4 equivalent-fractions lessons, fresh independent tasks ask learners to build the given amount on one strip and the same amount on a second same-sized strip, using fixed partitions and left-aligned painting. Grade 3's five parameter forms cover only three source amounts; Grade 4's 20 forms cover ten. Exposure is shared across stages by source amount. This checks a bounded model, not an explanation or a learner-chosen strip partition. The guided story workshop remains separate help.
- Fresh application tasks for those lessons ask learners to arrange supplied explanation steps: the starting fraction and equal split precede their consequences. Either order of the two starting steps is accepted. This is scaffolded reasoning, not an unrestricted student-written explanation.
- Fresh retention tasks ask learners to write an equivalent fraction with a different grade-supported denominator. Multiple valid fractions are accepted; decimals and the original denominator are not.
- On graphs and number lines, click/drag, or move with **Arrows**, place with **Enter**, and remove with **Backspace**. Some number-line tasks require choosing partitions with **+/-**. Geometric constraints accept alternative valid integer-grid constructions. Linear/quadratic graphs accept sufficient points on the same function and draw the continuous curve.
- Data tasks include repeated-observation dot/line plots, contiguous histograms and five-marker box plots. Box-plot **Up/Down** selects a marker and **Left/Right** moves it. Bar charts use **Left/Right** to select a bar and **Up/Down** to change its height.
- Reasoning cards use mouse selection or **1–8**. Order tasks require the complete argument in order; selection tasks require every correct claim and no incorrect ones. Counting tasks require every term, including the displayed start and endpoint.
- An incorrect Academy submission identifies incorrect entry fields when possible and shows the task's hint. Selected clock and ruler responses also receive a targeted check; these suggestions do not diagnose the learner's reasoning. The hint is recorded as help on the next attempt.

The **1,424 assessment tasks remain available as fixed authored examples**. Reviewed fresh-assessment families now serve **105 lessons**, including **103 of the 287 K-8 core lessons** and two Algebra I lessons. They supply parameterized independent, application and retention problems; instruction and guided practice stay authored. The other **251 lessons remain authored-only**, including **184 K-8 core lessons**. The header explicitly identifies fixed examples, fresh first responses, hint-assisted forms and repeats. Generator availability is not standards completion.

| Grade/route | Fresh lesson IDs |
|---|---|
| K | K.CC.A.2, B.4b, B.4c, B.5, C.6, C.7; K.OA.A.2, A.3, A.5; K.NBT.A.1; K.MD.B.3 |
| 1 | 1.OA.A.1, B.3, C.6, D.7; 1.NBT.C.4, C.5, C.6; 1.MD.B.3 |
| 2 | 2.OA.A.1, B.2, C.3, C.4; 2.NBT.A.4, B.5, B.7; 2.MD.A.4, B.6, C.8 |
| 3 | 3.OA.A.1, A.2, A.3, A.4; 3.NBT.A.2; 3.NF.A.1, A.2b, A.3b, A.3c, A.3d; 3.MD.C.7b |
| 4 | 4.NBT.B.4, B.5; 4.NF.A.1, A.2, B.3a; 4.MD.A.3 |
| 5 | 5.NBT.A.3a, B.7; 5.NF.A.1, A.2, B.4a, B.4b; 5.MD.C.5b |
| 6 | 6.RP.A.3b; 6.NS.A.1; 6.EE.A.4, B.7 |
| 7 | 7.NS.A.1d, A.2c; 7.EE.B.4a |
| 8 | 8.NS.A.2; 8.EE.A.1, A.2, C.7b; 8.F.B.4 |
| Algebra I | A.REI.3; F.BF.2 |

Grade 1 equality adds 208 fresh pairs of different equal-sum decompositions, excluding the lesson's taught and authored addition facts. Independent work checks true and false equations, application selects an explanation, and retention constructs a missing addend. Reversing sides or addends does not create a new identity. These tasks do not assess unrestricted explanations or subtraction equations.

Kindergarten sorting adds 20 fresh distinct group-count combinations. Learners count mixed lists, order animal groups, and identify a largest token group; a group can have zero items. Rearranging counts or changing categories does not make the mathematics fresh, and physical sorting is not observed.

Kindergarten decomposition adds five fresh wholes: 2, 3, 4, 5 and 10. Learners enter two different pairs, build a two-color part-whole model, and find a missing part. Each whole is shared across stages and abandoned forms count as exposure; the small pool can be exhausted. The model checks color counts, not physical objects or explanations.

Grade 3 addition and subtraction within 1,000 adds 1,164 sampled fresh facts across numerical and cart-story checks. Related addition forms share an identity across stages, including abandoned forms. The sample does not establish fluency, cover every fact, or assess a learner's written regrouping strategy.

Grade 5 decimal place value adds 655 fresh quantities for writing hundredths and thousandths as decimals and identifying the value of a hundredths digit. Equivalent decimal quantities share an identity across stages. The finite tasks do not assess unrestricted number-name writing or independently constructed expanded forms.

Grade 6 expression equivalence adds 54 distinct group-size and constant pairs, excluding the worked and guided examples. Independent checks ask whether two distributive expressions agree for every rational value; application checks a grouped-token context, and retention asks for a missing constant. The same pair shares exposure across stages. Answers are yes/no or a number, not an independently written proof; the family does not cover general expression equivalence.

Grade 1 addition strategies add 33 fresh two- and three-addend facts, excluding reviewed taught and authored facts. Learners split an addend, select a total-preserving strategy, use a related subtraction, identify a pair that makes ten, and order regrouping steps. Reordered addends share one identity across stages. The pool is finite; it does not assess physical counters, unrestricted explanations, or every addition strategy.

Kindergarten cardinality adds 14 fresh quantities. Learners count a displayed collection, interpret a last count after the same objects are moved, and construct a set matching a final count. The tasks do not observe spoken counting, physical pointing, or an unrestricted explanation. The finite quantity pool is shared across this lesson's stages, not across other lessons.

These are narrow families, **not complete standards**: grade 1 word-problem generation samples joining, separating and comparing stories with selected unknown starts, changes and differences within 20; grade 2 two-step generation uses all four addition/subtraction orders with unknown starts or final totals within 100. Neither covers every story structure or assesses independently constructed equations. Grade 2 array generation has only six unseen factor pairs shared across stages after exclusions; its retention task gives the total and row count rather than the number in each row. It does not assess physical arrangements or unrestricted explanations. The revised array assessment stages invalidate previous evidence. Grade 2 length comparison uses aligned on-screen rulers in whole centimeters or inches and a missing-length retrieval; it does not assess positioning a tool or measuring actual objects. The revised authored independent task invalidates its previous evidence. Grade 2 money generation counts described coin collections, subtracts a purchase and writes dollar amounts; it does not assess choosing coins to make change or every bill and coin combination. Dollar fields require two digits after the decimal, with the dollar sign optional; cent fields require whole-number digits. Prior evidence for the revised money entry tasks is invalidated. Grade 2 number-line generation uses moves of one through twelve units within 100 and checks endpoints or distances, not drawn jumps. Fraction comparison generates unequal proper fractions with a shared numerator or denominator in grade 3; grade 4 uses different numerators and denominators up to 12 with supported common units or a half benchmark. Grade 5 fractional-area independent tasks build overlapping width and height bands on a prepartitioned square whole; application and retention check counts and areas of described square tiles. They do not assess constructing the partitions or unrestricted explanations. Decimal generation covers addition/subtraction only; area/volume use single rectangles/prisms; Algebra generation covers equations and arithmetic sequences, not inequalities or geometric sequences. These tasks do not assess unrestricted explanations. Authored examples remain accessible. Generation is explicitly bound to reviewed source content, not arbitrary substitution into lesson prose. Source changes disable the binding and produce a quality-audit error until re-reviewed.

Finite domains supply **40,534 per-lesson mathematical forms**, summed across the reviewed lessons, not globally unique questions. Stage labels or story wording do not create novelty. Within a lesson, all three stages share exposure history, including abandoned forms; commutative/equivalent-operand expressions are canonicalized. Grade 2 three-digit comparison has **632** sampled unordered pairs after excluding taught and authored examples. Learners compare written numerals, compare described hundreds, tens and ones in a story, and identify the first deciding place or equality. The sample includes zero digits, equal numbers and differences in each place; it does not assess physical bundles or unrestricted explanations. Kindergarten within-ten stories have **30** unseen unordered part pairs after excluding taught and authored facts. They include joining and separating with unknown starts, changes or results, using grouped dots, stories and equations. Related addition and subtraction forms share an identity; they do not assess constructed equations, physical objects or explanations. Kindergarten numeral comparison has **56** unseen unordered pairs from zero through ten after excluding the lesson's taught and authored pairs. It checks comparison symbols, a marker story and selection of a true statement; reversing a pair does not make it fresh. It does not assess physical matching, spoken explanations or placement on a count path. Kindergarten one-more practice has **10** unseen starting quantities after excluding the taught and authored examples: 0–2 and 10–16. It uses labeled dots, two-color construction and a written successor question. It checks the completed construction, not the order of painting, spoken counting, physical addition or an explanation. Kindergarten counting and construction has **15** distinct quantities after excluding taught and authored examples; tasks count organized dots through 20, count scattered dots through 10, and construct a requested set. Correct answers cannot establish whether a child recognized a pattern instantly, counted aloud, or pointed to each object. Kindergarten group comparison has **58** distinct pairs: independent and retention tasks show two labeled groups of dots, while application uses a shell story. The learner types more, fewer or equal; the game does not observe physical matching or explanations. Grade 3 lessons 3.OA.A.3 and 3.OA.A.4 also share generated-fact exposure and taught-example exclusions across both lessons. Each has 49 factor pairs before shared exposure; their tasks cover filled arrays, multiplication, equal sharing and grouping stories, and missing-number multiplication and division equations. They do not assess unrestricted drawings or explanations. Reviewed taught/example facts are excluded. This does not claim global novelty across all other lessons or outside the app. Grade 1 story problems have **94** distinct arithmetic facts and Grade 2 two-step stories have **618** forms after exclusions; Grade 1 clock reading has **17** fresh times, and Kindergarten teen practice has only **five** remaining fresh totals. Grade 3 fraction comparison has **31**, and grade 5 fractional area has **38**. Clock practice displays analog hands with an accessible description and separate hour and minute fields; it does not assess setting hands. Teen practice includes a full-ten construction, a shell story and a missing-addend retrieval; it does not assess physical bundling or an explanation. Exhaustion is explicit: reuse is labeled repeated, or authored practice is offered with a notice; no new identity disguises old mathematics.

For Kindergarten within-ten stories, application checks now require a two-color tile model of the story's parts. They check color counts, not spatial arrangement, physical manipulation or an explanation. Earlier generated application evidence is invalidated when this model is introduced, while prior form exposures and other-stage evidence are retained.

Unfinished generated forms and their hints survive closing/restarting; completed forms reopen with different mathematics when available. Evidence retains all attempts separately from generated-form first responses, correct first responses and unaided first-response successes. A retry or reset never adds another fresh-form result. **Evidence** and the parent report show these distinctions; Academy results never enter story accuracy. Workspace constructions themselves are not saved.

A delayed check requires the latest independent and application results to be correct and unaided, with no pending help or unresolved diagnostic follow-up, then at least a day since the latest lesson study, hint, new early form or task attempt. A later error or assisted result requires another unaided check before the delay begins again. A generated retention form must also have been issued after that delay and answered correctly on its first response without help; eligibility is checked again on submission. Seeing it early and simply waiting with it open cannot turn it into delayed evidence. Fixed delayed reviews remain limited recall evidence. Passing any form never certifies a standard or awards story stars. Combined independent/application evidence can earn a permanent expedition mark under the rules below. Course response duration and separate learning-time totals are not currently measured.

Academy tasks and responses stay local and do not invoke online narration. They work offline once the game dependencies are installed. Desktop story narration uses the voice choice disclosed above.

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

- **Learning architecture:** lesson targets form a validated graph with explicitly audited, partial story-practice links and authored skill and selected concept prerequisites. Each concept link has an instructional rationale, shown when it leads to a recommendation; missing, blank or extraneous rationales are rejected. The selected links include Grade 2 place-value bundling and the progression from equal rows to Grade 3 multiplication and division. These are suggested foundations, not educator-validated mandatory sequences. The graph rejects missing links, wrong grades and prerequisite cycles. For the 13-objective K–5 cohort below, recommendations suggest an unmet foundation before an incomplete target. A foundation is considered met for this routing rule when its latest independent and application checks are unaided; fixed checks qualify, so this is not proof of mastery. Direct lesson access remains open. For other objectives, recommendations can revisit a foundation when both have current support needs. A source-aware learner-evidence view retains individual recent story questions and separate Academy stage aggregates, including the latest form when known; it does not blend their scores or reconstruct missing legacy form identities.
- **Fraction prerequisite pilot:** selected links connect equal shares to unit fractions, number-line positions, equivalence, comparison and addition/subtraction through Grade 5. Outside the 13-objective cohort, a foundation is suggested only when both the target and that foundation have current Academy support needs; the links do not lock lessons or establish mastery. They are instructional hypotheses requiring educator review, not a complete fraction curriculum.
- **Grade 2 equal shares:** the 2.G.A.3 lesson now asks learners to compare shares of the same-sized whole, explains halves, thirds and fourths, and works through three equal columns. Discovery is a reflection prompt, not a graded activity; existing constructions are unchanged, and the tools do not assess arbitrary equal-area partitions.
- **Grade 2 odd and even:** story practice shows one to twenty apples and explains whether pairing leaves one over. The Academy lesson explains pairing, counting by twos and equal addends; its fixed two-row boards represent pairs as columns. The picture is not interactive, and neither activity observes physical pairing or spoken reasoning.
- **Grade 2 fresh parity checks:** ten quantities exclude the lesson's taught and authored examples. Learners identify parity, count pairs and leftovers in an apple-packing story, and construct a two-row model; all three stages share exposure history. The model checks the completed board, not the pairing process, and the finite pool can be exhausted.
- **Whole-number fractions:** Grade 3's 3.NF.A.3c lesson offers 11 fresh relationships involving one to three wholes and denominators 2, 3, 4, 6 or 8, excluding its authored examples. Independent fraction notation, a number-line trail and a reverse grouping question share exposure history; exhausted relationships are not presented as fresh. These checks do not assess unrestricted explanations or establish mastery.
- **Fraction locations:** Grade 3's 3.NF.A.2b explains unit-length steps within and beyond one whole and offers 15 fresh positions below two wholes. Equivalent fractions share a position identity across independent, trail and step-counting contexts, excluding taught and authored examples. In fresh independent tasks, learners choose 2, 3, 4, 6 or 8 equal intervals per whole and place the point; any supported partition with the exact point on a tick is accepted. Trail and step-counting tasks still use preset intervals. This does not assess drawing a partition, counting aloud or explaining a strategy. The finite pool can be exhausted.
- **Academy answer events:** new Academy submissions also create ordered, versioned events linked to the lesson, stage and recorded form, with correctness, assistance, fresh-form and delayed-check eligibility, and the purpose and outcome of diagnostic probes, retests and other-context checks. Older version-1 events retain an unknown purpose rather than an invented one. Their identifiers derive from the form and attempt number; retrying a submission with an already-used attempt identifier is rejected. Events and aggregate progress are saved together in the same atomic local save. The objective-evidence view exposes the events, including historical events for forms whose current definitions have changed. Replaying them summarizes only submissions recorded since this feature began: it does not reconstruct older attempts, story events, hints, diagnostic transitions or full learner state, and does not restore invalidated assessment evidence. Event history grows with Academy use.
- **Activity events:** opening Academy Discover, Teaching or Worked records a stage opening and content fingerprint, not proof that the learner read or understood it. Academy hints and feedback after an incorrect answer are linked to the form; teaching openings also record whether a diagnostic follow-up was started, already started or unavailable. Story hint requests, tool openings and lesson openings are recorded against the pending question, even before an answer; feedback after an incorrect story answer is recorded separately from requested hints. Unspecified support retains an unspecified label. These source-separated activities can be summarized independently and appear in the objective-evidence view; older activity is not invented. Activity and answer logs do not yet reconstruct full learner state and grow with use.
- **Story answer events and common interpretation:** new story responses record their own timestamps, requested assistance, representation, response and diagnostic activity, including retries. The story assistance flag reflects requested support and does not include automatic feedback; check activity events separately. The objective-evidence view presents story and Academy attempts in a common source-labeled shape; story links are partial practice, not proof of an Academy objective. Per-source, per-skill or per-stage windows report the last eight recorded attempts separately from earlier retained attempts; they exclude Academy events from outdated definitions and do not change adaptive thresholds or combine scores. Older story snapshots remain available, but missing retry timestamps and assistance are unknown, and a coverage count identifies unavailable first responses rather than recreating discarded history. Story events grow with use. Answer events alone do not replay all learner state or instructional activity. For recommendations to try an independent Academy check based on demonstrated story readiness or guided work, structured decision factors identify the source and supporting question or form IDs.
- **K–5 pathway in progress:** the cohort is K.CC.B.4b, K.CC.B.5, K.OA.A.2, 1.OA.B.3, 1.NBT.C.4, 1.NBT.C.5, 2.NBT.A.4, 2.NBT.B.5, 2.NBT.B.7, 3.NBT.A.2, 4.NBT.B.4, 5.NBT.A.3a and 5.NBT.B.7. All 13 now have bounded diagnostic follow-up for selected responses, not every misconception or response mode. The prerequisite mapping, instruction and diagnostic rules are not educator-reviewed. The cohort is **not yet a complete validated adaptive pathway**: broader response and cross-context coverage, educator review, learner accessibility testing, and learning-outcome and delayed-transfer evaluation remain necessary.
- **Foundational instruction sequencing:** for learners beginning these objectives without a guided result or demonstrated related story readiness, recommendations proceed through discovery, explanation, worked example and guided practice, then independent and application checks and a later retention check. After an incorrect guided answer, the recommendation returns to the explanation before another guided attempt. Recorded page openings are matched to the current content; an opening is not evidence that a learner read or understood it. Older records with study time but no page-opening history continue to guided practice without inventing which pages were seen. Learners can still select any stage directly, and diagnostic support takes precedence.
- **Grade 2 regrouping instruction:** the three-digit pathway now explains and works subtraction across a zero as value-preserving trades and includes both operations in guided practice. It does not assess physical trades or independently chosen strategies. The revised guided task and reviewed fresh-form binding invalidate their earlier evidence and make pending diagnostic follow-ups based on the old forms unavailable. Unchanged authored-task evidence and diagnostic history remain recorded; prior generated-form exposures are not offered again as fresh mathematics.
- **Grade 2 operation coverage:** in 2.NBT.B.5 and 2.NBT.B.7, a newly issued fresh application form uses the opposite operation after a current fresh, first-try unaided independent success. In-progress forms resume unchanged; diagnostic follow-ups take precedence, and fixed, assisted and retried work is not treated as fresh unaided evidence for this selection. If no unseen form of the needed operation remains, the learner is offered authored practice rather than a falsely fresh replacement. Two answers do not establish fluency or mastery.
- **Grade 2 two-step story practice:** the story skill offers three difficulty levels with joining and taking away in either order, in stories or equations. The highest level also asks for an unknown starting amount. The same starting amount and changes share a mathematical identity across representations, operation order and unknown position, so repeats do not count as new facts. Earlier story questions without that identity remain recorded but cannot be retroactively matched. These choices sample selected structures, not all of 2.OA.A.1 or learner-written explanations.
- **Academy operation follow-up:** for 1.NBT.C.4, 1.NBT.C.5, 2.NBT.B.5, 2.NBT.B.7, 3.NBT.A.2, 4.NBT.B.4 and 5.NBT.B.7, a first unaided generated independent or application response matching the distinct, nonnegative opposite-operation result suggests a *possible* error. A different, previously unseen problem tests the same operation. A repeated matching response leads to an addition/subtraction explanation, an opened teaching page and successful guided practice, followed by another fresh check. A different numeric response does not support the pattern; assisted or nonnumeric probes and retests are inconclusive. The latest 20 episodes and all issued-form exposures persist locally across restarts. If reviewed forms change or unseen diagnostic mathematics runs out, the follow-up is unavailable rather than a repeat presented as fresh. Opening a page does not prove it was read, and one post-practice answer does not establish improvement, retention, mastery or a diagnosis.
- **Additional cohort follow-up:** K.CC.B.4b and K.CC.B.5 check a count one too high or low; K.OA.A.2 checks selected opposite-operation responses; 1.OA.B.3 checks a correct make-ten split followed by omitting the leftover; 2.NBT.A.4 checks a reversed comparison; and 5.NBT.A.3a checks a decimal shifted one place. A single response is only a possible pattern, including a possible counting slip. The same fresh-probe, explicitly opened instruction, guided-practice and fresh-retest sequence applies, with pattern-specific explanations. The Kindergarten and Grade 1 signals are limited to eligible independent forms; comparison and decimal signals also cover eligible application forms.
- **Fraction addition follow-up:** for 5.NF.A.1 only, an unaided first answer numerically equal to adding numerators and denominators separately on a fresh unlike-denominator addition problem offers a different addition probe. A second match suggests a possible error, not the learner's reasoning. The follow-up explains common-sized units, uses the existing guided addition, and requires a fresh unaided retest and a fresh check in the other stage. Equivalent numeric answers also match; subtraction and other fraction misconceptions are not classified. The pattern and instruction need educator and learner review.
- **Immediate other-context check:** after a successful unaided diagnostic retest for any of the 13 cohort objectives or the fraction-addition pilot, the learner is offered fresh mathematics in the other Academy stage (application or independent). An incorrect or assisted check calls for successful guided practice before another fresh check. Unresolved or unavailable checks block new reward and Academy delayed-retention eligibility, but ordinary practice remains open and earned rewards remain intact. If the finite pool is exhausted, guided practice can retry availability when additional eligible forms are available; changed reviewed definitions may still make the episode unavailable. No repeated form is relabeled fresh. This immediate check does not establish delayed transfer, mastery or improved learning.
- **Kindergarten counting pathway:** story practice counts sets of 0–6, 7–12 and 13–20 across three levels, using objects and ten frames. Promotion and readiness require unaided evidence in both representations. The same quantity shares one identity across formats for distinct-question counts; an unaided repeat can show a format was used, but is not counted as new mathematics. Existing answers without a quantity identity are preserved but cannot be retroactively matched across formats. Selecting an answer does not establish one-to-one pointing, oral counting, or independent construction.
- **Array follow-up pilot:** an unaided first response matching the authored rows-plus-columns distractor offers a fresh, different array question. A repeated matching response suggests—not confirms—a possible difficulty; a correct response does not corroborate it, and an assisted response is inconclusive. The recommendation offers the equal-row Academy lesson and guided construction. After documented study and a successful guided construction, the story offers a new unaided check, excluding recent story facts, the episode's trigger and issued follow-ups, reviewed lesson examples and issued Academy array forms. Earlier ordinary story exposures outside the recent window are not tracked. If random samples miss a fresh fact, the game searches all authored dimensions at the current level; if no eligible fact remains or the reviewed lesson binding is unavailable, it labels ordinary practice rather than treating it as a diagnostic. The latest 20 episodes per skill persist across restarts. A single post-practice result is not proof of improvement, mastery, or a clinical diagnosis. This story pilot applies only to the Grade 2 array distractor; other story error tags are not diagnostic sequences.
- **Evidence, not stars:** each answered question records its first response, any retry, hint use before answering, difficulty, representation, prompt, correct solution, explanation and response time. A first miss is saved even if the player leaves before retrying. Changing grades or restarting does not erase the learner profile.
- **Readiness is an estimate, not certified mastery:** the displayed percentage is `(1 + unaided first-response successes) / (2 + distinct questions)` within the latest 24 questions for that skill. Exact repeats count once; K–2 adaptive arithmetic also groups the same fact across pictures and equations. A miss or assisted response on a repeated fact prevents it from counting as an independent success. Unpractised skills display `--`. Hint-, workmat- or lesson-assisted answers and successful retries are not counted as independent success. Lifetime first-attempt accuracy remains separate and can include assisted answers.
- **Confidence-aware practice selection:** story scheduling can compare a cautious heuristic using the latest eight distinct retained examples and earlier retained examples, with additional weight for recent evidence and a small-sample adjustment toward neutral. The parent report shows both counts and the sample weight; neither the weight nor the heuristic is a probability of mastery. Repeats identified by recorded mathematical identities or question fingerprints count once. Recent repeats take precedence over older observations of the same fact, while a recent assisted or incorrect repeat remains non-independent. Successful formats and structures remain separately observable. Existing readiness, promotion and delayed-review rules are unchanged. Up to 128 earlier story questions are retained in addition to the latest 24; records lost before this feature, or beyond that limit, are reported as lacking details rather than reconstructed. Academy evidence remains separate.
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

The version-20 save schema preserves existing progress, records arithmetic fact identities for new story responses, stores Station Delivery checkpoints per route including the chosen load, and defaults migrated players to local desktop speech. Earlier mission checkpoints resume with a load of 16. Earlier saves migrate without inventing answered questions, fact identities, marks, fresh-form results, other-context checks, discarded story history or events; older saves receive conservative display preferences and no autoplay narration. Generated parameters, identities, exposure history, pending hints and retention eligibility at issue time are persisted. Historical fixed-task counts stay fixed history, with zero invented fresh successes. Existing marks remain permanent; new reward decisions require current qualifying evidence. Records predating version 5 retain conservative assistance migration.

Saves are written after answers and recorded course activity using a temporary file in the same directory, flushed and atomically replaced. The previous valid save is kept at `~/.tonys_math_adventure.json.bak`. Changed course tasks or generator definitions invalidate their current evidence, not already-earned rewards; old form exposures remain recorded.

If the main save is damaged, the game can recover the backup and shows a warning. If neither copy is valid, practice can continue in memory but saving is disabled so the damaged files are not silently replaced. Saves from a newer schema are also protected from overwrite. Write failures are logged and shown on screen; they are not reported as success.

## Expeditions and the collection

Click **Expeditions** on world selection or press **E**. Browse all nine grades, preview each mission and souvenir, and visit any unlocked location. **Play this grade** always starts ordinary practice, even with no marks. Locked routes explain how many more marks are needed.

- A new mark represents a distinct **core leaf target** with an unaided Academy application check **and either** demonstrated readiness in explicitly related story practice **or** an unaided Academy independent check. Academy-only targets can therefore earn marks without a legacy generator. Story readiness retains its highest-authored-level requirements.
- Reward checks must have a current unaided first response on their form, or be recovered through a genuine unaided delayed-retention check after successful independent and application practice. Different generated mathematics can therefore establish first-response success after a previous miss; repeating the same mathematics cannot. Immediate retries, revealed help and early reviews cannot manufacture eligibility. Current failed, pending-help or assisted nonguided checks require support before a new mark. Pending diagnostic and other-context follow-ups also block new marks, without removing marks already earned.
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

The CLI also exhaustively constructs the pilot's **102,024 stage renderings** (three renderings per per-lesson mathematical form) and independently checks their answers using inverse operations, cross multiplication, substitution or other exact properties. All have accepted, bounded-workspace exemplars. These are **not 102,024 distinct unseen problems**; exposure is shared across stages. Generator answer validation is separate from the course grader and does not prove that the prose, contexts, hints or assessment design are instructionally sound.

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

The Academy has fresh assessment families for 103 lessons, not its full 356-lesson inventory; its other lessons and guided examples remain fixed. Its evidence influences recommendations, story selection and new expedition rewards, but does not inflate story readiness. Most legacy skills still need authored difficulty levels, prerequisites, alternate representations and misconception tags. Full Mathematical Practices coverage, external instructional/outcome validation, accessibility validation and classroom infrastructure remain unfinished. Expeditions add stories and souvenirs, not character customization, boss assessments or free movement. Native local speech availability depends on the operating system and installed voices; the browser uses supported local voices only.

## Build conditions

Keep development balanced across release reliability, complete foundational learning pathways and genuinely math-driven gameplay; do not treat progress in one area as a substitute for the others. Expand prerequisites, diagnostics, fresh assessments, transfer and mathematical reasoning in reviewed groups rather than adding breadth without instructional depth. Classroom readiness, privacy, accessibility and real learner testing must advance alongside the product.

A lesson, pathway or grade is not complete merely because its content exists or automated checks pass. Preserve source distinctions and existing learner records, disclose assessment and accessibility limits, and validate both implementation and educational quality before making stronger claims. Use educator review and learner trials to evaluate the experience and outcomes.

### Fraction curriculum inventory

A preliminary Grade 3 inventory records proposed prerequisites, representations and misconception
labels. It checks lesson fields, not whether those labels correspond to working diagnostics,
remediation or every runtime prerequisite. Experimental difficulty buckets are not educator-validated
and do not drive adaptive selection. See the [fraction instructional review and misconception matrix](CURRICULUM_AUDIT.md#grade-4-5-fraction-instructional-review)
for current gaps. Neither the inventory nor a passing automated check establishes mastery or complete
standards coverage.

### Mathematical engine: first fraction slice

The existing Academy generates bounded fresh forms from `curriculum.assessments`, grades
`Task` responses in `curriculum.course`, and independently checks generated mathematics in
`curriculum.assessment_validation`. Story questions use the grade modules and `curriculum.core`
instead. The learning graph links these sources; Academy and story evidence remain separate.
Fraction strips and other representations are existing tools, not separate skill definitions.

For fresh Grade 4 like-fraction and Grade 5 unlike-fraction addition/subtraction forms,
`curriculum.fraction_engine` builds a structured rational expression and a certificate
with exact common-unit steps. Fresh Grade 3 and 4 equivalence forms also have certificates
for equal-part refinement, shared by their strip construction, ordered explanation and
written-fraction stages. The assessment validator separately checks the derivations and
answers; its existing representation-specific checks still apply. The written-fraction
stage accepts any valid supported alternative, not only the certificate's example.
Fresh Grade 3 and 4 fraction comparisons also carry common-unit derivations; their
answers are independently checked by cross-multiplication. These comparison tasks
still assess a symbol, not the learner's reasoning or a constructed visual model.
Fresh Grade 5 fraction-by-whole and fractional-area assessments share an exact product
derivation; the area assessment checks a prepartitioned visual overlap or square tiles.
Grade 3 number-line assessments use a product certificate for the number of unit steps
and their length. Their existing validator separately checks the displayed point, bounds,
and permitted partitions; valid alternate partitions remain accepted.
Fresh Grade 6 fraction-division forms carry a reciprocal derivation with a nonzero-divisor
precondition; the independent check verifies the result by inverse multiplication.
The existing Grade 5 fraction word-problem lesson now has fresh same-container stories asking for
totals, remainders or an unknown start. The unknown-start form uses the equation certificate;
the other forms use fraction-sum certificates. Equivalent operand pairs share exposure across
stages and variants. These bounded text-entry problems do not assess estimates, diagrams, or
student-generated explanations, and their variants are not validated difficulty levels.
The arithmetic engine also supports bounded nested rational expression trees. Each generated
arithmetic certificate includes a rule-by-rule evaluation tree, checked separately with integer
identities; division by zero is rejected. A reusable exact rational-operation registry supplies
addition, subtraction, multiplication and division to the expression evaluator and fraction
derivations, while the independent checker uses separate identities. Nested expressions are an
engine capability, not yet a new Academy challenge family or a symbolic algebra system.
Both arithmetic and affine engines now use the same immutable objects from
`curriculum.expressions`: `RationalTerm`, named `Variable` objects, `BinaryExpression`,
`PowerExpression`, `FunctionExpression`, and `Equation`. Fraction comparison and denominator-scaling objects also
live in this module. The existing `FractionExpression` and `AlgebraicExpression`
imports remain compatibility aliases for `BinaryExpression`, so the same subtree
can be used in arithmetic and equations without conversion. Closed arithmetic
still rejects variables; sharing a representation does not widen either engine's
mathematical domain or merge their independent verification logic. Written rational
terms retain their original numerators and denominators. The general engine described below
uses the extended objects; the legacy lesson-certificate engine remains restricted to `x`.
The bounded lesson equation engine represents one rational variable and reduces supported expression
trees to affine forms, rejecting nonlinear intermediate products, nonconstant divisors, division by zero and
equations without a unique solution. A small reusable registry defines three exact affine-equation
transformations and their preconditions; the separate verifier checks them independently.
Certificates now also record the ordered equations after
subtracting the right-side variable term, subtracting the left-side constant, and dividing by the
nonzero coefficient. A separate checker validates every affine rule and transformation and
substitutes the answer. These checked steps can now be displayed through the explicit solution-help action.
Existing Grade 6 one-step equation assessments use these certificates without changing
their prompts, identities or saved evidence. Existing Grade 7 and Algebra two-step equations and
Grade 8 two-sided equations now also use checked certificates. More general nested equation trees
are not yet Academy tasks. The same bounded affine representation can establish equality for
all rational inputs by matching checked coefficients and constants, or exhibit a rational
counterexample. Grade 6 distributive-equivalence checks use these certificates; they do not
grade student-written symbolic proofs.
Certificates are reconstructed for generated forms, not stored in learner saves. Other
families do not yet have certificates, conceptual difficulty dimensions, or engine-specific
evidence; existing validation and learning behavior remain in place.
These lesson-specific certificates are not formal theorem proofs, educator review,
or evidence of learner outcomes.

### General symbolic mathematics engine

`curriculum.math_engine.MathematicalEngine` is an originally written, reusable exact
symbolic engine, also available as `SkillEngine.math`. It uses the same expression
objects as the existing lessons rather than converting to a separate expression language.
It provides:

- Named variables, nested arithmetic, integer powers, and multivariable polynomial expansion.
- Exact rational-function arithmetic, collecting like terms, and polynomial-quotient
  cancellation. It does not claim complete multivariable factorization or canonicalization.
- Exact simultaneous substitution. Decimal text is converted from its written digits to
  rational values; direct floating-point inputs and executable Python constructs are rejected.
- Registered `abs`, `sqrt`, `min`, and `max` functions. Irrational square roots remain
  exact symbolic objects; constant radical squares reduce exactly, without decimal approximation.
- Algebraic equivalence with an explicit `undetermined` result when function identities
  are outside the checker. `different` means not an identity, not different at every input.
- Complete real solution sets for univariate rational-function equations whose normalized
  numerator has degree at most two, including exact irrational quadratic roots, repeated
  roots, identities, contradictions, and exclusions from the original denominators.
- Rational affine systems of up to eight equations and eight variables, using registered
  reversible row operations. Results distinguish unique, inconsistent, and parametric
  solution sets; free variables retain their declared names.
- Structured rectangle area/perimeter, triangle area, and right-triangle hypotenuse
  relationships. `formula` checks nonnegative exact inputs; callers must supply consistent
  units. These are authored geometry formulas, not machine proofs of geometric theorems
  or a unit-analysis system.
- Authored `SkillBlueprint` definitions with exact parameter domains and multiple
  evaluate/simplify/solve forms. A seed reproduces the selected form, parameters,
  mathematical prompt and checked solution. Invalid forms fail explicitly rather than
  silently rerolling or changing the requested mathematics.

```python
from curriculum.skill_engine import SkillEngine

math = SkillEngine().math
expanded = math.expand("(x+y)**3")
exact = math.evaluate("0.1+0.2").value       # Fraction(3, 10)
roots = math.solve("x**2-2=0")              # two exact symbolic real roots
system = math.solve_system(("2*x+y=7", "x-y=2"))
area = math.formula("triangle.area", {"base": 3, "height": 5}).value
steps = math.explain(roots)
assert math.verify(roots.certificate)
```

Every public calculation and solver checks its certificate before returning. Rewrite
certificates contain the source, simultaneous bindings, ordered rule-labelled intermediate
expressions, earlier-step references, domain obligations and conclusion. System certificates
also record every row operation and resulting matrix. The separate
`curriculum.symbolic_validation` checker uses independent coefficient identities,
quadratic-number-field substitution, and row-operation replay; it never invokes the
generator, normalizer or registered transformation implementations. Tests deliberately
corrupt those implementations and certificates.

Domain conditions are part of the result, not decorative hints: simplifying `x/x` gives
`1` **with `x != 0`**, and simplifying `0*(1/x)` retains that restriction too.
Nonpositive powers require a nonzero base, so `0**0` is rejected. Real square roots
retain nonnegative-argument conditions. `.value` refuses unresolved conditions, and
`.evaluate` requires bindings for remaining variables and conditions. Do not detach
`.expression` from `.conditions` and then claim an unconditional identity.

The engine has explicit resource limits: depth 32, integer powers from -64 through 64,
polynomial degree 64 and 128 expanded terms, 4096-bit rational components, and finite
expression/work budgets. Text parsing additionally limits input to 4096 characters and
255 expression nodes. Unsupported operations raise errors; there are no approximate
numeric fallbacks. This is a general-purpose symbolic core, **not an unrestricted CAS
or a formal theorem prover**: arbitrary-degree solving, transcendental functions,
general inequalities, calculus, and geometric theorem proving are not implemented.

The Academy still uses its reviewed generators, saved parameters and learner-evidence
rules. New blueprints are an authoring API, not automatic educator review, difficulty
calibration, or certification of every Academy lesson. Existing legacy generated assessment
IDs, parameters and definitions remain unchanged. Saved parameter vectors now accept up to
nine integers for the new datasets, while older vectors remain valid. New optional
construction metadata, like the earlier variable names, changes complete serialized
challenge content: old content-pinned references correctly detect that drift;
learner saves do not persist those references or certificates and need no migration.

### Shared data, probability and geometry models

The same mathematical API also exposes `summarize`, `frequency_model`, `sample_space`,
`affine_image`, `plane_measurements`, `prism`, `circular_measurements`, and
`exact_distance`. They return immutable `DomainCertificate` objects with exact givens,
ordered rule-labelled steps, and named rational `claims`. `math.verify` and
`math.explain` accept these certificates. Their independent checker does not call the
model builders or assessment renderers.

```python
from fractions import Fraction

data = math.summarize((1, 2, 3, 7, 9))
assert data.claims["median"] == 3
chance = math.sample_space(3, 3, 4)  # two independent uniform draws; event: sum = 4
assert chance.claims["probability"] == Fraction(1, 3)
steps = math.explain(chance)
assert math.verify(chance)
```

These models now drive **23 additional reviewed core lesson bindings**: **13 geometry**
and **10 statistics/probability** expectations. New practice includes:

- Means, medians, ranges, MAD and IQR on six- through nine-observation datasets.
  Dot plots preserve repeats; histograms use explicit left-inclusive/right-exclusive
  bins; box plots use median-of-halves quartiles excluding an odd overall median.
- Finite ticket models, supplied empirical frequencies, and tables classifying every
  ordered pair in two independent uniform draws. An incorrect event table fails even
  when its number of marked cells is correct. Proportional frequency models and
  reversed symmetric sample-space axes do not create fresh exposure identities.
- Whole coordinate triangle images, including composed motions and origin-centered
  dilations by two or one-half. Read-only given figures and corresponding vertex
  labels accompany the learner's construction in both interfaces.
- Area-constrained triangle/rectangle construction, accepting valid alternatives
  rather than only the stored exemplar; fractional prism packing and face-area
  sums; exact coefficients of pi for circles and round solids; rational Pythagorean
  lengths and coordinate distances.

The finite scope of each family is recorded in the reproducible curriculum audit.
Structural difficulty bands are not educator-calibrated. The empirical activities
use supplied observations, not collected trials or learner-run simulations. Geometric
models do not add constructed nets, arbitrary decompositions, irrational-length entry,
general theorem proving or unit analysis. Checked example solutions are not proofs
of learner reasoning; revealing them remains recorded assistance.
An application-stage label alone does not establish transfer to unfamiliar situations.

### Shared measurement, ratio and percent models

`convert_units`, `ratio_model`, `proportional_model`, `test_proportion`, and
`percent_model` extend the same checked-certificate API. The immutable `math.units`
registry defines exact factors and stable unit identifiers. Conversions reject unknown
units, mixed dimensions, and mixed systems; these are not temperature or general
physical-unit algebra models.

```python
converted = math.convert_units(Fraction(3, 2), 3, 2)  # meters to centimeters
assert converted.claims["converted"] == 150
table = math.proportional_model(3, 7, (0, 1, 6))
assert table.claims["output_3"] == 14
check = math.test_proportion(((0, 1), (1, 3), (2, 5)))
assert check.claims["fits_proportion"] == 0  # equal differences alone are insufficient
original = math.percent_model(60, -25, mode=1)
assert original.claims["base"] == 80  # undo a 25% decrease by dividing by 3/4
```

These add **13 reviewed core lesson bindings** in grades 4-7. Grade 4 conversion
practice uses whole-number larger-to-smaller amounts; grade 5/6 includes rational
amounts and both directions. Grade 6 rates use whole-number reference quantities;
grade 7 includes fractions on both sides and reciprocal unit orientation. Learners
construct every requested ratio-table/graph point, check all supplied pairs for
proportionality, distinguish part-to-part from part-to-whole ratios, and calculate
percentage parts, unknown wholes, single changes and unknown original prices.
Equivalent fraction spellings and changing the percentage question's unknown do
not inflate mathematical exposure counts.

Proportionality certificates establish only that the supplied finite pairs fit a
single `y=k*x`, not a rule for unobserved data. Fresh practice does not yet include
general equation authoring, mixed-unit multi-operation construction, compound
percentage changes, interest, percent error or unrestricted explanations. Existing
authored examples in these areas remain available. Unit definitions are shared
declarative facts; verification uses independent arithmetic, not the conversion
builder.

### Inequality solution sets, not just boundaries

`math.solve_inequality(a, b, c, relation)` solves a given `a*x+b relation c` over
the real numbers for nonzero rational `a`. Its checked certificate records subtracting
the constant, dividing by the coefficient, reversing the relation for a negative
divisor, and constructing the corresponding ray. Zero-coefficient inequalities are
explicitly unsupported rather than being returned as a misleading boundary.

```python
ray = math.solve_inequality(-2, 1, 7, "<=")
assert ray.claims["boundary"] == -3
assert ray.claims["direction"] == 1  # right, toward larger real values
assert ray.claims["endpoint_included"] == 1
assert math.verify(ray)  # all real x >= -3, not just x = -3
```

Reviewed fresh practice now serves `6.EE.B.8` and `7.EE.B.4b`. The existing
number-line task supports a `solution_relation` constraint with a single boundary.
Learners independently choose the boundary, ray direction and endpoint type.
Desktop keys **L/R** select the ray direction, **O/C** select open/closed, and
arrows plus Enter place or replace the boundary. Browser controls use labeled
native selects and exact fraction inputs, including without JavaScript.
Neither interface preselects a direction or endpoint type.

The renderer shows the learner's response, not the target; arrows explicitly
continue beyond the displayed window. Boundary-only answers, the wrong side, and
incorrect endpoint inclusion fail separately with focused feedback. Revealed
derivations remain assisted after reset/restart. The new optional constraint does
not change old task/source fingerprints when absent; content-pinned references
still detect complete serialized-content drift.

Fresh grade 6 rays are strict; grade 7 includes all four relations and negative
or fractional coefficients. Live boundaries are integers/half-integers in the
display range. These tasks do not assess unrestricted inequality authoring,
compound inequalities, zero-coefficient solution sets, or intersections with
integer/nonnegative context domains. Existing fixed examples remain available.

### Checked roots and irrational estimates

`math.power_roots(value, degree=2)` returns every real solution of a square or cube
equation when the roots are rational. Positive square equations include both
signs; zero and cube equations have one real solution. Negative square radicands
and irrational results are explicitly rejected by this rational-only operation.
It is not a general cubic-equation solver.

`math.root_bounds(value, degree=2, places=1)` instead supplies certified consecutive
decimal-grid bounds and a nearest estimate for a real square/cube root. It uses
integer/rational arithmetic, never floating-point root evaluation. Precision is
bounded to zero through three decimal places; ties round away from zero. Bounds
coincide exactly when the root lies on that grid, not whenever the root is rational.
Independent verification checks the bounding powers, grid spacing, midpoint
comparison and rounding. Both APIs provide readable, verified derivations.

```python
roots = math.power_roots(Fraction(9, 4))
assert roots.results == (Fraction(-3, 2), Fraction(3, 2))
estimate = math.root_bounds(2, places=2)
assert estimate.claims["lower"] == Fraction(141, 100)
assert estimate.claims["upper"] == Fraction(142, 100)
assert estimate.claims["nearest"] == Fraction(141, 100)
assert math.verify(estimate)
```

Fresh `8.EE.A.2` practice has **50** per-lesson forms for positive rational square
and cube constants, distinguishing principal square roots, complete real solution
sets and positive geometric lengths. Fresh `8.NS.A.2` has **210** forms for
nonsquare integer radicands through 120 at tenth/hundredth precision. Learners
enter both consecutive bounds and a rounded estimate, plot a nearest-tenth
estimate, or propagate side bounds to square-perimeter bounds. A plotted rational
estimate is explicitly not an exact irrational point. Equivalent root fractions
share exposure; taught and authored cases are excluded. These tasks do not assess
unrestricted symbolic roots, proofs of irrationality or arbitrary irrational
expression estimates.

This leaves **184 core lessons without fresh generators**. Existing generators still
need broader instructional structures, representations and explanations. Compound
and degenerate inequality solution sets, broader root/irrational interactions, broader measurement,
sampling/simulation, unrestricted arguments and many grade-specific scope gaps remain.
Automated correctness and keyboard/axe/reflow checks do not replace educator review,
device/assistive-technology trials, delayed learner studies or evidence of effectiveness.

### Unified skill-generation entry point

`curriculum.skill_engine.SkillEngine` provides an originally written registry and API over
the existing reviewed Academy generators; it does not copy an external implementation or
skill library. Each registered skill exposes its lesson ID, grade, family, bounded scope
and supported stages. Lessons without a fresh-form binding are not advertised, and changed
lesson sources require re-review.

```python
from curriculum.skill_engine import SkillEngine

engine = SkillEngine()
challenge = engine.generate("5.NF.A.1", "independent", seed=42)
if challenge is not None:
    reference = engine.reference(challenge)
    same_challenge = engine.replay(reference)
```

Generation uses the existing reviewed pools, renderers and independent validators. Pass
existing mathematical exposure keys as `seen` to avoid prior mathematics; exhaustion returns
`None`, not an unreviewed replacement. Reproducibility requires the same code, content, stage,
seed and exposure set. References pin the exact parameters, assessment definition and a
SHA-256 digest of the complete task and certificate, including nested proofs. Replay checks
for changed content rather than trusting that a seed stays stable across versions. A digest
detects changes; it is not an authenticity signature or a mathematical proof.

Grade 4 and 5 fraction-addition/subtraction skills advertise a `fraction_structure`
generation control. `engine.fraction_structures(skill_id)` lists the structures actually
available; `engine.fraction_structure(skill_id, parameters)` describes a reviewed form.
These distinguish the **written** denominators as equal, one a multiple of the other,
sharing a factor without divisibility, or coprime, and report how many terms must be
converted to the least common denominator. They do not silently reduce the given fractions
before describing the task.

```python
from curriculum.skill_engine import FractionConstraints

challenge = engine.generate(
    "5.NF.A.1", "application", seed=42,
    fraction=FractionConstraints(operation="subtract", denominator_relation="shared_factor",
                                 conversions=2, max_common_denominator=24),
)
```

All supplied constraints must hold. Filtering shares the existing exposure rules and still
builds and independently validates the selected challenge. An impossible request raises
`ValueError`; an existing matching subpool exhausted by `seen` returns `None`, without
falling back to another structure. The existing deduplicated Grade 5 pool currently has
multiple-related and shared-factor forms, but no written-coprime forms; those requests are
rejected rather than expanding the reviewed domain. These controls describe mathematical
structure, not empirically calibrated difficulty. They are engine APIs, not yet learner-facing
difficulty settings or automatic adaptive selection.

`engine.explain(challenge)` returns ordered `SolutionStep` records with rule identifiers
and readable statements. The complete challenge is reconstructed and independently checked
before its certificate is rendered. Supported fraction arithmetic, equivalence and comparison
forms and bounded affine equation/equivalence forms share this presentation; forms without a
certificate do not receive an invented derivation. The renderer is not a proof verifier.
These are mathematical solution steps, not automatically reviewed grade-specific instruction,
and they may include neutral transformations such as subtracting zero.

Both interfaces reveal these steps only on an explicit solution-help request, never just by
opening a task or asking for the ordinary hint. Help is recorded against the active form before
display; viewing a solution does not submit an answer. Resetting, closing, or reopening cannot
turn the ensuing response into unaided evidence. Displayed steps are temporary UI state; the
assistance record uses the existing persistent support-event mechanism.

Desktop and browser Academy offers now use this shared engine through `CourseProgress`,
including diagnostic probes, retests and transfer tasks, complementary-operation selection,
and saved-form reconstruction. One-lesson entry points avoid loading the entire catalog
for an offer. Selection accepts the caller's existing random stream without reseeding;
diagnostic eligibility and shared mathematical-exposure rules stay in force. Existing
assessment IDs, generated assessment content and save formats are unchanged; solution help
is a new opt-in control.
Rebuilding existing saved parameters does not retroactively add a content digest to old
records; content-pinned references remain an engine API, not yet persisted in learner saves.
This unifies access to existing
bounded families, not their underlying mathematical representations; it adds no new grade
coverage, calibrated difficulty tiers, universal derivations or learner-mastery claims.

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

The browser runner starts and cleans up a temporary learner/server, scans pages with axe, submits all ten response modes using keyboard-operable controls, and checks focused feedback, 200% text/high contrast, 320 CSS-pixel reflow, no-JavaScript grading, local-only opt-in speech and absence of external runtime requests. CI runs both the Python suite and the browser checks on Ubuntu. Python tests cover schema migration, exact shared grading, stale forms, fresh/help evidence and conflicting saves. These are bounded automated checks, **not an accessibility conformance report or AT/user study**.
