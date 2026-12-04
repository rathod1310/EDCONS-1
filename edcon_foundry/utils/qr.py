"""QR helpers for print formats and the shop-floor portal.

Uses `pyqrcode` (already a Frappe dependency for 2FA). Falls back to `qrcode` if present.
QR payload is a scan URL so any phone camera opens the foundry scan page directly:
	https://<site>/foundry/scan?code=<DocType>::<name>
"""

import base64
import io
from urllib.parse import quote

import frappe


def scan_url(doctype, name):
	return frappe.utils.get_url(f"/foundry/scan?code={quote(doctype)}::{quote(name)}")


def _make(text):
	try:
		import pyqrcode

		return pyqrcode.create(text, error="M")
	except ImportError:
		return None


def get_qr_svg(text, scale=3):
	"""Inline SVG string (best for print formats - crisp at any size)."""
	q = _make(text)
	if q:
		buf = io.BytesIO()
		q.svg(buf, scale=scale, xmldecl=False, svgns=True, omithw=False)
		return buf.getvalue().decode()
	try:
		import qrcode
		import qrcode.image.svg

		img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage)
		buf = io.BytesIO()
		img.save(buf)
		return buf.getvalue().decode()
	except ImportError:
		return f"<div style='border:1px solid #000;padding:4px;font-size:9px'>{frappe.utils.escape_html(text)}</div>"


def get_qr_data_uri(text, scale=4):
	q = _make(text)
	if q:
		return "data:image/png;base64," + q.png_as_base64_str(scale=scale)
	svg = get_qr_svg(text, scale)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def doc_qr(doctype, name, scale=3):
	return get_qr_svg(scan_url(doctype, name), scale)
