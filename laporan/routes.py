from io import BytesIO

from flask import Blueprint, flash, redirect, render_template, send_file, url_for
from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from auth.decorators import role_required
from db import query
from ml.routes import model_terbaik
from wp.core import normalisasi_bobot

bp = Blueprint("laporan", __name__, url_prefix="/laporan")


def _data_laporan(id_perhitungan):
    p = query("SELECT p.*, u.nama FROM perhitungan p LEFT JOIN users u ON u.id_user = p.id_user "
              "WHERE p.id_perhitungan=%s", (id_perhitungan,), one=True)
    if not p:
        return None
    kriteria = query("SELECT * FROM kriteria ORDER BY kode")
    hasil = query("SELECT h.*, l.kode_lokasi, l.nama_lokasi, lb.nama_label FROM hasil_wp h "
                  "JOIN lokasi l ON l.id_lokasi = h.id_lokasi JOIN label lb ON lb.id_label = h.id_label "
                  "WHERE h.id_perhitungan=%s ORDER BY h.peringkat", (id_perhitungan,))
    nilai = {}
    for r in query("SELECT id_lokasi, id_kriteria, nilai FROM penilaian"):
        nilai.setdefault(r["id_lokasi"], {})[r["id_kriteria"]] = float(r["nilai"])
    return {"p": p, "kriteria": kriteria, "hasil": hasil, "nilai": nilai,
            "pangkat": normalisasi_bobot(kriteria) if kriteria else {}}


@bp.route("/dashboard")
@role_required("admin", "pimpinan")
def dashboard():
    jml_lokasi = query("SELECT COUNT(*) AS n FROM lokasi", one=True)["n"]
    jml_narasumber = query("SELECT COUNT(*) AS n FROM penilaian_narasumber", one=True)["n"]
    akhir = query("SELECT * FROM perhitungan ORDER BY id_perhitungan DESC LIMIT 1", one=True)
    top, rekap = [], []
    if akhir:
        top = query("SELECT h.peringkat, h.nilai_v, l.kode_lokasi, l.nama_lokasi, lb.nama_label FROM hasil_wp h "
                    "JOIN lokasi l ON l.id_lokasi = h.id_lokasi JOIN label lb ON lb.id_label = h.id_label "
                    "WHERE h.id_perhitungan=%s ORDER BY h.peringkat LIMIT 10", (akhir["id_perhitungan"],))
        rekap = query("SELECT lb.nama_label, COUNT(*) AS n FROM hasil_wp h JOIN label lb ON lb.id_label = h.id_label "
                      "WHERE h.id_perhitungan=%s GROUP BY lb.nama_label, lb.urutan ORDER BY lb.urutan",
                      (akhir["id_perhitungan"],))
    return render_template("laporan/dashboard.html", jml_lokasi=jml_lokasi, jml_narasumber=jml_narasumber,
                           akhir=akhir, top=top, rekap=rekap, model=model_terbaik())


@bp.route("/<int:id_perhitungan>/excel")
@role_required("admin", "pimpinan")
def excel(id_perhitungan):
    d = _data_laporan(id_perhitungan)
    if not d:
        flash("Perhitungan tidak ditemukan.", "danger")
        return redirect(url_for("laporan.dashboard"))
    wb = Workbook()
    ws = wb.active
    ws.title = "Peringkat"
    head = ["Peringkat", "Kode", "Lokasi"] + [k["kode"] for k in d["kriteria"]] + ["Vektor S", "Vektor V", "Label"]
    ws.append(head)
    for h in d["hasil"]:
        v = d["nilai"].get(h["id_lokasi"], {})
        ws.append([h["peringkat"], h["kode_lokasi"], h["nama_lokasi"]]
                  + [v.get(k["id_kriteria"]) for k in d["kriteria"]]
                  + [float(h["nilai_s"]), float(h["nilai_v"]), h["nama_label"]])
    ws2 = wb.create_sheet("Bobot")
    ws2.append(["Kode", "Kriteria", "Jenis", "Bobot (W)", "Pangkat (+/- w)"])
    for k in d["kriteria"]:
        ws2.append([k["kode"], k["nama_kriteria"], k["jenis"], float(k["bobot"]),
                    round(d["pangkat"][k["id_kriteria"]], 6)])
    for sheet in (ws, ws2):
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="0D6EFD")
        for col in sheet.columns:
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 45)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"laporan_wp_{id_perhitungan}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _latin1(text):
    return str(text).encode("latin-1", "replace").decode("latin-1")


@bp.route("/<int:id_perhitungan>/pdf")
@role_required("admin", "pimpinan")
def pdf(id_perhitungan):
    d = _data_laporan(id_perhitungan)
    if not d:
        flash("Perhitungan tidak ditemukan.", "danger")
        return redirect(url_for("laporan.dashboard"))
    p = d["p"]
    doc = FPDF(orientation="P", unit="mm", format="A4")
    doc.set_auto_page_break(auto=True, margin=15)
    doc.add_page()
    doc.set_font("Helvetica", "B", 14)
    doc.cell(0, 8, "Laporan Peringkat Lokasi Usaha Kuliner (Weighted Product)", new_x="LMARGIN", new_y="NEXT")
    doc.set_font("Helvetica", "", 10)
    doc.cell(0, 6, _latin1(f"Perhitungan #{p['id_perhitungan']} - {p['waktu_hitung']} - oleh {p['nama'] or '-'}"),
             new_x="LMARGIN", new_y="NEXT")
    doc.ln(3)

    doc.set_font("Helvetica", "B", 11)
    doc.cell(0, 7, "Bobot kriteria", new_x="LMARGIN", new_y="NEXT")
    doc.set_font("Helvetica", "B", 9)
    for w, t in ((14, "Kode"), (96, "Kriteria"), (22, "Jenis"), (20, "W"), (28, "Pangkat")):
        doc.cell(w, 7, t, border=1)
    doc.ln()
    doc.set_font("Helvetica", "", 9)
    for k in d["kriteria"]:
        doc.cell(14, 6, k["kode"], border=1)
        doc.cell(96, 6, _latin1(k["nama_kriteria"])[:60], border=1)
        doc.cell(22, 6, k["jenis"], border=1)
        doc.cell(20, 6, f"{float(k['bobot']):g}", border=1)
        doc.cell(28, 6, f"{d['pangkat'][k['id_kriteria']]:.4f}", border=1)
        doc.ln()
    doc.ln(4)

    doc.set_font("Helvetica", "B", 11)
    doc.cell(0, 7, "Peringkat lokasi", new_x="LMARGIN", new_y="NEXT")
    cols = ((16, "Rank"), (16, "Kode"), (76, "Lokasi"), (26, "Vektor S"), (26, "Vektor V"), (30, "Label"))
    doc.set_font("Helvetica", "B", 9)
    for w, t in cols:
        doc.cell(w, 7, t, border=1)
    doc.ln()
    doc.set_font("Helvetica", "", 9)
    for h in d["hasil"]:
        row = (str(h["peringkat"]), h["kode_lokasi"], _latin1(h["nama_lokasi"])[:46],
               f"{float(h['nilai_s']):.6f}", f"{float(h['nilai_v']):.6f}", h["nama_label"])
        for (w, _), val in zip(cols, row):
            doc.cell(w, 6, val, border=1)
        doc.ln()
    buf = BytesIO(bytes(doc.output()))
    return send_file(buf, as_attachment=True, download_name=f"laporan_wp_{id_perhitungan}.pdf",
                     mimetype="application/pdf")
