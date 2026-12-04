import os
import random
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame

import game_ui
import math_adventure as ma
import visuals
from fraction_ui import FractionStripTool
from expeditions import LOCATION_BY_KEY, ExpeditionProgress
from interaction_ui import BaseTenTool
from learning import CATALOG, LearnerProfile, Selection, skill_key
from lesson_ui import PlaceValueLessonTool
from players_ui import PlayersTool
from lessons import ArithmeticLesson
from manipulatives import BaseTenBoard, BaseTenSpec, FractionStrip, FractionStripBoard, FractionStripSpec
from storage import SaveError, SaveStore, new_save
from course_progress import CourseProgress
from course_ui import CourseTool
from curriculum.course import Response
from diagnostics import ARRAY_SIGNAL, ARRAY_SKILL


class SpeakerPrivacyTests(unittest.TestCase):
    def test_local_default_never_starts_online_synthesis_and_revocation_cancels_queued_work(self):
        with patch.object(game_ui, "edge_tts") as edge, \
             patch.object(pygame.mixer, "get_init", return_value=(44100, -16, 1)), \
             patch.object(game_ui.os, "makedirs"), \
             patch.object(game_ui.os.path, "exists", return_value=False), \
             patch.object(game_ui.threading, "Thread") as thread, \
             patch.object(game_ui.Speaker, "_say_fallback") as fallback:
            speaker = game_ui.Speaker()
            speaker.say("Hello")
            fallback.assert_called_once_with("Hello")
            thread.assert_not_called()
            edge.Communicate.assert_not_called()
            speaker.set_online(True)
            speaker.say("Hello again")
            thread.assert_called_once()
            old_generation = speaker.generation
            speaker.set_online(False)
            speaker._synthesize("Hello again", "unused", old_generation)
            edge.Communicate.assert_not_called()

    def test_explicit_opt_in_uses_the_online_provider(self):
        requests = []

        class FakeEdge:
            @staticmethod
            def Communicate(text, voice, rate):
                requests.append((text, voice, rate))

                class Clip:
                    async def save(self, path):
                        Path(path).write_bytes(b"audio")
                return Clip()

        with tempfile.TemporaryDirectory() as directory, \
             patch.object(game_ui, "edge_tts", FakeEdge), \
             patch.object(pygame.mixer, "get_init", return_value=(44100, -16, 1)), \
             patch.object(game_ui.Speaker, "CACHE_DIR", directory):
            speaker = game_ui.Speaker()
            speaker.set_online(True)
            path = speaker._cache_path("Hello")
            speaker._synthesize("Hello", path, speaker.generation)
            self.assertEqual(requests, [("Hello", speaker.VOICE, speaker.RATE)])
            self.assertEqual(Path(path).read_bytes(), b"audio")
            with patch.object(speaker, "_play_file", return_value=True) as play:
                speaker.update()
                play.assert_called_once_with(path)

    def test_local_voice_failure_is_reported_and_online_playback_falls_back_to_spoken_text(self):
        with patch.object(game_ui, "edge_tts", None), patch.object(pygame.mixer, "get_init", return_value=None):
            speaker = game_ui.Speaker()
            speaker.fallback_ok = False
            with self.assertLogs(level="WARNING"):
                speaker.say("Hello")
            self.assertIn("unavailable", speaker.notice)
            speaker.online_voice = True
            speaker.ready = (speaker.generation, "file", "clip.mp3", "Hello")
            with patch.object(speaker, "_play_file", return_value=False), \
                 patch.object(speaker, "_say_fallback") as fallback:
                speaker.update()
                fallback.assert_called_once_with("Hello")
                self.assertIn("could not play", speaker.notice)


class BaseTenInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        env.start()
        cls.addClassCleanup(env.stop)
        pygame.init()
        cls.addClassCleanup(pygame.quit)

    def tool(self, spec: BaseTenSpec = BaseTenSpec(tens=1, ones=4, maximum=99)):
        return BaseTenTool(BaseTenBoard(spec), lambda size: pygame.font.Font(None, size), "Build a number.")

    def test_triangle_classification_drawings_have_the_indicated_angles(self):
        for name in ("acute", "right", "obtuse"):
            points = visuals.shape_points(f"{name} triangle", (200, 200), 200)
            dots = []
            for index in range(3):
                vertex, a, b = points[index], points[(index + 1) % 3], points[(index + 2) % 3]
                dots.append((a[0] - vertex[0]) * (b[0] - vertex[0]) +
                            (a[1] - vertex[1]) * (b[1] - vertex[1]))
            if name == "acute":
                self.assertTrue(all(dot > 0 for dot in dots))
            elif name == "right":
                self.assertTrue(any(abs(dot) < 0.0001 for dot in dots))
            else:
                self.assertTrue(any(dot < 0 for dot in dots))

    def test_protractor_draws_labeled_scale_and_angle_ray(self):
        surface = pygame.Surface((1000, 400))
        game_ui.TEXT = game_ui.Text()
        with patch.object(visuals, "ray", wraps=visuals.ray) as draw_ray, \
             patch.object(game_ui, "blit_text", wraps=game_ui.blit_text) as draw_text:
            game_ui.draw_visual(surface, pygame.Rect(0, 0, 1000, 400), ("protractor", 45), (80, 120, 180))
        self.assertEqual([call.args[2] for call in draw_ray.call_args_list], [0, 45])
        self.assertEqual([call.args[1] for call in draw_text.call_args_list], [str(n) for n in range(0, 181, 10)])

    def test_cube_layer_diagram_draws_each_cube_and_layer(self):
        surface = pygame.Surface((900, 252))
        game_ui.TEXT = game_ui.Text()
        with patch.object(pygame.draw, "rect", wraps=pygame.draw.rect) as draw_rect, \
             patch.object(game_ui, "blit_text", wraps=game_ui.blit_text) as draw_text:
            visuals._cube_layers(game_ui, surface, pygame.Rect(20, 16, 860, 220),
                                 ("cube_layers", 2, 3, 3), (80, 120, 180))
        self.assertEqual(draw_rect.call_count, 2 * 2 * 3 * 3)
        self.assertEqual([call.args[1] for call in draw_text.call_args_list], ["Layer 1", "Layer 2", "Layer 3"])

    def test_triangular_prism_net_has_three_rectangles_and_two_triangles(self):
        surface = pygame.Surface((900, 252))
        game_ui.TEXT = game_ui.Text()
        with patch.object(pygame.draw, "rect", wraps=pygame.draw.rect) as draw_rect, \
             patch.object(pygame.draw, "polygon", wraps=pygame.draw.polygon) as draw_polygon, \
             patch.object(game_ui, "blit_text", wraps=game_ui.blit_text) as draw_text:
            visuals._triangular_prism_net(game_ui, surface, pygame.Rect(20, 16, 860, 220),
                                          ("triangular_prism_net", 3, 4, 5, 2), (80, 120, 180))
        self.assertEqual(draw_rect.call_count, 6)
        self.assertEqual(draw_polygon.call_count, 4)
        self.assertEqual([call.args[1] for call in draw_text.call_args_list], ["6", "8", "10", "6", "6"])

    def test_histogram_bars_match_counts_and_touch_bin_boundaries(self):
        surface = pygame.Surface((900, 252))
        game_ui.TEXT = game_ui.Text()
        inner = pygame.Rect(20, 16, 860, 220)
        with patch.object(pygame.draw, "rect", wraps=pygame.draw.rect) as draw_rect:
            visuals._histogram(game_ui, surface, inner, ("histogram", 1, 2, (1, 4, 0, 3)), (80, 120, 180))
        bars = [call.args[2] for call in draw_rect.call_args_list[::2]]
        plot_height = inner.h - 70
        self.assertEqual([bar.h for bar in bars], [round(n * plot_height / 5) for n in (1, 4, 3)])
        self.assertEqual(bars[0].right, bars[1].left)
        self.assertGreater(bars[2].left, bars[1].right)

    def test_box_plot_draws_five_number_positions(self):
        surface = pygame.Surface((900, 252))
        game_ui.TEXT = game_ui.Text()
        with patch.object(visuals, "number_line", return_value=(lambda value: value * 10, 200)), \
             patch.object(pygame.draw, "line", wraps=pygame.draw.line) as line, \
             patch.object(pygame.draw, "rect", wraps=pygame.draw.rect) as rect:
            visuals._boxplot(game_ui, surface, pygame.Rect(20, 16, 860, 220),
                             ("boxplot", 1, 3, 6, 9, 13), (80, 120, 180))
        self.assertEqual(line.call_args_list[0].args[2:4], ((10, 142), (130, 142)))
        self.assertEqual((rect.call_args_list[0].args[2].left, rect.call_args_list[0].args[2].right), (30, 90))
        self.assertEqual(line.call_args_list[-1].args[2][0], 60)

    def test_tool_text_fits_long_words_in_a_small_area(self):
        tool = self.tool()
        area = pygame.Rect(10, 20, 120, 70)
        drawn = []

        class CaptureSurface:
            def blit(self, image, position):
                drawn.append(image.get_rect(topleft=position))

        tool.text(CaptureSurface(), "extraordinaryunbrokenmathematicalword " * 3, area, 28)
        self.assertTrue(drawn)
        self.assertTrue(all(area.contains(rect) for rect in drawn))

    def test_dragging_trades_only_on_release_and_never_loses_value(self):
        for spec, large, small, remainder in ((BaseTenSpec(tens=1, ones=4, maximum=99), 10, 1, 4),
                                               (BaseTenSpec(hundreds=1), 100, 10, 0)):
            with self.subTest(large=large):
                tool = self.tool(spec)
                total = tool.board.total
                source = tool.blocks(large)[0][1].center
                target = tool.columns[small].center
                tool.pointer_down(source)
                tool.pointer_move(target)
                self.assertEqual((tool.board.count(large), tool.board.count(small)), (1, remainder))
                tool.pointer_up(target)
                self.assertEqual((tool.board.count(large), tool.board.count(small)), (0, 10 + remainder))
                self.assertEqual(tool.board.total, total)
                tool.pointer_down(tool.blocks(small)[0][1].center)
                tool.pointer_up(tool.columns[large].center)
                self.assertEqual((tool.board.count(large), tool.board.count(small)), (1, remainder))
                self.assertEqual(tool.board.total, total)
                tool.pointer_up(tool.columns[large].center)
                self.assertEqual(tool.board.total, total)

    def test_invalid_drops_cancelled_drags_and_trades_give_feedback_without_mutating(self):
        tool = self.tool()
        source = tool.blocks(1)[0][1].center
        tool.pointer_down(source)
        tool.pointer_up(tool.columns[10].center)
        self.assertIn("need 10", tool.message)
        self.assertTrue(tool.error)
        self.assertEqual(tool.board.total, 14)
        tool.pointer_down(source)
        tool.pointer_up((-30, -30))
        self.assertTrue(tool.error)
        self.assertEqual(tool.board.total, 14)
        tool.pointer_down(source)
        tool.cancel_pointer()
        tool.pointer_up(tool.remove_rect.center)
        self.assertEqual(tool.board.total, 14)

    def test_supply_remove_reset_and_keyboard_use_the_same_mat(self):
        tool = self.tool()
        supply = next(b.rect for b in tool.controls() if b.action == ("add", 1))
        tool.pointer_down(supply.center)
        tool.pointer_up(tool.columns[10].center)
        self.assertEqual(tool.board.total, 14)
        tool.pointer_down(supply.center)
        tool.pointer_up(tool.columns[1].center)
        self.assertEqual(tool.board.total, 15)
        tool.pointer_down(tool.blocks(1)[0][1].center)
        tool.pointer_up(tool.remove_rect.center)
        self.assertEqual(tool.board.total, 14)
        tool.handle_key(pygame.K_LEFT)
        self.assertEqual(tool.focus, 10)
        tool.handle_key(pygame.K_s)
        tool.handle_key(pygame.K_RIGHT)
        tool.handle_key(pygame.K_g)
        self.assertEqual((tool.board.count(10), tool.board.count(1)), (1, 4))
        tool.handle_key(pygame.K_DELETE)
        self.assertEqual(tool.board.total, 13)
        tool.handle_key(pygame.K_r)
        self.assertEqual(tool.board.total, 14)
        tool.handle_key(pygame.K_c)
        self.assertEqual(tool.board.total, 0)
        tool.handle_key(pygame.K_RETURN)
        self.assertEqual(tool.board.total, 1)

    def test_paging_keeps_every_ungrouped_block_reachable_and_clamps_after_clear(self):
        tool = self.tool(BaseTenSpec(ones=999))
        seen: set[int] = set()
        pages = (999 + tool.page_size(1) - 1) // tool.page_size(1)
        for page in range(pages):
            seen.update(index for index, _ in tool.blocks(1))
            tool.draw(pygame.Surface((1920, 1080)))
            if page < pages - 1:
                tool.perform(("next", 1))
        self.assertEqual(seen, set(range(999)))
        tool.perform(("group", 1))
        self.assertEqual(tool.board.total, 999)
        tool.perform(("clear", 0))
        self.assertTrue(all(page == 0 for page in tool.pages.values()))
        self.assertEqual(tool.blocks(1), [])

    def test_canonical_numbers_fit_without_hiding_hundreds_on_another_page(self):
        for spec in (BaseTenSpec(tens=1, ones=9, maximum=19),
                     BaseTenSpec(tens=9, ones=9, maximum=99), BaseTenSpec(9, 9, 9)):
            tool = self.tool(spec)
            for unit in tool.board.units:
                blocks = tool.blocks(unit)
                self.assertEqual(len(blocks), tool.board.count(unit))
                for _, rect in blocks:
                    self.assertTrue(tool.columns[unit].contains(rect))
                    self.assertLessEqual(rect.bottom, 777)


class FractionStripInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()
        cls.addClassCleanup(pygame.font.quit)

    def tool(self):
        return FractionStripTool(FractionStripBoard(FractionStripSpec(
            FractionStrip(1, 2), FractionStrip(0, 4), (1, 2, 3, 4, 6, 8))),
            lambda size: pygame.font.Font(None, size), "Build and compare fractions.")

    def test_drag_preview_commits_only_on_release_and_cancellation_does_not_change_amounts(self):
        tool = self.tool()
        rect = tool.strips[1]
        target = (rect.centerx, rect.centery)
        tool.pointer_down((rect.left, rect.centery))
        tool.pointer_move(target)
        self.assertEqual(tool.display_strip(1), FractionStrip(2, 4))
        self.assertEqual(tool.board.strip(1), FractionStrip(0, 4))
        tool.cancel_pointer()
        tool.pointer_up(target)
        self.assertEqual(tool.board.strip(1), FractionStrip(0, 4))
        tool.pointer_down(target)
        tool.pointer_up(target)
        self.assertEqual(tool.board.strip(1), FractionStrip(2, 4))
        tool.handle_key(pygame.K_RETURN)
        self.assertIn("Same length!", tool.message)
        self.assertFalse(tool.error)
        tool.pointer_down(target)
        tool.pointer_up(tool.strips[0].center)
        self.assertEqual(tool.board.strip(1), FractionStrip(2, 4))
        self.assertTrue(tool.error)

    def test_parts_buttons_and_keyboard_preserve_exact_values_and_show_invalid_trade_feedback(self):
        tool = self.tool()
        invalid = next(b for b in tool.controls() if b.action == ("parts-0", 3))
        self.assertFalse(invalid.enabled)
        tool.pointer_down(invalid.rect.center)
        tool.pointer_up(invalid.rect.center)
        self.assertTrue(tool.error)
        self.assertIn("cannot", tool.message)
        self.assertEqual(tool.board.strip(0), FractionStrip(1, 2))
        tool.handle_key(pygame.K_RIGHTBRACKET)
        self.assertEqual(tool.board.strip(0), FractionStrip(2, 4))
        tool.handle_key(pygame.K_RIGHTBRACKET)
        self.assertEqual(tool.board.strip(0), FractionStrip(3, 6))
        tool.handle_key(pygame.K_LEFTBRACKET)
        self.assertEqual(tool.board.strip(0), FractionStrip(2, 4))
        tool.handle_key(pygame.K_DOWN)
        tool.handle_key(pygame.K_RIGHT)
        tool.handle_key(pygame.K_RIGHT)
        tool.handle_key(pygame.K_RETURN)
        self.assertTrue(tool.error)
        self.assertIn("different partitions", tool.message)
        tool.handle_key(pygame.K_UP)
        tool.handle_key(pygame.K_LEFTBRACKET)
        tool.handle_key(pygame.K_RETURN)
        self.assertFalse(tool.error)
        tool.handle_key(pygame.K_c)
        self.assertEqual(tool.board.strip(0).value, 0)
        tool.handle_key(pygame.K_r)
        self.assertEqual(tool.board.strip(0), FractionStrip(1, 2))

    def test_zero_whole_edges_and_largest_authored_partition_render_with_same_whole_alignment(self):
        tool = self.tool()
        allowed = (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24, 32)
        tool.board = FractionStripBoard(FractionStripSpec(FractionStrip(31, 32), FractionStrip(15, 16), allowed))
        for row, rect in enumerate(tool.strips):
            for numerator, x in ((0, rect.left), (tool.board.strip(row).denominator, rect.right)):
                point = (x, rect.centery)
                tool.pointer_down(point)
                tool.pointer_up(point)
                self.assertEqual(tool.board.strip(row).numerator, numerator)
        self.assertEqual(tool.strips[0].x, tool.strips[1].x)
        self.assertEqual(tool.strips[0].w, tool.strips[1].w)
        for button in tool.controls():
            self.assertTrue(pygame.Rect(40, 40, 1840, 1000).contains(button.rect))
        tool.draw(pygame.Surface((1920, 1080)))
        tool.handle_key(pygame.K_RIGHT)
        self.assertTrue(tool.error)
        self.assertEqual(tool.board.strip(tool.focus).value, 1)


class GuidedGameIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        env.start()
        cls.addClassCleanup(env.stop)
        speech = patch.object(game_ui, "Speaker", autospec=True)
        speech.start()
        cls.addClassCleanup(speech.stop)
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        save_path = patch.object(game_ui, "SAVE_PATH", str(Path(cls.temp.name) / "game.json"))
        save_path.start()
        cls.addClassCleanup(save_path.stop)
        cls.game = game_ui.Game()
        cls.addClassCleanup(pygame.quit)

    def setUp(self):
        self.game.store.load()
        self.game.learner = LearnerProfile()
        self.game.expeditions = ExpeditionProgress()
        self.game.course_progress = CourseProgress()
        self.game.recent_unlocks = ()
        self.game.focus = 0
        self.game.save = new_save()
        self.game.save_notice = ""
        key = skill_key(2, "Place Value to 1000")
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            self.game.session = ma.MathSession(grade=2, seed=3, learner=self.game.learner)
        self.game.go("play")
        self.game.fade = 0

    def assert_only_story_activity(self, key, before, kind):
        after = self.game.learner.to_data()
        self.assertEqual([item["kind"] for item in after[key]["activities"]], [kind])
        restored = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"])
        self.assertEqual(restored.progress(key).activities, self.game.learner.progress(key).activities)
        after[key]["activities"] = before[key]["activities"]
        self.assertEqual(after, before)

    def test_story_narration_through_fourth_grade_and_on_demand_afterward(self):
        game = self.game
        game.muted = False
        for grade in (2, 4, 5):
            with self.subTest(grade=grade):
                game.session = ma.MathSession(grade=grade, seed=3, learner=game.learner)
                game.speaker.say.reset_mock()
                game.go("intro")
                self.assertEqual(game.speaker.say.called, grade <= 4)
                game.speaker.say.reset_mock()
                game.go("play")
                self.assertEqual(game.speaker.say.called, grade <= 4)
                game.speaker.say.reset_mock()
                game.on_button("hint")
                self.assertEqual(game.speaker.say.called, grade <= 4)
                game.speaker.say.reset_mock()
                answer = game.session.question.answer
                index = next(i for i, button in enumerate(game.answer_buttons)
                             if ma.answers_match(button.label, answer))
                game.choose(index)
                self.assertEqual(game.speaker.say.called, grade <= 4)
                game.speaker.say.reset_mock()
                game.go("complete")
                self.assertEqual(game.speaker.say.called, grade <= 4)
                if grade == 5:
                    game.go("play")
                    game.speaker.say.reset_mock()
                    game.on_button("read")
                    game.speaker.say.assert_called_once()

        game.session = ma.MathSession(grade=4, seed=3, learner=game.learner)
        game.muted = True
        game.speaker.say.reset_mock()
        game.go("intro")
        game.go("play")
        game.on_button("hint")
        game.speaker.say.assert_not_called()
        game.muted = False

    def test_voice_privacy_choice_is_per_profile_and_saved(self):
        game = self.game
        game.persistence_failed = False
        game.go("select")
        game.handle_key(pygame.K_o)
        self.assertEqual(game.state, "voice_settings")
        game.draw()
        game.handle_key(pygame.K_2)
        self.assertTrue(SaveStore(game_ui.SAVE_PATH).load()["accessibility"]["desktop_online_voice"])
        game.speaker.set_online.assert_called_with(True)
        identifier = game.classroom.create("Voice test")
        game.select_profile(identifier)
        game.speaker.set_online.assert_called_with(False)
        game.select_profile("default")
        game.speaker.set_online.assert_called_with(True)
        game.set_desktop_voice(False)
        self.assertFalse(SaveStore(game_ui.SAVE_PATH).load()["accessibility"]["desktop_online_voice"])
        game.speaker.set_online.assert_called_with(False)

    def test_voice_opt_in_does_not_activate_when_saving_fails(self):
        game = self.game
        game.persistence_failed = False
        game.speaker.set_online.reset_mock()
        with patch.object(game.store, "write", side_effect=SaveError("simulated failure")):
            game.set_desktop_voice(True)
        self.assertTrue(game.persistence_failed)
        self.assertFalse(game.save["accessibility"]["desktop_online_voice"])
        game.speaker.set_online.assert_not_called()
        self.assertIn("not saved", game.save_notice.lower())
        game.persistence_failed = False

    def test_voice_revocation_stops_online_speech_even_if_save_fails(self):
        game = self.game
        game.persistence_failed = False
        game.save["accessibility"]["desktop_online_voice"] = True
        game.speaker.set_online.reset_mock()
        with patch.object(game.store, "write", side_effect=SaveError("simulated failure")):
            game.set_desktop_voice(False)
        game.speaker.set_online.assert_called_once_with(False)
        self.assertFalse(game.save["accessibility"]["desktop_online_voice"])
        self.assertIn("not saved", game.save_notice.lower())
        game.persistence_failed = False

    def test_abandoned_array_followup_is_saved_on_desktop_and_not_reissued(self):
        game = self.game
        spec = CATALOG[ARRAY_SKILL]
        for seed in range(100):
            session = ma.MathSession(grade=2, seed=seed, learner=game.learner,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Array practice"))
            if any(tag == ARRAY_SIGNAL for _, tag in session.question.misconceptions):
                break
        game.session = session
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        game.persist()
        game.advance()
        abandoned = session.question.mathematical_key
        self.assertEqual(session.diagnostic_phase, "probe")
        restored = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"])
        self.assertEqual(restored.progress(ARRAY_SKILL).diagnostics[-1].active_key, abandoned)
        game.learner = restored
        game.open_world(2)
        self.assertEqual(game.session.diagnostic_phase, "probe")
        self.assertNotEqual(game.session.question.mathematical_key, abandoned)
        saved = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"])
        self.assertIn(abandoned, saved.progress(ARRAY_SKILL).diagnostics[-1].issued_keys)

    def test_generated_story_text_fits_its_gameplay_areas(self):
        text = game_ui.TEXT
        for spec in CATALOG.values():
            for seed in range(3):
                q = ma.generate_question(spec.grade, random.Random(seed), skill=spec.name)
                for content, sizes, width, height in (
                    (q.prompt, (64, 58, 52, 46, 40), 1090, 150),
                    (q.explanation, (40, 36, 32, 28), 570, 110),
                    *((choice, (66,), 360, 130) for choice in q.choices),
                ):
                    size, lines = text.fit(content, sizes, width, height)
                    with self.subTest(skill=spec.name, seed=seed, content=content):
                        self.assertEqual("".join(lines).replace(" ", ""), "".join(content.split()))
                        self.assertTrue(all(text.width(line, size) <= width for line in lines))
                        actual_height = ((len(lines) - 1) * int(size * 1.18) +
                                         max((text.render(line, size).get_height() for line in lines), default=0))
                        self.assertLessEqual(actual_height, height)

    def test_generated_story_choices_fit_readably_in_answer_buttons(self):
        text = game_ui.TEXT
        choices = set()
        for spec in CATALOG.values():
            for seed in range(40):
                question = ma.generate_question(spec.grade, random.Random(seed), skill=spec.name)
                choices.update(question.choices)
        for difficulty in (1, 2, 3):
            for representation in ("equations", "stories"):
                question = ma.generate_question(1, random.Random(0), "True or False Equations",
                                                difficulty=difficulty, representation=representation)
                choices.update(question.choices)
        for choice in choices:
            with self.subTest(choice=choice):
                size, lines = text.fit(choice, (66,), 360, 130)
                self.assertGreaterEqual(size, 32)
                self.assertEqual("".join(lines).replace(" ", ""), "".join(choice.split()))
                self.assertTrue(all(text.width(line, size) <= 360 for line in lines))
                height = ((len(lines) - 1) * int(size * 1.18) +
                          max((text.render(line, size).get_height() for line in lines), default=0))
                self.assertLessEqual(height, 130)

    def test_three_digit_comparison_variants_fit_story_text_areas(self):
        text = game_ui.TEXT
        for difficulty in (1, 2, 3):
            for representation in ("numbers", "bundles"):
                for seed in range(30):
                    question = ma.generate_question(2, random.Random(seed), "Compare Three-Digit",
                                                    difficulty=difficulty, representation=representation)
                    for content, sizes, width, height in (
                        (question.prompt, (64, 58, 52, 46, 40), 1090, 150),
                        (question.explanation, (40, 36, 32, 28), 570, 110),
                    ):
                        size, lines = text.fit(content, sizes, width, height)
                        self.assertEqual("".join(lines).replace(" ", ""), "".join(content.split()))
                        self.assertTrue(all(text.width(line, size) <= width for line in lines))
                        actual_height = ((len(lines) - 1) * int(size * 1.18) +
                                         max((text.render(line, size).get_height() for line in lines), default=0))
                        self.assertLessEqual(actual_height, height)

    def test_long_feedback_is_not_cut_off_and_stays_inside_its_text_area(self):
        game = self.game
        content = ("A long explanation shows each step and keeps every important detail visible. " * 5
                   + "extraordinaryunbrokenmathematicalword" * 3)
        game.session.question = replace(game.session.question, explanation=content)
        game.feedback = "wrong"
        area = pygame.Rect(730, 428, 1110, 252)
        drawn = []
        original = game_ui.blit_text

        def capture(surface, text, size, color, pos, **kwargs):
            rect = original(surface, text, size, color, pos, **kwargs)
            if color == game_ui.INK:
                drawn.append((text, rect))
            return rect

        with patch.object(game_ui, "blit_text", side_effect=capture):
            game.draw_feedback(pygame.Surface((1920, 1080)), area)
        self.assertEqual("".join(line for line, _ in drawn).replace(" ", ""), "".join(content.split()))
        bounds = pygame.Rect(area.x + 200, area.y + 112, area.right - 340 - (area.x + 200), 110)
        self.assertTrue(all(bounds.contains(rect) for _, rect in drawn))

    def test_sampled_diagram_labels_fit_their_clipped_panels(self):
        area = pygame.Rect(730, 428, 1110, 252)
        surface = pygame.Surface((1920, 1080))
        original = game_ui.blit_text
        drawn = []

        def capture(*args, **kwargs):
            rect = original(*args, **kwargs)
            drawn.append((args[1], rect))
            return rect

        with patch.object(game_ui, "blit_text", side_effect=capture):
            for spec in CATALOG.values():
                for seed in range(3):
                    q = ma.generate_question(spec.grade, random.Random(seed), skill=spec.name)
                    if not q.visual:
                        continue
                    drawn.clear()
                    game_ui.draw_visual(surface, area, q.visual, ma.WORLDS[spec.grade]["accent"])
                    for label, rect in drawn:
                        with self.subTest(skill=spec.name, seed=seed, label=label):
                            self.assertTrue(area.contains(rect), f"{rect} outside {area}")

    def test_academy_routes_text_events_and_local_evidence_without_changing_story_results(self):
        game = self.game
        game.course_progress = CourseProgress()
        game.go("select")
        game.focus = 3
        game.speaker.reset_mock()
        before = game.learner.to_data()
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        current = next(lesson for lesson in tool.lessons if lesson.id == "3.OA.A.1")
        tool.open(current, 4)
        for index, value in enumerate(tool.task.answers):
            tool.field = index
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
            game.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=value))
        game.handle_key(pygame.K_F3)
        self.assertTrue(tool.solved)
        game.draw()
        game.present()
        restored = CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
        self.assertTrue(restored.evidence(current, "independent").first_unaided)
        self.assertEqual(game.learner.to_data(), before)
        self.assertEqual(game.session.total_stars, 0)
        game.speaker.say.assert_not_called()
        game.handle_key(pygame.K_ESCAPE)
        game.handle_key(pygame.K_ESCAPE)
        self.assertIsNone(game.interaction)
        game.course_progress = restored
        game.go("parent")
        game.report_grade = 4
        game.on_button("academy")
        self.assertEqual(game.interaction.grade, 4)
        game.close_interaction()

    def test_operation_diagnostic_runs_in_desktop_and_persists(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.focus = 1
        game.handle_key(pygame.K_c)
        tool = game.interaction
        lesson = next(item for item in tool.lessons if item.id == "1.NBT.C.4")
        for index in range(50):
            if index:
                tool.prepare(new=True)
            else:
                tool.open(lesson, 4)
            _, a, b = tool.assessment.parameters
            if a >= b and b:
                break
        else:
            self.fail("No suitable operation form")
        tool.response.entries = [str(a-b)]
        tool.submit()
        self.assertEqual(game.course_progress.operation_episode(lesson).status, "probe")
        tool.perform("recommend")
        tool = game.interaction
        _, a, b = tool.assessment.parameters
        tool.response.entries = [str(a-b)]
        tool.submit()
        self.assertEqual(game.course_progress.operation_episode(lesson).status, "instruction")
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 1)
        self.assertGreater(game.course_progress.operation_episode(lesson).teaching_at, 0)
        game.draw()
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 3)
        tool.response = witness(tool.task)
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 4)
        tool.response = witness(tool.task)
        tool.submit()
        self.assertIn("fresh check in the other lesson context", tool.evidence_text(lesson))
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 5)
        tool.response = witness(tool.task)
        tool.submit()
        saved = CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
        self.assertEqual(saved.operation_episode(lesson).status, "transfer_complete")

    def test_operation_diagnostic_exhaustion_is_visible_in_desktop_recommendation(self):
        game = self.game
        lesson = game.intelligence().lessons["1.NBT.C.5"]
        for _ in range(100):
            instance = game.course_progress.offer(lesson, "independent", new=True)
            op, a, b = instance.parameters
            if op == 1 or a >= b:
                break
        else:
            self.fail("No suitable operation form")
        response = Response(entries=[str(a-b if op == 0 else a+b)])
        game.course_progress.record(lesson, "independent", False, response, instance=instance)
        game.go("select")
        game.focus = 1
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            game.recommend_learning()
        self.assertIn("No unseen diagnostic", game.interaction.message)
        self.assertTrue(game.interaction.error)
        self.assertIsNone(game.interaction.assessment)
        saved = CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
        self.assertEqual(saved.operation_episode(lesson).status, "unavailable")

    def test_fraction_followup_teaches_common_units_in_desktop(self):
        from curriculum.assessments import build, parameter_pool
        game = self.game
        game.go("select")
        game.focus = 5
        game.handle_key(pygame.K_c)
        tool = game.interaction
        lesson = next(item for item in tool.lessons if item.id == "5.NF.A.1")
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0)
        with patch("course_progress.choose", return_value=build(lesson, "independent", parameters)):
            tool.open(lesson, 4)
        _, a, b, c, d = tool.assessment.parameters
        tool.response.entries = [f"{a+c}/{b+d}"]
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        _, a, b, c, d = tool.assessment.parameters
        tool.response.entries = [f"{a+c}/{b+d}"]
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 1)
        with patch.object(tool, "reading") as reading:
            game.draw()
        self.assertIn("A denominator names the size of the equal parts", reading.call_args.args[1])
        self.assertEqual(CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
                         .operation_episode(lesson).status, "instruction")

    def test_verified_solution_steps_open_with_f9_and_count_as_help_after_reset(self):
        from curriculum.quality import witness

        game = self.game
        game.go("select")
        game.focus = 7
        game.handle_key(pygame.K_c)
        tool = game.interaction
        lesson = next(item for item in tool.lessons if item.id == "7.EE.B.4a")
        tool.open(lesson, 4)
        instance = tool.assessment
        self.assertFalse(tool.solution_steps)
        tool.handle_key(pygame.K_F9)
        self.assertTrue(tool.solution_steps)
        self.assertTrue(game.course_progress.forms[instance.id].pending_help)
        self.assertEqual(game.course_progress.forms[instance.id].attempts, 0)
        with patch.object(tool, "reading") as reading:
            game.draw()
        self.assertIn("Divide both sides by the nonzero coefficient", reading.call_args.args[1])
        self.assertNotIn("check", tool.buttons)
        tool.handle_key(pygame.K_F3)
        self.assertEqual(game.course_progress.forms[instance.id].attempts, 0)
        tool.handle_key(pygame.K_F9)
        self.assertFalse(tool.solution_steps)
        tool.perform("reset")
        self.assertTrue(game.course_progress.forms[instance.id].pending_help)
        saved = CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
        self.assertTrue(saved.forms[instance.id].pending_help)
        tool.response = witness(tool.task)
        tool.submit()
        evidence = game.course_progress.evidence(lesson, "independent")
        self.assertEqual(evidence.fresh_first_attempts, 1)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_counting_followup_teaches_one_to_one_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.focus = 0
        game.handle_key(pygame.K_c)
        tool = game.interaction
        lesson = next(item for item in tool.lessons if item.id == "K.CC.B.5")
        tool.open(lesson, 4)
        n, = tool.assessment.parameters
        tool.response.entries = [str(n - 1)]
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        n, = tool.assessment.parameters
        tool.response.entries = [str(n - 1)]
        tool.submit()
        self.assertEqual(game.course_progress.operation_episode(lesson).pattern, "count_off_one")
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 1)
        with patch.object(tool, "reading") as reading:
            game.draw()
        self.assertIn("mark each object once", reading.call_args.args[1])
        tool.perform("recommend")
        tool = game.interaction
        tool.response = witness(tool.task)
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        tool.response = witness(tool.task)
        tool.submit()
        tool.perform("recommend")
        tool = game.interaction
        self.assertEqual(tool.stage, 5)
        tool.response = witness(tool.task)
        tool.submit()
        saved = CourseProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["course"])
        self.assertEqual(saved.operation_episode(lesson).status, "transfer_complete")

    def test_group_comparison_renders_and_accepts_desktop_response(self):
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.CC.C.6")
        tool.open(lesson, 4)
        self.assertTrue(tool.task.collection_groups)
        game.draw()
        game.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=tool.task.answers[0]))
        game.handle_key(pygame.K_F3)
        self.assertTrue(tool.solved)

    def test_fresh_counting_and_construction_render_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.CC.B.5")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_domain_event_grid_complete_image_and_displays_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        for key in ("7.SP.C.8b", "8.G.A.4", "6.SP.B.4", "6.G.A.3", "4.MD.A.1", "5.MD.A.1",
                    "6.RP.A.1", "6.RP.A.2", "6.RP.A.3a", "6.RP.A.3c", "7.RP.A.1",
                    "7.RP.A.2a", "7.RP.A.2d", "7.RP.A.3", "6.EE.B.8", "7.EE.B.4b",
                    "8.EE.A.2", "8.NS.A.2"):
            lesson = next(item for item in tool.lessons if item.id == key)
            for stage in (4, 5, 6):
                tool.open(lesson, stage)
                game.draw()
                tool.response = witness(tool.task)
                tool.submit()
                self.assertTrue(tool.solved)

    def test_solution_ray_keyboard_constructs_both_controls_and_feedback_checks_side(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "7.EE.B.4b")
        tool.open(lesson, 4)
        task = tool.task
        expected = witness(task)
        game.draw()
        self.assertEqual(tool.response.entries, ["", ""])
        for _ in range(int((expected.positions[0]-task.minimum)*task.denominator)):
            game.handle_key(pygame.K_RIGHT)
        game.handle_key(pygame.K_RETURN)
        game.handle_key(pygame.K_l if expected.entries[0] == "right" else pygame.K_r)
        game.handle_key(pygame.K_c if expected.entries[1] == "closed" else pygame.K_o)
        game.draw()
        game.handle_key(pygame.K_F3)
        self.assertFalse(tool.solved)
        self.assertIn("each side", tool.message)
        game.handle_key(pygame.K_r if expected.entries[0] == "right" else pygame.K_l)
        game.handle_key(pygame.K_F3)
        self.assertTrue(tool.solved)
        self.assertEqual(tool.response.entries, expected.entries)

    def test_fresh_one_more_forms_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.CC.B.4c")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_fresh_numeral_comparisons_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.CC.C.7")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_fresh_kindergarten_stories_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.OA.A.2")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            game.draw()
            if stage == 5:
                self.assertEqual(tool.task.kind, "tiles")
                for (x, y), color in witness(tool.task).cells.items():
                    while tool.cursor[0] < x:
                        game.handle_key(pygame.K_RIGHT)
                    while tool.cursor[0] > x:
                        game.handle_key(pygame.K_LEFT)
                    while tool.cursor[1] < y:
                        game.handle_key(pygame.K_DOWN)
                    while tool.cursor[1] > y:
                        game.handle_key(pygame.K_UP)
                    while tool.color != color:
                        game.handle_key(pygame.K_TAB)
                    game.handle_key(pygame.K_RETURN)
            else:
                tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_fresh_decomposition_model_renders_and_grades_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "K.OA.A.3")
        tool.open(lesson, 5)
        self.assertEqual(tool.task.kind, "tiles")
        game.draw()
        tool.response = witness(tool.task)
        tool.submit()
        self.assertTrue(tool.solved)
        self.assertTrue(game.course_progress.evidence(lesson, "application").first_unaided)

    def test_grade_three_place_value_fresh_forms_render_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "3.NBT.A.2")
        seen = set()
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            assert tool.assessment is not None
            self.assertNotIn(tool.assessment.mathematical_key, seen)
            seen.add(tool.assessment.mathematical_key)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_fresh_affine_equivalence_stages_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "6.EE.A.4")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            self.assertIsNotNone(tool.assessment)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_grade_five_decimal_place_fresh_forms_render_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "5.NBT.A.3a")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            self.assertIsNotNone(tool.assessment)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_whole_fraction_fresh_forms_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "3.NF.A.3c")
        seen = set()
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            self.assertIsNotNone(tool.assessment)
            self.assertNotIn(tool.assessment.mathematical_key, seen)
            seen.add(tool.assessment.mathematical_key)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_fresh_parity_checks_and_model_render_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "2.OA.C.3")
        seen = set()
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            assert tool.assessment is not None
            self.assertNotIn(tool.assessment.mathematical_key, seen)
            seen.add(tool.assessment.mathematical_key)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_equal_shares_explanation_is_scrollable_in_desktop(self):
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "2.G.A.3")
        tool.open(lesson, 1)
        game.draw()
        self.assertGreater(tool.max_scroll, 0)
        tool.wheel(-100)
        self.assertEqual(tool.scroll, tool.max_scroll)
        game.draw()

    def test_fresh_three_digit_comparisons_render_and_grade_in_desktop(self):
        from curriculum.quality import witness
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_c)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        lesson = next(item for item in tool.lessons if item.id == "2.NBT.A.4")
        for stage in (4, 5, 6):
            tool.open(lesson, stage)
            game.draw()
            tool.response = witness(tool.task)
            tool.submit()
            self.assertTrue(tool.solved)

    def test_locked_expeditions_leave_all_grades_and_regular_practice_open(self):
        game = self.game
        game.go("select")
        before = game.learner.to_data()
        game.handle_key(pygame.K_e)
        self.assertEqual(game.state, "expeditions")
        game.handle_key(pygame.K_RETURN)
        self.assertEqual(game.state, "expeditions")
        self.assertIn("more learning mark", game.expedition_notice)
        self.assertEqual(game.learner.to_data(), before)
        game.handle_key(pygame.K_PAGEDOWN)
        self.assertEqual(game.expedition_grade, 1)
        game.handle_key(pygame.K_p)
        self.assertEqual(game.state, "intro")
        self.assertEqual(game.session.grade, 1)
        self.assertIsNone(game.session.location)
        self.assertEqual(game.expeditions.skills, set())

    def test_station_mission_keyboard_routes_and_cargo_render(self):
        game = self.game
        for key, route in ((pygame.K_q, "bakery"), (pygame.K_v, "library")):
            with self.subTest(route=route):
                game.go("select")
                game.draw()
                game.handle_key(key)
                self.assertEqual(game.state, "station_plan")
                game.draw()
                game.handle_key(pygame.K_RETURN)
                self.assertEqual(game.state, "intro")
                self.assertEqual(game.session.mission.route, route)
                game.go("play")
                game.draw()
                game.choose(game.session.question.choices.index(game.session.question.answer))
                self.assertEqual(game.session.mission.cargo, 44)
                game.advance()
                amount = 19 if route == "bakery" else 18
                self.assertIn(f"Deliver {amount} to the {route}", game.session.question.prompt)
                game.draw()
                for index in range(1, 6):
                    game.choose(game.session.question.choices.index(game.session.question.answer))
                    game.advance()
                self.assertEqual(game.state, "complete")
                self.assertNotIn(game.session.world["id"], game.save["worlds"])

    def test_grade_one_revised_story_skills_render_and_accept_answers(self):
        game = self.game
        names = ("Add Within 100", "Subtract Tens", "Order by Length", "Read Picture Data", "Halves and Fourths")
        for name in names:
            with self.subTest(skill=name):
                key = skill_key(1, name)
                game.session = ma.MathSession(
                    grade=1, seed=3, learner=game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                game.go("play")
                game.draw()
                game.choose(game.session.question.choices.index(game.session.question.answer))
                self.assertTrue(game.session.solved)

    def test_grade_two_new_story_skills_render_and_accept_answers(self):
        game = self.game
        for name in ("Compare Unit Sizes", "Add and Subtract to 1000"):
            with self.subTest(skill=name):
                key = skill_key(2, name)
                game.session = ma.MathSession(
                    grade=2, seed=3, learner=game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                game.go("play")
                game.draw()
                game.choose(game.session.question.choices.index(game.session.question.answer))
                self.assertTrue(game.session.solved)

    def test_grade_three_split_story_skills_render_and_accept_answers(self):
        game = self.game
        for name in ("Time Volume Mass", "Volume and Mass", "Graphs and Line Plots",
                     "Fractional Line Plots", "Unit Squares", "Count Square Units",
                     "Equal Groups Problems", "Division and Factors"):
            with self.subTest(skill=name):
                key = skill_key(3, name)
                game.session = ma.MathSession(
                    grade=3, seed=3, learner=game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                game.go("play")
                game.draw()
                game.choose(game.session.question.choices.index(game.session.question.answer))
                self.assertTrue(game.session.solved)

    def test_station_revealed_retry_earns_one_star_in_desktop(self):
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_q)
        game.handle_key(pygame.K_RETURN)
        game.go("play")
        session = game.session
        wrong = [choice for choice in session.question.choices
                 if not ma.answers_match(choice, session.question.answer)]
        for choice in wrong[:2]:
            game.choose(session.question.choices.index(choice))
        game.advance()
        self.assertTrue(session.mission_answer_exposed)
        game.choose(session.question.choices.index(session.question.answer))
        self.assertEqual((session.last_stars, session.chapter_first_try), (ma.STARS_SECOND_TRY, 0))
        self.assertEqual(session.mission.cargo, 44)

    def test_station_checkpoint_resumes_on_desktop_and_browser(self):
        from web_game import BrowserGame
        game = self.game
        game.go("select")
        game.handle_key(pygame.K_q)
        game.handle_key(pygame.K_1)
        game.handle_key(pygame.K_RETURN)
        game.go("play")
        session = game.session
        wrong = next(choice for choice in session.question.choices
                     if not ma.answers_match(choice, session.question.answer))
        game.choose(session.question.choices.index(wrong))
        original_id = session.question_id
        game.save = game.store.load()
        game.learner = LearnerProfile.from_data(game.save["learning"])
        game.session = None
        game.go("select")
        game.handle_key(pygame.K_q)
        resumed = game.session
        self.assertEqual((resumed.question_id, resumed.tries_left, resumed.mission.cargo), (original_id, 1, 28))
        self.assertFalse(game.answer_buttons[resumed.question.choices.index(wrong)].enabled)
        game.choose(resumed.question.choices.index(resumed.question.answer))
        self.assertEqual(game.save["stars"], ma.STARS_SECOND_TRY)
        browser = BrowserGame(Path(game_ui.SAVE_PATH))
        browser.action({"action": ["station_resume"], "mission_route": ["bakery"]})
        self.assertTrue(browser.story.solved)
        self.assertEqual(browser.story.mission.cargo, 40)
        self.assertEqual(browser.story.mission.initial_load, 12)
        self.assertEqual(browser.saved["stars"], ma.STARS_SECOND_TRY)

    def test_browser_station_checkpoint_resumes_and_restarts_on_desktop(self):
        from web_game import BrowserGame
        game = self.game
        browser = BrowserGame(Path(game_ui.SAVE_PATH))
        browser.action({"action": ["story_start"], "grade": ["2"], "mission_route": ["library"],
                        "mission_load": ["12"]})
        session = browser.story
        browser.action({"action": ["story_answer"], "question": [session.question_id],
                        "answer": [session.question.answer]})
        game.save = game.store.load()
        game.learner = LearnerProfile.from_data(game.save["learning"])
        game.go("select")
        game.handle_key(pygame.K_v)
        self.assertTrue(game.session.solved)
        self.assertEqual(game.session.mission.cargo, 40)
        self.assertEqual(game.session.mission.initial_load, 12)
        self.assertTrue(game.buttons["next"].enabled)
        self.assertTrue(all(not button.enabled for button in game.answer_buttons))
        game.go("select")
        game.handle_key(pygame.K_k)
        self.assertEqual(game.state, "station_plan")
        self.assertEqual(game.save["station_missions"]["library"]["initial_load"], 12)
        game.handle_key(pygame.K_2)
        game.handle_key(pygame.K_ESCAPE)
        self.assertEqual(game.state, "select")
        self.assertEqual(game.save["station_missions"]["library"]["question_id"], session.question_id)
        self.assertEqual(game.save["station_missions"]["library"]["initial_load"], 12)
        game.handle_key(pygame.K_k)
        game.handle_key(pygame.K_RETURN)
        self.assertEqual(game.state, "intro")
        self.assertEqual(game.session.mission.cargo, 28)
        self.assertNotEqual(game.session.question_id, session.question_id)
        self.assertEqual(game.save["stars"], ma.STARS_FIRST_TRY)

    def test_two_step_story_question_renders_and_advances_on_desktop(self):
        game = self.game
        spec = CATALOG[skill_key(2, "Two-Step Word Problems")]
        game.session = ma.MathSession(
            grade=2, seed=7, learner=game.learner,
            selector=lambda grade, rng, now, recent: Selection(spec, "Two-step practice"))
        game.go("play")
        game.draw()
        game.choose(game.session.question.choices.index(game.session.question.answer))
        self.assertEqual(game.session.story_progress, 1)
        self.assertEqual(game.learner.progress(spec.key).questions, 1)

    def test_answer_unlock_persists_and_optional_mission_returns_to_routes(self):
        from test_learning import observe
        from curriculum.quality import witness
        game = self.game
        key = skill_key(3, ma.GRADE_SKILLS[3][0])
        lesson = game.intelligence().linked(key)[0]
        game.course_progress.record(lesson, "application", True, witness(lesson.application), now=999)
        for i in range(7):
            observe(game.learner, key, now=1000 + i)
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            game.session = ma.MathSession(grade=3, seed=4, learner=game.learner)
        game.go("play")
        game.choose(game.session.question.choices.index(game.session.question.answer))
        self.assertEqual(game.recent_unlocks, (LOCATION_BY_KEY["3:1"],))
        self.assertIn("New expedition", game.bubble_text)
        self.assertEqual(game.session.total_stars, 3)
        restored = SaveStore(game_ui.SAVE_PATH).load()
        self.assertEqual(ExpeditionProgress.from_data(restored["expeditions"]).applications, {lesson.id})
        before = game.learner.to_data()
        game.go("select")
        game.focus = 3
        game.on_button("expeditions")
        rect = game.buttons["visit:3:1"].rect
        game.click(rect.center)
        self.assertEqual(game.state, "intro")
        self.assertEqual(game.session.location, LOCATION_BY_KEY["3:1"])
        prior = LearnerProfile.from_data(before)
        self.assertEqual({k: p for k, p in game.learner.skills.items() if p.questions},
                         {k: p for k, p in prior.skills.items() if p.questions})
        game.on_button("go")
        for _ in range(ma.QUESTIONS_PER_EXPEDITION):
            game.choose(game.session.question.choices.index(game.session.question.answer))
            game.advance()
        self.assertEqual(game.state, "complete")
        self.assertEqual(game.session.story_line, LOCATION_BY_KEY["3:1"].beats[-1])
        self.assertIn("expeditions", game.buttons)
        game.handle_key(pygame.K_RETURN)
        self.assertEqual((game.state, game.expedition_grade), ("expeditions", 3))
        self.assertTrue(game.expeditions.unlocked(LOCATION_BY_KEY["3:1"]))
        self.assertFalse(game.expeditions.unlocked(LOCATION_BY_KEY["3:2"]))

    def test_recommended_actions_launch_from_worlds_academy_and_parent_with_source_specific_evidence(self):
        import time
        from curriculum.quality import witness
        from test_learning import GENERIC
        game = self.game
        now = time.time()
        lesson = game.intelligence().linked(GENERIC)[0]
        game.course_progress.record(lesson, "independent", True, witness(lesson.independent), now=now)
        game.go("select")
        game.focus = 3
        before = game.learner.to_data()
        game.handle_key(pygame.K_n)
        tool = game.interaction
        self.assertIsInstance(tool, CourseTool)
        self.assertEqual((tool.lesson.id, game_ui.STAGES[tool.stage]), (lesson.id, "application"))
        self.assertIn("unaided Academy check", tool.message)
        self.assertEqual(game.learner.to_data(), before)
        game.draw()
        tool.response = witness(tool.task)
        tool.submit()
        self.assertTrue(tool.solved)
        restored = SaveStore(game_ui.SAVE_PATH).load()
        self.assertIn(lesson.id, ExpeditionProgress.from_data(restored["expeditions"]).applications)
        self.assertEqual(game.learner.to_data(), before)
        self.assertEqual(game.session.total_stars, 0)
        tool.perform("catalog")
        expected = game.intelligence().next_action(3, time.time())
        tool.perform("recommend")
        self.assertEqual((game.interaction.lesson.id, game_ui.STAGES[game.interaction.stage]),
                         (expected.lesson_id, expected.stage))
        game.close_interaction()
        for linked in game.intelligence().linked(GENERIC):
            for stage in ("independent", "application"):
                game.course_progress.record(linked, stage, True, witness(linked.task(stage)), now=time.time())
        game.go("parent")
        game.report_grade = 3
        game.report_index = [key for key, spec in CATALOG.items() if spec.grade == 3].index(GENERIC)
        game.report_page = game.report_index // 8
        game.draw()
        game.handle_key(pygame.K_s)
        self.assertIsNone(game.interaction)
        self.assertEqual(game.state, "intro")
        self.assertEqual(skill_key(game.session.question.grade, game.session.question.skill), GENERIC)

    def test_startup_persists_additional_qualified_marks_even_after_all_three_locations_are_unlocked(self):
        from curriculum.quality import witness
        game = self.game
        lessons = [lesson for lesson in game.course_lessons if lesson.grade == 3 and lesson.track == "core"][:4]
        course = CourseProgress()
        for stage in ("independent", "application"):
            course.record(lessons[-1], stage, True, witness(lessons[-1].task(stage)), now=1000)
        seed = new_save()
        seed["course"] = course.to_data()
        seed["expeditions"] = ExpeditionProgress(applications={lesson.id for lesson in lessons[:3]}).to_data()
        game.store.write(seed)
        restored = game_ui.Game()
        self.assertEqual(restored.expeditions.count(3), 4)
        persisted = ExpeditionProgress.from_data(SaveStore(game_ui.SAVE_PATH).load()["expeditions"])
        self.assertEqual(persisted.applications, {lesson.id for lesson in lessons})

    def test_arithmetic_retry_uses_the_authored_clue_and_preserves_first_miss(self):
        game = self.game
        key = skill_key(2, "Subtract Within 100")
        question = ma.generate_question(2, random.Random(5), "Subtract Within 100",
                                        difficulty=3, representation="equations")
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            game.session = ma.MathSession(grade=2, seed=5, learner=game.learner)
        game.session.question = question
        game.new_question_ui()
        choice, category = next((c, tag) for c, tag in question.misconceptions if tag == "regrouping")
        game.choose(question.choices.index(choice))
        self.assertIn(question.hint_for(choice), game.bubble_text)
        self.assertEqual(game.session.story_progress, 0)
        self.assertEqual(game.session.total_stars, 0)
        saved = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"]).progress(key)
        self.assertEqual([(item.kind, item.question_id) for item in saved.activities],
                         [("feedback_shown", game.session.question_id)])
        game.choose(question.choices.index(question.answer))
        restored = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"])
        progress = restored.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (1, 0, 0))
        self.assertEqual(len(progress.activities), 1)
        self.assertEqual(progress.errors[category], 1)
        self.assertEqual(game.session.total_stars, 1)

    def test_modal_isolation_reopening_and_guided_answers_survive_a_save(self):
        game = self.game
        assert game.session is not None
        question = game.session.question
        story = game.session.story_line
        correct = question.choices.index(question.answer)
        game.handle_key(pygame.K_b)
        tool = game.blocks_tool
        assert tool is not None
        self.assertIs(game.interaction, tool)
        game.handle_key(pygame.K_c)
        game.handle_key(pygame.K_RETURN)
        game.handle_key(pygame.K_1)
        game.choose(correct)
        game.advance()
        self.assertEqual(game.session.attempts, 0)
        self.assertEqual(game.session.total_stars, 0)
        self.assertEqual(game.session.story_line, story)
        self.assertIs(game.session.question, question)
        game.handle_key(pygame.K_ESCAPE)
        self.assertEqual(game.state, "play")
        self.assertIsNone(game.interaction)
        game.open_blocks()
        self.assertIs(game.interaction, tool)
        self.assertEqual(tool.board.total, 1)
        close = next(b.rect for b in tool.controls() if b.action == ("close", 0))
        game.click(close.center)
        game.pointer_up(close.center)
        self.assertIsNone(game.interaction)
        self.assertEqual(game.session.attempts, 0)
        game.choose(correct)
        self.assertEqual(game.session.total_stars, 3)
        key = skill_key(question.grade, question.skill)
        data = SaveStore(game_ui.SAVE_PATH).load()
        progress = LearnerProfile.from_data(data["learning"]).progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (1, 1, 0))
        self.assertTrue(progress.recent[0].assisted)
        game.advance()
        self.assertIsNone(game.blocks_tool)
        self.assertIsNone(game.interaction)
        self.assertFalse(game.session.assisted)

    def test_focus_loss_and_resize_cancel_a_drag_without_changing_the_number(self):
        game = self.game
        game.open_blocks()
        tool = game.blocks_tool
        assert tool is not None
        unit = next(unit for unit in tool.board.units if tool.board.count(unit))
        before = tool.board.total
        source = tool.blocks(unit)[0][1].center
        for event_type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWSIZECHANGED):
            tool.pointer_down(source)
            self.assertIsNotNone(tool.drag)
            game.handle_event(pygame.event.Event(event_type))
            self.assertIsNone(tool.drag)
            tool.pointer_up(tool.remove_rect.center)
            self.assertEqual(tool.board.total, before)
        game.handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
        self.assertIs(game.interaction, tool)
        tool.pointer_down(source)
        game.go("select")
        self.assertIsNone(tool.drag)
        self.assertIsNone(game.interaction)
        self.assertIsNone(game.blocks_tool)

    def test_letterboxed_pointer_events_use_current_size_not_stale_view(self):
        game = self.game
        game.open_blocks()
        tool = game.blocks_tool
        assert tool is not None
        assert game.session is not None
        game.window = pygame.display.set_mode((1000, 800), pygame.RESIZABLE)
        game.view = (9, 999, 999)
        rect = next(b.rect for b in tool.controls() if b.action == ("add", 1))
        scale = 1000 / 1920
        offset_y = (800 - int(1080 * scale)) // 2
        point = (round(rect.centerx * scale), round(rect.centery * scale + offset_y))
        before = tool.board.total
        game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
        game.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=point))
        game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=point))
        self.assertEqual(tool.board.total, before + 1)
        self.assertEqual(game.session.attempts, 0)

    def test_each_lesson_requires_the_guided_goal_then_starts_a_fresh_independent_check(self):
        game = self.game
        for grade, skill in ((0, "Tens and Ones"), (1, "Tens and Ones"), (2, "Place Value to 1000")):
            with self.subTest(grade=grade):
                clock = [0.0]
                game.learner = LearnerProfile()
                key = skill_key(grade, skill)
                with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
                    game.session = ma.MathSession(grade=grade, seed=3, learner=game.learner, timer=lambda: clock[0])
                game.go("play")
                self.assertIsNone(game.interaction)
                question = game.session.question
                evidence = game.learner.to_data()
                clock[0] = 2
                game.click(game.buttons["learn"].rect.center)
                tool = game.interaction
                assert isinstance(tool, PlaceValueLessonTool)
                self.assertTrue(game.session.assisted)
                game.handle_key(pygame.K_v)
                game.speaker.say.assert_called_with(tool.narration)
                board = tool.board
                first_unit = next(unit for unit in board.units if board.count(unit))
                source = tool.blocks(first_unit)[0][1].center
                game.click(source)
                game.pointer_up(tool.remove_rect.center)
                self.assertIs(tool.board, board)
                self.assertEqual(tool.board.total, BaseTenBoard(tool.lesson.discover.blocks).total)
                game.handle_key(pygame.K_1)
                while tool.stage < tool.guided_stage:
                    game.handle_key(pygame.K_n)
                game.handle_key(pygame.K_n)
                self.assertEqual(tool.stage, tool.guided_stage)
                self.assertTrue(tool.error)
                self.assertEqual(tool.board.total, BaseTenBoard(tool.lesson.goal).total)
                game.choose(question.choices.index(question.answer))
                self.assertEqual(game.session.attempts, 0)
                if grade == 2:
                    game.handle_key(pygame.K_LEFT)
                game.handle_key(pygame.K_g)
                game.handle_key(pygame.K_n)
                self.assertEqual(tool.stage, tool.ready_stage)
                self.assert_only_story_activity(key, evidence, "lesson_opened")
                self.assertEqual((game.session.total_stars, game.session.story_progress), (0, 0))
                clock[0] = 200
                if grade == 2:
                    with patch.object(ma.MathSession, "start_independent_practice",
                                      side_effect=ma.IndependentPracticeError("fresh problem unavailable")):
                        with self.assertLogs(level="ERROR"):
                            game.handle_key(pygame.K_RETURN)
                    self.assertIs(game.interaction, tool)
                    self.assertTrue(tool.error)
                    self.assertIn("Try again", tool.message)
                    self.assertIs(game.session.question, question)
                game.handle_key(pygame.K_RETURN)
                self.assertIsNone(game.interaction)
                self.assertIsNone(game.lesson_tool)
                self.assertFalse(game.session.assisted)
                self.assertIsNot(game.session.question, question)
                self.assertEqual(game.session.question.skill, skill)
                clock[0] = 203
                game.choose(game.session.question.choices.index(game.session.question.answer))
                progress = game.learner.progress(key)
                self.assertEqual((progress.questions, progress.independent_correct), (1, 1))
                self.assertEqual(progress.seconds, 3)
                self.assertEqual(game.session.total_stars, 3)

    def test_paused_lesson_reopens_and_focus_changes_do_not_count_instruction_as_response_time(self):
        game = self.game
        assert game.session is not None
        clock = [0.0]
        game.session.timer = lambda: clock[0]
        key = skill_key(2, "Place Value to 1000")
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            game.session.next_question()
        game.new_question_ui()
        question = game.session.question
        clock[0] = 2
        game.handle_key(pygame.K_l)
        tool = game.interaction
        assert isinstance(tool, PlaceValueLessonTool)
        game.handle_key(pygame.K_n)
        stage = tool.stage
        game.muted = True
        game.speaker.say.reset_mock()
        game.handle_key(pygame.K_v)
        game.speaker.say.assert_not_called()
        self.assertIn("muted", tool.message)
        game.muted = False
        game.handle_key(pygame.K_v)
        game.speaker.say.assert_called_once_with(tool.narration)
        self.assertNotIn("muted", tool.message)
        clock[0] = 100
        game.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        clock[0] = 200
        game.handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
        clock[0] = 300
        game.handle_key(pygame.K_ESCAPE)
        self.assertIsNone(game.interaction)
        self.assertIs(game.session.question, question)
        game.handle_key(pygame.K_l)
        self.assertIs(game.interaction, tool)
        self.assertEqual(tool.stage, stage)
        game.handle_key(pygame.K_HOME)
        self.assertEqual(tool.stage, 0)
        game.handle_key(pygame.K_ESCAPE)
        clock[0] = 302
        game.choose(question.choices.index(question.answer))
        progress = game.learner.progress(key)
        self.assertEqual(progress.seconds, 4)
        self.assertEqual(progress.independent_correct, 0)
        self.assertFalse(game.buttons["learn"].enabled)
        game.open_lesson()
        self.assertIsNone(game.interaction)

    def test_arithmetic_lessons_require_every_guided_step_without_awarding_evidence(self):
        game = self.game
        cases = (
            (1, "Word Problems Add", 3,
             ((("add", 1), ("group", 1)), (("add", 1),) * 5)),
            (1, "Word Problems Subtract", 3,
             ((("split", 10),), (("remove", 1),) * 4, (("remove", 1),) * 2)),
            (2, "Add Within 100", 3,
             ((("add", 10),) * 2, (("add", 1),) * 7, (("group", 1),))),
            (2, "Subtract Within 100", 3,
             ((("split", 10),), (("remove", 1),) * 8, (("remove", 10),) * 2)),
        )
        for grade, skill, level, actions in cases:
            with self.subTest(skill=skill):
                clock = [0.0]
                game.learner = LearnerProfile()
                key = skill_key(grade, skill)
                game.learner.progress(key).level = level
                with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
                    game.session = ma.MathSession(grade=grade, seed=3, learner=game.learner, timer=lambda: clock[0])
                game.go("play")
                question = game.session.question
                before = game.learner.to_data()
                self.assertIn("learn", game.buttons)
                self.assertNotIn("blocks", game.buttons)
                clock[0] = 2
                game.handle_key(pygame.K_l)
                tool = game.interaction
                assert isinstance(tool, PlaceValueLessonTool) and isinstance(tool.lesson, ArithmeticLesson)
                self.assertTrue(game.session.assisted)
                while tool.stage < tool.guided_stage:
                    game.handle_key(pygame.K_n)
                for commands in actions:
                    stage = tool.stage
                    game.handle_key(pygame.K_n)
                    self.assertTrue(tool.error)
                    self.assertEqual(tool.stage, stage)
                    game.choose(question.choices.index(question.answer))
                    self.assertEqual(game.session.attempts, 0)
                    for action in commands:
                        if action[0] == "remove":
                            game.click(tool.blocks(action[1])[0][1].center)
                            game.pointer_up(tool.remove_rect.center)
                            continue
                        button = next(b for b in tool.controls() if b.action == action)
                        self.assertTrue(button.enabled)
                        game.click(button.rect.center)
                        game.pointer_up(button.rect.center)
                    game.handle_key(pygame.K_n)
                    self.assertEqual(tool.stage, stage + 1)
                self.assertEqual(tool.stage, tool.ready_stage)
                self.assert_only_story_activity(key, before, "lesson_opened")
                self.assertEqual((game.session.total_stars, game.session.story_progress), (0, 0))
                if skill == "Subtract Within 100":
                    with patch.object(ma.MathSession, "start_arithmetic_practice",
                                      side_effect=ma.IndependentPracticeError("no fresh arithmetic problem")):
                        with self.assertLogs(level="ERROR"):
                            game.handle_key(pygame.K_RETURN)
                    self.assertIs(game.interaction, tool)
                    self.assertTrue(tool.error)
                    self.assertIs(game.session.question, question)
                clock[0] = 200
                game.handle_key(pygame.K_RETURN)
                self.assertIsNone(game.interaction)
                self.assertFalse(game.session.assisted)
                self.assertIsNot(game.session.question, question)
                self.assertEqual(game.session.question.skill, skill)
                clock[0] = 203
                game.choose(game.session.question.choices.index(game.session.question.answer))
                progress = game.learner.progress(key)
                self.assertEqual((progress.questions, progress.independent_correct, progress.seconds), (1, 1, 3))

    def test_arithmetic_pause_preserves_partial_guided_work_and_replay_resets_it(self):
        game = self.game
        key = skill_key(2, "Add Within 100")
        game.learner.progress(key).level = 3
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            game.session = ma.MathSession(grade=2, seed=3, learner=game.learner)
        game.go("play")
        game.handle_key(pygame.K_l)
        tool = game.interaction
        assert isinstance(tool, PlaceValueLessonTool)
        while tool.stage < tool.guided_stage:
            game.handle_key(pygame.K_n)
        game.handle_key(pygame.K_LEFT)
        game.handle_key(pygame.K_RETURN)
        board = tool.board
        self.assertEqual(board.total, 46)
        game.handle_key(pygame.K_ESCAPE)
        game.handle_key(pygame.K_l)
        self.assertIs(game.interaction, tool)
        self.assertIs(tool.board, board)
        self.assertEqual(tool.board.total, 46)
        game.handle_key(pygame.K_HOME)
        self.assertEqual(tool.stage, 0)
        self.assertEqual(tool.board.total, 28)
        game.handle_key(pygame.K_ESCAPE)
        question = game.session.question
        game.choose(question.choices.index(question.answer))
        self.assertEqual(game.learner.progress(key).independent_correct, 0)

    def test_fraction_tools_are_guided_help_and_cannot_submit_or_change_the_question(self):
        game = self.game
        key = skill_key(4, "Equivalent Fractions")
        game.learner = LearnerProfile()
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            game.session = ma.MathSession(grade=4, seed=3, learner=game.learner)
        game.go("play")
        question = game.session.question
        evidence = game.learner.to_data()
        self.assertIn("fractions", game.buttons)
        self.assertNotIn("blocks", game.buttons)
        self.assertNotIn("learn", game.buttons)
        game.click(game.buttons["fractions"].rect.center)
        tool = game.interaction
        assert isinstance(tool, FractionStripTool)
        game.handle_key(pygame.K_RIGHT)
        game.handle_key(pygame.K_1)
        game.handle_key(pygame.K_RETURN)
        game.choose(question.choices.index(question.answer))
        game.advance()
        self.assertEqual((game.session.attempts, game.session.total_stars, game.session.story_progress), (0, 0, 0))
        self.assertIs(game.session.question, question)
        self.assert_only_story_activity(key, evidence, "tool_opened")
        edited = tool.board.strip(0)
        game.handle_key(pygame.K_ESCAPE)
        game.handle_key(pygame.K_f)
        self.assertIs(game.interaction, tool)
        self.assertEqual(tool.board.strip(0), edited)
        rect = tool.strips[1]
        game.click(rect.center)
        game.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        game.pointer_up(rect.center)
        self.assertIsNone(tool.drag)
        self.assertEqual(tool.board.strip(1), tool.board.spec.right)
        game.handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
        game.handle_key(pygame.K_ESCAPE)
        game.choose(question.choices.index(question.answer))
        progress = game.learner.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (1, 1, 0))
        self.assertEqual(game.session.total_stars, 3)
        self.assertFalse(game.buttons["fractions"].enabled)
        restored = LearnerProfile.from_data(SaveStore(game_ui.SAVE_PATH).load()["learning"])
        self.assertTrue(restored.progress(key).recent[0].assisted)
        game.advance()
        self.assertIsNone(game.fraction_tool)
        self.assertIsNone(game.interaction)
        self.assertFalse(game.session.assisted)


class PlayerManagementTests(unittest.TestCase):
    def test_desktop_setup_create_switch_and_password_protected_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game.json"
            with patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"), \
                    patch.object(game_ui, "Speaker", autospec=True), patch.object(game_ui, "SAVE_PATH", str(path)):
                game = game_ui.Game()
                self.addCleanup(pygame.quit)
                game.save["stars"] = 9
                game.persist()
                game.open_players()
                tool = game.interaction
                self.assertIsInstance(tool, PlayersTool)
                game.handle_key(pygame.K_n)
                self.assertEqual(tool.mode, "setup")
                for index, value in enumerate(("abc1234", "abc1234", "123456")):
                    game.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=value))
                    if index < 2:
                        game.handle_key(pygame.K_RETURN)
                        self.assertEqual(tool.mode, "setup")
                game.handle_key(pygame.K_RETURN)
                self.assertEqual(tool.mode, "recovery")
                self.assertTrue(tool.recovery)
                tool.activate("back")
                self.assertEqual(tool.mode, "create")
                tool.values = ["Player A", "1234"]
                with self.assertLogs(level="ERROR"):
                    tool.activate("submit")
                self.assertEqual(len(game.classroom.profiles()), 1)
                tool.values[1] = "654321"
                tool.activate("submit")
                self.assertEqual(tool.mode, "choose")
                identifier = next(p.identifier for p in game.classroom.profiles() if p.name == "Player A")
                self.assertEqual(tool.profiles[tool.selected].identifier, identifier)
                self.assertTrue(game.classroom_security.verify_pin(identifier, "654321"))
                tool.selected = next(i for i, p in enumerate(tool.profiles) if p.identifier == identifier)
                tool.activate("select")
                game.finish_interaction_input()
                self.assertEqual(game.profile_id, identifier)
                self.assertEqual(game.save["stars"], 0)
                game.save["stars"] = 15
                game.persist()
                game.open_players()
                tool = game.interaction
                self.assertIsInstance(tool, PlayersTool)
                self.assertEqual(tool.profiles[tool.selected].identifier, identifier)
                tool.selected = next(i for i, p in enumerate(tool.profiles) if p.identifier == identifier)
                tool.activate("reset")
                self.assertEqual(tool.mode, "login")
                tool.values = ["wrong password"]
                with self.assertLogs(level="ERROR"):
                    tool.activate("submit")
                self.assertEqual(game.save["stars"], 15)
                tool.values = ["abc1234"]
                tool.activate("submit")
                self.assertEqual(tool.mode, "reset")
                tool.values = ["no"]
                with self.assertLogs(level="ERROR"):
                    tool.activate("submit")
                self.assertEqual(game.save["stars"], 15)
                tool.values = ["RESET"]
                tool.activate("submit")
                self.assertEqual(game.save["stars"], 0)
                self.assertEqual(game.profile_id, identifier)
                self.assertEqual(SaveStore(path).load()["stars"], 9)
                self.assertEqual(game.classroom.load(identifier)[1]["stars"], 0)
                self.assertTrue(game.classroom_security.verify_pin(identifier, "654321"))
                tool.activate("create")
                self.assertEqual(tool.mode, "create")
                tool.values = ["Another player", "333333"]
                game.classroom_security.rotate_recovery()
                with self.assertLogs(level="ERROR"):
                    tool.activate("submit")
                self.assertNotIn("Another player", [p.name for p in game.classroom.profiles()])
                self.assertIn("expired or changed", tool.message)
                tool.activate("back")
                tool.activate("create")
                self.assertEqual(tool.mode, "login")
                tool.values = ["abc1234"]
                tool.activate("submit")
                self.assertEqual(tool.mode, "create")
                tool.values = ["Another player", "333333"]
                tool.admin_until = 0
                with self.assertLogs(level="ERROR"):
                    tool.activate("submit")
                self.assertNotIn("Another player", [p.name for p in game.classroom.profiles()])

    def test_desktop_reset_rejects_external_changes_and_blocks_unsaved_switch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game.json"
            with patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"), \
                    patch.object(game_ui, "Speaker", autospec=True), patch.object(game_ui, "SAVE_PATH", str(path)):
                game = game_ui.Game()
                self.addCleanup(pygame.quit)
                other = SaveStore(path)
                data = other.load()
                data["stars"] = 33
                other.write(data)
                with self.assertRaises(SaveError):
                    game.clear_profile_results("default")
                self.assertEqual(SaveStore(path).load()["stars"], 33)
                with self.assertLogs(level="ERROR"):
                    game.persist()
                with self.assertRaisesRegex(ValueError, "not safely saved"):
                    game.select_profile("default")


if __name__ == "__main__":
    unittest.main()
