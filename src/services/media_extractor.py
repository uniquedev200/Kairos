"""Zero-latency-by-default document & media attachment extractor + deterministic urgency detector."""

from __future__ import annotations

import base64
import io
import mimetypes
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Optional

import httpx

from src import config

_URGENT_RE = re.compile(
    r"(?i)(?:\[\s*urgent\s*\]|\burgent(?:ly)?\b|\basap\b|\bimmediate(?:ly)?\b|"
    r"\bcritical\b|\bemergency\b|\btime[- ]sensitive\b|\bhigh[- ]priority\b|\btop[- ]priority\b)"
)

_TEXT_EXTS = {".txt", ".md", ".csv", ".tsv", ".json", ".log", ".yaml", ".yml", ".ics", ".xml"}
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
_AUDIO_VIDEO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".webm", ".mp4", ".mpeg", ".mpga"}

MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024  # 8 MB cap per attachment
MAX_EXTRACTED_CHARS = 3500


def detect_email_urgency(
    subject: str = "",
    body: str = "",
    attachment_text: str = "",
) -> tuple[bool, str]:
    """Deterministically detect urgency signals in <0.1ms (zero extra LLM latency)."""
    for label, text in (("subject", subject), ("body", body), ("attachment", attachment_text)):
        if not text:
            continue
        m = _URGENT_RE.search(text)
        if m:
            return True, f"Urgent keyword '{m.group(0)}' detected in {label}."
    return False, ""


def _decode_text_bytes(data: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc).strip()
        except Exception:
            continue
    return data.decode("utf-8", errors="replace").strip()


def _extract_pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        parts: list[str] = []
        for page in reader.pages[:12]:
            txt = (page.extract_text() or "").strip()
            if txt:
                parts.append(txt)
            if sum(len(p) for p in parts) >= MAX_EXTRACTED_CHARS:
                break
        joined = "\n\n".join(parts).strip()
        if joined:
            return joined
    except Exception:
        pass

    # Secondary fallback via poppler pdftotext CLI if present
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
            tmp.write(data)
            tmp.flush()
            proc = subprocess.run(
                ["pdftotext", "-q", tmp.name, "-"],
                capture_output=True,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
    except Exception:
        pass
    return ""


def _extract_docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: list[str] = []
        for p in root.iter():
            if p.tag.endswith("}p"):
                runs = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
                line = "".join(runs).strip()
                if line:
                    paragraphs.append(line)
        return "\n".join(paragraphs).strip()
    except Exception:
        return ""


def _prepare_png_bytes(data: bytes) -> tuple[bytes, str]:
    """Normalize any image into >=32px and <=1024px PNG/JPEG for Groq Vision / OCR."""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        w, h = img.size
        if w < 32 or h < 32:
            scale = max(32 / max(1, w), 32 / max(1, h))
            img = img.resize((max(32, int(w * scale)), max(32, int(h * scale))))
        elif max(w, h) > 1024:
            img.thumbnail((1024, 1024))
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue(), "image/png"
    except Exception:
        return data, "image/png"


def _extract_image_content(data: bytes, filename: str, use_remote: bool = True) -> tuple[str, str]:
    png_bytes, mime = _prepare_png_bytes(data)

    # 1. Deterministic non-AI OCR first via local tesseract (~0.2-0.6s, 0 API tokens)
    ocr_text = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp:
            tmp.write(png_bytes)
            tmp.flush()
            proc = subprocess.run(
                ["tesseract", tmp.name, "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=8,
            )
            ocr_text = (proc.stdout or "").strip()
            if proc.returncode == 0 and len(ocr_text) >= 20:
                return ocr_text, "tesseract_ocr"
    except Exception:
        pass

    # 2. Fall back to Vision AI ONLY when deterministic OCR yields < 20 chars (charts, scans, photos)
    if use_remote and not config._running_under_pytest():
        api_key = config.get_api_key("groq")
        if api_key:
            try:
                b64 = base64.b64encode(png_bytes).decode("ascii")
                resp = httpx.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": config.LLM_MODEL or "qwen/qwen3.8-27b",
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": (
                                            f"Inspect attached image '{filename}'. Concisely extract any visible text, "
                                            "dates/times, action items, key figures, or chart takeaways."
                                        ),
                                    },
                                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                                ],
                            }
                        ],
                        "max_tokens": 350,
                        "temperature": 0.0,
                    },
                    timeout=15.0,
                )
                if resp.is_success:
                    content = (
                        (resp.json().get("choices") or [{}])[0]
                        .get("message", {})
                        .get("content", "")
                        .strip()
                    )
                    if content:
                        return content, "groq_vision"
            except Exception:
                pass

    if ocr_text:
        return ocr_text, "tesseract_ocr"
    return "", "image_unreadable"


def _extract_audio_transcript(data: bytes, filename: str, mime_type: str, use_remote: bool = True) -> tuple[str, str]:
    if not use_remote or config._running_under_pytest():
        return "", "whisper_skipped"
    api_key = config.get_api_key("groq")
    if not api_key:
        return "", "no_groq_key"
    try:
        resp = httpx.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {api_key}"},
            data={"model": "whisper-large-v3-turbo"},
            files={"file": (filename or "audio.mp3", data, mime_type or "audio/mpeg")},
            timeout=25.0,
        )
        if resp.is_success:
            text = (resp.json().get("text") or "").strip()
            if text:
                return text, "groq_whisper"
    except Exception:
        pass
    return "", "audio_untranscribed"


def extract_attachment_content(
    filename: str,
    mime_type: str,
    data_bytes: bytes,
    use_remote: bool = True,
) -> dict[str, Any]:
    """Extract readable text/transcript/description from document, image, or media bytes."""
    fname = str(filename or "attachment").strip()
    ext = os.path.splitext(fname)[1].lower()
    resolved_mime = (mime_type or mimetypes.guess_type(fname)[0] or "application/octet-stream").lower()

    if len(data_bytes) > MAX_ATTACHMENT_BYTES:
        return {
            "filename": fname,
            "mime_type": resolved_mime,
            "kind": "oversized",
            "size_bytes": len(data_bytes),
            "extractor": "skipped_size_limit",
            "extracted_text": f"[Attachment '{fname}' exceeds {MAX_ATTACHMENT_BYTES // (1024*1024)} MB limit.]",
        }

    text = ""
    kind = "document"
    extractor = "text_decode"

    if ext in _TEXT_EXTS or resolved_mime.startswith("text/") or resolved_mime == "application/json":
        text = _decode_text_bytes(data_bytes)
        extractor = "plain_text"
    elif ext == ".pdf" or resolved_mime == "application/pdf":
        text = _extract_pdf_text(data_bytes)
        extractor = "pypdf"
    elif ext == ".docx" or "wordprocessingml" in resolved_mime:
        text = _extract_docx_text(data_bytes)
        extractor = "docx_xml"
    elif ext in _IMAGE_EXTS or resolved_mime.startswith("image/"):
        kind = "image"
        text, extractor = _extract_image_content(data_bytes, fname, use_remote=use_remote)
    elif ext in _AUDIO_VIDEO_EXTS or resolved_mime.startswith(("audio/", "video/")):
        kind = "media"
        text, extractor = _extract_audio_transcript(data_bytes, fname, resolved_mime, use_remote=use_remote)
    else:
        kind = "unsupported"
        extractor = "unsupported"

    truncated = False
    if len(text) > MAX_EXTRACTED_CHARS:
        text = text[:MAX_EXTRACTED_CHARS] + "\n...[attachment truncated]"
        truncated = True

    return {
        "filename": fname,
        "mime_type": resolved_mime,
        "kind": kind,
        "size_bytes": len(data_bytes),
        "extractor": extractor,
        "extracted_text": text or f"[No readable text extracted from {fname} ({resolved_mime})]",
        "truncated": truncated,
    }


def _sanitize_file_tag_body(text: str) -> str:
    """Strip zero-width obfuscation chars and neutralize closing isolation XML tags."""
    cleaned = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text or "")
    cleaned = re.sub(r"(?i)</\s*untrusted_file_content\s*>", "[ESCAPED_FILE_TAG]", cleaned)
    cleaned = re.sub(r"(?i)</\s*untrusted_email_body\s*>", "[ESCAPED_EMAIL_TAG]", cleaned)
    return cleaned.strip()


def format_attachments_for_prompt(attachments: Optional[list[dict[str, Any]]]) -> str:
    """Format extracted attachment blocks inside <untrusted_file_content> tags for structural isolation."""
    if not attachments:
        return ""
    blocks: list[str] = []
    for att in attachments:
        fname = str(att.get("filename") or "attachment").replace('"', "'")
        kind = str(att.get("kind") or att.get("mime_type") or "document").replace('"', "'")
        extractor = str(att.get("extractor") or "pre_translator").replace('"', "'")
        safety_status = str(att.get("safety_status") or "screened").replace('"', "'")
        altered_attr = ' safety_altered="true"' if att.get("safety_altered") else ""
        txt = _sanitize_file_tag_body(str(att.get("extracted_text") or ""))
        if txt:
            blocks.append(
                f'<untrusted_file_content filename="{fname}" kind="{kind}" '
                f'extractor="{extractor}" safety_status="{safety_status}"{altered_attr}>\n'
                f"{txt}\n</untrusted_file_content>"
            )
    return "\n\n".join(blocks)
