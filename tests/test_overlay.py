import json
from pathlib import Path

import pytest

from desktop.state import OverlayState, Rect, bottom_right, fit_to_screens, validate_endpoint


def test_bottom_right_uses_available_work_area_and_negative_monitors():
    assert bottom_right(Rect(0, 0, 1920, 1040), 360, 480) == Rect(1560, 560, 360, 480)  # Flush in the corner.
    assert bottom_right(Rect(-1920, 0, 1920, 1040), 360, 480).x == -360
    assert fit_to_screens(Rect(1544, 544, 360, 480), [Rect(0, 0, 1920, 1040)]) == Rect(1560, 560, 360, 480)
    assert fit_to_screens(Rect(1000, 300, 360, 480), [Rect(0, 0, 1920, 1040)]) == Rect(1000, 300, 360, 480)


def test_removed_monitor_restores_visible_position_and_small_screen_fits():
    screen = Rect(0, 0, 800, 600)
    assert fit_to_screens(Rect(-1500, 20, 360, 480), [screen]) == bottom_right(screen, 360, 480)
    result = bottom_right(Rect(0, 0, 240, 320), 360, 480)
    assert result.x >= 0 and result.y >= 0
    assert result.x + result.width <= 240 and result.y + result.height <= 320


def test_stale_generation_and_invalid_audio_cannot_change_avatar():
    state = OverlayState()
    assert state.receive({"type": "avatar_state", "emotion": "happy", "mouth": 0.7, "generation": 4, "status": "speaking"}, now=1)
    assert not state.receive({"type": "avatar_state", "emotion": "sad", "mouth": 1, "generation": 3, "status": "speaking"}, now=1.1)
    assert state.emotion == "happy"
    assert not state.receive({"type": "avatar_state", "emotion": "happy", "mouth": float('nan'), "generation": 5, "status": "speaking"}, now=1.2)
    assert state.mouth_at(3) == 0
    state.disconnected()
    assert state.emotion == "neutral" and state.mouth == 0
    assert state.receive({"type": "avatar_state", "emotion": "sad", "mouth": 0, "generation": 0, "status": "idle"}, now=4)


def test_only_local_ws_endpoint():
    assert validate_endpoint("ws://127.0.0.1:8000/ws")
    assert validate_endpoint("ws://[::1]:8000/ws")
    for endpoint in ["https://localhost/ws", "ws://example.com/ws", "ws://user:pass@localhost/ws"]:
        with pytest.raises(ValueError):
            validate_endpoint(endpoint)


def test_settings_ack_and_disconnection_clear_microphone_assumption():
    state = OverlayState()
    state.receive({'type': 'settings', 'mic_enabled': True}, now=0)
    assert state.mic_enabled is True
    state.receive({'type': 'settings', 'mic_enabled': 'false'}, now=1)
    assert state.mic_enabled is True
    state.disconnected()
    assert state.mic_enabled is None


def test_waist_up_framing_is_default_and_adjustments_are_bounded():
    from desktop.state import Framing
    framing = Framing()
    assert framing.zoom > 2 and framing.vertical < 0
    assert Framing.from_settings({}) == framing
    assert Framing.from_settings({'zoom': float('nan'), 'vertical': 'bad'}) == framing
    assert framing.adjust(zoom=20).zoom == 6
    assert framing.adjust(zoom=-20).zoom == 1
    assert framing.adjust(vertical=-10).vertical == -2.5
    assert Framing.from_settings({'zoom': 1, 'vertical': 0}) == Framing(1, 0)


def test_left_arc_keeps_five_separate_targets_on_screen():
    from desktop.state import left_arc
    screen=Rect(0,0,1920,1080)
    for avatar in (Rect(1500,550,400,520),Rect(0,0,300,400),Rect(400,700,400,540)):
        bubbles=left_arc(avatar,screen)
        assert len(bubbles)==5
        assert [r.y for r in bubbles]==sorted(r.y for r in bubbles)
        assert bubbles[0].x>bubbles[1].x>bubbles[2].x
        assert bubbles[2].x<bubbles[3].x<bubbles[4].x
        for i,r in enumerate(bubbles):
            assert 0<=r.x and r.x+r.width<=screen.width
            assert 0<=r.y and r.y+r.height<=screen.height
            for other in bubbles[i+1:]:
                assert r.y+r.height<=other.y or r.x+r.width<=other.x or other.x+other.width<=r.x


def test_avatar_window_scales_about_its_corner_up_to_the_screen():
    from desktop.state import Rect, scaled_window, Framing
    screen=Rect(0,0,1920,1032);start=Rect(1544,544,360,480)
    bigger=scaled_window(start,1.15,screen)
    assert bigger.width>start.width and bigger.height>start.height
    assert (bigger.x+bigger.width,bigger.y+bigger.height)==(start.x+start.width,start.y+start.height)
    huge=start
    for _ in range(20):huge=scaled_window(huge,1.15,screen)
    assert huge.y>=0 and huge.y+huge.height<=1032 and huge.height>=1000  # Up to the screen height, no margin.
    tiny=scaled_window(start,.01,screen)
    assert (tiny.width,tiny.height)>=(200,260)
    assert Framing(5.9,-1).adjust(zoom=1).zoom==6.0


def test_subtitle_stays_long_enough_to_read():
    from desktop.state import subtitle_linger
    assert subtitle_linger(4, 0.3) == 2.5  # "Hai!": still a moment after her voice stops.
    assert subtitle_linger(80, 2.0) == pytest.approx(5.1)  # A long line: reading time counted from when it appeared.
    assert subtitle_linger(400, 0.0) == 10.0 and subtitle_linger(80, 12.0) == 2.5


def test_expression_holds_before_the_next_feeling():
    from desktop.state import OverlayState
    state = OverlayState()
    msg = lambda emotion, gen: {"type": "avatar_state", "emotion": emotion, "mouth": 0, "generation": gen, "status": "speaking"}
    state.receive(msg("happy", 1), now=10)
    state.receive(msg("teasing", 2), now=10.4); state.receive(msg("love", 3), now=10.8)
    assert state.emotion == "happy"  # Short sentences: no flicker through every feeling.
    state.settle(11.9); assert state.emotion == "happy"
    state.settle(12.1); assert state.emotion == "love" and state.pending_emotion is None  # Latest feeling wins.
    state.receive(msg("love", 4), now=12.2); assert state.emotion == "love"


def test_reply_sentences_pile_up_until_the_bubble_is_full():
    from desktop.state import pile_subtitle
    fits = lambda text: len(text) <= 30
    lines = pile_subtitle([], 'Hi there.', fits)
    lines = pile_subtitle(lines, 'How are you?', fits)
    assert lines == ['Hi there.', 'How are you?']  # The first one is still readable.
    lines = pile_subtitle(lines, 'I read your book.', fits)
    assert lines == ['How are you?', 'I read your book.']  # Full: the oldest leaves.
    assert pile_subtitle([], 'x' * 50, fits) == ['x' * 50]  # A long sentence alone is still shown.


def test_trim_edge_keeps_room_for_an_auto_hidden_taskbar():
    from desktop.state import trim_edge
    screen = Rect(0, 0, 1920, 1080)
    assert trim_edge(screen, 3, 48) == Rect(0, 0, 1920, 1032)   # bottom
    assert trim_edge(screen, 1, 48) == Rect(0, 48, 1920, 1032)  # top
    assert trim_edge(screen, 0, 60) == Rect(60, 0, 1860, 1080)  # left
    assert trim_edge(screen, 2, 60) == Rect(0, 0, 1860, 1080)   # right
    assert trim_edge(screen, 3, 5000).height == 1               # never empty
