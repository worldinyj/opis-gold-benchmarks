"""글자 정보가 없는 스캔본 쪽을 문자 인식으로 읽는지 확인. tesseract 가 없으면 건너뛴다."""
import subprocess

import pytest
from conftest import make_pdf

from opis_web import pipeline as P


@pytest.mark.skipif(not P.ocr_available(), reason="tesseract 없음")
def test_scanned_page_is_read(tmp_path):
    src = tmp_path / "a.pdf"
    src.write_bytes(make_pdf(["REACTOR COOLANT PUMP TRIP REPORT. " * 12]))
    subprocess.run([P.PDFTOPPM, "-r", "150", "-jpeg", "-singlefile", src, tmp_path / "p"], check=True)
    jpg = (tmp_path / "p.jpg").read_bytes()
    w, h = next((int.from_bytes(jpg[i + 7:i + 9], "big"), int.from_bytes(jpg[i + 5:i + 7], "big")) for i in range(len(jpg)) if jpg[i:i + 2] == b"\xff\xc0")
    draw = b"595 0 0 842 0 0 cm /I Do"
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</XObject<</I 4 0 R>>>>/Contents 5 0 R>>",
            b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length %d>>stream\n" % (w, h, len(jpg)) + jpg + b"\nendstream",
            b"<</Length %d>>stream\n" % len(draw) + draw + b"\nendstream"]
    out, off = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        off.append(len(out))
        out += b"%d 0 obj" % i + o + b" endobj\n"
    x = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % n for n in off) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % x
    scan = tmp_path / "scan.pdf"
    scan.write_bytes(out)
    paras, meta = P.pdf_to_paragraphs(scan, "X")
    assert meta["ocr_pages"] == [1] and paras and paras[0]["method"] == "ocr" and "COOLANT PUMP" in " ".join(p["text"] for p in paras)
