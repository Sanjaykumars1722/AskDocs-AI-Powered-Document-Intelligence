"""Video frame sampling and facial/eye-contact indicator analysis with OpenCV and optional DeepFace."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2

logger = logging.getLogger("askdocs.vision")

LIMITATIONS_NOTICE = (
    "Limitations: Visual indicators are estimated from sampled video frames using face and eye-region "
    "geometry. Lighting, camera angle, glasses, and video compression affect accuracy. "
    "These metrics do NOT measure actual emotions, personality, truthfulness, or internal confidence."
)


def _no_video_result() -> Dict[str, Any]:
    return {
        "video_analyzed": False,
        "frames_sampled": 0,
        "face_detected_frames": 0,
        "face_visibility_ratio": 0.0,
        "head_orientation_summary": "No video provided",
        "eye_contact_indicator": "Not evaluated (audio-only submission)",
        "eye_contact_score": None,
        "dominant_observed_expression": None,
        "analysis_engine": "none",
        "limitations_notice": LIMITATIONS_NOTICE,
    }


def analyze_interview_video(video_path: Optional[Path], max_frames: int = 16) -> Dict[str, Any]:
    """
    Sample frames from an interview video via OpenCV, estimate face visibility,
    head centering, and eye-contact indicators, and optionally run DeepFace.
    """
    if video_path is None or not video_path.exists():
        return _no_video_result()

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        res = _no_video_result()
        res["head_orientation_summary"] = "Unable to decode video stream"
        res["eye_contact_indicator"] = "Video decode failed"
        return res

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    step = max(1, int(fps)) if total_frames <= 0 else max(1, total_frames // max_frames)

    cascade_cls = getattr(cv2, "CascadeClassifier", None)
    cascades_dir = getattr(getattr(cv2, "data", None), "haarcascades", "")
    face_xml = Path(cascades_dir) / "haarcascade_frontalface_default.xml" if cascades_dir else None
    eye_xml = Path(cascades_dir) / "haarcascade_eye.xml" if cascades_dir else None

    face_cascade = (
        cascade_cls(str(face_xml))
        if (cascade_cls is not None and face_xml is not None and face_xml.exists())
        else None
    )
    eye_cascade = (
        cascade_cls(str(eye_xml))
        if (cascade_cls is not None and eye_xml is not None and eye_xml.exists())
        else None
    )

    # Check optional DeepFace availability
    deepface_mod = None
    try:
        from deepface import DeepFace  # type: ignore
        deepface_mod = DeepFace
    except Exception:
        deepface_mod = None

    sampled_frames = 0
    face_detected_frames = 0
    centered_frames = 0
    eye_contact_frames = 0
    observed_expressions: List[str] = []

    frame_idx = 0
    while sampled_frames < max_frames:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % step == 0:
            sampled_frames += 1
            height, width = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = (
                face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48)
                )
                if face_cascade is not None
                else ()
            )

            if len(faces) > 0:
                face_detected_frames += 1
                # Largest detected face
                x, y, w, h = max(faces, key=lambda rect: rect[2] * rect[3])
                face_cx = (x + w / 2.0) / max(width, 1)
                face_cy = (y + h / 2.0) / max(height, 1)
                is_centered = abs(face_cx - 0.5) <= 0.22 and abs(face_cy - 0.48) <= 0.24
                if is_centered:
                    centered_frames += 1

                # Inspect upper half of face ROI for eye-region pairs
                roi_gray = gray[y : y + int(h * 0.65), x : x + w]
                eyes = (
                    eye_cascade.detectMultiScale(roi_gray, scaleFactor=1.1, minNeighbors=4)
                    if eye_cascade is not None
                    else ()
                )
                if len(eyes) >= 2 and is_centered:
                    eye_contact_frames += 1

                # Run optional DeepFace on up to 3 sampled frames for efficiency
                if deepface_mod is not None and len(observed_expressions) < 3:
                    try:
                        df_res = deepface_mod.analyze(
                            frame,
                            actions=["emotion"],
                            enforce_detection=False,
                            silent=True,
                        )
                        first = df_res[0] if isinstance(df_res, list) else df_res
                        dom = first.get("dominant_emotion")
                        if dom:
                            observed_expressions.append(str(dom))
                    except Exception:
                        pass

        frame_idx += 1

    cap.release()

    if sampled_frames == 0:
        res = _no_video_result()
        res["head_orientation_summary"] = "No readable frames found in video"
        return res

    visibility_ratio = round(face_detected_frames / sampled_frames, 2)
    centered_ratio = (
        round(centered_frames / face_detected_frames, 2) if face_detected_frames > 0 else 0.0
    )
    eye_contact_score = (
        round((eye_contact_frames / face_detected_frames) * 100.0, 1)
        if face_detected_frames > 0
        else 0.0
    )

    if face_detected_frames == 0:
        head_summary = "No clear frontal face detected in sampled frames"
        eye_indicator = "Low / Unable to verify eye region"
    elif centered_ratio >= 0.75:
        head_summary = "Mostly centered facing the camera"
        eye_indicator = (
            "Strong camera-facing alignment"
            if eye_contact_score >= 60
            else "Centered head; eye region partially occluded or angled"
        )
    elif centered_ratio >= 0.45:
        head_summary = "Moderately centered with occasional lateral movement"
        eye_indicator = "Moderate camera-facing alignment"
    else:
        head_summary = "Frequently off-center or angled away from camera"
        eye_indicator = "Limited direct camera-facing alignment"

    dominant_expr = None
    if observed_expressions:
        dominant_expr = max(set(observed_expressions), key=observed_expressions.count)

    engine = "opencv+deepface" if (deepface_mod is not None and observed_expressions) else "opencv"

    return {
        "video_analyzed": True,
        "frames_sampled": sampled_frames,
        "face_detected_frames": face_detected_frames,
        "face_visibility_ratio": visibility_ratio,
        "head_orientation_summary": head_summary,
        "eye_contact_indicator": eye_indicator,
        "eye_contact_score": eye_contact_score,
        "dominant_observed_expression": dominant_expr,
        "analysis_engine": engine,
        "limitations_notice": LIMITATIONS_NOTICE,
    }
