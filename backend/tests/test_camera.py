"""
Tests for ALPRCamera grab-and-release mode.
Verifies that the camera is only held open briefly, then released,
allowing the browser GuardView to access the camera between scans.
"""
import sys
import os
import time
import threading
from unittest.mock import patch, MagicMock

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'raspberry_agent'))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import direct_agent


def _make_frame(h=720, w=1280, dtype=np.uint8):
    """Synthetic black frame wide enough for crop window (cx±400)."""
    return np.zeros((h, w, 3), dtype=dtype)


# ── grab_frame ───────────────────────────────────────────────────

class TestGrabFrame:
    def test_returns_none_when_no_cv2(self):
        with patch.object(direct_agent, 'HAS_CV2', False):
            cam = direct_agent.ALPRCamera(MagicMock())
            assert cam.grab_frame() is None

    def test_returns_frame_on_success(self):
        frame = _make_frame()
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, frame)

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch('cv2.VideoCapture', return_value=mock_cap) as m_vc:
                cam = direct_agent.ALPRCamera(MagicMock())
                result = cam.grab_frame()

        assert result is not None
        assert result.shape == (720, 1280, 3)
        m_vc.assert_called_once_with(0)
        mock_cap.set.assert_any_call(3, 640)
        mock_cap.set.assert_any_call(4, 480)
        mock_cap.read.assert_called_once()
        mock_cap.release.assert_called_once()

    def test_returns_none_when_cannot_open(self):
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = False

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch('cv2.VideoCapture', return_value=mock_cap):
                cam = direct_agent.ALPRCamera(MagicMock())
                assert cam.grab_frame() is None
                mock_cap.release.assert_called_once()

    def test_returns_none_when_read_fails(self):
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch('cv2.VideoCapture', return_value=mock_cap):
                cam = direct_agent.ALPRCamera(MagicMock())
                assert cam.grab_frame() is None
                mock_cap.release.assert_called_once()

    def test_returns_none_on_exception(self):
        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch('cv2.VideoCapture', side_effect=RuntimeError):
                cam = direct_agent.ALPRCamera(MagicMock())
                assert cam.grab_frame() is None

    def test_camera_held_briefly(self):
        """Camera should open, capture, release in under 200ms with mock."""
        frame = _make_frame()
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, frame)

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch('cv2.VideoCapture', return_value=mock_cap):
                cam = direct_agent.ALPRCamera(MagicMock())
                t0 = time.perf_counter()
                cam.grab_frame()
                elapsed = time.perf_counter() - t0
                assert elapsed < 0.2


# ── _extract_plate ───────────────────────────────────────────────

class TestExtractPlate:
    def _make_cam(self):
        return direct_agent.ALPRCamera(MagicMock())

    def test_finds_valid_plate(self):
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ABC123", 0.85),
        ]

        with patch.object(direct_agent, 'CONFIDENCE_MIN', 0.35):
            cam = self._make_cam()
            plate, conf = cam._extract_plate(frame, reader)

        assert plate == "ABC-123"
        assert conf == 0.85

    def test_low_confidence_rejected(self):
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ABC123", 0.20),
        ]

        with patch.object(direct_agent, 'CONFIDENCE_MIN', 0.35):
            cam = self._make_cam()
            plate, conf = cam._extract_plate(frame, reader)

        assert plate == ""
        assert conf == 0.0

    def test_no_text_returns_empty(self):
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = []

        cam = self._make_cam()
        plate, conf = cam._extract_plate(frame, reader)
        assert plate == ""
        assert conf == 0.0

    def test_picks_highest_confidence_valid_plate(self):
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ABC123", 0.75),
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ZZZ-999", 0.85),
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "basura", 0.95),
        ]

        with patch.object(direct_agent, 'CONFIDENCE_MIN', 0.35):
            cam = self._make_cam()
            plate, conf = cam._extract_plate(frame, reader)

        assert plate == "ZZZ-999"
        assert conf == 0.85

    def test_invalid_format_rejected(self):
        """Text that does not match PLATE_PATTERNS is rejected."""
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "NOTAPLATE", 0.95),
        ]

        with patch.object(direct_agent, 'CONFIDENCE_MIN', 0.35):
            cam = self._make_cam()
            plate, conf = cam._extract_plate(frame, reader)

        assert plate == ""
        assert conf == 0.0


# ── run loop ─────────────────────────────────────────────────────

class TestRunLoop:
    def test_returns_when_no_cv2(self):
        cam = direct_agent.ALPRCamera(MagicMock())
        with patch.object(direct_agent, 'HAS_CV2', False):
            cam.run()

    def test_returns_when_no_easyocr(self):
        cam = direct_agent.ALPRCamera(MagicMock())
        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch.object(direct_agent, 'HAS_EOCR', False):
                cam.run()

    def test_loop_exits_on_stop(self):
        reader = MagicMock()
        reader.readtext.return_value = []

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch.object(direct_agent, 'HAS_EOCR', True):
                with patch('easyocr.Reader', return_value=reader):
                    cam = direct_agent.ALPRCamera(MagicMock())
                    cam.GRAB_INTERVAL = 0.05
                    cam.NONE_FRAME_PAUSE = 0.05

                    threading.Thread(target=lambda: (time.sleep(0.25), cam.stop()), daemon=True).start()
                    cam.run()

    def test_loop_retries_on_no_frame(self):
        """When grab_frame returns None, loop should sleep and retry."""
        calls = []

        def grab_side_effect():
            calls.append(1)
            if len(calls) >= 3:
                return _make_frame()
            return None

        reader = MagicMock()
        reader.readtext.return_value = []

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch.object(direct_agent, 'HAS_EOCR', True):
                with patch('easyocr.Reader', return_value=reader):
                    cam = direct_agent.ALPRCamera(MagicMock())
                    cam.GRAB_INTERVAL = 0.01
                    cam.NONE_FRAME_PAUSE = 0.05
                    cam.grab_frame = grab_side_effect

                    threading.Thread(target=lambda: (time.sleep(0.5), cam.stop()), daemon=True).start()
                    cam.run()
                    assert len(calls) >= 3

    def test_calls_process_arrival_on_plate_found(self):
        frame = _make_frame()
        reader = MagicMock()
        reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ABC123", 0.85),
        ]

        called = {"count": 0}

        def process_and_stop(plate):
            called["count"] += 1

        with patch.object(direct_agent, 'HAS_CV2', True):
            with patch.object(direct_agent, 'HAS_EOCR', True):
                with patch('easyocr.Reader', return_value=reader):
                    with patch.object(direct_agent, 'CONFIDENCE_MIN', 0.35):
                        cam = direct_agent.ALPRCamera(MagicMock())
                        cam.grab_frame = lambda: frame
                        cam._process_arrival = process_and_stop
                        cam.GRAB_INTERVAL = 0.01
                        cam.POST_PLATE_PAUSE = 0.05

                        threading.Thread(target=lambda: (time.sleep(0.5), cam.stop()), daemon=True).start()
                        cam.run()
                        assert called["count"] >= 1


# ── /api/alpr/detect (with mocked EasyOCR) ─────────────────────

class TestAlprDetectEndpoint:
    def _make_client(self):
        from app.main import app
        from app.database import Base, get_db
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from fastapi.testclient import TestClient

        db_url = "sqlite:///./test_alpr.db"
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        self._old_overrides = app.dependency_overrides.copy()
        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app), engine, Base

    def _cleanup(self, engine, base):
        from app.main import app
        from app.database import get_db
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_overrides)
        base.metadata.drop_all(bind=engine)
        import os
        if os.path.exists("./test_alpr.db"):
            try:
                os.remove("./test_alpr.db")
            except:
                pass

    def test_no_image_returns_empty(self):
        from unittest.mock import patch
        client, engine, base = self._make_client()
        try:
            resp = client.post("/api/alpr/detect", json={})
            assert resp.status_code == 200
            data = resp.json()
            assert data["plate"] == ""
            assert data["confidence"] == 0.0
        finally:
            self._cleanup(engine, base)

    def test_invalid_base64_returns_empty(self):
        client, engine, base = self._make_client()
        try:
            resp = client.post("/api/alpr/detect", json={"image": "not-valid-base64!!"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["plate"] == ""
        finally:
            self._cleanup(engine, base)

    def test_returns_plate_when_detected(self):
        from app.main import _alpr_reader
        from unittest.mock import MagicMock, patch
        import base64
        import cv2
        import numpy as np

        mock_reader = MagicMock()
        mock_reader.readtext.return_value = [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], "ABC123", 0.85),
        ]

        client, engine, base = self._make_client()
        try:
            import app.main as main_module
            old_reader = main_module._alpr_reader
            main_module._alpr_reader = mock_reader

            # Generate a real valid JPEG from a numpy frame
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            success, buf = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
            assert success
            b64 = base64.b64encode(buf.tobytes()).decode()

            resp = client.post("/api/alpr/detect", json={"image": b64})
            assert resp.status_code == 200
            data = resp.json()
            assert data["plate"] == "ABC-123"
            assert data["confidence"] == 0.85
        finally:
            main_module._alpr_reader = old_reader
            self._cleanup(engine, base)


# ── stop ─────────────────────────────────────────────────────────

class TestStop:
    def test_stop_sets_running_false(self):
        cam = direct_agent.ALPRCamera(MagicMock())
        assert cam.running is True
        cam.stop()
        assert cam.running is False

    def test_stop_idempotent(self):
        """Calling stop() multiple times does not raise."""
        cam = direct_agent.ALPRCamera(MagicMock())
        cam.stop()
        cam.stop()
        cam.stop()
