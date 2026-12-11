"""Entry point Flask untuk web app Kalkulator Integral 'KalkulusKu'."""

from __future__ import annotations

from typing import Optional

from flask import Flask, jsonify, render_template, request

from core.derivative import compute_derivative, generate_derivative_plot
from core.integrator import compute_integral, generate_plot_data
from core.limit import compute_limit, generate_limit_plot
from core.parser import (
    ParseError,
    parse_bound,
    parse_direction,
    parse_expression,
    parse_order,
    preview_expression,
)

app = Flask(__name__)


def _parse_optional_float(value: object, label: str) -> Optional[float]:
    """Mengonversi nilai opsional dari payload JSON ke float yang valid."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ParseError(f"{label} harus berupa angka yang valid.") from exc


@app.route("/")
def index():
    """Halaman utama kalkulator integral satu halaman."""
    return render_template("index.html")


@app.route("/api/preview", methods=["POST"])
def api_preview():
    """Menghasilkan pratinjau LaTeX real-time untuk ekspresi yang sedang diketik."""
    data = request.get_json(silent=True) or {}
    raw_expr = str(data.get("expression", ""))
    mode = str(data.get("mode", "indefinite"))
    raw_lower = str(data.get("lower", ""))
    raw_upper = str(data.get("upper", ""))

    if not raw_expr.strip():
        return jsonify({"valid": False, "latex": "", "error": ""})

    valid, latex_str, err_msg = preview_expression(
        raw_expr=raw_expr,
        mode=mode,
        raw_lower=raw_lower,
        raw_upper=raw_upper,
        raw_order=str(data.get("order", "1")),
        direction=str(data.get("direction", "both")),
    )
    return jsonify({"valid": valid, "latex": latex_str, "error": err_msg})


@app.route("/api/integrate", methods=["POST"])
def api_integrate():
    """Menghitung integral tak tentu atau tentu beserta langkah dan data grafik."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Payload permintaan harus berformat JSON."}), 400

    raw_expr = str(data.get("expression", ""))
    mode = str(data.get("mode", "indefinite")).strip().lower()
    raw_lower = str(data.get("lower", ""))
    raw_upper = str(data.get("upper", ""))

    try:
        expr = parse_expression(raw_expr)
        lower = None
        upper = None
        if mode == "definite":
            lower = parse_bound(raw_lower, "Batas bawah (a)")
            upper = parse_bound(raw_upper, "Batas atas (b)")

        x_min = _parse_optional_float(data.get("x_min"), "Batas grafik x min")
        x_max = _parse_optional_float(data.get("x_max"), "Batas grafik x max")

        result = compute_integral(
            expr=expr,
            mode=mode,
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
        )
        return jsonify(result)

    except ParseError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return (
            jsonify(
                {
                    "error": (
                        "Terjadi kesalahan saat menghitung integral. "
                        "Pastikan ekspresi matematika valid dan coba lagi."
                    )
                }
            ),
            500,
        )


@app.route("/api/derive", methods=["POST"])
def api_derive():
    """Menghitung turunan ke-n (opsional dievaluasi di x = a) beserta langkah dan grafik."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Payload permintaan harus berformat JSON."}), 400

    try:
        expr = parse_expression(str(data.get("expression", "")))
        order = parse_order(data.get("order"))
        raw_point = str(data.get("point", "")).strip()
        point = parse_bound(raw_point, "Titik x = a") if raw_point else None
        x_min = _parse_optional_float(data.get("x_min"), "Batas grafik x min")
        x_max = _parse_optional_float(data.get("x_max"), "Batas grafik x max")

        return jsonify(compute_derivative(expr, order, point, x_min, x_max))

    except ParseError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return (
            jsonify(
                {
                    "error": (
                        "Terjadi kesalahan saat menghitung turunan. "
                        "Pastikan ekspresi matematika valid dan coba lagi."
                    )
                }
            ),
            500,
        )


@app.route("/api/limit", methods=["POST"])
def api_limit():
    """Menghitung limit x → a (dua sisi, kiri, atau kanan) beserta langkah dan grafik."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Payload permintaan harus berformat JSON."}), 400

    try:
        expr = parse_expression(str(data.get("expression", "")))
        direction = parse_direction(data.get("direction"))
        point = parse_bound(str(data.get("point", "")), "Titik x → a")
        x_min = _parse_optional_float(data.get("x_min"), "Batas grafik x min")
        x_max = _parse_optional_float(data.get("x_max"), "Batas grafik x max")

        return jsonify(compute_limit(expr, point, direction, x_min, x_max))

    except ParseError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return (
            jsonify(
                {
                    "error": (
                        "Terjadi kesalahan saat menghitung limit. "
                        "Pastikan ekspresi matematika valid dan coba lagi."
                    )
                }
            ),
            500,
        )


@app.route("/api/plot", methods=["POST"])
def api_plot():
    """Memperbarui titik kurva grafik ketika pengguna mengubah rentang [x_min, x_max]."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Payload permintaan harus berformat JSON."}), 400

    raw_expr = str(data.get("expression", ""))
    mode = str(data.get("mode", "indefinite")).strip().lower()
    raw_lower = str(data.get("lower", ""))
    raw_upper = str(data.get("upper", ""))
    status = str(data.get("status", "success"))

    if mode in ("derivative", "limit"):
        try:
            expr = parse_expression(raw_expr)
            raw_point = str(data.get("point", "")).strip()
            point = parse_bound(raw_point, "Titik a") if raw_point else None
            x_min = _parse_optional_float(data.get("x_min"), "x min")
            x_max = _parse_optional_float(data.get("x_max"), "x max")
            if x_min is None or x_max is None:
                raise ParseError("Masukkan nilai x min dan x max untuk memperbarui grafik.")
            if mode == "derivative":
                plot_data = generate_derivative_plot(
                    expr, parse_order(data.get("order")), point, x_min, x_max
                )
            else:
                if point is None:
                    raise ParseError("Titik x → a wajib diisi.")
                plot_data = generate_limit_plot(expr, point, x_min, x_max)
            return jsonify({"plot": plot_data})
        except ParseError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception:
            return jsonify({"error": "Gagal memperbarui data grafik."}), 500

    try:
        expr = parse_expression(raw_expr)
        lower = parse_bound(raw_lower, "Batas bawah (a)") if mode == "definite" and raw_lower.strip() else None
        upper = parse_bound(raw_upper, "Batas atas (b)") if mode == "definite" and raw_upper.strip() else None

        x_min = _parse_optional_float(data.get("x_min"), "x min")
        x_max = _parse_optional_float(data.get("x_max"), "x max")
        if x_min is None or x_max is None:
            raise ParseError("Masukkan nilai x min dan x max untuk memperbarui grafik.")

        plot_data = generate_plot_data(
            expr=expr,
            mode=mode,
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status=status,
        )
        return jsonify({"plot": plot_data})

    except ParseError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "Gagal memperbarui data grafik."}), 500


@app.errorhandler(404)
def handle_404(_err):
    """Mengembalikan JSON error untuk endpoint API yang tidak ditemukan."""
    if request.path.startswith("/api/"):
        return jsonify({"error": "Endpoint API tidak ditemukan."}), 404
    return render_template("index.html"), 404


@app.errorhandler(405)
def handle_405(_err):
    """Mengembalikan JSON error untuk metode HTTP yang tidak diizinkan."""
    return jsonify({"error": "Metode HTTP tidak diizinkan untuk endpoint ini."}), 405


@app.errorhandler(500)
def handle_500(_err):
    """Mengembalikan JSON error yang bersih saat terjadi kegagalan server."""
    return jsonify({"error": "Terjadi kesalahan internal pada server."}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
